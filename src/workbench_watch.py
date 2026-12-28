#!/usr/bin/env python3
"""
workbench_watch — Async Scan Jobs, SSE Event Hub, and Live File-Tree Watcher.

Provides three single-responsibility, thread-safe components (`ScanJob`, `ScanEventHub`,
`WorkspaceWatcher`) plus fast file-tree snapshotting helpers.
"""
from __future__ import annotations

import datetime
import logging
import os
import queue
import threading
import uuid
from pathlib import Path
from typing import Any, Callable

from workbench_analysis import serialize_spa_report

_LOGGER = logging.getLogger(__name__)

WATCH_SKIP_DIRS = frozenset({
    ".git", ".ai", ".repo-guard", "node_modules", "__pycache__", "venv", ".venv", "dist", "build",
    "target", "out", ".tox", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".next",
    ".cache", "coverage", "htmlcov", ".trash",
})
WATCH_SKIP_FILES = frozenset({
    ".repo-guard-baseline.json", ".repo-guard-triage.json", ".DS_Store",
})
WATCH_EXTS = frozenset({
    ".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".rs", ".go", ".java", ".c", ".h", ".cpp", ".hpp", ".rb", ".php",
    ".cs", ".kt", ".swift", ".sh", ".bash", ".json", ".toml", ".yaml", ".yml",
    ".md", ".html", ".css", ".txt", ".lock",
})
WATCH_NAMES = frozenset({
    "Dockerfile", "Makefile", "AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules",
})
WATCH_MAX_FILES = 8000


def _should_watch_file(name: str) -> bool:
    """Return True when a filename matches watched source extensions or manifest names."""
    return Path(name).suffix.lower() in WATCH_EXTS or name in WATCH_NAMES


def _scan_watch_entry(
    entry: os.DirEntry[str],
    root: Path,
    stack: list[Path],
    snap: dict[str, tuple[int, int]],
) -> bool:
    """Record a watched file or enqueue a subdirectory; return True if `WATCH_MAX_FILES` is hit."""
    name = entry.name
    if name.startswith(".tmp-") or name in WATCH_SKIP_FILES:
        return False
    try:
        if entry.is_dir(follow_symlinks=False):
            if name not in WATCH_SKIP_DIRS and not name.endswith(".egg-info"):
                stack.append(Path(entry.path))
            return False
        if entry.is_file(follow_symlinks=False) and _should_watch_file(name):
            st = entry.stat(follow_symlinks=False)
            snap[Path(entry.path).relative_to(root).as_posix()] = (st.st_mtime_ns, st.st_size)
            return len(snap) >= WATCH_MAX_FILES
    except OSError as exc:
        _LOGGER.debug("Skipping unreadable watch entry %s: %s", entry.path, exc)
    return False


def _scan_watch_dir(
    cur: Path,
    root: Path,
    stack: list[Path],
    snap: dict[str, tuple[int, int]],
) -> None:
    """Scan one directory into `snap` and `stack`, ignoring filesystem errors."""
    try:
        with os.scandir(cur) as it:
            for entry in it:
                if _scan_watch_entry(entry, root, stack, snap):
                    break
    except OSError as exc:
        _LOGGER.debug("Skipping unreadable directory %s: %s", cur, exc)


def snapshot_watch_tree(project_path: Path | str) -> dict[str, tuple[int, int]]:
    """Take a fast `(mtime_ns, size)` snapshot of source/manifest files in `project_path`."""
    root = Path(project_path).expanduser().resolve()
    snap: dict[str, tuple[int, int]] = {}
    if not root.is_dir():
        return snap
    stack: list[Path] = [root]
    while stack and len(snap) < WATCH_MAX_FILES:
        _scan_watch_dir(stack.pop(), root, stack, snap)
    return snap


