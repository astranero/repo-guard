#!/usr/bin/env python3
"""
slop_detector — Code quality & SAST CLI facade.

Re-exports all public classes, functions, and constants from `slop_models`,
`slop_python`, `slop_universal`, and `slop_security` for 100% backwards
compatibility while providing the unified `quality`/`slop`/`lint` CLI.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import config as _config
import custom_rules
import gitignore_filter
import reporters
import state_paths
import ts_engine
from slop_models import (
    SlopFinding,
    SlopReport,
    TasteProfileLoader,
    _display_baseline_path,
    _load_taste_baseline,
    _rescore,
    _resolve_baseline_path,
    get_changed_files,
    print_reflect_report,
)
from slop_python import (
    HAS_LIBCST,
    VAGUE_NAMES,
    PythonSlopDetector,
    PythonSlopVisitor,
    _noqa_suppresses,
    check_dead_code,
    check_formatting_consistency,
    check_function_metrics,
    check_naming_quality,
    python_hygiene_checks,
)
from slop_security import (
    _bridge_supports_timeout,
    _comment_byte_ranges,
    _scan_fallback_dangerous_calls,
    _scan_ts_dangerous_calls,
    _scan_universal_secrets,
    merge_security_findings,
)
from slop_universal import UniversalSlopDetector

__all__ = [
    "HAS_LIBCST",
    "PythonSlopDetector",
    "PythonSlopVisitor",
    "SlopFinding",
    "SlopReport",
    "TasteProfileLoader",
    "UniversalSlopDetector",
    "VAGUE_NAMES",
    "_bridge_supports_timeout",
    "_comment_byte_ranges",
    "_display_baseline_path",
    "_load_taste_baseline",
    "_noqa_suppresses",
    "_rescore",
    "_resolve_baseline_path",
    "_scan_fallback_dangerous_calls",
    "_scan_ts_dangerous_calls",
    "_scan_universal_secrets",
    "check_dead_code",
    "check_formatting_consistency",
    "check_function_metrics",
    "check_naming_quality",
    "get_changed_files",
    "main",
    "merge_security_findings",
    "python_hygiene_checks",
]

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
}


def _build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for `quality` / `slop` / `lint`."""
    parser = argparse.ArgumentParser(
        description="Detect AI code slop — complexity, style drift, hygiene, and security"
    )
    parser.add_argument("path", nargs="?", default=None, help="Path to project root or single file (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--baseline", "-b", default=None, help="Path to taste.md or CLAUDE.md baseline")
    parser.add_argument("--threshold", "-t", type=float, default=70.0, help="Minimum passing score (default: 70)")
    parser.add_argument("--diff", "-d", default=None, help="Git diff range to analyze")
    parser.add_argument("--files", "-f", nargs="+", default=None, help="Specific files to analyze")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--annotations", action="store_true", help="Output GitHub Actions annotations")
    parser.add_argument("--reflect", action="store_true", help="Condensed output for AI feedback loops")
    parser.add_argument(
        "--format", dest="output_format",
        choices=["text", "json", "sarif", "annotations", "reflect"], default=None,
        help="Output format (text, json, sarif, annotations, reflect)",
    )
    parser.add_argument("--sarif", dest="sarif_path", default=None, help="Write SARIF 2.1.0 report to file")
    parser.add_argument("--html", dest="html_path", default=None, help="Write HTML dashboard to file")
    parser.add_argument("--security", action="store_true", help="(default) Run Semgrep SAST if installed")
    parser.add_argument("--no-security", action="store_true", help="Skip the Semgrep SAST pass")
    parser.add_argument("--security-timeout", type=int, default=60, help="Semgrep timeout in seconds (default: 60)")
    parser.add_argument("--update-baseline", action="store_true", help="Record current Semgrep findings as baseline")
    return parser


def _fail_discover(message: str, quiet: bool) -> None:
    if not quiet:
        print(message, file=sys.stderr)
    sys.exit(1)


def _discover_diff_files(root: Path, diff_range: str, quiet: bool) -> list[Path]:
    files = [f for f in get_changed_files(root, diff_range) if f.exists()]
    if not files and not quiet:
        _fail_discover(f"Error: no changed files in diff '{diff_range}'", quiet)
    return files


