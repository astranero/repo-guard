import React from 'react'
import { AlertCircle, AlertTriangle, ArrowRight, CheckCircle2, ChevronRight, FileCode2, Info, MinusCircle } from 'lucide-react'
import type { Finding, SpaReport, TabId } from '../../types'
import { parseFinding, splitPath, type ControlStatus, type FileHotspot } from '../../lib/format'

const CONTROL_VISUAL: Record<ControlStatus['status'], { Icon: typeof CheckCircle2; color: string }> = {
  pass: { Icon: CheckCircle2, color: 'text-emerald-600 dark:text-emerald-400' },
  fail: { Icon: AlertCircle, color: 'text-rose-600 dark:text-rose-400' },
  warn: { Icon: AlertTriangle, color: 'text-amber-600 dark:text-amber-400' },
  skipped: { Icon: MinusCircle, color: 'text-[var(--ink-3)]' },
}

const FINDING_SEV_VISUAL: Record<string, { Icon: typeof Info; color: string }> = {
  high: { Icon: AlertCircle, color: 'text-rose-500' },
  medium: { Icon: AlertTriangle, color: 'text-amber-500' },
}
const DEFAULT_SEV_VISUAL = { Icon: Info, color: 'text-sky-500' }

const PriorityActionRow: React.FC<{ finding: Finding; onSelect: (f: Finding) => void }> = ({
  finding: f,
  onSelect,
}) => {
  const parsed = parseFinding(f)
  const { Icon, color } = FINDING_SEV_VISUAL[f.severity] ?? DEFAULT_SEV_VISUAL
  return (
    <button
      type="button"
      onClick={() => onSelect(f)}
      className="group flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left hover:bg-[var(--l2)] transition-colors cursor-pointer"
    >
      <div className="flex items-start gap-3 min-w-0">
        <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${color}`} />
        <div className="min-w-0">
          <div className="text-[13.5px] ui-label text-[var(--ink-1)] group-hover:text-indigo-400 transition-colors">
            {parsed.title}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11.5px] text-[var(--ink-3)]">
            <span className="font-mono text-[var(--ink-2)]">{parsed.location}</span>
            <span>·</span>
            <span>{parsed.categoryLabel}</span>
            {f.cwe && (
              <span className="rounded bg-violet-500/12 px-1.5 py-0.5 font-mono text-[10.5px] font-medium text-violet-600 dark:text-violet-300">
                {f.cwe}
              </span>
            )}
            {parsed.chips.slice(0, 2).map((chip) => (
              <span
                key={chip}
                className="rounded border rg-divider bg-[var(--l0)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--ink-2)]"
              >
                {chip}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
        {parsed.fixPill && (
          <span className="hidden sm:inline-flex items-center rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2 py-1 font-mono text-[11px] font-semibold text-emerald-600 dark:text-emerald-300">
            {parsed.fixPill}
          </span>
        )}
        <ChevronRight className="h-4 w-4 text-[var(--ink-3)] group-hover:translate-x-0.5 group-hover:text-[var(--ink-1)] transition-all" />
      </div>
    </button>
  )
}

export const OverviewPriorityList: React.FC<{
  findings: Finding[]
  totalCount: number
  onSelectFinding: (f: Finding) => void
  onViewAll: () => void
}> = ({ findings, totalCount, onSelectFinding, onViewAll }) => {
  if (findings.length === 0) return null
  return (
    <section>
      <div className="mb-2.5 flex items-baseline justify-between gap-2">
        <div>
          <h2 className="text-[14px] ui-strong tracking-tight text-[var(--ink-1)]">Top Priority Actions</h2>
          <p className="text-xs text-[var(--ink-3)]">Click any item to inspect code context &amp; AI fix guidance</p>
        </div>
        {totalCount > 5 && (
          <button
            type="button"
            onClick={onViewAll}
            className="inline-flex items-center gap-1 text-xs ui-label text-indigo-500 dark:text-indigo-400 hover:underline cursor-pointer"
          >
            View all {totalCount}
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      <div className="rg-card overflow-hidden rounded-2xl divide-y rg-divider">
        {findings.map((f, i) => (
          <PriorityActionRow key={`${f.file}-${f.line}-${i}`} finding={f} onSelect={onSelectFinding} />
        ))}
      </div>
    </section>
  )
}

export const OverviewControlsCard: React.FC<{
  controls: ControlStatus[]
  onNavigateSecurity: () => void
  onFilterCategory: (cat: string) => void
}> = ({ controls, onNavigateSecurity, onFilterCategory }) => (
  <div className="rg-card rounded-2xl p-4 sm:p-5">
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-[14px] ui-strong tracking-tight text-[var(--ink-1)]">Security &amp; AI Guard Posture</h2>
      <button
        type="button"
        onClick={onNavigateSecurity}
        className="text-xs ui-label text-indigo-500 dark:text-indigo-400 hover:underline cursor-pointer"
      >
        Full audit →
      </button>
    </div>
    <div className="divide-y rg-divider">
      {controls.map((c) => {
        const { Icon, color } = CONTROL_VISUAL[c.status]
        return (
          <button
            key={c.id}
            type="button"
            onClick={() => onFilterCategory(c.category)}
            className="flex w-full items-center justify-between gap-3 py-2.5 text-left hover:bg-[var(--l2)] -mx-2 px-2 rounded-lg transition-colors cursor-pointer"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <Icon className={`h-4 w-4 shrink-0 ${color}`} />
              <div className="min-w-0">
                <div className="truncate text-[13px] ui-label text-[var(--ink-1)]">{c.title}</div>
                <div className="truncate text-[11px] text-[var(--ink-3)]">{c.description}</div>
              </div>
            </div>
            <span className={`shrink-0 text-xs font-semibold ${color}`}>{c.statusLabel}</span>
          </button>
        )
      })}
    </div>
  </div>
)

const HealthMetricsRow: React.FC<{ report: SpaReport }> = ({ report }) => {
  const mi = report.metrics.maintainability_index
  const debt = report.metrics.technical_debt
  return (
    <div className="grid grid-cols-3 gap-2 mb-4">
      <div className="rg-surface-alt rounded-xl p-3">
        <div className="text-[11px] text-[var(--ink-3)]">Maintainability</div>
        <div className="mt-1 flex items-baseline gap-1.5 tnum">
          <span className="text-base font-bold text-[var(--ink-1)]">{mi != null ? mi.toFixed(1) : '—'}</span>
          <span className="text-[11px] font-semibold text-emerald-500 capitalize">{report.metrics.mi_band || ''}</span>
        </div>
      </div>
      <div className="rg-surface-alt rounded-xl p-3">
        <div className="text-[11px] text-[var(--ink-3)]">Tech Debt</div>
        <div className="mt-1 flex items-baseline gap-1.5 tnum">
          <span className="text-base font-bold text-[var(--ink-1)]">
            {debt?.ratio_percent != null ? `${debt.ratio_percent.toFixed(2)}%` : '—'}
          </span>
          <span className="text-[11px] font-semibold text-emerald-500">{debt?.rating || ''}</span>
        </div>
      </div>
      <div className="rg-surface-alt rounded-xl p-3">
        <div className="text-[11px] text-[var(--ink-3)]">Git Activity</div>
        <div className="mt-1 flex items-baseline gap-1 tnum">
          <span className="text-base font-bold text-[var(--ink-1)]">{report.forensics?.commits_analyzed ?? '—'}</span>
          <span className="text-[11px] text-[var(--ink-3)]">commits</span>
        </div>
      </div>
    </div>
  )
}

const HotspotMiniRow: React.FC<{ hotspot: FileHotspot; onFilterFile: (file: string) => void }> = ({ hotspot: h, onFilterFile }) => {
  const { base, dir } = splitPath(h.file)
  const tone = h.high ? 'text-rose-500' : h.medium ? 'text-amber-500' : 'text-[var(--ink-3)]'
  const label = h.high ? `${h.high} blocker · ${h.total} total` : `${h.total} ${h.total === 1 ? 'issue' : 'issues'}`
  return (
    <button
      type="button"
      onClick={() => onFilterFile(h.file)}
      className="flex w-full items-center justify-between gap-3 py-2.5 text-left hover:bg-[var(--l2)] -mx-2 px-2 rounded-lg transition-colors cursor-pointer"
    >
      <div className="flex items-center gap-2.5 min-w-0">
        <FileCode2 className="h-4 w-4 shrink-0 text-[var(--ink-3)]" />
        <div className="min-w-0">
          <div className="truncate font-mono text-[12.5px] ui-strong text-[var(--ink-1)]">{base}</div>
          {dir && <div className="truncate font-mono text-[11px] text-[var(--ink-3)]">{dir}</div>}
        </div>
      </div>
      <span className={`shrink-0 text-xs font-semibold tnum ${tone}`}>{label}</span>
    </button>
  )
}

export const OverviewHealthCard: React.FC<{
  report: SpaReport
  hotspots: FileHotspot[]
  onNavigateCodebase: () => void
  onFilterFile: (file: string) => void
}> = ({ report, hotspots, onNavigateCodebase, onFilterFile }) => (
  <div className="rg-card rounded-2xl p-4 sm:p-5 flex flex-col justify-between gap-4">
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-[14px] ui-strong tracking-tight text-[var(--ink-1)]">Maintainability &amp; Files</h2>
        <button
          type="button"
          onClick={onNavigateCodebase}
          className="text-xs ui-label text-indigo-500 dark:text-indigo-400 hover:underline cursor-pointer"
        >
          Hotspot map →
        </button>
      </div>
      <HealthMetricsRow report={report} />
      <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)] mb-1.5">
        Files Needing Attention
      </div>
      {hotspots.length === 0 ? (
        <p className="py-4 text-xs text-[var(--ink-3)]">Zero offending files — clean codebase.</p>
      ) : (
        <div className="divide-y rg-divider">
          {hotspots.slice(0, 5).map((h) => (
            <HotspotMiniRow key={h.file} hotspot={h} onFilterFile={onFilterFile} />
          ))}
        </div>
      )}
    </div>
  </div>
)

export type OverviewNavTarget = TabId
