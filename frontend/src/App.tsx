import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { authJsonHeaders } from './lib/api'
import type { EditorScheme, Finding, PortfolioRepo, PortfolioSnapshot, ProjectSummary, ScopeMode, ShortcutMode, SpaReport, TabId } from './types'
import {
  SECURITY_CATEGORIES,
  buildAiFixPlan,
  computeFileHotspots,
  exportCsvFindings,
  exportJsonReport,
  exportSbomArtifact,
  isFindingInGitDiff,
  type SbomExportFormat,
} from './lib/format'
import { useWorkbenchPrefs } from './hooks/useWorkbenchPrefs'
import { useWorkbenchStore, type ScanOpts } from './hooks/useWorkbenchStore'
import { useWorkbenchShortcuts } from './hooks/useWorkbenchShortcuts'
import { Topbar } from './components/Topbar'
import { SidebarRail } from './components/SidebarRail'
import type { PaletteAction } from './components/CommandPalette'
import { WorkbenchMain } from './components/WorkbenchMain'
import { WorkbenchToast, type ToastState, type UndoState } from './components/WorkbenchToast'

const CommandPalette = lazy(() => import('./components/CommandPalette').then((m) => ({ default: m.CommandPalette })))
const McpModal = lazy(() => import('./components/McpModal').then((m) => ({ default: m.McpModal })))
const ShortcutsModal = lazy(() => import('./components/ShortcutsModal').then((m) => ({ default: m.ShortcutsModal })))

const EMPTY_FINDINGS: Finding[] = []

function computeCounts(report: SpaReport | null, portfolio: PortfolioSnapshot | null, projects: ProjectSummary[]) {
  const findings = report?.findings || EMPTY_FINDINGS
  return {
    issues: findings.length,
    files: report ? computeFileHotspots(report).length : 0,
    security: findings.filter((f) => SECURITY_CATEGORIES.has(f.category)).length,
    packages: report?.sbom?.components?.length || 0,
    repos: portfolio?.summary.total_repos ?? projects.filter((p) => p.has_code_markers).length,
    blockers: findings.filter((f) => (f.severity === 'critical' || f.severity === 'high') && f.category !== 'structure').length,
  }
}

function countBranchFindings(report: SpaReport | null): number {
  if (!report?.git_diff?.available) return 0
  return (report.findings || EMPTY_FINDINGS).filter((f) => isFindingInGitDiff(f, report.git_diff)).length
}

function createPaletteActions(opts: {
  scopeMode: ScopeMode
  theme: 'dark' | 'light'
  onRescan: () => void
  onToggleScope: () => void
  onOpenPortfolio: () => void
  onCopyAiPlan: () => void
  onExportCra: () => void
  onToggleTheme: () => void
  onOpenShortcuts: () => void
}): PaletteAction[] {
  return [
    { id: 'rescan', label: 'Run Live Streaming Re-Scan', shortcut: 'r', run: opts.onRescan },
    { id: 'scope', label: opts.scopeMode === 'branch' ? 'Switch to Full Repo Scope' : 'Switch to Branch Diff Scope', shortcut: 'd', run: opts.onToggleScope },
    { id: 'portfolio', label: 'Open Workspace Portfolio', shortcut: 'g w', run: opts.onOpenPortfolio },
    { id: 'ai-plan', label: 'Copy AI Fix Plan', run: opts.onCopyAiPlan },
    { id: 'eu-cra', label: 'Export EU CRA CycloneDX 1.6 SBOM (BSI)', run: opts.onExportCra },
    { id: 'theme', label: `Switch to ${opts.theme === 'dark' ? 'Light' : 'Dark'} Theme`, run: opts.onToggleTheme },
    { id: 'shortcuts', label: 'Shortcuts, IDE Deep-Link & WCAG Preferences', shortcut: '?', run: opts.onOpenShortcuts },
  ]
}

async function revertAutofixPatch(revertId: string, file: string, showToast: (m: string) => void, onRescan: () => void) {
  await fetch('/api/autofix/revert', { method: 'POST', headers: authJsonHeaders(), body: JSON.stringify({ revert_id: revertId }) })
  showToast(`Reverted ${file}`)
  onRescan()
}

