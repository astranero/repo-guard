import React from 'react'
import type { Finding, SpaReport, TabId } from '../types'
import {
  SECURITY_CATEGORIES,
  SEVERITY_RANK,
  computeControls,
  computeFileHotspots,
  overallScore,
} from '../lib/format'
import { CategoryJumpStrip, OverviewHero, type PillarItem } from './overview/OverviewHero'
import { PrimaryBottleneckCard } from './overview/PrimaryBottleneckCard'
import { OverviewControlsCard, OverviewHealthCard, OverviewPriorityList } from './overview/OverviewSections'

interface OverviewViewProps {
  report: SpaReport
  onSelectFinding: (f: Finding) => void
  onNavigateTab: (tab: TabId) => void
  onFilterIssues: (opts: { severity?: string; category?: string; file?: string }) => void
  onCopyAiPlan: () => void
}

function buildPillars(report: SpaReport, passCount: number, totalControls: number, activeFiles: number): PillarItem[] {
  const v4Arch = report.arch_health?.score ?? report.scores.architecture
  const archNums = [v4Arch, report.scores.drift, report.scores.structure].filter((x): x is number => typeof x === 'number')
  const archScore = archNums.length ? archNums.reduce((a, b) => a + b, 0) / archNums.length : null
  const sbomScore = report.scores.sbom ?? report.sbom?.quality?.score ?? null
  const mi = report.metrics.maintainability_index
  const archSummary = report.arch_health?.summary
  const archSub = archSummary
    ? `LCOM4 · Q ${(report.arch_health?.modularity_q ?? archSummary.modularity_q ?? 0).toFixed(2)} · ${archSummary.communities_detected ?? 0} clusters`
    : `${report.metrics.files || 0} files · ${activeFiles} active`
  const craReady = report.sbom?.compliance_v4?.eu_cra_floor?.passed
  const scSub = `${report.sbom?.components?.length || 0} pkgs · ${report.sbom?.vulnerabilities?.length || 0} CVEs${craReady != null ? (craReady ? ' · CRA ✓' : ' · CRA gaps') : ''}`

  return [
    {
      label: 'Code Quality',
      score: report.scores.quality,
      tab: 'issues',
      sub: mi ? `MI ${mi.toFixed(1)} · Debt ${report.metrics.technical_debt?.ratio_percent ?? 0}%` : 'Complexity & maintainability',
    },
    { label: 'Security & AI', score: report.scores.security, tab: 'security', sub: `${passCount}/${totalControls} controls passing` },
    { label: 'Architecture', score: archScore, tab: 'codebase', sub: archSub },
    { label: 'Supply Chain', score: sbomScore, tab: 'packages', sub: scSub },
  ]
}

function rankTopFindings(findings: Finding[]): Finding[] {
  return [...findings]
    .sort((a, b) => {
      const sr = (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0)
      if (sr !== 0) return sr
      const secDiff = (SECURITY_CATEGORIES.has(a.category) ? 0 : 1) - (SECURITY_CATEGORIES.has(b.category) ? 0 : 1)
      return secDiff !== 0 ? secDiff : a.file.localeCompare(b.file)
    })
    .slice(0, 5)
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  report,
  onSelectFinding,
  onNavigateTab,
  onFilterIssues,
  onCopyAiPlan,
}) => {
  const findings = report.findings || []
  const blocking = findings.filter(
    (f) => (f.severity === 'critical' || f.severity === 'high') && f.category !== 'structure' && f.category !== 'architecture_violation'
  )
  const hotspots = computeFileHotspots(report)
  const controls = computeControls(report)
  const passCount = controls.filter((c) => c.status === 'pass').length
  const pillars = buildPillars(report, passCount, controls.length, hotspots.length)

  return (
    <div className="space-y-5 animate-fade-up">
      <OverviewHero
        report={report}
        overall={overallScore(report)}
        blocking={blocking}
        activeFiles={hotspots.length}
        pillars={pillars}
        onSelectFinding={onSelectFinding}
        onNavigateTab={onNavigateTab}
        onCopyAiPlan={onCopyAiPlan}
      />

      <PrimaryBottleneckCard
        valueStream={report.value_stream}
        onNavigateTab={onNavigateTab}
        onFilterFile={(file) => onFilterIssues({ file })}
      />

      <CategoryJumpStrip findings={findings} onFilterCategory={(category) => onFilterIssues({ category })} />

      <OverviewPriorityList
        findings={rankTopFindings(findings)}
        totalCount={findings.length}
        onSelectFinding={onSelectFinding}
        onViewAll={() => onNavigateTab('issues')}
      />

      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <OverviewControlsCard
          controls={controls}
          onNavigateSecurity={() => onNavigateTab('security')}
          onFilterCategory={(category) => onFilterIssues({ category })}
        />
        <OverviewHealthCard
          report={report}
          hotspots={hotspots}
          onNavigateCodebase={() => onNavigateTab('codebase')}
          onFilterFile={(file) => onFilterIssues({ file })}
        />
      </section>
    </div>
  )
}
