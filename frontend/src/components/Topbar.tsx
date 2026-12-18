import React, { useEffect, useRef, useState } from 'react'
import {
  ChevronDown,
  Cpu,
  Download,
  FolderGit2,
  GitBranch,
  HelpCircle,
  Loader2,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Radio,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Sun,
} from 'lucide-react'
import type { ScanStageEvent, ScopeMode, SpaReport, TabId } from '../types'

interface TopbarProps {
  report: SpaReport | null
  activeTab: TabId
  onTabChange: (tab: TabId) => void
  scopeMode: ScopeMode
  onScopeChange: (mode: ScopeMode) => void
  branchFindingCount: number
  isWideDesktop: boolean
  railCollapsed: boolean
  onToggleRail: () => void
  isScanning: boolean
  scanStages: ScanStageEvent[]
  watchEnabled: boolean
  onToggleWatch: () => void
  mcpEventCount: number
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  onOpenPalette: () => void
  onOpenMcp: () => void
  onOpenShortcuts: () => void
  onRescan: () => void
  onExportJson: () => void
  onExportCsv: () => void
  onCopyAiPlan: () => void
  onExportSbom: (fmt: 'cyclonedx' | 'eu-cra' | 'openvex' | 'spdx') => void
  counts: { issues: number; files: number; security: number; packages: number; repos: number }
}

const COMPACT_TABS: Array<{ id: TabId; label: string; countKey?: keyof TopbarProps['counts'] }> = [
  { id: 'portfolio', label: 'Portfolio', countKey: 'repos' },
  { id: 'overview', label: 'Overview' },
  { id: 'issues', label: 'Issues', countKey: 'issues' },
  { id: 'codebase', label: 'Codebase', countKey: 'files' },
  { id: 'security', label: 'Security', countKey: 'security' },
  { id: 'packages', label: 'Packages', countKey: 'packages' },
]

