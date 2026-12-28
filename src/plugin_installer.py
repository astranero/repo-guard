#!/usr/bin/env python3
"""
plugin_installer — Portable Antigravity plugin & non-destructive repo hook installer.

Installs the git-tracked `repo_guard_plugin` package into
`~/.gemini/config/plugins/repo-guard/` with portable, zero-hardcoded-path `hooks.json`
and provides non-destructive `.bak`-backed hook merging for Claude Code, Cursor (v1),
and Codex CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path
from typing import Any

import repo_guard_plugin

VALID_PLUGIN_TARGETS = frozenset({"antigravity"})
VALID_HOOK_MODES = frozenset({"auto", "engine", "standalone"})
HOOK_CONFIG_RELS: dict[str, Path] = {
    "claude": Path(".claude") / "settings.json",
    "cursor": Path(".cursor") / "hooks.json",
    "codex": Path(".codex") / "hooks.json",
}
_RG_HOOK_CMD_RE = re.compile(r"\b(?:repo-guard|ai-repo)\s+hook\b")
_PRE_TOOL_MATCHER = (
    "run_command|write_file|write_to_file|edit_file|"
    "replace_file_content|multi_replace_file_content"
)
_POST_TOOL_MATCHER = (
    "run_command|write_file|write_to_file|edit_file|"
    "replace_file_content|multi_replace_file_content|call_mcp_tool|mcp_tool"
)


def _atomic_write_bytes(dest: Path, content: bytes) -> None:
    """Atomically write bytes to `dest` via a sibling temporary file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
        os.replace(tmp_name, dest)
    except OSError:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _antigravity_hook_cmd(phase: str, mode: str) -> str:
    """Build a portable Antigravity hook command with zero hardcoded user paths."""
    env_parts = ["PYTHONDONTWRITEBYTECODE=1"]
    if mode != "auto":
        env_parts.append(f"REPO_GUARD_HOOK_MODE={mode}")
    return f"{' '.join(env_parts)} python3 hooks/antigravity_hook.py {phase}"


def render_antigravity_hooks_json(mode: str = "auto") -> str:
    """Render portable Antigravity `hooks.json` for `auto`, `engine`, or `standalone` mode."""
    if mode not in VALID_HOOK_MODES:
        raise ValueError(f"Unsupported hook mode: {mode}")
    group: dict[str, Any] = {
        "PreToolUse": [{
            "matcher": _PRE_TOOL_MATCHER,
            "hooks": [{"type": "command", "command": _antigravity_hook_cmd("pre-tool", mode), "timeout": 10}],
        }],
        "PostToolUse": [{
            "matcher": _POST_TOOL_MATCHER,
            "hooks": [{"type": "command", "command": _antigravity_hook_cmd("post-tool", mode), "timeout": 15}],
        }],
        "PreInvocation": [
            {"type": "command", "command": _antigravity_hook_cmd("pre-invocation", mode), "timeout": 5}
        ],
    }
    if mode != "engine":
        group["Stop"] = [
            {"type": "command", "command": _antigravity_hook_cmd("stop", mode), "timeout": 5}
        ]
    return json.dumps({"repo-guard-in-loop": group}, indent=2) + "\n"


def _collect_plugin_payload(mode: str) -> dict[str, bytes]:
    """Load packaged plugin assets plus rendered `hooks.json` for `mode`."""
    payload: dict[str, bytes] = {}
    for rel in repo_guard_plugin.PLUGIN_ASSET_FILES:
        src = repo_guard_plugin.PLUGIN_DIR / rel
        if not src.is_file():
            raise FileNotFoundError(f"Packaged repo-guard plugin asset missing: {src}")
        payload[rel] = src.read_bytes()
    payload["hooks.json"] = render_antigravity_hooks_json(mode).encode("utf-8")
    return payload


