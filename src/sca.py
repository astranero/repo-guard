#!/usr/bin/env python3
"""
sca — Software Composition Analysis: known-vulnerable dependencies (SPEC §2.6).

Plausibly the highest real-world risk in this whole SPEC: a single outdated
dependency with a published CVE beats any source-level style issue for actual
exploitability, and no amount of clean code protects you from it.

Manifests are parsed locally; versions are checked against the OSV.dev batch API
(free, no key required). Network access is optional — with no connectivity this is
a clean no-op that says so, never a crash and never a fabricated "all clear".

LIMITATION: only *pinned/resolved* versions can be checked. A range like
`requests>=2.0` has no single version to query, so it is counted as "unpinned"
and reported separately rather than silently ignored. Lockfiles
(`package-lock.json`, `Cargo.lock`) give the most accurate results.
"""
import concurrent.futures
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import sbom_parsers
from sca_cache import (
    OSV_DETAIL_TTL as _OSV_DETAIL_TTL,
    batch_cache_key as _batch_cache_key,
    cache_disabled as _cache_disabled,
    cache_get as _cache_get,
    cache_set as _cache_set,
    dep_slot_key as _dep_slot_key,
    detail_cache_key as _detail_cache_key,
    load_cached_batch as _load_cached_batch,
)

OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
OSV_VULN_URL = "https://api.osv.dev/v1/vulns/"
TIMEOUT = 20
MAX_QUERIES = 1000         # keep a single scan bounded (batched in chunks of 500)
OSV_BATCH_CHUNK = 500
MAX_DETAIL_LOOKUPS = 40    # severity + fixed-version detail lookups
_DETAIL_MAX_WORKERS = 6
_OSV_EXCLUDED_ECOSYSTEMS = frozenset({"GitHubActions"})

_ORIG_URLOPEN = urllib.request.urlopen


def _can_use_cache(url: str = OSV_BATCH_URL) -> bool:
    """Bypass cache when URL, urlopen, or query_osv is overridden (test determinism)."""
    return (
        url == OSV_BATCH_URL
        and urllib.request.urlopen is _ORIG_URLOPEN
        and query_osv is _ORIG_QUERY_OSV
        and not _cache_disabled()
    )


def parse_manifests(root) -> dict:
    """Return `{'deps': [(ecosystem, name, version)], 'unpinned': [str], 'files': [str], ...}`."""
    root = Path(root)
    parsed = sbom_parsers.parse_all_ecosystems(root)
    deps: list[tuple[str, str, str]] = []
    manifest_by_dep: dict[tuple[str, str, str], str] = {}
    purl_by_dep: dict[tuple[str, str, str], str] = {}
    for comp in parsed["components"]:
        if comp.ecosystem in _OSV_EXCLUDED_ECOSYSTEMS or not comp.version:
            continue
        key = (comp.ecosystem, comp.name, comp.version)
        if key not in manifest_by_dep:
            deps.append(key)
            manifest_by_dep[key] = comp.manifest
            purl_by_dep[key] = comp.purl
    pkg_files = [
        f for f in parsed["manifests"]
        if not f.startswith(".github/workflows/")
    ]
    return {
        "deps": deps,
        "unpinned": parsed["unpinned"],
        "files": pkg_files,
        "manifest_by_dep": manifest_by_dep,
        "purl_by_dep": purl_by_dep,
    }


def _is_safe_http_url(url: str) -> bool:
    """Reject non-HTTP(S) schemes such as file:// to prevent CWE-939 scheme abuse."""
    scheme = urllib.parse.urlparse(url).scheme.lower()
    return scheme in ("https", "http")


