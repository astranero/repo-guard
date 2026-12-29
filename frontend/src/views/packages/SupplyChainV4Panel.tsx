import React from 'react'
import { AlertTriangle, CheckCircle2, FileCheck2, GitFork, Scale, ShieldCheck } from 'lucide-react'
import type { ComplianceFrameworkVerdict, SbomSummary } from '../../types'
import { MetricTile } from '../../components/MetricTile'

interface SupplyChainV4PanelProps {
  sbom?: SbomSummary
}

function verdictGaps(v?: ComplianceFrameworkVerdict): string[] {
  if (!v) return []
  return [...(v.missing_fields || []), ...(v.failed_checks || []), ...(v.gaps || []), ...(v.missing || [])]
}

const FrameworkCard: React.FC<{ title: string; subtitle: string; verdict?: ComplianceFrameworkVerdict }> = ({
  title,
  subtitle,
  verdict,
}) => {
  const passed = Boolean(verdict?.passed)
  const gaps = verdictGaps(verdict)
  return (
    <div className="rg-surface-alt rounded-xl border rg-divider p-3.5 space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs ui-strong text-[var(--ink-1)]">{title}</span>
        <span
          className={`inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${
            passed
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-500'
              : 'border-amber-500/30 bg-amber-500/10 text-amber-500'
          }`}
        >
          {passed ? <CheckCircle2 className="h-3 w-3" /> : <AlertTriangle className="h-3 w-3" />}
          {passed ? 'Ready' : 'Gaps'}
        </span>
      </div>
      <div className="text-[11px] text-[var(--ink-3)]">{subtitle}</div>
      {!passed && gaps.length > 0 && (
        <div className="pt-1 text-[10.5px] font-mono text-amber-500 truncate" title={gaps.join(' · ')}>
          Missing: {gaps.slice(0, 2).join(', ')}{gaps.length > 2 ? ` +${gaps.length - 2}` : ''}
        </div>
      )}
    </div>
  )
}

function buildAssuranceStats(sbom: SbomSummary) {
  const trans = sbom.transitive_summary || {}
  const mal = sbom.malware || {}
  const lic = sbom.compliance_v4?.license_policy
  const malHits = mal.findings_count ?? 0
  const conflicts = (lic?.denied_count ?? 0) + (lic?.copyleft_conflict_count ?? 0)
  return {
    transValue: `${trans.reachable_vulns ?? 0}/${trans.total_vulns ?? 0} reachable`,
    transSub: `${trans.auto_vex_eligible ?? 0} auto-VEX eligible · ${trans.dag_package_count ?? 0} DAG pkgs`,
    malHits,
    malValue: malHits === 0 ? 'Clean' : `${malHits} alert${malHits === 1 ? '' : 's'}`,
    malSub: `${mal.packages_scanned ?? 0} installed dep(s) + OSV MAL-* checked`,
    licPassed: Boolean(lic?.passed),
    licValue: lic?.passed ? 'Compliant' : `${conflicts} conflict(s)`,
    licSub: `${lic?.review_count ?? 0} unknown/review · ${lic?.copyleft_conflict_count ?? 0} copyleft`,
  }
}

export const SupplyChainV4Panel: React.FC<SupplyChainV4PanelProps> = ({ sbom }) => {
  if (!sbom || (!sbom.compliance_v4 && !sbom.transitive_summary && !sbom.malware)) return null
  const comp = sbom.compliance_v4
  const stats = buildAssuranceStats(sbom)

  return (
    <section className="rg-card rounded-2xl p-4 sm:p-5 space-y-4">
      <div>
        <h2 className="text-[14px] ui-strong text-[var(--ink-1)] flex items-center gap-1.5">
          <FileCheck2 className="h-4 w-4 text-indigo-400" />
          v4.0 Supply-Chain Assurance &amp; Regulatory Readiness
        </h2>
        <p className="text-xs text-[var(--ink-3)]">
          Unblended EU CRA / BSI TR-03183-2 / CISA 2026 verdicts, transitive call-graph reachability &amp; 3-signal malware audit
        </p>
      </div>

      {comp && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <FrameworkCard title="EU CRA Floor" subtitle="Minimum SBOM & vulnerability readiness" verdict={comp.eu_cra_floor} />
          <FrameworkCard title="BSI TR-03183-2 v2.1" subtitle="Strict SHA-512 + separated VEX profile" verdict={comp.bsi_tr_03183_2_v21} />
          <FrameworkCard title="CISA 2026 Minimum" subtitle="SPDX 3.0.1 / NTIA minimum elements" verdict={comp.cisa_2026_minimum_elements} />
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <MetricTile
          variant="surface"
          label="Transitive Reachability"
          value={stats.transValue}
          sub={stats.transSub}
          tone="text-[var(--ink-1)]"
          icon={<GitFork className="h-3.5 w-3.5 text-indigo-400" />}
        />
        <MetricTile
          variant="surface"
          label="3-Signal Malware Audit"
          value={stats.malValue}
          sub={stats.malSub}
          tone={stats.malHits > 0 ? 'text-rose-500' : 'text-emerald-500'}
          icon={<ShieldCheck className={`h-3.5 w-3.5 ${stats.malHits > 0 ? 'text-rose-500' : 'text-emerald-500'}`} />}
        />
        <MetricTile
          variant="surface"
          label="SPDX License DAG"
          value={stats.licValue}
          sub={stats.licSub}
          tone={stats.licPassed ? 'text-emerald-500' : 'text-amber-500'}
          icon={<Scale className={`h-3.5 w-3.5 ${stats.licPassed ? 'text-emerald-500' : 'text-amber-500'}`} />}
        />
      </div>
      <p className="text-[10.5px] text-[var(--ink-3)]">
        Engineering compliance aid only: BSI TR-03183-2 / OWASP ASVS checks do not confer legal presumption of conformity under harmonized EU CRA EN 40000 standards; Article 14 ENISA reporting &amp; 5–10 yr archival require an org lifecycle platform (e.g. OWASP Dependency-Track).
      </p>
    </section>
  )
}
