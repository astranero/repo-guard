import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Archive,
  ArrowLeft,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  ExternalLink,
  FileCode2,
  Maximize2,
  Minimize2,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  Wand2,
  Wrench,
} from 'lucide-react'
import type { AutofixPreview, CodeLine, EditorScheme, FileContext, Finding, TestProofResult } from '../types'
import { buildAiFixPrompt, buildEditorUrl, parseFinding } from '../lib/format'
import { authJsonHeaders } from '../lib/api'
import { AutofixDiffPanel, CodeContextPanel, parseUnifiedDiff } from './inspector/CodeAndDiffPanels'
import { NotUsefulInlineForm, SnoozeInlineForm } from './inspector/TriageInlineForms'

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

const EMPTY_LINES: CodeLine[] = []
const FILE_CTX_CACHE_MAX = 40
const fileCtxCache = new Map<string, FileContext | null>()

const SEVERITY_BADGE_CLS: Record<Finding['severity'], string> = {
  critical: 'bg-red-600/15 text-red-700 dark:text-red-300 border-red-600/35',
  high: 'bg-rose-500/12 text-rose-600 dark:text-rose-400 border-rose-500/30',
  medium: 'bg-amber-500/12 text-amber-700 dark:text-amber-400 border-amber-500/30',
  low: 'bg-sky-500/12 text-sky-700 dark:text-sky-400 border-sky-500/30',
  info: 'bg-[var(--l2)] text-[var(--ink-2)] border-[var(--hairline-strong)]',
}

function lruGet(key: string): FileContext | null | undefined {
  if (!fileCtxCache.has(key)) return undefined
  const val = fileCtxCache.get(key) ?? null
  fileCtxCache.delete(key)
  fileCtxCache.set(key, val)
  return val
}

function lruSet(key: string, val: FileContext | null): void {
  if (fileCtxCache.has(key)) fileCtxCache.delete(key)
  else if (fileCtxCache.size >= FILE_CTX_CACHE_MAX) {
    const oldest = fileCtxCache.keys().next().value
    if (oldest !== undefined) fileCtxCache.delete(oldest)
  }
  fileCtxCache.set(key, val)
}

function invalidateFileCache(projectPath: string, file: string): void {
  const prefix = `${projectPath}|${file}|`
  for (const k of Array.from(fileCtxCache.keys())) {
    if (k.startsWith(prefix)) fileCtxCache.delete(k)
  }
}

function useCopyFeedback(resetKey: string, durationMs: number) {
  const [copied, setCopied] = useState(false)
  const timerRef = useRef<number | undefined>(undefined)

  useEffect(() => {
    window.clearTimeout(timerRef.current)
    setCopied(false)
    return () => window.clearTimeout(timerRef.current)
  }, [resetKey])

  const trigger = useCallback(() => {
    window.clearTimeout(timerRef.current)
    setCopied(true)
    timerRef.current = window.setTimeout(() => setCopied(false), durationMs)
  }, [durationMs])

  return [copied, trigger] as const
}

