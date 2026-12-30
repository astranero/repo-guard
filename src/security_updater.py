#!/usr/bin/env python3
"""security_updater — Periodic threat-intel feed updater, scanner CLI upgrader & macOS launchd manager."""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import datetime
import json
import os
import plistlib
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import security_bridge
import security_feeds

STATE_FILENAME = "update-state.json"
LOG_FILENAME = "update.log"
LAUNCHD_LABEL = "com.repo-guard.update"
FEED_INTERVAL_SECONDS = 24 * 3600
TOOL_INTERVAL_SECONDS = 7 * 24 * 3600
STALE_WARNING_SECONDS = 7 * 24 * 3600
MANAGED_TOOLS: tuple[str, ...] = (
    "opengrep", "semgrep", "betterleaks", "gitleaks", "kingfisher",
    "syft", "cdxgen", "grype", "sbomqs", "zizmor", "guarddog",
    "osv-scanner", "cargo-audit", "govulncheck", "oasdiff", "buf", "ruff", "souffle",
)

_LAUNCHD_WRAPPER = (
    'LOG="$2"; '
    'if [ -f "$LOG" ] && [ "$(wc -c < "$LOG" 2>/dev/null || echo 0)" -gt 1048576 ]; then '
    'mv -f "$LOG" "$LOG.1" 2>/dev/null || true; fi; '
    'if [ ! -x "$1" ]; then echo "[repo-guard] executable unavailable: $1" >> "$LOG"; exit 0; fi; '
    '"$1" update --all >> "$LOG" 2>&1 || echo "[repo-guard] update exited $?" >> "$LOG"'
)


@dataclasses.dataclass(frozen=True)
class UpdateOptions:
    """Execution options for one periodic security update run."""

    feeds: bool = True
    tools: bool = True
    self_sca: bool = True
    force: bool = False
    check_only: bool = False
    rule_pack_url: str = ""
    allow_unsigned: bool = False
    now: float | None = None


def state_path() -> Path:
    """Return `<cache_root>/update-state.json` path."""
    return security_feeds.cache_root() / STATE_FILENAME


def load_update_state() -> dict[str, Any]:
    """Read persisted `update-state.json`, returning an empty dict when absent or invalid."""
    raw = security_feeds.read_json_file(state_path())
    return raw if isinstance(raw, dict) else {}


def save_update_state(state: dict[str, Any]) -> None:
    """Atomically persist `update-state.json` under `<cache_root>`."""
    security_feeds.atomic_write_json(state_path(), state)


def _parse_iso_utc(ts: str) -> float | None:
    """Parse ISO-8601 UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`) into epoch seconds."""
    if not ts or not isinstance(ts, str):
        return None
    try:
        dt = datetime.datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def _age_seconds(ts: str, now: float) -> float | None:
    """Compute elapsed seconds since ISO timestamp `ts`, or None if invalid."""
    parsed = _parse_iso_utc(ts)
    return max(0.0, now - parsed) if parsed is not None else None


def _is_due(ts: str, interval_s: float, *, force: bool, now: float) -> bool:
    """Return True if an item should refresh under `interval_s` or `force`."""
    if force:
        return True
    age = _age_seconds(ts, now)
    return age is None or age >= interval_s


def _feed_file_map() -> dict[str, Path]:
    """Return canonical on-disk cache paths for each managed threat-intel feed."""
    root = security_feeds.cache_root()
    fdir = root / "feeds"
    return {
        "cisa_kev": root / "cisa-kev.json",
        "spdx_licenses": fdir / "spdx-licenses.json",
        "popular_packages": fdir / "popular-packages.json",
        "rule_pack": fdir / "rule-pack.json",
    }


def _configured_rule_pack_url(explicit_url: str = "") -> str:
    """Resolve optional HTTPS rule-pack URL from CLI flag, env var, or local config."""
    if explicit_url.strip():
        return explicit_url.strip()
    env_url = os.environ.get("REPO_GUARD_RULE_PACK_URL", "").strip()
    if env_url:
        return env_url
    cfg = security_feeds.read_json_file(Path.cwd() / ".repo-guard" / "config.json")
    upd = cfg.get("update") if isinstance(cfg, dict) else None
    return str(upd.get("rule_pack_url") or "").strip() if isinstance(upd, dict) else ""


