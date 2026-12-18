import React, { useMemo, useState } from 'react'
import {
  CheckCircle2,
  Download,
  ExternalLink,
  GitFork,
  Loader2,
  Lock,
  Package,
  Search,
  ShieldAlert,
  ShieldCheck,
  Unlock,
  X,
} from 'lucide-react'
import type { EditorScheme, ReachabilityDag, SbomVuln, SpaReport } from '../types'
import { buildEditorUrl, plainReachability } from '../lib/format'
import { authJsonHeaders } from '../lib/api'
import { ScoreRing } from '../components/ScoreRing'

interface PackagesViewProps {
  report: SpaReport
  editorScheme: EditorScheme
  vexOverrides: Record<string, string>
  onVexSaved: (updatedReport: SpaReport | null, cveId: string, status: string) => void
  onExportSbom: (fmt: 'cyclonedx' | 'eu-cra' | 'openvex' | 'spdx') => void
  onToast: (msg: string) => void
}

const CISA_JUSTIFICATIONS = [
  { id: 'vulnerable_code_not_in_execute_path', label: 'Not in execute path', hint: 'Package is present, but vulnerable symbol is unreachable from app entrypoints.' },
  { id: 'component_not_present', label: 'Component not present', hint: 'Component is dev/build-only and excluded from shipped artifact.' },
  { id: 'vulnerable_code_not_present', label: 'Vulnerable code not present', hint: 'Vulnerable module/feature is compiled out or omitted.' },
  { id: 'vulnerable_code_cannot_be_controlled_by_adversary', label: 'Input not controllable', hint: 'Adversary cannot control input reaching the vulnerable code path.' },
  { id: 'inline_mitigations_already_exist', label: 'Inline mitigations exist', hint: 'Upstream validation, sandbox, or WAF neutralizes exploitation.' },
]

