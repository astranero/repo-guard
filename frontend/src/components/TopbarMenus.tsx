import React, { useCallback, useEffect, useRef, useState } from 'react'
import { ChevronDown, Download, GitBranch, Loader2, Sparkles } from 'lucide-react'
import type { ScanStageEvent, ScopeMode, TabId } from '../types'
import type { SbomExportFormat } from '../lib/format'

const COMPACT_TABS: Array<{ id: TabId; label: string; countKey?: 'issues' | 'files' | 'security' | 'packages' | 'repos' }> = [
  { id: 'portfolio', label: 'Portfolio', countKey: 'repos' },
  { id: 'overview', label: 'Overview' },
  { id: 'issues', label: 'Issues', countKey: 'issues' },
  { id: 'codebase', label: 'Codebase', countKey: 'files' },
  { id: 'security', label: 'Security', countKey: 'security' },
  { id: 'packages', label: 'Packages', countKey: 'packages' },
]

export const ScopeToggle: React.FC<{
  scopeMode: ScopeMode
  branchCount: number
  totalCount: number
  onChange: (mode: ScopeMode) => void
}> = ({ scopeMode, branchCount, totalCount, onChange }) => (
  <div
    className="inline-flex h-8 items-center rounded-lg border rg-divider bg-[var(--l0)] p-0.5 shrink-0"
    role="group"
    aria-label="Analysis scope"
  >
    <button
      type="button"
      onClick={() => onChange('branch')}
      className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] ui-label transition-colors cursor-pointer ${
        scopeMode === 'branch'
          ? 'bg-indigo-600 text-white'
          : 'text-[var(--ink-3)] hover:text-[var(--ink-1)]'
      }`}
      title="Show findings on changed files in current branch / working tree (d)"
    >
      <GitBranch className="h-3 w-3 shrink-0" />
      <span className="hidden md:inline">Branch</span>
      <span className={`tnum text-[10.5px] ${scopeMode === 'branch' ? 'text-indigo-200' : 'text-[var(--ink-3)]'}`}>
        {branchCount}
      </span>
    </button>
    <button
      type="button"
      onClick={() => onChange('full')}
      className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] ui-label transition-colors cursor-pointer ${
        scopeMode === 'full'
          ? 'bg-[var(--l2)] text-[var(--ink-1)] ring-1 ring-inset ring-[var(--hairline-strong)]'
          : 'text-[var(--ink-3)] hover:text-[var(--ink-1)]'
      }`}
      title="Show all findings across the entire repository (d)"
    >
      <span>All</span>
      <span className="tnum text-[10.5px] text-[var(--ink-3)]">{totalCount}</span>
    </button>
  </div>
)

const SBOM_ITEMS: ReadonlyArray<readonly [SbomExportFormat, string, string]> = [
  ['cyclonedx', 'CycloneDX 1.6 SBOM', '.cdx.json'],
  ['spdx3', 'SPDX 3.0.1 JSON-LD', '.spdx3.jsonld'],
  ['eu-cra', 'EU CRA SBOM (BSI)', '.cdx.json'],
  ['openvex', 'Living OpenVEX 0.2.0', '.vex.json'],
  ['csaf2', 'OASIS CSAF 2.0 VEX', '.csaf-vex.json'],
  ['spdx', 'SPDX 2.3 SBOM', '.spdx.json'],
]

function useMenuDismiss(open: boolean, menuRef: React.RefObject<HTMLDivElement | null>, onClose: () => void) {
  useEffect(() => {
    if (!open) return
    const onDocClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) onClose()
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('mousedown', onDocClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDocClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, menuRef, onClose])
}