function useToastController() {
  const [toast, setToast] = useState<ToastState | null>(null)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => () => window.clearTimeout(timer.current), [])

  const showToast = useCallback((msg: string, undo?: UndoState) => {
    setToast({ msg, undo })
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setToast(null), undo ? 9000 : 2800)
  }, [])

  const dismissToast = useCallback(() => {
    window.clearTimeout(timer.current)
    setToast(null)
  }, [])

  return { toast, showToast, dismissToast }
}

function useIssueFilters() {
  const [severityFilter, setSeverityFilter] = useState('all')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [fileFilter, setFileFilter] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedIssueIdx, setSelectedIssueIdx] = useState(0)
  const [drillInOpen, setDrillInOpen] = useState(false)

  const resetFilters = useCallback(() => {
    setSeverityFilter('all')
    setCategoryFilter('all')
    setFileFilter('')
    setSearchQuery('')
  }, [])

  const applyFilterOpts = useCallback((opts: { severity?: string; category?: string; file?: string; query?: string }) => {
    setSeverityFilter(opts.severity ?? 'all')
    setCategoryFilter(opts.category ?? 'all')
    setFileFilter(opts.file ?? '')
    setSearchQuery(opts.query ?? '')
    setSelectedIssueIdx(0)
    setDrillInOpen(false)
  }, [])

  return {
    severityFilter, setSeverityFilter, categoryFilter, setCategoryFilter,
    fileFilter, setFileFilter, searchQuery, setSearchQuery,
    selectedIssueIdx, setSelectedIssueIdx, drillInOpen, setDrillInOpen,
    resetFilters, applyFilterOpts,
  }
}

function useExportActions(
  report: SpaReport | null,
  vexOverrides: Record<string, string>,
  showToast: (msg: string, undo?: UndoState) => void
) {
  const copyAiPlan = useCallback(() => {
    if (!report) return
    navigator.clipboard?.writeText(buildAiFixPlan(report)).catch(() => {})
    showToast(`Copied AI Fix Plan (${(report.findings || EMPTY_FINDINGS).length} issues)`)
  }, [report, showToast])

  const exportSbom = useCallback(
    (fmt: SbomExportFormat) => {
      if (!report) return
      exportSbomArtifact(report, fmt, vexOverrides)
      showToast(`Downloaded ${fmt.toUpperCase()} artifact`)
    },
    [report, vexOverrides, showToast]
  )

  const exportJson = useCallback(() => {
    if (!report) return
    exportJsonReport(report)
    showToast('Downloaded JSON report')
  }, [report, showToast])

  const exportCsv = useCallback(() => {
    if (!report) return
    exportCsvFindings(report, report.findings || EMPTY_FINDINGS)
    showToast('Downloaded CSV findings')
  }, [report, showToast])

  return useMemo(() => ({ copyAiPlan, exportSbom, exportJson, exportCsv }), [copyAiPlan, exportSbom, exportJson, exportCsv])
}

interface AppActionDeps {
  report: SpaReport | null
  isWideDesktop: boolean
  vexOverrides: Record<string, string>
  applyFilterOpts: (opts: { severity?: string; category?: string; file?: string; query?: string }) => void
  resetFilters: () => void
  setSelectedIssueIdx: React.Dispatch<React.SetStateAction<number>>
  setDrillInOpen: React.Dispatch<React.SetStateAction<boolean>>
  runStreamingScan: (path: string, opts: ScanOpts, switchToOverview?: boolean) => Promise<void>
  handleRescan: () => void
  setReport: React.Dispatch<React.SetStateAction<SpaReport | null>>
  showToast: (msg: string, undo?: UndoState) => void
  setScopeMode: React.Dispatch<React.SetStateAction<ScopeMode>>
  setActiveTab: React.Dispatch<React.SetStateAction<TabId>>
  setVexOverrides: React.Dispatch<React.SetStateAction<Record<string, string>>>
}

