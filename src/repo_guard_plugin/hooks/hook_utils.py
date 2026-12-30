#!/usr/bin/env python3
"""Runtime discovery, per-conversation state, and freshness helpers for `antigravity_hook`."""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SAFE_ID_RE = re.compile(r"[^a-zA-Z0-9._-]+")
FRESHNESS_STALE_SECONDS = 7 * 24 * 3600
FRESHNESS_NOTICE_COOLDOWN = 24 * 3600


def is_exec_file(path: Path) -> bool:
    """Return True when `path` is an existing executable file."""
    return path.is_file() and os.access(path, os.X_OK)


def python_from_shebang(script: Path) -> Path | None:
    """Extract an executable Python path from a console-script shebang, or None."""
    if not script.is_file():
        return None
    try:
        first = script.read_text(encoding="utf-8", errors="ignore").splitlines()[0].strip()
    except (OSError, IndexError):
        return None
    if not first.startswith("#!"):
        return None
    parts = first[2:].strip().split()
    if not parts or parts[0].endswith("/env") or parts[0] in ("/bin/sh", "/usr/bin/env"):
        return None
    cand = Path(parts[0])
    return cand if is_exec_file(cand) else None


def candidate_rg_scripts(home: Path) -> list[Path]:
    """Return candidate repo-guard console-script paths in discovery priority order."""
    found = [Path(p) for name in ("repo-guard", "ai-repo") if (p := shutil.which(name))]
    found.extend([
        home / ".local" / "bin" / "repo-guard",
        Path("/opt/homebrew/bin/repo-guard"),
        Path("/usr/local/bin/repo-guard"),
    ])
    return found


def discover_repo_guard_python() -> Path | None:
    """Locate the Python interpreter that has `repo-guard` installed without hardcoded user paths."""
    env_py = os.environ.get("REPO_GUARD_PYTHON", "").strip()
    if env_py and is_exec_file(Path(env_py).expanduser()):
        return Path(env_py).expanduser()
    home = Path.home()
    directs = (
        home / ".local" / "share" / "uv" / "tools" / "repo-guard" / "bin" / "python",
        home / ".local" / "pipx" / "venvs" / "repo-guard" / "bin" / "python",
    )
    for cand in directs:
        if is_exec_file(cand):
            return cand
    for script in candidate_rg_scripts(home):
        py = python_from_shebang(script)
        if py is not None:
            return py
    return None


def ensure_repo_guard_runtime(script_file: Path, argv: list[str]) -> None:
    """Re-exec with the `repo-guard` Python runtime when invoked from a bare system `python3`."""
    if importlib.util.find_spec("agent_runtime") is not None:
        return
    if os.environ.get("_REPO_GUARD_HOOK_REEXEC") == "1":
        return
    py = discover_repo_guard_python()
    if py is not None and py.resolve() != Path(sys.executable).resolve():
        os.environ["_REPO_GUARD_HOOK_REEXEC"] = "1"
        os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
        os.execv(str(py), [str(py), str(script_file.resolve()), *argv])
    rg_bin = shutil.which("repo-guard") or shutil.which("ai-repo")
    if rg_bin and argv:
        os.environ["_REPO_GUARD_HOOK_REEXEC"] = "1"
        os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
        os.execv(rg_bin, [rg_bin, "hook", *argv, "--format", "antigravity"])


def read_stdin_json() -> dict[str, Any]:
    """Read hook payload JSON from stdin, returning `{}` on empty or invalid input."""
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def state_file_path(payload: dict[str, Any]) -> Path:
    """Resolve per-conversation hook state path under `artifactDirectoryPath/scratch/`."""
    art_dir = str(payload.get("artifactDirectoryPath") or "").strip()
    if art_dir:
        return Path(art_dir) / "scratch" / ".repo_guard_hook_state.json"
    conv_id = SAFE_ID_RE.sub("_", str(payload.get("conversationId") or "default"))[:80]
    return Path(tempfile.gettempdir()) / "repo_guard_agy_hooks" / f"{conv_id}.json"


