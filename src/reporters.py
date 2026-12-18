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

_SECURITY_CATS = frozenset({"security", "ai_guard", "dependency", "supply_chain", "license"})


def _serialize_embedded_json(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for inline `<script type='application/json'>` embedding."""
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), default=str)
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _build_report_payload(
    findings: list[dict[str, Any]],
    project_name: str,
    scores: dict[str, Any],
    metrics: dict[str, Any] | None,
    metadata: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
    gate: dict[str, Any] | None,
    workbench: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the normalized report dictionary embedded for client-side exports."""
    normalized = [
        {
            "severity": sev if (sev := str(item.get("severity") or "low").lower()) in dv.SEVERITY_WEIGHTS else "low",
            "category": str(item.get("category") or "general").lower(),
            "file": normalize_posix_path(item.get("file")),
            "line": dv.safe_line(item.get("line")),
            "message": str(item.get("message") or ""),
            "cwe": str(item.get("cwe") or ""),
            "owasp": str(item.get("owasp") or ""),
            "remediation": str(item.get("remediation") or ""),
        }
        for item in findings
    ]
    payload: dict[str, Any] = {
        "tool": DEFAULT_TOOL_NAME,
        "version": get_tool_version(),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project_name": project_name,
        "scores": scores,
        "metrics": metrics or {},
        "metadata": metadata or {},
        "sbom": sbom or {},
        "ai_guard": ai_guard or {},
        "gate": gate or {},
        "findings": normalized,
    }
    if workbench:
        payload["workbench"] = workbench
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


def format_html(
    findings_or_report: Any,
    *,
    project_name: str | None = None,
    scores: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    sbom: dict[str, Any] | None = None,
    ai_guard: dict[str, Any] | None = None,
    gate: dict[str, Any] | None = None,
    forensics: dict[str, Any] | None = None,
    history: list[dict[str, Any]] | None = None,
    workbench: dict[str, Any] | None = None,
) -> str:
    """Render a self-contained, zero-CDN, WCAG 2.2 SOTA HTML Security & Quality Dashboard."""
    raw_findings = extract_findings(findings_or_report)
    findings = [security_rules.enrich_finding(f) for f in raw_findings]
    inferred_name = _infer_project_name(findings_or_report, project_name)
    effective_scores = _infer_scores(findings_or_report, scores)
    if "security" not in effective_scores:
        sec_highs = sum(1 for f in findings if f.get("category") in _SECURITY_CATS and f.get("severity") == "high")
        sec_meds = sum(1 for f in findings if f.get("category") in _SECURITY_CATS and f.get("severity") == "medium")
        effective_scores["security"] = max(0.0, 100.0 - sec_highs * 15.0 - sec_meds * 5.0)

    effective_gate = gate
    if effective_gate is None:
        blocking = [f for f in findings if f.get("severity") == "high" and f.get("category") != "structure"]
        effective_gate = {
            "passed": not blocking,
            "threshold": 70,
            "reasons": [f"{len(blocking)} blocking high-severity finding(s)"] if blocking else [],
        }

    meta_short = _build_meta_short(metrics, metadata, sbom)
    hotspots = dv._compute_file_hotspots(findings)
    sec_count = sum(1 for f in findings if str(f.get("category") or "").lower() in _SECURITY_CATS)
    sbom_comps = (sbom or {}).get("components") or []
    embedded_json = _serialize_embedded_json(
        _build_report_payload(
            findings, inferred_name, effective_scores, metrics, metadata,
            sbom, ai_guard, effective_gate, workbench=workbench,
        )
    )
    generated_ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return (
        '<!DOCTYPE html>\n<html lang="en" data-theme="auto">\n<head>\n'
        '<meta charset="utf-8" />\n<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f"<title>repo-guard Report — {dv.esc(inferred_name)}</title>\n<style>{DASHBOARD_CSS}</style>\n</head>\n<body>\n"
        '<a class="skip-link" href="#findings-section">Skip to issues</a>\n'
        f'{dv.render_topbar(inferred_name, effective_gate, bool(sbom_comps), workbench=workbench)}\n'
        f'{dv.render_nav_strip(len(findings), len(hotspots), sec_count, len(sbom_comps), meta_short)}\n'
        f'{dv.render_project_modal(workbench)}\n'
        '<div class="container">\n<main>\n'
        '<div id="panel-overview" class="tab-panel" data-panel="overview" role="tabpanel">\n'
        f'{dv.render_overview_panel(findings, hotspots, effective_scores, metrics, metadata, ai_guard, sbom, effective_gate, history)}\n'
        '</div>\n'
        '<div id="panel-findings" class="tab-panel hidden" data-panel="findings" role="tabpanel">\n'
        f'{dv.render_findings_panel(findings)}\n'
        '</div>\n'
        '<div id="panel-hotspots" class="tab-panel hidden" data-panel="hotspots" role="tabpanel">\n'
        f'{dv.render_hotspots_panel(hotspots, forensics)}\n'
        '</div>\n'
        '<div id="panel-security" class="tab-panel hidden" data-panel="security" role="tabpanel">\n'
        f'{dv.render_security_panel(findings, metadata, ai_guard, sbom)}\n'
        '</div>\n'
        '<div id="panel-sbom" class="tab-panel hidden" data-panel="sbom" role="tabpanel">\n'
        f'{dv.render_sbom_panel(sbom, metadata)}\n'
        '</div>\n'
        '</main>\n'
        f'<footer><span>Generated by repo-guard {dv.esc(get_tool_version())} — self-contained offline report (zero external requests).</span>'
        f'<span class="tnum">{dv.esc(generated_ts)}</span></footer>\n'
        f'</div>\n<script id="report-data" type="application/json">{embedded_json}</script>\n'
        f"<script>{DASHBOARD_JS}</script>\n</body>\n</html>\n"
    )


def write_report_file(output_path: str | Path, content: str) -> Path:
    """Write a generated SARIF, SBOM, or HTML report to disk, creating parent directories."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target
