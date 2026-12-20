import type { Finding, SbomComponent, SbomVuln, SpaReport } from '../types'
import { SEVERITY_RANK } from './findingParser'

export function buildAiFixPrompt(f: Finding): string {
  const loc = f.line > 0 ? `${f.file}:${f.line}` : f.file
  return [
    'Fix this repo-guard finding safely without introducing regressions:',
    `- Location: ${loc}`,
    `- Severity: ${f.severity.toUpperCase()} | Category: ${f.category}${f.cwe ? ` | ${f.cwe}` : ''}`,
    `- Issue: ${f.message}`,
    f.remediation ? `- Guidance: ${f.remediation}` : '',
    'Keep existing tests passing and add a regression test where appropriate.',
  ]
    .filter(Boolean)
    .join('\n')
}

function formatPlanFinding(f: Finding, idx: number): string {
  const loc = f.line > 0 ? `${f.file}:${f.line}` : f.file || '(project)'
  const tags = [f.category, f.cwe, f.owasp, f.rule_id].filter(Boolean).join(' / ')
  const fixLine = f.remediation ? `\n   Fix: ${f.remediation}` : ''
  return `${idx + 1}. [${f.severity.toUpperCase()}] \`${loc}\` (${tags}) — ${f.message}${fixLine}`
}

function summarizePlanHeader(report: SpaReport, all: Finding[]): string {
  const sev = { high: 0, medium: 0, low: 0, info: 0 }
  const files = new Set<string>()
  for (const f of all) {
    const k = (f.severity || 'low').toLowerCase() as keyof typeof sev
    if (k in sev) sev[k] += 1
    if (f.file) files.add(f.file)
  }
  const scores = [
    ['Quality', report.scores?.quality],
    ['Security', report.scores?.security],
    ['Architecture', report.scores?.drift],
    ['Supply Chain', report.scores?.sbom],
  ]
    .filter(([, v]) => typeof v === 'number')
    .map(([lbl, v]) => `${lbl} ${Math.round(v as number)}`)

  return [
    `# repo-guard Complete Fix Plan — ${report.project_name}`,
    `- Project Path: \`${report.project_path}\``,
    `- Scores: ${scores.join(' · ') || 'N/A'} | Release Gate: ${report.passed ? 'PASSED' : 'BLOCKED'}`,
    `- Total Issues: ${all.length} across ${files.size} file(s) (${sev.high} high, ${sev.medium} medium, ${sev.low} low, ${sev.info} info)`,
    '',
    'Instructions: Resolve every issue below in priority order (HIGH blockers first, then MEDIUM, LOW, INFO). Keep behavior safe, preserve existing tests, add regression tests for security/bug fixes, and re-run `repo-guard check` to verify.',
  ].join('\n')
}

function buildExtraAdvisorySection(report: SpaReport, all: Finding[]): string | null {
  const findingText = all.map((f) => `${f.message} ${f.file}`).join('\n').toLowerCase()
  const extra = (report.sbom?.vulnerabilities || []).filter((v) => {
    const id = (v.aliases?.[0] || v.ids?.[0] || '').toLowerCase()
    return id && !findingText.includes(id)
  })
  if (extra.length === 0) return null
  const rows = extra.map((v, idx) => {
    const id = v.aliases?.[0] || v.ids?.[0] || 'ADVISORY'
    const fix = v.fixed_version ? `Upgrade to ${v.fixed_version}` : 'Review advisory and upgrade/mitigate'
    const kevTag = v.kev ? ' · CISA KEV' : ''
    return `${idx + 1}. [${(v.severity || 'medium').toUpperCase()}] \`${v.name}@${v.version}\` (${v.ecosystem} · ${id}${kevTag}) — ${v.summary || id}\n   Fix: ${fix}`
  })
  return `## Additional Dependency Advisories (${extra.length})\n\n${rows.join('\n')}`
}

export function buildAiFixPlan(report: SpaReport): string {
  const all = [...(report.findings || [])].sort(
    (a, b) =>
      (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0) ||
      (a.file || '').localeCompare(b.file || '') ||
      (a.line || 0) - (b.line || 0)
  )
  const body = all.length
    ? `## All Project Issues (${all.length})\n\n${all.map(formatPlanFinding).join('\n')}`
    : '## All Project Issues (0)\n\nNo active code findings.'
  const extra = buildExtraAdvisorySection(report, all)
  return [summarizePlanHeader(report, all), body, extra].filter(Boolean).join('\n\n')
}

function downloadBlob(text: string, filename: string, mime: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: mime }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function slug(name: string): string {
  return (name || 'repo-guard').replace(/[^a-z0-9_-]+/gi, '-')
}

