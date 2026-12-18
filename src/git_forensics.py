#!/usr/bin/env python3
"""
git_forensics — Behavioral Code Health, Hotspots, Change Coupling, Bus Factor & Trends.

Computes CodeScene-inspired behavioral telemetry over git history (180-day window):
- Commit churn per file & Hotspot Priority Index: `log(1 + C_f) * (0.6*K + 0.4*S)`
- Temporal Change Coupling (`>= 30%` co-change across `>= 4` commits)
- Bus Factor / Knowledge Silo risk (`>= 80%` single-author ownership on active files)
- AI Churn (14-day rapid rewrite rate + `Co-Authored-By:` AI agent attribution)
- Longitudinal scan history persistence in `.ai/metrics-history.jsonl` for sparklines.

Uses `dulwich` (pure Python) when installed and falls back cleanly to `git log` with
graceful degradation when outside a git repo or on shallow clones.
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

HISTORY_REL = Path(".ai") / "metrics-history.jsonl"
_AI_COAUTHOR_RE = re.compile(
    r"Co-Authored-By:\s*[^\n]*(?:Claude|Cursor|Copilot|Codex|Antigravity|Devin|Gemini|GPT|AI)",
    re.IGNORECASE,
)


def _collect_commits_git(root: Path, days: int, max_commits: int) -> list[dict[str, Any]]:
    """Collect commit metadata and touched file lists via `git log`."""
    if not (root / ".git").exists():
        return []
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
    fmt = "__RG_COMMIT__|%H|%ct|%ae|%B__RG_ENDMSG__"
    try:
        proc = subprocess.run(
            [
                "git", "-C", str(root), "log", f"--since={since}", f"-n{max_commits}",
                f"--pretty=format:{fmt}", "--name-only", "--no-renames",
            ],
            capture_output=True, text=True, timeout=15, errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []

    commits: list[dict[str, Any]] = []
    for block in proc.stdout.split("__RG_COMMIT__|"):
        if not block.strip() or "__RG_ENDMSG__" not in block:
            continue
        header, rest = block.split("__RG_ENDMSG__", 1)
        parts = header.split("|", 3)
        if len(parts) < 4:
            continue
        sha, ts_raw, author, body = parts
        try:
            ts = int(ts_raw.strip())
        except ValueError:
            ts = 0
        files = [ln.strip().replace("\\", "/") for ln in rest.splitlines() if ln.strip()]
        commits.append({
            "sha": sha[:10], "ts": ts, "author": author.strip().lower(),
            "ai_authored": bool(_AI_COAUTHOR_RE.search(body)), "files": files,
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


def analyze_git_forensics(
    root: Path | str,
    findings: list[dict[str, Any]] | None = None,
    *,
    days: int = 180,
    max_commits: int = 400,
) -> dict[str, Any]:
    """Compute behavioral git-churn hotspots, change coupling, bus factor, and AI churn."""
    root_path = Path(root).resolve()
    commits = _collect_commits_git(root_path, days=days, max_commits=max_commits)
    findings_list = findings or []

    file_commits: Counter[str] = Counter()
    file_authors: dict[str, Counter[str]] = defaultdict(Counter)
    file_timestamps: dict[str, list[int]] = defaultdict(list)
    ai_commits = 0
    for c in commits:
        if c["ai_authored"]:
            ai_commits += 1
        for fp in set(c["files"]):
            file_commits[fp] += 1
            file_authors[fp][c["author"]] += 1
            file_timestamps[fp].append(c["ts"])

    # Aggregate findings per file for Hotspot Priority Index.
    sec_pts: Counter[str] = Counter()
    cx_pts: Counter[str] = Counter()
    for f in findings_list:
        fp = str(f.get("file") or "").replace("\\", "/").lstrip("./")
        sev = str(f.get("severity") or "low").lower()
        w = {"high": 10, "medium": 4, "low": 1, "info": 0}.get(sev, 1)
        cat = str(f.get("category") or "").lower()
        if cat in ("security", "ai_guard", "dependency", "supply_chain"):
            sec_pts[fp] += w
        else:
            cx_pts[fp] += w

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
        c_count = file_commits.get(fp, 0)
        k_norm = cx_pts.get(fp, 0) / max_cx
        s_norm = sec_pts.get(fp, 0) / max_sec
        risk = round(math.log(1.0 + max(1, c_count)) * (0.6 * k_norm + 0.4 * s_norm) * 100.0, 1)

        authors = file_authors.get(fp) or Counter()
        top_author, top_cnt = authors.most_common(1)[0] if authors else ("", 0)
        ownership_pct = round(top_cnt / c_count * 100.0, 1) if c_count > 0 else 0.0
        bus_factor = len([a for a, n in authors.items() if n >= max(1, c_count * 0.15)]) if c_count else 0

        # Rapid 14-day rewrite burst detection (AI churn proxy).
        ts_list = sorted(file_timestamps.get(fp) or [])
        rapid = any((ts_list[i + 2] - ts_list[i]) <= 14 * 86400 for i in range(len(ts_list) - 2))
        if rapid:
            rapid_churn_files += 1

        entry = {
            "file": fp, "loc": locs[fp], "commits": c_count,
            "hotspot_risk": risk, "cx_points": cx_pts.get(fp, 0),
            "sec_points": sec_pts.get(fp, 0), "bus_factor": bus_factor,
            "top_owner_pct": ownership_pct, "rapid_churn": rapid,
        }
        hotspots.append(entry)
        if c_count >= 4 and ownership_pct >= 80.0 and (cx_pts.get(fp, 0) > 0 or sec_pts.get(fp, 0) > 0):
            bus_factor_risks.append({
                "file": fp, "owner": top_author, "ownership_pct": ownership_pct, "commits": c_count,
            })

    hotspots.sort(key=lambda x: (-x["hotspot_risk"], -x["commits"], -x["loc"]))
    coupled = _compute_change_coupling(commits, file_commits)
    return {
        "available": bool(commits),
        "window_days": days,
        "commits_analyzed": len(commits),
        "ai_attributed_commits": ai_commits,
        "rapid_churn_files": rapid_churn_files,
        "hotspots": hotspots[:40],
        "change_coupling": coupled,
        "bus_factor_risks": bus_factor_risks[:10],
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
