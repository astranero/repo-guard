#!/usr/bin/env python3
"""
git_forensics — Behavioral Code Health, Hotspots, Change Coupling, Bus Factor & DORA Flow Proxies.

Computes CodeScene-inspired behavioral telemetry & DORA 2025 delivery-flow proxies over git history:
- Commit churn per file & Hotspot Priority Index: `log(1 + C_f) * (0.6*K + 0.4*S)`
- Temporal Change Coupling (`>= 30%` co-change across `>= 4` commits)
- Bus Factor / Knowledge Silo risk (`>= 80%` single-author ownership on active files)
- AI Churn (`Co-Authored-By:` AI attribution + 14-day rapid file churn)
- DORA 2025 Proxies: commit batch size (median/p90 LOC & `>400` LOC count), live working-tree dirty
  count, ahead/behind upstream drift, and revert/hotfix/14-day rework rate
- Longitudinal scan history persistence in `.repo-guard/metrics-history.jsonl` for sparklines.

Uses the local `git` CLI (resolving enclosing repository roots for subdirectories) with graceful
degradation outside a git repository or on shallow clones.
"""
from __future__ import annotations

import datetime
import json
import math
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import check_runner
import state_paths

HISTORY_REL = Path(state_paths.STATE_DIR) / "metrics-history.jsonl"
_AI_COAUTHOR_RE = re.compile(
    r"Co-Authored-By:\s*[^\n]*(?:Claude|Cursor|Copilot|Codex|Antigravity|Devin|Gemini|GPT|AI)",
    re.IGNORECASE,
)
_REVERT_RE = re.compile(r"^\s*revert\b", re.IGNORECASE)
_REWORK_SUBJECT_RE = re.compile(r"^\s*(?:fixup!|squash!|hotfix\b|fix(?:\([^)]*\))?!?:)", re.IGNORECASE)
_AHEAD_RE = re.compile(r"ahead\s+(\d+)")
_BEHIND_RE = re.compile(r"behind\s+(\d+)")


def _resolve_git_root(root: Path) -> Path | None:
    """Resolve the enclosing git repository top-level directory (supports subdirectories)."""
    probe = root if root.is_dir() else root.parent
    if not probe.exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(probe), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5, encoding="utf-8", errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip()).resolve()


def _parse_porcelain_branch(header: str) -> dict[str, Any]:
    """Parse branch, upstream, ahead, and behind counts from `git status --porcelain -b` header."""
    body = header[3:].strip() if header else ""
    branch = body.split("...", 1)[0].split(" ", 1)[0] if body else ""
    ahead_m = _AHEAD_RE.search(body)
    behind_m = _BEHIND_RE.search(body)
    return {
        "branch": branch,
        "has_upstream": "..." in body,
        "ahead": int(ahead_m.group(1)) if ahead_m else 0,
        "behind": int(behind_m.group(1)) if behind_m else 0,
    }


