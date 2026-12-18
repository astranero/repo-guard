import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Check,
  ChevronRight,
  FileCode2,
  Folder,
  FolderGit2,
  Loader2,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import type { Finding, ProjectSummary } from '../types'
import { parseFinding, splitPath } from '../lib/format'

export interface PaletteAction {
  id: string
  label: string
  shortcut?: string
  run: () => void
}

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

const TAG_DOT: Record<string, string> = {
  Python: 'bg-sky-400',
  'JS/TS': 'bg-amber-400',
  Rust: 'bg-orange-400',
  Go: 'bg-cyan-400',
  Git: 'bg-zinc-400',
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  workspace,
  projects,
  findings,
  actions,
  scanningPath,
  error,
  onClose,
  onAnalyze,
  onJumpFinding,
  onJumpFile,
}) => {
  const [query, setQuery] = useState('')
  const [includeSca, setIncludeSca] = useState(true)
  const [includeAiGuard, setIncludeAiGuard] = useState(true)
  const [scanHistory, setScanHistory] = useState(false)
  const [showOther, setShowOther] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (open) {
      setQuery('')
      setTimeout(() => inputRef.current?.focus(), 25)
    }
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !scanningPath) onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, scanningPath, onClose])

  const trimmed = query.trim()
  const prefix = trimmed[0]
  const cleanQ = ['>', '@', '#', '/'].includes(prefix) ? trimmed.slice(1).trim().toLowerCase() : trimmed.toLowerCase()
  const looksLikePath =
    (trimmed.includes('/') && !trimmed.startsWith('/ ')) || trimmed.startsWith('~') || trimmed.startsWith('./') || trimmed.startsWith('../')

  const matchedActions = useMemo(() => {
    if (looksLikePath || prefix === '@' || prefix === '#') return []
    if (!cleanQ && prefix !== '>') return actions.slice(0, 4)
    return actions.filter((a) => a.label.toLowerCase().includes(cleanQ)).slice(0, 6)
  }, [actions, cleanQ, looksLikePath, prefix])

  const { codeRepos, otherFolders } = useMemo(() => {
    if (prefix === '>' || prefix === '@' || prefix === '#') return { codeRepos: [], otherFolders: [] }
    const filtered = projects.filter((p) => {
      if (!cleanQ || looksLikePath) return true
      return `${p.name} ${p.tags.join(' ')} ${p.path}`.toLowerCase().includes(cleanQ)
    })
    return {
      codeRepos: filtered.filter((p) => p.has_code_markers || p.scanned),
      otherFolders: filtered.filter((p) => !p.has_code_markers && !p.scanned),
    }
  }, [projects, cleanQ, looksLikePath, prefix])

  const matchedFindings = useMemo(() => {
    if (!cleanQ && prefix !== '#') return []
    if (prefix === '>' || prefix === '@' || looksLikePath) return []
    return findings
      .filter((f) => `${f.message} ${f.file} ${f.cwe || ''} ${f.rule_id || ''}`.toLowerCase().includes(cleanQ))
      .slice(0, 5)
  }, [findings, cleanQ, prefix, looksLikePath])

  const matchedFiles = useMemo(() => {
    if (!cleanQ && prefix !== '@') return []
    if (prefix === '>' || prefix === '#' || looksLikePath) return []
    const uniq = Array.from(new Set(findings.map((f) => f.file)))
    return uniq.filter((fp) => fp.toLowerCase().includes(cleanQ)).slice(0, 5)
  }, [findings, cleanQ, prefix, looksLikePath])

  if (!open) return null

  const shortWs = workspace.split('/').slice(-2).join('/') || workspace
  const opts = { include_sca: includeSca, include_ai_guard: includeAiGuard, scan_history: scanHistory }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (scanningPath) return
    if (looksLikePath && trimmed) {
      onAnalyze(trimmed, opts)
      return
    }
    if (matchedActions.length === 1 && prefix === '>') {
      matchedActions[0].run()
      onClose()
      return
    }
    if (codeRepos.length === 1) {
      onAnalyze(codeRepos[0].path, opts)
    } else if (trimmed) {
      onAnalyze(trimmed, opts)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm px-4 pt-12 pb-8"
      onClick={(e) => { if (e.target === e.currentTarget && !scanningPath) onClose() }}
      role="dialog"
      aria-modal="true"
      aria-label="Universal Command Palette"
    >
      <div className="w-full max-w-[560px] overflow-hidden rounded-2xl border rg-divider bg-[var(--l1)] shadow-2xl shadow-black/50 animate-fade-up">
        <form onSubmit={handleSubmit} className="flex items-center gap-2.5 border-b rg-divider px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-[var(--ink-3)]" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search actions (>), files (@), findings (#), repos, or paste path…"
            className="flex-1 bg-transparent text-sm text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:outline-none"
          />
          {looksLikePath && (
            <button
              type="submit"
              disabled={Boolean(scanningPath)}
              className="inline-flex h-7 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 text-xs font-semibold text-white hover:bg-indigo-500 cursor-pointer"
            >
              Analyze <ArrowRight className="h-3 w-3" />
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            disabled={Boolean(scanningPath)}
            aria-label="Close command palette"
            className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </form>

        {/* Scan Options Strip */}
        <div className="flex flex-wrap items-center gap-1.5 border-b rg-divider bg-[var(--l2)] px-4 py-2">
          {[
            { label: 'Live CVEs (OSV & KEV)', checked: includeSca, toggle: () => setIncludeSca((v) => !v) },
            { label: 'AI & MCP Guard', checked: includeAiGuard, toggle: () => setIncludeAiGuard((v) => !v) },
            { label: 'Git Secret History', checked: scanHistory, toggle: () => setScanHistory((v) => !v) },
          ].map((opt) => (
            <button
              key={opt.label}
              type="button"
              onClick={opt.toggle}
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] ui-label cursor-pointer ${
                opt.checked
                  ? 'border-indigo-500/40 bg-indigo-500/12 text-indigo-600 dark:text-indigo-300'
                  : 'rg-divider text-[var(--ink-3)]'
              }`}
            >
              <span className={`inline-flex h-3 w-3 items-center justify-center rounded-full ${opt.checked ? 'bg-indigo-500 text-white' : 'border border-zinc-400/50'}`}>
                {opt.checked && <Check className="h-2 w-2" strokeWidth={3} />}
              </span>
              {opt.label}
            </button>
          ))}
        </div>

        {scanningPath && (
          <div className="flex items-center gap-2 border-b border-indigo-500/20 bg-indigo-500/10 px-4 py-2 text-xs text-indigo-400">
            <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" />
            <span className="truncate">Streaming live analysis for {scanningPath.split('/').pop()}…</span>
          </div>
        )}
        {error && !scanningPath && (
          <div className="border-b border-rose-500/25 bg-rose-500/10 px-4 py-2 text-xs text-rose-400">{error}</div>
        )}

        <div className="max-h-[400px] overflow-y-auto p-2 space-y-2">
          {/* Quick Actions */}
          {matchedActions.length > 0 && (
            <div>
              <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
                Actions
              </div>
              {matchedActions.map((act) => (
                <button
                  key={act.id}
                  type="button"
                  onClick={() => {
                    act.run()
                    onClose()
                  }}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs ui-label text-[var(--ink-1)] hover:bg-[var(--l2)] cursor-pointer"
                >
                  <span className="inline-flex items-center gap-2">
                    <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
                    {act.label}
                  </span>
                  {act.shortcut && (
                    <kbd className="rounded border rg-divider bg-[var(--l0)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--ink-3)]">
                      {act.shortcut}
                    </kbd>
                  )}
                </button>
              ))}
            </div>
          )}

          {/* Findings Matches */}
          {matchedFindings.length > 0 && (
            <div>
              <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
                Findings
              </div>
              {matchedFindings.map((f, i) => {
                const parsed = parseFinding(f)
                return (
                  <button
                    key={i}
                    type="button"
                    onClick={() => {
                      onJumpFinding(f)
                      onClose()
                    }}
                    className="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
                  >
                    <span className="inline-flex items-center gap-2 min-w-0">
                      <AlertCircle className={`h-3.5 w-3.5 shrink-0 ${f.severity === 'high' ? 'text-rose-500' : 'text-amber-500'}`} />
                      <span className="truncate ui-label text-[var(--ink-1)]">{parsed.title}</span>
                    </span>
                    <span className="font-mono text-[10.5px] text-[var(--ink-3)] shrink-0">{parsed.fileBase}</span>
                  </button>
                )
              })}
            </div>
          )}

          {/* File Matches */}
          {matchedFiles.length > 0 && (
            <div>
              <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
                Files
              </div>
              {matchedFiles.map((fp) => (
                <button
                  key={fp}
                  type="button"
                  onClick={() => {
                    onJumpFile(fp)
                    onClose()
                  }}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
                >
                  <span className="inline-flex items-center gap-2 font-mono text-[var(--ink-1)]">
                    <FileCode2 className="h-3.5 w-3.5 text-[var(--ink-3)]" />
                    {splitPath(fp).base}
                  </span>
                  <span className="font-mono text-[10.5px] text-[var(--ink-3)] truncate max-w-[240px]">{fp}</span>
                </button>
              ))}
            </div>
          )}

          {/* Workspace Repositories */}
          {codeRepos.length > 0 && (
            <div>
              <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
                Code Repositories ({codeRepos.length})
              </div>
              {codeRepos.map((p) => (
                <button
                  key={p.path}
                  type="button"
                  disabled={Boolean(scanningPath)}
                  onClick={() => onAnalyze(p.path, opts)}
                  className={`group flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2 text-left cursor-pointer ${
                    p.active ? 'bg-indigo-500/12' : 'hover:bg-[var(--l2)]'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <FolderGit2 className="h-4 w-4 shrink-0 text-[var(--ink-3)]" />
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-[13px] ui-strong text-[var(--ink-1)]">{p.name}</span>
                        {p.active && <span className="rounded bg-indigo-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-400">Active</span>}
                      </div>
                      <div className="flex items-center gap-2 text-[10.5px] text-[var(--ink-3)]">
                        {p.tags.map((tag) => (
                          <span key={tag} className="inline-flex items-center gap-1">
                            <span className={`h-1.5 w-1.5 rounded-full ${TAG_DOT[tag] || 'bg-zinc-400'}`} />
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                  <div className="shrink-0 text-xs tnum">
                    {p.scanned ? (
                      <span className="inline-flex items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l0)] px-2 py-0.5 text-[11px]">
                        <span className={`h-1.5 w-1.5 rounded-full ${p.passed ? 'bg-emerald-500' : 'bg-rose-500'}`} />
                        <span className="ui-strong">{p.quality_display ?? '–'}</span>
                        <span className="text-[var(--ink-3)]">· {p.total_findings}</span>
                      </span>
                    ) : (
                      <span className="text-[var(--ink-3)] group-hover:text-indigo-400">Analyze →</span>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}

          {otherFolders.length > 0 && (
            <div className="pt-1 border-t rg-divider">
              <button
                type="button"
                onClick={() => setShowOther((v) => !v)}
                className="flex w-full items-center gap-1.5 rounded-lg px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer"
              >
                <ChevronRight className={`h-3.5 w-3.5 transition-transform ${showOther ? 'rotate-90' : ''}`} />
                Other Workspace Folders ({otherFolders.length})
              </button>
              {showOther &&
                otherFolders.map((p) => (
                  <button
                    key={p.path}
                    type="button"
                    disabled={Boolean(scanningPath)}
                    onClick={() => onAnalyze(p.path, opts)}
                    className="flex w-full items-center justify-between rounded-lg px-3 py-1.5 text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] cursor-pointer"
                  >
                    <span className="inline-flex items-center gap-2"><Folder className="h-3.5 w-3.5 text-[var(--ink-3)]" />{p.name}</span>
                    <span className="text-[var(--ink-3)]">Scan →</span>
                  </button>
                ))}
            </div>
          )}
        </div>

        <div className="flex items-center justify-between border-t rg-divider bg-[var(--l2)] px-4 py-2 text-[11px] text-[var(--ink-3)]">
          <span className="truncate font-mono">{shortWs}</span>
          <span>&gt; actions · @ files · # findings</span>
        </div>
      </div>
    </div>
  )
}
