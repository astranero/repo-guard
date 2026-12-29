#!/usr/bin/env python3
"""
workbench_analysis — Workspace discovery, bounded file context, full analysis & SPA serialization.

Pure functions powering both the HTTP workbench server and MCP project tools.
"""
from __future__ import annotations

import concurrent.futures
import datetime
import json
import logging
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import baseline as _baseline
import state_paths
import workbench_ops as ops
from sarif_reporter import get_tool_version

_LOGGER = logging.getLogger(__name__)

IGNORED_DIRS = frozenset({
    "node_modules", "__pycache__", "venv", ".venv", "dist", "build", "target", "out", ".tox",
})
MARKER_TAGS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Python", ("pyproject.toml", "requirements.txt", "setup.py", "uv.lock", "poetry.lock", "Pipfile")),
    ("JS/TS", ("package.json", "tsconfig.json")),
    ("Rust", ("Cargo.toml",)),
    ("Go", ("go.mod",)),
    ("Ruby", ("Gemfile",)),
    ("PHP", ("composer.json",)),
    ("Git", (".git",)),
)
LANG_EXT = {
    ".py": "python", ".ts": "typescript", ".tsx": "tsx", ".js": "javascript", ".jsx": "jsx",
    ".rs": "rust", ".go": "go", ".json": "json", ".toml": "toml", ".yaml": "yaml",
    ".yml": "yaml", ".md": "markdown", ".sh": "bash", ".html": "html", ".css": "css",
    ".lock": "toml", ".txt": "text", ".dockerfile": "dockerfile",
}
_ANALYSIS_OPTION_KEYS = frozenset({
    "include_sca", "include_security", "include_ai_guard", "scan_history",
    "threshold", "exposure", "html_output", "sbom_output", "sbom_profile",
    "vex_output", "progress_cb",
})


def resolve_default_spa_dir() -> Path:
    """Prefer live `frontend/dist` in dev checkouts, falling back to packaged `repo_guard_ui/dist`."""
    dev_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if (dev_dist / "index.html").is_file():
        return dev_dist
    pkg_dist = Path(__file__).resolve().parent / "repo_guard_ui" / "dist"
    if (pkg_dist / "index.html").is_file():
        return pkg_dist
    return dev_dist


def detect_project_tags(project_dir: Path) -> list[str]:
    """Quickly detect repository ecosystem and VCS markers in a directory."""
    tags: list[str] = []
    for label, markers in MARKER_TAGS:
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
    except OSError as exc:
        _LOGGER.debug("Failed listing workspace directory %s: %s", root, exc)
        return []

    for child in entries:
        if not child.is_dir() or child.name.startswith(".") or child.name in IGNORED_DIRS:
            continue
        tags = detect_project_tags(child)
        discovered.append({
            "name": child.name,
            "path": str(child.resolve()),
            "tags": tags,
            "has_code_markers": bool(tags),
        })

    if not discovered:
        tags = detect_project_tags(root)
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
    lang = "dockerfile" if target.name.lower().startswith("dockerfile") else LANG_EXT.get(ext, "text")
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


def load_saved_vex_map(root: Path) -> dict[str, dict[str, Any]]:
    """Load persisted OpenVEX statements from `.repo-guard/vex.openvex.json` (or `.ai/` fallback)."""
    vex_file = state_paths.resolve_read_path(root, "vex.openvex.json")
    if not vex_file.is_file():
        return {}
    out: dict[str, dict[str, Any]] = {}
    try:
        doc = json.loads(vex_file.read_text(encoding="utf-8"))
        for stmt in (doc.get("statements") if isinstance(doc, dict) else None) or []:
            cid = str((stmt.get("vulnerability") or {}).get("name") or "")
            if cid:
                out[cid] = stmt
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        _LOGGER.debug("Failed loading saved OpenVEX map from %s: %s", vex_file, exc)
    return out


def emit_progress(
    progress_cb: Any, stage: str, status: str, detail: str = "", elapsed_ms: int = 0,
) -> None:
    """Safely deliver an analysis stage progress event to an optional callback."""
    if not progress_cb:
        return
    try:
        progress_cb({"stage": stage, "status": status, "detail": detail, "elapsed_ms": elapsed_ms})
    except (RuntimeError, ValueError, TypeError, OSError) as exc:
        _LOGGER.debug("Progress callback failed on stage %s: %s", stage, exc)