def diff_snapshots(
    old: dict[str, tuple[int, int]], new: dict[str, tuple[int, int]],
) -> list[str]:
    """Return sorted relative paths added, modified, or removed between snapshots."""
    changed = [k for k, v in new.items() if old.get(k) != v]
    changed.extend(k for k in old if k not in new)
    return sorted(changed)


def _detach_queue(lock: threading.Lock, subscribers: list[Any], q: Any) -> None:
    """Remove `q` from `subscribers` safely under `lock`."""
    with lock:
        if q in subscribers:
            subscribers.remove(q)


class ScanJob:
    """In-flight async scan job broadcasting SSE events to per-client queues."""

    def __init__(self, scan_id: str, project_path: str) -> None:
        """Initialize a scan job with empty event history and subscriber list."""
        self.scan_id = scan_id
        self.project_path = project_path
        self.lock = threading.Lock()
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.subscribers: list[queue.Queue[tuple[str, dict[str, Any]] | None]] = []
        self.done = False

    def publish(self, event_name: str, payload: dict[str, Any], *, finish: bool = False) -> None:
        """Append one event and fan out to all currently subscribed SSE queues."""
        with self.lock:
            self.events.append((event_name, payload))
            if finish:
                self.done = True
            subs = list(self.subscribers)
        for q in subs:
            q.put((event_name, payload))
            if finish:
                q.put(None)

    def subscribe(self) -> queue.Queue[tuple[str, dict[str, Any]] | None]:
        """Return a queue pre-populated with past events and subscribed to future ones."""
        q: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue()
        with self.lock:
            for ev in self.events:
                q.put(ev)
            if self.done:
                q.put(None)
            else:
                self.subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[tuple[str, dict[str, Any]] | None]) -> None:
        """Detach a subscriber queue from this scan job."""
        _detach_queue(self.lock, self.subscribers, q)


class ScanEventHub:
    """Thread-safe registry for active scan jobs, MCP observability, and live SSE feeds."""

    def __init__(self, lock: threading.Lock) -> None:
        """Initialize shared scan registry and subscriber queues using `lock`."""
        self.lock = lock
        self.scans: dict[str, ScanJob] = {}
        self.mcp_events: list[dict[str, Any]] = []
        self.mcp_subscribers: list[queue.Queue[dict[str, Any]]] = []
        self.live_subscribers: list[queue.Queue[tuple[str, dict[str, Any]]]] = []

    def create_scan_job(self, project_path: str) -> ScanJob:
        """Allocate and register a bounded-history `ScanJob` for `project_path`."""
        scan_id = uuid.uuid4().hex[:12]
        job = ScanJob(scan_id, project_path)
        with self.lock:
            self.scans[scan_id] = job
            if len(self.scans) > 25:
                for old_key in list(self.scans.keys())[:-25]:
                    self.scans.pop(old_key, None)
        return job

    def get_scan_job(self, scan_id: str) -> ScanJob | None:
        """Look up a registered `ScanJob` by ID."""
        with self.lock:
            return self.scans.get(scan_id)

    def record_mcp_event(self, event: dict[str, Any]) -> None:
        """Append an MCP invocation event and fan out to live SSE subscribers."""
        with self.lock:
            self.mcp_events.append(event)
            if len(self.mcp_events) > 80:
                del self.mcp_events[:-80]
            subs = list(self.mcp_subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                _LOGGER.debug("Dropping MCP SSE event for saturated subscriber queue")

    def subscribe_mcp(self) -> tuple[list[dict[str, Any]], queue.Queue[dict[str, Any]]]:
        """Subscribe to MCP tool invocation events, returning `(recent_snapshot, queue)`."""
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=100)
        with self.lock:
            snapshot = list(self.mcp_events[-25:])
            self.mcp_subscribers.append(q)
        return snapshot, q

    def unsubscribe_mcp(self, q: queue.Queue[dict[str, Any]]) -> None:
        """Remove an MCP SSE subscriber queue."""
        _detach_queue(self.lock, self.mcp_subscribers, q)

    def publish_live_event(self, event_name: str, payload: dict[str, Any]) -> None:
        """Broadcast a live watcher event to all subscribed SSE clients."""
        with self.lock:
            subs = list(self.live_subscribers)
        for q in subs:
            try:
                q.put_nowait((event_name, payload))
            except queue.Full:
                _LOGGER.debug("Dropping live SSE event %s for saturated queue", event_name)

    def subscribe_live(self, enabled: bool) -> tuple[bool, queue.Queue[tuple[str, dict[str, Any]]]]:
        """Register a live-watch SSE subscriber queue and return `(enabled, queue)`."""
        q: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue(maxsize=32)
        with self.lock:
            self.live_subscribers.append(q)
        return enabled, q

    def unsubscribe_live(self, q: queue.Queue[tuple[str, dict[str, Any]]]) -> None:
        """Remove a live-watch SSE subscriber queue."""
        _detach_queue(self.lock, self.live_subscribers, q)


