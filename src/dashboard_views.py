#!/usr/bin/env python3
"""
dashboard_views — Calm, plain-English, narrow-pane-friendly HTML views for repo-guard.

Renders navigation chrome, gauges, and the Summary overview tab, and re-exports the
Issues, Files, Security, and Packages panel renderers from cohesive sibling modules.
"""
from __future__ import annotations

from typing import Any

from dashboard_assets import ICONS
from dashboard_views_common import (
    SECURITY_CATS,
    SEVERITY_WEIGHTS,
    as_float,
    compute_file_hotspots,
    control_posture_items,
    esc,
    human_cat,
    normalize_severity,
    safe_line,
    score_tone,
    str_field,
    truncate,
)
from dashboard_views_panels import (
    render_findings_panel,
    render_gauges,
    render_hotspots_panel,
    render_security_panel,
)
from dashboard_views_sbom import render_sbom_panel
from dashboard_visuals import render_trend_sparklines, split_path
from sarif_reporter import normalize_posix_path

_compute_file_hotspots = compute_file_hotspots

__all__ = [
    "SEVERITY_WEIGHTS",
    "compute_file_hotspots",
    "esc",
    "render_findings_panel",
    "render_gauges",
    "render_hotspots_panel",
    "render_nav_strip",
    "render_overview_panel",
    "render_project_modal",
    "render_sbom_panel",
    "render_security_panel",
    "render_topbar",
    "safe_line",
]


def _render_topbar_sbom_items(has_sbom: bool) -> str:
    """Render optional SBOM/VEX download items inside the Export dropdown."""
    if not has_sbom:
        return ""
    return (
        '<div class="menu-sep"></div>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="cyclonedx">'
        '<span>CycloneDX 1.6 SBOM</span><span class="menu-tag">.cdx.json</span></button>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="eu-cra">'
        '<span>EU CRA SBOM (BSI)</span><span class="menu-tag">.cdx.json</span></button>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="openvex">'
        '<span>OpenVEX 0.2.0</span><span class="menu-tag">.vex.json</span></button>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="spdx">'
        '<span>SPDX 2.3 SBOM</span><span class="menu-tag">.spdx.json</span></button>'
    )


def _render_topbar_brand(
    project_name: str,
    dot_cls: str,
    dot_title: str,
    workbench: dict[str, Any] | None,
) -> tuple[str, str]:
    """Return `(brand_mid_html, rescan_btn_html)` for static or live workbench mode."""
    wb_on = bool((workbench or {}).get("enabled"))
    if not wb_on:
        brand_mid = (
            f'<h1 class="brand-name">{esc(project_name)}</h1>'
            f'<span class="status-dot {dot_cls}" title="{dot_title}" aria-label="{dot_title}"></span>'
            '<span class="brand-sub">repo-guard</span>'
        )
        return brand_mid, ""
    proj_path = str((workbench or {}).get("project_path") or "")
    sub_lbl = "" if project_name.strip().lower() == "repo-guard" else '<span class="brand-sub">repo-guard</span>'
    brand_mid = (
        '<button type="button" id="project-switcher-btn" class="proj-switcher" '
        'aria-haspopup="dialog" aria-expanded="false" title="Switch or analyze another project (p)">'
        f'{ICONS["folder"]}<span class="proj-switcher-name">{esc(project_name)}</span>'
        f'<span class="status-dot {dot_cls}" title="{dot_title}" aria-label="{dot_title}"></span>'
        f'{ICONS["chevron"]}</button>{sub_lbl}'
    )
    rescan_btn = (
        '<button type="button" id="rescan-btn" class="action-btn btn-ghost" '
        f'data-project-path="{esc(proj_path)}" data-project-name="{esc(project_name)}" '
        f'title="Re-analyze current project">{ICONS["refresh"]} Re-scan</button>'
    )
    return brand_mid, rescan_btn


