import React from 'react'

export const SnoozeInlineForm: React.FC<{
  days: number
  reason: string
  onDaysChange: (d: number) => void
  onReasonChange: (r: string) => void
  onCancel: () => void
  onConfirm: () => void
}> = ({ days, reason, onDaysChange, onReasonChange, onCancel, onConfirm }) => (
  <div className="rounded-xl border border-amber-500/30 bg-amber-500/8 p-3.5 space-y-2.5 animate-fade-up">
    <div className="text-xs ui-strong text-amber-600 dark:text-amber-300">Snooze Finding</div>
    <div className="flex flex-wrap gap-1.5">
      {[7, 30, 90].map((d) => (
        <button
          key={d}
          type="button"
          onClick={() => onDaysChange(d)}
          className={`rounded-lg border px-2.5 py-1 text-xs ui-label cursor-pointer ${
            days === d ? 'border-amber-500 bg-amber-500/20 text-amber-600 dark:text-amber-200' : 'rg-divider text-[var(--ink-2)]'
          }`}
        >
          {d} days
        </button>
      ))}
    </div>
    <input
      type="text"
      value={reason}
      onChange={(e) => onReasonChange(e.target.value)}
      placeholder="Short rationale (e.g., scheduled for Q2 refactor)…"
      className="w-full rounded-lg border rg-divider bg-[var(--l0)] px-2.5 py-1.5 text-xs text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:border-amber-500/60 focus:outline-none"
    />
    <div className="flex justify-end gap-2">
      <button type="button" onClick={onCancel} className="px-2.5 py-1 text-xs text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer">
        Cancel
      </button>
      <button type="button" onClick={onConfirm} className="rounded-lg bg-amber-600 px-3 py-1 text-xs font-semibold text-white hover:bg-amber-500 cursor-pointer">
        Confirm Snooze
      </button>
    </div>
  </div>
)

export const NotUsefulInlineForm: React.FC<{
  reason: string
  onReasonChange: (r: string) => void
  onCancel: () => void
  onConfirm: () => void
}> = ({ reason, onReasonChange, onCancel, onConfirm }) => (
  <div className="rounded-xl border border-[var(--hairline-strong)] bg-[var(--l2)] p-3.5 space-y-2.5 animate-fade-up">
    <div className="text-xs ui-strong text-[var(--ink-1)]">Mark &ldquo;Not Useful&rdquo; (Tricorder FP Telemetry)</div>
    <div className="flex flex-wrap gap-1.5">
      {['False positive', 'Test fixture', 'Unclear guidance'].map((tag) => (
        <button
          key={tag}
          type="button"
          onClick={() => onReasonChange(tag)}
          className={`rounded-lg border px-2.5 py-1 text-xs cursor-pointer ${
            reason === tag ? 'border-indigo-500/50 bg-indigo-500/15 text-indigo-400' : 'rg-divider bg-[var(--l1)] text-[var(--ink-2)]'
          }`}
        >
          {tag}
        </button>
      ))}
    </div>
    <div className="flex justify-end gap-2">
      <button type="button" onClick={onCancel} className="px-2.5 py-1 text-xs text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer">
        Cancel
      </button>
      <button type="button" onClick={onConfirm} className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-500 cursor-pointer">
        Dismiss &amp; Log Telemetry
      </button>
    </div>
  </div>
)
