import type { DoraFlowMetrics, ValueStreamReport } from './valueStreamTypes'
export type {
  AiVsHumanFlow,
  BottleneckItem,
  CapabilityItem,
  DoraFlowMetrics,
  FrictionSummary,
  TabId,
  TestIntegritySummary,
  ValueStreamCapabilities,
  ValueStreamReport,
} from './valueStreamTypes'

export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info'

export type ScopeMode = 'branch' | 'full'

export type ShortcutMode = 'enabled' | 'alt' | 'off'

export type EditorScheme = 'vscode' | 'cursor' | 'zed' | 'windsurf' | 'pycharm' | 'webstorm'

export interface CodeLine {
  line: number
  text: string
  focus?: boolean
}

export interface Finding {
  fingerprint?: string
  severity: Severity
  category: string
  file: string
  line: number
  message: string
  cwe?: string
  owasp?: string
  rule_id?: string
  remediation?: string
  confidence?: number
  snippet?: CodeLine[]
  related_locations?: Array<{ file: string; line: number; message?: string }>
}

export interface Scores {
  quality?: number | null
  security?: number | null
  drift?: number | null
  structure?: number | null
  sbom?: number | null
  architecture?: number | null
  flow?: number | null
}

export interface GateInfo {
  passed: boolean
  threshold: number
  reasons: string[]
}

export interface TechDebt {
  ratio_percent?: number
  rating?: string
  remediation_minutes?: number
}

export interface Metrics {
  files?: number
  code_lines?: number
  maintainability_index?: number
  mi_band?: string
  worst_file?: string
  worst_file_mi?: number
  technical_debt?: TechDebt
}

export interface SbomHash {
  alg: string
  content: string
}

export interface SbomComponent {
  ecosystem: string
  name: string
  version: string
  purl: string
  manifest: string
  direct?: boolean
  dev?: boolean
  reachability?: string
  licenses?: string[]
  hashes?: SbomHash[]
}

export interface SsvcInfo {
  tier?: string
  decision?: string
  tone?: string
}

export interface SbomVuln {
  ecosystem: string
  name: string
  version: string
  purl?: string
  severity: Severity
  ids?: string[]
  aliases?: string[]
  summary?: string
  fixed_version?: string
  cvss_score?: number | null
  epss?: number | null
  kev?: boolean
  reachability?: string
  ssvc?: SsvcInfo
  transitive_tier?: string
  transitive_reachable?: boolean
  hop_chains?: string[]
  dynamic_blocker_count?: number
  auto_vex_not_affected?: boolean
  native_hits?: Array<Record<string, unknown>>
}

export interface TransitiveSummary {
  total_vulns?: number
  reachable_vulns?: number
  auto_vex_eligible?: number
  dag_package_count?: number
  test_files_excluded?: number
  native_binaries_scanned?: number
  native_hits_count?: number
}

export interface MalwareSummary {
  packages_scanned?: number
  scanned_roots_count?: number
  findings_count?: number
  max_score?: number
}

export interface ComplianceFrameworkVerdict {
  passed?: boolean
  framework?: string
  missing_fields?: string[]
  failed_checks?: string[]
  gaps?: string[]
  missing?: string[]
  warnings?: string[]
  checks?: Record<string, boolean>
}

export interface LicensePolicySummary {
  passed?: boolean
  project_license?: string | null
  denied_count?: number
  review_count?: number
  copyleft_conflict_count?: number
  denied?: Array<Record<string, unknown>>
  copyleft_conflicts?: Array<Record<string, unknown>>
}

export interface ComplianceV4Summary {
  eu_cra_floor?: ComplianceFrameworkVerdict
  bsi_tr_03183_2_v21?: ComplianceFrameworkVerdict
  cisa_2026_minimum_elements?: ComplianceFrameworkVerdict
  license_policy?: LicensePolicySummary
}

export interface SbomQuality {
  score?: number
  grade?: string
  total_components?: number
  hashed_components?: number
  breakdown?: Record<string, number>
}

export interface SbomSummary {
  project_name?: string
  project_version?: string
  manifests?: string[]
  ecosystems?: Record<string, number>
  components?: SbomComponent[]
  vulnerabilities?: SbomVuln[]
  phantom_imports?: string[]
  quality?: SbomQuality
  transitive_summary?: TransitiveSummary
  malware?: MalwareSummary
  compliance_v4?: ComplianceV4Summary
}

