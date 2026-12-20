import React from 'react'
import { Check, CheckCircle2, Copy, FlaskConical, GitPullRequestDraft, Loader2, Undo2, XCircle } from 'lucide-react'
import type { AutofixPreview, CodeLine, TestProofResult } from '../../types'
import { tokenizeCodeLine } from '../../lib/format'

const TOKEN_COLORS: Record<string, string> = {
  keyword: 'text-violet-400 font-medium',
  string: 'text-emerald-400',
  comment: 'text-zinc-500 italic',
  number: 'text-amber-400',
  fn: 'text-sky-400',
  plain: 'text-zinc-200',
}

export interface DiffRow {
  type: 'ctx' | 'add' | 'del' | 'hunk'
  oldLine?: number
  newLine?: number
  text: string
}

export function parseUnifiedDiff(lines: string[]): DiffRow[] {
  const out: DiffRow[] = []
  let oldLn = 0
  let newLn = 0
  for (const ln of lines) {
    if (ln.startsWith('--- ') || ln.startsWith('+++ ')) continue
    if (ln.startsWith('@@ ')) {
      const m = ln.match(/@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/)
      if (m) {
        oldLn = Number(m[1])
        newLn = Number(m[2])
      }
      out.push({ type: 'hunk', text: ln })
    } else if (ln.startsWith('+')) {
      out.push({ type: 'add', newLine: newLn++, text: ln.slice(1) })
    } else if (ln.startsWith('-')) {
      out.push({ type: 'del', oldLine: oldLn++, text: ln.slice(1) })
    } else {
      out.push({ type: 'ctx', oldLine: oldLn++, newLine: newLn++, text: ln.startsWith(' ') ? ln.slice(1) : ln })
    }
  }
  return out
}

export const CodeContextPanel = React.memo<{ lines: CodeLine[]; loading: boolean }>(function CodeContextPanel({ lines, loading }) {
  return (
    <div className="overflow-hidden rounded-xl border rg-divider bg-[#0c0e13]">
      {loading && lines.length === 0 ? (
        <div className="flex items-center justify-center gap-2 py-8 text-xs text-zinc-400">
          <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
          Loading source context…
        </div>
      ) : lines.length > 0 ? (
        <div className="overflow-x-auto py-2 font-mono text-[12.5px] leading-[1.55]">
          {lines.map((row) => (
            <div
              key={row.line}
              className={`flex px-3 ${
                row.focus ? 'bg-rose-500/16 border-l-2 border-rose-500' : 'border-l-2 border-transparent hover:bg-white/[0.025]'
              }`}
            >
              <span className={`w-10 shrink-0 select-none pr-3 text-right tnum ${row.focus ? 'text-rose-400 font-semibold' : 'text-zinc-600'}`}>
                {row.line}
              </span>
              <code className="whitespace-pre">
                {tokenizeCodeLine(row.text).map((tok, i) => (
                  <span key={i} className={TOKEN_COLORS[tok.kind]}>{tok.text}</span>
                ))}
              </code>
            </div>
          ))}
        </div>
      ) : (
        <div className="px-4 py-5 text-xs text-zinc-400">File-level finding — no single line preview available.</div>
      )}
    </div>
  )
})

function testProofLabel(proof: TestProofResult | null): string {
  if (!proof) return 'Ready'
  if (proof.status === 'passed') return `Passed (${proof.duration_ms}ms)`
  if (proof.status === 'skipped') return 'Skipped'
  return 'Failed'
}

