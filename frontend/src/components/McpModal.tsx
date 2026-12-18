import React, { useEffect, useState } from 'react'
import { Activity, Check, Copy, Cpu, Terminal, Wrench, X } from 'lucide-react'
import type { McpInfo, McpLiveEvent } from '../types'
import { getSessionToken } from '../lib/api'

interface McpModalProps {
  open: boolean
  info: McpInfo | null
  liveEvents: McpLiveEvent[]
  onClose: () => void
  onToast: (msg: string) => void
}

type ClientTab = 'antigravity' | 'claude' | 'cursor' | 'http'

export const McpModal: React.FC<McpModalProps> = ({ open, info, liveEvents, onClose, onToast }) => {
  const [clientTab, setClientTab] = useState<ClientTab>('antigravity')
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null

  const stdioEntry = info?.stdio_config || { command: 'repo-guard', args: ['mcp-serve'] }
  const httpUrl = info?.http_endpoint || 'http://127.0.0.1:18766/mcp'

  const snippets: Record<ClientTab, { label: string; hint: string; code: string }> = {
    antigravity: {
      label: 'Antigravity',
      hint: '~/.gemini/config/mcp_config.json (auto-registered via `repo-guard install-mcp`)',
      code: JSON.stringify({ mcpServers: { 'repo-guard': stdioEntry } }, null, 2),
    },
    claude: {
      label: 'Claude Code',
      hint: 'Project .mcp.json (`repo-guard install-mcp --target claude`)',
      code: JSON.stringify({ mcpServers: { 'repo-guard': stdioEntry } }, null, 2),
    },
    cursor: {
      label: 'Cursor',
      hint: '.cursor/mcp.json (`repo-guard install-mcp --target cursor`)',
      code: JSON.stringify({ mcpServers: { 'repo-guard': stdioEntry } }, null, 2),
    },
    http: {
      label: 'Streamable HTTP',
      hint: 'Authenticated JSON-RPC 2.0 endpoint hosted directly by this workbench (256-bit session bearer token)',
      code: JSON.stringify(
        {
          mcpServers: {
            'repo-guard-live': {
              url: httpUrl,
              headers: { Authorization: `Bearer ${getSessionToken() || '<session-token>'}` },
            },
          },
        },
        null,
        2
      ),
    },
  }

  const activeSnippet = snippets[clientTab]

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm px-4 pt-10 pb-8"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      role="dialog"
      aria-modal="true"
      aria-label="MCP Agent Runtime & Activity"
    >
      <div className="w-full max-w-[620px] max-h-[85vh] flex flex-col overflow-hidden rounded-2xl border rg-divider bg-[var(--l1)] shadow-2xl animate-fade-up">
        <div className="flex items-center justify-between border-b rg-divider px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-8.5 w-8.5 items-center justify-center rounded-xl bg-emerald-500/12 text-emerald-500 border border-emerald-500/25">
              <Cpu className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm ui-strong text-[var(--ink-1)]">MCP Agent Runtime &amp; Live Activity</h2>
              <p className="text-xs text-[var(--ink-3)]">
                {info?.tools.length || 8} deterministic tools · Stdio + Streamable HTTP ({httpUrl})
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close MCP modal"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="overflow-y-auto p-5 space-y-5">
          {/* Live SSE MCP Agent Call Feed */}
          <div>
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)] mb-2 flex items-center gap-1.5">
              <Activity className="h-3.5 w-3.5 text-emerald-500" />
              Live Agent Tool Calls ({liveEvents.length})
            </h3>
            {liveEvents.length === 0 ? (
              <div className="rg-surface-alt rounded-xl p-3 text-xs text-[var(--ink-3)]">
                Listening on <code className="font-mono text-[var(--ink-2)]">GET /api/mcp/events</code> — calls from Antigravity, Claude Code, Cursor, or HTTP MCP clients stream here in real time.
              </div>
            ) : (
              <div className="rg-surface-alt rounded-xl divide-y rg-divider max-h-36 overflow-y-auto">
                {[...liveEvents].reverse().map((ev) => (
                  <div key={ev.id} className="flex items-center justify-between gap-2 px-3 py-2 text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className={`h-1.5 w-1.5 rounded-full ${ev.ok ? 'bg-emerald-500' : 'bg-rose-500'}`} />
                      <span className="font-mono ui-label text-[var(--ink-1)] truncate">{ev.tool}</span>
                    </div>
                    <div className="flex items-center gap-2 shrink-0 font-mono text-[11px] text-[var(--ink-3)] tnum">
                      <span>{ev.duration_ms}ms</span>
                      <span>{ev.timestamp}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Client Config Snippets */}
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="inline-flex rounded-lg border rg-divider bg-[var(--l2)] p-0.5">
                {(['antigravity', 'claude', 'cursor', 'http'] as ClientTab[]).map((k) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setClientTab(k)}
                    className={`rounded-md px-2.5 py-1 text-xs ui-label cursor-pointer ${
                      clientTab === k ? 'bg-[var(--l1)] text-[var(--ink-1)] shadow-xs' : 'text-[var(--ink-3)]'
                    }`}
                  >
                    {snippets[k].label}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard?.writeText(activeSnippet.code).catch(() => {})
                  setCopied(true)
                  onToast(`Copied ${activeSnippet.label} MCP config`)
                  setTimeout(() => setCopied(false), 1500)
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border rg-divider bg-[var(--l2)] px-2.5 py-1 text-xs ui-label text-[var(--ink-2)] hover:text-[var(--ink-1)] cursor-pointer"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? 'Copied' : 'Copy JSON'}
              </button>
            </div>
            <p className="text-[11px] text-[var(--ink-3)] mb-2 flex items-center gap-1.5">
              <Terminal className="h-3 w-3 shrink-0" />
              {activeSnippet.hint}
            </p>
            <pre className="overflow-x-auto rounded-xl border rg-divider bg-[#0c0d11] p-3.5 font-mono text-[11.5px] leading-relaxed text-zinc-200">
              {activeSnippet.code}
            </pre>
          </div>

          {/* Exposed Tools */}
          <div>
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-3)] mb-2 flex items-center gap-1.5">
              <Wrench className="h-3.5 w-3.5" />
              Exposed Tools ({info?.tools.length || 0})
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {(info?.tools || []).map((t) => (
                <div key={t.name} className="rg-surface-alt rounded-xl p-3">
                  <div className="font-mono text-xs font-semibold text-indigo-400">{t.name}</div>
                  <p className="mt-1 text-[11.5px] text-[var(--ink-3)] line-clamp-2">{t.description}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