function useNavigationActions(deps: Pick<
  AppActionDeps,
  'report' | 'isWideDesktop' | 'applyFilterOpts' | 'resetFilters' | 'setSelectedIssueIdx' | 'setDrillInOpen' | 'setScopeMode' | 'setActiveTab'
>) {
  const { report, isWideDesktop, applyFilterOpts, resetFilters, setSelectedIssueIdx, setDrillInOpen, setScopeMode, setActiveTab } = deps

  const openFilterIssues = useCallback(
    (opts: { severity?: string; category?: string; file?: string; query?: string; branchOnly?: boolean }) => {
      applyFilterOpts(opts)
      if (opts.branchOnly) setScopeMode('branch')
      setActiveTab('issues')
    },
    [applyFilterOpts, setScopeMode, setActiveTab]
  )

  const jumpToFinding = useCallback(
    (f: Finding) => {
      resetFilters()
      setScopeMode('full')
      setActiveTab('issues')
      const idx = (report?.findings || EMPTY_FINDINGS).indexOf(f)
      setSelectedIssueIdx(idx >= 0 ? idx : 0)
      setDrillInOpen(!isWideDesktop)
    },
    [report, isWideDesktop, resetFilters, setSelectedIssueIdx, setDrillInOpen, setScopeMode, setActiveTab]
  )

  const handleSelectIssueIdx = useCallback(
    (idx: number, openDrill?: boolean) => {
      setSelectedIssueIdx(idx)
      if (openDrill !== undefined) setDrillInOpen(openDrill)
    },
    [setSelectedIssueIdx, setDrillInOpen]
  )

  return useMemo(() => ({ openFilterIssues, jumpToFinding, handleSelectIssueIdx }), [openFilterIssues, jumpToFinding, handleSelectIssueIdx])
}

function useAppActions(deps: AppActionDeps) {
  const { report, vexOverrides, runStreamingScan, handleRescan, setReport, showToast, setVexOverrides } = deps
  const exports = useExportActions(report, vexOverrides, showToast)
  const nav = useNavigationActions(deps)

  const scanStaleRepos = useCallback(
    async (repos: PortfolioRepo[]) => {
      for (const r of repos) await runStreamingScan(r.path, { include_sca: true, include_ai_guard: true, scan_history: false }, false)
    },
    [runStreamingScan]
  )

  const handleFixApplied = useCallback(
    (revertId: string, file: string, verifiedClean: boolean) => {
      const msg = verifiedClean ? `Fixed & verified ${file}` : `Patched ${file} — review remaining notes`
      showToast(msg, { label: 'Undo Patch', undo: () => revertAutofixPatch(revertId, file, showToast, handleRescan) })
      handleRescan()
    },
    [showToast, handleRescan]
  )

  const handleVexSaved = useCallback(
    (updated: SpaReport | null, cid: string, status: string) => {
      if (updated) setReport(updated)
      setVexOverrides((prev) => ({ ...prev, [cid]: status }))
    },
    [setReport, setVexOverrides]
  )

  return useMemo(
    () => ({ ...exports, ...nav, scanStaleRepos, handleFixApplied, handleVexSaved }),
    [exports, nav, scanStaleRepos, handleFixApplied, handleVexSaved]
  )
}

function useWorkbenchShellState() {
  const [railCollapsed, setRailCollapsed] = useState(false)
  const [focusMode, setFocusMode] = useState(false)
  const [activeTab, setActiveTab] = useState<TabId>('overview')
  const [scopeMode, setScopeMode] = useState<ScopeMode>('full')
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [mcpOpen, setMcpOpen] = useState(false)
  const [shortcutsOpen, setShortcutsOpen] = useState(false)
  const [vexOverrides, setVexOverrides] = useState<Record<string, string>>({})

  const toggleScope = useCallback(() => setScopeMode((s) => (s === 'branch' ? 'full' : 'branch')), [])
  const closePalette = useCallback(() => setPaletteOpen(false), [])
  const togglePalette = useCallback(() => setPaletteOpen((v) => !v), [])
  const onOpenMcp = useCallback(() => setMcpOpen(true), [])
  const onCloseMcp = useCallback(() => setMcpOpen(false), [])
  const onOpenShortcuts = useCallback(() => setShortcutsOpen(true), [])
  const onCloseShortcuts = useCallback(() => setShortcutsOpen(false), [])
  const onToggleRail = useCallback(() => setRailCollapsed((v) => !v), [])
  const onToggleFocus = useCallback(() => setFocusMode((v) => !v), [])
  const onExitFocus = useCallback(() => setFocusMode(false), [])
  const onTabChange = useCallback((t: TabId) => { setActiveTab(t); setFocusMode(false) }, [])
  const onOpenPortfolio = useCallback(() => setActiveTab('portfolio'), [])
  const resetAfterScan = useCallback((switchToOverview: boolean) => {
    setVexOverrides({})
    if (switchToOverview) setActiveTab('overview')
    setPaletteOpen(false)
  }, [])

  return {
    railCollapsed, focusMode, activeTab, setActiveTab, scopeMode, setScopeMode,
    paletteOpen, setPaletteOpen, mcpOpen, shortcutsOpen, vexOverrides, setVexOverrides,
    toggleScope, closePalette, togglePalette, onOpenMcp, onCloseMcp, onOpenShortcuts,
    onCloseShortcuts, onToggleRail, onToggleFocus, onExitFocus, onTabChange, onOpenPortfolio, resetAfterScan,
  }
}

