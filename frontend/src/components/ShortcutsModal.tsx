import React, { useEffect } from 'react'
import { Keyboard, Laptop, ShieldCheck, X } from 'lucide-react'
import type { EditorScheme, ShortcutMode } from '../types'

interface ShortcutsModalProps {
  open: boolean
  shortcutMode: ShortcutMode
  editorScheme: EditorScheme
  onShortcutModeChange: (m: ShortcutMode) => void
  onEditorSchemeChange: (e: EditorScheme) => void
  onClose: () => void
}

const SHORTCUT_GROUPS: Array<{ title: string; items: Array<[string, string]> }> = [
  {
    title: 'Global Navigation',
    items: [
      ['⌘K', 'Universal Command Palette & Project Switcher'],
      ['g w', 'Go to Workspace Portfolio'],
      ['g o / g i', 'Go to Overview / Triage Queue'],
      ['g c / g s / g p', 'Go to System Map / Security / Supply Chain'],
      ['d', 'Toggle Branch Diff ↔ Full Repo scope'],
      ['r', 'Trigger live streaming SSE re-scan'],
      ['[ / z', 'Collapse Left Rail / Toggle Full-Screen Focus Mode'],
      ['?', 'Open this Shortcuts & Accessibility panel'],
    ],
  },
  {
    title: 'Queue & Closed-Loop Triage',
    items: [
      ['j / k', 'Step to next / previous finding (live-syncs inspector)'],
      ['Enter / Esc', 'Inspect finding (740px drill-in) / Return to queue'],
      ['x / Shift+Click', 'Toggle selection / Range multi-select'],
      ['⌘A', 'Select all filtered findings (when queue focused)'],
      ['e', 'Add active finding to .repo-guard-baseline.json'],
      ['o / c', 'Open file:line in local IDE / Copy AI Fix Prompt'],
    ],
  },
]

const EDITORS: Array<{ id: EditorScheme; label: string }> = [
  { id: 'cursor', label: 'Cursor' },
  { id: 'vscode', label: 'VS Code' },
  { id: 'zed', label: 'Zed' },
  { id: 'windsurf', label: 'Windsurf' },
  { id: 'pycharm', label: 'PyCharm' },
  { id: 'webstorm', label: 'WebStorm' },
]

const MODES: Array<[ShortcutMode, string]> = [
  ['enabled', 'Enabled (Default)'],
  ['alt', 'Require Alt / ⌥'],
  ['off', 'Disabled'],
]

const ShortcutModeCard: React.FC<{
  shortcutMode: ShortcutMode
  onShortcutModeChange: (m: ShortcutMode) => void
}> = ({ shortcutMode, onShortcutModeChange }) => (
  <div className="rg-surface-alt rounded-xl p-3.5 space-y-2.5">
    <div className="flex items-center gap-2 ui-strong text-[var(--ink-1)]">
      <ShieldCheck className="h-4 w-4 text-emerald-500" />
      Single-Key Shortcuts (WCAG 2.1.4 Accessibility)
    </div>
    <p className="text-[11.5px] text-[var(--ink-3)]">
      Disable or require Alt/⌥ for single-character keys (j, k, d, e, r, g-chords) when using assistive input.
    </p>
    <div className="inline-flex rounded-lg border rg-divider bg-[var(--l0)] p-0.5">
      {MODES.map(([id, lbl]) => (
        <button
          key={id}
          type="button"
          onClick={() => onShortcutModeChange(id)}
          className={`rounded-md px-2.5 py-1 text-[11.5px] ui-label cursor-pointer ${
            shortcutMode === id ? 'bg-indigo-600 text-white' : 'text-[var(--ink-2)] hover:text-[var(--ink-1)]'
          }`}
        >
          {lbl}
        </button>
      ))}
    </div>
  </div>
)

const EditorSchemeCard: React.FC<{
  editorScheme: EditorScheme
  onEditorSchemeChange: (e: EditorScheme) => void
}> = ({ editorScheme, onEditorSchemeChange }) => (
  <div className="rg-surface-alt rounded-xl p-3.5 space-y-2">
    <div className="flex items-center gap-2 ui-strong text-[var(--ink-1)]">
      <Laptop className="h-4 w-4 text-indigo-400" />
      Local IDE Deep-Link Target
    </div>
    <div className="flex flex-wrap gap-1.5">
      {EDITORS.map((ed) => (
        <button
          key={ed.id}
          type="button"
          onClick={() => onEditorSchemeChange(ed.id)}
          className={`rounded-lg border px-2.5 py-1 text-[11.5px] ui-label cursor-pointer ${
            editorScheme === ed.id
              ? 'border-indigo-500 bg-indigo-500/15 text-indigo-400'
              : 'rg-divider bg-[var(--l1)] text-[var(--ink-2)] hover:text-[var(--ink-1)]'
          }`}
        >
          {ed.label}
        </button>
      ))}
    </div>
  </div>
)

const ShortcutGroupsGrid: React.FC = () => (
  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
    {SHORTCUT_GROUPS.map((grp) => (
      <div key={grp.title}>
        <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)] mb-2">{grp.title}</h3>
        <div className="divide-y rg-divider">
          {grp.items.map(([key, desc]) => (
            <div key={key} className="flex items-center justify-between gap-3 py-1.5">
              <span className="text-[var(--ink-2)]">{desc}</span>
              <kbd className="shrink-0 rounded border rg-divider bg-[var(--l2)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--ink-1)]">
                {key}
              </kbd>
            </div>
          ))}
        </div>
      </div>
    ))}
  </div>
)

const PreferencesBody: React.FC<{
  shortcutMode: ShortcutMode
  editorScheme: EditorScheme
  onShortcutModeChange: (m: ShortcutMode) => void
  onEditorSchemeChange: (e: EditorScheme) => void
}> = ({ shortcutMode, editorScheme, onShortcutModeChange, onEditorSchemeChange }) => (
  <div className="overflow-y-auto p-5 space-y-5 text-xs">
    <ShortcutModeCard shortcutMode={shortcutMode} onShortcutModeChange={onShortcutModeChange} />
    <EditorSchemeCard editorScheme={editorScheme} onEditorSchemeChange={onEditorSchemeChange} />
    <ShortcutGroupsGrid />
  </div>
)

export const ShortcutsModal: React.FC<ShortcutsModalProps> = ({
  open,
  shortcutMode,
  editorScheme,
  onShortcutModeChange,
  onEditorSchemeChange,
  onClose,
}) => {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null
  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm px-4 pt-10 pb-8"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      role="dialog"
      aria-modal="true"
      aria-label="Keyboard shortcuts and accessibility preferences"
    >
      <div className="w-full max-w-[580px] max-h-[85vh] flex flex-col overflow-hidden rounded-2xl border border-[var(--hairline-strong)] bg-[var(--l1)] shadow-2xl animate-fade-up">
        <div className="flex items-center justify-between border-b rg-divider px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <Keyboard className="h-4 w-4 text-indigo-400" />
            <h2 className="text-sm ui-strong text-[var(--ink-1)]">Keyboard Shortcuts &amp; Preferences</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Close shortcuts dialog" className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer">
            <X className="h-4 w-4" />
          </button>
        </div>
        <PreferencesBody
          shortcutMode={shortcutMode}
          editorScheme={editorScheme}
          onShortcutModeChange={onShortcutModeChange}
          onEditorSchemeChange={onEditorSchemeChange}
        />
      </div>
    </div>
  )
}
