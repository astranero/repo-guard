import React from 'react'
import {
  AlertCircle,
  Boxes,
  Cpu,
  FolderKanban,
  GitBranch,
  LayoutDashboard,
  ListChecks,
  Package,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import type { TabId } from '../types'

interface SidebarRailProps {
  collapsed: boolean
  activeTab: TabId
  onTabChange: (tab: TabId) => void
  onQuickFilter: (opts: { severity?: string; category?: string; branchOnly?: boolean }) => void
  onOpenMcp: () => void
  counts: { issues: number; files: number; security: number; packages: number; repos: number; blockers: number }
  mcpEventCount: number
}

export const SidebarRail: React.FC<SidebarRailProps> = ({
  collapsed,
  activeTab,
  onTabChange,
  onQuickFilter,
  onOpenMcp,
  counts,
  mcpEventCount,
}) => {
  const navItems: Array<{ id: TabId; label: string; icon: React.ComponentType<{ className?: string }>; count?: number; chord: string }> = [
    { id: 'portfolio', label: 'Portfolio', icon: FolderKanban, count: counts.repos, chord: 'g w' },
    { id: 'overview', label: 'Overview', icon: LayoutDashboard, chord: 'g o' },
    { id: 'issues', label: 'Triage Queue', icon: ListChecks, count: counts.issues, chord: 'g i' },
    { id: 'codebase', label: 'System Map', icon: Boxes, count: counts.files, chord: 'g c' },
    { id: 'security', label: 'Security & AI', icon: ShieldCheck, count: counts.security, chord: 'g s' },
    { id: 'packages', label: 'Supply Chain', icon: Package, count: counts.packages, chord: 'g p' },
  ]

  return (
    <aside
      aria-label="Primary navigation"
      className={`shrink-0 border-r rg-divider bg-[var(--l0)] flex flex-col justify-between transition-[width] duration-150 ${
        collapsed ? 'w-[54px]' : 'w-[210px]'
      }`}
    >
      <div className="p-2 space-y-4">
        {/* Brand */}
        <div className={`flex items-center gap-2.5 px-2 py-1.5 ${collapsed ? 'justify-center' : ''}`}>
          <div className="flex h-6.5 w-6.5 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
            <ShieldCheck className="h-3.5 w-3.5" strokeWidth={2.2} />
          </div>
          {!collapsed && (
            <span className="text-[13.5px] ui-strong tracking-tight text-[var(--ink-1)]">repo-guard</span>
          )}
        </div>

        {/* Main Workspace Nav */}
        <nav className="space-y-0.5">
          {navItems.map((item) => {
            const active = activeTab === item.id
            const Icon = item.icon
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onTabChange(item.id)}
                title={collapsed ? `${item.label} (${item.chord})` : `Shortcut: ${item.chord}`}
                className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-[13px] ui-label transition-colors cursor-pointer ${
                  collapsed ? 'justify-center px-0' : ''
                } ${
                  active
                    ? 'bg-indigo-500/12 text-indigo-600 dark:text-indigo-300'
                    : 'text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)]'
                }`}
              >
                <span className="inline-flex items-center gap-2.5 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && item.count !== undefined && (
                  <span className="rounded-md bg-zinc-200/70 dark:bg-white/[0.06] px-1.5 py-0.5 text-[10.5px] tnum text-[var(--ink-3)]">
                    {item.count}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        {/* Pinned Quick Views */}
        {!collapsed && (
          <div>
            <div className="px-2.5 pb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--ink-3)]">
              Pinned Views
            </div>
            <div className="space-y-0.5">
              <button
                type="button"
                onClick={() => onQuickFilter({ severity: 'high' })}
                className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
              >
                <span className="inline-flex items-center gap-2">
                  <AlertCircle className="h-3.5 w-3.5 text-rose-500" />
                  Blocking Gate
                </span>
                <span className="font-mono text-[10.5px] tnum text-rose-500">{counts.blockers}</span>
              </button>
              <button
                type="button"
                onClick={() => onQuickFilter({ branchOnly: true })}
                className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
              >
                <span className="inline-flex items-center gap-2">
                  <GitBranch className="h-3.5 w-3.5 text-indigo-400" />
                  Branch Diff
                </span>
              </button>
              <button
                type="button"
                onClick={() => onQuickFilter({ category: 'ai_guard' })}
                className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs text-[var(--ink-2)] hover:bg-[var(--l2)] hover:text-[var(--ink-1)] cursor-pointer"
              >
                <span className="inline-flex items-center gap-2">
                  <ShieldAlert className="h-3.5 w-3.5 text-violet-400" />
                  AI &amp; MCP Guard
                </span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Bottom Live MCP Card */}
      <div className="p-2 border-t rg-divider">
        <button
          type="button"
          onClick={onOpenMcp}
          className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs ui-label text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/10 transition-colors cursor-pointer ${
            collapsed ? 'justify-center px-0' : 'justify-between'
          }`}
          title="Open Live MCP Server & Agent Activity"
        >
          <span className="inline-flex items-center gap-2">
            <Cpu className="h-4 w-4 shrink-0" />
            {!collapsed && <span>MCP Runtime</span>}
          </span>
          {!collapsed && (
            <span className="inline-flex items-center gap-1 text-[10.5px] tnum">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              {mcpEventCount > 0 ? `${mcpEventCount} calls` : 'Ready'}
            </span>
          )}
        </button>
      </div>
    </aside>
  )
}
