import React, { Suspense, lazy, useCallback } from 'react'
import { Loader2, ShieldAlert } from 'lucide-react'
import type { EditorScheme, Finding, PortfolioRepo, PortfolioSnapshot, ScopeMode, SpaReport, TabId } from '../types'
import type { SbomExportFormat } from '../lib/format'
import { OverviewView } from '../views/OverviewView'

const PortfolioView = lazy(() => import('../views/PortfolioView').then((m) => ({ default: m.PortfolioView })))
const IssuesView = lazy(() => import('../views/IssuesView').then((m) => ({ default: m.IssuesView })))
const CodebaseView = lazy(() => import('../views/CodebaseView').then((m) => ({ default: m.CodebaseView })))
const SecurityView = lazy(() => import('../views/SecurityView').then((m) => ({ default: m.SecurityView })))
const PackagesView = lazy(() => import('../views/PackagesView').then((m) => ({ default: m.PackagesView })))

export interface WorkbenchMainProps {
  activeTab: TabId
  loading: boolean
  loadError: string | null
  report: SpaReport | null
  portfolio: PortfolioSnapshot | null
  scanningPath: string | null
  scopeMode: ScopeMode
  editorScheme: EditorScheme
  isWideDesktop: boolean
  focusMode: boolean
  selectedIssueIdx: number
  drillInOpen: boolean
  severityFilter: string
  categoryFilter: string
  fileFilter: string
  searchQuery: string
  vexOverrides: Record<string, string>
  onOpenPalette: () => void
  onRefreshPortfolio: () => void
  onSelectPortfolioRepo: (r: PortfolioRepo) => void
  onScanStaleRepos: (repos: PortfolioRepo[]) => void
  onSelectFinding: (f: Finding) => void
  onNavigateTab: (t: TabId) => void
  onFilterIssues: (opts: { severity?: string; category?: string; file?: string; query?: string }) => void
  onCopyAiPlan: () => void
  onSeverityChange: (v: string) => void
  onCategoryChange: (v: string) => void
  onFileChange: (v: string) => void
  onSearchChange: (v: string) => void
  onResetFilters: () => void
  onSelectIssueIdx: (idx: number, openDrill?: boolean) => void
  onCloseDrillIn: () => void
  onToggleFocus: () => void
  onTriageAction: (action: 'baseline' | 'snooze' | 'not_useful', items: Finding[], opts?: { reason?: string; days?: number }) => Promise<void>
  onFixApplied: (revertId: string, file: string, verifiedClean: boolean) => void
  onFilteredCountChange: (list: Finding[]) => void
  onVexSaved: (updated: SpaReport | null, cid: string, status: string) => void
  onExportSbom: (fmt: SbomExportFormat) => void
  onToast: (msg: string) => void
}

const LoadingSkeleton: React.FC = () => (
  <div className="space-y-4">
    <div className="rg-card rounded-2xl p-6 flex items-center gap-4">
      <Loader2 className="h-5 w-5 animate-spin text-indigo-400 shrink-0" />
      <div>
        <div className="text-sm ui-strong text-[var(--ink-1)]">Analyzing workspace repository…</div>
        <p className="text-xs text-[var(--ink-3)] mt-0.5">
          Running AST quality, OWASP/CWE SAST, BPE secrets, AI/MCP guard, git forensics &amp; SBOM
        </p>
      </div>
    </div>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div className="rg-card h-44 rounded-2xl animate-pulse" />
      <div className="rg-card h-44 rounded-2xl animate-pulse" />
    </div>
  </div>
)

const ViewChunkFallback: React.FC = () => (
  <div className="space-y-4 animate-fade-up" role="status" aria-label="Loading view">
    <div className="rg-card rounded-2xl p-5 flex items-center gap-3">
      <Loader2 className="h-4 w-4 animate-spin text-indigo-400 shrink-0" />
      <span className="text-xs ui-label text-[var(--ink-2)]">Loading workbench module…</span>
    </div>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div className="rg-card h-40 rounded-2xl animate-pulse" />
      <div className="rg-card h-40 rounded-2xl animate-pulse" />
    </div>
  </div>
)

