import React, { useMemo } from 'react'
import {
  CheckCircle2,
  Download,
  ExternalLink,
  GitFork,
  Loader2,
  Lock,
  Search,
  ShieldAlert,
  ShieldCheck,
  Unlock,
  X,
} from 'lucide-react'
import type { EditorScheme, ReachabilityDag, SbomComponent, SbomVuln, SpaReport } from '../../types'
import { buildEditorUrl, plainReachability, type SbomExportFormat } from '../../lib/format'
import { ScoreRing } from '../../components/ScoreRing'
import { SelectMenu, type SelectOption } from '../../components/SelectMenu'

const EXPORT_BUTTONS: ReadonlyArray<readonly [SbomExportFormat, string, boolean]> = [
  ['cyclonedx', 'CycloneDX 1.6', true],
  ['spdx3', 'SPDX 3.0.1', false],
  ['eu-cra', 'EU CRA (BSI)', false],
  ['openvex', 'OpenVEX 0.2.0', false],
  ['csaf2', 'CSAF 2.0 VEX', false],
  ['spdx', 'SPDX 2.3', false],
]

const QUALITY_BARS = [
  ['version_pct', 'Versions'],
  ['purl_pct', 'Package URLs'],
  ['hash_pct', 'Hashes'],
  ['pin_pct', 'Pinned'],
  ['graph_pct', 'Dep Graph'],
  ['license_pct', 'Licenses'],
] as const

const SbomQualityBars: React.FC<{ breakdown: Record<string, number> }> = ({ breakdown }) => (
  <div className="lg:col-span-5 grid grid-cols-2 gap-x-4 gap-y-2.5">
    {QUALITY_BARS.map(([k, lbl]) => {
      const pct = Math.round(breakdown[k] ?? 0)
      const barCls = pct >= 80 ? 'bg-emerald-500' : pct >= 40 ? 'bg-amber-500' : 'bg-zinc-500'
      return (
        <div key={k}>
          <div className="flex items-center justify-between text-[11px] mb-1">
            <span className="text-[var(--ink-3)]">{lbl}</span>
            <span className="font-semibold text-[var(--ink-2)] tnum">{pct}%</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--l2)]">
            <div className={`h-full rounded-full ${barCls}`} style={{ width: `${pct}%` }} />
          </div>
        </div>
      )
    })}
  </div>
)