def _sync_plugin_file(
    dest: Path,
    content: bytes,
    *,
    dry_run: bool,
    backup_existing: bool = False,
    executable: bool = False,
) -> dict[str, str | None]:
    """Write one plugin file idempotently, returning `{'action': ..., 'backup': ...}`."""
    existed = dest.is_file()
    if existed and dest.read_bytes() == content:
        return {"action": "unchanged", "backup": None}
    action = "update" if existed else "create"
    backup_path = dest.with_name(dest.name + ".bak") if (existed and backup_existing) else None
    backup_str = str(backup_path) if backup_path is not None else None
    if dry_run:
        return {"action": action, "backup": backup_str}
    if backup_path is not None:
        shutil.copy2(dest, backup_path)
    _atomic_write_bytes(dest, content)
    if executable:
        cur_mode = dest.stat().st_mode
        dest.chmod(cur_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return {"action": action, "backup": backup_str}


def install_plugin(
    target: str = "antigravity",
    *,
    mode: str = "auto",
    home: Path | str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Install the packaged repo-guard plugin for `target` under `home`."""
    if target not in VALID_PLUGIN_TARGETS:
        raise ValueError(f"Unsupported plugin target: {target}")
    if mode not in VALID_HOOK_MODES:
        raise ValueError(f"Unsupported hook mode: {mode}")

    home_path = Path(home).expanduser().resolve() if home is not None else Path.home().resolve()
    dest_dir = home_path / ".gemini" / "config" / "plugins" / "repo-guard"
    payload = _collect_plugin_payload(mode)

    actions: list[dict[str, Any]] = []
    hooks_backup: str | None = None
    for rel, content in sorted(payload.items()):
        res = _sync_plugin_file(
            dest_dir / rel,
            content,
            dry_run=dry_run,
            backup_existing=(rel == "hooks.json"),
            executable=(rel == "hooks/antigravity_hook.py"),
        )
        if rel == "hooks.json" and res["backup"]:
            hooks_backup = res["backup"]
        actions.append({"file": rel, "action": res["action"]})

    counts = {name: sum(1 for item in actions if item["action"] == name) for name in ("create", "update", "unchanged")}
    return {
        "target": target,
        "mode": mode,
        "dest_dir": str(dest_dir),
        "dry_run": dry_run,
        "hooks_json_backup": hooks_backup,
        "actions": actions,
        "created": counts["create"],
        "updated": counts["update"],
        "unchanged": counts["unchanged"],
    }


def _load_json_dict(path: Path) -> dict[str, Any]:
    """Read an existing JSON object from `path`, raising ValueError on malformed JSON."""
    if not path.is_file():
        return {}
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return loaded


def _is_rg_hook_entry(entry: Any) -> bool:
    """Return True if a hook list item is owned solely by repo-guard."""
    if not isinstance(entry, dict):
        return False
    cmd = entry.get("command")
    if isinstance(cmd, str) and _RG_HOOK_CMD_RE.search(cmd):
        return True
    nested = entry.get("hooks")
    return isinstance(nested, list) and bool(nested) and all(
        isinstance(h, dict) and isinstance(h.get("command"), str) and bool(_RG_HOOK_CMD_RE.search(h["command"]))
        for h in nested
    )


def _merge_rg_hook_list(existing_items: Any, desired: dict[str, Any]) -> list[Any]:
    """Non-destructively preserve existing hooks and replace/append the repo-guard entry."""
    items = list(existing_items) if isinstance(existing_items, list) else []
    merged: list[Any] = []
    replaced = False
    for item in items:
        if _is_rg_hook_entry(item):
            if not replaced:
                merged.append(desired)
                replaced = True
            continue
        merged.append(item)
    if not replaced:
        merged.append(desired)
    return merged


def _build_repo_hook_cmd(phase: str, target: str, mode: str) -> str:
    """Build the repo-guard CLI hook command string for `target` and `mode`."""
    tail = f" --target {target}" + (f" --mode {mode}" if mode != "auto" else "")
    return f"repo-guard hook {phase}{tail}"


def install_repo_hooks(
    root: Path | str,
    target: str = "claude",
    *,
    mode: str = "auto",
    dry_run: bool = False,
) -> Path:
    """Non-destructively merge repo-guard hooks for Claude, Cursor (v1), or Codex with `.bak` backup."""
    if target not in HOOK_CONFIG_RELS:
        raise ValueError(f"Unsupported hook target: {target}")
    if mode not in VALID_HOOK_MODES:
        raise ValueError(f"Unsupported hook mode: {mode}")

    dest = Path(root).resolve() / HOOK_CONFIG_RELS[target]
    existing = _load_json_dict(dest)
    hooks = existing.get("hooks") if isinstance(existing.get("hooks"), dict) else {}
    existing["hooks"] = hooks
    pre_cmd = _build_repo_hook_cmd("pre-tool", target, mode)
    post_cmd = _build_repo_hook_cmd("post-tool", target, mode)

    if target == "cursor":
        existing.setdefault("version", 1)
        hooks["beforeShellExecution"] = _merge_rg_hook_list(hooks.get("beforeShellExecution"), {"command": pre_cmd})
        hooks["afterFileEdit"] = _merge_rg_hook_list(hooks.get("afterFileEdit"), {"command": post_cmd})
        for legacy_key in ("PreToolUse", "PostToolUse"):
            if isinstance(hooks.get(legacy_key), list) and all(_is_rg_hook_entry(x) for x in hooks[legacy_key]):
                hooks.pop(legacy_key, None)
    else:
        pre_matcher = "shell_command|apply_patch|write_file|edit_file" if target == "codex" else "Bash|Write|Edit"
        post_matcher = "apply_patch|write_file|edit_file" if target == "codex" else "Write|Edit"
        hooks["PreToolUse"] = _merge_rg_hook_list(
            hooks.get("PreToolUse"),
            {"matcher": pre_matcher, "hooks": [{"type": "command", "command": pre_cmd}]},
        )
        hooks["PostToolUse"] = _merge_rg_hook_list(
            hooks.get("PostToolUse"),
            {"matcher": post_matcher, "hooks": [{"type": "command", "command": post_cmd}]},
        )

    rendered = (json.dumps(existing, indent=2) + "\n").encode("utf-8")
    _sync_plugin_file(dest, rendered, dry_run=dry_run, backup_existing=True)
    return dest


def cmd_install_plugin(argv: list[str]) -> int:
    """CLI handler for `repo-guard install-plugin --target antigravity [--mode ...] [--home PATH] [--dry-run]`."""
    parser = argparse.ArgumentParser(
        prog="repo-guard install-plugin",
        description="Install the packaged repo-guard plugin for Antigravity with portable hooks.",
    )
    parser.add_argument("--target", choices=sorted(VALID_PLUGIN_TARGETS), default="antigravity")
    parser.add_argument("--mode", choices=["auto", "engine", "standalone"], default="auto")
    parser.add_argument("--home", default=None, help="Override user home directory (default: ~)")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying disk")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    rep = install_plugin(target=args.target, mode=args.mode, home=args.home, dry_run=args.dry_run)
    if args.as_json:
        print(json.dumps(rep, indent=2))
        return 0
    prefix = "[DRY-RUN] " if rep["dry_run"] else ""
    print(
        f"{prefix}Installed repo-guard {rep['target']} plugin (mode={rep['mode']}): {rep['dest_dir']} "
        f"(created={rep['created']}, updated={rep['updated']}, unchanged={rep['unchanged']})"
    )
    return 0