def load_state(path: Path) -> dict[str, Any]:
    """Load persisted per-conversation hook state, returning defaults if absent."""
    default: dict[str, Any] = {
        "dirty_code_files": [], "pending_blockers": [], "pending_jit_hints": [],
        "notified_jit_files": [], "last_code_edit_at": 0.0, "last_verified_at": 0.0,
    }
    if not path.is_file():
        return default
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return {**default, **loaded} if isinstance(loaded, dict) else default
    except (OSError, json.JSONDecodeError):
        return default


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Atomically persist hook state JSON via unique temp file without raising on permission errors."""
    tmp_path: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".rg-hook-", suffix=".tmp")
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2)
            fh.flush()
        os.replace(tmp_path, path)
    except OSError:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
        return


def stale_days(raw_ts: Any, now: float) -> int | None:
    """Return age in whole days when ISO timestamp `raw_ts` exceeds freshness SLA, else None."""
    if not isinstance(raw_ts, str) or not raw_ts.strip():
        return None
    try:
        dt = datetime.datetime.fromisoformat(raw_ts.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    ts = (dt if dt.tzinfo is not None else dt.replace(tzinfo=datetime.timezone.utc)).timestamp()
    return int((now - ts) // 86400) if (now - ts) > FRESHNESS_STALE_SECONDS else None


def freshness_stale_reason(data: dict[str, Any], now: float) -> str:
    """Return a concise staleness/error reason from `update-state.json`, or empty string."""
    last_status = str(data.get("last_status") or "")
    if last_status in ("error", "failed"):
        return f"last scheduled security update status is '{last_status}'"
    run_days = stale_days(data.get("last_run_at"), now)
    if run_days is not None:
        return f"security feeds were last updated {run_days}d ago"
    feeds = data.get("feeds") if isinstance(data.get("feeds"), dict) else {}
    for name, info in feeds.items():
        age = stale_days(info.get("updated_at"), now) if isinstance(info, dict) else None
        if age is not None:
            return f"security feed '{name}' is {age}d old"
    return ""


def check_security_freshness_notice(home: Path | None = None) -> str | None:
    """Return a rate-limited (1/24h), zero-network notice if `update-state.json` is stale or failed."""
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    base_home = home if home is not None else Path.home()
    cache_dir = Path(override).expanduser().resolve() if override else (base_home / ".cache" / "repo-guard")
    state_file = cache_dir / "update-state.json"
    if not state_file.is_file():
        return None
    now = time.time()
    marker = cache_dir / ".freshness-notice-at"
    try:
        if marker.is_file() and (now - marker.stat().st_mtime) < FRESHNESS_NOTICE_COOLDOWN:
            return None
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    reason = freshness_stale_reason(data, now) if isinstance(data, dict) else ""
    if not reason:
        return None
    try:
        marker.write_text(str(now), encoding="utf-8")
    except OSError:
        return None
    return f"Security freshness advisory: {reason}. Run `repo-guard update` to refresh threat-intel feeds and scanners."


def format_blocker_section(blockers: list[dict[str, Any]]) -> str:
    """Format pending HIGH-severity security findings as an injectable alert section."""
    lines = [
        f"[repo-guard in-loop security alert] {len(blockers)} HIGH security finding(s) introduced in recent edit(s):"
    ]
    for b in blockers[:5]:
        fname = Path(str(b.get("file") or "")).name
        lines.append(
            f"  - {fname}:L{b.get('line', 0)} [{b.get('tag', 'security')}]: "
            f"{b.get('message', '')} | Fix: {b.get('remediation', '')}"
        )
    lines.append("Fix these blockers and re-verify with repo-guard before finishing.")
    return "\n".join(lines)


def build_pre_invocation_sections(
    blockers: list[dict[str, Any]], jit_hints: list[str], freshness_notice: str | None,
) -> list[str]:
    """Assemble injectable pre-invocation alert sections."""
    sections: list[str] = []
    if blockers:
        sections.append(format_blocker_section(blockers))
    if jit_hints:
        sections.append("\n".join(["[repo-guard JIT context]"] + [f"  - {hint}" for hint in jit_hints[:6]]))
    if freshness_notice:
        sections.append(f"[repo-guard security freshness]\n  - {freshness_notice}")
    return sections
