import React, { useMemo, useState } from 'react'
import { Package } from 'lucide-react'
import type { EditorScheme, ReachabilityDag, SbomVuln, SpaReport } from '../types'
import type { SbomExportFormat } from '../lib/format'
import { authJsonHeaders } from '../lib/api'
import { PackageInventory, ReachabilityDagPanel, SbomBanner, VulnCardsList } from './packages/PackagesSubViews'
import { SupplyChainV4Panel } from './packages/SupplyChainV4Panel'
import { VexModal, type VexStatusVal } from './packages/VexModal'

interface PackagesViewProps {
  report: SpaReport
  editorScheme: EditorScheme
  vexOverrides: Record<string, string>
  onVexSaved: (updatedReport: SpaReport | null, cveId: string, status: string) => void
  onExportSbom: (fmt: SbomExportFormat) => void
  onToast: (msg: string) => void
}

const REACHABLE_LABELS = new Set(['Reachable Function', 'Reachable Dependency', 'Reachable by Inclusion'])

function defaultVexStatus(v: SbomVuln, existingStatus?: string): VexStatusVal {
  if (existingStatus) return existingStatus as VexStatusVal
  const unreachable = v.reachability === 'Unreachable Dependency' || v.reachability === 'Test/Dev-Only'
  return unreachable && !v.kev ? 'not_affected' : 'affected'
}

async function postVexStatement(
  projectPath: string,
  target: { cveId: string; vuln: SbomVuln; proof?: string },
  fields: { status: VexStatusVal; justification: string; impact: string; days: number }
) {
  const { cveId, vuln, proof } = target
  const res = await fetch('/api/vex/statement', {
    method: 'POST',
    headers: authJsonHeaders(),
    body: JSON.stringify({
      project: projectPath,
      cve_id: cveId,
      purl: vuln.purl || `pkg:${vuln.ecosystem.toLowerCase()}/${vuln.name}@${vuln.version}`,
      status: fields.status,
      justification: fields.status === 'not_affected' ? fields.justification : '',
      impact_statement: fields.impact,
      action_statement: vuln.fixed_version ? `Upgrade ${vuln.name} to ${vuln.fixed_version}` : '',
      review_days: fields.days,
      reachability_proof: proof || vuln.reachability || '',
    }),
  })
  return { ok: res.ok, data: await res.json() }
}

function useReachabilityLoader(projectPath: string, onToast: (msg: string) => void) {
  const [activeDag, setActiveDag] = useState<ReachabilityDag | null>(null)
  const [loadingDag, setLoadingDag] = useState<string | null>(null)

  const openReachability = async (cveId: string) => {
    setLoadingDag(cveId)
    try {
      const res = await fetch(`/api/reachability?${new URLSearchParams({ project: projectPath, cve: cveId })}`)
      const data = await res.json()
      if (res.ok && data.ok) setActiveDag(data)
      else onToast(data.error || 'Could not compute reachability path')
    } catch {
      onToast('Failed to load reachability graph')
    } finally {
      setLoadingDag(null)
    }
  }
  return { activeDag, setActiveDag, loadingDag, openReachability }
}

function useVexDialog(
  projectPath: string,
  savedVex: Record<string, { status: string; justification?: string; impact_statement?: string }>,
  onVexSaved: PackagesViewProps['onVexSaved'],
  onToast: (msg: string) => void
) {
  const [target, setTarget] = useState<{ cveId: string; vuln: SbomVuln; proof?: string } | null>(null)
  const [status, setStatus] = useState<VexStatusVal>('not_affected')
  const [justification, setJustification] = useState('vulnerable_code_not_in_execute_path')
  const [impact, setImpact] = useState('')
  const [days, setDays] = useState(90)
  const [saving, setSaving] = useState(false)

  const openModal = (v: SbomVuln, proof?: string) => {
    const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
    const existing = savedVex[cid]
    setTarget({ cveId: cid, vuln: v, proof })
    setStatus(defaultVexStatus(v, existing?.status))
    setJustification(existing?.justification || 'vulnerable_code_not_in_execute_path')
    setImpact(existing?.impact_statement || (proof ? `Call-graph analysis confirmed: ${proof}` : ''))
    setDays(90)
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!target) return
    setSaving(true)
    try {
      const { ok, data } = await postVexStatement(projectPath, target, { status, justification, impact, days })
      if (!ok || !data.ok) { onToast(data.error || 'Failed to save OpenVEX statement'); return }
      onVexSaved(data.report || null, target.cveId, status)
      onToast(`Saved OpenVEX 0.2.0 statement for ${target.cveId} to .repo-guard/vex.openvex.json`)
      setTarget(null)
    } finally {
      setSaving(false)
    }
  }

  return { target, setTarget, status, setStatus, justification, setJustification, impact, setImpact, days, setDays, saving, openModal, submit }
}