const ReportIssuesTab: React.FC<WorkbenchMainProps & { report: SpaReport }> = (p) => (
  <IssuesView
    findings={p.report.findings || []}
    projectPath={p.report.project_path}
    gitDiff={p.report.git_diff}
    scopeMode={p.scopeMode}
    editorScheme={p.editorScheme}
    isWideDesktop={p.isWideDesktop}
    focusMode={p.focusMode}
    selectedIndex={p.selectedIssueIdx}
    drillInOpen={p.drillInOpen}
    severityFilter={p.severityFilter}
    categoryFilter={p.categoryFilter}
    fileFilter={p.fileFilter}
    searchQuery={p.searchQuery}
    onSeverityChange={p.onSeverityChange}
    onCategoryChange={p.onCategoryChange}
    onFileChange={p.onFileChange}
    onSearchChange={p.onSearchChange}
    onReset={p.onResetFilters}
    onSelectIndex={p.onSelectIssueIdx}
    onCloseDrillIn={p.onCloseDrillIn}
    onToggleFocus={p.onToggleFocus}
    onTriageAction={p.onTriageAction}
    onFixApplied={p.onFixApplied}
    onFilteredCountChange={p.onFilteredCountChange}
    onToast={p.onToast}
  />
)

const ActiveReportView: React.FC<WorkbenchMainProps & { report: SpaReport }> = (p) => {
  const { onFilterIssues } = p
  const handleInspectFile = useCallback((file: string) => onFilterIssues({ file }), [onFilterIssues])

  if (p.activeTab === 'overview') {
    return (
      <OverviewView
        report={p.report}
        onSelectFinding={p.onSelectFinding}
        onNavigateTab={p.onNavigateTab}
        onFilterIssues={p.onFilterIssues}
        onCopyAiPlan={p.onCopyAiPlan}
      />
    )
  }
  if (p.activeTab === 'issues') return <ReportIssuesTab {...p} />
  if (p.activeTab === 'codebase') return <CodebaseView report={p.report} onInspectFile={handleInspectFile} />
  if (p.activeTab === 'security') return <SecurityView report={p.report} onFilterIssues={p.onFilterIssues} />
  if (p.activeTab === 'packages') {
    return (
      <PackagesView
        report={p.report}
        editorScheme={p.editorScheme}
        vexOverrides={p.vexOverrides}
        onVexSaved={p.onVexSaved}
        onExportSbom={p.onExportSbom}
        onToast={p.onToast}
      />
    )
  }
  return null
}

const LoadErrorCard: React.FC<{ error: string; onChoose: () => void }> = ({ error, onChoose }) => (
  <div className="rg-card rounded-2xl p-8 text-center space-y-3">
    <ShieldAlert className="mx-auto h-8 w-8 text-rose-500" />
    <h2 className="text-base ui-strong text-[var(--ink-1)]">Could not load project analysis</h2>
    <p className="text-xs text-[var(--ink-3)] max-w-md mx-auto">{error}</p>
    <button type="button" onClick={onChoose} className="inline-flex h-8.5 items-center rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white cursor-pointer">
      Choose a Project
    </button>
  </div>
)

export const WorkbenchMain: React.FC<WorkbenchMainProps> = (p) => {
  const maxW = p.activeTab === 'issues' && p.isWideDesktop ? 'max-w-[1600px]' : 'max-w-[1220px]'
  const renderBody = () => {
    if (p.activeTab === 'portfolio') {
      return (
        <PortfolioView
          portfolio={p.portfolio}
          scanningPath={p.scanningPath}
          onRefresh={p.onRefreshPortfolio}
          onSelectRepo={p.onSelectPortfolioRepo}
          onScanStale={p.onScanStaleRepos}
        />
      )
    }
    if (p.loading) return <LoadingSkeleton />
    if (p.loadError) return <LoadErrorCard error={p.loadError} onChoose={p.onOpenPalette} />
    if (p.report) return <ActiveReportView {...p} report={p.report} />
    return null
  }

  return (
    <main className={`mx-auto w-full flex-1 px-4 sm:px-5 py-5 ${maxW}`}>
      <Suspense fallback={<ViewChunkFallback />}>{renderBody()}</Suspense>
    </main>
  )
}