def _record_public_feed_watermark(name: str, res: dict[str, Any]) -> None:
    """Record SHA-256 and item-count watermark for public upstream feeds."""
    if name != "rule_pack" and res.get("sha256"):
        import feed_trust
        feed_trust.record_feed_watermark(
            name, sha256=str(res["sha256"]), count=int(res.get("count") or res.get("pypi") or 0),
        )


def _refresh_one_feed(name: str, prev: dict[str, Any], cache_file: Path, opts: UpdateOptions, ts_now: float) -> dict[str, Any]:
    """Evaluate TTL and refresh a single threat-intel feed safely without clobbering good data."""
    prev_ts = str(prev.get("updated_at") or "")
    due = opts.force or (not cache_file.is_file()) or _is_due(prev_ts, FEED_INTERVAL_SECONDS, force=False, now=ts_now)
    if opts.check_only:
        age_s = _age_seconds(prev_ts, ts_now)
        return {**prev, "status": "due" if due else "fresh", "age_hours": round(age_s / 3600.0, 1) if age_s is not None else None}
    if not due:
        return {**prev, "status": "skipped_recent"}
    refreshers = {
        "cisa_kev": security_feeds.refresh_cisa_kev,
        "spdx_licenses": security_feeds.refresh_spdx_licenses,
        "popular_packages": security_feeds.refresh_popular_packages,
        "rule_pack": lambda: security_feeds.refresh_rule_pack(
            url=_configured_rule_pack_url(opts.rule_pack_url),
            allow_unsigned=opts.allow_unsigned,
        ),
    }
    res = refreshers[name]()
    if res.get("status") == "ok":
        _record_public_feed_watermark(name, res)
        return res
    return {**prev, "status": "error", "last_error": str(res.get("error") or "refresh failed"), "last_attempt_at": security_feeds.utc_now_iso()}


def _refresh_all_feeds(prev_feeds: dict[str, Any], opts: UpdateOptions, ts_now: float) -> dict[str, Any]:
    """Refresh all managed feeds according to TTL and `opts`."""
    out = dict(prev_feeds)
    for name, cache_file in _feed_file_map().items():
        entry = prev_feeds.get(name) if isinstance(prev_feeds.get(name), dict) else {}
        out[name] = _refresh_one_feed(name, entry, cache_file, opts, ts_now)
    return out


def _tool_version(tool: str) -> str:
    """Best-effort version string for an installed scanner CLI without raising."""
    argv = [tool, "-version"] if tool == "govulncheck" else [tool, "--version"]
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=15)
    except (subprocess.TimeoutExpired, OSError):
        return ""
    for line in (proc.stdout or proc.stderr or "").splitlines():
        if line.strip():
            return line.strip()[:80]
    return ""


def _exec_tool_upgrade(tool: str, cmd: list[str], base: dict[str, Any], now: float) -> dict[str, Any]:
    """Execute one ownership-verified CLI upgrade command and capture before/after versions."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {**base, "status": "error", "last_error": str(exc), "last_attempt_at": security_feeds.utc_now_iso()}
    if proc.returncode != 0:
        lines = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip().splitlines()
        return {**base, "status": "error", "last_error": (lines[-1] if lines else "failed")[:160], "last_attempt_at": security_feeds.utc_now_iso()}
    ver_after = _tool_version(tool) or base["version"]
    if tool == "semgrep":
        with contextlib.suppress(OSError):
            (security_feeds.cache_root() / ".semgrep-update").write_text(str(now), encoding="utf-8")
    return {**base, "version": ver_after, "version_before": base["version"], "updated_at": security_feeds.utc_now_iso(), "status": "ok"}


def _upgrade_one_tool(tool: str, prev: dict[str, Any], *, force: bool, check_only: bool, now: float) -> dict[str, Any]:
    """Inspect ownership and upgrade one already-installed scanner CLI if due."""
    manager, ver_before = security_bridge.detect_tool_manager(tool), _tool_version(tool)
    prev_ts = str(prev.get("updated_at") or "")
    due = _is_due(prev_ts, TOOL_INTERVAL_SECONDS, force=force, now=now)
    base = {"installed": True, "manager": manager, "version": ver_before, "updated_at": prev_ts}
    if check_only:
        return {**base, "status": "due" if due else "fresh"}
    if not due:
        return {**base, "status": "skipped_recent"}
    cmd = security_bridge.ownership_upgrade_command(tool)
    if cmd is None:
        return {**base, "status": "manual_required", "note": f"Unknown package manager for {tool}; skipping upgrade"}
    return _exec_tool_upgrade(tool, cmd, base, now)


def upgrade_installed_tools(
    prev_tools: dict[str, Any], *, force: bool = False, check_only: bool = False, now: float | None = None,
) -> dict[str, dict[str, Any]]:
    """Upgrade only already-installed scanner binaries via their owning package manager."""
    ts_now = time.time() if now is None else now
    results: dict[str, dict[str, Any]] = {}
    for tool in MANAGED_TOOLS:
        if shutil.which(tool):
            prev = prev_tools.get(tool) if isinstance(prev_tools.get(tool), dict) else {}
            results[tool] = _upgrade_one_tool(tool, prev, force=force, check_only=check_only, now=ts_now)
    return results


def _repo_guard_source_root() -> Path | None:
    """Return repo-guard's own source checkout root when readable with `uv.lock`, else None."""
    root = Path(__file__).resolve().parent.parent
    try:
        return root if (root / "pyproject.toml").is_file() and (root / "uv.lock").is_file() else None
    except OSError:
        return None


