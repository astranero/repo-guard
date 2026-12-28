import React, { useState } from 'react'
import type { HierarchyCircularNode, HierarchyRectangularNode } from 'd3-hierarchy'
import { Activity, ChevronRight, FileCode2, Link2, TrendingUp } from 'lucide-react'
import type { Forensics, SpaReport } from '../../types'
import { splitPath, type FileHotspot } from '../../lib/format'

export type MapMode = 'circles' | 'treemap'
export type MapLens = 'risk' | 'churn' | 'findings' | 'bus' | 'size'

export interface TreeNodeDatum {
  name: string
  path: string
  loc?: number
  commits?: number
  risk?: number
  findings?: number
  busOwner?: number
  children?: TreeNodeDatum[]
}

export function getLensValue(d: TreeNodeDatum, lens: MapLens): number {
  if (lens === 'churn') return d.commits || 0
  if (lens === 'findings') return d.findings || 0
  if (lens === 'bus') return d.busOwner || 0
  if (lens === 'size') return d.loc || 0
  return d.risk || 0
}

export function leafTone(val: number, maxVal: number) {
  if (val <= 0) return { fill: 'oklch(0.68 0.12 156 / 0.16)', stroke: 'oklch(0.68 0.14 156 / 0.45)' }
  const ratio = val / maxVal
  if (ratio >= 0.65) return { fill: 'oklch(0.68 0.16 18 / 0.22)', stroke: 'oklch(0.70 0.16 18 / 0.58)' }
  if (ratio >= 0.28) return { fill: 'oklch(0.74 0.15 76 / 0.20)', stroke: 'oklch(0.74 0.15 76 / 0.52)' }
  return { fill: 'oklch(0.66 0.15 264 / 0.18)', stroke: 'oklch(0.66 0.15 264 / 0.48)' }
}

interface FileStatRow {
  loc: number
  commits: number
  risk: number
  findings: number
  busOwner: number
}

function statsFromForensics(
  h: NonNullable<Forensics['hotspots']>[number],
  f: FileHotspot | undefined,
  busOwner: number
): FileStatRow {
  return {
    loc: Math.max(25, h.loc || 25),
    commits: h.commits || 0,
    risk: h.hotspot_risk || (f?.risk || 0),
    findings: f?.total || 0,
    busOwner,
  }
}

function statsFromHotspot(f: FileHotspot, busOwner: number): FileStatRow {
  return { loc: Math.max(40, f.total * 40), commits: f.commits || 0, risk: f.risk, findings: f.total, busOwner }
}

function collectFileStats(report: SpaReport, hotspots: FileHotspot[]) {
  const findMap = new Map(hotspots.map((h) => [h.file, h]))
  const busMap = new Map((report.forensics?.bus_factor_risks || []).map((b) => [b.file, b.ownership_pct]))
  const allFiles = new Map<string, FileStatRow>()
  for (const h of report.forensics?.hotspots || []) {
    allFiles.set(h.file, statsFromForensics(h, findMap.get(h.file), busMap.get(h.file) || 0))
  }
  for (const f of hotspots) {
    if (!allFiles.has(f.file)) allFiles.set(f.file, statsFromHotspot(f, busMap.get(f.file) || 0))
  }
  return allFiles
}

function insertIntoTree(
  root: TreeNodeDatum,
  dirCache: Map<string, TreeNodeDatum>,
  scopePrefix: string,
  fp: string,
  stats: Omit<TreeNodeDatum, 'name' | 'path' | 'children'>
) {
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
  parent.children!.push({ name: parts[parts.length - 1] || fp, path: fp, ...stats })
}

export function buildHierarchyRoot(report: SpaReport, hotspots: FileHotspot[], scopePrefix: string): TreeNodeDatum {
  const root: TreeNodeDatum = { name: scopePrefix || report.project_name, path: scopePrefix, children: [] }
  const dirCache = new Map<string, TreeNodeDatum>([['', root]])
  for (const [fp, stats] of collectFileStats(report, hotspots).entries()) {
    if (scopePrefix && !fp.startsWith(scopePrefix + '/') && fp !== scopePrefix) continue
    insertIntoTree(root, dirCache, scopePrefix, fp, stats)
  }
  return root
}

const TREND_PANELS = [
  { key: 'quality', label: 'Code Health Score', unit: '/100', color: '#10b981' },
  { key: 'security', label: 'Security Posture', unit: '/100', color: '#6366f1' },
  { key: 'total_findings', label: 'Open Findings', unit: '', color: '#f59e0b' },
]

const TREND_W = 320
const TREND_H = 64

