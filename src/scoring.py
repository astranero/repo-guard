#!/usr/bin/env python3
"""
scoring — the single health-score formula, shared by every detector.

WHY THIS MODULE EXISTS
======================
The formula lived in four places (`drift_detector`, two `slop_detector` paths,
and `_rescore`), which is the duplication our own tool exists to flag. Worse,
all four shared a defect.

THE DEFECT: normalizing by FILE COUNT
-------------------------------------
The old formula was `log10(deductions + 1) / file_count * 100`. Dividing by the
number of files means the same code scores differently depending only on how it
is split up:

    byteorder   3 files, 5 833 lines (1 944 lines/file)  → 43.1
    click      78 files, 28 104 lines (360 lines/file)   → 97.9

byteorder took a ~26x harsher penalty per finding than click for comparable
code, purely because it keeps its source in three big files. Splitting one file
into ten would have raised its score without changing a line of logic — a metric
you can game by moving code around is not measuring quality.

THE FIX: defect density
-----------------------
Deduction points per thousand lines — the standard denominator for defect
density — passed through a logarithm so that a project with ten times the
problems scores worse, but not ten times worse.

Calibrated against nine real projects; healthy, well-regarded OSS lands in the
mid-to-high 80s:

    gin 90.0   click 89.5   cobra 89.4   jq 87.4   requests 86.9
    flask 85.7   sds 83.6    ripgrep 81.9   byteorder 75.4

byteorder is now last rather than catastrophic, which matches the evidence: it
genuinely does repeat near-identical bodies across its BigEndian/LittleEndian
trait impls, and that is worth knowing without implying the library is broken.

NOTE ON UPGRADING: scores from this formula are LOWER for large projects than
the old one (click 97.9 → 89.5). The old numbers were inflated by a denominator
that grew with file count. Any threshold above ~80 should be re-checked against
a fresh run.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Iterable

# Deduction points per finding severity. Drift and quality historically used
# different weights; both are kept so neither detector's balance shifts.
DRIFT_POINTS = {"critical": 12, "high": 8, "medium": 4, "low": 2}
QUALITY_POINTS = {"critical": 10, "high": 5, "medium": 3, "low": 1}

# Below this size a codebase is too small for density to mean anything: one
# finding in a 40-line file would otherwise imply a density of 200/kloc. Acts as
# the denominator floor, so small projects are judged on absolute problem count.
MIN_KLOC = 0.5

# Scale factor on the logarithm. Chosen so typical healthy OSS (density ~1.5-3)
# lands in the mid-to-high 80s and a badly degraded codebase (density ~40) lands
# near 60 rather than at 0 — a score of 0 tells you nothing about how far you
# have to climb back.
SCALE = 25.0


def deduction_points(findings: Iterable[Any], points: dict[str, int]) -> int:
    """Total weighted deduction points for a finding list."""
    return sum(points.get(getattr(f, "severity", "low"), 0) for f in findings)


def health_score(findings: Iterable[Any], code_lines: int, points: dict[str, int]) -> float:
    """0-100 health score from finding severity and codebase size.

    `code_lines` is the total analysed line count. Passing 0 yields 100.0:
    nothing was analysed, so nothing can be claimed against it — the caller is
    responsible for reporting that separately (see `vendoring.SkipLog`), because
    "analysed nothing" must never be presented as "found nothing".
    """
    raw = deduction_points(findings, points)
    if raw <= 0:
        return 100.0
    kloc = max(code_lines / 1000.0, MIN_KLOC)
    density = raw / kloc
    return max(0.0, 100.0 - SCALE * math.log10(1.0 + density))


def count_lines(root: Path | str, rel_paths: Iterable[str]) -> int:
    """Total line count over `rel_paths`, resolved against `root`.

    Unreadable files count as zero rather than raising: a scoring helper must
    not be the thing that crashes a scan.
    """
    total = 0
    for rel in rel_paths:
        try:
            total += len(Path(root, rel).read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError:
            continue
    return total


def severity_metadata(findings: list[Any]) -> dict[str, int]:
    """The severity breakdown every report carries."""
    meta = {
        "total_findings": len(findings),
        "high_severity": sum(1 for f in findings if f.severity == "high"),
        "medium_severity": sum(1 for f in findings if f.severity == "medium"),
        "low_severity": sum(1 for f in findings if f.severity == "low"),
    }
    crit = sum(1 for f in findings if f.severity == "critical")
    if crit:
        meta["critical_severity"] = crit
    return meta


def finding_to_dict(finding: Any) -> dict[str, Any]:
    """Serialize any detector finding dataclass into a plain dictionary."""
    out: dict[str, Any] = {
        "severity": finding.severity,
        "category": finding.category,
        "message": finding.message,
        "file": finding.file,
        "line": finding.line,
        "confidence": round(finding.confidence, 2),
    }
    rule_id = getattr(finding, "rule_id", "")
    if rule_id:
        out["rule_id"] = rule_id
    remediation = getattr(finding, "remediation", "")
    if remediation:
        out["remediation"] = remediation
    return out


def report_to_dict(report: Any) -> dict[str, Any]:
    """Serialize any detector report dataclass into a plain dictionary."""
    return {
        "project_name": report.project_name,
        "files_analyzed": report.files_analyzed,
        "findings": [f.to_dict() for f in report.findings],
        "score": round(report.score, 1),
        "metadata": report.metadata,
    }
