#!/usr/bin/env python3
"""run_oss_fp_bench — Real-World OSS False-Positive Density & Scan-Speed Benchmark Runner.

Clones repositories from `benchmark/oss_corpus_manifest.json` shallowly into
`/tmp/repo-guard-bench/oss/` (outside git and Google Drive), runs offline `repo-guard`
analysis, and measures alert density per KLOC, severity distribution, top triggered rules,
and scanning throughput across Python, TypeScript, JavaScript, Go, and Rust codebases.
"""
from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

DEFAULT_MANIFEST = Path(__file__).resolve().parent / "oss_corpus_manifest.json"
DEFAULT_WORK_DIR = Path("/tmp/repo-guard-bench/oss")


def _count_source_lines(repo_dir: Path) -> tuple[int, int]:
    import gitignore_filter

    exts = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java"}
    files = list(gitignore_filter.walk_files(repo_dir, extensions=exts, respect_gitignore=True))
    lines = 0
    for fp in files:
        try:
            lines += fp.read_text(encoding="utf-8", errors="replace").count("\n") + 1
        except OSError:
            continue
    return len(files), lines


def _summarize_repo_findings(findings: list[dict[str, Any]], code_lines: int) -> dict[str, Any]:
    """Compute alert density, severity buckets, and top triggered rules for one repo."""
    import check_runner

    kloc = max(code_lines / 1000.0, 0.001)
    sev_counts = Counter(str(f.get("severity") or "low").lower() for f in findings)
    sec_findings = [
        f for f in findings
        if str(f.get("category") or "").lower() in check_runner.SECURITY_CATEGORIES
    ]
    rule_counts = Counter(str(f.get("rule_id") or f.get("category") or "unknown") for f in findings)
    return {
        "total_findings": len(findings),
        "security_findings": len(sec_findings),
        "blocking_findings": sum(1 for f in findings if check_runner.is_blocking_high_finding(f)),
        "alerts_per_kloc": round(len(findings) / kloc, 2),
        "security_alerts_per_kloc": round(len(sec_findings) / kloc, 2),
        "by_severity": dict(sev_counts),
        "top_rules": rule_counts.most_common(5),
    }


def benchmark_local_repo(
    name: str,
    repo_dir: Path,
    *,
    include_sast: bool = False,
) -> dict[str, Any]:
    """Run offline repo-guard analysis against a local checkout and return density metrics."""
    import dashboard_server

    t0 = time.perf_counter()
    res = dashboard_server.run_full_analysis(repo_dir, include_sca=False, include_security=include_sast)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    findings = list(res.get("findings") or [])
    files_count, raw_lines = _count_source_lines(repo_dir)
    code_lines = int((res.get("metrics") or {}).get("code_lines") or raw_lines or 1)
    return {
        "name": name,
        "files": files_count,
        "code_lines": code_lines,
        "elapsed_ms": elapsed_ms,
        "files_per_sec": round(files_count / max(elapsed_ms / 1000.0, 0.001), 1),
        **_summarize_repo_findings(findings, code_lines),
        "gate_passed": bool(res.get("passed")),
    }


def summarize_oss_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate alert density and throughput statistics across scanned OSS repositories."""
    if not results:
        return {"repos_scanned": 0, "median_alerts_per_kloc": 0.0, "median_security_alerts_per_kloc": 0.0, "results": []}
    densities = [float(r["alerts_per_kloc"]) for r in results]
    sec_densities = [float(r["security_alerts_per_kloc"]) for r in results]
    return {
        "repos_scanned": len(results),
        "total_files": sum(int(r["files"]) for r in results),
        "total_code_lines": sum(int(r["code_lines"]) for r in results),
        "median_alerts_per_kloc": round(statistics.median(densities), 2),
        "median_security_alerts_per_kloc": round(statistics.median(sec_densities), 2),
        "total_blocking_findings": sum(int(r["blocking_findings"]) for r in results),
        "results": results,
    }


def _ensure_clone(url: str, dest: Path) -> Path:
    if (dest / ".git").exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "clone", "--depth", "1", url, str(dest)],
        check=True, capture_output=True, text=True, timeout=180,
    )
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run_oss_fp_bench", description="Benchmark repo-guard alert density on real OSS repos.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK_DIR)
    parser.add_argument("--limit", type=int, default=5, help="Number of manifest repos to scan (default: 5)")
    parser.add_argument("--include-sast", action="store_true", help="Include Opengrep/Semgrep SAST bridge")
    parser.add_argument("--cleanup", action="store_true", help="Remove temporary clones after benchmarking")
    parser.add_argument("--json", dest="as_json", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    selected = (manifest.get("repos") or [])[: max(1, int(args.limit))]
    results: list[dict[str, Any]] = []
    for entry in selected:
        dest = _ensure_clone(str(entry["url"]), args.work_dir / str(entry["name"]))
        results.append(benchmark_local_repo(str(entry["name"]), dest, include_sast=args.include_sast))

    summary = summarize_oss_results(results)
    if args.cleanup and args.work_dir.exists():
        shutil.rmtree(args.work_dir, ignore_errors=True)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if args.as_json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"OSS FP Audit ({summary['repos_scanned']} repos, {summary['total_code_lines']} LOC): "
            f"median={summary['median_alerts_per_kloc']} alerts/KLOC "
            f"(security={summary['median_security_alerts_per_kloc']}/KLOC)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