const ThreeProofFooter: React.FC<{
  appliedInfo: { revertId: string; verifiedClean: boolean } | null
  testProof: TestProofResult | null
  applying: boolean
  runningTests: boolean
  onApply: () => void
  onRevert: () => void
  onRunTests: () => void
}> = ({ appliedInfo, testProof, applying, runningTests, onApply, onRevert, onRunTests }) => {
  const testFailed = testProof?.status === 'failed' || testProof?.status === 'timeout'
  const testTone = testProof?.status === 'passed' ? 'text-emerald-500 font-semibold' : testFailed ? 'text-rose-500 font-semibold' : 'text-[var(--ink-3)]'
  return (
    <div className="border-t rg-divider bg-[var(--l0)]/70 px-3.5 py-2.5 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="inline-flex items-center gap-1 text-emerald-500">
            <CheckCircle2 className="h-3.5 w-3.5" />1. Diff Ready
          </span>
          <span className="text-[var(--ink-3)]">→</span>
          <span className={`inline-flex items-center gap-1 ${appliedInfo?.verifiedClean ? 'text-emerald-500 font-semibold' : 'text-[var(--ink-3)]'}`}>
            <CheckCircle2 className="h-3.5 w-3.5" />
            2. Re-Scan {appliedInfo ? (appliedInfo.verifiedClean ? 'Verified' : 'Check') : 'Pending'}
          </span>
          <span className="text-[var(--ink-3)]">→</span>
          <span className={`inline-flex items-center gap-1 ${testTone}`}>
            {testFailed ? <XCircle className="h-3.5 w-3.5" /> : <FlaskConical className="h-3.5 w-3.5" />}
            3. Tests {testProofLabel(testProof)}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {appliedInfo ? (
            <>
              <button
                type="button"
                onClick={onRunTests}
                disabled={runningTests}
                className="inline-flex h-7.5 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-indigo-400 hover:bg-indigo-500/10 disabled:opacity-50 cursor-pointer"
              >
                {runningTests ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FlaskConical className="h-3.5 w-3.5" />}
                Run Tests
              </button>
              <button
                type="button"
                onClick={onRevert}
                className="inline-flex h-7.5 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-[var(--ink-2)] hover:bg-[var(--l2)] cursor-pointer"
              >
                <Undo2 className="h-3.5 w-3.5" />Revert Patch
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={onApply}
              disabled={applying}
              className="inline-flex h-7.5 items-center gap-1.5 rounded-lg bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50 cursor-pointer"
            >
              {applying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
              Apply &amp; Verify
            </button>
          )}
        </div>
      </div>

      {testProof?.output_tail && (
        <div className="rounded-lg border rg-divider bg-[#0c0e13] px-3 py-2 font-mono text-[11px] text-zinc-300 overflow-x-auto">
          {testProof.command && <div className="text-[10.5px] text-zinc-500 mb-1">$ {testProof.command}</div>}
          <pre className="whitespace-pre-wrap break-words leading-relaxed">{testProof.output_tail}</pre>
        </div>
      )}
    </div>
  )
}

const DIFF_ROW_CLS: Record<DiffRow['type'], string> = {
  add: 'bg-emerald-500/14 text-emerald-200',
  del: 'bg-rose-500/14 text-rose-200',
  hunk: 'bg-indigo-500/10 text-indigo-300 text-[11px]',
  ctx: 'text-zinc-300',
}

export const AutofixDiffPanel: React.FC<{
  preview: AutofixPreview | null
  diffRows: DiffRow[]
  loading: boolean
  applying: boolean
  appliedInfo: { revertId: string; verifiedClean: boolean } | null
  runningTests: boolean
  testProof: TestProofResult | null
  onApply: () => void
  onRevert: () => void
  onRunTests: () => void
  onCopyCmd: (cmd: string) => void
}> = ({ preview, diffRows, loading, applying, appliedInfo, runningTests, testProof, onApply, onRevert, onRunTests, onCopyCmd }) => (
  <div className="rounded-xl border rg-divider overflow-hidden">
    {loading ? (
      <div className="flex items-center justify-center gap-2 py-8 text-xs text-zinc-400 bg-[#0c0e13]">
        <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
        Computing deterministic codemod diff…
      </div>
    ) : preview?.available ? (
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b rg-divider bg-[var(--l0)]/70 px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2 min-w-0">
            <GitPullRequestDraft className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
            <span className="ui-label text-[var(--ink-1)] truncate">{preview.title}</span>
          </div>
          <span className="rounded-md border rg-divider bg-[var(--l1)] px-2 py-0.5 font-mono text-[11px] tnum text-[var(--ink-2)] shrink-0">
            {preview.blast_radius?.files_touched || 1} file ·{' '}
            <span className="text-emerald-500">+{preview.blast_radius?.lines_added || 0}</span>/
            <span className="text-rose-500">-{preview.blast_radius?.lines_removed || 0}</span> · Codemod
          </span>
        </div>

        <div className="overflow-x-auto bg-[#0c0e13] py-2 font-mono text-[12px] leading-[1.55]">
          {diffRows.map((r, i) => (
            <div key={i} className={`flex px-3 ${DIFF_ROW_CLS[r.type]}`}>
              {r.type === 'hunk' ? (
                <span className="py-0.5">{r.text}</span>
              ) : (
                <>
                  <span className="w-8 shrink-0 select-none text-right pr-2 text-zinc-600 tnum">{r.oldLine ?? ''}</span>
                  <span className="w-8 shrink-0 select-none text-right pr-2 text-zinc-600 tnum">{r.newLine ?? ''}</span>
                  <span className="w-4 shrink-0 select-none">{r.type === 'add' ? '+' : r.type === 'del' ? '-' : ' '}</span>
                  <code className="whitespace-pre">{r.text}</code>
                </>
              )}
            </div>
          ))}
        </div>

        <ThreeProofFooter
          appliedInfo={appliedInfo}
          testProof={testProof}
          applying={applying}
          runningTests={runningTests}
          onApply={onApply}
          onRevert={onRevert}
          onRunTests={onRunTests}
        />
      </div>
    ) : (
      <div className="p-4 bg-[var(--l0)]/50 space-y-2.5 text-xs">
        <p className="text-[var(--ink-2)]">{preview?.reason}</p>
        {preview?.suggested_command && (
          <div className="flex items-center justify-between gap-2 rounded-lg border rg-divider bg-[#0c0e13] px-3 py-2 font-mono text-[11.5px] text-emerald-300">
            <code className="truncate">{preview.suggested_command}</code>
            <button type="button" onClick={() => onCopyCmd(preview.suggested_command || '')} className="text-zinc-400 hover:text-white cursor-pointer">
              <Copy className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>
    )}
  </div>
)
