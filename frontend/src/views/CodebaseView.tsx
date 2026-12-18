import React, { useMemo, useState } from 'react'
import { hierarchy, pack, treemap, treemapSquarify } from 'd3-hierarchy'
import {
  Activity,
  ChevronRight,
  CircleDot,
  FileCode2,
  Flame,
  GitCommitHorizontal,
  LayoutGrid,
  Link2,
  Sparkles,
  TrendingUp,
  UserRound,
} from 'lucide-react'
import type { SpaReport } from '../types'
import { computeFileHotspots, splitPath } from '../lib/format'

interface CodebaseViewProps {
  report: SpaReport
  onInspectFile: (file: string) => void
}

type MapMode = 'circles' | 'treemap'
type MapLens = 'risk' | 'churn' | 'findings' | 'bus' | 'size'

interface TreeNodeDatum {
  name: string
  path: string
  loc?: number
  commits?: number
  risk?: number
  findings?: number
  busOwner?: number
  children?: TreeNodeDatum[]
}

function buildHierarchyRoot(report: SpaReport, scopePrefix: string): TreeNodeDatum {
  const hotspots = computeFileHotspots(report)
  const findMap = new Map(hotspots.map((h) => [h.file, h]))
  const busMap = new Map((report.forensics?.bus_factor_risks || []).map((b) => [b.file, b.ownership_pct]))
  const forensicFiles = report.forensics?.hotspots || []

  const allFiles = new Map<string, { loc: number; commits: number; risk: number; findings: number; busOwner: number }>()
  for (const h of forensicFiles) {
    const f = findMap.get(h.file)
    allFiles.set(h.file, {
      loc: Math.max(25, h.loc || 25),
      commits: h.commits || 0,
      risk: h.hotspot_risk || (f?.risk || 0),
      findings: f?.total || 0,
      busOwner: busMap.get(h.file) || 0,
    })
  }
  for (const f of hotspots) {
    if (!allFiles.has(f.file)) {
      allFiles.set(f.file, {
        loc: Math.max(40, f.total * 40),
        commits: f.commits || 0,
        risk: f.risk,
        findings: f.total,
        busOwner: busMap.get(f.file) || 0,
      })
    }
  }

  const root: TreeNodeDatum = { name: scopePrefix || report.project_name, path: scopePrefix, children: [] }
  const dirCache = new Map<string, TreeNodeDatum>([['', root]])

  for (const [fp, stats] of allFiles.entries()) {
    if (scopePrefix && !fp.startsWith(scopePrefix + '/') && fp !== scopePrefix) continue
    const rel = scopePrefix ? fp.slice(scopePrefix.length + 1) : fp
    const parts = rel.split('/').filter(Boolean)
    let curPath = ''
    let parent = root
    for (let i = 0; i < parts.length - 1; i++) {
      curPath = curPath ? `${curPath}/${parts[i]}` : parts[i]
      let next = dirCache.get(curPath)
      if (!next) {
        next = { name: parts[i], path: scopePrefix ? `${scopePrefix}/${curPath}` : curPath, children: [] }
        dirCache.set(curPath, next)
        parent.children!.push(next)
      }
      parent = next
    }
    parent.children!.push({
      name: parts[parts.length - 1] || fp,
      path: fp,
      ...stats,
    })
  }
  return root
}

