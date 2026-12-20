#!/usr/bin/env python3
"""
dashboard_visuals — Pure inline-SVG treemap, sparklines, behavioral git cards & code snippets.

Zero external CDN dependencies, strictly XSS-escaped, WCAG 2.2 accessible visualizations
tuned for both narrow side-pane (~750px) and wide desktop viewports.
"""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any


def _esc(value: Any) -> str:
    """Strictly HTML-escape arbitrary text."""
    return html.escape(str(value), quote=True)


def split_path(path: str) -> tuple[str, str]:
    """Split a POSIX path into `(basename, parent_dir)` for scannable display."""
    norm = str(path or ".").replace("\\", "/")
    if "/" not in norm:
        return norm, ""
    parent, name = norm.rsplit("/", 1)
    return name or norm, parent


_split_path = split_path


def render_code_snippet(snippet: list[dict[str, Any]] | None) -> str:
    """Render an XSS-safe inline code snippet box with highlighted offending line."""
    if not snippet:
        return ""
    lines_html: list[str] = []
    for row in snippet:
        ln = int(row.get("line") or 0)
        txt = str(row.get("text") or "")
        cls = "snip-line is-focus" if row.get("focus") else "snip-line"
        lines_html.append(
            f'<div class="{cls}"><span class="snip-ln tnum">{ln}</span>'
            f'<code class="snip-code">{_esc(txt)}</code></div>'
        )
    return f'<div class="snippet-box" role="region" aria-label="Source snippet">{"".join(lines_html)}</div>'


def _treemap_tone(risk: float, max_risk: float) -> tuple[str, str]:
    """Return `(fill_css_var, stroke_css_var)` for a hotspot tile based on normalized risk."""
    if max_risk <= 0 or risk <= 0:
        return "var(--good-bg)", "var(--good-bd)"
    ratio = risk / max_risk
    if ratio >= 0.65:
        return "var(--bad-bg)", "var(--bad-bd)"
    if ratio >= 0.25:
        return "var(--warn-bg)", "var(--warn-bd)"
    return "var(--info-bg)", "var(--info-bd)"


