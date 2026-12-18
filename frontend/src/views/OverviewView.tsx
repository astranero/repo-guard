import React from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  FileCode2,
  Info,
  MinusCircle,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import type { Finding, SpaReport, TabId } from '../types'
import {
  SECURITY_CATEGORIES,
  SEVERITY_RANK,
  computeControls,
  computeFileHotspots,
  overallScore,
  parseFinding,
  scoreGrade,
  splitPath,
} from '../lib/format'
import { ScoreRing } from '../components/ScoreRing'

interface OverviewViewProps {
  report: SpaReport
  onSelectFinding: (f: Finding) => void
  onNavigateTab: (tab: TabId) => void
  onFilterIssues: (opts: { severity?: string; category?: string; file?: string }) => void
  onCopyAiPlan: () => void
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  report,
  onSelectFinding,
  onNavigateTab,
  onFilterIssues,
  onCopyAiPlan,
}) => {
  const findings = report.findings || []
  const blocking = findings.filter((f) => f.severity === 'high' && f.category !== 'structure')
  const nonBlocking = Math.max(0, findings.length - blocking.length)
  const overall = overallScore(report)
  const hotspots = computeFileHotspots(report)
  const controls = computeControls(report)

  const archNums = [report.scores.drift, report.scores.structure].filter(
    (x): x is number => typeof x === 'number'
  )
  const archScore = archNums.length ? archNums.reduce((a, b) => a + b, 0) / archNums.length : null
  const sbomScore = report.scores.sbom ?? report.sbom?.quality?.score ?? null

  const pillars: Array<{
    label: string
    score: number | null | undefined
    tab: TabId
    sub: string
  }> = [
    {
      label: 'Code Quality',
      score: report.scores.quality,
      tab: 'issues',
      sub: report.metrics.maintainability_index
        ? `MI ${report.metrics.maintainability_index.toFixed(1)} · Debt ${report.metrics.technical_debt?.ratio_percent ?? 0}%`
        : 'Complexity & maintainability',
    },
    {
      label: 'Security & AI',
      score: report.scores.security,
      tab: 'security',
      sub: `${controls.filter((c) => c.status === 'pass').length}/${controls.length} controls passing`,
    },
    {
      label: 'Architecture',
      score: archScore,
      tab: 'codebase',
      sub: `${report.metrics.files || 0} files · ${hotspots.length} active`,
    },
    {
      label: 'Supply Chain',
      score: sbomScore,
      tab: 'packages',
      sub: `${report.sbom?.components?.length || 0} pkgs · ${report.sbom?.vulnerabilities?.length || 0} CVEs`,
    },
  ]

  const priorityFindings = [...findings]
    .sort((a, b) => {
      const sr = (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0)
      if (sr !== 0) return sr
      const aSec = SECURITY_CATEGORIES.has(a.category) ? 0 : 1
      const bSec = SECURITY_CATEGORIES.has(b.category) ? 0 : 1
      if (aSec !== bSec) return aSec - bSec
      return a.file.localeCompare(b.file)
    })
    .slice(0, 5)

  let headline = 'Ready to ship — zero issues found'
  let summary = 'All code quality, security, AI-guarding, and supply-chain checks passed cleanly.'
  if (!report.passed) {
    if (blocking.length === 1) {
      headline = '1 blocking issue to resolve before merging'
      const parsed = parseFinding(blocking[0])
      summary = `${parsed.title} in ${blocking[0].file}.${
        nonBlocking ? ` Plus ${nonBlocking} non-blocking suggestions across ${hotspots.length} files.` : ''
      }`
    } else if (blocking.length > 1) {
      headline = `${blocking.length} blocking issues to resolve before merging`
      summary = `Resolve high-severity blockers first, plus ${nonBlocking} non-blocking suggestions across ${hotspots.length} files.`
    } else {
      headline = 'Release gate below configured threshold'
      summary = report.gate.reasons.join(' · ') || 'Review open issues below to satisfy the release threshold.'
    }
  } else if (findings.length > 0) {
    headline = `Ready to ship — ${findings.length} optional improvement${findings.length === 1 ? '' : 's'}`
    summary = `All release gates passed with zero blockers. ${report.severity_counts.medium || 0} medium and ${
      (report.severity_counts.low || 0) + (report.severity_counts.info || 0)
    } low maintainability suggestions across ${hotspots.length} files.`
  }

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Executive Bento Hero */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left: Verdict & Radial Health Score */}
        <div
          className={`rg-card relative overflow-hidden rounded-2xl p-5 sm:p-6 lg:col-span-7 flex flex-col justify-between gap-5 ${
            report.passed
              ? 'bg-gradient-to-br from-emerald-500/[0.05] via-transparent to-transparent'
              : 'bg-gradient-to-br from-rose-500/[0.05] via-transparent to-transparent'
          }`}
        >
          <div className="flex items-start gap-5">
            <ScoreRing score={overall} size={88} strokeWidth={7} label="Overall Health" grade={scoreGrade(overall)} />
            <div className="min-w-0 flex-1">
              <div
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide uppercase mb-2 ${
                  report.passed
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                    : 'border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400'
                }`}
              >
                {report.passed ? (
                  <>
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Release Gate Passed
                  </>
                ) : (
                  <>
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Release Gate Blocked
                  </>
                )}
              </div>
              <h1 className="text-lg sm:text-[21px] font-bold tracking-tight text-zinc-950 dark:text-zinc-50 leading-snug">
                {headline}
              </h1>
              <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-600 dark:text-zinc-400">
                {summary}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            {blocking.length > 0 ? (
              <button
                type="button"
                onClick={() => onSelectFinding(blocking[0])}
                className="inline-flex h-9 items-center gap-2 rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 hover:bg-indigo-500 transition-colors cursor-pointer"
              >
                Inspect Primary Blocker
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            ) : findings.length > 0 ? (
              <button
                type="button"
                onClick={() => onNavigateTab('issues')}
                className="inline-flex h-9 items-center gap-2 rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 hover:bg-indigo-500 transition-colors cursor-pointer"
              >
                Explore All Issues
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => onNavigateTab('packages')}
                className="inline-flex h-9 items-center gap-2 rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 hover:bg-indigo-500 transition-colors cursor-pointer"
              >
                Inspect Packages
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}

            {findings.length > 0 && (
              <button
                type="button"
                onClick={onCopyAiPlan}
                title={`Copy complete AI Fix Plan covering all ${findings.length} project issues`}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl border rg-divider bg-zinc-100/80 dark:bg-zinc-900 px-3.5 text-xs font-semibold text-zinc-800 dark:text-zinc-100 hover:border-indigo-500/40 transition-colors cursor-pointer"
              >
                <Sparkles className="h-3.5 w-3.5 text-indigo-500 dark:text-indigo-400" />
                Copy AI Fix Plan ({findings.length})
              </button>
            )}
          </div>
        </div>

        {/* Right: 2x2 Interactive Pillar Bento */}
        <div className="grid grid-cols-2 gap-3 lg:col-span-5">
          {pillars.map((p) => {
            const val = typeof p.score === 'number' ? Math.round(p.score) : null
            const barColor =
              val == null
                ? 'bg-zinc-500'
                : val >= 80
                ? 'bg-emerald-500'
                : val >= 60
                ? 'bg-amber-500'
                : 'bg-rose-500'
            const textColor =
              val == null
                ? 'text-zinc-400'
                : val >= 80
                ? 'text-emerald-600 dark:text-emerald-400'
                : val >= 60
                ? 'text-amber-600 dark:text-amber-400'
                : 'text-rose-600 dark:text-rose-400'

            return (
              <button
                key={p.label}
                type="button"
                onClick={() => onNavigateTab(p.tab)}
                className="rg-card rg-card-hover group rounded-2xl p-4 text-left flex flex-col justify-between gap-3 cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-zinc-500 dark:text-zinc-400 group-hover:text-zinc-800 dark:group-hover:text-zinc-200 transition-colors">
                    {p.label}
                  </span>
                  <span className={`rounded-md px-1.5 py-0.5 text-[10.5px] font-bold ${textColor} bg-zinc-100 dark:bg-zinc-900`}>
                    {scoreGrade(val)}
                  </span>
                </div>
                <div>
                  <div className="flex items-baseline gap-1 tnum">
                    <span className="text-2xl font-bold tracking-tight text-zinc-950 dark:text-zinc-50">
                      {val ?? '—'}
                    </span>
                    {val != null && <span className="text-xs text-zinc-400">/100</span>}
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                    <div
                      className={`h-full rounded-full ${barColor} transition-all duration-500`}
                      style={{ width: `${val != null ? Math.max(6, val) : 0}%` }}
                    />
                  </div>
                  <p className="mt-2 truncate text-[11px] text-zinc-500 dark:text-zinc-400">{p.sub}</p>
                </div>
              </button>
            )
          })}
        </div>
      </section>

      {/* Top Priority Actions — Clean Linear Interactive List */}
      {priorityFindings.length > 0 && (
        <section>
          <div className="mb-2.5 flex items-baseline justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
                Top Priority Actions
              </h2>
              <p className="text-xs text-zinc-500">Click any item to inspect code context &amp; AI fix guidance</p>
            </div>
            {findings.length > 5 && (
              <button
                type="button"
                onClick={() => onNavigateTab('issues')}
                className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline cursor-pointer"
              >
                View all {findings.length}
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div className="rg-card overflow-hidden rounded-2xl divide-y rg-divider">
            {priorityFindings.map((f, i) => {
              const parsed = parseFinding(f)
              const SevIcon =
                f.severity === 'high'
                  ? AlertCircle
                  : f.severity === 'medium'
                  ? AlertTriangle
                  : Info
              const sevColor =
                f.severity === 'high'
                  ? 'text-rose-500'
                  : f.severity === 'medium'
                  ? 'text-amber-500'
                  : 'text-sky-500'

              return (
                <button
                  key={`${f.file}-${f.line}-${i}`}
                  type="button"
                  onClick={() => onSelectFinding(f)}
                  className="group flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left hover:bg-zinc-50 dark:hover:bg-white/[0.03] transition-colors cursor-pointer"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <SevIcon className={`mt-0.5 h-4 w-4 shrink-0 ${sevColor}`} />
                    <div className="min-w-0">
                      <div className="text-[13.5px] font-medium text-zinc-900 dark:text-zinc-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-300 transition-colors">
                        {parsed.title}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11.5px] text-zinc-500">
                        <span className="font-mono text-zinc-600 dark:text-zinc-400">{parsed.location}</span>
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
                            className="rounded border rg-divider bg-zinc-100 dark:bg-zinc-900 px-1.5 py-0.5 font-mono text-[10.5px] text-zinc-600 dark:text-zinc-400"
                          >
                            {chip}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2.5 shrink-0">
                    {parsed.fixPill && (
                      <span className="hidden sm:inline-flex items-center rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2 py-1 font-mono text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                        {parsed.fixPill}
                      </span>
                    )}
                    <ChevronRight className="h-4 w-4 text-zinc-400 group-hover:translate-x-0.5 group-hover:text-zinc-700 dark:group-hover:text-zinc-200 transition-all" />
                  </div>
                </button>
              )
            })}
          </div>
        </section>
      )}

      {/* Bottom 2-Column Bento: Security Posture + Maintainability & Hotspots */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Security & Quality Controls */}
        <div className="rg-card rounded-2xl p-4 sm:p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-[14px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
              Security &amp; AI Guard Posture
            </h2>
            <button
              type="button"
              onClick={() => onNavigateTab('security')}
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline cursor-pointer"
            >
              Full audit →
            </button>
          </div>
          <div className="divide-y rg-divider">
            {controls.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => onFilterIssues({ category: c.category })}
                className="flex w-full items-center justify-between gap-3 py-2.5 text-left hover:bg-zinc-50 dark:hover:bg-white/[0.025] -mx-2 px-2 rounded-lg transition-colors cursor-pointer"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  {c.status === 'pass' ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
                  ) : c.status === 'fail' ? (
                    <AlertCircle className="h-4 w-4 shrink-0 text-rose-500" />
                  ) : c.status === 'warn' ? (
                    <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500" />
                  ) : (
                    <MinusCircle className="h-4 w-4 shrink-0 text-zinc-400" />
                  )}
                  <div className="min-w-0">
                    <div className="truncate text-[13px] font-medium text-zinc-900 dark:text-zinc-100">
                      {c.title}
                    </div>
                    <div className="truncate text-[11px] text-zinc-500">{c.description}</div>
                  </div>
                </div>
                <span
                  className={`shrink-0 text-xs font-semibold ${
                    c.status === 'pass'
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : c.status === 'fail'
                      ? 'text-rose-600 dark:text-rose-400'
                      : c.status === 'warn'
                      ? 'text-amber-600 dark:text-amber-400'
                      : 'text-zinc-400'
                  }`}
                >
                  {c.statusLabel}
                </span>
              </button>
            ))}
          </div>
        </div>

        {/* Code Health Snapshot & Top Files */}
        <div className="rg-card rounded-2xl p-4 sm:p-5 flex flex-col justify-between gap-4">
          <div>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-[14px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
                Maintainability &amp; Files
              </h2>
              <button
                type="button"
                onClick={() => onNavigateTab('codebase')}
                className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline cursor-pointer"
              >
                Hotspot map →
              </button>
            </div>

            {/* Compact Maintainability Strip */}
            <div className="grid grid-cols-3 gap-2 mb-4">
              <div className="rg-surface-alt rounded-xl p-3">
                <div className="text-[11px] text-zinc-500">Maintainability</div>
                <div className="mt-1 flex items-baseline gap-1.5 tnum">
                  <span className="text-base font-bold text-zinc-900 dark:text-zinc-50">
                    {report.metrics.maintainability_index != null
                      ? report.metrics.maintainability_index.toFixed(1)
                      : '—'}
                  </span>
                  <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 capitalize">
                    {report.metrics.mi_band || ''}
                  </span>
                </div>
              </div>
              <div className="rg-surface-alt rounded-xl p-3">
                <div className="text-[11px] text-zinc-500">Tech Debt</div>
                <div className="mt-1 flex items-baseline gap-1.5 tnum">
                  <span className="text-base font-bold text-zinc-900 dark:text-zinc-50">
                    {report.metrics.technical_debt?.ratio_percent != null
                      ? `${report.metrics.technical_debt.ratio_percent.toFixed(2)}%`
                      : '—'}
                  </span>
                  <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
                    {report.metrics.technical_debt?.rating || ''}
                  </span>
                </div>
              </div>
              <div className="rg-surface-alt rounded-xl p-3">
                <div className="text-[11px] text-zinc-500">Git Activity</div>
                <div className="mt-1 flex items-baseline gap-1 tnum">
                  <span className="text-base font-bold text-zinc-900 dark:text-zinc-50">
                    {report.forensics?.commits_analyzed ?? '—'}
                  </span>
                  <span className="text-[11px] text-zinc-500">commits</span>
                </div>
              </div>
            </div>

            {/* Top Hotspots */}
            <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
              Files Needing Attention
            </div>
            {hotspots.length === 0 ? (
              <p className="py-4 text-xs text-zinc-500">Zero offending files — clean codebase.</p>
            ) : (
              <div className="divide-y rg-divider">
                {hotspots.slice(0, 5).map((h) => {
                  const { base, dir } = splitPath(h.file)
                  return (
                    <button
                      key={h.file}
                      type="button"
                      onClick={() => onFilterIssues({ file: h.file })}
                      className="flex w-full items-center justify-between gap-3 py-2.5 text-left hover:bg-zinc-50 dark:hover:bg-white/[0.025] -mx-2 px-2 rounded-lg transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <FileCode2 className="h-4 w-4 shrink-0 text-zinc-400" />
                        <div className="min-w-0">
                          <div className="truncate font-mono text-[12.5px] font-semibold text-zinc-900 dark:text-zinc-100">
                            {base}
                          </div>
                          {dir && <div className="truncate font-mono text-[11px] text-zinc-500">{dir}</div>}
                        </div>
                      </div>
                      <span
                        className={`shrink-0 text-xs font-semibold tnum ${
                          h.high
                            ? 'text-rose-600 dark:text-rose-400'
                            : h.medium
                            ? 'text-amber-600 dark:text-amber-400'
                            : 'text-zinc-500 dark:text-zinc-400'
                        }`}
                      >
                        {h.high
                          ? `${h.high} blocker · ${h.total} total`
                          : `${h.total} ${h.total === 1 ? 'issue' : 'issues'}`}
                      </span>
                    </button>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  )
}
