#!/usr/bin/env python3
"""
dashboard_views_common — Shared formatting helpers, risk aggregation, and control posture.

Pure, side-effect-free view utilities used by `dashboard_views`, `dashboard_views_panels`,
and `dashboard_views_sbom`.
"""
from __future__ import annotations

import html
from typing import Any

from sarif_reporter import normalize_posix_path

SEVERITY_WEIGHTS = {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1}
RISK_POINTS = {"critical": 20, "high": 10, "medium": 4, "low": 1, "info": 0}
SECURITY_CATS = frozenset({"security", "ai_guard", "ai_appsec", "iac", "malware", "dependency", "supply_chain", "license"})

CAT_LABELS = {
    "security": "Security",
    "ai_guard": "AI & Agent Guard",
    "ai_appsec": "OWASP LLM / Agentic",
    "iac": "IaC & CI/CD",
    "malware": "Package Malware",
    "supply_chain": "Supply Chain",
    "dependency": "Dependency CVE",
    "license": "License Policy",
    "complexity": "Complexity",
    "duplicate_code": "Duplication",
    "similar_code": "Similar Code",
    "dead_code": "Dead Code",
    "docs": "Documentation",
    "structure": "Project Structure",
    "testing": "Test Quality",
    "maintainability": "Maintainability",
}

TONE_CLASSES: dict[str, dict[str, str]] = {
    "tone": {"good": "tone-good", "warn": "tone-warn", "bad": "tone-bad", "none": "tone-neutral"},
    "fill": {"good": "fill-good", "warn": "fill-warn", "bad": "fill-bad", "none": "fill-accent"},
    "stat": {"good": "c-pass", "warn": "c-warn", "bad": "c-fail", "none": "c-muted"},
}

CONTROL_SPECS: tuple[dict[str, Any], ...] = (
    {
        "title": "Injection & Code Safety",
        "sub": "SQL, command, eval/exec, and XSS checks",
        "cwes": frozenset({"CWE-78", "CWE-89", "CWE-94", "CWE-95", "CWE-79"}),
        "cat": "security",
    },
    {
        "title": "Secrets & Credentials",
        "sub": "API keys, tokens, and high-entropy leaks",
        "cwes": frozenset({"CWE-798", "CWE-321"}),
        "cat": "security",
    },
    {
        "title": "Deserialization & Crypto",
        "sub": "Pickle/YAML loading, TLS, JWT, weak hashes",
        "cwes": frozenset({"CWE-502", "CWE-295", "CWE-328", "CWE-347", "CWE-611"}),
        "cat": "security",
    },
    {
        "title": "Hidden Unicode & Trojan Source",
        "sub": "Invisible prompt tags & bidi overrides",
        "rule_tokens": ("unicode", "bidi"),
        "cat": "ai_guard",
        "skip_key": "ai_disabled",
    },
    {
        "title": "AI Rules & MCP Integrity",
        "sub": "Agent rules poisoning, hooks & MCP pinning",
        "rule_tokens": ("rules-", "html-directive", "/mcp/", "/agent/"),
        "cat": "ai_guard",
        "skip_key": "ai_disabled",
    },
    {
        "title": "CI/CD & Container Safety",
        "sub": "GitHub Actions & Dockerfile hardening",
        "rule_prefixes": ("repo-guard/ci/", "repo-guard/iac/"),
        "cat": "supply_chain",
        "skip_key": "ai_disabled",
    },
    {
        "title": "Supply-Chain & Lockfiles",
        "sub": "Lockfile pinning, typosquatting & licenses",
        "categories": ("supply_chain", "license"),
        "exclude_prefixes": ("repo-guard/ci/", "repo-guard/iac/"),
        "cat": "supply_chain",
    },
    {
        "title": "Known Package CVEs",
        "sub": "",
        "categories": ("dependency",),
        "cat": "dependency",
        "skip_key": "sca_skipped",
    },
)


def esc(value: Any) -> str:
    """Strictly HTML-escape arbitrary text for safe interpolation."""
    return html.escape(str(value), quote=True)


def safe_line(raw_line: Any) -> int:
    """Coerce a finding line number into a non-negative integer."""
    try:
        return max(0, int(raw_line or 0))
    except (TypeError, ValueError):
        return 0


def as_float(value: Any) -> float | None:
    """Return float(value) for numeric inputs, otherwise None."""
    return float(value) if isinstance(value, (int, float)) else None


def str_field(item: dict[str, Any], key: str, default: str = "") -> str:
    """Read a dict field as a string with null/empty fallback."""
    val = item.get(key)
    return str(val) if val else default


