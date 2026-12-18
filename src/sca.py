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
import json
import math
import urllib.error
import urllib.request
from pathlib import Path

import sbom_parsers

OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
OSV_VULN_URL = "https://api.osv.dev/v1/vulns/"
TIMEOUT = 20
MAX_QUERIES = 1000         # keep a single scan bounded (batched in chunks of 500)
OSV_BATCH_CHUNK = 500
MAX_DETAIL_LOOKUPS = 40    # severity + fixed-version detail lookups
_OSV_EXCLUDED_ECOSYSTEMS = frozenset({"GitHubActions"})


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


def query_osv(deps, timeout: int = TIMEOUT, url: str = OSV_BATCH_URL):
    """Batch-query OSV in chunks of 500. Returns `(results, error)` parallel to `deps`.

    `error` is a string when the lookup could not be performed (offline, HTTP
    failure); in that case results is []. Never raises.
    """
    if not deps:
        return [], None
    capped = list(deps[:MAX_QUERIES])
    all_results: list = []
    for offset in range(0, len(capped), OSV_BATCH_CHUNK):
        chunk = capped[offset:offset + OSV_BATCH_CHUNK]
        queries = [{"package": {"name": n, "ecosystem": eco}, "version": v} for eco, n, v in chunk]
        body = json.dumps({"queries": queries}).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode())
        except (urllib.error.URLError, urllib.error.HTTPError, OSError,
                json.JSONDecodeError, ValueError) as exc:
            return [], f"{type(exc).__name__}: dependency database unreachable"
        all_results.extend(payload.get("results", []))
    return all_results, None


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


def _extract_fixed_version(vuln: dict, pkg_name: str = "") -> str | None:
    """Return the first fixed version string reported in OSV `affected[].ranges`."""
    target_lower = pkg_name.lower()
    for aff in vuln.get("affected") or ():
        if not isinstance(aff, dict):
            continue
        aff_pkg = str((aff.get("package") or {}).get("name") or "").lower()
        if target_lower and aff_pkg and aff_pkg != target_lower:
            continue
        for rng in aff.get("ranges") or ():
            for ev in (rng.get("events") or ()) if isinstance(rng, dict) else ():
                if isinstance(ev, dict) and ev.get("fixed"):
                    return str(ev["fixed"])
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
    default = {
        "severity": "medium", "cvss_score": None, "aliases": [], "symbols": [],
        "summary": "", "fixed_version": None, "url": f"https://osv.dev/vulnerability/{vuln_id}",
    }
    try:
        with urllib.request.urlopen(OSV_VULN_URL + vuln_id, timeout=TIMEOUT) as resp:
            vuln = json.loads(resp.read().decode())
    except Exception:
        return default
    if not isinstance(vuln, dict):
        return default
    return {
        "severity": _severity_of(vuln),
        "cvss_score": _extract_cvss_score(vuln),
        "aliases": [str(a) for a in (vuln.get("aliases") or ())[:5]],
        "symbols": _extract_vuln_symbols(vuln),
        "summary": str(vuln.get("summary") or vuln.get("details") or "").strip()[:220],
        "fixed_version": _extract_fixed_version(vuln, pkg_name),
        "url": f"https://osv.dev/vulnerability/{vuln_id}",
    }


def scan(root, cfg: dict = None, fetch_details: bool = True) -> dict:
    """Full SCA pass: parse manifests → OSV lookup → structured findings."""
    _ = cfg
    parsed = parse_manifests(root)
    deps = parsed["deps"]
    manifest_by_dep = parsed.get("manifest_by_dep") or {}
    purl_by_dep = parsed.get("purl_by_dep") or {}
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
    for (eco, name, ver), res in zip(deps, results):
        vulns = (res or {}).get("vulns") or []
        if not vulns:
            continue
        ids = [v.get("id") for v in vulns if v.get("id")]
        detail = {
            "severity": "medium", "cvss_score": None, "aliases": [],
            "summary": "", "fixed_version": None,
            "url": f"https://osv.dev/vulnerability/{ids[0]}" if ids else "",
        }
        if detail_budget > 0 and ids:
            detail_budget -= 1
            detail = _fetch_vuln_detail(ids[0], name)
        out["vulnerable"].append({
            "ecosystem": eco,
            "name": name,
            "version": ver,
            "purl": purl_by_dep.get((eco, name, ver)) or sbom_parsers.make_purl(eco, name, ver),
            "manifest": manifest_by_dep.get((eco, name, ver)) or (parsed["files"][0] if parsed["files"] else ""),
            "ids": ids[:5],
            "aliases": detail["aliases"],
            "symbols": detail.get("symbols") or [],
            "count": len(ids),
            "severity": detail["severity"],
            "cvss_score": detail["cvss_score"],
            "summary": detail["summary"],
            "fixed_version": detail["fixed_version"],
            "url": detail["url"],
        })
    return out
