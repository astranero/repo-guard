import React, { useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, FileCode2, Sparkles } from 'lucide-react'
import type { Finding } from '../../types'
import { buildAiFixPrompt, splitPath } from '../../lib/format'
import { IssueRow } from './IssueRow'

interface FileGroup {
  file: string
  items: Array<{ finding: Finding; index: number }>
  high: number
  medium: number
}

interface GroupedIssuesListProps {
  findings: Finding[]
  activeIdx: number
  isWideDesktop: boolean
  drillInOpen: boolean
  selectedSet: Set<string>
  keyFor: (f: Finding, idx: number) => string
  onSelectRow: (idx: number) => void
  onToggleCheck: (idx: number, shiftKey: boolean) => void
  onToast: (msg: string) => void
}

function buildFileGroups(findings: Finding[]): FileGroup[] {
  const map = new Map<string, FileGroup>()
  findings.forEach((f, idx) => {
    const fp = f.file || '(project)'
    const grp = map.get(fp) || { file: fp, items: [], high: 0, medium: 0 }
    grp.items.push({ finding: f, index: idx })
    if (f.severity === 'critical' || f.severity === 'high') grp.high += 1
    else if (f.severity === 'medium') grp.medium += 1
    map.set(fp, grp)
  })
  return Array.from(map.values())
}

const FileGroupHeader: React.FC<{
  group: FileGroup
  isClosed: boolean
  onToggle: () => void
  onToast: (msg: string) => void
}> = ({ group: grp, isClosed, onToggle, onToast }) => {
  const { base, dir } = splitPath(grp.file)
  const copyGroupPrompt = () => {
    const prompt = grp.items.map((x) => buildAiFixPrompt(x.finding)).join('\n\n---\n\n')
    navigator.clipboard?.writeText(prompt).catch(() => {})
    onToast(`Copied AI fix prompt for ${base} (${grp.items.length} issues)`)
  }
  return (
    <div className="sticky top-0 z-10 flex items-center justify-between gap-2 bg-[var(--l2)]/95 backdrop-blur-sm px-3 py-2 border-b rg-divider">
      <button type="button" onClick={onToggle} className="flex items-center gap-2 min-w-0 flex-1 text-left cursor-pointer">
        {isClosed ? <ChevronRight className="h-3.5 w-3.5 shrink-0 text-[var(--ink-3)]" /> : <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[var(--ink-3)]" />}
        <FileCode2 className="h-3.5 w-3.5 shrink-0 text-indigo-400" />
        <span className="truncate font-mono text-xs ui-strong text-[var(--ink-1)]">{base}</span>
        {dir && <span className="truncate font-mono text-[11px] text-[var(--ink-3)]">{dir}</span>}
      </button>

      <div className="flex items-center gap-1.5 shrink-0">
        {grp.high > 0 && (
          <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-rose-500 tnum">
            {grp.high} high
          </span>
        )}
        {grp.medium > 0 && (
          <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-500 tnum">
            {grp.medium} med
          </span>
        )}
        <span className="rounded bg-[var(--l0)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--ink-3)] tnum">
          {grp.items.length}
        </span>
        <button
          type="button"
          onClick={copyGroupPrompt}
          title={`Copy AI fix prompt for all ${grp.items.length} issues in ${base}`}
          className="inline-flex h-6 items-center gap-1 rounded-md border rg-divider bg-[var(--l1)] px-1.5 text-[10.5px] text-[var(--ink-2)] hover:text-indigo-400 cursor-pointer"
        >
          <Sparkles className="h-3 w-3" />
        </button>
      </div>
    </div>
  )
}

export const GroupedIssuesList: React.FC<GroupedIssuesListProps> = ({
  findings,
  activeIdx,
  isWideDesktop,
  drillInOpen,
  selectedSet,
  keyFor,
  onSelectRow,
  onToggleCheck,
  onToast,
}) => {
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set())
  const groups = useMemo(() => buildFileGroups(findings), [findings])

  const toggleGroup = (file: string) => {
    setCollapsed((prev) => {
      const next = new Set(prev)
      if (next.has(file)) next.delete(file)
      else next.add(file)
      return next
    })
  }

  return (
    <div>
      {groups.map((grp) => {
        const isClosed = collapsed.has(grp.file)
        return (
          <div key={grp.file} className="border-b rg-divider">
            <FileGroupHeader group={grp} isClosed={isClosed} onToggle={() => toggleGroup(grp.file)} onToast={onToast} />
            {!isClosed &&
              grp.items.map(({ finding, index }) => (
                <IssueRow
                  key={keyFor(finding, index)}
                  finding={finding}
                  index={index}
                  total={findings.length}
                  isActive={index === activeIdx && (isWideDesktop || drillInOpen)}
                  isChecked={selectedSet.has(keyFor(finding, index))}
                  showChevron={!isWideDesktop}
                  hideFilePath
                  onSelect={onSelectRow}
                  onToggleCheck={onToggleCheck}
                />
              ))}
          </div>
        )
      })}
    </div>
  )
}
