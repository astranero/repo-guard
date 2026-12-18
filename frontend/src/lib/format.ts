import type { EditorScheme, Finding, GitDiffScope, ParsedFinding, Severity, SpaReport } from '../types'

export const SEVERITY_RANK: Record<Severity, number> = {
  high: 4,
  medium: 3,
  low: 2,
  info: 1,
}

export const SECURITY_CATEGORIES = new Set([
  'security',
  'ai_guard',
  'dependency',
  'supply_chain',
  'license',
])

const CATEGORY_LABELS: Record<string, string> = {
  security: 'Security',
  ai_guard: 'AI & Agent Guard',
  supply_chain: 'Supply Chain',
  dependency: 'Dependency CVE',
  license: 'License Policy',
  complexity: 'Complexity',
  duplicate_code: 'Duplication',
  similar_code: 'Similar Code',
  dead_code: 'Dead Code',
  docs: 'Documentation',
  structure: 'File Size',
  testing: 'Test Quality',
  maintainability: 'Maintainability',
}

export function humanCategory(cat: string): string {
  const key = (cat || 'general').toLowerCase()
  return CATEGORY_LABELS[key] || key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function splitPath(path: string): { base: string; dir: string } {
  const clean = (path || '.').replace(/\\/g, '/')
  const idx = clean.lastIndexOf('/')
  if (idx === -1) return { base: clean, dir: '' }
  return { base: clean.slice(idx + 1) || clean, dir: clean.slice(0, idx) }
}

export function scoreGrade(score: number | null | undefined): string {
  if (score == null || Number.isNaN(score)) return '—'
  if (score >= 95) return 'A+'
  if (score >= 90) return 'A'
  if (score >= 85) return 'B+'
  if (score >= 80) return 'B'
  if (score >= 70) return 'C'
  if (score >= 55) return 'D'
  return 'F'
}

export function overallScore(report: SpaReport): number {
  const parts: Array<[number | null | undefined, number]> = [
    [report.scores.quality, 0.35],
    [report.scores.security, 0.35],
    [report.scores.drift, 0.15],
    [report.scores.sbom, 0.15],
  ]
  let weighted = 0
  let totalW = 0
  for (const [val, w] of parts) {
    if (typeof val === 'number' && !Number.isNaN(val)) {
      weighted += val * w
      totalW += w
    }
  }
  return totalW > 0 ? Math.round(weighted / totalW) : 100
}

/**
 * Transform raw CLI finding messages into crisp, scannable, non-repetitive UI primitives.
 */
export function parseFinding(f: Finding): ParsedFinding {
  const raw = (f.message || '').trim()
  const { base, dir } = splitPath(f.file)
  const location = f.line > 0 ? `${f.file}:${f.line}` : f.file
  const categoryLabel = humanCategory(f.category)
  const chips: string[] = []

  // 1. Dependency CVE pattern:
  // "Vulnerable dependency certifi 2026.1.4 (PyPI): 2 known advisory(ies) — CVE-2026-144304, GHSA-... (fix: upgrade to 2026.10.18)"
  const depMatch = raw.match(
    /^Vulnerable dependency\s+(\S+)\s+(\S+)\s+\(([^)]+)\):\s*(\d+)\s+known advisory\(ies\)\s*(?:—|-)\s*([^(]+?)(?:\s*\(fix:\s*upgrade to\s+([^)]+)\))?$/i
  )
  if (depMatch) {
    const [, pkg, ver, eco, countStr, idPart, fixVer] = depMatch
    const cnt = Number(countStr)
    const ids = idPart
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 2)
    chips.push(eco, ...ids)
    return {
      title: `${pkg} ${ver} has ${cnt} known ${cnt === 1 ? 'vulnerability' : 'vulnerabilities'}`,
      subtitle: f.remediation && !fixVer ? f.remediation : `Pinned in ${f.file}`,
      fixPill: fixVer ? `Upgrade → ${fixVer.trim()}` : null,
      chips,
      categoryLabel,
      fileBase: base,
      fileDir: dir,
      location,
    }
  }

  // 2. Complexity: cyclomatic / cognitive
  const compMatch = raw.match(
    /^Function\s+'([^']+)'\s+has\s+(cyclomatic|cognitive)\s+complexity\s+(\d+)\s+\(>\s*(\d+)\)/i
  )
  if (compMatch) {
    const [, fnName, kind, actual, limit] = compMatch
    const isCog = kind.toLowerCase() === 'cognitive'
    chips.push(`${isCog ? 'Cognitive' : 'Cyclomatic'} ${actual} / ${limit}`)
    return {
      title: isCog
        ? `Simplify '${fnName}()' nesting (cognitive ${actual}/${limit})`
        : `Reduce '${fnName}()' branching (cyclomatic ${actual}/${limit})`,
      subtitle: `${isCog ? 'Cognitive' : 'Cyclomatic'} complexity is ${actual} (target ≤ ${limit})`,
      fixPill: null,
      chips,
      categoryLabel,
      fileBase: base,
      fileDir: dir,
      location,
    }
  }

  // 3. Function too many params
  const paramMatch = raw.match(/^Function\s+'([^']+)'\s+takes\s+(\d+)\s+params\s+\(>\s*(\d+)\)/i)
  if (paramMatch) {
    const [, fnName, actual, limit] = paramMatch
    chips.push(`${actual} params (max ${limit})`)
    return {
      title: `'${fnName}()' accepts ${actual} parameters`,
      subtitle: 'Group related arguments into a typed config or options object',
      fixPill: null,
      chips,
      categoryLabel,
      fileBase: base,
      fileDir: dir,
      location,
    }
  }

  // 4. Function too long
  const lenMatch = raw.match(/^Function\s+'([^']+)'\s+is\s+(\d+)\s+lines\s+\(>\s*(\d+)\)/i)
  if (lenMatch) {
    const [, fnName, actual, limit] = lenMatch
    chips.push(`${actual} lines (max ${limit})`)
    return {
      title: `Split long function '${fnName}()'`,
      subtitle: `${actual} lines long — extract cohesive helper functions (target ≤ ${limit} lines)`,
      fixPill: null,
      chips,
      categoryLabel,
      fileBase: base,
      fileDir: dir,
      location,
    }
  }

  // 5. Large file
  const fileMatch = raw.match(/^Large file\s+\((\d+)\s+lines\s*>\s*(\d+)\)/i)
  if (fileMatch) {
    const [, actual, limit] = fileMatch
    chips.push(`${actual} lines`)
    return {
      title: `${base} exceeds ${limit}-line file budget`,
      subtitle: `${actual} lines — splitting into focused modules improves maintainability & agent accuracy`,
      fixPill: null,
      chips,
      categoryLabel,
      fileBase: base,
      fileDir: dir,
      location,
    }
  }

  // Default: strip trailing [CWE-xxx] since CWE is shown as a crisp dedicated badge
  const cleanTitle = raw.replace(/\s*\[CWE-\d+\]\s*/gi, ' ').trim()
  return {
    title: cleanTitle || 'Code quality finding',
    subtitle: f.remediation || '',
    fixPill: null,
    chips,
    categoryLabel,
    fileBase: base,
    fileDir: dir,
    location,
  }
}

