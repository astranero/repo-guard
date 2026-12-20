import React, { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowRight, Check, Loader2, Search, X } from 'lucide-react'
import type { Finding, ProjectSummary } from '../types'
import { PaletteActionsSection, PaletteFindingsAndFiles, PaletteReposSection, type PaletteAction } from './palette/PaletteSections'

export type { PaletteAction }

interface CommandPaletteProps {
  open: boolean
  workspace: string
  projects: ProjectSummary[]
  findings: Finding[]
  actions: PaletteAction[]
  scanningPath: string | null
  error: string | null
  onClose: () => void
  onAnalyze: (path: string, opts: { include_sca: boolean; include_ai_guard: boolean; scan_history: boolean }) => void
  onJumpFinding: (f: Finding) => void
  onJumpFile: (file: string) => void
}

function parsePaletteQuery(raw: string) {
  const trimmed = raw.trim()
  const prefix = trimmed[0] || ''
  const hasPrefix = ['>', '@', '#', '/'].includes(prefix)
  const cleanQ = (hasPrefix ? trimmed.slice(1) : trimmed).trim().toLowerCase()
  const looksLikePath =
    (trimmed.includes('/') && !trimmed.startsWith('/ ')) || trimmed.startsWith('~') || trimmed.startsWith('./') || trimmed.startsWith('../')
  return { trimmed, prefix, cleanQ, looksLikePath }
}

function matchPaletteActions(actions: PaletteAction[], prefix: string, cleanQ: string, looksLikePath: boolean): PaletteAction[] {
  if (looksLikePath || prefix === '@' || prefix === '#') return []
  if (!cleanQ && prefix !== '>') return actions.slice(0, 4)
  return actions.filter((a) => a.label.toLowerCase().includes(cleanQ)).slice(0, 6)
}

function matchPaletteRepos(projects: ProjectSummary[], prefix: string, cleanQ: string, looksLikePath: boolean) {
  if (prefix === '>' || prefix === '@' || prefix === '#') return { codeRepos: [], otherFolders: [] }
  const scope = projects.filter((p) => !cleanQ || looksLikePath || `${p.name} ${p.tags.join(' ')} ${p.path}`.toLowerCase().includes(cleanQ))
  return {
    codeRepos: scope.filter((p) => p.has_code_markers || p.scanned),
    otherFolders: scope.filter((p) => !p.has_code_markers && !p.scanned),
  }
}

function matchFindings(findings: Finding[], prefix: string, cleanQ: string, looksLikePath: boolean): Finding[] {
  if ((!cleanQ && prefix !== '#') || prefix === '>' || prefix === '@' || looksLikePath) return []
  return findings.filter((f) => `${f.message} ${f.file} ${f.cwe || ''} ${f.rule_id || ''}`.toLowerCase().includes(cleanQ)).slice(0, 5)
}

function matchFiles(findings: Finding[], prefix: string, cleanQ: string, looksLikePath: boolean): string[] {
  if ((!cleanQ && prefix !== '@') || prefix === '>' || prefix === '#' || looksLikePath) return []
  return Array.from(new Set(findings.map((f) => f.file))).filter((fp) => fp.toLowerCase().includes(cleanQ)).slice(0, 5)
}

function submitPaletteQuery(
  view: { trimmed: string; prefix: string; looksLikePath: boolean; matchedActions: PaletteAction[]; codeRepos: ProjectSummary[] },
  opts: { include_sca: boolean; include_ai_guard: boolean; scan_history: boolean },
  onAnalyze: CommandPaletteProps['onAnalyze'],
  onClose: () => void
) {
  if (view.looksLikePath && view.trimmed) { onAnalyze(view.trimmed, opts); return }
  if (view.matchedActions.length === 1 && view.prefix === '>') { view.matchedActions[0].run(); onClose(); return }
  if (view.codeRepos.length === 1) { onAnalyze(view.codeRepos[0].path, opts); return }
  if (view.trimmed) onAnalyze(view.trimmed, opts)
}

const PaletteSearchHeader: React.FC<{
  inputRef: React.RefObject<HTMLInputElement | null>
  query: string
  looksLikePath: boolean
  busy: boolean
  onQueryChange: (v: string) => void
  onSubmit: (e: React.FormEvent) => void
  onClose: () => void
}> = ({ inputRef, query, looksLikePath, busy, onQueryChange, onSubmit, onClose }) => (
  <form onSubmit={onSubmit} className="flex items-center gap-2.5 border-b rg-divider px-4 py-3">
    <Search className="h-4 w-4 shrink-0 text-[var(--ink-3)]" />
    <input
      ref={inputRef}
      type="text"
      value={query}
      onChange={(e) => onQueryChange(e.target.value)}
      placeholder="Search actions (>), files (@), findings (#), repos, or paste path…"
      className="flex-1 bg-transparent text-sm text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:outline-none"
    />
    {looksLikePath && (
      <button type="submit" disabled={busy} className="inline-flex h-7 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 text-xs font-semibold text-white hover:bg-indigo-500 cursor-pointer">
        Analyze <ArrowRight className="h-3 w-3" />
      </button>
    )}
    <button type="button" onClick={onClose} disabled={busy} aria-label="Close command palette" className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer">
      <X className="h-4 w-4" />
    </button>
  </form>
)

const PaletteStatusBanners: React.FC<{ scanningPath: string | null; error: string | null }> = ({ scanningPath, error }) => (
  <>
    {scanningPath && (
      <div className="flex items-center gap-2 border-b border-indigo-500/20 bg-indigo-500/10 px-4 py-2 text-xs text-indigo-400">
        <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" />
        <span className="truncate">Streaming live analysis for {scanningPath.split('/').pop()}…</span>
      </div>
    )}
    {error && !scanningPath && (
      <div className="border-b border-rose-500/25 bg-rose-500/10 px-4 py-2 text-xs text-rose-400">{error}</div>
    )}
  </>
)