function useInspectorContext(finding: Finding | null, projectPath: string, refreshTick: number) {
  const [fileCtx, setFileCtx] = useState<FileContext | null>(null)
  const [loadingCode, setLoadingCode] = useState(false)
  const file = finding?.file || ''
  const line = finding?.line || 0

  useEffect(() => {
    if (!projectPath || !file) {
      setFileCtx(null)
      setLoadingCode(false)
      return
    }
    const lineArg = line || 1
    const radius = line > 0 ? 11 : 15
    const cacheKey = `${projectPath}|${file}|${lineArg}|${radius}`
    const cached = lruGet(cacheKey)
    if (cached !== undefined) {
      setFileCtx(cached)
      setLoadingCode(false)
      return
    }

    const ctrl = new AbortController()
    setLoadingCode(true)
    const params = new URLSearchParams({ project: projectPath, file, line: String(lineArg), radius: String(radius) })
    fetch(`/api/file?${params.toString()}`, { signal: ctrl.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((data: FileContext | null) => {
        if (ctrl.signal.aborted) return
        const valid = data?.ok ? data : null
        lruSet(cacheKey, valid)
        setFileCtx(valid)
      })
      .catch(() => {
        if (!ctrl.signal.aborted) setFileCtx(null)
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoadingCode(false)
      })
    return () => ctrl.abort()
  }, [file, line, projectPath, refreshTick])

  return { fileCtx, loadingCode }
}

function useAutofixWorkflow(opts: {
  finding: Finding | null
  findingKey: string
  projectPath: string
  onFixApplied: (revertId: string, file: string, verifiedClean: boolean) => void
  onFileMutated: (file: string) => void
  onToast: (msg: string) => void
}) {
  const { finding, findingKey, projectPath, onFixApplied, onFileMutated, onToast } = opts
  const [viewMode, setViewMode] = useState<'code' | 'diff'>('code')
  const [preview, setPreview] = useState<AutofixPreview | null>(null)
  const [loadingDiff, setLoadingDiff] = useState(false)
  const [applying, setApplying] = useState(false)
  const [appliedInfo, setAppliedInfo] = useState<{ revertId: string; verifiedClean: boolean } | null>(null)
  const [runningTests, setRunningTests] = useState(false)
  const [testProof, setTestProof] = useState<TestProofResult | null>(null)
  const diffAbortRef = useRef<AbortController | null>(null)
  const diffSeqRef = useRef(0)

  useEffect(() => {
    diffAbortRef.current?.abort()
    diffAbortRef.current = null
    diffSeqRef.current += 1
    setViewMode('code')
    setPreview(null)
    setLoadingDiff(false)
    setAppliedInfo(null)
    setTestProof(null)
    return () => {
      diffAbortRef.current?.abort()
      diffAbortRef.current = null
      diffSeqRef.current += 1
    }
  }, [findingKey])

  const loadAutofixPreview = useCallback(async () => {
    if (!finding || !projectPath) return
    diffAbortRef.current?.abort()
    const ctrl = new AbortController()
    diffAbortRef.current = ctrl
    const seq = ++diffSeqRef.current
    setViewMode('diff')
    setLoadingDiff(true)
    try {
      const res = await fetch('/api/autofix/preview', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ project: projectPath, finding }),
        signal: ctrl.signal,
      })
      const data = (await res.json()) as AutofixPreview
      if (ctrl.signal.aborted || seq !== diffSeqRef.current) return
      setPreview(data)
    } catch {
      if (ctrl.signal.aborted || seq !== diffSeqRef.current) return
      setPreview({ ok: false, available: false, reason: 'Could not compute autofix preview.' })
    } finally {
      if (!ctrl.signal.aborted && seq === diffSeqRef.current) setLoadingDiff(false)
    }
  }, [finding, projectPath])

  const handleApplyAutofix = useCallback(async () => {
    if (!preview?.available || !preview.file || !preview.new_text || !preview.file_sha256) return
    const seq = diffSeqRef.current
    setApplying(true)
    try {
      const res = await fetch('/api/autofix/apply', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ project: projectPath, file: preview.file, new_text: preview.new_text, expected_sha256: preview.file_sha256 }),
      })
      const data = await res.json()
      if (seq !== diffSeqRef.current) return
      if (res.status === 409) {
        onToast('File changed on disk — refreshing preview')
        await loadAutofixPreview()
        return
      }
      if (!res.ok || !data.ok) {
        onToast(data.error || 'Autofix apply failed')
        return
      }
      onFileMutated(preview.file)
      setAppliedInfo({ revertId: data.revert_id, verifiedClean: Boolean(data.verified_clean) })
      onFixApplied(data.revert_id, preview.file, Boolean(data.verified_clean))
    } finally {
      setApplying(false)
    }
  }, [preview, projectPath, loadAutofixPreview, onFileMutated, onFixApplied, onToast])

  const handleRevert = useCallback(async () => {
    if (!appliedInfo) return
    const res = await fetch('/api/autofix/revert', {
      method: 'POST',
      headers: authJsonHeaders(),
      body: JSON.stringify({ revert_id: appliedInfo.revertId }),
    })
    if (res.ok) {
      if (preview?.file) onFileMutated(preview.file)
      setAppliedInfo(null)
      setTestProof(null)
      onToast('Reverted autofix cleanly')
      await loadAutofixPreview()
    }
  }, [appliedInfo, preview?.file, onFileMutated, onToast, loadAutofixPreview])

  const handleRunTestProof = useCallback(async () => {
    if (!preview?.file || !projectPath) return
    const seq = diffSeqRef.current
    setRunningTests(true)
    try {
      const res = await fetch('/api/autofix/verify-tests', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ project: projectPath, file: preview.file, revert_id: appliedInfo?.revertId || '', auto_revert_on_fail: false }),
      })
      const data = (await res.json()) as TestProofResult
      if (seq !== diffSeqRef.current) return
      setTestProof(data)
      onToast(data.status === 'passed' ? `Local tests passed (${data.duration_ms}ms)` : data.output_tail || 'Test verification complete')
    } catch {
      if (seq === diffSeqRef.current) onToast('Could not run local test proof')
    } finally {
      setRunningTests(false)
    }
  }, [preview?.file, projectPath, appliedInfo?.revertId, onToast])

  return {
    viewMode, setViewMode, preview, loadingDiff, applying, appliedInfo, runningTests, testProof,
    loadAutofixPreview, handleApplyAutofix, handleRevert, handleRunTestProof,
  }
}

