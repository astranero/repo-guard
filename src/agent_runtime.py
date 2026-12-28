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
   re-exported from `agent_mcp_tools`.
4. Persona-3 Machine-Actionable Fix Plan (`build_agent_plan`) with minimal code slices.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import logging
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from agent_mcp_tools import (
    MCP_TOOL_HANDLERS,
    MCP_TOOLS,
    handle_mcp_request,
    handle_mcp_tool_call,
    run_mcp_stdio,
)
from context_scaffold import collect_jit_context_hints
from sarif_reporter import get_tool_version

_LOGGER = logging.getLogger(__name__)

# Facade aliases preserved for Workbench HTTP MCP and test callers.
_MCP_TOOLS = MCP_TOOLS
_MCP_TOOL_HANDLERS = MCP_TOOL_HANDLERS

__all__ = [
    "MCP_TOOLS",
    "MCP_TOOL_HANDLERS",
    "_MCP_TOOLS",
    "_MCP_TOOL_HANDLERS",
    "_format_post_tool_blockers",
    "_resolve_mcp_command",
    "VALID_HOOK_MODES",
    "build_agent_plan",
    "cmd_hook",
    "cmd_install_hooks",
    "cmd_install_mcp",
    "collect_jit_context_hints",
    "detect_agent_os_hooks",
    "evaluate_post_tool",
    "evaluate_pre_tool",
    "extract_code_snippet",
    "handle_mcp_request",
    "handle_mcp_tool_call",
    "install_hooks",
    "install_mcp_config",
    "resolve_hook_mode",
    "run_mcp_stdio",
]

VALID_HOOK_MODES = frozenset({"auto", "engine", "standalone"})
_HOOK_CONFIG_RELS: dict[str, Path] = {
    "claude": Path(".claude") / "settings.json",
    "cursor": Path(".cursor") / "hooks.json",
    "codex": Path(".codex") / "hooks.json",
}
_AGENT_OS_HOOK_MARKERS = ("agent-os hook", "agent_os.hook", "run_hook.py", "agent-os-guardrails")

_STANDALONE_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Destructive home/root wipe", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(?:/\*?(?:\s|$)|~(?:/\*?|\s|$)|\$HOME(?:/\*?|\s|$))")),
    ("Pipe remote script directly to shell", re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sh|bash|zsh|python3?)\b", re.IGNORECASE)),
)
_ENGINE_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Git init.templateDir persistence tampering", re.compile(r"\bgit\s+config\b[^\n]*init\.templateDir\b", re.IGNORECASE)),
    (
        "Credential/secret exfiltration over network",
        re.compile(r"\b(?:curl|wget|nc|scp)\b[^\n]{0,120}(?:~/\.ssh|~/\.aws|/etc/shadow|\b\.env\b|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,})", re.IGNORECASE),
    ),
)
_DANGEROUS_SHELL_PATTERNS = _STANDALONE_SHELL_PATTERNS + _ENGINE_SHELL_PATTERNS
_STMT_SPLIT_RE = re.compile(r"\s*(?:&&|\|\||;|\n)\s*")
_ENV_PREFIX_RE = re.compile(r"^(?:(?:[A-Za-z_][A-Za-z0-9_]*=\S+|sudo)\s+)*")
_PKG_INSTALL_RE = re.compile(
    r"^(?:(?:python3?\s+-m\s+)?(pip3?\s+install|uv\s+(?:pip\s+install|add))|(?:npm|pnpm)\s+(?:install|i|add))\s+(.+)"
)
_FLAG_WITH_VALUE = frozenset({"-r", "--requirement", "-c", "--constraint", "-e", "--editable", "-t", "--target", "--prefix"})


def _extract_command_and_path(payload: dict[str, Any]) -> tuple[str, str]:
    """Extract shell command or edited file path from Claude/Cursor/Codex hook JSON."""
    inp = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else payload
    cmd = str(inp.get("command") or inp.get("CommandLine") or inp.get("cmd") or "")
    fpath = str(inp.get("file_path") or inp.get("path") or inp.get("Path") or inp.get("target_file") or "")
    return cmd, fpath


def _parse_install_token(tok: str) -> str | None:
    """Parse one non-flag install argument token into a package name (supports `@scope/pkg`)."""
    if not tok or tok.startswith(("-", ".")):
        return None
    if tok.startswith("@"):
        parts = tok.split("/")
        if len(parts) != 2 or not parts[0][1:] or not parts[1] or ".." in tok:
            return None
        tail = re.split(r"[=<>~^!@\[]", parts[1], maxsplit=1)[0].strip("\"'")
        return f"{parts[0]}/{tail}" if tail else None
    if "/" in tok:
        return None
    return re.split(r"[=<>~^!@\[]", tok, maxsplit=1)[0].strip("\"'") or None


