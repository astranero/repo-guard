#!/usr/bin/env python3
"""
reachability_feeds — HTTPS CISA KEV & FIRST EPSS v4 Feed Client with 24h Atomic Disk Cache.

Separated from `reachability.py` so call-graph import/symbol reachability and SSVC
prioritization stay focused and concise while supporting deterministic offline fallbacks.
"""
from __future__ import annotations

import http.client
import json
import ssl
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable

import security_feeds

CISA_KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
FIRST_EPSS_URL = "https://api.first.org/data/v1/epss?cve="
CACHE_TTL_SECONDS = 86_400  # 24h
HTTP_TIMEOUT = 10

# Compact offline snapshot of high-profile CISA KEV CVEs (used only when network is disabled/offline).
BUNDLED_KEV_SNAPSHOT = frozenset({
    "CVE-2021-44228", "CVE-2022-22965", "CVE-2023-38545",
    "CVE-2023-44487", "CVE-2024-21626", "CVE-2024-3400",
    "CVE-2024-4577", "CVE-2025-24813", "CVE-2025-32433",
})


def cache_dir() -> Path:
    """Return local user-scoped cache directory for 24h KEV/EPSS feeds."""
    return security_feeds.cache_root()


def read_kev_cache(cache_file: Path, *, max_age: float | None = CACHE_TTL_SECONDS) -> set[str] | None:
    """Return cached KEV CVE IDs if `cache_file` is readable and within `max_age` (None = any age)."""
    if not cache_file.is_file():
        return None
    try:
        if max_age is not None and (time.time() - cache_file.stat().st_mtime) >= max_age:
            return None
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        cves = {str(c).upper() for c in (data.get("cves") or ()) if c}
        return cves or None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def write_kev_cache(cache_file: Path, cves: set[str]) -> None:
    """Atomically persist fetched KEV CVE IDs to disk cache, ignoring I/O errors."""
    try:
        security_feeds.atomic_write_json(cache_file, {"cves": sorted(cves)})
    except OSError:
        return