function useWorkbenchBindings(deps: {
  prefs: ReturnType<typeof useWorkbenchPrefs>
  shell: ReturnType<typeof useWorkbenchShellState>
  filters: ReturnType<typeof useIssueFilters>
  store: ReturnType<typeof useWorkbenchStore>
  act: ReturnType<typeof useAppActions>
  filteredRef: React.MutableRefObject<Finding[]>
  showToast: (msg: string, undo?: UndoState) => void
}) {
  const { prefs, shell, filters, store, act, filteredRef, showToast } = deps
  const { setTheme } = prefs
  const { setPaletteOpen, setActiveTab, toggleScope, onOpenPortfolio, onOpenShortcuts } = shell
  const { setDrillInOpen } = filters
  const { setScanError, fetchProjects, runStreamingScan, handleRescan, handleTriageAction, selectPortfolioRepo } = store
  const { copyAiPlan, exportSbom, openFilterIssues } = act

  const toggleTheme = useCallback(() => setTheme((t) => (t === 'dark' ? 'light' : 'dark')), [setTheme])
  const openPalette = useCallback(() => { setScanError(null); fetchProjects(); setPaletteOpen(true) }, [setScanError, fetchProjects, setPaletteOpen])
  const onCloseDrillIn = useCallback(() => setDrillInOpen(false), [setDrillInOpen])
  const onOpenDrillIn = useCallback(() => setDrillInOpen(true), [setDrillInOpen])
  const onSelectPortfolioRepo = useCallback((r: PortfolioRepo) => selectPortfolioRepo(r, () => setActiveTab('overview')), [selectPortfolioRepo, setActiveTab])
  const handleFilteredCountChange = useCallback((list: Finding[]) => { filteredRef.current = list }, [filteredRef])
  const onAnalyze = useCallback((path: string, opts: ScanOpts) => { runStreamingScan(path, opts, true) }, [runStreamingScan])
  const onJumpFile = useCallback((file: string) => openFilterIssues({ file }), [openFilterIssues])
  const onExportCra = useCallback(() => exportSbom('eu-cra'), [exportSbom])
  const onBaselineShortcut = useCallback((cur: Finding) => { handleTriageAction('baseline', [cur], { reason: 'Baselined via keyboard (e)' }) }, [handleTriageAction])

  const branchFindingCount = useMemo(() => countBranchFindings(store.report), [store.report])
  const counts = useMemo(() => computeCounts(store.report, store.portfolio, store.projects), [store.report, store.portfolio, store.projects])
  const paletteActions = useMemo(
    () => createPaletteActions({ scopeMode: shell.scopeMode, theme: prefs.theme, onRescan: handleRescan, onToggleScope: toggleScope, onOpenPortfolio, onCopyAiPlan: copyAiPlan, onExportCra, onToggleTheme: toggleTheme, onOpenShortcuts }),
    [shell.scopeMode, prefs.theme, handleRescan, toggleScope, onOpenPortfolio, copyAiPlan, onExportCra, toggleTheme, onOpenShortcuts]
  )

  useWorkbenchShortcuts({
    overlayOpen: shell.paletteOpen || shell.mcpOpen || shell.shortcutsOpen, focusMode: shell.focusMode,
    drillInOpen: filters.drillInOpen, shortcutMode: prefs.shortcutMode, activeTab: shell.activeTab,
    report: store.report, isWideDesktop: prefs.isWideDesktop, selectedIssueIdx: filters.selectedIssueIdx,
    editorScheme: prefs.editorScheme, filteredRef, onTogglePalette: shell.togglePalette, onOpenShortcuts,
    onExitFocus: shell.onExitFocus, onCloseDrillIn, onSetTab: setActiveTab, onToggleRail: shell.onToggleRail,
    onToggleFocus: shell.onToggleFocus, onToggleScope: shell.setScopeMode, onRescan: handleRescan,
    onSetIssueIdx: filters.setSelectedIssueIdx, onOpenDrillIn, onBaseline: onBaselineShortcut, onToast: showToast,
  })

  return { toggleTheme, openPalette, onCloseDrillIn, onSelectPortfolioRepo, handleFilteredCountChange, onAnalyze, onJumpFile, branchFindingCount, counts, paletteActions }
}

