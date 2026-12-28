import React, { useMemo } from 'react'
import { Check, FolderTree, Search, X } from 'lucide-react'
import type { Severity } from '../../types'
import { categoryDotClass, humanCategory, splitPath } from '../../lib/format'
import { SelectMenu, type SelectOption } from '../../components/SelectMenu'

export type IssueSortMode = 'severity' | 'file' | 'category'

interface IssuesFilterBarProps {
  totalScoped: number
  shownCount: number
  severityCounts: Record<string, number>
  categoryCounts: Array<[string, number]>
  severityFilter: string
  categoryFilter: string
  fileFilter: string
  searchQuery: string
  sortBy: IssueSortMode
  groupByFile: boolean
  allSelected: boolean
  someSelected: boolean
  hasActiveFilter: boolean
  onSeverityChange: (v: string) => void
  onCategoryChange: (v: string) => void
  onFileChange: (v: string) => void
  onSearchChange: (v: string) => void
  onSortChange: (v: IssueSortMode) => void
  onToggleGroupByFile: () => void
  onToggleSelectAll: () => void
  onReset: () => void
}

const SORT_OPTIONS: SelectOption[] = [
  { value: 'severity', label: 'Severity' },
  { value: 'file', label: 'File path' },
  { value: 'category', label: 'Category' },
]

function severityPillTone(sev: string, active: boolean): string {
  if (!active) return 'text-[var(--ink-3)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)]'
  if (sev === 'critical') return 'bg-red-600/20 text-red-700 dark:text-red-300 ring-1 ring-inset ring-red-600/40'
  if (sev === 'high') return 'bg-rose-500/18 text-rose-600 dark:text-rose-300 ring-1 ring-inset ring-rose-500/35'
  if (sev === 'medium') return 'bg-amber-500/18 text-amber-700 dark:text-amber-300 ring-1 ring-inset ring-amber-500/35'
  if (sev === 'low') return 'bg-sky-500/18 text-sky-700 dark:text-sky-300 ring-1 ring-inset ring-sky-500/35'
  if (sev === 'info') return 'bg-[var(--l3)] text-[var(--ink-1)] ring-1 ring-inset ring-[var(--hairline-strong)]'
  return 'bg-indigo-600 text-white'
}

