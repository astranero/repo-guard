import React, { useEffect, useMemo, useState } from 'react'
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  ExternalLink,
  FileCode2,
  GitPullRequestDraft,
  Loader2,
  Maximize2,
  Minimize2,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  Undo2,
  Wand2,
  Wrench,
  Archive,
  FlaskConical,
  XCircle,
} from 'lucide-react'
import type { AutofixPreview, CodeLine, EditorScheme, FileContext, Finding, TestProofResult } from '../types'
import { buildAiFixPrompt, buildEditorUrl, parseFinding, tokenizeCodeLine } from '../lib/format'
import { authJsonHeaders } from '../lib/api'

interface FindingInspectorProps {
  finding: Finding | null
  projectPath: string
  editorScheme: EditorScheme
  index: number
  total: number
  isMobileDrillIn: boolean
  focusMode: boolean
  onBack: () => void
  onPrev: () => void
  onNext: () => void
  onToggleFocus: () => void
  onFilterFile: (file: string) => void
  onTriageAction: (action: 'baseline' | 'snooze' | 'not_useful', findings: Finding[], opts?: { reason?: string; days?: number }) => Promise<void>
  onFixApplied: (revertId: string, file: string, verifiedClean: boolean) => void
  onToast: (msg: string) => void
}

const TOKEN_COLORS: Record<string, string> = {
  keyword: 'text-violet-400 font-medium',
  string: 'text-emerald-400',
  comment: 'text-zinc-500 italic',
  number: 'text-amber-400',
  fn: 'text-sky-400',
  plain: 'text-zinc-200',
}

interface DiffRow {
  type: 'ctx' | 'add' | 'del' | 'hunk'
  oldLine?: number
  newLine?: number
  text: string
}

