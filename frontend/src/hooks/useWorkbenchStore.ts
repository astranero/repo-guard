import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { authJsonHeaders } from '../lib/api'
import type {
  Finding,
  McpInfo,
  McpLiveEvent,
  PortfolioRepo,
  PortfolioSnapshot,
  ProjectSummary,
  ScanStageEvent,
  SpaReport,
} from '../types'
import type { UndoState } from '../components/WorkbenchToast'

export interface ScanOpts {
  include_sca: boolean
  include_ai_guard: boolean
  scan_history: boolean
}

function subscribeMcpStream(onSnapshot: (e: McpLiveEvent[]) => void, onCall: (e: McpLiveEvent) => void): EventSource | null {
  try {
    const es = new EventSource('/api/mcp/events')
    es.addEventListener('snapshot', (ev) => {
      try { const d = JSON.parse((ev as MessageEvent).data); if (Array.isArray(d.events)) onSnapshot(d.events) } catch { /* ignore */ }
    })
    es.addEventListener('mcp_call', (ev) => {
      try { onCall(JSON.parse((ev as MessageEvent).data) as McpLiveEvent) } catch { /* ignore */ }
    })
    return es
  } catch {
    return null
  }
}

function subscribeLiveWatchStream(
  onWatchState: (enabled: boolean) => void,
  onLiveUpdate: (data: Record<string, unknown>) => void
): EventSource | null {
  try {
    const es = new EventSource('/api/live/events')
    es.addEventListener('watch_state', (ev) => {
      try { const d = JSON.parse((ev as MessageEvent).data); if (typeof d.enabled === 'boolean') onWatchState(d.enabled) } catch { /* ignore */ }
    })
    es.addEventListener('live_update', (ev) => {
      try { onLiveUpdate(JSON.parse((ev as MessageEvent).data)) } catch { /* ignore */ }
    })
    return es
  } catch {
    return null
  }
}

function streamScanEvents(
  streamUrl: string,
  ref: React.MutableRefObject<EventSource | null>,
  onStage: (s: ScanStageEvent) => void
): Promise<{ report?: SpaReport; projects?: ProjectSummary[]; url?: string }> {
  return new Promise((resolve, reject) => {
    const es = new EventSource(streamUrl)
    ref.current = es
    es.addEventListener('stage', (ev) => {
      try { onStage(JSON.parse((ev as MessageEvent).data) as ScanStageEvent) } catch { /* ignore */ }
    })
    es.addEventListener('scan_complete', (ev) => {
      es.close()
      try { resolve(JSON.parse((ev as MessageEvent).data)) } catch (e) { reject(e) }
    })
    es.addEventListener('scan_error', (ev) => {
      es.close()
      try { reject(new Error(JSON.parse((ev as MessageEvent).data).error || 'Scan failed')) } catch { reject(new Error('Scan failed')) }
    })
    es.onerror = () => { es.close(); reject(new Error('Lost SSE connection during scan')) }
  })
}