const SelectAllCheckbox: React.FC<{
  shownCount: number
  allSelected: boolean
  someSelected: boolean
  onToggle: () => void
}> = ({ shownCount, allSelected, someSelected, onToggle }) => {
  if (shownCount <= 0) return null
  const label = allSelected ? 'Clear selection' : `Select all ${shownCount} visible issues`
  return (
    <button
      type="button"
      onClick={onToggle}
      title={label}
      aria-label={label}
      className={`mr-1 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors cursor-pointer ${
        allSelected || someSelected ? 'border-indigo-500 bg-indigo-600 text-white' : 'border-[var(--hairline-strong)] hover:border-indigo-400'
      }`}
    >
      {allSelected && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
      {!allSelected && someSelected && <span className="h-0.5 w-2 rounded-full bg-white" />}
    </button>
  )
}

const SeverityFilterRow: React.FC<{
  sevList: Array<'all' | Severity>
  severityCounts: Record<string, number>
  severityFilter: string
  fileFilter: string
  shownCount: number
  allSelected: boolean
  someSelected: boolean
  hasActiveFilter: boolean
  onSeverityChange: (v: string) => void
  onFileChange: (v: string) => void
  onToggleSelectAll: () => void
  onReset: () => void
}> = (p) => (
  <div className="flex flex-wrap items-center justify-between gap-1.5">
    <div className="flex flex-wrap items-center gap-1">
      <SelectAllCheckbox shownCount={p.shownCount} allSelected={p.allSelected} someSelected={p.someSelected} onToggle={p.onToggleSelectAll} />
      {p.sevList.map((sev) => {
        const active = p.severityFilter === sev
        return (
          <button
            key={sev}
            type="button"
            onClick={() => p.onSeverityChange(sev)}
            className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11.5px] ui-label transition-colors cursor-pointer ${severityPillTone(sev, active)}`}
          >
            <span className="capitalize">{sev === 'all' ? 'All' : sev}</span>
            <span className={`tnum text-[10.5px] ${active ? 'opacity-90' : 'text-[var(--ink-3)]'}`}>{p.severityCounts[sev] || 0}</span>
          </button>
        )
      })}
      {p.fileFilter && (
        <button
          type="button"
          onClick={() => p.onFileChange('')}
          className="inline-flex h-6.5 items-center gap-1 rounded-md border border-indigo-500/35 bg-indigo-500/12 px-2 font-mono text-[11px] text-indigo-600 dark:text-indigo-300 cursor-pointer"
        >
          {splitPath(p.fileFilter).base}
          <X className="h-3 w-3" />
        </button>
      )}
      {p.hasActiveFilter && (
        <button type="button" onClick={p.onReset} className="px-1.5 text-[11px] ui-label text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer">
          Reset
        </button>
      )}
    </div>
    <span className="text-[11px] text-[var(--ink-3)] tnum">{p.shownCount} shown</span>
  </div>
)

function buildCategoryOptions(totalScoped: number, categoryCounts: Array<[string, number]>): SelectOption[] {
  return [
    { value: 'all', label: 'All categories', count: totalScoped, dotClass: 'bg-indigo-400' },
    ...categoryCounts.map(([cat, cnt]) => ({
      value: cat,
      label: humanCategory(cat),
      count: cnt,
      dotClass: categoryDotClass(cat),
    })),
  ]
}

export const IssuesFilterBar: React.FC<IssuesFilterBarProps> = (p) => {
  const categoryOptions = useMemo(() => buildCategoryOptions(p.totalScoped, p.categoryCounts), [p.totalScoped, p.categoryCounts])
  const sevList: Array<'all' | Severity> = [
    'all',
    ...((p.severityCounts.critical || 0) > 0 ? (['critical'] as const) : []),
    'high',
    'medium',
    'low',
    ...((p.severityCounts.info || 0) > 0 ? (['info'] as const) : []),
  ]

  return (
    <div className="border-b rg-divider p-3 space-y-2.5 bg-[var(--l1)]">
      <div className="flex flex-wrap items-center gap-1.5">
        <div className="relative flex-1 min-w-[155px]">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-3)]" />
          <input
            id="spa-issue-search"
            type="search"
            value={p.searchQuery}
            onChange={(e) => p.onSearchChange(e.target.value)}
            placeholder="Search issues, CWE, file… (/)"
            className="h-8 w-full rounded-lg border rg-divider bg-[var(--l0)] pl-8 pr-2.5 text-xs text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:border-indigo-500/60 focus:outline-none"
          />
        </div>
        <SelectMenu value={p.categoryFilter} options={categoryOptions} onChange={p.onCategoryChange} ariaLabel="Filter by category" minMenuWidth={240} />
        <SelectMenu value={p.sortBy} options={SORT_OPTIONS} onChange={(v) => p.onSortChange(v as IssueSortMode)} ariaLabel="Sort issues" prefix="Sort:" searchableThreshold={99} align="right" minMenuWidth={150} />
        <button
          type="button"
          onClick={p.onToggleGroupByFile}
          title={p.groupByFile ? 'Switch to flat list' : 'Group findings by file'}
          aria-pressed={p.groupByFile}
          className={`inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-xs ui-label transition-colors cursor-pointer ${
            p.groupByFile
              ? 'border-indigo-500/50 bg-indigo-500/14 text-indigo-500 dark:text-indigo-300'
              : 'rg-divider bg-[var(--l0)] text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)]'
          }`}
        >
          <FolderTree className="h-3.5 w-3.5" />
          <span className="hidden @xl/list:inline">Group</span>
        </button>
      </div>

      <SeverityFilterRow
        sevList={sevList}
        severityCounts={p.severityCounts}
        severityFilter={p.severityFilter}
        fileFilter={p.fileFilter}
        shownCount={p.shownCount}
        allSelected={p.allSelected}
        someSelected={p.someSelected}
        hasActiveFilter={p.hasActiveFilter}
        onSeverityChange={p.onSeverityChange}
        onFileChange={p.onFileChange}
        onToggleSelectAll={p.onToggleSelectAll}
        onReset={p.onReset}
      />
    </div>
  )
}
