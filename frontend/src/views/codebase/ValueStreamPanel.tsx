import React from 'react'
import { Activity, AlertTriangle, Bot, CheckCircle2, FlaskConical, Gauge, GitPullRequestDraft, RefreshCcw } from 'lucide-react'
import type { CapabilityItem, DoraFlowMetrics, ValueStreamReport } from '../../types'
import { scoreBand, type ScoreBand } from '../../lib/format'
import { MetricTile } from '../../components/MetricTile'

interface ValueStreamPanelProps {
  valueStream?: ValueStreamReport
}

const SCORE_TONE: Record<ScoreBand, string> = {
  good: 'text-emerald-500',
  warn: 'text-amber-500',
  bad: 'text-rose-500',
  none: 'text-[var(--ink-2)]',
}

const FRICTION_TONE: Record<'low' | 'moderate' | 'high', { cls: string; label: string }> = {
  low: { cls: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-500', label: 'Low Friction' },
  moderate: { cls: 'border-amber-500/30 bg-amber-500/10 text-amber-500', label: 'Moderate Friction' },
  high: { cls: 'border-rose-500/30 bg-rose-500/10 text-rose-500', label: 'High Friction' },
}

const AiVsHumanStrip: React.FC<{ dora: DoraFlowMetrics }> = ({ dora }) => {
  const cmp = dora.ai_vs_human
  if (!cmp || (cmp.ai_commits || 0) === 0) return null
  return (
    <div className="rg-surface-alt rounded-xl border rg-divider px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
      <div className="flex items-center gap-1.5 ui-strong text-[var(--ink-1)]">
        <Bot className="h-3.5 w-3.5 text-violet-400" />
        AI vs. Human Delivery Flow ({cmp.ai_share_pct ?? 0}% AI-attributed)
      </div>
      <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[var(--ink-2)] tnum">
        <span>AI batch {Math.round(cmp.ai_median_batch_loc ?? 0)} LOC ({cmp.ai_rework_rate_pct ?? 0}% rework)</span>
        <span className="text-[var(--ink-3)]">·</span>
        <span>Human batch {Math.round(cmp.human_median_batch_loc ?? 0)} LOC ({cmp.human_rework_rate_pct ?? 0}% rework)</span>
      </div>
    </div>
  )
}

const SOURCE_BADGE: Record<NonNullable<CapabilityItem['source']>, { cls: string; label: string }> = {
  local_proxy: { cls: 'border-indigo-500/25 bg-indigo-500/10 text-indigo-400', label: 'Local Proxy' },
  org_telemetry: { cls: 'border-emerald-500/25 bg-emerald-500/10 text-emerald-500', label: 'Org Telemetry' },
  unconfigured: { cls: 'border-zinc-500/25 bg-zinc-500/10 text-[var(--ink-3)]', label: 'Needs Telemetry' },
}

const CapabilitiesGrid: React.FC<{ items: CapabilityItem[] }> = ({ items }) => (
  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
    {items.map((cap) => {
      const src = SOURCE_BADGE[cap.source || 'local_proxy']
      return (
        <div
          key={cap.id}
          className="rg-surface-alt rounded-xl border rg-divider px-3 py-2 flex items-start justify-between gap-2"
        >
          <div className="min-w-0 space-y-0.5">
            <div className="flex items-center gap-1.5">
              <span className="text-[11.5px] ui-strong text-[var(--ink-1)] truncate">{cap.label}</span>
              <span className={`shrink-0 rounded border px-1 py-0 text-[9px] font-medium ${src.cls}`}>
                {src.label}
              </span>
            </div>
            <div className="text-[10.5px] text-[var(--ink-3)] truncate" title={cap.detail}>{cap.detail}</div>
          </div>
          {cap.passed ? (
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-500 mt-0.5" />
          ) : (
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-500 mt-0.5" />
          )}
        </div>
      )
    })}
  </div>
)

function buildFlowTiles(vs: ValueStreamReport) {
  const dora = vs.dora || {}
  const test = vs.test_integrity || {}
  const medLoc = Math.round(dora.median_batch_loc ?? 0)
  const p90Loc = Math.round(dora.p90_batch_loc ?? 0)
  const rework = dora.rework_rate_pct ?? 0
  const tScore = test.score ?? 0
  return {
    batchVal: dora.has_git ? `${medLoc} LOC` : 'N/A',
    batchSub: dora.has_git ? `p90 ${p90Loc} · ${dora.oversized_commits_gt400 ?? 0} >400 LOC` : 'No git history',
    batchTone: medLoc > 400 ? 'text-rose-500' : medLoc > 250 ? 'text-amber-500' : 'text-emerald-500',
    reworkVal: dora.has_git ? `${rework.toFixed(1)}%` : 'N/A',
    reworkSub: `${dora.rework_commits ?? 0} rework · ${dora.revert_commits ?? 0} revert(s)`,
    reworkTone: rework >= 35 ? 'text-rose-500' : rework >= 20 ? 'text-amber-500' : 'text-emerald-500',
    testVal: `${Math.round(tScore)}/100`,
    testSub: `${test.tests_analyzed ?? 0} tests · ${test.avg_assertions_per_test ?? 0} asserts/test`,
    testTone: SCORE_TONE[scoreBand(tScore)],
    capsVal: `${vs.capabilities?.passed_count ?? 0}/${vs.capabilities?.total_count ?? 7}`,
    capsSub: vs.org_telemetry_loaded ? 'DORA 2025 (7 rails · org telemetry)' : `DORA 2025 (${vs.capabilities?.measured_count ?? 6}/7 local proxies)`,
    capsTone: SCORE_TONE[scoreBand(vs.capabilities?.score)],
  }
}

export const ValueStreamPanel: React.FC<ValueStreamPanelProps> = ({ valueStream }) => {
  if (!valueStream || valueStream.flow_score == null) return null
  const tiles = buildFlowTiles(valueStream)
  const fric = valueStream.friction
  const fricTone = FRICTION_TONE[fric?.level || 'low']
  const scoreTone = SCORE_TONE[scoreBand(valueStream.flow_score)]

  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)] flex items-center gap-1.5">
            <Activity className="h-4 w-4 text-indigo-400" />
            DORA 2025 Delivery Flow, Test Integrity &amp; AI Readiness
          </h2>
          <p className="text-xs text-[var(--ink-3)]">
            Local git batch sizes, 14-day rework stability, AST test integrity &amp; foundational capabilities
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`rounded-md border px-2 py-0.5 text-[10.5px] font-semibold ${fricTone.cls}`}>
            {fricTone.label}
          </span>
          <span className={`font-mono text-sm font-bold tnum ${scoreTone}`}>
            {valueStream.flow_score.toFixed(1)}/100
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <MetricTile variant="surface" label="Median Batch" value={tiles.batchVal} sub={tiles.batchSub} tone={tiles.batchTone} icon={<GitPullRequestDraft className="h-3.5 w-3.5 text-indigo-400" />} />
        <MetricTile variant="surface" label="14d Rework Rate" value={tiles.reworkVal} sub={tiles.reworkSub} tone={tiles.reworkTone} icon={<RefreshCcw className="h-3.5 w-3.5 text-amber-400" />} />
        <MetricTile variant="surface" label="Test Integrity" value={tiles.testVal} sub={tiles.testSub} tone={tiles.testTone} icon={<FlaskConical className="h-3.5 w-3.5 text-emerald-400" />} />
        <MetricTile variant="surface" label="AI Foundations" value={tiles.capsVal} sub={tiles.capsSub} tone={tiles.capsTone} icon={<Gauge className="h-3.5 w-3.5 text-violet-400" />} />
      </div>

      {valueStream.dora && <AiVsHumanStrip dora={valueStream.dora} />}
      {valueStream.capabilities?.items && <CapabilitiesGrid items={valueStream.capabilities.items} />}
    </section>
  )
}