def _fetch_osv_chunk(chunk: list, timeout: int, url: str) -> tuple[list, str | None]:
    """Send one OSV querybatch HTTP chunk and return `(results, error)`."""
    queries = [{"package": {"name": n, "ecosystem": eco}, "version": v} for eco, n, v in chunk]
    body = json.dumps({"queries": queries}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
            payload = json.loads(resp.read().decode())
    except (urllib.error.URLError, urllib.error.HTTPError, OSError,
            json.JSONDecodeError, ValueError) as exc:
        return [], f"{type(exc).__name__}: dependency database unreachable"
    return payload.get("results", []), None


def query_osv(deps, timeout: int = TIMEOUT, url: str = OSV_BATCH_URL):
    """Batch-query OSV in chunks of 500. Returns `(results, error)` parallel to `deps`.

    `error` is a string when the lookup could not be performed (offline, HTTP
    failure); in that case results is []. Never raises.
    """
    if not deps:
        return [], None
    if not _is_safe_http_url(url):
        return [], "ValueError: unsupported URL scheme"
    capped = list(deps[:MAX_QUERIES])
    use_cache = _can_use_cache(url)
    cache_key = _batch_cache_key(capped) if use_cache else ""
    if use_cache:
        hit = _load_cached_batch(cache_key, capped)
        if hit is not None:
            return hit, None
    all_results: list = []
    for offset in range(0, len(capped), OSV_BATCH_CHUNK):
        chunk_res, err = _fetch_osv_chunk(capped[offset:offset + OSV_BATCH_CHUNK], timeout, url)
        if err is not None:
            return [], err
        all_results.extend(chunk_res)
    if use_cache and len(all_results) == len(capped):
        _cache_set(cache_key, {_dep_slot_key(d): r for d, r in zip(capped, all_results)})
    return all_results, None


_ORIG_QUERY_OSV = query_osv


_SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2}
_QUALITATIVE_SEVERITY = {
    "CRITICAL": "high",
    "HIGH": "high",
    "MODERATE": "medium",
    "MEDIUM": "medium",
    "LOW": "low",
    "NONE": "low",
}
_CVSS3_WEIGHTS = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.20},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"N": 0.00, "L": 0.22, "H": 0.56},
    "I": {"N": 0.00, "L": 0.22, "H": 0.56},
    "A": {"N": 0.00, "L": 0.22, "H": 0.56},
}
_CVSS3_PR = {
    "U": {"N": 0.85, "L": 0.62, "H": 0.27},
    "C": {"N": 0.85, "L": 0.68, "H": 0.50},
}
_CVSS2_WEIGHTS = {
    "AV": {"L": 0.395, "A": 0.646, "N": 1.0},
    "AC": {"H": 0.35, "M": 0.61, "L": 0.71},
    "Au": {"M": 0.45, "S": 0.56, "N": 0.704},
    "C": {"N": 0.0, "P": 0.275, "C": 0.660},
    "I": {"N": 0.0, "P": 0.275, "C": 0.660},
    "A": {"N": 0.0, "P": 0.275, "C": 0.660},
}


def _cvss3_roundup(value: float) -> float:
    """Round up to one decimal place per FIRST CVSS v3.1 specification."""
    scaled = round(value * 100000)
    if scaled % 10000 == 0:
        return scaled / 100000.0
    return (math.floor(scaled / 10000) + 1) / 10.0


def _parse_vector_metrics(vector: str) -> dict[str, str]:
    """Parse `KEY:VAL/...` pairs from a CVSS vector string."""
    metrics: dict[str, str] = {}
    for token in vector.strip().split("/"):
        if ":" in token:
            key, val = token.split(":", 1)
            metrics[key] = val
    return metrics


def _cvss3_base_score(vector: str) -> float | None:
    """Compute the FIRST CVSS v3.0/v3.1 base score, or None if invalid."""
    if not vector.startswith(("CVSS:3.0/", "CVSS:3.1/")):
        return None
    metrics = _parse_vector_metrics(vector)
    scope = metrics.get("S")
    if scope not in _CVSS3_PR:
        return None
    try:
        av = _CVSS3_WEIGHTS["AV"][metrics["AV"]]
        ac = _CVSS3_WEIGHTS["AC"][metrics["AC"]]
        pr = _CVSS3_PR[scope][metrics["PR"]]
        ui = _CVSS3_WEIGHTS["UI"][metrics["UI"]]
        conf = _CVSS3_WEIGHTS["C"][metrics["C"]]
        integ = _CVSS3_WEIGHTS["I"][metrics["I"]]
        avail = _CVSS3_WEIGHTS["A"][metrics["A"]]
    except KeyError:
        return None
    iss = 1.0 - (1.0 - conf) * (1.0 - integ) * (1.0 - avail)
    if scope == "U":
        impact = 6.42 * iss
    elif vector.startswith("CVSS:3.1/"):
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss * 0.9731 - 0.02) ** 13
    else:
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    if impact <= 0:
        return 0.0
    exploitability = 8.22 * av * ac * pr * ui
    raw = impact + exploitability if scope == "U" else 1.08 * (impact + exploitability)
    return _cvss3_roundup(min(raw, 10.0))


