import React, { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { Group, Panel, Separator } from 'react-resizable-panels'
import { useVirtualizer } from '@tanstack/react-virtual'
import type { EditorScheme, Finding, GitDiffScope, ScopeMode } from '../types'
import { SEVERITY_RANK, humanCategory, isFindingInGitDiff } from '../lib/format'
import { FindingInspector } from '../components/FindingInspector'
import { IssuesFilterBar, type IssueSortMode } from './issues/IssuesFilterBar'
import { IssueRow } from './issues/IssueRow'
import { BatchTriageBar } from './issues/BatchTriageBar'
import { GroupedIssuesList } from './issues/GroupedIssuesList'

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

function keyForFinding(f: Finding, idx: number): string {
  return f.fingerprint || `${f.file}:${f.line}:${idx}`
}

function matchesIssueFilters(
  f: Finding,
  sev: string,
  cat: string,
  file: string,
  query: string
): boolean {
  if (sev !== 'all' && f.severity !== sev) return false
  if (cat !== 'all' && f.category !== cat) return false
  if (file && f.file !== file) return false
  if (!query) return true
  const hay = `${f.severity} ${f.category} ${humanCategory(f.category)} ${f.cwe || ''} ${f.owasp || ''} ${f.rule_id || ''} ${f.file} ${f.message}`.toLowerCase()
  return hay.includes(query)
}

function compareFindings(a: Finding, b: Finding, sortBy: IssueSortMode): number {
  const sevDiff = (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0)
  const fileDiff = a.file.localeCompare(b.file) || a.line - b.line
  if (sortBy === 'file') return fileDiff || sevDiff
  if (sortBy === 'category') return a.category.localeCompare(b.category) || sevDiff || fileDiff
  return sevDiff || fileDiff
}

function countBySeverityAndCategory(items: Finding[]) {
  const sev: Record<string, number> = { all: items.length, critical: 0, high: 0, medium: 0, low: 0, info: 0 }
  const cats = new Map<string, number>()
  for (const f of items) {
    sev[f.severity] = (sev[f.severity] || 0) + 1
    cats.set(f.category, (cats.get(f.category) || 0) + 1)
  }
  return { sev, cats: Array.from(cats.entries()).sort((a, b) => b[1] - a[1]) }
}

const EmptyIssuesState: React.FC<{
  scopeMode: ScopeMode
  totalFindings: number
  hasActiveFilter: boolean
  onReset: () => void
}> = ({ scopeMode, totalFindings, hasActiveFilter, onReset }) => {
  const msg =
    scopeMode === 'branch' && totalFindings > 0
      ? 'Clean branch — zero findings on changed files.'
      : totalFindings === 0
      ? 'Zero issues detected.'
      : 'No issues match your current filters.'
  return (
    <div className="p-8 text-center">
      <p className="text-sm ui-label text-[var(--ink-1)]">{msg}</p>
      {hasActiveFilter && (
        <button
          type="button"
          onClick={onReset}
          className="mt-2.5 inline-flex h-7.5 items-center rounded-lg border rg-divider bg-[var(--l2)] px-3 text-xs ui-label text-indigo-400 hover:border-indigo-500/40 cursor-pointer"
        >
          Clear filters
        </button>
      )}
    </div>
  )
}

function applySelectionToggle(prev: Set<string>, filtered: Finding[], idx: number, shiftKey: boolean, anchor: number | null): Set<string> {
  const next = new Set(prev)
  if (shiftKey && anchor !== null) {
    const [lo, hi] = [Math.min(anchor, idx), Math.max(anchor, idx)]
    for (let i = lo; i <= hi; i++) if (filtered[i]) next.add(keyForFinding(filtered[i], i))
    return next
  }
  const k = keyForFinding(filtered[idx], idx)
  if (next.has(k)) next.delete(k)
  else next.add(k)
  return next
}

function useIssueSelection(filtered: Finding[], resetKey: string) {
  const [selectedSet, setSelectedSet] = useState<Set<string>>(new Set())
  const anchorRef = useRef<number | null>(null)
  const filteredRef = useRef(filtered)
  filteredRef.current = filtered

  useEffect(() => {
    setSelectedSet(new Set())
    anchorRef.current = null
  }, [resetKey])

  const toggleSelectRow = useCallback((idx: number, shiftKey: boolean) => {
    setSelectedSet((prev) => applySelectionToggle(prev, filteredRef.current, idx, shiftKey, anchorRef.current))
    anchorRef.current = idx
  }, [])

  const selectedItems = useMemo(() => filtered.filter((f, i) => selectedSet.has(keyForFinding(f, i))), [filtered, selectedSet])
  const allSelected = filtered.length > 0 && selectedItems.length === filtered.length
  const someSelected = selectedItems.length > 0 && !allSelected
  const selectAll = useCallback(() => setSelectedSet(new Set(filteredRef.current.map((f, i) => keyForFinding(f, i)))), [])
  const clearAll = useCallback(() => setSelectedSet(new Set()), [])
  const toggleSelectAll = useCallback(() => (allSelected ? clearAll() : selectAll()), [allSelected, clearAll, selectAll])

  return { selectedSet, selectedItems, allSelected, someSelected, toggleSelectRow, selectAll, clearAll, toggleSelectAll }
}

const VirtualizedIssueRows: React.FC<{
  filtered: Finding[]
  safeIdx: number
  isWideDesktop: boolean
  drillInOpen: boolean
  selectedSet: Set<string>
  scrollRef: React.RefObject<HTMLDivElement | null>
  onSelectRow: (idx: number) => void
  onToggleCheck: (idx: number, shift: boolean) => void
}> = ({ filtered, safeIdx, isWideDesktop, drillInOpen, selectedSet, scrollRef, onSelectRow, onToggleCheck }) => {
  const virtualizer = useVirtualizer({
    count: filtered.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => 74,
    overscan: 8,
    useFlushSync: false,
  })
  useEffect(() => {
    if (safeIdx >= 0 && safeIdx < filtered.length && !drillInOpen) {
      virtualizer.scrollToIndex(safeIdx, { align: 'auto' })
    }
  }, [safeIdx, filtered.length, drillInOpen, virtualizer])

  return (
    <div style={{ height: `${virtualizer.getTotalSize()}px`, position: 'relative', width: '100%' }}>
      {virtualizer.getVirtualItems().map((vItem) => {
        const idx = vItem.index
        const f = filtered[idx]
        return (
          <IssueRow
            key={vItem.key}
            finding={f}
            index={idx}
            total={filtered.length}
            isActive={idx === safeIdx && (isWideDesktop || drillInOpen)}
            isChecked={selectedSet.has(keyForFinding(f, idx))}
            showChevron={!isWideDesktop}
            measureRef={virtualizer.measureElement}
            virtualStart={vItem.start}
            onSelect={onSelectRow}
            onToggleCheck={onToggleCheck}
          />
        )
      })}
    </div>
  )
}

const IssuesLayoutShell: React.FC<{
  focusMode: boolean
  isWideDesktop: boolean
  drillInOpen: boolean
  hasActive: boolean
  listPane: React.ReactNode
  inspectorPane: React.ReactNode
}> = ({ focusMode, isWideDesktop, drillInOpen, hasActive, listPane, inspectorPane }) => {
  if (focusMode && hasActive) {
    return <div className="rg-card rounded-2xl overflow-hidden h-[calc(100vh-118px)] min-h-[520px] animate-fade-up">{inspectorPane}</div>
  }
  if (isWideDesktop) {
    return (
      <div className="rg-card rounded-2xl overflow-hidden h-[calc(100vh-134px)] min-h-[540px] animate-fade-up">
        <Group orientation="horizontal" className="h-full">
          <Panel defaultSize="44%" minSize="28%" maxSize="68%">{listPane}</Panel>
          <Separator className="rg-split-handle" aria-label="Resize issues and inspector panels" />
          <Panel defaultSize="56%" minSize="32%">{inspectorPane}</Panel>
        </Group>
      </div>
    )
  }
  return (
    <div className="rg-card rounded-2xl overflow-hidden h-[calc(100vh-154px)] min-h-[500px] animate-fade-up">
      {drillInOpen && hasActive ? inspectorPane : listPane}
    </div>
  )
}

function useScopedFilteredIssues(p: IssuesViewProps, sortBy: IssueSortMode) {
  const deferredQuery = useDeferredValue(p.searchQuery)
  const scopedFindings = useMemo(
    () => (p.scopeMode === 'branch' && p.gitDiff?.available ? p.findings.filter((f) => isFindingInGitDiff(f, p.gitDiff)) : p.findings),
    [p.findings, p.scopeMode, p.gitDiff]
  )
  const counts = useMemo(() => countBySeverityAndCategory(scopedFindings), [scopedFindings])
  const filtered = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase()
    return scopedFindings
      .filter((f) => matchesIssueFilters(f, p.severityFilter, p.categoryFilter, p.fileFilter, q))
      .sort((a, b) => compareFindings(a, b, sortBy))
  }, [scopedFindings, p.severityFilter, p.categoryFilter, p.fileFilter, deferredQuery, sortBy])

  useEffect(() => { p.onFilteredCountChange?.(filtered) }, [filtered, p.onFilteredCountChange])
  const hasActiveFilter = p.severityFilter !== 'all' || p.categoryFilter !== 'all' || Boolean(p.fileFilter) || Boolean(p.searchQuery.trim())
  return { scopedFindings, counts, filtered, hasActiveFilter }
}

