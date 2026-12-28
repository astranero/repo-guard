#!/usr/bin/env python3
"""
workbench_ops — Closed-Loop Triage Write-Back, Deterministic Autofix, and Ops Facade.

Re-exports atomic IO & git-diff helpers from `workbench_git` and OpenVEX 0.2.0 /
reachability DAG builders from `workbench_vex` to preserve the public API.
"""
from __future__ import annotations

import datetime
import json
import logging
import uuid
from pathlib import Path
from typing import Any

import baseline as _baseline
import state_paths
from workbench_git import (
    atomic_write_text,
    get_git_diff_scope,
    load_json_dict,
    repo_lock,
    safe_resolve_inside,
    sha256_text,
)
from workbench_vex import (
    VALID_CISA_JUSTIFICATIONS,
    VALID_VEX_STATUSES,
    build_reachability_dag,
    write_vex_statement,
)

__all__ = [
    "VALID_CISA_JUSTIFICATIONS",
    "VALID_VEX_STATUSES",
    "active_suppressed_fingerprints",
    "apply_autofix",
    "apply_triage_action",
    "atomic_write_text",
    "build_reachability_dag",
    "get_git_diff_scope",
    "load_rule_feedback_stats",
    "load_triage_state",
    "preview_autofix",
    "revert_autofix",
    "sha256_text",
    "verify_autofix_tests",
    "write_vex_statement",
]

_LOGGER = logging.getLogger(__name__)
_REVERT_STORE: dict[str, dict[str, Any]] = {}
_repo_lock = repo_lock
_safe_resolve_inside = safe_resolve_inside


def _triage_state_path(root: Path) -> Path:
    """Return canonical write path to `.repo-guard/triage-state.json`."""
    return state_paths.state_path(root, "triage-state.json")


def _read_triage_state_path(root: Path) -> Path:
    """Return `.repo-guard/triage-state.json` or legacy `.ai/triage-state.json` fallback."""
    return state_paths.resolve_read_path(root, "triage-state.json")


def _feedback_log_path(root: Path) -> Path:
    """Return canonical write path to `.repo-guard/rule-feedback.jsonl`."""
    return state_paths.state_path(root, "rule-feedback.jsonl")


def _read_feedback_log_path(root: Path) -> Path:
    """Return `.repo-guard/rule-feedback.jsonl` or legacy `.ai/rule-feedback.jsonl` fallback."""
    return state_paths.resolve_read_path(root, "rule-feedback.jsonl")


def load_triage_state(root: Path) -> dict[str, Any]:
    """Load active snoozes and dismissed fingerprints from `.repo-guard/triage-state.json` (or `.ai/`)."""
    p = _read_triage_state_path(root)
    data = load_json_dict(p)
    if data is None:
        return {"snoozes": {}, "not_useful": {}}
    return {
        "snoozes": data.get("snoozes") if isinstance(data.get("snoozes"), dict) else {},
        "not_useful": data.get("not_useful") if isinstance(data.get("not_useful"), dict) else {},
    }


def _read_dismissals_by_rule(log_path: Path) -> tuple[dict[str, int], int]:
    """Read `rule-feedback.jsonl` and return `(dismissals_by_rule, total_events)`."""
    by_rule: dict[str, int] = {}
    total_events = 0
    if not log_path.is_file():
        return by_rule, total_events
    for raw in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = str(ev.get("rule_id") or ev.get("category") or "unknown")
        by_rule[rid] = by_rule.get(rid, 0) + 1
        total_events += 1
    return by_rule, total_events


def _count_active_by_rule(findings: list[dict[str, Any]] | None) -> dict[str, int]:
    """Count active findings grouped by normalized rule ID."""
    active_by_rule: dict[str, int] = {}
    for finding in findings or []:
        rid = str(finding.get("rule_id") or f"repo-guard/{finding.get('category', 'general')}")
        active_by_rule[rid] = active_by_rule.get(rid, 0) + 1
    return active_by_rule


