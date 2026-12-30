#!/usr/bin/env python3
"""
analysis_cache — Lossless, content-addressed SQLite cache for per-file AST analysis.

Speeds up repeat local scans, IDE file-watcher re-scans, and agent `PostToolUse`
hooks by caching per-file `SlopFinding` lists keyed strictly by:
  - Engine fingerprint (SHA-256 of detector source files + HAS_TS/HAS_LIBCST flags)
  - Detector kind (`python` | `universal`)
  - Effective config + taste profile hash
  - POSIX relative path (governs test-file and language rules)
  - Exact raw file content SHA-256 (never mtime-only)

Any edit to source code, `.repo-guard/config.json`, taste baseline, or detector code
invalidates affected entries automatically. All SQLite errors degrade gracefully
to a cache miss so scans never fail on read-only or sandboxed filesystems.
"""
from __future__ import annotations

import functools
import hashlib
import json
import logging
import os
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any

from slop_models import SlopFinding

_LOGGER = logging.getLogger(__name__)
_SCHEMA_VERSION = "v1"
_MAX_ENTRIES = 50_000
_ENGINE_FILES = (
    "analysis_cache.py",
    "cognitive_complexity.py",
    "cognitive_rules.py",
    "secret_engine.py",
    "security_feeds.py",
    "security_rule_catalog.py",
    "security_rules.py",
    "slop_models.py",
    "slop_python.py",
    "slop_python_checks.py",
    "slop_security.py",
    "slop_universal.py",
    "ts_engine.py",
    "ts_queries.py",
)


def is_cache_enabled() -> bool:
    """Return False when `REPO_GUARD_NO_CACHE` is set to a truthy value."""
    val = os.environ.get("REPO_GUARD_NO_CACHE", "").strip().lower()
    return val not in ("1", "true", "yes", "on")


def _cache_db_path() -> Path:
    """Resolve user-scoped SQLite cache path (never polluting scanned repos)."""
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    if override:
        base = Path(override).expanduser().resolve()
    else:
        base = Path.home() / ".cache" / "repo-guard"
    try:
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        return base / f"ast-cache-{_SCHEMA_VERSION}.sqlite"
    except OSError:
        uid = getattr(os, "getuid", lambda: "user")()
        fallback = Path(tempfile.gettempdir()) / f"repo-guard-{uid}"
        fallback.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fallback / f"ast-cache-{_SCHEMA_VERSION}.sqlite"


@functools.lru_cache(maxsize=1)
def _source_files_fingerprint() -> str:
    """Hash all detector engine source files once per process."""
    hasher = hashlib.sha256()
    hasher.update(f"schema={_SCHEMA_VERSION}".encode("utf-8"))
    src_dir = Path(__file__).resolve().parent
    for fname in _ENGINE_FILES:
        fpath = src_dir / fname
        if fpath.is_file():
            try:
                hasher.update(fname.encode("utf-8"))
                hasher.update(fpath.read_bytes())
            except OSError as exc:
                _LOGGER.debug("Skip engine fingerprint read for %s: %s", fname, exc)
    return hasher.hexdigest()[:20]


def engine_fingerprint() -> str:
    """Return a deterministic fingerprint of detector code, parser flags, and active feeds."""
    import security_feeds
    import ts_engine

    return f"{_source_files_fingerprint()}-ts{int(bool(ts_engine.HAS_TS))}-{security_feeds.feeds_digest()}"


