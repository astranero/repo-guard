#!/usr/bin/env python3
"""sbom_audit — NTIA SBOM quality scoring, anti-slopsquatting & supply-chain policy checks."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sbom_parsers import SbomComponent

# High-value packages frequently targeted by typosquatting / AI slopsquatting.
_POPULAR_PYPI = frozenset({
    "requests", "urllib3", "numpy", "pandas", "scipy", "matplotlib", "scikit-learn",
    "torch", "tensorflow", "transformers", "fastapi", "flask", "django", "pydantic",
    "sqlalchemy", "pytest", "click", "typer", "httpx", "aiohttp", "beautifulsoup4",
    "pillow", "cryptography", "pyyaml", "boto3", "openai", "anthropic", "langchain",
    "uvicorn", "gunicorn", "celery", "redis", "psycopg2", "pymongo", "jinja2",
    "colorama", "setuptools", "wheel", "paramiko", "pyjwt", "alembic", "starlette",
})
_POPULAR_NPM = frozenset({
    "react", "react-dom", "next", "express", "lodash", "axios", "typescript", "vite",
    "webpack", "eslint", "prettier", "tailwindcss", "zod", "prisma", "mongoose",
    "jsonwebtoken", "bcrypt", "dotenv", "chalk", "commander", "yargs", "moment",
    "dayjs", "uuid", "cors", "helmet", "socket.io", "graphql", "apollo-server",
    "svelte", "vue", "angular", "rxjs", "playwright", "vitest", "jest", "esbuild",
})
# Legitimate ecosystem packages that are 1 edit away from a popular package name.
_KNOWN_SAFE_NEIGHBORS = frozenset({
    "urllib", "urllib2", "urllib5", "pyjwt", "pyyaml", "pillow-simd", "clickhouse",
    "pytest-cov", "flask-cors", "cors-anywhere", "types", "tslib", "esbuild-wasm",
    "lodash-es", "react-is", "vue-router", "next-auth", "zod-to-json-schema",
    "httpx-ws", "anyio", "rich", "idna", "certifi", "h11", "httpcore", "sniffio",
})
_COPYLEFT_PREFIXES = ("GPL", "AGPL", "LGPL", "SSPL", "EUPL", "CPAL")


def _grade(score: float) -> str:
    """Convert a 0-100 score into an A-F letter grade."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 55:
        return "D"
    return "F"


def _empty_sbom_quality(vuln_count: int) -> dict[str, Any]:
    """Return the N/A SBOM quality summary payload when zero components exist."""
    return {
        "score": None,
        "grade": "N/A",
        "total_components": 0,
        "direct_components": 0,
        "hashed_components": 0,
        "licensed_components": 0,
        "pinned_components": 0,
        "vuln_count": vuln_count,
        "breakdown": {},
    }


def _component_quality_counts(components: list[SbomComponent]) -> dict[str, int]:
    """Count SBOM component completeness attributes in a single pass."""
    counts = {
        "versioned": 0,
        "purled": 0,
        "hashed": 0,
        "licensed": 0,
        "pinned": 0,
        "direct": 0,
        "with_edges": 0,
    }
    for comp in components:
        counts["versioned"] += int(bool(comp.version))
        counts["purled"] += int(bool(comp.purl))
        counts["hashed"] += int(bool(comp.hashes))
        counts["licensed"] += int(bool(comp.licenses))
        counts["pinned"] += int(bool(comp.pinned))
        counts["direct"] += int(bool(comp.direct))
        counts["with_edges"] += int(bool(comp.dependencies))
    return counts


