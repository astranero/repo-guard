import React, { useMemo } from 'react'
import { ArrowRight, CheckCircle2, ShieldAlert, Sparkles } from 'lucide-react'
import type { Finding, SpaReport, TabId } from '../../types'
import { categoryDotClass, humanCategory, parseFinding, scoreBand, scoreGrade, type ScoreBand } from '../../lib/format'
import { ScoreRing } from '../../components/ScoreRing'

export interface PillarItem {
  label: string
  score: number | null | undefined
  tab: TabId
  sub: string
}

function buildBlockedHeadline(report: SpaReport, blocking: Finding[], nonBlocking: number, activeFiles: number) {
  if (blocking.length === 1) {
    const parsed = parseFinding(blocking[0])
    const tail = nonBlocking ? ` Plus ${nonBlocking} non-blocking suggestions across ${activeFiles} files.` : ''
    return { headline: '1 blocking issue to resolve before merging', summary: `${parsed.title} in ${blocking[0].file}.${tail}` }
  }
  if (blocking.length > 1) {
    return {
      headline: `${blocking.length} blocking issues to resolve before merging`,
      summary: `Resolve high-severity blockers first, plus ${nonBlocking} non-blocking suggestions across ${activeFiles} files.`,
    }
  }
  return {
    headline: 'Release gate below configured threshold',
    summary: report.gate.reasons.join(' · ') || 'Review open issues below to satisfy the release threshold.',
  }
}

function buildHeadline(report: SpaReport, blocking: Finding[], nonBlocking: number, activeFiles: number) {
  if (!report.passed) return buildBlockedHeadline(report, blocking, nonBlocking, activeFiles)
  const total = (report.findings || []).length
  if (total === 0) {
    return {
      headline: 'Ready to ship — zero issues found',
      summary: 'All code quality, security, AI-guarding, and supply-chain checks passed cleanly.',
    }
  }
  const med = report.severity_counts.medium || 0
  const lowInfo = (report.severity_counts.low || 0) + (report.severity_counts.info || 0)
  return {
    headline: `Ready to ship — ${total} optional improvement${total === 1 ? '' : 's'}`,
    summary: `All release gates passed with zero blockers. ${med} medium and ${lowInfo} low suggestions across ${activeFiles} files.`,
  }
}

const SCORE_BAR_TONES: Record<ScoreBand, { bar: string; text: string }> = {
  none: { bar: 'bg-zinc-500', text: 'text-[var(--ink-3)]' },
  good: { bar: 'bg-emerald-500', text: 'text-emerald-600 dark:text-emerald-400' },
  warn: { bar: 'bg-amber-500', text: 'text-amber-600 dark:text-amber-400' },
  bad: { bar: 'bg-rose-500', text: 'text-rose-600 dark:text-rose-400' },
}

