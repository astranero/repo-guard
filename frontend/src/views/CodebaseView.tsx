import React, { useCallback, useMemo, useState } from 'react'
import { hierarchy, pack, treemap, treemapSquarify, type HierarchyCircularNode, type HierarchyRectangularNode } from 'd3-hierarchy'
import { ArrowLeft, CircleDot, Flame, GitCommitHorizontal, LayoutGrid, Link2, Sparkles, UserRound } from 'lucide-react'
import type { Forensics, SpaReport } from '../types'
import { computeFileHotspots, splitPath } from '../lib/format'
import {
  CirclePackSvg,
  ForensicsPanels,
  HotspotsList,
  SynchronizedTrends,
  TreemapSvg,
  buildHierarchyRoot,
  getLensValue,
  type MapLens,
  type MapMode,
  type TreeNodeDatum,
} from './codebase/CodebaseSubViews'
import { ArchitectureHealthPanel } from './codebase/ArchitectureHealthPanel'
import { ValueStreamPanel } from './codebase/ValueStreamPanel'

interface CodebaseViewProps {
  report: SpaReport
  onInspectFile: (file: string) => void
}

const LENS_OPTIONS: Array<[MapLens, string]> = [
  ['risk', 'Composite Risk'],
  ['churn', 'Git Churn'],
  ['findings', 'Finding Density'],
  ['bus', 'Bus Factor'],
  ['size', 'File Size'],
]

function computeMapLayouts(rootDatum: TreeNodeDatum, lens: MapLens, mapMode: MapMode) {
  const hRoot = hierarchy<TreeNodeDatum>(rootDatum)
    .sum((d) => (d.children ? 0 : Math.max(25, d.loc || 25)))
    .sort((a, b) => (b.value || 0) - (a.value || 0))
  const maxLensVal = Math.max(1, ...hRoot.leaves().map((l) => getLensValue(l.data, lens)))
  const packed = pack<TreeNodeDatum>().size([920, 340]).padding(6)(hRoot.copy())
  const tm = treemap<TreeNodeDatum>().tile(treemapSquarify).size([920, 290]).paddingOuter(5).paddingInner(4)(hRoot.copy())

  const posMap = new Map<string, { x: number; y: number }>()
  if (mapMode === 'circles') {
    for (const n of packed.leaves()) posMap.set(n.data.path, { x: n.x, y: n.y })
  } else {
    for (const n of tm.leaves()) posMap.set(n.data.path, { x: (n.x0 + n.x1) / 2, y: (n.y0 + n.y1) / 2 })
  }
  return { circleNodes: packed.descendants(), treemapLeaves: tm.leaves(), maxLensVal, nodePosByPath: posMap }
}

function buildCouplingArcs(
  pairs: NonNullable<SpaReport['forensics']>['change_coupling'],
  nodePos: Map<string, { x: number; y: number }>,
  mapMode: MapMode,
  selectedFile: string | null
) {
  const cx = 460
  const cy = mapMode === 'circles' ? 170 : 145
  return (pairs || [])
    .map((c) => {
      const a = nodePos.get(c.file_a)
      const b = nodePos.get(c.file_b)
      if (!a || !b) return null
      const ctrlX = ((a.x + b.x) / 2) * 0.28 + cx * 0.72
      const ctrlY = ((a.y + b.y) / 2) * 0.28 + cy * 0.72
      const focused = !selectedFile || selectedFile === c.file_a || selectedFile === c.file_b
      return { ...c, d: `M ${a.x.toFixed(1)} ${a.y.toFixed(1)} Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`, focused }
    })
    .filter((x): x is NonNullable<typeof x> => x !== null)
}

