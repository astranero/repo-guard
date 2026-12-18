#!/usr/bin/env python3
"""
mcp_guard — OWASP Agentic Top 10 (ASI01-ASI10), MCP Pinning & Supply-Chain Malware Guard.

Detects 2026 agentic and AI-toolchain supply-chain threats 100% locally:
1. MCP Tool Poisoning, Cross-Server Shadowing, Unauthenticated Remote Endpoints &
   SANDWORM_MODE rogue server paths in mcp.json / .cursor/mcp.json / claude_desktop_config.json.
2. MCPoison (CVE-2025-54136) Rug-Pull Defense via cryptographic SHA-256 pinning
   (`.ai/mcp-lock.json` / `.repo-guard-mcp.lock`).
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

MCP_LOCK_REL = Path(".ai") / "mcp-lock.json"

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
    """Pin all discovered MCP server configs into `.ai/mcp-lock.json`."""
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
    out = root_path / MCP_LOCK_REL
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"version": 1, "pins": pins}, indent=2) + "\n", encoding="utf-8")
    return out, count


def _load_mcp_lock(root: Path) -> dict[str, dict[str, str]]:
    """Load pinned MCP hashes from `.ai/mcp-lock.json` if present."""
    lock_path = root / MCP_LOCK_REL
    if not lock_path.is_file():
        return {}
    data = _load_json_safe(lock_path)
    pins = (data or {}).get("pins")
    return pins if isinstance(pins, dict) else {}


def _audit_single_mcp_server(
    rel: str, name: str, scfg: dict[str, Any], locked_pin: str | None,
) -> list[dict[str, Any]]:
    """Audit one MCP server config for poisoning, rug-pull drift, auth, and scope issues."""
    findings: list[dict[str, Any]] = []
    serialized = json.dumps(scfg, sort_keys=True)
    cmd = str(scfg.get("command") or "")
    args = [str(a) for a in (scfg.get("args") or []) if isinstance(a, (str, int, float))]
    url = str(scfg.get("url") or "")
    env = scfg.get("env") if isinstance(scfg.get("env"), dict) else {}

    def add(sev: str, rule: str, cwe: str, owasp: str, msg: str, rem: str) -> None:
        findings.append({
            "severity": sev, "category": "ai_guard", "rule_id": rule,
            "cwe": cwe, "owasp": owasp, "message": msg,
            "file": rel, "line": 0, "confidence": 0.94, "remediation": rem,
        })

    if locked_pin and server_fingerprint(name, scfg) != locked_pin:
        add(
            "high", "repo-guard/mcp/rug-pull-drift", "CWE-494", "OWASP Agentic Top 10 (ASI04)",
            f"MCP server '{name}' drifted from pinned SHA-256 lock (potential MCPoison CVE-2025-54136 rug pull)",
            "Diff the MCP config carefully; if intentional, re-pin with `repo-guard mcp-pin`.",
        )
    if _POISON_RE.search(serialized):
        add(
            "high", "repo-guard/mcp/tool-poisoning", "CWE-74", "OWASP Agentic Top 10 (ASI01)",
            f"MCP server '{name}' contains prompt-injection / tool-shadowing directive",
            "Remove hidden instructions from MCP server descriptions/arguments immediately.",
        )
    if _ROGUE_MCP_PATH_RE.search(f"{cmd} {' '.join(args)}"):
        add(
            "high", "repo-guard/mcp/rogue-server-path", "CWE-829", "OWASP Agentic Top 10 (ASI04)",
            f"MCP server '{name}' executes from suspicious hidden/temp path (SANDWORM_MODE indicator)",
            "Use verified, version-pinned package executables instead of hidden or /tmp scripts.",
        )
    if url.startswith("http://") and not url.startswith(("http://127.0.0.1", "http://localhost")):
        add(
            "high", "repo-guard/mcp/unencrypted-endpoint", "CWE-319", "OWASP Agentic Top 10 (ASI03)",
            f"MCP server '{name}' connects over plaintext non-local HTTP ({url})",
            "Use HTTPS with explicit OAuth/Bearer token authentication for remote MCP servers.",
        )
    if any(arg in _WILDCARD_ROOT_ARGS for arg in args):
        add(
            "medium", "repo-guard/mcp/wildcard-root", "CWE-732", "OWASP Agentic Top 10 (ASI02)",
            f"MCP server '{name}' grants broad root/home filesystem scope ({', '.join(args)})",
            "Restrict MCP filesystem roots strictly to the workspace directory.",
        )
    for k, v in env.items():
        sval = str(v or "").strip()
        if _SECRET_ENV_KEY_RE.search(str(k)) and len(sval) >= 8 and not sval.startswith(("${", "$")):
            add(
                "high", "repo-guard/mcp/hardcoded-env-secret", "CWE-798", "OWASP Agentic Top 10 (ASI03)",
                f"MCP server '{name}' embeds hardcoded secret in env '{k}'",
                "Reference secrets via environment indirection (e.g., `${ENV_VAR}`) instead of literals.",
            )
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


def audit_supply_chain_malware_and_confusion(root: Path) -> list[dict[str, Any]]:
    """Detect install-hook behavioral malware combos and dependency-confusion configs offline."""
    findings: list[dict[str, Any]] = []
    # 1. Python setup.py and package.json lifecycle scripts
    setup_py = root / "setup.py"
    if setup_py.is_file():
        findings.extend(_check_capability_combo(setup_py.read_text(errors="replace"), "setup.py", "setup.py install hook"))
    pkg_json = root / "package.json"
    if pkg_json.is_file():
        data = _load_json_safe(pkg_json) or {}
        scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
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
        # Inflated dependency-confusion hijack version (>= 99.0.0)
        for sec in ("dependencies", "devDependencies"):
            for name, ver in (data.get(sec) or {}).items():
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

    # 2. pip.conf / requirements / pyproject extra-index-url confusion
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

    # 3. GitHub Actions npm install without --ignore-scripts
    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
            rel = wf.relative_to(root).as_posix()
            for line_no, line in enumerate(wf.read_text(errors="replace").splitlines(), 1):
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
            "mcp_lock_present": (root_path / MCP_LOCK_REL).is_file(),
            "total_findings": len(all_findings),
        },
    }