def _scan_self_targets(repo_root: Path) -> tuple[list[dict[str, Any]], str]:
    """Run read-only OSV SCA over `repo_root` and `frontend/` (if lockfile present)."""
    import sca

    targets = [repo_root]
    frontend_dir = repo_root / "frontend"
    if (frontend_dir / "package-lock.json").is_file():
        targets.append(frontend_dir)
    vulns: list[dict[str, Any]] = []
    first_error = ""
    for target in targets:
        res = sca.scan(target, fetch_details=False)
        if res.get("error") and not first_error:
            first_error = str(res["error"])
        vulns.extend(v for v in (res.get("vulnerable") or ()) if isinstance(v, dict))
    return vulns, first_error


def check_self_sca(*, allow_network: bool = True) -> dict[str, Any]:
    """Run a read-only OSV advisory check on repo-guard's own lockfiles (never mutates files)."""
    repo_root, now_iso = _repo_guard_source_root(), security_feeds.utc_now_iso()
    if repo_root is None:
        return {"checked_at": now_iso, "status": "unavailable", "advisories": 0, "summary": []}
    if not allow_network:
        return {"checked_at": now_iso, "status": "offline", "advisories": 0, "summary": []}
    try:
        vulns, err = _scan_self_targets(repo_root)
        summary = sorted({f"{v.get('name', '?')}@{v.get('version', '?')}" for v in vulns})
        out: dict[str, Any] = {
            "checked_at": now_iso,
            "status": "offline" if err else "ok",
            "advisories": len(vulns),
            "summary": summary[:20],
        }
        if err:
            out["error"] = err[:160]
        return out
    except (OSError, ValueError, RuntimeError) as exc:
        return {"checked_at": now_iso, "status": "error", "advisories": 0, "summary": [], "error": str(exc)[:160]}


def _compute_overall_status(feeds_res: dict[str, Any], tools_res: dict[str, Any], *, check_only: bool) -> str:
    """Summarize aggregate update run status (`ok`, `partial`, `error`, or `check_only`)."""
    if check_only:
        return "check_only"
    statuses = [str(v.get("status") or "") for v in (*feeds_res.values(), *tools_res.values()) if isinstance(v, dict)]
    errors = [s for s in statuses if s == "error"]
    if not errors:
        return "ok"
    return "error" if len(errors) == len(statuses) else "partial"


def _dict_or_empty(mapping: dict[str, Any], key: str) -> dict[str, Any]:
    val = mapping.get(key)
    return val if isinstance(val, dict) else {}


def _run_sca_if_due(prev_sca: dict[str, Any], eff: UpdateOptions, ts_now: float) -> dict[str, Any]:
    """Run read-only self-SCA when enabled and due, otherwise keep prior state."""
    if not eff.self_sca or eff.check_only:
        return dict(prev_sca)
    due = _is_due(str(prev_sca.get("checked_at") or ""), FEED_INTERVAL_SECONDS, force=eff.force, now=ts_now)
    return check_self_sca(allow_network=True) if due else dict(prev_sca)


