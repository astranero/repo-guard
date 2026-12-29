#!/usr/bin/env python3
"""
toolchain_cli — OSS Bridge Matrix formatter, profile install hints & cross-platform scheduler hints.

Powers `repo-guard toolchain status|install-hints`, enriches `repo-guard doctor` with
Check #9 (External Open-Source Bridges), and provides Linux `systemd --user` and
Windows `schtasks` scheduling templates for `repo-guard update --schedule`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import bridge_registry

_MCP_SCRIPT_EXTS = frozenset({".py", ".js", ".mjs", ".cjs", ".ts", ".sh"})


def _sha256_path(path: Path) -> str:
    try:
        with path.open("rb") as fh:
            return hashlib.file_digest(fh, "sha256").hexdigest()
    except OSError:
        return ""


def _resolve_cmd_path(command: str) -> Path | None:
    if not command:
        return None
    cand = Path(command)
    if cand.is_file():
        return cand.resolve()
    found = shutil.which(command)
    return Path(found).resolve() if found else None


def compute_server_binary_digest(
    command: str, args: list[str] | tuple[str, ...] = (), cwd: Path | None = None,
) -> dict[str, str]:
    """Compute SHA-256 digests of an MCP server's resolved binary and local script argument."""
    base = cwd.resolve() if cwd is not None else Path.cwd()
    out: dict[str, str] = {}
    if (resolved_cmd := _resolve_cmd_path(command)) and resolved_cmd.is_file():
        out["command_path"], out["command_sha256"] = str(resolved_cmd), _sha256_path(resolved_cmd)
    for arg in args:
        cand = Path(str(arg))
        target = cand.resolve() if cand.is_absolute() else (base / cand).resolve()
        if target.is_file() and target.suffix.lower() in _MCP_SCRIPT_EXTS:
            out["script_path"], out["script_sha256"] = str(target), _sha256_path(target)
            break
    return out


def check_server_binary_drift(
    entry: dict[str, Any], root_path: Path, server_command: str, server_args: list[str] | tuple[str, ...],
) -> list[str]:
    """Compare pinned MCP server binary/script SHA-256 against current on-disk files."""
    pinned_bin = entry.get("server_binary")
    if not isinstance(pinned_bin, dict) or not pinned_bin:
        return []
    cmd = server_command or str(pinned_bin.get("command_path") or "")
    args = list(server_args) if server_args else ([str(pinned_bin["script_path"])] if pinned_bin.get("script_path") else [])
    live_bin = compute_server_binary_digest(cmd, args, root_path)
    drifts: list[str] = []
    for key in ("command_sha256", "script_sha256"):
        if pinned_bin.get(key) and live_bin.get(key) != pinned_bin.get(key):
            drifts.append(f"BINARY DRIFT ({key}): pinned {str(pinned_bin[key])[:12]} != live {str(live_bin.get(key) or 'missing')[:12]}")
    return drifts

TOOLCHAIN_PROFILES: dict[str, tuple[str, ...]] = {
    "core": ("opengrep", "gitleaks", "ruff"),
    "security": ("opengrep", "betterleaks", "gitleaks", "zizmor", "osv-scanner", "guarddog"),
    "cra": ("syft", "osv-scanner", "grype", "sbomqs"),
    "all": tuple(spec.name for spec in bridge_registry.TOOL_SPECS if not spec.opt_in_only),
}


def format_bridge_matrix(rows: list[dict[str, Any]] | None = None) -> str:
    """Format a readable ASCII table of registered OSS bridges and install status."""
    items = rows if rows is not None else bridge_registry.probe_all_bridges()
    lines = ["  External Open-Source Bridges:"]
    lines.append(f"    {'Tool':<14} {'Domain':<10} {'Status':<10} {'Manager':<10} {'Version / Install Hint'}")
    for row in items:
        status = "installed" if row.get("installed") else ("opt-in" if row.get("opt_in_only") else "missing")
        detail = str(row.get("version") or row.get("install_hint") or "-")[:56]
        mgr = str(row.get("manager") or "missing")
        lines.append(f"    {row['name']:<14} {row['domain']:<10} {status:<10} {mgr:<10} {detail}")
    return "\n".join(lines)


