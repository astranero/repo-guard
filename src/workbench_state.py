#!/usr/bin/env python3
"""
workbench_state — Thread-safe Workspace State, Scan Cache & Portfolio Aggregator.

Coordinates project discovery, cached analyses, portfolio snapshots, async scans,
and fallback HTML rendering while delegating SSE brokering and file watching to
`ScanEventHub` and `WorkspaceWatcher`.
"""
from __future__ import annotations

import concurrent.futures
import copy
import secrets
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

import git_forensics as _git_forensics
import reporters
import workbench_ops as ops
from workbench_analysis import (
    count_severities,
    detect_project_tags,
    discover_projects,
    load_all_baselined_fingerprints,
    load_saved_vex_map,
    partition_triage_findings,
    recompute_cached_gate,
    resolve_default_spa_dir,
    run_full_analysis,
    serialize_spa_report,
)
from workbench_watch import ScanEventHub, ScanJob, WorkspaceWatcher

PORTFOLIO_CACHE_TTL = 5.0
PORTFOLIO_MAX_WORKERS = 6
REACHABLE_VULN_STATES = frozenset({
    "Reachable Function", "Reachable Dependency", "Reachable by Inclusion",
})
_INIT_OPTION_KEYS = frozenset({
    "default_include_sca", "spa_dir", "auth_token", "watch_enabled", "watch_interval",
})
_ANALYZE_OPTION_KEYS = frozenset({
    "include_security", "include_ai_guard", "scan_history", "progress_cb",
})


def _validate_options(func_name: str, options: dict[str, Any], allowed: frozenset[str]) -> None:
    """Raise TypeError if `options` contains unknown keyword arguments."""
    unknown = set(options) - allowed
    if unknown:
        raise TypeError(f"{func_name}() got unexpected keyword argument(s): {', '.join(sorted(unknown))}")


def _project_git_info(project: dict[str, Any], ppath: Path) -> dict[str, Any]:
    """Return working-tree git summary for git-tagged repos, or an unavailable stub."""
    if "Git" in (project.get("tags") or []):
        return ops.get_git_diff_scope(ppath, base="working")
    return {"available": False, "branch": "", "dirty": False, "total_changed_files": 0}


def _count_kev_or_high_vulns(vulns: list[dict[str, Any]]) -> int:
    """Count KEV advisories or reachable high-severity vulnerabilities."""
    total = 0
    for vuln in vulns:
        is_kev = bool(vuln.get("kev"))
        is_reach_high = vuln.get("severity") == "high" and vuln.get("reachability") in REACHABLE_VULN_STATES
        if is_kev or is_reach_high:
            total += 1
    return total


def build_portfolio_row(
    project: dict[str, Any],
    git_info: dict[str, Any],
    spark: list[float],
    hit: dict[str, Any] | None,
) -> tuple[dict[str, Any], int, bool]:
    """Assemble one portfolio matrix row and return `(row, kev_high_count, gate_failed)`."""
    base_row = {
        **project,
        "branch": git_info.get("branch", ""),
        "dirty": bool(git_info.get("dirty")),
        "changed_files": int(git_info.get("total_changed_files") or 0),
        "sparkline": spark,
    }
    if not hit:
        base_row.update({
            "kev_or_high_cves": 0, "total_cves": 0,
            "ai_churn_pct": None, "cra_ready": False, "sbom_grade": "—",
        })
        return base_row, 0, False

    sbom_summary = hit.get("sbom_summary") or {}
    vulns = sbom_summary.get("vulnerabilities") or []
    kev_high = _count_kev_or_high_vulns(vulns)
    sbom_q = sbom_summary.get("quality") or {}
    foren = hit.get("forensics") or {}
    commits = int(foren.get("commits_analyzed") or 0)
    ai_commits = int(foren.get("ai_attributed_commits") or 0)
    base_row.update({
        "kev_or_high_cves": kev_high,
        "total_cves": len(vulns),
        "ai_churn_pct": round((ai_commits / commits) * 100) if commits > 0 else None,
        "cra_ready": bool((sbom_q.get("score") or 0) >= 70),
        "sbom_grade": sbom_q.get("grade") or "—",
    })
    return base_row, kev_high, not hit["passed"]