def _cvss2_base_score(vector: str) -> float | None:
    """Compute the FIRST CVSS v2.0 base score, or None if invalid."""
    cleaned = vector.strip().strip("()")
    if cleaned.startswith("CVSS:"):
        return None
    metrics = _parse_vector_metrics(cleaned)
    try:
        av = _CVSS2_WEIGHTS["AV"][metrics["AV"]]
        ac = _CVSS2_WEIGHTS["AC"][metrics["AC"]]
        au = _CVSS2_WEIGHTS["Au"][metrics["Au"]]
        conf = _CVSS2_WEIGHTS["C"][metrics["C"]]
        integ = _CVSS2_WEIGHTS["I"][metrics["I"]]
        avail = _CVSS2_WEIGHTS["A"][metrics["A"]]
    except KeyError:
        return None
    impact = 10.41 * (1.0 - (1.0 - conf) * (1.0 - integ) * (1.0 - avail))
    if impact == 0:
        return 0.0
    exploitability = 20.0 * av * ac * au
    return round(((0.6 * impact) + (0.4 * exploitability) - 1.5) * 1.176, 1)


def _bucket_for_score(score: float) -> str:
    """Map a 0.0-10.0 numeric CVSS base score to high/medium/low."""
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "medium"
    return "low"


def _parse_numeric_score(raw) -> float | None:
    """Parse a finite CVSS numeric score in [0.0, 10.0], or return None."""
    if isinstance(raw, bool):
        return None
    try:
        numeric = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numeric) or not 0.0 <= numeric <= 10.0:
        return None
    return numeric


def _parse_severity_value(raw) -> str | None:
    """Parse a numeric score, CVSS v2/v3 vector, or qualitative severity string."""
    numeric = _parse_numeric_score(raw)
    if numeric is not None:
        return _bucket_for_score(numeric)
    text = str(raw or "").strip()
    if not text:
        return None
    qualitative = _QUALITATIVE_SEVERITY.get(text.upper())
    if qualitative is not None:
        return qualitative
    for scorer in (_cvss3_base_score, _cvss2_base_score):
        score = scorer(text)
        if score is not None:
            return _bucket_for_score(score)
    return None


def _extract_metadata_severities(vuln: dict) -> list[str]:
    """Extract severity buckets from OSV database_specific / ecosystem_specific fields."""
    db = vuln.get("database_specific") or {}
    eco = vuln.get("ecosystem_specific") or {}
    cvss = db.get("cvss")
    cvss_val = cvss.get("score") if isinstance(cvss, dict) else cvss
    buckets: list[str] = []
    for raw in (db.get("severity"), cvss_val, eco.get("severity")):
        parsed = _parse_severity_value(raw)
        if parsed is not None:
            buckets.append(parsed)
    return buckets


def _severity_of(vuln: dict) -> str:
    """Map an OSV vuln record to high/medium/low using CVSS scores and explicit ratings."""
    buckets: list[str] = []
    for sev in vuln.get("severity") or ():
        score = sev.get("score") if isinstance(sev, dict) else None
        parsed = _parse_severity_value(score)
        if parsed is not None:
            buckets.append(parsed)
    if not buckets:
        buckets = _extract_metadata_severities(vuln)
    if not buckets:
        return "medium"
    return max(buckets, key=lambda level: _SEVERITY_RANK[level])