def _collect_working_tree_status(git_root: Path | None) -> dict[str, Any]:
    """Collect live untruncated dirty count and upstream ahead/behind status."""
    empty = {
        "has_git": False, "branch": "", "has_upstream": False,
        "ahead": 0, "behind": 0, "dirty_files": 0,
    }
    if git_root is None:
        return empty
    try:
        proc = subprocess.run(
            ["git", "-C", str(git_root), "status", "--porcelain", "-b"],
            capture_output=True, text=True, timeout=5, encoding="utf-8", errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return {**empty, "has_git": True}
    if proc.returncode != 0:
        return {**empty, "has_git": True}
    lines = [ln for ln in proc.stdout.splitlines() if ln]
    header = lines[0] if lines and lines[0].startswith("## ") else ""
    branch_info = _parse_porcelain_branch(header)
    return {
        "has_git": True,
        **branch_info,
        "dirty_files": len(lines) - int(bool(header)),
    }


def _strip_rel_prefix(raw_path: str, rel_prefix: str) -> str | None:
    norm = raw_path.strip().replace("\\", "/")
    if not rel_prefix:
        return norm
    return norm[len(rel_prefix):] if norm.startswith(rel_prefix) else None


def _parse_numstat_lines(rest: str, rel_prefix: str) -> tuple[list[str], int, int]:
    """Parse git `--numstat` lines for one commit into `(files, added_loc, deleted_loc)`."""
    files: list[str] = []
    added_total = 0
    deleted_total = 0
    for ln in rest.splitlines():
        if not ln.strip():
            continue
        cols = ln.split("\t", 2)
        fp_norm = _strip_rel_prefix(cols[2] if len(cols) == 3 else ln, rel_prefix)
        if fp_norm is None:
            continue
        files.append(fp_norm)
        if len(cols) == 3:
            added_total += int(cols[0]) if cols[0].isdigit() else 0
            deleted_total += int(cols[1]) if cols[1].isdigit() else 0
    return files, added_total, deleted_total


def _parse_commit_block(block: str, rel_prefix: str) -> dict[str, Any] | None:
    """Parse one formatted commit block into a structured commit dict."""
    if not block.strip() or "__RG_ENDMSG__" not in block:
        return None
    header, rest = block.split("__RG_ENDMSG__", 1)
    if "__RG_BODY__" not in header:
        return None
    meta_part, body = header.split("__RG_BODY__", 1)
    parts = meta_part.split("|", 3)
    if len(parts) < 4:
        return None
    sha, ts_raw, author, subject = parts
    ts = int(ts_raw.strip()) if ts_raw.strip().isdigit() else 0
    files, added_total, deleted_total = _parse_numstat_lines(rest, rel_prefix)
    return {
        "sha": sha[:10], "ts": ts, "author": author.strip().lower(),
        "subject": subject.strip(),
        "ai_authored": bool(_AI_COAUTHOR_RE.search(body)),
        "is_revert": bool(_REVERT_RE.search(subject)),
        "is_fix_subject": bool(_REWORK_SUBJECT_RE.search(subject)),
        "added": added_total, "deleted": deleted_total,
        "churn_loc": added_total + deleted_total, "files": files,
    }


def _compute_rel_prefix(root: Path, git_root: Path) -> str:
    try:
        rel = root.resolve().relative_to(git_root)
    except ValueError:
        return ""
    return "" if str(rel) == "." else str(rel).replace("\\", "/").rstrip("/") + "/"


def _collect_commits_git(root: Path, days: int, max_commits: int) -> list[dict[str, Any]]:
    """Collect commit metadata, touched files, and numstat LOC via `git log`."""
    git_root = _resolve_git_root(root)
    if git_root is None:
        return []
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
    fmt = "__RG_COMMIT__|%H|%ct|%ae|%s__RG_BODY__%B__RG_ENDMSG__"
    try:
        proc = subprocess.run(
            [
                "git", "-C", str(git_root), "log", f"--since={since}", f"-n{max_commits}",
                f"--pretty=format:{fmt}", "--numstat", "--no-renames",
            ],
            capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    rel_prefix = _compute_rel_prefix(root, git_root)
    return [
        parsed
        for block in proc.stdout.split("__RG_COMMIT__|")
        if (parsed := _parse_commit_block(block, rel_prefix)) is not None
    ]


def _compute_change_coupling(
    commits: list[dict[str, Any]], file_commits: Counter[str],
) -> list[dict[str, Any]]:
    """Return top temporally coupled file pairs (>=4 shared commits, >=30% co-change)."""
    pair_counts: Counter[tuple[str, str]] = Counter()
    for commit in commits:
        uniq = sorted(set(commit["files"]))
        if len(uniq) < 2 or len(uniq) > 25:  # ignore huge bulk reformats
            continue
        for i, a in enumerate(uniq):
            for b in uniq[i + 1:]:
                pair_counts[(a, b)] += 1

    coupled: list[dict[str, Any]] = []
    for (a, b), shared in pair_counts.most_common(40):
        if shared < 4:
            continue
        denom = max(1, min(file_commits[a], file_commits[b]))
        ratio = shared / denom
        if ratio >= 0.30:
            coupled.append({
                "file_a": a, "file_b": b, "shared_commits": shared,
                "coupling_pct": round(ratio * 100.0, 1),
            })
    return coupled[:12]


def _file_loc_map(root: Path, paths: set[str]) -> dict[str, int]:
    """Return physical line counts for existing files under `root`."""
    locs: dict[str, int] = {}
    for rel in paths:
        p = root / rel
        if p.is_file():
            try:
                locs[rel] = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            except OSError:
                locs[rel] = 1
    return locs


_SEVERITY_WEIGHTS = {"critical": 20, "high": 10, "medium": 4, "low": 1, "info": 0}
_SECURITY_CATEGORIES = check_runner.SECURITY_CATEGORIES


def _percentile(values: list[int], pct: float) -> float:
    """Compute a simple nearest-rank percentile on a non-empty list of ints."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((pct / 100.0) * len(ordered))) - 1))
    return float(ordered[idx])


def _cohort_flow_metrics(
    cohort: list[dict[str, Any]], rework_shas: set[str],
) -> tuple[int, float, float]:
    """Return `(commit_count, median_batch_loc, rework_rate_pct)` for a commit cohort."""
    locs = [int(c.get("churn_loc", 0)) for c in cohort]
    rework = sum(1 for c in cohort if c.get("sha") in rework_shas)
    rate = round((rework / len(cohort)) * 100.0, 1) if cohort else 0.0
    return len(cohort), _percentile(locs, 50.0), rate


def _compute_ai_vs_human_flow(
    commits: list[dict[str, Any]], rework_shas: set[str],
) -> dict[str, Any]:
    """Compare batch size and rework rate across AI-attributed vs non-AI commits."""
    ai_n, ai_med, ai_rw = _cohort_flow_metrics([c for c in commits if c.get("ai_authored")], rework_shas)
    hu_n, hu_med, hu_rw = _cohort_flow_metrics([c for c in commits if not c.get("ai_authored")], rework_shas)
    total = len(commits)
    return {
        "ai_commits": ai_n,
        "human_commits": hu_n,
        "ai_share_pct": round((ai_n / total) * 100.0, 1) if total else 0.0,
        "ai_median_batch_loc": ai_med,
        "human_median_batch_loc": hu_med,
        "ai_rework_rate_pct": ai_rw,
        "human_rework_rate_pct": hu_rw,
    }


def _collect_rework_shas(commits: list[dict[str, Any]]) -> set[str]:
    """Identify commit SHAs representing reverts or 14-day fix-on-fix rework."""
    chronological = sorted(reversed(commits), key=lambda c: c.get("ts", 0))
    last_touch: dict[str, int] = {}
    rework_shas: set[str] = set()
    for commit in chronological:
        ts = int(commit.get("ts", 0))
        files = set(commit.get("files") or [])
        recent = any(fp in last_touch and 0 <= (ts - last_touch[fp]) <= 14 * 86400 for fp in files)
        if commit.get("is_revert") or (commit.get("is_fix_subject") and recent):
            rework_shas.add(str(commit.get("sha", "")))
        for fp in files:
            last_touch[fp] = ts
    return rework_shas


def _compute_dora_proxies(
    commits: list[dict[str, Any]], wt_status: dict[str, Any],
) -> dict[str, Any]:
    """Compute DORA 2025 small-batch, version-control safety, and rework proxies."""
    batch_locs = [int(c.get("churn_loc", 0)) for c in commits]
    rework_shas = _collect_rework_shas(commits)
    total = len(commits)
    rework_commits = len(rework_shas)
    oversized = sum(1 for loc in batch_locs if loc > 400)
    return {
        **wt_status,
        "commits_analyzed": total,
        "median_batch_loc": _percentile(batch_locs, 50.0),
        "p90_batch_loc": _percentile(batch_locs, 90.0),
        "oversized_commits_gt400": oversized,
        "oversized_gt400_pct": round((oversized / total) * 100.0, 1) if total else 0.0,
        "revert_commits": sum(1 for c in commits if c.get("is_revert")),
        "rework_commits": rework_commits,
        "rework_rate_pct": round((rework_commits / total) * 100.0, 1) if total else 0.0,
        "ai_vs_human": _compute_ai_vs_human_flow(commits, rework_shas),
    }


def _aggregate_commit_stats(
    commits: list[dict[str, Any]],
) -> tuple[Counter[str], dict[str, Counter[str]], dict[str, list[int]], int]:
    """Accumulate per-file commit counts, author ownership counts, timestamps, and AI commit count."""
    file_commits: Counter[str] = Counter()
    file_authors: dict[str, Counter[str]] = defaultdict(Counter)
    file_timestamps: dict[str, list[int]] = defaultdict(list)
    ai_commits = 0
    for commit in commits:
        if commit["ai_authored"]:
            ai_commits += 1
        for fp in set(commit["files"]):
            file_commits[fp] += 1
            file_authors[fp][commit["author"]] += 1
            file_timestamps[fp].append(commit["ts"])
    return file_commits, file_authors, file_timestamps, ai_commits


def _aggregate_finding_points(findings: list[dict[str, Any]]) -> tuple[Counter[str], Counter[str]]:
    """Aggregate weighted security and complexity finding points per file."""
    sec_pts: Counter[str] = Counter()
    cx_pts: Counter[str] = Counter()
    for finding in findings:
        fp = str(finding.get("file") or "").replace("\\", "/")
        while fp.startswith("./"):
            fp = fp[2:]
        sev = str(finding.get("severity") or "low").lower()
        weight = _SEVERITY_WEIGHTS.get(sev, 1)
        cat = str(finding.get("category") or "").lower()
        if cat in _SECURITY_CATEGORIES:
            sec_pts[fp] += weight
        else:
            cx_pts[fp] += weight
    return sec_pts, cx_pts


def _has_rapid_churn(timestamps: list[int]) -> bool:
    """Return True if a file had 3+ commits within any 14-day window."""
    ts_list = sorted(timestamps)
    return any((ts_list[i + 2] - ts_list[i]) <= 14 * 86400 for i in range(len(ts_list) - 2))


def _score_file_hotspot(
    fp: str,
    loc: int,
    c_count: int,
    authors: Counter[str],
    metrics: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Compute hotspot risk, bus factor, rapid churn, and optional bus-factor risk entry for one file."""
    cx_val = metrics["cx"]
    sec_val = metrics["sec"]
    k_norm = cx_val / metrics["max_cx"]
    s_norm = sec_val / metrics["max_sec"]
    risk = round(math.log(1.0 + max(1, c_count)) * (0.6 * k_norm + 0.4 * s_norm) * 100.0, 1)

    top_author, top_cnt = authors.most_common(1)[0] if authors else ("", 0)
    ownership_pct = round(top_cnt / c_count * 100.0, 1) if c_count > 0 else 0.0
    bus_factor = len([a for a, n in authors.items() if n >= max(1, c_count * 0.15)]) if c_count else 0
    rapid = _has_rapid_churn(metrics["timestamps"])

    entry = {
        "file": fp, "loc": loc, "commits": c_count,
        "hotspot_risk": risk, "cx_points": cx_val,
        "sec_points": sec_val, "bus_factor": bus_factor,
        "top_owner_pct": ownership_pct, "rapid_churn": rapid,
    }
    bf_risk = None
    if c_count >= 4 and ownership_pct >= 80.0 and (cx_val > 0 or sec_val > 0):
        bf_risk = {"file": fp, "owner": top_author, "ownership_pct": ownership_pct, "commits": c_count}
    return entry, bf_risk


def analyze_git_forensics(
    root: Path | str,
    findings: list[dict[str, Any]] | None = None,
    *,
    days: int = 180,
    max_commits: int = 400,
) -> dict[str, Any]:
    """Compute behavioral git-churn hotspots, change coupling, bus factor, and AI churn."""
    root_path = Path(root).resolve()
    git_root = _resolve_git_root(root_path)
    wt_status = _collect_working_tree_status(git_root)
    commits = _collect_commits_git(root_path, days=days, max_commits=max_commits)
    file_commits, file_authors, file_timestamps, ai_commits = _aggregate_commit_stats(commits)
    sec_pts, cx_pts = _aggregate_finding_points(findings or [])

    all_files = set(file_commits.keys()) | set(sec_pts.keys()) | set(cx_pts.keys())
    locs = _file_loc_map(root_path, all_files)
    max_cx = max(cx_pts.values(), default=1) or 1
    max_sec = max(sec_pts.values(), default=1) or 1

    hotspots: list[dict[str, Any]] = []
    bus_factor_risks: list[dict[str, Any]] = []
    rapid_churn_files = 0
    for fp in sorted(all_files):
        if fp not in locs:
            continue
        metrics = {
            "cx": cx_pts.get(fp, 0),
            "sec": sec_pts.get(fp, 0),
            "max_cx": max_cx,
            "max_sec": max_sec,
            "timestamps": file_timestamps.get(fp) or [],
        }
        entry, bf_risk = _score_file_hotspot(
            fp, locs[fp], file_commits.get(fp, 0), file_authors.get(fp) or Counter(), metrics,
        )
        if entry["rapid_churn"]:
            rapid_churn_files += 1
        hotspots.append(entry)
        if bf_risk is not None:
            bus_factor_risks.append(bf_risk)

    hotspots.sort(key=lambda x: (-x["hotspot_risk"], -x["commits"], -x["loc"]))
    coupled = _compute_change_coupling(commits, file_commits)
    dora = _compute_dora_proxies(commits, wt_status)
    return {
        "available": bool(commits),
        "window_days": days,
        "commits_analyzed": len(commits),
        "ai_attributed_commits": ai_commits,
        "rapid_churn_files": rapid_churn_files,
        "hotspots": hotspots[:40],
        "change_coupling": coupled,
        "bus_factor_risks": bus_factor_risks[:10],
        "dora": dora,
    }


def record_history(
    root: Path | str,
    scores: dict[str, Any],
    findings: list[dict[str, Any]],
    metrics: dict[str, Any] | None = None,
) -> Path:
    """Append a compact 1-line longitudinal telemetry record to `.repo-guard/metrics-history.jsonl`."""
    root_path = Path(root).resolve()
    hist_path = state_paths.state_path(root_path, "metrics-history.jsonl")
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "quality": scores.get("quality"),
        "security": scores.get("security"),
        "drift": scores.get("drift"),
        "sbom": scores.get("sbom"),
        "mi": (metrics or {}).get("maintainability_index"),
        "total_findings": len(findings),
        "high_findings": sum(1 for f in findings if str(f.get("severity") or "").lower() == "high"),
    }
    with hist_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, separators=(",", ":")) + "\n")
    return hist_path


def load_history(root: Path | str, limit: int = 30) -> list[dict[str, Any]]:
    """Read up to the last `limit` snapshots from `.repo-guard/metrics-history.jsonl` (or `.ai/` fallback)."""
    hist_path = state_paths.resolve_read_path(Path(root).resolve(), "metrics-history.jsonl")
    if not hist_path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    try:
        for line in hist_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    entries.append(obj)
            except json.JSONDecodeError:
                continue
    except OSError:
        return []
    return entries[-limit:]