class WorkspaceWatcher:
    """Lightweight polling background file watcher triggering coalesced live rescans."""

    def __init__(
        self,
        *,
        interval: float,
        get_state: Callable[[], tuple[bool, str | None]],
        run_rescan: Callable[[str], dict[str, Any]],
        publish_event: Callable[[str, dict[str, Any]], None],
    ) -> None:
        """Configure the watcher callbacks and polling interval."""
        self._interval = max(0.15, float(interval))
        self._get_state = get_state
        self._run_rescan = run_rescan
        self._publish_event = publish_event
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._scan_lock = threading.Lock()

    def start(self) -> None:
        """Start the background file watcher thread if not already running."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._watch_loop, name="rg-file-watcher", daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop the background file watcher thread cleanly."""
        self._stop.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _coalesce_changes(
        self, proj: str, prev_snap: dict[str, tuple[int, int]],
    ) -> tuple[dict[str, tuple[int, int]], list[str], bool]:
        """Detect file edits and briefly coalesce rapid multi-file saves."""
        curr_snap = snapshot_watch_tree(proj)
        if not diff_snapshots(prev_snap, curr_snap):
            return prev_snap, [], False
        if self._stop.wait(min(0.35, self._interval)):
            return prev_snap, [], True
        final_snap = snapshot_watch_tree(proj)
        return final_snap, diff_snapshots(prev_snap, final_snap), False

    def _execute_rescan(self, proj: str, changed: list[str]) -> None:
        """Run a non-overlapping rescan and broadcast the `live_update` SSE event."""
        if not self._scan_lock.acquire(blocking=False):
            return
        try:
            res = self._run_rescan(proj)
            self._publish_event("live_update", {
                "project_path": res["project_path"],
                "project_name": res["project_name"],
                "changed_files": changed[:8],
                "changed_count": len(changed),
                "duration_ms": res["duration_ms"],
                "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),
                "report": serialize_spa_report(res),
            })
        except (OSError, ValueError, RuntimeError) as exc:
            _LOGGER.debug("Live watch rescan failed for %s: %s", proj, exc)
        finally:
            self._scan_lock.release()

    def _watch_loop(self) -> None:
        """Poll active project snapshot and trigger coalesced rescans on edits."""
        enabled, proj = self._get_state()
        watched_proj: str | None = proj if (enabled and proj) else None
        prev_snap: dict[str, tuple[int, int]] = snapshot_watch_tree(watched_proj) if watched_proj else {}
        while not self._stop.wait(self._interval):
            enabled, proj = self._get_state()
            if not enabled or not proj:
                watched_proj, prev_snap = None, {}
                continue
            if self._scan_lock.locked():
                continue
            if proj != watched_proj:
                watched_proj = proj
                prev_snap = snapshot_watch_tree(proj)
                continue
            prev_snap, changed, stopped = self._coalesce_changes(proj, prev_snap)
            if stopped:
                break
            if changed:
                self._execute_rescan(proj, changed)