def _execute_update_unlocked(prev: dict[str, Any], eff: UpdateOptions, ts_now: float) -> dict[str, Any]:
    """Execute feed/tool/self-SCA update steps while caller holds `update_lock`."""
    prev_feeds, prev_tools, prev_sca = _dict_or_empty(prev, "feeds"), _dict_or_empty(prev, "tools"), _dict_or_empty(prev, "self_sca")
    feeds_out = _refresh_all_feeds(prev_feeds, eff, ts_now) if eff.feeds else dict(prev_feeds)
    tools_out = upgrade_installed_tools(prev_tools, force=eff.force, check_only=eff.check_only, now=ts_now) if eff.tools else dict(prev_tools)
    sca_out = _run_sca_if_due(prev_sca, eff, ts_now)
    status = _compute_overall_status(feeds_out if eff.feeds else {}, tools_out if eff.tools else {}, check_only=eff.check_only)
    state = {
        "schema_version": 1,
        "last_run_at": str(prev.get("last_run_at") or "") if eff.check_only else security_feeds.utc_now_iso(),
        "last_status": str(prev.get("last_status") or "never_run") if eff.check_only else status,
        "feeds": feeds_out,
        "tools": tools_out,
        "self_sca": sca_out,
    }
    if not eff.check_only:
        save_update_state(state)
    return {"status": status, **state}


def run_update(
    opts: UpdateOptions | None = None,
    *,
    feeds: bool = True,
    tools: bool = True,
    self_sca: bool = True,
    force: bool = False,
    check_only: bool = False,
) -> dict[str, Any]:
    """Run periodic security updates under an advisory file lock and persist `update-state.json`."""
    eff = opts if opts is not None else UpdateOptions(feeds=feeds, tools=tools, self_sca=self_sca, force=force, check_only=check_only)
    ts_now = time.time() if eff.now is None else eff.now
    with security_feeds.update_lock(timeout_s=0.5) as acquired:
        if not acquired:
            return {"status": "locked", "message": "Another repo-guard update is already running"}
        return _execute_update_unlocked(load_update_state(), eff, ts_now)


def launchd_plist_path() -> Path:
    """Return standard macOS per-user LaunchAgent plist path."""
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"


def build_launchd_plist(*, cadence: str = "daily", hour: int = 9, minute: int = 0, repo_guard_bin: str = "") -> dict[str, Any]:
    """Construct validated macOS `launchd` LaunchAgent dictionary for periodic security updates."""
    if cadence not in ("daily", "weekly"):
        raise ValueError(f"Unsupported schedule cadence: {cadence}")
    if not (0 <= int(hour) <= 23) or not (0 <= int(minute) <= 59):
        raise ValueError("Schedule hour must be 0-23 and minute 0-59")
    exe = repo_guard_bin.strip() or shutil.which("repo-guard") or str(Path.home() / ".local" / "bin" / "repo-guard")
    log_path = security_feeds.cache_root() / LOG_FILENAME
    interval = {"Hour": int(hour), "Minute": int(minute), **({"Weekday": 1} if cadence == "weekly" else {})}
    return {
        "Label": LAUNCHD_LABEL,
        "ProgramArguments": ["/bin/sh", "-c", _LAUNCHD_WRAPPER, "_", exe, str(log_path)],
        "StartCalendarInterval": interval,
        "EnvironmentVariables": {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PATH": f"{Path.home() / '.local' / 'bin'}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
        },
        "StandardOutPath": str(log_path),
        "StandardErrorPath": str(log_path),
        "ProcessType": "Background",
        "LowPriorityIO": True,
    }


