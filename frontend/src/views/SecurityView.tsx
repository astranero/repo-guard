import React, { useMemo } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Cpu,
  MinusCircle,
  ShieldCheck,
  ShieldOff,
  ThumbsDown,
} from 'lucide-react'
import type { SpaReport } from '../types'
import { SECURITY_CATEGORIES, computeControls, type ControlStatus } from '../lib/format'
import { MetricTile } from '../components/MetricTile'

interface SecurityViewProps {
  report: SpaReport
  onFilterIssues: (opts: { category?: string; query?: string }) => void
}

const CONTROL_TONE: Record<ControlStatus['status'], { Icon: typeof CheckCircle2; cls: string }> = {
  pass: { Icon: CheckCircle2, cls: 'bg-emerald-500/12 text-emerald-600 dark:text-emerald-400 border-emerald-500/25' },
  fail: { Icon: AlertCircle, cls: 'bg-rose-500/12 text-rose-600 dark:text-rose-400 border-rose-500/25' },
  warn: { Icon: AlertTriangle, cls: 'bg-amber-500/12 text-amber-600 dark:text-amber-400 border-amber-500/25' },
  skipped: { Icon: MinusCircle, cls: 'bg-zinc-500/10 text-[var(--ink-3)] border-zinc-500/20' },
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

function formatSastBridgeSummary(report: SpaReport): { value: string; mode: string } {
  const activeOss = report.ai_guard?.bridges?.active_oss || []
  if (activeOss.length > 0) {
    const extra = activeOss.length > 3 ? ` +${activeOss.length - 3}` : ''
    return { value: `${activeOss.length} OSS`, mode: `OSS: ${activeOss.slice(0, 3).join(', ')}${extra}` }
  }
  const mode = report.metadata?.semgrep_skipped ? 'Built-in fallback' : 'Opengrep/Semgrep active'
  return { value: 'Built-in', mode }
}

const SecurityCoverageCards: React.FC<{ report: SpaReport; secCount: number; highs: number; meds: number }> = ({
  report,
  secCount,
  highs,
  meds,
}) => {
  const ai = report.ai_guard || {}
  const secTone = highs ? 'text-rose-500' : secCount ? 'text-amber-500' : 'text-emerald-500'
  const sast = formatSastBridgeSummary(report)
  const secSub = secCount ? `${highs} high · ${meds} medium` : 'All checks clear'
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
      <MetricTile label="SAST & OSS Bridges" value={sast.value} tone="text-emerald-500" sub={`OWASP 2025 · ${sast.mode}`} icon={<ShieldCheck className="h-4 w-4 text-emerald-500" />} />
      <MetricTile label="AI & Prompt Guard" value={ai.unicode_files_checked || 0} tone="text-[var(--ink-1)]" sub={`files · ${plural(ai.ai_rule_files_checked || 0, 'rule file', 'rule files')}`} icon={<Bot className="h-4 w-4 text-indigo-400" />} />
      <MetricTile label="Agent & MCP Audit" value={ai.mcp_servers_checked || 0} tone="text-[var(--ink-1)]" sub={`MCP ${plural(ai.mcp_servers_checked || 0, 'server', 'servers')} · ${plural(ai.agent_hooks_checked || 0, 'hook', 'hooks')}`} icon={<Cpu className="h-4 w-4 text-violet-400" />} />
      <MetricTile label="Security Findings" value={secCount} tone={secTone} sub={secSub} icon={<ShieldOff className={`h-4 w-4 ${secTone}`} />} />
    </div>
  )
}

function formatTaintHeader(taint: NonNullable<NonNullable<SpaReport['ai_guard']>['taint']>) {
  const bh = taint.boundary_honesty
  const isV4 = taint.engine === 'polyglot_stack_graph_v4'
  const langs = taint.languages?.length ? ` · ${taint.languages.join(', ')}` : ''
  const covPct = bh?.call_resolution_pct ?? bh?.static_coverage_pct
  const callFrac = bh?.total_calls_count ? ` (${bh.resolved_calls_count ?? 0}/${bh.total_calls_count})` : ''
  return {
    title: isV4 ? 'Polyglot Stack-Graph Taint & Boundary Honesty (v4.0)' : 'Cross-File Taint & Boundary Honesty Ledger',
    sub: `${isV4 ? 'Tree-sitter stack-graph summary taint' : '2-pass summary taint'} across ${taint.files_scanned} files (${taint.functions_summarized} functions${langs})`,
    covBadge: typeof covPct === 'number' ? `Call resolution ${covPct}%${callFrac}` : null,
  }
}