def _discover_target_files(
    args: argparse.Namespace,
    root: Path,
    single_file: Path | None,
    *,
    quiet: bool = False,
) -> list[Path]:
    """Resolve the list of existing source files to analyze."""
    if args.diff:
        return _discover_diff_files(root, args.diff, quiet)
    if args.files:
        files = [f for f in (root / p for p in args.files) if f.exists()]
        if not files:
            _fail_discover("Error: No files to analyze", quiet)
        return files
    if single_file is not None:
        return [single_file] if single_file.exists() else []
    scan_exts = set(ts_engine.EXT_LANG) | {".py"}
    files = gitignore_filter.walk_files(
        root, extensions=scan_exts, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True,
    )
    return [f for f in files if f.exists()]


def _run_update_baseline(root: Path, files: list[Path], timeout: int) -> None:
    """Update `.repo-guard/security-baseline.json` using Semgrep and exit."""
    import security_bridge
    if not security_bridge.available():
        print(
            "Error: neither opengrep nor semgrep is installed (https://github.com/opengrep/opengrep/releases).",
            file=sys.stderr,
        )
        sys.exit(1)
    sec = security_bridge.run_semgrep(files, timeout=timeout)
    path = security_bridge.write_baseline(root, sec)
    print(f"Baseline written: {path.relative_to(root).as_posix()} ({len(sec)} findings suppressed going forward)")


def _apply_optional_sast(report: SlopReport, root: Path, files: list[Path], args: argparse.Namespace) -> None:
    if args.no_security or not files:
        return
    import security_bridge
    if not merge_security_findings(report, root, files, security_bridge, timeout=args.security_timeout):
        print("  (opengrep/semgrep not installed — using built-in SAST; see https://github.com/opengrep/opengrep/releases)", file=sys.stderr)


def _run_analysis(
    root: Path,
    single_file: Path | None,
    files: list[Path],
    taste_profile: dict[str, Any],
    args: argparse.Namespace,
) -> SlopReport:
    """Execute Python + universal detectors and optional Semgrep SAST pass."""
    py_files = [f for f in files if f.suffix == ".py"]
    other_files = [f for f in files if f.suffix != ".py"]
    report = SlopReport(project_name=single_file.name if single_file else root.name)
    merged: list[SlopFinding] = []
    if py_files:
        py_rep = PythonSlopDetector(root, taste_profile).analyze_files(py_files)
        merged.extend(py_rep.findings)
        report.files_analyzed.extend(py_rep.files_analyzed)
    if other_files:
        uni_rep = UniversalSlopDetector(root).analyze_files(other_files)
        merged.extend(uni_rep.findings)
        report.files_analyzed.extend(uni_rep.files_analyzed)
    cfg = _config.load(root)
    if not _config.is_disabled(cfg, "guardrail_suppression"):
        merged.extend(custom_rules.scan_blanket_suppressions(root, files))
    if not _config.is_disabled(cfg, "custom_rule"):
        merged.extend(custom_rules.scan_custom_rules(root, files, cfg))
    report.findings = merged
    _rescore(report, root)
    _apply_optional_sast(report, root, files, args)
    return report


_SEV_ICONS = {"high": "🔴", "medium": "🟡"}


def _format_loc(finding: SlopFinding) -> str:
    """Format finding location as `file:line` when line > 0, else `file`."""
    return f"{finding.file}:{finding.line}" if finding.line else finding.file


def _print_annotations(report: SlopReport, threshold: float) -> None:
    """Print GitHub Actions workflow annotations and PR summary markdown."""
    sev_map = {"high": "error", "medium": "warning", "low": "warning"}
    for finding in report.findings:
        sev = sev_map.get(finding.severity, "warning")
        line = finding.line or 1
        title = f"[{finding.category}] {finding.message[:50]}"
        print(f"::{sev} file={finding.file},line={line},title={title}::{finding.message}")

    print("---slop-summary-start---")
    print(f"## Code Health Report — Score: {report.score:.1f}/100")
    verdict = "**✅ PASS**" if report.score >= threshold else "**❌ FAIL**"
    print(f"{verdict} (threshold: {threshold})")
    print(f"- Files analyzed: {len(report.files_analyzed)}")
    print(f"- Total findings: {report.metadata.get('total_findings', 0)}")
    if report.findings:
        print("\n### Findings")
        for finding in sorted(report.findings, key=lambda x: -x.confidence):
            icon = _SEV_ICONS.get(finding.severity, "🟢")
            print(f"- {icon} **[{finding.category}]** {finding.message} — `{_format_loc(finding)}`")
    print("---slop-summary-end---")


