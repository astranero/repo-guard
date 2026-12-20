#!/usr/bin/env python3
"""
dashboard_views_sbom — HTML view for the Packages, Vulnerabilities & Living VEX tab.

Split from `dashboard_views` to keep every view module concise and focused.
"""
from __future__ import annotations

from typing import Any

from dashboard_assets import ICONS
from dashboard_views_common import as_float, esc, plural, score_tone, str_field

_SSVC_DECISIONS = {
    "Act Now": "Fix now",
    "Attend": "Patch soon",
    "Track*": "Monitor",
    "Track / Auto-VEX": "Low risk",
}
_SSVC_TONE_CLASSES = {"bad": "c-fail", "warn": "c-warn"}
_DIRECT_REACH_LABELS = frozenset({"Reachable Function", "Reachable Dependency", "Reachable by Inclusion"})
_SBOM_QUALITY_FIELDS: tuple[tuple[str, str], ...] = (
    ("version_pct", "Resolved Versions"),
    ("purl_pct", "Package URLs (purl)"),
    ("hash_pct", "Integrity Hashes"),
    ("pin_pct", "Pinned Dependencies"),
    ("graph_pct", "Dependency Graph"),
    ("license_pct", "License Metadata"),
)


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


def _vuln_risk_summary(vuln: dict[str, Any]) -> str:
    """Format optional CVSS and EPSS risk summary subtitle for a vulnerability."""
    parts: list[str] = []
    if isinstance(vuln.get("cvss_score"), (int, float)):
        parts.append(f"CVSS {vuln['cvss_score']:.1f}")
    if isinstance(vuln.get("epss"), (int, float)):
        parts.append(f"{float(vuln['epss']) * 100:.1f}% exploit risk")
    return " · ".join(parts)


def _render_vex_select(cid: str, default_vex: str) -> str:
    """Render the interactive VEX status `<select>` dropdown for one CVE."""
    aff_sel = " selected" if default_vex == "affected" else ""
    not_sel = " selected" if default_vex == "not_affected" else ""
    return (
        f'<select class="vex-select" data-vex-id="{esc(cid)}" aria-label="VEX status for {esc(cid)}">'
        f'<option value="affected"{aff_sel}>Affected</option>'
        f'<option value="not_affected"{not_sel}>Not affected</option>'
        '<option value="under_investigation">Investigating</option></select>'
    )


def _render_sbom_vuln_row(vuln: dict[str, Any]) -> str:
    """Render one row in the Known Vulnerabilities & Living VEX Triage table."""
    sev = str_field(vuln, "severity", "medium").lower()
    aliases = vuln.get("aliases") or []
    ids = vuln.get("ids") or ["UNKNOWN"]
    cid = (aliases[:1] + ids[:1])[0]
    risk_sub = _vuln_risk_summary(vuln)
    risk_html = f'<div class="sub-line">{esc(risk_sub)}</div>' if risk_sub else ""
    kev_html = ' <span class="kev-badge">KEV</span>' if vuln.get("kev") else ""
    reach = str_field(vuln, "reachability", "Potentially Reachable")
    ssvc = vuln.get("ssvc") or {"decision": "Track*", "tone": "info"}
    urg_txt = _SSVC_DECISIONS.get(str_field(ssvc, "decision"), "Monitor")
    urg_cls = _SSVC_TONE_CLASSES.get(str(ssvc.get("tone") or ""), "c-muted")
    is_unreachable = reach in ("Unreachable Dependency", "Test/Dev-Only") and not vuln.get("kev")
    vex_sel = _render_vex_select(cid, "not_affected" if is_unreachable else "affected")
    fix = f'<span class="fix-badge">&gt;= {esc(vuln["fixed_version"])}</span>' if vuln.get("fixed_version") else '<span class="meta">Check advisory</span>'
    return (
        f'<tr><td><div class="pkg-head"><strong class="mono">{esc(vuln.get("name"))}</strong>'
        f'<span class="ver-tag">{esc(vuln.get("version"))}</span></div>'
        f'<div class="sub-line mono">{esc(cid)}</div></td>'
        f'<td><div><span class="badge sev-{sev}">{esc(sev)}</span>{kev_html}</div>'
        f'<div class="sub-line {urg_cls}" style="font-weight:600">{esc(urg_txt)}</div></td>'
        f'<td><div>{_reach_pill(reach, is_vuln=True)}</div>{risk_html}</td>'
        f'<td>{fix}</td><td>{vex_sel}</td></tr>'
    )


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
    rows = [_render_sbom_vuln_row(v) for v in vulns]
    pkg_lbl = plural(len(vulns), "package", "packages")
    return (
        '<div class="table-wrap"><table>'
        f'<caption>Known Vulnerabilities &amp; Living VEX Triage ({len(vulns)} {pkg_lbl})</caption>'
        '<thead><tr><th scope="col">Package</th><th scope="col">Priority</th>'
        '<th scope="col">Used in Code?</th><th scope="col">Upgrade To</th>'
        f'<th scope="col">VEX Status</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def _sbom_summary_line(
    comps: list[dict[str, Any]],
    manifests: list[str],
    vulns: list[dict[str, Any]],
) -> str:
    """Compose the plain-English summary subtitle for the Packages tab."""
    m_lbl = plural(len(manifests), "manifest", "manifests")
    if not vulns:
        return f"{len(comps)} packages tracked across {len(manifests)} {m_lbl} · 0 known vulnerabilities."
    direct_vulns = sum(1 for v in vulns if v.get("reachability") in _DIRECT_REACH_LABELS)
    v_lbl = plural(len(vulns), "match", "matches")
    return (
        f"{len(comps)} packages across {len(manifests)} {m_lbl} · "
        f"{len(vulns)} advisory {v_lbl} ({direct_vulns} directly reachable in your code)."
    )