export const PackagesView: React.FC<PackagesViewProps> = ({
  report,
  editorScheme,
  vexOverrides,
  onVexSaved,
  onExportSbom,
  onToast,
}) => {
  const [query, setQuery] = useState('')
  const [eco, setEco] = useState('all')
  const [directOnly, setDirectOnly] = useState(false)

  // Reachability Attack-Path DAG state
  const [activeDag, setActiveDag] = useState<ReachabilityDag | null>(null)
  const [loadingDag, setLoadingDag] = useState<string | null>(null)

  // Guided CISA OpenVEX 0.2.0 Modal state
  const [vexTarget, setVexTarget] = useState<{ cveId: string; vuln: SbomVuln; proof?: string } | null>(null)
  const [vexStatus, setVexStatus] = useState<'not_affected' | 'affected' | 'under_investigation' | 'fixed'>('not_affected')
  const [vexJust, setVexJust] = useState('vulnerable_code_not_in_execute_path')
  const [vexImpact, setVexImpact] = useState('')
  const [vexDays, setVexDays] = useState(90)
  const [savingVex, setSavingVex] = useState(false)

  const sbom = report.sbom || {}
  const comps = sbom.components || []
  const vulns = sbom.vulnerabilities || []
  const manifests = sbom.manifests || []
  const quality = sbom.quality || {}
  const bd = quality.breakdown || {}
  const ecosystems = Object.entries(sbom.ecosystems || {}).sort((a, b) => b[1] - a[1])
  const savedVex = report.saved_vex || {}

  const directVulns = useMemo(
    () =>
      vulns.filter((v) =>
        ['Reachable Function', 'Reachable Dependency', 'Reachable by Inclusion'].includes(v.reachability || '')
      ).length,
    [vulns]
  )

  const filteredComps = useMemo(() => {
    const q = query.trim().toLowerCase()
    return comps.filter((c) => {
      if (eco !== 'all' && c.ecosystem !== eco) return false
      if (directOnly && !c.direct) return false
      if (q) {
        const hay = `${c.name} ${c.version} ${c.ecosystem} ${c.purl} ${(c.licenses || []).join(' ')} ${c.manifest}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [comps, eco, directOnly, query])

  const openReachability = async (cveId: string) => {
    setLoadingDag(cveId)
    try {
      const qs = new URLSearchParams({ project: report.project_path, cve: cveId })
      const res = await fetch(`/api/reachability?${qs.toString()}`)
      const data = await res.json()
      if (res.ok && data.ok) setActiveDag(data)
      else onToast(data.error || 'Could not compute reachability path')
    } catch {
      onToast('Failed to load reachability graph')
    } finally {
      setLoadingDag(null)
    }
  }

  const openVexModal = (v: SbomVuln, proof?: string) => {
    const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
    const existing = savedVex[cid]
    const defaultStatus =
      (existing?.status as 'not_affected' | 'affected' | 'under_investigation' | 'fixed') ||
      ((v.reachability === 'Unreachable Dependency' || v.reachability === 'Test/Dev-Only') && !v.kev
        ? 'not_affected'
        : 'affected')
    setVexTarget({ cveId: cid, vuln: v, proof })
    setVexStatus(defaultStatus)
    setVexJust(existing?.justification || 'vulnerable_code_not_in_execute_path')
    setVexImpact(existing?.impact_statement || (proof ? `Call-graph analysis confirmed: ${proof}` : ''))
    setVexDays(90)
  }

  const submitVexStatement = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!vexTarget) return
    setSavingVex(true)
    try {
      const res = await fetch('/api/vex/statement', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({
          project: report.project_path,
          cve_id: vexTarget.cveId,
          purl: vexTarget.vuln.purl || `pkg:${vexTarget.vuln.ecosystem.toLowerCase()}/${vexTarget.vuln.name}@${vexTarget.vuln.version}`,
          status: vexStatus,
          justification: vexStatus === 'not_affected' ? vexJust : '',
          impact_statement: vexImpact,
          action_statement: vexTarget.vuln.fixed_version ? `Upgrade ${vexTarget.vuln.name} to ${vexTarget.vuln.fixed_version}` : '',
          review_days: vexDays,
          reachability_proof: vexTarget.proof || vexTarget.vuln.reachability || '',
        }),
      })
      const data = await res.json()
      if (!res.ok || !data.ok) {
        onToast(data.error || 'Failed to save OpenVEX statement')
        return
      }
      onVexSaved(data.report || null, vexTarget.cveId, vexStatus)
      onToast(`Saved OpenVEX 0.2.0 statement for ${vexTarget.cveId} to .ai/vex.openvex.json`)
      setVexTarget(null)
    } finally {
      setSavingVex(false)
    }
  }

  if (!comps.length && !manifests.length) {
    return (
      <div className="rg-card rounded-2xl p-10 text-center animate-fade-up">
        <Package className="mx-auto h-8 w-8 text-zinc-400" />
        <p className="mt-3 text-sm ui-label text-[var(--ink-1)]">No dependency manifests or lockfiles found.</p>
      </div>
    )
  }

  return (
    <div className="space-y-5 animate-fade-up">
      {/* EU CRA & Supply-Chain Executive Banner */}
      <section className="rg-card rounded-2xl p-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
        <div className="lg:col-span-7 flex items-center gap-4">
          <ScoreRing score={quality.score} size={82} strokeWidth={7} label="SBOM Quality" grade={quality.grade || '—'} />
          <div className="min-w-0">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
              EU CRA · BSI TR-03183-2 &amp; Living OpenVEX
            </div>
            <h2 className="mt-0.5 text-lg ui-strong tracking-tight text-[var(--ink-1)]">
              {comps.length} packages · {vulns.length} {vulns.length === 1 ? 'advisory' : 'advisories'}
            </h2>
            <p className="mt-1 text-xs text-[var(--ink-3)]">
              {vulns.length > 0
                ? `${directVulns} directly reachable · ${Object.keys(savedVex).length} persisted VEX attestation(s)`
                : `Tracked across ${manifests.join(', ')} with zero matched CVEs.`}
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {(
                [
                  ['cyclonedx', 'CycloneDX 1.6', true],
                  ['eu-cra', 'EU CRA (BSI)', false],
                  ['openvex', 'OpenVEX 0.2.0', false],
                  ['spdx', 'SPDX 2.3', false],
                ] as const
              ).map(([id, label, primary]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => onExportSbom(id)}
                  className={`inline-flex h-7.5 items-center gap-1.5 rounded-lg px-2.5 text-[11.5px] ui-label cursor-pointer ${
                    primary
                      ? 'bg-indigo-600 text-white hover:bg-indigo-500'
                      : 'border rg-divider bg-[var(--l2)] text-[var(--ink-2)] hover:text-[var(--ink-1)]'
                  }`}
                >
                  <Download className="h-3 w-3" />
                  {label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="lg:col-span-5 grid grid-cols-2 gap-x-4 gap-y-2.5">
          {[
            ['version_pct', 'Versions'],
            ['purl_pct', 'Package URLs'],
            ['hash_pct', 'Hashes'],
            ['pin_pct', 'Pinned'],
            ['graph_pct', 'Dep Graph'],
            ['license_pct', 'Licenses'],
          ].map(([k, lbl]) => {
            const pct = Math.round(bd[k] ?? 0)
            return (
              <div key={k}>
                <div className="flex items-center justify-between text-[11px] mb-1">
                  <span className="text-[var(--ink-3)]">{lbl}</span>
                  <span className="font-semibold text-[var(--ink-2)] tnum">{pct}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                  <div
                    className={`h-full rounded-full ${pct >= 80 ? 'bg-emerald-500' : pct >= 40 ? 'bg-amber-500' : 'bg-zinc-500'}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            )
          })}
        </div>
      </section>

      {/* Interactive Reachability Attack-Path Explorer (4-column <=4-hop pruned SVG DAG) */}
      {activeDag && (
        <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-4 border-indigo-500/35 animate-fade-up">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <GitFork className="h-4 w-4 text-indigo-400" />
                <h3 className="text-[14px] ui-strong text-[var(--ink-1)]">
                  Reachability Proof — {activeDag.package} {activeDag.version} ({activeDag.cve_id})
                </h3>
                <span className="rounded-md border rg-divider bg-[var(--l2)] px-2 py-0.5 font-mono text-[10.5px] text-[var(--ink-2)]">
                  Confidence: {activeDag.confidence_tier.replace('_', ' ')}
                </span>
              </div>
              <p className="mt-1 text-xs text-[var(--ink-3)]">{activeDag.upgrade_hint}</p>
            </div>
            <button
              type="button"
              onClick={() => setActiveDag(null)}
              className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer"
              aria-label="Close reachability proof"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* 5-Check Exploitability Verification Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
            {activeDag.checks.map((chk) => (
              <div key={chk.id} className="rg-surface-alt rounded-xl px-2.5 py-2 text-[11px]">
                <div className={`ui-strong flex items-center gap-1 ${chk.passed ? 'text-amber-500' : 'text-emerald-500'}`}>
                  <span>{chk.passed ? '●' : '○'}</span>
                  {chk.label}
                </div>
                <div className="mt-0.5 truncate text-[10.5px] text-[var(--ink-3)]" title={chk.detail}>
                  {chk.detail}
                </div>
              </div>
            ))}
          </div>

          {/* 4-Column Pruned Layered SVG DAG */}
          <div className="overflow-x-auto rounded-xl border rg-divider bg-[var(--l0)] p-3">
            <svg viewBox="0 0 820 118" className="w-full min-w-[540px] h-auto block" role="img" aria-label="Attack path DAG">
              {activeDag.edges.map((e, i) => {
                const from = activeDag.nodes.find((n) => n.id === e.from)
                const to = activeDag.nodes.find((n) => n.id === e.to)
                if (!from || !to) return null
                const x1 = from.col * 205 + 178
                const x2 = to.col * 205 + 12
                return (
                  <line
                    key={i}
                    x1={x1}
                    y1={58}
                    x2={x2}
                    y2={58}
                    stroke={e.active ? 'oklch(0.70 0.16 18)' : 'var(--hairline-strong)'}
                    strokeWidth={e.active ? 2 : 1.5}
                    strokeDasharray={e.dashed ? '4 4' : undefined}
                  />
                )
              })}
              {activeDag.nodes.map((node) => {
                const x = node.col * 205 + 12
                const stroke =
                  node.kind === 'sink'
                    ? 'oklch(0.70 0.16 18 / 0.7)'
                    : node.kind === 'deadend'
                    ? 'oklch(0.72 0.15 156 / 0.7)'
                    : 'var(--hairline-strong)'
                const fill =
                  node.kind === 'sink'
                    ? 'oklch(0.70 0.16 18 / 0.12)'
                    : node.kind === 'deadend'
                    ? 'oklch(0.72 0.15 156 / 0.12)'
                    : 'var(--l1)'
                return (
                  <g key={node.id}>
                    <rect x={x} y={22} width={166} height={72} rx={10} fill={fill} stroke={stroke} strokeWidth={1.3} />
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

          {/* Dead-End Proof CTA or First-Party Call-Site Deep-Link */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            {activeDag.is_unreachable ? (
              <>
                <span className="inline-flex items-center gap-1.5 text-emerald-500 ui-label">
                  <ShieldCheck className="h-4 w-4" />
                  Dead-end proof: 0 first-party call paths reach {activeDag.package}. Eligible for OpenVEX not_affected.
                </span>
                <button
                  type="button"
                  onClick={() => {
                    const v = vulns.find((x) => [...(x.aliases || []), ...(x.ids || [])].includes(activeDag.cve_id) || x.name === activeDag.package)
                    if (v) openVexModal(v, '0 call-graph paths reach vulnerable symbol')
                  }}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-500 cursor-pointer"
                >
                  Write OpenVEX not_affected →
                </button>
              </>
            ) : activeDag.call_sites[0] ? (
              <a
                href={buildEditorUrl(editorScheme, report.project_path, activeDag.call_sites[0].file, activeDag.call_sites[0].line)}
                className="inline-flex items-center gap-1.5 font-mono text-indigo-400 hover:underline"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Open call site {activeDag.call_sites[0].file}:{activeDag.call_sites[0].line} in {editorScheme}
              </a>
            ) : (
              <span className="text-[var(--ink-3)]">Static analysis flagged transitive inclusion; inspect upgrade impact before bumping.</span>
            )}
          </div>
        </section>
      )}

      {/* Vulnerabilities & Living VEX Triage Cards */}
      <section>
        <div className="mb-2.5">
          <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Vulnerabilities &amp; Living VEX Triage</h2>
          <p className="text-xs text-[var(--ink-3)]">Click Attack Path to inspect call-graph reachability or Attest VEX to write .ai/vex.openvex.json</p>
        </div>

        {report.metadata?.sca_skipped ? (
          <div className="rg-card rounded-2xl p-5 text-xs text-[var(--ink-3)]">
            Live CVE lookup was skipped. Re-scan with Live CVEs enabled in ⌘K.
          </div>
        ) : vulns.length === 0 ? (
          <div className="rg-card rounded-2xl p-5 flex items-center gap-2 text-xs font-medium text-emerald-500">
            <CheckCircle2 className="h-4 w-4" />
            Zero known vulnerabilities matched in OSV.dev.
          </div>
        ) : (
          <div className="space-y-2.5">
            {vulns.map((v, idx) => {
              const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
              const reach = plainReachability(v.reachability)
              const saved = savedVex[cid]
              const curStatus = saved?.status || vexOverrides[cid]
              const sevStyle =
                v.severity === 'high'
                  ? 'bg-rose-500/12 text-rose-500 border-rose-500/30'
                  : v.severity === 'medium'
                  ? 'bg-amber-500/12 text-amber-500 border-amber-500/30'
                  : 'bg-sky-500/12 text-sky-500 border-sky-500/30'
              const reachStyle =
                reach.level === 'hot'
                  ? 'bg-rose-500/12 text-rose-500 border-rose-500/25'
                  : reach.level === 'cool'
                  ? 'bg-emerald-500/12 text-emerald-500 border-emerald-500/25'
                  : 'bg-amber-500/12 text-amber-500 border-amber-500/25'

              return (
                <div key={`${v.name}-${cid}-${idx}`} className="rg-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <ShieldAlert className={`h-4 w-4 shrink-0 ${v.severity === 'high' ? 'text-rose-500' : 'text-amber-500'}`} />
                      <span className="font-mono text-[13.5px] ui-strong text-[var(--ink-1)]">{v.name}</span>
                      <span className="font-mono text-xs text-[var(--ink-3)]">{v.version}</span>
                      <span className={`rounded border px-1.5 py-0.5 text-[10.5px] font-semibold uppercase ${sevStyle}`}>{v.severity}</span>
                      {v.kev && <span className="rounded bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold text-white">CISA KEV</span>}
                      <span className={`rounded-full border px-2 py-0.5 text-[11px] ui-label ${reachStyle}`}>{reach.text}</span>
                      {curStatus && (
                        <span className="rounded-md bg-indigo-500/12 px-2 py-0.5 font-mono text-[10.5px] text-indigo-400">
                          VEX: {curStatus}
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-[var(--ink-3)] tnum">
                      <span className="font-mono text-[var(--ink-2)]">{cid}</span>
                      {typeof v.cvss_score === 'number' && <span>· CVSS {v.cvss_score.toFixed(1)}</span>}
                      {typeof v.epss === 'number' && <span>· {(v.epss * 100).toFixed(1)}% EPSS</span>}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {v.fixed_version && (
                      <span className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2 py-1 font-mono text-[11.5px] font-semibold text-emerald-500">
                        Upgrade → {v.fixed_version}
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={() => openReachability(cid)}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l2)] px-2.5 text-xs ui-label text-[var(--ink-1)] hover:border-indigo-500/40 cursor-pointer"
                    >
                      {loadingDag === cid ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <GitFork className="h-3.5 w-3.5 text-indigo-400" />}
                      Attack Path
                    </button>
                    <button
                      type="button"
                      onClick={() => openVexModal(v)}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider px-2.5 text-xs ui-label text-[var(--ink-2)] hover:text-[var(--ink-1)] hover:border-indigo-500/40 cursor-pointer"
                    >
                      Attest VEX
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {/* Searchable Package Inventory */}
      <section className="space-y-3">
        <div className="rg-card rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 flex-1">
            <div className="relative flex-1 min-w-[180px] max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Filter packages, purl, license…"
                className="h-8 w-full rounded-lg border rg-divider bg-[var(--l0)] pl-8.5 pr-3 text-xs focus:border-indigo-500/60 focus:outline-none"
              />
            </div>
            {ecosystems.length > 1 && (
              <select
                value={eco}
                onChange={(e) => setEco(e.target.value)}
                className="h-8 rounded-lg border rg-divider bg-[var(--l0)] px-2.5 text-xs cursor-pointer"
              >
                <option value="all">All ecosystems</option>
                {ecosystems.map(([name, cnt]) => (
                  <option key={name} value={name}>{name} ({cnt})</option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => setDirectOnly((v) => !v)}
              className={`h-8 rounded-lg border px-2.5 text-xs ui-label cursor-pointer ${
                directOnly ? 'border-indigo-500/40 bg-indigo-500/14 text-indigo-400' : 'rg-divider text-[var(--ink-2)]'
              }`}
            >
              Direct Only
            </button>
          </div>
          <span className="text-xs text-[var(--ink-3)] tnum">{filteredComps.length} of {comps.length} packages</span>
        </div>

        <div className="rg-card overflow-hidden rounded-2xl divide-y rg-divider">
          {filteredComps.map((c, i) => {
            const reach = plainReachability(c.reachability || (c.direct ? 'Direct' : 'Transitive'))
            const pillStyle =
              reach.level === 'hot'
                ? 'bg-sky-500/12 text-sky-600 dark:text-sky-300 border-sky-500/25'
                : reach.level === 'cool'
                ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                : 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20'
            const hasHash = Boolean(c.hashes?.length)
            return (
              <div key={`${c.purl}-${i}`} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 hover:bg-[var(--l2)] transition-colors">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[13px] ui-strong text-[var(--ink-1)]">{c.name}</span>
                    <span className="font-mono text-xs text-[var(--ink-3)]">{c.version}</span>
                    <span className="rounded border rg-divider px-1.5 py-0.2 text-[10.5px] text-[var(--ink-3)]">{c.ecosystem}</span>
                  </div>
                  <div className="mt-0.5 truncate font-mono text-[11px] text-[var(--ink-3)]">{c.purl}</div>
                </div>
                <div className="flex items-center gap-2 shrink-0 text-xs">
                  <span className={`rounded-full border px-2 py-0.5 text-[11px] ui-label ${pillStyle}`}>{reach.text}</span>
                  <span className={`inline-flex items-center gap-1 font-mono text-[11px] ${hasHash ? 'text-emerald-500' : 'text-[var(--ink-3)]'}`}>
                    {hasHash ? <Lock className="h-3 w-3" /> : <Unlock className="h-3 w-3" />}
                    {hasHash ? c.hashes![0].alg : 'unhashed'}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      </section>

      {/* Guided CISA OpenVEX 0.2.0 Attestation Modal */}
      {vexTarget && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm px-4 pt-12 pb-8"
          onClick={(e) => { if (e.target === e.currentTarget) setVexTarget(null) }}
          role="dialog"
          aria-modal="true"
          aria-label="Write OpenVEX 0.2.0 attestation"
        >
          <form onSubmit={submitVexStatement} className="w-full max-w-[520px] rounded-2xl border rg-divider bg-[var(--l1)] shadow-2xl overflow-hidden animate-fade-up">
            <div className="flex items-center justify-between border-b rg-divider px-5 py-3.5">
              <div>
                <h3 className="text-sm ui-strong text-[var(--ink-1)]">Living OpenVEX 0.2.0 Attestation</h3>
                <p className="text-xs font-mono text-[var(--ink-3)]">{vexTarget.cveId} · {vexTarget.vuln.name} {vexTarget.vuln.version}</p>
              </div>
              <button type="button" onClick={() => setVexTarget(null)} className="h-7 w-7 inline-flex items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-5 space-y-4 text-xs">
              <div>
                <label className="block ui-label text-[var(--ink-2)] mb-1.5">VEX Status</label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
                  {(['not_affected', 'affected', 'under_investigation', 'fixed'] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setVexStatus(st)}
                      className={`rounded-lg border px-2 py-1.5 text-[11px] ui-label cursor-pointer ${
                        vexStatus === st ? 'border-indigo-500 bg-indigo-500/15 text-indigo-400' : 'rg-divider text-[var(--ink-2)]'
                      }`}
                    >
                      {st.replace('_', ' ')}
                    </button>
                  ))}
                </div>
              </div>

              {vexStatus === 'not_affected' && (
                <div>
                  <label className="block ui-label text-[var(--ink-2)] mb-1.5">CISA Justification (Ordered by Cheapest Evidence)</label>
                  <div className="space-y-1.5">
                    {CISA_JUSTIFICATIONS.map((j) => (
                      <button
                        key={j.id}
                        type="button"
                        onClick={() => setVexJust(j.id)}
                        className={`w-full rounded-xl border p-2.5 text-left cursor-pointer ${
                          vexJust === j.id ? 'border-indigo-500/60 bg-indigo-500/10' : 'rg-divider hover:bg-[var(--l2)]'
                        }`}
                      >
                        <div className="ui-label text-[var(--ink-1)]">{j.label}</div>
                        <div className="text-[11px] text-[var(--ink-3)]">{j.hint}</div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <label className="block ui-label text-[var(--ink-2)] mb-1">Impact / Rationale Statement</label>
                <textarea
                  rows={2}
                  value={vexImpact}
                  onChange={(e) => setVexImpact(e.target.value)}
                  placeholder="Document why this product is or is not impacted…"
                  className="w-full rounded-lg border rg-divider bg-[var(--l0)] p-2.5 text-xs focus:border-indigo-500/60 focus:outline-none"
                />
              </div>

              <div className="flex items-center justify-between">
                <span className="text-[var(--ink-3)]">Validity Review Horizon</span>
                <select
                  value={vexDays}
                  onChange={(e) => setVexDays(Number(e.target.value))}
                  className="h-8 rounded-lg border rg-divider bg-[var(--l0)] px-2 text-xs"
                >
                  <option value={30}>30 days</option>
                  <option value={60}>60 days</option>
                  <option value={90}>90 days (Recommended)</option>
                  <option value={180}>180 days</option>
                </select>
              </div>
            </div>
            <div className="flex items-center justify-between border-t rg-divider bg-[var(--l2)] px-5 py-3">
              <span className="font-mono text-[10.5px] text-[var(--ink-3)]">Writes atomically to .ai/vex.openvex.json</span>
              <button
                type="submit"
                disabled={savingVex}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer"
              >
                {savingVex && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Save OpenVEX Statement
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