def render_topbar(
    project_name: str,
    gate: dict[str, Any] | None,
    has_sbom: bool,
    workbench: dict[str, Any] | None = None,
) -> str:
    """Render the slim 54px sticky top app bar with optional live Project Switcher & Export menu."""
    passed = True if not gate else bool(gate.get("passed", True))
    dot_cls = "dot-pass" if passed else "dot-fail"
    dot_title = "Gate Passed" if passed else "Gate Failed"
    brand_mid, rescan_btn = _render_topbar_brand(project_name, dot_cls, dot_title, workbench)
    sbom_items = _render_topbar_sbom_items(has_sbom)
    return (
        '<header class="topbar"><div class="topbar-inner">'
        f'<div class="brand"><div class="brand-ico">{ICONS["shield"]}</div>{brand_mid}</div>'
        '<div class="topbar-actions">'
        f'{rescan_btn}'
        '<button type="button" id="theme-toggle" class="action-btn btn-ghost" data-theme-mode="auto" '
        f'aria-label="Color theme: Auto. Click to cycle Auto, Dark, Light.">{ICONS["sunmoon"]} '
        '<span class="theme-label">Theme: Auto</span></button>'
        '<div class="menu-wrap">'
        '<button type="button" id="export-menu-btn" class="action-btn" aria-haspopup="menu" aria-expanded="false">'
        f'{ICONS["download"]} Export {ICONS["chevron"]}</button>'
        '<div id="export-menu-panel" class="menu-panel hidden" role="menu" aria-label="Export options">'
        '<button type="button" id="download-json" class="menu-item" role="menuitem">'
        '<span>Download Full Report</span><span class="menu-tag">.json</span></button>'
        '<button type="button" id="download-filtered-json" class="menu-item" role="menuitem">'
        '<span>Export Filtered JSON</span><span class="menu-tag">.json</span></button>'
        '<button type="button" id="download-csv" class="menu-item" role="menuitem">'
        '<span>Export CSV</span><span class="menu-tag">.csv</span></button>'
        '<div class="menu-sep"></div>'
        '<button type="button" class="menu-item" role="menuitem" data-copy-ai-plan="1">'
        '<span>Copy AI Fix Plan</span><span class="menu-tag">prompt</span></button>'
        f'{sbom_items}</div></div></div></div></header>'
    )


def render_project_modal(workbench: dict[str, Any] | None) -> str:
    """Render the live Project Switcher & On-Demand Analyzer modal in workbench mode."""
    if not workbench or not workbench.get("enabled"):
        return ""
    ws = str(workbench.get("workspace") or "")
    include_sca = bool(workbench.get("include_sca", True))
    sca_chk = " checked" if include_sca else ""
    return (
        '<div id="project-modal" class="modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="proj-modal-title">'
        '<div class="modal-card">'
        '<div class="modal-head"><div>'
        '<h2 id="proj-modal-title" class="modal-title">Analyze a Project</h2>'
        f'<div class="sub-line mono" title="{esc(ws)}">Workspace: {esc(ws)}</div>'
        '</div>'
        '<button type="button" id="proj-modal-close" class="action-btn btn-ghost" aria-label="Close project picker">✕</button>'
        '</div>'
        '<div class="modal-body">'
        '<div class="modal-input-row">'
        '<input id="proj-path-input" class="search-input" type="search" aria-label="Project search or local path" '
        'placeholder="Filter projects or paste any local folder path…" autocomplete="off" />'
        '<button type="button" id="proj-analyze-btn" class="action-btn btn-primary">Analyze</button>'
        '</div>'
        '<div class="opt-row">'
        f'<label class="opt-lbl"><input id="opt-sca" type="checkbox"{sca_chk} /> Live CVEs (OSV &amp; KEV)</label>'
        '<label class="opt-lbl"><input id="opt-aiguard" type="checkbox" checked /> AI &amp; MCP Guard</label>'
        '<label class="opt-lbl"><input id="opt-history" type="checkbox" /> Git Secret History</label>'
        '</div>'
        '<div id="proj-status-bar" class="modal-status hidden" role="status" aria-live="polite"></div>'
        '<div id="proj-list" class="proj-list" aria-label="Discovered projects"></div>'
        '</div>'
        '<div class="modal-foot">'
        '<span>MCP ready: <code>repo-guard mcp-serve</code> · <code>POST /mcp</code></span>'
        '<button type="button" id="copy-mcp-cfg" class="copy-btn">Copy MCP Config</button>'
        '</div></div></div>'
    )


def render_nav_strip(
    finding_count: int, hotspot_count: int, sec_count: int, sbom_count: int, meta_short: str,
) -> str:
    """Render the single-row underline workspace navigation bar (fits cleanly at 700px)."""
    return (
        '<nav class="nav-strip" aria-label="Report sections"><div class="nav-inner">'
        '<div class="tablist" role="tablist" aria-label="Dashboard sections">'
        '<button type="button" class="tab-btn" role="tab" data-tab="overview" aria-selected="true" aria-controls="panel-overview">Summary</button>'
        f'<button type="button" class="tab-btn" role="tab" data-tab="findings" aria-selected="false" aria-controls="panel-findings">Issues <span class="tab-count">{finding_count}</span></button>'
        f'<button type="button" class="tab-btn" role="tab" data-tab="hotspots" aria-selected="false" aria-controls="panel-hotspots">Files <span class="tab-count">{hotspot_count}</span></button>'
        f'<button type="button" class="tab-btn" role="tab" data-tab="security" aria-selected="false" aria-controls="panel-security">Security <span class="tab-count">{sec_count}</span></button>'
        f'<button type="button" class="tab-btn" role="tab" data-tab="sbom" aria-selected="false" aria-controls="panel-sbom">Packages <span class="tab-count">{sbom_count}</span></button>'
        '</div>'
        f'<div class="nav-meta tnum">{esc(meta_short)}</div>'
        '</div></nav>'
    )