const ReleaseGateCard: React.FC<{
  passed: boolean
  overall: number
  headline: string
  summary: string
  total: number
  primaryAction: { label: string; run: () => void }
  onCopyAiPlan: () => void
}> = ({ passed, overall, headline, summary, total, primaryAction, onCopyAiPlan }) => (
  <div
    className={`rg-card relative overflow-hidden rounded-2xl p-5 sm:p-6 lg:col-span-7 flex flex-col justify-between gap-5 ${
      passed
        ? 'bg-gradient-to-br from-emerald-500/[0.05] via-transparent to-transparent'
        : 'bg-gradient-to-br from-rose-500/[0.05] via-transparent to-transparent'
    }`}
  >
    <div className="flex items-start gap-5">
      <ScoreRing score={overall} size={88} strokeWidth={7} label="Overall Health" grade={scoreGrade(overall)} />
      <div className="min-w-0 flex-1">
        <div
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide uppercase mb-2 ${
            passed
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
              : 'border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400'
          }`}
        >
          {passed ? <CheckCircle2 className="h-3.5 w-3.5" /> : <ShieldAlert className="h-3.5 w-3.5" />}
          {passed ? 'Release Gate Passed' : 'Release Gate Blocked'}
        </div>
        <h1 className="text-lg sm:text-[21px] font-bold tracking-tight text-[var(--ink-1)] leading-snug">{headline}</h1>
        <p className="mt-1.5 text-[13px] leading-relaxed text-[var(--ink-2)]">{summary}</p>
      </div>
    </div>

    <div className="flex flex-wrap items-center gap-2.5 pt-1">
      <button
        type="button"
        onClick={primaryAction.run}
        className="inline-flex h-9 items-center gap-2 rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 hover:bg-indigo-500 transition-colors cursor-pointer"
      >
        {primaryAction.label}
        <ArrowRight className="h-3.5 w-3.5" />
      </button>
      {total > 0 && (
        <button
          type="button"
          onClick={onCopyAiPlan}
          title={`Copy complete AI Fix Plan covering all ${total} project issues`}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl border rg-divider bg-[var(--l2)] px-3.5 text-xs ui-strong text-[var(--ink-1)] hover:border-indigo-500/45 transition-colors cursor-pointer"
        >
          <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
          Copy AI Fix Plan ({total})
        </button>
      )}
    </div>
  </div>
)

const PillarScoreCard: React.FC<{ pillar: PillarItem; onNavigateTab: (tab: TabId) => void }> = ({
  pillar: p,
  onNavigateTab,
}) => {
  const val = typeof p.score === 'number' ? Math.round(p.score) : null
  const tone = SCORE_BAR_TONES[scoreBand(val)]
  return (
    <button
      type="button"
      onClick={() => onNavigateTab(p.tab)}
      className="rg-card rg-card-hover group rounded-2xl p-4 text-left flex flex-col justify-between gap-3 cursor-pointer"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs ui-label text-[var(--ink-3)] group-hover:text-[var(--ink-1)] transition-colors">
          {p.label}
        </span>
        <span className={`rounded-md px-1.5 py-0.5 text-[10.5px] font-bold ${tone.text} bg-[var(--l2)]`}>
          {scoreGrade(val)}
        </span>
      </div>
      <div>
        <div className="flex items-baseline gap-1 tnum">
          <span className="text-2xl font-bold tracking-tight text-[var(--ink-1)]">{val ?? '—'}</span>
          {val != null && <span className="text-xs text-[var(--ink-3)]">/100</span>}
        </div>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--l2)]">
          <div
            className={`h-full rounded-full ${tone.bar} transition-all duration-500`}
            style={{ width: `${val != null ? Math.max(6, val) : 0}%` }}
          />
        </div>
        <p className="mt-2 truncate text-[11px] text-[var(--ink-3)]">{p.sub}</p>
      </div>
    </button>
  )
}

export const OverviewHero: React.FC<{
  report: SpaReport
  overall: number
  blocking: Finding[]
  activeFiles: number
  pillars: PillarItem[]
  onSelectFinding: (f: Finding) => void
  onNavigateTab: (tab: TabId) => void
  onCopyAiPlan: () => void
}> = ({ report, overall, blocking, activeFiles, pillars, onSelectFinding, onNavigateTab, onCopyAiPlan }) => {
  const total = (report.findings || []).length
  const nonBlocking = Math.max(0, total - blocking.length)
  const { headline, summary } = buildHeadline(report, blocking, nonBlocking, activeFiles)
  const primaryAction =
    blocking.length > 0
      ? { label: 'Inspect Primary Blocker', run: () => onSelectFinding(blocking[0]) }
      : total > 0
      ? { label: 'Explore All Issues', run: () => onNavigateTab('issues') }
      : { label: 'Inspect Packages', run: () => onNavigateTab('packages') }

  return (
    <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      <ReleaseGateCard
        passed={report.passed}
        overall={overall}
        headline={headline}
        summary={summary}
        total={total}
        primaryAction={primaryAction}
        onCopyAiPlan={onCopyAiPlan}
      />
      <div className="grid grid-cols-2 gap-3 lg:col-span-5">
        {pillars.map((p) => (
          <PillarScoreCard key={p.label} pillar={p} onNavigateTab={onNavigateTab} />
        ))}
      </div>
    </section>
  )
}

export const CategoryJumpStrip: React.FC<{
  findings: Finding[]
  onFilterCategory: (cat: string) => void
}> = ({ findings, onFilterCategory }) => {
  const items = useMemo(() => {
    const map = new Map<string, number>()
    for (const f of findings) map.set(f.category, (map.get(f.category) || 0) + 1)
    return Array.from(map.entries()).sort((a, b) => b[1] - a[1])
  }, [findings])

  if (items.length === 0) return null

  return (
    <section className="flex flex-wrap items-center gap-1.5">
      <span className="mr-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">Categories</span>
      {items.map(([cat, cnt]) => (
        <button
          key={cat}
          type="button"
          onClick={() => onFilterCategory(cat)}
          className="inline-flex h-7 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l1)] px-2.5 text-xs ui-label text-[var(--ink-2)] hover:border-[var(--hairline-strong)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] transition-colors cursor-pointer"
        >
          <span className={`h-2 w-2 rounded-full ${categoryDotClass(cat)}`} />
          <span>{humanCategory(cat)}</span>
          <span className="rounded bg-[var(--l0)] px-1.5 py-0.2 font-mono text-[10.5px] text-[var(--ink-3)] tnum">
            {cnt}
          </span>
        </button>
      ))}
    </section>
  )
}