export function exportJsonReport(report: SpaReport, findingsOverride?: Finding[]): void {
  const payload = findingsOverride ? { ...report, filtered: true, findings: findingsOverride } : report
  downloadBlob(
    JSON.stringify(payload, null, 2),
    `${slug(report.project_name)}${findingsOverride ? '-filtered' : ''}-report.json`,
    'application/json;charset=utf-8'
  )
}

export function exportCsvFindings(report: SpaReport, findings: Finding[]): void {
  const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const header = 'severity,category,cwe,owasp,file,line,message,remediation'
  const rows = findings.map((f) =>
    [f.severity, f.category, f.cwe || '', f.owasp || '', f.file, f.line, f.message, f.remediation || ''].map(esc).join(',')
  )
  downloadBlob([header, ...rows].join('\n'), `${slug(report.project_name)}-findings.csv`, 'text/csv;charset=utf-8')
}

function buildSpdxDoc(report: SpaReport, comps: SbomComponent[], now: string): Record<string, unknown> {
  return {
    spdxVersion: 'SPDX-2.3',
    dataLicense: 'CC0-1.0',
    SPDXID: 'SPDXRef-DOCUMENT',
    name: `${report.sbom?.project_name || report.project_name}-sbom`,
    creationInfo: { created: now, creators: [`Tool: repo-guard-${report.tool_version}`] },
    packages: comps.map((c, i) => ({
      SPDXID: `SPDXRef-Pkg-${i + 1}`,
      name: c.name,
      versionInfo: c.version,
      downloadLocation: 'NOASSERTION',
      filesAnalyzed: false,
      licenseDeclared: c.licenses?.length ? c.licenses.join(' AND ') : 'NOASSERTION',
      externalRefs: [{ referenceCategory: 'PACKAGE-MANAGER', referenceType: 'purl', referenceLocator: c.purl }],
    })),
  }
}

function buildVexStatement(v: SbomVuln, now: string, validUntil: string, overrides: Record<string, string>): Record<string, unknown> {
  const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
  const unreachable = (v.reachability === 'Unreachable Dependency' || v.reachability === 'Test/Dev-Only') && !v.kev
  const status = overrides[cid] || (unreachable ? 'not_affected' : 'affected')
  const stmt: Record<string, unknown> = {
    vulnerability: { name: cid },
    products: [{ '@id': v.purl || v.name }],
    status,
    timestamp: now,
    x_repo_guard_horizon: { valid_until: validUntil, reachability: v.reachability || 'Potentially Reachable', kev_at_triage: Boolean(v.kev) },
  }
  if (status === 'not_affected') {
    stmt.justification = 'vulnerable_code_not_in_execute_path'
    stmt.impact_statement = 'Triaged as unreachable in repo-guard workbench.'
  } else if (status === 'affected') {
    stmt.action_statement = v.fixed_version ? `Upgrade ${v.name} to ${v.fixed_version}` : `Review advisory ${cid}`
  }
  return stmt
}

function buildCycloneDxComponent(c: SbomComponent, euCra: boolean): Record<string, unknown> {
  const obj: Record<string, unknown> = {
    type: 'library',
    'bom-ref': c.purl,
    name: c.name,
    version: c.version,
    purl: c.purl,
    scope: c.dev ? 'optional' : 'required',
  }
  if (c.hashes?.length) obj.hashes = c.hashes
  if (c.licenses?.length) obj.licenses = c.licenses.map((l) => ({ license: { id: l } }))
  if (euCra) {
    obj.properties = [
      { name: 'bsi:component:filename', value: `${c.name}-${c.version}` },
      { name: 'bsi:component:executable', value: 'false' },
      { name: 'bsi:component:archive', value: 'true' },
      { name: 'bsi:component:structured', value: 'true' },
    ]
  }
  return obj
}

function buildCycloneDxDoc(report: SpaReport, comps: SbomComponent[], vulns: SbomVuln[], now: string, euCra: boolean): Record<string, unknown> {
  const sbom = report.sbom || {}
  const cdx: Record<string, unknown> = {
    $schema: 'http://cyclonedx.org/schema/bom-1.6.schema.json',
    bomFormat: 'CycloneDX',
    specVersion: '1.6',
    version: 1,
    metadata: {
      timestamp: now,
      tools: { components: [{ type: 'application', name: 'repo-guard', version: report.tool_version }] },
      component: { type: 'application', name: sbom.project_name || report.project_name, version: sbom.project_version || '0.0.0' },
    },
    components: comps.map((c) => buildCycloneDxComponent(c, euCra)),
  }
  if (!euCra && vulns.length) {
    cdx.vulnerabilities = vulns.map((v) => ({
      id: v.ids?.[0] || 'UNKNOWN',
      ratings: [{ severity: v.severity, score: v.cvss_score }],
      description: v.summary || '',
      recommendation: v.fixed_version ? `Upgrade to ${v.fixed_version}` : '',
      affects: [{ ref: v.purl || v.name }],
    }))
  }
  return cdx
}

