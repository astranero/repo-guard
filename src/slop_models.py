#!/usr/bin/env python3
"""
slop_models — Data models, taste baseline loader, and scoring helpers for slop detection.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cognitive_complexity
import config as _config
import scoring
import ts_engine


@dataclass
class SlopFinding:
    """A single code-quality or security finding."""

    severity: str  # "high", "medium", "low", "info"
    category: str  # "mocking", "style", "boilerplate", "convention", ...
    message: str
    file: str
    line: int = 0
    confidence: float = 0.0
    rule_id: str = ""
    remediation: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding into a plain JSON-compatible dictionary."""
        return scoring.finding_to_dict(self)


@dataclass
class SlopReport:
    """Complete code-quality detection report."""

    project_name: str
    files_analyzed: list[str] = field(default_factory=list)
    findings: list[SlopFinding] = field(default_factory=list)
    score: float = 100.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize report into a plain JSON-compatible dictionary."""
        return scoring.report_to_dict(self)


class TasteProfileLoader:
    """Loads taste profiles from taste.md, CLAUDE.md, AGENTS.md, or JSON."""

    @staticmethod
    def load(path: Path) -> dict[str, Any]:
        """Load taste profile from taste.md, CLAUDE.md, AGENTS.md, or JSON."""
        if path.suffix == ".json":
            return json.loads(path.read_text(encoding="utf-8"))
        if path.name == "taste.md":
            return TasteProfileLoader._parse_taste_md(path)
        if path.name in ("CLAUDE.md", "AGENTS.md"):
            return TasteProfileLoader._parse_claude_md(path)
        return {}

    @staticmethod
    def _parse_taste_md(path: Path) -> dict[str, Any]:
        """Parse taste.md format into structured conventions."""
        conventions: list[dict[str, Any]] = []
        current_category = ""
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if line.startswith("## "):
                current_category = line[3:].strip().lower().replace(" ", "_")
            elif line.startswith("- ") and "Confidence:" in line:
                match = re.match(r"- (.+?)\. Confidence: ([\d.]+)", line)
                if match:
                    conventions.append(
                        {
                            "category": current_category,
                            "pattern": match.group(1),
                            "confidence": float(match.group(2)),
                        }
                    )
        return {"conventions": conventions}

    @staticmethod
    def _parse_claude_md(path: Path) -> dict[str, Any]:
        """Parse CLAUDE.md / AGENTS.md bullet rules into structured conventions."""
        conventions: list[dict[str, Any]] = []
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if line.startswith("- **"):
                match = re.match(r"- \*\*(\w+):\*\* (.+)", line)
                if match:
                    conventions.append(
                        {
                            "category": match.group(1).lower(),
                            "pattern": match.group(2),
                            "confidence": 0.80,
                        }
                    )
        return {"conventions": conventions}


def print_reflect_report(report: Any) -> None:
    """Print condensed AI-feedback-loop output grouped by category and message."""
    from collections import OrderedDict

    grouped: OrderedDict[tuple[str, str], list[str]] = OrderedDict()
    for finding in report.findings:
        key = (finding.category, finding.message)
        loc = f"{finding.file}:{finding.line}" if finding.line else finding.file
        grouped.setdefault(key, []).append(loc)

    if not grouped:
        print("  Clean: 0 issues")
        return
    for (cat, msg), locs in grouped.items():
        joined = ", ".join(locs[:5])
        if len(locs) > 5:
            joined += f" ... +{len(locs) - 5} more"
        print(f"  [{cat}] {msg} ({len(locs)}x)")
        print(f"    → {joined}")
    print("---")
    print(f"Code Health: {report.score:.1f}/100")
    print(f"Issues: {report.metadata.get('total_findings', 0)}")


def get_changed_files(root: Path, diff_range: str) -> list[Path]:
    """Return existing files modified within the given git diff range."""
    cleaned = (diff_range or "").strip()
    if not cleaned or cleaned.startswith("-") or any(c.isspace() for c in cleaned):
        return []
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", cleaned, "--"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=root, timeout=10, check=False,
        )
        files: list[Path] = []
        for line in result.stdout.strip().splitlines():
            if line:
                filepath = root / line
                if filepath.exists():
                    files.append(filepath)
        return files
    except (subprocess.SubprocessError, OSError):
        return []


def rescore(report: SlopReport, root: Path | str | None = None) -> list[SlopFinding]:
    """Recompute health score and severity metadata after external merges."""
    report.score = scoring.health_score(
        report.findings,
        scoring.count_lines(root or ".", report.files_analyzed),
        scoring.QUALITY_POINTS,
    )
    report.metadata = scoring.severity_metadata(report.findings)
    return report.findings


_rescore = rescore


def _resolve_baseline_path(baseline_arg: str | Path, root: Path) -> Path:
    """Resolve an explicit baseline path while keeping symlink leaf names intact."""
    candidate = Path(baseline_arg)
    if not candidate.is_absolute():
        under_root = root / candidate
        if under_root.exists():
            candidate = under_root
    # Resolve only the parent directory so symlinks like `CLAUDE.md -> AGENTS.md`
    # preserve their filename for format dispatch while normalizing macOS /var paths.
    return candidate.parent.resolve() / candidate.name


def _display_baseline_path(baseline_path: Path, root: Path) -> str:
    """Render `baseline_path` relative to `root` when contained, else as full path."""
    resolved_root = root.resolve()
    for candidate in (baseline_path, baseline_path.resolve()):
        try:
            return candidate.relative_to(resolved_root).as_posix()
        except ValueError:
            continue
    return str(baseline_path)


def _load_taste_baseline(root: Path, explicit_baseline: str | None, *, quiet: bool = False) -> dict[str, Any]:
    """Load an explicit or auto-discovered taste profile safely."""
    baseline_path: Path | None = None
    if explicit_baseline:
        baseline_path = _resolve_baseline_path(explicit_baseline, root)
    else:
        for candidate in (
            root / ".repo-guard" / "taste.md",
            root / ".repo-guard" / "taste.json",
            root / "AGENTS.md",
            root / "CLAUDE.md",
            root / ".ai" / "taste.md",
            root / ".ai" / "taste.json",
        ):
            if candidate.exists():
                baseline_path = candidate
                break

    if baseline_path is None or not baseline_path.exists():
        return {}
    profile = TasteProfileLoader.load(baseline_path)
    if not quiet:
        label = _display_baseline_path(baseline_path, root)
        print(f"  Loaded taste profile from {label}", file=sys.stderr)
    return profile


_JSX_ATTR_DQ_RE = re.compile(r'(?<=\s)[A-Za-z_][\w:-]*="[^"\n]*"')


def _strip_jsx_attr_quotes(source: str, rel_path: str) -> str:
    """Strip standard double-quoted JSX attributes (`className="..."`) in `.tsx`/`.jsx` files."""
    if not rel_path.lower().endswith((".tsx", ".jsx")):
        return source
    return _JSX_ATTR_DQ_RE.sub("", source)


def check_formatting_consistency(source: str, rel_path: str, findings: list[SlopFinding]) -> None:
    """Flag mixed indentation and inconsistent quote style within a source file."""
    if "test" in rel_path.lower() or "spec" in rel_path.lower():
        return
    lines = source.splitlines()
    tab_indent = sum(1 for line in lines if line[:1] == "\t")
    space_indent = sum(1 for line in lines if line[:1] == " " and line.strip())
    if tab_indent >= 3 and space_indent >= 3:
        findings.append(SlopFinding(
            severity="low", category="style",
            message=f"Mixed indentation: {tab_indent} tab-indented vs {space_indent} space-indented lines — pick one",
            file=rel_path, line=0, confidence=0.80,
        ))
    quote_src = _strip_jsx_attr_quotes(source, rel_path)
    dq = len(re.findall(r'"[^"\n]*"', quote_src))
    sq = len(re.findall(r"(?<!\w)'[^'\n]*'(?!\w)", quote_src))
    total = dq + sq
    if total >= 20 and min(dq, sq) / total >= 0.35:
        findings.append(SlopFinding(
            severity="low", category="style",
            message=f"Inconsistent quote style: {dq} double-quoted vs {sq} single-quoted strings — standardize",
            file=rel_path, line=0, confidence=0.60,
        ))


def _append_metric_findings(
    metric: dict[str, Any], limits: dict[str, int], rel_path: str, findings: list[SlopFinding],
) -> None:
    """Check one function's cyclomatic, length, nesting, and param metrics."""
    checks = (
        ("complexity", "max_complexity", "medium", 0.85,
         "has cyclomatic complexity {val} (> {lim}) — hard to test/reason about"),
        ("length", "max_length", "low", 0.80, "is {val} lines (> {lim}) — consider splitting"),
        ("depth", "max_depth", "low", 0.80, "nests {val} levels deep (> {lim}) — flatten with early returns"),
        ("params", "max_params", "low", 0.80, "takes {val} params (> {lim}) — group into an object"),
    )
    for field_name, limit_key, severity, conf, template in checks:
        val, lim = metric[field_name], limits[limit_key]
        if val > lim:
            findings.append(SlopFinding(
                severity=severity, category="complexity",
                message=f"Function '{metric['name']}' " + template.format(val=val, lim=lim),
                file=rel_path, line=metric["line"], confidence=conf,
            ))


def check_function_metrics(
    source: str, lang: str, rel_path: str, findings: list[SlopFinding],
    cfg: dict[str, Any] | None = None,
) -> None:
    """Flag functions exceeding cyclomatic, cognitive, length, nesting, or param limits."""
    if "test" in rel_path.lower() or "spec" in rel_path.lower():
        return
    limits = {**_config.DEFAULTS["complexity"], **((cfg or {}).get("complexity") or {})}
    for metric in ts_engine.function_metrics(source, lang):
        _append_metric_findings(metric, limits, rel_path, findings)
    max_cog = limits["max_cognitive_complexity"]
    for cog_metric in cognitive_complexity.function_cognitive_complexity(source, lang):
        cog = cog_metric["cognitive_complexity"]
        if cog > max_cog:
            findings.append(SlopFinding(
                severity="medium", category="complexity",
                message=f"Function '{cog_metric['name']}' has cognitive complexity {cog} (> {max_cog}) — simplify nested control flow",
                file=rel_path, line=cog_metric["line"], confidence=0.85,
            ))