export const Topbar: React.FC<TopbarProps> = ({
  report,
  activeTab,
  onTabChange,
  scopeMode,
  onScopeChange,
  branchFindingCount,
  isWideDesktop,
  railCollapsed,
  onToggleRail,
  isScanning,
  scanStages,
  watchEnabled,
  onToggleWatch,
  mcpEventCount,
  theme,
  onToggleTheme,
  onOpenPalette,
  onOpenMcp,
  onOpenShortcuts,
  onRescan,
  onExportJson,
  onExportCsv,
  onCopyAiPlan,
  onExportSbom,
  counts,
}) => {
  const [exportOpen, setExportOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setExportOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setExportOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDocClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [])

  const hasSbom = Boolean(report?.sbom?.components?.length)
  const projName = report?.project_name || 'Select project'
  const passed = report ? report.passed : true
  const gitAvailable = Boolean(report?.git_diff?.available)
  const activeStage = scanStages[scanStages.length - 1]

  return (
    <header className="sticky top-0 z-40 border-b rg-divider bg-[var(--l0)]/88 backdrop-blur-xl">
      {/* Slim 48px Contextual Command Header */}
      <div className="flex h-[48px] items-center justify-between gap-2 px-3.5 sm:px-4">
        <div className="flex items-center gap-2 min-w-0">
          {isWideDesktop ? (
            <button
              type="button"
              onClick={onToggleRail}
              className="inline-flex h-7.5 w-7.5 shrink-0 items-center justify-center rounded-lg text-zinc-500 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06] hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
              title="Toggle sidebar ([)"
              aria-label="Toggle navigation sidebar"
            >
              {railCollapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
            </button>
          ) : (
            <div className="flex h-6.5 w-6.5 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
              <ShieldCheck className="h-3.5 w-3.5" strokeWidth={2.2} />
            </div>
          )}

          {/* Universal Command / Repo Switcher Pill */}
          <button
            type="button"
            onClick={onOpenPalette}
            className="group inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l1)] px-2 text-[12.5px] ui-label text-zinc-900 dark:text-zinc-100 hover:border-indigo-500/45 transition-colors cursor-pointer min-w-0 max-w-[155px] md:max-w-[220px]"
            title="Universal Command Palette & Project Switcher (⌘K)"
          >
            <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-zinc-400 group-hover:text-indigo-400" />
            <span className="truncate">{projName}</span>
            {report && (
              <span
                className={`h-2 w-2 shrink-0 rounded-full ${passed ? 'bg-emerald-500' : 'bg-rose-500'}`}
                title={passed ? 'Release Gate Passed' : 'Release Gate Blocked'}
              />
            )}
            <ChevronDown className="h-3 w-3 shrink-0 text-zinc-400" />
            <kbd className="hidden lg:inline-flex items-center rounded bg-zinc-200/70 dark:bg-white/[0.07] px-1.5 py-0.5 font-mono text-[10px] text-zinc-500 dark:text-zinc-400">
              ⌘K
            </kbd>
          </button>

          {/* Clean as You Code: Branch Diff | Full Repo Segmented Toggle (d) */}
          {gitAvailable && activeTab !== 'portfolio' && (
            <div
              className="inline-flex h-8 items-center rounded-lg border rg-divider bg-[var(--l1)] p-0.5 shrink-0"
              role="group"
              aria-label="Analysis scope"
            >
              <button
                type="button"
                onClick={() => onScopeChange('branch')}
                className={`inline-flex h-6.5 items-center gap-1 rounded-md px-1.5 md:px-2 text-[11px] ui-label transition-colors cursor-pointer ${
                  scopeMode === 'branch'
                    ? 'bg-indigo-600 text-white'
                    : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200'
                }`}
                title="Show findings on changed files in current branch / working tree (d)"
              >
                <GitBranch className="h-3 w-3 shrink-0" />
                <span className="hidden md:inline">Branch</span>
                <span className={`tnum text-[10.5px] ${scopeMode === 'branch' ? 'text-indigo-200' : 'text-zinc-400'}`}>
                  {branchFindingCount}
                </span>
              </button>
              <button
                type="button"
                onClick={() => onScopeChange('full')}
                className={`inline-flex h-6.5 items-center gap-1 rounded-md px-1.5 md:px-2 text-[11px] ui-label transition-colors cursor-pointer ${
                  scopeMode === 'full'
                    ? 'bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-950'
                    : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200'
                }`}
                title="Show all findings across the entire repository (d)"
              >
                <span>All</span>
                <span className="tnum text-[10.5px] opacity-75">{counts.issues}</span>
              </button>
            </div>
          )}
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={onToggleWatch}
            className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-xs ui-label transition-colors cursor-pointer ${
              watchEnabled
                ? 'text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/10'
                : 'text-zinc-500 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06]'
            }`}
            title={watchEnabled ? 'Live Watch ON — auto-rescans when files change (click to pause)' : 'Live Watch paused (click to enable auto-rescan on file save)'}
            aria-label={watchEnabled ? 'Pause live file watch' : 'Enable live file watch'}
            aria-pressed={watchEnabled}
          >
            <Radio className={`h-3.5 w-3.5 ${watchEnabled ? 'animate-pulse' : 'opacity-60'}`} />
            <span className="hidden lg:inline">{watchEnabled ? 'Live' : 'Paused'}</span>
          </button>

          <button
            type="button"
            onClick={onRescan}
            disabled={isScanning || !report}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-xs ui-label text-zinc-600 dark:text-zinc-300 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06] disabled:opacity-40 cursor-pointer"
            title="Stream live SSE re-scan (r)"
            aria-label="Run live scan"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isScanning ? 'animate-spin text-indigo-400' : ''}`} />
            <span className="hidden lg:inline">{isScanning ? 'Scanning…' : 'Scan'}</span>
          </button>

          <button
            type="button"
            onClick={onOpenMcp}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-emerald-500/25 bg-emerald-500/8 px-2 text-xs ui-label text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/15 cursor-pointer"
            title="Live MCP Server & Agent Activity"
            aria-label="MCP Server and live agent activity"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
            <Cpu className="h-3.5 w-3.5" />
            <span className="hidden md:inline">MCP</span>
            {mcpEventCount > 0 && (
              <span className="rounded-full bg-emerald-500/20 px-1.5 text-[10px] tnum">{mcpEventCount}</span>
            )}
          </button>

          <button
            type="button"
            onClick={onOpenShortcuts}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-zinc-500 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06] hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
            title="Shortcuts, Editor & Accessibility Preferences (?)"
            aria-label="Shortcuts and preferences"
          >
            <HelpCircle className="h-4 w-4" />
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-zinc-500 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06] hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
            title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setExportOpen((v) => !v)}
              disabled={!report}
              aria-label="Export report or SBOM"
              className="inline-flex h-8 items-center gap-1 rounded-lg border rg-divider bg-[var(--l1)] px-2 md:px-2.5 text-xs ui-label text-zinc-800 dark:text-zinc-100 hover:border-indigo-500/40 disabled:opacity-40 cursor-pointer"
            >
              <Download className="h-3.5 w-3.5 text-zinc-400" />
              <span className="hidden md:inline">Export</span>
              <ChevronDown className="h-3 w-3 text-zinc-400" />
            </button>

            {exportOpen && report && (
              <div className="absolute right-0 mt-1.5 w-56 rounded-xl border rg-divider bg-[var(--l1)] p-1.5 shadow-2xl shadow-black/40 animate-fade-up z-50">
                <button
                  type="button"
                  onClick={() => {
                    setExportOpen(false)
                    onCopyAiPlan()
                  }}
                  className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs ui-label hover:bg-[var(--l2)] cursor-pointer"
                >
                  <span className="inline-flex items-center gap-2">
                    <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
                    Copy AI Fix Plan
                  </span>
                  <span className="font-mono text-[10px] text-zinc-400">prompt</span>
                </button>
                <div className="my-1 h-px bg-[var(--hairline)]" />
                <button
                  type="button"
                  onClick={() => {
                    setExportOpen(false)
                    onExportJson()
                  }}
                  className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
                >
                  <span>Full JSON Report</span>
                  <span className="font-mono text-[10px] text-zinc-400">.json</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setExportOpen(false)
                    onExportCsv()
                  }}
                  className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
                >
                  <span>Issues Table (CSV)</span>
                  <span className="font-mono text-[10px] text-zinc-400">.csv</span>
                </button>
                {hasSbom && (
                  <>
                    <div className="my-1 h-px bg-[var(--hairline)]" />
                    {(
                      [
                        ['cyclonedx', 'CycloneDX 1.6 SBOM', '.cdx.json'],
                        ['eu-cra', 'EU CRA SBOM (BSI)', '.cdx.json'],
                        ['openvex', 'Living OpenVEX 0.2.0', '.vex.json'],
                        ['spdx', 'SPDX 2.3 SBOM', '.spdx.json'],
                      ] as const
                    ).map(([id, lbl, ext]) => (
                      <button
                        key={id}
                        type="button"
                        onClick={() => {
                          setExportOpen(false)
                          onExportSbom(id)
                        }}
                        className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
                      >
                        <span>{lbl}</span>
                        <span className="font-mono text-[10px] text-zinc-400">{ext}</span>
                      </button>
                    ))}
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Narrow Side-Pane Single-Row Tab Bar (unmounts >= 1120px where Left Rail takes over!) */}
      {!isWideDesktop && (
        <div className="flex items-center gap-1 overflow-x-auto border-t rg-divider px-3">
          {COMPACT_TABS.map((t) => {
            const active = activeTab === t.id
            const badge = t.countKey ? counts[t.countKey] : undefined
            return (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onTabChange(t.id)}
                className={`relative inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-2 text-[12.5px] ui-label transition-colors cursor-pointer ${
                  active ? 'text-[var(--ink-1)]' : 'text-[var(--ink-3)] hover:text-[var(--ink-2)]'
                }`}
              >
                <span>{t.label}</span>
                {badge !== undefined && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold tnum leading-none ${
                      active
                        ? 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-300'
                        : 'bg-zinc-200/70 dark:bg-white/[0.06] text-zinc-500'
                    }`}
                  >
                    {badge}
                  </span>
                )}
                {active && <span className="absolute inset-x-2 bottom-0 h-[2px] rounded-full bg-indigo-500" />}
              </button>
            )
          })}
        </div>
      )}

      {/* Live SSE Streaming Scan Ticker */}
      {isScanning && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-indigo-500/20 bg-indigo-500/10 px-4 py-1.5 text-[11.5px] text-indigo-700 dark:text-indigo-200">
          <div className="flex items-center gap-2 min-w-0">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500 shrink-0" />
            <span className="truncate">
              {activeStage ? activeStage.detail : 'Streaming incremental scan…'}
            </span>
          </div>
          <div className="flex items-center gap-1.5 font-mono text-[10.5px] tnum">
            {(['ast', 'drift', 'security'] as const).map((stg) => {
              const hit = [...scanStages].reverse().find((s) => s.stage === stg)
              const cls =
                hit?.status === 'done'
                  ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300'
                  : hit?.status === 'running'
                  ? 'bg-indigo-500/25 text-indigo-700 dark:text-indigo-200'
                  : 'bg-zinc-500/15 text-zinc-500'
              return (
                <span key={stg} className={`rounded px-1.5 py-0.5 uppercase ${cls}`}>
                  {stg}
                  {hit?.elapsed_ms ? ` ${hit.elapsed_ms}ms` : ''}
                </span>
              )
            })}
          </div>
        </div>
      )}
    </header>
  )
}
