import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { CheckCircle2, Loader2, ShieldAlert, Undo2 } from 'lucide-react'
import { authJsonHeaders } from './lib/api'
import type {
  EditorScheme,
  Finding,
  McpInfo,
  McpLiveEvent,
  PortfolioRepo,
  PortfolioSnapshot,
  ProjectSummary,
  ScanStageEvent,
  ScopeMode,
  ShortcutMode,
  SpaReport,
  TabId,
} from './types'
import {
  SECURITY_CATEGORIES,
  buildAiFixPlan,
  buildAiFixPrompt,
  buildEditorUrl,
  computeFileHotspots,
  exportCsvFindings,
  exportJsonReport,
  exportSbomArtifact,
  isFindingInGitDiff,
} from './lib/format'
import { Topbar } from './components/Topbar'
import { SidebarRail } from './components/SidebarRail'
import { CommandPalette, type PaletteAction } from './components/CommandPalette'
import { McpModal } from './components/McpModal'
import { ShortcutsModal } from './components/ShortcutsModal'
import { PortfolioView } from './views/PortfolioView'
import { OverviewView } from './views/OverviewView'
import { IssuesView } from './views/IssuesView'
import { CodebaseView } from './views/CodebaseView'
import { SecurityView } from './views/SecurityView'
import { PackagesView } from './views/PackagesView'

interface UndoState {
  label: string
  undo: () => Promise<void>
}