const ScanOptionsStrip: React.FC<{
  includeSca: boolean
  includeAiGuard: boolean
  scanHistory: boolean
  onToggleSca: () => void
  onToggleAi: () => void
  onToggleHist: () => void
}> = ({ includeSca, includeAiGuard, scanHistory, onToggleSca, onToggleAi, onToggleHist }) => (
  <div className="flex flex-wrap items-center gap-1.5 border-b rg-divider bg-[var(--l0)]/70 px-4 py-2">
    {[
      { label: 'Live CVEs (OSV & KEV)', checked: includeSca, toggle: onToggleSca },
      { label: 'AI & MCP Guard', checked: includeAiGuard, toggle: onToggleAi },
      { label: 'Git Secret History', checked: scanHistory, toggle: onToggleHist },
    ].map((opt) => (
      <button
        key={opt.label}
        type="button"
        onClick={opt.toggle}
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] ui-label cursor-pointer ${
          opt.checked ? 'border-indigo-500/40 bg-indigo-500/12 text-indigo-500 dark:text-indigo-300' : 'rg-divider text-[var(--ink-3)]'
        }`}
      >
        <span className={`inline-flex h-3 w-3 items-center justify-center rounded-full ${opt.checked ? 'bg-indigo-500 text-white' : 'border border-[var(--hairline-strong)]'}`}>
          {opt.checked && <Check className="h-2 w-2" strokeWidth={3} />}
        </span>
        {opt.label}
      </button>
    ))}
  </div>
)

function usePaletteEscape(open: boolean, busy: boolean, onReset: () => void, onClose: () => void) {
  useEffect(() => {
    if (!open) return
    onReset()
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !busy) onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, busy, onReset, onClose])
}

export const CommandPalette: React.FC<CommandPaletteProps> = (props) => {
  const { open, workspace, projects, findings, actions, scanningPath, error, onClose, onAnalyze, onJumpFinding, onJumpFile } = props
  const [query, setQuery] = useState('')
  const [includeSca, setIncludeSca] = useState(true)
  const [includeAiGuard, setIncludeAiGuard] = useState(true)
  const [scanHistory, setScanHistory] = useState(false)
  const [showOther, setShowOther] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const busy = Boolean(scanningPath)

  const resetOnOpen = useMemo(() => () => { setQuery(''); window.setTimeout(() => inputRef.current?.focus(), 25) }, [])
  usePaletteEscape(open, busy, resetOnOpen, onClose)

  const view = useMemo(() => {
    const q = parsePaletteQuery(query)
    return {
      ...q,
      matchedActions: matchPaletteActions(actions, q.prefix, q.cleanQ, q.looksLikePath),
      ...matchPaletteRepos(projects, q.prefix, q.cleanQ, q.looksLikePath),
      matchedFindings: matchFindings(findings, q.prefix, q.cleanQ, q.looksLikePath),
      matchedFiles: matchFiles(findings, q.prefix, q.cleanQ, q.looksLikePath),
    }
  }, [query, projects, findings, actions])

  if (!open) return null
  const opts = { include_sca: includeSca, include_ai_guard: includeAiGuard, scan_history: scanHistory }
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!busy) submitPaletteQuery(view, opts, onAnalyze, onClose)
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm px-4 pt-12 pb-8"
      onClick={(e) => { if (e.target === e.currentTarget && !busy) onClose() }}
      role="dialog"
      aria-modal="true"
      aria-label="Universal Command Palette"
    >
      <div className="w-full max-w-[560px] overflow-hidden rounded-2xl border border-[var(--hairline-strong)] bg-[var(--l1)] shadow-2xl shadow-black/50 animate-fade-up">
        <PaletteSearchHeader inputRef={inputRef} query={query} looksLikePath={view.looksLikePath} busy={busy} onQueryChange={setQuery} onSubmit={handleSubmit} onClose={onClose} />
        <ScanOptionsStrip includeSca={includeSca} includeAiGuard={includeAiGuard} scanHistory={scanHistory} onToggleSca={() => setIncludeSca((v) => !v)} onToggleAi={() => setIncludeAiGuard((v) => !v)} onToggleHist={() => setScanHistory((v) => !v)} />
        <PaletteStatusBanners scanningPath={scanningPath} error={error} />
        <div className="max-h-[400px] overflow-y-auto p-2 space-y-2">
          <PaletteActionsSection actions={view.matchedActions} onRun={(a) => { a.run(); onClose() }} />
          <PaletteFindingsAndFiles findings={view.matchedFindings} files={view.matchedFiles} onJumpFinding={(f) => { onJumpFinding(f); onClose() }} onJumpFile={(fp) => { onJumpFile(fp); onClose() }} />
          <PaletteReposSection codeRepos={view.codeRepos} otherFolders={view.otherFolders} showOther={showOther} disabled={busy} onToggleOther={() => setShowOther((v) => !v)} onSelect={(path) => onAnalyze(path, opts)} />
        </div>
        <div className="flex items-center justify-between border-t rg-divider bg-[var(--l0)]/70 px-4 py-2 text-[11px] text-[var(--ink-3)]">
          <span className="truncate font-mono">{workspace.split('/').slice(-2).join('/') || workspace}</span>
          <span>&gt; actions · @ files · # findings</span>
        </div>
      </div>
    </div>
  )
}