const ForensicsStatsGrid: React.FC<{ forensics: NonNullable<SpaReport['forensics']> }> = ({ forensics }) => {
  if (!forensics.available) return null
  const stats = [
    { icon: GitCommitHorizontal, label: 'Recent Commits', value: forensics.commits_analyzed ?? 0, sub: `Last ${forensics.window_days || 180} days`, color: 'text-indigo-400' },
    { icon: Sparkles, label: 'AI-Assisted', value: forensics.ai_attributed_commits ?? 0, sub: 'Co-authored commits', color: 'text-violet-400' },
    { icon: Flame, label: 'Fast-Changing', value: forensics.rapid_churn_files ?? 0, sub: '3+ edits in 14d', color: 'text-amber-400' },
    { icon: UserRound, label: 'Single-Owner', value: forensics.bus_factor_risks?.length ?? 0, sub: '≥80% by 1 author', color: 'text-rose-400' },
  ]
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
      {stats.map((stat) => (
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
  )
}

const SystemMapHeader: React.FC<{
  mapMode: MapMode
  hasCoupling: boolean
  showCouplingArcs: boolean
  onModeChange: (m: MapMode) => void
  onToggleCoupling: () => void
}> = ({ mapMode, hasCoupling, showCouplingArcs, onModeChange, onToggleCoupling }) => (
  <div className="flex flex-wrap items-center justify-between gap-2.5">
    <div>
      <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Zoomable Multi-Lens System Map</h2>
      <p className="text-xs text-[var(--ink-3)]">Click directories to zoom · Click files for X-Ray coupling &amp; issues</p>
    </div>
    <div className="flex flex-wrap items-center gap-2">
      <div className="inline-flex rounded-lg border rg-divider bg-[var(--l0)] p-0.5">
        {([['circles', 'Circle Pack', CircleDot], ['treemap', 'Treemap', LayoutGrid]] as const).map(([id, lbl, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => onModeChange(id)}
            className={`inline-flex h-6.5 items-center gap-1 rounded-md px-2 text-[11px] ui-label cursor-pointer ${
              mapMode === id ? 'bg-[var(--l2)] text-[var(--ink-1)]' : 'text-[var(--ink-3)] hover:text-[var(--ink-1)]'
            }`}
          >
            <Icon className="h-3 w-3" />
            {lbl}
          </button>
        ))}
      </div>
      {hasCoupling && (
        <button
          type="button"
          onClick={onToggleCoupling}
          className={`inline-flex h-7 items-center gap-1 rounded-lg border px-2 text-[11px] ui-label cursor-pointer ${
            showCouplingArcs ? 'border-indigo-500/40 bg-indigo-500/12 text-indigo-400' : 'rg-divider text-[var(--ink-3)]'
          }`}
        >
          <Link2 className="h-3 w-3" />
          HEB Coupling
        </button>
      )}
    </div>
  </div>
)

const LensAndBreadcrumbBar: React.FC<{
  lens: MapLens
  projectName: string
  zoomDir: string
  onLensChange: (l: MapLens) => void
  onZoomDir: (d: string) => void
}> = ({ lens, projectName, zoomDir, onLensChange, onZoomDir }) => {
  const breadcrumbs = zoomDir ? zoomDir.split('/').filter(Boolean) : []
  const parentDir = breadcrumbs.slice(0, -1).join('/')
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex flex-wrap items-center gap-1">
        {LENS_OPTIONS.map(([id, lbl]) => (
          <button
            key={id}
            type="button"
            onClick={() => onLensChange(id)}
            className={`h-6.5 rounded-full px-2.5 text-[11px] ui-label transition-colors cursor-pointer ${
              lens === id ? 'bg-indigo-600 text-white' : 'bg-[var(--l2)] text-[var(--ink-2)] hover:text-[var(--ink-1)]'
            }`}
          >
            {lbl}
          </button>
        ))}
      </div>
      <div className="flex items-center gap-1.5 font-mono text-[11px] text-[var(--ink-3)]">
        {zoomDir && (
          <button
            type="button"
            onClick={() => onZoomDir(parentDir)}
            className="inline-flex items-center gap-1 rounded-md border rg-divider bg-[var(--l2)] px-1.5 py-0.5 text-[10.5px] text-[var(--ink-2)] hover:text-[var(--ink-1)] cursor-pointer"
          >
            <ArrowLeft className="h-3 w-3" />
            Up
          </button>
        )}
        <button type="button" onClick={() => onZoomDir('')} className={`hover:text-indigo-400 cursor-pointer ${!zoomDir ? 'text-[var(--ink-1)] font-semibold' : ''}`}>
          {projectName}
        </button>
        {breadcrumbs.map((seg, i) => {
          const target = breadcrumbs.slice(0, i + 1).join('/')
          return (
            <React.Fragment key={target}>
              <span>/</span>
              <button type="button" onClick={() => onZoomDir(target)} className="hover:text-indigo-400 cursor-pointer">{seg}</button>
            </React.Fragment>
          )
        })}
      </div>
    </div>
  )
}

const SelectedFileBanner: React.FC<{
  selectedFile: string
  couplings: NonNullable<SpaReport['forensics']>['change_coupling']
  onInspect: () => void
  onClear: () => void
}> = ({ selectedFile, couplings, onInspect, onClear }) => {
  const list = couplings || []
  const partnerText = list.length > 0
    ? `Coupled with ${list.map((c) => `${splitPath(c.file_a === selectedFile ? c.file_b : c.file_a).base} (${c.coupling_pct}%)`).slice(0, 3).join(', ')}`
    : 'No strong temporal change coupling detected for this file.'
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-500/30 bg-indigo-500/8 px-3.5 py-2.5 text-xs animate-fade-up">
      <div className="min-w-0">
        <div className="font-mono ui-strong text-[var(--ink-1)] truncate">{selectedFile}</div>
        <div className="text-[11px] text-[var(--ink-3)]">{partnerText}</div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <button type="button" onClick={onInspect} className="inline-flex h-7 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 text-[11.5px] font-semibold text-white hover:bg-indigo-500 cursor-pointer">
          Inspect Issues →
        </button>
        <button type="button" onClick={onClear} className="text-[11px] text-[var(--ink-3)] hover:text-[var(--ink-1)] cursor-pointer">
          Clear
        </button>
      </div>
    </div>
  )
}