def _render_sbom_compliance_split(
    quality: dict[str, Any],
    comps: list[dict[str, Any]],
    manifests: list[str],
    sbom: dict[str, Any],
) -> str:
    """Render the side-by-side SBOM completeness rails and compliance export buttons."""
    bd = quality.get("breakdown") or {}
    quality_rails = "".join(
        f'<div class="pillar-row"><div class="pillar-head"><span class="pillar-name">{esc(lbl)}</span>'
        f'<span class="pillar-score tnum">{float(bd.get(k, 0)):.0f}%</span></div>'
        f'<span class="rail"><span class="rail-fill fill-good" style="width:{float(bd.get(k, 0)):.1f}%"></span></span></div>'
        for k, lbl in _SBOM_QUALITY_FIELDS
    )
    sbom_tone_cls = score_tone(as_float(quality.get("score")), kind="stat")
    phantom_cnt = len(sbom.get("phantom_imports") or [])
    return (
        '<div class="two-col">'
        '<article class="card"><div class="sec-head"><h2 class="sec-title">SBOM &amp; Supply Chain Quality</h2>'
        f'<span class="check-stat {sbom_tone_cls}">Grade {esc(quality.get("grade", "N/A"))} · {esc(quality.get("score", "n/a"))}/100</span></div>'
        f'<div class="pillar-list">{quality_rails}</div></article>'
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Compliance &amp; SBOM Exports</h2>'
        '<p class="sec-sub">NTIA, EU CRA &amp; OpenVEX ready</p></div>'
        '<div class="metric-strip" style="grid-template-columns:repeat(2,minmax(0,1fr));margin-bottom:.85rem">'
        f'<div class="metric-box"><div class="k">Total Packages</div><div class="v tnum">{len(comps)}</div></div>'
        f'<div class="metric-box"><div class="k">Hash-Verified</div><div class="v tnum">{quality.get("hashed_components", 0)}</div></div>'
        f'<div class="metric-box"><div class="k">Manifests</div><div class="v tnum">{len(manifests)}</div></div>'
        f'<div class="metric-box"><div class="k">Phantom Imports</div><div class="v tnum">{phantom_cnt}</div></div></div>'
        '<div class="btn-row">'
        f'<button type="button" class="action-btn btn-primary" data-download-sbom="cyclonedx">{ICONS["download"]} Download CycloneDX 1.6 (.cdx.json)</button>'
        f'<button type="button" class="action-btn" data-download-sbom="eu-cra">{ICONS["download"]} EU CRA SBOM (BSI)</button>'
        f'<button type="button" class="action-btn" data-download-sbom="openvex">{ICONS["download"]} Download OpenVEX 0.2.0</button>'
        f'<button type="button" class="action-btn" data-download-sbom="spdx">{ICONS["download"]} Download SPDX 2.3 (.spdx.json)</button>'
        '</div>'
        f'<p class="sub-line" style="margin-top:.65rem">Sources: {esc(", ".join(manifests))}</p></article></div>'
    )


