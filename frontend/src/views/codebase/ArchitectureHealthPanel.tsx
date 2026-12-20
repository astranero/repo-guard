import React from 'react'
import { Boxes, CheckCircle2, GitCompare, Layers, Network } from 'lucide-react'
import type { ArchClassMetric, ArchHealthReport, ArchModuleMetric } from '../../types'
import { scoreBand, splitPath, type ScoreBand } from '../../lib/format'

interface ArchitectureHealthPanelProps {
  arch?: ArchHealthReport
  onInspectFile: (file: string) => void
}

const ARCH_SCORE_TONES: Record<ScoreBand, string> = {
  none: 'text-[var(--ink-2)]',
  good: 'text-emerald-500',
  warn: 'text-amber-500',
  bad: 'text-rose-500',
}

const ArchStatTile: React.FC<{ label: string; value: string | number; sub: string; tone?: string }> = ({
  label,
  value,
  sub,
  tone = 'text-[var(--ink-1)]',
}) => (
  <div className="rg-surface-alt rounded-xl px-3 py-2.5 border rg-divider">
    <div className="text-[11px] text-[var(--ink-3)]">{label}</div>
    <div className={`mt-1 text-lg font-bold tnum ${tone}`}>{value}</div>
    <div className="mt-0.5 text-[10.5px] text-[var(--ink-3)] truncate">{sub}</div>
  </div>
)

const CohesionList: React.FC<{
  classes: ArchClassMetric[]
  onInspectFile: (file: string) => void
}> = ({ classes, onInspectFile }) => (
  <div className="rg-surface-alt rounded-xl border rg-divider p-3.5 space-y-2.5">
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-1.5 text-xs ui-strong text-[var(--ink-1)]">
        <Boxes className="h-3.5 w-3.5 text-indigo-400" />
        Class Cohesion &amp; God-Classes (LCOM4)
      </div>
      <span className="text-[10.5px] text-[var(--ink-3)] tnum">{classes.length} flagged</span>
    </div>
    {classes.length === 0 ? (
      <div className="flex items-center gap-1.5 py-2 text-xs text-emerald-500">
        <CheckCircle2 className="h-3.5 w-3.5" />
        All analyzed classes have single-responsibility cohesion (LCOM4 = 1).
      </div>
    ) : (
      <div className="divide-y rg-divider max-h-56 overflow-y-auto">
        {classes.slice(0, 8).map((c) => {
          const { base } = splitPath(c.file)
          return (
            <button
              key={`${c.file}:${c.class}:${c.line}`}
              type="button"
              onClick={() => onInspectFile(c.file)}
              className="flex w-full items-center justify-between gap-2 py-2 text-left hover:bg-[var(--l2)] rounded-lg px-1.5 transition-colors cursor-pointer"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="font-mono text-xs ui-strong text-[var(--ink-1)] truncate">{c.class}</span>
                  {c.is_god_class && (
                    <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[9.5px] font-semibold text-rose-500">
                      GOD CLASS
                    </span>
                  )}
                </div>
                <div className="font-mono text-[10.5px] text-[var(--ink-3)] truncate">
                  {base}:{c.line} · {c.methods} methods · {c.lines} lines
                </div>
              </div>
              <span
                className={`shrink-0 rounded-md border px-1.5 py-0.5 font-mono text-[10.5px] font-semibold tnum ${
                  c.lcom4 >= 3
                    ? 'border-rose-500/30 bg-rose-500/10 text-rose-500'
                    : 'border-amber-500/30 bg-amber-500/10 text-amber-500'
                }`}
              >
                LCOM4 {c.lcom4}
              </span>
            </button>
          )
        })}
      </div>
    )}
  </div>
)

const ZONE_STYLES: Record<string, { text: string; cls: string }> = {
  zone_of_pain: { text: 'Zone of Pain', cls: 'text-amber-500 bg-amber-500/10 border-amber-500/25' },
  zone_of_uselessness: { text: 'Over-Abstract', cls: 'text-sky-400 bg-sky-500/10 border-sky-500/25' },
}

const DEFAULT_ZONE_STYLE = { text: 'Main Seq', cls: 'text-emerald-500 bg-emerald-500/10 border-emerald-500/20' }