const SynchronizedTrends: React.FC<{ history: Array<Record<string, number | string>> }> = ({ history }) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null)
  if (!history || history.length < 2) return null

  const w = 320
  const h = 64
  const n = history.length
  const xAt = (i: number) => (i / Math.max(1, n - 1)) * (w - 16) + 8

  const panels = [
    { key: 'quality', label: 'Code Health Score', unit: '/100', color: '#10b981' },
    { key: 'security', label: 'Security Posture', unit: '/100', color: '#6366f1' },
    { key: 'total_findings', label: 'Open Findings', unit: '', color: '#f59e0b' },
  ]

  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-indigo-400" />
          <div>
            <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Longitudinal Trends</h2>
            <p className="text-xs text-[var(--ink-3)]">
              Synchronized single-axis sparklines across {n} recorded scans (.ai/metrics-history.jsonl)
            </p>
          </div>
        </div>
        {hoverIdx !== null && history[hoverIdx] && (
          <span className="font-mono text-[11px] text-indigo-400 tnum">
            Scan #{hoverIdx + 1} · {String(history[hoverIdx].timestamp || '').slice(0, 10)}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {panels.map((p) => {
          const vals = history.map((row) => (typeof row[p.key] === 'number' ? Number(row[p.key]) : 0))
          const lo = Math.min(...vals)
          const hi = Math.max(...vals)
          const span = Math.max(1, hi - lo)
          const pts = vals
            .map((v, i) => `${xAt(i).toFixed(1)},${(h - ((v - lo) / span) * (h - 16) - 8).toFixed(1)}`)
            .join(' ')
          const activeVal = hoverIdx !== null ? vals[hoverIdx] : vals[vals.length - 1]
          const delta = vals[vals.length - 1] - vals[0]
          return (
            <div key={p.key} className="rg-surface-alt rounded-xl p-3">
              <div className="flex items-baseline justify-between text-xs mb-1">
                <span className="text-[var(--ink-2)] ui-label">{p.label}</span>
                <span className="font-mono font-bold text-[var(--ink-1)] tnum">
                  {activeVal.toFixed(0)}
                  {p.unit}{' '}
                  <span className="text-[10.5px] text-[var(--ink-3)]">
                    ({delta >= 0 ? '+' : ''}{delta.toFixed(0)})
                  </span>
                </span>
              </div>
              <svg
                viewBox={`0 0 ${w} ${h}`}
                className="w-full h-14 block"
                onMouseLeave={() => setHoverIdx(null)}
              >
                <polyline
                  fill="none"
                  stroke={p.color}
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={pts}
                />
                {vals.map((v, i) => {
                  const cx = xAt(i)
                  const cy = h - ((v - lo) / span) * (h - 16) - 8
                  return (
                    <g key={i} onMouseEnter={() => setHoverIdx(i)} className="cursor-pointer">
                      <rect x={cx - 12} y={0} width={24} height={h} fill="transparent" />
                      {hoverIdx === i && (
                        <>
                          <line x1={cx} y1={0} x2={cx} y2={h} stroke="currentColor" strokeOpacity="0.2" strokeDasharray="2 2" />
                          <circle cx={cx} cy={cy} r={3.5} fill={p.color} />
                        </>
                      )}
                    </g>
                  )
                })}
              </svg>
            </div>
          )
        })}
      </div>
    </section>
  )
}

