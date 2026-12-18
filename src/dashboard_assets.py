#!/usr/bin/env python3
"""
dashboard_assets — Calm, Linear/Vercel-inspired WCAG 2.2 CSS, SVG icons, and JS.

Zero external CDNs, zero gradients, zero glow, one hairline-border elevation system,
tuned zinc-obsidian dark & crisp alabaster light palettes, single-row narrow-pane
responsive navigation, floating export menu, and instant interactive triage.
"""
from __future__ import annotations

ICONS: dict[str, str] = {
    "shield": (
        '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    ),
    "check": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M20 6 9 17l-5-5"/></svg>'
    ),
    "alert": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/>'
        '<line x1="12" x2="12.01" y1="16" y2="16"/></svg>'
    ),
    "copy": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>'
    ),
    "download": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></svg>'
    ),
    "sunmoon": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/>'
        '<path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/>'
        '<path d="M2 12h2"/><path d="M20 12h2"/></svg>'
    ),
    "sparkles": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/></svg>'
    ),
    "arrow": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>'
    ),
    "chevron": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="m6 9 6 6 6-6"/></svg>'
    ),
    "box": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/>'
        '<path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>'
    ),
    "refresh": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>'
        '<path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>'
    ),
    "folder": (
        '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>'
    ),
}

# Tuned Zinc-Obsidian Dark Palette (Linear / Raycast inspired — calm, zero blue-glare).
_DARK_THEME_VARS = (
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
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ {_DARK_THEME_VARS} }} }}
:root[data-theme="dark"] {{ color-scheme: dark; {_DARK_THEME_VARS} }}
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

