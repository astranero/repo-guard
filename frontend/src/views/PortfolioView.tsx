import React, { useMemo, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FolderGit2,
  GitBranch,
  Loader2,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react'
import type { PortfolioRepo, PortfolioSnapshot } from '../types'

interface PortfolioViewProps {
  portfolio: PortfolioSnapshot | null
  scanningPath: string | null
  onRefresh: () => void
  onSelectRepo: (repo: PortfolioRepo) => void
  onScanStale: (repos: PortfolioRepo[]) => void
}

const MiniSparkline: React.FC<{ values: number[] }> = ({ values }) => {
  if (values.length < 2) {
    return <span className="text-[11px] text-zinc-500 font-mono">—</span>
  }
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  const span = Math.max(1, hi - lo)
  const w = 68
  const h = 20
  const pts = values
    .map((v, i) => `${((i / (values.length - 1)) * w).toFixed(1)},${(h - ((v - lo) / span) * (h - 4) - 2).toFixed(1)}`)
    .join(' ')
  const delta = values[values.length - 1] - values[0]
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className="overflow-visible" aria-hidden="true">
      <polyline
        fill="none"
        stroke={delta >= 0 ? '#10b981' : '#f43f5e'}
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={pts}
      />
    </svg>
  )
}

export const PortfolioView: React.FC<PortfolioViewProps> = ({
  portfolio,
  scanningPath,
  onRefresh,
  onSelectRepo,
  onScanStale,
}) => {
  const [sortBy, setSortBy] = useState<'gate' | 'name' | 'findings'>('gate')

  const sortedRepos = useMemo(() => {
    const list = [...(portfolio?.repos || [])]
    if (sortBy === 'name') return list.sort((a, b) => a.name.localeCompare(b.name))
    if (sortBy === 'findings') return list.sort((a, b) => (b.total_findings ?? -1) - (a.total_findings ?? -1))
    return list.sort((a, b) => {
      const aRank = a.scanned ? (a.passed ? 1 : 0) : 2
      const bRank = b.scanned ? (b.passed ? 1 : 0) : 2
      return aRank - bRank || a.name.localeCompare(b.name)
    })
  }, [portfolio, sortBy])

  const staleRepos = useMemo(() => sortedRepos.filter((r) => !r.scanned), [sortedRepos])

  if (!portfolio) {
    return (
      <div className="rg-card rounded-2xl p-8 flex items-center justify-center gap-2 text-xs text-zinc-500">
        <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
        Loading workspace portfolio…
      </div>
    )
  }

  const s = portfolio.summary

  return (
    <div className="space-y-5 animate-fade-up">
      {/* Fleet Outcome Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg ui-strong tracking-tight text-[var(--ink-1)]">Workspace Portfolio</h1>
          <p className="text-xs text-[var(--ink-3)] font-mono truncate max-w-xl" title={portfolio.workspace}>
            {portfolio.workspace}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onRefresh}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l1)] px-3 text-xs ui-label text-[var(--ink-2)] hover:text-[var(--ink-1)] cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
          {staleRepos.length > 0 && (
            <button
              type="button"
              disabled={Boolean(scanningPath)}
              onClick={() => onScanStale(staleRepos.slice(0, 5))}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer"
            >
              {scanningPath ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-3.5 w-3.5" />}
              Scan Unscanned ({staleRepos.length})
            </button>
          )}
        </div>
      </div>

      {/* 4 Outcome-Oriented Fleet KPI Tiles */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          {
            label: 'Failing Release Gates',
            value: s.failing_gates,
            tone: s.failing_gates > 0 ? 'text-rose-500' : 'text-emerald-500',
            sub: `Across ${s.total_repos} code repos`,
          },
          {
            label: 'Fleet Reachable KEV / High',
            value: s.fleet_kev_or_high,
            tone: s.fleet_kev_or_high > 0 ? 'text-rose-500' : 'text-emerald-500',
            sub: 'High-priority package CVEs',
          },
          {
            label: 'Dirty Git Branches',
            value: s.dirty_repos,
            tone: s.dirty_repos > 0 ? 'text-amber-500' : 'text-[var(--ink-1)]',
            sub: 'Uncommitted local changes',
          },
          {
            label: 'Unscanned Repos',
            value: s.unscanned_or_stale,
            tone: 'text-[var(--ink-1)]',
            sub: 'Ready for 1-click audit',
          },
        ].map((k) => (
          <div key={k.label} className="rg-card rounded-2xl p-4">
            <div className="text-xs text-[var(--ink-3)]">{k.label}</div>
            <div className={`mt-1.5 text-2xl font-bold tnum tracking-tight ${k.tone}`}>{k.value}</div>
            <div className="mt-0.5 text-[11px] text-[var(--ink-3)]">{k.sub}</div>
          </div>
        ))}
      </div>

      {/* Sortable Fleet Matrix */}
      <div className="rg-card rounded-2xl overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b rg-divider px-4 py-2.5 bg-zinc-50/60 dark:bg-white/[0.015]">
          <span className="text-xs ui-strong text-[var(--ink-1)]">Repositories ({sortedRepos.length})</span>
          <div className="inline-flex items-center gap-1 text-[11.5px]">
            <span className="text-[var(--ink-3)] mr-1">Sort:</span>
            {(['gate', 'findings', 'name'] as const).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setSortBy(k)}
                className={`rounded-md px-2 py-0.5 capitalize cursor-pointer ${
                  sortBy === k ? 'bg-indigo-500/15 text-indigo-500 ui-label' : 'text-[var(--ink-3)] hover:text-[var(--ink-1)]'
                }`}
              >
                {k}
              </button>
            ))}
          </div>
        </div>

        <div className="divide-y rg-divider">
          {sortedRepos.map((repo) => {
            const isRowScanning = scanningPath === repo.path
            return (
              <button
                key={repo.path}
                type="button"
                onClick={() => onSelectRepo(repo)}
                className="group flex w-full flex-wrap sm:flex-nowrap items-center justify-between gap-3 px-4 py-3 text-left hover:bg-[var(--l2)] transition-colors cursor-pointer"
              >
                <div className="flex items-center gap-3 min-w-0 flex-1">
                  <FolderGit2 className="h-4 w-4 shrink-0 text-[var(--ink-3)] group-hover:text-indigo-400" />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-[13.5px] ui-strong text-[var(--ink-1)]">{repo.name}</span>
                      {repo.active && (
                        <span className="rounded bg-indigo-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-500">
                          Active
                        </span>
                      )}
                      {repo.branch && (
                        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--ink-3)]">
                          <GitBranch className="h-3 w-3" />
                          {repo.branch}
                          {repo.dirty && (
                            <span className="h-1.5 w-1.5 rounded-full bg-amber-500" title="Dirty working tree" />
                          )}
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--ink-3)]">
                      {repo.tags.map((t) => (
                        <span key={t} className="rounded border rg-divider px-1.5 py-0.2">
                          {t}
                        </span>
                      ))}
                      {repo.changed_files > 0 && (
                        <span className="text-amber-600 dark:text-amber-400 tnum">
                          {repo.changed_files} changed {repo.changed_files === 1 ? 'file' : 'files'}
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Trend Sparkline */}
                <div className="hidden md:flex items-center justify-center w-20 shrink-0">
                  <MiniSparkline values={repo.sparkline} />
                </div>

                {/* Metrics & Gate Status */}
                <div className="flex items-center gap-3 shrink-0 text-xs tnum">
                  {isRowScanning ? (
                    <span className="inline-flex items-center gap-1.5 text-indigo-400">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Scanning…
                    </span>
                  ) : repo.scanned ? (
                    <>
                      <span
                        className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold ${
                          repo.passed
                            ? 'border-emerald-500/25 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                            : 'border-rose-500/25 bg-rose-500/10 text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {repo.passed ? <CheckCircle2 className="h-3 w-3" /> : <AlertCircle className="h-3 w-3" />}
                        {repo.passed ? 'Pass' : 'Blocked'}
                      </span>
                      <span className="w-16 text-right font-mono text-[var(--ink-2)]">
                        Q {repo.quality_display ?? '–'}
                      </span>
                      <span className="w-20 text-right text-[var(--ink-3)]">
                        {repo.total_findings} issues
                      </span>
                      <span
                        className={`hidden sm:inline-block rounded px-1.5 py-0.5 font-mono text-[10.5px] ${
                          repo.cra_ready
                            ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                            : 'bg-zinc-500/10 text-[var(--ink-3)]'
                        }`}
                        title="EU CRA / SBOM Grade"
                      >
                        SBOM {repo.sbom_grade}
                      </span>
                    </>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[var(--ink-3)] group-hover:text-indigo-400">
                      Run Scan
                      <ArrowRight className="h-3.5 w-3.5" />
                    </span>
                  )}
                </div>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}