def _apply_weight_floor(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach a clamped `_w` weight so no tile collapses into an unlabeled sliver."""
    raw_weights = [float(max(30, int(x.get("loc") or 30))) for x in items]
    floor_w = max(30.0, max(raw_weights) * 0.22)
    return [{**it, "_w": max(w, floor_w)} for it, w in zip(items, raw_weights)]


def _partition_treemap_rows(weighted: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Pack weighted tiles into 1-3 balanced horizontal rows (max 4 tiles per row)."""
    count = len(weighted)
    num_rows = 1 if count <= 3 else (2 if count <= 7 else 3)
    row_target = sum(x["_w"] for x in weighted) / num_rows

    rows: list[list[dict[str, Any]]] = []
    cur_row: list[dict[str, Any]] = []
    cur_sum = 0.0
    for it in weighted:
        too_full = (cur_sum + it["_w"] > row_target * 1.18) or len(cur_row) >= 4
        if cur_row and too_full and len(rows) < num_rows - 1:
            rows.append(cur_row)
            cur_row, cur_sum = [], 0.0
        cur_row.append(it)
        cur_sum += it["_w"]
    if cur_row:
        rows.append(cur_row)
    return rows


def _rows_to_rects(
    rows: list[list[dict[str, Any]]], width: float, height: float,
) -> list[dict[str, Any]]:
    """Convert row partitions into positioned `(x, y, w, h)` rectangles."""
    rects: list[dict[str, Any]] = []
    row_h = height / max(1, len(rows))
    y = 0.0
    for row in rows:
        row_sum = max(1.0, sum(r["_w"] for r in row))
        x = 0.0
        for item in row:
            tile_w = (item["_w"] / row_sum) * width
            rects.append({**item, "x": x, "y": y, "w": tile_w, "h": row_h})
            x += tile_w
        y += row_h
    return rects


def _layout_labeled_treemap(
    items: list[dict[str, Any]], width: float = 960.0, height: float = 236.0,
) -> list[dict[str, Any]]:
    """Compute a proportional multi-row treemap guaranteeing every tile fits a readable label."""
    if not items:
        return []
    weighted = _apply_weight_floor(items)
    rows = _partition_treemap_rows(weighted)
    return _rows_to_rects(rows, width, height)


def _select_treemap_items(
    forensics: dict[str, Any] | None, hotspots: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Select up to 10 hotspot records from git forensics or static finding risk."""
    f_hotspots = (forensics or {}).get("hotspots") or []
    if f_hotspots:
        return f_hotspots[:10]
    return [
        {"file": h["file"], "loc": max(40, h["total"] * 35), "commits": 0, "hotspot_risk": float(h["risk"])}
        for h in hotspots[:10]
    ]


def _format_tile_labels(
    fp: str, loc: int, commits: int, width: float, risk: Any,
) -> tuple[str, str, str]:
    """Build truncated title, subtitle, and tooltip strings for one treemap tile."""
    short = Path(fp).name or fp
    c_word = "commit" if commits == 1 else "commits"
    sub = f"{loc} lines · {commits} {c_word}" if commits else f"{loc} lines"
    max_chars = max(8, int((width - 22) / 7.8))
    disp = short if len(short) <= max_chars else short[: max_chars - 1] + "…"
    sub_chars = max(8, int((width - 22) / 6.4))
    disp_sub = sub if len(sub) <= sub_chars else f"{loc}L · {commits}c"
    tip = f"{fp} — {loc} lines, {commits} {c_word}, risk score {risk}"
    return disp, disp_sub, tip


def _render_treemap_tile(rect: dict[str, Any], max_risk: float) -> str:
    """Render one accessible interactive SVG tile group for the hotspot treemap."""
    risk = float(rect.get("hotspot_risk") or 0.0)
    fill, stroke = _treemap_tone(risk, max_risk)
    fp = str(rect.get("file") or "")
    w, h = rect["w"], rect["h"]
    loc = int(rect.get("loc") or 0)
    commits = int(rect.get("commits") or 0)
    disp, disp_sub, tip = _format_tile_labels(fp, loc, commits, w, rect.get("hotspot_risk", 0))
    mid_y = rect["y"] + min(28.0, h * 0.42)
    return (
        f'<g class="tm-tile" data-jump-file="{_esc(fp)}" tabindex="0" role="button" aria-label="{_esc(tip)}">'
        f'<title>{_esc(tip)}</title>'
        f'<rect x="{rect["x"] + 3:.1f}" y="{rect["y"] + 3:.1f}" width="{max(8.0, w - 6):.1f}" '
        f'height="{max(8.0, h - 6):.1f}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.25" />'
        f'<text x="{rect["x"] + 13:.1f}" y="{mid_y:.1f}" class="tm-lbl">{_esc(disp)}</text>'
        f'<text x="{rect["x"] + 13:.1f}" y="{mid_y + 18:.1f}" class="tm-sub">{_esc(disp_sub)}</text>'
        f'</g>'
    )


def render_hotspot_treemap(forensics: dict[str, Any] | None, hotspots: list[dict[str, Any]]) -> str:
    """Render a zero-CDN interactive inline SVG File Hotspot Treemap with zero unlabeled boxes."""
    raw_items = _select_treemap_items(forensics, hotspots)
    if not raw_items:
        return ""

    max_risk = max((float(i.get("hotspot_risk") or 0.0) for i in raw_items), default=1.0)
    tiles = [_render_treemap_tile(r, max_risk) for r in _layout_labeled_treemap(raw_items)]
    legend = (
        '<div class="treemap-legend" aria-label="Treemap risk legend">'
        '<span class="leg-item"><span class="leg-swatch" style="background:var(--bad)"></span>High risk</span>'
        '<span class="leg-item"><span class="leg-swatch" style="background:var(--warn)"></span>Moderate</span>'
        '<span class="leg-item"><span class="leg-swatch" style="background:var(--info)"></span>Low</span>'
        '<span class="leg-item"><span class="leg-swatch" style="background:var(--good)"></span>Healthy</span>'
        '<span style="margin-left:auto">Box size = file size · Click a file to filter issues</span>'
        '</div>'
    )
    return (
        '<article class="card">'
        '<div class="sec-head"><h2 class="sec-title">Behavioral File Hotspot Treemap</h2>'
        f'<p class="sec-sub">Top {len(raw_items)} active files weighted by edit churn &amp; risk</p></div>'
        f'{legend}'
        '<svg class="treemap-svg" viewBox="0 0 960 236" role="img" aria-label="File hotspot treemap">'
        f'{"".join(tiles)}</svg></article>'
    )


def _render_coupling_card(coupled: list[dict[str, Any]]) -> str:
    """Render the Temporal Change Coupling card."""
    rows = []
    for item in coupled[:6]:
        na, _ = split_path(item["file_a"])
        nb, _ = split_path(item["file_b"])
        sh = int(item["shared_commits"])
        rows.append(
            f'<tr><td><div class="mono" title="{_esc(item["file_a"])}"><strong>{_esc(na)}</strong></div>'
            f'<div class="sub-line mono" title="{_esc(item["file_b"])}">↔ {_esc(nb)}</div></td>'
            f'<td class="tnum" style="white-space:nowrap">{sh} {"commit" if sh == 1 else "commits"}</td>'
            f'<td class="tnum"><strong>{item["coupling_pct"]}%</strong></td></tr>'
        )
    body = "".join(rows) or (
        '<tr><td colspan="3" class="meta">No strong hidden coupling detected (files rarely forced to change together).</td></tr>'
    )
    return (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Temporal Change Coupling</h2>'
        '<p class="sec-sub">Files frequently edited together</p></div>'
        '<div class="table-wrap"><table><thead><tr>'
        '<th scope="col">Paired Files</th><th scope="col">Shared</th><th scope="col">Co-Change</th>'
        f'</tr></thead><tbody>{body}</tbody></table></div></article>'
    )


def _render_bus_factor_card(bus_risks: list[dict[str, Any]]) -> str:
    """Render the Bus-Factor Knowledge Silos card."""
    rows = []
    for item in bus_risks[:6]:
        name, parent = split_path(item["file"])
        parent_html = f'<div class="sub-line mono">{_esc(parent)}</div>' if parent else ""
        rows.append(
            f'<tr><td><div class="mono" title="{_esc(item["file"])}"><strong>{_esc(name)}</strong></div>'
            f'{parent_html}</td>'
            f'<td class="tnum">{item["commits"]}</td>'
            f'<td class="tnum"><span class="badge sev-medium">{item["ownership_pct"]}% single owner</span></td></tr>'
        )
    body = "".join(rows) or (
        '<tr><td colspan="3" class="meta">Knowledge is well distributed across active hotspot files.</td></tr>'
    )
    return (
        '<article class="card"><div class="sec-head"><h2 class="sec-title">Bus-Factor Knowledge Silos</h2>'
        '<p class="sec-sub">Active files owned &gt;=80% by one author</p></div>'
        '<div class="table-wrap"><table><thead><tr>'
        '<th scope="col">Hotspot File</th><th scope="col">Commits</th><th scope="col">Ownership</th>'
        f'</tr></thead><tbody>{body}</tbody></table></div></article>'
    )


def render_behavioral_cards(forensics: dict[str, Any] | None) -> str:
    """Render plain-English Git Forensics summary strip, Temporal Change Coupling, and Bus Factor cards."""
    if not forensics or not forensics.get("available"):
        return ""
    window = forensics.get("window_days", 180)
    bus = forensics.get("bus_factor_risks") or []
    strip = (
        '<div class="metric-strip">'
        f'<div class="metric-box"><div class="k">Recent Commits</div>'
        f'<div class="v tnum">{forensics.get("commits_analyzed", 0)}</div>'
        f'<div class="s">in last {window} days</div></div>'
        f'<div class="metric-box"><div class="k">AI-Assisted</div>'
        f'<div class="v tnum">{forensics.get("ai_attributed_commits", 0)}</div>'
        '<div class="s">co-authored with AI</div></div>'
        f'<div class="metric-box"><div class="k">Fast-Changing Files</div>'
        f'<div class="v tnum">{forensics.get("rapid_churn_files", 0)}</div>'
        '<div class="s">edited repeatedly in 14d</div></div>'
        f'<div class="metric-box"><div class="k">Single-Owner Files</div>'
        f'<div class="v tnum">{len(bus)}</div>'
        '<div class="s">&gt;80% edits by 1 author</div></div>'
        '</div>'
    )
    couple_card = _render_coupling_card(forensics.get("change_coupling") or [])
    bus_card = _render_bus_factor_card(bus)
    return f'{strip}<div class="two-col">{couple_card}{bus_card}</div>'


def render_trend_sparklines(history: list[dict[str, Any]] | None) -> str:
    """Render inline SVG longitudinal trend sparklines when >=2 history runs exist."""
    if not history or len(history) < 2:
        return ""

    def spark(values: list[float], stroke: str) -> str:
        lo, hi = min(values), max(values)
        span = max(1.0, hi - lo)
        w, h = 120.0, 28.0
        pts = [
            f"{(i / max(1, len(values) - 1)) * w:.1f},{h - ((v - lo) / span) * (h - 6) - 3:.1f}"
            for i, v in enumerate(values)
        ]
        return (
            f'<svg class="spark-svg" viewBox="0 0 {w:.0f} {h:.0f}" aria-hidden="true">'
            f'<polyline fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" points="{" ".join(pts)}" /></svg>'
        )

    cards: list[str] = []
    for key, label, color in (
        ("quality", "Quality Score", "var(--good)"),
        ("security", "Security Score", "var(--accent)"),
        ("total_findings", "Open Issues", "var(--warn)"),
    ):
        vals = [float(h[key]) for h in history if isinstance(h.get(key), (int, float))]
        if len(vals) >= 2:
            delta = vals[-1] - vals[0]
            sign = "+" if delta > 0 else ""
            cards.append(
                f'<div class="metric-box"><div class="k">{_esc(label)} · {len(vals)} scans</div>'
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:.5rem;margin-top:.25rem">'
                f'<span class="v tnum">{vals[-1]:.0f} <span class="meta">({sign}{delta:.0f})</span></span>'
                f'{spark(vals, color)}</div></div>'
            )
    if not cards:
        return ""
    cols = min(3, len(cards))
    return (
        f'<section style="display:grid;grid-template-columns:repeat({cols},minmax(0,1fr));gap:.75rem" '
        f'aria-label="Longitudinal trends">{"".join(cards)}</section>'
    )