export const SbomBanner: React.FC<{
  report: SpaReport
  directVulns: number
  savedVexCount: number
  onExportSbom: (fmt: SbomExportFormat) => void
}> = ({ report, directVulns, savedVexCount, onExportSbom }) => {
  const sbom = report.sbom || {}
  const compCount = sbom.components?.length || 0
  const vulnCount = sbom.vulnerabilities?.length || 0
  const quality = sbom.quality || {}
  const subText = vulnCount > 0
    ? `${directVulns} directly reachable · ${savedVexCount} persisted VEX attestation(s)`
    : `Tracked across ${(sbom.manifests || []).join(', ')} with zero matched CVEs.`

  return (
    <section className="rg-card rounded-2xl p-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
      <div className="lg:col-span-7 flex items-center gap-4">
        <ScoreRing score={quality.score} size={82} strokeWidth={7} label="SBOM Quality" grade={quality.grade || '—'} />
        <div className="min-w-0">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
            EU CRA · BSI TR-03183-2 &amp; Living OpenVEX
          </div>
          <h2 className="mt-0.5 text-lg ui-strong tracking-tight text-[var(--ink-1)]">
            {compCount} packages · {vulnCount} {vulnCount === 1 ? 'advisory' : 'advisories'}
          </h2>
          <p className="mt-1 text-xs text-[var(--ink-3)]">{subText}</p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {EXPORT_BUTTONS.map(([id, label, primary]) => (
              <button
                key={id}
                type="button"
                onClick={() => onExportSbom(id)}
                className={`inline-flex h-7.5 items-center gap-1.5 rounded-lg px-2.5 text-[11.5px] ui-label cursor-pointer ${
                  primary ? 'bg-indigo-600 text-white hover:bg-indigo-500' : 'border rg-divider bg-[var(--l2)] text-[var(--ink-2)] hover:text-[var(--ink-1)]'
                }`}
              >
                <Download className="h-3 w-3" />
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>
      <SbomQualityBars breakdown={quality.breakdown || {}} />
    </section>
  )
}

const DAG_NODE_STYLES: Record<string, { stroke: string; fill: string }> = {
  sink: { stroke: 'oklch(0.70 0.16 18 / 0.7)', fill: 'oklch(0.70 0.16 18 / 0.12)' },
  deadend: { stroke: 'oklch(0.72 0.15 156 / 0.7)', fill: 'oklch(0.72 0.15 156 / 0.12)' },
}

const DEFAULT_DAG_NODE_STYLE = { stroke: 'var(--hairline-strong)', fill: 'var(--l1)' }

const DagGraphSvg: React.FC<{ dag: ReachabilityDag }> = ({ dag }) => {
  const nodeById = useMemo(() => new Map(dag.nodes.map((n) => [n.id, n])), [dag.nodes])
  return (
    <div className="overflow-x-auto rounded-xl border rg-divider bg-[var(--l0)] p-3">
      <svg viewBox="0 0 820 118" className="w-full min-w-[540px] h-auto block" role="img" aria-label="Attack path DAG">
        {dag.edges.map((e, i) => {
          const from = nodeById.get(e.from)
          const to = nodeById.get(e.to)
          if (!from || !to) return null
          return (
            <line
              key={i}
              x1={from.col * 205 + 178}
              y1={58}
              x2={to.col * 205 + 12}
              y2={58}
              stroke={e.active ? 'oklch(0.70 0.16 18)' : 'var(--hairline-strong)'}
              strokeWidth={e.active ? 2 : 1.5}
              strokeDasharray={e.dashed ? '4 4' : undefined}
            />
          )
        })}
        {dag.nodes.map((node) => {
          const x = node.col * 205 + 12
          const st = DAG_NODE_STYLES[node.kind] ?? DEFAULT_DAG_NODE_STYLE
          return (
            <g key={node.id}>
              <rect x={x} y={22} width={166} height={72} rx={10} fill={st.fill} stroke={st.stroke} strokeWidth={1.3} />
              <text x={x + 12} y={48} className="fill-[var(--ink-1)] font-mono text-[11.5px] font-semibold">
                {node.label.length > 20 ? `${node.label.slice(0, 19)}…` : node.label}
              </text>
              <text x={x + 12} y={68} className="fill-[var(--ink-3)] text-[10.5px]">
                {node.sub.length > 24 ? `${node.sub.slice(0, 23)}…` : node.sub}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

const DagFooterAction: React.FC<{
  dag: ReachabilityDag
  projectPath: string
  editorScheme: EditorScheme
  onWriteVex: () => void
}> = ({ dag, projectPath, editorScheme, onWriteVex }) => {
  if (dag.is_unreachable) {
    return (
      <>
        <span className="inline-flex items-center gap-1.5 text-emerald-500 ui-label">
          <ShieldCheck className="h-4 w-4" />
          Dead-end proof: 0 first-party call paths reach {dag.package}. Eligible for OpenVEX not_affected.
        </span>
        <button type="button" onClick={onWriteVex} className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-500 cursor-pointer">
          Write OpenVEX not_affected →
        </button>
      </>
    )
  }
  const site = dag.call_sites[0]
  if (site) {
    return (
      <a href={buildEditorUrl(editorScheme, projectPath, site.file, site.line)} className="inline-flex items-center gap-1.5 font-mono text-indigo-400 hover:underline">
        <ExternalLink className="h-3.5 w-3.5" />
        Open call site {site.file}:{site.line} in {editorScheme}
      </a>
    )
  }
  return <span className="text-[var(--ink-3)]">Static analysis flagged transitive inclusion; inspect upgrade impact before bumping.</span>
}

export const ReachabilityDagPanel: React.FC<{
  dag: ReachabilityDag
  projectPath: string
  editorScheme: EditorScheme
  onClose: () => void
  onWriteVex: () => void
}> = ({ dag, projectPath, editorScheme, onClose, onWriteVex }) => (
  <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-4 border-indigo-500/35 animate-fade-up">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <GitFork className="h-4 w-4 text-indigo-400" />
          <h3 className="text-[14px] ui-strong text-[var(--ink-1)]">
            Reachability Proof — {dag.package} {dag.version} ({dag.cve_id})
          </h3>
          <span className="rounded-md border rg-divider bg-[var(--l2)] px-2 py-0.5 font-mono text-[10.5px] text-[var(--ink-2)]">
            Confidence: {dag.confidence_tier.replace('_', ' ')}
          </span>
        </div>
        <p className="mt-1 text-xs text-[var(--ink-3)]">{dag.upgrade_hint}</p>
      </div>
      <button type="button" onClick={onClose} className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer" aria-label="Close reachability proof">
        <X className="h-4 w-4" />
      </button>
    </div>

    <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
      {dag.checks.map((chk) => (
        <div key={chk.id} className="rg-surface-alt rounded-xl px-2.5 py-2 text-[11px]">
          <div className={`ui-strong flex items-center gap-1 ${chk.passed ? 'text-amber-500' : 'text-emerald-500'}`}>
            <span>{chk.passed ? '●' : '○'}</span>
            {chk.label}
          </div>
          <div className="mt-0.5 truncate text-[10.5px] text-[var(--ink-3)]" title={chk.detail}>{chk.detail}</div>
        </div>
      ))}
    </div>

    <DagGraphSvg dag={dag} />

    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
      <DagFooterAction dag={dag} projectPath={projectPath} editorScheme={editorScheme} onWriteVex={onWriteVex} />
    </div>
  </section>
)

const VULN_SEVERITY_CLS: Record<string, string> = {
  high: 'bg-rose-500/12 text-rose-500 border-rose-500/30',
  medium: 'bg-amber-500/12 text-amber-500 border-amber-500/30',
}

const REACH_BADGE_CLS: Record<'hot' | 'cool' | 'warn', string> = {
  hot: 'bg-rose-500/12 text-rose-500 border-rose-500/25',
  cool: 'bg-emerald-500/12 text-emerald-500 border-emerald-500/25',
  warn: 'bg-amber-500/12 text-amber-500 border-amber-500/25',
}

const VulnMetaLine: React.FC<{ vuln: SbomVuln; cid: string }> = ({ vuln: v, cid }) => (
  <>
    <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-[var(--ink-3)] tnum">
      <span className="font-mono text-[var(--ink-2)]">{cid}</span>
      {typeof v.cvss_score === 'number' && <span>· CVSS {v.cvss_score.toFixed(1)}</span>}
      {typeof v.epss === 'number' && <span>· {(v.epss * 100).toFixed(1)}% EPSS</span>}
      {v.transitive_tier && <span className="font-mono text-[10.5px] text-[var(--ink-2)]">· {v.transitive_tier}</span>}
    </div>
    {v.hop_chains && v.hop_chains.length > 0 && (
      <div className="font-mono text-[10.5px] text-amber-400 truncate" title={v.hop_chains[0]}>
        Path: {v.hop_chains[0]}
      </div>
    )}
  </>
)

const VulnCard: React.FC<{
  vuln: SbomVuln
  cid: string
  vexStatus?: string
  loading: boolean
  onOpenReachability: () => void
  onOpenVex: () => void
}> = ({ vuln: v, cid, vexStatus, loading, onOpenReachability, onOpenVex }) => {
  const reach = plainReachability(v.reachability)
  const sevCls = VULN_SEVERITY_CLS[v.severity] || 'bg-sky-500/12 text-sky-500 border-sky-500/30'
  const showAutoVex = Boolean(v.auto_vex_not_affected) && !v.kev
  return (
    <div className="rg-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <ShieldAlert className={`h-4 w-4 shrink-0 ${v.severity === 'critical' || v.severity === 'high' ? 'text-rose-500' : 'text-amber-500'}`} />
          <span className="font-mono text-[13.5px] ui-strong text-[var(--ink-1)]">{v.name}</span>
          <span className="font-mono text-xs text-[var(--ink-3)]">{v.version}</span>
          <span className={`rounded border px-1.5 py-0.5 text-[10.5px] font-semibold uppercase ${sevCls}`}>{v.severity}</span>
          {v.kev && <span className="rounded bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold text-white">CISA KEV</span>}
          <span className={`rounded-full border px-2 py-0.5 text-[11px] ui-label ${REACH_BADGE_CLS[reach.level]}`}>{reach.text}</span>
          {showAutoVex && (
            <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10.5px] font-semibold text-emerald-500">
              Auto-VEX Eligible
            </span>
          )}
          {vexStatus && <span className="rounded-md bg-indigo-500/12 px-2 py-0.5 font-mono text-[10.5px] text-indigo-400">VEX: {vexStatus}</span>}
        </div>
        <VulnMetaLine vuln={v} cid={cid} />
      </div>
      <div className="flex flex-wrap items-center gap-2 shrink-0">
        {v.fixed_version && (
          <span className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2 py-1 font-mono text-[11.5px] font-semibold text-emerald-500">
            Upgrade → {v.fixed_version}
          </span>
        )}
        <button type="button" onClick={onOpenReachability} className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l2)] px-2.5 text-xs ui-label text-[var(--ink-1)] hover:border-indigo-500/40 cursor-pointer">
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <GitFork className="h-3.5 w-3.5 text-indigo-400" />}
          Attack Path
        </button>
        <button type="button" onClick={onOpenVex} className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-[var(--ink-2)] hover:text-[var(--ink-1)] hover:border-indigo-500/40 cursor-pointer">
          Attest VEX
        </button>
      </div>
    </div>
  )
}

export const VulnCardsList: React.FC<{
  vulns: SbomVuln[]
  scaSkipped: boolean
  savedVex: Record<string, { status: string }>
  vexOverrides: Record<string, string>
  loadingDag: string | null
  onOpenReachability: (cid: string) => void
  onOpenVex: (v: SbomVuln) => void
}> = ({ vulns, scaSkipped, savedVex, vexOverrides, loadingDag, onOpenReachability, onOpenVex }) => {
  if (scaSkipped) {
    return <div className="rg-card rounded-2xl p-5 text-xs text-[var(--ink-3)]">Live CVE lookup was skipped. Re-scan with Live CVEs enabled in ⌘K.</div>
  }
  if (vulns.length === 0) {
    return (
      <div className="rg-card rounded-2xl p-5 flex items-center gap-2 text-xs font-medium text-emerald-500">
        <CheckCircle2 className="h-4 w-4" />
        Zero known vulnerabilities matched in OSV.dev.
      </div>
    )
  }
  return (
    <div className="space-y-2.5">
      {vulns.map((v, idx) => {
        const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
        return (
          <VulnCard
            key={`${v.name}-${cid}-${idx}`}
            vuln={v}
            cid={cid}
            vexStatus={savedVex[cid]?.status || vexOverrides[cid]}
            loading={loadingDag === cid}
            onOpenReachability={() => onOpenReachability(cid)}
            onOpenVex={() => onOpenVex(v)}
          />
        )
      })}
    </div>
  )
}

function matchesComponentFilter(c: SbomComponent, eco: string, directOnly: boolean, q: string): boolean {
  if (eco !== 'all' && c.ecosystem !== eco) return false
  if (directOnly && !c.direct) return false
  if (!q) return true
  return `${c.name} ${c.version} ${c.ecosystem} ${c.purl} ${(c.licenses || []).join(' ')} ${c.manifest}`.toLowerCase().includes(q)
}

const COMPONENT_PILL_TONE: Record<'hot' | 'cool' | 'warn', string> = {
  hot: 'bg-sky-500/12 text-sky-600 dark:text-sky-300 border-sky-500/25',
  cool: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20',
  warn: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20',
}

const PackageRow = React.memo<{ comp: SbomComponent }>(function PackageRow({ comp: c }) {
  const reach = plainReachability(c.reachability || (c.direct ? 'Direct' : 'Transitive'))
  const hasHash = Boolean(c.hashes?.length)
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 hover:bg-[var(--l2)] transition-colors">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="font-mono text-[13px] ui-strong text-[var(--ink-1)]">{c.name}</span>
          <span className="font-mono text-xs text-[var(--ink-3)]">{c.version}</span>
          <span className="rounded border rg-divider px-1.5 py-0.2 text-[10.5px] text-[var(--ink-3)]">{c.ecosystem}</span>
        </div>
        <div className="mt-0.5 truncate font-mono text-[11px] text-[var(--ink-3)]">{c.purl}</div>
      </div>
      <div className="flex items-center gap-2 shrink-0 text-xs">
        <span className={`rounded-full border px-2 py-0.5 text-[11px] ui-label ${COMPONENT_PILL_TONE[reach.level]}`}>{reach.text}</span>
        <span className={`inline-flex items-center gap-1 font-mono text-[11px] ${hasHash ? 'text-emerald-500' : 'text-[var(--ink-3)]'}`}>
          {hasHash ? <Lock className="h-3 w-3" /> : <Unlock className="h-3 w-3" />}
          {hasHash ? c.hashes![0].alg : 'unhashed'}
        </span>
      </div>
    </div>
  )
})

export const PackageInventory: React.FC<{
  comps: SbomComponent[]
  ecosystems: Array<[string, number]>
  query: string
  eco: string
  directOnly: boolean
  onQueryChange: (q: string) => void
  onEcoChange: (e: string) => void
  onToggleDirect: () => void
}> = ({ comps, ecosystems, query, eco, directOnly, onQueryChange, onEcoChange, onToggleDirect }) => {
  const ecoOptions = useMemo<SelectOption[]>(
    () => [
      { value: 'all', label: 'All ecosystems', count: comps.length, dotClass: 'bg-indigo-400' },
      ...ecosystems.map(([name, cnt]) => ({ value: name, label: name, count: cnt, dotClass: 'bg-sky-400' })),
    ],
    [ecosystems, comps.length]
  )
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return comps.filter((c) => matchesComponentFilter(c, eco, directOnly, q))
  }, [comps, eco, directOnly, query])

  return (
    <section className="space-y-3">
      <div className="rg-card rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 flex-1">
          <div className="relative flex-1 min-w-[180px] max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-3)]" />
            <input
              type="search"
              value={query}
              onChange={(e) => onQueryChange(e.target.value)}
              placeholder="Filter packages, purl, license…"
              className="h-8 w-full rounded-lg border rg-divider bg-[var(--l0)] pl-8.5 pr-3 text-xs text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:border-indigo-500/60 focus:outline-none"
            />
          </div>
          {ecosystems.length > 1 && <SelectMenu value={eco} options={ecoOptions} onChange={onEcoChange} ariaLabel="Filter by ecosystem" minMenuWidth={200} />}
          <button
            type="button"
            onClick={onToggleDirect}
            className={`h-8 rounded-lg border px-2.5 text-xs ui-label cursor-pointer ${
              directOnly ? 'border-indigo-500/45 bg-indigo-500/14 text-indigo-400' : 'rg-divider bg-[var(--l0)] text-[var(--ink-2)] hover:text-[var(--ink-1)]'
            }`}
          >
            Direct Only
          </button>
        </div>
        <span className="text-xs text-[var(--ink-3)] tnum">{filtered.length} of {comps.length} packages</span>
      </div>
      <div className="rg-card overflow-hidden rounded-2xl divide-y rg-divider">
        {filtered.map((c, i) => <PackageRow key={`${c.purl}-${i}`} comp={c} />)}
      </div>
    </section>
  )
}