def score_sbom_quality(
    inventory: Any,
    vulns: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute an NTIA / CycloneDX SBOM completeness & supply-chain quality score."""
    vuln_count = len(vulns or [])
    total = len(inventory.components)
    if total == 0:
        return _empty_sbom_quality(vuln_count)

    counts = _component_quality_counts(inventory.components)
    ver_pct = counts["versioned"] / total * 100.0
    purl_pct = counts["purled"] / total * 100.0
    hash_pct = counts["hashed"] / total * 100.0
    pin_pct = counts["pinned"] / total * 100.0
    lic_pct = counts["licensed"] / total * 100.0
    has_graph = counts["with_edges"] > 0 or counts["direct"] > 0
    graph_pct = 100.0 if has_graph else 40.0
    lock_penalty = min(20.0, len(inventory.missing_lockfiles) * 10.0)
    vuln_penalty = min(30.0, vuln_count * 10.0)

    raw = (
        0.25 * ver_pct + 0.15 * purl_pct + 0.25 * hash_pct
        + 0.20 * pin_pct + 0.10 * graph_pct + 0.05 * lic_pct
        - lock_penalty - vuln_penalty
    )
    final = round(max(0.0, min(100.0, raw)), 1)
    return {
        "score": final,
        "grade": _grade(final),
        "total_components": total,
        "direct_components": counts["direct"],
        "hashed_components": counts["hashed"],
        "licensed_components": counts["licensed"],
        "pinned_components": counts["pinned"],
        "vuln_count": vuln_count,
        "breakdown": {
            "version_pct": round(ver_pct, 1),
            "purl_pct": round(purl_pct, 1),
            "hash_pct": round(hash_pct, 1),
            "pin_pct": round(pin_pct, 1),
            "license_pct": round(lic_pct, 1),
            "graph_pct": round(graph_pct, 1),
        },
    }


def _is_one_sub_or_swap(a: str, b: str) -> bool:
    """Return True if equal-length strings differ by 1 substitution or 1 adjacent swap."""
    diffs = [i for i, (ca, cb) in enumerate(zip(a, b)) if ca != cb]
    if len(diffs) == 1:
        return True
    if len(diffs) == 2 and diffs[1] == diffs[0] + 1:
        i, j = diffs
        return a[i] == b[j] and a[j] == b[i]
    return False


def _is_one_insertion(shorter: str, longer: str) -> bool:
    """Return True if `longer` (len + 1) equals `shorter` with one inserted character."""
    i = j = mismatches = 0
    while i < len(shorter) and j < len(longer):
        if shorter[i] == longer[j]:
            i += 1
            j += 1
            continue
        mismatches += 1
        if mismatches > 1:
            return False
        j += 1
    return True


def _edit_distance_one(a: str, b: str) -> bool:
    """Return True if strings `a` and `b` differ by exactly one character edit or swap."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return _is_one_sub_or_swap(a, b)
    shorter, longer = (a, b) if len(a) < len(b) else (b, a)
    return _is_one_insertion(shorter, longer)


def _first_edit_one(norm: str, pool: frozenset[str]) -> str | None:
    """Return the first package in `pool` within edit distance 1 of `norm`, else None."""
    for popular in pool:
        if _edit_distance_one(norm, popular):
            return popular
    return None


def find_typosquat_match(ecosystem: str, name: str) -> str | None:
    """Return the popular package name if `name` looks like a 1-edit typosquat, else None."""
    import security_feeds

    norm = re.sub(r"[-_.]+", "-", name.strip().lower())
    if len(norm) < 5 or norm in _KNOWN_SAFE_NEIGHBORS:
        return None
    cat = security_feeds.load_popular_package_catalog()
    pools = {
        "PyPI": (_POPULAR_PYPI, cat["pypi"], cat["pypi_known"]),
        "npm": (_POPULAR_NPM, cat["npm"], cat["npm_known"]),
    }.get(ecosystem)
    if pools is None:
        return None
    base_pool, extra_pool, known_pool = pools
    if norm in base_pool or norm in extra_pool or norm in known_pool:
        return None
    return _first_edit_one(norm, base_pool) or _first_edit_one(norm, extra_pool)


def _cooldown_finding(rule_id: str, file_name: str, msg: str, remediation: str) -> dict[str, Any]:
    return {
        "severity": "low", "category": "supply_chain", "rule_id": rule_id,
        "cwe": "CWE-829", "owasp": "A03:2025 Software Supply Chain Failures",
        "message": msg, "file": file_name, "line": 0, "confidence": 0.90, "remediation": remediation,
    }


def _read_text_quiet(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    except OSError:
        return ""


_COOLDOWN_CHECKS: tuple[tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], str, str, str, str], ...] = (
    (
        ("uv.lock", "pyproject.toml"), ("pyproject.toml", "uv.toml"), ("exclude-newer",),
        "repo-guard/supply-chain/missing-uv-cooldown", "pyproject.toml",
        "Python project missing native uv release-age cooldown (`[tool.uv] exclude-newer = \"3 days\"`).",
        'Add `exclude-newer = "3 days"` under `[tool.uv]` in pyproject.toml or uv.toml.',
    ),
    (
        ("pnpm-lock.yaml", "pnpm-workspace.yaml"), ("pnpm-workspace.yaml", ".npmrc"),
        ("minimumReleaseAge", "minimum-release-age"),
        "repo-guard/supply-chain/missing-pnpm-cooldown", "pnpm-workspace.yaml",
        "pnpm project missing native release-age cooldown (`minimumReleaseAge`).",
        "Set `minimumReleaseAge: 4320` (3 days in minutes) in pnpm-workspace.yaml.",
    ),
    (
        ("yarn.lock", ".yarnrc.yml"), (".yarnrc.yml",), ("npmMinimalAgeGate",),
        "repo-guard/supply-chain/missing-yarn-cooldown", ".yarnrc.yml",
        "Yarn project missing native release-age cooldown (`npmMinimalAgeGate`).",
        "Configure `npmMinimalAgeGate: 4320` in .yarnrc.yml.",
    ),
)