def probe_portfolio_repo(proj: dict[str, Any]) -> tuple[dict[str, Any], list[float]]:
    """Probe working-tree git status and recent quality history for one portfolio repo."""
    ppath = Path(proj["path"])
    git_info = _project_git_info(proj, ppath)
    hist = _git_forensics.load_history(ppath)[-14:]
    spark = [float(h["quality"]) for h in hist if isinstance(h.get("quality"), (int, float))]
    return git_info, spark


def _resolve_probe_fn() -> Any:
    """Resolve portfolio probe callable (respecting monkeypatches on `dashboard_server`)."""
    ds = sys.modules.get("dashboard_server")
    if ds is not None and hasattr(ds, "_probe_portfolio_repo"):
        return ds._probe_portfolio_repo
    return probe_portfolio_repo


def _probe_portfolio_repos(
    candidates: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], list[float]]]:
    """Probe git status and trend history across candidate repos concurrently."""
    probe_fn = _resolve_probe_fn()
    if len(candidates) <= 1:
        return [probe_fn(proj) for proj in candidates]
    workers = min(PORTFOLIO_MAX_WORKERS, len(candidates))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(probe_fn, candidates))


def _resolve_target_dir(workspace: Path, project_path: str | Path) -> Path:
    """Resolve `project_path` relative to `workspace` and ensure it exists as a directory."""
    target = Path(project_path).expanduser()
    if not target.is_absolute():
        target = workspace / target
    resolved = target.resolve()
    if not resolved.is_dir():
        raise ValueError(f"Not an existing directory: {resolved}")
    return resolved


def _annotate_project_row(
    item: dict[str, Any], hit: dict[str, Any] | None, active: str | None,
) -> dict[str, Any]:
    """Merge cached scan telemetry into a discovered project listing entry."""
    row = {**item, "active": item["path"] == active, "scanned": hit is not None}
    if not hit:
        return row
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
    return row