const IssuesQueueBody: React.FC<{
  filtered: Finding[]
  totalFindings: number
  scopeMode: ScopeMode
  groupByFile: boolean
  safeIdx: number
  isWideDesktop: boolean
  drillInOpen: boolean
  hasActiveFilter: boolean
  selectedSet: Set<string>
  scrollRef: React.RefObject<HTMLDivElement | null>
  onReset: () => void
  onSelectRow: (idx: number) => void
  onToggleCheck: (idx: number, shift: boolean) => void
  onToast: (msg: string) => void
}> = (q) => {
  if (q.filtered.length === 0) {
    return <EmptyIssuesState scopeMode={q.scopeMode} totalFindings={q.totalFindings} hasActiveFilter={q.hasActiveFilter} onReset={q.onReset} />
  }
  if (q.groupByFile) {
    return (
      <GroupedIssuesList
        findings={q.filtered} activeIdx={q.safeIdx} isWideDesktop={q.isWideDesktop} drillInOpen={q.drillInOpen}
        selectedSet={q.selectedSet} keyFor={keyForFinding} onSelectRow={q.onSelectRow} onToggleCheck={q.onToggleCheck} onToast={q.onToast}
      />
    )
  }
  return (
    <VirtualizedIssueRows
      filtered={q.filtered} safeIdx={q.safeIdx} isWideDesktop={q.isWideDesktop} drillInOpen={q.drillInOpen}
      selectedSet={q.selectedSet} scrollRef={q.scrollRef} onSelectRow={q.onSelectRow} onToggleCheck={q.onToggleCheck}
    />
  )
}

