#!/usr/bin/env python3
"""
dashboard_assets_css — Calm, Linear/Vercel-inspired WCAG 2.2 CSS stylesheet.

Zero external CDNs, zero gradients, zero glow, one hairline-border elevation system,
tuned zinc-obsidian dark & crisp alabaster light palettes, and narrow-pane responsive rules.
"""
from __future__ import annotations

# Tuned Zinc-Obsidian Dark Palette (Linear / Raycast inspired — calm, zero blue-glare).
DARK_THEME_VARS = (
    "--bg: #0c0d10; --surface: #13151a; --surface-alt: #191c23; --surface-hover: #21252f; "
    "--text: #f3f4f6; --text-2: #c9cdd6; --muted: #8b92a1; "
    "--border: rgba(255,255,255,0.085); --border-strong: rgba(255,255,255,0.16); "
    "--accent: #6ea8fe; --accent-fg: #081222; --accent-soft: rgba(110, 168, 254, 0.12); "
    "--focus: #8ab8ff; "
    "--good: #3dd68c; --good-bg: rgba(61, 214, 140, 0.10); --good-bd: rgba(61, 214, 140, 0.28); "
    "--warn: #f5b942; --warn-bg: rgba(245, 185, 66, 0.11); --warn-bd: rgba(245, 185, 66, 0.30); "
    "--bad: #f46a6a; --bad-bg: rgba(244, 106, 106, 0.11); --bad-bd: rgba(244, 106, 106, 0.32); "
    "--info: #6ea8fe; --info-bg: rgba(110, 168, 254, 0.10); --info-bd: rgba(110, 168, 254, 0.28); "
    "--violet: #b197fc; --violet-bg: rgba(177, 151, 252, 0.11); "
    "--track: rgba(255,255,255,0.08); --menu-shadow: 0 12px 32px rgba(0,0,0,0.55);"
)