def _hero_failed_copy(
    blocking: list[dict[str, Any]],
    non_block: int,
    gate: dict[str, Any] | None,
    hotspot_count: int,
) -> tuple[str, str]:
    """Build headline and description text for a failed quality gate."""
    if len(blocking) == 1:
        headline = "1 blocking issue to fix before merging"
    elif blocking:
        headline = f"{len(blocking)} blocking issues to fix before merging"
    else:
        headline = "Quality gate below release threshold"

    if not blocking:
        reasons = gate.get("reasons") if gate else []
        desc = "; ".join(str(r) for r in reasons) if reasons else "Review open issues below to satisfy the configured threshold."
        return headline, desc

    top = blocking[0]
    top_file = normalize_posix_path(top.get("file"))
    top_msg = truncate(str_field(top, "message"), 135)
    sep = "" if top_msg.endswith((".", "…")) else "."
    s_issue = "s" if non_block != 1 else ""
    s_file = "s" if hotspot_count != 1 else ""
    extra = f" Plus {non_block} non-blocking suggestion{s_issue} across {hotspot_count} file{s_file}." if non_block else ""
    return headline, f"Primary blocker in {top_file}: {top_msg}{sep}{extra}"


def _hero_verdict_copy(
    passed: bool,
    findings: list[dict[str, Any]],
    blocking: list[dict[str, Any]],
    gate: dict[str, Any] | None,
    hotspot_count: int,
) -> tuple[str, str]:
    """Select the plain-English headline and description for the Verdict Hero."""
    if not passed:
        non_block = max(0, len(findings) - len(blocking))
        return _hero_failed_copy(blocking, non_block, gate, hotspot_count)
    if not findings:
        return (
            "Ready to ship — zero issues found",
            "All code quality, security, AI-guarding, and supply-chain checks passed cleanly.",
        )
    med_c = sum(1 for f in findings if str_field(f, "severity").lower() == "medium")
    other_c = len(findings) - med_c
    s_imp = "s" if len(findings) != 1 else ""
    s_file = "s" if hotspot_count != 1 else ""
    headline = f"Ready to ship — {len(findings)} minor improvement{s_imp}"
    desc = (
        f"All release gates passed. Found {med_c} medium and {other_c} low/info maintainability "
        f"suggestions across {hotspot_count} file{s_file}."
    )
    return headline, desc


def _hero_primary_cta(
    blocking: list[dict[str, Any]],
    findings: list[dict[str, Any]],
    sbom: dict[str, Any] | None,
) -> str:
    """Render the primary call-to-action button for the Verdict Hero."""
    if blocking:
        s_blk = "s" if len(blocking) != 1 else ""
        return f'<button type="button" class="action-btn btn-primary" data-jump-severity="high">Review Blocking Issue{s_blk} {ICONS["arrow"]}</button>'
    if findings:
        return f'<button type="button" class="action-btn btn-primary" data-jump-tab="findings">Explore All Issues {ICONS["arrow"]}</button>'
    if (sbom or {}).get("components"):
        return f'<button type="button" class="action-btn btn-primary" data-jump-tab="sbom">Inspect Packages {ICONS["arrow"]}</button>'
    return ""


def _render_pillar_rows(scores: dict[str, Any], sbom: dict[str, Any] | None) -> str:
    """Render the four health pillar progress rails for the Verdict Hero."""
    d_val = as_float(scores.get("drift"))
    st_val = as_float(scores.get("structure"))
    arch_vals = [v for v in (d_val, st_val) if v is not None]
    arch_val = (sum(arch_vals) / len(arch_vals)) if arch_vals else None
    sbom_q = (sbom or {}).get("quality") or {}
    raw_pkg = scores.get("sbom") if scores.get("sbom") is not None else sbom_q.get("score")
    pillar_specs = (
        ("Code Quality", as_float(scores.get("quality"))),
        ("Security & AI Guard", as_float(scores.get("security"))),
        ("Architecture", arch_val),
        ("Packages & SBOM", as_float(raw_pkg)),
    )
    rows: list[str] = []
    for name, val in pillar_specs:
        pct = 0.0 if val is None else max(4.0, min(100.0, val))
        score_txt = f"{val:.0f} / 100" if val is not None else "Not scanned"
        tone_cls = score_tone(val, kind="stat")
        fill_cls = score_tone(val, kind="fill")
        rows.append(
            '<div class="pillar-row">'
            f'<div class="pillar-head"><span class="pillar-name">{esc(name)}</span>'
            f'<span class="pillar-score {tone_cls}">{esc(score_txt)}</span></div>'
            f'<span class="rail"><span class="rail-fill {fill_cls}" style="width:{pct:.1f}%"></span></span>'
            '</div>'
        )
    return "".join(rows)


