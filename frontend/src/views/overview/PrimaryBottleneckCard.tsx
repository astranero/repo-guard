import React from 'react'
import { ArrowRight, CheckCircle2, Compass, Target } from 'lucide-react'
import type { BottleneckItem, TabId, ValueStreamReport } from '../../types'
import { splitPath } from '../../lib/format'

interface PrimaryBottleneckCardProps {
  valueStream?: ValueStreamReport
  onNavigateTab: (tab: TabId) => void
  onFilterFile: (file: string) => void
}

const SEVERITY_STYLES: Record<BottleneckItem['severity'], { border: string; badge: string; label: string }> = {
  critical: { border: 'border-rose-500/40 bg-rose-500/6', badge: 'bg-rose-500/15 text-rose-500 border-rose-500/35', label: 'CRITICAL CONSTRAINT' },
  high: { border: 'border-amber-500/35 bg-amber-500/6', badge: 'bg-amber-500/15 text-amber-500 border-amber-500/30', label: 'PRIMARY BOTTLENECK' },
  medium: { border: 'border-indigo-500/30 bg-indigo-500/6', badge: 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30', label: 'PRIMARY BOTTLENECK' },
  low: { border: 'border-sky-500/25 bg-sky-500/5', badge: 'bg-sky-500/12 text-sky-400 border-sky-500/25', label: 'FLOW ADVISORY' },
  healthy: { border: 'border-emerald-500/30 bg-emerald-500/5', badge: 'bg-emerald-500/12 text-emerald-500 border-emerald-500/25', label: 'HEALTHY VALUE STREAM' },
}

export const PrimaryBottleneckCard: React.FC<PrimaryBottleneckCardProps> = ({
  valueStream,
  onNavigateTab,
  onFilterFile,
}) => {
  const bn = valueStream?.primary_bottleneck
  if (!bn) return null
  const style = SEVERITY_STYLES[bn.severity] || SEVERITY_STYLES.medium
  const caps = valueStream?.capabilities
  const flowScore = valueStream?.flow_score
  const isHealthy = bn.severity === 'healthy'
  const actionLabel = bn.target_file ? `Inspect ${splitPath(bn.target_file).base}` : 'Open Flow Analysis'
  const handleAction = () => {
    if (bn.target_file) onFilterFile(bn.target_file)
    else onNavigateTab(bn.target_tab || 'codebase')
  }

  return (
    <section className={`rg-card rounded-2xl border p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4 ${style.border}`}>
      <div className="min-w-0 flex-1 space-y-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-semibold tracking-wide ${style.badge}`}>
            {isHealthy ? <CheckCircle2 className="h-3 w-3" /> : <Target className="h-3 w-3" />}
            {style.label}
          </span>
          {typeof flowScore === 'number' && (
            <span className="font-mono text-[11px] text-[var(--ink-3)] tnum">
              DORA Flow {flowScore.toFixed(0)}/100
            </span>
          )}
          {caps && (
            <span className="font-mono text-[11px] text-[var(--ink-3)] tnum">
              · {caps.passed_count}/{caps.total_count} AI Foundations
            </span>
          )}
        </div>
        <h2 className="text-[14.5px] ui-strong text-[var(--ink-1)]">{bn.title}</h2>
        <p className="text-xs text-[var(--ink-2)]">{bn.evidence}</p>
        <p className="text-xs text-[var(--ink-3)] flex items-start gap-1.5">
          <Compass className="h-3.5 w-3.5 mt-0.5 shrink-0 text-indigo-400" />
          <span>{bn.intervention}</span>
        </p>
      </div>
      <button
        type="button"
        onClick={handleAction}
        className="inline-flex h-8.5 shrink-0 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white hover:bg-indigo-500 transition-colors cursor-pointer"
      >
        {actionLabel}
        <ArrowRight className="h-3.5 w-3.5" />
      </button>
    </section>
  )
}