export interface ControlStatus {
  id: string
  title: string
  description: string
  category: string
  status: 'pass' | 'warn' | 'fail' | 'skipped'
  count: number
  highCount: number
  statusLabel: string
}

export function computeControls(report: SpaReport): ControlStatus[] {
  const findings = report.findings || []
  const scaSkipped = Boolean(report.metadata?.sca_skipped)
  const aiEnabled = report.ai_guard?.enabled !== false

  const specs: Array<{
    id: string
    title: string
    description: string
    category: string
    skipped?: boolean
    pred: (f: Finding) => boolean
  }> = [
    {
      id: 'injection',
      title: 'Injection & Code Safety',
      description: 'SQL, OS command, eval/exec, and XSS sinks',
      category: 'security',
      pred: (f) => ['CWE-78', 'CWE-89', 'CWE-94', 'CWE-95', 'CWE-79'].includes(f.cwe || ''),
    },
    {
      id: 'secrets',
      title: 'Secrets & Credentials',
      description: 'BPE token-efficiency & live provider patterns',
      category: 'security',
      pred: (f) => ['CWE-798', 'CWE-321'].includes(f.cwe || ''),
    },
    {
      id: 'crypto',
      title: 'Deserialization & Crypto',
      description: 'Pickle/YAML, TLS verification, JWT, weak hashes',
      category: 'security',
      pred: (f) => ['CWE-502', 'CWE-295', 'CWE-328', 'CWE-347', 'CWE-611'].includes(f.cwe || ''),
    },
    {
      id: 'unicode',
      title: 'Hidden Unicode & Trojan Source',
      description: 'Invisible prompt smuggling tags & bidi overrides',
      category: 'ai_guard',
      skipped: !aiEnabled,
      pred: (f) => (f.rule_id || '').includes('unicode') || (f.rule_id || '').includes('bidi'),
    },
    {
      id: 'mcp',
      title: 'AI Rules & MCP Integrity',
      description: 'OWASP Agentic ASI01–10, hooks & rug-pull pins',
      category: 'ai_guard',
      skipped: !aiEnabled,
      pred: (f) => ['rules-', 'html-directive', '/mcp/', '/agent/'].some((t) => (f.rule_id || '').includes(t)),
    },
    {
      id: 'ci',
      title: 'CI/CD & Container Safety',
      description: 'GitHub Actions & Dockerfile hardening',
      category: 'supply_chain',
      skipped: !aiEnabled,
      pred: (f) => (f.rule_id || '').startsWith('repo-guard/ci/') || (f.rule_id || '').startsWith('repo-guard/iac/'),
    },
    {
      id: 'supply',
      title: 'Supply-Chain & Lockfiles',
      description: 'Lockfile pinning, slopsquatting & license policy',
      category: 'supply_chain',
      pred: (f) =>
        ['supply_chain', 'license'].includes(f.category) &&
        !(f.rule_id || '').startsWith('repo-guard/ci/') &&
        !(f.rule_id || '').startsWith('repo-guard/iac/'),
    },
    {
      id: 'cves',
      title: 'Known Package CVEs',
      description: `${report.sbom?.components?.length || 0} packages checked via OSV, KEV & EPSS`,
      category: 'dependency',
      skipped: scaSkipped,
      pred: (f) => f.category === 'dependency',
    },
  ]

  return specs.map((s) => {
    const hits = findings.filter(s.pred)
    const highs = hits.filter((h) => h.severity === 'high').length
    const status: ControlStatus['status'] = s.skipped
      ? 'skipped'
      : highs > 0
      ? 'fail'
      : hits.length > 0
      ? 'warn'
      : 'pass'
    const statusLabel = s.skipped
      ? 'Skipped'
      : highs > 0
      ? `${highs} Blocker${highs === 1 ? '' : 's'}`
      : hits.length > 0
      ? `${hits.length} Warning${hits.length === 1 ? '' : 's'}`
      : 'Passed'
    return {
      id: s.id,
      title: s.title,
      description: s.description,
      category: s.category,
      status,
      count: hits.length,
      highCount: highs,
      statusLabel,
    }
  })
}

