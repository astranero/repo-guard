import React from 'react'
import {
  ChevronDown,
  Cpu,
  FolderGit2,
  HelpCircle,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Radio,
  RefreshCw,
  ShieldCheck,
  Sun,
} from 'lucide-react'
import type { ScanStageEvent, ScopeMode, SpaReport, TabId } from '../types'
import type { SbomExportFormat } from '../lib/format'
import { CompactTabStrip, ExportMenu, ScanTicker, ScopeToggle } from './TopbarMenus'

interface TopbarProps {
  report: SpaReport | null
  activeTab: TabId
  onTabChange: (tab: TabId) => void
  scopeMode: ScopeMode
  onScopeChange: (mode: ScopeMode) => void
  branchFindingCount: number
  isWideDesktop: boolean
  railCollapsed: boolean
  onToggleRail: () => void
  isScanning: boolean
  scanStages: ScanStageEvent[]
  watchEnabled: boolean
  onToggleWatch: () => void
  mcpEventCount: number
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  onOpenPalette: () => void
  onOpenMcp: () => void
  onOpenShortcuts: () => void
  onRescan: () => void
  onExportJson: () => void
  onExportCsv: () => void
  onCopyAiPlan: () => void
  onExportSbom: (fmt: SbomExportFormat) => void
  counts: { issues: number; files: number; security: number; packages: number; repos: number }
}

const iconBtn =
  'inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] transition-colors cursor-pointer'

const ProjectPill: React.FC<{ report: SpaReport | null; onOpenPalette: () => void }> = ({ report, onOpenPalette }) => (
  <button
    type="button"
    onClick={onOpenPalette}
    className="group inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l1)] px-2 text-[12.5px] ui-label text-[var(--ink-1)] hover:border-indigo-500/45 hover:bg-[var(--l2)] transition-colors cursor-pointer min-w-0 max-w-[160px] md:max-w-[230px]"
    title="Universal Command Palette & Project Switcher (⌘K)"
  >
    <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-[var(--ink-3)] group-hover:text-indigo-400" />
    <span className="truncate">{report?.project_name || 'Select project'}</span>
    {report && (
      <span
        className={`h-2 w-2 shrink-0 rounded-full ${report.passed ? 'bg-emerald-500' : 'bg-rose-500'}`}
        title={report.passed ? 'Release Gate Passed' : 'Release Gate Blocked'}
      />
    )}
    <ChevronDown className="h-3 w-3 shrink-0 text-[var(--ink-3)]" />
    <kbd className="hidden lg:inline-flex items-center rounded bg-[var(--l2)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--ink-3)]">
      ⌘K
    </kbd>
  </button>
)