def count_severities(findings: list[dict[str, Any]]) -> dict[str, int]:
    """Count findings grouped by normalized severity bucket."""
    sev_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    for finding in findings:
        sev = str(finding.get("severity") or "low").lower()
        sev_counts[sev if sev in sev_counts else "low"] += 1
    return sev_counts


def load_all_baselined_fingerprints(root: Path) -> set[str]:
    """Load baselined fingerprints from CLI `.repo-guard/quality-baseline.json` (or `.ai/`) and workbench baseline."""
    fps = set(_baseline.load(root))
    wb_bl = root / ".repo-guard-baseline.json"
    if wb_bl.is_file():
        try:
            data = json.loads(wb_bl.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                fps.update(str(fp) for fp in (data.get("fingerprints") or ()) if fp)
        except (OSError, json.JSONDecodeError) as exc:
            _LOGGER.debug("Ignoring malformed baseline %s: %s", wb_bl, exc)
    return fps


def filter_suppressed_findings(
    tpath: Path, findings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int, int]:
    """Attach stable fingerprints and filter workbench-baselined and snoozed/muted findings."""
    suppressed_map = ops.active_suppressed_fingerprints(tpath)
    bl_fps = load_all_baselined_fingerprints(tpath)
    active_findings: list[dict[str, Any]] = []
    snoozed_count = 0
    wb_baselined = 0
    for finding in findings:
        fp = _baseline.fingerprint(finding)
        enriched = {**finding, "fingerprint": fp}
        if fp in bl_fps:
            wb_baselined += 1
        elif fp in suppressed_map:
            snoozed_count += 1
        else:
            active_findings.append(enriched)
    return active_findings, snoozed_count, wb_baselined


def partition_triage_findings(
    findings: list[dict[str, Any]],
    suppressed_map: dict[str, Any],
    bl_fps: set[str],
) -> tuple[list[dict[str, Any]], int, int]:
    """Filter baselined and snoozed/muted findings, returning `(kept, newly_bl, newly_sn)`."""
    kept: list[dict[str, Any]] = []
    newly_bl = 0
    newly_sn = 0
    for finding in findings:
        fp = finding.get("fingerprint")
        if fp in bl_fps:
            newly_bl += 1
        elif fp in suppressed_map:
            newly_sn += 1
        else:
            kept.append(finding)
    return kept, newly_bl, newly_sn


def recompute_cached_gate(
    hit: dict[str, Any],
    kept: list[dict[str, Any]],
    baselined_count: int,
) -> tuple[bool, dict[str, Any]]:
    """Re-evaluate release gate pass/fail and reasons from stored scores and threshold."""
    import ai_repo_cli as cli

    gate_prev = hit.get("gate") or {}
    meta = hit.get("metadata") or {}
    threshold = float(gate_prev.get("threshold", meta.get("threshold", 70.0)))
    scores = hit.get("scores") or {}
    flags = hit.get("_gate_flags") or {}
    errored = list(flags.get("errored") or [])
    mi_fail = bool(flags.get("mi_fail"))
    tdr_fail = bool(flags.get("tdr_fail"))
    cov_fail = bool(flags.get("cov_fail"))
    gate_failed = cli._evaluate_check_gates(
        kept,
        (scores.get("quality"), scores.get("drift")),
        threshold=threshold,
        baselined=baselined_count,
        failed_gates=(bool(errored), mi_fail, tdr_fail, cov_fail),
    )
    gate_state = {
        "threshold": threshold,
        "errored": errored,
        "mi_fail": mi_fail,
        "tdr_fail": tdr_fail,
        "cov_fail": cov_fail,
    }
    reasons = cli._collect_gate_reasons(kept, scores, gate_state) if gate_failed else []
    return not gate_failed, {"passed": not gate_failed, "threshold": threshold, "reasons": reasons}


def _run_analysis_stages(
    cli: Any,
    tpath: Path,
    parsed: SimpleNamespace,
    cfg: Any,
    progress_cb: Any,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Execute AST, drift/structure (concurrently), and security/SBOM stages with SSE callbacks."""
    s1 = time.monotonic()
    emit_progress(progress_cb, "ast", "running", "Scanning AST complexity, quality & SAST rules")
    emit_progress(progress_cb, "drift", "running", "Checking architecture, clones & project structure")
    q_args = [str(tpath)] + (["--no-security"] if parsed.no_security else []) + ["--security-timeout", "60"]

    q_rep: dict[str, Any] = {}
    d_rep: dict[str, Any] = {}
    st_rep: dict[str, Any] = {}
    drift_parts_done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_q = pool.submit(cli._run_module_json, "slop_detector", q_args)
        f_d = pool.submit(cli._run_module_json, "drift_detector", [str(tpath)])
        f_st = pool.submit(cli._run_module_json, "structure_detector", [str(tpath)])
        for fut in concurrent.futures.as_completed((f_q, f_d, f_st)):
            elapsed = int((time.monotonic() - s1) * 1000)
            if fut is f_q:
                q_rep = fut.result()
                emit_progress(progress_cb, "ast", "done", f"{len(q_rep.get('findings') or [])} findings", elapsed)
                continue
            if fut is f_d:
                d_rep = fut.result()
            else:
                st_rep = fut.result()
            drift_parts_done += 1
            if drift_parts_done == 2:
                emit_progress(progress_cb, "drift", "done", "Architecture & structure analyzed", elapsed)

    reports = {"quality": q_rep, "drift": d_rep, "structure": st_rep}
    s3 = time.monotonic()
    emit_progress(progress_cb, "security", "running", "Running AI Guard, MCP audit, SBOM/OSV & Git Forensics")
    findings, context = cli._assemble_check_context(parsed, tpath, reports, cfg)
    emit_progress(progress_cb, "security", "done", f"{len(findings)} total findings", int((time.monotonic() - s3) * 1000))
    return findings, context


def _write_analysis_artifacts(
    cli: Any,
    parsed: SimpleNamespace,
    tpath: Path,
    active_findings: list[dict[str, Any]],
    context: dict[str, Any],
    outputs: dict[str, str | None],
) -> dict[str, str]:
    """Write requested HTML/SBOM/VEX artifacts and return their resolved output paths."""
    if not any(outputs.values()):
        return {}
    art_parsed = SimpleNamespace(**{**vars(parsed), "html_path": outputs.get("html")})
    cli._write_optional_artifacts(art_parsed, tpath, active_findings, context)
    return {
        key: str(Path(path_val).resolve())
        for key, path_val in outputs.items()
        if path_val
    }


def _extract_errored_from_gate(gate_info: dict[str, Any]) -> list[str]:
    """Recover errored detector names from gate failure reasons if present."""
    prefix = "Detector crash/error: "
    for reason in gate_info.get("reasons") or ():
        text = str(reason)
        if text.startswith(prefix):
            return [part.strip() for part in text[len(prefix):].split(",") if part.strip()]
    return []


def _build_analysis_result(
    tpath: Path,
    active_findings: list[dict[str, Any]],
    context: dict[str, Any],
    meta: dict[str, Any],
    artifacts: dict[str, str],
    started_at: float,
) -> dict[str, Any]:
    """Assemble the final structured dictionary returned by `run_full_analysis`."""
    gate_info = context["gate_info"]
    return {
        "project_name": tpath.name,
        "project_path": str(tpath),
        "passed": not context["gate_failed"],
        "scores": context["scores"],
        "gate": gate_info,
        "_gate_flags": {
            "errored": _extract_errored_from_gate(gate_info),
            "mi_fail": bool(context.get("mi_fail")),
            "tdr_fail": bool(context.get("tdr_fail")),
            "cov_fail": False,
        },
        "metrics": context["metrics"],
        "metadata": meta,
        "sbom_summary": context.get("sbom_summary") or {},
        "ai_guard_meta": context.get("ai_guard_meta") or {},
        "forensics": context.get("forensics") or {},
        "arch_health": context.get("arch_health") or {},
        "value_stream": context.get("value_stream") or {},
        "history": context.get("history") or [],
        "baselined": context["baselined"],
        "findings": active_findings,
        "total_findings": len(active_findings),
        "severity_counts": count_severities(active_findings),
        "git_diff": ops.get_git_diff_scope(tpath, base="working"),
        "rule_feedback": ops.load_rule_feedback_stats(tpath, active_findings),
        "saved_vex": load_saved_vex_map(tpath),
        "artifacts": artifacts,
        "duration_ms": int(round((time.monotonic() - started_at) * 1000)),
        "scanned_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def _refresh_gate_for_suppressions(
    context: dict[str, Any],
    active_findings: list[dict[str, Any]],
    threshold: float,
    total_baselined: int,
) -> None:
    """Re-evaluate release gate in `context` after workbench baseline/snooze filtering."""
    context["baselined"] = total_baselined
    passed_now, gate_now = recompute_cached_gate(
        {
            "gate": context["gate_info"],
            "metadata": {"threshold": threshold},
            "scores": context["scores"],
            "_gate_flags": {
                "errored": _extract_errored_from_gate(context["gate_info"]),
                "mi_fail": bool(context.get("mi_fail")),
                "tdr_fail": bool(context.get("tdr_fail")),
                "cov_fail": False,
            },
        },
        active_findings,
        total_baselined,
    )
    context["gate_failed"] = not passed_now
    context["gate_info"] = gate_now


def _parse_analysis_options(options: dict[str, Any]) -> dict[str, Any]:
    """Validate keyword options for `run_full_analysis` and apply defaults."""
    unknown = set(options) - _ANALYSIS_OPTION_KEYS
    if unknown:
        raise TypeError(
            f"run_full_analysis() got unexpected keyword argument(s): {', '.join(sorted(unknown))}"
        )
    return {
        "include_sca": bool(options.get("include_sca", True)),
        "include_security": bool(options.get("include_security", False)),
        "include_ai_guard": bool(options.get("include_ai_guard", True)),
        "scan_history": bool(options.get("scan_history", False)),
        "threshold": float(options.get("threshold", 70.0)),
        "exposure": str(options.get("exposure", "internal")),
        "html_output": options.get("html_output"),
        "sbom_output": options.get("sbom_output"),
        "sbom_profile": str(options.get("sbom_profile", "standard")),
        "vex_output": options.get("vex_output"),
        "progress_cb": options.get("progress_cb"),
    }


def run_full_analysis(project_path: Path | str, **options: Any) -> dict[str, Any]:
    """Run the full repo-guard analysis pipeline in-process with optional SSE stage callbacks."""
    import ai_repo_cli as cli
    import config as _cfg

    opts = _parse_analysis_options(options)
    t0 = time.monotonic()
    tpath = Path(project_path).expanduser().resolve()
    if not tpath.is_dir():
        raise ValueError(f"Directory does not exist: {tpath}")

    cfg = _cfg.load(tpath)
    parsed = SimpleNamespace(
        diff_range=None, threshold=opts["threshold"], coverage=False,
        no_sca=not opts["include_sca"], no_security=not opts["include_security"],
        no_ai_guard=not opts["include_ai_guard"], scan_history=opts["scan_history"],
        record_history=False, security_timeout=60,
        html_path=opts["html_output"] or "__workbench__", sarif_path=None,
        sbom_path=opts["sbom_output"], sbom_format="cyclonedx",
        sbom_profile=opts["sbom_profile"], vex_path=opts["vex_output"], exposure=opts["exposure"],
    )
    findings, context = _run_analysis_stages(cli, tpath, parsed, cfg, opts["progress_cb"])
    active_findings, snoozed_count, wb_baselined = filter_suppressed_findings(tpath, findings)
    total_baselined = int(context["baselined"]) + wb_baselined
    if wb_baselined or snoozed_count:
        _refresh_gate_for_suppressions(context, active_findings, opts["threshold"], total_baselined)

    meta = {
        "diff_range": None,
        "baselined": total_baselined,
        "snoozed_or_muted": snoozed_count,
        "threshold": opts["threshold"],
        "sca_skipped": not opts["include_sca"],
        "semgrep_skipped": not opts["include_security"],
    }
    artifacts = _write_analysis_artifacts(
        cli, parsed, tpath, active_findings, context,
        {"html": opts["html_output"], "sbom": opts["sbom_output"], "vex": opts["vex_output"]},
    )
    return _build_analysis_result(tpath, active_findings, context, meta, artifacts, t0)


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
        "arch_health": res.get("arch_health") or {},
        "value_stream": res.get("value_stream") or {},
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