export interface BoundaryWarning {
  file: string
  line: number
  kind: string
  symbol: string
  detail: string
}

export interface TaintSummaryMeta {
  engine?: string
  files_scanned: number
  functions_summarized: number
  cross_file_count: number
  languages?: string[]
  boundary_honesty: {
    static_coverage_pct: number
    call_resolution_pct?: number
    resolved_calls_count?: number
    unresolved_calls_count?: number
    total_calls_count?: number
    files_with_boundaries?: number
    total_warnings: number
    by_kind: Record<string, number>
    warnings: BoundaryWarning[]
  }
}

export interface V4EngineMeta {
  iac_findings?: number
  ai_appsec_findings?: number
  binary_planting_findings?: number
  polyglot_taint_findings?: number
  malware_findings?: number
  arch_findings?: number
  arch_score?: number
}

export interface BridgeReceipt {
  tool: string
  domain: string
  available: boolean
  version?: string
  used: boolean
  mode: 'oss' | 'fallback' | 'skipped' | string
  findings_count?: number
  elapsed_ms?: number
  error?: string
}

export interface BridgesSummary {
  mode?: string
  active_oss?: string[]
  missing_strict?: string[]
  receipts?: BridgeReceipt[]
}

export interface AiGuardMeta {
  enabled?: boolean
  ai_rule_files_checked?: number
  mcp_servers_checked?: number
  agent_hooks_checked?: number
  unicode_files_checked?: number
  taint?: TaintSummaryMeta
  v4?: V4EngineMeta
  bridges?: BridgesSummary
}

export interface ArchClassMetric {
  file: string
  class: string
  line: number
  lines: number
  methods: number
  lcom4: number
  is_god_class: boolean
}

export interface ArchModuleMetric {
  file: string
  ca: number
  ce: number
  instability: number
  abstractness: number
  distance: number
  zone: string
}

export interface ArchHiddenCoupling {
  file_a: string
  file_b: string
  shared_commits: number
  coupling_pct: number
  different_directories: boolean
}

export interface ArchShallowModule {
  file: string
  shallow_wrappers: number
  total_functions: number
  ratio: number
}

export interface ArchHealthReport {
  score?: number
  modularity_q?: number
  boundary_leakage_ratio?: number
  communities_count?: number
  summary?: {
    architecture_health_score?: number
    total_findings?: number
    high_findings?: number
    medium_findings?: number
    low_findings?: number
    modules_analyzed?: number
    classes_analyzed?: number
    communities_detected?: number
    modularity_q?: number
    boundary_leakage_ratio?: number
    hidden_coupling_pairs?: number
    shallow_modules?: number
  }
  top_classes?: ArchClassMetric[]
  top_modules?: ArchModuleMetric[]
  hidden_coupling?: ArchHiddenCoupling[]
  shallow_modules?: ArchShallowModule[]
}

export interface TestProofResult {
  ok: boolean
  status: 'passed' | 'failed' | 'skipped' | 'timeout'
  passed: boolean
  command: string
  duration_ms: number
  output_tail: string
  auto_reverted?: boolean
}

export interface ForensicHotspot {
  file: string
  loc: number
  commits: number
  hotspot_risk: number
}

export interface ChangeCoupling {
  file_a: string
  file_b: string
  shared_commits: number
  coupling_pct: number
}

export interface BusFactorRisk {
  file: string
  commits: number
  ownership_pct: number
}

export interface Forensics {
  available?: boolean
  window_days?: number
  commits_analyzed?: number
  ai_attributed_commits?: number
  rapid_churn_files?: number
  hotspots?: ForensicHotspot[]
  change_coupling?: ChangeCoupling[]
  bus_factor_risks?: BusFactorRisk[]
  dora?: DoraFlowMetrics
}

export interface GitDiffScope {
  ok?: boolean
  available?: boolean
  branch?: string
  dirty?: boolean
  base?: string
  changed_files?: Record<string, Array<[number, number]>>
  total_changed_files?: number
}

export interface NoisyRuleStat {
  rule_id: string
  dismissed: number
  total_seen: number
  mute_rate_pct: number
}

export interface RuleFeedback {
  total_dismissals: number
  by_rule?: Record<string, number>
  noisy_rules: NoisyRuleStat[]
}

