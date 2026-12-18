#!/usr/bin/env python3
"""
dashboard_views — Calm, plain-English, narrow-pane-friendly HTML views for repo-guard.

Renders the 5-tab workspace designed for instant 3-second comprehension:
  1. Summary  (Verdict hero + 4 pillar rails, Start Here top-5 priority queue,
               security/quality checklist, files needing attention, collapsible gauges)
  2. Issues   (Multi-axis filters, sortable table, inline code snippets, AI fix prompts)
  3. Files    (Zero-mystery-box hotspot treemap, plain-English git activity, file risk table)
  4. Security (4-card coverage strip, full-width OWASP 2025 / AI Guard checklist, CWE breakdown)
  5. Packages (Vulnerabilities & Living VEX first, SBOM compliance & exports, 5-col inventory)
"""
from __future__ import annotations

import html
from collections import Counter
from typing import Any

from dashboard_assets import ICONS
from dashboard_visuals import (
    _split_path,
    render_behavioral_cards,
    render_code_snippet,
    render_hotspot_treemap,
    render_trend_sparklines,
)
from sarif_reporter import normalize_posix_path, normalize_uri, parse_related_locations

SEVERITY_WEIGHTS = {"high": 4, "medium": 3, "low": 2, "info": 1}
_RISK_POINTS = {"high": 10, "medium": 4, "low": 1, "info": 0}
_SECURITY_CATS = frozenset({"security", "ai_guard", "dependency", "supply_chain", "license"})