function findMatchingVuln(vulns: SbomVuln[], dag: ReachabilityDag): SbomVuln | undefined {
  return vulns.find((x) => [...(x.aliases || []), ...(x.ids || [])].includes(dag.cve_id) || x.name === dag.package)
}

function summarizeSbom(report: SpaReport) {
  const sbom = report.sbom || {}
  const comps = sbom.components || []
  const vulns = sbom.vulnerabilities || []
  const manifests = sbom.manifests || []
  const savedVex = report.saved_vex || {}
  const ecosystems = Object.entries(sbom.ecosystems || {}).sort((a, b) => b[1] - a[1])
  const directVulns = vulns.filter((v) => REACHABLE_LABELS.has(v.reachability || '')).length
  return { comps, vulns, manifests, savedVex, ecosystems, directVulns, isEmpty: !comps.length && !manifests.length }
}

const EmptyPackagesCard: React.FC = () => (
  <div className="rg-card rounded-2xl p-10 text-center animate-fade-up">
    <Package className="mx-auto h-8 w-8 text-[var(--ink-3)]" />
    <p className="mt-3 text-sm ui-label text-[var(--ink-1)]">No dependency manifests or lockfiles found.</p>
  </div>
)

const VulnerabilitiesSection: React.FC<{
  vulns: SbomVuln[]
  scaSkipped: boolean
  savedVex: Record<string, { status: string }>
  vexOverrides: Record<string, string>
  loadingDag: string | null
  onOpenReachability: (cid: string) => void
  onOpenVex: (v: SbomVuln) => void
}> = ({ vulns, scaSkipped, savedVex, vexOverrides, loadingDag, onOpenReachability, onOpenVex }) => (
  <section>
    <div className="mb-2.5">
      <h2 className="text-[14px] ui-strong text-[var(--ink-1)]">Vulnerabilities &amp; Living VEX Triage</h2>
      <p className="text-xs text-[var(--ink-3)]">Click Attack Path to inspect call-graph reachability or Attest VEX to write .repo-guard/vex.openvex.json</p>
    </div>
    <VulnCardsList
      vulns={vulns} scaSkipped={scaSkipped} savedVex={savedVex} vexOverrides={vexOverrides}
      loadingDag={loadingDag} onOpenReachability={onOpenReachability} onOpenVex={onOpenVex}
    />
  </section>
)

export const PackagesView: React.FC<PackagesViewProps> = ({
  report, editorScheme, vexOverrides, onVexSaved, onExportSbom, onToast,
}) => {
  const [query, setQuery] = useState('')
  const [eco, setEco] = useState('all')
  const [directOnly, setDirectOnly] = useState(false)

  const summary = useMemo(() => summarizeSbom(report), [report])
  const dag = useReachabilityLoader(report.project_path, onToast)
  const vex = useVexDialog(report.project_path, summary.savedVex, onVexSaved, onToast)

  if (summary.isEmpty) return <EmptyPackagesCard />

  return (
    <div className="space-y-5 animate-fade-up">
      <SbomBanner report={report} directVulns={summary.directVulns} savedVexCount={Object.keys(summary.savedVex).length} onExportSbom={onExportSbom} />
      <SupplyChainV4Panel sbom={report.sbom} />

      {dag.activeDag && (
        <ReachabilityDagPanel
          dag={dag.activeDag}
          projectPath={report.project_path}
          editorScheme={editorScheme}
          onClose={() => dag.setActiveDag(null)}
          onWriteVex={() => {
            const v = findMatchingVuln(summary.vulns, dag.activeDag!)
            if (v) vex.openModal(v, '0 call-graph paths reach vulnerable symbol')
          }}
        />
      )}

      <VulnerabilitiesSection
        vulns={summary.vulns} scaSkipped={Boolean(report.metadata?.sca_skipped)} savedVex={summary.savedVex}
        vexOverrides={vexOverrides} loadingDag={dag.loadingDag}
        onOpenReachability={dag.openReachability} onOpenVex={vex.openModal}
      />

      <PackageInventory
        comps={summary.comps} ecosystems={summary.ecosystems} query={query} eco={eco} directOnly={directOnly}
        onQueryChange={setQuery} onEcoChange={setEco} onToggleDirect={() => setDirectOnly((v) => !v)}
      />

      {vex.target && (
        <VexModal
          cveId={vex.target.cveId} vuln={vex.target.vuln} status={vex.status}
          justification={vex.justification} impact={vex.impact} days={vex.days} saving={vex.saving}
          onStatusChange={vex.setStatus} onJustificationChange={vex.setJustification}
          onImpactChange={vex.setImpact} onDaysChange={vex.setDays}
          onClose={() => vex.setTarget(null)} onSubmit={vex.submit}
        />
      )}
    </div>
  )
}
