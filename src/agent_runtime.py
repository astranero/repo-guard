#!/usr/bin/env python3
"""
agent_runtime — Deterministic In-Loop AI Agent Governance: Hooks, MCP Server & Fix Plans.

Shifts repo-guard from post-hoc PR alerting into the agent's execution loop:
1. PreToolUse / PostToolUse Lifecycle Hooks (`repo-guard hook pre-tool|post-tool`)
   compatible with Claude Code, Cursor, and Codex CLI stdin-JSON / exit-2 contracts.
2. One-command installers:
   - `repo-guard install-hooks [path] --target claude|cursor|codex`
   - `repo-guard install-mcp --target antigravity|claude|cursor|codex|all [--workspace PATH]`
3. Zero-Dependency Native MCP JSON-RPC 2.0 Stdio Server (`repo-guard mcp-serve [workspace]`)
   exposing 8 structured tools so AI agents can list projects, run full analyses, check
   edits, verify packages, inspect git hotspots, audit MCP configs, generate SBOM/VEX,
   and retrieve CodeReduce minimal-context remediation plans.
4. Persona-3 Machine-Actionable Fix Plan (`build_agent_plan`) with minimal code slices.
"""
from __future__ import annotations

import argparse
import contextlib
import fnmatch
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from sarif_reporter import get_tool_version

_DANGEROUS_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Destructive home/root wipe", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(?:/\s*$|/|~|\$HOME)\b")),
    ("Pipe remote script directly to shell", re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sh|bash|zsh|python3?)\b", re.IGNORECASE)),
    ("Git init.templateDir persistence tampering", re.compile(r"\bgit\s+config\b[^\n]*init\.templateDir\b", re.IGNORECASE)),
    (
        "Credential/secret exfiltration over network",
        re.compile(r"\b(?:curl|wget|nc|scp)\b[^\n]{0,120}(?:~/\.ssh|~/\.aws|/etc/shadow|\b\.env\b|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,})", re.IGNORECASE),
    ),
)
_PKG_INSTALL_RE = re.compile(
    r"\b(?:(pip3?|uv\s+(?:pip\s+install|add))\s+(?:install\s+)?|npm\s+(?:install|i|add)\s+)(.+)"
)


def _extract_command_and_path(payload: dict[str, Any]) -> tuple[str, str]:
    """Extract shell command or edited file path from Claude/Cursor/Codex hook JSON."""
    inp = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else payload
    cmd = str(inp.get("command") or inp.get("CommandLine") or inp.get("cmd") or "")
    fpath = str(inp.get("file_path") or inp.get("path") or inp.get("Path") or inp.get("target_file") or "")
    return cmd, fpath


def _check_install_packages(cmd: str) -> list[str]:
    """Inspect shell install commands for slopsquatting/typosquatting package names."""
    import slopsquat_guard

    match = _PKG_INSTALL_RE.search(cmd)
    if not match:
        return []
    eco = "PyPI" if match.group(1) else "npm"
    live = os.environ.get("REPO_GUARD_LIVE_PKG_CHECK", "").strip().lower() in ("1", "true", "yes")
    tail = match.group(2).split("&&")[0].split(";")[0].split("|")[0]
    blocks: list[str] = []
    for tok in tail.split():
        if tok.startswith("-") or "/" in tok or tok.startswith("."):
            continue
        pkg = re.split(r"[=<>~^!@\[]", tok, maxsplit=1)[0].strip()
        if not pkg:
            continue
        res = slopsquat_guard.verify_package(eco, pkg, allow_network=live)
        if res["verdict"] == "block":
            detail = "; ".join(res.get("reasons") or []) or f"Blocked potential slopsquatting package '{pkg}'"
            blocks.append(f"Blocked package '{pkg}' ({eco}): {detail}")
    return blocks