def _extract_install_packages(tail: str) -> list[str]:
    """Extract package names from an install argument tail, skipping flags and paths."""
    pkgs: list[str] = []
    skip_next = False
    for raw_tok in tail.split("|", 1)[0].split():
        tok = raw_tok.strip("\"'")
        if skip_next:
            skip_next = False
            continue
        if tok in _FLAG_WITH_VALUE:
            skip_next = True
            continue
        if pkg := _parse_install_token(tok):
            pkgs.append(pkg)
    return pkgs


def _check_install_packages(cmd: str) -> list[str]:
    """Inspect shell install commands for slopsquatting/typosquatting package names."""
    import slopsquat_guard

    live = os.environ.get("REPO_GUARD_LIVE_PKG_CHECK", "").strip().lower() in ("1", "true", "yes")
    blocks: list[str] = []
    for stmt in _STMT_SPLIT_RE.split(cmd):
        cleaned = _ENV_PREFIX_RE.sub("", stmt.strip())
        match = _PKG_INSTALL_RE.match(cleaned)
        if not match:
            continue
        eco = "PyPI" if match.group(1) else "npm"
        for pkg in _extract_install_packages(match.group(2)):
            res = slopsquat_guard.verify_package(eco, pkg, allow_network=live)
            if res["verdict"] == "block":
                detail = "; ".join(res.get("reasons") or []) or f"Blocked potential slopsquatting package '{pkg}'"
                blocks.append(f"Blocked package '{pkg}' ({eco}): {detail}")
    return blocks


def _file_mentions_agent_os(path: Path) -> bool:
    """Return True if a hook configuration file references Agent OS hooks."""
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return any(marker in text for marker in _AGENT_OS_HOOK_MARKERS)


def detect_agent_os_hooks(
    root: Path | str | None = None,
    *,
    harness: str = "auto",
    home: Path | None = None,
) -> bool:
    """Fast zero-subprocess check for co-installed Agent OS lifecycle hooks."""
    root_path = Path(root).resolve() if root is not None else None
    kind = (harness or "auto").strip().lower()
    if kind == "antigravity":
        eff_home = home or Path.home()
        if (eff_home / ".gemini" / "config" / "plugins" / "agent-os" / "hooks.json").is_file():
            return True
        return bool(root_path and (root_path / ".agents" / "hooks.json").is_file())
    rels = (_HOOK_CONFIG_RELS[kind],) if kind in _HOOK_CONFIG_RELS else tuple(_HOOK_CONFIG_RELS.values())
    bases = [b for b in (root_path, home) if b is not None]
    return any(_file_mentions_agent_os(base / rel) for base in bases for rel in rels)


def resolve_hook_mode(
    mode: str | None = None,
    *,
    root: Path | str | None = None,
    harness: str = "auto",
    home: Path | None = None,
) -> str:
    """Resolve effective hook mode (`engine` or `standalone`) from explicit arg, env, or detection."""
    raw = (mode or os.environ.get("REPO_GUARD_HOOK_MODE") or "auto").strip().lower()
    if raw == "engine":
        return "engine"
    if raw == "standalone":
        return "standalone"
    return "engine" if detect_agent_os_hooks(root, harness=harness, home=home) else "standalone"


def _check_pre_tool_command(cmd: str, *, mode: str = "standalone") -> list[str]:
    """Evaluate a shell command against dangerous patterns, secrets, and slopsquatting."""
    import security_rules

    patterns = _ENGINE_SHELL_PATTERNS if mode == "engine" else _DANGEROUS_SHELL_PATTERNS
    reasons: list[str] = []
    for label, pat in patterns:
        if pat.search(cmd):
            reasons.append(f"Blocked by repo-guard PreToolUse: {label}")
    if security_rules.scan_provider_secrets(cmd, "<shell-command>"):
        reasons.append("Blocked by repo-guard PreToolUse: live provider secret detected in shell command")
    reasons.extend(_check_install_packages(cmd))
    return reasons


def _check_protected_path(fpath: str, root: Path | str, protected: list[str]) -> list[str]:
    """Check whether `fpath` matches any configured `ai_guard.protected_paths` glob."""
    norm = fpath.replace("\\", "/")
    try:
        rel = Path(fpath).resolve().relative_to(Path(root).resolve()).as_posix()
    except (ValueError, OSError):
        rel = norm
    return [
        f"Blocked by repo-guard PreToolUse: '{rel}' matches protected path '{glob_pat}'"
        for glob_pat in protected
        if fnmatch.fnmatch(rel, glob_pat) or fnmatch.fnmatch(norm, glob_pat)
    ]