interface WorkbenchOverlaysProps {
  paletteOpen: boolean
  mcpOpen: boolean
  shortcutsOpen: boolean
  workspace: string
  projects: ProjectSummary[]
  findings: Finding[]
  paletteActions: PaletteAction[]
  scanningPath: string | null
  scanError: string | null
  mcpInfo: ReturnType<typeof useWorkbenchStore>['mcpInfo']
  mcpEvents: ReturnType<typeof useWorkbenchStore>['mcpEvents']
  shortcutMode: ShortcutMode
  editorScheme: EditorScheme
  toast: ToastState | null
  onClosePalette: () => void
  onCloseMcp: () => void
  onCloseShortcuts: () => void
  onAnalyze: (path: string, opts: ScanOpts) => void
  onJumpFinding: (f: Finding) => void
  onJumpFile: (file: string) => void
  onShortcutModeChange: (m: ShortcutMode) => void
  onEditorSchemeChange: (e: EditorScheme) => void
  onToast: (msg: string, undo?: UndoState) => void
  onDismissToast: () => void
}

const WorkbenchOverlays: React.FC<WorkbenchOverlaysProps> = (p) => (
  <>
    <Suspense fallback={null}>
      {p.paletteOpen && (
        <CommandPalette
          open={p.paletteOpen} workspace={p.workspace} projects={p.projects}
          findings={p.findings} actions={p.paletteActions} scanningPath={p.scanningPath}
          error={p.scanError} onClose={p.onClosePalette} onAnalyze={p.onAnalyze}
          onJumpFinding={p.onJumpFinding} onJumpFile={p.onJumpFile}
        />
      )}
      {p.mcpOpen && <McpModal open={p.mcpOpen} info={p.mcpInfo} liveEvents={p.mcpEvents} onClose={p.onCloseMcp} onToast={p.onToast} />}
      {p.shortcutsOpen && (
        <ShortcutsModal
          open={p.shortcutsOpen} shortcutMode={p.shortcutMode} editorScheme={p.editorScheme}
          onShortcutModeChange={p.onShortcutModeChange} onEditorSchemeChange={p.onEditorSchemeChange}
          onClose={p.onCloseShortcuts}
        />
      )}
    </Suspense>
    <WorkbenchToast toast={p.toast} onDismiss={p.onDismissToast} />
  </>
)

function useWorkbenchController() {
  const prefs = useWorkbenchPrefs()
  const shell = useWorkbenchShellState()
  const filteredRef = useRef<Finding[]>([])
  const { toast, showToast, dismissToast } = useToastController()
  const filters = useIssueFilters()
  const { resetAfterScan } = shell
  const { resetFilters, setSelectedIssueIdx, setDrillInOpen } = filters

  const onAfterScan = useCallback(
    (_: unknown, switchToOverview: boolean) => {
      resetAfterScan(switchToOverview)
      resetFilters()
      setSelectedIssueIdx(0)
      setDrillInOpen(false)
    },
    [resetAfterScan, resetFilters, setSelectedIssueIdx, setDrillInOpen]
  )

  const store = useWorkbenchStore(showToast, onAfterScan)
  const act = useAppActions({
    report: store.report, isWideDesktop: prefs.isWideDesktop, vexOverrides: shell.vexOverrides,
    applyFilterOpts: filters.applyFilterOpts, resetFilters, setSelectedIssueIdx, setDrillInOpen,
    runStreamingScan: store.runStreamingScan, handleRescan: store.handleRescan, setReport: store.setReport,
    showToast, setScopeMode: shell.setScopeMode, setActiveTab: shell.setActiveTab, setVexOverrides: shell.setVexOverrides,
  })
  const bind = useWorkbenchBindings({ prefs, shell, filters, store, act, filteredRef, showToast })

  return { prefs, shell, filters, store, act, bind, toast, showToast, dismissToast }
}