const HoverMetricsFooter: React.FC<{ node: TreeNodeDatum | null }> = ({ node }) => (
  <div className="mt-1.5 flex items-center justify-between border-t rg-divider px-2 pt-1.5 text-[11px] text-[var(--ink-3)] tnum">
    {node ? (
      <>
        <span className="font-mono text-[var(--ink-1)] truncate">{node.path}</span>
        <span className="shrink-0">
          {node.loc || 0} LOC · {node.findings || 0} findings · {node.commits || 0} commits
        </span>
      </>
    ) : (
      <span>Hover any file node for live metrics · Double-click to filter issues</span>
    )}
  </div>
)

const EMPTY_FORENSICS: Forensics = {}
const EMPTY_HISTORY: Array<Record<string, number | string>> = []

const InteractiveMapCanvas: React.FC<{
  mapMode: MapMode
  circleNodes: HierarchyCircularNode<TreeNodeDatum>[]
  treemapLeaves: HierarchyRectangularNode<TreeNodeDatum>[]
  couplingArcs: Array<{ d: string; coupling_pct: number; focused: boolean }>
  lens: MapLens
  maxLensVal: number
  selectedFile: string | null
  onZoomDir: (dir: string) => void
  onSelectFile: (fp: string) => void
  onInspectFile: (fp: string) => void
}> = ({ mapMode, circleNodes, treemapLeaves, couplingArcs, lens, maxLensVal, selectedFile, onZoomDir, onSelectFile, onInspectFile }) => {
  const [hoveredNode, setHoveredNode] = useState<TreeNodeDatum | null>(null)
  return (
    <div className="overflow-hidden rounded-xl border rg-divider bg-[var(--l0)] p-2">
      {mapMode === 'circles' ? (
        <CirclePackSvg
          nodes={circleNodes} couplingArcs={couplingArcs} lens={lens} maxLensVal={maxLensVal}
          selectedFile={selectedFile} onZoomDir={onZoomDir} onSelectFile={onSelectFile}
          onHoverFile={setHoveredNode} onInspectFile={onInspectFile}
        />
      ) : (
        <TreemapSvg
          leaves={treemapLeaves} lens={lens} maxLensVal={maxLensVal}
          selectedFile={selectedFile} onSelectFile={onSelectFile}
          onHoverFile={setHoveredNode} onInspectFile={onInspectFile}
        />
      )}
      <HoverMetricsFooter node={hoveredNode} />
    </div>
  )
}