const WatchToggleBtn: React.FC<{ enabled: boolean; onToggle: () => void }> = ({ enabled, onToggle }) => (
  <button
    type="button"
    onClick={onToggle}
    className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-xs ui-label transition-colors cursor-pointer ${
      enabled ? 'text-emerald-500 hover:bg-emerald-500/10' : 'text-[var(--ink-3)] hover:bg-[var(--l2)]'
    }`}
    title={enabled ? 'Live Watch ON (click to pause)' : 'Live Watch paused (click to resume)'}
    aria-label={enabled ? 'Pause live file watch' : 'Enable live file watch'}
    aria-pressed={enabled}
  >
    <Radio className={`h-3.5 w-3.5 ${enabled ? 'animate-pulse' : 'opacity-60'}`} />
    <span className="hidden lg:inline">{enabled ? 'Live' : 'Paused'}</span>
  </button>
)

const RescanBtn: React.FC<{ isScanning: boolean; disabled: boolean; onRescan: () => void }> = ({ isScanning, disabled, onRescan }) => (
  <button
    type="button"
    onClick={onRescan}
    disabled={disabled}
    className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-xs ui-label text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] disabled:opacity-40 cursor-pointer"
    title="Stream live SSE re-scan (r)"
    aria-label="Run live scan"
  >
    <RefreshCw className={`h-3.5 w-3.5 ${isScanning ? 'animate-spin text-indigo-400' : ''}`} />
    <span className="hidden lg:inline">{isScanning ? 'Scanning…' : 'Scan'}</span>
  </button>
)

const McpStatusBtn: React.FC<{ count: number; onOpen: () => void }> = ({ count, onOpen }) => (
  <button
    type="button"
    onClick={onOpen}
    className="inline-flex h-8 items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l1)] px-2 text-xs ui-label text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
    title="Live MCP Server & Agent Activity"
    aria-label="MCP Server and live agent activity"
  >
    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
    <Cpu className="h-3.5 w-3.5 text-[var(--ink-3)]" />
    <span className="hidden md:inline">MCP</span>
    {count > 0 && <span className="rounded-full bg-emerald-500/18 px-1.5 text-[10px] text-emerald-500 tnum">{count}</span>}
  </button>
)

const ThemeToggleBtn: React.FC<{ theme: 'dark' | 'light'; onToggle: () => void }> = ({ theme, onToggle }) => {
  const nextLabel = `Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`
  return (
    <button type="button" onClick={onToggle} className={iconBtn} aria-label={nextLabel} title={nextLabel}>
      {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </button>
  )
}

const TopbarActions: React.FC<TopbarProps> = (p) => (
  <div className="flex items-center gap-1 shrink-0">
    <WatchToggleBtn enabled={p.watchEnabled} onToggle={p.onToggleWatch} />
    <RescanBtn isScanning={p.isScanning} disabled={p.isScanning || !p.report} onRescan={p.onRescan} />
    <McpStatusBtn count={p.mcpEventCount} onOpen={p.onOpenMcp} />
    <button type="button" onClick={p.onOpenShortcuts} className={iconBtn} title="Shortcuts & Preferences (?)" aria-label="Shortcuts and preferences">
      <HelpCircle className="h-4 w-4" />
    </button>
    <ThemeToggleBtn theme={p.theme} onToggle={p.onToggleTheme} />
    <ExportMenu
      enabled={Boolean(p.report)}
      hasSbom={Boolean(p.report?.sbom?.components?.length)}
      onCopyAiPlan={p.onCopyAiPlan}
      onExportJson={p.onExportJson}
      onExportCsv={p.onExportCsv}
      onExportSbom={p.onExportSbom}
    />
  </div>
)

export const Topbar: React.FC<TopbarProps> = (props) => {
  const showScope = Boolean(props.report?.git_diff?.available) && props.activeTab !== 'portfolio'
  return (
    <header className="sticky top-0 z-40 border-b rg-divider bg-[var(--l0)]/90 backdrop-blur-xl">
      <div className="flex h-[48px] items-center justify-between gap-2 px-3.5 sm:px-4">
        <div className="flex items-center gap-2 min-w-0">
          {props.isWideDesktop ? (
            <button type="button" onClick={props.onToggleRail} className={iconBtn} title="Toggle sidebar ([)" aria-label="Toggle navigation sidebar">
              {props.railCollapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
            </button>
          ) : (
            <div className="flex h-6.5 w-6.5 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
              <ShieldCheck className="h-3.5 w-3.5" strokeWidth={2.2} />
            </div>
          )}
          <ProjectPill report={props.report} onOpenPalette={props.onOpenPalette} />
          {showScope && (
            <ScopeToggle
              scopeMode={props.scopeMode}
              branchCount={props.branchFindingCount}
              totalCount={props.counts.issues}
              onChange={props.onScopeChange}
            />
          )}
        </div>
        <TopbarActions {...props} />
      </div>

      {!props.isWideDesktop && <CompactTabStrip activeTab={props.activeTab} counts={props.counts} onTabChange={props.onTabChange} />}
      {props.isScanning && <ScanTicker scanStages={props.scanStages} />}
    </header>
  )
}