const TaintLedgerSection: React.FC<{ taint: NonNullable<SpaReport['ai_guard']>['taint'] }> = ({ taint }) => {
  if (!taint) return null
  const bh = taint.boundary_honesty
  const hdr = formatTaintHeader(taint)
  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">{hdr.title}</h2>
          <p className="text-xs text-[var(--ink-3)]">{hdr.sub}</p>
        </div>
        <div className="flex items-center gap-2 text-xs tnum">
          <span
            className={`rounded-md border px-2 py-0.5 font-semibold ${
              taint.cross_file_count > 0 ? 'border-rose-500/35 bg-rose-500/10 text-rose-500' : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-500'
            }`}
          >
            {taint.cross_file_count} cross-file taint flow{taint.cross_file_count === 1 ? '' : 's'}
          </span>
          {hdr.covBadge && (
            <span className="rounded-md border rg-divider bg-[var(--l2)] px-2 py-0.5 text-[var(--ink-2)]">
              {hdr.covBadge}
            </span>
          )}
        </div>
      </div>

      {bh && bh.total_warnings > 0 ? (
        <div className="space-y-1.5">
          <div className="text-[11px] ui-label text-amber-500">
            {bh.total_warnings} unanalyzable dynamic boundary point{bh.total_warnings === 1 ? '' : 's'} across {bh.files_with_boundaries} file(s):
          </div>
          <div className="max-h-44 overflow-y-auto rounded-xl border rg-divider divide-y rg-divider">
            {bh.warnings.slice(0, 12).map((w, idx) => (
              <div key={`${w.file}:${w.line}:${idx}`} className="flex items-center justify-between gap-3 px-3 py-2 text-xs">
                <div className="min-w-0">
                  <span className="font-mono text-[11.5px] text-amber-400">{w.file}:{w.line}</span>
                  <span className="mx-1.5 text-[var(--ink-3)]">·</span>
                  <span className="text-[var(--ink-2)]">{w.detail}</span>
                </div>
                <span className="shrink-0 rounded bg-amber-500/12 px-1.5 py-0.5 font-mono text-[10px] text-amber-400">{w.symbol}</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="flex items-center gap-2 text-xs text-emerald-500">
          <CheckCircle2 className="h-4 w-4" />
          No dynamic reflection, raw ORM, or unsafe deserialization boundaries detected.
        </div>
      )}
    </section>
  )
}

const SecurityControlsGrid: React.FC<{
  controls: ControlStatus[]
  onFilterCategory: (category: string) => void
}> = ({ controls, onFilterCategory }) => (
  <section>
    <div className="mb-2.5">
      <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">OWASP 2025 &amp; Agentic AI Controls</h2>
      <p className="text-xs text-[var(--ink-3)]">Click any domain to inspect matching findings</p>
    </div>
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
      {controls.map((c) => {
        const { Icon, cls } = CONTROL_TONE[c.status]
        return (
          <button
            key={c.id}
            type="button"
            onClick={() => onFilterCategory(c.category)}
            className="rg-card rg-card-hover flex items-start justify-between gap-3 rounded-2xl p-4 text-left cursor-pointer"
          >
            <div className="min-w-0">
              <div className="text-[13.5px] ui-strong text-[var(--ink-1)]">{c.title}</div>
              <p className="mt-1 text-xs text-[var(--ink-3)]">{c.description}</p>
            </div>
            <span className={`inline-flex shrink-0 items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-semibold ${cls}`}>
              <Icon className="h-3.5 w-3.5" />
              {c.statusLabel}
            </span>
          </button>
        )
      })}
    </div>
  </section>
)

const NoisyRulesCard: React.FC<{
  noisyRules: NonNullable<NonNullable<SpaReport['rule_feedback']>['noisy_rules']>
}> = ({ noisyRules }) => {
  if (noisyRules.length === 0) return null
  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 border-amber-500/30">
      <div className="mb-2.5 flex items-center gap-2">
        <ThumbsDown className="h-4 w-4 text-amber-500" />
        <div>
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">High-Noise Rules (Tricorder Telemetry)</h2>
          <p className="text-xs text-[var(--ink-3)]">Rules exceeding 10% dismissal rate in .repo-guard/rule-feedback.jsonl</p>
        </div>
      </div>
      <div className="divide-y rg-divider">
        {noisyRules.map((nr) => (
          <div key={nr.rule_id} className="flex items-center justify-between gap-3 py-2 text-xs">
            <span className="font-mono text-[var(--ink-1)]">{nr.rule_id}</span>
            <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-amber-500 tnum">
              {nr.mute_rate_pct}% dismissed ({nr.dismissed}/{nr.total_seen})
            </span>
          </div>
        ))}
      </div>
    </section>
  )
}

const CweBreakdownCard: React.FC<{
  cweBreakdown: Array<[string, number]>
  onFilterQuery: (query: string) => void
}> = ({ cweBreakdown, onFilterQuery }) => {
  const maxCwe = cweBreakdown[0]?.[1] || 1
  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5">
      <div className="mb-3">
        <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">CWE Weakness Breakdown</h2>
        <p className="text-xs text-[var(--ink-3)]">Click any CWE identifier to filter matching issues</p>
      </div>
      {cweBreakdown.length === 0 ? (
        <div className="flex items-center gap-2 py-1 text-xs font-medium text-emerald-500">
          <CheckCircle2 className="h-4 w-4" />
          Zero CWE security weaknesses detected.
        </div>
      ) : (
        <div className="space-y-2">
          {cweBreakdown.map(([cwe, count]) => (
            <button
              key={cwe}
              type="button"
              onClick={() => onFilterQuery(cwe)}
              className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 hover:bg-[var(--l2)] cursor-pointer"
            >
              <span className="w-24 shrink-0 text-left font-mono text-xs font-semibold text-violet-400">{cwe}</span>
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-[var(--l2)]">
                <div className="h-full rounded-full bg-violet-500" style={{ width: `${(count / maxCwe) * 100}%` }} />
              </div>
              <span className="w-8 text-right text-xs font-bold text-[var(--ink-2)] tnum">{count}</span>
            </button>
          ))}
        </div>
      )}
    </section>
  )
}

