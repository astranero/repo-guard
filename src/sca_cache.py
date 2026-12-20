#!/usr/bin/env python3
"""sca_cache — Bounded in-memory and atomic disk TTL cache for OSV SCA responses."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import tempfile
import threading
import time
from pathlib import Path

OSV_BATCH_TTL = 15 * 60    # 15 minutes
OSV_DETAIL_TTL = 6 * 3600  # 6 hours
_MEM_CACHE_MAX = 512

_CACHE_LOCK = threading.Lock()
_MEM_CACHE: dict[str, tuple[float, object]] = {}


def osv_cache_dir() -> Path:
    """Return the disk cache directory for OSV batch and advisory detail responses."""
    return Path(tempfile.gettempdir()) / "repo-guard-cache" / "osv"


def cache_disabled() -> bool:
    """Return True if the user explicitly opted out of caching via environment."""
    return os.environ.get("REPO_GUARD_NO_CACHE", "").strip().lower() in ("1", "true", "yes")


def _mem_cache_put_locked(cache_key: str, ts: float, value: object) -> None:
    """Insert an entry into `_MEM_CACHE` (caller holds `_CACHE_LOCK`), bounding size."""
    if len(_MEM_CACHE) >= _MEM_CACHE_MAX and cache_key not in _MEM_CACHE:
        oldest_key = min(_MEM_CACHE, key=lambda k: _MEM_CACHE[k][0])
        _MEM_CACHE.pop(oldest_key, None)
    _MEM_CACHE[cache_key] = (ts, copy.deepcopy(value))


def cache_get(cache_key: str, ttl: float) -> object:
    """Fetch a fresh cached JSON payload from memory or disk, or return None."""
    now = time.time()
    with _CACHE_LOCK:
        hit = _MEM_CACHE.get(cache_key)
        if hit is not None:
            if (now - hit[0]) < ttl:
                return copy.deepcopy(hit[1])
            _MEM_CACHE.pop(cache_key, None)
    path = osv_cache_dir() / f"{cache_key}.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        ts = float(payload.get("ts", 0.0))
        if (now - ts) >= ttl or "value" not in payload:
            return None
        value = payload["value"]
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    with _CACHE_LOCK:
        _mem_cache_put_locked(cache_key, ts, value)
    return copy.deepcopy(value)


def cache_set(cache_key: str, value: object) -> None:
    """Persist a JSON-serializable payload to both memory and atomic disk cache."""
    ts = time.time()
    with _CACHE_LOCK:
        _mem_cache_put_locked(cache_key, ts, value)
    cache_dir = osv_cache_dir()
    tmp_path = cache_dir / f".tmp-{os.getpid()}-{threading.get_ident()}-{cache_key}.json"
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(
            json.dumps({"ts": ts, "value": value}, separators=(",", ":")),
            encoding="utf-8",
        )
        tmp_path.replace(cache_dir / f"{cache_key}.json")
    except OSError:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)


def batch_cache_key(deps: list) -> str:
    """Compute a deterministic SHA-256 key from sorted `(ecosystem, name, version)` tuples."""
    canonical = sorted((str(eco), str(name), str(ver)) for eco, name, ver in deps)
    digest = hashlib.sha256(
        json.dumps(canonical, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"batch-{digest}"


def dep_slot_key(dep: tuple) -> str:
    """Return a JSON string key uniquely identifying one `(ecosystem, name, version)` tuple."""
    return json.dumps([str(dep[0]), str(dep[1]), str(dep[2])], separators=(",", ":"))


def detail_cache_key(vuln_id: str, pkg_name: str) -> str:
    """Compute a deterministic SHA-256 key for an OSV advisory detail lookup."""
    raw = json.dumps([vuln_id, pkg_name], separators=(",", ":")).encode("utf-8")
    return f"vuln-{hashlib.sha256(raw).hexdigest()}"


def load_cached_batch(cache_key: str, capped: list) -> list | None:
    """Return cached OSV batch results aligned to `capped` order, or None on miss."""
    cached = cache_get(cache_key, OSV_BATCH_TTL)
    if not isinstance(cached, dict):
        return None
    keys = [dep_slot_key(dep) for dep in capped]
    if not all(k in cached for k in keys):
        return None
    return [cached[k] for k in keys]


__all__ = [
    "OSV_BATCH_TTL",
    "OSV_DETAIL_TTL",
    "batch_cache_key",
    "cache_disabled",
    "cache_get",
    "cache_set",
    "dep_slot_key",
    "detail_cache_key",
    "load_cached_batch",
    "osv_cache_dir",
]