def evaluate_pre_tool(
    payload: dict[str, Any], root: Path | str, cfg: dict[str, Any] | None = None,
) -> tuple[int, str, dict[str, Any]]:
    """Evaluate a `PreToolUse` payload (<50ms). Returns `(exit_code, stderr_msg, json_out)`."""
    import security_rules

    cmd, fpath = _extract_command_and_path(payload)
    reasons: list[str] = []
    if cmd:
        for label, pat in _DANGEROUS_SHELL_PATTERNS:
            if pat.search(cmd):
                reasons.append(f"Blocked by repo-guard PreToolUse: {label}")
        if security_rules.scan_provider_secrets(cmd, "<shell-command>"):
            reasons.append("Blocked by repo-guard PreToolUse: live provider secret detected in shell command")
        reasons.extend(_check_install_packages(cmd))

    protected = ((cfg or {}).get("ai_guard") or {}).get("protected_paths") or []
    if fpath and protected:
        norm = fpath.replace("\\", "/")
        try:
            rel = Path(fpath).resolve().relative_to(Path(root).resolve()).as_posix()
        except Exception:
            rel = norm
        for glob_pat in protected:
            if fnmatch.fnmatch(rel, glob_pat) or fnmatch.fnmatch(norm, glob_pat):
                reasons.append(f"Blocked by repo-guard PreToolUse: '{rel}' matches protected path '{glob_pat}'")

    if reasons:
        msg = "\n".join(reasons)
        return 2, msg, {"decision": "block", "reasons": reasons}
    return 0, "", {"decision": "allow"}


def evaluate_post_tool(
    payload: dict[str, Any], root: Path | str, cfg: dict[str, Any] | None = None,
) -> tuple[int, str, dict[str, Any]]:
    """Evaluate a `PostToolUse` file edit (<300ms). Blocks on high-severity security/AI threats."""
    _ = cfg
    _, fpath = _extract_command_and_path(payload)
    if not fpath:
        return 0, "", {"decision": "allow", "findings": []}
    root_path = Path(root).resolve()
    target = Path(fpath)
    if not target.is_absolute():
        target = root_path / target
    if not target.is_file():
        return 0, "", {"decision": "allow", "findings": []}

    import ai_guard
    import security_rules
    import slop_detector as sd

    try:
        rel = target.resolve().relative_to(root_path).as_posix()
    except ValueError:
        rel = target.name

    findings: list[dict[str, Any]] = []
    if target.suffix == ".py":
        rep = sd.PythonSlopDetector(target.parent, {}).analyze_files([target])
        findings.extend(f.to_dict() for f in rep.findings)
    else:
        rep = sd.UniversalSlopDetector(target.parent).analyze_files([target])
        findings.extend(f.to_dict() for f in rep.findings)

    try:
        text = target.read_text(encoding="utf-8", errors="replace")
        findings.extend(ai_guard.scan_unicode_threats(text, rel))
    except OSError:
        pass

    enriched = [security_rules.enrich_finding(f) for f in findings]
    blockers = [
        f for f in enriched
        if f.get("severity") == "high" and f.get("category") in ("security", "ai_guard", "supply_chain")
    ]
    if blockers:
        lines = [f"[repo-guard PostToolUse BLOCKED] {len(blockers)} high-severity security finding(s) in {rel}:"]
        for b in blockers[:5]:
            lines.append(f"  - L{b.get('line', 0)} [{b.get('cwe') or b.get('category')}]: {b.get('message')} | Fix: {b.get('remediation')}")
        return 2, "\n".join(lines), {"decision": "block", "findings": blockers}
    if enriched:
        note = f"repo-guard advisory on {rel}: {len(enriched)} non-blocking finding(s)."
        return 0, "", {"decision": "allow", "additionalContext": note, "findings": enriched[:10]}
    return 0, "", {"decision": "allow", "findings": []}


def install_hooks(root: Path | str, target: str = "claude") -> Path:
    """Install repo-guard PreToolUse & PostToolUse hook config for Claude, Cursor, or Codex."""
    root_path = Path(root).resolve()
    rel_map = {
        "claude": Path(".claude") / "settings.json",
        "cursor": Path(".cursor") / "hooks.json",
        "codex": Path(".codex") / "hooks.json",
    }
    dest = root_path / rel_map[target]
    dest.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, Any] = {}
    if dest.is_file():
        try:
            loaded = json.loads(dest.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}
    hooks = existing.setdefault("hooks", {})
    hooks["PreToolUse"] = [{
        "matcher": "Bash|Write|Edit",
        "hooks": [{"type": "command", "command": "repo-guard hook pre-tool"}],
    }]
    hooks["PostToolUse"] = [{
        "matcher": "Write|Edit",
        "hooks": [{"type": "command", "command": "repo-guard hook post-tool"}],
    }]
    dest.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    return dest


def _resolve_mcp_command(workspace: Path | None) -> dict[str, Any]:
    """Build a reliable stdio MCP server entry resolving the absolute repo-guard executable."""
    exe = shutil.which("repo-guard") or shutil.which("ai-repo")
    ws_args = [str(workspace.resolve())] if workspace is not None else []
    if exe:
        return {"command": str(Path(exe).resolve()), "args": ["mcp-serve", *ws_args]}
    return {"command": sys.executable, "args": ["-m", "ai_repo_cli", "mcp-serve", *ws_args]}