def _extract_cvss_score(vuln: dict) -> float | None:
    """Extract highest numeric CVSS score (0.0-10.0) from an OSV record, if present."""
    scores: list[float] = []
    for sev in vuln.get("severity") or ():
        raw = sev.get("score") if isinstance(sev, dict) else None
        num = _parse_numeric_score(raw)
        if num is not None:
            scores.append(num)
            continue
        text = str(raw or "").strip()
        for scorer in (_cvss3_base_score, _cvss2_base_score):
            val = scorer(text)
            if val is not None:
                scores.append(val)
                break
    return max(scores) if scores else None


def _affected_matches_pkg(aff: dict, target_lower: str) -> bool:
    """Return True if an OSV `affected` entry applies to `target_lower`."""
    if not target_lower:
        return True
    pkg = aff.get("package")
    aff_pkg = str(pkg.get("name") or "").lower() if isinstance(pkg, dict) else ""
    return not aff_pkg or aff_pkg == target_lower


def _first_fixed_in_ranges(ranges) -> str | None:
    """Return the first `fixed` version reported across OSV range event lists."""
    for rng in ranges or ():
        if not isinstance(rng, dict):
            continue
        for ev in rng.get("events") or ():
            if isinstance(ev, dict) and ev.get("fixed"):
                return str(ev["fixed"])
    return None


def _extract_fixed_version(vuln: dict, pkg_name: str = "") -> str | None:
    """Return the first fixed version string reported in OSV `affected[].ranges`."""
    target_lower = pkg_name.lower()
    for aff in vuln.get("affected") or ():
        if not isinstance(aff, dict) or not _affected_matches_pkg(aff, target_lower):
            continue
        fixed = _first_fixed_in_ranges(aff.get("ranges"))
        if fixed is not None:
            return fixed
    return None


def _extract_vuln_symbols(vuln: dict) -> list[str]:
    """Extract affected function/symbol names from OSV `ecosystem_specific.imports`."""
    syms: list[str] = []
    for aff in vuln.get("affected") or ():
        if not isinstance(aff, dict):
            continue
        eco = aff.get("ecosystem_specific") or {}
        for imp in eco.get("imports") or ():
            if isinstance(imp, dict):
                syms.extend(str(s) for s in (imp.get("symbols") or ()) if s)
    return sorted(set(syms))[:20]


def _fetch_vuln_detail(vuln_id: str, pkg_name: str = "") -> dict:
    """Fetch full OSV advisory detail for `vuln_id` returning severity + upgrade metadata."""
    use_cache = _can_use_cache()
    cache_key = _detail_cache_key(vuln_id, pkg_name) if use_cache else ""
    if use_cache:
        cached = _cache_get(cache_key, _OSV_DETAIL_TTL)
        if isinstance(cached, dict):
            return cached
    default = {
        "severity": "medium", "cvss_score": None, "aliases": [], "symbols": [],
        "summary": "", "fixed_version": None, "url": f"https://osv.dev/vulnerability/{vuln_id}",
    }
    detail_url = OSV_VULN_URL + urllib.parse.quote(vuln_id, safe="-_.")
    try:
        with urllib.request.urlopen(detail_url, timeout=TIMEOUT) as resp:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
            vuln = json.loads(resp.read().decode())
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, json.JSONDecodeError, ValueError):
        return default
    if not isinstance(vuln, dict):
        return default
    detail = {
        "severity": _severity_of(vuln),
        "cvss_score": _extract_cvss_score(vuln),
        "aliases": [str(a) for a in (vuln.get("aliases") or ())[:5]],
        "symbols": _extract_vuln_symbols(vuln),
        "summary": str(vuln.get("summary") or vuln.get("details") or "").strip()[:220],
        "fixed_version": _extract_fixed_version(vuln, pkg_name),
        "url": f"https://osv.dev/vulnerability/{vuln_id}",
    }
    if use_cache:
        _cache_set(cache_key, detail)
    return detail


