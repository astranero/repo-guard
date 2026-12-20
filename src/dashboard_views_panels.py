#!/usr/bin/env python3
"""
dashboard_views_panels — HTML views for Issues, Files/Hotspots, and Security tabs.

Split from `dashboard_views` to keep every view module concise and focused.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from dashboard_views_common import (
    SECURITY_CATS,
    SEVERITY_WEIGHTS,
    as_float,
    control_posture_items,
    esc,
    grade,
    human_cat,
    int_field,
    normalize_severity,
    plural,
    safe_line,
    score_tone,
    str_field,
)
from dashboard_visuals import (
    render_behavioral_cards,
    render_code_snippet,
    render_hotspot_treemap,
    split_path,
)
from sarif_reporter import normalize_posix_path, normalize_uri, parse_related_locations


def _render_filter_controls(findings: list[dict[str, Any]]) -> str:
    """Build accessible severity, category, search, file-chip, and group controls."""
    sev_counts = {"high": 0, "medium": 0, "low": 0, "info": 0}
    cat_counts: dict[str, int] = {}
    for item in findings:
        sev = str(item.get("severity") or "low").lower()
        sev_counts[sev] = sev_counts.get(sev, 0) + 1
        cat = str(item.get("category") or "general").lower()
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
    sev_btns = [f'<button type="button" class="filter-btn" data-filter-severity="all" aria-pressed="true">All ({len(findings)})</button>'] + [
        f'<button type="button" class="filter-btn" data-filter-severity="{s}" aria-pressed="false">{s.title()} ({sev_counts[s]})</button>'
        for s in ("high", "medium", "low", "info")
    ]
    cat_btns = ['<button type="button" class="filter-btn" data-filter-category="all" aria-pressed="true">All categories</button>'] + [
        f'<button type="button" class="filter-btn" data-filter-category="{esc(c)}" aria-pressed="false">{esc(human_cat(c))} ({cat_counts[c]})</button>'
        for c in sorted(cat_counts)
    ]
    return (
        '<nav class="controls" aria-label="Finding filters">'
        f'<div class="filter-row"><span class="filter-label">Severity</span>{"".join(sev_btns)}</div>'
        f'<div class="filter-row"><span class="filter-label">Category</span>{"".join(cat_btns)}</div>'
        '<div class="filter-row toolbar-row"><div class="toolbar-left">'
        '<input id="finding-search" class="search-input" type="search" aria-label="Search issues" '
        'placeholder="Search file, rule, or CWE… (press /)" autocomplete="off" />'
        '<button type="button" id="file-filter-chip" class="filter-btn file-chip hidden" aria-label="Clear file filter"></button>'
        '<button type="button" id="reset-filters" class="action-btn btn-ghost">Reset</button>'
        '</div><div class="btn-row">'
        '<button type="button" id="toggle-remediation" class="action-btn" aria-pressed="false">Expand Guidance</button>'
        '<button type="button" id="group-toggle" class="action-btn" aria-pressed="false" '
        'aria-controls="findings-table-wrap grouped-findings">Group by File</button>'
        '</div></div></nav>'
    )


def _related_refs_text(finding: dict[str, Any], line: int) -> str:
    """Format comma-separated `uri:line` related-location references for a finding."""
    related = parse_related_locations(finding, normalize_uri(finding.get("file")), max(1, line))
    return ", ".join(
        f"{r['physicalLocation']['artifactLocation']['uri']}:{r['physicalLocation']['region']['startLine']}"
        for r in related
    )


def _render_remediation_details(
    finding: dict[str, Any], loc: str, sev: str, cat: str,
) -> str:
    """Render the collapsible remediation snippet & AI fix prompt box when present."""
    rem = str_field(finding, "remediation")
    snippet_html = render_code_snippet(finding.get("snippet"))
    if not rem and not snippet_html:
        return ""
    rule_id = str_field(finding, "rule_id", f"repo-guard/{cat}")
    conf = finding.get("confidence")
    conf_str = f"{int(round(float(conf) * 100))}%" if isinstance(conf, (int, float)) and conf > 0 else ""
    owasp = str_field(finding, "owasp")
    cwe = str_field(finding, "cwe")
    message = str_field(finding, "message")
    meta_parts = [f"Rule: {rule_id}"]
    if conf_str:
        meta_parts.append(f"Confidence: {conf_str}")
    if owasp:
        meta_parts.append(owasp)
    meta_bits = " · ".join(meta_parts)
    return (
        '<details class="rem-box"><summary>Remediation &amp; AI Fix Prompt</summary>'
        f'<div class="rem-body">{snippet_html}<div>{esc(rem)}</div>'
        f'<div class="rem-meta"><span>{esc(meta_bits)}</span>'
        f'<button type="button" class="copy-btn ai-fix-btn" data-loc="{esc(loc)}" data-sev="{esc(sev)}" '
        f'data-cat="{esc(cat)}" data-cwe="{esc(cwe)}" data-msg="{esc(message)}" data-rem="{esc(rem)}">'
        'Copy AI Fix Prompt</button></div></div></details>'
    )


def _render_finding_row(index: int, finding: dict[str, Any]) -> str:
    """Render one XSS-safe finding row with inline snippet, CWE/OWASP tags, and AI fix prompt."""
    sev = normalize_severity(finding.get("severity"))
    cat = str_field(finding, "category", "general").lower()
    file_path = normalize_posix_path(finding.get("file"))
    line = safe_line(finding.get("line"))
    loc = f"{file_path}:{line}" if line > 0 else file_path
    message = str_field(finding, "message")
    cwe = str_field(finding, "cwe")
    owasp = str_field(finding, "owasp")
    rem = str_field(finding, "remediation")
    rule_id = str_field(finding, "rule_id", f"repo-guard/{cat}")

    refs = _related_refs_text(finding, line)
    related_html = f'<div class="related-note">Related: {esc(refs)}</div>' if refs else ""
    cwe_html = f'<div><span class="cwe-pill">{esc(cwe)}</span></div>' if cwe else ""
    owasp_html = f'<span class="owasp-pill">{esc(owasp)}</span>' if owasp and owasp not in ("Code Quality", "Maintainability") else ""
    rem_html = _render_remediation_details(finding, loc, sev, cat)

    row_id = f"finding-{index}"
    search_blob = f"{sev} {cat} {human_cat(cat)} {cwe} {owasp} {rule_id} {loc} {message}".lower()
    return (
        f'<tr id="{row_id}" data-severity="{esc(sev)}" data-severity-rank="{SEVERITY_WEIGHTS[sev]}" '
        f'data-category="{esc(cat)}" data-file="{esc(file_path)}" data-line="{line}" '
        f'data-location="{esc(loc)}" data-message="{esc(message)}" data-related="{esc(refs)}" '
        f'data-cwe="{esc(cwe)}" data-owasp="{esc(owasp)}" data-remediation="{esc(rem)}" '
        f'data-search="{esc(search_blob)}">'
        f'<td><span class="badge sev-{sev}">{esc(sev)}</span></td>'
        f'<td><span class="cat-tag">{esc(human_cat(cat))}</span>{cwe_html}</td>'
        f'<td><div class="loc-cell">'
        f'<a class="loc-link" href="#{row_id}" data-location="{esc(loc)}" data-file="{esc(file_path)}" '
        f'title="Filter issues to {esc(file_path)}">{esc(loc)}</a>'
        f'<button type="button" class="copy-btn" data-copy-location="{esc(loc)}" aria-label="Copy location {esc(loc)}">Copy</button>'
        f'</div></td>'
        f'<td><div class="msg-main">{esc(message)}{owasp_html}</div>{related_html}{rem_html}</td></tr>'
    )


def render_findings_panel(findings: list[dict[str, Any]]) -> str:
    """Render the interactive Issues tab (controls, sortable table, grouped view)."""
    rows_html = (
        "\n".join(_render_finding_row(idx, item) for idx, item in enumerate(findings, start=1))
        if findings
        else '<tr><td colspan="4" class="meta">No issues found. Repository passed all active checks.</td></tr>'
    )
    table = (
        f'<div id="findings-table-wrap" class="table-wrap"><table><caption>All Issues ({len(findings)} total)</caption><thead><tr>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort-btn" data-sort-col="severity">Severity <span class="sort-indicator" aria-hidden="true">↕</span></button></th>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort-btn" data-sort-col="category">Category <span class="sort-indicator" aria-hidden="true">↕</span></button></th>'
        '<th scope="col" aria-sort="none"><button type="button" class="sort-btn" data-sort-col="location">Location <span class="sort-indicator" aria-hidden="true">↕</span></button></th>'
        f'<th scope="col">Issue &amp; Guidance</th></tr></thead><tbody>{rows_html}</tbody></table></div>'
    )
    return (
        f'<section id="findings-section" aria-label="Findings">{_render_filter_controls(findings)}'
        '<div class="status-row">'
        f'<p id="filter-status" class="status-bar" role="status" aria-live="polite">Showing {len(findings)} of {len(findings)} finding(s).</p>'
        '<p id="copy-status" class="status-bar" role="status" aria-live="polite"></p></div>'
        f'{table}<div id="grouped-findings" class="grouped-view hidden" aria-label="Findings grouped by file"></div></section>'
    )


def _hotspot_severity_badges(hotspot: dict[str, Any]) -> str:
    """Format inline severity count badges for a single file hotspot row."""
    bits = [
        f'<span class="badge sev-{s_key}">{hotspot[s_key]} {s_key}</span>'
        for s_key in ("high", "medium", "low")
        if hotspot[s_key]
    ]
    if not bits and hotspot["info"]:
        bits.append(f'<span class="badge sev-info">{hotspot["info"]} info</span>')
    return "".join(bits) or "—"


def _render_hotspot_row(hotspot: dict[str, Any], max_risk: int, commits: int) -> str:
    """Render one row in the Files Ranked by Risk table."""
    name, parent = split_path(hotspot["file"])
    pct = max(6.0, hotspot["risk"] / max_risk * 100.0)
    fill_cls = "fill-bad" if hotspot["high"] else ("fill-warn" if hotspot["medium"] else "fill-accent")
    parent_html = f'<div class="sub-line mono">{esc(parent)}</div>' if parent else ""
    c_lbl = f'{commits} {"commit" if commits == 1 else "commits"}' if commits else "—"
    return (
        f'<tr><td><div class="mono" title="{esc(hotspot["file"])}"><strong>{esc(name)}</strong></div>{parent_html}</td>'
        f'<td class="tnum"><div class="inline-bar">'
        f'<span class="rail"><span class="rail-fill {fill_cls}" style="width:{pct:.1f}%"></span></span>'
        f'<strong>{hotspot["risk"]}</strong></div></td>'
        f'<td><div class="sev-inline">{_hotspot_severity_badges(hotspot)}</div></td>'
        f'<td class="tnum meta" style="white-space:nowrap">{c_lbl}</td>'
        f'<td><button type="button" class="action-btn" data-jump-file="{esc(hotspot["file"])}">Inspect ({hotspot["total"]})</button></td></tr>'
    )


def render_hotspots_panel(
    hotspots: list[dict[str, Any]],
    forensics: dict[str, Any] | None = None,
) -> str:
    """Render the Files tab: clean treemap, plain-English git activity, and compact 5-col table."""
    treemap_html = render_hotspot_treemap(forensics, hotspots)
    forensics_html = render_behavioral_cards(forensics)
    if not hotspots and not treemap_html:
        return '<div class="empty-group">No offending files detected — repository is clean.</div>'
    max_risk = max((h["risk"] for h in hotspots), default=1) or 1
    churn_map = {h["file"]: h.get("commits", 0) for h in ((forensics or {}).get("hotspots") or [])}
    rows = [_render_hotspot_row(h, max_risk, churn_map.get(h["file"], 0)) for h in hotspots]
    table_html = (
        '<div class="table-wrap"><table><caption>Files Ranked by Risk</caption>'
        '<thead><tr><th scope="col">File</th><th scope="col">Risk Score</th>'
        '<th scope="col">Issues</th><th scope="col">Activity</th><th scope="col">Action</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    ) if rows else ""
    return f'<div class="stack-lg">{treemap_html}{forensics_html}{table_html}</div>'


def _render_security_strip(
    sec_findings: list[dict[str, Any]],
    metadata: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
) -> str:
    """Render the 4-card Security & AI Guard coverage summary strip."""
    sev_counts = Counter(str_field(f, "severity").lower() for f in sec_findings)
    sec_highs = sev_counts["high"]
    sec_meds = sev_counts["medium"]
    ai_meta = ai_guard or {}
    semgrep_note = "Semgrep skipped" if (metadata or {}).get("semgrep_skipped") else "Semgrep enabled"
    rule_cnt = int_field(ai_meta, "ai_rule_files_checked")
    hook_cnt = int_field(ai_meta, "agent_hooks_checked")
    mcp_cnt = int_field(ai_meta, "mcp_servers_checked")
    uni_cnt = int_field(ai_meta, "unicode_files_checked")
    issue_cls = "c-fail" if sec_highs else ("c-warn" if sec_findings else "c-pass")
    issue_sub = f"{sec_highs} high · {sec_meds} medium" if sec_findings else "All checks clear"
    return (
        '<div class="metric-strip">'
        f'<div class="metric-box"><div class="k">Built-in SAST</div><div class="v c-pass">Active</div>'
        f'<div class="s">OWASP 2025 · {esc(semgrep_note)}</div></div>'
        f'<div class="metric-box"><div class="k">AI &amp; Prompt Guard</div>'
        f'<div class="v tnum">{uni_cnt}</div>'
        f'<div class="s">files checked · {rule_cnt} rule {plural(rule_cnt, "file", "files")}</div></div>'
        f'<div class="metric-box"><div class="k">Agent &amp; MCP Audit</div>'
        f'<div class="v tnum">{mcp_cnt}</div>'
        f'<div class="s">MCP {plural(mcp_cnt, "server", "servers")} · {hook_cnt} {plural(hook_cnt, "hook", "hooks")}</div></div>'
        f'<div class="metric-box"><div class="k">Security Issues</div>'
        f'<div class="v tnum {issue_cls}">{len(sec_findings)}</div>'
        f'<div class="s">{issue_sub}</div></div>'
        '</div>'
    )


def _render_security_checklist(controls: list[dict[str, Any]]) -> str:
    """Render the OWASP 2025 & AI Guard control domain table card."""
    ctrl_rows = "".join(
        f'<tr><td><strong>{esc(c["title"])}</strong><div class="sub-line">{esc(c["sub"])}</div></td>'
        f'<td><span class="check-stat {c["cls"]}">{esc(c["lbl"])}</span></td>'
        f'<td class="tnum">{c["count"]}</td>'
        f'<td><button type="button" class="action-btn" data-jump-category="{esc(c["cat"])}">Inspect</button></td></tr>'
        for c in controls
    )
    return (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">OWASP 2025 &amp; AI Guard Checklist</h2>'
        '<p class="sec-sub">Deterministic offline checks across code, agents, CI, and dependencies</p></div>'
        '<div class="table-wrap"><table><thead><tr>'
        '<th scope="col">Control Domain</th><th scope="col">Status</th>'
        '<th scope="col">Issues</th><th scope="col">Action</th></tr></thead>'
        f'<tbody>{ctrl_rows}</tbody></table></div></article>'
    )


def _render_cwe_card(sec_findings: list[dict[str, Any]]) -> str:
    """Render the top-8 CWE Weakness Breakdown card."""
    cwe_counts = Counter(str(f.get("cwe")) for f in sec_findings if f.get("cwe"))
    top_cwes = cwe_counts.most_common(8)
    if top_cwes:
        max_cwe = top_cwes[0][1]
        cwe_rows = "".join(
            f'<button type="button" class="check-row" data-jump-query="{esc(cwe)}">'
            f'<span class="mono" style="font-weight:600;min-width:90px">{esc(cwe)}</span>'
            f'<span class="rail" style="flex:1;margin:0 .75rem"><span class="rail-fill fill-violet" style="width:{cnt/max_cwe*100:.1f}%"></span></span>'
            f'<span class="check-stat tnum">{cnt}</span></button>'
            for cwe, cnt in top_cwes
        )
        cwe_body = f'<div class="check-list">{cwe_rows}</div>'
    else:
        cwe_body = '<p class="meta c-pass">Zero CWE security weaknesses detected across scanned files.</p>'
    return (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">CWE Weakness Breakdown</h2>'
        '<p class="sec-sub">Click a CWE identifier to filter matching issues</p></div>'
        f'{cwe_body}</article>'
    )


def render_security_panel(
    findings: list[dict[str, Any]],
    metadata: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
) -> str:
    """Render the Security & AI Guard tab with zero table clipping on narrow panes."""
    sec_findings = [f for f in findings if str_field(f, "category").lower() in SECURITY_CATS]
    strip = _render_security_strip(sec_findings, metadata, ai_guard)
    controls = control_posture_items(findings, metadata, ai_guard, sbom)
    checklist_card = _render_security_checklist(controls)
    cwe_card = _render_cwe_card(sec_findings)
    return f'<div class="stack-lg">{strip}{checklist_card}{cwe_card}</div>'


def _render_gauge(
    title: str, display: str, percent: float | None, tone: str, subtitle: str,
) -> str:
    """Render one calm SVG telemetry gauge inside the collapsible details drawer."""
    circumference = 201.06
    clamped = 0.0 if percent is None else max(0.0, min(100.0, percent))
    offset = circumference * (1.0 - clamped / 100.0)
    aria = esc(f"{title}: {display}. {subtitle}".strip())
    return (
        f'<article class="gauge-card"><div class="gauge-title">{esc(title)}</div>'
        f'<svg class="gauge-svg" viewBox="0 0 80 80" role="img" aria-label="{aria}">'
        '<circle class="gauge-track" cx="40" cy="40" r="32" />'
        f'<circle class="gauge-arc {tone}" cx="40" cy="40" r="32" transform="rotate(-90 40 40)" '
        f'stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{offset:.2f}" />'
        f'<text class="gauge-val" x="40" y="45" text-anchor="middle">{esc(display)}</text>'
        f'</svg><div class="gauge-sub">{esc(subtitle)}</div></article>'
    )


def _render_core_score_gauges(scores: dict[str, Any]) -> list[str]:
    """Render the four primary health score SVG gauges."""
    cards: list[str] = []
    for key, label, sub in (
        ("quality", "Quality", "Code health / 100"),
        ("security", "Security", "SAST & AI Guard / 100"),
        ("drift", "Drift", "Architecture & clones / 100"),
        ("structure", "Structure", "AI readiness / 100"),
    ):
        num = as_float(scores.get(key))
        display = f"{num:.0f}" if num is not None else "n/a"
        subtitle = f"Grade {grade(num)} · {sub}" if num is not None else "Not measured"
        cards.append(_render_gauge(label, display, num, score_tone(num), subtitle))
    return cards


def _render_mi_gauge(metrics: dict[str, Any]) -> str:
    """Render the Maintainability Index gauge with Radon visual arc scaling."""
    mi_num = as_float(metrics.get("maintainability_index"))
    mi_band = str_field(metrics, "mi_band", "not measured")
    if mi_num is None:
        mi_visual_pct: float | None = None
    elif mi_num >= 20.0:
        mi_visual_pct = min(100.0, 68.0 + (mi_num - 20.0) * 1.6)
    else:
        mi_visual_pct = max(8.0, mi_num * 3.4)
    display = f"{mi_num:.1f}" if mi_num is not None else "n/a"
    return _render_gauge(
        "Maintainability (MI)", display, mi_visual_pct,
        score_tone(mi_num, good_min=20.0, warn_min=10.0), f"Band: {mi_band} (>= 20 good)",
    )


def _render_tdr_gauge(metrics: dict[str, Any]) -> str:
    """Render the Technical Debt Ratio gauge."""
    tdr = metrics.get("technical_debt") or {}
    ratio_num = as_float(tdr.get("ratio_percent"))
    tdr_pct = max(0.0, 100.0 - min(100.0, ratio_num * 2.0)) if ratio_num is not None else None
    inv = (100.0 - ratio_num) if ratio_num is not None else None
    display = f"{ratio_num:.1f}%" if ratio_num is not None else "n/a"
    return _render_gauge(
        "Debt Ratio (TDR)", display, tdr_pct,
        score_tone(inv, good_min=95.0, warn_min=90.0), f"Rating: {tdr.get('rating', 'n/a')}",
    )


def _render_sbom_gauge(scores: dict[str, Any], sbom: dict[str, Any] | None) -> str | None:
    """Render the optional SBOM Supply Chain gauge when SBOM data exists."""
    sbom_q = (sbom or {}).get("quality") or {}
    raw_score = scores.get("sbom") if scores.get("sbom") is not None else sbom_q.get("score")
    sbom_score = as_float(raw_score)
    if sbom_score is None and (sbom_q.get("total_components") or 0) <= 0:
        return None
    display = f"{sbom_score:.0f}" if sbom_score is not None else "n/a"
    subtitle = f"Grade {sbom_q.get('grade', '—')} · {sbom_q.get('total_components', 0)} pkgs"
    return _render_gauge("SBOM Supply Chain", display, sbom_score, score_tone(sbom_score), subtitle)


def render_gauges(scores: dict[str, Any], metrics: dict[str, Any] | None, sbom: dict[str, Any] | None) -> str:
    """Render detailed SVG telemetry gauges with visually accurate MI & TDR scaling."""
    safe_metrics = metrics or {}
    cards = _render_core_score_gauges(scores)
    cards.append(_render_mi_gauge(safe_metrics))
    cards.append(_render_tdr_gauge(safe_metrics))
    sbom_card = _render_sbom_gauge(scores, sbom)
    if sbom_card:
        cards.append(sbom_card)
    return "\n".join(cards)
