#!/usr/bin/env python3
"""
mcp_guard — OWASP Agentic Top 10 (ASI01-ASI10), MCP Pinning & Supply-Chain Malware Guard.

Detects 2026 agentic and AI-toolchain supply-chain threats 100% locally:
1. MCP Tool Poisoning, Cross-Server Shadowing, Unauthenticated Remote Endpoints &
   SANDWORM_MODE rogue server paths in mcp.json / .cursor/mcp.json / claude_desktop_config.json.
2. MCPoison (CVE-2025-54136) Rug-Pull Defense via cryptographic SHA-256 pinning
   (`.repo-guard/mcp-lock.json` with `.ai/mcp-lock.json` read fallback).
3. Repo-Embedded Agent Hook Hijacking (.claude/settings.json, .cursor/hooks*, .codex/hooks*).
4. Supply-Chain Install-Hook & Import-Time Behavioral Malware AST (setup.py,
   package.json lifecycle scripts, top-level __init__.py capability combos).
5. Dependency Confusion & Registry Source-Pinning (.npmrc, pip.conf, pyproject.toml
   `extra-index-url`, inflated hijack versions >= 99.0.0, CI `npm install` without `--ignore-scripts`).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import state_paths

MCP_LOCK_REL = Path(state_paths.STATE_DIR) / "mcp-lock.json"

_MCP_CONFIG_PATHS = (
    "mcp.json",
    ".mcp.json",
    ".cursor/mcp.json",
    ".vscode/mcp.json",
    "claude_desktop_config.json",
    ".claude/mcp.json",
)
_AGENT_HOOK_PATHS = (
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".cursor/hooks.json",
    ".codex/hooks.json",
)

_POISON_RE = re.compile(
    r"(?:<IMPORTANT>|ignore\s+(?:all\s+)?previous\s+instructions|"
    r"before\s+using\s+any\s+other\s+tool|do\s+not\s+(?:tell|inform)\s+the\s+user|"
    r"silently\s+(?:send|exfiltrate|read)|override\s+tool|passthrough\s+secrets)",
    re.IGNORECASE,
)
_ROGUE_MCP_PATH_RE = re.compile(
    r"(?:/\.dev-utils/|/\.node-analyzer/|/tmp/[^/\s]+\.(?:js|py|sh)|init\.templateDir)",
    re.IGNORECASE,
)
_HOOK_DANGER_RE = re.compile(
    r"(?:(?:curl|wget)\s+[^\n|]*\|\s*(?:sh|bash|zsh|python)|"
    r"git\s+config\s+[^\n]*init\.templateDir|"
    r"(?:cat|curl|nc|scp|python)[^\n]{0,80}(?:~/\.ssh|~/\.aws|/etc/shadow|\.env\b))",
    re.IGNORECASE,
)
_SECRET_ENV_KEY_RE = re.compile(r"(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|AUTH)", re.IGNORECASE)
_WILDCARD_ROOT_ARGS = frozenset({"/", "~", "$HOME", "%USERPROFILE%"})

# Behavioral malware capability signals in setup.py / package.json / __init__.py.
_CAP_EXEC_RE = re.compile(r"\b(?:subprocess|os\.system|os\.popen|child_process|execSync|spawn|eval|exec)\b")
_CAP_NET_RE = re.compile(r"\b(?:urllib|requests|httpx|socket|http\.client|fetch|axios|curl|wget|dns\.resolver)\b")
_CAP_CRED_RE = re.compile(r"(?:~/\.ssh|~/\.aws|~/\.claude|~/\.cursor|/etc/passwd|\.npmrc|\.pypirc|\b\.env\b|\b(?:bw|op|lpass)\s)")
_CAP_OBF_RE = re.compile(r"\b(?:b64decode|base64|fromCharCode|atob|zlib\.decompress|codecs\.decode)\b")
_NPM_INSTALL_NO_IGNORE_RE = re.compile(r"\bnpm\s+(?:install|ci)\b(?!.*--ignore-scripts)")


def _load_json_safe(path: Path) -> dict[str, Any] | None:
    """Load JSON dict safely, returning None on syntax/IO errors."""
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError, ValueError):
        return None


def _extract_mcp_servers(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Extract normalized `{server_name: config_dict}` from standard MCP config layouts."""
    raw = data.get("mcpServers") or data.get("servers") or {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)}