const ExportDropdownPanel: React.FC<{
  hasSbom: boolean
  onRun: (fn: () => void) => void
  onCopyAiPlan: () => void
  onExportJson: () => void
  onExportCsv: () => void
  onExportSbom: (fmt: SbomExportFormat) => void
}> = ({ hasSbom, onRun, onCopyAiPlan, onExportJson, onExportCsv, onExportSbom }) => (
  <div className="absolute right-0 mt-1.5 w-56 rounded-xl border border-[var(--hairline-strong)] bg-[var(--l1)] p-1.5 shadow-2xl shadow-black/45 animate-fade-up z-50">
    <button
      type="button"
      onClick={() => onRun(onCopyAiPlan)}
      className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs ui-label text-[var(--ink-1)] hover:bg-[var(--l2)] cursor-pointer"
    >
      <span className="inline-flex items-center gap-2">
        <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
        Copy AI Fix Plan
      </span>
      <span className="font-mono text-[10px] text-[var(--ink-3)]">prompt</span>
    </button>
    <div className="my-1 h-px bg-[var(--hairline)]" />
    <button
      type="button"
      onClick={() => onRun(onExportJson)}
      className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
    >
      <span>Full JSON Report</span>
      <span className="font-mono text-[10px] text-[var(--ink-3)]">.json</span>
    </button>
    <button
      type="button"
      onClick={() => onRun(onExportCsv)}
      className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
    >
      <span>Issues Table (CSV)</span>
      <span className="font-mono text-[10px] text-[var(--ink-3)]">.csv</span>
    </button>
    {hasSbom && (
      <>
        <div className="my-1 h-px bg-[var(--hairline)]" />
        {SBOM_ITEMS.map(([id, lbl, ext]) => (
          <button
            key={id}
            type="button"
            onClick={() => onRun(() => onExportSbom(id))}
            className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
          >
            <span>{lbl}</span>
            <span className="font-mono text-[10px] text-[var(--ink-3)]">{ext}</span>
          </button>
        ))}
      </>
    )}
  </div>
)

export const ExportMenu: React.FC<{
  enabled: boolean
  hasSbom: boolean
  onCopyAiPlan: () => void
  onExportJson: () => void
  onExportCsv: () => void
  onExportSbom: (fmt: SbomExportFormat) => void
}> = ({ enabled, hasSbom, onCopyAiPlan, onExportJson, onExportCsv, onExportSbom }) => {
  const [open, setOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const closeMenu = useCallback(() => setOpen(false), [])
  useMenuDismiss(open, menuRef, closeMenu)

  const run = (fn: () => void) => {
    setOpen(false)
    fn()
  }

  return (
    <div className="relative" ref={menuRef}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={!enabled}
        aria-label="Export report or SBOM"
        className="inline-flex h-8 items-center gap-1 rounded-lg border rg-divider bg-[var(--l1)] px-2 md:px-2.5 text-xs ui-label text-[var(--ink-1)] hover:border-[var(--hairline-strong)] hover:bg-[var(--l2)] disabled:opacity-40 cursor-pointer"
      >
        <Download className="h-3.5 w-3.5 text-[var(--ink-3)]" />
        <span className="hidden md:inline">Export</span>
        <ChevronDown className="h-3 w-3 text-[var(--ink-3)]" />
      </button>

      {open && enabled && (
        <ExportDropdownPanel
          hasSbom={hasSbom}
          onRun={run}
          onCopyAiPlan={onCopyAiPlan}
          onExportJson={onExportJson}
          onExportCsv={onExportCsv}
          onExportSbom={onExportSbom}
        />
      )}
    </div>
  )
}

export const CompactTabStrip: React.FC<{
  activeTab: TabId
  counts: { issues: number; files: number; security: number; packages: number; repos: number }
  onTabChange: (tab: TabId) => void
}> = ({ activeTab, counts, onTabChange }) => (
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
                active ? 'bg-indigo-500/15 text-indigo-500 dark:text-indigo-300' : 'bg-[var(--l2)] text-[var(--ink-3)]'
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
)

export const ScanTicker: React.FC<{ scanStages: ScanStageEvent[] }> = ({ scanStages }) => {
  const activeStage = scanStages[scanStages.length - 1]
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-indigo-500/20 bg-indigo-500/10 px-4 py-1.5 text-[11.5px] text-indigo-700 dark:text-indigo-200">
      <div className="flex items-center gap-2 min-w-0">
        <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500 shrink-0" />
        <span className="truncate">{activeStage ? activeStage.detail : 'Streaming incremental scan…'}</span>
      </div>
      <div className="flex items-center gap-1.5 font-mono text-[10.5px] tnum">
        {(['ast', 'drift', 'security'] as const).map((stg) => {
          const hit = [...scanStages].reverse().find((s) => s.stage === stg)
          const cls =
            hit?.status === 'done'
              ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300'
              : hit?.status === 'running'
              ? 'bg-indigo-500/25 text-indigo-700 dark:text-indigo-200'
              : 'bg-[var(--l2)] text-[var(--ink-3)]'
          return (
            <span key={stg} className={`rounded px-1.5 py-0.5 uppercase ${cls}`}>
              {stg}
              {hit?.elapsed_ms ? ` ${hit.elapsed_ms}ms` : ''}
            </span>
          )
        })}
      </div>
    </div>
  )
}