def config_fingerprint(cfg: dict[str, Any] | None, taste: dict[str, Any] | None = None) -> str:
    """Hash effective detector config and taste baseline deterministically."""
    payload = json.dumps(
        {"cfg": cfg or {}, "taste": taste or {}},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def content_hash(raw_bytes: bytes) -> str:
    """Compute SHA-256 digest of exact file bytes."""
    return hashlib.sha256(raw_bytes).hexdigest()


def _serialize_findings(findings: list[SlopFinding]) -> str:
    """Serialize `SlopFinding` objects losslessly into compact JSON."""
    rows = [
        [f.severity, f.category, f.message, f.file, int(f.line), float(f.confidence)]
        for f in findings
    ]
    return json.dumps(rows, separators=(",", ":"))


def _deserialize_findings(raw_json: str) -> list[SlopFinding]:
    """Restore exact `SlopFinding` instances from compact JSON."""
    rows = json.loads(raw_json)
    return [
        SlopFinding(
            severity=str(r[0]),
            category=str(r[1]),
            message=str(r[2]),
            file=str(r[3]),
            line=int(r[4]),
            confidence=float(r[5]),
        )
        for r in rows
    ]


class AnalysisCache:
    """Lightweight WAL-mode SQLite connection for one batch scan."""

    def __init__(self, *, enabled: bool | None = None) -> None:
        self.enabled = is_cache_enabled() if enabled is None else enabled
        self._conn: sqlite3.Connection | None = None
        self._pending: list[tuple[str, str, int]] = []
        self._touched: dict[str, int] = {}
        self.hits = 0
        self.misses = 0
        if self.enabled:
            self._open()

    def _open(self) -> None:
        conn: sqlite3.Connection | None = None
        try:
            db_path = _cache_db_path()
            is_new = not db_path.exists()
            conn = sqlite3.connect(str(db_path), timeout=3.0)
            conn.execute("PRAGMA busy_timeout=3000")
            if is_new:
                conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS file_findings (
                    cache_key TEXT PRIMARY KEY,
                    payload   TEXT NOT NULL,
                    last_used INTEGER NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_file_findings_last_used ON file_findings(last_used)")
            self._conn = conn
        except (sqlite3.Error, OSError) as exc:
            _LOGGER.debug("SQLite analysis cache unavailable: %s", exc)
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.Error as close_exc:
                    _LOGGER.debug("SQLite cache failed-open close error: %s", close_exc)
            self._conn = None

    def make_key(
        self,
        detector: str,
        cfg_fp: str,
        rel_path: str,
        raw_bytes: bytes,
    ) -> str:
        """Build a collision-free composite key for one file analysis."""
        return "|".join((
            engine_fingerprint(),
            detector,
            cfg_fp,
            rel_path.replace("\\", "/"),
            content_hash(raw_bytes),
        ))

    def get(self, key: str) -> list[SlopFinding] | None:
        """Return cached findings for `key`, or `None` on miss/error."""
        if self._conn is None:
            return None
        try:
            row = self._conn.execute(
                "SELECT payload FROM file_findings WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if row is None:
                self.misses += 1
                return None
            self.hits += 1
            self._touched[key] = int(time.time())
            return _deserialize_findings(row[0])
        except (sqlite3.Error, json.JSONDecodeError, ValueError, IndexError, TypeError) as exc:
            _LOGGER.debug("SQLite cache read failed for %s: %s", key, exc)
            return None

    def put(self, key: str, findings: list[SlopFinding]) -> None:
        """Queue a cache write to be flushed atomically on `close()`."""
        if self._conn is None:
            return
        try:
            self._pending.append((key, _serialize_findings(findings), int(time.time())))
        except (TypeError, ValueError) as exc:
            _LOGGER.debug("SQLite cache serialize skipped for %s: %s", key, exc)

    def flush(self) -> None:
        """Commit queued writes and LRU touches, and prune oldest entries if cache exceeds cap."""
        if self._conn is None or (not self._pending and not self._touched):
            return
        try:
            with self._conn:
                if self._pending:
                    self._conn.executemany(
                        "INSERT OR REPLACE INTO file_findings (cache_key, payload, last_used) VALUES (?, ?, ?)",
                        self._pending,
                    )
                if self._touched:
                    self._conn.executemany(
                        "UPDATE file_findings SET last_used = ? WHERE cache_key = ?",
                        [(ts, k) for k, ts in self._touched.items()],
                    )
            self._pending.clear()
            self._touched.clear()
            count_row = self._conn.execute("SELECT COUNT(*) FROM file_findings").fetchone()
            if count_row and count_row[0] > _MAX_ENTRIES:
                excess = int(count_row[0]) - _MAX_ENTRIES + 2000
                with self._conn:
                    self._conn.execute(
                        "DELETE FROM file_findings WHERE cache_key IN ("
                        "SELECT cache_key FROM file_findings ORDER BY last_used ASC LIMIT ?)",
                        (excess,),
                    )
                self._conn.execute("PRAGMA incremental_vacuum(200)")
        except (sqlite3.Error, OSError) as exc:
            _LOGGER.debug("SQLite cache flush failed: %s", exc)
            self._pending.clear()
            self._touched.clear()

    def close(self) -> None:
        """Flush pending entries and close the SQLite connection."""
        conn = self._conn
        if conn is None:
            return
        try:
            self.flush()
        except (sqlite3.Error, OSError) as exc:
            _LOGGER.debug("SQLite cache close flush error: %s", exc)
        finally:
            self._conn = None
            try:
                conn.close()
            except sqlite3.Error as close_exc:
                _LOGGER.debug("SQLite cache close error: %s", close_exc)

    def __enter__(self) -> AnalysisCache:
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()
