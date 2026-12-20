import React from 'react'
import { Archive, Clock, Sparkles, ThumbsDown, X } from 'lucide-react'
import type { Finding } from '../../types'
import { buildAiFixPrompt } from '../../lib/format'

interface BatchTriageBarProps {
  selectedItems: Finding[]
  onTriageAction: (
    action: 'baseline' | 'snooze' | 'not_useful',
    items: Finding[],
    opts?: { reason?: string; days?: number }
  ) => Promise<void>
  onClear: () => void
  onToast: (msg: string) => void
}

type BatchActionKind = 'baseline' | 'snooze' | 'not_useful'

const BATCH_ACTIONS: ReadonlyArray<{
  action: BatchActionKind
  label: string
  Icon: typeof Archive
  opts: { reason?: string; days?: number }
}> = [
  { action: 'baseline', label: 'Baseline', Icon: Archive, opts: { reason: 'Batch baseline' } },
  { action: 'snooze', label: 'Snooze 30d', Icon: Clock, opts: { days: 30, reason: 'Batch snooze 30d' } },
  { action: 'not_useful', label: 'Mute', Icon: ThumbsDown, opts: { reason: 'Batch false positive' } },
]

function copyBatchPrompt(items: Finding[], onToast: (msg: string) => void) {
  const batchPrompt = items.map((it) => buildAiFixPrompt(it)).join('\n\n---\n\n')
  navigator.clipboard?.writeText(batchPrompt).catch(() => {})
  onToast(`Copied AI prompt for ${items.length} issues`)
}

export const BatchTriageBar: React.FC<BatchTriageBarProps> = ({
  selectedItems,
  onTriageAction,
  onClear,
  onToast,
}) => {
  if (selectedItems.length === 0) return null

  const runBatch = async (action: BatchActionKind, opts: { reason?: string; days?: number }) => {
    await onTriageAction(action, selectedItems, opts)
    onClear()
  }

  return (
    <div className="border-t border-[var(--hairline-strong)] bg-[var(--l2)] px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--ink-1)] animate-fade-up">
      <span className="ui-strong tnum shrink-0">{selectedItems.length} selected</span>
      <div className="flex flex-wrap items-center gap-1">
        {BATCH_ACTIONS.map(({ action, label, Icon, opts }) => (
          <button
            key={action}
            type="button"
            onClick={() => runBatch(action, opts)}
            className="inline-flex h-7 items-center gap-1 rounded-md border rg-divider bg-[var(--l1)] px-2 text-[11px] ui-label text-[var(--ink-2)] hover:text-[var(--ink-1)] cursor-pointer"
          >
            <Icon className="h-3 w-3" />
            {label}
          </button>
        ))}
        <button
          type="button"
          onClick={() => copyBatchPrompt(selectedItems, onToast)}
          className="inline-flex h-7 items-center gap-1 rounded-md bg-indigo-600 px-2.5 text-[11px] font-semibold text-white hover:bg-indigo-500 cursor-pointer"
        >
          <Sparkles className="h-3 w-3" />
          Copy Prompt
        </button>
        <button
          type="button"
          onClick={onClear}
          className="inline-flex h-7 w-7 items-center justify-center rounded-md text-[var(--ink-3)] hover:bg-[var(--l1)] hover:text-[var(--ink-1)] cursor-pointer"
          aria-label="Clear selection"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  )
}