export const CodebaseView: React.FC<CodebaseViewProps> = ({ report, onInspectFile }) => {
  const [mapMode, setMapMode] = useState<MapMode>('circles')
  const [lens, setLens] = useState<MapLens>('risk')
  const [zoomDir, setZoomDir] = useState('')
  const [selectedFile, setSelectedFile] = useState<string | null>(null)
  const [showCouplingArcs, setShowCouplingArcs] = useState(true)

  const forensics = report.forensics || {}
  const hotspots = useMemo(() => computeFileHotspots(report), [report])
  const maxRisk = useMemo(() => Math.max(1, ...hotspots.map((h) => h.risk)), [hotspots])

  const rootDatum = useMemo(() => buildHierarchyRoot(report, zoomDir), [report, zoomDir])

  const { circleNodes, treemapLeaves, maxLensVal, nodePosByPath } = useMemo(() => {
    const hRoot = hierarchy<TreeNodeDatum>(rootDatum)
      .sum((d) => (d.children ? 0 : Math.max(25, d.loc || 25)))
      .sort((a, b) => (b.value || 0) - (a.value || 0))

    const lensValue = (d: TreeNodeDatum): number => {
      if (lens === 'churn') return d.commits || 0
      if (lens === 'findings') return d.findings || 0
      if (lens === 'bus') return d.busOwner || 0
      if (lens === 'size') return d.loc || 0
      return d.risk || 0
    }

    const leaves = hRoot.leaves()
    const maxV = Math.max(1, ...leaves.map((l) => lensValue(l.data)))

    const packed = pack<TreeNodeDatum>().size([920, 340]).padding(6)(hRoot.copy())
    const tm = treemap<TreeNodeDatum>().tile(treemapSquarify).size([920, 290]).paddingOuter(5).paddingInner(4)(hRoot.copy())

    const posMap = new Map<string, { x: number; y: number }>()
    if (mapMode === 'circles') {
      for (const n of packed.leaves()) posMap.set(n.data.path, { x: n.x, y: n.y })
    } else {
      for (const n of tm.leaves()) posMap.set(n.data.path, { x: (n.x0 + n.x1) / 2, y: (n.y0 + n.y1) / 2 })
    }

    return {
      circleNodes: packed.descendants(),
      treemapLeaves: tm.leaves(),
      maxLensVal: maxV,
      nodePosByPath: posMap,
    }
  }, [rootDatum, lens, mapMode])

  const lensValueOf = (d: TreeNodeDatum): number => {
    if (lens === 'churn') return d.commits || 0
    if (lens === 'findings') return d.findings || 0
    if (lens === 'bus') return d.busOwner || 0
    if (lens === 'size') return d.loc || 0
    return d.risk || 0
  }

  const fillForLeaf = (d: TreeNodeDatum) => {
    const v = lensValueOf(d)
    if (v <= 0) return { fill: 'oklch(0.68 0.12 156 / 0.16)', stroke: 'oklch(0.68 0.14 156 / 0.45)' }
    const ratio = v / maxLensVal
    if (ratio >= 0.65) return { fill: 'oklch(0.68 0.16 18 / 0.22)', stroke: 'oklch(0.70 0.16 18 / 0.58)' }
    if (ratio >= 0.28) return { fill: 'oklch(0.74 0.15 76 / 0.20)', stroke: 'oklch(0.74 0.15 76 / 0.52)' }
    return { fill: 'oklch(0.66 0.15 264 / 0.18)', stroke: 'oklch(0.66 0.15 264 / 0.48)' }
  }

  const couplingArcs = useMemo(() => {
    if (!showCouplingArcs) return []
    const pairs = forensics.change_coupling || []
    const cx = 460
    const cy = mapMode === 'circles' ? 170 : 145
    return pairs
      .map((c) => {
        const a = nodePosByPath.get(c.file_a)
        const b = nodePosByPath.get(c.file_b)
        if (!a || !b) return null
        // Holten HEB-inspired quadratic Bezier pulled toward the hierarchy center (beta = 0.72)
        const beta = 0.72
        const mx = (a.x + b.x) / 2
        const my = (a.y + b.y) / 2
        const ctrlX = mx * (1 - beta) + cx * beta
        const ctrlY = my * (1 - beta) + cy * beta
        const focused = !selectedFile || selectedFile === c.file_a || selectedFile === c.file_b
        return { ...c, d: `M ${a.x.toFixed(1)} ${a.y.toFixed(1)} Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`, focused }
      })
      .filter((x): x is NonNullable<typeof x> => x !== null)
  }, [forensics.change_coupling, nodePosByPath, showCouplingArcs, mapMode, selectedFile])

  const selectedCouplings = useMemo(
    () =>
      selectedFile
        ? (forensics.change_coupling || []).filter((c) => c.file_a === selectedFile || c.file_b === selectedFile)
        : [],
    [selectedFile, forensics.change_coupling]
  )

  const breadcrumbs = zoomDir ? zoomDir.split('/').filter(Boolean) : []

  return (
    <div className="space-y-5 animate-fade-up">
      {/* 4 Git Forensics KPI Cards */}
      {forensics.available && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { icon: GitCommitHorizontal, label: 'Recent Commits', value: forensics.commits_analyzed ?? 0, sub: `Last ${forensics.window_days || 180} days`, color: 'text-indigo-400' },
            { icon: Sparkles, label: 'AI-Assisted', value: forensics.ai_attributed_commits ?? 0, sub: 'Co-authored commits', color: 'text-violet-400' },
            { icon: Flame, label: 'Fast-Changing', value: forensics.rapid_churn_files ?? 0, sub: '3+ edits in 14d', color: 'text-amber-400' },
            { icon: UserRound, label: 'Single-Owner', value: forensics.bus_factor_risks?.length ?? 0, sub: '≥80% by 1 author', color: 'text-rose-400' },
          ].map((stat) => (
            <div key={stat.label} className="rg-card rounded-2xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-[var(--ink-3)]">{stat.label}</span>
                <stat.icon className={`h-4 w-4 ${stat.color}`} />
              </div>
              <div className="mt-1.5 text-2xl font-bold text-[var(--ink-1)] tnum">{stat.value}</div>
              <div className="mt-0.5 text-[11px] text-[var(--ink-3)]">{stat.sub}</div>
            </div>
          ))}
        </div>
      )}

      {/* Zoomable Multi-Lens System Map (CodeScene X-Ray Circle Pack + Treemap + HEB Coupling) */}
      <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div>
            <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">
              Zoomable Multi-Lens System Map
            </h2>
            <p className="text-xs text-[var(--ink-3)]">
              Click directories to zoom · Click files for X-Ray coupling &amp; issues
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Circle Pack vs Treemap */}
            <div className="inline-flex rounded-lg border rg-divider bg-[var(--l2)] p-0.5">
              <button
                type="button"
                onClick={() => setMapMode('circles')}
                className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] ui-label cursor-pointer ${
                  mapMode === 'circles' ? 'bg-[var(--l1)] text-[var(--ink-1)] shadow-xs' : 'text-[var(--ink-3)]'
                }`}
              >
                <CircleDot className="h-3 w-3" />
                Circle Pack
              </button>
              <button
                type="button"
                onClick={() => setMapMode('treemap')}
                className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] ui-label cursor-pointer ${
                  mapMode === 'treemap' ? 'bg-[var(--l1)] text-[var(--ink-1)] shadow-xs' : 'text-[var(--ink-3)]'
                }`}
              >
                <LayoutGrid className="h-3 w-3" />
                Treemap
              </button>
            </div>

            {forensics.change_coupling && forensics.change_coupling.length > 0 && (
              <button
                type="button"
                onClick={() => setShowCouplingArcs((v) => !v)}
                className={`inline-flex h-7 items-center gap-1 rounded-lg border px-2 text-[11px] ui-label cursor-pointer ${
                  showCouplingArcs
                    ? 'border-indigo-500/40 bg-indigo-500/12 text-indigo-600 dark:text-indigo-300'
                    : 'rg-divider text-[var(--ink-3)]'
                }`}
              >
                <Link2 className="h-3 w-3" />
                HEB Coupling
              </button>
            )}
          </div>
        </div>

        {/* 5 Instant Lens Pills + Directory Breadcrumb */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1">
            {(
              [
                ['risk', 'Composite Risk'],
                ['churn', 'Git Churn'],
                ['findings', 'Finding Density'],
                ['bus', 'Bus Factor'],
                ['size', 'File Size'],
              ] as Array<[MapLens, string]>
            ).map(([id, lbl]) => (
              <button
                key={id}
                type="button"
                onClick={() => setLens(id)}
                className={`h-6.5 rounded-full px-2.5 text-[11px] ui-label transition-colors cursor-pointer ${
                  lens === id
                    ? 'bg-indigo-600 text-white'
                    : 'bg-[var(--l2)] text-[var(--ink-2)] hover:text-[var(--ink-1)]'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1 font-mono text-[11px] text-[var(--ink-3)]">
            <button
              type="button"
              onClick={() => setZoomDir('')}
              className={`hover:text-indigo-400 cursor-pointer ${!zoomDir ? 'text-[var(--ink-1)] font-semibold' : ''}`}
            >
              {report.project_name}
            </button>
            {breadcrumbs.map((seg, i) => {
              const target = breadcrumbs.slice(0, i + 1).join('/')
              return (
                <React.Fragment key={target}>
                  <span>/</span>
                  <button
                    type="button"
                    onClick={() => setZoomDir(target)}
                    className="hover:text-indigo-400 cursor-pointer"
                  >
                    {seg}
                  </button>
                </React.Fragment>
              )
            })}
          </div>
        </div>

        {/* Interactive SVG Canvas */}
        <div className="overflow-hidden rounded-xl border rg-divider bg-[var(--l0)] p-2">
          {mapMode === 'circles' ? (
            <svg viewBox="0 0 920 340" className="w-full h-auto block" role="img" aria-label="Zoomable circle pack system map">
              {circleNodes.map((n) => {
                if (n.depth === 0) return null
                const isDir = Boolean(n.children && n.children.length > 0)
                if (isDir) {
                  return (
                    <g
                      key={n.data.path}
                      onClick={() => setZoomDir(n.data.path)}
                      className="cursor-pointer"
                    >
                      <circle
                        cx={n.x}
                        cy={n.y}
                        r={n.r}
                        fill="oklch(0.5 0.01 260 / 0.05)"
                        stroke="var(--hairline-strong)"
                        strokeDasharray="3 3"
                      />
                      {n.r > 28 && (
                        <text
                          x={n.x}
                          y={n.y - n.r + 13}
                          textAnchor="middle"
                          className="fill-[var(--ink-3)] font-mono text-[10px]"
                        >
                          {n.data.name}
                        </text>
                      )}
                    </g>
                  )
                }
                const tone = fillForLeaf(n.data)
                const isSel = selectedFile === n.data.path
                return (
                  <g
                    key={n.data.path}
                    onClick={() => setSelectedFile(n.data.path)}
                    onDoubleClick={() => onInspectFile(n.data.path)}
                    className="cursor-pointer"
                  >
                    <title>
                      {`${n.data.path} — ${n.data.loc || 0} LOC, ${n.data.commits || 0} commits, ${n.data.findings || 0} findings`}
                    </title>
                    <circle
                      cx={n.x}
                      cy={n.y}
                      r={Math.max(5, n.r)}
                      fill={tone.fill}
                      stroke={isSel ? 'var(--accent)' : tone.stroke}
                      strokeWidth={isSel ? 2.4 : 1.2}
                    />
                    {n.r >= 22 && (
                      <text
                        x={n.x}
                        y={n.y + 3}
                        textAnchor="middle"
                        className="fill-[var(--ink-1)] font-mono text-[10px] font-medium pointer-events-none"
                      >
                        {n.data.name.length > Math.floor(n.r / 3.4)
                          ? `${n.data.name.slice(0, Math.max(4, Math.floor(n.r / 3.4)))}…`
                          : n.data.name}
                      </text>
                    )}
                  </g>
                )
              })}
              {/* Holten HEB Coupling Splines */}
              {couplingArcs.map((arc, idx) => (
                <path
                  key={idx}
                  d={arc.d}
                  fill="none"
                  stroke={arc.coupling_pct >= 60 ? 'oklch(0.70 0.16 18)' : 'oklch(0.72 0.14 230)'}
                  strokeWidth={arc.focused ? 1.8 : 1}
                  strokeOpacity={arc.focused ? 0.65 : 0.12}
                  className="pointer-events-none"
                />
              ))}
            </svg>
          ) : (
            <svg viewBox="0 0 920 290" className="w-full h-auto block" role="img" aria-label="Squarified system treemap">
              {treemapLeaves.map((leaf) => {
                const w = Math.max(4, leaf.x1 - leaf.x0)
                const h = Math.max(4, leaf.y1 - leaf.y0)
                const tone = fillForLeaf(leaf.data)
                const isSel = selectedFile === leaf.data.path
                const maxCh = Math.max(5, Math.floor((w - 14) / 7))
                const lbl = leaf.data.name.length <= maxCh ? leaf.data.name : `${leaf.data.name.slice(0, maxCh - 1)}…`
                return (
                  <g
                    key={leaf.data.path}
                    onClick={() => setSelectedFile(leaf.data.path)}
                    onDoubleClick={() => onInspectFile(leaf.data.path)}
                    className="cursor-pointer"
                  >
                    <title>{`${leaf.data.path} — ${leaf.data.loc || 0} LOC, ${leaf.data.commits || 0} commits`}</title>
                    <rect
                      x={leaf.x0}
                      y={leaf.y0}
                      width={w}
                      height={h}
                      rx={6}
                      fill={tone.fill}
                      stroke={isSel ? 'var(--accent)' : tone.stroke}
                      strokeWidth={isSel ? 2.2 : 1.1}
                    />
                    {w >= 54 && h >= 28 && (
                      <text x={leaf.x0 + 8} y={leaf.y0 + 18} className="fill-[var(--ink-1)] font-mono text-[11px] font-medium">
                        {lbl}
                      </text>
                    )}
                    {w >= 68 && h >= 44 && (
                      <text x={leaf.x0 + 8} y={leaf.y0 + 34} className="fill-[var(--ink-3)] text-[10px] tnum">
                        {leaf.data.loc}L · {leaf.data.commits || 0}c
                      </text>
                    )}
                  </g>
                )
              })}
            </svg>
          )}
        </div>

        {/* Selected File X-Ray Bar */}
        {selectedFile && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-500/30 bg-indigo-500/8 px-3.5 py-2.5 text-xs animate-fade-up">
            <div className="min-w-0">
              <div className="font-mono ui-strong text-[var(--ink-1)] truncate">{selectedFile}</div>
              <div className="text-[11px] text-[var(--ink-3)]">
                {selectedCouplings.length > 0
                  ? `Coupled with ${selectedCouplings
                      .map((c) => `${splitPath(c.file_a === selectedFile ? c.file_b : c.file_a).base} (${c.coupling_pct}%)`)
                      .slice(0, 3)
                      .join(', ')}`
                  : 'No strong temporal change coupling detected for this file.'}
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => onInspectFile(selectedFile)}
                className="inline-flex h-7 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 text-[11.5px] font-semibold text-white hover:bg-indigo-500 cursor-pointer"
              >
                Inspect Issues →
              </button>
              <button
                type="button"
                onClick={() => setSelectedFile(null)}
                className="text-[11px] text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer"
              >
                Clear
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Longitudinal Trends (.ai/metrics-history.jsonl) */}
      <SynchronizedTrends history={report.history || []} />

      {/* Ranked Files List */}
      <section>
        <div className="mb-2 flex items-baseline justify-between">
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Files Ranked by Risk ({hotspots.length})</h2>
          <span className="text-xs text-[var(--ink-3)]">Click to inspect issues</span>
        </div>
        {hotspots.length === 0 ? (
          <div className="rg-card rounded-2xl p-8 text-center text-xs text-[var(--ink-3)]">
            No offending files detected — repository is clean.
          </div>
        ) : (
          <div className="rg-card overflow-hidden rounded-2xl divide-y rg-divider">
            {hotspots.map((h) => {
              const { base, dir } = splitPath(h.file)
              const pct = Math.max(6, (h.risk / maxRisk) * 100)
              const barColor = h.high ? 'bg-rose-500' : h.medium ? 'bg-amber-500' : 'bg-indigo-500'
              return (
                <button
                  key={h.file}
                  type="button"
                  onClick={() => onInspectFile(h.file)}
                  className="group flex w-full items-center justify-between gap-4 px-4 py-2.5 text-left hover:bg-[var(--l2)] transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-3 min-w-0 flex-1">
                    <FileCode2 className="h-4 w-4 shrink-0 text-[var(--ink-3)] group-hover:text-indigo-400" />
                    <div className="min-w-0">
                      <div className="truncate font-mono text-[13px] ui-strong text-[var(--ink-1)]">{base}</div>
                      {dir && <div className="truncate font-mono text-[11px] text-[var(--ink-3)]">{dir}</div>}
                    </div>
                  </div>
                  <div className="hidden sm:flex items-center gap-2.5 w-32 shrink-0">
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                      <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                    </div>
                    <span className="w-7 text-right font-mono text-xs font-semibold text-[var(--ink-2)] tnum">{h.risk}</span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {h.high > 0 && <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[11px] font-semibold text-rose-500 tnum">{h.high} high</span>}
                    {h.medium > 0 && <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[11px] font-semibold text-amber-500 tnum">{h.medium} med</span>}
                    {h.low > 0 && <span className="rounded bg-sky-500/15 px-1.5 py-0.5 text-[11px] font-semibold text-sky-500 tnum">{h.low} low</span>}
                    {h.commits > 0 && (
                      <span className="hidden md:inline text-[11px] text-[var(--ink-3)] tnum whitespace-nowrap ml-1">
                        {h.commits} {h.commits === 1 ? 'commit' : 'commits'}
                      </span>
                    )}
                    <ChevronRight className="h-4 w-4 text-[var(--ink-3)]" />
                  </div>
                </button>
              )
            })}
          </div>
        )}
      </section>

      {/* Change Coupling & Bus Factor */}
      {forensics.available && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rg-card rounded-2xl p-4">
            <div className="mb-2.5 flex items-center gap-2">
              <Link2 className="h-4 w-4 text-indigo-400" />
              <h3 className="text-[13.5px] ui-strong text-[var(--ink-1)]">Temporal Change Coupling</h3>
            </div>
            {forensics.change_coupling && forensics.change_coupling.length > 0 ? (
              <div className="divide-y rg-divider">
                {forensics.change_coupling.slice(0, 6).map((c, i) => (
                  <div key={i} className="flex items-center justify-between gap-3 py-2 text-xs">
                    <div className="min-w-0 font-mono">
                      <div className="truncate ui-label text-[var(--ink-1)]">{splitPath(c.file_a).base}</div>
                      <div className="truncate text-[11px] text-[var(--ink-3)]">↔ {splitPath(c.file_b).base}</div>
                    </div>
                    <div className="shrink-0 text-right tnum">
                      <div className="font-semibold text-indigo-400">{c.coupling_pct}%</div>
                      <div className="text-[10.5px] text-[var(--ink-3)]">{c.shared_commits} commits</div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-3 text-xs text-[var(--ink-3)]">No strong temporal coupling detected.</p>
            )}
          </div>

          <div className="rg-card rounded-2xl p-4">
            <div className="mb-2.5 flex items-center gap-2">
              <Activity className="h-4 w-4 text-amber-400" />
              <h3 className="text-[13.5px] ui-strong text-[var(--ink-1)]">Bus-Factor Knowledge Silos</h3>
            </div>
            {forensics.bus_factor_risks && forensics.bus_factor_risks.length > 0 ? (
              <div className="divide-y rg-divider">
                {forensics.bus_factor_risks.slice(0, 6).map((b, i) => (
                  <div key={i} className="flex items-center justify-between gap-3 py-2 text-xs">
                    <div className="min-w-0 font-mono">
                      <div className="truncate ui-label text-[var(--ink-1)]">{splitPath(b.file).base}</div>
                      <div className="truncate text-[11px] text-[var(--ink-3)]">{splitPath(b.file).dir}</div>
                    </div>
                    <span className="shrink-0 rounded bg-amber-500/14 px-2 py-0.5 text-[11px] font-semibold text-amber-500 tnum">
                      {b.ownership_pct}% · {b.commits}c
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-3 text-xs text-[var(--ink-3)]">Knowledge is evenly shared across hotspots.</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
