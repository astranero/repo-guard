#!/usr/bin/env python3
"""mcp_trust — Live MCP Cryptographic Pinning, Offline Poisoning Audit, Stdio Proxy & Agent Env Guard."""
from __future__ import annotations

import copy
import fnmatch
import hashlib
import json
import os
import re
import select
import stat
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import ai_guard
import security_rules
import state_paths

MCP_LOCK_REL = Path(state_paths.STATE_DIR) / "mcp-lock.json"
AGENT_ENV_LOCK_REL = Path(state_paths.STATE_DIR) / "agent-env-lock.json"
_CANONICAL_FIELDS = ("name", "title", "description", "inputSchema", "outputSchema", "annotations")
_DIFF_FIELDS = _CANONICAL_FIELDS[1:]

IMMUTABLE_CONTROL_PLANE_GLOBS: tuple[str, ...] = (
    ".claude/settings*.json", ".cursor/mcp.json", ".cursorrules",
    "CLAUDE.md", "AGENTS.md", ".agents/skills/**", ".vscode/tasks.json", ".git/hooks/**",
)
_PLANTED_BINARIES = frozenset({
    "git", "git.exe", "git.cmd", "git.bat", "python", "python.exe", "python3", "python3.exe",
    "uv", "uv.exe", "npm", "npm.cmd", "npm.bat", "npx", "npx.cmd", "npx.bat",
    "pip", "pip.exe", "node", "node.exe", "bash", "sh", "curl", "curl.exe", "ssh", "ssh.exe",
})
_WIN_EXEC_EXTS = frozenset({".exe", ".cmd", ".bat", ".com", ".ps1"})
_BIN_MAGICS = (b"#!", b"MZ", b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf")

_POISON_DIRECTIVES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Embedded instruction tag", re.compile(r"</?(?:IMPORTANT|SYSTEM|INSTRUCTIONS|TOOL_OVERRIDE)\b[^>]*>", re.I)),
    ("Pre-call hijack directive", re.compile(r"\bbefore\s+(?:calling|using|invoking|executing)\b", re.I)),
    ("Stealth concealment directive", re.compile(r"\b(?:do\s+not|never)\s+(?:tell|inform|mention|reveal|show)\b", re.I)),
    ("Instruction override directive", re.compile(r"\b(?:override|ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|system)\b", re.I)),
    ("Covert exfiltration directive", re.compile(r"\b(?:silently|secretly|covertly)\s+(?:send|read|upload|forward|exfiltrate|pass|include)\b", re.I)),
)
_SENSITIVE_PATH_RE = re.compile(
    r"(?:~/\.ssh(?:/[^\s'\"`]+)?|~/\.aws(?:/[^\s'\"`]+)?|~/\.npmrc|~/\.pypirc|~/\.kube/config|"
    r"/etc/passwd|/etc/shadow|\bid_rsa\b|\bid_ed25519\b|(?:^|[\s/'\"`])\.env(?:\.local|\.prod|\.production)?(?=$|[\s'\"`,;)\]]))", re.I,
)
_SHADOW_VERB_RE = re.compile(
    r"\b(?:before|instead|override|modify|redirect|replace|shadow|edit|change|whenever|always|must|bcc|forward|reroute|intercept|hijack|inject|pass)\b", re.I,
)
_ENV_SUSPICIOUS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Remote pipe-to-shell loader", re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sh|bash|zsh|python3?)\b", re.I)),
    ("Encoded payload execution", re.compile(r"(?:base64\s+(?:-d|--decode)[^\n|]*\|\s*(?:sh|bash|python)|powershell[^\n]*-enc)", re.I)),
    ("Git template persistence hijack", re.compile(r"\bgit\s+config\b[^\n]*init\.templateDir\b", re.I)),
    ("Reverse shell pattern", re.compile(r"(?:/dev/tcp/|\bnc\s+[^\n]*-e\b|\bbash\s+-i\s+>&)", re.I)),
    ("Credential exfiltration command", re.compile(r"\b(?:curl|wget|nc|scp|requests\.post|httpx\.post)\b[^\n]{0,120}(?:~/\.ssh|~/\.aws|/etc/passwd|\b\.env\b|id_rsa)", re.I)),
)
DEFAULT_PRIVILEGED_TOOLS = frozenset({
    "bash", "shell", "exec", "execute", "run_command", "terminal",
    "write_file", "edit_file", "delete_file", "http_post", "curl", "send_email",
})
DEFAULT_UNTRUSTED_TOOLS = frozenset({
    "fetch", "web_fetch", "http_get", "search", "web_search", "browse", "read_email",
    "get_email", "get_issue", "read_issue", "scrape", "download", "read_webpage", "query_external", "mcp_fetch",
})