def evaluate_pre_tool(
    payload: dict[str, Any],
    root: Path | str,
    cfg: dict[str, Any] | None = None,
    *,
    mode: str | None = None,
    harness: str = "auto",
    home: Path | None = None,
) -> tuple[int, str, dict[str, Any]]:
    """Evaluate a `PreToolUse` payload (<50ms). Returns `(exit_code, stderr_msg, json_out)`."""
    import mcp_trust

    eff_mode = resolve_hook_mode(mode, root=root, harness=harness, home=home)
    cmd, fpath = _extract_command_and_path(payload)
    reasons: list[str] = []
    if cmd:
        reasons.extend(_check_pre_tool_command(cmd, mode=eff_mode))

    ai_cfg = (cfg or {}).get("ai_guard") or {}
    protected = ai_cfg.get("protected_paths") or []
    if fpath and protected:
        reasons.extend(_check_protected_path(fpath, root, protected))
    if fpath and not bool(ai_cfg.get("unlock_control_plane", False)):
        reasons.extend(mcp_trust.check_control_plane_write(fpath, root))

    if reasons:
        return 2, "\n".join(reasons), {"decision": "block", "reasons": reasons, "mode": eff_mode}
    return 0, "", {"decision": "allow", "mode": eff_mode}


def _resolve_post_tool_file(payload: dict[str, Any], root: Path | str) -> tuple[Path, str] | None:
    """Resolve the edited file from a `PostToolUse` payload, returning `(abs_path, rel_posix)`."""
    _, fpath = _extract_command_and_path(payload)
    if not fpath:
        return None
    root_path = Path(root).resolve()
    target = Path(fpath)
    if not target.is_absolute():
        target = root_path / target
    if not target.is_file():
        return None
    try:
        rel = target.resolve().relative_to(root_path).as_posix()
    except ValueError:
        rel = target.name
    return target, rel


def _collect_post_tool_findings(target: Path, rel: str) -> list[dict[str, Any]]:
    """Run fast local SAST, slop, and Unicode checks on one edited file and enrich findings."""
    import ai_guard
    import security_rules
    import slop_detector as sd

    detector = (
        sd.PythonSlopDetector(target.parent, {})
        if target.suffix == ".py"
        else sd.UniversalSlopDetector(target.parent)
    )
    findings: list[dict[str, Any]] = [f.to_dict() for f in detector.analyze_files([target]).findings]
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
        findings.extend(ai_guard.scan_unicode_threats(text, rel))
    except OSError as exc:
        _LOGGER.debug("Unicode threat scan skipped for %s: %s", rel, exc)
    return [security_rules.enrich_finding(f) for f in findings]


def _format_post_tool_blockers(rel: str, blockers: list[dict[str, Any]]) -> str:
    """Format blocking PostToolUse findings for stderr feedback to the agent."""
    lines = [f"[repo-guard PostToolUse BLOCKED] {len(blockers)} high-severity security finding(s) in {rel}:"]
    for b in blockers[:5]:
        tag = b.get("cwe") or b.get("category")
        lines.append(f"  - L{b.get('line', 0)} [{tag}]: {b.get('message')} | Fix: {b.get('remediation')}")
    return "\n".join(lines)


def evaluate_post_tool(
    payload: dict[str, Any], root: Path | str, cfg: dict[str, Any] | None = None,
) -> tuple[int, str, dict[str, Any]]:
    """Evaluate a `PostToolUse` file edit (<300ms). Blocks on high-severity security/AI threats."""
    import config as _cfg

    resolved = _resolve_post_tool_file(payload, root)
    if resolved is None:
        return 0, "", {"decision": "allow", "findings": []}
    target, rel = resolved
    root_path = Path(root).resolve()
    eff_cfg = cfg if cfg is not None else _cfg.load(root_path)
    enriched = _collect_post_tool_findings(target, rel)
    jit_hints = collect_jit_context_hints(target, root_path, eff_cfg)
    blockers = [
        f for f in enriched
        if f.get("severity") == "high" and f.get("category") in ("security", "ai_guard", "supply_chain")
    ]
    if blockers:
        return 2, _format_post_tool_blockers(rel, blockers), {
            "decision": "block", "findings": blockers, "jit_hints": jit_hints,
        }
    if enriched or jit_hints:
        parts = [f"repo-guard advisory on {rel}: {len(enriched)} non-blocking finding(s)."] if enriched else []
        parts.extend(jit_hints)
        return 0, "", {
            "decision": "allow",
            "additionalContext": "\n".join(parts),
            "findings": enriched[:10],
            "jit_hints": jit_hints,
        }
    return 0, "", {"decision": "allow", "findings": []}