def build_install_hints(profile: str = "core") -> dict[str, Any]:
    """Return missing/installed OSS tools and package-manager install hints for `profile`."""
    chosen = profile if profile in TOOLCHAIN_PROFILES else "core"
    wanted = set(TOOLCHAIN_PROFILES[chosen])
    probed = [row for row in bridge_registry.probe_all_bridges() if row["name"] in wanted]
    missing = [row for row in probed if not row["installed"]]
    commands = [row["install_hint"] for row in missing if row.get("install_hint")]
    return {
        "profile": chosen,
        "tools": probed,
        "installed_count": len(probed) - len(missing),
        "missing_count": len(missing),
        "install_commands": commands,
    }


def render_schedule_hints(cadence: str = "daily", hour: int = 9, minute: int = 0) -> dict[str, str]:
    """Generate cron, Linux `systemd --user` timer/service, and Windows `schtasks` hints."""
    cron_expr = f"{minute} {hour} * * {'1' if cadence == 'weekly' else '*'}"
    on_cal = f"{'Mon ' if cadence == 'weekly' else ''}*-*-* {hour:02d}:{minute:02d}:00"
    systemd_service = (
        "[Unit]\nDescription=repo-guard periodic security update\n\n"
        "[Service]\nType=oneshot\nEnvironment=PYTHONDONTWRITEBYTECODE=1\n"
        "ExecStart=%h/.local/bin/repo-guard update --all\n"
    )
    systemd_timer = (
        "[Unit]\nDescription=Schedule repo-guard security update\n\n"
        f"[Timer]\nOnCalendar={on_cal}\nPersistent=true\n\n"
        "[Install]\nWantedBy=timers.target\n"
    )
    win_sched = "WEEKLY /D MON" if cadence == "weekly" else "DAILY"
    schtasks = f'schtasks /Create /TN "RepoGuardUpdate" /SC {win_sched} /ST {hour:02d}:{minute:02d} /TR "repo-guard update --all" /F'
    return {
        "cron_example": f"{cron_expr} PYTHONDONTWRITEBYTECODE=1 repo-guard update --all",
        "systemd_service": systemd_service,
        "systemd_timer": systemd_timer,
        "windows_schtasks": schtasks,
    }


def doctor_check_bridges() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Doctor Check #9: summarize installed vs. fallback External Open-Source Bridges."""
    rows = bridge_registry.probe_all_bridges()
    installed = [r["name"] for r in rows if r.get("installed")]
    core_missing = [n for n in TOOLCHAIN_PROFILES["core"] if n not in installed]
    detail = (
        f"{len(installed)}/{len(rows)} installed ({', '.join(installed[:6]) or 'none'})"
        + (f" · recommended core missing: {', '.join(core_missing)} (`repo-guard toolchain install-hints --profile core`)" if core_missing else " · core profile ready")
    )
    return {
        "name": "External Open-Source Bridges",
        "status": "ok" if installed else "info",
        "detail": detail,
    }, rows


def cmd_toolchain(argv: list[str]) -> int:
    """CLI handler for `repo-guard toolchain status|install-hints [--profile ...] [--json]`."""
    parser = argparse.ArgumentParser(prog="repo-guard toolchain", description="Inspect external OSS bridges and print profile install hints.")
    parser.add_argument("action", nargs="?", choices=("status", "install-hints"), default="status")
    parser.add_argument("--profile", choices=tuple(TOOLCHAIN_PROFILES), default="core")
    parser.add_argument("--json", dest="as_json", action="store_true")
    args = parser.parse_args(argv)

    if args.action == "install-hints":
        rep = build_install_hints(args.profile)
        if args.as_json:
            print(json.dumps(rep, indent=2))
        else:
            print(f"repo-guard toolchain — profile '{rep['profile']}' ({rep['installed_count']}/{len(rep['tools'])} installed)")
            for cmd in rep["install_commands"]:
                print(f"  {cmd}")
            if not rep["install_commands"]:
                print("  All tools in this profile are already installed.")
        return 0

    rows = bridge_registry.probe_all_bridges()
    if args.as_json:
        print(json.dumps({"bridges": rows, "profiles": {k: list(v) for k, v in TOOLCHAIN_PROFILES.items()}}, indent=2))
    else:
        print(format_bridge_matrix(rows))
    return 0


__all__ = [
    "TOOLCHAIN_PROFILES",
    "build_install_hints",
    "cmd_toolchain",
    "doctor_check_bridges",
    "format_bridge_matrix",
    "render_schedule_hints",
]
