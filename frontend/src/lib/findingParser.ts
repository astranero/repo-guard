import type { Finding, ParsedFinding, Severity, SpaReport } from '../types'

export const SEVERITY_RANK: Record<Severity, number> = {
  critical: 5,
  high: 4,
  medium: 3,
  low: 2,
  info: 1,
}

export const SECURITY_CATEGORIES = new Set([
  'security',
  'ai_guard',
  'ai_appsec',
  'iac',
  'malware',
  'dependency',
  'supply_chain',
  'license',
])

const CATEGORY_LABELS: Record<string, string> = {
  security: 'Security',
  ai_guard: 'AI & Agent Guard',
  ai_appsec: 'OWASP LLM / Agentic',
  iac: 'IaC & CI/CD',
  malware: 'Package Malware',
  supply_chain: 'Supply Chain',
  dependency: 'Dependency CVE',
  license: 'License Policy',
  architecture_violation: 'Architecture',
  complexity: 'Complexity',
  duplicate_code: 'Duplication',
  similar_code: 'Similar Code',
  dead_code: 'Dead Code',
  docs: 'Documentation',
  structure: 'File Size',
  testing: 'Test Quality',
  maintainability: 'Maintainability',
  coupling: 'Coupling',
  pattern_fragmentation: 'Pattern Drift',
  convention: 'Convention',
  naming: 'Naming',
}

const CATEGORY_DOTS: Record<string, string> = {
  security: 'bg-rose-500',
  ai_guard: 'bg-violet-500',
  ai_appsec: 'bg-fuchsia-500',
  iac: 'bg-cyan-500',
  malware: 'bg-red-600',
  dependency: 'bg-orange-500',
  supply_chain: 'bg-amber-500',
  license: 'bg-amber-400',
  architecture_violation: 'bg-indigo-500',
  complexity: 'bg-indigo-400',
  duplicate_code: 'bg-sky-400',
  similar_code: 'bg-sky-300',
  structure: 'bg-cyan-400',
  coupling: 'bg-teal-400',
  docs: 'bg-zinc-400',
}

export function categoryDotClass(cat: string): string {
  return CATEGORY_DOTS[(cat || '').toLowerCase()] || 'bg-zinc-400'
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

export type ScoreBand = 'none' | 'good' | 'warn' | 'bad'

export function scoreBand(score: number | null | undefined, goodMin = 80, warnMin = 60): ScoreBand {
  if (score == null || Number.isNaN(score)) return 'none'
  if (score >= goodMin) return 'good'
  if (score >= warnMin) return 'warn'
  return 'bad'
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

interface ParsedPartial {
  title: string
  subtitle: string
  fixPill: string | null
  chips: string[]
}

function matchDepFinding(raw: string, f: Finding): ParsedPartial | null {
  const m = raw.match(
    /^Vulnerable dependency\s+(\S+)\s+(\S+)\s+\(([^)]+)\):\s*(\d+)\s+known advisory\(ies\)\s*(?:—|-)\s*([^(]+?)(?:\s*\(fix:\s*upgrade to\s+([^)]+)\))?$/i
  )
  if (!m) return null
  const [, pkg, ver, eco, countStr, idPart, fixVer] = m
  const cnt = Number(countStr)
  const ids = idPart.split(',').map((s) => s.trim()).filter(Boolean).slice(0, 2)
  return {
    title: `${pkg} ${ver} has ${cnt} known ${cnt === 1 ? 'vulnerability' : 'vulnerabilities'}`,
    subtitle: f.remediation && !fixVer ? f.remediation : `Pinned in ${f.file}`,
    fixPill: fixVer ? `Upgrade → ${fixVer.trim()}` : null,
    chips: [eco, ...ids],
  }
}

function matchComplexityFinding(raw: string): ParsedPartial | null {
  const m = raw.match(/^Function\s+'([^']+)'\s+has\s+(cyclomatic|cognitive)\s+complexity\s+(\d+)\s+\(>\s*(\d+)\)/i)
  if (!m) return null
  const [, fnName, kind, actual, limit] = m
  const isCog = kind.toLowerCase() === 'cognitive'
  const label = isCog ? 'Cognitive' : 'Cyclomatic'
  return {
    title: isCog
      ? `Simplify '${fnName}()' nesting (cognitive ${actual}/${limit})`
      : `Reduce '${fnName}()' branching (cyclomatic ${actual}/${limit})`,
    subtitle: `${label} complexity is ${actual} (target ≤ ${limit})`,
    fixPill: null,
    chips: [`${label} ${actual} / ${limit}`],
  }
}

function matchStructureFinding(raw: string, base: string): ParsedPartial | null {
  const paramM = raw.match(/^Function\s+'([^']+)'\s+takes\s+(\d+)\s+params\s+\(>\s*(\d+)\)/i)
  if (paramM) {
    return {
      title: `'${paramM[1]}()' accepts ${paramM[2]} parameters`,
      subtitle: 'Group related arguments into a typed config or options object',
      fixPill: null,
      chips: [`${paramM[2]} params (max ${paramM[3]})`],
    }
  }
  const lenM = raw.match(/^Function\s+'([^']+)'\s+is\s+(\d+)\s+lines\s+\(>\s*(\d+)\)/i)
  if (lenM) {
    return {
      title: `Split long function '${lenM[1]}()'`,
      subtitle: `${lenM[2]} lines long — extract cohesive helper functions (target ≤ ${lenM[3]} lines)`,
      fixPill: null,
      chips: [`${lenM[2]} lines (max ${lenM[3]})`],
    }
  }
  const fileM = raw.match(/^Large file\s+\((\d+)\s+lines\s*>\s*(\d+)\)/i)
  if (!fileM) return null
  return {
    title: `${base} exceeds ${fileM[2]}-line file budget`,
    subtitle: `${fileM[1]} lines — splitting into focused modules improves maintainability & agent accuracy`,
    fixPill: null,
    chips: [`${fileM[1]} lines`],
  }
}

export function parseFinding(f: Finding): ParsedFinding {
  const raw = (f.message || '').trim()
  const { base, dir } = splitPath(f.file)
  const location = f.line > 0 ? `${f.file}:${f.line}` : f.file
  const categoryLabel = humanCategory(f.category)

  const matched =
    matchDepFinding(raw, f) ||
    matchComplexityFinding(raw) ||
    matchStructureFinding(raw, base) || {
      title: raw.replace(/\s*\[CWE-\d+\]\s*/gi, ' ').trim() || 'Code quality finding',
      subtitle: f.remediation || '',
      fixPill: null,
      chips: [],
    }

  return { ...matched, categoryLabel, fileBase: base, fileDir: dir, location }
}