def load_rule_feedback_stats(root: Path, findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Summarize `.repo-guard/rule-feedback.jsonl` (or `.ai/` fallback) dismissal telemetry per rule."""
    by_rule, total_events = _read_dismissals_by_rule(_read_feedback_log_path(root))
    active_by_rule = _count_active_by_rule(findings)

    noisy_rules: list[dict[str, Any]] = []
    for rid, dismissed in sorted(by_rule.items(), key=lambda kv: -kv[1]):
        denom = dismissed + active_by_rule.get(rid, 0)
        rate = round((dismissed / denom) * 100.0, 1) if denom > 0 else 100.0
        if dismissed >= 1 and rate >= 10.0:
            noisy_rules.append({
                "rule_id": rid, "dismissed": dismissed, "total_seen": denom, "mute_rate_pct": rate,
            })
    return {"total_dismissals": total_events, "by_rule": by_rule, "noisy_rules": noisy_rules}


def active_suppressed_fingerprints(root: Path) -> dict[str, dict[str, Any]]:
    """Return currently active snooze/not_useful suppressions keyed by fingerprint."""
    state = load_triage_state(root)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    active: dict[str, dict[str, Any]] = {}
    for fp, meta in (state.get("snoozes") or {}).items():
        exp = str((meta or {}).get("snooze_until") or "")
        if not exp or exp > now:
            active[fp] = {"kind": "snooze", **meta}
    for fp, meta in (state.get("not_useful") or {}).items():
        active[fp] = {"kind": "not_useful", **meta}
    return active


def _apply_baseline_triage(
    root: Path,
    pairs: list[tuple[dict[str, Any], str]],
    reason: str,
    now_iso: str,
) -> dict[str, Any]:
    """Persist baselined finding fingerprints into `.repo-guard-baseline.json`."""
    bl_path = root / ".repo-guard-baseline.json"
    existing = load_json_dict(bl_path) or {"version": 1, "fingerprints": [], "entries": []}
    cur_fps = set(existing.get("fingerprints") or [])
    cur_entries = list(existing.get("entries") or [])
    for finding, fp in pairs:
        if fp not in cur_fps:
            cur_fps.add(fp)
            cur_entries.append({
                "fingerprint": fp, "file": finding.get("file", ""), "line": finding.get("line", 0),
                "category": finding.get("category", ""), "severity": finding.get("severity", ""),
                "message": str(finding.get("message", ""))[:160],
                "reason": reason or "Baselined from workbench", "added_at": now_iso,
            })
    existing["fingerprints"] = sorted(cur_fps)
    existing["entries"] = cur_entries
    existing["updated_at"] = now_iso
    atomic_write_text(bl_path, json.dumps(existing, indent=2) + "\n")
    fps = [fp for _, fp in pairs]
    return {"ok": True, "action": "baseline", "count": len(fps), "fingerprints": fps, "file": str(bl_path)}


def _apply_snooze_triage(
    root: Path,
    pairs: list[tuple[dict[str, Any], str]],
    reason: str,
    days: int,
    now: datetime.datetime,
) -> dict[str, Any]:
    """Record timed snoozes in `.repo-guard/triage-state.json`."""
    state = load_triage_state(root)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    clamped = max(1, min(365, int(days or 30)))
    until = (now + datetime.timedelta(days=clamped)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for finding, fp in pairs:
        state["snoozes"][fp] = {
            "file": finding.get("file", ""), "line": finding.get("line", 0),
            "rule_id": finding.get("rule_id") or f"repo-guard/{finding.get('category', 'general')}",
            "reason": reason or "Snoozed in workbench",
            "snoozed_at": now_iso, "snooze_until": until,
        }
    atomic_write_text(_triage_state_path(root), json.dumps(state, indent=2) + "\n")
    fps = [fp for _, fp in pairs]
    return {"ok": True, "action": "snooze", "count": len(fps), "fingerprints": fps, "snooze_until": until}


def _apply_not_useful_triage(
    root: Path,
    pairs: list[tuple[dict[str, Any], str]],
    reason: str,
    now_iso: str,
) -> dict[str, Any]:
    """Dismiss findings as not useful and append Tricorder rule feedback telemetry."""
    state = load_triage_state(root)
    read_fb = _read_feedback_log_path(root)
    fb_path = _feedback_log_path(root)
    existing_fb = read_fb.read_text(encoding="utf-8") if read_fb.is_file() else ""
    new_lines: list[str] = []
    note = reason or "False positive / not useful"
    for finding, fp in pairs:
        rid = str(finding.get("rule_id") or f"repo-guard/{finding.get('category', 'general')}")
        state["not_useful"][fp] = {
            "file": finding.get("file", ""), "line": finding.get("line", 0),
            "rule_id": rid, "reason": note, "marked_at": now_iso,
        }
        new_lines.append(json.dumps({
            "timestamp": now_iso, "fingerprint": fp, "rule_id": rid,
            "category": finding.get("category", ""), "file": finding.get("file", ""),
            "reason": note,
        }))
    atomic_write_text(_triage_state_path(root), json.dumps(state, indent=2) + "\n")
    atomic_write_text(fb_path, existing_fb + "\n".join(new_lines) + "\n")
    fps = [fp for _, fp in pairs]
    return {
        "ok": True, "action": "not_useful", "count": len(fps), "fingerprints": fps,
        "feedback": load_rule_feedback_stats(root),
    }


def _apply_unmute_triage(root: Path, fps: list[str], now_iso: str) -> dict[str, Any]:
    """Remove findings from snooze, not_useful, and baseline suppressions."""
    state = load_triage_state(root)
    for fp in fps:
        state["snoozes"].pop(fp, None)
        state["not_useful"].pop(fp, None)
    if _read_triage_state_path(root).is_file():
        atomic_write_text(_triage_state_path(root), json.dumps(state, indent=2) + "\n")
    bl_path = root / ".repo-guard-baseline.json"
    loaded = load_json_dict(bl_path)
    if loaded is not None:
        fp_set = set(fps)
        loaded["fingerprints"] = [x for x in (loaded.get("fingerprints") or []) if x not in fp_set]
        loaded["entries"] = [e for e in (loaded.get("entries") or []) if e.get("fingerprint") not in fp_set]
        loaded["updated_at"] = now_iso
        atomic_write_text(bl_path, json.dumps(loaded, indent=2) + "\n")
    return {"ok": True, "action": "unmute", "count": len(fps), "fingerprints": fps}


def apply_triage_action(
    project_path: Path | str,
    *,
    action: str,
    findings: list[dict[str, Any]],
    reason: str = "",
    days: int = 30,
) -> dict[str, Any]:
    """Atomically apply single or batch triage (`baseline`, `snooze`, `not_useful`, `unmute`)."""
    root = Path(project_path).expanduser().resolve()
    if action not in ("baseline", "snooze", "not_useful", "unmute"):
        raise ValueError(f"Unsupported triage action: {action}")
    if not findings:
        raise ValueError("No findings provided")

    now = datetime.datetime.now(datetime.timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    fps = [_baseline.fingerprint(f) for f in findings]
    pairs = list(zip(findings, fps))

    with repo_lock(root):
        if action == "baseline":
            return _apply_baseline_triage(root, pairs, reason, now_iso)
        if action == "snooze":
            return _apply_snooze_triage(root, pairs, reason, days, now)
        if action == "not_useful":
            return _apply_not_useful_triage(root, pairs, reason, now_iso)
        return _apply_unmute_triage(root, fps, now_iso)


def preview_autofix(project_path: Path | str, finding: dict[str, Any]) -> dict[str, Any]:
    """Compute a deterministic single-file autofix diff preview across 22+ codemods."""
    import autofix_codemods as _codemods

    root = Path(project_path).expanduser().resolve()
    rel_file = str(finding.get("file") or "").strip()
    target = safe_resolve_inside(root, rel_file)
    if not target.is_file():
        return {"ok": True, "available": False, "reason": f"Target file not found: {rel_file}"}
    return _codemods.compute_codemod_preview(root, target, rel_file, finding, sha256_text)


def verify_autofix_tests(
    project_path: Path | str,
    *,
    rel_file: str,
    revert_id: str = "",
    auto_revert_on_fail: bool = False,
    timeout: int = 30,
) -> dict[str, Any]:
    """Run local tests for `rel_file` and optionally auto-revert `revert_id` on failure."""
    import autofix_codemods as _codemods

    root = Path(project_path).expanduser().resolve()
    safe_resolve_inside(root, rel_file)
    result = _codemods.run_local_test_proof(root, rel_file, timeout=timeout)
    auto_reverted = False
    if auto_revert_on_fail and revert_id and result.get("status") in ("failed", "timeout"):
        try:
            revert_autofix(revert_id)
            auto_reverted = True
        except FileNotFoundError as exc:
            _LOGGER.debug("Autofix revert snapshot %s unavailable: %s", revert_id, exc)
    return {**result, "auto_reverted": auto_reverted}


def apply_autofix(
    project_path: Path | str,
    *,
    rel_file: str,
    new_text: str,
    expected_sha256: str,
) -> dict[str, Any]:
    """Verify SHA-256 against external edits, apply atomically, store revert snapshot, and re-verify."""
    import agent_runtime as _ar

    root = Path(project_path).expanduser().resolve()
    target = safe_resolve_inside(root, rel_file)
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {rel_file}")

    with repo_lock(root):
        current = target.read_text(encoding="utf-8", errors="replace")
        if expected_sha256 and sha256_text(current) != expected_sha256:
            return {
                "ok": False, "conflict": True,
                "error": "File changed on disk since diff preview was generated. Refresh preview and retry.",
            }
        revert_id = uuid.uuid4().hex[:12]
        _REVERT_STORE[revert_id] = {
            "root": str(root), "file": rel_file, "old_text": current,
        }
        atomic_write_text(target, new_text)

    rc, _, post = _ar.evaluate_post_tool({"file_path": str(target)}, root)
    remaining = post.get("findings") or []
    return {
        "ok": True,
        "file": rel_file,
        "revert_id": revert_id,
        "verified_clean": rc == 0,
        "remaining_findings": remaining,
        "new_sha256": sha256_text(new_text),
    }


def revert_autofix(revert_id: str) -> dict[str, Any]:
    """Atomically revert a previously applied autofix snapshot."""
    snap = _REVERT_STORE.pop(revert_id, None)
    if not snap:
        raise FileNotFoundError("Undo snapshot expired or not found")
    root = Path(snap["root"])
    target = safe_resolve_inside(root, snap["file"])
    with repo_lock(root):
        atomic_write_text(target, snap["old_text"])
    return {"ok": True, "file": snap["file"], "reverted": True}