export interface FileHotspot {
  file: string
  risk: number
  total: number
  high: number
  medium: number
  low: number
  info: number
  commits: number
  categories: string[]
}

const RISK_PTS: Record<Severity, number> = { high: 10, medium: 4, low: 1, info: 0 }

export function computeFileHotspots(report: SpaReport): FileHotspot[] {
  const churnMap = new Map<string, number>()
  for (const h of report.forensics?.hotspots || []) {
    churnMap.set(h.file, h.commits || 0)
  }
  const map = new Map<string, FileHotspot>()
  for (const f of report.findings || []) {
    const fp = (f.file || '.').replace(/\\/g, '/')
    let cur = map.get(fp)
    if (!cur) {
      cur = {
        file: fp,
        risk: 0,
        total: 0,
        high: 0,
        medium: 0,
        low: 0,
        info: 0,
        commits: churnMap.get(fp) || 0,
        categories: [],
      }
      map.set(fp, cur)
    }
    cur.total += 1
    cur.risk += RISK_PTS[f.severity] ?? 1
    cur[f.severity] += 1
    if (!cur.categories.includes(f.category)) cur.categories.push(f.category)
  }
  return Array.from(map.values()).sort(
    (a, b) => b.risk - a.risk || b.high - a.high || b.total - a.total || a.file.localeCompare(b.file)
  )
}