_CAT_LABELS = {
    "security": "Security",
    "ai_guard": "AI & Agent Guard",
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


def esc(value: Any) -> str:
    """Strictly HTML-escape arbitrary text for safe interpolation."""
    return html.escape(str(value), quote=True)


def safe_line(raw_line: Any) -> int:
    """Coerce a finding line number into a non-negative integer."""
    try:
        return max(0, int(raw_line or 0))
    except (TypeError, ValueError):
        return 0


def _as_float(value: Any) -> float | None:
    """Return float(value) for numeric inputs, otherwise None."""
    return float(value) if isinstance(value, (int, float)) else None


def _score_tone(value: float | None, good_min: float = 80.0, warn_min: float = 60.0) -> str:
    """Choose visual tone class for a higher-is-better numeric score."""
    if value is None:
        return "tone-neutral"
    return "tone-good" if value >= good_min else ("tone-warn" if value >= warn_min else "tone-bad")


def _fill_class(value: float | None, good_min: float = 80.0, warn_min: float = 60.0) -> str:
    """Return a progress-rail fill CSS class for a 0-100 score."""
    if value is None:
        return "fill-accent"
    return "fill-good" if value >= good_min else ("fill-warn" if value >= warn_min else "fill-bad")


def _grade(value: float | None) -> str:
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


def _human_cat(cat: str) -> str:
    """Convert an internal category slug into a clean human-readable label."""
    key = str(cat or "general").lower()
    return _CAT_LABELS.get(key, key.replace("_", " ").title())


def _truncate(text: str, limit: int = 160) -> str:
    """Shorten overly long inline descriptions cleanly without breaking words awkwardly."""
    s = str(text or "").strip()
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def _compute_file_hotspots(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate findings by file and rank highest weighted risk first."""
    by_file: dict[str, dict[str, Any]] = {}
    for item in findings:
        fp = normalize_posix_path(item.get("file"))
        sev = str(item.get("severity") or "low").lower()
        cat = str(item.get("category") or "general").lower()
        entry = by_file.setdefault(fp, {
            "file": fp, "risk": 0, "total": 0,
            "high": 0, "medium": 0, "low": 0, "info": 0, "categories": set(),
        })
        entry["total"] += 1
        entry["risk"] += _RISK_POINTS.get(sev, 1)
        if sev in ("high", "medium", "low", "info"):
            entry[sev] += 1
        entry["categories"].add(cat)
    ranked = sorted(by_file.values(), key=lambda x: (-x["risk"], -x["high"], -x["total"], x["file"]))
    for entry in ranked:
        entry["categories"] = sorted(entry["categories"])
    return ranked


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
    wb_on = bool((workbench or {}).get("enabled"))
    proj_path = str((workbench or {}).get("project_path") or "")
    sbom_items = (
        '<div class="menu-sep"></div>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="cyclonedx">'
        '<span>CycloneDX 1.6 SBOM</span><span class="menu-tag">.cdx.json</span></button>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="eu-cra">'
        '<span>EU CRA SBOM (BSI)</span><span class="menu-tag">.cdx.json</span></button>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="openvex">'
        '<span>OpenVEX 0.2.0</span><span class="menu-tag">.vex.json</span></button>'
        '<button type="button" class="menu-item" role="menuitem" data-download-sbom="spdx">'
        '<span>SPDX 2.3 SBOM</span><span class="menu-tag">.spdx.json</span></button>'
        if has_sbom else ""
    )
    sub_lbl = "" if project_name.strip().lower() == "repo-guard" else '<span class="brand-sub">repo-guard</span>'
    if wb_on:
        brand_mid = (
            f'<button type="button" id="project-switcher-btn" class="proj-switcher" '
            f'aria-haspopup="dialog" aria-expanded="false" title="Switch or analyze another project (p)">'
            f'{ICONS["folder"]}<span class="proj-switcher-name">{esc(project_name)}</span>'
            f'<span class="status-dot {dot_cls}" title="{dot_title}" aria-label="{dot_title}"></span>'
            f'{ICONS["chevron"]}</button>'
            f'{sub_lbl}'
        )
        rescan_btn = (
            f'<button type="button" id="rescan-btn" class="action-btn btn-ghost" '
            f'data-project-path="{esc(proj_path)}" data-project-name="{esc(project_name)}" '
            f'title="Re-analyze current project">{ICONS["refresh"]} Re-scan</button>'
        )
    else:
        brand_mid = (
            f'<h1 class="brand-name">{esc(project_name)}</h1>'
            f'<span class="status-dot {dot_cls}" title="{dot_title}" aria-label="{dot_title}"></span>'
            '<span class="brand-sub">repo-guard</span>'
        )
        rescan_btn = ""
    return (
        '<header class="topbar"><div class="topbar-inner">'
        '<div class="brand">'
        f'<div class="brand-ico">{ICONS["shield"]}</div>'
        f'{brand_mid}'
        '</div>'
        '<div class="topbar-actions">'
        f'{rescan_btn}'
        f'<button type="button" id="theme-toggle" class="action-btn btn-ghost" data-theme-mode="auto" '
        f'aria-label="Color theme: Auto. Click to cycle Auto, Dark, Light.">{ICONS["sunmoon"]} '
        '<span class="theme-label">Theme: Auto</span></button>'
        '<div class="menu-wrap">'
        f'<button type="button" id="export-menu-btn" class="action-btn" aria-haspopup="menu" aria-expanded="false">'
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


def render_gauges(scores: dict[str, Any], metrics: dict[str, Any] | None, sbom: dict[str, Any] | None) -> str:
    """Render detailed SVG telemetry gauges with visually accurate MI & TDR scaling."""
    cards: list[str] = []
    for key, label, sub in (
        ("quality", "Quality", "Code health / 100"),
        ("security", "Security", "SAST & AI Guard / 100"),
        ("drift", "Drift", "Architecture & clones / 100"),
        ("structure", "Structure", "AI readiness / 100"),
    ):
        num = _as_float(scores.get(key))
        cards.append(_render_gauge(
            label, f"{num:.0f}" if num is not None else "n/a", num,
            _score_tone(num), f"Grade {_grade(num)} · {sub}" if num is not None else "Not measured",
        ))
    mi_num = _as_float((metrics or {}).get("maintainability_index"))
    mi_band = str((metrics or {}).get("mi_band") or "not measured")
    # Visually map Radon MI (0..100 where >=20 is Grade A) so Grade A renders as a healthy green arc.
    mi_visual_pct = (
        None if mi_num is None
        else (min(100.0, 68.0 + (mi_num - 20.0) * 1.6) if mi_num >= 20.0 else max(8.0, mi_num * 3.4))
    )
    cards.append(_render_gauge(
        "Maintainability (MI)", f"{mi_num:.1f}" if mi_num is not None else "n/a", mi_visual_pct,
        _score_tone(mi_num, good_min=20.0, warn_min=10.0), f"Band: {mi_band} (>= 20 good)",
    ))
    tdr = (metrics or {}).get("technical_debt") or {}
    ratio_num = _as_float(tdr.get("ratio_percent"))
    tdr_pct = max(0.0, 100.0 - min(100.0, ratio_num * 2.0)) if ratio_num is not None else None
    inv = (100.0 - ratio_num) if ratio_num is not None else None
    cards.append(_render_gauge(
        "Debt Ratio (TDR)", f"{ratio_num:.1f}%" if ratio_num is not None else "n/a", tdr_pct,
        _score_tone(inv, good_min=95.0, warn_min=90.0), f"Rating: {tdr.get('rating', 'n/a')}",
    ))
    sbom_q = (sbom or {}).get("quality") or {}
    sbom_score = _as_float(scores.get("sbom") if scores.get("sbom") is not None else sbom_q.get("score"))
    if sbom_score is not None or (sbom_q.get("total_components") or 0) > 0:
        cards.append(_render_gauge(
            "SBOM Supply Chain", f"{sbom_score:.0f}" if sbom_score is not None else "n/a", sbom_score,
            _score_tone(sbom_score), f"Grade {sbom_q.get('grade', '—')} · {sbom_q.get('total_components', 0)} pkgs",
        ))
    return "\n".join(cards)


def _control_posture_items(
    findings: list[dict[str, Any]],
    metadata: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Compute plain-English pass/warn/fail/skipped statuses for 8 SOTA security & AI controls."""
    def match_count(pred: Any) -> tuple[int, int]:
        hits = [f for f in findings if pred(f)]
        highs = sum(1 for f in hits if str(f.get("severity") or "").lower() == "high")
        return len(hits), highs

    def status_for(total: int, highs: int, skipped: bool = False) -> tuple[str, str]:
        if skipped:
            return "c-muted", "Skipped"
        if highs > 0:
            return "c-fail", f"{highs} High"
        if total > 0:
            return "c-warn", f"{total} Warning{'s' if total != 1 else ''}"
        return "c-pass", "Passed"

    sca_skipped = bool((metadata or {}).get("sca_skipped"))
    ai_enabled = bool((ai_guard or {}).get("enabled", True))
    specs = [
        ("Injection & Code Safety", "SQL, command, eval/exec, and XSS checks",
         lambda f: f.get("cwe") in ("CWE-78", "CWE-89", "CWE-94", "CWE-95", "CWE-79"), "security", False),
        ("Secrets & Credentials", "API keys, tokens, and high-entropy leaks",
         lambda f: f.get("cwe") in ("CWE-798", "CWE-321"), "security", False),
        ("Deserialization & Crypto", "Pickle/YAML loading, TLS, JWT, weak hashes",
         lambda f: f.get("cwe") in ("CWE-502", "CWE-295", "CWE-328", "CWE-347", "CWE-611"), "security", False),
        ("Hidden Unicode & Trojan Source", "Invisible prompt tags & bidi overrides",
         lambda f: "unicode" in str(f.get("rule_id") or "") or "bidi" in str(f.get("rule_id") or ""), "ai_guard", not ai_enabled),
        ("AI Rules & MCP Integrity", "Agent rules poisoning, hooks & MCP pinning",
         lambda f: any(tok in str(f.get("rule_id") or "") for tok in ("rules-", "html-directive", "/mcp/", "/agent/")), "ai_guard", not ai_enabled),
        ("CI/CD & Container Safety", "GitHub Actions & Dockerfile hardening",
         lambda f: str(f.get("rule_id") or "").startswith(("repo-guard/ci/", "repo-guard/iac/")), "supply_chain", not ai_enabled),
        ("Supply-Chain & Lockfiles", "Lockfile pinning, typosquatting & licenses",
         lambda f: f.get("category") in ("supply_chain", "license") and not str(f.get("rule_id") or "").startswith(("repo-guard/ci/", "repo-guard/iac/")),
         "supply_chain", False),
        ("Known Package CVEs", f"{len((sbom or {}).get('components') or [])} packages checked via OSV & KEV",
         lambda f: f.get("category") == "dependency", "dependency", sca_skipped),
    ]
    out: list[dict[str, Any]] = []
    for title, sub, pred, jump_cat, skipped in specs:
        tot, highs = match_count(pred)
        cls, lbl = status_for(tot, highs, skipped)
        out.append({"title": title, "sub": sub, "cls": cls, "lbl": lbl, "cat": jump_cat, "count": tot})
    return out


def _render_hero(
    findings: list[dict[str, Any]],
    scores: dict[str, Any],
    gate: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
    hotspot_count: int,
) -> str:
    """Render the asymmetric Verdict Hero + 4 calm health pillar rails."""
    passed = True if not gate else bool(gate.get("passed", True))
    blocking = [f for f in findings if str(f.get("severity") or "").lower() == "high" and f.get("category") != "structure"]
    non_block = max(0, len(findings) - len(blocking))
    state_cls = "is-pass" if passed else "is-fail"
    eyebrow_txt = "Gate Passed" if passed else "Gate Failed"
    eyebrow_ico = ICONS["check"] if passed else ICONS["alert"]

    if not passed:
        if len(blocking) == 1:
            headline = "1 blocking issue to fix before merging"
        elif len(blocking) > 1:
            headline = f"{len(blocking)} blocking issues to fix before merging"
        else:
            headline = "Quality gate below release threshold"
        if blocking:
            top = blocking[0]
            top_file = normalize_posix_path(top.get("file"))
            top_msg = _truncate(str(top.get("message") or ""), 135)
            sep = "" if top_msg.endswith((".", "…")) else "."
            extra = (
                f" Plus {non_block} non-blocking suggestion{'s' if non_block != 1 else ''} across {hotspot_count} file{'s' if hotspot_count != 1 else ''}."
                if non_block else ""
            )
            desc = f"Primary blocker in {top_file}: {top_msg}{sep}{extra}"
        else:
            reasons = gate.get("reasons") if gate else []
            desc = "; ".join(str(r) for r in reasons) if reasons else "Review open issues below to satisfy the configured threshold."
    elif not findings:
        headline = "Ready to ship — zero issues found"
        desc = "All code quality, security, AI-guarding, and supply-chain checks passed cleanly."
    else:
        med_c = sum(1 for f in findings if str(f.get("severity") or "").lower() == "medium")
        other_c = len(findings) - med_c
        headline = f"Ready to ship — {len(findings)} minor improvement{'s' if len(findings) != 1 else ''}"
        desc = (
            f"All release gates passed. Found {med_c} medium and {other_c} low/info maintainability "
            f"suggestions across {hotspot_count} file{'s' if hotspot_count != 1 else ''}."
        )

    if blocking:
        primary_cta = f'<button type="button" class="action-btn btn-primary" data-jump-severity="high">Review Blocking Issue{"s" if len(blocking) != 1 else ""} {ICONS["arrow"]}</button>'
    elif findings:
        primary_cta = f'<button type="button" class="action-btn btn-primary" data-jump-tab="findings">Explore All Issues {ICONS["arrow"]}</button>'
    elif (sbom or {}).get("components"):
        primary_cta = f'<button type="button" class="action-btn btn-primary" data-jump-tab="sbom">Inspect Packages {ICONS["arrow"]}</button>'
    else:
        primary_cta = ""

    ai_cta = (
        f'<button type="button" class="action-btn" data-copy-ai-plan="1">{ICONS["sparkles"]} Copy AI Fix Plan</button>'
        if findings else ""
    )

    # 4 calm pillar progress rails on the right column
    q_val = _as_float(scores.get("quality"))
    s_val = _as_float(scores.get("security"))
    d_val = _as_float(scores.get("drift"))
    st_val = _as_float(scores.get("structure"))
    arch_vals = [v for v in (d_val, st_val) if v is not None]
    arch_val = (sum(arch_vals) / len(arch_vals)) if arch_vals else None
    sbom_q = (sbom or {}).get("quality") or {}
    pkg_val = _as_float(scores.get("sbom") if scores.get("sbom") is not None else sbom_q.get("score"))

    pillars = []
    for name, val, tab_target in (
        ("Code Quality", q_val, "findings"),
        ("Security & AI Guard", s_val, "security"),
        ("Architecture", arch_val, "hotspots"),
        ("Packages & SBOM", pkg_val, "sbom"),
    ):
        pct = 0.0 if val is None else max(4.0, min(100.0, val))
        score_txt = f"{val:.0f} / 100" if val is not None else "Not scanned"
        tone_cls = "c-muted" if val is None else ("c-pass" if val >= 80 else ("c-warn" if val >= 60 else "c-fail"))
        pillars.append(
            f'<div class="pillar-row">'
            f'<div class="pillar-head"><span class="pillar-name">{esc(name)}</span>'
            f'<span class="pillar-score {tone_cls}">{esc(score_txt)}</span></div>'
            f'<span class="rail"><span class="rail-fill {_fill_class(val)}" style="width:{pct:.1f}%"></span></span>'
            f'</div>'
        )

    return (
        f'<section class="hero-card {state_cls}" aria-label="Scan verdict">'
        '<div>'
        f'<div class="verdict-eyebrow {state_cls}">{eyebrow_ico} {eyebrow_txt}</div>'
        f'<h2 class="hero-title">{esc(headline)}</h2>'
        f'<p class="hero-desc">{esc(desc)}</p>'
        f'<div class="hero-actions">{primary_cta}{ai_cta}</div>'
        '</div>'
        f'<div class="pillar-list" aria-label="Health pillar scores">{"".join(pillars)}</div>'
        '</section>'
    )


def _render_priority_queue(findings: list[dict[str, Any]]) -> str:
    """Render the 'Start Here — Top Priority Actions' plain-English queue (top 5 items)."""
    if not findings:
        return ""
    ranked = sorted(
        findings,
        key=lambda f: (
            -SEVERITY_WEIGHTS.get(str(f.get("severity") or "low").lower(), 1),
            0 if str(f.get("category") or "").lower() in _SECURITY_CATS else 1,
            normalize_posix_path(f.get("file")),
            safe_line(f.get("line")),
        ),
    )
    top_items = ranked[:5]
    rows_html: list[str] = []
    for f in top_items:
        sev = str(f.get("severity") or "low").lower()
        sev = sev if sev in SEVERITY_WEIGHTS else "low"
        cat = str(f.get("category") or "general").lower()
        fp = normalize_posix_path(f.get("file"))
        line = safe_line(f.get("line"))
        loc = f"{fp}:{line}" if line > 0 else fp
        msg = str(f.get("message") or "")
        rem = str(f.get("remediation") or "")
        cwe = str(f.get("cwe") or "")
        hint_html = f'<div class="sub-line">Fix: {esc(_truncate(rem, 110))}</div>' if rem else ""
        cwe_span = f'<span class="cwe-pill" style="margin-top:0">{esc(cwe)}</span>' if cwe else ""
        rows_html.append(
            '<div class="action-item">'
            '<div class="action-main">'
            f'<span class="sev-dot sev-dot-{sev}" title="{sev.title()} severity"></span>'
            '<div style="min-width:0">'
            f'<div class="action-title">{esc(_truncate(msg, 150))}</div>'
            f'<div class="action-meta"><span class="mono">{esc(loc)}</span>'
            f'<span>· {esc(_human_cat(cat))}</span>{cwe_span}</div>{hint_html}'
            '</div></div>'
            '<div class="action-btns">'
            f'<button type="button" class="action-btn" data-jump-file="{esc(fp)}">Inspect</button>'
            f'<button type="button" class="copy-btn ai-fix-btn" data-loc="{esc(loc)}" data-sev="{esc(sev)}" '
            f'data-cat="{esc(cat)}" data-cwe="{esc(cwe)}" data-msg="{esc(msg)}" data-rem="{esc(rem)}">Copy AI Fix</button>'
            '</div></div>'
        )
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


def render_overview_panel(
    findings: list[dict[str, Any]],
    hotspots: list[dict[str, Any]],
    scores: dict[str, Any],
    metrics: dict[str, Any] | None,
    metadata: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
    gate: dict[str, Any] | None,
    history: list[dict[str, Any]] | None,
) -> str:
    """Render the calm, 3-second-scannable Summary tab."""
    hero_html = _render_hero(findings, scores, gate, sbom, len(hotspots))
    queue_html = _render_priority_queue(findings)
    spark_html = render_trend_sparklines(history)

    controls = _control_posture_items(findings, metadata, ai_guard, sbom)
    check_rows = "".join(
        f'<button type="button" class="check-row" data-jump-category="{esc(c["cat"])}">'
        f'<div class="check-left"><div><span class="check-label">{esc(c["title"])}</span>'
        f'<span class="check-hint">{esc(c["sub"])}</span></div></div>'
        f'<span class="check-stat {c["cls"]}">{esc(c["lbl"])}</span></button>'
        for c in controls
    )
    checks_card = (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Security &amp; Quality Checks</h2>'
        f'<button type="button" class="link-btn" data-jump-tab="security">Details {ICONS["arrow"]}</button></div>'
        f'<div class="check-list">{check_rows}</div></article>'
    )

    file_rows = []
    for h in hotspots[:6]:
        name, parent = _split_path(h["file"])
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
    files_card = (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Files Needing Attention</h2>'
        f'<button type="button" class="link-btn" data-jump-tab="hotspots">All files {ICONS["arrow"]}</button></div>'
        f'<div class="check-list">{files_body}</div></article>'
    )

    gauges_drawer = (
        '<details class="details-card">'
        f'<summary class="details-summary"><span>Detailed Health Telemetry &amp; Gauges</span>'
        f'<span class="meta">Click to expand {ICONS["chevron"]}</span></summary>'
        f'<section aria-label="Health score gauges" class="gauges">{render_gauges(scores, metrics, sbom)}</section>'
        '</details>'
    )
    return (
        f'<div class="stack-lg">{hero_html}{queue_html}{spark_html}'
        f'<section class="two-col" aria-label="Checks and files overview">{checks_card}{files_card}</section>'
        f'{gauges_drawer}</div>'
    )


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
        f'<button type="button" class="filter-btn" data-filter-category="{esc(c)}" aria-pressed="false">{esc(_human_cat(c))} ({cat_counts[c]})</button>'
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


def _render_finding_row(index: int, finding: dict[str, Any]) -> str:
    """Render one XSS-safe finding row with inline snippet, CWE/OWASP tags, and AI fix prompt."""
    sev = str(finding.get("severity") or "low").lower()
    sev = sev if sev in SEVERITY_WEIGHTS else "low"
    cat = str(finding.get("category") or "general").lower()
    file_path = normalize_posix_path(finding.get("file"))
    line = safe_line(finding.get("line"))
    loc = f"{file_path}:{line}" if line > 0 else file_path
    message = str(finding.get("message") or "")
    cwe = str(finding.get("cwe") or "")
    owasp = str(finding.get("owasp") or "")
    rem = str(finding.get("remediation") or "")
    rule_id = str(finding.get("rule_id") or f"repo-guard/{cat}")
    conf = finding.get("confidence")
    conf_str = f"{int(round(float(conf) * 100))}%" if isinstance(conf, (int, float)) and conf > 0 else ""

    related = parse_related_locations(finding, normalize_uri(finding.get("file")), max(1, line))
    refs = ", ".join(f"{r['physicalLocation']['artifactLocation']['uri']}:{r['physicalLocation']['region']['startLine']}" for r in related)
    related_html = f'<div class="related-note">Related: {esc(refs)}</div>' if refs else ""
    cwe_html = f'<div><span class="cwe-pill">{esc(cwe)}</span></div>' if cwe else ""
    owasp_html = f'<span class="owasp-pill">{esc(owasp)}</span>' if owasp and owasp not in ("Code Quality", "Maintainability") else ""
    rem_html = ""
    snippet_html = render_code_snippet(finding.get("snippet"))
    if rem or snippet_html:
        meta_bits = " · ".join(b for b in (f"Rule: {rule_id}", f"Confidence: {conf_str}" if conf_str else "", owasp) if b)
        rem_html = (
            '<details class="rem-box"><summary>Remediation &amp; AI Fix Prompt</summary>'
            f'<div class="rem-body">{snippet_html}<div>{esc(rem)}</div>'
            f'<div class="rem-meta"><span>{esc(meta_bits)}</span>'
            f'<button type="button" class="copy-btn ai-fix-btn" data-loc="{esc(loc)}" data-sev="{esc(sev)}" '
            f'data-cat="{esc(cat)}" data-cwe="{esc(cwe)}" data-msg="{esc(message)}" data-rem="{esc(rem)}">'
            'Copy AI Fix Prompt</button></div></div></details>'
        )

    row_id = f"finding-{index}"
    search_blob = f"{sev} {cat} {_human_cat(cat)} {cwe} {owasp} {rule_id} {loc} {message}".lower()
    return (
        f'<tr id="{row_id}" data-severity="{esc(sev)}" data-severity-rank="{SEVERITY_WEIGHTS[sev]}" '
        f'data-category="{esc(cat)}" data-file="{esc(file_path)}" data-line="{line}" '
        f'data-location="{esc(loc)}" data-message="{esc(message)}" data-related="{esc(refs)}" '
        f'data-cwe="{esc(cwe)}" data-owasp="{esc(owasp)}" data-remediation="{esc(rem)}" '
        f'data-search="{esc(search_blob)}">'
        f'<td><span class="badge sev-{sev}">{esc(sev)}</span></td>'
        f'<td><span class="cat-tag">{esc(_human_cat(cat))}</span>{cwe_html}</td>'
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
    rows = []
    for h in hotspots:
        name, parent = _split_path(h["file"])
        pct = max(6.0, h["risk"] / max_risk * 100.0)
        fill_cls = "fill-bad" if h["high"] else ("fill-warn" if h["medium"] else "fill-accent")
        commits = churn_map.get(h["file"], 0)
        sev_bits = []
        for s_key in ("high", "medium", "low"):
            if h[s_key]:
                sev_bits.append(f'<span class="badge sev-{s_key}">{h[s_key]} {s_key}</span>')
        if not sev_bits and h["info"]:
            sev_bits.append(f'<span class="badge sev-info">{h["info"]} info</span>')
        parent_html = f'<div class="sub-line mono">{esc(parent)}</div>' if parent else ""
        c_lbl = f'{commits} {"commit" if commits == 1 else "commits"}' if commits else "—"
        rows.append(
            f'<tr><td><div class="mono" title="{esc(h["file"])}"><strong>{esc(name)}</strong></div>{parent_html}</td>'
            f'<td class="tnum"><div class="inline-bar">'
            f'<span class="rail"><span class="rail-fill {fill_cls}" style="width:{pct:.1f}%"></span></span>'
            f'<strong>{h["risk"]}</strong></div></td>'
            f'<td><div class="sev-inline">{"".join(sev_bits) or "—"}</div></td>'
            f'<td class="tnum meta" style="white-space:nowrap">{c_lbl}</td>'
            f'<td><button type="button" class="action-btn" data-jump-file="{esc(h["file"])}">Inspect ({h["total"]})</button></td></tr>'
        )
    table_html = (
        '<div class="table-wrap"><table><caption>Files Ranked by Risk</caption>'
        '<thead><tr><th scope="col">File</th><th scope="col">Risk Score</th>'
        '<th scope="col">Issues</th><th scope="col">Activity</th><th scope="col">Action</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    ) if rows else ""
    return f'<div class="stack-lg">{treemap_html}{forensics_html}{table_html}</div>'


def render_security_panel(
    findings: list[dict[str, Any]],
    metadata: dict[str, Any] | None,
    ai_guard: dict[str, Any] | None,
    sbom: dict[str, Any] | None,
) -> str:
    """Render the Security & AI Guard tab with zero table clipping on narrow panes."""
    sec_findings = [f for f in findings if str(f.get("category") or "").lower() in _SECURITY_CATS]
    sec_highs = sum(1 for f in sec_findings if str(f.get("severity") or "").lower() == "high")
    sec_meds = sum(1 for f in sec_findings if str(f.get("severity") or "").lower() == "medium")
    ai_meta = ai_guard or {}
    semgrep_note = "Semgrep skipped" if (metadata or {}).get("semgrep_skipped") else "Semgrep enabled"
    rule_cnt = int(ai_meta.get("ai_rule_files_checked") or 0)
    hook_cnt = int(ai_meta.get("agent_hooks_checked") or 0)
    mcp_cnt = int(ai_meta.get("mcp_servers_checked") or 0)
    uni_cnt = int(ai_meta.get("unicode_files_checked") or 0)
    strip = (
        '<div class="metric-strip">'
        f'<div class="metric-box"><div class="k">Built-in SAST</div><div class="v c-pass">Active</div>'
        f'<div class="s">OWASP 2025 · {esc(semgrep_note)}</div></div>'
        f'<div class="metric-box"><div class="k">AI &amp; Prompt Guard</div>'
        f'<div class="v tnum">{uni_cnt}</div>'
        f'<div class="s">files checked · {rule_cnt} rule {"file" if rule_cnt == 1 else "files"}</div></div>'
        f'<div class="metric-box"><div class="k">Agent &amp; MCP Audit</div>'
        f'<div class="v tnum">{mcp_cnt}</div>'
        f'<div class="s">MCP {"server" if mcp_cnt == 1 else "servers"} · {hook_cnt} {"hook" if hook_cnt == 1 else "hooks"}</div></div>'
        f'<div class="metric-box"><div class="k">Security Issues</div>'
        f'<div class="v tnum {"c-fail" if sec_highs else ("c-warn" if sec_findings else "c-pass")}">{len(sec_findings)}</div>'
        f'<div class="s">{f"{sec_highs} high · {sec_meds} medium" if sec_findings else "All checks clear"}</div></div>'
        '</div>'
    )

    controls = _control_posture_items(findings, metadata, ai_guard, sbom)
    ctrl_rows = "".join(
        f'<tr><td><strong>{esc(c["title"])}</strong><div class="sub-line">{esc(c["sub"])}</div></td>'
        f'<td><span class="check-stat {c["cls"]}">{esc(c["lbl"])}</span></td>'
        f'<td class="tnum">{c["count"]}</td>'
        f'<td><button type="button" class="action-btn" data-jump-category="{esc(c["cat"])}">Inspect</button></td></tr>'
        for c in controls
    )
    checklist_card = (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">OWASP 2025 &amp; AI Guard Checklist</h2>'
        '<p class="sec-sub">Deterministic offline checks across code, agents, CI, and dependencies</p></div>'
        '<div class="table-wrap"><table><thead><tr>'
        '<th scope="col">Control Domain</th><th scope="col">Status</th>'
        '<th scope="col">Issues</th><th scope="col">Action</th></tr></thead>'
        f'<tbody>{ctrl_rows}</tbody></table></div></article>'
    )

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
    cwe_card = (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">CWE Weakness Breakdown</h2>'
        '<p class="sec-sub">Click a CWE identifier to filter matching issues</p></div>'
        f'{cwe_body}</article>'
    )
    return f'<div class="stack-lg">{strip}{checklist_card}{cwe_card}</div>'


def _plain_reachability(label: str, is_vuln: bool = False) -> tuple[str, str]:
    """Translate technical reachability labels into plain English + contextual tone class."""
    raw = label or "Potentially Reachable"
    hot_cls = "reach-hot" if is_vuln else "reach-info"
    mapping = {
        "Reachable Function": ("Called in code", hot_cls),
        "Reachable Dependency": ("Imported directly", hot_cls),
        "Reachable by Inclusion": ("Loaded at install", hot_cls),
        "Unreachable Dependency": ("Transitive only", "reach-cool"),
        "Test/Dev-Only": ("Dev/test only", "reach-cool"),
        "Direct": ("Direct", "reach-info"),
        "Transitive": ("Transitive", "reach-cool"),
    }
    return mapping.get(raw, ("Needs review", "reach-warn"))


def _reach_pill(label: str, is_vuln: bool = False) -> str:
    """Format a plain-English reachability pill with technical tooltip."""
    text, cls = _plain_reachability(label, is_vuln=is_vuln)
    return f'<span class="reach-pill {cls}" title="{esc(label or text)}">{esc(text)}</span>'


def _render_sbom_vulns(vulns: list[dict[str, Any]], sca_skipped: bool) -> str:
    """Render a clear 5-column Known Vulnerabilities & Living VEX Triage table."""
    if sca_skipped:
        return (
            '<article class="card"><div class="sec-head"><h2 class="sec-title">Known Package Vulnerabilities</h2>'
            '<span class="check-stat c-muted">Skipped</span></div>'
            '<p class="meta">Live CVE lookup was skipped via <code>--no-sca</code>. Run without <code>--no-sca</code> '
            'to check packages against OSV.dev, CISA KEV, and FIRST EPSS.</p></article>'
        )
    if not vulns:
        return (
            '<article class="card"><div class="sec-head"><h2 class="sec-title">Known Package Vulnerabilities</h2>'
            '<span class="check-stat c-pass">0 CVEs</span></div>'
            '<p class="meta">Zero known vulnerabilities matched in OSV.dev for your pinned packages.</p></article>'
        )
    rows = []
    for v in vulns:
        sev = str(v.get("severity") or "medium").lower()
        cid = ((v.get("aliases") or [])[:1] + (v.get("ids") or ["UNKNOWN"])[:1])[0]
        cvss = f"CVSS {v['cvss_score']:.1f}" if isinstance(v.get("cvss_score"), (int, float)) else ""
        epss = f"{float(v['epss']) * 100:.1f}% exploit risk" if isinstance(v.get("epss"), (int, float)) else ""
        risk_sub = " · ".join(x for x in (cvss, epss) if x)
        kev_html = ' <span class="kev-badge">KEV</span>' if v.get("kev") else ""
        reach = str(v.get("reachability") or "Potentially Reachable")
        ssvc = v.get("ssvc") or {"decision": "Track*", "tone": "info"}
        decision_map = {"Act Now": "Fix now", "Attend": "Patch soon", "Track*": "Monitor", "Track / Auto-VEX": "Low risk"}
        urg_txt = decision_map.get(str(ssvc.get("decision") or ""), "Monitor")
        urg_cls = "c-fail" if ssvc.get("tone") == "bad" else ("c-warn" if ssvc.get("tone") == "warn" else "c-muted")
        default_vex = "not_affected" if reach in ("Unreachable Dependency", "Test/Dev-Only") and not v.get("kev") else "affected"
        fix = f'<span class="fix-badge">&gt;= {esc(v["fixed_version"])}</span>' if v.get("fixed_version") else '<span class="meta">Check advisory</span>'
        vex_sel = (
            f'<select class="vex-select" data-vex-id="{esc(cid)}" aria-label="VEX status for {esc(cid)}">'
            f'<option value="affected"{" selected" if default_vex == "affected" else ""}>Affected</option>'
            f'<option value="not_affected"{" selected" if default_vex == "not_affected" else ""}>Not affected</option>'
            '<option value="under_investigation">Investigating</option></select>'
        )
        risk_html = f'<div class="sub-line">{esc(risk_sub)}</div>' if risk_sub else ""
        rows.append(
            f'<tr><td><div class="pkg-head"><strong class="mono">{esc(v.get("name"))}</strong>'
            f'<span class="ver-tag">{esc(v.get("version"))}</span></div>'
            f'<div class="sub-line mono">{esc(cid)}</div></td>'
            f'<td><div><span class="badge sev-{sev}">{esc(sev)}</span>{kev_html}</div>'
            f'<div class="sub-line {urg_cls}" style="font-weight:600">{esc(urg_txt)}</div></td>'
            f'<td><div>{_reach_pill(reach, is_vuln=True)}</div>{risk_html}</td>'
            f'<td>{fix}</td><td>{vex_sel}</td></tr>'
        )
    return (
        '<div class="table-wrap"><table>'
        f'<caption>Known Vulnerabilities &amp; Living VEX Triage ({len(vulns)} package{"s" if len(vulns) != 1 else ""})</caption>'
        '<thead><tr><th scope="col">Package</th><th scope="col">Priority</th>'
        '<th scope="col">Used in Code?</th><th scope="col">Upgrade To</th>'
        f'<th scope="col">VEX Status</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def render_sbom_panel(sbom: dict[str, Any] | None, metadata: dict[str, Any] | None) -> str:
    """Render the Packages / SBOM & Supply Chain tab with plain-English clarity."""
    if not sbom or not (sbom.get("components") or sbom.get("manifests")):
        return (
            '<div class="empty-group">No dependency manifests or lockfiles discovered in this repository '
            '(supports uv.lock, pyproject.toml, poetry.lock, Pipfile.lock, requirements*.txt, '
            'package-lock.json, pnpm-lock.yaml, yarn.lock, package.json, Cargo.lock, go.mod/go.sum, '
            'Gemfile.lock, composer.lock, and GitHub Actions workflows).</div>'
        )
    q = sbom.get("quality") or {}
    comps = sbom.get("components") or []
    vulns = sbom.get("vulnerabilities") or []
    ecos = sbom.get("ecosystems") or {}
    bd = q.get("breakdown") or {}
    manifests = sbom.get("manifests") or []

    direct_vulns = sum(1 for v in vulns if v.get("reachability") in ("Reachable Function", "Reachable Dependency", "Reachable by Inclusion"))
    if vulns:
        summary_line = (
            f"{len(comps)} packages across {len(manifests)} manifest{'s' if len(manifests) != 1 else ''} · "
            f"{len(vulns)} advisory match{'es' if len(vulns) != 1 else ''} "
            f"({direct_vulns} directly reachable in your code)."
        )
    else:
        summary_line = (
            f"{len(comps)} packages tracked across {len(manifests)} manifest{'s' if len(manifests) != 1 else ''} · "
            "0 known vulnerabilities."
        )

    vulns_html = _render_sbom_vulns(vulns, bool((metadata or {}).get("sca_skipped")))

    # Clean SBOM Completeness + Compliance Exports split
    quality_rails = "".join(
        f'<div class="pillar-row"><div class="pillar-head"><span class="pillar-name">{esc(lbl)}</span>'
        f'<span class="pillar-score tnum">{float(bd.get(k, 0)):.0f}%</span></div>'
        f'<span class="rail"><span class="rail-fill fill-good" style="width:{float(bd.get(k, 0)):.1f}%"></span></span></div>'
        for k, lbl in (
            ("version_pct", "Resolved Versions"), ("purl_pct", "Package URLs (purl)"),
            ("hash_pct", "Integrity Hashes"), ("pin_pct", "Pinned Dependencies"),
            ("graph_pct", "Dependency Graph"), ("license_pct", "License Metadata"),
        )
    )
    sbom_score_num = _as_float(q.get("score"))
    sbom_tone_cls = "c-muted" if sbom_score_num is None else ("c-pass" if sbom_score_num >= 80 else ("c-warn" if sbom_score_num >= 60 else "c-fail"))
    compliance_split = (
        '<div class="two-col">'
        '<article class="card"><div class="sec-head"><h2 class="sec-title">SBOM &amp; Supply Chain Quality</h2>'
        f'<span class="check-stat {sbom_tone_cls}">Grade {esc(q.get("grade", "N/A"))} · {esc(q.get("score", "n/a"))}/100</span></div>'
        f'<div class="pillar-list">{quality_rails}</div></article>'
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Compliance &amp; SBOM Exports</h2>'
        '<p class="sec-sub">NTIA, EU CRA &amp; OpenVEX ready</p></div>'
        '<div class="metric-strip" style="grid-template-columns:repeat(2,minmax(0,1fr));margin-bottom:.85rem">'
        f'<div class="metric-box"><div class="k">Total Packages</div><div class="v tnum">{len(comps)}</div></div>'
        f'<div class="metric-box"><div class="k">Hash-Verified</div><div class="v tnum">{q.get("hashed_components", 0)}</div></div>'
        f'<div class="metric-box"><div class="k">Manifests</div><div class="v tnum">{len(manifests)}</div></div>'
        f'<div class="metric-box"><div class="k">Phantom Imports</div><div class="v tnum">{len(sbom.get("phantom_imports") or [])}</div></div></div>'
        '<div class="btn-row">'
        f'<button type="button" class="action-btn btn-primary" data-download-sbom="cyclonedx">{ICONS["download"]} Download CycloneDX 1.6 (.cdx.json)</button>'
        f'<button type="button" class="action-btn" data-download-sbom="eu-cra">{ICONS["download"]} EU CRA SBOM (BSI)</button>'
        f'<button type="button" class="action-btn" data-download-sbom="openvex">{ICONS["download"]} Download OpenVEX 0.2.0</button>'
        f'<button type="button" class="action-btn" data-download-sbom="spdx">{ICONS["download"]} Download SPDX 2.3 (.spdx.json)</button>'
        '</div>'
        f'<p class="sub-line" style="margin-top:.65rem">Sources: {esc(", ".join(manifests))}</p></article></div>'
    )

    eco_opts = "".join(f'<option value="{esc(e)}">{esc(e)} ({cnt})</option>' for e, cnt in sorted(ecos.items()))
    comp_rows = []
    for c in comps:
        eco = str(c.get("ecosystem") or "")
        name = str(c.get("name") or "")
        ver = str(c.get("version") or "")
        purl = str(c.get("purl") or "")
        hashes = c.get("hashes") or []
        h_html = f'<span class="hash-ok">{esc(hashes[0]["alg"])}:{esc(hashes[0]["content"][:8])}…</span>' if hashes else '<span class="hash-miss">no hash</span>'
        lics = ", ".join(c.get("licenses") or [])
        lic_html = f'<div class="sub-line">{esc(lics)}</div>' if lics else ""
        direct_flag = "true" if c.get("direct") else "false"
        scope_lbl = "Direct" if c.get("direct") else "Transitive"
        search_txt = f"{eco} {name} {ver} {purl} {lics} {c.get('manifest', '')}".lower()
        comp_rows.append(
            f'<tr data-eco="{esc(eco)}" data-direct="{direct_flag}" data-search="{esc(search_txt)}">'
            f'<td><div class="pkg-head"><strong class="mono">{esc(name)}</strong><span class="ver-tag">{esc(ver)}</span></div>'
            f'<div class="sub-line mono">{esc(purl)}</div></td>'
            f'<td><span class="cat-tag">{esc(eco)}</span></td>'
            f'<td>{_reach_pill(str(c.get("reachability") or scope_lbl))}</td>'
            f'<td>{h_html}{lic_html}</td>'
            f'<td class="mono meta">{esc(c.get("manifest") or "")}</td></tr>'
        )

    inv_controls = (
        '<div class="controls" style="margin-bottom:0"><div class="filter-row toolbar-row"><div class="toolbar-left">'
        '<input id="sbom-search" class="search-input" type="search" aria-label="Filter packages" '
        'placeholder="Filter package, purl, or license…" autocomplete="off" />'
        f'<select id="sbom-eco-select" class="select-input" aria-label="Filter by ecosystem"><option value="all">All ecosystems</option>{eco_opts}</select>'
        '<button type="button" id="sbom-direct-toggle" class="action-btn" aria-pressed="false">Direct Only</button>'
        f'</div><p id="sbom-filter-status" class="status-bar" role="status" aria-live="polite">Showing {len(comps)} of {len(comps)} package(s).</p></div></div>'
    )
    inv_table = (
        '<div class="table-wrap"><table id="sbom-components-table">'
        f'<caption>All Packages ({len(comps)} total)</caption>'
        '<thead><tr><th scope="col">Package</th><th scope="col">Ecosystem</th>'
        '<th scope="col">Usage</th><th scope="col">Integrity &amp; License</th>'
        f'<th scope="col">Source</th></tr></thead><tbody>{"".join(comp_rows)}</tbody></table></div>'
    )
    intro = (
        f'<div class="sec-head" style="margin-bottom:0"><h2 class="sec-title">Packages &amp; Supply Chain</h2>'
        f'<p class="sec-sub">{esc(summary_line)}</p></div>'
    )
    return f'<div class="stack-lg">{intro}{vulns_html}{compliance_split}<div class="stack-md">{inv_controls}{inv_table}</div></div>'