function stepIssueIndex(safeIdx: number, total: number, delta: -1 | 1): number {
  if (total <= 0) return 0
  if (delta < 0) return safeIdx > 0 ? safeIdx - 1 : total - 1
  return (safeIdx + 1) % total
}

function handleQueueShortcut(
  e: React.KeyboardEvent,
  safeIdx: number,
  selectAll: () => void,
  toggleRow: (idx: number, shift: boolean) => void
) {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'a') { e.preventDefault(); selectAll(); return }
  if (e.key === 'x' && safeIdx >= 0) { e.preventDefault(); toggleRow(safeIdx, false) }
}

function useScrollRestore(drillInOpen: boolean, listScrollRef: React.RefObject<HTMLDivElement | null>, savedScrollTop: React.MutableRefObject<number>) {
  useEffect(() => {
    if (!drillInOpen && listScrollRef.current && savedScrollTop.current > 0) {
      listScrollRef.current.scrollTop = savedScrollTop.current
    }
  }, [drillInOpen, listScrollRef, savedScrollTop])
}

const IssuesListPane: React.FC<{
  props: IssuesViewProps
  scopedCount: number
  counts: { sev: Record<string, number>; cats: Array<[string, number]> }
  filtered: Finding[]
  hasActiveFilter: boolean
  sortBy: IssueSortMode
  groupByFile: boolean
  safeIdx: number
  sel: ReturnType<typeof useIssueSelection>
  listScrollRef: React.RefObject<HTMLDivElement | null>
  onSortChange: (m: IssueSortMode) => void
  onToggleGroupByFile: () => void
  onSelectRow: (idx: number) => void
}> = ({
  props: p, scopedCount, counts, filtered, hasActiveFilter, sortBy, groupByFile,
  safeIdx, sel, listScrollRef, onSortChange, onToggleGroupByFile, onSelectRow,
}) => (
  <div
    className="@container/list flex h-full flex-col overflow-hidden"
    tabIndex={-1}
    onKeyDown={(e) => handleQueueShortcut(e, safeIdx, sel.selectAll, sel.toggleSelectRow)}
  >
    <IssuesFilterBar
      totalScoped={scopedCount} shownCount={filtered.length} severityCounts={counts.sev} categoryCounts={counts.cats}
      severityFilter={p.severityFilter} categoryFilter={p.categoryFilter} fileFilter={p.fileFilter} searchQuery={p.searchQuery}
      sortBy={sortBy} groupByFile={groupByFile} allSelected={sel.allSelected} someSelected={sel.someSelected}
      hasActiveFilter={hasActiveFilter} onSeverityChange={p.onSeverityChange} onCategoryChange={p.onCategoryChange}
      onFileChange={p.onFileChange} onSearchChange={p.onSearchChange} onSortChange={onSortChange}
      onToggleGroupByFile={onToggleGroupByFile} onToggleSelectAll={sel.toggleSelectAll} onReset={p.onReset}
    />
    <div ref={listScrollRef} className="flex-1 overflow-y-auto relative" role="listbox" aria-label="Findings queue">
      <IssuesQueueBody
        filtered={filtered} totalFindings={p.findings.length} scopeMode={p.scopeMode} groupByFile={groupByFile}
        safeIdx={safeIdx} isWideDesktop={p.isWideDesktop} drillInOpen={p.drillInOpen} hasActiveFilter={hasActiveFilter}
        selectedSet={sel.selectedSet} scrollRef={listScrollRef} onReset={p.onReset}
        onSelectRow={onSelectRow} onToggleCheck={sel.toggleSelectRow} onToast={p.onToast}
      />
    </div>
    <BatchTriageBar selectedItems={sel.selectedItems} onTriageAction={p.onTriageAction} onClear={sel.clearAll} onToast={p.onToast} />
  </div>
)