export function plainReachability(label?: string): { text: string; level: 'hot' | 'cool' | 'warn' } {
  const raw = label || 'Potentially Reachable'
  const map: Record<string, { text: string; level: 'hot' | 'cool' | 'warn' }> = {
    'Reachable Function': { text: 'Called in code', level: 'hot' },
    'Reachable Dependency': { text: 'Imported directly', level: 'hot' },
    'Reachable by Inclusion': { text: 'Loaded at install', level: 'hot' },
    'Unreachable Dependency': { text: 'Transitive only', level: 'cool' },
    'Test/Dev-Only': { text: 'Dev/test only', level: 'cool' },
    Direct: { text: 'Direct', level: 'hot' },
    Transitive: { text: 'Transitive', level: 'cool' },
  }
  return map[raw] || { text: 'Needs review', level: 'warn' }
}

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

export function buildAiFixPlan(report: SpaReport): string {
  const all = [...(report.findings || [])].sort((a, b) => {
    const sevDiff = (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0)
    if (sevDiff !== 0) return sevDiff
    const fileDiff = (a.file || '').localeCompare(b.file || '')
    if (fileDiff !== 0) return fileDiff
    return (a.line || 0) - (b.line || 0)
  })

  const sevCounts = { high: 0, medium: 0, low: 0, info: 0 }
  const files = new Set<string>()
  for (const f of all) {
    const k = (f.severity || 'low').toLowerCase() as keyof typeof sevCounts
    if (k in sevCounts) sevCounts[k] += 1
    if (f.file) files.add(f.file)
  }

  const lines = all.map((f, idx) => {
    const loc = f.line > 0 ? `${f.file}:${f.line}` : f.file || '(project)'
    const tags = [f.category, f.cwe, f.owasp, f.rule_id].filter(Boolean).join(' / ')
    const fixLine = f.remediation ? `\n   Fix: ${f.remediation}` : ''
    return `${idx + 1}. [${f.severity.toUpperCase()}] \`${loc}\` (${tags}) — ${f.message}${fixLine}`
  })

  const scoreParts = [
    report.scores?.quality != null ? `Quality ${Math.round(report.scores.quality)}` : '',
    report.scores?.security != null ? `Security ${Math.round(report.scores.security)}` : '',
    report.scores?.drift != null ? `Architecture ${Math.round(report.scores.drift)}` : '',
    report.scores?.sbom != null ? `Supply Chain ${Math.round(report.scores.sbom)}` : '',
  ].filter(Boolean)

  const header = [
    `# repo-guard Complete Fix Plan — ${report.project_name}`,
    `- Project Path: \`${report.project_path}\``,
    `- Scores: ${scoreParts.join(' · ') || 'N/A'} | Release Gate: ${report.passed ? 'PASSED' : 'BLOCKED'}`,
    `- Total Issues: ${all.length} across ${files.size} file(s) (${sevCounts.high} high, ${sevCounts.medium} medium, ${sevCounts.low} low, ${sevCounts.info} info)`,
    '',
    'Instructions: Resolve every issue below in priority order (HIGH blockers first, then MEDIUM, LOW, INFO). Keep behavior safe, preserve existing tests, add regression tests for security/bug fixes, and re-run `repo-guard check` to verify.',
  ]

  const sections: string[] = [
    header.join('\n'),
    all.length ? `## All Project Issues (${all.length})\n\n${lines.join('\n')}` : '## All Project Issues (0)\n\nNo active code findings.',
  ]

  // Append any SBOM vulnerabilities not already represented as dependency findings
  const findingText = all.map((f) => `${f.message} ${f.file}`).join('\n').toLowerCase()
  const extraVulns = (report.sbom?.vulnerabilities || []).filter((v) => {
    const id = ((v.aliases && v.aliases[0]) || (v.ids && v.ids[0]) || '').toLowerCase()
    return id && !findingText.includes(id)
  })
  if (extraVulns.length > 0) {
    const vulnLines = extraVulns.map((v, idx) => {
      const id = (v.aliases && v.aliases[0]) || (v.ids && v.ids[0]) || 'ADVISORY'
      const fix = v.fixed_version ? `Upgrade to ${v.fixed_version}` : 'Review advisory and upgrade/mitigate'
      return `${idx + 1}. [${(v.severity || 'medium').toUpperCase()}] \`${v.name}@${v.version}\` (${v.ecosystem} · ${id}${v.kev ? ' · CISA KEV' : ''}) — ${v.summary || id}\n   Fix: ${fix}`
    })
    sections.push(`## Additional Dependency Advisories (${extraVulns.length})\n\n${vulnLines.join('\n')}`)
  }

  return sections.join('\n\n')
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
    [f.severity, f.category, f.cwe || '', f.owasp || '', f.file, f.line, f.message, f.remediation || '']
      .map(esc)
      .join(',')
  )
  downloadBlob([header, ...rows].join('\n'), `${slug(report.project_name)}-findings.csv`, 'text/csv;charset=utf-8')
}