def install_mcp_config(
    target: str = "antigravity",
    *,
    project_root: Path | str = ".",
    workspace: Path | str | None = None,
    config_path: Path | str | None = None,
) -> Path:
    """Register repo-guard as an MCP server for Antigravity, Claude, Cursor, or Codex."""
    root_path = Path(project_root).resolve()
    ws_path = Path(workspace).resolve() if workspace else None
    if config_path is not None:
        dest = Path(config_path).expanduser().resolve()
    elif target == "antigravity":
        dest = Path.home() / ".gemini" / "config" / "mcp_config.json"
    elif target == "claude":
        dest = root_path / ".mcp.json"
    elif target == "cursor":
        dest = root_path / ".cursor" / "mcp.json"
    elif target == "codex":
        dest = root_path / ".codex" / "mcp.json"
    else:
        raise ValueError(f"Unsupported MCP target: {target}")

    dest.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, Any] = {}
    if dest.is_file():
        try:
            loaded = json.loads(dest.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}

    servers = existing.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        servers = {}
        existing["mcpServers"] = servers
    servers["repo-guard"] = _resolve_mcp_command(ws_path)
    dest.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    return dest


def extract_code_snippet(root: Path | str, rel_file: str, line: int, radius: int = 3) -> list[dict[str, Any]]:
    """Extract a minimal CodeReduce context snippet (`line +/- radius`) from disk."""
    if not rel_file or line <= 0:
        return []
    target = Path(root).resolve() / rel_file
    if not target.is_file():
        return []
    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    start = max(1, line - radius)
    end = min(len(lines), line + radius)
    return [
        {"line": ln, "text": lines[ln - 1], "focus": ln == line}
        for ln in range(start, end + 1)
    ]


def build_agent_plan(
    root: Path | str,
    findings: list[dict[str, Any]],
    *,
    max_items: int = 25,
) -> dict[str, Any]:
    """Build Persona-3 machine-actionable fix plan grouped by file with minimal code slices."""
    root_path = Path(root).resolve()
    by_file: dict[str, list[dict[str, Any]]] = {}
    for item in findings[:max_items]:
        fp = str(item.get("file") or ".")
        ln = int(item.get("line") or 0)
        by_file.setdefault(fp, []).append({
            "line": ln,
            "severity": item.get("severity"),
            "category": item.get("category"),
            "rule_id": item.get("rule_id") or "",
            "cwe": item.get("cwe") or "",
            "owasp": item.get("owasp") or "",
            "message": item.get("message") or "",
            "remediation": item.get("remediation") or "",
            "snippet": extract_code_snippet(root_path, fp, ln, radius=3),
        })
    batches = [
        {
            "file": fp,
            "finding_count": len(items),
            "verify_command": f"repo-guard quality --no-security {fp}",
            "findings": items,
        }
        for fp, items in by_file.items()
    ]
    return {
        "schema": "repo-guard.agent-plan.v1",
        "tool_version": get_tool_version(),
        "project": root_path.name,
        "total_findings": len(findings),
        "batches": batches,
    }


# ---------------------------------------------------------------------------
# Native Zero-Dependency MCP JSON-RPC 2.0 Server (Stdio & Streamable HTTP)
# ---------------------------------------------------------------------------

_MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "rg_analyze_project",
        "description": (
            "Run a complete repo-guard quality, security (OWASP/CWE SAST + BPE secrets), "
            "AI/MCP guard, git forensics, and SBOM/OSV/KEV/EPSS analysis on a local project directory. "
            "Optionally writes HTML, CycloneDX/EU-CRA SBOM, and OpenVEX artifacts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or workspace-relative project directory path."},
                "include_sca": {"type": "boolean", "description": "Query live OSV.dev + KEV/EPSS advisories (default true)."},
                "include_security": {"type": "boolean", "description": "Also invoke external Semgrep CLI if installed (default false)."},
                "include_ai_guard": {"type": "boolean", "description": "Run AI rules, Unicode, MCP & CI/CD checks (default true)."},
                "scan_history": {"type": "boolean", "description": "Scan git commit history for leaked secrets (default false)."},
                "threshold": {"type": "number", "description": "Minimum passing score threshold (default 70)."},
                "html_output": {"type": "string", "description": "Optional file path to write the interactive HTML dashboard."},
                "sbom_output": {"type": "string", "description": "Optional file path to write CycloneDX 1.6 SBOM JSON."},
                "sbom_profile": {"type": "string", "enum": ["standard", "eu-cra"], "description": "CycloneDX profile (default standard)."},
                "vex_output": {"type": "string", "description": "Optional file path to write OpenVEX 0.2.0 JSON."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_list_projects",
        "description": "Discover analyzable code projects in a workspace directory with detected ecosystems and paths.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace": {"type": "string", "description": "Workspace directory to scan (defaults to server workspace)."},
            },
        },
    },
    {
        "name": "rg_check_diff",
        "description": "Run fast incremental quality, security, secret, and Unicode checks on a file or directory.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "File or directory path to inspect."}},
            "required": ["path"],
        },
    },
    {
        "name": "rg_verify_package",
        "description": "Verify a PyPI, npm, or crates.io package against slopsquatting, hallucinations, and 30-day release-age cooldowns before installing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ecosystem": {"type": "string", "enum": ["PyPI", "npm", "crates.io"]},
                "name": {"type": "string"},
                "live": {"type": "boolean", "description": "Query live public registry for existence and 30-day age cooldown (default true)."},
                "cooldown_days": {"type": "integer", "description": "Minimum package age in days before warning (default 30)."},
            },
            "required": ["ecosystem", "name"],
        },
    },
    {
        "name": "rg_hotspot_context",
        "description": "Return git-churn hotspot risk, bus factor, and temporal change-coupled files before editing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "file": {"type": "string", "description": "Optional relative file path."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_audit_mcp",
        "description": "Audit MCP configs, SHA-256 pin drift, repo hooks, and supply-chain malware indicators.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Repository root path."}},
            "required": ["path"],
        },
    },
    {
        "name": "rg_generate_sbom",
        "description": "Generate CycloneDX 1.6 (standard or EU CRA BSI), SPDX 2.3, or OpenVEX 0.2.0 for a project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project directory path."},
                "format": {"type": "string", "enum": ["cyclonedx", "spdx", "openvex"], "description": "Output format (default cyclonedx)."},
                "profile": {"type": "string", "enum": ["standard", "eu-cra"], "description": "CycloneDX profile (default standard)."},
                "include_sca": {"type": "boolean", "description": "Check OSV/KEV/EPSS vulnerabilities (default true)."},
                "output_path": {"type": "string", "description": "Optional file path to write the generated document."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_fix_plan",
        "description": "Return CodeReduce minimal-context remediation slices and verification commands for a file or project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root or file path."},
                "max_items": {"type": "integer", "description": "Maximum findings to include (default 25)."},
            },
            "required": ["path"],
        },
    },
]


def _resolve_target_path(raw_path: Any, default_root: Path) -> Path:
    """Resolve an absolute or default-root-relative path cleanly."""
    if not raw_path:
        return default_root.resolve()
    cand = Path(str(raw_path)).expanduser()
    if not cand.is_absolute():
        cand = default_root / cand
    return cand.resolve()