export const SecurityView: React.FC<SecurityViewProps> = ({ report, onFilterIssues }) => {
  const secFindings = useMemo(
    () => (report.findings || []).filter((f) => SECURITY_CATEGORIES.has(f.category)),
    [report.findings]
  )
  const controls = useMemo(() => computeControls(report), [report])
  const cweBreakdown = useMemo(() => {
    const map = new Map<string, number>()
    for (const f of secFindings) if (f.cwe) map.set(f.cwe, (map.get(f.cwe) || 0) + 1)
    return Array.from(map.entries()).sort((a, b) => b[1] - a[1])
  }, [secFindings])

  const highs = secFindings.filter((f) => f.severity === 'critical' || f.severity === 'high').length
  const meds = secFindings.filter((f) => f.severity === 'medium').length
  const noisyRules = report.rule_feedback?.noisy_rules || []

  return (
    <div className="space-y-5 animate-fade-up">
      <SecurityCoverageCards report={report} secCount={secFindings.length} highs={highs} meds={meds} />
      <SecurityControlsGrid controls={controls} onFilterCategory={(category) => onFilterIssues({ category })} />
      <NoisyRulesCard noisyRules={noisyRules} />
      <TaintLedgerSection taint={report.ai_guard?.taint} />
      <CweBreakdownCard cweBreakdown={cweBreakdown} onFilterQuery={(query) => onFilterIssues({ query })} />
    </div>
  )
}