export const CodebaseView: React.FC<CodebaseViewProps> = ({ report, onInspectFile }) => {
  const [mapMode, setMapMode] = useState<MapMode>('circles')
  const [lens, setLens] = useState<MapLens>('risk')
  const [zoomDir, setZoomDir] = useState('')
  const [selectedFile, setSelectedFile] = useState<string | null>(null)
  const [showCouplingArcs, setShowCouplingArcs] = useState(true)

  const forensics = report.forensics || EMPTY_FORENSICS
  const history = report.history || EMPTY_HISTORY
  const hotspots = useMemo(() => computeFileHotspots(report), [report])
  const maxRisk = useMemo(() => Math.max(1, ...hotspots.map((h) => h.risk)), [hotspots])
  const rootDatum = useMemo(() => buildHierarchyRoot(report, hotspots, zoomDir), [report, hotspots, zoomDir])
  const layouts = useMemo(() => computeMapLayouts(rootDatum, lens, mapMode), [rootDatum, lens, mapMode])
  const couplingArcs = useMemo(
    () => (showCouplingArcs ? buildCouplingArcs(forensics.change_coupling, layouts.nodePosByPath, mapMode, selectedFile) : []),
    [forensics.change_coupling, layouts.nodePosByPath, showCouplingArcs, mapMode, selectedFile]
  )
  const selectedCouplings = useMemo(
    () => (selectedFile ? (forensics.change_coupling || []).filter((c) => c.file_a === selectedFile || c.file_b === selectedFile) : []),
    [selectedFile, forensics.change_coupling]
  )
  const toggleCoupling = useCallback(() => setShowCouplingArcs((v) => !v), [])

  return (
    <div className="space-y-5 animate-fade-up">
      <ForensicsStatsGrid forensics={forensics} />
      <ValueStreamPanel valueStream={report.value_stream} />
      <ArchitectureHealthPanel arch={report.arch_health} onInspectFile={onInspectFile} />
      <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-3.5">
        <SystemMapHeader
          mapMode={mapMode} hasCoupling={(forensics.change_coupling?.length || 0) > 0}
          showCouplingArcs={showCouplingArcs} onModeChange={setMapMode} onToggleCoupling={toggleCoupling}
        />
        <LensAndBreadcrumbBar lens={lens} projectName={report.project_name} zoomDir={zoomDir} onLensChange={setLens} onZoomDir={setZoomDir} />
        <InteractiveMapCanvas
          mapMode={mapMode} circleNodes={layouts.circleNodes} treemapLeaves={layouts.treemapLeaves}
          couplingArcs={couplingArcs} lens={lens} maxLensVal={layouts.maxLensVal}
          selectedFile={selectedFile} onZoomDir={setZoomDir} onSelectFile={setSelectedFile}
          onInspectFile={onInspectFile}
        />
        {selectedFile && (
          <SelectedFileBanner
            selectedFile={selectedFile} couplings={selectedCouplings}
            onInspect={() => onInspectFile(selectedFile)} onClear={() => setSelectedFile(null)}
          />
        )}
      </section>

      <SynchronizedTrends history={history} />
      <HotspotsList hotspots={hotspots} maxRisk={maxRisk} onInspectFile={onInspectFile} />
      <ForensicsPanels forensics={forensics} />
    </div>
  )
}