export const App: React.FC = () => {
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    try {
      const s = localStorage.getItem('repo-guard-theme')
      if (s === 'light' || s === 'dark') return s
    } catch { /* ignore */ }
    return 'dark'
  })
  const [shortcutMode, setShortcutMode] = useState<ShortcutMode>(() => {
    try {
      const s = localStorage.getItem('repo-guard-shortcuts')
      if (s === 'enabled' || s === 'alt' || s === 'off') return s
    } catch { /* ignore */ }
    return 'enabled'
  })
  const [editorScheme, setEditorScheme] = useState<EditorScheme>(() => {
    try {
      const s = localStorage.getItem('repo-guard-editor') as EditorScheme | null
      if (s && ['vscode', 'cursor', 'zed', 'windsurf', 'pycharm', 'webstorm'].includes(s)) return s
    } catch { /* ignore */ }
    return 'cursor'
  })

  // Dual-Viewport Macro Breakpoint (>= 1120px => Desktop Rail + Inline Split-Pane)
  const [isWideDesktop, setIsWideDesktop] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.matchMedia('(min-width: 1120px)').matches : false
  )
  const [railCollapsed, setRailCollapsed] = useState(false)
  const [focusMode, setFocusMode] = useState(false)

  useEffect(() => {
    const mq = window.matchMedia('(min-width: 1120px)')
    const onChange = () => setIsWideDesktop(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  // Data state
  const [report, setReport] = useState<SpaReport | null>(null)
  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [portfolio, setPortfolio] = useState<PortfolioSnapshot | null>(null)
  const [workspace, setWorkspace] = useState<string>('')
  const [mcpInfo, setMcpInfo] = useState<McpInfo | null>(null)
  const [mcpEvents, setMcpEvents] = useState<McpLiveEvent[]>([])

  // Scan & SSE streaming state
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [scanningPath, setScanningPath] = useState<string | null>(null)
  const [scanStages, setScanStages] = useState<ScanStageEvent[]>([])
  const [scanError, setScanError] = useState<string | null>(null)
  const [watchEnabled, setWatchEnabled] = useState<boolean>(true)
  const activeEventSource = useRef<EventSource | null>(null)

  // Navigation & overlays
  const [activeTab, setActiveTab] = useState<TabId>('overview')
  const [scopeMode, setScopeMode] = useState<ScopeMode>('full')
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [mcpOpen, setMcpOpen] = useState(false)
  const [shortcutsOpen, setShortcutsOpen] = useState(false)

  // Issues triage & inline inspector state
  const [severityFilter, setSeverityFilter] = useState('all')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [fileFilter, setFileFilter] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedIssueIdx, setSelectedIssueIdx] = useState(0)
  const [drillInOpen, setDrillInOpen] = useState(false)
  const filteredRef = useRef<Finding[]>([])

  // VEX local overrides
  const [vexOverrides, setVexOverrides] = useState<Record<string, string>>({})

  // Toast + 10s Undo support
  const [toast, setToast] = useState<{ msg: string; undo?: UndoState } | null>(null)
  const toastTimer = useRef<number | undefined>(undefined)

  const showToast = useCallback((msg: string, undo?: UndoState) => {
    setToast({ msg, undo })
    window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast(null), undo ? 9000 : 2600)
  }, [])

  // Persist theme, shortcuts, editor
  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    root.classList.toggle('light', theme === 'light')
    try { localStorage.setItem('repo-guard-theme', theme) } catch { /* ignore */ }
  }, [theme])
  useEffect(() => {
    try { localStorage.setItem('repo-guard-shortcuts', shortcutMode) } catch { /* ignore */ }
  }, [shortcutMode])
  useEffect(() => {
    try { localStorage.setItem('repo-guard-editor', editorScheme) } catch { /* ignore */ }
  }, [editorScheme])
  useEffect(() => {
    if (report) document.title = `repo-guard — ${report.project_name}`
  }, [report])

  const fetchProjects = useCallback(async () => {
    try {
      const res = await fetch('/api/projects', { cache: 'no-store' })
      if (!res.ok) return
      const data = await res.json()
      setWorkspace(data.workspace || '')
      setProjects(data.projects || [])
    } catch { /* ignore */ }
  }, [])

  const fetchPortfolio = useCallback(async () => {
    try {
      const res = await fetch('/api/portfolio', { cache: 'no-store' })
      if (res.ok) setPortfolio(await res.json())
    } catch { /* ignore */ }
  }, [])

  // Initial load + live MCP SSE subscription
  useEffect(() => {
    const qs = new URLSearchParams(window.location.search)
    const reqProj = qs.get('project')
    const url = reqProj ? `/api/report?project=${encodeURIComponent(reqProj)}` : '/api/report'

    fetchProjects()
    fetchPortfolio()
    fetch('/api/mcp-info')
      .then((r) => (r.ok ? r.json() : null))
      .then((d: McpInfo | null) => {
        if (d) {
          setMcpInfo(d)
          if (d.recent_events) setMcpEvents(d.recent_events)
        }
      })
      .catch(() => {})

    // Live SSE stream for MCP agent calls
    let mcpEs: EventSource | null = null
    try {
      mcpEs = new EventSource('/api/mcp/events')
      mcpEs.addEventListener('snapshot', (ev) => {
        try {
          const data = JSON.parse((ev as MessageEvent).data)
          if (Array.isArray(data.events)) setMcpEvents(data.events)
        } catch { /* ignore */ }
      })
      mcpEs.addEventListener('mcp_call', (ev) => {
        try {
          const item = JSON.parse((ev as MessageEvent).data) as McpLiveEvent
          setMcpEvents((prev) => [...prev.slice(-49), item])
        } catch { /* ignore */ }
      })
    } catch { /* ignore */ }

    // Live SSE stream for file-watcher auto-rescan
    let liveEs: EventSource | null = null
    try {
      liveEs = new EventSource('/api/live/events')
      liveEs.addEventListener('watch_state', (ev) => {
        try {
          const data = JSON.parse((ev as MessageEvent).data)
          if (typeof data.enabled === 'boolean') setWatchEnabled(data.enabled)
        } catch { /* ignore */ }
      })
      liveEs.addEventListener('live_update', (ev) => {
        try {
          const data = JSON.parse((ev as MessageEvent).data)
          if (data.report) {
            setReport((prev) => (!prev || prev.project_path === data.project_path ? data.report : prev))
            const first = Array.isArray(data.changed_files) && data.changed_files.length ? data.changed_files[0] : ''
            const count = Number(data.changed_count || 1)
            const ms = Number(data.duration_ms || 0)
            const label = count > 1 ? `${count} files changed` : first || 'file changed'
            showToast(`Live updated · ${label}${ms ? ` (${ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`})` : ''}`)
            fetchProjects()
            fetchPortfolio()
          }
        } catch { /* ignore */ }
      })
    } catch { /* ignore */ }

    setLoading(true)
    fetch(url, { cache: 'no-store' })
      .then(async (r) => {
        const d = await r.json()
        if (!r.ok || !d.ok) throw new Error(d.error || 'Failed to analyze project')
        return d as SpaReport
      })
      .then((data) => {
        setReport(data)
        setLoadError(null)
        fetchProjects()
        fetchPortfolio()
      })
      .catch((err) => setLoadError(String(err.message || err)))
      .finally(() => setLoading(false))

    return () => {
      mcpEs?.close()
      liveEs?.close()
      activeEventSource.current?.close()
    }
  }, [fetchProjects, fetchPortfolio, showToast])

  const handleToggleWatch = useCallback(async () => {
    const next = !watchEnabled
    setWatchEnabled(next)
    try {
      const res = await fetch('/api/watch', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({ enabled: next }),
      })
      if (res.ok) {
        const data = await res.json()
        setWatchEnabled(Boolean(data.watch_enabled))
        showToast(data.watch_enabled ? 'Live Watch enabled — auto-rescans on save' : 'Live Watch paused')
      }
    } catch {
      setWatchEnabled(!next)
    }
  }, [watchEnabled, showToast])

  // Streaming SSE Analysis Runner (`POST /api/scans` -> `EventSource('/api/scans/{id}/stream')`)
  const runStreamingScan = useCallback(
    async (
      path: string,
      opts: { include_sca: boolean; include_ai_guard: boolean; scan_history: boolean },
      switchToOverview = true
    ) => {
      activeEventSource.current?.close()
      setScanningPath(path)
      setScanError(null)
      setScanStages([])
      try {
        const startRes = await fetch('/api/scans', {
          method: 'POST',
          headers: authJsonHeaders(),
          body: JSON.stringify({ path, ...opts }),
        })
        const startData = await startRes.json()
        if (!startRes.ok || !startData.ok) throw new Error(startData.error || 'Failed to start scan')

        await new Promise<void>((resolve, reject) => {
          const es = new EventSource(startData.stream_url)
          activeEventSource.current = es

          es.addEventListener('stage', (ev) => {
            try {
              const stage = JSON.parse((ev as MessageEvent).data) as ScanStageEvent
              setScanStages((prev) => [...prev, stage])
            } catch { /* ignore */ }
          })

          es.addEventListener('scan_complete', (ev) => {
            es.close()
            try {
              const data = JSON.parse((ev as MessageEvent).data)
              if (data.report) {
                setReport(data.report)
                setVexOverrides({})
                setSeverityFilter('all')
                setCategoryFilter('all')
                setFileFilter('')
                setSearchQuery('')
                setSelectedIssueIdx(0)
                setDrillInOpen(false)
                if (switchToOverview) setActiveTab('overview')
                if (data.url) window.history.replaceState(null, '', data.url)
                showToast(
                  `Analyzed ${data.report.project_name} in ${(Number(data.report.duration_ms || 0) / 1000).toFixed(1)}s`
                )
              }
              if (data.projects) setProjects(data.projects)
              else fetchProjects()
              fetchPortfolio()
              setPaletteOpen(false)
              resolve()
            } catch (e) {
              reject(e)
            }
          })

          es.addEventListener('scan_error', (ev) => {
            es.close()
            try {
              const data = JSON.parse((ev as MessageEvent).data)
              reject(new Error(data.error || 'Scan failed'))
            } catch {
              reject(new Error('Scan failed'))
            }
          })

          es.onerror = () => {
            es.close()
            reject(new Error('Lost SSE connection during scan'))
          }
        })
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err)
        setScanError(msg)
        showToast(msg)
      } finally {
        setScanningPath(null)
      }
    },
    [fetchProjects, fetchPortfolio, showToast]
  )

  const handleRescan = useCallback(() => {
    if (!report || scanningPath) return
    runStreamingScan(
      report.project_path,
      {
        include_sca: !report.metadata?.sca_skipped,
        include_ai_guard: report.ai_guard?.enabled !== false,
        scan_history: false,
      },
      false
    )
  }, [report, scanningPath, runStreamingScan])

  // Atomic Closed-Loop Triage Action with 10s Undo Toast
  const handleTriageAction = useCallback(
    async (
      action: 'baseline' | 'snooze' | 'not_useful',
      items: Finding[],
      opts?: { reason?: string; days?: number }
    ) => {
      if (!report || !items.length) return
      const res = await fetch('/api/triage/action', {
        method: 'POST',
        headers: authJsonHeaders(),
        body: JSON.stringify({
          project: report.project_path,
          action,
          findings: items,
          reason: opts?.reason || '',
          days: opts?.days || 30,
        }),
      })
      const data = await res.json()
      if (!res.ok || !data.ok) {
        showToast(data.error || 'Triage action failed')
        return
      }
      if (data.report) setReport(data.report)
      const labelMap = {
        baseline: `Baselined ${items.length} ${items.length === 1 ? 'finding' : 'findings'}`,
        snooze: `Snoozed ${items.length} ${items.length === 1 ? 'finding' : 'findings'} (${opts?.days || 30}d)`,
        not_useful: `Dismissed ${items.length} & logged Tricorder FP telemetry`,
      }
      showToast(labelMap[action], {
        label: 'Undo',
        undo: async () => {
          const uRes = await fetch('/api/triage/action', {
            method: 'POST',
            headers: authJsonHeaders(),
            body: JSON.stringify({ project: report.project_path, action: 'unmute', findings: items }),
          })
          if (uRes.ok) {
            showToast('Undid triage action — re-scanning…')
            handleRescan()
          }
        },
      })
    },
    [report, showToast, handleRescan]
  )

  const openFilterIssues = useCallback(
    (opts: { severity?: string; category?: string; file?: string; query?: string; branchOnly?: boolean }) => {
      setSeverityFilter(opts.severity ?? 'all')
      setCategoryFilter(opts.category ?? 'all')
      setFileFilter(opts.file ?? '')
      setSearchQuery(opts.query ?? '')
      if (opts.branchOnly) setScopeMode('branch')
      setSelectedIssueIdx(0)
      setDrillInOpen(false)
      setActiveTab('issues')
    },
    []
  )

  const jumpToFinding = useCallback(
    (f: Finding) => {
      setSeverityFilter('all')
      setCategoryFilter('all')
      setFileFilter('')
      setSearchQuery('')
      setScopeMode('full')
      setActiveTab('issues')
      const idx = (report?.findings || []).indexOf(f)
      setSelectedIssueIdx(idx >= 0 ? idx : 0)
      setDrillInOpen(!isWideDesktop)
    },
    [report, isWideDesktop]
  )

  const branchFindingCount = useMemo(() => {
    if (!report?.git_diff?.available) return 0
    return (report.findings || []).filter((f) => isFindingInGitDiff(f, report.git_diff)).length
  }, [report])

  const counts = useMemo(() => {
    const findings = report?.findings || []
    return {
      issues: findings.length,
      files: report ? computeFileHotspots(report).length : 0,
      security: findings.filter((f) => SECURITY_CATEGORIES.has(f.category)).length,
      packages: report?.sbom?.components?.length || 0,
      repos: portfolio?.summary.total_repos ?? projects.filter((p) => p.has_code_markers).length,
      blockers: findings.filter((f) => f.severity === 'high' && f.category !== 'structure').length,
    }
  }, [report, portfolio, projects])

  // Unified Command Registry for ⌘K Palette
  const paletteActions: PaletteAction[] = useMemo(
    () => [
      { id: 'rescan', label: 'Run Live Streaming Re-Scan', shortcut: 'r', run: handleRescan },
      {
        id: 'scope',
        label: scopeMode === 'branch' ? 'Switch to Full Repo Scope' : 'Switch to Branch Diff Scope',
        shortcut: 'd',
        run: () => setScopeMode((s) => (s === 'branch' ? 'full' : 'branch')),
      },
      { id: 'portfolio', label: 'Open Workspace Portfolio', shortcut: 'g w', run: () => setActiveTab('portfolio') },
      {
        id: 'ai-plan',
        label: 'Copy AI Fix Plan',
        run: () => {
          if (!report) return
          navigator.clipboard?.writeText(buildAiFixPlan(report)).catch(() => {})
          showToast(`Copied AI Fix Plan (${(report.findings || []).length} issues)`)
        },
      },
      {
        id: 'eu-cra',
        label: 'Export EU CRA CycloneDX 1.6 SBOM (BSI)',
        run: () => {
          if (!report) return
          exportSbomArtifact(report, 'eu-cra', vexOverrides)
          showToast('Downloaded EU CRA SBOM')
        },
      },
      { id: 'theme', label: `Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Theme`, run: () => setTheme((t) => (t === 'dark' ? 'light' : 'dark')) },
      { id: 'shortcuts', label: 'Shortcuts, IDE Deep-Link & WCAG Preferences', shortcut: '?', run: () => setShortcutsOpen(true) },
    ],
    [handleRescan, scopeMode, report, vexOverrides, theme, showToast]
  )

  // WCAG 2.1.4-Compliant Keyboard Engine (g-chords, j/k, d, r, [, z, e, o, c, ?, ⌘K)
  const chordPrefix = useRef<{ key: string; ts: number } | null>(null)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen((v) => !v)
        return
      }
      const target = e.target as HTMLElement | null
      const tag = target?.tagName?.toLowerCase()
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || target?.isContentEditable) return
      if (paletteOpen || mcpOpen || shortcutsOpen) return

      if (e.key === 'Escape') {
        if (focusMode) {
          setFocusMode(false)
          return
        }
        if (drillInOpen) {
          setDrillInOpen(false)
          return
        }
      }

      if (e.key === '?') {
        e.preventDefault()
        setShortcutsOpen(true)
        return
      }

      // Enforce WCAG 2.1.4 Single-Key Shortcut preference!
      if (shortcutMode === 'off') return
      if (shortcutMode === 'alt' && !e.altKey) return
      if (shortcutMode === 'enabled' && (e.metaKey || e.ctrlKey || e.altKey)) return

      const k = e.key.toLowerCase()
      const now = Date.now()
      if (chordPrefix.current && chordPrefix.current.key === 'g' && now - chordPrefix.current.ts < 550) {
        chordPrefix.current = null
        const chordMap: Record<string, TabId> = {
          w: 'portfolio',
          o: 'overview',
          i: 'issues',
          c: 'codebase',
          s: 'security',
          p: 'packages',
        }
        if (chordMap[k]) {
          e.preventDefault()
          setActiveTab(chordMap[k])
          return
        }
      }
      if (k === 'g') {
        chordPrefix.current = { key: 'g', ts: now }
        return
      }

      if (k === '[') {
        e.preventDefault()
        setRailCollapsed((v) => !v)
      } else if (k === 'z' && activeTab === 'issues') {
        e.preventDefault()
        setFocusMode((v) => !v)
      } else if (k === 'd' && report?.git_diff?.available) {
        e.preventDefault()
        setScopeMode((s) => (s === 'branch' ? 'full' : 'branch'))
      } else if (k === 'r') {
        e.preventDefault()
        handleRescan()
      } else if (k === '/') {
        e.preventDefault()
        setActiveTab('issues')
        setTimeout(() => document.getElementById('spa-issue-search')?.focus(), 40)
      } else if (activeTab === 'issues' && filteredRef.current.length > 0) {
        const list = filteredRef.current
        if (k === 'j') {
          e.preventDefault()
          setSelectedIssueIdx((i) => Math.min(list.length - 1, i + 1))
        } else if (k === 'k') {
          e.preventDefault()
          setSelectedIssueIdx((i) => Math.max(0, i - 1))
        } else if (e.key === 'Enter' && !isWideDesktop) {
          e.preventDefault()
          setDrillInOpen(true)
        } else if (k === 'c') {
          const cur = list[selectedIssueIdx]
          if (cur) {
            navigator.clipboard?.writeText(buildAiFixPrompt(cur)).catch(() => {})
            showToast('Copied AI fix prompt')
          }
        } else if (k === 'o' && report) {
          const cur = list[selectedIssueIdx]
          if (cur) {
            window.location.href = buildEditorUrl(editorScheme, report.project_path, cur.file, cur.line)
            showToast(`Opening in ${editorScheme}…`)
          }
        } else if (k === 'e') {
          const cur = list[selectedIssueIdx]
          if (cur) handleTriageAction('baseline', [cur], { reason: 'Baselined via keyboard (e)' })
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [
    paletteOpen,
    mcpOpen,
    shortcutsOpen,
    focusMode,
    drillInOpen,
    shortcutMode,
    activeTab,
    report,
    isWideDesktop,
    selectedIssueIdx,
    editorScheme,
    handleRescan,
    handleTriageAction,
    showToast,
  ])

  const handleSelectPortfolioRepo = (repo: PortfolioRepo) => {
    if (repo.scanned && repo.path !== report?.project_path) {
      setLoading(true)
      fetch(`/api/report?project=${encodeURIComponent(repo.path)}`, { cache: 'no-store' })
        .then((r) => r.json())
        .then((d: SpaReport) => {
          if (d.ok) {
            setReport(d)
            setActiveTab('overview')
            window.history.replaceState(null, '', `/?project=${encodeURIComponent(repo.path)}`)
          }
        })
        .finally(() => setLoading(false))
    } else if (!repo.scanned) {
      runStreamingScan(repo.path, { include_sca: true, include_ai_guard: true, scan_history: false }, true)
    } else {
      setActiveTab('overview')
    }
  }

  return (
    <div className="app-bg min-h-screen flex">
      {/* Desktop Inverted-L Collapsible Navigation Rail (>= 1120px, hidden in Focus Mode) */}
      {isWideDesktop && !focusMode && (
        <SidebarRail
          collapsed={railCollapsed}
          activeTab={activeTab}
          onTabChange={(t) => setActiveTab(t)}
          onQuickFilter={openFilterIssues}
          onOpenMcp={() => setMcpOpen(true)}
          counts={counts}
          mcpEventCount={mcpEvents.length}
        />
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <Topbar
          report={report}
          activeTab={activeTab}
          onTabChange={(t) => {
            setActiveTab(t)
            setFocusMode(false)
          }}
          scopeMode={scopeMode}
          onScopeChange={setScopeMode}
          branchFindingCount={branchFindingCount}
          isWideDesktop={isWideDesktop}
          railCollapsed={railCollapsed}
          onToggleRail={() => setRailCollapsed((v) => !v)}
          isScanning={Boolean(scanningPath)}
          scanStages={scanStages}
          watchEnabled={watchEnabled}
          onToggleWatch={handleToggleWatch}
          mcpEventCount={mcpEvents.length}
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
          onOpenPalette={() => {
            setScanError(null)
            fetchProjects()
            setPaletteOpen(true)
          }}
          onOpenMcp={() => setMcpOpen(true)}
          onOpenShortcuts={() => setShortcutsOpen(true)}
          onRescan={handleRescan}
          onExportJson={() => {
            if (!report) return
            exportJsonReport(report)
            showToast('Downloaded JSON report')
          }}
          onExportCsv={() => {
            if (!report) return
            exportCsvFindings(report, report.findings || [])
            showToast('Downloaded CSV findings')
          }}
          onCopyAiPlan={() => {
            if (!report) return
            navigator.clipboard?.writeText(buildAiFixPlan(report)).catch(() => {})
            showToast(`Copied AI Fix Plan (${(report.findings || []).length} issues)`)
          }}
          onExportSbom={(fmt) => {
            if (!report) return
            exportSbomArtifact(report, fmt, vexOverrides)
            showToast(`Downloaded ${fmt.toUpperCase()} artifact`)
          }}
          counts={counts}
        />

        <main className={`mx-auto w-full flex-1 px-4 sm:px-5 py-5 ${activeTab === 'issues' && isWideDesktop ? 'max-w-[1600px]' : 'max-w-[1220px]'}`}>
          {activeTab === 'portfolio' ? (
            <PortfolioView
              portfolio={portfolio}
              scanningPath={scanningPath}
              onRefresh={fetchPortfolio}
              onSelectRepo={handleSelectPortfolioRepo}
              onScanStale={async (repos) => {
                for (const r of repos) {
                  await runStreamingScan(r.path, { include_sca: true, include_ai_guard: true, scan_history: false }, false)
                }
              }}
            />
          ) : loading ? (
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
          ) : loadError ? (
            <div className="rg-card rounded-2xl p-8 text-center space-y-3">
              <ShieldAlert className="mx-auto h-8 w-8 text-rose-500" />
              <h2 className="text-base ui-strong text-[var(--ink-1)]">Could not load project analysis</h2>
              <p className="text-xs text-[var(--ink-3)] max-w-md mx-auto">{loadError}</p>
              <button
                type="button"
                onClick={() => setPaletteOpen(true)}
                className="inline-flex h-8.5 items-center rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white cursor-pointer"
              >
                Choose a Project
              </button>
            </div>
          ) : report ? (
            <>
              {activeTab === 'overview' && (
                <OverviewView
                  report={report}
                  onSelectFinding={jumpToFinding}
                  onNavigateTab={setActiveTab}
                  onFilterIssues={openFilterIssues}
                  onCopyAiPlan={() => {
                    navigator.clipboard?.writeText(buildAiFixPlan(report)).catch(() => {})
                    showToast(`Copied AI Fix Plan (${(report.findings || []).length} issues)`)
                  }}
                />
              )}
              {activeTab === 'issues' && (
                <IssuesView
                  findings={report.findings || []}
                  projectPath={report.project_path}
                  gitDiff={report.git_diff}
                  scopeMode={scopeMode}
                  editorScheme={editorScheme}
                  isWideDesktop={isWideDesktop}
                  focusMode={focusMode}
                  selectedIndex={selectedIssueIdx}
                  drillInOpen={drillInOpen}
                  severityFilter={severityFilter}
                  categoryFilter={categoryFilter}
                  fileFilter={fileFilter}
                  searchQuery={searchQuery}
                  onSeverityChange={setSeverityFilter}
                  onCategoryChange={setCategoryFilter}
                  onFileChange={setFileFilter}
                  onSearchChange={setSearchQuery}
                  onReset={() => {
                    setSeverityFilter('all')
                    setCategoryFilter('all')
                    setFileFilter('')
                    setSearchQuery('')
                  }}
                  onSelectIndex={(idx, openDrill) => {
                    setSelectedIssueIdx(idx)
                    if (openDrill !== undefined) setDrillInOpen(openDrill)
                  }}
                  onCloseDrillIn={() => setDrillInOpen(false)}
                  onToggleFocus={() => setFocusMode((v) => !v)}
                  onTriageAction={handleTriageAction}
                  onFixApplied={(revertId, file, verifiedClean) => {
                    showToast(
                      verifiedClean ? `Fixed & verified ${file}` : `Patched ${file} — review remaining notes`,
                      {
                        label: 'Undo Patch',
                        undo: async () => {
                          await fetch('/api/autofix/revert', {
                            method: 'POST',
                            headers: authJsonHeaders(),
                            body: JSON.stringify({ revert_id: revertId }),
                          })
                          showToast(`Reverted ${file}`)
                          handleRescan()
                        },
                      }
                    )
                    handleRescan()
                  }}
                  onFilteredCountChange={(list) => {
                    filteredRef.current = list
                  }}
                  onToast={(m) => showToast(m)}
                />
              )}
              {activeTab === 'codebase' && (
                <CodebaseView report={report} onInspectFile={(file) => openFilterIssues({ file })} />
              )}
              {activeTab === 'security' && (
                <SecurityView report={report} onFilterIssues={openFilterIssues} />
              )}
              {activeTab === 'packages' && (
                <PackagesView
                  report={report}
                  editorScheme={editorScheme}
                  vexOverrides={vexOverrides}
                  onVexSaved={(updated, cid, status) => {
                    if (updated) setReport(updated)
                    setVexOverrides((prev) => ({ ...prev, [cid]: status }))
                  }}
                  onExportSbom={(fmt) => {
                    exportSbomArtifact(report, fmt, vexOverrides)
                    showToast(`Downloaded ${fmt.toUpperCase()} artifact`)
                  }}
                  onToast={(m) => showToast(m)}
                />
              )}
            </>
          ) : null}
        </main>
      </div>

      {/* Universal ⌘K Command Palette */}
      <CommandPalette
        open={paletteOpen}
        workspace={workspace}
        projects={projects}
        findings={report?.findings || []}
        actions={paletteActions}
        scanningPath={scanningPath}
        error={scanError}
        onClose={() => setPaletteOpen(false)}
        onAnalyze={(path, opts) => runStreamingScan(path, opts, true)}
        onJumpFinding={jumpToFinding}
        onJumpFile={(file) => openFilterIssues({ file })}
      />

      {/* MCP Runtime & Live Agent Activity */}
      <McpModal
        open={mcpOpen}
        info={mcpInfo}
        liveEvents={mcpEvents}
        onClose={() => setMcpOpen(false)}
        onToast={(m) => showToast(m)}
      />

      {/* Shortcuts & WCAG 2.1.4 Preferences */}
      <ShortcutsModal
        open={shortcutsOpen}
        shortcutMode={shortcutMode}
        editorScheme={editorScheme}
        onShortcutModeChange={setShortcutMode}
        onEditorSchemeChange={setEditorScheme}
        onClose={() => setShortcutsOpen(false)}
      />

      {/* Crisp Floating Toast with 1-Click Undo */}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-4 right-4 z-50 inline-flex items-center gap-2.5 rounded-xl border rg-divider bg-zinc-900 dark:bg-zinc-100 px-3.5 py-2 text-xs font-medium text-white dark:text-zinc-950 shadow-2xl animate-fade-up"
        >
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 dark:text-emerald-600 shrink-0" />
          <span>{toast.msg}</span>
          {toast.undo && (
            <button
              type="button"
              onClick={async () => {
                const fn = toast.undo!.undo
                setToast(null)
                await fn()
              }}
              className="ml-1 inline-flex items-center gap-1 rounded-md bg-white/15 dark:bg-black/12 px-2 py-0.5 text-[11px] font-semibold hover:bg-white/25 cursor-pointer"
            >
              <Undo2 className="h-3 w-3" />
              {toast.undo.label}
            </button>
          )}
        </div>
      )}
    </div>
  )
}
