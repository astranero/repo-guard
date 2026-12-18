import React, { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { Group, Panel, Separator } from 'react-resizable-panels'
import { useVirtualizer } from '@tanstack/react-virtual'
import {
  AlertCircle,
  AlertTriangle,
  Archive,
  Check,
  ChevronRight,
  Clock,
  Info,
  Search,
  Sparkles,
  ThumbsDown,
  X,
} from 'lucide-react'
import type { EditorScheme, Finding, GitDiffScope, ScopeMode, Severity } from '../types'
import {
  SEVERITY_RANK,
  buildAiFixPrompt,
  humanCategory,
  isFindingInGitDiff,
  parseFinding,
  splitPath,
} from '../lib/format'
import { FindingInspector } from '../components/FindingInspector'

interface IssuesViewProps {
  findings: Finding[]
  projectPath: string
  gitDiff?: GitDiffScope | null
  scopeMode: ScopeMode
  editorScheme: EditorScheme
  isWideDesktop: boolean
  focusMode: boolean
  selectedIndex: number
  drillInOpen: boolean
  severityFilter: string
  categoryFilter: string
  fileFilter: string
  searchQuery: string
  onSeverityChange: (v: string) => void
  onCategoryChange: (v: string) => void
  onFileChange: (v: string) => void
  onSearchChange: (v: string) => void
  onReset: () => void
  onSelectIndex: (idx: number, openDrillIn?: boolean) => void
  onCloseDrillIn: () => void
  onToggleFocus: () => void
  onTriageAction: (
    action: 'baseline' | 'snooze' | 'not_useful',
    items: Finding[],
    opts?: { reason?: string; days?: number }
  ) => Promise<void>
  onFixApplied: (revertId: string, file: string, verifiedClean: boolean) => void
  onFilteredCountChange?: (list: Finding[]) => void
  onToast: (msg: string) => void
}

export const IssuesView: React.FC<IssuesViewProps> = ({
  findings,
  projectPath,
  gitDiff,
  scopeMode,
  editorScheme,
  isWideDesktop,
  focusMode,
  selectedIndex,
  drillInOpen,
  severityFilter,
  categoryFilter,
  fileFilter,
  searchQuery,
  onSeverityChange,
  onCategoryChange,
  onFileChange,
  onSearchChange,
  onReset,
  onSelectIndex,
  onCloseDrillIn,
  onToggleFocus,
  onTriageAction,
  onFixApplied,
  onFilteredCountChange,
  onToast,
}) => {
  const deferredQuery = useDeferredValue(searchQuery)
  const [selectedSet, setSelectedSet] = useState<Set<string>>(new Set())
  const [lastCheckedIdx, setLastCheckedIdx] = useState<number | null>(null)
  const listScrollRef = useRef<HTMLDivElement>(null)
  const savedScrollTop = useRef(0)

  const scopedFindings = useMemo(() => {
    if (scopeMode === 'branch' && gitDiff?.available) {
      return findings.filter((f) => isFindingInGitDiff(f, gitDiff))
    }
    return findings
  }, [findings, scopeMode, gitDiff])

  const counts = useMemo(() => {
    const sev: Record<string, number> = { all: scopedFindings.length, high: 0, medium: 0, low: 0, info: 0 }
    const cats = new Map<string, number>()
    for (const f of scopedFindings) {
      sev[f.severity] = (sev[f.severity] || 0) + 1
      cats.set(f.category, (cats.get(f.category) || 0) + 1)
    }
    return { sev, cats: Array.from(cats.entries()).sort((a, b) => b[1] - a[1]) }
  }, [scopedFindings])

  const filtered = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase()
    return scopedFindings
      .filter((f) => {
        if (severityFilter !== 'all' && f.severity !== severityFilter) return false
        if (categoryFilter !== 'all' && f.category !== categoryFilter) return false
        if (fileFilter && f.file !== fileFilter) return false
        if (q) {
          const hay = `${f.severity} ${f.category} ${humanCategory(f.category)} ${f.cwe || ''} ${f.owasp || ''} ${f.rule_id || ''} ${f.file} ${f.message}`.toLowerCase()
          if (!hay.includes(q)) return false
        }
        return true
      })
      .sort(
        (a, b) =>
          (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0) ||
          a.file.localeCompare(b.file) ||
          a.line - b.line
      )
  }, [scopedFindings, severityFilter, categoryFilter, fileFilter, deferredQuery])

  useEffect(() => {
    onFilteredCountChange?.(filtered)
  }, [filtered, onFilteredCountChange])

  // Clear batch selections when dataset changes
  useEffect(() => {
    setSelectedSet(new Set())
  }, [projectPath, scopeMode])

  const keyFor = (f: Finding, idx: number) => f.fingerprint || `${f.file}:${f.line}:${idx}`

  const virtualizer = useVirtualizer({
    count: filtered.length,
    getScrollElement: () => listScrollRef.current,
    estimateSize: () => 68,
    overscan: 8,
    useFlushSync: false,
  })

  // Keep active keyboard row scrolled into view cleanly
  useEffect(() => {
    if (selectedIndex >= 0 && selectedIndex < filtered.length && !drillInOpen) {
      virtualizer.scrollToIndex(selectedIndex, { align: 'auto' })
    }
  }, [selectedIndex, filtered.length, drillInOpen, virtualizer])

  // Restore scroll offset when returning from 740px inline drill-in
  useEffect(() => {
    if (!drillInOpen && listScrollRef.current && savedScrollTop.current > 0) {
      listScrollRef.current.scrollTop = savedScrollTop.current
    }
  }, [drillInOpen])

  const safeIdx = filtered.length > 0 ? Math.max(0, Math.min(filtered.length - 1, selectedIndex)) : -1
  const activeFinding = safeIdx >= 0 ? filtered[safeIdx] : null

  const toggleSelectRow = (idx: number, shiftKey: boolean) => {
    setSelectedSet((prev) => {
      const next = new Set(prev)
      if (shiftKey && lastCheckedIdx !== null) {
        const lo = Math.min(lastCheckedIdx, idx)
        const hi = Math.max(lastCheckedIdx, idx)
        for (let i = lo; i <= hi; i++) {
          if (filtered[i]) next.add(keyFor(filtered[i], i))
        }
      } else {
        const k = keyFor(filtered[idx], idx)
        if (next.has(k)) next.delete(k)
        else next.add(k)
      }
      return next
    })
    setLastCheckedIdx(idx)
  }

  const selectedItems = useMemo(
    () => filtered.filter((f, i) => selectedSet.has(keyFor(f, i))),
    [filtered, selectedSet]
  )

  const handleQueueKeyDown = (e: React.KeyboardEvent) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'a') {
      e.preventDefault()
      setSelectedSet(new Set(filtered.map((f, i) => keyFor(f, i))))
    } else if (e.key === 'x' && safeIdx >= 0) {
      e.preventDefault()
      toggleSelectRow(safeIdx, false)
    }
  }

  const hasActiveFilter =
    severityFilter !== 'all' || categoryFilter !== 'all' || Boolean(fileFilter) || Boolean(searchQuery.trim())

  const listPane = (
    <div
      className="@container/list flex h-full flex-col overflow-hidden"
      tabIndex={-1}
      onKeyDown={handleQueueKeyDown}
    >
      {/* Compact Filter Bar */}
      <div className="border-b rg-divider p-3 space-y-2 bg-zinc-50/60 dark:bg-white/[0.015]">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[165px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
            <input
              id="spa-issue-search"
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Filter issues, CWE, file… (/)"
              className="h-8 w-full rounded-lg border rg-divider bg-white dark:bg-zinc-950 pl-8 pr-2.5 text-xs focus:border-indigo-500/60 focus:outline-none"
            />
          </div>

          <select
            value={categoryFilter}
            onChange={(e) => onCategoryChange(e.target.value)}
            aria-label="Filter by category"
            className="h-8 rounded-lg border rg-divider bg-white dark:bg-zinc-950 px-2.5 text-xs ui-label text-zinc-700 dark:text-zinc-200 cursor-pointer"
          >
            <option value="all">All categories ({scopedFindings.length})</option>
            {counts.cats.map(([cat, cnt]) => (
              <option key={cat} value={cat}>
                {humanCategory(cat)} ({cnt})
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-1.5">
          <div className="flex flex-wrap items-center gap-1">
            {(['all', 'high', 'medium', 'low'] as Array<'all' | Severity>).map((sev) => {
              const active = severityFilter === sev
              const count = counts.sev[sev] || 0
              return (
                <button
                  key={sev}
                  type="button"
                  onClick={() => onSeverityChange(sev)}
                  className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11.5px] ui-label transition-colors cursor-pointer ${
                    active
                      ? 'bg-indigo-600 text-white'
                      : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06]'
                  }`}
                >
                  <span className="capitalize">{sev === 'all' ? 'All' : sev}</span>
                  <span className={`tnum text-[10.5px] ${active ? 'text-indigo-200' : 'text-zinc-500'}`}>
                    {count}
                  </span>
                </button>
              )
            })}
            {fileFilter && (
              <button
                type="button"
                onClick={() => onFileChange('')}
                className="inline-flex h-6.5 items-center gap-1 rounded-md border border-indigo-500/35 bg-indigo-500/12 px-2 font-mono text-[11px] text-indigo-700 dark:text-indigo-300 cursor-pointer"
              >
                {splitPath(fileFilter).base}
                <X className="h-3 w-3" />
              </button>
            )}
            {hasActiveFilter && (
              <button
                type="button"
                onClick={onReset}
                className="px-1.5 text-[11px] text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
              >
                Reset
              </button>
            )}
          </div>
          <span className="text-[11px] text-zinc-500 tnum">
            {filtered.length} shown
          </span>
        </div>
      </div>

      {/* Virtualized Findings Queue (@tanstack/react-virtual) */}
      <div
        ref={listScrollRef}
        className="flex-1 overflow-y-auto relative"
        role="listbox"
        aria-label="Findings queue"
      >
        {filtered.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-sm ui-label text-zinc-700 dark:text-zinc-200">
              {scopeMode === 'branch' && findings.length > 0
                ? 'Clean branch — zero findings on changed files.'
                : findings.length === 0
                ? 'Zero issues detected.'
                : 'No issues match your current filters.'}
            </p>
            {hasActiveFilter && (
              <button
                type="button"
                onClick={onReset}
                className="mt-2.5 inline-flex h-7.5 items-center rounded-lg border rg-divider px-3 text-xs text-indigo-500 cursor-pointer"
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          <div style={{ height: `${virtualizer.getTotalSize()}px`, position: 'relative', width: '100%' }}>
            {virtualizer.getVirtualItems().map((vItem) => {
              const idx = vItem.index
              const f = filtered[idx]
              const parsed = parseFinding(f)
              const k = keyFor(f, idx)
              const isChecked = selectedSet.has(k)
              const isActive = idx === safeIdx && (isWideDesktop || drillInOpen)
              const SevIcon =
                f.severity === 'high' ? AlertCircle : f.severity === 'medium' ? AlertTriangle : Info
              const sevColor =
                f.severity === 'high'
                  ? 'text-rose-500'
                  : f.severity === 'medium'
                  ? 'text-amber-500'
                  : f.severity === 'low'
                  ? 'text-sky-500'
                  : 'text-zinc-400'

              return (
                <div
                  key={vItem.key}
                  data-index={idx}
                  ref={virtualizer.measureElement}
                  role="option"
                  aria-selected={isActive}
                  aria-setsize={filtered.length}
                  aria-posinset={idx + 1}
                  style={{
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    width: '100%',
                    transform: `translateY(${vItem.start}px)`,
                  }}
                  onClick={() => {
                    if (listScrollRef.current) savedScrollTop.current = listScrollRef.current.scrollTop
                    onSelectIndex(idx, !isWideDesktop)
                  }}
                  className={`group flex items-start @3xl/list:items-center justify-between gap-2.5 border-b rg-divider px-3 py-2.5 transition-colors cursor-pointer ${
                    isActive
                      ? 'bg-indigo-500/10 dark:bg-indigo-500/14'
                      : 'hover:bg-zinc-50 dark:hover:bg-white/[0.028]'
                  }`}
                >
                  <div className="flex items-start @3xl/list:items-center gap-2.5 min-w-0 flex-1">
                    {/* Multi-select checkbox (x / Shift+Click) */}
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation()
                        toggleSelectRow(idx, e.shiftKey)
                      }}
                      aria-label={`Select ${parsed.title}`}
                      className={`mt-0.5 @3xl/list:mt-0 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors cursor-pointer ${
                        isChecked
                          ? 'border-indigo-500 bg-indigo-600 text-white'
                          : 'border-zinc-400/50 opacity-50 group-hover:opacity-100'
                      }`}
                    >
                      {isChecked && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
                    </button>

                    <SevIcon className={`mt-0.5 @3xl/list:mt-0 h-4 w-4 shrink-0 ${sevColor}`} />

                    {/* Adaptive container layout: 2-line stacked <768px, crisp 1-line strip >=768px */}
                    <div className="min-w-0 flex-1 flex flex-col @3xl/list:flex-row @3xl/list:items-center @3xl/list:justify-between gap-1 @3xl/list:gap-4">
                      <div className="truncate text-[13px] ui-label text-zinc-900 dark:text-zinc-100">
                        {parsed.title}
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-zinc-500 shrink-0">
                        <span className="font-mono truncate max-w-[180px] text-zinc-500 dark:text-zinc-400">
                          {parsed.location}
                        </span>
                        {f.cwe && (
                          <span className="rounded bg-violet-500/14 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-violet-600 dark:text-violet-300">
                            {f.cwe}
                          </span>
                        )}
                        {parsed.fixPill && (
                          <span className="rounded border border-emerald-500/25 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-700 dark:text-emerald-300">
                            {parsed.fixPill}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {!isWideDesktop && <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400 mt-0.5" />}
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Sticky Batch Triage Action Bar (compact wrap-safe at 600px–1440px) */}
      {selectedItems.length > 0 && (
        <div className="border-t rg-divider bg-zinc-900 dark:bg-zinc-950 px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-100 animate-fade-up">
          <span className="ui-label tnum shrink-0">{selectedItems.length} selected</span>
          <div className="flex flex-wrap items-center gap-1">
            <button
              type="button"
              onClick={async () => {
                await onTriageAction('baseline', selectedItems, { reason: 'Batch baseline' })
                setSelectedSet(new Set())
              }}
              className="inline-flex h-7 items-center gap-1 rounded-md border border-white/15 px-2 text-[11px] hover:bg-white/10 cursor-pointer"
            >
              <Archive className="h-3 w-3" />
              Baseline
            </button>
            <button
              type="button"
              onClick={async () => {
                await onTriageAction('snooze', selectedItems, { days: 30, reason: 'Batch snooze 30d' })
                setSelectedSet(new Set())
              }}
              className="inline-flex h-7 items-center gap-1 rounded-md border border-white/15 px-2 text-[11px] hover:bg-white/10 cursor-pointer"
            >
              <Clock className="h-3 w-3" />
              Snooze
            </button>
            <button
              type="button"
              onClick={async () => {
                await onTriageAction('not_useful', selectedItems, { reason: 'Batch false positive' })
                setSelectedSet(new Set())
              }}
              className="inline-flex h-7 items-center gap-1 rounded-md border border-white/15 px-2 text-[11px] hover:bg-white/10 cursor-pointer"
            >
              <ThumbsDown className="h-3 w-3" />
              Mute
            </button>
            <button
              type="button"
              onClick={() => {
                const batchPrompt = selectedItems.map((it) => buildAiFixPrompt(it)).join('\n\n---\n\n')
                navigator.clipboard?.writeText(batchPrompt).catch(() => {})
                onToast(`Copied AI prompt for ${selectedItems.length} issues`)
              }}
              className="inline-flex h-7 items-center gap-1 rounded-md bg-indigo-600 px-2 text-[11px] font-semibold hover:bg-indigo-500 cursor-pointer"
            >
              <Sparkles className="h-3 w-3" />
              Prompt
            </button>
            <button
              type="button"
              onClick={() => setSelectedSet(new Set())}
              className="inline-flex h-7 w-7 items-center justify-center rounded-md text-zinc-400 hover:bg-white/10 hover:text-white cursor-pointer"
              aria-label="Clear selection"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  )

  const inspectorPane = (
    <FindingInspector
      finding={activeFinding}
      projectPath={projectPath}
      editorScheme={editorScheme}
      index={safeIdx}
      total={filtered.length}
      isMobileDrillIn={!isWideDesktop}
      focusMode={focusMode}
      onBack={onCloseDrillIn}
      onPrev={() => onSelectIndex(safeIdx > 0 ? safeIdx - 1 : Math.max(0, filtered.length - 1), !isWideDesktop)}
      onNext={() => onSelectIndex(filtered.length > 0 ? (safeIdx + 1) % filtered.length : 0, !isWideDesktop)}
      onToggleFocus={onToggleFocus}
      onFilterFile={(file) => {
        onFileChange(file)
        if (!isWideDesktop) onCloseDrillIn()
      }}
      onTriageAction={onTriageAction}
      onFixApplied={onFixApplied}
      onToast={onToast}
    />
  )

  // Full-Screen Focus Mode (z) — 100% width dedicated to Inspector & Diff Verification
  if (focusMode && activeFinding) {
    return (
      <div className="rg-card rounded-2xl overflow-hidden h-[calc(100vh-118px)] min-h-[520px] animate-fade-up">
        {inspectorPane}
      </div>
    )
  }

  // Wide Desktop (>= 1120px) — Inline Resizable 40/60 Master-Detail Split Pane (Zero Focus Obscuration!)
  if (isWideDesktop) {
    return (
      <div className="rg-card rounded-2xl overflow-hidden h-[calc(100vh-134px)] min-h-[540px] animate-fade-up">
        <Group orientation="horizontal" className="h-full">
          <Panel defaultSize="42%" minSize="26%" maxSize="68%">
            {listPane}
          </Panel>
          <Separator className="rg-split-handle" aria-label="Resize issues and inspector panels" />
          <Panel defaultSize="58%" minSize="32%">
            {inspectorPane}
          </Panel>
        </Group>
      </div>
    )
  }

  // Narrow IDE Side Pane (< 1120px, e.g. 740px) — Clean Inline Drill-In Swap preserving scroll!
  return (
    <div className="rg-card rounded-2xl overflow-hidden h-[calc(100vh-154px)] min-h-[500px] animate-fade-up">
      {drillInOpen && activeFinding ? inspectorPane : listPane}
    </div>
  )
}
