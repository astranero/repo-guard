#!/usr/bin/env python3
"""
reporters — Public facade for SARIF 2.1.0 and self-contained WCAG 2.2 HTML reports.

Re-exports SARIF 2.1.0 serialization from `sarif_reporter` and renders zero-CDN,
XSS-escaped, WCAG 2.2 HTML dashboards with calm Linear/Vercel visual hierarchy,
narrow-pane responsive navigation, optional live workbench project switching,
theme switching, interactive triage, OWASP/AI-Guard auditing, behavioral git
forensics, and SBOM/OpenVEX exports.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

import dashboard_views as dv
import security_rules
from dashboard_assets import DASHBOARD_CSS, DASHBOARD_JS
from sarif_reporter import (
    DEFAULT_TOOL_NAME, DEFAULT_TOOL_VERSION, SARIF_SCHEMA, SARIF_VERSION, TOOL_INFO_URI,
    build_sarif, extract_findings, format_sarif, get_tool_version,
    normalize_posix_path, normalize_uri, parse_related_locations,
)

__all__ = [
    "DEFAULT_TOOL_NAME", "DEFAULT_TOOL_VERSION", "SARIF_SCHEMA", "SARIF_VERSION",
    "TOOL_INFO_URI", "build_sarif", "format_html", "format_sarif",
    "get_tool_version", "normalize_uri", "parse_related_locations", "write_report_file",
]

_SECURITY_CATS = frozenset({"security", "ai_guard", "ai_appsec", "iac", "malware", "dependency", "supply_chain", "license"})
_HTML_OPTION_KEYS = frozenset({
    "metrics", "metadata", "sbom", "ai_guard", "gate", "forensics", "history", "workbench",
})


def _serialize_embedded_json(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for inline `<script type='application/json'>` embedding."""
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), default=str)
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _str_field(item: dict[str, Any], key: str, default: str = "") -> str:
    """Extract a string field from a finding dict with null-safe fallback."""
    val = item.get(key)
    return str(val) if val else default


def _normalize_finding_entry(item: dict[str, Any]) -> dict[str, Any]:
    """Normalize a single finding dictionary for embedded JSON report exports."""
    raw_sev = _str_field(item, "severity", "low").lower()
    sev = raw_sev if raw_sev in dv.SEVERITY_WEIGHTS else "low"
    return {
        "severity": sev,
        "category": _str_field(item, "category", "general").lower(),
        "file": normalize_posix_path(item.get("file")),
        "line": dv.safe_line(item.get("line")),
        "message": _str_field(item, "message"),
        "cwe": _str_field(item, "cwe"),
        "owasp": _str_field(item, "owasp"),
        "remediation": _str_field(item, "remediation"),
    }


def _build_report_payload(
    findings: list[dict[str, Any]],
    project_name: str,
    scores: dict[str, Any],
    effective_gate: dict[str, Any],
    options: dict[str, Any],
) -> dict[str, Any]:
    """Assemble the normalized report dictionary embedded for client-side exports."""
    payload: dict[str, Any] = {
        "tool": DEFAULT_TOOL_NAME,
        "version": get_tool_version(),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project_name": project_name,
        "scores": scores,
        "metrics": options.get("metrics") or {},
        "metadata": options.get("metadata") or {},
        "sbom": options.get("sbom") or {},
        "ai_guard": options.get("ai_guard") or {},
        "gate": effective_gate or {},
        "findings": [_normalize_finding_entry(item) for item in findings],
    }
    if options.get("workbench"):
        payload["workbench"] = options["workbench"]
    return payload


def _infer_project_name(findings_or_report: Any, explicit: str | None) -> str:
    """Resolve project display name from explicit argument or report payload."""
    if explicit:
        return explicit
    if isinstance(findings_or_report, dict) and findings_or_report.get("project_name"):
        return str(findings_or_report["project_name"])
    return str(getattr(findings_or_report, "project_name", "project"))


def _infer_scores(findings_or_report: Any, scores: dict[str, Any] | None) -> dict[str, Any]:
    """Resolve gauge scores dictionary from explicit scores or single-detector report."""
    if scores is not None:
        return dict(scores)
    if isinstance(findings_or_report, dict) and isinstance(findings_or_report.get("score"), (int, float)):
        return {"quality": findings_or_report["score"]}
    return {"quality": getattr(findings_or_report, "score")} if hasattr(findings_or_report, "score") else {}


def _build_meta_short(
    metrics: dict[str, Any] | None,
    metadata: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
) -> str:
    """Build a compact plain-English metadata caption for the navigation strip."""
    parts: list[str] = []
    if metrics and metrics.get("files"):
        loc = int(metrics.get("code_lines") or 0)
        loc_str = f"{loc / 1000:.1f}k lines" if loc >= 1000 else f"{loc} lines"
        parts.append(f"{metrics['files']} files · {loc_str}")
    if sbom and (sbom.get("components") or []):
        parts.append(f"{len(sbom['components'])} packages")
    if metadata and metadata.get("diff_range"):
        parts.append(f"Diff {metadata['diff_range']}")
    return " · ".join(parts)


def _ensure_security_score(
    effective_scores: dict[str, Any],
    findings: list[dict[str, Any]],
) -> None:
    """Populate a derived security score when the caller did not supply one."""
    if "security" in effective_scores:
        return
    sec_crits = 0
    sec_highs = 0
    sec_meds = 0
    for item in findings:
        if item.get("category") not in _SECURITY_CATS:
            continue
        sev = item.get("severity")
        if sev == "critical":
            sec_crits += 1
        elif sev == "high":
            sec_highs += 1
        elif sev == "medium":
            sec_meds += 1
    effective_scores["security"] = max(0.0, 100.0 - sec_crits * 25.0 - sec_highs * 15.0 - sec_meds * 5.0)