def _render_hero(
    findings: list[dict[str, Any]],
    scores: dict[str, Any],
    gate: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
    hotspot_count: int,
) -> str:
    """Render the asymmetric Verdict Hero + 4 calm health pillar rails."""
    passed = True if not gate else bool(gate.get("passed", True))
    blocking = [
        f for f in findings
        if str_field(f, "severity").lower() == "high" and f.get("category") != "structure"
    ]
    state_cls = "is-pass" if passed else "is-fail"
    eyebrow_txt = "Gate Passed" if passed else "Gate Failed"
    eyebrow_ico = ICONS["check"] if passed else ICONS["alert"]
    headline, desc = _hero_verdict_copy(passed, findings, blocking, gate, hotspot_count)
    primary_cta = _hero_primary_cta(blocking, findings, sbom)
    ai_cta = (
        f'<button type="button" class="action-btn" data-copy-ai-plan="1">{ICONS["sparkles"]} Copy AI Fix Plan</button>'
        if findings else ""
    )
    pillars_html = _render_pillar_rows(scores, sbom)
    return (
        f'<section class="hero-card {state_cls}" aria-label="Scan verdict">'
        '<div>'
        f'<div class="verdict-eyebrow {state_cls}">{eyebrow_ico} {eyebrow_txt}</div>'
        f'<h2 class="hero-title">{esc(headline)}</h2>'
        f'<p class="hero-desc">{esc(desc)}</p>'
        f'<div class="hero-actions">{primary_cta}{ai_cta}</div>'
        '</div>'
        f'<div class="pillar-list" aria-label="Health pillar scores">{pillars_html}</div>'
        '</section>'
    )


def _priority_sort_key(finding: dict[str, Any]) -> tuple[int, int, str, int]:
    """Sort findings by severity descending, security-first, then file and line."""
    sev = str_field(finding, "severity", "low").lower()
    cat = str_field(finding, "category").lower()
    return (
        -SEVERITY_WEIGHTS.get(sev, 1),
        0 if cat in SECURITY_CATS else 1,
        normalize_posix_path(finding.get("file")),
        safe_line(finding.get("line")),
    )


def _render_priority_item(finding: dict[str, Any]) -> str:
    """Render one action row inside the Start Here priority queue."""
    sev = normalize_severity(finding.get("severity"))
    cat = str_field(finding, "category", "general").lower()
    fp = normalize_posix_path(finding.get("file"))
    line = safe_line(finding.get("line"))
    loc = f"{fp}:{line}" if line > 0 else fp
    msg = str_field(finding, "message")
    rem = str_field(finding, "remediation")
    cwe = str_field(finding, "cwe")
    hint_html = f'<div class="sub-line">Fix: {esc(truncate(rem, 110))}</div>' if rem else ""
    cwe_span = f'<span class="cwe-pill" style="margin-top:0">{esc(cwe)}</span>' if cwe else ""
    return (
        '<div class="action-item"><div class="action-main">'
        f'<span class="sev-dot sev-dot-{sev}" title="{sev.title()} severity"></span>'
        '<div style="min-width:0">'
        f'<div class="action-title">{esc(truncate(msg, 150))}</div>'
        f'<div class="action-meta"><span class="mono">{esc(loc)}</span>'
        f'<span>· {esc(human_cat(cat))}</span>{cwe_span}</div>{hint_html}'
        '</div></div><div class="action-btns">'
        f'<button type="button" class="action-btn" data-jump-file="{esc(fp)}">Inspect</button>'
        f'<button type="button" class="copy-btn ai-fix-btn" data-loc="{esc(loc)}" data-sev="{esc(sev)}" '
        f'data-cat="{esc(cat)}" data-cwe="{esc(cwe)}" data-msg="{esc(msg)}" data-rem="{esc(rem)}">Copy AI Fix</button>'
        '</div></div>'
    )