export interface SavedVexStatement {
  vulnerability?: { name?: string }
  products?: Array<{ '@id'?: string }>
  status: string
  justification?: string
  impact_statement?: string
  action_statement?: string
  timestamp?: string
  x_repo_guard_horizon?: { valid_until?: string; reachability_proof?: string }
}

export interface SpaReport {
  ok: boolean
  tool: string
  tool_version: string
  project_name: string
  project_path: string
  passed: boolean
  scores: Scores
  gate: GateInfo
  metrics: Metrics
  metadata: {
    diff_range?: string | null
    baselined?: number
    snoozed_or_muted?: number
    threshold?: number
    sca_skipped?: boolean
    semgrep_skipped?: boolean
  }
  sbom: SbomSummary
  ai_guard: AiGuardMeta
  forensics: Forensics
  arch_health?: ArchHealthReport
  value_stream?: ValueStreamReport
  history: Array<Record<string, number | string>>
  baselined: number
  findings: Finding[]
  total_findings: number
  severity_counts: Record<Severity, number>
  git_diff?: GitDiffScope
  rule_feedback?: RuleFeedback
  saved_vex?: Record<string, SavedVexStatement>
  duration_ms: number
  scanned_at: string
  mcp_endpoint: string
}

export interface ProjectSummary {
  name: string
  path: string
  tags: string[]
  has_code_markers: boolean
  active: boolean
  scanned: boolean
  custom?: boolean
  passed?: boolean
  scores?: Scores
  quality_display?: string
  total_findings?: number
  severity_counts?: Record<Severity, number>
  scanned_at?: string
  duration_ms?: number
}

export interface PortfolioRepo extends ProjectSummary {
  branch: string
  dirty: boolean
  changed_files: number
  sparkline: number[]
  kev_or_high_cves: number
  total_cves: number
  ai_churn_pct: number | null
  cra_ready: boolean
  sbom_grade: string
}

export interface PortfolioSnapshot {
  ok: boolean
  workspace: string
  summary: {
    total_repos: number
    failing_gates: number
    fleet_kev_or_high: number
    dirty_repos: number
    unscanned_or_stale: number
  }
  repos: PortfolioRepo[]
}

export interface FileContext {
  ok: boolean
  file: string
  language: string
  total_lines: number
  focus_line: number
  lines: CodeLine[]
}

export interface AutofixPreview {
  ok: boolean
  available: boolean
  file?: string
  title?: string
  note?: string
  reason?: string
  suggested_command?: string
  file_sha256?: string
  diff?: string
  diff_lines?: string[]
  old_text?: string
  new_text?: string
  blast_radius?: {
    files_touched: number
    lines_added: number
    lines_removed: number
    kind: string
  }
  verify_command?: string
}

export interface ReachabilityNode {
  id: string
  col: number
  kind: 'entrypoint' | 'callsite' | 'package' | 'deadend' | 'sink' | 'sink_muted'
  label: string
  sub: string
  file?: string
  line?: number
  kev?: boolean
  epss?: number | null
}

export interface ReachabilityDag {
  ok: boolean
  cve_id: string
  package: string
  version: string
  purl: string
  ecosystem: string
  reachability: string
  is_reachable: boolean
  is_unreachable: boolean
  confidence_tier: 'static_exact' | 'dynamic_heuristic' | 'package_only'
  fixed_version: string
  upgrade_hint: string
  checks: Array<{ id: string; label: string; passed: boolean; detail: string }>
  nodes: ReachabilityNode[]
  edges: Array<{ from: string; to: string; active: boolean; dashed?: boolean }>
  call_sites: Array<{ file: string; line: number; code: string }>
  recommended_vex_justification: string
}

export interface McpToolSpec {
  name: string
  description: string
  inputSchema?: Record<string, unknown>
}

export interface McpLiveEvent {
  id: string
  timestamp: string
  method: string
  tool: string
  duration_ms: number
  ok: boolean
}

export interface McpInfo {
  ok: boolean
  version: string
  workspace: string
  http_endpoint: string
  stdio_config: { command: string; args: string[] }
  tools: McpToolSpec[]
  recent_events?: McpLiveEvent[]
}

export interface ScanStageEvent {
  stage: string
  status: 'running' | 'done'
  detail: string
  elapsed_ms: number
}

export interface ParsedFinding {
  title: string
  subtitle: string
  fixPill: string | null
  chips: string[]
  categoryLabel: string
  fileBase: string
  fileDir: string
  location: string
}