export const IssuesView: React.FC<IssuesViewProps> = (p) => {
  const [sortBy, setSortBy] = useState<IssueSortMode>('severity')
  const [groupByFile, setGroupByFile] = useState(false)
  const listScrollRef = useRef<HTMLDivElement>(null)
  const savedScrollTop = useRef(0)

  const { scopedFindings, counts, filtered, hasActiveFilter } = useScopedFilteredIssues(p, sortBy)
  useScrollRestore(p.drillInOpen, listScrollRef, savedScrollTop)
  const sel = useIssueSelection(filtered, `${p.projectPath}:${p.scopeMode}`)
  const { onSelectIndex, isWideDesktop } = p

  useEffect(() => {
    if (filtered.length > 0 && p.selectedIndex >= filtered.length) onSelectIndex(filtered.length - 1)
  }, [filtered.length, p.selectedIndex, onSelectIndex])

  const safeIdx = filtered.length > 0 ? Math.max(0, Math.min(filtered.length - 1, p.selectedIndex)) : -1
  const activeFinding = safeIdx >= 0 ? filtered[safeIdx] : null
  const selectRow = useCallback(
    (idx: number) => {
      if (listScrollRef.current) savedScrollTop.current = listScrollRef.current.scrollTop
      onSelectIndex(idx, !isWideDesktop)
    },
    [onSelectIndex, isWideDesktop]
  )

  return (
    <IssuesLayoutShell
      focusMode={p.focusMode}
      isWideDesktop={p.isWideDesktop}
      drillInOpen={p.drillInOpen}
      hasActive={Boolean(activeFinding)}
      listPane={
        <IssuesListPane
          props={p} scopedCount={scopedFindings.length} counts={counts} filtered={filtered}
          hasActiveFilter={hasActiveFilter} sortBy={sortBy} groupByFile={groupByFile} safeIdx={safeIdx}
          sel={sel} listScrollRef={listScrollRef} onSortChange={setSortBy}
          onToggleGroupByFile={() => setGroupByFile((v) => !v)} onSelectRow={selectRow}
        />
      }
      inspectorPane={
        <FindingInspector
          finding={activeFinding} projectPath={p.projectPath} editorScheme={p.editorScheme} index={safeIdx} total={filtered.length}
          isMobileDrillIn={!p.isWideDesktop} focusMode={p.focusMode} onBack={p.onCloseDrillIn}
          onPrev={() => p.onSelectIndex(stepIssueIndex(safeIdx, filtered.length, -1), !p.isWideDesktop)}
          onNext={() => p.onSelectIndex(stepIssueIndex(safeIdx, filtered.length, 1), !p.isWideDesktop)}
          onToggleFocus={p.onToggleFocus}
          onFilterFile={(file) => { p.onFileChange(file); if (!p.isWideDesktop) p.onCloseDrillIn() }}
          onTriageAction={p.onTriageAction} onFixApplied={p.onFixApplied} onToast={p.onToast}
        />
      }
    />
  )
}