export const App: React.FC = () => {
  const { prefs, shell, filters, store, act, bind, toast, showToast, dismissToast } = useWorkbenchController()

  return (
    <div className="app-bg min-h-screen flex">
      {prefs.isWideDesktop && !shell.focusMode && (
        <SidebarRail
          collapsed={shell.railCollapsed} activeTab={shell.activeTab} onTabChange={shell.setActiveTab}
          onQuickFilter={act.openFilterIssues} onOpenMcp={shell.onOpenMcp} counts={bind.counts} mcpEventCount={store.mcpEvents.length}
        />
      )}
      <div className="flex-1 min-w-0 flex flex-col">
        <Topbar
          report={store.report} activeTab={shell.activeTab} onTabChange={shell.onTabChange} scopeMode={shell.scopeMode}
          onScopeChange={shell.setScopeMode} branchFindingCount={bind.branchFindingCount} isWideDesktop={prefs.isWideDesktop}
          railCollapsed={shell.railCollapsed} onToggleRail={shell.onToggleRail} isScanning={Boolean(store.scanningPath)}
          scanStages={store.scanStages} watchEnabled={store.watchEnabled} onToggleWatch={store.handleToggleWatch}
          mcpEventCount={store.mcpEvents.length} theme={prefs.theme} onToggleTheme={bind.toggleTheme}
          onOpenPalette={bind.openPalette} onOpenMcp={shell.onOpenMcp} onOpenShortcuts={shell.onOpenShortcuts}
          onRescan={store.handleRescan} onExportJson={act.exportJson} onExportCsv={act.exportCsv}
          onCopyAiPlan={act.copyAiPlan} onExportSbom={act.exportSbom} counts={bind.counts}
        />
        <WorkbenchMain
          activeTab={shell.activeTab} loading={store.loading} loadError={store.loadError} report={store.report}
          portfolio={store.portfolio} scanningPath={store.scanningPath} scopeMode={shell.scopeMode} editorScheme={prefs.editorScheme}
          isWideDesktop={prefs.isWideDesktop} focusMode={shell.focusMode} selectedIssueIdx={filters.selectedIssueIdx}
          drillInOpen={filters.drillInOpen} severityFilter={filters.severityFilter} categoryFilter={filters.categoryFilter}
          fileFilter={filters.fileFilter} searchQuery={filters.searchQuery} vexOverrides={shell.vexOverrides}
          onOpenPalette={bind.openPalette} onRefreshPortfolio={store.fetchPortfolio} onSelectPortfolioRepo={bind.onSelectPortfolioRepo}
          onScanStaleRepos={act.scanStaleRepos} onSelectFinding={act.jumpToFinding} onNavigateTab={shell.setActiveTab}
          onFilterIssues={act.openFilterIssues} onCopyAiPlan={act.copyAiPlan} onSeverityChange={filters.setSeverityFilter}
          onCategoryChange={filters.setCategoryFilter} onFileChange={filters.setFileFilter} onSearchChange={filters.setSearchQuery}
          onResetFilters={filters.resetFilters} onSelectIssueIdx={act.handleSelectIssueIdx} onCloseDrillIn={bind.onCloseDrillIn}
          onToggleFocus={shell.onToggleFocus} onTriageAction={store.handleTriageAction} onFixApplied={act.handleFixApplied}
          onFilteredCountChange={bind.handleFilteredCountChange} onVexSaved={act.handleVexSaved} onExportSbom={act.exportSbom} onToast={showToast}
        />
      </div>
      <WorkbenchOverlays
        paletteOpen={shell.paletteOpen} mcpOpen={shell.mcpOpen} shortcutsOpen={shell.shortcutsOpen} workspace={store.workspace}
        projects={store.projects} findings={store.report?.findings || EMPTY_FINDINGS} paletteActions={bind.paletteActions}
        scanningPath={store.scanningPath} scanError={store.scanError} mcpInfo={store.mcpInfo} mcpEvents={store.mcpEvents}
        shortcutMode={prefs.shortcutMode} editorScheme={prefs.editorScheme} toast={toast} onClosePalette={shell.closePalette}
        onCloseMcp={shell.onCloseMcp} onCloseShortcuts={shell.onCloseShortcuts} onAnalyze={bind.onAnalyze}
        onJumpFinding={act.jumpToFinding} onJumpFile={bind.onJumpFile} onShortcutModeChange={prefs.setShortcutMode}
        onEditorSchemeChange={prefs.setEditorScheme} onToast={showToast} onDismissToast={dismissToast}
      />
    </div>
  )
}