def _default_vuln_detail(ids: list[str]) -> dict:
    """Return fallback advisory detail metadata when OSV detail lookup is skipped."""
    return {
        "severity": "medium",
        "cvss_score": None,
        "aliases": [],
        "summary": "",
        "fixed_version": None,
        "url": f"https://osv.dev/vulnerability/{ids[0]}" if ids else "",
    }


def _build_vulnerable_entry(
    dep: tuple[str, str, str],
    ids: list[str],
    detail: dict,
    parsed: dict,
) -> dict:
    """Assemble one structured SCA finding dictionary for a vulnerable dependency."""
    eco, name, ver = dep
    manifest_by_dep = parsed.get("manifest_by_dep") or {}
    purl_by_dep = parsed.get("purl_by_dep") or {}
    default_manifest = parsed["files"][0] if parsed["files"] else ""
    return {
        "ecosystem": eco,
        "name": name,
        "version": ver,
        "purl": purl_by_dep.get(dep) or sbom_parsers.make_purl(eco, name, ver),
        "manifest": manifest_by_dep.get(dep) or default_manifest,
        "ids": ids[:5],
        "aliases": detail["aliases"],
        "symbols": detail.get("symbols") or [],
        "count": len(ids),
        "severity": detail["severity"],
        "cvss_score": detail["cvss_score"],
        "summary": detail["summary"],
        "fixed_version": detail["fixed_version"],
        "url": detail["url"],
    }


def _fetch_details_parallel(
    to_fetch: list[tuple[int, str, str]],
    matched: list[tuple[tuple[str, str, str], list[str], bool]],
) -> dict[int, dict]:
    """Fetch OSV advisory details concurrently up to `_DETAIL_MAX_WORKERS` threads."""
    if not to_fetch:
        return {}
    if len(to_fetch) == 1:
        idx, vid, pkg = to_fetch[0]
        return {idx: _fetch_vuln_detail(vid, pkg)}
    details: dict[int, dict] = {}
    workers = min(_DETAIL_MAX_WORKERS, len(to_fetch))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_fetch_vuln_detail, vid, pkg): idx
            for idx, vid, pkg in to_fetch
        }
        for fut in concurrent.futures.as_completed(futures):
            idx = futures[fut]
            try:
                details[idx] = fut.result()
            except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError, RuntimeError):
                details[idx] = _default_vuln_detail(matched[idx][1])
    return details


def _collect_vulnerable_entries(
    deps: list,
    results: list,
    parsed: dict,
    detail_budget: int,
) -> list[dict]:
    """Match OSV batch results to dependencies and enrich up to `detail_budget` advisories."""
    matched: list[tuple[tuple[str, str, str], list[str], bool]] = []
    to_fetch: list[tuple[int, str, str]] = []
    budget = detail_budget
    for dep, res in zip(deps, results):
        vulns = (res or {}).get("vulns") or []
        if not vulns:
            continue
        ids = [v.get("id") for v in vulns if v.get("id")]
        fetch = budget > 0 and bool(ids)
        if fetch:
            budget -= 1
            to_fetch.append((len(matched), ids[0], dep[1]))
        matched.append((dep, ids, fetch))

    details_by_idx = _fetch_details_parallel(to_fetch, matched)
    return [
        _build_vulnerable_entry(
            dep, ids, details_by_idx.get(idx) or _default_vuln_detail(ids), parsed,
        )
        for idx, (dep, ids, _) in enumerate(matched)
    ]


def scan(root, cfg: dict = None, fetch_details: bool = True) -> dict:
    """Full SCA pass: parse manifests → OSV lookup → structured findings."""
    _ = cfg
    parsed = parse_manifests(root)
    deps = parsed["deps"]
    out = {
        "manifests": parsed["files"],
        "dependencies": len(deps),
        "unpinned": parsed["unpinned"],
        "vulnerable": [],
        "error": None,
        "truncated": len(deps) > MAX_QUERIES,
    }
    if not deps:
        return out

    results, error = query_osv(deps)
    if error:
        out["error"] = error
        return out

    detail_budget = MAX_DETAIL_LOOKUPS if fetch_details else 0
    out["vulnerable"] = _collect_vulnerable_entries(deps, results, parsed, detail_budget)
    return out