def _resolve_effective_gate(
    gate: dict[str, Any] | None,
    findings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return caller-supplied gate metadata or synthesize a default high-severity gate."""
    if gate is not None:
        return gate
    blocking = [
        f for f in findings
        if f.get("severity") in ("critical", "high") and f.get("category") != "structure"
    ]
    return {
        "passed": not blocking,
        "threshold": 70,
        "reasons": [f"{len(blocking)} blocking high-severity finding(s)"] if blocking else [],
    }


def _count_security_findings(findings: list[dict[str, Any]]) -> int:
    """Count findings belonging to security, AI guard, or supply-chain categories."""
    return sum(1 for f in findings if _str_field(f, "category").lower() in _SECURITY_CATS)


def _render_panels_html(
    overview_html: str,
    findings_html: str,
    hotspots_html: str,
    security_html: str,
    sbom_html: str,
) -> str:
    """Wrap rendered tab panels into the standard accessible `<main>` container."""
    return (
        '<div class="container">\n<main>\n'
        '<div id="panel-overview" class="tab-panel" data-panel="overview" role="tabpanel">\n'
        f'{overview_html}\n'
        '</div>\n'
        '<div id="panel-findings" class="tab-panel hidden" data-panel="findings" role="tabpanel">\n'
        f'{findings_html}\n'
        '</div>\n'
        '<div id="panel-hotspots" class="tab-panel hidden" data-panel="hotspots" role="tabpanel">\n'
        f'{hotspots_html}\n'
        '</div>\n'
        '<div id="panel-security" class="tab-panel hidden" data-panel="security" role="tabpanel">\n'
        f'{security_html}\n'
        '</div>\n'
        '<div id="panel-sbom" class="tab-panel hidden" data-panel="sbom" role="tabpanel">\n'
        f'{sbom_html}\n'
        '</div>\n'
        '</main>\n'
    )


def _validate_html_options(options: dict[str, Any]) -> None:
    """Reject unsupported keyword arguments passed to `format_html`."""
    unknown = set(options) - _HTML_OPTION_KEYS
    if unknown:
        raise TypeError(
            f"format_html() got unexpected keyword argument(s): {', '.join(sorted(unknown))}"
        )


def _assemble_html_document(
    inferred_name: str,
    header_html: str,
    panels_html: str,
    embedded_json: str,
) -> str:
    """Wrap rendered chrome, panels, and embedded JSON into the final HTML document."""
    generated_ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return (
        '<!DOCTYPE html>\n<html lang="en" data-theme="auto">\n<head>\n'
        '<meta charset="utf-8" />\n<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f"<title>repo-guard Report — {dv.esc(inferred_name)}</title>\n<style>{DASHBOARD_CSS}</style>\n</head>\n<body>\n"
        '<a class="skip-link" href="#findings-section">Skip to issues</a>\n'
        f'{header_html}'
        f'{panels_html}'
        f'<footer><span>Generated by repo-guard {dv.esc(get_tool_version())} — self-contained offline report (zero external requests).</span>'
        f'<span class="tnum">{dv.esc(generated_ts)}</span></footer>\n'
        f'</div>\n<script id="report-data" type="application/json">{embedded_json}</script>\n'
        f"<script>{DASHBOARD_JS}</script>\n</body>\n</html>\n"
    )


def format_html(
    findings_or_report: Any,
    *,
    project_name: str | None = None,
    scores: dict[str, Any] | None = None,
    **options: Any,
) -> str:
    """Render a self-contained, zero-CDN, WCAG 2.2 SOTA HTML Security & Quality Dashboard."""
    _validate_html_options(options)
    metrics, metadata, sbom = options.get("metrics"), options.get("metadata"), options.get("sbom")
    ai_guard, workbench = options.get("ai_guard"), options.get("workbench")

    findings = [security_rules.enrich_finding(f) for f in extract_findings(findings_or_report)]
    inferred_name = _infer_project_name(findings_or_report, project_name)
    effective_scores = _infer_scores(findings_or_report, scores)
    _ensure_security_score(effective_scores, findings)
    effective_gate = _resolve_effective_gate(options.get("gate"), findings)

    meta_short = _build_meta_short(metrics, metadata, sbom)
    hotspots = dv.compute_file_hotspots(findings)
    sec_count = _count_security_findings(findings)
    sbom_comps = (sbom or {}).get("components") or []
    embedded_json = _serialize_embedded_json(
        _build_report_payload(findings, inferred_name, effective_scores, effective_gate, options)
    )
    overview_ctx = {
        "metrics": metrics, "metadata": metadata, "ai_guard": ai_guard,
        "sbom": sbom, "gate": effective_gate, "history": options.get("history"),
    }
    panels_html = _render_panels_html(
        dv.render_overview_panel(findings, hotspots, effective_scores, overview_ctx),
        dv.render_findings_panel(findings),
        dv.render_hotspots_panel(hotspots, options.get("forensics")),
        dv.render_security_panel(findings, metadata, ai_guard, sbom),
        dv.render_sbom_panel(sbom, metadata),
    )
    header_html = (
        f'{dv.render_topbar(inferred_name, effective_gate, bool(sbom_comps), workbench=workbench)}\n'
        f'{dv.render_nav_strip(len(findings), len(hotspots), sec_count, len(sbom_comps), meta_short)}\n'
        f'{dv.render_project_modal(workbench)}\n'
    )
    return _assemble_html_document(inferred_name, header_html, panels_html, embedded_json)


def write_report_file(output_path: str | Path, content: str) -> Path:
    """Write a generated SARIF, SBOM, or HTML report to disk, creating parent directories."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