DASHBOARD_CSS = f"""
:root {{
  color-scheme: light dark;
  --bg: #f7f8fa; --surface: #ffffff; --surface-alt: #f2f4f7; --surface-hover: #e9edf3;
  --text: #111827; --text-2: #374151; --muted: #5b6474;
  --border: rgba(15, 23, 42, 0.09); --border-strong: rgba(15, 23, 42, 0.18);
  --accent: #2563eb; --accent-fg: #ffffff; --accent-soft: rgba(37, 99, 235, 0.08);
  --focus: #2563eb;
  --good: #15803d; --good-bg: rgba(21, 128, 61, 0.08); --good-bd: rgba(21, 128, 61, 0.24);
  --warn: #b45309; --warn-bg: rgba(180, 83, 9, 0.09); --warn-bd: rgba(180, 83, 9, 0.26);
  --bad: #c81e1e; --bad-bg: rgba(200, 30, 30, 0.08); --bad-bd: rgba(200, 30, 30, 0.25);
  --info: #1d4ed8; --info-bg: rgba(29, 78, 216, 0.08); --info-bd: rgba(29, 78, 216, 0.22);
  --violet: #6d28d9; --violet-bg: rgba(109, 40, 217, 0.08);
  --track: rgba(15, 23, 42, 0.08); --menu-shadow: 0 10px 28px rgba(15, 23, 42, 0.14);
  --mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
}}
:root[data-theme="light"] {{ color-scheme: light; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ {DARK_THEME_VARS} }} }}
:root[data-theme="dark"] {{ color-scheme: dark; {DARK_THEME_VARS} }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  background: var(--bg); color: var(--text); line-height: 1.5; font-size: 14px; -webkit-font-smoothing: antialiased;
}}
.tnum {{ font-variant-numeric: tabular-nums; }}
.mono {{ font-family: var(--mono); }}
.ico {{ width: 17px; height: 17px; flex-shrink: 0; }}
.ico-sm {{ width: 14px; height: 14px; }}
.skip-link {{
  position: absolute; left: -999px; top: 0; background: var(--accent); color: var(--accent-fg);
  padding: .5rem 1rem; min-height: 36px; display: inline-flex; align-items: center; z-index: 200; border-radius: .5rem; font-weight: 600;
}}
.skip-link:focus {{ left: .75rem; top: .75rem; }}
:focus-visible {{ outline: 2px solid var(--focus); outline-offset: 2px; scroll-margin-top: 64px; }}
tr:target {{ background: var(--accent-soft); scroll-margin-top: 64px; }}

/* Slim Sticky Top App Bar (Linear/Vercel aesthetic) */
.topbar {{
  position: sticky; top: 0; z-index: 60; background: var(--surface); border-bottom: 1px solid var(--border);
  isolation: isolate;
}}
.topbar-inner {{
  max-width: 1200px; margin: 0 auto; padding: 0 1.25rem; height: 54px;
  display: flex; align-items: center; justify-content: space-between; gap: .75rem;
}}
.brand {{ display: flex; align-items: center; gap: .55rem; min-width: 0; }}
.brand-ico {{
  width: 28px; height: 28px; border-radius: 7px; background: var(--surface-alt); border: 1px solid var(--border);
  color: var(--accent); display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
}}
.brand-name {{
  margin: 0; font-size: .95rem; font-weight: 650; letter-spacing: -.01em; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}}
.brand-sub {{ color: var(--muted); font-size: .78rem; font-weight: 500; white-space: nowrap; }}
.proj-switcher {{
  appearance: none; border: 1px solid var(--border); background: var(--surface-alt); color: var(--text);
  font: inherit; font-size: .9rem; font-weight: 650; letter-spacing: -.01em; cursor: pointer;
  padding: .24rem .62rem; min-height: 34px; border-radius: 8px;
  display: inline-flex; align-items: center; gap: .45rem; max-width: 260px;
  transition: background .14s ease, border-color .14s ease;
}}
.proj-switcher:hover {{ background: var(--surface-hover); border-color: var(--accent); }}
.proj-switcher-name {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.modal-backdrop {{
  position: fixed; inset: 0; z-index: 120; background: rgba(0, 0, 0, 0.56);
  backdrop-filter: blur(4px); display: flex; align-items: flex-start; justify-content: center;
  padding: 4.5rem 1rem 1.5rem;
}}
.modal-card {{
  width: 100%; max-width: 560px; max-height: calc(100vh - 6rem); overflow: hidden;
  background: var(--surface); border: 1px solid var(--border-strong); border-radius: 14px;
  box-shadow: var(--menu-shadow); display: flex; flex-direction: column;
}}
.modal-head {{
  padding: .95rem 1.15rem .8rem; border-bottom: 1px solid var(--border);
  display: flex; align-items: flex-start; justify-content: space-between; gap: .75rem;
}}
.modal-title {{ margin: 0; font-size: 1rem; font-weight: 680; letter-spacing: -.01em; }}
.modal-body {{ padding: .9rem 1.15rem; display: flex; flex-direction: column; gap: .75rem; overflow-y: auto; }}
.modal-input-row {{ display: flex; gap: .5rem; align-items: center; }}
.modal-input-row .search-input {{ max-width: none; flex: 1; }}
.opt-row {{ display: flex; flex-wrap: wrap; gap: .85rem; align-items: center; font-size: .79rem; color: var(--text-2); }}
.opt-lbl {{ display: inline-flex; align-items: center; gap: .38rem; cursor: pointer; min-height: 28px; }}
.modal-status {{
  padding: .6rem .78rem; border-radius: 8px; border: 1px solid var(--info-bd); background: var(--info-bg);
  color: var(--text); font-size: .81rem; display: flex; align-items: center; gap: .55rem;
}}
.modal-status.is-err {{ border-color: var(--bad-bd); background: var(--bad-bg); color: var(--bad); }}
.spinner {{
  width: 14px; height: 14px; border-radius: 999px; border: 2px solid var(--border-strong);
  border-top-color: var(--accent); animation: rg-spin .75s linear infinite; flex-shrink: 0;
}}
@keyframes rg-spin {{ to {{ transform: rotate(360deg); }} }}
.proj-list {{ display: flex; flex-direction: column; border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
.proj-item {{
  appearance: none; width: 100%; border: 0; border-bottom: 1px solid var(--border); background: transparent;
  color: var(--text); font: inherit; text-align: left; cursor: pointer; padding: .68rem .85rem;
  min-height: 44px; display: flex; align-items: center; justify-content: space-between; gap: .75rem;
  transition: background .12s ease;
}}
.proj-item:last-child {{ border-bottom: 0; }}
.proj-item:hover {{ background: var(--surface-alt); }}
.proj-item.is-active {{ background: var(--accent-soft); }}
.proj-item-main {{ display: flex; flex-direction: column; gap: .18rem; min-width: 0; }}
.proj-item-name {{ font-weight: 620; font-size: .86rem; display: flex; align-items: center; gap: .4rem; }}
.proj-tags {{ display: flex; flex-wrap: wrap; gap: .3rem; }}
.proj-tag {{
  font-size: .68rem; font-weight: 550; padding: .04rem .36rem; border-radius: 4px;
  background: var(--surface-alt); border: 1px solid var(--border); color: var(--muted);
}}
.proj-item-stat {{ display: flex; align-items: center; gap: .45rem; font-size: .77rem; color: var(--muted); white-space: nowrap; flex-shrink: 0; }}
.modal-foot {{
  padding: .68rem 1.15rem; border-top: 1px solid var(--border); background: var(--surface-alt);
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .5rem; font-size: .75rem; color: var(--muted);
}}
.status-dot {{
  width: 8px; height: 8px; border-radius: 999px; flex-shrink: 0; display: inline-block;
}}
.dot-pass {{ background: var(--good); }} .dot-fail {{ background: var(--bad); }}
.topbar-actions {{ display: flex; align-items: center; gap: .4rem; flex-shrink: 0; }}

/* Clean Underline Tab Navigation (fits single row even at 700px) */
.nav-strip {{ position: sticky; top: 54px; z-index: 50; background: var(--surface); border-bottom: 1px solid var(--border); }}
.nav-inner {{
  max-width: 1200px; margin: 0 auto; padding: 0 1.25rem;
  display: flex; align-items: center; justify-content: space-between; gap: .75rem; overflow-x: auto;
}}
.tablist {{ display: flex; align-items: center; gap: .2rem; flex-shrink: 0; }}
.tab-btn {{
  appearance: none; border: 0; border-bottom: 2px solid transparent; background: transparent;
  color: var(--muted); font: inherit; font-weight: 550; font-size: .84rem;
  padding: .68rem .75rem; min-height: 40px; cursor: pointer; white-space: nowrap;
  display: inline-flex; align-items: center; gap: .4rem;
  transition: color .15s ease, border-color .15s ease;
}}
.tab-btn:hover {{ color: var(--text); }}
.tab-btn[aria-selected="true"] {{ color: var(--text); border-bottom-color: var(--accent); font-weight: 650; }}
.tab-count {{
  font-size: .72rem; font-weight: 600; padding: .04rem .38rem; border-radius: 999px;
  background: var(--surface-alt); color: var(--muted); font-variant-numeric: tabular-nums;
}}
.tab-btn[aria-selected="true"] .tab-count {{ background: var(--accent-soft); color: var(--accent); }}
.nav-meta {{ color: var(--muted); font-size: .76rem; white-space: nowrap; }}

/* Floating Export Menu */
.menu-wrap {{ position: relative; }}
.menu-panel {{
  position: absolute; right: 0; top: calc(100% + 6px); min-width: 230px; z-index: 80;
  background: var(--surface); border: 1px solid var(--border-strong); border-radius: 10px;
  padding: .35rem; box-shadow: var(--menu-shadow); display: flex; flex-direction: column; gap: 2px;
}}
.menu-item {{
  appearance: none; width: 100%; border: 0; background: transparent; color: var(--text);
  font: inherit; font-size: .82rem; font-weight: 500; text-align: left; cursor: pointer;
  padding: .48rem .65rem; border-radius: 6px; min-height: 34px;
  display: flex; align-items: center; justify-content: space-between; gap: .5rem;
  transition: background .14s ease;
}}
.menu-item:hover {{ background: var(--surface-alt); }}
.menu-sep {{ height: 1px; background: var(--border); margin: .25rem .35rem; }}
.menu-tag {{ font-size: .68rem; color: var(--muted); font-family: var(--mono); }}

/* Main Content Container */
.container {{ max-width: 1200px; margin: 0 auto; padding: 1.5rem 1.25rem 3.5rem; }}
.stack-lg {{ display: flex; flex-direction: column; gap: 1.5rem; }}
.stack-md {{ display: flex; flex-direction: column; gap: 1rem; }}

/* Verdict Hero (Asymmetric Editorial Card — passes 3-second test!) */
.hero-card {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
  padding: 1.35rem 1.5rem; display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(240px, 1fr);
  gap: 1.5rem; align-items: center;
}}
.hero-card.is-fail {{ border-left: 3px solid var(--bad); }}
.hero-card.is-pass {{ border-left: 3px solid var(--good); }}
.verdict-eyebrow {{
  display: inline-flex; align-items: center; gap: .38rem; font-size: .74rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: .05em; margin-bottom: .4rem;
}}
.verdict-eyebrow.is-fail {{ color: var(--bad); }}
.verdict-eyebrow.is-pass {{ color: var(--good); }}
.hero-title {{ margin: 0; font-size: 1.45rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.25; }}
.hero-desc {{ margin: .45rem 0 1rem; color: var(--text-2); font-size: .88rem; max-width: 58ch; }}
.hero-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }}

/* Pillar Scorecard (Right column of hero — calm progress rails instead of 7 cramped circles) */
.pillar-list {{ display: flex; flex-direction: column; gap: .68rem; }}
.pillar-row {{ display: flex; flex-direction: column; gap: .25rem; }}
.pillar-head {{ display: flex; align-items: baseline; justify-content: space-between; font-size: .8rem; }}
.pillar-name {{ font-weight: 600; color: var(--text-2); }}
.pillar-score {{ font-weight: 700; font-variant-numeric: tabular-nums; }}
.rail {{ display: block; width: 100%; height: 6px; border-radius: 999px; background: var(--track); overflow: hidden; }}
.rail-fill {{ display: block; height: 100%; border-radius: 999px; transition: width .3s ease; }}
.fill-good {{ background: var(--good); }} .fill-warn {{ background: var(--warn); }}
.fill-bad {{ background: var(--bad); }} .fill-accent {{ background: var(--accent); }}
.fill-violet {{ background: var(--violet); }}

/* Section Headings */
.sec-head {{ display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: .5rem; margin-bottom: .75rem; }}
.sec-title {{ margin: 0; font-size: .96rem; font-weight: 650; letter-spacing: -.01em; }}
.sec-sub {{ color: var(--muted); font-size: .8rem; margin: 0; }}

/* Priority Action Cards ("Start Here") */
.action-list {{ display: flex; flex-direction: column; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }}
.action-item {{
  padding: .9rem 1.1rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem;
  border-bottom: 1px solid var(--border); transition: background .14s ease;
}}
.action-item:last-child {{ border-bottom: 0; }}
.action-item:hover {{ background: var(--surface-alt); }}
.action-main {{ display: flex; align-items: flex-start; gap: .75rem; min-width: 0; flex: 1 1 320px; }}
.sev-dot {{ width: 9px; height: 9px; border-radius: 999px; margin-top: .42rem; flex-shrink: 0; }}
.sev-dot-high {{ background: var(--bad); }} .sev-dot-medium {{ background: var(--warn); }}
.sev-dot-low {{ background: var(--info); }} .sev-dot-info {{ background: var(--muted); }}
.action-title {{ font-weight: 600; font-size: .88rem; color: var(--text); line-height: 1.35; }}
.action-meta {{ color: var(--muted); font-size: .78rem; margin-top: .18rem; display: flex; flex-wrap: wrap; gap: .45rem; align-items: center; }}
.action-btns {{ display: flex; align-items: center; gap: .4rem; flex-shrink: 0; }}

/* Clean 2-Col Split */
.two-col {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 1.1rem 1.2rem; min-width: 0; }}

/* Clean Check Rows (No noisy pill soup) */
.check-list {{ display: flex; flex-direction: column; }}
.check-row {{
  appearance: none; width: 100%; border: 0; border-bottom: 1px solid var(--border); background: transparent;
  color: var(--text); font: inherit; text-align: left; cursor: pointer;
  padding: .58rem .35rem; min-height: 40px; display: flex; align-items: center; justify-content: space-between; gap: .6rem;
  transition: background .14s ease;
}}
.check-row:last-child {{ border-bottom: 0; }}
.check-row:hover {{ background: var(--surface-alt); border-radius: 6px; }}
.check-left {{ display: flex; align-items: center; gap: .6rem; min-width: 0; }}
.check-label {{ font-size: .84rem; font-weight: 550; }}
.check-hint {{ font-size: .75rem; color: var(--muted); display: block; }}
.check-stat {{ font-size: .78rem; font-weight: 650; white-space: nowrap; flex-shrink: 0; }}
.c-pass {{ color: var(--good); }} .c-warn {{ color: var(--warn); }} .c-fail {{ color: var(--bad); }} .c-muted {{ color: var(--muted); }}

/* Clean File Rows */
.file-row {{
  appearance: none; width: 100%; border: 0; border-bottom: 1px solid var(--border); background: transparent;
  color: var(--text); font: inherit; text-align: left; cursor: pointer;
  padding: .56rem .35rem; min-height: 40px; display: flex; align-items: center; justify-content: space-between; gap: .75rem;
  transition: background .14s ease;
}}
.file-row:last-child {{ border-bottom: 0; }}
.file-row:hover {{ background: var(--surface-alt); border-radius: 6px; }}
.file-primary {{ font-family: var(--mono); font-size: .82rem; font-weight: 600; color: var(--text); }}
.file-dir {{ font-family: var(--mono); font-size: .73rem; color: var(--muted); display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.file-right {{ display: flex; align-items: center; gap: .55rem; flex-shrink: 0; }}

/* Collapsible Full Telemetry Gauges (clean progressive disclosure) */
.details-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }}
.details-summary {{
  padding: .75rem 1.1rem; min-height: 40px; cursor: pointer; list-style: none;
  display: flex; align-items: center; justify-content: space-between; gap: .5rem;
  font-weight: 600; font-size: .84rem; color: var(--text-2);
}}
.details-summary::-webkit-details-marker {{ display: none; }}
.details-summary:hover {{ background: var(--surface-alt); }}
.gauges {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: .75rem;
  padding: 0 1.1rem 1.1rem;
}}
.gauge-card {{
  background: var(--surface-alt); border: 1px solid var(--border); border-radius: 10px;
  padding: .75rem .65rem; display: flex; flex-direction: column; align-items: center; text-align: center;
}}
.gauge-title {{ font-weight: 600; font-size: .76rem; color: var(--muted); margin-bottom: .35rem; }}
.gauge-svg {{ width: 72px; height: 72px; }}
.gauge-track {{ fill: none; stroke: var(--track); stroke-width: 7; }}
.gauge-arc {{ fill: none; stroke-width: 7; stroke-linecap: round; transition: stroke-dashoffset .3s ease; }}
.gauge-val {{ font-size: 1rem; font-weight: 700; fill: var(--text); font-variant-numeric: tabular-nums; }}
.gauge-sub {{ color: var(--muted); font-size: .72rem; margin-top: .3rem; }}
.tone-good {{ stroke: var(--good); color: var(--good); }}
.tone-warn {{ stroke: var(--warn); color: var(--warn); }}
.tone-bad {{ stroke: var(--bad); color: var(--bad); }}
.tone-neutral {{ stroke: var(--info); color: var(--muted); }}

/* Buttons & Inputs */
.filter-btn, .action-btn, .copy-btn {{
  appearance: none; font-family: inherit; border: 1px solid var(--border-strong); background: var(--surface);
  color: var(--text); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: .35rem;
  transition: background .14s ease, border-color .14s ease, color .14s ease;
}}
.filter-btn:hover, .action-btn:hover, .copy-btn:hover {{ background: var(--surface-alt); border-color: var(--accent); }}
.filter-btn {{ border-radius: 999px; padding: .26rem .68rem; font-size: .78rem; min-height: 32px; min-width: 32px; font-weight: 550; }}
.action-btn {{ border-radius: 8px; padding: .35rem .78rem; font-size: .81rem; min-height: 34px; min-width: 34px; font-weight: 600; white-space: nowrap; }}
.action-btn.btn-primary {{ background: var(--accent); border-color: var(--accent); color: var(--accent-fg); }}
.action-btn.btn-primary:hover {{ opacity: .9; }}
.action-btn.btn-ghost {{ background: transparent; border-color: transparent; color: var(--text-2); }}
.action-btn.btn-ghost:hover {{ background: var(--surface-alt); border-color: var(--border); color: var(--text); }}
.filter-btn[aria-pressed="true"], .action-btn[aria-pressed="true"] {{
  background: var(--accent); border-color: var(--accent); color: var(--accent-fg); font-weight: 600;
}}
.file-chip {{ border-color: var(--accent); color: var(--accent); background: var(--accent-soft); font-family: var(--mono); font-size: .78rem; }}
.search-input, .select-input {{
  font-family: inherit; border: 1px solid var(--border-strong); background: var(--bg); color: var(--text);
  border-radius: 8px; padding: .38rem .7rem; min-height: 36px; font-size: .84rem;
}}
.search-input {{ min-width: 190px; flex: 1 1 200px; max-width: 320px; }}

/* Issues Filter Console */
.controls {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: .85rem 1rem;
  margin-bottom: .85rem; display: flex; flex-direction: column; gap: .65rem;
}}
.filter-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: .38rem; }}
.toolbar-row {{ justify-content: space-between; }}
.toolbar-left, .btn-row, .group-badges {{ display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; }}
.filter-label {{ font-weight: 600; font-size: .76rem; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; margin-right: .15rem; }}
.status-row {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: .5rem; margin: 0 0 .6rem; }}
.status-bar {{ color: var(--muted); font-size: .8rem; margin: 0; }}

/* Clean Responsive Tables */
.table-wrap {{ overflow-x: auto; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; }}
table {{ width: 100%; border-collapse: collapse; text-align: left; }}
caption {{ text-align: left; padding: .75rem 1rem; font-weight: 650; font-size: .88rem; border-bottom: 1px solid var(--border); color: var(--text); }}
th, td {{ padding: .65rem .85rem; border-bottom: 1px solid var(--border); vertical-align: top; }}
tbody tr:last-child td {{ border-bottom: 0; }}
thead th {{ background: var(--surface-alt); font-size: .72rem; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; font-weight: 650; white-space: nowrap; }}
tbody tr:hover {{ background: var(--surface-alt); }}
.sort-btn {{
  appearance: none; background: transparent; border: 1px solid transparent; color: inherit; font: inherit;
  text-transform: inherit; letter-spacing: inherit; white-space: nowrap; cursor: pointer;
  min-height: 32px; min-width: 32px; display: inline-flex; align-items: center; gap: .25rem; padding: .15rem .35rem; border-radius: 6px;
}}
.sort-btn:hover {{ background: var(--surface); border-color: var(--border); }}
th[aria-sort="ascending"] .sort-btn, th[aria-sort="descending"] .sort-btn {{ color: var(--accent); }}

/* Badges, Links & Remediation Drawers */
.badge {{
  display: inline-flex; align-items: center; border-radius: 6px; padding: .12rem .46rem;
  font-size: .71rem; font-weight: 700; text-transform: uppercase; letter-spacing: .03em; border: 1px solid transparent; white-space: nowrap;
}}
.sev-high {{ color: var(--bad); background: var(--bad-bg); border-color: var(--bad-bd); }}
.sev-medium {{ color: var(--warn); background: var(--warn-bg); border-color: var(--warn-bd); }}
.sev-low {{ color: var(--info); background: var(--info-bg); border-color: var(--info-bd); }}
.sev-info {{ color: var(--muted); background: var(--surface-alt); border-color: var(--border); }}
.cat-tag {{
  display: inline-block; font-size: .75rem; font-weight: 550; padding: .1rem .44rem; border-radius: 6px;
  background: var(--surface-alt); color: var(--text-2); border: 1px solid var(--border); white-space: nowrap;
}}
.cwe-pill {{
  display: inline-block; font-family: var(--mono); font-size: .69rem; font-weight: 600; padding: .08rem .36rem;
  border-radius: 5px; background: var(--violet-bg); color: var(--violet); margin-top: .25rem; white-space: nowrap;
}}
.owasp-pill {{
  display: inline-block; font-size: .7rem; font-weight: 550; padding: .06rem .38rem; border-radius: 5px;
  background: var(--surface-alt); color: var(--muted); border: 1px solid var(--border); margin-left: .4rem; vertical-align: middle;
}}
.inline-bar {{ display: flex; align-items: center; gap: .5rem; min-width: 100px; }}
.inline-bar .rail {{ flex: 1; }}
.action-foot {{
  padding: .65rem 1.1rem; background: var(--surface-alt); border-top: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between; gap: .5rem;
}}
.link-btn {{
  appearance: none; border: 0; background: transparent; color: var(--accent); font: inherit;
  font-size: .82rem; font-weight: 600; cursor: pointer; padding: .25rem .4rem; border-radius: 6px;
  display: inline-flex; align-items: center; gap: .3rem; min-height: 32px;
}}
.link-btn:hover {{ background: var(--accent-soft); text-decoration: underline; }}
.sub-line {{ color: var(--muted); font-size: .74rem; margin-top: .16rem; line-height: 1.35; overflow-wrap: anywhere; }}
.pkg-head {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: .38rem; }}
.ver-tag {{ font-family: var(--mono); font-size: .72rem; color: var(--muted); }}
.sev-inline {{ display: inline-flex; flex-wrap: wrap; align-items: center; gap: .28rem; }}
.loc-cell {{ display: flex; align-items: center; justify-content: space-between; gap: .35rem; min-width: 150px; max-width: 240px; }}
.loc-link {{
  color: var(--accent); font-family: var(--mono); font-size: .78rem; text-decoration: none;
  overflow-wrap: anywhere; min-height: 24px; min-width: 24px; display: inline-flex; align-items: center;
  padding: 2px 6px; border-radius: 6px;
}}
.loc-link:hover {{ text-decoration: underline; background: var(--accent-soft); }}
.copy-btn {{ border-radius: 6px; font-size: .72rem; font-weight: 600; min-height: 28px; min-width: 44px; padding: 2px 7px; flex-shrink: 0; }}
.copy-btn.copied {{ border-color: var(--good); color: var(--good); background: var(--good-bg); }}
.msg-main {{ font-size: .85rem; color: var(--text); line-height: 1.45; }}
.related-note {{ color: var(--muted); font-size: .75rem; margin-top: .25rem; font-family: var(--mono); overflow-wrap: anywhere; }}
.rem-box {{
  margin-top: .45rem; border: 1px solid var(--border); border-radius: 8px; background: var(--surface-alt);
  padding: .35rem .6rem; font-size: .8rem;
}}
.rem-box summary {{ cursor: pointer; font-weight: 600; color: var(--accent); list-style: none; display: inline-flex; align-items: center; gap: .3rem; }}
.rem-box summary::-webkit-details-marker {{ display: none; }}
.rem-body {{ margin-top: .45rem; color: var(--text-2); display: flex; flex-direction: column; gap: .45rem; }}
.rem-meta {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .45rem; color: var(--muted); font-size: .73rem; }}

/* Code Snippets */
.snippet-box {{
  background: var(--bg); border: 1px solid var(--border); border-radius: 7px; padding: .35rem 0;
  font-family: var(--mono); font-size: .75rem; overflow-x: auto;
}}
.snip-line {{ display: flex; gap: .65rem; padding: .08rem .6rem; white-space: pre; }}
.snip-line.is-focus {{ background: var(--bad-bg); border-left: 2.5px solid var(--bad); color: var(--text); font-weight: 600; }}
.snip-ln {{ color: var(--muted); min-width: 30px; text-align: right; user-select: none; }}
.snip-code {{ color: var(--text); }}

/* Grouped view */
.grouped-view {{ display: flex; flex-direction: column; gap: .75rem; }}
.file-group {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }}
.file-group-summary {{
  min-height: 40px; padding: .65rem 1rem; background: var(--surface-alt); cursor: pointer;
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .5rem; font-weight: 600; list-style: none;
}}
.file-group-summary::-webkit-details-marker {{ display: none; }}
.file-group-title {{ display: inline-flex; align-items: center; gap: .45rem; font-family: var(--mono); font-size: .84rem; overflow-wrap: anywhere; }}
.file-group-title::before {{ content: "\\25B8"; color: var(--muted); }}
.file-group[open] .file-group-title::before {{ content: "\\25BE"; }}
.group-item {{ display: grid; grid-template-columns: auto auto 1fr; gap: .5rem .8rem; align-items: start; padding: .68rem 1rem; border-top: 1px solid var(--border); }}
.group-loc {{ display: inline-flex; flex-wrap: wrap; align-items: center; gap: .38rem; font-size: .8rem; color: var(--muted); }}
.empty-group {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 1.5rem; color: var(--muted); text-align: center; }}

/* Metric strip, Treemap, Sparklines, Packages */
.metric-strip {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .75rem; }}
.metric-box {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: .85rem 1rem; }}
.metric-box .k {{ font-size: .74rem; color: var(--muted); font-weight: 550; }}
.metric-box .v {{ font-size: 1.35rem; font-weight: 750; margin-top: .15rem; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }}
.metric-box .s {{ font-size: .73rem; color: var(--muted); margin-top: .12rem; }}
.treemap-legend {{ display: flex; flex-wrap: wrap; align-items: center; gap: .85rem; font-size: .75rem; color: var(--muted); margin-bottom: .65rem; }}
.leg-item {{ display: inline-flex; align-items: center; gap: .32rem; }}
.leg-swatch {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; }}
.treemap-svg {{ width: 100%; height: auto; display: block; }}
.tm-tile {{ cursor: pointer; }}
.tm-tile:hover rect {{ stroke-width: 2; }}
.tm-lbl {{ font-size: 12.5px; font-weight: 650; fill: var(--text); font-family: var(--mono); }}
.tm-sub {{ font-size: 10.5px; fill: var(--muted); font-variant-numeric: tabular-nums; }}
.spark-svg {{ width: 120px; height: 28px; flex-shrink: 0; }}
.fix-badge {{
  display: inline-block; font-family: var(--mono); font-size: .73rem; font-weight: 650; white-space: nowrap;
  padding: .12rem .45rem; border-radius: 6px; background: var(--good-bg); color: var(--good); border: 1px solid var(--good-bd);
}}
.kev-badge {{
  display: inline-block; font-size: .66rem; font-weight: 800; padding: .08rem .38rem; border-radius: 4px;
  background: var(--bad); color: #fff; letter-spacing: .04em; text-transform: uppercase; white-space: nowrap;
}}
.reach-pill {{
  display: inline-block; font-size: .72rem; font-weight: 600; padding: .12rem .45rem; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface-alt); white-space: nowrap;
}}
.reach-hot {{ color: var(--bad); border-color: var(--bad-bd); background: var(--bad-bg); }}
.reach-info {{ color: var(--info); border-color: var(--info-bd); background: var(--info-bg); }}
.reach-warn {{ color: var(--warn); border-color: var(--warn-bd); background: var(--warn-bg); }}
.reach-cool {{ color: var(--good); border-color: var(--good-bd); background: var(--good-bg); }}
.hash-ok {{ color: var(--good); font-family: var(--mono); font-size: .73rem; font-weight: 600; white-space: nowrap; }}
.hash-miss {{ color: var(--muted); font-size: .73rem; white-space: nowrap; }}
.vex-select {{
  font-family: inherit; font-size: .75rem; padding: .2rem .4rem; border-radius: 6px;
  border: 1px solid var(--border-strong); background: var(--bg); color: var(--text); min-height: 28px;
}}
.meta {{ color: var(--muted); font-size: .8rem; margin: 0; }}
.hidden {{ display: none !important; }}
footer {{
  margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid var(--border); color: var(--muted); font-size: .76rem;
  display: flex; flex-wrap: wrap; justify-content: space-between; gap: .5rem;
}}

@media (max-width: 820px) {{
  .hero-card, .two-col {{ grid-template-columns: 1fr; }}
  .metric-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .nav-meta {{ display: none; }}
  th, td {{ padding: .52rem .62rem; }}
  .loc-cell {{ flex-direction: column; align-items: flex-start; gap: .25rem; min-width: 138px; max-width: 190px; }}
}}
@media (max-width: 600px) {{
  .container {{ padding: 1rem .85rem 2.5rem; }}
  .group-item {{ grid-template-columns: 1fr; }}
  .search-input {{ min-width: 0; width: 100%; max-width: none; }}
  .brand-sub {{ display: none; }}
}}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ transition: none !important; animation: none !important; scroll-behavior: auto !important; }}
}}
@media print {{
  .topbar-actions, .nav-strip, .controls, .copy-btn, .skip-link {{ display: none !important; }}
  .tab-panel {{ display: block !important; margin-bottom: 1.5rem; }}
  body {{ background: #fff; color: #000; }}
}}
""".strip()