const ModuleMetricsList: React.FC<{
  modules: ArchModuleMetric[]
  onInspectFile: (file: string) => void
}> = ({ modules, onInspectFile }) => (
  <div className="rg-surface-alt rounded-xl border rg-divider p-3.5 space-y-2.5">
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-1.5 text-xs ui-strong text-[var(--ink-1)]">
        <Network className="h-3.5 w-3.5 text-violet-400" />
        Robert Martin Coupling (Ca / Ce / Instability)
      </div>
      <span className="text-[10.5px] text-[var(--ink-3)] tnum">Top {Math.min(8, modules.length)} hubs</span>
    </div>
    {modules.length === 0 ? (
      <div className="py-2 text-xs text-[var(--ink-3)]">No cross-module static import edges detected.</div>
    ) : (
      <div className="divide-y rg-divider max-h-56 overflow-y-auto">
        {modules.slice(0, 8).map((m) => {
          const { base, dir } = splitPath(m.file)
          const z = ZONE_STYLES[m.zone] ?? DEFAULT_ZONE_STYLE
          return (
            <button
              key={m.file}
              type="button"
              onClick={() => onInspectFile(m.file)}
              className="flex w-full items-center justify-between gap-2 py-2 text-left hover:bg-[var(--l2)] rounded-lg px-1.5 transition-colors cursor-pointer"
            >
              <div className="min-w-0">
                <div className="font-mono text-xs ui-strong text-[var(--ink-1)] truncate">{base}</div>
                <div className="font-mono text-[10.5px] text-[var(--ink-3)] truncate">
                  {dir || '.'} · Ca {m.ca} · Ce {m.ce} · I={m.instability.toFixed(2)} · D={m.distance.toFixed(2)}
                </div>
              </div>
              <span className={`shrink-0 rounded-md border px-1.5 py-0.5 text-[10px] ui-label ${z.cls}`}>
                {z.text}
              </span>
            </button>
          )
        })}
      </div>
    )}
  </div>
)

const HiddenCouplingCallout: React.FC<{ pairs: NonNullable<ArchHealthReport['hidden_coupling']> }> = ({ pairs }) => {
  if (pairs.length === 0) return null
  return (
    <div className="rounded-xl border border-amber-500/25 bg-amber-500/6 px-3.5 py-2.5 text-xs space-y-1">
      <div className="flex items-center gap-1.5 ui-strong text-amber-500">
        <GitCompare className="h-3.5 w-3.5" />
        Hidden Temporal Coupling (no static import link)
      </div>
      {pairs.slice(0, 4).map((p) => (
        <div key={`${p.file_a}-${p.file_b}`} className="font-mono text-[11px] text-[var(--ink-2)]">
          {splitPath(p.file_a).base} ↔ {splitPath(p.file_b).base} ({p.coupling_pct.toFixed(0)}% across {p.shared_commits} commits)
        </div>
      ))}
    </div>
  )
}

function summarizeArchTiles(arch: ArchHealthReport) {
  const sum = arch.summary || {}
  const modQ = arch.modularity_q ?? sum.modularity_q ?? 0
  const leakagePct = Math.round(((arch.boundary_leakage_ratio ?? sum.boundary_leakage_ratio ?? 0) as number) * 100)
  const communities = arch.communities_count ?? sum.communities_detected ?? 0
  const shallow = arch.shallow_modules || []
  const hidden = arch.hidden_coupling || []
  return { modQ, leakagePct, communities, shallow, hidden }
}

export const ArchitectureHealthPanel: React.FC<ArchitectureHealthPanelProps> = ({ arch, onInspectFile }) => {
  if (!arch || arch.score == null) return null
  const { modQ, leakagePct, communities, shallow, hidden } = summarizeArchTiles(arch)
  const shallowSub = shallow.length === 0 ? 'Zero lasagna modules' : 'Pass-through wrapper files'

  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)] flex items-center gap-1.5">
            <Layers className="h-4 w-4 text-indigo-400" />
            Architecture Health &amp; Anti-Lasagna Analysis (v4.0)
          </h2>
          <p className="text-xs text-[var(--ink-3)]">
            LCOM4 cohesion, Robert Martin package stability, LPA community modularity &amp; shallow-wrapper checks
          </p>
        </div>
        <span className={`font-mono text-sm font-bold tnum ${ARCH_SCORE_TONES[scoreBand(arch.score, 85, 70)]}`}>
          {arch.score.toFixed(1)}/100
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <ArchStatTile label="Modularity Q" value={modQ.toFixed(2)} sub={`${communities} emergent clusters`} tone={modQ >= 0.35 ? 'text-emerald-500' : 'text-amber-500'} />
        <ArchStatTile label="Boundary Leakage" value={`${leakagePct}%`} sub="Cross-directory import edges" tone={leakagePct <= 35 ? 'text-emerald-500' : 'text-amber-500'} />
        <ArchStatTile label="Shallow Wrappers" value={shallow.length} sub={shallowSub} tone={shallow.length === 0 ? 'text-emerald-500' : 'text-amber-500'} />
        <ArchStatTile label="Hidden Coupling" value={hidden.length} sub="Co-changed w/o static edge" tone={hidden.length === 0 ? 'text-emerald-500' : 'text-amber-500'} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
        <CohesionList classes={arch.top_classes || []} onInspectFile={onInspectFile} />
        <ModuleMetricsList modules={arch.top_modules || []} onInspectFile={onInspectFile} />
      </div>

      <HiddenCouplingCallout pairs={hidden} />
    </section>
  )
}
