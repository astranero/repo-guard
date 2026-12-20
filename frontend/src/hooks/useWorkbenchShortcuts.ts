import { useEffect, useRef } from 'react'
import type { EditorScheme, Finding, ScopeMode, ShortcutMode, SpaReport, TabId } from '../types'
import { buildAiFixPrompt, buildEditorUrl } from '../lib/format'

const CHORD_TABS: Record<string, TabId> = {
  w: 'portfolio',
  o: 'overview',
  i: 'issues',
  c: 'codebase',
  s: 'security',
  p: 'packages',
}

export interface ShortcutConfig {
  overlayOpen: boolean
  focusMode: boolean
  drillInOpen: boolean
  shortcutMode: ShortcutMode
  activeTab: TabId
  report: SpaReport | null
  isWideDesktop: boolean
  selectedIssueIdx: number
  editorScheme: EditorScheme
  filteredRef: React.MutableRefObject<Finding[]>
  onTogglePalette: () => void
  onOpenShortcuts: () => void
  onExitFocus: () => void
  onCloseDrillIn: () => void
  onSetTab: (t: TabId) => void
  onToggleRail: () => void
  onToggleFocus: () => void
  onToggleScope: (fn: (s: ScopeMode) => ScopeMode) => void
  onRescan: () => void
  onSetIssueIdx: (fn: (i: number) => number) => void
  onOpenDrillIn: () => void
  onBaseline: (f: Finding) => void
  onToast: (msg: string) => void
}

function isEditableTarget(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null
  const tag = el?.tagName?.toLowerCase()
  return tag === 'input' || tag === 'textarea' || tag === 'select' || Boolean(el?.isContentEditable)
}

function isShortcutBlocked(e: KeyboardEvent, mode: ShortcutMode): boolean {
  if (mode === 'off') return true
  if (mode === 'alt') return !e.altKey
  return e.metaKey || e.ctrlKey || e.altKey
}

function clampIssueIdx(i: number, len: number): number {
  return Math.min(len - 1, Math.max(0, i))
}

function handleQueueNav(e: KeyboardEvent, k: string, len: number, c: ShortcutConfig): boolean {
  if (k === 'j') {
    e.preventDefault()
    c.onSetIssueIdx((i) => Math.min(len - 1, clampIssueIdx(i, len) + 1))
    return true
  }
  if (k === 'k') {
    e.preventDefault()
    c.onSetIssueIdx((i) => Math.max(0, clampIssueIdx(i, len) - 1))
    return true
  }
  if (e.key === 'Enter' && !c.isWideDesktop) {
    e.preventDefault()
    c.onOpenDrillIn()
    return true
  }
  return false
}

function handleQueueAction(k: string, cur: Finding, c: ShortcutConfig): boolean {
  if (k === 'c') {
    navigator.clipboard?.writeText(buildAiFixPrompt(cur)).catch(() => {})
    c.onToast('Copied AI fix prompt')
    return true
  }
  if (k === 'o' && c.report) {
    window.location.href = buildEditorUrl(c.editorScheme, c.report.project_path, cur.file, cur.line)
    c.onToast(`Opening in ${c.editorScheme}…`)
    return true
  }
  if (k === 'e') {
    c.onBaseline(cur)
    return true
  }
  return false
}

function handleGlobalShortcut(e: KeyboardEvent, k: string, c: ShortcutConfig): boolean {
  if (k === '[') { e.preventDefault(); c.onToggleRail(); return true }
  if (k === 'z' && c.activeTab === 'issues') { e.preventDefault(); c.onToggleFocus(); return true }
  if (k === 'd' && c.report?.git_diff?.available) { e.preventDefault(); c.onToggleScope((s) => (s === 'branch' ? 'full' : 'branch')); return true }
  if (k === 'r') { e.preventDefault(); c.onRescan(); return true }
  if (k === '/') {
    e.preventDefault()
    c.onSetTab('issues')
    window.setTimeout(() => document.getElementById('spa-issue-search')?.focus(), 40)
    return true
  }
  return false
}

function dispatchSingleKey(
  e: KeyboardEvent,
  c: ShortcutConfig,
  chordRef: React.MutableRefObject<{ key: string; ts: number } | null>
): void {
  const k = e.key.toLowerCase()
  const now = Date.now()
  if (chordRef.current?.key === 'g' && now - chordRef.current.ts < 550) {
    chordRef.current = null
    if (CHORD_TABS[k]) { e.preventDefault(); c.onSetTab(CHORD_TABS[k]) }
    return
  }
  if (k === 'g') {
    chordRef.current = { key: 'g', ts: now }
    return
  }
  if (handleGlobalShortcut(e, k, c)) return
  const list = c.filteredRef.current
  if (c.activeTab !== 'issues' || list.length === 0) return
  if (handleQueueNav(e, k, list.length, c)) return
  const cur = list[clampIssueIdx(c.selectedIssueIdx, list.length)]
  if (cur) handleQueueAction(k, cur, c)
}

function handleKeydownEvent(
  e: KeyboardEvent,
  c: ShortcutConfig,
  chordRef: React.MutableRefObject<{ key: string; ts: number } | null>
): void {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    c.onTogglePalette()
    return
  }
  if (isEditableTarget(e.target) || c.overlayOpen) return
  if (e.key === 'Escape') {
    if (c.focusMode) c.onExitFocus()
    else if (c.drillInOpen) c.onCloseDrillIn()
    return
  }
  if (e.key === '?') {
    e.preventDefault()
    c.onOpenShortcuts()
    return
  }
  if (!isShortcutBlocked(e, c.shortcutMode)) dispatchSingleKey(e, c, chordRef)
}

export function useWorkbenchShortcuts(cfg: ShortcutConfig): void {
  const chordPrefix = useRef<{ key: string; ts: number } | null>(null)
  const cfgRef = useRef(cfg)
  cfgRef.current = cfg

  useEffect(() => {
    const listener = (e: KeyboardEvent) => handleKeydownEvent(e, cfgRef.current, chordPrefix)
    window.addEventListener('keydown', listener)
    return () => window.removeEventListener('keydown', listener)
  }, [])
}