def _load_json_dict(path: Path) -> dict[str, Any]:
    """Read an existing JSON object from `path`, returning `{}` on absence or parse failure."""
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError) as exc:
        _LOGGER.debug("Ignoring unreadable JSON config %s: %s", path, exc)
        return {}


def install_hooks(
    root: Path | str,
    target: str = "claude",
    *,
    mode: str = "auto",
    dry_run: bool = False,
) -> Path:
    """Non-destructively merge repo-guard hooks for Claude, Cursor (v1), or Codex with `.bak` backup."""
    import plugin_installer

    return plugin_installer.install_repo_hooks(root, target=target, mode=mode, dry_run=dry_run)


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
    existing = _load_json_dict(dest)

    servers = existing.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        servers = {}
        existing["mcpServers"] = servers
    servers["repo-guard"] = _resolve_mcp_command(ws_path)
    dest.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    return dest


def extract_code_snippet(root: Path | str, rel_file: str, line: int, radius: int = 3) -> list[dict[str, Any]]:
    """Extract a minimal CodeReduce context snippet (`line +/- radius`) strictly inside `root`."""
    if not rel_file or line <= 0:
        return []
    base = Path(root).resolve()
    cand = Path(rel_file).expanduser()
    target = cand.resolve() if cand.is_absolute() else (base / cand).resolve()
    if not target.is_relative_to(base) or not target.is_file():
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


def _read_hook_stdin_payload() -> dict[str, Any]:
    """Read and parse hook stdin JSON, returning `{}` when empty or malformed."""
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else "{}"
    try:
        loaded = json.loads(raw or "{}")
        return loaded if isinstance(loaded, dict) else {}
    except json.JSONDecodeError:
        return {}


def _emit_hook_result(rc: int, err_msg: str, out: dict[str, Any]) -> int:
    """Write stderr/additionalContext for Claude/Codex hooks and return exit code."""
    if err_msg:
        sys.stderr.write(err_msg + "\n")
    if out.get("additionalContext"):
        sys.stdout.write(json.dumps({"additionalContext": out["additionalContext"]}) + "\n")
    return rc


def cmd_hook(argv: list[str]) -> int:
    """CLI handler for `repo-guard hook pre-tool|post-tool|pre-invocation|stop`."""
    parser = argparse.ArgumentParser(prog="repo-guard hook")
    parser.add_argument("phase", choices=["pre-tool", "post-tool", "pre-invocation", "stop"])
    parser.add_argument("--dir", dest="dir_path", default=".")
    parser.add_argument("--target", choices=["claude", "cursor", "codex", "antigravity"], default=None)
    parser.add_argument("--format", dest="fmt", choices=["claude", "cursor", "codex", "antigravity"], default=None)
    parser.add_argument("--mode", choices=["auto", "engine", "standalone"], default=None)
    args = parser.parse_args(argv)
    eff_fmt = args.fmt or args.target or "claude"
    if eff_fmt == "antigravity":
        from repo_guard_plugin.hooks import antigravity_hook
        return antigravity_hook.main([args.phase] + (["--mode", args.mode] if args.mode else []))
    if args.phase in ("pre-invocation", "stop"):
        sys.stdout.write("{}\n")
        return 0
    import config as _cfg
    root = Path(args.dir_path).resolve()
    cfg, payload = _cfg.load(root), _read_hook_stdin_payload()
    if args.phase != "pre-tool":
        return _emit_hook_result(*evaluate_post_tool(payload, root, cfg))
    rc, err_msg, out = evaluate_pre_tool(payload, root, cfg, mode=args.mode, harness=eff_fmt, home=Path.home())
    if eff_fmt == "cursor":
        cursor_out = {"permission": "deny", "userMessage": err_msg, "agentMessage": err_msg} if rc else {"permission": "allow"}
        sys.stdout.write(json.dumps(cursor_out) + "\n")
        return 0
    return _emit_hook_result(rc, err_msg, out)


def cmd_install_hooks(argv: list[str]) -> int:
    """CLI handler for `repo-guard install-hooks [path] --target claude|cursor|codex [--mode auto|engine|standalone]`."""
    parser = argparse.ArgumentParser(prog="repo-guard install-hooks")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--target", choices=["claude", "cursor", "codex"], default="claude")
    parser.add_argument("--mode", choices=["auto", "engine", "standalone"], default="auto")
    parser.add_argument("--dry-run", action="store_true", help="Preview without modifying files")
    args = parser.parse_args(argv)
    written = install_hooks(Path(args.path), target=args.target, mode=args.mode, dry_run=args.dry_run)
    prefix = "[DRY-RUN] " if args.dry_run else ""
    print(f"{prefix}Installed repo-guard {args.target} hooks (mode={args.mode}): {written}")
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