def _mcp_analyze_project(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Execute full project analysis for `rg_analyze_project`."""
    import dashboard_server as ds

    target = _resolve_target_path(args.get("path"), default_root)
    if not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    res = ds.run_full_analysis(
        target,
        include_sca=bool(args.get("include_sca", True)),
        include_security=bool(args.get("include_security", False)),
        include_ai_guard=bool(args.get("include_ai_guard", True)),
        scan_history=bool(args.get("scan_history", False)),
        threshold=float(args.get("threshold", 70.0)),
        html_output=args.get("html_output"),
        sbom_output=args.get("sbom_output"),
        sbom_profile=str(args.get("sbom_profile") or "standard"),
        vex_output=args.get("vex_output"),
    )
    sbom_sum = res.get("sbom_summary") or {}
    return {
        "project_name": res["project_name"],
        "project_path": res["project_path"],
        "passed": res["passed"],
        "scores": res["scores"],
        "gate": res["gate"],
        "metrics": res["metrics"],
        "severity_counts": res["severity_counts"],
        "total_findings": res["total_findings"],
        "sbom_overview": {
            "components": len(sbom_sum.get("components") or []),
            "vulnerabilities": len(sbom_sum.get("vulnerabilities") or []),
            "quality": sbom_sum.get("quality") or {},
        },
        "top_findings": [
            {
                "severity": f.get("severity"),
                "category": f.get("category"),
                "file": f.get("file"),
                "line": f.get("line"),
                "cwe": f.get("cwe", ""),
                "message": f.get("message", ""),
                "remediation": f.get("remediation", ""),
            }
            for f in (res.get("findings") or [])[:30]
        ],
        "artifacts": res.get("artifacts") or {},
        "duration_ms": res["duration_ms"],
    }


def _mcp_generate_sbom(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Generate CycloneDX 1.6, SPDX 2.3, or OpenVEX 0.2.0 for `rg_generate_sbom`."""
    import reachability as _reach
    import reporters as _rep
    import sbom as _sbom
    import sca as _sca
    import vex as _vex

    target = _resolve_target_path(args.get("path"), default_root)
    if not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    fmt = str(args.get("format") or "cyclonedx").lower()
    profile = str(args.get("profile") or "standard").lower()
    include_sca = bool(args.get("include_sca", True))
    inv = _sbom.collect_inventory(target)
    vulns = (_sca.scan(target).get("vulnerable") or []) if include_sca else []
    summary = inv.to_summary_dict(vulns)
    _reach.enrich_sbom_and_vulns(target, summary, allow_network=include_sca)
    enriched_vulns = summary.get("vulnerabilities") or []

    if fmt == "spdx":
        doc: dict[str, Any] = _sbom.build_spdx(inv)
    elif fmt == "openvex":
        digest = _vex.lockfile_digest(target, inv.lockfiles)
        doc = _vex.build_openvex(inv.project_name, enriched_vulns, artifact_digest=digest)
    else:
        doc = _sbom.build_cyclonedx(inv, vulnerabilities=enriched_vulns, profile=profile)

    written = None
    if args.get("output_path"):
        out_p = _rep.write_report_file(str(args["output_path"]), json.dumps(doc, indent=2) + "\n")
        written = str(out_p)
    return {
        "project_name": inv.project_name,
        "format": fmt,
        "profile": profile,
        "components_count": len(inv.components),
        "vulnerabilities_count": len(enriched_vulns),
        "quality": summary.get("quality") or {},
        "written_path": written,
        "document": doc if not written else None,
    }


def handle_mcp_tool_call(name: str, args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Execute one MCP tool call locally and return JSON-serializable structured result."""
    if name == "rg_analyze_project":
        return _mcp_analyze_project(args, default_root)
    if name == "rg_list_projects":
        import dashboard_server as ds
        ws = _resolve_target_path(args.get("workspace"), default_root)
        return {"workspace": str(ws), "projects": ds.discover_projects(ws)}
    if name == "rg_verify_package":
        import slopsquat_guard
        eco, pkg = str(args.get("ecosystem") or "PyPI"), str(args.get("name") or "")
        live = bool(args.get("live", True))
        cooldown = int(args.get("cooldown_days") or 30)
        return slopsquat_guard.verify_package(eco, pkg, allow_network=live, cooldown_days=cooldown)
    if name == "rg_generate_sbom":
        return _mcp_generate_sbom(args, default_root)

    target = _resolve_target_path(args.get("path"), default_root)
    if not target.exists():
        return {"error": f"Path does not exist: {target}"}
    if name == "rg_audit_mcp":
        import mcp_guard
        return mcp_guard.analyze_mcp_and_supply_chain(target)
    if name == "rg_hotspot_context":
        import git_forensics
        rep = git_forensics.analyze_git_forensics(target)
        req_file = str(args.get("file") or "")
        if req_file:
            rep["hotspots"] = [h for h in rep["hotspots"] if h["file"] == req_file]
            rep["change_coupling"] = [c for c in rep["change_coupling"] if req_file in (c["file_a"], c["file_b"])]
        return rep
    if name in ("rg_check_diff", "rg_fix_plan"):
        if target.is_dir():
            import dashboard_server as ds
            res = ds.run_full_analysis(target, include_sca=False, include_security=False)
            findings = res.get("findings") or []
            if name == "rg_fix_plan":
                return build_agent_plan(target, findings, max_items=int(args.get("max_items") or 25))
            return {"blocked": not res["passed"], "scores": res["scores"], "total_findings": len(findings), "findings": findings[:50]}
        rc, _, out = evaluate_post_tool({"file_path": str(target)}, default_root)
        findings = out.get("findings") or []
        if name == "rg_fix_plan":
            return build_agent_plan(target.parent, findings, max_items=int(args.get("max_items") or 25))
        return {"blocked": rc == 2, "findings": findings}
    return {"error": f"Unknown tool: {name}"}


def handle_mcp_request(req: dict[str, Any], default_root: Path) -> dict[str, Any] | None:
    """Process one MCP JSON-RPC 2.0 request object and return a response dict (or None for notifications)."""
    method = str(req.get("method") or "")
    req_id = req.get("id")
    if method.startswith("notifications/") or req_id is None:
        return None
    if method == "initialize":
        params = req.get("params") or {}
        proto = str(params.get("protocolVersion") or "2025-03-26")
        result: Any = {
            "protocolVersion": proto,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "repo-guard", "version": get_tool_version()},
            "instructions": (
                "Use rg_list_projects to discover repositories, rg_analyze_project for full quality/security/SBOM "
                "audits, rg_check_diff after edits, rg_verify_package before installing packages, and rg_fix_plan "
                "to get minimal-context remediation slices."
            ),
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": _MCP_TOOLS}
    elif method == "resources/list":
        result = {"resources": []}
    elif method == "prompts/list":
        result = {"prompts": []}
    elif method == "tools/call":
        params = req.get("params") or {}
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments") or {}
        try:
            # Never allow accidental stdout prints inside analyzers to corrupt MCP stdio framing.
            with contextlib.redirect_stdout(sys.stderr):
                tool_res = handle_mcp_tool_call(tool_name, tool_args, default_root)
            is_err = isinstance(tool_res, dict) and bool(tool_res.get("error"))
            result = {
                "content": [{"type": "text", "text": json.dumps(tool_res, indent=2, default=str)}],
                "isError": is_err,
            }
        except Exception as exc:
            result = {
                "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                "isError": True,
            }
    else:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def run_mcp_stdio(root: Path | str = ".") -> int:
    """Run the newline-delimited JSON-RPC 2.0 MCP stdio loop until EOF."""
    default_root = Path(root).resolve()
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(req, dict):
            resp = handle_mcp_request(req, default_root)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
    return 0


def cmd_hook(argv: list[str]) -> int:
    """CLI handler for `repo-guard hook pre-tool|post-tool`."""
    parser = argparse.ArgumentParser(prog="repo-guard hook")
    parser.add_argument("phase", choices=["pre-tool", "post-tool"])
    parser.add_argument("--dir", dest="dir_path", default=".")
    args = parser.parse_args(argv)
    import config as _cfg
    root = Path(args.dir_path).resolve()
    cfg = _cfg.load(root)
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else "{}"
    try:
        payload = json.loads(raw or "{}")
    except json.JSONDecodeError:
        payload = {}
    fn = evaluate_pre_tool if args.phase == "pre-tool" else evaluate_post_tool
    rc, err_msg, out = fn(payload, root, cfg)
    if err_msg:
        sys.stderr.write(err_msg + "\n")
    if out.get("additionalContext"):
        sys.stdout.write(json.dumps({"additionalContext": out["additionalContext"]}) + "\n")
    return rc


def cmd_install_hooks(argv: list[str]) -> int:
    """CLI handler for `repo-guard install-hooks [path] --target claude|cursor|codex`."""
    parser = argparse.ArgumentParser(prog="repo-guard install-hooks")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--target", choices=["claude", "cursor", "codex"], default="claude")
    args = parser.parse_args(argv)
    written = install_hooks(Path(args.path), target=args.target)
    print(f"Installed repo-guard {args.target} PreToolUse/PostToolUse hooks: {written}")
    return 0


def cmd_install_mcp(argv: list[str]) -> int:
    """CLI handler for `repo-guard install-mcp --target antigravity|claude|cursor|codex|all`."""
    parser = argparse.ArgumentParser(prog="repo-guard install-mcp")
    parser.add_argument("path", nargs="?", default=".", help="Project root for project-scoped configs")
    parser.add_argument(
        "--target", choices=["antigravity", "claude", "cursor", "codex", "all"], default="antigravity",
        help="Agent client to register repo-guard MCP server for (default: antigravity)",
    )
    parser.add_argument("--workspace", default=None, help="Default workspace directory passed to mcp-serve")
    args = parser.parse_args(argv)
    targets = ["antigravity", "claude", "cursor", "codex"] if args.target == "all" else [args.target]
    for tgt in targets:
        written = install_mcp_config(tgt, project_root=args.path, workspace=args.workspace)
        print(f"Registered repo-guard MCP server for {tgt}: {written}")
    return 0
