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
- Longitudinal scan history persistence in `.ai/metrics-history.jsonl` for sparklines.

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

HISTORY_REL = Path(".ai") / "metrics-history.jsonl"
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
            capture_output=True, text=True, timeout=5, errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip()).resolve()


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
            capture_output=True, text=True, timeout=5, errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return {**empty, "has_git": True}
    if proc.returncode != 0:
        return {**empty, "has_git": True}
    lines = [ln for ln in proc.stdout.splitlines() if ln]
    header = lines[0] if lines and lines[0].startswith("## ") else ""
    body = header[3:].strip() if header else ""
    branch = body.split("...", 1)[0].split(" ", 1)[0] if body else ""
    has_upstream = "..." in body
    ahead_m = _AHEAD_RE.search(body)
    behind_m = _BEHIND_RE.search(body)
    dirty_count = len(lines) - (1 if header else 0)
    return {
        "has_git": True,
        "branch": branch,
        "has_upstream": has_upstream,
        "ahead": int(ahead_m.group(1)) if ahead_m else 0,
        "behind": int(behind_m.group(1)) if behind_m else 0,
        "dirty_files": dirty_count,
    }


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
            capture_output=True, text=True, timeout=15, errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []

    rel_prefix = ""
    try:
        rel = root.resolve().relative_to(git_root)
        if str(rel) != ".":
            rel_prefix = str(rel).replace("\\", "/").rstrip("/") + "/"
    except ValueError:
        rel_prefix = ""

    commits: list[dict[str, Any]] = []
    for block in proc.stdout.split("__RG_COMMIT__|"):
        if not block.strip() or "__RG_ENDMSG__" not in block:
            continue
        header, rest = block.split("__RG_ENDMSG__", 1)
        if "__RG_BODY__" not in header:
            continue
        meta_part, body = header.split("__RG_BODY__", 1)
        parts = meta_part.split("|", 3)
        if len(parts) < 4:
            continue
        sha, ts_raw, author, subject = parts
        try:
            ts = int(ts_raw.strip())
        except ValueError:
            ts = 0
        files: list[str] = []
        added_total = 0
        deleted_total = 0
        for ln in rest.splitlines():
            if not ln.strip():
                continue
            cols = ln.split("\t", 2)
            if len(cols) == 3:
                add_s, del_s, fp_raw = cols
                fp_norm = fp_raw.strip().replace("\\", "/")
                if rel_prefix:
                    if not fp_norm.startswith(rel_prefix):
                        continue
                    fp_norm = fp_norm[len(rel_prefix):]
                files.append(fp_norm)
                if add_s.isdigit():
                    added_total += int(add_s)
                if del_s.isdigit():
                    deleted_total += int(del_s)
            else:
                fp_norm = ln.strip().replace("\\", "/")
                if rel_prefix:
                    if not fp_norm.startswith(rel_prefix):
                        continue
                    fp_norm = fp_norm[len(rel_prefix):]
                files.append(fp_norm)
        commits.append({
            "sha": sha[:10], "ts": ts, "author": author.strip().lower(),
            "subject": subject.strip(),
            "ai_authored": bool(_AI_COAUTHOR_RE.search(body)),
            "is_revert": bool(_REVERT_RE.search(subject)),
            "is_fix_subject": bool(_REWORK_SUBJECT_RE.search(subject)),
            "added": added_total,
            "deleted": deleted_total,
            "churn_loc": added_total + deleted_total,
            "files": files,
        })
    return commits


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


_SEVERITY_WEIGHTS = {"high": 10, "medium": 4, "low": 1, "info": 0}
_SECURITY_CATEGORIES = check_runner.SECURITY_CATEGORIES


def _percentile(values: list[int], pct: float) -> float:
    """Compute a simple nearest-rank percentile on a non-empty list of ints."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((pct / 100.0) * len(ordered))) - 1))
    return float(ordered[idx])


def _compute_dora_proxies(
    commits: list[dict[str, Any]], wt_status: dict[str, Any],
) -> dict[str, Any]:
    """Compute DORA 2025 small-batch, version-control safety, and rework proxies."""
    batch_locs = [int(c.get("churn_loc", 0)) for c in commits]
    oversized = sum(1 for loc in batch_locs if loc > 400)
    reverts = sum(1 for c in commits if c.get("is_revert"))

    # Track last-seen commit timestamp per file in chronological order (oldest -> newest)
    # Reversing `commits` first preserves git parent->child order for same-second commits.
    chronological = sorted(reversed(commits), key=lambda c: c.get("ts", 0))
    last_touch: dict[str, int] = {}
    rework_commits = 0
    for c in chronological:
        ts = int(c.get("ts", 0))
        files = set(c.get("files") or [])
        touched_recently = any(
            fp in last_touch and 0 <= (ts - last_touch[fp]) <= 14 * 86400
            for fp in files
        )
        if c.get("is_revert") or (c.get("is_fix_subject") and touched_recently):
            rework_commits += 1
        for fp in files:
            last_touch[fp] = ts

    total = len(commits)
    rework_rate = round((rework_commits / total) * 100.0, 1) if total else 0.0
    return {
        **wt_status,
        "median_batch_loc": _percentile(batch_locs, 50.0),
        "p90_batch_loc": _percentile(batch_locs, 90.0),
        "oversized_commits_gt400": oversized,
        "revert_commits": reverts,
        "rework_commits": rework_commits,
        "rework_rate_pct": rework_rate,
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
        fp = str(finding.get("file") or "").replace("\\", "/").lstrip("./")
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
    """Append a compact 1-line longitudinal telemetry record to `.ai/metrics-history.jsonl`."""
    root_path = Path(root).resolve()
    hist_path = root_path / HISTORY_REL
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
    """Read up to the last `limit` snapshots from `.ai/metrics-history.jsonl`."""
    hist_path = Path(root).resolve() / HISTORY_REL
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