function buildSpdx3Doc(report: SpaReport, comps: SbomComponent[], now: string): Record<string, unknown> {
  const baseIri = `urn:spdx:repo-guard:${slug(report.project_name)}`
  const pkgNodes = comps.map((c, i) => ({
    type: 'software_Package',
    spdxId: `${baseIri}:pkg-${i + 1}`,
    name: c.name,
    software_packageVersion: c.version,
    software_packageUrl: c.purl,
    verifiedUsing: (c.hashes || []).map((h) => ({ type: 'Hash', algorithm: h.alg.toLowerCase(), hashValue: h.content })),
  }))
  return {
    '@context': 'https://spdx.org/rdf/3.0.1/spdx-context.jsonld',
    '@graph': [
      {
        type: 'CreationInfo',
        '@id': '_:creationInfo',
        specVersion: '3.0.1',
        created: now,
        createdUsing: [`repo-guard-${report.tool_version}`],
      },
      {
        type: 'software_Sbom',
        spdxId: `${baseIri}:sbom`,
        creationInfo: '_:creationInfo',
        name: `${report.sbom?.project_name || report.project_name}-sbom`,
        software_sbomType: ['build'],
        element: pkgNodes.map((p) => p.spdxId),
      },
      ...pkgNodes,
    ],
  }
}

function buildCsaf2Doc(report: SpaReport, vulns: SbomVuln[], now: string, overrides: Record<string, string>): Record<string, unknown> {
  return {
    document: {
      category: 'csaf_vex',
      csaf_version: '2.0',
      title: `${report.project_name} CSAF 2.0 VEX`,
      tracking: {
        id: `RG-VEX-${slug(report.project_name).toUpperCase()}`,
        status: 'final',
        version: '1',
        initial_release_date: now,
        current_release_date: now,
      },
      publisher: { category: 'vendor', name: 'repo-guard', namespace: 'https://repo-guard.local' },
    },
    vulnerabilities: vulns.map((v) => {
      const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
      const pid = v.purl || `${v.name}@${v.version}`
      const autoNotAff = Boolean(v.auto_vex_not_affected) && !v.kev
      const status = overrides[cid] || (autoNotAff ? 'not_affected' : 'affected')
      return {
        cve: cid,
        product_status: status === 'not_affected' ? { known_not_affected: [pid] } : { known_affected: [pid] },
        flags: status === 'not_affected' ? [{ label: 'vulnerable_code_not_in_execute_path', product_ids: [pid] }] : [],
      }
    }),
  }
}

export type SbomExportFormat = 'cyclonedx' | 'eu-cra' | 'openvex' | 'spdx' | 'spdx3' | 'csaf2'

export function exportSbomArtifact(
  report: SpaReport,
  format: SbomExportFormat,
  vexOverrides: Record<string, string> = {}
): void {
  const comps = report.sbom?.components || []
  const vulns = report.sbom?.vulnerabilities || []
  const now = new Date().toISOString()
  const base = slug(report.project_name)
  if (format === 'spdx') {
    downloadBlob(JSON.stringify(buildSpdxDoc(report, comps, now), null, 2), `${base}.spdx.json`, 'application/json')
    return
  }
  if (format === 'spdx3') {
    downloadBlob(JSON.stringify(buildSpdx3Doc(report, comps, now), null, 2), `${base}.spdx3.jsonld`, 'application/ld+json')
    return
  }
  if (format === 'csaf2') {
    downloadBlob(JSON.stringify(buildCsaf2Doc(report, vulns, now, vexOverrides), null, 2), `${base}.csaf-vex.json`, 'application/json')
    return
  }
  if (format === 'openvex') {
    const validUntil = new Date(Date.now() + 90 * 86400000).toISOString()
    const doc = {
      '@context': 'https://openvex.dev/ns/v0.2.0',
      '@id': `https://repo-guard.local/vex/${base}/${Date.now()}`,
      author: 'repo-guard',
      timestamp: now,
      version: 1,
      statements: vulns.map((v) => buildVexStatement(v, now, validUntil, vexOverrides)),
    }
    downloadBlob(JSON.stringify(doc, null, 2), `${base}.openvex.json`, 'application/json')
    return
  }
  const euCra = format === 'eu-cra'
  downloadBlob(
    JSON.stringify(buildCycloneDxDoc(report, comps, vulns, now, euCra), null, 2),
    `${base}${euCra ? '-eu-cra' : ''}.cdx.json`,
    'application/json'
  )
}
