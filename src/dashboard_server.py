#!/usr/bin/env python3
"""
dashboard_server — Pure-Python Local Interactive Workbench, SSE Broadcaster & MCP HTTP Server.

Serves the modern React 19 + Tailwind v4 SPA workbench (`frontend/dist/`) on `127.0.0.1`
with:
  - Hardened `ThreadingHTTPServer` (`daemon_threads=True`, `request_queue_size=128`)
  - Live SSE streaming scan pipeline (`POST /api/scans`, `GET /api/scans/{id}/stream`)
  - Live MCP tool observability (`POST /mcp`, `GET /api/mcp/events`)
  - Atomic closed-loop write-back (`POST /api/triage/action`, `POST /api/vex/statement`)
  - Deterministic autofix diff preview, SHA-256-guarded apply & undo (`/api/autofix/*`)
  - Hardened Git-Diff "Clean as You Code" scope (`GET /api/git/diff-scope`)
  - Server-pruned <= 4-hop Reachability DAGs (`GET /api/reachability`)
  - Multi-Project Fleet Portfolio (`GET /api/portfolio`) & Longitudinal Trends (`GET /api/history`)
"""
from __future__ import annotations

import argparse
import datetime
import hmac
import json
import mimetypes
import os
import queue
import secrets
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import agent_runtime
import baseline as _baseline
import git_forensics as _git_forensics
import reporters
import workbench_ops as ops
from sarif_reporter import get_tool_version

_IGNORED_DIRS = frozenset({
    "node_modules", "__pycache__", "venv", ".venv", "dist", "build", "target", "out", ".tox",
})
_WATCH_SKIP_DIRS = frozenset({
    ".git", ".ai", "node_modules", "__pycache__", "venv", ".venv", "dist", "build",
    "target", "out", ".tox", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".next",
    ".cache", "coverage", "htmlcov", ".trash",
})
_WATCH_SKIP_FILES = frozenset({
    ".repo-guard-baseline.json", ".repo-guard-triage.json", ".DS_Store",
})
_WATCH_EXTS = frozenset({
    ".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".rs", ".go", ".java", ".c", ".h", ".cpp", ".hpp", ".rb", ".php",
    ".cs", ".kt", ".swift", ".sh", ".bash", ".json", ".toml", ".yaml", ".yml",
    ".md", ".html", ".css", ".txt", ".lock",
})
_WATCH_NAMES = frozenset({
    "Dockerfile", "Makefile", "AGENTS.md", "CLAUDE.md", ".cursorrules",
})
_WATCH_MAX_FILES = 8000
_MARKER_TAGS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Python", ("pyproject.toml", "requirements.txt", "setup.py", "uv.lock", "poetry.lock", "Pipfile")),
    ("JS/TS", ("package.json", "tsconfig.json")),
    ("Rust", ("Cargo.toml",)),
    ("Go", ("go.mod",)),
    ("Ruby", ("Gemfile",)),
    ("PHP", ("composer.json",)),
    ("Git", (".git",)),
)
_ALLOWED_HOST_PREFIXES = ("127.0.0.1", "localhost", "[::1]")
def _resolve_default_spa_dir() -> Path:
    """Prefer live `frontend/dist` in dev checkouts, falling back to packaged `repo_guard_ui/dist`."""
    dev_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if (dev_dist / "index.html").is_file():
        return dev_dist
    pkg_dist = Path(__file__).resolve().parent / "repo_guard_ui" / "dist"
    if (pkg_dist / "index.html").is_file():
        return pkg_dist
    return dev_dist


_SPA_DIST_DIR = _resolve_default_spa_dir()
_LANG_EXT = {
    ".py": "python", ".ts": "typescript", ".tsx": "tsx", ".js": "javascript", ".jsx": "jsx",
    ".rs": "rust", ".go": "go", ".json": "json", ".toml": "toml", ".yaml": "yaml",
    ".yml": "yaml", ".md": "markdown", ".sh": "bash", ".html": "html", ".css": "css",
    ".lock": "toml", ".txt": "text", ".dockerfile": "dockerfile",
}


class _HardenedWorkbenchServer(ThreadingHTTPServer):
    """ThreadingHTTPServer configured for multi-tab SSE without socket stalls."""

    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128


def _detect_project_tags(project_dir: Path) -> list[str]:
    """Quickly detect repository ecosystem and VCS markers in a directory."""
    tags: list[str] = []
    for label, markers in _MARKER_TAGS:
        if any((project_dir / m).exists() for m in markers):
            tags.append(label)
    return tags


def discover_projects(workspace_dir: Path | str) -> list[dict[str, Any]]:
    """Discover analyzable projects in `workspace_dir` (siblings or single repo fallback)."""
    root = Path(workspace_dir).expanduser().resolve()
    if not root.is_dir():
        return []
    discovered: list[dict[str, Any]] = []
    try:
        entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []

    for child in entries:
        if not child.is_dir() or child.name.startswith(".") or child.name in _IGNORED_DIRS:
            continue
        tags = _detect_project_tags(child)
        discovered.append({
            "name": child.name,
            "path": str(child.resolve()),
            "tags": tags,
            "has_code_markers": bool(tags),
        })

    if not discovered:
        tags = _detect_project_tags(root)
        discovered.append({
            "name": root.name,
            "path": str(root),
            "tags": tags,
            "has_code_markers": bool(tags),
        })

    discovered.sort(key=lambda item: (0 if item["has_code_markers"] else 1, item["name"].lower()))
    return discovered


def read_file_context(
    project_path: Path | str, rel_file: str, focus_line: int = 1, radius: int = 12,
) -> dict[str, Any]:
    """Safely read a bounded source snippet strictly within `project_path`."""
    root = Path(project_path).expanduser().resolve()
    clean_rel = str(rel_file or "").strip().lstrip("/")
    if not clean_rel:
        raise ValueError("Missing file path")
    target = (root / clean_rel).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise PermissionError("Path traversal outside project directory is forbidden") from exc
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {clean_rel}")

    raw_lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(raw_lines)
    safe_radius = max(1, min(35, int(radius)))
    center = max(1, min(total or 1, int(focus_line or 1)))
    start = max(1, center - safe_radius)
    end = min(total, center + safe_radius)
    ext = target.suffix.lower()
    lang = "dockerfile" if target.name.lower().startswith("dockerfile") else _LANG_EXT.get(ext, "text")
    return {
        "ok": True,
        "file": clean_rel,
        "language": lang,
        "total_lines": total,
        "focus_line": int(focus_line or 0),
        "lines": [
            {"line": ln, "text": raw_lines[ln - 1], "focus": ln == focus_line and focus_line > 0}
            for ln in range(start, end + 1)
        ],
    }