def _atomic_write_plist(path: Path, data: dict[str, Any]) -> None:
    """Write XML plist atomically via temp file + `os.replace`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = plistlib.dumps(data, fmt=plistlib.FMT_XML, sort_keys=True)
    tmp = path.parent / f".tmp-{os.getpid()}-{threading.get_ident()}-{path.name}"
    try:
        tmp.write_bytes(raw)
        os.replace(tmp, path)
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        raise


def install_launchd_schedule(*, cadence: str = "daily", hour: int = 9, minute: int = 0, repo_guard_bin: str = "") -> dict[str, Any]:
    """Install and bootstrap the macOS LaunchAgent (or return cron/systemd hints elsewhere)."""
    if sys.platform != "darwin":
        import toolchain_cli
        hints = toolchain_cli.render_schedule_hints(cadence=cadence, hour=hour, minute=minute)
        return {"supported": False, "platform": sys.platform, **hints}
    plist_file = launchd_plist_path()
    _atomic_write_plist(plist_file, build_launchd_plist(cadence=cadence, hour=hour, minute=minute, repo_guard_bin=repo_guard_bin))
    domain = f"gui/{getattr(os, 'getuid', lambda: 0)()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LAUNCHD_LABEL}"], capture_output=True, text=True, timeout=15)
    proc = subprocess.run(["launchctl", "bootstrap", domain, str(plist_file)], capture_output=True, text=True, timeout=15)
    return {
        "supported": True, "installed": True, "loaded": proc.returncode == 0,
        "label": LAUNCHD_LABEL, "cadence": cadence, "hour": hour, "minute": minute,
        "plist_path": str(plist_file), "log_path": str(security_feeds.cache_root() / LOG_FILENAME),
        "error": "" if proc.returncode == 0 else (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip(),
    }


def uninstall_launchd_schedule() -> dict[str, Any]:
    """Unload and remove the macOS LaunchAgent plist if installed."""
    plist_file, unloaded, removed = launchd_plist_path(), False, False
    if sys.platform == "darwin":
        proc = subprocess.run(["launchctl", "bootout", f"gui/{getattr(os, 'getuid', lambda: 0)()}/{LAUNCHD_LABEL}"], capture_output=True, text=True, timeout=15)
        unloaded = proc.returncode == 0
    if plist_file.is_file():
        plist_file.unlink()
        removed = True
    return {"supported": sys.platform == "darwin", "unloaded": unloaded, "removed": removed, "plist_path": str(plist_file)}


def _read_plist_schedule(plist_file: Path) -> tuple[str, int | None, int | None]:
    """Parse cadence, hour, and minute from an installed LaunchAgent plist."""
    if not plist_file.is_file():
        return "", None, None
    try:
        doc = plistlib.loads(plist_file.read_bytes())
        iv = doc.get("StartCalendarInterval") if isinstance(doc, dict) else None
        if isinstance(iv, dict):
            return ("weekly" if "Weekday" in iv else "daily"), iv.get("Hour"), iv.get("Minute")
    except (OSError, ValueError, plistlib.InvalidFileException):
        return "invalid", None, None
    return "", None, None


def launchd_schedule_status(*, check_launchctl: bool = True) -> dict[str, Any]:
    """Return current macOS LaunchAgent installation, cadence, and loaded status."""
    plist_file = launchd_plist_path()
    installed = plist_file.is_file()
    cadence, hour, minute = _read_plist_schedule(plist_file)
    loaded = False
    if check_launchctl and sys.platform == "darwin" and installed:
        try:
            proc = subprocess.run(["launchctl", "print", f"gui/{getattr(os, 'getuid', lambda: 0)()}/{LAUNCHD_LABEL}"], capture_output=True, text=True, timeout=10)
            loaded = proc.returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            loaded = False
    return {
        "supported": sys.platform == "darwin", "installed": installed, "loaded": loaded,
        "label": LAUNCHD_LABEL, "cadence": cadence, "hour": hour, "minute": minute,
        "plist_path": str(plist_file), "log_path": str(security_feeds.cache_root() / LOG_FILENAME),
    }


def _feed_freshness_row(name: str, fpath: Path, entry: dict[str, Any], ts_now: float) -> tuple[dict[str, Any], str]:
    """Compute one feed's freshness view and optional staleness warning string."""
    age_s = _age_seconds(str(entry.get("updated_at") or ""), ts_now)
    if age_s is None and fpath.is_file():
        with contextlib.suppress(OSError):
            age_s = max(0.0, ts_now - fpath.stat().st_mtime)
    row = {
        "age_hours": round(age_s / 3600.0, 1) if age_s is not None else None,
        "count": entry.get("count") or entry.get("rules") or entry.get("pypi"),
        "status": str(entry.get("status") or ("present" if fpath.is_file() else "missing")),
    }
    warn = f"{name} is {int(age_s // 86400)}d old" if (age_s is not None and age_s > STALE_WARNING_SECONDS) else ""
    return row, warn