function formatLiveToast(data: Record<string, unknown>): string {
  const changed = Array.isArray(data.changed_files) ? data.changed_files : []
  const count = Number(data.changed_count || 1)
  const ms = Number(data.duration_ms || 0)
  const label = count > 1 ? `${count} files changed` : String(changed[0] || 'file changed')
  const dur = ms ? ` (${ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`})` : ''
  return `Live updated · ${label}${dur}`
}

async function fetchInitialReport(url: string): Promise<SpaReport> {
  const r = await fetch(url, { cache: 'no-store' })
  const d = await r.json()
  if (!r.ok || !d.ok) throw new Error(d.error || 'Failed to analyze project')
  return d as SpaReport
}

async function postTriageAction(
  projectPath: string,
  action: 'baseline' | 'snooze' | 'not_useful' | 'unmute',
  items: Finding[],
  opts?: { reason?: string; days?: number }
) {
  const res = await fetch('/api/triage/action', {
    method: 'POST',
    headers: authJsonHeaders(),
    body: JSON.stringify({ project: projectPath, action, findings: items, reason: opts?.reason || '', days: opts?.days || 30 }),
  })
  return { ok: res.ok, data: await res.json() }
}

function triageToastLabel(action: 'baseline' | 'snooze' | 'not_useful', count: number, days = 30): string {
  const noun = count === 1 ? 'finding' : 'findings'
  if (action === 'baseline') return `Baselined ${count} ${noun}`
  if (action === 'snooze') return `Snoozed ${count} ${noun} (${days}d)`
  return `Dismissed ${count} & logged Tricorder FP telemetry`
}

async function fetchProjectsApi(): Promise<{ workspace: string; projects: ProjectSummary[] } | null> {
  try {
    const res = await fetch('/api/projects', { cache: 'no-store' })
    if (!res.ok) return null
    const data = await res.json()
    return { workspace: data.workspace || '', projects: data.projects || [] }
  } catch {
    return null
  }
}

async function fetchPortfolioApi(): Promise<PortfolioSnapshot | null> {
  try {
    const res = await fetch('/api/portfolio', { cache: 'no-store' })
    return res.ok ? ((await res.json()) as PortfolioSnapshot) : null
  } catch {
    return null
  }
}

async function fetchMcpInfoApi(): Promise<McpInfo | null> {
  try {
    const res = await fetch('/api/mcp-info')
    return res.ok ? ((await res.json()) as McpInfo) : null
  } catch {
    return null
  }
}

async function executeStreamingScan(
  path: string,
  opts: ScanOpts,
  esRef: React.MutableRefObject<EventSource | null>,
  onStage: (s: ScanStageEvent) => void
) {
  const startRes = await fetch('/api/scans', { method: 'POST', headers: authJsonHeaders(), body: JSON.stringify({ path, ...opts }) })
  const startData = await startRes.json()
  if (!startRes.ok || !startData.ok) throw new Error(startData.error || 'Failed to start scan')
  return streamScanEvents(startData.stream_url, esRef, onStage)
}

function mergeLiveReport(prev: SpaReport | null, data: Record<string, unknown>): SpaReport | null {
  if (!prev || prev.project_path === data.project_path) return data.report as SpaReport
  return prev
}

function useInitialBootstrap(deps: {
  activeEs: React.MutableRefObject<EventSource | null>
  setReport: React.Dispatch<React.SetStateAction<SpaReport | null>>
  setLoading: (v: boolean) => void
  setLoadError: (v: string | null) => void
  setMcpInfo: (v: McpInfo) => void
  setMcpEvents: React.Dispatch<React.SetStateAction<McpLiveEvent[]>>
  setWatchEnabled: (v: boolean) => void
  fetchProjects: () => Promise<void>
  fetchPortfolio: () => Promise<void>
  showToast: (msg: string, undo?: UndoState) => void
}) {
  const { activeEs, setReport, setLoading, setLoadError, setMcpInfo, setMcpEvents, setWatchEnabled, fetchProjects, fetchPortfolio, showToast } = deps
  useEffect(() => {
    const reqProj = new URLSearchParams(window.location.search).get('project')
    const url = reqProj ? `/api/report?project=${encodeURIComponent(reqProj)}` : '/api/report'
    const refreshMeta = () => { fetchProjects(); fetchPortfolio() }
    refreshMeta()
    fetchMcpInfoApi().then((d) => {
      if (!d) return
      setMcpInfo(d)
      if (d.recent_events) setMcpEvents(d.recent_events)
    })

    const mcpEs = subscribeMcpStream(setMcpEvents, (item) => setMcpEvents((prev) => [...prev.slice(-49), item]))
    const liveEs = subscribeLiveWatchStream(setWatchEnabled, (data) => {
      if (!data.report) return
      setReport((prev) => mergeLiveReport(prev, data))
      showToast(formatLiveToast(data))
      refreshMeta()
    })

    setLoading(true)
    fetchInitialReport(url)
      .then((data) => { setReport(data); setLoadError(null); refreshMeta() })
      .catch((err) => setLoadError(String(err.message || err)))
      .finally(() => setLoading(false))

    return () => { mcpEs?.close(); liveEs?.close(); activeEs.current?.close() }
  }, [activeEs, fetchProjects, fetchPortfolio, setLoadError, setLoading, setMcpEvents, setMcpInfo, setReport, setWatchEnabled, showToast])
}

function useWatchControl(showToast: (msg: string) => void) {
  const [watchEnabled, setWatchEnabled] = useState(true)
  const watchRef = useRef(watchEnabled)
  watchRef.current = watchEnabled

  const handleToggleWatch = useCallback(async () => {
    const next = !watchRef.current
    setWatchEnabled(next)
    try {
      const res = await fetch('/api/watch', { method: 'POST', headers: authJsonHeaders(), body: JSON.stringify({ enabled: next }) })
      if (!res.ok) return
      const data = await res.json()
      setWatchEnabled(Boolean(data.watch_enabled))
      showToast(data.watch_enabled ? 'Live Watch enabled — auto-rescans on save' : 'Live Watch paused')
    } catch {
      setWatchEnabled(!next)
    }
  }, [showToast])

  return useMemo(() => ({ watchEnabled, setWatchEnabled, handleToggleWatch }), [watchEnabled, handleToggleWatch])
}

function useStreamingScanner(deps: {
  activeEs: React.MutableRefObject<EventSource | null>
  setReport: (r: SpaReport) => void
  setProjects: (p: ProjectSummary[]) => void
  fetchProjects: () => Promise<void>
  fetchPortfolio: () => Promise<void>
  showToast: (msg: string) => void
  onAfterScanReport: (report: SpaReport, switchToOverview: boolean) => void
}) {
  const [scanningPath, setScanningPath] = useState<string | null>(null)
  const [scanStages, setScanStages] = useState<ScanStageEvent[]>([])
  const [scanError, setScanError] = useState<string | null>(null)
  const { activeEs, setReport, setProjects, fetchProjects, fetchPortfolio, showToast, onAfterScanReport } = deps

  const runStreamingScan = useCallback(
    async (path: string, opts: ScanOpts, switchToOverview = true) => {
      activeEs.current?.close()
      setScanningPath(path)
      setScanError(null)
      setScanStages([])
      try {
        const data = await executeStreamingScan(path, opts, activeEs, (stage) => setScanStages((prev) => [...prev, stage]))
        if (data.report) {
          setReport(data.report)
          if (data.url) window.history.replaceState(null, '', data.url)
          onAfterScanReport(data.report, switchToOverview)
          showToast(`Analyzed ${data.report.project_name} in ${(Number(data.report.duration_ms || 0) / 1000).toFixed(1)}s`)
        }
        if (data.projects) setProjects(data.projects)
        else fetchProjects()
        fetchPortfolio()
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err)
        setScanError(msg)
        showToast(msg)
      } finally {
        setScanningPath(null)
      }
    },
    [activeEs, fetchProjects, fetchPortfolio, onAfterScanReport, setProjects, setReport, showToast]
  )

  return useMemo(
    () => ({ scanningPath, scanStages, scanError, setScanError, runStreamingScan }),
    [scanningPath, scanStages, scanError, runStreamingScan]
  )
}

function useTriageHandler(
  report: SpaReport | null,
  setReport: (r: SpaReport) => void,
  showToast: (msg: string, undo?: UndoState) => void,
  handleRescan: () => void
) {
  return useCallback(
    async (action: 'baseline' | 'snooze' | 'not_useful', items: Finding[], opts?: { reason?: string; days?: number }) => {
      if (!report || !items.length) return
      const { ok, data } = await postTriageAction(report.project_path, action, items, opts)
      if (!ok || !data.ok) { showToast(data.error || 'Triage action failed'); return }
      if (data.report) setReport(data.report)
      showToast(triageToastLabel(action, items.length, opts?.days), {
        label: 'Undo',
        undo: async () => {
          const u = await postTriageAction(report.project_path, 'unmute', items)
          if (u.ok) { showToast('Undid triage action — re-scanning…'); handleRescan() }
        },
      })
    },
    [report, setReport, showToast, handleRescan]
  )
}

function usePortfolioSelector(
  reportPath: string | undefined,
  setLoading: (v: boolean) => void,
  setReport: (r: SpaReport) => void,
  runStreamingScan: (path: string, opts: ScanOpts, switchToOverview?: boolean) => Promise<void>
) {
  return useCallback(
    (repo: PortfolioRepo, onSwitchOverview: () => void) => {
      if (!repo.scanned) {
        runStreamingScan(repo.path, { include_sca: true, include_ai_guard: true, scan_history: false }, true)
        return
      }
      if (repo.path === reportPath) { onSwitchOverview(); return }
      setLoading(true)
      fetchInitialReport(`/api/report?project=${encodeURIComponent(repo.path)}`)
        .then((d) => { setReport(d); onSwitchOverview(); window.history.replaceState(null, '', `/?project=${encodeURIComponent(repo.path)}`) })
        .catch(() => {})
        .finally(() => setLoading(false))
    },
    [reportPath, runStreamingScan, setLoading, setReport]
  )
}

function useWorkspaceMetadata() {
  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [portfolio, setPortfolio] = useState<PortfolioSnapshot | null>(null)
  const [workspace, setWorkspace] = useState('')

  const fetchProjects = useCallback(async () => {
    const res = await fetchProjectsApi()
    if (res) { setWorkspace(res.workspace); setProjects(res.projects) }
  }, [])

  const fetchPortfolio = useCallback(async () => {
    const data = await fetchPortfolioApi()
    if (data) setPortfolio(data)
  }, [])

  return { projects, setProjects, portfolio, workspace, fetchProjects, fetchPortfolio }
}

export function useWorkbenchStore(
  showToast: (msg: string, undo?: UndoState) => void,
  onAfterScanReport: (report: SpaReport, switchToOverview: boolean) => void
) {
  const [report, setReport] = useState<SpaReport | null>(null)
  const [mcpInfo, setMcpInfo] = useState<McpInfo | null>(null)
  const [mcpEvents, setMcpEvents] = useState<McpLiveEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const activeEs = useRef<EventSource | null>(null)
  const { projects, setProjects, portfolio, workspace, fetchProjects, fetchPortfolio } = useWorkspaceMetadata()

  useEffect(() => { if (report) document.title = `repo-guard — ${report.project_name}` }, [report])

  const { watchEnabled, setWatchEnabled, handleToggleWatch } = useWatchControl(showToast)
  useInitialBootstrap({
    activeEs, setReport, setLoading, setLoadError, setMcpInfo, setMcpEvents,
    setWatchEnabled, fetchProjects, fetchPortfolio, showToast,
  })

  const { scanningPath, scanStages, scanError, setScanError, runStreamingScan } = useStreamingScanner({
    activeEs, setReport, setProjects, fetchProjects, fetchPortfolio, showToast, onAfterScanReport,
  })

  const handleRescan = useCallback(() => {
    if (!report || scanningPath) return
    runStreamingScan(
      report.project_path,
      { include_sca: !report.metadata?.sca_skipped, include_ai_guard: report.ai_guard?.enabled !== false, scan_history: false },
      false
    )
  }, [report, scanningPath, runStreamingScan])

  const handleTriageAction = useTriageHandler(report, setReport, showToast, handleRescan)
  const selectPortfolioRepo = usePortfolioSelector(report?.project_path, setLoading, setReport, runStreamingScan)

  return useMemo(
    () => ({
      report, setReport, projects, portfolio, workspace, mcpInfo, mcpEvents, loading, loadError,
      scanningPath, scanStages, scanError, setScanError, watchEnabled,
      fetchProjects, fetchPortfolio, handleToggleWatch,
      runStreamingScan, handleRescan, handleTriageAction, selectPortfolioRepo,
    }),
    [
      report, projects, portfolio, workspace, mcpInfo, mcpEvents, loading, loadError,
      scanningPath, scanStages, scanError, setScanError, watchEnabled,
      fetchProjects, fetchPortfolio, handleToggleWatch,
      runStreamingScan, handleRescan, handleTriageAction, selectPortfolioRepo,
    ]
  )
}