def https_get_json(url: str, timeout: float = HTTP_TIMEOUT) -> dict[str, Any] | None:
    """Fetch JSON strictly over HTTPS (never permits file:// or custom URI schemes)."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return None
    target = parsed.path or "/"
    if parsed.query:
        target = f"{target}?{parsed.query}"
    conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
        parsed.hostname, parsed.port or 443, timeout=timeout, context=ssl.create_default_context()
    )
    try:
        conn.request("GET", target, headers={"Accept": "application/json", "User-Agent": "repo-guard/3.0"})
        resp = conn.getresponse()
        if resp.status != 200:
            return None
        payload = json.loads(resp.read().decode("utf-8"))
        return payload if isinstance(payload, dict) else None
    except (http.client.HTTPException, OSError, ValueError):
        return None
    finally:
        conn.close()


def fetch_kev_set(
    *,
    allow_network: bool = True,
    http_get: Callable[[str], dict[str, Any] | None] | None = None,
) -> set[str]:
    """Return the set of CISA KEV CVE IDs (24h cached, stale-disk fallback before bundled snapshot)."""
    getter = http_get or https_get_json
    cache_file = cache_dir() / "cisa-kev.json"
    cached = read_kev_cache(cache_file, max_age=CACHE_TTL_SECONDS)
    if cached is not None:
        return cached
    if allow_network:
        payload = getter(CISA_KEV_URL)
        if payload:
            cves = {
                str(v.get("cveID")).upper()
                for v in (payload.get("vulnerabilities") or ())
                if isinstance(v, dict) and v.get("cveID")
            }
            if cves:
                write_kev_cache(cache_file, cves)
                return cves
    stale = read_kev_cache(cache_file, max_age=None)
    if stale is not None:
        return stale
    return set(BUNDLED_KEV_SNAPSHOT)


def _fetch_epss_batch(
    batch: list[str],
    getter: Callable[[str], dict[str, Any] | None],
) -> dict[str, float] | None:
    """Fetch one FIRST EPSS batch URL; return None on network or parse failure."""
    payload = getter(FIRST_EPSS_URL + ",".join(batch))
    if payload is None:
        return None
    batch_scores: dict[str, float] = {}
    for row in payload.get("data") or ():
        if isinstance(row, dict) and row.get("cve") and row.get("epss") is not None:
            batch_scores[str(row["cve"]).upper()] = round(float(row["epss"]), 4)
    return batch_scores


def read_epss_disk_cache(cache_file: Path) -> dict[str, dict[str, float]]:
    """Load persisted EPSS score entries `{cve: {'score': float, 'ts': float}}` safely."""
    raw = security_feeds.read_json_file(cache_file)
    entries = raw.get("scores") if isinstance(raw, dict) else None
    if not isinstance(entries, dict):
        return {}
    out: dict[str, dict[str, float]] = {}
    for cve, meta in entries.items():
        if isinstance(meta, dict) and isinstance(meta.get("score"), (int, float)):
            out[str(cve).upper()] = {"score": float(meta["score"]), "ts": float(meta.get("ts") or 0.0)}
    return out


def write_epss_disk_cache(cache_file: Path, entries: dict[str, dict[str, float]]) -> None:
    """Persist up to 2,000 most-recent EPSS cache entries atomically, ignoring I/O errors."""
    ordered = sorted(entries.items(), key=lambda kv: kv[1].get("ts", 0.0), reverse=True)[:2000]
    try:
        security_feeds.atomic_write_json(cache_file, {"scores": dict(ordered)})
    except OSError:
        return


def _fetch_missing_epss(
    missing: list[str],
    disk: dict[str, dict[str, float]],
    now: float,
    cache_file: Path,
    getter: Callable[[str], dict[str, Any] | None],
) -> dict[str, float]:
    """Fetch uncached EPSS CVE scores in batches of 50 and persist updates atomically."""
    fetched: dict[str, float] = {}
    for offset in range(0, len(missing), 50):
        batch_scores = _fetch_epss_batch(missing[offset:offset + 50], getter)
        if batch_scores is None:
            break
        fetched.update(batch_scores)
    if fetched:
        for cve, val in fetched.items():
            disk[cve] = {"score": val, "ts": now}
        write_epss_disk_cache(cache_file, disk)
    return fetched


def _partition_epss_cache(
    clean: list[str], disk: dict[str, dict[str, float]], now: float,
) -> tuple[dict[str, float], list[str]]:
    """Split CVE IDs into fresh cached scores and stale/missing IDs."""
    fresh: dict[str, float] = {}
    missing: list[str] = []
    for cve in clean:
        entry = disk.get(cve)
        if entry is not None and (now - entry["ts"]) < CACHE_TTL_SECONDS:
            fresh[cve] = entry["score"]
        else:
            missing.append(cve)
    return fresh, missing


def fetch_epss_scores(
    cve_ids: list[str],
    *,
    allow_network: bool = True,
    http_get: Callable[[str], dict[str, Any] | None] | None = None,
) -> dict[str, float]:
    """Fetch FIRST EPSS v4 30-day exploitation probabilities with 24h atomic disk cache."""
    clean = sorted({c.upper() for c in cve_ids if c and c.upper().startswith("CVE-")})
    if not clean:
        return {}
    getter = http_get or https_get_json
    cache_file = cache_dir() / "epss-cache.json"
    disk = read_epss_disk_cache(cache_file)
    now = time.time()
    scores, missing = _partition_epss_cache(clean, disk, now)
    if missing and allow_network:
        scores.update(_fetch_missing_epss(missing, disk, now, cache_file, getter))
    for cve in missing:
        if cve not in scores and cve in disk:
            scores[cve] = disk[cve]["score"]
    return scores