const TrendSparklineCard: React.FC<{
  panel: (typeof TREND_PANELS)[number]
  history: Array<Record<string, number | string>>
  hoverIdx: number | null
  onHover: (idx: number | null) => void
}> = ({ panel: p, history, hoverIdx, onHover }) => {
  const n = history.length
  const xAt = (i: number) => (i / Math.max(1, n - 1)) * (TREND_W - 16) + 8
  const vals = history.map((row) => (typeof row[p.key] === 'number' ? Number(row[p.key]) : 0))
  const lo = Math.min(...vals)
  const span = Math.max(1, Math.max(...vals) - lo)
  const pts = vals.map((v, i) => `${xAt(i).toFixed(1)},${(TREND_H - ((v - lo) / span) * (TREND_H - 16) - 8).toFixed(1)}`).join(' ')
  const activeVal = hoverIdx !== null ? vals[hoverIdx] : vals[vals.length - 1]
  const delta = vals[vals.length - 1] - vals[0]

  return (
    <div className="rg-surface-alt rounded-xl p-3">
      <div className="flex items-baseline justify-between text-xs mb-1">
        <span className="text-[var(--ink-2)] ui-label">{p.label}</span>
        <span className="font-mono font-bold text-[var(--ink-1)] tnum">
          {activeVal.toFixed(0)}{p.unit}{' '}
          <span className="text-[10.5px] text-[var(--ink-3)]">({delta >= 0 ? '+' : ''}{delta.toFixed(0)})</span>
        </span>
      </div>
      <svg viewBox={`0 0 ${TREND_W} ${TREND_H}`} className="w-full h-14 block" onMouseLeave={() => onHover(null)}>
        <polyline fill="none" stroke={p.color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={pts} />
        {vals.map((v, i) => {
          const cx = xAt(i)
          const cy = TREND_H - ((v - lo) / span) * (TREND_H - 16) - 8
          return (
            <g key={i} onMouseEnter={() => onHover(i)} className="cursor-pointer">
              <rect x={cx - 12} y={0} width={24} height={TREND_H} fill="transparent" />
              {hoverIdx === i && (
                <>
                  <line x1={cx} y1={0} x2={cx} y2={TREND_H} stroke="currentColor" strokeOpacity="0.2" strokeDasharray="2 2" />
                  <circle cx={cx} cy={cy} r={3.5} fill={p.color} />
                </>
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}

export const SynchronizedTrends = React.memo<{ history: Array<Record<string, number | string>> }>(function SynchronizedTrends({ history }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null)
  if (!history || history.length < 2) return null

  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-indigo-400" />
          <div>
            <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Longitudinal Trends</h2>
            <p className="text-xs text-[var(--ink-3)]">
              Synchronized single-axis sparklines across {history.length} recorded scans (.repo-guard/metrics-history.jsonl)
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
        {TREND_PANELS.map((p) => (
          <TrendSparklineCard key={p.key} panel={p} history={history} hoverIdx={hoverIdx} onHover={setHoverIdx} />
        ))}
      </div>
    </section>
  )
})

const CircleDirNode: React.FC<{ node: HierarchyCircularNode<TreeNodeDatum>; onZoomDir: (d: string) => void }> = ({ node, onZoomDir }) => (
  <g onClick={() => onZoomDir(node.data.path)} className="cursor-pointer">
    <circle cx={node.x} cy={node.y} r={node.r} fill="oklch(0.5 0.01 260 / 0.05)" stroke="var(--hairline-strong)" strokeDasharray="3 3" />
    {node.r > 28 && (
      <text x={node.x} y={node.y - node.r + 13} textAnchor="middle" className="fill-[var(--ink-3)] font-mono text-[10px]">
        {node.data.name}
      </text>
    )}
  </g>
)

const CircleLeafNode: React.FC<{
  node: HierarchyCircularNode<TreeNodeDatum>
  lens: MapLens
  maxLensVal: number
  isSel: boolean
  onHover: () => void
  onSelect: () => void
  onInspect: () => void
}> = ({ node, lens, maxLensVal, isSel, onHover, onSelect, onInspect }) => {
  const tone = leafTone(getLensValue(node.data, lens), maxLensVal)
  const maxLen = Math.max(4, Math.floor(node.r / 3.4))
  const label = node.data.name.length > maxLen ? `${node.data.name.slice(0, maxLen)}…` : node.data.name
  return (
    <g onMouseEnter={onHover} onClick={onSelect} onDoubleClick={onInspect} className="cursor-pointer">
      <circle cx={node.x} cy={node.y} r={Math.max(5, node.r)} fill={tone.fill} stroke={isSel ? 'var(--accent)' : tone.stroke} strokeWidth={isSel ? 2.4 : 1.2} />
      {node.r >= 22 && (
        <text x={node.x} y={node.y + 3} textAnchor="middle" className="fill-[var(--ink-1)] font-mono text-[10px] font-medium pointer-events-none">
          {label}
        </text>
      )}
    </g>
  )
}

export const CirclePackSvg = React.memo<{
  nodes: HierarchyCircularNode<TreeNodeDatum>[]
  couplingArcs: Array<{ d: string; coupling_pct: number; focused: boolean }>
  lens: MapLens
  maxLensVal: number
  selectedFile: string | null
  onZoomDir: (dir: string) => void
  onSelectFile: (fp: string) => void
  onHoverFile: (d: TreeNodeDatum | null) => void
  onInspectFile: (fp: string) => void
}>(function CirclePackSvg({ nodes, couplingArcs, lens, maxLensVal, selectedFile, onZoomDir, onSelectFile, onHoverFile, onInspectFile }) {
  return (
    <svg viewBox="0 0 920 340" className="w-full h-auto block" role="img" aria-label="Zoomable circle pack system map" onMouseLeave={() => onHoverFile(null)}>
      {nodes.filter((n) => n.depth > 0).map((n) =>
        n.children?.length ? (
          <CircleDirNode key={n.data.path} node={n} onZoomDir={onZoomDir} />
        ) : (
          <CircleLeafNode
            key={n.data.path}
            node={n}
            lens={lens}
            maxLensVal={maxLensVal}
            isSel={selectedFile === n.data.path}
            onHover={() => onHoverFile(n.data)}
            onSelect={() => onSelectFile(n.data.path)}
            onInspect={() => onInspectFile(n.data.path)}
          />
        )
      )}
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
  )
})

export const TreemapSvg = React.memo<{
  leaves: HierarchyRectangularNode<TreeNodeDatum>[]
  lens: MapLens
  maxLensVal: number
  selectedFile: string | null
  onSelectFile: (fp: string) => void
  onHoverFile: (d: TreeNodeDatum | null) => void
  onInspectFile: (fp: string) => void
}>(function TreemapSvg({ leaves, lens, maxLensVal, selectedFile, onSelectFile, onHoverFile, onInspectFile }) {
  return (
    <svg
      viewBox="0 0 920 290"
      className="w-full h-auto block"
      role="img"
      aria-label="Squarified system treemap"
      onMouseLeave={() => onHoverFile(null)}
    >
      {leaves.map((leaf) => {
        const w = Math.max(4, leaf.x1 - leaf.x0)
        const h = Math.max(4, leaf.y1 - leaf.y0)
        const tone = leafTone(getLensValue(leaf.data, lens), maxLensVal)
        const isSel = selectedFile === leaf.data.path
        const maxCh = Math.max(5, Math.floor((w - 14) / 7))
        const lbl = leaf.data.name.length <= maxCh ? leaf.data.name : `${leaf.data.name.slice(0, maxCh - 1)}…`
        return (
          <g
            key={leaf.data.path}
            onMouseEnter={() => onHoverFile(leaf.data)}
            onClick={() => onSelectFile(leaf.data.path)}
            onDoubleClick={() => onInspectFile(leaf.data.path)}
            className="cursor-pointer"
          >
            <rect x={leaf.x0} y={leaf.y0} width={w} height={h} rx={6} fill={tone.fill} stroke={isSel ? 'var(--accent)' : tone.stroke} strokeWidth={isSel ? 2.2 : 1.1} />
            {w >= 54 && h >= 28 && (
              <text x={leaf.x0 + 8} y={leaf.y0 + 18} className="fill-[var(--ink-1)] font-mono text-[11px] font-medium">{lbl}</text>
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
  )
})

const HotspotRankRow: React.FC<{ hotspot: FileHotspot; maxRisk: number; onInspectFile: (fp: string) => void }> = ({
  hotspot: h,
  maxRisk,
  onInspectFile,
}) => {
  const { base, dir } = splitPath(h.file)
  const pct = Math.max(6, (h.risk / maxRisk) * 100)
  const barColor = h.high ? 'bg-rose-500' : h.medium ? 'bg-amber-500' : 'bg-indigo-500'
  return (
    <button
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
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--l2)]">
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
}

export const HotspotsList = React.memo<{
  hotspots: FileHotspot[]
  maxRisk: number
  onInspectFile: (fp: string) => void
}>(function HotspotsList({ hotspots, maxRisk, onInspectFile }) {
  return (
    <section>
      <div className="mb-2 flex items-baseline justify-between">
        <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Files Ranked by Risk ({hotspots.length})</h2>
        <span className="text-xs text-[var(--ink-3)]">Click to inspect issues</span>
      </div>
      {hotspots.length === 0 ? (
        <div className="rg-card rounded-2xl p-8 text-center text-xs text-[var(--ink-3)]">No offending files detected — repository is clean.</div>
      ) : (
        <div className="rg-card overflow-hidden rounded-2xl divide-y rg-divider">
          {hotspots.map((h) => <HotspotRankRow key={h.file} hotspot={h} maxRisk={maxRisk} onInspectFile={onInspectFile} />)}
        </div>
      )}
    </section>
  )
})

export const ForensicsPanels = React.memo<{ forensics: Forensics }>(function ForensicsPanels({ forensics }) {
  if (!forensics.available) return null
  const couplings = forensics.change_coupling || []
  const silos = forensics.bus_factor_risks || []
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div className="rg-card rounded-2xl p-4">
        <div className="mb-2.5 flex items-center gap-2">
          <Link2 className="h-4 w-4 text-indigo-400" />
          <h3 className="text-[13.5px] ui-strong text-[var(--ink-1)]">Temporal Change Coupling</h3>
        </div>
        {couplings.length > 0 ? (
          <div className="divide-y rg-divider">
            {couplings.slice(0, 6).map((c, i) => (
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
        {silos.length > 0 ? (
          <div className="divide-y rg-divider">
            {silos.slice(0, 6).map((b, i) => (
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
  )
})