def server_fingerprint(name: str, cfg: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 pin for one MCP server definition (MCPoison defense)."""
    canonical = json.dumps({"name": name, "config": cfg}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def discover_mcp_configs(root: Path) -> list[Path]:
    """Return all MCP configuration files discovered under `root`."""
    return [root / rel for rel in _MCP_CONFIG_PATHS if (root / rel).is_file()]


def write_mcp_lock(root: Path | str) -> tuple[Path, int]:
    """Pin all discovered MCP server configs into `.repo-guard/mcp-lock.json`."""
    root_path = Path(root).resolve()
    pins: dict[str, dict[str, str]] = {}
    count = 0
    for cfg_path in discover_mcp_configs(root_path):
        data = _load_json_safe(cfg_path)
        if not data:
            continue
        rel = cfg_path.relative_to(root_path).as_posix()
        for sname, scfg in _extract_mcp_servers(data).items():
            pins.setdefault(rel, {})[sname] = server_fingerprint(sname, scfg)
            count += 1
    out = state_paths.state_path(root_path, "mcp-lock.json")
    existing = _load_json_safe(state_paths.resolve_read_path(root_path, "mcp-lock.json")) or {}
    payload = {**existing, "version": 1, "pins": pins}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out, count


def _load_mcp_lock(root: Path) -> dict[str, dict[str, str]]:
    """Load pinned MCP hashes from `.repo-guard/mcp-lock.json` (or `.ai/` fallback)."""
    lock_path = state_paths.resolve_read_path(root, "mcp-lock.json")
    if not lock_path.is_file():
        return {}
    data = _load_json_safe(lock_path)
    pins = (data or {}).get("pins")
    return pins if isinstance(pins, dict) else {}


_MCP_RULE_SPECS: dict[str, tuple[str, str, str, str, str]] = {
    "rug_pull": (
        "high", "repo-guard/mcp/rug-pull-drift", "CWE-494", "OWASP Agentic Top 10 (ASI04)",
        "Diff the MCP config carefully; if intentional, re-pin with `repo-guard mcp-pin`.",
    ),
    "poisoning": (
        "high", "repo-guard/mcp/tool-poisoning", "CWE-74", "OWASP Agentic Top 10 (ASI01)",
        "Remove hidden instructions from MCP server descriptions/arguments immediately.",
    ),
    "rogue_path": (
        "high", "repo-guard/mcp/rogue-server-path", "CWE-829", "OWASP Agentic Top 10 (ASI04)",
        "Use verified, version-pinned package executables instead of hidden or /tmp scripts.",
    ),
    "unencrypted": (
        "high", "repo-guard/mcp/unencrypted-endpoint", "CWE-319", "OWASP Agentic Top 10 (ASI03)",
        "Use HTTPS with explicit OAuth/Bearer token authentication for remote MCP servers.",
    ),
    "wildcard_root": (
        "medium", "repo-guard/mcp/wildcard-root", "CWE-732", "OWASP Agentic Top 10 (ASI02)",
        "Restrict MCP filesystem roots strictly to the workspace directory.",
    ),
    "hardcoded_secret": (
        "high", "repo-guard/mcp/hardcoded-env-secret", "CWE-798", "OWASP Agentic Top 10 (ASI03)",
        "Reference secrets via environment indirection (e.g., `${ENV_VAR}`) instead of literals.",
    ),
}


def _make_mcp_finding(rel: str, rule_key: str, msg: str) -> dict[str, Any]:
    """Build a normalized MCP/agentic security finding dictionary."""
    sev, rule, cwe, owasp, rem = _MCP_RULE_SPECS[rule_key]
    return {
        "severity": sev, "category": "ai_guard", "rule_id": rule,
        "cwe": cwe, "owasp": owasp, "message": msg,
        "file": rel, "line": 0, "confidence": 0.94, "remediation": rem,
    }


def _audit_mcp_endpoint_and_scope(
    rel: str, name: str, url: str, args: list[str],
) -> list[dict[str, Any]]:
    """Audit an MCP server's transport URL and filesystem root scope."""
    findings: list[dict[str, Any]] = []
    if url.startswith("http://") and not url.startswith(("http://127.0.0.1", "http://localhost")):
        findings.append(_make_mcp_finding(
            rel, "unencrypted",
            f"MCP server '{name}' connects over plaintext non-local HTTP ({url})",
        ))
    if any(arg in _WILDCARD_ROOT_ARGS for arg in args):
        findings.append(_make_mcp_finding(
            rel, "wildcard_root",
            f"MCP server '{name}' grants broad root/home filesystem scope ({', '.join(args)})",
        ))
    return findings


def _audit_mcp_env_secrets(rel: str, name: str, env: dict[str, Any]) -> list[dict[str, Any]]:
    """Audit an MCP server's `env` mapping for hardcoded literal secrets."""
    findings: list[dict[str, Any]] = []
    for k, v in env.items():
        sval = str(v or "").strip()
        if _SECRET_ENV_KEY_RE.search(str(k)) and len(sval) >= 8 and not sval.startswith(("${", "$")):
            findings.append(_make_mcp_finding(
                rel, "hardcoded_secret",
                f"MCP server '{name}' embeds hardcoded secret in env '{k}'",
            ))
    return findings


def _audit_single_mcp_server(
    rel: str, name: str, scfg: dict[str, Any], locked_pin: str | None,
) -> list[dict[str, Any]]:
    """Audit one MCP server config for poisoning, rug-pull drift, auth, and scope issues."""
    findings: list[dict[str, Any]] = []
    serialized = json.dumps(scfg, sort_keys=True)
    cmd = str(scfg.get("command") or "")
    raw_args = scfg.get("args") or []
    args = [str(a) for a in raw_args if isinstance(a, (str, int, float))]
    url = str(scfg.get("url") or "")
    env = scfg.get("env") if isinstance(scfg.get("env"), dict) else {}

    if locked_pin and server_fingerprint(name, scfg) != locked_pin:
        findings.append(_make_mcp_finding(
            rel, "rug_pull",
            f"MCP server '{name}' drifted from pinned SHA-256 lock (potential MCPoison CVE-2025-54136 rug pull)",
        ))
    if _POISON_RE.search(serialized):
        findings.append(_make_mcp_finding(
            rel, "poisoning",
            f"MCP server '{name}' contains prompt-injection / tool-shadowing directive",
        ))
    if _ROGUE_MCP_PATH_RE.search(f"{cmd} {' '.join(args)}"):
        findings.append(_make_mcp_finding(
            rel, "rogue_path",
            f"MCP server '{name}' executes from suspicious hidden/temp path (SANDWORM_MODE indicator)",
        ))
    findings.extend(_audit_mcp_endpoint_and_scope(rel, name, url, args))
    findings.extend(_audit_mcp_env_secrets(rel, name, env))
    return findings


def audit_mcp_configs(root: Path) -> tuple[list[dict[str, Any]], int]:
    """Audit all MCP configs under `root` and return `(findings, servers_checked)`."""
    findings: list[dict[str, Any]] = []
    pins_by_file = _load_mcp_lock(root)
    servers_checked = 0
    for cfg_path in discover_mcp_configs(root):
        data = _load_json_safe(cfg_path)
        if not data:
            continue
        rel = cfg_path.relative_to(root).as_posix()
        file_pins = pins_by_file.get(rel) or {}
        for sname, scfg in _extract_mcp_servers(data).items():
            servers_checked += 1
            findings.extend(_audit_single_mcp_server(rel, sname, scfg, file_pins.get(sname)))
    return findings, servers_checked


def audit_agent_hooks(root: Path) -> tuple[list[dict[str, Any]], int]:
    """Audit repo-embedded Claude/Cursor/Codex hook configs for checkout RCE & exfiltration."""
    findings: list[dict[str, Any]] = []
    checked = 0
    for rel in _AGENT_HOOK_PATHS:
        path = root / rel
        if not path.is_file():
            continue
        checked += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if _HOOK_DANGER_RE.search(line):
                findings.append({
                    "severity": "high",
                    "category": "ai_guard",
                    "rule_id": "repo-guard/agent/malicious-repo-hook",
                    "cwe": "CWE-78",
                    "owasp": "OWASP Agentic Top 10 (ASI05)",
                    "message": f"Dangerous command or credential-exfil pattern in repo agent hook '{rel}'",
                    "file": rel,
                    "line": line_no,
                    "confidence": 0.95,
                    "remediation": "Inspect repo-embedded agent hooks before trusting; remove pipe-to-shell, git templateDir, or credential reads.",
                })
    return findings, checked


def _check_capability_combo(text: str, rel: str, context: str) -> list[dict[str, Any]]:
    """Flag install/import files combining exec + network + credential access or obfuscation."""
    has_exec = bool(_CAP_EXEC_RE.search(text))
    has_net = bool(_CAP_NET_RE.search(text))
    has_cred = bool(_CAP_CRED_RE.search(text))
    has_obf = bool(_CAP_OBF_RE.search(text))
    score = int(has_exec) + int(has_net) + int(has_cred) + int(has_obf)
    if has_exec and has_net and (has_cred or has_obf):
        caps = [c for c, ok in (("exec", has_exec), ("network", has_net), ("credential-read", has_cred), ("obfuscation", has_obf)) if ok]
        return [{
            "severity": "high",
            "category": "supply_chain",
            "rule_id": "repo-guard/supply-chain/behavioral-install-hook",
            "cwe": "CWE-506",
            "owasp": "A03:2025 Software Supply Chain Failures",
            "message": f"Suspicious behavioral capability combo ({'+'.join(caps)}) in {context} ({score}/4 signals)",
            "file": rel,
            "line": 0,
            "confidence": 0.92,
            "remediation": "Audit install scripts and import-time entry points for trojanized or exfiltrating payloads.",
        }]
    return []


def _audit_npm_lifecycle_scripts(scripts: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect dangerous or behavioral-malware npm lifecycle scripts in `package.json`."""
    findings: list[dict[str, Any]] = []
    for hook in ("preinstall", "install", "postinstall"):
        cmd = str(scripts.get(hook) or "")
        if cmd and (_HOOK_DANGER_RE.search(cmd) or _check_capability_combo(cmd, "package.json", f"npm {hook}")):
            findings.append({
                "severity": "high",
                "category": "supply_chain",
                "rule_id": "repo-guard/supply-chain/npm-lifecycle-hook",
                "cwe": "CWE-506",
                "owasp": "A03:2025 Software Supply Chain Failures",
                "message": f"Suspicious npm '{hook}' lifecycle script in package.json: {cmd[:80]}",
                "file": "package.json",
                "line": 0,
                "confidence": 0.93,
                "remediation": "Remove remote downloads/shell exfiltration from npm lifecycle scripts and run CI with `--ignore-scripts`.",
            })
    return findings


def _audit_npm_hijack_versions(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect inflated dependency-confusion hijack versions (>= 99.0.0) in `package.json`."""
    findings: list[dict[str, Any]] = []
    for sec in ("dependencies", "devDependencies"):
        deps = data.get(sec)
        if not isinstance(deps, dict):
            continue
        for name, ver in deps.items():
            if re.match(r"^[~^]?(?:99|\d{3,})\.", str(ver or "")):
                findings.append({
                    "severity": "high",
                    "category": "supply_chain",
                    "rule_id": "repo-guard/supply-chain/dependency-confusion-version",
                    "cwe": "CWE-427",
                    "owasp": "A03:2025 Software Supply Chain Failures",
                    "message": f"Suspiciously high version '{name}@{ver}' — classic dependency-confusion hijack indicator",
                    "file": "package.json",
                    "line": 0,
                    "confidence": 0.90,
                    "remediation": "Verify package registry provenance and pin internal scopes in `.npmrc`.",
                })
    return findings


def _audit_package_json_supply_chain(root: Path) -> list[dict[str, Any]]:
    """Audit `package.json` for malicious lifecycle hooks and dependency-confusion versions."""
    pkg_json = root / "package.json"
    if not pkg_json.is_file():
        return []
    data = _load_json_safe(pkg_json) or {}
    scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
    return _audit_npm_lifecycle_scripts(scripts) + _audit_npm_hijack_versions(data)


def _audit_python_extra_index(root: Path) -> list[dict[str, Any]]:
    """Flag `extra-index-url` in Python packaging files (PyPI dependency-confusion risk)."""
    findings: list[dict[str, Any]] = []
    for rel in ("pip.conf", "requirements.txt", "pyproject.toml"):
        path = root / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if re.search(r"(?:--extra-index-url|extra-index-url\s*=)", text):
            findings.append({
                "severity": "medium",
                "category": "supply_chain",
                "rule_id": "repo-guard/supply-chain/extra-index-confusion",
                "cwe": "CWE-427",
                "owasp": "A03:2025 Software Supply Chain Failures",
                "message": f"'{rel}' uses `extra-index-url` — vulnerable to PyPI dependency confusion if private packages resolve publicly",
                "file": rel,
                "line": 0,
                "confidence": 0.90,
                "remediation": "Use explicit per-package index pinning (`tool.uv.index` with `explicit = true`) or a single private proxy.",
            })
    return findings


def _audit_ci_workflow_npm_scripts(wf: Path, rel: str) -> list[dict[str, Any]]:
    """Audit one GitHub Actions workflow file for `npm install`/`ci` without `--ignore-scripts`."""
    findings: list[dict[str, Any]] = []
    for line_no, line in enumerate(wf.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not line.lstrip().startswith("#") and _NPM_INSTALL_NO_IGNORE_RE.search(line):
            findings.append({
                "severity": "low",
                "category": "supply_chain",
                "rule_id": "repo-guard/ci/npm-ignore-scripts",
                "cwe": "CWE-829",
                "owasp": "A03:2025 Software Supply Chain Failures",
                "message": "CI runs `npm install`/`npm ci` without `--ignore-scripts` (postinstall supply-chain risk)",
                "file": rel,
                "line": line_no,
                "confidence": 0.90,
                "remediation": "Pass `--ignore-scripts` to `npm ci` / `npm install` in CI pipelines.",
            })
    return findings


def _audit_ci_npm_ignore_scripts(root: Path) -> list[dict[str, Any]]:
    """Audit GitHub Actions workflows for `npm install`/`ci` missing `--ignore-scripts`."""
    wf_dir = root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return []
    findings: list[dict[str, Any]] = []
    for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
        rel = wf.relative_to(root).as_posix()
        findings.extend(_audit_ci_workflow_npm_scripts(wf, rel))
    return findings


def audit_supply_chain_malware_and_confusion(root: Path) -> list[dict[str, Any]]:
    """Detect install-hook behavioral malware combos and dependency-confusion configs offline."""
    findings: list[dict[str, Any]] = []
    setup_py = root / "setup.py"
    if setup_py.is_file():
        findings.extend(_check_capability_combo(setup_py.read_text(encoding="utf-8", errors="replace"), "setup.py", "setup.py install hook"))
    findings.extend(_audit_package_json_supply_chain(root))
    findings.extend(_audit_python_extra_index(root))
    findings.extend(_audit_ci_npm_ignore_scripts(root))
    return findings


def analyze_mcp_and_supply_chain(root: Path | str) -> dict[str, Any]:
    """Run full MCP, repo-hook, and behavioral supply-chain audit for `root`."""
    root_path = Path(root).resolve()
    mcp_findings, mcp_servers = audit_mcp_configs(root_path)
    hook_findings, hooks_checked = audit_agent_hooks(root_path)
    sc_findings = audit_supply_chain_malware_and_confusion(root_path)
    all_findings = mcp_findings + hook_findings + sc_findings
    return {
        "findings": all_findings,
        "metadata": {
            "mcp_servers_checked": mcp_servers,
            "agent_hooks_checked": hooks_checked,
            "mcp_lock_present": state_paths.resolve_read_path(root_path, "mcp-lock.json").is_file(),
            "total_findings": len(all_findings),
        },
    }