function parseUnifiedDiff(lines: string[]): DiffRow[] {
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

export const FindingInspector: React.FC<FindingInspectorProps> = ({
  finding,
  projectPath,
  editorScheme,
  index,
  total,
  isMobileDrillIn,
  focusMode,
  onBack,
  onPrev,
  onNext,
  onToggleFocus,
  onFilterFile,
  onTriageAction,
  onFixApplied,
  onToast,
}) => {
  const [fileCtx, setFileCtx] = useState<FileContext | null>(null)
  const [loadingCode, setLoadingCode] = useState(false)
  const [viewMode, setViewMode] = useState<'code' | 'diff'>('code')
  const [preview, setPreview] = useState<AutofixPreview | null>(null)
  const [loadingDiff, setLoadingDiff] = useState(false)
  const [applying, setApplying] = useState(false)
  const [appliedInfo, setAppliedInfo] = useState<{ revertId: string; verifiedClean: boolean } | null>(null)
  const [runningTests, setRunningTests] = useState(false)
  const [testProof, setTestProof] = useState<TestProofResult | null>(null)

  const [snoozeOpen, setSnoozeOpen] = useState(false)
  const [snoozeDays, setSnoozeDays] = useState(30)
  const [snoozeReason, setSnoozeReason] = useState('')
  const [notUsefulOpen, setNotUsefulOpen] = useState(false)
  const [notUsefulReason, setNotUsefulReason] = useState('False positive')
  const [copiedPrompt, setCopiedPrompt] = useState(false)
  const [copiedLoc, setCopiedLoc] = useState(false)

  useEffect(() => {
    setViewMode('code')
    setPreview(null)
    setAppliedInfo(null)
    setTestProof(null)
    setSnoozeOpen(false)
    setNotUsefulOpen(false)
  }, [finding?.fingerprint, finding?.file, finding?.line])

  useEffect(() => {
    if (!finding || !projectPath || !finding.file) {
      setFileCtx(null)
      return
    }
    let cancelled = false
    setLoadingCode(true)
    const params = new URLSearchParams({
      project: projectPath,
      file: finding.file,
      line: String(finding.line || 1),
      radius: finding.line > 0 ? '11' : '15',
    })
    fetch(`/api/file?${params.toString()}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data: FileContext | null) => {
        if (!cancelled) setFileCtx(data?.ok ? data : null)
      })
      .catch(() => {
        if (!cancelled) setFileCtx(null)
      })
      .finally(() => {
        if (!cancelled) setLoadingCode(false)
      })
    return () => {
      cancelled = true
    }
  }, [finding, projectPath])

  const loadAutofixPreview = async () => {
    if (!finding || !projectPath) return
    setViewMode('diff')
    setLoadingDiff(true)
    try {
      const res = await fetch('/api/autofix/preview', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ project: projectPath, finding }),
      })
      const data = (await res.json()) as AutofixPreview
      setPreview(data)
    } catch {
      setPreview({ ok: false, available: false, reason: 'Could not compute autofix preview.' })
    } finally {
      setLoadingDiff(false)
    }
  }

  const handleApplyAutofix = async () => {
    if (!preview?.available || !preview.file || !preview.new_text || !preview.file_sha256) return
    setApplying(true)
    try {
      const res = await fetch('/api/autofix/apply', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({
          project: projectPath,
          file: preview.file,
          new_text: preview.new_text,
          expected_sha256: preview.file_sha256,
        }),
      })
      const data = await res.json()
      if (res.status === 409) {
        onToast('File changed on disk — refreshing preview')
        await loadAutofixPreview()
        return
      }
      if (!res.ok || !data.ok) {
        onToast(data.error || 'Autofix apply failed')
        return
      }
      setAppliedInfo({ revertId: data.revert_id, verifiedClean: Boolean(data.verified_clean) })
      onFixApplied(data.revert_id, preview.file, Boolean(data.verified_clean))
    } finally {
      setApplying(false)
    }
  }

  const handleRevert = async () => {
    if (!appliedInfo) return
    const res = await fetch('/api/autofix/revert', {
      method: 'POST',
      headers: authJsonHeaders(),
      body: JSON.stringify({ revert_id: appliedInfo.revertId }),
    })
    if (res.ok) {
      setAppliedInfo(null)
      setTestProof(null)
      onToast('Reverted autofix cleanly')
      await loadAutofixPreview()
    }
  }

  const handleRunTestProof = async (autoRevert = false) => {
    if (!preview?.file || !projectPath) return
    setRunningTests(true)
    try {
      const res = await fetch('/api/autofix/verify-tests', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({
          project: projectPath,
          file: preview.file,
          revert_id: appliedInfo?.revertId || '',
          auto_revert_on_fail: autoRevert,
        }),
      })
      const data = (await res.json()) as TestProofResult
      setTestProof(data)
      if (data.auto_reverted) {
        setAppliedInfo(null)
        onToast('Tests failed — patch auto-reverted safely')
      } else if (data.status === 'passed') {
        onToast(`Local tests passed (${data.duration_ms}ms)`)
      } else if (data.status === 'failed') {
        onToast('Local tests failed — inspect output or revert patch')
      } else {
        onToast(data.output_tail || 'No matching local test suite detected')
      }
    } catch {
      onToast('Could not run local test proof')
    } finally {
      setRunningTests(false)
    }
  }

  const diffRows = useMemo(
    () => (preview?.diff_lines ? parseUnifiedDiff(preview.diff_lines) : []),
    [preview?.diff_lines]
  )

  if (!finding) {
    return (
      <div className="flex h-full min-h-[420px] flex-col items-center justify-center p-8 text-center">
        <FileCode2 className="h-8 w-8 text-zinc-500/50 mb-3" />
        <p className="text-sm ui-label text-zinc-700 dark:text-zinc-300">Select an issue to inspect</p>
        <p className="mt-1 text-xs text-zinc-500">
          Use <kbd className="rounded bg-zinc-200 dark:bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px]">j</kbd> /{' '}
          <kbd className="rounded bg-zinc-200 dark:bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px]">k</kbd> to step through the queue or click any finding.
        </p>
      </div>
    )
  }

  const parsed = parseFinding(finding)
  const lines: CodeLine[] = fileCtx?.lines || finding.snippet || []
  const editorUrl = buildEditorUrl(editorScheme, projectPath, finding.file, finding.line)

  const sevBadge =
    finding.severity === 'high'
      ? 'bg-rose-500/12 text-rose-600 dark:text-rose-400 border-rose-500/30'
      : finding.severity === 'medium'
      ? 'bg-amber-500/12 text-amber-700 dark:text-amber-400 border-amber-500/30'
      : finding.severity === 'low'
      ? 'bg-sky-500/12 text-sky-700 dark:text-sky-400 border-sky-500/30'
      : 'bg-zinc-500/12 text-zinc-600 dark:text-zinc-400 border-zinc-500/25'

  return (
    <div className="@container/inspector flex h-full flex-col overflow-hidden">
      {/* Sticky Inspector Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b rg-divider px-4 py-2.5 bg-zinc-50/70 dark:bg-white/[0.015]">
        <div className="flex items-center gap-2 min-w-0">
          {isMobileDrillIn && (
            <button
              type="button"
              onClick={onBack}
              className="inline-flex h-7 items-center gap-1 rounded-lg border rg-divider px-2 text-xs ui-label text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back
            </button>
          )}
          <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide ${sevBadge}`}>
            {finding.severity}
          </span>
          <span className="rounded-md border rg-divider px-2 py-0.5 text-[11px] ui-label text-zinc-600 dark:text-zinc-300">
            {parsed.categoryLabel}
          </span>
          {finding.cwe && (
            <span className="rounded-md bg-violet-500/14 px-2 py-0.5 font-mono text-[10.5px] font-semibold text-violet-600 dark:text-violet-300">
              {finding.cwe}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          {total > 1 && (
            <div className="inline-flex items-center rounded-lg border rg-divider">
              <button
                type="button"
                onClick={onPrev}
                className="inline-flex h-7 w-7 items-center justify-center text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
                title="Previous (k)"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </button>
              <span className="px-1.5 font-mono text-[11px] text-zinc-500 tnum">
                {index + 1}/{total}
              </span>
              <button
                type="button"
                onClick={onNext}
                className="inline-flex h-7 w-7 items-center justify-center text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
                title="Next (j)"
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={onToggleFocus}
            className="inline-flex h-7 w-7 items-center justify-center rounded-lg border rg-divider text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 cursor-pointer"
            title={focusMode ? 'Exit Focus Mode (z)' : 'Full-Screen Focus Mode (z)'}
          >
            {focusMode ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* Scrollable Inspector Body */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        {/* Level-1 Verdict Title + File Deep-Link Bar */}
        <div>
          <h2 className="text-[16px] ui-strong leading-snug tracking-tight text-zinc-950 dark:text-zinc-100">
            {parsed.title}
          </h2>
          {parsed.fixPill && (
            <div className="mt-2">
              <span className="inline-flex items-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                {parsed.fixPill}
              </span>
            </div>
          )}

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border rg-divider bg-zinc-50/70 dark:bg-white/[0.025] px-3 py-2">
            <button
              type="button"
              onClick={() => onFilterFile(finding.file)}
              className="inline-flex items-center gap-2 min-w-0 font-mono text-xs text-indigo-600 dark:text-indigo-400 hover:underline cursor-pointer"
              title="Filter queue to this file"
            >
              <FileCode2 className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{parsed.location}</span>
            </button>
            <div className="flex items-center gap-1 shrink-0">
              <a
                href={editorUrl}
                onClick={() => onToast(`Opening in ${editorScheme}…`)}
                className="inline-flex h-6.5 items-center gap-1 rounded-md border rg-divider px-2 text-[11px] ui-label text-zinc-600 dark:text-zinc-300 hover:border-indigo-500/40 hover:text-indigo-500 transition-colors"
                title={`Open in ${editorScheme} (o)`}
              >
                <ExternalLink className="h-3 w-3" />
                Open in IDE
              </a>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard?.writeText(parsed.location).catch(() => {})
                  setCopiedLoc(true)
                  onToast(`Copied ${parsed.location}`)
                  setTimeout(() => setCopiedLoc(false), 1400)
                }}
                className="inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] text-zinc-500 hover:bg-zinc-200/70 dark:hover:bg-white/[0.06] cursor-pointer"
              >
                {copiedLoc ? <Check className="h-3 w-3 text-emerald-500" /> : <Copy className="h-3 w-3" />}
                {copiedLoc ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
        </div>

        {/* Code Context / Autofix Diff Segmented Switch */}
        <div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div className="inline-flex rounded-lg border rg-divider bg-zinc-100/70 dark:bg-white/[0.03] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode('code')}
                className={`inline-flex h-6.5 items-center gap-1.5 rounded-md px-2.5 text-[11.5px] ui-label transition-colors cursor-pointer ${
                  viewMode === 'code'
                    ? 'bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 shadow-xs'
                    : 'text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200'
                }`}
              >
                <FileCode2 className="h-3.5 w-3.5" />
                Source Context
              </button>
              <button
                type="button"
                onClick={loadAutofixPreview}
                className={`inline-flex h-6.5 items-center gap-1.5 rounded-md px-2.5 text-[11.5px] ui-label transition-colors cursor-pointer ${
                  viewMode === 'diff'
                    ? 'bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 shadow-xs'
                    : 'text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200'
                }`}
              >
                <Wand2 className="h-3.5 w-3.5 text-indigo-400" />
                Autofix Diff
              </button>
            </div>

            {fileCtx && viewMode === 'code' && (
              <span className="font-mono text-[11px] text-zinc-500 tnum">
                {fileCtx.language} · {fileCtx.total_lines} lines
              </span>
            )}
          </div>

          {viewMode === 'code' ? (
            <div className="overflow-hidden rounded-xl border rg-divider bg-[#0c0d11]">
              {loadingCode && lines.length === 0 ? (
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
                        row.focus
                          ? 'bg-rose-500/16 border-l-2 border-rose-500'
                          : 'border-l-2 border-transparent hover:bg-white/[0.025]'
                      }`}
                    >
                      <span
                        className={`w-10 shrink-0 select-none pr-3 text-right tnum ${
                          row.focus ? 'text-rose-400 font-semibold' : 'text-zinc-600'
                        }`}
                      >
                        {row.line}
                      </span>
                      <code className="whitespace-pre">
                        {tokenizeCodeLine(row.text).map((tok, i) => (
                          <span key={i} className={TOKEN_COLORS[tok.kind]}>
                            {tok.text}
                          </span>
                        ))}
                      </code>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="px-4 py-5 text-xs text-zinc-500">
                  File-level finding — no single line preview available.
                </div>
              )}
            </div>
          ) : (
            /* Autofix Diff Preview with Blast Radius & Three-Proof Review Gate */
            <div className="rounded-xl border rg-divider overflow-hidden">
              {loadingDiff ? (
                <div className="flex items-center justify-center gap-2 py-8 text-xs text-zinc-400 bg-[#0c0d11]">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
                  Computing deterministic codemod diff…
                </div>
              ) : preview?.available ? (
                <div>
                  {/* Blast-Radius Strip */}
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b rg-divider bg-zinc-50 dark:bg-white/[0.03] px-3.5 py-2.5 text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <GitPullRequestDraft className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
                      <span className="ui-label text-zinc-900 dark:text-zinc-100 truncate">{preview.title}</span>
                    </div>
                    <span className="rounded-md border rg-divider bg-white dark:bg-zinc-900 px-2 py-0.5 font-mono text-[11px] tnum text-zinc-600 dark:text-zinc-300 shrink-0">
                      {preview.blast_radius?.files_touched || 1} file ·{' '}
                      <span className="text-emerald-500">+{preview.blast_radius?.lines_added || 0}</span>/
                      <span className="text-rose-500">-{preview.blast_radius?.lines_removed || 0}</span> · Codemod
                    </span>
                  </div>

                  {/* Unified / Split Adaptive Diff (auto-switches cleanly at @3xl / 768px inspector width) */}
                  <div className="overflow-x-auto bg-[#0c0d11] py-2 font-mono text-[12px] leading-[1.55]">
                    {diffRows.map((r, i) => (
                      <div
                        key={i}
                        className={`flex px-3 ${
                          r.type === 'add'
                            ? 'bg-emerald-500/14 text-emerald-200'
                            : r.type === 'del'
                            ? 'bg-rose-500/14 text-rose-200'
                            : r.type === 'hunk'
                            ? 'bg-indigo-500/10 text-indigo-300 text-[11px]'
                            : 'text-zinc-300'
                        }`}
                      >
                        {r.type === 'hunk' ? (
                          <span className="py-0.5">{r.text}</span>
                        ) : (
                          <>
                            <span className="w-8 shrink-0 select-none text-right pr-2 text-zinc-600 tnum">
                              {r.oldLine ?? ''}
                            </span>
                            <span className="w-8 shrink-0 select-none text-right pr-2 text-zinc-600 tnum">
                              {r.newLine ?? ''}
                            </span>
                            <span className="w-4 shrink-0 select-none">
                              {r.type === 'add' ? '+' : r.type === 'del' ? '-' : ' '}
                            </span>
                            <code className="whitespace-pre">{r.text}</code>
                          </>
                        )}
                      </div>
                    ))}
                  </div>

                  {/* Three-Proof Review Gate & Apply Action */}
                  <div className="border-t rg-divider bg-zinc-50/80 dark:bg-white/[0.025] px-3.5 py-2.5 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2 text-[11px]">
                        <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          1. Diff Ready
                        </span>
                        <span className="text-zinc-400">→</span>
                        <span
                          className={`inline-flex items-center gap-1 ${
                            appliedInfo?.verifiedClean
                              ? 'text-emerald-600 dark:text-emerald-400 font-semibold'
                              : 'text-zinc-500'
                          }`}
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          2. Re-Scan {appliedInfo ? (appliedInfo.verifiedClean ? 'Verified' : 'Check') : 'Pending'}
                        </span>
                        <span className="text-zinc-400">→</span>
                        <span
                          className={`inline-flex items-center gap-1 ${
                            testProof?.status === 'passed'
                              ? 'text-emerald-600 dark:text-emerald-400 font-semibold'
                              : testProof?.status === 'failed' || testProof?.status === 'timeout'
                              ? 'text-rose-500 font-semibold'
                              : 'text-zinc-500'
                          }`}
                        >
                          {testProof?.status === 'failed' || testProof?.status === 'timeout' ? (
                            <XCircle className="h-3.5 w-3.5" />
                          ) : (
                            <FlaskConical className="h-3.5 w-3.5" />
                          )}
                          3. Tests{' '}
                          {testProof
                            ? testProof.status === 'passed'
                              ? `Passed (${testProof.duration_ms}ms)`
                              : testProof.status === 'skipped'
                              ? 'Skipped'
                              : 'Failed'
                            : 'Ready'}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {appliedInfo ? (
                          <>
                            <button
                              type="button"
                              onClick={() => handleRunTestProof(false)}
                              disabled={runningTests}
                              className="inline-flex h-7.5 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-indigo-600 dark:text-indigo-300 hover:bg-indigo-500/10 disabled:opacity-50 cursor-pointer"
                            >
                              {runningTests ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FlaskConical className="h-3.5 w-3.5" />}
                              Run Tests
                            </button>
                            <button
                              type="button"
                              onClick={handleRevert}
                              className="inline-flex h-7.5 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-zinc-700 dark:text-zinc-200 hover:bg-zinc-200/70 dark:hover:bg-white/[0.06] cursor-pointer"
                            >
                              <Undo2 className="h-3.5 w-3.5" />
                              Revert Patch
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            onClick={handleApplyAutofix}
                            disabled={applying}
                            className="inline-flex h-7.5 items-center gap-1.5 rounded-lg bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50 cursor-pointer"
                          >
                            {applying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                            Apply &amp; Verify
                          </button>
                        )}
                      </div>
                    </div>

                    {testProof && testProof.output_tail && (
                      <div className="rounded-lg border rg-divider bg-[#0c0d11] px-3 py-2 font-mono text-[11px] text-zinc-300 overflow-x-auto">
                        {testProof.command && (
                          <div className="text-[10.5px] text-zinc-500 mb-1">$ {testProof.command}</div>
                        )}
                        <pre className="whitespace-pre-wrap break-words leading-relaxed">{testProof.output_tail}</pre>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="p-4 bg-zinc-50/70 dark:bg-white/[0.02] space-y-2.5 text-xs">
                  <p className="text-zinc-600 dark:text-zinc-300">{preview?.reason}</p>
                  {preview?.suggested_command && (
                    <div className="flex items-center justify-between gap-2 rounded-lg border rg-divider bg-[#0c0d11] px-3 py-2 font-mono text-[11.5px] text-emerald-300">
                      <code className="truncate">{preview.suggested_command}</code>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard?.writeText(preview.suggested_command || '').catch(() => {})
                          onToast('Copied upgrade command')
                        }}
                        className="text-zinc-400 hover:text-white cursor-pointer"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Remediation Guidance */}
        <div className="rounded-xl border rg-divider bg-zinc-50/60 dark:bg-white/[0.02] p-3.5 space-y-2">
          <div className="flex items-center gap-2 text-xs ui-strong text-zinc-800 dark:text-zinc-100">
            <Wrench className="h-3.5 w-3.5 text-indigo-400" />
            Recommended Fix
          </div>
          <p className="text-[13px] leading-relaxed text-zinc-600 dark:text-zinc-300">
            {finding.remediation || parsed.subtitle || finding.message}
          </p>
        </div>

        {/* Inline Snooze / Not-Useful Popover Forms */}
        {snoozeOpen && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/8 p-3.5 space-y-2.5 animate-fade-up">
            <div className="text-xs ui-strong text-amber-700 dark:text-amber-300">Snooze Finding</div>
            <div className="flex flex-wrap gap-1.5">
              {[7, 30, 90].map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setSnoozeDays(d)}
                  className={`rounded-lg border px-2.5 py-1 text-xs ui-label cursor-pointer ${
                    snoozeDays === d
                      ? 'border-amber-500 bg-amber-500/20 text-amber-700 dark:text-amber-200'
                      : 'rg-divider text-zinc-600 dark:text-zinc-400'
                  }`}
                >
                  {d} days
                </button>
              ))}
            </div>
            <input
              type="text"
              value={snoozeReason}
              onChange={(e) => setSnoozeReason(e.target.value)}
              placeholder="Short rationale (e.g., scheduled for Q2 refactor)…"
              className="w-full rounded-lg border rg-divider bg-white dark:bg-zinc-950 px-2.5 py-1.5 text-xs focus:outline-none"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSnoozeOpen(false)}
                className="px-2.5 py-1 text-xs text-zinc-500 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={async () => {
                  await onTriageAction('snooze', [finding], { days: snoozeDays, reason: snoozeReason })
                  setSnoozeOpen(false)
                }}
                className="rounded-lg bg-amber-600 px-3 py-1 text-xs font-semibold text-white hover:bg-amber-500 cursor-pointer"
              >
                Confirm Snooze
              </button>
            </div>
          </div>
        )}

        {notUsefulOpen && (
          <div className="rounded-xl border border-zinc-500/30 bg-zinc-500/8 p-3.5 space-y-2.5 animate-fade-up">
            <div className="text-xs ui-strong text-zinc-800 dark:text-zinc-200">
              Mark &ldquo;Not Useful&rdquo; (Tricorder FP Telemetry)
            </div>
            <div className="flex flex-wrap gap-1.5">
              {['False positive', 'Test fixture', 'Unclear guidance'].map((tag) => (
                <button
                  key={tag}
                  type="button"
                  onClick={() => setNotUsefulReason(tag)}
                  className={`rounded-lg border px-2.5 py-1 text-xs cursor-pointer ${
                    notUsefulReason === tag
                      ? 'border-indigo-500/50 bg-indigo-500/15 text-indigo-700 dark:text-indigo-200'
                      : 'rg-divider text-zinc-600 dark:text-zinc-400'
                  }`}
                >
                  {tag}
                </button>
              ))}
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setNotUsefulOpen(false)}
                className="px-2.5 py-1 text-xs text-zinc-500 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={async () => {
                  await onTriageAction('not_useful', [finding], { reason: notUsefulReason })
                  setNotUsefulOpen(false)
                }}
                className="rounded-lg bg-zinc-800 dark:bg-zinc-200 px-3 py-1 text-xs font-semibold text-white dark:text-zinc-900 cursor-pointer"
              >
                Dismiss &amp; Log Telemetry
              </button>
            </div>
          </div>
        )}

        {/* Level-2 Scanner Metadata */}
        <div className="grid grid-cols-2 gap-2.5 text-xs">
          <div className="rounded-xl border rg-divider p-3">
            <div className="text-[11px] text-zinc-500">Rule ID</div>
            <div className="mt-0.5 truncate font-mono text-[11.5px] text-zinc-700 dark:text-zinc-300" title={finding.rule_id}>
              {finding.rule_id || `repo-guard/${finding.category}`}
            </div>
          </div>
          <div className="rounded-xl border rg-divider p-3">
            <div className="text-[11px] text-zinc-500">Classification</div>
            <div className="mt-0.5 truncate text-[11.5px] text-zinc-700 dark:text-zinc-300" title={finding.owasp}>
              {finding.owasp || parsed.categoryLabel}
            </div>
          </div>
        </div>

        {finding.related_locations && finding.related_locations.length > 0 && (
          <div className="rounded-xl border rg-divider p-3">
            <div className="text-[11px] ui-label text-zinc-400 mb-1.5 flex items-center gap-1.5">
              <ShieldAlert className="h-3.5 w-3.5" />
              Related Locations
            </div>
            {finding.related_locations.map((rel, i) => (
              <div key={i} className="font-mono text-xs text-zinc-500 dark:text-zinc-400">
                {rel.file}:{rel.line}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Closed-Loop Triage Footer Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t rg-divider bg-zinc-50/80 dark:bg-white/[0.02] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => onTriageAction('baseline', [finding], { reason: 'Baselined from inspector' })}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
            title="Add to .repo-guard-baseline.json (e)"
          >
            <Archive className="h-3.5 w-3.5 text-zinc-400" />
            Baseline
          </button>
          <button
            type="button"
            onClick={() => {
              setNotUsefulOpen(false)
              setSnoozeOpen((v) => !v)
            }}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
            title="Snooze with expiry (s)"
          >
            <Clock className="h-3.5 w-3.5 text-zinc-400" />
            Snooze
          </button>
          <button
            type="button"
            onClick={() => {
              setSnoozeOpen(false)
              setNotUsefulOpen((v) => !v)
            }}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-white/[0.06] cursor-pointer"
            title="Log false-positive rule feedback (n)"
          >
            <ThumbsDown className="h-3.5 w-3.5 text-zinc-400" />
            Not Useful
          </button>
        </div>

        <button
          type="button"
          onClick={() => {
            navigator.clipboard?.writeText(buildAiFixPrompt(finding)).catch(() => {})
            setCopiedPrompt(true)
            onToast('Copied AI fix prompt')
            setTimeout(() => setCopiedPrompt(false), 1500)
          }}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white hover:bg-indigo-500 transition-colors cursor-pointer"
          title="Copy structured AI fix prompt (c)"
        >
          {copiedPrompt ? <Check className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}
          {copiedPrompt ? 'Copied!' : 'Copy AI Prompt'}
        </button>
      </div>
    </div>
  )
}
