import type { EditorScheme, Finding, GitDiffScope, Severity, SpaReport } from '../types'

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

interface ControlSpec {
  id: string
  title: string
  description: string
  category: string
  skipped?: boolean
  pred: (f: Finding) => boolean
}

const isInjectionFinding = (f: Finding) =>
  ['CWE-78', 'CWE-89', 'CWE-94', 'CWE-95', 'CWE-79', 'CWE-22', 'CWE-918'].includes(f.cwe || '') && f.category === 'security'
const isSecretFinding = (f: Finding) => ['CWE-798', 'CWE-321'].includes(f.cwe || '') && f.category === 'security'
const isCryptoFinding = (f: Finding) => ['CWE-502', 'CWE-295', 'CWE-328', 'CWE-347', 'CWE-611'].includes(f.cwe || '')
const isUnicodeFinding = (f: Finding) => (f.rule_id || '').includes('unicode') || (f.rule_id || '').includes('bidi')
const isMcpFinding = (f: Finding) =>
  f.category === 'ai_appsec' || ['rules-', 'html-directive', '/mcp/', '/agent/', 'binary-planting'].some((t) => (f.rule_id || '').includes(t))
const isCiOrIacFinding = (f: Finding) =>
  f.category === 'iac' || (f.rule_id || '').startsWith('repo-guard/ci/') || (f.rule_id || '').startsWith('repo-guard/iac/')
const isMalwareFinding = (f: Finding) => f.category === 'malware'
const isSupplyChainFinding = (f: Finding) => ['supply_chain', 'license'].includes(f.category) && !isCiOrIacFinding(f)
const isDepFinding = (f: Finding) => f.category === 'dependency'

function buildControlSpecs(report: SpaReport): ControlSpec[] {
  const scaSkipped = Boolean(report.metadata?.sca_skipped)
  const aiEnabled = report.ai_guard?.enabled !== false
  const pkgCount = report.sbom?.components?.length || 0
  const malCount = report.sbom?.malware?.packages_scanned || 0
  return [
    { id: 'injection', title: 'Polyglot Taint & Injection', description: 'Stack-graph SQLi, CMDi, SSRF, XSS & Path traversal', category: 'security', pred: isInjectionFinding },
    { id: 'secrets', title: 'Secrets & Credentials', description: 'BPE token-efficiency & live provider patterns', category: 'security', pred: isSecretFinding },
    { id: 'crypto', title: 'Deserialization & Crypto', description: 'Pickle/YAML, TLS verification, JWT, weak hashes', category: 'security', pred: isCryptoFinding },
    { id: 'unicode', title: 'Hidden Unicode & Trojan Source', description: 'Invisible prompt smuggling tags & bidi overrides', category: 'ai_guard', skipped: !aiEnabled, pred: isUnicodeFinding },
    { id: 'mcp', title: 'OWASP LLM, Agentic & MCP Trust', description: 'LLM01–10, ASI01–10, hooks, binary planting & rug-pull pins', category: 'ai_appsec', skipped: !aiEnabled, pred: isMcpFinding },
    { id: 'ci', title: 'Daemonless IaC & CI/CD Safety', description: 'GitHub Actions, Terraform, K8s/Helm & Dockerfile hardening', category: 'iac', pred: isCiOrIacFinding },
    { id: 'malware', title: 'Package Malware & Binary Drops', description: `${malCount} installed dep(s) + OSV MAL-* 3-signal behavioral scan`, category: 'malware', pred: isMalwareFinding },
    { id: 'supply', title: 'Supply-Chain, Lockfiles & Licenses', description: 'Pinning, slopsquatting, CRA/BSI & transitive copyleft DAG', category: 'supply_chain', pred: isSupplyChainFinding },
    { id: 'cves', title: 'Known Package CVEs', description: `${pkgCount} packages checked via OSV, KEV, EPSS & transitive reachability`, category: 'dependency', skipped: scaSkipped, pred: isDepFinding },
  ]
}

function evaluateControl(spec: ControlSpec, findings: Finding[]): ControlStatus {
  const hits = findings.filter(spec.pred)
  const highs = hits.filter((h) => h.severity === 'critical' || h.severity === 'high').length
  if (spec.skipped) {
    return { ...spec, status: 'skipped', count: 0, highCount: 0, statusLabel: 'Skipped' }
  }
  if (highs > 0) {
    return { ...spec, status: 'fail', count: hits.length, highCount: highs, statusLabel: `${highs} Blocker${highs === 1 ? '' : 's'}` }
  }
  if (hits.length > 0) {
    return { ...spec, status: 'warn', count: hits.length, highCount: 0, statusLabel: `${hits.length} Warning${hits.length === 1 ? '' : 's'}` }
  }
  return { ...spec, status: 'pass', count: 0, highCount: 0, statusLabel: 'Passed' }
}

export function computeControls(report: SpaReport): ControlStatus[] {
  const findings = report.findings || []
  return buildControlSpecs(report).map((spec) => evaluateControl(spec, findings))
}

export interface FileHotspot {
  file: string
  risk: number
  total: number
  critical: number
  high: number
  medium: number
  low: number
  info: number
  commits: number
  categories: string[]
}

const RISK_PTS: Record<Severity, number> = { critical: 20, high: 10, medium: 4, low: 1, info: 0 }

function makeEmptyHotspot(file: string, commits: number): FileHotspot {
  return { file, risk: 0, total: 0, critical: 0, high: 0, medium: 0, low: 0, info: 0, commits, categories: [] }
}

export function computeFileHotspots(report: SpaReport): FileHotspot[] {
  const churnMap = new Map((report.forensics?.hotspots || []).map((h) => [h.file, h.commits || 0]))
  const map = new Map<string, FileHotspot>()
  for (const f of report.findings || []) {
    const fp = (f.file || '.').replace(/\\/g, '/')
    const cur = map.get(fp) || makeEmptyHotspot(fp, churnMap.get(fp) || 0)
    cur.total += 1
    cur.risk += RISK_PTS[f.severity] ?? 1
    cur[f.severity] += 1
    if (!cur.categories.includes(f.category)) cur.categories.push(f.category)
    map.set(fp, cur)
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

function classifyToken(tok: string, nextChar: string | undefined): SyntaxToken['kind'] {
  if (tok.startsWith('#') || tok.startsWith('//')) return 'comment'
  if (tok.startsWith('"') || tok.startsWith("'")) return 'string'
  if (/^\d/.test(tok)) return 'number'
  if (KEYWORDS.has(tok)) return 'keyword'
  return nextChar === '(' ? 'fn' : 'plain'
}

export function tokenizeCodeLine(line: string): SyntaxToken[] {
  const tokens: SyntaxToken[] = []
  let last = 0
  let match: RegExpExecArray | null
  TOKEN_RE.lastIndex = 0
  while ((match = TOKEN_RE.exec(line)) !== null) {
    if (match.index > last) tokens.push({ text: line.slice(last, match.index), kind: 'plain' })
    const tok = match[0]
    tokens.push({ text: tok, kind: classifyToken(tok, line[match.index + tok.length]) })
    last = match.index + tok.length
  }
  if (last < line.length) tokens.push({ text: line.slice(last), kind: 'plain' })
  return tokens
}

export function buildEditorUrl(scheme: EditorScheme, projectPath: string, relFile: string, line: number): string {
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
