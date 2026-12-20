#!/usr/bin/env python3
"""
dashboard_server — Public Facade & CLI Entrypoint for the Local Interactive Workbench.

Re-exports analysis, watch, state, and HTTP primitives from cohesive sibling modules:
  - `workbench_analysis`: discovery, bounded file context, full analysis & SPA serialization
  - `workbench_watch`: async scan jobs, SSE event hub & live file-tree watcher
  - `workbench_state`: `WorkbenchState` workspace coordinator & portfolio matrix
  - `workbench_http` & `workbench_routes`: hardened localhost server, auth/CSRF & API routes
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

from workbench_analysis import (
    discover_projects,
    read_file_context,
    resolve_default_spa_dir,
    run_full_analysis,
    serialize_spa_report,
)
from workbench_http import (
    HardenedWorkbenchServer,
    WorkbenchRequestHandler,
    make_handler,
)
from workbench_state import WorkbenchState, probe_portfolio_repo
from workbench_watch import ScanJob, snapshot_watch_tree

__all__ = [
    "WorkbenchState",
    "cmd_serve",
    "create_workbench_server",
    "discover_projects",
    "read_file_context",
    "run_full_analysis",
    "serialize_spa_report",
]

_LOGGER = logging.getLogger(__name__)
_resolve_default_spa_dir = resolve_default_spa_dir
_probe_portfolio_repo = probe_portfolio_repo
_HardenedWorkbenchServer = HardenedWorkbenchServer
_WorkbenchHandlerBase = WorkbenchRequestHandler
_make_handler = make_handler
_ScanJob = ScanJob
_snapshot_watch_tree = snapshot_watch_tree
_SPA_DIST_DIR = _resolve_default_spa_dir()
_SERVER_OPTION_KEYS = frozenset({
    "include_sca", "verbose", "spa_dir", "auth_token", "watch_enabled", "watch_interval",
})


def create_workbench_server(
    workspace: Path | str,
    *,
    initial_project: Path | str | None = None,
    host: str = "127.0.0.1",
    port: int = 18766,
    **options: Any,
) -> tuple[ThreadingHTTPServer, WorkbenchState]:
    """Instantiate a hardened localhost `ThreadingHTTPServer` and `WorkbenchState`."""
    unknown = set(options) - _SERVER_OPTION_KEYS
    if unknown:
        raise TypeError(
            f"create_workbench_server() got unexpected keyword argument(s): {', '.join(sorted(unknown))}"
        )
    watch_enabled = bool(options.get("watch_enabled", True))
    state = WorkbenchState(
        workspace,
        initial_project=initial_project,
        default_include_sca=bool(options.get("include_sca", True)),
        spa_dir=options.get("spa_dir"),
        auth_token=options.get("auth_token"),
        watch_enabled=watch_enabled,
        watch_interval=float(options.get("watch_interval", 1.2)),
    )
    if watch_enabled:
        state.start_watcher()
    handler = _make_handler(state, verbose=bool(options.get("verbose", False)))
    server = _HardenedWorkbenchServer((host, int(port)), handler)
    return server, state


def cmd_serve(argv: list[str]) -> int:
    """CLI handler for `repo-guard serve [workspace] [--project PATH] [--port N]`."""
    parser = argparse.ArgumentParser(
        prog="repo-guard serve",
        description="Start the local interactive repo-guard dashboard workbench and HTTP MCP server.",
    )
    parser.add_argument("workspace", nargs="?", default=".", help="Workspace directory containing projects (default: .)")
    parser.add_argument("--project", default=None, help="Initial project directory to display")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=18766, help="Bind port (default: 18766)")
    parser.add_argument("--no-sca", action="store_true", help="Disable live OSV.dev CVE checks by default")
    parser.add_argument("--no-watch", action="store_true", help="Disable background live file watcher auto-rescan")
    parser.add_argument("--token", default=None, help="Explicit session auth token (or REPO_GUARD_TOKEN env)")
    parser.add_argument("--open", dest="open_browser", action="store_true", help="Open dashboard in default browser")
    parser.add_argument("--verbose", action="store_true", help="Log HTTP requests to stderr")
    args = parser.parse_args(argv)

    server, state = create_workbench_server(
        args.workspace,
        initial_project=args.project,
        host=args.host,
        port=args.port,
        include_sca=not args.no_sca,
        verbose=args.verbose,
        auth_token=args.token or os.environ.get("REPO_GUARD_TOKEN"),
        watch_enabled=not args.no_watch,
    )
    actual_port = server.server_address[1]
    url = f"http://{args.host}:{actual_port}/"
    ui_mode = "React SPA" if state.has_spa() else "Fallback HTML"
    print(f"repo-guard Interactive Workbench ({ui_mode}) running at {url}")
    print(f"  Workspace   : {state.workspace} ({len(state.list_projects())} project(s) discovered)")
    print(f"  MCP HTTP    : {url}mcp (requires Authorization: Bearer <token>)")
    print(f"  Live Watch  : {'enabled (auto-rescan on file save)' if state.watch_enabled else 'disabled'}")
    print("  Auth Guard  : per-session 256-bit token + Origin/Sec-Fetch-Site CSRF protection")
    print("  Press Ctrl+C to stop.")
    sys.stdout.flush()
    if args.open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _LOGGER.debug("Workbench server stopped by KeyboardInterrupt")
    finally:
        state.stop_watcher()
        server.server_close()
    return 0