def _run_staleness_reason(last_run_at: str, last_status: str, ts_now: float) -> str:
    """Return a staleness/error reason for the top-level update run, or empty string."""
    if not last_run_at:
        return "auto-update has never run"
    if last_status in ("error", "partial"):
        return f"last update status={last_status}"
    run_age = _age_seconds(last_run_at, ts_now)
    return f"last update was {int(run_age // 86400)}d ago" if (run_age is not None and run_age > STALE_WARNING_SECONDS) else ""


def freshness_summary(*, now: float | None = None) -> dict[str, Any]:
    """Build zero-network, zero-subprocess freshness summary from local state & cache files."""
    ts_now, state = (time.time() if now is None else now), load_update_state()
    feeds_state, tools_state, sca_state = _dict_or_empty(state, "feeds"), _dict_or_empty(state, "tools"), _dict_or_empty(state, "self_sca")
    stale_reasons: list[str] = []
    feeds_view: dict[str, dict[str, Any]] = {}
    for name, fpath in _feed_file_map().items():
        row, warn = _feed_freshness_row(name, fpath, _dict_or_empty(feeds_state, name), ts_now)
        feeds_view[name] = row
        if warn:
            stale_reasons.append(warn)
    last_run_at, last_status = str(state.get("last_run_at") or ""), str(state.get("last_status") or "never_run")
    top_warn = _run_staleness_reason(last_run_at, last_status, ts_now)
    if top_warn:
        stale_reasons.append(top_warn)
    tools_view = {k: {"version": v.get("version", ""), "manager": v.get("manager", "")} for k, v in tools_state.items() if isinstance(v, dict)}
    return {
        "status": "warn" if stale_reasons else "ok", "last_run_at": last_run_at, "last_status": last_status,
        "feeds": feeds_view, "tools": tools_view,
        "self_sca": {"advisories": int(sca_state.get("advisories") or 0), "checked_at": str(sca_state.get("checked_at") or "")},
        "schedule_installed": launchd_plist_path().is_file(), "stale_reasons": stale_reasons,
    }


def doctor_check_freshness() -> dict[str, Any]:
    """Doctor Check #8: report feed ages, scanner version, last update & schedule status."""
    summary, sched = freshness_summary(), launchd_schedule_status(check_launchctl=True)
    parts: list[str] = []
    for key, label in (("cisa_kev", "KEV"), ("spdx_licenses", "SPDX"), ("popular_packages", "TopPkgs")):
        age_h = (summary["feeds"].get(key) or {}).get("age_hours")
        parts.append(f"{label}={f'{age_h:.0f}h' if age_h is not None else 'missing'}")
    semgrep_ver = (summary["tools"].get("semgrep") or {}).get("version") or (_tool_version("semgrep") if shutil.which("semgrep") else "absent")
    sched_txt = f"{sched['cadence'] or 'installed'}{'(loaded)' if sched['loaded'] else '(unloaded)'}" if sched["installed"] else "inactive"
    parts.extend((f"semgrep={semgrep_ver}", f"schedule={sched_txt}"))
    if summary["stale_reasons"]:
        parts.append(f"action: run `repo-guard update` ({'; '.join(summary['stale_reasons'][:2])})")
    return {"name": "Security Feeds & Scanner Freshness", "status": "ok" if summary["status"] == "ok" else "warn", "detail": " · ".join(parts)}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="repo-guard update", description="Refresh threat-intel feeds, upgrade installed security scanners, and manage periodic schedules.")
    p.add_argument("--feeds-only", action="store_true", help="Refresh threat-intel & catalog feeds only")
    p.add_argument("--sast-rules", action="store_true", help="Sync pinned SHA-256 open-source Opengrep YAML rules into offline cache")
    p.add_argument("--tools", action="store_true", help="Upgrade installed external security scanner CLIs")
    p.add_argument("--all", dest="run_all", action="store_true", help="Refresh feeds, upgrade installed tools, and run read-only self-SCA (default)")
    p.add_argument("--check-only", action="store_true", help="Report feed/tool staleness without modifying disk")
    p.add_argument("--force", action="store_true", help="Ignore 24h feed and 7d tool update intervals")
    p.add_argument("--rule-pack-url", default="", help="Optional HTTPS URL for a declarative JSON rule pack")
    p.add_argument("--allow-unsigned", action="store_true", help="Allow unsigned third-party rule packs (dev/testing only)")
    p.add_argument("--schedule", choices=("daily", "weekly"), default=None, help="Install macOS launchd periodic update schedule")
    p.add_argument("--hour", type=int, default=9, help="Local hour (0-23) for scheduled updates (default: 9)")
    p.add_argument("--unschedule", action="store_true", help="Unload and remove the periodic update schedule")
    p.add_argument("--schedule-status", action="store_true", help="Show periodic update schedule status")
    p.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON output")
    return p


