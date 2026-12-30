#!/usr/bin/env python3
"""
contract_cache — Lossless SQLite caches for contract tool diffs and service-boundary scans.

Provides thread-safe, multi-process-safe SQLite WAL caches (`ToolDiffCache` and
`BoundaryScanCache`) with schema versioning, wrapper-script-aware executable
fingerprinting, UTC `x-sunset` refresh on hit, and deterministic connection cleanup.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import bridge_registry

_ORIG_RUN_CLI_TOOL = bridge_registry.run_cli_tool
_SCHEMA_VER = "v2"
_DB_USER_VER = 2
_MAX_CACHE_ROWS = 40_000
_WRAPPER_HASH_MAX_BYTES = 65_536


def is_cache_enabled() -> bool:
    """Return False when `REPO_GUARD_NO_CACHE` is set to a truthy value."""
    return os.environ.get("REPO_GUARD_NO_CACHE", "").strip().lower() not in ("1", "true", "yes", "on")


def _cache_dir() -> Path:
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    base = Path(override).expanduser().resolve() if override else (Path.home() / ".cache" / "repo-guard")
    try:
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        return base
    except OSError:
        uid = getattr(os, "getuid", lambda: "user")()
        fb = Path(tempfile.gettempdir()) / f"repo-guard-{uid}"
        fb.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fb


def _ensure_kv_schema(conn: sqlite3.Connection) -> None:
    row = conn.execute("PRAGMA user_version").fetchone()
    if row and int(row[0]) == _DB_USER_VER:
        return
    if not row or int(row[0]) == 0:
        conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL, ts INTEGER NOT NULL)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_kv_ts ON kv(ts)")
        conn.execute("PRAGMA user_version = 2")
        conn.execute("COMMIT")
    except sqlite3.Error:
        conn.execute("ROLLBACK")
        raise


def _open_kv_db(filename: str, *, check_same_thread: bool = True) -> sqlite3.Connection | None:
    if not is_cache_enabled():
        return None
    conn: sqlite3.Connection | None = None
    try:
        db = _cache_dir() / filename
        conn = sqlite3.connect(str(db), timeout=5.0, isolation_level=None, check_same_thread=check_same_thread)
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA synchronous=NORMAL")
        _ensure_kv_schema(conn)
        return conn
    except (sqlite3.Error, OSError):
        if conn is not None:
            conn.close()
        return None


def _prune_kv_if_needed(conn: sqlite3.Connection) -> None:
    cnt = conn.execute("SELECT COUNT(*) FROM kv").fetchone()
    if cnt and int(cnt[0]) > _MAX_CACHE_ROWS:
        excess = int(cnt[0]) - _MAX_CACHE_ROWS + 2000
        conn.execute("DELETE FROM kv WHERE k IN (SELECT k FROM kv ORDER BY ts ASC LIMIT ?)", (excess,))


def _flush_and_close_kv(conn: sqlite3.Connection | None, pending: list[tuple[str, str, int]]) -> None:
    if conn is None:
        return
    try:
        if pending:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.executemany("INSERT OR REPLACE INTO kv (k, v, ts) VALUES (?, ?, ?)", pending)
                _prune_kv_if_needed(conn)
                conn.execute("COMMIT")
            except sqlite3.Error:
                conn.execute("ROLLBACK")
            pending.clear()
    except (sqlite3.Error, OSError):
        pass
    finally:
        try:
            conn.close()
        except (sqlite3.Error, OSError):
            pass


def _tool_is_real_and_unmocked(tool_name: str) -> str | None:
    if not is_cache_enabled() or bridge_registry.run_cli_tool is not _ORIG_RUN_CLI_TOOL:
        return None
    exe = shutil.which(tool_name)
    if not exe:
        return None
    try:
        resolved = Path(exe).resolve()
        st = resolved.stat()
        extra = ""
        if st.st_size <= _WRAPPER_HASH_MAX_BYTES:
            extra = ":" + hashlib.sha256(resolved.read_bytes()).hexdigest()[:12]
    except OSError:
        return None
    return f"{resolved}:{st.st_mtime_ns}:{st.st_size}{extra}"


def _refresh_cached_sunsets(kind: str, new_file: Path, cached: dict[str, Any]) -> None:
    if kind != "openapi":
        return
    try:
        if b"x-sunset" not in new_file.read_bytes():
            cached["diff"]["expired_sunsets"] = []
            return
    except OSError:
        return
    from datetime import datetime, timezone

    import contract_guard as _cg

    spec = _cg.load_openapi_spec(new_file)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    paths = spec.get("paths") if isinstance(spec.get("paths"), dict) else {}
    cached["diff"]["expired_sunsets"] = _cg.check_sunset_expiry(paths, today)


class ToolDiffCache:
    """Per-run batch SQLite cache + once-per-run tool resolution for `run_catalog_diff`."""

    def __init__(self) -> None:
        self._conn = _open_kv_db(f"contract-tools-{_SCHEMA_VER}.sqlite", check_same_thread=False)
        self._lock = threading.Lock()
        self._pending: list[tuple[str, str, int]] = []
        self._tool_sigs: dict[str, str | None] = {}
        self._which_cache: dict[str, str | None] = {}

    def which(self, tool_name: str) -> str | None:
        """Resolve an executable on PATH once per cache instance."""
        with self._lock:
            if tool_name not in self._which_cache:
                self._which_cache[tool_name] = shutil.which(tool_name)
            return self._which_cache[tool_name]

    def tool_key(self, tool_name: str, old_hash: str, new_hash: str) -> str | None:
        """Build a versioned cache key for a real unmocked external contract tool."""
        if not old_hash or not new_hash:
            return None
        with self._lock:
            if tool_name not in self._tool_sigs:
                self._tool_sigs[tool_name] = _tool_is_real_and_unmocked(tool_name)
            exe_sig = self._tool_sigs[tool_name]
        if not exe_sig:
            return None
        raw = f"{_SCHEMA_VER}|{tool_name}|{exe_sig}|{old_hash}|{new_hash}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def get(self, key: str | None) -> dict[str, Any] | None:
        """Fetch one cached tool diff payload by key, or None on miss/error."""
        if not key or self._conn is None:
            return None
        with self._lock:
            try:
                row = self._conn.execute("SELECT v FROM kv WHERE k = ?", (key,)).fetchone()
                return json.loads(row[0]) if row else None
            except (sqlite3.Error, json.JSONDecodeError, OSError):
                return None

    def put(self, key: str | None, payload: dict[str, Any]) -> None:
        """Queue one tool diff payload to be batch-flushed on close."""
        if not key or self._conn is None:
            return
        try:
            encoded = json.dumps(payload, separators=(",", ":"))
        except (TypeError, ValueError):
            return
        with self._lock:
            self._pending.append((key, encoded, int(time.time())))

    def close(self) -> None:
        """Flush pending writes atomically and close the SQLite connection."""
        _flush_and_close_kv(self._conn, self._pending)
        self._conn = None

    def __enter__(self) -> ToolDiffCache:
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()


def _unchanged_asyncapi_fast(
    new_file: Path, policy_mode: str, tool_cache: ToolDiffCache | None = None,
) -> dict[str, Any] | None:
    if policy_mode in ("builtin", "strict") or bridge_registry.run_cli_tool is not _ORIG_RUN_CLI_TOOL:
        return None
    which_fn = tool_cache.which if tool_cache is not None else shutil.which
    if which_fn("asyncapi") or which_fn("api-smart-diff"):
        return None
    import asyncapi_guard as _ag

    spec = _ag.load_asyncapi_spec(new_file)
    info = spec.get("info") if isinstance(spec.get("info"), dict) else {}
    ver = str(info.get("version") or "")
    return {
        "tool": "asyncapi",
        "diff": {
            "passed": True, "engine": "builtin", "degraded": True,
            "tool_error": "", "breaking_changes": [], "tool": "asyncapi",
        },
        "old_version": ver, "new_version": ver, "major_bumped": False,
    }


def _diff_fn_unmocked(kind: str) -> bool:
    if kind not in ("openapi", "proto"):
        return True
    import contract_guard as _cg

    fn = _cg.diff_openapi_specs if kind == "openapi" else _cg.diff_proto_schemas
    return getattr(fn, "__module__", "") == "contract_guard"


def _compute_pair_hashes(
    kind: str, old_file: Path, new_file: Path, anchors: tuple[Path, Path], precomputed_new_hash: str | None,
) -> tuple[str, str, bool]:
    import contract_perf as _cp

    if old_file == new_file and precomputed_new_hash:
        return precomputed_new_hash, precomputed_new_hash, False
    old_h, _, _, old_trunc = _cp.compute_contract_closure_details(old_file, kind, anchors[0])
    if old_file == new_file:
        return ("" if old_trunc else old_h), ("" if old_trunc else old_h), old_trunc
    if precomputed_new_hash:
        new_h, new_trunc = precomputed_new_hash, False
    else:
        new_h, _, _, new_trunc = _cp.compute_contract_closure_details(new_file, kind, anchors[1])
    truncated = old_trunc or new_trunc
    if truncated:
        return "", "", True
    return old_h, new_h, old_h != new_h


def _make_cache_key(
    kind: str, old_hash: str, new_hash: str, policy_mode: str, tool_cache: ToolDiffCache | None,
) -> tuple[str, str | None]:
    tool_name = "oasdiff" if kind == "openapi" else ("buf" if kind == "proto" else "")
    if not tool_name or policy_mode == "builtin" or tool_cache is None or not _diff_fn_unmocked(kind):
        return tool_name, None
    return tool_name, tool_cache.tool_key(tool_name, old_hash, new_hash)


def _lookup_cached_diff(
    tool_cache: ToolDiffCache | None, cache_key: str | None, tool_name: str, kind: str, new_file: Path,
) -> dict[str, Any] | None:
    if not cache_key or tool_cache is None:
        return None
    cached = tool_cache.get(cache_key)
    if isinstance(cached, dict) and cached.get("diff", {}).get("engine") == tool_name:
        _refresh_cached_sunsets(kind, new_file, cached)
        return cached
    return None


def _store_cached_diff(
    tool_cache: ToolDiffCache | None, cache_key: str | None, tool_name: str, info: dict[str, Any],
) -> None:
    if not cache_key or tool_cache is None:
        return
    diff = info["diff"]
    if not diff.get("degraded") and diff.get("engine") == tool_name:
        tool_cache.put(cache_key, info)


@dataclass(frozen=True)
class ContractPairRequest:
    """Grouped parameters for one cached contract diff pair."""

    kind: str
    old_file: Path
    new_file: Path
    anchors: tuple[Path, Path]
    bridge_policy: Any = None
    precomputed_new_hash: str | None = None


def cached_diff_contract_pair(
    req: ContractPairRequest,
    diff_fn: Callable[[str, Path, Path, Any], dict[str, Any]],
    *,
    tool_cache: ToolDiffCache | None = None,
) -> tuple[dict[str, Any], bool]:
    """Run `diff_fn` with closure-hash SQLite caching and identical-closure fast path."""
    old_hash, new_hash, closure_changed = _compute_pair_hashes(
        req.kind, req.old_file, req.new_file, req.anchors, req.precomputed_new_hash,
    )
    policy_mode = getattr(req.bridge_policy, "mode", "auto") if req.bridge_policy is not None else "auto"
    tool_name, cache_key = _make_cache_key(req.kind, old_hash, new_hash, policy_mode, tool_cache)
    cached = _lookup_cached_diff(tool_cache, cache_key, tool_name, req.kind, req.new_file)
    if cached is not None:
        return cached, closure_changed
    if not closure_changed and req.kind == "asyncapi" and _diff_fn_unmocked(req.kind):
        fast = _unchanged_asyncapi_fast(req.new_file, policy_mode, tool_cache)
        if fast is not None:
            return fast, False
    info = diff_fn(req.kind, req.old_file, req.new_file, req.bridge_policy)
    _store_cached_diff(tool_cache, cache_key, tool_name, info)
    return info, closure_changed


def scan_boundary_file_cached(
    cache: BoundaryScanCache | None,
    rel_posix: str,
    text: str,
    scanner: Callable[[str, str], tuple[list[tuple[int, str, str]], list[tuple[int, str]]]],
) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    """Read or compute `(imports, envs)` for one source file using content-addressed cache."""
    if cache is None:
        return scanner(rel_posix, text)
    ckey = cache.make_key(rel_posix, text)
    cached = cache.get(ckey)
    if cached is not None:
        return cached
    imports, envs = scanner(rel_posix, text)
    cache.put(ckey, imports, envs)
    return imports, envs


@functools.lru_cache(maxsize=1)
def boundary_engine_fp() -> str:
    """Fingerprint `service_boundaries.py` & `boundary_scanners.py` once per process for lossless cache invalidation."""
    h = hashlib.sha256(f"boundary-{_SCHEMA_VER}".encode("utf-8"))
    for fname in ("service_boundaries.py", "boundary_scanners.py"):
        src = Path(__file__).resolve().parent / fname
        if src.is_file():
            try:
                h.update(src.read_bytes())
            except OSError:
                pass
    return h.hexdigest()[:16]


class BoundaryScanCache:
    """Lossless content-addressed SQLite cache for per-file `(imports, envs)` extraction."""

    def __init__(self) -> None:
        self._conn = _open_kv_db(f"boundary-scan-{_SCHEMA_VER}.sqlite")
        self._pending: list[tuple[str, str, int]] = []
        self._fp = boundary_engine_fp()

    def make_key(self, rel_posix: str, text: str) -> str:
        """Compute a content-addressed key for one source file."""
        digest = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
        return f"{self._fp}|{rel_posix}|{digest}"

    def get(self, key: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]] | None:
        """Fetch cached `(imports, envs)` for one file, or None on miss/error."""
        if self._conn is None:
            return None
        try:
            row = self._conn.execute("SELECT v FROM kv WHERE k = ?", (key,)).fetchone()
            if row is None:
                return None
            data = json.loads(row[0])
            imports = [(int(r[0]), str(r[1]), str(r[2])) for r in data[0]]
            envs = [(int(r[0]), str(r[1])) for r in data[1]]
            return imports, envs
        except (sqlite3.Error, json.JSONDecodeError, ValueError, IndexError, TypeError):
            return None

    def put(self, key: str, imports: list[tuple[int, str, str]], envs: list[tuple[int, str]]) -> None:
        """Queue extracted `(imports, envs)` to be batch-flushed on close."""
        if self._conn is None:
            return
        try:
            payload = json.dumps([imports, envs], separators=(",", ":"))
            self._pending.append((key, payload, int(time.time())))
        except (TypeError, ValueError):
            pass

    def close(self) -> None:
        """Flush pending boundary-scan rows atomically and close SQLite."""
        _flush_and_close_kv(self._conn, self._pending)
        self._conn = None

    def __enter__(self) -> BoundaryScanCache:
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()