DASHBOARD_JS = r"""
(function () {
  var MODES = ["auto", "dark", "light"], LABELS = { auto: "Auto", dark: "Dark", light: "Light" };
  var state = {
    tab: "overview", severity: "all", category: "all", file: "", query: "",
    sortCol: "", sortDir: "none", grouped: false, expandRem: false,
    sbomQuery: "", sbomEco: "all", sbomDirectOnly: false
  };
  var byId = function (id) { return document.getElementById(id); };
  var dataOf = function (node, name) { return node.getAttribute("data-" + name) || ""; };
  var tbody = document.querySelector("#findings-table-wrap tbody");
  var rows = Array.prototype.slice.call(document.querySelectorAll("tbody tr[data-severity]"));
  var statusEl = byId("filter-status"), copyEl = byId("copy-status"), fileChipEl = byId("file-filter-chip");
  var tableWrapEl = byId("findings-table-wrap"), groupedEl = byId("grouped-findings");

  function announce(msg) { if (copyEl) { copyEl.textContent = msg; } }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }
  function getPayload() {
    var dataEl = byId("report-data");
    if (!dataEl) { return {}; }
    try { return JSON.parse(dataEl.textContent || "{}"); } catch (e) { return {}; }
  }
  function downloadBlob(text, filename, mime) {
    var url = URL.createObjectURL(new Blob([text], { type: mime })), a = el("a");
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  function slugName(payload) {
    return String((payload && payload.project_name) || "repo-guard").replace(/[^a-z0-9_-]+/gi, "-");
  }

  /* Export dropdown menu */
  var exportBtn = byId("export-menu-btn"), exportMenu = byId("export-menu-panel");
  function closeExportMenu() {
    if (exportMenu) { exportMenu.classList.add("hidden"); }
    if (exportBtn) { exportBtn.setAttribute("aria-expanded", "false"); }
  }
  if (exportBtn && exportMenu) {
    exportBtn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = exportMenu.classList.contains("hidden");
      exportMenu.classList.toggle("hidden", !open);
      exportBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", closeExportMenu);
    exportMenu.addEventListener("click", function () { closeExportMenu(); });
  }

  /* Theme */
  function applyTheme(mode, persist) {
    var safe = LABELS[mode] ? mode : "auto", btn = byId("theme-toggle");
    document.documentElement.setAttribute("data-theme", safe);
    if (btn) {
      var lbl = btn.querySelector(".theme-label");
      if (lbl) { lbl.textContent = "Theme: " + LABELS[safe]; } else { btn.textContent = "Theme: " + LABELS[safe]; }
      btn.setAttribute("data-theme-mode", safe);
      btn.setAttribute("aria-label", "Color theme: " + LABELS[safe] + ". Click to cycle Auto, Dark, Light.");
    }
    if (persist) { try { window.localStorage.setItem("repo-guard-theme", safe); } catch (e) {} }
  }
  function initTheme() {
    var saved = "auto", btn = byId("theme-toggle");
    try { saved = window.localStorage.getItem("repo-guard-theme") || "auto"; } catch (e) {}
    applyTheme(saved, false);
    if (!btn) { return; }
    btn.addEventListener("click", function () {
      var next = MODES[(MODES.indexOf(dataOf(btn, "theme-mode") || "auto") + 1) % MODES.length];
      applyTheme(next, true);
      announce("Theme set to " + LABELS[next] + ".");
    });
  }

  /* Tabs */
  var tabBtns = Array.prototype.slice.call(document.querySelectorAll("button.tab-btn[data-tab]"));
  var tabPanels = Array.prototype.slice.call(document.querySelectorAll(".tab-panel[data-panel]"));
  function activateTab(name) {
    state.tab = name;
    tabBtns.forEach(function (b) {
      var active = dataOf(b, "tab") === name;
      b.setAttribute("aria-selected", active ? "true" : "false");
      b.tabIndex = active ? 0 : -1;
    });
    tabPanels.forEach(function (p) { p.classList.toggle("hidden", dataOf(p, "panel") !== name); });
    window.scrollTo(0, 0);
  }
  tabBtns.forEach(function (btn) {
    btn.addEventListener("click", function () { activateTab(dataOf(btn, "tab")); });
  });

  /* Clipboard */
  function markCopied(btn, label) {
    announce(label);
    if (!btn) { return; }
    var orig = btn.getAttribute("data-orig-label") || btn.textContent;
    if (!btn.getAttribute("data-orig-label")) { btn.setAttribute("data-orig-label", orig); }
    btn.textContent = "Copied";
    btn.classList.add("copied");
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(function () { btn.textContent = orig; btn.classList.remove("copied"); }, 1500);
  }
  function copyText(text, btn, announceMsg) {
    if (!text) { return; }
    var fallback = function () {
      var area = el("textarea");
      area.value = text; area.setAttribute("readonly", ""); area.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(area); area.select();
      try { document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(area);
      markCopied(btn, announceMsg || ("Copied: " + text));
    };
    if (window.isSecureContext && navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { markCopied(btn, announceMsg || ("Copied: " + text)); }, fallback);
    } else { fallback(); }
  }
  function buildAiPrompt(loc, sev, cat, cwe, msg, rem) {
    return [
      "Fix this repo-guard finding safely without introducing regressions:",
      "- Location: " + loc,
      "- Severity: " + sev.toUpperCase() + " | Category: " + cat + (cwe ? " | " + cwe : ""),
      "- Issue: " + msg,
      rem ? "- Guidance: " + rem : "",
      "Keep existing tests passing and add a regression test."
    ].filter(Boolean).join("\n");
  }

  /* Grouped View */
  function buildGroupItem(row) {
    var sev = dataOf(row, "severity") || "low", loc = dataOf(row, "location") || ".", line = dataOf(row, "line");
    var cwe = dataOf(row, "cwe"), rem = dataOf(row, "remediation");
    var item = el("div", "group-item"), meta = el("div", "group-loc"), body = el("div");
    item.appendChild(el("span", "badge sev-" + sev, sev));
    meta.appendChild(el("span", "", (dataOf(row, "category") || "general") + (line && line !== "0" ? " :L" + line : "")));
    if (cwe) { meta.appendChild(el("span", "cwe-pill", cwe)); }
    var copyBtn = el("button", "copy-btn", "Copy");
    copyBtn.type = "button";
    copyBtn.setAttribute("aria-label", "Copy location " + loc);
    copyBtn.addEventListener("click", function () { copyText(loc, copyBtn, "Copied location: " + loc); });
    meta.appendChild(copyBtn);
    body.appendChild(el("div", "msg-main", dataOf(row, "message")));
    if (dataOf(row, "related")) { body.appendChild(el("div", "related-note", "Related: " + dataOf(row, "related"))); }
    if (rem) { body.appendChild(el("div", "meta", "Fix: " + rem)); }
    item.appendChild(meta); item.appendChild(body);
    return item;
  }
  function renderGroupedView() {
    if (!groupedEl || !state.grouped) { return; }
    groupedEl.textContent = "";
    var visible = rows.filter(function (row) { return !row.classList.contains("hidden"); });
    if (!visible.length) {
      groupedEl.appendChild(el("div", "empty-group", rows.length ? "No issues match your current filters." : "No issues found. Repository passed all active checks."));
      return;
    }
    var groups = {}, order = [];
    visible.forEach(function (row) {
      var file = dataOf(row, "file") || ".";
      if (!groups[file]) { groups[file] = []; order.push(file); }
      groups[file].push(row);
    });
    order.forEach(function (file) {
      var fileRows = groups[file], details = el("details", "file-group"), summary = el("summary", "file-group-summary"), badges = el("span", "group-badges");
      details.open = true;
      summary.appendChild(el("span", "file-group-title", file));
      ["high", "medium", "low", "info"].forEach(function (sev) {
        var count = fileRows.filter(function (r) { return dataOf(r, "severity") === sev; }).length;
        if (count) { badges.appendChild(el("span", "badge sev-" + sev, count + " " + sev)); }
      });
      badges.appendChild(el("span", "meta tnum", fileRows.length + " total"));
      summary.appendChild(badges); details.appendChild(summary);
      fileRows.forEach(function (row) { details.appendChild(buildGroupItem(row)); });
      groupedEl.appendChild(details);
    });
  }

  /* Filter & Sort */
  function syncFilterButtons() {
    document.querySelectorAll("button[data-filter-severity]").forEach(function (b) {
      b.setAttribute("aria-pressed", dataOf(b, "filter-severity") === state.severity ? "true" : "false");
    });
    document.querySelectorAll("button[data-filter-category]").forEach(function (b) {
      b.setAttribute("aria-pressed", dataOf(b, "filter-category") === state.category ? "true" : "false");
    });
    var searchEl = byId("finding-search");
    if (searchEl && searchEl.value !== state.query) { searchEl.value = state.query; }
  }
  function applyFilters() {
    var shown = 0, q = state.query.trim().toLowerCase();
    rows.forEach(function (row) {
      var visible = (state.severity === "all" || dataOf(row, "severity") === state.severity)
        && (state.category === "all" || dataOf(row, "category") === state.category)
        && (!state.file || dataOf(row, "file") === state.file)
        && (!q || dataOf(row, "search").indexOf(q) !== -1);
      row.classList.toggle("hidden", !visible);
      if (visible) { shown += 1; }
    });
    if (fileChipEl) {
      fileChipEl.classList.toggle("hidden", !state.file);
      fileChipEl.textContent = state.file ? "File: " + state.file + " \u00d7" : "";
      fileChipEl.setAttribute("aria-label", state.file ? "Clear file filter for " + state.file : "Clear file filter");
    }
    if (statusEl) {
      statusEl.textContent = "Showing " + shown + " of " + rows.length + " finding(s)." + (state.file ? " (file: " + state.file + ")" : "");
    }
    syncFilterButtons();
    renderGroupedView();
  }
  function jumpToFindings(opts) {
    state.severity = opts.severity !== undefined ? opts.severity : "all";
    state.category = opts.category !== undefined ? opts.category : "all";
    state.file = opts.file !== undefined ? opts.file : "";
    state.query = opts.query !== undefined ? opts.query : "";
    activateTab("findings");
    applyFilters();
  }
  function compareRows(a, b, col, dir) {
    var f = dir === "ascending" ? 1 : -1;
    if (col === "severity") { return (Number(dataOf(a, "severity-rank")) - Number(dataOf(b, "severity-rank"))) * f; }
    if (col === "location") {
      var cmp = dataOf(a, "file").localeCompare(dataOf(b, "file"));
      return cmp !== 0 ? cmp * f : (Number(dataOf(a, "line")) - Number(dataOf(b, "line"))) * f;
    }
    return dataOf(a, "category").localeCompare(dataOf(b, "category")) * f;
  }
  function sortByColumn(col) {
    if (!tbody || !rows.length) { return; }
    var nextDir = state.sortCol === col ? (state.sortDir === "ascending" ? "descending" : "ascending") : (col === "severity" ? "descending" : "ascending");
    state.sortCol = col; state.sortDir = nextDir;
    rows.sort(function (a, b) { return compareRows(a, b, col, nextDir); });
    rows.forEach(function (row) { tbody.appendChild(row); });
    document.querySelectorAll("button.sort-btn").forEach(function (btn) {
      var active = dataOf(btn, "sort-col") === col, ind = btn.querySelector(".sort-indicator");
      if (btn.parentElement) { btn.parentElement.setAttribute("aria-sort", active ? nextDir : "none"); }
      if (ind) { ind.textContent = active ? (nextDir === "ascending" ? "\u2191" : "\u2193") : "\u2195"; }
    });
    renderGroupedView();
    announce("Sorted by " + col + " (" + nextDir + ").");
  }

  /* Exports */
  function visibleFindingsJson() {
    var visible = rows.filter(function (r) { return !r.classList.contains("hidden"); });
    return visible.map(function (r) {
      return {
        severity: dataOf(r, "severity"), category: dataOf(r, "category"),
        file: dataOf(r, "file"), line: Number(dataOf(r, "line") || 0),
        cwe: dataOf(r, "cwe"), owasp: dataOf(r, "owasp"),
        message: dataOf(r, "message"), remediation: dataOf(r, "remediation")
      };
    });
  }
  function downloadJson(filteredOnly) {
    var payload = getPayload();
    if (filteredOnly) { payload = Object.assign({}, payload, { filtered: true, findings: visibleFindingsJson() }); }
    downloadBlob(JSON.stringify(payload, null, 2), slugName(payload) + (filteredOnly ? "-filtered-report.json" : "-report.json"), "application/json;charset=utf-8");
    announce(filteredOnly ? "Downloaded filtered JSON report." : "Downloaded JSON report.");
  }
  function downloadCsv() {
    var items = visibleFindingsJson(), payload = getPayload();
    var escCsv = function (v) { return '"' + String(v == null ? "" : v).replace(/"/g, '""') + '"'; };
    var lines = ["severity,category,cwe,owasp,file,line,message,remediation"].concat(items.map(function (f) {
      return [f.severity, f.category, f.cwe, f.owasp, f.file, f.line, f.message, f.remediation].map(escCsv).join(",");
    }));
    downloadBlob(lines.join("\n"), slugName(payload) + "-findings.csv", "text/csv;charset=utf-8");
    announce("Downloaded CSV (" + items.length + " rows).");
  }
  function downloadSbom(fmt) {
    var payload = getPayload(), sbom = payload.sbom || {};
    var comps = sbom.components || [], vulns = sbom.vulnerabilities || [], now = new Date().toISOString();
    if (fmt === "spdx") {
      var spdx = {
        spdxVersion: "SPDX-2.3", dataLicense: "CC0-1.0", SPDXID: "SPDXRef-DOCUMENT",
        name: (sbom.project_name || payload.project_name || "project") + "-sbom",
        creationInfo: { created: now, creators: ["Tool: repo-guard-" + (payload.version || "3.0.0")] },
        packages: comps.map(function (c, i) {
          return {
            SPDXID: "SPDXRef-Pkg-" + (i + 1), name: c.name, versionInfo: c.version,
            downloadLocation: "NOASSERTION", filesAnalyzed: false,
            licenseDeclared: (c.licenses && c.licenses.length) ? c.licenses.join(" AND ") : "NOASSERTION",
            externalRefs: [{ referenceCategory: "PACKAGE-MANAGER", referenceType: "purl", referenceLocator: c.purl }]
          };
        })
      };
      downloadBlob(JSON.stringify(spdx, null, 2), slugName(payload) + ".spdx.json", "application/json;charset=utf-8");
      announce("Downloaded SPDX 2.3 SBOM.");
      return;
    }
    if (fmt === "openvex") {
      var triageMap = {};
      document.querySelectorAll("select.vex-select[data-vex-id]").forEach(function (sel) { triageMap[dataOf(sel, "vex-id")] = sel.value; });
      var validUntil = new Date(Date.now() + 90 * 86400000).toISOString();
      var vex = {
        "@context": "https://openvex.dev/ns/v0.2.0",
        "@id": "https://repo-guard.local/vex/" + slugName(payload) + "/" + Date.now(),
        author: "repo-guard", timestamp: now, version: 1,
        statements: vulns.map(function (v) {
          var cid = (v.aliases && v.aliases[0]) || (v.ids && v.ids[0]) || "UNKNOWN";
          var status = triageMap[cid] || ((v.reachability === "Unreachable Dependency" || v.reachability === "Test/Dev-Only") && !v.kev ? "not_affected" : "affected");
          var stmt = {
            vulnerability: { name: cid }, products: [{ "@id": v.purl || v.name }], status: status, timestamp: now,
            x_repo_guard_horizon: { valid_until: validUntil, reachability: v.reachability || "Potentially Reachable", kev_at_triage: !!v.kev }
          };
          if (status === "not_affected") { stmt.justification = "vulnerable_code_not_in_execute_path"; stmt.impact_statement = "Triaged as unreachable in repo-guard dashboard."; }
          else if (status === "affected") { stmt.action_statement = v.fixed_version ? ("Upgrade " + v.name + " to " + v.fixed_version) : ("Review advisory " + cid); }
          return stmt;
        })
      };
      downloadBlob(JSON.stringify(vex, null, 2), slugName(payload) + ".openvex.json", "application/json;charset=utf-8");
      announce("Downloaded OpenVEX 0.2.0 document.");
      return;
    }
    var euCra = fmt === "eu-cra";
    var cdx = {
      "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
      bomFormat: "CycloneDX", specVersion: "1.6", version: 1,
      metadata: {
        timestamp: now,
        tools: { components: [{ type: "application", name: "repo-guard", version: payload.version || "3.0.0" }] },
        component: { type: "application", name: sbom.project_name || payload.project_name || "project", version: sbom.project_version || "0.0.0" }
      },
      components: comps.map(function (c) {
        var obj = { type: "library", "bom-ref": c.purl, name: c.name, version: c.version, purl: c.purl, scope: c.dev ? "optional" : "required" };
        if (c.hashes && c.hashes.length) { obj.hashes = c.hashes; }
        if (c.licenses && c.licenses.length) { obj.licenses = c.licenses.map(function (l) { return { license: { id: l } }; }); }
        if (euCra) {
          obj.properties = [
            { name: "bsi:component:filename", value: c.name + "-" + c.version },
            { name: "bsi:component:executable", value: "false" },
            { name: "bsi:component:archive", value: "true" },
            { name: "bsi:component:structured", value: "true" }
          ];
        }
        return obj;
      })
    };
    if (!euCra && vulns.length) {
      cdx.vulnerabilities = vulns.map(function (v) {
        return {
          id: (v.ids && v.ids[0]) || "UNKNOWN",
          ratings: [{ severity: v.severity || "medium", score: v.cvss_score }],
          description: v.summary || "", recommendation: v.fixed_version ? ("Upgrade to " + v.fixed_version) : "",
          affects: [{ ref: v.purl || v.name }]
        };
      });
    }
    downloadBlob(JSON.stringify(cdx, null, 2), slugName(payload) + (euCra ? "-eu-cra.cdx.json" : ".cdx.json"), "application/json;charset=utf-8");
    announce(euCra ? "Downloaded EU CRA CycloneDX 1.6 SBOM." : "Downloaded CycloneDX 1.6 SBOM.");
  }

  /* SBOM table filters */
  var sbomRows = Array.prototype.slice.call(document.querySelectorAll("#sbom-components-table tbody tr[data-eco]"));
  function applySbomFilters() {
    var q = state.sbomQuery.trim().toLowerCase(), shown = 0;
    sbomRows.forEach(function (r) {
      var ok = (state.sbomEco === "all" || dataOf(r, "eco") === state.sbomEco)
        && (!state.sbomDirectOnly || dataOf(r, "direct") === "true")
        && (!q || dataOf(r, "search").indexOf(q) !== -1);
      r.classList.toggle("hidden", !ok);
      if (ok) { shown += 1; }
    });
    var st = byId("sbom-filter-status");
    if (st) { st.textContent = "Showing " + shown + " of " + sbomRows.length + " package(s)."; }
  }

  /* Event Bindings */
  initTheme();
  document.querySelectorAll("button[data-filter-severity]").forEach(function (btn) {
    btn.addEventListener("click", function () { state.severity = dataOf(btn, "filter-severity") || "all"; applyFilters(); });
  });
  document.querySelectorAll("button[data-filter-category]").forEach(function (btn) {
    btn.addEventListener("click", function () { state.category = dataOf(btn, "filter-category") || "all"; applyFilters(); });
  });
  var searchEl = byId("finding-search"), groupBtn = byId("group-toggle"), downloadBtn = byId("download-json");
  if (searchEl) { searchEl.addEventListener("input", function () { state.query = searchEl.value || ""; applyFilters(); }); }
  if (fileChipEl) { fileChipEl.addEventListener("click", function () { state.file = ""; applyFilters(); announce("Cleared file filter."); }); }
  var resetBtn = byId("reset-filters");
  if (resetBtn) { resetBtn.addEventListener("click", function () { state.severity = "all"; state.category = "all"; state.file = ""; state.query = ""; applyFilters(); announce("Filters reset."); }); }
  var remToggle = byId("toggle-remediation");
  if (remToggle) {
    remToggle.addEventListener("click", function () {
      state.expandRem = !state.expandRem;
      remToggle.setAttribute("aria-pressed", state.expandRem ? "true" : "false");
      document.querySelectorAll("details.rem-box").forEach(function (d) { d.open = state.expandRem; });
    });
  }
  document.querySelectorAll("a.loc-link").forEach(function (link) {
    link.addEventListener("click", function (ev) {
      ev.preventDefault();
      var f = dataOf(link, "file");
      state.file = state.file === f ? "" : f;
      applyFilters();
      announce(state.file ? "Filtered to file: " + state.file : "Cleared file filter.");
    });
  });
  document.querySelectorAll("button.copy-btn[data-copy-location]").forEach(function (btn) {
    btn.addEventListener("click", function () { copyText(dataOf(btn, "copy-location"), btn, "Copied location: " + dataOf(btn, "copy-location")); });
  });
  document.querySelectorAll("button.ai-fix-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var prompt = buildAiPrompt(dataOf(btn, "loc"), dataOf(btn, "sev"), dataOf(btn, "cat"), dataOf(btn, "cwe"), dataOf(btn, "msg"), dataOf(btn, "rem"));
      copyText(prompt, btn, "Copied AI fix prompt.");
    });
  });
  document.querySelectorAll("button.sort-btn").forEach(function (btn) {
    btn.addEventListener("click", function () { sortByColumn(dataOf(btn, "sort-col")); });
  });
  if (groupBtn) {
    groupBtn.addEventListener("click", function () {
      state.grouped = !state.grouped;
      groupBtn.setAttribute("aria-pressed", state.grouped ? "true" : "false");
      if (tableWrapEl) { tableWrapEl.classList.toggle("hidden", state.grouped); }
      if (groupedEl) { groupedEl.classList.toggle("hidden", !state.grouped); }
      renderGroupedView();
      announce(state.grouped ? "Grouped findings by file." : "Showing flat findings table.");
    });
  }
  if (downloadBtn) { downloadBtn.addEventListener("click", function () { downloadJson(false); }); }
  var dlFiltered = byId("download-filtered-json"), dlCsv = byId("download-csv");
  if (dlFiltered) { dlFiltered.addEventListener("click", function () { downloadJson(true); }); }
  if (dlCsv) { dlCsv.addEventListener("click", downloadCsv); }
  document.querySelectorAll("button[data-download-sbom]").forEach(function (btn) {
    btn.addEventListener("click", function () { downloadSbom(dataOf(btn, "download-sbom")); });
  });
  document.querySelectorAll("button[data-copy-ai-plan]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var rank = { high: 4, medium: 3, low: 2, info: 1 };
      var items = rows.map(function (r) {
        return {
          severity: dataOf(r, "severity"), category: dataOf(r, "category"),
          file: dataOf(r, "file"), line: Number(dataOf(r, "line") || 0),
          cwe: dataOf(r, "cwe"), owasp: dataOf(r, "owasp"),
          message: dataOf(r, "message"), remediation: dataOf(r, "remediation")
        };
      }).sort(function (a, b) {
        var sd = (rank[b.severity] || 0) - (rank[a.severity] || 0);
        if (sd !== 0) { return sd; }
        var fd = (a.file || "").localeCompare(b.file || "");
        return fd !== 0 ? fd : (a.line || 0) - (b.line || 0);
      });
      var plan = "# repo-guard Complete Fix Plan (" + items.length + " issues)\n\n" + items.map(function (f, i) {
        return (i + 1) + ". [" + f.severity.toUpperCase() + "] `" + f.file + (f.line ? ":" + f.line : "") + "` (" + f.category + (f.cwe ? " / " + f.cwe : "") + ") — " + f.message + (f.remediation ? "\n   Fix: " + f.remediation : "");
      }).join("\n");
      copyText(plan, btn, "Copied AI fix plan (" + items.length + " issues).");
    });
  });
  document.querySelectorAll("[data-jump-severity]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ severity: dataOf(elBtn, "jump-severity") }); });
  });
  document.querySelectorAll("[data-jump-category]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ category: dataOf(elBtn, "jump-category") }); });
  });
  document.querySelectorAll("[data-jump-file]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ file: dataOf(elBtn, "jump-file") }); });
  });
  document.querySelectorAll("[data-jump-query]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ query: dataOf(elBtn, "jump-query") }); });
  });
  document.querySelectorAll("[data-jump-tab]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { activateTab(dataOf(elBtn, "jump-tab")); });
  });
  var sbomSearch = byId("sbom-search"), sbomEcoSel = byId("sbom-eco-select"), sbomDirectBtn = byId("sbom-direct-toggle");
  if (sbomSearch) { sbomSearch.addEventListener("input", function () { state.sbomQuery = sbomSearch.value || ""; applySbomFilters(); }); }
  if (sbomEcoSel) { sbomEcoSel.addEventListener("change", function () { state.sbomEco = sbomEcoSel.value || "all"; applySbomFilters(); }); }
  if (sbomDirectBtn) {
    sbomDirectBtn.addEventListener("click", function () {
      state.sbomDirectOnly = !state.sbomDirectOnly;
      sbomDirectBtn.setAttribute("aria-pressed", state.sbomDirectOnly ? "true" : "false");
      applySbomFilters();
    });
  }
  document.addEventListener("keydown", function (ev) {
    var tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select") {
      if (ev.key === "Escape") { ev.target.blur(); }
      return;
    }
    if (ev.key === "Escape") { closeExportMenu(); closeProjectModal(); }
    if (ev.key === "p" && byId("project-switcher-btn")) { ev.preventDefault(); openProjectModal(); }
    if (ev.key === "/") { ev.preventDefault(); activateTab("findings"); if (searchEl) { searchEl.focus(); } }
    else if (ev.key === "g" && state.tab === "findings" && groupBtn) { groupBtn.click(); }
    else if (ev.key >= "1" && ev.key <= "5") {
      var targetBtn = tabBtns[Number(ev.key) - 1];
      if (targetBtn) { activateTab(dataOf(targetBtn, "tab")); }
    }
  });
  /* Live Workbench Project Switcher & Analyzer */
  var projBtn = byId("project-switcher-btn"), projModal = byId("project-modal");
  var projClose = byId("proj-modal-close"), projInput = byId("proj-path-input");
  var projAnalyzeBtn = byId("proj-analyze-btn"), projListEl = byId("proj-list");
  var projStatusEl = byId("proj-status-bar"), rescanBtn = byId("rescan-btn");
  var copyMcpBtn = byId("copy-mcp-cfg");
  var wbProjects = [];

  function setProjStatus(msg, isErr, busy) {
    if (!projStatusEl) { return; }
    projStatusEl.textContent = "";
    projStatusEl.classList.remove("hidden", "is-err");
    if (isErr) { projStatusEl.classList.add("is-err"); }
    if (busy) { projStatusEl.appendChild(el("span", "spinner")); }
    projStatusEl.appendChild(el("span", "", msg));
  }
  function clearProjStatus() { if (projStatusEl) { projStatusEl.classList.add("hidden"); } }
  function closeProjectModal() {
    if (projModal) { projModal.classList.add("hidden"); }
    if (projBtn) { projBtn.setAttribute("aria-expanded", "false"); }
  }
  function renderProjectList(filterText) {
    if (!projListEl) { return; }
    projListEl.textContent = "";
    var q = String(filterText || "").trim().toLowerCase();
    var looksLikePath = q.indexOf("/") !== -1 || q.indexOf("~") === 0 || q.indexOf(".") === 0;
    var items = wbProjects.filter(function (p) {
      if (!q || looksLikePath) { return true; }
      return (p.name + " " + (p.tags || []).join(" ") + " " + p.path).toLowerCase().indexOf(q) !== -1;
    });
    if (!items.length) {
      projListEl.appendChild(el("div", "meta", "No matching workspace projects — paste any local folder path above and click Analyze."));
      projListEl.lastChild.style.padding = "1rem";
      return;
    }
    items.forEach(function (p) {
      var btn = el("button", "proj-item" + (p.active ? " is-active" : ""));
      btn.type = "button";
      btn.title = p.path;
      var main = el("div", "proj-item-main");
      var title = el("div", "proj-item-name", p.name);
      if (p.active) { title.appendChild(el("span", "cat-tag", "Current")); }
      main.appendChild(title);
      if (p.tags && p.tags.length) {
        var tags = el("div", "proj-tags");
        p.tags.forEach(function (t) { tags.appendChild(el("span", "proj-tag", t)); });
        main.appendChild(tags);
      }
      var stat = el("div", "proj-item-stat tnum");
      if (p.scanned) {
        stat.appendChild(el("span", "status-dot " + (p.passed ? "dot-pass" : "dot-fail")));
        var qVal = p.quality_display != null ? p.quality_display : ((p.scores && p.scores.quality != null) ? Math.round(p.scores.quality) : "–");
        stat.appendChild(el("span", "", "Q " + qVal + " · " + p.total_findings + " issues"));
      } else {
        stat.appendChild(el("span", "", "Analyze \u2192"));
      }
      btn.appendChild(main); btn.appendChild(stat);
      btn.addEventListener("click", function () { triggerProjectAnalysis(p.path, p.name); });
      projListEl.appendChild(btn);
    });
  }
  function refreshProjects() {
    fetch("/api/projects", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        wbProjects = (data && data.projects) || [];
        renderProjectList(projInput ? projInput.value : "");
      })
      .catch(function () {});
  }
  function openProjectModal() {
    if (!projModal) { return; }
    clearProjStatus();
    projModal.classList.remove("hidden");
    if (projBtn) { projBtn.setAttribute("aria-expanded", "true"); }
    refreshProjects();
    if (projInput) { projInput.value = ""; projInput.focus(); }
  }
  function triggerProjectAnalysis(targetPath, label) {
    var clean = String(targetPath || "").trim();
    if (!clean) { setProjStatus("Enter a local project folder path or pick a project below.", true, false); return; }
    var optSca = byId("opt-sca"), optAi = byId("opt-aiguard"), optHist = byId("opt-history");
    var payload = {
      path: clean,
      include_sca: optSca ? optSca.checked : true,
      include_ai_guard: optAi ? optAi.checked : true,
      scan_history: optHist ? optHist.checked : false
    };
    setProjStatus("Analyzing " + (label || clean) + "… running quality, security, AI guard, git forensics & SBOM", false, true);
    if (projAnalyzeBtn) { projAnalyzeBtn.disabled = true; }
    if (rescanBtn) { rescanBtn.disabled = true; }
    var rgTokEl = document.querySelector('meta[name="rg-auth-token"]');
    var rgHeaders = { "Content-Type": "application/json" };
    if (rgTokEl && rgTokEl.content) { rgHeaders["X-RG-Token"] = rgTokEl.content; }
    fetch("/api/analyze", {
      method: "POST",
      headers: rgHeaders,
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || !res.data || !res.data.ok) {
          setProjStatus((res.data && res.data.error) || "Analysis failed.", true, false);
          if (projAnalyzeBtn) { projAnalyzeBtn.disabled = false; }
          if (rescanBtn) { rescanBtn.disabled = false; }
          return;
        }
        window.location.href = res.data.url || ("/?project=" + encodeURIComponent(clean));
      })
      .catch(function (err) {
        setProjStatus("Could not reach local workbench server: " + err, true, false);
        if (projAnalyzeBtn) { projAnalyzeBtn.disabled = false; }
        if (rescanBtn) { rescanBtn.disabled = false; }
      });
  }
  if (projBtn && projModal) {
    var initPayload = getPayload();
    if (initPayload && initPayload.workbench && initPayload.workbench.projects) {
      wbProjects = initPayload.workbench.projects;
    }
    projBtn.addEventListener("click", openProjectModal);
    if (projClose) { projClose.addEventListener("click", closeProjectModal); }
    projModal.addEventListener("click", function (ev) { if (ev.target === projModal) { closeProjectModal(); } });
    if (projInput) {
      projInput.addEventListener("input", function () { renderProjectList(projInput.value); });
      projInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { ev.preventDefault(); triggerProjectAnalysis(projInput.value); }
        if (ev.key === "Escape") { closeProjectModal(); }
      });
    }
    if (projAnalyzeBtn) { projAnalyzeBtn.addEventListener("click", function () { triggerProjectAnalysis(projInput ? projInput.value : ""); }); }
    if (rescanBtn) {
      rescanBtn.addEventListener("click", function () {
        var cur = dataOf(rescanBtn, "project-path");
        openProjectModal();
        triggerProjectAnalysis(cur, dataOf(rescanBtn, "project-name"));
      });
    }
    if (copyMcpBtn) {
      copyMcpBtn.addEventListener("click", function () {
        var cfg = JSON.stringify({ mcpServers: { "repo-guard": { command: "repo-guard", args: ["mcp-serve"] } } }, null, 2);
        copyText(cfg, copyMcpBtn, "Copied MCP server JSON config.");
      });
    }
  }
})();
""".strip()