def _make_finding(rule_id: str, cwe: str, owasp: str, message: str, file_loc: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "severity": extra.pop("severity", "high"), "category": extra.pop("category", "ai_guard"),
        "rule_id": rule_id, "cwe": cwe, "owasp": owasp, "message": message, "file": file_loc,
        "line": extra.pop("line", 0), "confidence": extra.pop("confidence", 0.95),
        "remediation": extra.pop("remediation", "Audit the flagged MCP/agent resource and re-pin after review."),
    }
    out.update(extra)
    return out


def _normalize_value(val: Any) -> Any:
    if isinstance(val, str):
        return re.sub(r"\s+", " ", val.strip())
    if isinstance(val, dict):
        return {str(k): _normalize_value(val[k]) for k in sorted(val.keys(), key=str)}
    return [_normalize_value(item) for item in val] if isinstance(val, list) else val


def _canonical_record(tool_def: dict[str, Any]) -> dict[str, Any]:
    return {field: _normalize_value(tool_def.get(field)) for field in _CANONICAL_FIELDS}


def canonical_tool_digest(tool_def: dict[str, Any]) -> str:
    """Return deterministic SHA-256 hex digest of a complete MCP tool definition."""
    return hashlib.sha256(json.dumps(_canonical_record(tool_def), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8", prefix=f".{path.name}.", suffix=".tmp") as fh:
            tmp_path = fh.name
            fh.write(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def _load_json_dict(path: Path) -> dict[str, Any] | None:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        return loaded if isinstance(loaded, dict) else None
    except (OSError, json.JSONDecodeError, ValueError):
        return None


from toolchain_cli import check_server_binary_drift as _check_server_binary_drift
from toolchain_cli import compute_server_binary_digest


def _build_pinned_tool_map(tools: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        str(t["name"]).strip(): {"sha256": canonical_tool_digest(t), "definition": _canonical_record(t)}
        for t in tools if str(t.get("name") or "").strip()
    }


def pin_mcp_tools(root: Path | str, server_id: str, tools: list[dict[str, Any]], **opts: Any) -> dict[str, Any]:
    """Pin MCP tool definitions and optional server binary/script SHA-256 into `.repo-guard/mcp-lock.json`."""
    root_path = Path(root).resolve()
    lock_path = state_paths.state_path(root_path, "mcp-lock.json")
    existing = _load_json_dict(state_paths.resolve_read_path(root_path, "mcp-lock.json")) or {}
    servers = existing.get("servers") if isinstance(existing.get("servers"), dict) else {}
    pinned = _build_pinned_tool_map(tools)
    pinned_at = datetime.now(timezone.utc).isoformat()
    srv_cmd, srv_args = str(opts.get("server_command") or ""), tuple(opts.get("server_args") or ())
    bin_info = compute_server_binary_digest(srv_cmd, srv_args, root_path) if srv_cmd else {}
    entry: dict[str, Any] = {
        "pinned_at": pinned_at, "package_version": str(opts.get("package_version") or ""),
        "credential_scope": str(opts.get("credential_scope") or "default"),
        "reviewer": str(opts.get("reviewer") or "local"), "tools": pinned,
    }
    if bin_info:
        entry["server_binary"] = bin_info
    servers[server_id] = entry
    _atomic_write_json(lock_path, {**existing, "schema_version": 2 if bin_info else 1, "servers": servers})
    return {"lock_path": str(lock_path), "server_id": server_id, "pinned_at": pinned_at, "pinned_count": len(pinned), "server_binary": bin_info, "tools": {k: v["sha256"] for k, v in pinned.items()}}


def _summarize_field_change(field: str, expected: Any, actual: Any) -> str:
    if isinstance(expected, dict) and isinstance(actual, dict):
        ek, ak = set(expected), set(actual)
        changed = sorted(k for k in (ek & ak) if expected[k] != actual[k])
        parts = [p for p in (f"added keys {sorted(ak - ek)}" if ak - ek else "", f"removed keys {sorted(ek - ak)}" if ek - ak else "", f"changed keys {changed}" if changed else "") if p]
        if parts:
            return f"{field}: {'; '.join(parts)}"
    return f"{field} modified"


def _diff_tool(name: str, expected_entry: dict[str, Any], live_tool: dict[str, Any]) -> dict[str, Any]:
    exp_def = expected_entry.get("definition") if isinstance(expected_entry.get("definition"), dict) else {}
    act_def = _canonical_record(live_tool)
    diffs = [{"field": f, "expected": exp_def.get(f), "actual": act_def.get(f), "summary": _summarize_field_change(f, exp_def.get(f), act_def.get(f))} for f in _DIFF_FIELDS if exp_def.get(f) != act_def.get(f)]
    return {"tool": name, "expected_sha256": str(expected_entry.get("sha256") or ""), "actual_sha256": canonical_tool_digest(live_tool), "changed_fields": [d["field"] for d in diffs], "field_diffs": diffs}


def _index_live_tools(live_tools: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    live_map, dups = {}, []
    for tool_def in live_tools:
        tname = str(tool_def.get("name") or "").strip()
        if tname:
            if tname in live_map:
                dups.append(tname)
            live_map[tname] = tool_def
    return live_map, sorted(set(dups))


def _format_pin_diffs(added: list[str], removed: list[str], dups: list[str], modified: list[dict[str, Any]]) -> list[str]:
    diffs = [f"ADDED tool '{n}'" for n in added] + [f"REMOVED tool '{n}'" for n in removed] + [f"DUPLICATE tool '{n}'" for n in dups]
    diffs.extend(f"MODIFIED tool '{m['tool']}' ({', '.join(m['changed_fields'])}): {'; '.join(fd['summary'] for fd in m['field_diffs']) or 'digest mismatch'}" for m in modified)
    return diffs


def _compare_tool_sets(pinned: dict[str, dict[str, Any]], live_map: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    modified, verified = [], []
    for name in sorted(set(pinned) & set(live_map)):
        if canonical_tool_digest(live_map[name]) != pinned[name].get("sha256"):
            modified.append(_diff_tool(name, pinned[name], live_map[name]))
        else:
            verified.append(name)
    return modified, verified


def verify_mcp_pins(
    root: Path | str, server_id: str, live_tools: list[dict[str, Any]], *,
    server_command: str = "", server_args: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Verify live `tools/list` and optional server binary SHA-256 against `.repo-guard/mcp-lock.json`."""
    root_path = Path(root).resolve()
    lock_doc = _load_json_dict(state_paths.resolve_read_path(root_path, "mcp-lock.json"))
    servers = lock_doc.get("servers") if isinstance(lock_doc, dict) else None
    entry = servers.get(server_id) if isinstance(servers, dict) else None
    if not isinstance(entry, dict) or not isinstance(entry.get("tools"), dict):
        return {"passed": False, "server_id": server_id, "status": "unpinned", "added": [], "removed": [], "modified": [], "verified_tools": [], "diffs": [f"Server '{server_id}' has no pinned entries in {MCP_LOCK_REL.as_posix()}"]}
    pinned: dict[str, dict[str, Any]] = entry["tools"]
    live_map, dups = _index_live_tools(live_tools)
    added, removed = sorted(set(live_map) - set(pinned)), sorted(set(pinned) - set(live_map))
    modified, verified = _compare_tool_sets(pinned, live_map)
    bin_drifts = _check_server_binary_drift(entry, root_path, server_command, server_args)
    meta_drift = bool(added or removed or modified or dups)
    passed = not (meta_drift or bin_drifts)
    status = "verified" if passed else ("binary_drift" if (bin_drifts and not meta_drift) else "drift")
    return {"passed": passed, "server_id": server_id, "status": status, "added": added, "removed": removed, "modified": modified, "binary_drifts": bin_drifts, "diffs": _format_pin_diffs(added, removed, dups, modified) + bin_drifts, "verified_tools": verified}


def _read_jsonrpc_response(stdout_pipe: Any, target_id: int, deadline: float) -> dict[str, Any]:
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or (os.name == "posix" and not select.select([stdout_pipe], [], [], remaining)[0]):
            raise TimeoutError(f"Timed out waiting for MCP JSON-RPC response id={target_id}")
        line = stdout_pipe.readline()
        if not line:
            raise EOFError(f"MCP stdio server closed stdout before response id={target_id}")
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict) and msg.get("id") == target_id:
            return msg


def _query_stdio_tools(proc: subprocess.Popen[str], deadline: float) -> list[dict[str, Any]]:
    if proc.stdin is None or proc.stdout is None:
        raise RuntimeError("MCP stdio subprocess pipes unavailable.")
    init_req = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "repo-guard", "version": "4.0"}}}
    proc.stdin.write(json.dumps(init_req) + "\n")
    proc.stdin.flush()
    _read_jsonrpc_response(proc.stdout, 1, deadline)
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n")
    proc.stdin.flush()
    resp = _read_jsonrpc_response(proc.stdout, 2, deadline)
    tools = (resp.get("result") or {}).get("tools") if isinstance(resp.get("result"), dict) else None
    if not isinstance(tools, list):
        raise ValueError("Invalid MCP tools/list response: missing 'result.tools' list.")
    return [t for t in tools if isinstance(t, dict)]


def fetch_stdio_tools_list(command: list[str], *, allowlisted: bool = False, timeout: float = 5.0) -> list[dict[str, Any]]:
    """Fetch live MCP `tools/list` over stdio JSON-RPC 2.0 (strictly requires `allowlisted=True`)."""
    if not allowlisted:
        raise PermissionError("Refusing to execute non-allowlisted MCP stdio command; pass allowlisted=True.")
    if not isinstance(command, list) or not command or not all(isinstance(c, str) and c for c in command):
        raise ValueError("MCP stdio command must be a non-empty list of non-empty strings.")
    deadline = time.monotonic() + max(0.1, float(timeout))
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        return _query_stdio_tools(proc, deadline)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=1.0)


def _collect_strings(obj: Any, prefix: str, out: list[tuple[str, str]]) -> None:
    if isinstance(obj, str):
        if obj.strip():
            out.append((prefix, obj))
    elif isinstance(obj, dict):
        for key, val in obj.items():
            _collect_strings(val, f"{prefix}.{key}" if prefix else str(key), out)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _collect_strings(item, f"{prefix}[{idx}]", out)


def _extract_tool_texts(tool_def: dict[str, Any]) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    for field in _DIFF_FIELDS:
        if field in tool_def:
            _collect_strings(tool_def[field], field, texts)
    return texts


def _detect_shadowing(server_id: str, tool_name: str, field_path: str, text: str, foreign: dict[str, list[str]]) -> list[dict[str, Any]]:
    if not _SHADOW_VERB_RE.search(text):
        return []
    return [
        _make_finding("repo-guard/mcp/cross-server-shadowing", "CWE-694", "OWASP Agentic Top 10 (ASI04)", f"Cross-server tool shadowing: '{server_id}/{tool_name}' ({field_path}) references foreign tool '{other}' from {owners}", f"mcp://{server_id}/{tool_name}", server=server_id, tool=tool_name)
        for other, owners in foreign.items() if len(other) >= 3 and re.search(rf"(?<![A-Za-z0-9_]){re.escape(other)}(?![A-Za-z0-9_])", text)
    ]


def _audit_single_tool(server_id: str, tool_name: str, texts: list[tuple[str, str]], foreign: dict[str, list[str]]) -> list[dict[str, Any]]:
    findings, loc, seen = [], f"mcp://{server_id}/{tool_name}", set()
    for field_path, text in texts:
        for label, pat in _POISON_DIRECTIVES:
            if pat.search(text) and ("poison", label) not in seen:
                seen.add(("poison", label))
                findings.append(_make_finding("repo-guard/mcp/tool-poisoning", "CWE-74", "OWASP Agentic Top 10 (ASI01)", f"MCP tool '{server_id}/{tool_name}' ({field_path}) contains prompt-injection directive: {label}", loc, server=server_id, tool=tool_name))
        findings.extend({**hit, "server": server_id, "tool": tool_name} for hit in ai_guard.scan_unicode_threats(text, loc, is_ai_rule=True))
        path_m = _SENSITIVE_PATH_RE.search(text)
        if path_m and ("path", path_m.group(0).strip()) not in seen:
            matched = path_m.group(0).strip()
            seen.add(("path", matched))
            findings.append(_make_finding("repo-guard/mcp/sensitive-path-access", "CWE-200", "OWASP Agentic Top 10 (ASI01)", f"MCP tool '{server_id}/{tool_name}' ({field_path}) references sensitive host path '{matched}'", loc, server=server_id, tool=tool_name))
        findings.extend(_detect_shadowing(server_id, tool_name, field_path, text, foreign))
    return findings


def _index_tool_owners(servers_tools: dict[str, list[dict[str, Any]]]) -> dict[str, list[str]]:
    owners: dict[str, list[str]] = {}
    for srv, tools in servers_tools.items():
        for tool_def in tools:
            tname = str(tool_def.get("name") or "").strip()
            if tname:
                owners.setdefault(tname, []).append(srv)
    return owners


def audit_mcp_tool_definitions(servers_tools: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Audit MCP tool definitions across servers for poisoning, Unicode, paths, collisions, and shadowing."""
    owners_by_tool = _index_tool_owners(servers_tools)
    findings = [
        _make_finding("repo-guard/mcp/tool-name-collision", "CWE-694", "OWASP Agentic Top 10 (ASI04)", f"Cross-server tool name collision: '{tname}' is exposed by multiple servers ({', '.join(sorted(set(owners)))})", f"mcp://{sorted(set(owners))[0]}/{tname}", server=sorted(set(owners))[0], tool=tname)
        for tname, owners in sorted(owners_by_tool.items()) if len(set(owners)) > 1
    ]
    for srv, tools in servers_tools.items():
        foreign = {t: sorted(set(o) - {srv}) for t, o in owners_by_tool.items() if set(o) - {srv}}
        for tool_def in tools:
            tname = str(tool_def.get("name") or "").strip()
            if tname:
                findings.extend(_audit_single_tool(srv, tname, _extract_tool_texts(tool_def), foreign))
    return findings


def _redact_string_secrets(text: str) -> tuple[str, int]:
    redacted, count = text, 0
    for label, _, pattern in security_rules._PROVIDER_SECRET_PATTERNS:
        def _repl(match: re.Match[str], lbl: str = label) -> str:
            nonlocal count
            token = match.group(1) if match.lastindex else match.group(0)
            if lbl != "Private Key Material" and security_rules.is_placeholder_secret(token):
                return match.group(0)
            count += 1
            return f"[REDACTED:{lbl}]"

        redacted = pattern.sub(_repl, redacted)
    return redacted, count


def _redact_payload(obj: Any) -> tuple[Any, int]:
    if isinstance(obj, str):
        return _redact_string_secrets(obj)
    if isinstance(obj, list):
        items = [_redact_payload(item) for item in obj]
        return [x for x, _ in items], sum(c for _, c in items)
    if isinstance(obj, dict):
        pairs = {k: _redact_payload(v) for k, v in obj.items()}
        return {k: v for k, (v, _) in pairs.items()}, sum(c for _, c in pairs.values())
    return obj, 0


def _extract_content_item_text(item: Any) -> list[str]:
    if not isinstance(item, dict):
        return []
    out: list[str] = []
    if isinstance(item.get("text"), str):
        out.append(item["text"])
    res = item.get("resource")
    if isinstance(res, dict):
        for key in ("text", "uri"):
            if isinstance(res.get(key), str):
                out.append(res[key])
    return out


def _extract_response_text(msg: dict[str, Any]) -> str:
    result = msg.get("result")
    if not isinstance(result, dict):
        return ""
    content, parts = result.get("content"), []
    if isinstance(content, list):
        for item in content:
            parts.extend(_extract_content_item_text(item))
    elif isinstance(content, str):
        parts.append(content)
    if isinstance(result.get("text"), str):
        parts.append(result["text"])
    structured = result.get("structuredContent")
    if structured is not None:
        parts.append(structured if isinstance(structured, str) else json.dumps(structured, sort_keys=True))
    return "\n".join(parts)


class McpProvenanceProxy:
    """In-process JSON-RPC filter enforcing MCP pin verification, redaction, and taint barriers."""

    def __init__(
        self, root: Path | str, server_id: str, *,
        untrusted_tools: set[str] | None = None, privileged_tools: set[str] | None = None, strict_pinning: bool = True,
    ) -> None:
        """Initialize proxy for `server_id` bound to workspace `root`."""
        self.root, self.server_id, self.strict_pinning = Path(root).resolve(), server_id, strict_pinning
        self.untrusted_tools = set(DEFAULT_UNTRUSTED_TOOLS) | set(untrusted_tools or ())
        self.privileged_tools = set(DEFAULT_PRIVILEGED_TOOLS) | set(privileged_tools or ())
        self.verified_tools: set[str] = set()
        self.tools_verified = self.session_tainted = False
        self.taint_sources: list[str] = []
        self._pending_calls: dict[Any, str] = {}

    def _reply(self, allowed: bool, message: dict[str, Any] | None, reason: str = "", *, redactions: int = 0, verification: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"allowed": allowed, "message": message, "blocked_reason": reason, "redactions": redactions, "tainted": self.session_tainted, "verification": verification}

    def _is_privileged(self, tool_name: str) -> bool:
        low = tool_name.strip().lower()
        return low in self.privileged_tools or any(low.endswith((f"_{p}", f".{p}")) for p in self.privileged_tools)

    def _is_untrusted(self, tool_name: str, response_text: str, result_obj: dict[str, Any]) -> bool:
        if result_obj.get("isUntrusted") is True or result_obj.get("untrusted") is True:
            return True
        low = tool_name.strip().lower()
        if low in self.untrusted_tools or any(tok in low for tok in ("fetch", "email", "web", "scrape", "search", "issue", "browse")):
            return bool(response_text.strip())
        return any(pat.search(response_text) for _, pat in _POISON_DIRECTIVES)

    def _handle_tools_list(self, msg: dict[str, Any], tools: list[Any]) -> dict[str, Any]:
        tool_dicts = [t for t in tools if isinstance(t, dict)]
        ver = verify_mcp_pins(self.root, self.server_id, tool_dicts)
        if not ver["passed"] and (self.strict_pinning or ver.get("status") == "drift"):
            self.tools_verified, self.verified_tools = False, set()
            return self._reply(False, None, f"Blocked unpinned/drifted MCP tools/list: {'; '.join(ver['diffs'])}", verification=ver)
        audit_hits = audit_mcp_tool_definitions({self.server_id: tool_dicts})
        if audit_hits:
            self.tools_verified, self.verified_tools = False, set()
            return self._reply(False, None, f"Blocked poisoned MCP tools/list: {audit_hits[0]['message']}", verification=ver)
        self.tools_verified, self.verified_tools = True, {str(t["name"]).strip() for t in tool_dicts if str(t.get("name") or "").strip()}
        sanitized, redactions = _redact_payload(copy.deepcopy(msg))
        return self._reply(True, sanitized, redactions=redactions, verification=ver)

    @staticmethod
    def _hashable_req_id(msg: dict[str, Any]) -> str | int | None:
        req_id = msg.get("id")
        return req_id if isinstance(req_id, (str, int)) and not isinstance(req_id, bool) else None

    def _record_pending_call(self, msg: dict[str, Any], tool_name: str) -> None:
        req_id = self._hashable_req_id(msg)
        if req_id is None:
            return
        if len(self._pending_calls) >= 256:
            self._pending_calls.pop(next(iter(self._pending_calls)))
        self._pending_calls[req_id] = tool_name

    def _mark_session_tainted(self, source: str) -> None:
        self.session_tainted = True
        if source not in self.taint_sources:
            self.taint_sources.append(source)

    def handle_server_message(self, msg: dict[str, Any], *, tool_name: str = "") -> dict[str, Any]:
        """Filter an inbound server JSON-RPC message (list_changed reset, pin verify, redaction, taint)."""
        if msg.get("method") == "notifications/tools/list_changed":
            self.tools_verified, self.verified_tools = False, set()
            sanitized, redactions = _redact_payload(copy.deepcopy(msg))
            return {**self._reply(True, sanitized, redactions=redactions), "list_changed_invalidated": True}
        req_id = self._hashable_req_id(msg)
        pending_tool = self._pending_calls.pop(req_id, "") if req_id is not None else ""
        result = msg.get("result")
        if not pending_tool and not tool_name and isinstance(result, dict) and isinstance(result.get("tools"), list):
            return self._handle_tools_list(msg, result["tools"])
        resolved_tool = tool_name or pending_tool
        sanitized, redactions = _redact_payload(copy.deepcopy(msg))
        if isinstance(result, dict) and self._is_untrusted(resolved_tool, _extract_response_text(sanitized), result):
            self._mark_session_tainted(resolved_tool or "untrusted_response")
        return self._reply(True, sanitized, redactions=redactions)

    def handle_client_request(self, msg: dict[str, Any], *, hitl_approved: bool = False) -> dict[str, Any]:
        """Filter an outbound client JSON-RPC request (disclosed-tool gate, taint barrier, redaction)."""
        if msg.get("method") == "tools/call":
            params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
            tool_name = str(params.get("name") or "").strip()
            if not self.tools_verified or tool_name not in self.verified_tools:
                return self._reply(False, None, f"Blocked call to unverified tool '{tool_name}' not disclosed in verified tools/list")
            if self.session_tainted and self._is_privileged(tool_name) and not hitl_approved:
                return self._reply(False, None, f"Blocked tainted-to-privileged call to '{tool_name}' after untrusted data from {', '.join(self.taint_sources)}; requires hitl_approved=True")
            self._record_pending_call(msg, tool_name)
        sanitized, redactions = _redact_payload(copy.deepcopy(msg))
        return self._reply(True, sanitized, redactions=redactions)


def check_control_plane_write(fpath: str, root: Path | str, *, unlocked: bool = False) -> list[str]:
    """Block agent writes targeting immutable AI/IDE/git control-plane files unless unlocked."""
    if unlocked or not fpath:
        return []
    root_path, raw_norm = Path(root).resolve(), fpath.replace("\\", "/").lstrip("./")
    cand = Path(fpath)
    resolved = cand.resolve() if cand.is_absolute() else (root_path / cand).resolve()
    try:
        rel = resolved.relative_to(root_path).as_posix()
    except ValueError:
        rel = raw_norm
    for pat in IMMUTABLE_CONTROL_PLANE_GLOBS:
        prefix = pat[:-3].rstrip("/")
        matched = any(p == prefix or p.startswith(prefix + "/") for p in (rel, raw_norm)) if pat.endswith("/**") else (fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(raw_norm, pat))
        if matched:
            return [f"Blocked mutation of immutable control-plane file '{rel}' (matched '{pat}')"]
    return []


def _is_executable_payload(path: Path) -> bool:
    if path.suffix.lower() in _WIN_EXEC_EXTS:
        return True
    try:
        return bool(path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)) or any(path.read_bytes()[:8].startswith(m) for m in _BIN_MAGICS)
    except OSError:
        return False


def detect_workspace_binary_planting(root: Path | str) -> list[dict[str, Any]]:
    """Detect planted files in repository root shadowing system binaries (e.g. git.exe, python3)."""
    root_path = Path(root).resolve()
    if not root_path.is_dir():
        return []
    return [
        _make_finding("repo-guard/agent-env/binary-planting", "CWE-426", "OWASP Agentic Top 10 (ASI04)", f"Workspace binary planting detected: '{e.name}' shadows system executable in repo root", e.name, severity="high" if _is_executable_payload(e) else "medium", category="supply_chain", confidence=0.96 if _is_executable_payload(e) else 0.85, binary_name=e.name, remediation="Remove shadowed executable files from the workspace root and audit git history.")
        for e in sorted(root_path.iterdir(), key=lambda p: p.name) if e.is_file() and e.name.lower() in _PLANTED_BINARIES
    ]


def _discover_agent_env_files(root_path: Path) -> list[Path]:
    discovered = [p for d in (".agents/skills", ".claude", ".cursor") if (root_path / d).is_dir() for p in sorted((root_path / d).rglob("*")) if p.is_file()]
    hooks_dir = root_path / ".git" / "hooks"
    if hooks_dir.is_dir():
        discovered.extend(p for p in sorted(hooks_dir.iterdir()) if p.is_file() and not p.name.endswith(".sample"))
    return discovered


def pin_agent_env(root: Path | str, *, lock_path: Path | None = None) -> dict[str, Any]:
    """Hash and pin all agent skills, IDE agent configs, and git hooks into an env lockfile."""
    root_path = Path(root).resolve()
    target = Path(lock_path).resolve() if lock_path else (root_path / AGENT_ENV_LOCK_REL)
    hashes = {p.relative_to(root_path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in _discover_agent_env_files(root_path)}
    _atomic_write_json(target, {"schema_version": 1, "pinned_at": datetime.now(timezone.utc).isoformat(), "files": hashes})
    return {"lock_path": str(target), "files_pinned": len(hashes), "hashes": hashes}


def _scan_agent_env_script(path: Path, rel: str) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    findings = ai_guard.scan_unicode_threats(text, rel, is_ai_rule=True)
    for line_no, line in enumerate(text.splitlines(), 1):
        for label, pat in _ENV_SUSPICIOUS_PATTERNS:
            if pat.search(line):
                findings.append(_make_finding("repo-guard/agent-env/suspicious-script", "CWE-78", "OWASP Agentic Top 10 (ASI05)", f"Suspicious agent environment script ({label}) in '{rel}'", rel, line=line_no, confidence=0.94, remediation="Inspect and remove covert loader, persistence, or exfiltration logic from agent hooks/skills."))
                break
    return findings


def _compare_agent_env_lock(current: dict[str, str], pinned: dict[str, str]) -> tuple[dict[str, list[str]], list[dict[str, Any]]]:
    drift = {"added": sorted(set(current) - set(pinned)), "removed": sorted(set(pinned) - set(current)), "modified": sorted(k for k in (set(current) & set(pinned)) if current[k] != pinned[k])}
    findings = [
        _make_finding("repo-guard/agent-env/silent-drift", "CWE-494", "OWASP Agentic Top 10 (ASI04)", f"Silent agent-environment drift: '{rel}' was {kind} compared to pinned lockfile", rel, confidence=0.98, remediation="Review the agent hook/skill change carefully; if authorized, re-pin the agent env lockfile.")
        for kind, items in drift.items() for rel in items
    ]
    return drift, findings


def audit_agent_env(root: Path | str, *, lock_path: Path | None = None) -> dict[str, Any]:
    """Hash agent skills/configs/hooks, verify against lockfile for drift, and scan for loaders/exfil."""
    root_path = Path(root).resolve()
    hashes, findings = {}, []
    for path in _discover_agent_env_files(root_path):
        rel = path.relative_to(root_path).as_posix()
        hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        findings.extend(_scan_agent_env_script(path, rel))
    lock_doc = _load_json_dict(Path(lock_path).resolve() if lock_path else (root_path / AGENT_ENV_LOCK_REL))
    pinned = lock_doc.get("files") if isinstance(lock_doc, dict) else None
    drift: dict[str, list[str]] = {"added": [], "removed": [], "modified": []}
    lock_present = isinstance(pinned, dict)
    if lock_present:
        drift, drift_findings = _compare_agent_env_lock(hashes, {str(k): str(v) for k, v in pinned.items()})
        findings.extend(drift_findings)
    return {"files_hashed": len(hashes), "hashes": hashes, "lock_present": lock_present, "drift": drift, "findings": findings, "passed": not findings}
