export type TabId = 'portfolio' | 'overview' | 'issues' | 'codebase' | 'security' | 'packages'

export interface AiVsHumanFlow {
  ai_commits?: number
  human_commits?: number
  ai_share_pct?: number
  ai_median_batch_loc?: number
  human_median_batch_loc?: number
  ai_rework_rate_pct?: number
  human_rework_rate_pct?: number
}

export interface DoraFlowMetrics {
  has_git?: boolean
  branch?: string
  has_upstream?: boolean
  ahead?: number
  behind?: number
  dirty_files?: number
  median_batch_loc?: number
  p90_batch_loc?: number
  oversized_commits_gt400?: number
  revert_commits?: number
  rework_commits?: number
  rework_rate_pct?: number
  ai_vs_human?: AiVsHumanFlow
}

export interface TestIntegritySummary {
  test_files_analyzed?: number
  tests_analyzed?: number
  assertion_free_count?: number
  tautology_count?: number
  avg_assertions_per_test?: number
  changed_untested_files?: string[]
  score?: number
}

export interface CapabilityItem {
  id: string
  label: string
  passed: boolean
  detail: string
  source?: 'local_proxy' | 'org_telemetry' | 'unconfigured'
}

export interface ValueStreamCapabilities {
  model?: string
  passed_count: number
  measured_count?: number
  total_count: number
  score: number
  items: CapabilityItem[]
}

export interface FrictionSummary {
  level: 'low' | 'moderate' | 'high'
  noisy_rule_count: number
  dirty_files: number
  behind_upstream: number
  signals: string[]
}

export interface BottleneckItem {
  id: string
  title: string
  category: string
  severity: 'critical' | 'high' | 'medium' | 'low' | 'healthy'
  priority: number
  evidence: string
  intervention: string
  target_file?: string
  target_tab?: TabId
}

export interface ValueStreamReport {
  flow_score?: number
  dora?: DoraFlowMetrics
  test_integrity?: TestIntegritySummary
  capabilities?: ValueStreamCapabilities
  org_telemetry_loaded?: boolean
  friction?: FrictionSummary
  primary_bottleneck?: BottleneckItem
  secondary_bottlenecks?: BottleneckItem[]
}