const InspectorHeader: React.FC<{
  finding: Finding
  categoryLabel: string
  index: number
  total: number
  isMobileDrillIn: boolean
  focusMode: boolean
  onBack: () => void
  onPrev: () => void
  onNext: () => void
  onToggleFocus: () => void
}> = ({ finding, categoryLabel, index, total, isMobileDrillIn, focusMode, onBack, onPrev, onNext, onToggleFocus }) => (
  <div className="flex flex-wrap items-center justify-between gap-2 border-b rg-divider px-4 py-2.5 bg-[var(--l0)]/60">
    <div className="flex items-center gap-2 min-w-0">
      {isMobileDrillIn && (
        <button type="button" onClick={onBack} className="inline-flex h-7 items-center gap-1 rounded-lg border rg-divider px-2 text-xs ui-label text-[var(--ink-1)] hover:bg-[var(--l2)] cursor-pointer">
          <ArrowLeft className="h-3.5 w-3.5" />Back
        </button>
      )}
      <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide ${SEVERITY_BADGE_CLS[finding.severity] || SEVERITY_BADGE_CLS.info}`}>
        {finding.severity}
      </span>
      <span className="rounded-md border rg-divider px-2 py-0.5 text-[11px] ui-label text-[var(--ink-2)]">{categoryLabel}</span>
      {finding.cwe && (
        <span className="rounded-md bg-violet-500/14 px-2 py-0.5 font-mono text-[10.5px] font-semibold text-violet-600 dark:text-violet-300">
          {finding.cwe}
        </span>
      )}
    </div>

    <div className="flex items-center gap-1.5">
      {total > 1 && (
        <div className="inline-flex items-center rounded-lg border rg-divider">
          <button type="button" onClick={onPrev} className="inline-flex h-7 w-7 items-center justify-center text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer" title="Previous (k)">
            <ChevronLeft className="h-3.5 w-3.5" />
          </button>
          <span className="px-1.5 font-mono text-[11px] text-[var(--ink-3)] tnum">{index + 1}/{total}</span>
          <button type="button" onClick={onNext} className="inline-flex h-7 w-7 items-center justify-center text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer" title="Next (j)">
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
      <button
        type="button"
        onClick={onToggleFocus}
        className="inline-flex h-7 w-7 items-center justify-center rounded-lg border rg-divider text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer"
        title={focusMode ? 'Exit Focus Mode (z)' : 'Full-Screen Focus Mode (z)'}
      >
        {focusMode ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
      </button>
    </div>
  </div>
)

const InspectorFooter: React.FC<{
  finding: Finding
  copiedPrompt: boolean
  onBaseline: () => void
  onToggleSnooze: () => void
  onToggleNotUseful: () => void
  onCopyPrompt: () => void
}> = ({ copiedPrompt, onBaseline, onToggleSnooze, onToggleNotUseful, onCopyPrompt }) => (
  <div className="flex flex-wrap items-center justify-between gap-2 border-t rg-divider bg-[var(--l0)]/70 px-4 py-2.5">
    <div className="flex flex-wrap items-center gap-1.5">
      <button type="button" onClick={onBaseline} className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer" title="Add to .repo-guard-baseline.json (e)">
        <Archive className="h-3.5 w-3.5 text-[var(--ink-3)]" />Baseline
      </button>
      <button type="button" onClick={onToggleSnooze} className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer" title="Snooze with expiry (s)">
        <Clock className="h-3.5 w-3.5 text-[var(--ink-3)]" />Snooze
      </button>
      <button type="button" onClick={onToggleNotUseful} className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer" title="Log false-positive rule feedback (n)">
        <ThumbsDown className="h-3.5 w-3.5 text-[var(--ink-3)]" />Not Useful
      </button>
    </div>

    <button
      type="button"
      onClick={onCopyPrompt}
      className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white hover:bg-indigo-500 transition-colors cursor-pointer"
      title="Copy structured AI fix prompt (c)"
    >
      {copiedPrompt ? <Check className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}
      {copiedPrompt ? 'Copied!' : 'Copy AI Prompt'}
    </button>
  </div>
)

const EmptyInspectorState: React.FC = () => (
  <div className="flex h-full min-h-[420px] flex-col items-center justify-center p-8 text-center">
    <FileCode2 className="h-8 w-8 text-[var(--ink-3)]/50 mb-3" />
    <p className="text-sm ui-label text-[var(--ink-2)]">Select an issue to inspect</p>
    <p className="mt-1 text-xs text-[var(--ink-3)]">
      Use <kbd className="rounded bg-[var(--l2)] px-1.5 py-0.5 font-mono text-[10px]">j</kbd> /{' '}
      <kbd className="rounded bg-[var(--l2)] px-1.5 py-0.5 font-mono text-[10px]">k</kbd> to step through the queue.
    </p>
  </div>
)

export const FindingInspector: React.FC<FindingInspectorProps> = (props) => {
  const { finding, projectPath, editorScheme, onTriageAction, onFixApplied, onToast } = props
  const findingKey = finding ? `${finding.fingerprint || ''}|${finding.file}|${finding.line}` : ''
  const [refreshTick, setRefreshTick] = useState(0)
  const { fileCtx, loadingCode } = useInspectorContext(finding, projectPath, refreshTick)
  const [snoozeOpen, setSnoozeOpen] = useState(false)
  const [snoozeDays, setSnoozeDays] = useState(30)
  const [snoozeReason, setSnoozeReason] = useState('')
  const [notUsefulOpen, setNotUsefulOpen] = useState(false)
  const [notUsefulReason, setNotUsefulReason] = useState('False positive')
  const [copiedPrompt, triggerCopiedPrompt] = useCopyFeedback(findingKey, 1500)
  const [copiedLoc, triggerCopiedLoc] = useCopyFeedback(findingKey, 1400)

  const handleFileMutated = useCallback(
    (file: string) => {
      invalidateFileCache(projectPath, file)
      setRefreshTick((n) => n + 1)
    },
    [projectPath]
  )

  const autofix = useAutofixWorkflow({ finding, findingKey, projectPath, onFixApplied, onFileMutated: handleFileMutated, onToast })

  useEffect(() => {
    setSnoozeOpen(false)
    setNotUsefulOpen(false)
  }, [findingKey])

  const diffRows = useMemo(() => (autofix.preview?.diff_lines ? parseUnifiedDiff(autofix.preview.diff_lines) : []), [autofix.preview?.diff_lines])
  const parsed = useMemo(() => (finding ? parseFinding(finding) : null), [finding])

  if (!finding || !parsed) return <EmptyInspectorState />

  const lines: CodeLine[] = fileCtx?.lines || finding.snippet || EMPTY_LINES
  const editorUrl = buildEditorUrl(editorScheme, projectPath, finding.file, finding.line)

  return (
    <div className="@container/inspector flex h-full flex-col overflow-hidden">
      <InspectorHeader
        finding={finding} categoryLabel={parsed.categoryLabel} index={props.index} total={props.total}
        isMobileDrillIn={props.isMobileDrillIn} focusMode={props.focusMode} onBack={props.onBack}
        onPrev={props.onPrev} onNext={props.onNext} onToggleFocus={props.onToggleFocus}
      />

      <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
        <div>
          <h2 className="text-[16px] ui-strong leading-snug tracking-tight text-[var(--ink-1)]">{parsed.title}</h2>
          {parsed.fixPill && (
            <div className="mt-2">
              <span className="inline-flex items-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-xs font-semibold text-emerald-600 dark:text-emerald-300">
                {parsed.fixPill}
              </span>
            </div>
          )}

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border rg-divider bg-[var(--l0)]/70 px-3 py-2">
            <button
              type="button"
              onClick={() => props.onFilterFile(finding.file)}
              className="inline-flex items-center gap-2 min-w-0 font-mono text-xs text-indigo-500 dark:text-indigo-400 hover:underline cursor-pointer"
              title="Filter queue to this file"
            >
              <FileCode2 className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{parsed.location}</span>
            </button>
            <div className="flex items-center gap-1 shrink-0">
              <a
                href={editorUrl}
                onClick={() => onToast(`Opening in ${editorScheme}…`)}
                className="inline-flex h-6.5 items-center gap-1 rounded-md border rg-divider px-2 text-[11px] ui-label text-[var(--ink-2)] hover:border-indigo-500/40 hover:text-indigo-400 transition-colors"
                title={`Open in ${editorScheme} (o)`}
              >
                <ExternalLink className="h-3 w-3" />Open in IDE
              </a>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard?.writeText(parsed.location).catch(() => {})
                  triggerCopiedLoc()
                  onToast(`Copied ${parsed.location}`)
                }}
                className="inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer"
              >
                {copiedLoc ? <Check className="h-3 w-3 text-emerald-500" /> : <Copy className="h-3 w-3" />}
                {copiedLoc ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
        </div>

        <div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div className="inline-flex rounded-lg border rg-divider bg-[var(--l0)] p-0.5">
              <button
                type="button"
                onClick={() => autofix.setViewMode('code')}
                className={`inline-flex h-6.5 items-center gap-1.5 rounded-md px-2.5 text-[11.5px] ui-label cursor-pointer ${
                  autofix.viewMode === 'code' ? 'bg-[var(--l2)] text-[var(--ink-1)]' : 'text-[var(--ink-3)] hover:text-[var(--ink-1)]'
                }`}
              >
                <FileCode2 className="h-3.5 w-3.5" />Source Context
              </button>
              <button
                type="button"
                onClick={autofix.loadAutofixPreview}
                className={`inline-flex h-6.5 items-center gap-1.5 rounded-md px-2.5 text-[11.5px] ui-label cursor-pointer ${
                  autofix.viewMode === 'diff' ? 'bg-[var(--l2)] text-[var(--ink-1)]' : 'text-[var(--ink-3)] hover:text-[var(--ink-1)]'
                }`}
              >
                <Wand2 className="h-3.5 w-3.5 text-indigo-400" />Autofix Diff
              </button>
            </div>
            {fileCtx && autofix.viewMode === 'code' && (
              <span className="font-mono text-[11px] text-[var(--ink-3)] tnum">{fileCtx.language} · {fileCtx.total_lines} lines</span>
            )}
          </div>

          {autofix.viewMode === 'code' ? (
            <CodeContextPanel lines={lines} loading={loadingCode} />
          ) : (
            <AutofixDiffPanel
              preview={autofix.preview} diffRows={diffRows} loading={autofix.loadingDiff}
              applying={autofix.applying} appliedInfo={autofix.appliedInfo}
              runningTests={autofix.runningTests} testProof={autofix.testProof}
              onApply={autofix.handleApplyAutofix} onRevert={autofix.handleRevert}
              onRunTests={autofix.handleRunTestProof}
              onCopyCmd={(cmd) => {
                navigator.clipboard?.writeText(cmd).catch(() => {})
                onToast('Copied upgrade command')
              }}
            />
          )}
        </div>

        <div className="rounded-xl border rg-divider bg-[var(--l0)]/60 p-3.5 space-y-2">
          <div className="flex items-center gap-2 text-xs ui-strong text-[var(--ink-1)]">
            <Wrench className="h-3.5 w-3.5 text-indigo-400" />Recommended Fix
          </div>
          <p className="text-[13px] leading-relaxed text-[var(--ink-2)]">{finding.remediation || parsed.subtitle || finding.message}</p>
        </div>

        {snoozeOpen && (
          <SnoozeInlineForm
            days={snoozeDays} reason={snoozeReason} onDaysChange={setSnoozeDays} onReasonChange={setSnoozeReason}
            onCancel={() => setSnoozeOpen(false)}
            onConfirm={async () => {
              await onTriageAction('snooze', [finding], { days: snoozeDays, reason: snoozeReason })
              setSnoozeOpen(false)
            }}
          />
        )}

        {notUsefulOpen && (
          <NotUsefulInlineForm
            reason={notUsefulReason} onReasonChange={setNotUsefulReason}
            onCancel={() => setNotUsefulOpen(false)}
            onConfirm={async () => {
              await onTriageAction('not_useful', [finding], { reason: notUsefulReason })
              setNotUsefulOpen(false)
            }}
          />
        )}

        <div className="grid grid-cols-2 gap-2.5 text-xs">
          <div className="rounded-xl border rg-divider p-3">
            <div className="text-[11px] text-[var(--ink-3)]">Rule ID</div>
            <div className="mt-0.5 truncate font-mono text-[11.5px] text-[var(--ink-2)]" title={finding.rule_id}>
              {finding.rule_id || `repo-guard/${finding.category}`}
            </div>
          </div>
          <div className="rounded-xl border rg-divider p-3">
            <div className="text-[11px] text-[var(--ink-3)]">Classification</div>
            <div className="mt-0.5 truncate text-[11.5px] text-[var(--ink-2)]" title={finding.owasp}>
              {finding.owasp || parsed.categoryLabel}
            </div>
          </div>
        </div>

        {(finding.related_locations?.length || 0) > 0 && (
          <div className="rounded-xl border rg-divider p-3">
            <div className="text-[11px] ui-label text-[var(--ink-3)] mb-1.5 flex items-center gap-1.5">
              <ShieldAlert className="h-3.5 w-3.5" />Related Locations
            </div>
            {finding.related_locations!.map((rel, i) => (
              <div key={i} className="font-mono text-xs text-[var(--ink-2)]">{rel.file}:{rel.line}</div>
            ))}
          </div>
        )}
      </div>

      <InspectorFooter
        finding={finding} copiedPrompt={copiedPrompt}
        onBaseline={() => onTriageAction('baseline', [finding], { reason: 'Baselined from inspector' })}
        onToggleSnooze={() => { setNotUsefulOpen(false); setSnoozeOpen((v) => !v) }}
        onToggleNotUseful={() => { setSnoozeOpen(false); setNotUsefulOpen((v) => !v) }}
        onCopyPrompt={() => {
          navigator.clipboard?.writeText(buildAiFixPrompt(finding)).catch(() => {})
          triggerCopiedPrompt()
          onToast('Copied AI fix prompt')
        }}
      />
    </div>
  )
}