def int_field(mapping: dict[str, Any], key: str) -> int:
    """Read an integer counter from a dictionary, defaulting to 0."""
    return int(mapping.get(key) or 0)


def normalize_severity(raw: Any, default: str = "low") -> str:
    """Normalize a severity value to a known lowercase severity key."""
    sev = str(raw or default).lower()
    return sev if sev in SEVERITY_WEIGHTS else default


def score_tone(
    value: float | None,
    good_min: float = 80.0,
    warn_min: float = 60.0,
    *,
    kind: str = "tone",
) -> str:
    """Choose visual CSS class (`tone`, `fill`, or `stat`) for a higher-is-better score."""
    palette = TONE_CLASSES[kind]
    if value is None:
        return palette["none"]
    if value >= good_min:
        return palette["good"]
    return palette["warn"] if value >= warn_min else palette["bad"]


def grade(value: float | None) -> str:
    """Convert a 0-100 score into an A-F letter grade."""
    if value is None:
        return "—"
    if value >= 90:
        return "A"
    if value >= 80:
        return "B"
    if value >= 70:
        return "C"
    if value >= 55:
        return "D"
    return "F"


def human_cat(cat: str) -> str:
    """Convert an internal category slug into a clean human-readable label."""
    key = str(cat or "general").lower()
    return CAT_LABELS.get(key, key.replace("_", " ").title())


def truncate(text: str, limit: int = 160) -> str:
    """Shorten overly long inline descriptions cleanly without breaking words awkwardly."""
    s = str(text or "").strip()
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def plural(count: int, singular: str, plural_form: str) -> str:
    """Return `singular` when `count == 1`, else `plural_form`."""
    return singular if count == 1 else plural_form


def compute_file_hotspots(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate findings by file and rank highest weighted risk first."""
    by_file: dict[str, dict[str, Any]] = {}
    for item in findings:
        fp = normalize_posix_path(item.get("file"))
        sev = str(item.get("severity") or "low").lower()
        cat = str(item.get("category") or "general").lower()
        entry = by_file.setdefault(fp, {
            "file": fp, "risk": 0, "total": 0,
            "critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0, "categories": set(),
        })
        entry["total"] += 1
        entry["risk"] += RISK_POINTS.get(sev, 1)
        if sev in ("critical", "high", "medium", "low", "info"):
            entry[sev] += 1
        entry["categories"].add(cat)
    ranked = sorted(by_file.values(), key=lambda x: (-x["risk"], -x["critical"], -x["high"], -x["total"], x["file"]))
    for entry in ranked:
        entry["categories"] = sorted(entry["categories"])
    return ranked


def finding_matches_control(finding: dict[str, Any], spec: dict[str, Any]) -> bool:
    """Return True when `finding` matches the security control rule `spec`."""
    rule_id = str_field(finding, "rule_id")
    if "cwes" in spec:
        return finding.get("cwe") in spec["cwes"]
    if "rule_tokens" in spec:
        return any(tok in rule_id for tok in spec["rule_tokens"])
    if "rule_prefixes" in spec:
        return rule_id.startswith(spec["rule_prefixes"])
    cats = spec.get("categories", ())
    excluded = spec.get("exclude_prefixes", ())
    return finding.get("category") in cats and not rule_id.startswith(excluded)


def control_status(total: int, highs: int, skipped: bool = False) -> tuple[str, str]:
    """Map control finding counts into a `(css_class, label)` tuple."""
    if skipped:
        return "c-muted", "Skipped"
    if highs > 0:
        return "c-fail", f"{highs} High"
    if total > 0:
        return "c-warn", f"{total} Warning{'s' if total != 1 else ''}"
    return "c-pass", "Passed"


def control_posture_items(
    findings: list[dict[str, Any]],
    metadata: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Compute plain-English pass/warn/fail/skipped statuses for 8 SOTA security & AI controls."""
    skip_flags = {
        "sca_skipped": bool((metadata or {}).get("sca_skipped")),
        "ai_disabled": not bool((ai_guard or {}).get("enabled", True)),
    }
    pkg_count = len((sbom or {}).get("components") or [])
    out: list[dict[str, Any]] = []
    for spec in CONTROL_SPECS:
        hits = [f for f in findings if finding_matches_control(f, spec)]
        highs = sum(1 for f in hits if str_field(f, "severity").lower() in ("critical", "high"))
        skipped = skip_flags.get(spec.get("skip_key", ""), False)
        cls, lbl = control_status(len(hits), highs, skipped)
        sub = spec["sub"] or f"{pkg_count} packages checked via OSV & KEV"
        out.append({
            "title": spec["title"], "sub": sub,
            "cls": cls, "lbl": lbl, "cat": spec["cat"], "count": len(hits),
        })
    return out