def audit_release_cooldowns(root: Path | str) -> list[dict[str, Any]]:
    """Audit native package-manager release-age cooldown and binary-only supply-chain settings."""
    tpath = Path(root)
    findings: list[dict[str, Any]] = []
    for triggers, cfg_files, tokens, rule_id, fname, msg, rem in _COOLDOWN_CHECKS:
        if any((tpath / f).is_file() for f in triggers):
            blob = "\n".join(_read_text_quiet(tpath / f) for f in cfg_files)
            if not any(tok in blob for tok in tokens):
                findings.append(_cooldown_finding(rule_id, fname, msg, rem))
    if (tpath / "requirements.txt").is_file() and not (tpath / "uv.lock").is_file():
        reqs = _read_text_quiet(tpath / "requirements.txt") + "\n" + _read_text_quiet(tpath / "pip.conf")
        if "--only-binary" not in reqs and "--require-hashes" not in reqs:
            findings.append(_cooldown_finding(
                "repo-guard/supply-chain/missing-pip-binary-guard", "requirements.txt",
                "pip requirements lack `--only-binary=:all:` or `--require-hashes` install-time execution guard.",
                "Add `--only-binary=:all:` or `--require-hashes` (or migrate to uv.lock with exclude-newer).",
            ))
    return findings


def _audit_component(comp: Any, denied: set[str], flag_copyleft: bool) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if suspect := find_typosquat_match(comp.ecosystem, comp.name):
        out.append({
            "severity": "high", "category": "supply_chain", "rule_id": "repo-guard/supply-chain/slopsquatting",
            "cwe": "CWE-829", "owasp": "A03:2025 Software Supply Chain Failures",
            "message": f"Potential slopsquatting/typosquatting package '{comp.name}' ({comp.ecosystem}) — 1 edit from popular package '{suspect}'",
            "file": comp.manifest, "line": 0, "confidence": 0.85,
            "remediation": f"Verify '{comp.name}' is intentional and legitimate; if hallucinated, replace with '{suspect}'.",
        })
    for lic in comp.licenses:
        up = lic.upper()
        if up in denied or (flag_copyleft and up.startswith(_COPYLEFT_PREFIXES)):
            out.append({
                "severity": "medium", "category": "license", "rule_id": "repo-guard/sbom/license-policy",
                "cwe": "CWE-1357", "owasp": "A03:2025 Software Supply Chain Failures",
                "message": f"Dependency '{comp.name}@{comp.version}' uses restricted license '{lic}'",
                "file": comp.manifest, "line": 0, "confidence": 0.95,
                "remediation": "Review legal compatibility or replace with a permissively licensed alternative (MIT/Apache-2.0/BSD).",
            })
    return out


def audit_supply_chain(
    inventory: Any, cfg: dict[str, Any] | None = None, *, root: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Run offline supply-chain hygiene, anti-slopsquatting, cooldown, and license-policy checks."""
    findings: list[dict[str, Any]] = []
    scfg = (cfg or {}).get("sbom") or {}
    denied = {lic.upper() for lic in (scfg.get("denied_licenses") or [])}
    flag_copyleft = bool(scfg.get("flag_copyleft", False))
    for manifest in inventory.missing_lockfiles:
        findings.append({
            "severity": "medium", "category": "supply_chain", "rule_id": "repo-guard/supply-chain/missing-lockfile",
            "cwe": "CWE-829", "owasp": "A03:2025 Software Supply Chain Failures",
            "message": f"Manifest '{manifest}' has dependencies without a committed lockfile — builds are non-reproducible",
            "file": manifest, "line": 0, "confidence": 0.90,
            "remediation": "Generate and commit a lockfile (uv.lock, package-lock.json, pnpm-lock.yaml, or Cargo.lock) with integrity hashes.",
        })
    for comp in inventory.components:
        findings.extend(_audit_component(comp, denied, flag_copyleft))
    if root is not None and bool(scfg.get("audit_cooldowns", False)):
        findings.extend(audit_release_cooldowns(root))
    return findings


__all__ = [
    "audit_release_cooldowns",
    "audit_supply_chain",
    "find_typosquat_match",
    "score_sbom_quality",
]
