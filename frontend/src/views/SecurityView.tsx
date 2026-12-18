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
import { SECURITY_CATEGORIES, computeControls } from '../lib/format'

interface SecurityViewProps {
  report: SpaReport
  onFilterIssues: (opts: { category?: string; query?: string }) => void
}

export const SecurityView: React.FC<SecurityViewProps> = ({ report, onFilterIssues }) => {
  const secFindings = useMemo(
    () => (report.findings || []).filter((f) => SECURITY_CATEGORIES.has(f.category)),
    [report.findings]
  )
  const controls = useMemo(() => computeControls(report), [report])
  const cweBreakdown = useMemo(() => {
    const map = new Map<string, number>()
    for (const f of secFindings) {
      if (f.cwe) map.set(f.cwe, (map.get(f.cwe) || 0) + 1)
    }
    return Array.from(map.entries()).sort((a, b) => b[1] - a[1])
  }, [secFindings])

  const ai = report.ai_guard || {}
  const taint = ai.taint
  const bh = taint?.boundary_honesty
  const highs = secFindings.filter((f) => f.severity === 'high').length
  const meds = secFindings.filter((f) => f.severity === 'medium').length
  const rulesCnt = ai.ai_rule_files_checked || 0
  const mcpCnt = ai.mcp_servers_checked || 0
  const hookCnt = ai.agent_hooks_checked || 0
  const uniCnt = ai.unicode_files_checked || 0
  const maxCwe = cweBreakdown[0]?.[1] || 1
  const noisyRules = report.rule_feedback?.noisy_rules || []

  return (
    <div className="space-y-5 animate-fade-up">
      {/* 4 Coverage Stat Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rg-card rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-[var(--ink-3)]">Built-in SAST</span>
            <ShieldCheck className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-1.5 text-xl font-bold text-emerald-500">Active</div>
          <div className="mt-0.5 text-[11px] text-[var(--ink-3)]">
            OWASP 2025 · {report.metadata?.semgrep_skipped ? 'Offline' : 'Semgrep active'}
          </div>
        </div>

        <div className="rg-card rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-[var(--ink-3)]">AI &amp; Prompt Guard</span>
            <Bot className="h-4 w-4 text-indigo-400" />
          </div>
          <div className="mt-1.5 text-xl font-bold text-[var(--ink-1)] tnum">{uniCnt}</div>
          <div className="mt-0.5 text-[11px] text-[var(--ink-3)]">
            files · {rulesCnt} rule {rulesCnt === 1 ? 'file' : 'files'}
          </div>
        </div>

        <div className="rg-card rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-[var(--ink-3)]">Agent &amp; MCP Audit</span>
            <Cpu className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-1.5 text-xl font-bold text-[var(--ink-1)] tnum">{mcpCnt}</div>
          <div className="mt-0.5 text-[11px] text-[var(--ink-3)]">
            MCP {mcpCnt === 1 ? 'server' : 'servers'} · {hookCnt} {hookCnt === 1 ? 'hook' : 'hooks'}
          </div>
        </div>

        <div className="rg-card rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-[var(--ink-3)]">Security Findings</span>
            <ShieldOff className={`h-4 w-4 ${highs ? 'text-rose-500' : secFindings.length ? 'text-amber-500' : 'text-emerald-500'}`} />
          </div>
          <div className={`mt-1.5 text-xl font-bold tnum ${highs ? 'text-rose-500' : secFindings.length ? 'text-amber-500' : 'text-emerald-500'}`}>
            {secFindings.length}
          </div>
          <div className="mt-0.5 text-[11px] text-[var(--ink-3)]">
            {secFindings.length ? `${highs} high · ${meds} medium` : 'All checks clear'}
          </div>
        </div>
      </div>

      {/* OWASP 2025 & Agentic AI Controls Matrix */}
      <section>
        <div className="mb-2.5">
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">OWASP 2025 &amp; Agentic AI Controls</h2>
          <p className="text-xs text-[var(--ink-3)]">Click any domain to inspect matching findings</p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {controls.map((c) => {
            const Icon = c.status === 'pass' ? CheckCircle2 : c.status === 'fail' ? AlertCircle : c.status === 'warn' ? AlertTriangle : MinusCircle
            const pillStyle =
              c.status === 'pass'
                ? 'bg-emerald-500/12 text-emerald-600 dark:text-emerald-400 border-emerald-500/25'
                : c.status === 'fail'
                ? 'bg-rose-500/12 text-rose-600 dark:text-rose-400 border-rose-500/25'
                : c.status === 'warn'
                ? 'bg-amber-500/12 text-amber-600 dark:text-amber-400 border-amber-500/25'
                : 'bg-zinc-500/10 text-zinc-500 border-zinc-500/20'

            return (
              <button
                key={c.id}
                type="button"
                onClick={() => onFilterIssues({ category: c.category })}
                className="rg-card rg-card-hover flex items-start justify-between gap-3 rounded-2xl p-4 text-left cursor-pointer"
              >
                <div className="min-w-0">
                  <div className="text-[13.5px] ui-strong text-[var(--ink-1)]">{c.title}</div>
                  <p className="mt-1 text-xs text-[var(--ink-3)]">{c.description}</p>
                </div>
                <span className={`inline-flex shrink-0 items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-semibold ${pillStyle}`}>
                  <Icon className="h-3.5 w-3.5" />
                  {c.statusLabel}
                </span>
              </button>
            )
          })}
        </div>
      </section>

      {/* Tricorder Rule-Noise Telemetry (>= 10% "Not Useful" Dismissal Alert) */}
      {noisyRules.length > 0 && (
        <section className="rg-card rounded-2xl p-4 sm:p-5 border-amber-500/30">
          <div className="mb-2.5 flex items-center gap-2">
            <ThumbsDown className="h-4 w-4 text-amber-500" />
            <div>
              <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">High-Noise Rules (Tricorder Telemetry)</h2>
              <p className="text-xs text-[var(--ink-3)]">
                Rules exceeding 10% &ldquo;Not Useful&rdquo; dismissal rate in .ai/rule-feedback.jsonl — candidates for tuning or demotion
              </p>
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
      )}

      {/* Cross-File Taint & Boundary Honesty Ledger */}
      {taint && (
        <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">
                Cross-File Taint &amp; Boundary Honesty Ledger
              </h2>
              <p className="text-xs text-[var(--ink-3)]">
                2-pass summary taint across {taint.files_scanned} files ({taint.functions_summarized} functions) · reports dynamic boundaries honestly rather than claiming 0 bugs blindly
              </p>
            </div>
            <div className="flex items-center gap-2 text-xs tnum">
              <span
                className={`rounded-md border px-2 py-0.5 font-semibold ${
                  taint.cross_file_count > 0
                    ? 'border-rose-500/35 bg-rose-500/10 text-rose-500'
                    : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-500'
                }`}
              >
                {taint.cross_file_count} cross-file taint flow{taint.cross_file_count === 1 ? '' : 's'}
              </span>
              {bh && (
                <span className="rounded-md border rg-divider bg-[var(--l2)] px-2 py-0.5 text-[var(--ink-2)]">
                  Static coverage {bh.static_coverage_pct}%
                </span>
              )}
            </div>
          </div>

          {bh && bh.total_warnings > 0 ? (
            <div className="space-y-1.5">
              <div className="text-[11px] ui-label text-amber-500">
                {bh.total_warnings} unanalyzable dynamic boundary point{bh.total_warnings === 1 ? '' : 's'} across {bh.files_with_boundaries} file{bh.files_with_boundaries === 1 ? '' : 's'} (review manually or run Semgrep/tests):
              </div>
              <div className="max-h-44 overflow-y-auto rounded-xl border rg-divider divide-y rg-divider">
                {bh.warnings.slice(0, 12).map((w, idx) => (
                  <div key={`${w.file}:${w.line}:${idx}`} className="flex items-center justify-between gap-3 px-3 py-2 text-xs">
                    <div className="min-w-0">
                      <span className="font-mono text-[11.5px] text-amber-400">{w.file}:{w.line}</span>
                      <span className="mx-1.5 text-zinc-500">·</span>
                      <span className="text-[var(--ink-2)]">{w.detail}</span>
                    </div>
                    <span className="shrink-0 rounded bg-amber-500/12 px-1.5 py-0.5 font-mono text-[10px] text-amber-400">
                      {w.symbol}
                    </span>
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
      )}

      {/* CWE Weakness Breakdown */}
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
                onClick={() => onFilterIssues({ query: cwe })}
                className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 hover:bg-[var(--l2)] cursor-pointer"
              >
                <span className="w-24 shrink-0 text-left font-mono text-xs font-semibold text-violet-400">{cwe}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                  <div className="h-full rounded-full bg-violet-500" style={{ width: `${(count / maxCwe) * 100}%` }} />
                </div>
                <span className="w-8 text-right text-xs font-bold text-[var(--ink-2)] tnum">{count}</span>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