def _print_text(report: SlopReport, threshold: float) -> None:
    """Print human-readable terminal quality report."""
    print(f"\n{'=' * 60}")
    print(f"  CODE HEALTH — {report.project_name}")
    print(f"{'=' * 60}")
    print(f"  Health: {report.score:.1f}/100  (threshold: {threshold})")
    print(f"  Files: {len(report.files_analyzed)}")
    print(f"  Findings: {report.metadata.get('total_findings', 0)}")
    for key, label in (("high_severity", "High"), ("medium_severity", "Medium"), ("low_severity", "Low")):
        if report.metadata.get(key, 0) > 0:
            print(f"    ⚠ {label}: {report.metadata[key]}")
    print(f"{'=' * 60}")

    if report.findings:
        print("\nFindings:\n")
        for finding in sorted(report.findings, key=lambda x: -x.confidence):
            icon = _SEV_ICONS.get(finding.severity, "🟢")
            print(f"  {icon} [{finding.category}] {finding.message}")
            print(f"     → {_format_loc(finding)}")
    else:
        print("\n  No slop detected. Clean code! 🎉\n")

    passed = report.score >= threshold
    op = ">=" if passed else "<"
    print(f"\n  {'✅ PASS' if passed else '❌ FAIL'} (score {report.score:.1f} {op} {threshold})\n")


def _resolve_output_mode(args: argparse.Namespace) -> str:
    """Determine stdout output mode from `--format` and legacy boolean flags."""
    if args.output_format:
        return args.output_format
    if args.reflect:
        return "reflect"
    if args.annotations:
        return "annotations"
    if args.json:
        return "json"
    return "text"


def _emit_report(report: SlopReport, root: Path, args: argparse.Namespace) -> None:
    """Write optional SARIF/HTML artifacts and render stdout in the selected format."""
    if args.sarif_path:
        reporters.write_report_file(args.sarif_path, reporters.format_sarif(report, root=root))
    if args.html_path:
        reporters.write_report_file(
            args.html_path,
            reporters.format_html(report, project_name=report.project_name, scores={"quality": report.score}),
        )

    mode = _resolve_output_mode(args)
    if mode == "reflect":
        print_reflect_report(report)
    elif mode == "annotations":
        _print_annotations(report, args.threshold)
    elif mode == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif mode == "sarif":
        print(reporters.format_sarif(report, root=root))
    else:
        _print_text(report, args.threshold)


def run_json_report(argv: list[str] | tuple[str, ...]) -> dict[str, Any]:
    """Thread-safe in-process JSON report runner (avoids subprocess fork from `ai_repo_cli`)."""
    try:
        args = _build_parser().parse_args(list(argv))
    except SystemExit:
        return {}
    raw_target = args.dir_path or args.path or "."
    target = Path(raw_target).resolve()
    if not target.exists():
        return {}
    single_file: Path | None = target if target.is_file() else None
    root = target.parent if single_file is not None else target
    taste_profile = _load_taste_baseline(root, args.baseline, quiet=True)
    try:
        files = _discover_target_files(args, root, single_file, quiet=True)
    except SystemExit:
        return {}
    report = _run_analysis(root, single_file, files, taste_profile, args)
    return report.to_dict()


def main() -> None:
    """CLI entrypoint for `slop_detector` (`repo-guard quality`)."""
    state_paths.configure_utf8_stdio()
    args = _build_parser().parse_args()
    raw_target = args.dir_path or args.path or "."
    target = Path(raw_target).resolve()
    if not target.exists():
        print(f"Error: {target} does not exist", file=sys.stderr)
        sys.exit(1)

    single_file: Path | None = target if target.is_file() else None
    root = target.parent if single_file is not None else target
    taste_profile = _load_taste_baseline(root, args.baseline)
    files = _discover_target_files(args, root, single_file)

    if args.update_baseline:
        _run_update_baseline(root, files, args.security_timeout)
        return

    report = _run_analysis(root, single_file, files, taste_profile, args)
    _emit_report(report, root, args)
    if report.score < args.threshold:
        sys.exit(1)


if __name__ == "__main__":
    main()