def _load_saved_vex_map(root: Path) -> dict[str, dict[str, Any]]:
    """Load persisted OpenVEX statements from `.ai/vex.openvex.json` keyed by CVE ID."""
    vex_file = root / ".ai" / "vex.openvex.json"
    if not vex_file.is_file():
        return {}
    try:
        doc = json.loads(vex_file.read_text(encoding="utf-8"))
        out: dict[str, dict[str, Any]] = {}
        for stmt in doc.get("statements") or []:
            cid = str((stmt.get("vulnerability") or {}).get("name") or "")
            if cid:
                out[cid] = stmt
        return out
    except Exception:
        return {}


def run_full_analysis(
    project_path: Path | str,
    *,
    include_sca: bool = True,
    include_security: bool = False,
    include_ai_guard: bool = True,
    scan_history: bool = False,
    threshold: float = 70.0,
    exposure: str = "internal",
    html_output: str | None = None,
    sbom_output: str | None = None,
    sbom_profile: str = "standard",
    vex_output: str | None = None,
    progress_cb: Any = None,
) -> dict[str, Any]:
    """Run the full repo-guard analysis pipeline in-process with optional SSE stage callbacks."""
    import ai_repo_cli as cli
    import config as _cfg

    def emit(stage: str, status: str, detail: str = "", elapsed_ms: int = 0) -> None:
        if progress_cb:
            try:
                progress_cb({"stage": stage, "status": status, "detail": detail, "elapsed_ms": elapsed_ms})
            except Exception:
                pass

    t0 = time.monotonic()
    tpath = Path(project_path).expanduser().resolve()
    if not tpath.is_dir():
        raise ValueError(f"Directory does not exist: {tpath}")

    cfg = _cfg.load(tpath)
    parsed = SimpleNamespace(
        diff_range=None,
        threshold=float(threshold),
        coverage=False,
        no_sca=not include_sca,
        no_security=not include_security,
        no_ai_guard=not include_ai_guard,
        scan_history=bool(scan_history),
        record_history=False,
        security_timeout=60,
        html_path=html_output or "__workbench__",
        sarif_path=None,
        sbom_path=sbom_output,
        sbom_format="cyclonedx",
        sbom_profile=sbom_profile,
        vex_path=vex_output,
        exposure=exposure,
    )

    s1 = time.monotonic()
    emit("ast", "running", "Scanning AST complexity, quality & SAST rules")
    q_args = [str(tpath)] + (["--no-security"] if not include_security else []) + ["--security-timeout", "60"]
    q_rep = cli._run_module_json("slop_detector", q_args)
    emit("ast", "done", f"{len(q_rep.get('findings') or [])} findings", int((time.monotonic() - s1) * 1000))

    s2 = time.monotonic()
    emit("drift", "running", "Checking architecture, clones & project structure")
    d_rep = cli._run_module_json("drift_detector", [str(tpath)])
    st_rep = cli._run_module_json("structure_detector", [str(tpath)])
    emit("drift", "done", "Architecture & structure analyzed", int((time.monotonic() - s2) * 1000))

    reports = {"quality": q_rep, "drift": d_rep, "structure": st_rep}

    s3 = time.monotonic()
    emit("security", "running", "Running AI Guard, MCP audit, SBOM/OSV & Git Forensics")
    findings, context = cli._assemble_check_context(parsed, tpath, reports, cfg)
    emit("security", "done", f"{len(findings)} total findings", int((time.monotonic() - s3) * 1000))

    # Filter out active local snoozes / not_useful suppressions cleanly while counting them
    suppressed_map = ops.active_suppressed_fingerprints(tpath)
    active_findings: list[dict[str, Any]] = []
    snoozed_count = 0
    for f in findings:
        fp = _baseline.fingerprint(f)
        enriched = {**f, "fingerprint": fp}
        if fp in suppressed_map:
            snoozed_count += 1
        else:
            active_findings.append(enriched)

    meta = {
        "diff_range": None,
        "baselined": context["baselined"],
        "snoozed_or_muted": snoozed_count,
        "threshold": float(threshold),
        "sca_skipped": not include_sca,
        "semgrep_skipped": not include_security,
    }

    artifacts: dict[str, str] = {}
    if sbom_output or vex_output or html_output:
        art_parsed = SimpleNamespace(**{**vars(parsed), "html_path": html_output})
        cli._write_optional_artifacts(art_parsed, tpath, active_findings, context)
        if html_output:
            artifacts["html"] = str(Path(html_output).resolve())
        if sbom_output:
            artifacts["sbom"] = str(Path(sbom_output).resolve())
        if vex_output:
            artifacts["vex"] = str(Path(vex_output).resolve())

    sev_counts = {"high": 0, "medium": 0, "low": 0, "info": 0}
    for f in active_findings:
        s = str(f.get("severity") or "low").lower()
        sev_counts[s if s in sev_counts else "low"] += 1

    git_diff = ops.get_git_diff_scope(tpath, base="working")
    rule_fb = ops.load_rule_feedback_stats(tpath, active_findings)
    saved_vex = _load_saved_vex_map(tpath)

    return {
        "project_name": tpath.name,
        "project_path": str(tpath),
        "passed": not context["gate_failed"],
        "scores": context["scores"],
        "gate": context["gate_info"],
        "metrics": context["metrics"],
        "metadata": meta,
        "sbom_summary": context.get("sbom_summary") or {},
        "ai_guard_meta": context.get("ai_guard_meta") or {},
        "forensics": context.get("forensics") or {},
        "history": context.get("history") or [],
        "baselined": context["baselined"],
        "findings": active_findings,
        "total_findings": len(active_findings),
        "severity_counts": sev_counts,
        "git_diff": git_diff,
        "rule_feedback": rule_fb,
        "saved_vex": saved_vex,
        "artifacts": artifacts,
        "duration_ms": int(round((time.monotonic() - t0) * 1000)),
        "scanned_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def serialize_spa_report(res: dict[str, Any]) -> dict[str, Any]:
    """Convert an internal `run_full_analysis` result into the SPA JSON payload."""
    return {
        "ok": True,
        "tool": "repo-guard",
        "tool_version": get_tool_version(),
        "project_name": res["project_name"],
        "project_path": res["project_path"],
        "passed": res["passed"],
        "scores": res["scores"],
        "gate": res["gate"],
        "metrics": res["metrics"],
        "metadata": res["metadata"],
        "sbom": res["sbom_summary"],
        "ai_guard": res["ai_guard_meta"],
        "forensics": res["forensics"],
        "history": res["history"],
        "baselined": res["baselined"],
        "findings": res["findings"],
        "total_findings": res["total_findings"],
        "severity_counts": res["severity_counts"],
        "git_diff": res.get("git_diff") or {},
        "rule_feedback": res.get("rule_feedback") or {"total_dismissals": 0, "noisy_rules": []},
        "saved_vex": res.get("saved_vex") or {},
        "duration_ms": res["duration_ms"],
        "scanned_at": res["scanned_at"],
        "mcp_endpoint": "/mcp",
    }


class _ScanJob:
    """In-flight async scan job broadcasting SSE events to per-client queues."""

    def __init__(self, scan_id: str, project_path: str) -> None:
        self.scan_id = scan_id
        self.project_path = project_path
        self.lock = threading.Lock()
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.subscribers: list[queue.Queue[tuple[str, dict[str, Any]] | None]] = []
        self.done = False

    def publish(self, event_name: str, payload: dict[str, Any], *, finish: bool = False) -> None:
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
        with self.lock:
            if q in self.subscribers:
                self.subscribers.remove(q)


def _snapshot_watch_tree(project_path: Path | str) -> dict[str, tuple[int, int]]:
    """Take a fast `(mtime_ns, size)` snapshot of source/manifest files in `project_path`."""
    root = Path(project_path).expanduser().resolve()
    snap: dict[str, tuple[int, int]] = {}
    if not root.is_dir():
        return snap
    stack: list[Path] = [root]
    while stack and len(snap) < _WATCH_MAX_FILES:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    name = entry.name
                    if name.startswith(".tmp-") or name in _WATCH_SKIP_FILES:
                        continue
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            if name not in _WATCH_SKIP_DIRS and not name.endswith(".egg-info"):
                                stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            suffix = Path(name).suffix.lower()
                            if suffix in _WATCH_EXTS or name in _WATCH_NAMES:
                                st = entry.stat(follow_symlinks=False)
                                rel = Path(entry.path).relative_to(root).as_posix()
                                snap[rel] = (st.st_mtime_ns, st.st_size)
                                if len(snap) >= _WATCH_MAX_FILES:
                                    break
                    except OSError:
                        continue
        except OSError:
            continue
    return snap


def _diff_snapshots(
    old: dict[str, tuple[int, int]], new: dict[str, tuple[int, int]],
) -> list[str]:
    """Return sorted relative paths added, modified, or removed between snapshots."""
    changed = [k for k, v in new.items() if old.get(k) != v]
    changed.extend(k for k in old if k not in new)
    return sorted(changed)


class WorkbenchState:
    """Thread-safe workspace state, scan cache, SSE scan registry & MCP event broadcaster."""

    def __init__(
        self,
        workspace: Path | str,
        *,
        initial_project: Path | str | None = None,
        default_include_sca: bool = True,
        spa_dir: Path | None = None,
        auth_token: str | None = None,
        watch_enabled: bool = True,
        watch_interval: float = 1.2,
    ) -> None:
        self.workspace = Path(workspace).expanduser().resolve()
        self.default_include_sca = default_include_sca
        self.spa_dir = spa_dir if spa_dir is not None else _resolve_default_spa_dir()
        self.auth_token = (auth_token or "").strip() or secrets.token_urlsafe(32)
        self.watch_enabled = bool(watch_enabled)
        self.watch_interval = max(0.15, float(watch_interval))
        self.lock = threading.Lock()
        self.cache: dict[str, dict[str, Any]] = {}
        self.custom_paths: list[str] = []
        self.active_project: str | None = None
        self.scans: dict[str, _ScanJob] = {}
        self.mcp_events: list[dict[str, Any]] = []
        self.mcp_subscribers: list[queue.Queue[dict[str, Any]]] = []
        self.live_subscribers: list[queue.Queue[tuple[str, dict[str, Any]]]] = []
        self._watch_stop = threading.Event()
        self._watch_thread: threading.Thread | None = None
        self._watch_scan_lock = threading.Lock()
        self._last_scan_finished: float = 0.0

        if initial_project:
            init_p = Path(initial_project).expanduser().resolve()
            if init_p.is_dir():
                self.active_project = str(init_p)
                if init_p.parent != self.workspace and init_p != self.workspace:
                    self.custom_paths.append(str(init_p))
        if not self.active_project:
            found = discover_projects(self.workspace)
            if found:
                self.active_project = found[0]["path"]

    def has_spa(self) -> bool:
        """Return True when the compiled React SPA bundle exists on disk."""
        return bool(self.spa_dir and (self.spa_dir / "index.html").is_file())

    def record_mcp_event(self, event: dict[str, Any]) -> None:
        """Append an MCP invocation event and fan out to live SSE subscribers."""
        with self.lock:
            self.mcp_events.append(event)
            if len(self.mcp_events) > 80:
                self.mcp_events = self.mcp_events[-80:]
            subs = list(self.mcp_subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                pass

    def subscribe_mcp(self) -> tuple[list[dict[str, Any]], queue.Queue[dict[str, Any]]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=100)
        with self.lock:
            snapshot = list(self.mcp_events[-25:])
            self.mcp_subscribers.append(q)
        return snapshot, q

    def unsubscribe_mcp(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self.lock:
            if q in self.mcp_subscribers:
                self.mcp_subscribers.remove(q)

    def publish_live_event(self, event_name: str, payload: dict[str, Any]) -> None:
        """Broadcast a live watcher event to all subscribed SSE clients."""
        with self.lock:
            subs = list(self.live_subscribers)
        for q in subs:
            try:
                q.put_nowait((event_name, payload))
            except queue.Full:
                pass

    def subscribe_live(self) -> tuple[bool, queue.Queue[tuple[str, dict[str, Any]]]]:
        q: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue(maxsize=32)
        with self.lock:
            enabled = self.watch_enabled
            self.live_subscribers.append(q)
        return enabled, q

    def unsubscribe_live(self, q: queue.Queue[tuple[str, dict[str, Any]]]) -> None:
        with self.lock:
            if q in self.live_subscribers:
                self.live_subscribers.remove(q)

    def set_watch_enabled(self, enabled: bool) -> bool:
        with self.lock:
            self.watch_enabled = bool(enabled)
            state_val = self.watch_enabled
        self.publish_live_event("watch_state", {"enabled": state_val})
        return state_val

    def start_watcher(self) -> None:
        """Start the lightweight background file watcher for live auto-rescan."""
        if self._watch_thread is not None and self._watch_thread.is_alive():
            return
        self._watch_stop.clear()
        self._watch_thread = threading.Thread(
            target=self._watch_loop, name="rg-file-watcher", daemon=True,
        )
        self._watch_thread.start()

    def stop_watcher(self) -> None:
        """Stop the background file watcher cleanly."""
        self._watch_stop.set()
        if self._watch_thread is not None and self._watch_thread.is_alive():
            self._watch_thread.join(timeout=2.0)

    def _watch_loop(self) -> None:
        watched_proj: str | None = None
        prev_snap: dict[str, tuple[int, int]] = {}
        while not self._watch_stop.wait(self.watch_interval):
            with self.lock:
                enabled = self.watch_enabled
                proj = self.active_project
                last_done = self._last_scan_finished
            if not enabled or not proj:
                watched_proj = None
                prev_snap = {}
                continue
            if proj != watched_proj:
                watched_proj = proj
                prev_snap = _snapshot_watch_tree(proj)
                continue
            if time.monotonic() - last_done < 0.8:
                prev_snap = _snapshot_watch_tree(proj)
                continue
            curr_snap = _snapshot_watch_tree(proj)
            changed = _diff_snapshots(prev_snap, curr_snap)
            if not changed:
                continue
            # Coalesce rapid multi-file saves briefly before running incremental rescan.
            if self._watch_stop.wait(min(0.35, self.watch_interval)):
                break
            final_snap = _snapshot_watch_tree(proj)
            changed = _diff_snapshots(prev_snap, final_snap)
            prev_snap = final_snap
            if not changed:
                continue
            if not self._watch_scan_lock.acquire(blocking=False):
                continue
            try:
                res = self.analyze(proj, include_sca=self.default_include_sca)
                self.publish_live_event("live_update", {
                    "project_path": res["project_path"],
                    "project_name": res["project_name"],
                    "changed_files": changed[:8],
                    "changed_count": len(changed),
                    "duration_ms": res["duration_ms"],
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),
                    "report": serialize_spa_report(res),
                })
            except Exception:
                pass
            finally:
                self._watch_scan_lock.release()

    def list_projects(self) -> list[dict[str, Any]]:
        """Return discovered + custom projects annotated with cached scan status."""
        base = discover_projects(self.workspace)
        seen = {p["path"] for p in base}
        with self.lock:
            customs = list(self.custom_paths)
            cached_snapshot = dict(self.cache)
            active = self.active_project
        for raw in customs:
            p = Path(raw)
            if raw not in seen and p.is_dir():
                base.insert(0, {
                    "name": p.name, "path": raw,
                    "tags": _detect_project_tags(p), "has_code_markers": True, "custom": True,
                })
                seen.add(raw)
        enriched: list[dict[str, Any]] = []
        for item in base:
            hit = cached_snapshot.get(item["path"])
            row = {**item, "active": item["path"] == active, "scanned": hit is not None}
            if hit:
                q_num = (hit.get("scores") or {}).get("quality")
                row.update({
                    "passed": hit["passed"],
                    "scores": hit["scores"],
                    "quality_display": f"{q_num:.0f}" if isinstance(q_num, (int, float)) else "–",
                    "total_findings": hit["total_findings"],
                    "severity_counts": hit["severity_counts"],
                    "scanned_at": hit["scanned_at"],
                    "duration_ms": hit["duration_ms"],
                })
            enriched.append(row)
        return enriched

    def portfolio_snapshot(self) -> dict[str, Any]:
        """Build the Multi-Project Portfolio matrix without running blocking scans."""
        projects = self.list_projects()
        rows: list[dict[str, Any]] = []
        failing_gates = 0
        fleet_kev_or_high = 0
        dirty_repos = 0
        stale_count = 0

        for p in projects:
            if not p.get("has_code_markers") and not p.get("scanned"):
                continue
            ppath = Path(p["path"])
            git_info = ops.get_git_diff_scope(ppath, base="working") if "Git" in (p.get("tags") or []) else {"available": False, "branch": "", "dirty": False, "total_changed_files": 0}
            if git_info.get("dirty"):
                dirty_repos += 1
            hist = _git_forensics.load_history(ppath)[-14:]
            spark = [float(h["quality"]) for h in hist if isinstance(h.get("quality"), (int, float))]

            with self.lock:
                hit = self.cache.get(p["path"])

            if hit:
                if not hit["passed"]:
                    failing_gates += 1
                vulns = (hit.get("sbom_summary") or {}).get("vulnerabilities") or []
                kev_high = sum(
                    1 for v in vulns
                    if v.get("kev") or (v.get("severity") == "high" and v.get("reachability") in ("Reachable Function", "Reachable Dependency", "Reachable by Inclusion"))
                )
                fleet_kev_or_high += kev_high
                sbom_q = (hit.get("sbom_summary") or {}).get("quality") or {}
                cra_ready = bool((sbom_q.get("score") or 0) >= 70)
                foren = hit.get("forensics") or {}
                commits = int(foren.get("commits_analyzed") or 0)
                ai_commits = int(foren.get("ai_attributed_commits") or 0)
                ai_pct = round((ai_commits / commits) * 100) if commits > 0 else None
                rows.append({
                    **p,
                    "branch": git_info.get("branch", ""),
                    "dirty": bool(git_info.get("dirty")),
                    "changed_files": int(git_info.get("total_changed_files") or 0),
                    "sparkline": spark,
                    "kev_or_high_cves": kev_high,
                    "total_cves": len(vulns),
                    "ai_churn_pct": ai_pct,
                    "cra_ready": cra_ready,
                    "sbom_grade": sbom_q.get("grade") or "—",
                })
            else:
                stale_count += 1
                rows.append({
                    **p,
                    "branch": git_info.get("branch", ""),
                    "dirty": bool(git_info.get("dirty")),
                    "changed_files": int(git_info.get("total_changed_files") or 0),
                    "sparkline": spark,
                    "kev_or_high_cves": 0,
                    "total_cves": 0,
                    "ai_churn_pct": None,
                    "cra_ready": False,
                    "sbom_grade": "—",
                })

        return {
            "ok": True,
            "workspace": str(self.workspace),
            "summary": {
                "total_repos": len(rows),
                "failing_gates": failing_gates,
                "fleet_kev_or_high": fleet_kev_or_high,
                "dirty_repos": dirty_repos,
                "unscanned_or_stale": stale_count,
            },
            "repos": rows,
        }

    def analyze(
        self,
        project_path: str | Path,
        *,
        include_sca: bool | None = None,
        include_security: bool = False,
        include_ai_guard: bool = True,
        scan_history: bool = False,
        progress_cb: Any = None,
    ) -> dict[str, Any]:
        """Run a fresh analysis on `project_path`, update cache & active selection."""
        target = Path(project_path).expanduser()
        if not target.is_absolute():
            target = self.workspace / target
        resolved = target.resolve()
        if not resolved.is_dir():
            raise ValueError(f"Not an existing directory: {resolved}")

        sca_flag = self.default_include_sca if include_sca is None else bool(include_sca)
        res = run_full_analysis(
            resolved,
            include_sca=sca_flag,
            include_security=bool(include_security),
            include_ai_guard=bool(include_ai_guard),
            scan_history=bool(scan_history),
            progress_cb=progress_cb,
        )
        key = str(resolved)
        with self.lock:
            self.cache[key] = res
            self.active_project = key
            self._last_scan_finished = time.monotonic()
            if resolved.parent != self.workspace and key not in self.custom_paths:
                self.custom_paths.append(key)
        return res

    def start_async_scan(
        self,
        project_path: str | Path,
        *,
        include_sca: bool | None = None,
        include_security: bool = False,
        include_ai_guard: bool = True,
        scan_history: bool = False,
    ) -> _ScanJob:
        """Launch a background streaming scan and return its `_ScanJob` handle."""
        target = Path(project_path).expanduser()
        if not target.is_absolute():
            target = self.workspace / target
        resolved = target.resolve()
        if not resolved.is_dir():
            raise ValueError(f"Not an existing directory: {resolved}")

        scan_id = uuid.uuid4().hex[:12]
        job = _ScanJob(scan_id, str(resolved))
        with self.lock:
            self.scans[scan_id] = job
            if len(self.scans) > 25:
                oldest = list(self.scans.keys())[:-25]
                for k in oldest:
                    self.scans.pop(k, None)

        def _worker() -> None:
            job.publish("scan_start", {"scan_id": scan_id, "project_name": resolved.name, "project_path": str(resolved)})
            try:
                res = self.analyze(
                    resolved,
                    include_sca=include_sca,
                    include_security=include_security,
                    include_ai_guard=include_ai_guard,
                    scan_history=scan_history,
                    progress_cb=lambda ev: job.publish("stage", ev),
                )
                url = "/?" + urllib.parse.urlencode({"project": res["project_path"]})
                job.publish(
                    "scan_complete",
                    {
                        "scan_id": scan_id,
                        "ok": True,
                        "url": url,
                        "report": serialize_spa_report(res),
                        "projects": self.list_projects(),
                    },
                    finish=True,
                )
            except Exception as exc:
                job.publish("scan_error", {"scan_id": scan_id, "error": str(exc)}, finish=True)

        threading.Thread(target=_worker, daemon=True).start()
        return job

    def refresh_cached_triage(self, project_path: str | Path) -> dict[str, Any] | None:
        """Update cached findings, rule feedback, and VEX state immediately after write-back."""
        key = str(Path(project_path).expanduser().resolve())
        root = Path(key)
        with self.lock:
            hit = self.cache.get(key)
            if not hit:
                return None
            suppressed_map = ops.active_suppressed_fingerprints(root)
            bl_fps = _baseline.load(root)
            kept = [
                f for f in hit["findings"]
                if f.get("fingerprint") not in suppressed_map and f.get("fingerprint") not in bl_fps
            ]
            sev_counts = {"high": 0, "medium": 0, "low": 0, "info": 0}
            for f in kept:
                s = str(f.get("severity") or "low").lower()
                sev_counts[s if s in sev_counts else "low"] += 1
            hit["findings"] = kept
            hit["total_findings"] = len(kept)
            hit["severity_counts"] = sev_counts
            hit["rule_feedback"] = ops.load_rule_feedback_stats(root, kept)
            hit["saved_vex"] = _load_saved_vex_map(root)
            return serialize_spa_report(hit)

    def get_or_analyze(self, project_path: str | None = None) -> dict[str, Any]:
        """Return cached analysis for `project_path` (or active project), scanning if needed."""
        with self.lock:
            key = str(Path(project_path).expanduser().resolve()) if project_path else self.active_project
            if key and key in self.cache:
                self.active_project = key
                return self.cache[key]
        if not key:
            raise ValueError(f"No analyzable projects found in {self.workspace}")
        return self.analyze(key)

    def render_html(self, project_path: str | None = None, *, base_url: str = "") -> str:
        """Render the fallback single-file workbench HTML dashboard for a project."""
        res = self.get_or_analyze(project_path)
        wb_meta = {
            "enabled": True,
            "workspace": str(self.workspace),
            "project_path": res["project_path"],
            "projects": self.list_projects(),
            "mcp_url": f"{base_url}/mcp" if base_url else "/mcp",
            "duration_ms": res["duration_ms"],
            "scanned_at": res["scanned_at"],
            "include_sca": not (res["metadata"] or {}).get("sca_skipped"),
        }
        return reporters.format_html(
            res["findings"],
            project_name=res["project_name"],
            scores=res["scores"],
            metrics=res["metrics"],
            metadata=res["metadata"],
            sbom=res["sbom_summary"],
            ai_guard=res["ai_guard_meta"],
            gate=res["gate"],
            forensics=res["forensics"],
            history=res["history"],
            workbench=wb_meta,
        )


def _is_local_host_header(host: str) -> bool:
    """Guard against DNS rebinding by accepting only localhost Host headers."""
    clean = (host or "").strip().lower()
    return not clean or any(clean == p or clean.startswith(p + ":") for p in _ALLOWED_HOST_PREFIXES)


def _is_local_origin(origin: str) -> bool:
    """Accept only localhost HTTP(S) origins on mutating requests."""
    clean = (origin or "").strip()
    if not clean:
        return True
    parsed = urllib.parse.urlsplit(clean)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return _is_local_host_header(parsed.netloc)


def _inject_auth_meta(html_text: str, token: str) -> str:
    """Inject the per-session auth token meta tag into served HTML."""
    meta = f'<meta name="rg-auth-token" content="{token}" />'
    if "</head>" in html_text:
        return html_text.replace("</head>", f"  {meta}\n  </head>", 1)
    return meta + "\n" + html_text


def _serve_spa_asset(spa_dir: Path, rel_path: str) -> tuple[bytes, str] | None:
    """Safely load a compiled SPA asset inside `spa_dir`, rejecting traversal."""
    root = spa_dir.resolve()
    target = (root / rel_path.lstrip("/")).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    if not target.is_file():
        return None
    ctype, _ = mimetypes.guess_type(target.name)
    if target.suffix == ".js":
        ctype = "application/javascript; charset=utf-8"
    elif target.suffix == ".css":
        ctype = "text/css; charset=utf-8"
    elif target.suffix == ".woff2":
        ctype = "font/woff2"
    elif target.suffix == ".svg":
        ctype = "image/svg+xml"
    return target.read_bytes(), ctype or "application/octet-stream"


def _make_handler(state: WorkbenchState, verbose: bool = False) -> type[BaseHTTPRequestHandler]:
    """Create a request handler class bound to `state`."""

    class _WorkbenchHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            if verbose:
                super().log_message(fmt, *args)

        def _send_bytes(self, status: int, body: bytes, content_type: str, cache: str = "no-store") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, payload: Any) -> None:
            data = json.dumps(payload, default=str).encode("utf-8")
            self._send_bytes(status, data, "application/json; charset=utf-8")

        def _begin_sse(self, *, close_on_end: bool = False) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close" if close_on_end else "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            if close_on_end:
                self.close_connection = True

        def _write_sse(self, event_name: str, payload: Any) -> bool:
            try:
                frame = f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"
                self.wfile.write(frame.encode("utf-8"))
                self.wfile.flush()
                return True
            except (BrokenPipeError, ConnectionResetError, OSError):
                return False

        def _write_sse_keepalive(self) -> bool:
            try:
                self.wfile.write(b": keepalive\n\n")
                self.wfile.flush()
                return True
            except (BrokenPipeError, ConnectionResetError, OSError):
                return False

        def _read_json_body(self) -> tuple[Any, str | None]:
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                return None, "Invalid Content-Length"
            if length <= 0 or length > 2_000_000:
                return None, "Empty or oversized JSON request body"
            raw = self.rfile.read(length)
            try:
                return json.loads(raw.decode("utf-8")), None
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                return None, f"Invalid JSON: {exc}"

        def _check_host(self) -> bool:
            if not _is_local_host_header(self.headers.get("Host", "")):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden host header"})
                return False
            return True

        def _extract_auth_token(self) -> str:
            tok = (self.headers.get("X-RG-Token") or "").strip()
            if tok:
                return tok
            auth = (self.headers.get("Authorization") or "").strip()
            if auth.lower().startswith("bearer "):
                return auth[7:].strip()
            return ""

        def _check_mutating_auth(self) -> bool:
            origin = self.headers.get("Origin") or ""
            if origin and not _is_local_origin(origin):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden cross-origin request"})
                return False
            fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if fetch_site and fetch_site not in ("same-origin", "none"):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden cross-site request"})
                return False
            provided = self._extract_auth_token()
            if not provided or not hmac.compare_digest(provided, state.auth_token):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Missing or invalid session auth token"})
                return False
            return True

        def do_OPTIONS(self) -> None:
            if not self._check_host():
                return
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Allow", "GET, POST, OPTIONS")
            self.end_headers()

        def _handle_sse_scan(self, scan_id: str) -> None:
            with state.lock:
                job = state.scans.get(scan_id)
            if not job:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown scan id: {scan_id}"})
                return
            self._begin_sse(close_on_end=True)
            q = job.subscribe()
            try:
                while True:
                    try:
                        item = q.get(timeout=15.0)
                    except queue.Empty:
                        if not self._write_sse_keepalive():
                            break
                        continue
                    if item is None:
                        break
                    ev_name, payload = item
                    if not self._write_sse(ev_name, payload):
                        break
            finally:
                job.unsubscribe(q)

        def _handle_sse_mcp(self) -> None:
            self._begin_sse()
            history, q = state.subscribe_mcp()
            try:
                if not self._write_sse("snapshot", {"events": history}):
                    return
                while True:
                    try:
                        ev = q.get(timeout=15.0)
                    except queue.Empty:
                        if not self._write_sse_keepalive():
                            break
                        continue
                    if not self._write_sse("mcp_call", ev):
                        break
            finally:
                state.unsubscribe_mcp(q)

        def _handle_sse_live(self) -> None:
            self._begin_sse()
            enabled, q = state.subscribe_live()
            try:
                if not self._write_sse("watch_state", {"enabled": enabled}):
                    return
                while True:
                    try:
                        ev_name, payload = q.get(timeout=15.0)
                    except queue.Empty:
                        if not self._write_sse_keepalive():
                            break
                        continue
                    if not self._write_sse(ev_name, payload):
                        break
            finally:
                state.unsubscribe_live(q)

        def do_GET(self) -> None:
            if not self._check_host():
                return
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if route == "/api/health":
                self._send_json(HTTPStatus.OK, {
                    "ok": True, "service": "repo-guard-workbench",
                    "version": get_tool_version(), "workspace": str(state.workspace),
                    "spa_enabled": state.has_spa(), "mcp_endpoint": "/mcp",
                    "watch_enabled": state.watch_enabled,
                })
                return
            if route == "/api/projects":
                self._send_json(HTTPStatus.OK, {
                    "workspace": str(state.workspace),
                    "active_project": state.active_project,
                    "projects": state.list_projects(),
                })
                return
            if route == "/api/portfolio":
                self._send_json(HTTPStatus.OK, state.portfolio_snapshot())
                return
            if route == "/api/mcp-info":
                host_hdr = self.headers.get("Host") or "127.0.0.1:18766"
                with state.lock:
                    recent = list(state.mcp_events[-20:])
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "version": get_tool_version(),
                    "workspace": str(state.workspace),
                    "http_endpoint": f"http://{host_hdr}/mcp",
                    "stdio_config": agent_runtime._resolve_mcp_command(state.workspace),
                    "tools": agent_runtime._MCP_TOOLS,
                    "recent_events": recent,
                })
                return
            if route == "/api/mcp/events":
                self._handle_sse_mcp()
                return
            if route == "/api/live/events":
                self._handle_sse_live()
                return
            if route.startswith("/api/scans/") and route.endswith("/stream"):
                scan_id = route[len("/api/scans/") : -len("/stream")].strip("/")
                self._handle_sse_scan(scan_id)
                return
            if route == "/api/git/diff-scope":
                req_proj = (qs.get("project") or [state.active_project])[0]
                base = (qs.get("base") or ["working"])[0]
                if not req_proj:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No active project"})
                    return
                self._send_json(HTTPStatus.OK, ops.get_git_diff_scope(req_proj, base=base))
                return
            if route == "/api/history":
                req_proj = (qs.get("project") or [state.active_project])[0]
                if not req_proj:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No active project"})
                    return
                root = Path(req_proj).expanduser().resolve()
                hist = _git_forensics.load_history(root)
                fb = ops.load_rule_feedback_stats(root)
                self._send_json(HTTPStatus.OK, {"ok": True, "history": hist, "rule_feedback": fb})
                return
            if route == "/api/reachability":
                req_proj = (qs.get("project") or [state.active_project])[0]
                cve = (qs.get("cve") or [""])[0]
                if not req_proj or not cve:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing project or cve parameter"})
                    return
                try:
                    res = state.get_or_analyze(req_proj)
                    dag = ops.build_reachability_dag(req_proj, res.get("sbom_summary") or {}, cve)
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK if dag.get("ok") else HTTPStatus.NOT_FOUND, dag)
                return
            if route == "/api/report":
                req_proj = (qs.get("project") or [None])[0]
                try:
                    res = state.get_or_analyze(req_proj)
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, serialize_spa_report(res))
                return
            if route == "/api/file":
                req_proj = (qs.get("project") or [state.active_project])[0]
                rel_file = (qs.get("file") or [""])[0]
                line_num = int((qs.get("line") or ["1"])[0] or "1")
                radius = int((qs.get("radius") or ["12"])[0] or "12")
                if not req_proj:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No active project"})
                    return
                try:
                    ctx = read_file_context(req_proj, rel_file, focus_line=line_num, radius=radius)
                except PermissionError as exc:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
                    return
                except (ValueError, FileNotFoundError) as exc:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, ctx)
                return
            if route.startswith("/assets/") and state.has_spa():
                asset = _serve_spa_asset(state.spa_dir, route)
                if asset is not None:
                    data, ctype = asset
                    self._send_bytes(HTTPStatus.OK, data, ctype, cache="public, max-age=31536000, immutable")
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Asset not found: {route}"})
                return
            if route in ("/", "/index.html", "/corvid-health-sota.html"):
                if state.has_spa():
                    index_html = (state.spa_dir / "index.html").read_text(encoding="utf-8")
                    index_bytes = _inject_auth_meta(index_html, state.auth_token).encode("utf-8")
                    self._send_bytes(HTTPStatus.OK, index_bytes, "text/html; charset=utf-8")
                    return
                req_proj = (qs.get("project") or [None])[0]
                host_hdr = self.headers.get("Host") or "127.0.0.1"
                try:
                    html_doc = _inject_auth_meta(
                        state.render_html(req_proj, base_url=f"http://{host_hdr}"),
                        state.auth_token,
                    )
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                self._send_bytes(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {route}"})

        def do_POST(self) -> None:
            if not self._check_host():
                return
            if not self._check_mutating_auth():
                return
            route = urllib.parse.urlsplit(self.path).path

            if route == "/api/watch":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                val = state.set_watch_enabled(bool(body.get("enabled", True)))
                self._send_json(HTTPStatus.OK, {"ok": True, "watch_enabled": val})
                return

            if route == "/api/scans":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                raw_path = str(body.get("path") or state.active_project or "").strip()
                if not raw_path:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing 'path' field"})
                    return
                try:
                    job = state.start_async_scan(
                        raw_path,
                        include_sca=body.get("include_sca"),
                        include_security=bool(body.get("include_security", False)),
                        include_ai_guard=bool(body.get("include_ai_guard", True)),
                        scan_history=bool(body.get("scan_history", False)),
                    )
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.ACCEPTED, {
                    "ok": True, "scan_id": job.scan_id, "stream_url": f"/api/scans/{job.scan_id}/stream",
                })
                return

            if route == "/api/analyze":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                raw_path = str(body.get("path") or "").strip()
                if not raw_path:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing 'path' field"})
                    return
                try:
                    res = state.analyze(
                        raw_path,
                        include_sca=body.get("include_sca"),
                        include_security=bool(body.get("include_security", False)),
                        include_ai_guard=bool(body.get("include_ai_guard", True)),
                        scan_history=bool(body.get("scan_history", False)),
                    )
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                url = "/?" + urllib.parse.urlencode({"project": res["project_path"]})
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "project_name": res["project_name"],
                    "project_path": res["project_path"],
                    "passed": res["passed"],
                    "scores": res["scores"],
                    "total_findings": res["total_findings"],
                    "duration_ms": res["duration_ms"],
                    "url": url,
                    "report": serialize_spa_report(res),
                    "projects": state.list_projects(),
                })
                return

            if route == "/api/triage/action":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                proj = str(body.get("project") or state.active_project or "")
                try:
                    res = ops.apply_triage_action(
                        proj,
                        action=str(body.get("action") or ""),
                        findings=list(body.get("findings") or []),
                        reason=str(body.get("reason") or ""),
                        days=int(body.get("days") or 30),
                    )
                except (ValueError, PermissionError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                updated = state.refresh_cached_triage(proj)
                self._send_json(HTTPStatus.OK, {**res, "report": updated})
                return

            if route == "/api/vex/statement":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                proj = str(body.get("project") or state.active_project or "")
                try:
                    res = ops.write_vex_statement(
                        proj,
                        cve_id=str(body.get("cve_id") or ""),
                        purl=str(body.get("purl") or ""),
                        status=str(body.get("status") or ""),
                        justification=str(body.get("justification") or ""),
                        impact_statement=str(body.get("impact_statement") or ""),
                        action_statement=str(body.get("action_statement") or ""),
                        review_days=int(body.get("review_days") or 90),
                        reachability_proof=str(body.get("reachability_proof") or ""),
                    )
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                updated = state.refresh_cached_triage(proj)
                self._send_json(HTTPStatus.OK, {**res, "report": updated})
                return

            if route == "/api/autofix/preview":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                proj = str(body.get("project") or state.active_project or "")
                finding = body.get("finding")
                if not proj or not isinstance(finding, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing project or finding"})
                    return
                try:
                    prev = ops.preview_autofix(proj, finding)
                except PermissionError as exc:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, prev)
                return

            if route == "/api/autofix/apply":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                proj = str(body.get("project") or state.active_project or "")
                try:
                    applied = ops.apply_autofix(
                        proj,
                        rel_file=str(body.get("file") or ""),
                        new_text=str(body.get("new_text") or ""),
                        expected_sha256=str(body.get("expected_sha256") or ""),
                    )
                except PermissionError as exc:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
                    return
                except (ValueError, FileNotFoundError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                if applied.get("conflict"):
                    self._send_json(HTTPStatus.CONFLICT, applied)
                    return
                self._send_json(HTTPStatus.OK, applied)
                return

            if route == "/api/autofix/revert":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                try:
                    rev = ops.revert_autofix(str(body.get("revert_id") or ""))
                except FileNotFoundError as exc:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, rev)
                return

            if route == "/api/autofix/verify-tests":
                body, err = self._read_json_body()
                if err or not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Expected JSON object"})
                    return
                proj = str(body.get("project") or state.active_project or "")
                rel_file = str(body.get("file") or "").strip()
                if not proj or not rel_file:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing project or file"})
                    return
                try:
                    res = ops.verify_autofix_tests(
                        proj,
                        rel_file=rel_file,
                        revert_id=str(body.get("revert_id") or ""),
                        auto_revert_on_fail=bool(body.get("auto_revert_on_fail", False)),
                    )
                except PermissionError as exc:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
                    return
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, res)
                return

            if route == "/mcp":
                body, err = self._read_json_body()
                if err:
                    self._send_json(HTTPStatus.BAD_REQUEST, {
                        "jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": err},
                    })
                    return

                def _dispatch_one(req_obj: dict[str, Any]) -> dict[str, Any] | None:
                    t0_mcp = time.monotonic()
                    resp = agent_runtime.handle_mcp_request(req_obj, state.workspace)
                    ms = int(round((time.monotonic() - t0_mcp) * 1000))
                    method = str(req_obj.get("method") or "")
                    params = req_obj.get("params") or {}
                    tool_name = str(params.get("name") or method) if method == "tools/call" else method
                    ok_flag = True
                    if isinstance(resp, dict):
                        if resp.get("error"):
                            ok_flag = False
                        elif isinstance(resp.get("result"), dict) and resp["result"].get("isError"):
                            ok_flag = False
                    state.record_mcp_event({
                        "id": uuid.uuid4().hex[:8],
                        "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),
                        "method": method,
                        "tool": tool_name,
                        "duration_ms": ms,
                        "ok": ok_flag,
                    })
                    return resp

                if isinstance(body, list):
                    resps = [r for item in body if isinstance(item, dict) and (r := _dispatch_one(item)) is not None]
                    if not resps:
                        self._send_bytes(HTTPStatus.ACCEPTED, b"", "application/json")
                        return
                    self._send_json(HTTPStatus.OK, resps)
                    return
                if isinstance(body, dict):
                    resp = _dispatch_one(body)
                    if resp is None:
                        self._send_bytes(HTTPStatus.ACCEPTED, b"", "application/json")
                        return
                    self._send_json(HTTPStatus.OK, resp)
                    return
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON-RPC payload"})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {route}"})

    return _WorkbenchHandler


def create_workbench_server(
    workspace: Path | str,
    *,
    initial_project: Path | str | None = None,
    host: str = "127.0.0.1",
    port: int = 18766,
    include_sca: bool = True,
    verbose: bool = False,
    spa_dir: Path | None = None,
    auth_token: str | None = None,
    watch_enabled: bool = True,
    watch_interval: float = 1.2,
) -> tuple[ThreadingHTTPServer, WorkbenchState]:
    """Instantiate a hardened localhost `ThreadingHTTPServer` and `WorkbenchState`."""
    state = WorkbenchState(
        workspace, initial_project=initial_project,
        default_include_sca=include_sca, spa_dir=spa_dir,
        auth_token=auth_token, watch_enabled=watch_enabled,
        watch_interval=watch_interval,
    )
    if watch_enabled:
        state.start_watcher()
    handler = _make_handler(state, verbose=verbose)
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
        pass
    finally:
        state.stop_watcher()
        server.server_close()
    return 0