def _build_portfolio_snapshot(
    workspace: Path,
    candidates: list[dict[str, Any]],
    probed: list[tuple[dict[str, Any], list[float]]],
    cache_snap: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate probed portfolio rows and summary counters into a response payload."""
    rows: list[dict[str, Any]] = []
    failing_gates = 0
    fleet_kev_or_high = 0
    dirty_repos = 0
    stale_count = 0
    for proj, (git_info, spark) in zip(candidates, probed):
        dirty_repos += int(bool(git_info.get("dirty")))
        hit = cache_snap.get(proj["path"])
        row, kev_high, gate_failed = build_portfolio_row(proj, git_info, spark, hit)
        rows.append(row)
        fleet_kev_or_high += kev_high
        failing_gates += int(gate_failed)
        stale_count += int(hit is None)
    return {
        "ok": True,
        "workspace": str(workspace),
        "summary": {
            "total_repos": len(rows),
            "failing_gates": failing_gates,
            "fleet_kev_or_high": fleet_kev_or_high,
            "dirty_repos": dirty_repos,
            "unscanned_or_stale": stale_count,
        },
        "repos": rows,
    }


def _apply_triage_update(
    hit: dict[str, Any],
    suppressed_map: dict[str, Any],
    bl_fps: set[str],
    rule_feedback: dict[str, Any],
    saved_vex: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Recompute triage counts from immutable raw findings so unmute restores findings cleanly."""
    raw_findings = hit.setdefault("_raw_findings", copy.deepcopy(hit["findings"]))
    base_bl = int(hit.setdefault("_base_baselined", int(hit.get("baselined") or 0)))
    base_sn = int(hit.setdefault("_base_snoozed", int((hit.get("metadata") or {}).get("snoozed_or_muted") or 0)))
    kept, newly_bl, newly_sn = partition_triage_findings(raw_findings, suppressed_map, bl_fps)
    total_bl, total_sn = base_bl + newly_bl, base_sn + newly_sn
    passed, gate_info = recompute_cached_gate(hit, kept, total_bl)
    hit["findings"] = kept
    hit["total_findings"] = len(kept)
    hit["severity_counts"] = count_severities(kept)
    hit["baselined"] = total_bl
    if isinstance(hit.get("metadata"), dict):
        hit["metadata"]["baselined"] = total_bl
        hit["metadata"]["snoozed_or_muted"] = total_sn
    hit["passed"] = passed
    hit["gate"] = gate_info
    hit["rule_feedback"] = rule_feedback
    hit["saved_vex"] = saved_vex
    return serialize_spa_report(hit)


class WorkbenchState:
    """Thread-safe workspace state, scan cache, and portfolio snapshot coordinator."""

    def __init__(
        self,
        workspace: Path | str,
        *,
        initial_project: Path | str | None = None,
        **options: Any,
    ) -> None:
        """Initialize workspace state, event hub, and background file watcher."""
        _validate_options("WorkbenchState", options, _INIT_OPTION_KEYS)
        self.workspace = Path(workspace).expanduser().resolve()
        self.default_include_sca = bool(options.get("default_include_sca", True))
        spa_opt = options.get("spa_dir")
        self.spa_dir = spa_opt if spa_opt is not None else resolve_default_spa_dir()
        self.auth_token = str(options.get("auth_token") or "").strip() or secrets.token_urlsafe(32)
        self.watch_enabled = bool(options.get("watch_enabled", True))
        self.watch_interval = max(0.15, float(options.get("watch_interval", 1.2)))
        self.lock = threading.Lock()
        self.cache: dict[str, dict[str, Any]] = {}
        self.custom_paths: list[str] = []
        self.active_project: str | None = None
        self._last_scan_finished: float = 0.0
        self._portfolio_cache: tuple[float, dict[str, Any]] | None = None

        self.events = ScanEventHub(self.lock)
        self.scans = self.events.scans
        self.mcp_events = self.events.mcp_events
        self.mcp_subscribers = self.events.mcp_subscribers
        self.live_subscribers = self.events.live_subscribers
        self.record_mcp_event = self.events.record_mcp_event
        self.subscribe_mcp = self.events.subscribe_mcp
        self.unsubscribe_mcp = self.events.unsubscribe_mcp
        self.publish_live_event = self.events.publish_live_event
        self.unsubscribe_live = self.events.unsubscribe_live

        def _watch_state_snapshot() -> tuple[bool, str | None]:
            with self.lock:
                return self.watch_enabled, self.active_project

        def _watch_rescan(proj: str) -> dict[str, Any]:
            res = self.analyze(proj, include_sca=self.default_include_sca)
            with self.lock:
                self._portfolio_cache = None
            return res

        self._watcher = WorkspaceWatcher(
            interval=self.watch_interval,
            get_state=_watch_state_snapshot,
            run_rescan=_watch_rescan,
            publish_event=self.events.publish_live_event,
        )
        self.start_watcher = self._watcher.start
        self.stop_watcher = self._watcher.stop
        self._init_active_project(initial_project)

    def _init_active_project(self, initial_project: Path | str | None) -> None:
        """Select initial active project from explicit path or workspace discovery."""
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
        with self.lock:
            spa_dir = self.spa_dir
        return bool(spa_dir and (spa_dir / "index.html").is_file())

    def subscribe_live(self) -> tuple[bool, Any]:
        """Subscribe to live file-watcher SSE updates and return `(watch_enabled, queue)`."""
        with self.lock:
            enabled = self.watch_enabled
        return self.events.subscribe_live(enabled)

    def set_watch_enabled(self, enabled: bool) -> bool:
        """Toggle live auto-rescan watching and notify subscribed SSE clients."""
        with self.lock:
            self.watch_enabled = bool(enabled)
            state_val = self.watch_enabled
        self.events.publish_live_event("watch_state", {"enabled": state_val})
        return state_val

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
                    "tags": detect_project_tags(p), "has_code_markers": True, "custom": True,
                })
                seen.add(raw)
        return [_annotate_project_row(item, cached_snapshot.get(item["path"]), active) for item in base]

    def portfolio_snapshot(self) -> dict[str, Any]:
        """Build the Multi-Project Portfolio matrix with concurrent git probes and 5s TTL cache."""
        now = time.monotonic()
        with self.lock:
            cached = self._portfolio_cache
            if cached is not None and (now - cached[0]) < PORTFOLIO_CACHE_TTL:
                return copy.deepcopy(cached[1])
        candidates = [
            proj for proj in self.list_projects()
            if proj.get("has_code_markers") or proj.get("scanned")
        ]
        probed = _probe_portfolio_repos(candidates)
        with self.lock:
            cache_snap = dict(self.cache)
        snapshot = _build_portfolio_snapshot(self.workspace, candidates, probed, cache_snap)
        with self.lock:
            self._portfolio_cache = (time.monotonic(), copy.deepcopy(snapshot))
        return snapshot

    def analyze(
        self,
        project_path: str | Path,
        *,
        include_sca: bool | None = None,
        **options: Any,
    ) -> dict[str, Any]:
        """Run a fresh analysis on `project_path`, update cache & active selection."""
        _validate_options("analyze", options, _ANALYZE_OPTION_KEYS)
        resolved = _resolve_target_dir(self.workspace, project_path)
        sca_flag = self.default_include_sca if include_sca is None else bool(include_sca)
        res = run_full_analysis(
            resolved,
            include_sca=sca_flag,
            include_security=bool(options.get("include_security", False)),
            include_ai_guard=bool(options.get("include_ai_guard", True)),
            scan_history=bool(options.get("scan_history", False)),
            progress_cb=options.get("progress_cb"),
        )
        key = str(resolved)
        res["_raw_findings"] = copy.deepcopy(res.get("findings") or [])
        res["_base_baselined"] = int(res.get("baselined") or 0)
        res["_base_snoozed"] = int((res.get("metadata") or {}).get("snoozed_or_muted") or 0)
        with self.lock:
            self.cache[key] = res
            self.active_project = key
            self._last_scan_finished = time.monotonic()
            self._portfolio_cache = None
            if resolved.is_relative_to(self.workspace) and resolved.parent != self.workspace and key not in self.custom_paths:
                self.custom_paths.append(key)
            return copy.deepcopy(res)

    def start_async_scan(
        self,
        project_path: str | Path,
        *,
        include_sca: bool | None = None,
        **options: Any,
    ) -> ScanJob:
        """Launch a background streaming scan and return its `ScanJob` handle."""
        _validate_options("start_async_scan", options, _ANALYZE_OPTION_KEYS - {"progress_cb"})
        resolved = _resolve_target_dir(self.workspace, project_path)
        job = self.events.create_scan_job(str(resolved))

        def _worker() -> None:
            job.publish("scan_start", {
                "scan_id": job.scan_id, "project_name": resolved.name, "project_path": str(resolved),
            })
            try:
                res = self.analyze(
                    resolved, include_sca=include_sca,
                    include_security=bool(options.get("include_security", False)),
                    include_ai_guard=bool(options.get("include_ai_guard", True)),
                    scan_history=bool(options.get("scan_history", False)),
                    progress_cb=lambda ev: job.publish("stage", ev),
                )
                url = "/?" + urllib.parse.urlencode({"project": res["project_path"]})
                job.publish(
                    "scan_complete",
                    {
                        "scan_id": job.scan_id, "ok": True, "url": url,
                        "report": serialize_spa_report(res), "projects": self.list_projects(),
                    },
                    finish=True,
                )
            except Exception as exc:
                job.publish("scan_error", {"scan_id": job.scan_id, "error": str(exc)}, finish=True)

        threading.Thread(target=_worker, daemon=True).start()
        return job

    def refresh_cached_triage(self, project_path: str | Path) -> dict[str, Any] | None:
        """Update cached findings, release gate, rule feedback, and VEX state after write-back."""
        key = str(Path(project_path).expanduser().resolve())
        root = Path(key)
        with self.lock:
            hit = self.cache.get(key)
            if not hit:
                return None
            prior_findings = list(hit.get("_raw_findings") or hit["findings"])

        suppressed_map = ops.active_suppressed_fingerprints(root)
        bl_fps = load_all_baselined_fingerprints(root)
        preview_kept, _, _ = partition_triage_findings(prior_findings, suppressed_map, bl_fps)
        rule_feedback = ops.load_rule_feedback_stats(root, preview_kept)
        saved_vex = load_saved_vex_map(root)

        with self.lock:
            hit = self.cache.get(key)
            if not hit:
                return None
            self._portfolio_cache = None
            return _apply_triage_update(hit, suppressed_map, bl_fps, rule_feedback, saved_vex)

    def get_or_analyze(self, project_path: str | None = None) -> dict[str, Any]:
        """Return cached analysis for `project_path` (or active project), scanning if needed."""
        with self.lock:
            key = str(Path(project_path).expanduser().resolve()) if project_path else self.active_project
            if key and key in self.cache:
                self.active_project = key
                return copy.deepcopy(self.cache[key])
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
            res["findings"], project_name=res["project_name"], scores=res["scores"],
            metrics=res["metrics"], metadata=res["metadata"], sbom=res["sbom_summary"],
            ai_guard=res["ai_guard_meta"], gate=res["gate"], forensics=res["forensics"],
            history=res["history"], workbench=wb_meta,
        )