def _print_update_text(rep: dict[str, Any]) -> None:
    print(f"repo-guard update — status: {rep.get('status')}")
    for name, info in _dict_or_empty(rep, "feeds").items():
        if isinstance(info, dict):
            metric = info.get("count") or info.get("rules") or info.get("pypi") or "-"
            print(f"  feed  {name:<18} status={info.get('status')} count={metric}")
    for name, info in _dict_or_empty(rep, "tools").items():
        if isinstance(info, dict):
            print(f"  tool  {name:<18} status={info.get('status')} manager={info.get('manager')} version={info.get('version') or '-'}")
    sca_info = _dict_or_empty(rep, "self_sca")
    if sca_info:
        print(f"  self-sca               status={sca_info.get('status', '-')} advisories={sca_info.get('advisories', 0)}")


def _emit_cli(as_json: bool, payload: dict[str, Any], text_line: str) -> None:
    print(json.dumps(payload, indent=2) if as_json else text_line)


def _handle_schedule_flags(args: argparse.Namespace) -> int | None:
    """Handle `--schedule`, `--unschedule`, `--schedule-status`, or `--sast-rules`, else None."""
    if args.schedule is not None:
        res = install_launchd_schedule(cadence=args.schedule, hour=args.hour)
        loc = res.get("plist_path") or res.get("cron_example") or ""
        _emit_cli(args.as_json, res, f"Schedule ({args.schedule} @ {args.hour:02d}:00): loaded={res.get('loaded')} plist={loc}")
        return 0 if (not res.get("supported") or res.get("loaded")) else 1
    if args.unschedule:
        res = uninstall_launchd_schedule()
        _emit_cli(args.as_json, res, f"Schedule removed={res['removed']} unloaded={res['unloaded']}")
        return 0
    if args.schedule_status:
        res = launchd_schedule_status(check_launchctl=True)
        _emit_cli(args.as_json, res, f"Schedule: installed={res['installed']} loaded={res['loaded']} cadence={res['cadence'] or 'none'} plist={res['plist_path']}")
        return 0
    if args.sast_rules:
        import sast_rules_sync
        sres = sast_rules_sync.sync_sast_rules()
        _emit_cli(args.as_json, sres, f"SAST rules: status={sres.get('status')} count={sres.get('count', 0)} path={sres.get('path')}")
        return 0 if sres.get("ok") else 1
    return None


def cmd_update(argv: list[str]) -> int:
    """CLI handler for `repo-guard update`."""
    args = _build_parser().parse_args(argv)
    sched_rc = _handle_schedule_flags(args)
    if sched_rc is not None:
        return sched_rc
    opts = UpdateOptions(
        feeds=args.run_all or args.feeds_only or (not args.tools),
        tools=args.run_all or args.tools or (not args.feeds_only),
        self_sca=args.run_all or (not args.feeds_only and not args.tools),
        force=args.force,
        check_only=args.check_only,
        rule_pack_url=args.rule_pack_url,
        allow_unsigned=args.allow_unsigned,
    )
    rep = run_update(opts)
    print(json.dumps(rep, indent=2)) if args.as_json else _print_update_text(rep)
    return 1 if rep.get("status") == "error" else 0


__all__ = [
    "FEED_INTERVAL_SECONDS", "LAUNCHD_LABEL", "MANAGED_TOOLS", "STALE_WARNING_SECONDS",
    "TOOL_INTERVAL_SECONDS", "UpdateOptions", "build_launchd_plist", "check_self_sca",
    "cmd_update", "doctor_check_freshness", "freshness_summary", "install_launchd_schedule",
    "launchd_plist_path", "launchd_schedule_status", "load_update_state", "run_update",
    "save_update_state", "state_path", "uninstall_launchd_schedule", "upgrade_installed_tools",
]