def _render_sbom_component_row(comp: dict[str, Any]) -> str:
    """Render one package row for the SBOM inventory table."""
    eco = str_field(comp, "ecosystem")
    name = str_field(comp, "name")
    ver = str_field(comp, "version")
    purl = str_field(comp, "purl")
    hashes = comp.get("hashes") or []
    h_html = f'<span class="hash-ok">{esc(hashes[0]["alg"])}:{esc(hashes[0]["content"][:8])}…</span>' if hashes else '<span class="hash-miss">no hash</span>'
    lics = ", ".join(comp.get("licenses") or [])
    lic_html = f'<div class="sub-line">{esc(lics)}</div>' if lics else ""
    is_direct = bool(comp.get("direct"))
    direct_flag = "true" if is_direct else "false"
    scope_lbl = "Direct" if is_direct else "Transitive"
    manifest = str_field(comp, "manifest")
    search_txt = f"{eco} {name} {ver} {purl} {lics} {manifest}".lower()
    return (
        f'<tr data-eco="{esc(eco)}" data-direct="{direct_flag}" data-search="{esc(search_txt)}">'
        f'<td><div class="pkg-head"><strong class="mono">{esc(name)}</strong><span class="ver-tag">{esc(ver)}</span></div>'
        f'<div class="sub-line mono">{esc(purl)}</div></td>'
        f'<td><span class="cat-tag">{esc(eco)}</span></td>'
        f'<td>{_reach_pill(str_field(comp, "reachability", scope_lbl))}</td>'
        f'<td>{h_html}{lic_html}</td>'
        f'<td class="mono meta">{esc(manifest)}</td></tr>'
    )


def _render_sbom_inventory(comps: list[dict[str, Any]], ecos: dict[str, int]) -> str:
    """Render the filterable SBOM package inventory controls and table."""
    eco_opts = "".join(f'<option value="{esc(e)}">{esc(e)} ({cnt})</option>' for e, cnt in sorted(ecos.items()))
    comp_rows = [_render_sbom_component_row(c) for c in comps]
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
    return f'<div class="stack-md">{inv_controls}{inv_table}</div>'


def render_sbom_panel(sbom: dict[str, Any] | None, metadata: dict[str, Any] | None) -> str:
    """Render the Packages / SBOM & Supply Chain tab with plain-English clarity."""
    if not sbom or not (sbom.get("components") or sbom.get("manifests")):
        return (
            '<div class="empty-group">No dependency manifests or lockfiles discovered in this repository '
            '(supports uv.lock, pyproject.toml, poetry.lock, Pipfile.lock, requirements*.txt, '
            'package-lock.json, pnpm-lock.yaml, yarn.lock, package.json, Cargo.lock, go.mod/go.sum, '
            'Gemfile.lock, composer.lock, and GitHub Actions workflows).</div>'
        )
    quality = sbom.get("quality") or {}
    comps = sbom.get("components") or []
    vulns = sbom.get("vulnerabilities") or []
    ecos = sbom.get("ecosystems") or {}
    manifests = sbom.get("manifests") or []

    summary_line = _sbom_summary_line(comps, manifests, vulns)
    vulns_html = _render_sbom_vulns(vulns, bool((metadata or {}).get("sca_skipped")))
    compliance_split = _render_sbom_compliance_split(quality, comps, manifests, sbom)
    inventory_html = _render_sbom_inventory(comps, ecos)
    intro = (
        f'<div class="sec-head" style="margin-bottom:0"><h2 class="sec-title">Packages &amp; Supply Chain</h2>'
        f'<p class="sec-sub">{esc(summary_line)}</p></div>'
    )
    return f'<div class="stack-lg">{intro}{vulns_html}{compliance_split}{inventory_html}</div>'
