import React, { useMemo } from 'react'
import { AlertCircle, AlertTriangle, Check, ChevronRight, Info } from 'lucide-react'
import type { Finding } from '../../types'
import { categoryDotClass, parseFinding } from '../../lib/format'

interface IssueRowProps {
  finding: Finding
  index: number
  total: number
  isActive: boolean
  isChecked: boolean
  showChevron: boolean
  hideFilePath?: boolean
  virtualStart?: number
  measureRef?: (el: HTMLDivElement | null) => void
  onSelect: (index: number) => void
  onToggleCheck: (index: number, shiftKey: boolean) => void
}

const SEVERITY_META: Record<Finding['severity'], { Icon: typeof Info; color: string }> = {
  critical: { Icon: AlertCircle, color: 'text-red-600 dark:text-red-400' },
  high: { Icon: AlertCircle, color: 'text-rose-500' },
  medium: { Icon: AlertTriangle, color: 'text-amber-500' },
  low: { Icon: Info, color: 'text-sky-500' },
  info: { Icon: Info, color: 'text-[var(--ink-3)]' },
}

const IssueCheckButton: React.FC<{
  title: string
  index: number
  isChecked: boolean
  onToggleCheck: (index: number, shiftKey: boolean) => void
}> = ({ title, index, isChecked, onToggleCheck }) => (
  <button
    type="button"
    onClick={(e) => {
      e.stopPropagation()
      onToggleCheck(index, e.shiftKey)
    }}
    aria-label={`Select ${title}`}
    className={`mt-0.5 @3xl/list:mt-0 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors cursor-pointer ${
      isChecked
        ? 'border-indigo-500 bg-indigo-600 text-white'
        : 'border-[var(--hairline-strong)] opacity-45 group-hover:opacity-100'
    }`}
  >
    {isChecked && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
  </button>
)

const IssueMetaPills: React.FC<{
  locText: string
  category: string
  categoryLabel: string
  cwe?: string | null
  fixPill?: string | null
}> = ({ locText, category, categoryLabel, cwe, fixPill }) => (
  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--ink-3)] shrink-0">
    <span className="font-mono truncate max-w-[200px] text-[var(--ink-2)]">{locText}</span>
    <span className="inline-flex items-center gap-1 rounded bg-[var(--l2)] px-1.5 py-0.5 text-[10px] text-[var(--ink-2)]">
      <span className={`h-1.5 w-1.5 rounded-full ${categoryDotClass(category)}`} />
      {categoryLabel}
    </span>
    {cwe && (
      <span className="rounded bg-violet-500/14 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-violet-600 dark:text-violet-300">
        {cwe}
      </span>
    )}
    {fixPill && (
      <span className="rounded border border-emerald-500/25 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-700 dark:text-emerald-300">
        {fixPill}
      </span>
    )}
  </div>
)

export const IssueRow = React.memo<IssueRowProps>(function IssueRow({
  finding,
  index,
  total,
  isActive,
  isChecked,
  showChevron,
  hideFilePath = false,
  virtualStart,
  measureRef,
  onSelect,
  onToggleCheck,
}) {
  const parsed = useMemo(() => parseFinding(finding), [finding])
  const { Icon, color } = SEVERITY_META[finding.severity] || SEVERITY_META.info
  const locText = hideFilePath ? (finding.line > 0 ? `L${finding.line}` : 'file') : parsed.location
  const posStyle = useMemo<React.CSSProperties | undefined>(
    () => (virtualStart !== undefined ? { position: 'absolute', top: 0, left: 0, width: '100%', transform: `translateY(${virtualStart}px)` } : undefined),
    [virtualStart]
  )

  return (
    <div
      data-index={index}
      ref={measureRef}
      role="option"
      aria-selected={isActive}
      aria-setsize={total}
      aria-posinset={index + 1}
      style={posStyle}
      onClick={() => onSelect(index)}
      className={`group flex items-start @3xl/list:items-center justify-between gap-2.5 border-b rg-divider px-3 py-2.5 transition-colors cursor-pointer ${
        isActive ? 'bg-indigo-500/12' : 'hover:bg-[var(--l2)]/70'
      }`}
    >
      <div className="flex items-start @3xl/list:items-center gap-2.5 min-w-0 flex-1">
        <IssueCheckButton title={parsed.title} index={index} isChecked={isChecked} onToggleCheck={onToggleCheck} />
        <Icon className={`mt-0.5 @3xl/list:mt-0 h-4 w-4 shrink-0 ${color}`} />
        <div className="min-w-0 flex-1 flex flex-col @3xl/list:flex-row @3xl/list:items-center @3xl/list:justify-between gap-1 @3xl/list:gap-4">
          <div className="line-clamp-2 @3xl/list:line-clamp-1 text-[13px] leading-snug ui-label text-[var(--ink-1)]">
            {parsed.title}
          </div>
          <IssueMetaPills locText={locText} category={finding.category} categoryLabel={parsed.categoryLabel} cwe={finding.cwe} fixPill={parsed.fixPill} />
        </div>
      </div>
      {showChevron && <ChevronRight className="h-4 w-4 shrink-0 text-[var(--ink-3)] mt-0.5" />}
    </div>
  )
})