def _render_priority_queue(findings: list[dict[str, Any]]) -> str:
    """Render the 'Start Here — Top Priority Actions' plain-English queue (top 5 items)."""
    if not findings:
        return ""
    top_items = sorted(findings, key=_priority_sort_key)[:5]
    rows_html = [_render_priority_item(item) for item in top_items]
    footer_html = ""
    if len(findings) > 5:
        footer_html = (
            '<div class="action-foot">'
            f'<span class="meta">Showing top 5 of {len(findings)} total issues</span>'
            f'<button type="button" class="link-btn" data-jump-tab="findings">View all {len(findings)} issues {ICONS["arrow"]}</button>'
            '</div>'
        )
    return (
        '<section aria-label="Top priority actions">'
        '<div class="sec-head"><h2 class="sec-title">Start Here — Top Priority Actions</h2>'
        '<p class="sec-sub">Highest-impact items ranked by severity and security risk</p></div>'
        f'<div class="action-list">{"".join(rows_html)}{footer_html}</div>'
        '</section>'
    )


def _render_overview_checks_card(
    findings: list[dict[str, Any]],
    ctx: dict[str, Any],
) -> str:
    """Render the Security & Quality Checks card for the Summary tab."""
    controls = control_posture_items(findings, ctx.get("metadata"), ctx.get("ai_guard"), ctx.get("sbom"))
    check_rows = "".join(
        f'<button type="button" class="check-row" data-jump-category="{esc(c["cat"])}">'
        f'<div class="check-left"><div><span class="check-label">{esc(c["title"])}</span>'
        f'<span class="check-hint">{esc(c["sub"])}</span></div></div>'
        f'<span class="check-stat {c["cls"]}">{esc(c["lbl"])}</span></button>'
        for c in controls
    )
    return (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Security &amp; Quality Checks</h2>'
        f'<button type="button" class="link-btn" data-jump-tab="security">Details {ICONS["arrow"]}</button></div>'
        f'<div class="check-list">{check_rows}</div></article>'
    )


def _render_overview_files_card(hotspots: list[dict[str, Any]]) -> str:
    """Render the Files Needing Attention card for the Summary tab."""
    file_rows: list[str] = []
    for h in hotspots[:6]:
        name, parent = split_path(h["file"])
        if h["high"]:
            stat_cls, stat_txt = "c-fail", f'{h["high"]} high · {h["total"]} total'
        elif h["medium"]:
            stat_cls, stat_txt = "c-warn", f'{h["medium"]} med · {h["total"]} total'
        else:
            stat_cls, stat_txt = "c-muted", f'{h["total"]} issue{"s" if h["total"] != 1 else ""}'
        dir_html = f'<span class="file-dir">{esc(parent)}</span>' if parent else ""
        file_rows.append(
            f'<button type="button" class="file-row" data-jump-file="{esc(h["file"])}" title="{esc(h["file"])}">'
            f'<div style="min-width:0"><span class="file-primary">{esc(name)}</span>{dir_html}</div>'
            f'<span class="check-stat tnum {stat_cls}">{esc(stat_txt)}</span></button>'
        )
    files_body = "".join(file_rows) or '<p class="meta">Zero offending files — repository is clean.</p>'
    return (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Files Needing Attention</h2>'
        f'<button type="button" class="link-btn" data-jump-tab="hotspots">All files {ICONS["arrow"]}</button></div>'
        f'<div class="check-list">{files_body}</div></article>'
    )


def render_overview_panel(
    findings: list[dict[str, Any]],
    hotspots: list[dict[str, Any]],
    scores: dict[str, Any],
    context: dict[str, Any] | None = None,
) -> str:
    """Render the calm, 3-second-scannable Summary tab."""
    ctx = context or {}
    sbom = ctx.get("sbom")
    hero_html = _render_hero(findings, scores, ctx.get("gate"), sbom, len(hotspots))
    queue_html = _render_priority_queue(findings)
    spark_html = render_trend_sparklines(ctx.get("history"))
    checks_card = _render_overview_checks_card(findings, ctx)
    files_card = _render_overview_files_card(hotspots)
    gauges_drawer = (
        '<details class="details-card">'
        '<summary class="details-summary"><span>Detailed Health Telemetry &amp; Gauges</span>'
        f'<span class="meta">Click to expand {ICONS["chevron"]}</span></summary>'
        f'<section aria-label="Health score gauges" class="gauges">{render_gauges(scores, ctx.get("metrics"), sbom)}</section>'
        '</details>'
    )
    return (
        f'<div class="stack-lg">{hero_html}{queue_html}{spark_html}'
        f'<section class="two-col" aria-label="Checks and files overview">{checks_card}{files_card}</section>'
        f'{gauges_drawer}</div>'
    )