export function exportSbomArtifact(
  report: SpaReport,
  format: 'cyclonedx' | 'eu-cra' | 'openvex' | 'spdx',
  vexOverrides: Record<string, string> = {}
): void {
  const sbom = report.sbom || {}
  const comps = sbom.components || []
  const vulns = sbom.vulnerabilities || []
  const now = new Date().toISOString()

  if (format === 'spdx') {
    const spdx = {
      spdxVersion: 'SPDX-2.3',
      dataLicense: 'CC0-1.0',
      SPDXID: 'SPDXRef-DOCUMENT',
      name: `${sbom.project_name || report.project_name}-sbom`,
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
    downloadBlob(JSON.stringify(spdx, null, 2), `${slug(report.project_name)}.spdx.json`, 'application/json')
    return
  }

  if (format === 'openvex') {
    const validUntil = new Date(Date.now() + 90 * 86400000).toISOString()
    const vex = {
      '@context': 'https://openvex.dev/ns/v0.2.0',
      '@id': `https://repo-guard.local/vex/${slug(report.project_name)}/${Date.now()}`,
      author: 'repo-guard',
      timestamp: now,
      version: 1,
      statements: vulns.map((v) => {
        const cid = v.aliases?.[0] || v.ids?.[0] || 'UNKNOWN'
        const status =
          vexOverrides[cid] ||
          ((v.reachability === 'Unreachable Dependency' || v.reachability === 'Test/Dev-Only') && !v.kev
            ? 'not_affected'
            : 'affected')
        const stmt: Record<string, unknown> = {
          vulnerability: { name: cid },
          products: [{ '@id': v.purl || v.name }],
          status,
          timestamp: now,
          x_repo_guard_horizon: {
            valid_until: validUntil,
            reachability: v.reachability || 'Potentially Reachable',
            kev_at_triage: Boolean(v.kev),
          },
        }
        if (status === 'not_affected') {
          stmt.justification = 'vulnerable_code_not_in_execute_path'
          stmt.impact_statement = 'Triaged as unreachable in repo-guard workbench.'
        } else if (status === 'affected') {
          stmt.action_statement = v.fixed_version ? `Upgrade ${v.name} to ${v.fixed_version}` : `Review advisory ${cid}`
        }
        return stmt
      }),
    }
    downloadBlob(JSON.stringify(vex, null, 2), `${slug(report.project_name)}.openvex.json`, 'application/json')
    return
  }

  const euCra = format === 'eu-cra'
  const cdx: Record<string, unknown> = {
    $schema: 'http://cyclonedx.org/schema/bom-1.6.schema.json',
    bomFormat: 'CycloneDX',
    specVersion: '1.6',
    version: 1,
    metadata: {
      timestamp: now,
      tools: { components: [{ type: 'application', name: 'repo-guard', version: report.tool_version }] },
      component: {
        type: 'application',
        name: sbom.project_name || report.project_name,
        version: sbom.project_version || '0.0.0',
      },
    },
    components: comps.map((c) => {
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
    }),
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
  downloadBlob(
    JSON.stringify(cdx, null, 2),
    `${slug(report.project_name)}${euCra ? '-eu-cra' : ''}.cdx.json`,
    'application/json'
  )
}

export interface SyntaxToken {
  text: string
  kind: 'plain' | 'keyword' | 'string' | 'comment' | 'number' | 'fn'
}

const KEYWORDS = new Set([
  'def', 'class', 'return', 'import', 'from', 'as', 'if', 'elif', 'else', 'for', 'while', 'try',
  'except', 'finally', 'with', 'async', 'await', 'pass', 'raise', 'yield', 'lambda', 'None',
  'True', 'False', 'and', 'or', 'not', 'in', 'is', 'const', 'let', 'var', 'function', 'export',
  'default', 'interface', 'type', 'struct', 'fn', 'pub', 'use', 'match', 'package', 'func',
])

const TOKEN_RE = /(#.*$|\/\/.*$|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g

export function tokenizeCodeLine(line: string): SyntaxToken[] {
  const tokens: SyntaxToken[] = []
  let last = 0
  let match: RegExpExecArray | null
  TOKEN_RE.lastIndex = 0
  while ((match = TOKEN_RE.exec(line)) !== null) {
    if (match.index > last) {
      tokens.push({ text: line.slice(last, match.index), kind: 'plain' })
    }
    const tok = match[0]
    if (tok.startsWith('#') || tok.startsWith('//')) {
      tokens.push({ text: tok, kind: 'comment' })
    } else if (tok.startsWith('"') || tok.startsWith("'")) {
      tokens.push({ text: tok, kind: 'string' })
    } else if (/^\d/.test(tok)) {
      tokens.push({ text: tok, kind: 'number' })
    } else if (KEYWORDS.has(tok)) {
      tokens.push({ text: tok, kind: 'keyword' })
    } else if (line[match.index + tok.length] === '(') {
      tokens.push({ text: tok, kind: 'fn' })
    } else {
      tokens.push({ text: tok, kind: 'plain' })
    }
    last = match.index + tok.length
  }
  if (last < line.length) {
    tokens.push({ text: line.slice(last), kind: 'plain' })
  }
  return tokens
}

export function buildEditorUrl(
  scheme: EditorScheme,
  projectPath: string,
  relFile: string,
  line: number
): string {
  const cleanRoot = (projectPath || '').replace(/\/+$/, '')
  const cleanRel = (relFile || '').replace(/^\/+/, '')
  const abs = cleanRoot ? `${cleanRoot}/${cleanRel}` : cleanRel
  const ln = Math.max(1, line || 1)
  if (scheme === 'pycharm' || scheme === 'webstorm') {
    return `${scheme}://open?file=${encodeURIComponent(abs)}&line=${ln}&column=1`
  }
  return `${scheme}://file/${encodeURI(abs)}:${ln}:1`
}

export function isFindingInGitDiff(f: Finding, diff?: GitDiffScope | null): boolean {
  if (!diff?.available || !diff.changed_files) return true
  const fp = (f.file || '').replace(/\\/g, '/')
  const ranges = diff.changed_files[fp]
  if (!ranges) return false
  if (!f.line || f.line <= 0 || ranges.length === 0) return true
  return ranges.some(([start, end]) => f.line >= start - 2 && f.line <= end + 2)
}

