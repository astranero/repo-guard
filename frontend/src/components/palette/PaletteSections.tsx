import React from 'react'
import { AlertCircle, ChevronRight, FileCode2, Folder, FolderGit2, Sparkles } from 'lucide-react'
import type { Finding, ProjectSummary } from '../../types'
import { parseFinding, splitPath } from '../../lib/format'

export interface PaletteAction {
  id: string
  label: string
  shortcut?: string
  run: () => void
}

const TAG_DOT: Record<string, string> = {
  Python: 'bg-sky-400',
  'JS/TS': 'bg-amber-400',
  Rust: 'bg-orange-400',
  Go: 'bg-cyan-400',
  Git: 'bg-zinc-400',
}

export const PaletteActionsSection: React.FC<{
  actions: PaletteAction[]
  onRun: (a: PaletteAction) => void
}> = ({ actions, onRun }) => {
  if (actions.length === 0) return null
  return (
    <div>
      <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">Actions</div>
      {actions.map((act) => (
        <button
          key={act.id}
          type="button"
          onClick={() => onRun(act)}
          className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs ui-label text-[var(--ink-1)] hover:bg-[var(--l2)] cursor-pointer"
        >
          <span className="inline-flex items-center gap-2"><Sparkles className="h-3.5 w-3.5 text-indigo-400" />{act.label}</span>
          {act.shortcut && <kbd className="rounded border rg-divider bg-[var(--l0)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--ink-3)]">{act.shortcut}</kbd>}
        </button>
      ))}
    </div>
  )
}

export const PaletteFindingsAndFiles: React.FC<{
  findings: Finding[]
  files: string[]
  onJumpFinding: (f: Finding) => void
  onJumpFile: (fp: string) => void
}> = ({ findings, files, onJumpFinding, onJumpFile }) => (
  <>
    {findings.length > 0 && (
      <div>
        <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">Findings</div>
        {findings.map((f, i) => {
          const parsed = parseFinding(f)
          return (
            <button
              key={i}
              type="button"
              onClick={() => onJumpFinding(f)}
              className="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
            >
              <span className="inline-flex items-center gap-2 min-w-0">
                <AlertCircle className={`h-3.5 w-3.5 shrink-0 ${f.severity === 'critical' || f.severity === 'high' ? 'text-rose-500' : 'text-amber-500'}`} />
                <span className="truncate ui-label text-[var(--ink-1)]">{parsed.title}</span>
              </span>
              <span className="font-mono text-[10.5px] text-[var(--ink-3)] shrink-0">{parsed.fileBase}</span>
            </button>
          )
        })}
      </div>
    )}

    {files.length > 0 && (
      <div>
        <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">Files</div>
        {files.map((fp) => (
          <button
            key={fp}
            type="button"
            onClick={() => onJumpFile(fp)}
            className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs hover:bg-[var(--l2)] cursor-pointer"
          >
            <span className="inline-flex items-center gap-2 font-mono text-[var(--ink-1)]">
              <FileCode2 className="h-3.5 w-3.5 text-[var(--ink-3)]" />{splitPath(fp).base}
            </span>
            <span className="font-mono text-[10.5px] text-[var(--ink-3)] truncate max-w-[240px]">{fp}</span>
          </button>
        ))}
      </div>
    )}
  </>
)

const PaletteCodeRepoRow: React.FC<{
  project: ProjectSummary
  disabled: boolean
  onSelect: (path: string) => void
}> = ({ project: p, disabled, onSelect }) => (
  <button
    type="button"
    disabled={disabled}
    onClick={() => onSelect(p.path)}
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
              <span className={`h-1.5 w-1.5 rounded-full ${TAG_DOT[tag] || 'bg-zinc-400'}`} />{tag}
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
)

const PaletteOtherFoldersSection: React.FC<{
  otherFolders: ProjectSummary[]
  showOther: boolean
  disabled: boolean
  onToggleOther: () => void
  onSelect: (path: string) => void
}> = ({ otherFolders, showOther, disabled, onToggleOther, onSelect }) => (
  <div className="pt-1 border-t rg-divider">
    <button
      type="button"
      onClick={onToggleOther}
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
          disabled={disabled}
          onClick={() => onSelect(p.path)}
          className="flex w-full items-center justify-between rounded-lg px-3 py-1.5 text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] cursor-pointer"
        >
          <span className="inline-flex items-center gap-2"><Folder className="h-3.5 w-3.5 text-[var(--ink-3)]" />{p.name}</span>
          <span className="text-[var(--ink-3)]">Scan →</span>
        </button>
      ))}
  </div>
)

export const PaletteReposSection: React.FC<{
  codeRepos: ProjectSummary[]
  otherFolders: ProjectSummary[]
  showOther: boolean
  disabled: boolean
  onToggleOther: () => void
  onSelect: (path: string) => void
}> = ({ codeRepos, otherFolders, showOther, disabled, onToggleOther, onSelect }) => (
  <>
    {codeRepos.length > 0 && (
      <div>
        <div className="px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
          Code Repositories ({codeRepos.length})
        </div>
        {codeRepos.map((p) => (
          <PaletteCodeRepoRow key={p.path} project={p} disabled={disabled} onSelect={onSelect} />
        ))}
      </div>
    )}
    {otherFolders.length > 0 && (
      <PaletteOtherFoldersSection
        otherFolders={otherFolders}
        showOther={showOther}
        disabled={disabled}
        onToggleOther={onToggleOther}
        onSelect={onSelect}
      />
    )}
  </>
)
