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
    "build_agent_plan",
    "cmd_hook",
    "cmd_install_hooks",
    "cmd_install_mcp",
    "evaluate_post_tool",
    "evaluate_pre_tool",
    "extract_code_snippet",
    "handle_mcp_request",
    "handle_mcp_tool_call",
    "install_hooks",
    "install_mcp_config",
    "run_mcp_stdio",
]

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


def _check_pre_tool_command(cmd: str) -> list[str]:
    """Evaluate a shell command against dangerous patterns, secrets, and slopsquatting."""
    import security_rules

    reasons: list[str] = []
    for label, pat in _DANGEROUS_SHELL_PATTERNS:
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
    payload: dict[str, Any], root: Path | str, cfg: dict[str, Any] | None = None,
) -> tuple[int, str, dict[str, Any]]:
    """Evaluate a `PreToolUse` payload (<50ms). Returns `(exit_code, stderr_msg, json_out)`."""
    import mcp_trust

    cmd, fpath = _extract_command_and_path(payload)
    reasons: list[str] = []
    if cmd:
        reasons.extend(_check_pre_tool_command(cmd))

    ai_cfg = (cfg or {}).get("ai_guard") or {}
    protected = ai_cfg.get("protected_paths") or []
    if fpath and protected:
        reasons.extend(_check_protected_path(fpath, root, protected))
    if fpath and not bool(ai_cfg.get("unlock_control_plane", False)):
        reasons.extend(mcp_trust.check_control_plane_write(fpath, root))

    if reasons:
        return 2, "\n".join(reasons), {"decision": "block", "reasons": reasons}
    return 0, "", {"decision": "allow"}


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
    _ = cfg
    resolved = _resolve_post_tool_file(payload, root)
    if resolved is None:
        return 0, "", {"decision": "allow", "findings": []}
    target, rel = resolved
    enriched = _collect_post_tool_findings(target, rel)
    blockers = [
        f for f in enriched
        if f.get("severity") == "high" and f.get("category") in ("security", "ai_guard", "supply_chain")
    ]
    if blockers:
        return 2, _format_post_tool_blockers(rel, blockers), {"decision": "block", "findings": blockers}
    if enriched:
        note = f"repo-guard advisory on {rel}: {len(enriched)} non-blocking finding(s)."
        return 0, "", {"decision": "allow", "additionalContext": note, "findings": enriched[:10]}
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
    existing = _load_json_dict(dest)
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
    existing = _load_json_dict(dest)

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
