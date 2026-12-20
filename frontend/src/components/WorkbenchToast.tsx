import React from 'react'
import { CheckCircle2, Undo2, X } from 'lucide-react'

export interface UndoState {
  label: string
  undo: () => Promise<void>
}

export interface ToastState {
  msg: string
  undo?: UndoState
}

export const WorkbenchToast: React.FC<{ toast: ToastState | null; onDismiss: () => void }> = ({ toast, onDismiss }) => {
  if (!toast) return null
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 inline-flex items-center gap-2.5 rounded-xl border border-[var(--hairline-strong)] bg-[var(--l2)]/95 backdrop-blur-md px-3.5 py-2 text-xs ui-label text-[var(--ink-1)] shadow-2xl shadow-black/45 animate-fade-up"
    >
      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0" />
      <span>{toast.msg}</span>
      {toast.undo && (
        <button
          type="button"
          onClick={async () => {
            const fn = toast.undo!.undo
            onDismiss()
            await fn()
          }}
          className="ml-1 inline-flex items-center gap-1 rounded-md border border-[var(--hairline-strong)] bg-[var(--l1)] px-2 py-0.5 text-[11px] font-semibold text-indigo-400 hover:bg-[var(--l0)] cursor-pointer"
        >
          <Undo2 className="h-3 w-3" />
          {toast.undo.label}
        </button>
      )}
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="ml-0.5 inline-flex h-5 w-5 items-center justify-center rounded text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer"
      >
        <X className="h-3 w-3" />
      </button>
    </div>
  )
}
