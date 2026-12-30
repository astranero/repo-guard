#!/usr/bin/env python3
"""
workbench_git — Atomic File IO, Path Sandboxing, Per-Repo Locks & Hardened Git-Diff Scope.

100% Python standard library. Every on-disk mutation uses sibling temp files,
mode preservation, fsync(), and os.replace() guarded by per-repository locks so
developer edits can never be truncated or corrupted.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

_LOGGER = logging.getLogger(__name__)
_REPO_LOCKS_GUARD = threading.Lock()
_REPO_LOCKS: dict[str, threading.Lock] = {}
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def repo_lock(root: Path) -> threading.Lock:
    """Return a per-repository threading.Lock keyed by resolved path."""
    key = str(root.resolve())
    with _REPO_LOCKS_GUARD:
        lock = _REPO_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _REPO_LOCKS[key] = lock
        return lock


def atomic_write_text(target: Path, content: str) -> None:
    """Write UTF-8 text atomically using sibling temp file + chmod + fsync + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    orig_mode = target.stat().st_mode & 0o777 if target.exists() else None
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp-rg-")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        if orig_mode is not None:
            os.chmod(tmp_path, orig_mode)
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError as cleanup_exc:
            _LOGGER.debug("Failed removing temp file %s: %s", tmp_path, cleanup_exc)
        raise


def sha256_text(text: str) -> str:
    """Return hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def safe_resolve_inside(root: Path, rel_path: str) -> Path:
    """Resolve `rel_path` strictly inside `root` or raise PermissionError."""
    base = root.resolve()
    clean = str(rel_path or "").strip().lstrip("/")
    if not clean:
        raise ValueError("Missing file path")
    target = (base / clean).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise PermissionError("Path traversal outside repository root is forbidden") from exc
    return target


def load_json_dict(path: Path) -> dict[str, Any] | None:
    """Safely load a JSON object from `path`, returning None if absent or invalid."""
    if not path.is_file():
        return None
    loaded: Any = None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        _LOGGER.debug("Failed loading JSON object from %s: %s", path, exc)
    return loaded if isinstance(loaded, dict) else None


def run_git(root: Path, args: list[str], timeout: float = 5.0) -> tuple[int, str]:
    """Run git with neutralized path-quoting, prefix, and fsmonitor overrides."""
    cmd = [
        "git",
        "-c", "core.quotePath=false",
        "-c", "diff.noprefix=false",
        "-c", "core.fsmonitor=false",
        *args,
    ]
    rc, stdout = 1, ""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        rc, stdout = proc.returncode, proc.stdout
    except (OSError, subprocess.SubprocessError) as exc:
        _LOGGER.debug("git %s failed in %s: %s", " ".join(args), root, exc)
    return rc, stdout


def _resolve_diff_args(root: Path, base: str) -> list[str]:
    """Build `git diff` arguments for the requested comparison base."""
    diff_args = ["diff", "--unified=0", "--no-renames"]
    if base == "main":
        rc_m, _ = run_git(root, ["rev-parse", "--verify", "main"])
        ref = "main" if rc_m == 0 else "master"
        diff_args.append(f"{ref}...HEAD")
    elif base == "head":
        diff_args.append("HEAD~1..HEAD")
    else:
        diff_args.append("HEAD")
    return diff_args


def _parse_hunk_span(line: str) -> list[int] | None:
    """Parse a unified-diff `@@` header into a `[start, end]` line span."""
    m = _HUNK_RE.match(line)
    if not m:
        return None
    start = int(m.group(1))
    count = int(m.group(2)) if m.group(2) is not None else 1
    end = start + max(0, count - 1) if count > 0 else start
    return [start, end]


def _parse_diff_hunks(diff_out: str) -> dict[str, list[list[int]]]:
    """Extract per-file changed line spans from unified=0 git diff output."""
    changed: dict[str, list[list[int]]] = {}
    cur_file: str | None = None
    for line in diff_out.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
            changed.setdefault(cur_file, [])
        elif line.startswith("+++ /dev/null"):
            cur_file = None
        elif cur_file and line.startswith("@@ "):
            span = _parse_hunk_span(line)
            if span is not None:
                changed[cur_file].append(span)
    return changed


def _add_untracked_files(changed: dict[str, list[list[int]]], dirty_lines: list[str]) -> None:
    """Include untracked working-tree files from `git status --porcelain`."""
    for st_line in dirty_lines:
        if not st_line.startswith("?? "):
            continue
        rel = st_line[3:].strip().strip('"')
        if rel:
            changed.setdefault(rel, [[1, 999999]])


def get_git_diff_scope(project_path: Path | str, base: str = "working") -> dict[str, Any]:
    """Return active branch, dirty status, and exact changed line spans per POSIX file."""
    root = Path(project_path).expanduser().resolve()
    rc_br, out_br = run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if rc_br != 0:
        return {
            "ok": True, "available": False, "branch": "", "dirty": False,
            "base": base, "changed_files": {}, "total_changed_files": 0,
        }
    branch = out_br.strip()
    rc_st, out_st = run_git(root, ["status", "--porcelain=v1", "-uall"])
    dirty_lines = [ln for ln in out_st.splitlines() if ln.strip()] if rc_st == 0 else []

    rc_diff, diff_out = run_git(root, _resolve_diff_args(root, base))
    if rc_diff != 0 and base == "working":
        rc_diff, diff_out = run_git(root, ["diff", "--unified=0", "--no-renames"])

    changed = _parse_diff_hunks(diff_out)
    if base == "working":
        _add_untracked_files(changed, dirty_lines)

    return {
        "ok": True,
        "available": True,
        "branch": branch,
        "dirty": bool(dirty_lines),
        "base": base,
        "changed_files": changed,
        "total_changed_files": len(changed),
    }
