#!/usr/bin/env python3
"""run_owasp_bench — Reproducible OWASP Benchmark v1.2 (Java) precision & FPR runner.

Clones OWASP BenchmarkJava into `/tmp/repo-guard-bench/owasp-v1.2` on demand (never
into the repository or cloud-synced directories), runs repo-guard static analysis
(plus Opengrep/Semgrep bridge when `--include-sast` is passed), scores against
`expectedresults-1.2.csv`, and reports TP/FP/FN/TN, Precision, Recall, FPR, F1,
and Youden's J alongside published CodeQL & Semgrep CE baselines.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

OWASP_REPO_URL = "https://github.com/OWASP-Benchmark/BenchmarkJava.git"
DEFAULT_CORPUS_DIR = Path("/tmp/repo-guard-bench/owasp-v1.2")
PUBLISHED_BASELINES: dict[str, dict[str, Any]] = {
    "CodeQL (arXiv:2601.22952)": {"f1": 74.4, "fpr": 68.2},
    "Semgrep CE (arXiv:2601.22952)": {"f1": 69.4, "fpr": 74.8},
    "Phase 1 Target": {"f1": 82.0, "fpr": 12.0},
}
_TEST_STEM_RE = re.compile(r"(BenchmarkTest\d{5})")
_CWE_NUM_RE = re.compile(r"(\d+)")


def _norm_cwe(raw: Any) -> str:
    m = _CWE_NUM_RE.search(str(raw or ""))
    return f"CWE-{m.group(1)}" if m else ""


def load_expected_results(csv_path: Path, *, limit: int = 0) -> list[dict[str, Any]]:
    """Parse OWASP `expectedresults-1.2.csv` into normalized benchmark case dicts."""
    cases: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.reader(fh):
            if not row or row[0].strip().startswith("#") or len(row) < 4:
                continue
            cases.append({
                "test_name": row[0].strip(),
                "category": row[1].strip().lower(),
                "is_vuln": row[2].strip().lower() == "true",
                "cwe": _norm_cwe(row[3]),
            })
            if limit > 0 and len(cases) >= limit:
                break
    return cases


def _index_finding_cwes(findings: list[dict[str, Any]]) -> dict[str, set[str]]:
    by_test: dict[str, set[str]] = {}
    for item in findings:
        fpath = str(item.get("file") or item.get("path") or "")
        match = _TEST_STEM_RE.search(fpath)
        if not match:
            continue
        stem = match.group(1)
        cwes = by_test.setdefault(stem, set())
        raw_cwe = item.get("cwe")
        if isinstance(raw_cwe, list):
            for entry in raw_cwe:
                if norm := _norm_cwe(entry):
                    cwes.add(norm)
        elif norm := _norm_cwe(raw_cwe):
            cwes.add(norm)
    return by_test


def _pct(num: float, denom: float) -> float:
    return round((num / denom) * 100.0, 2) if denom > 0 else 0.0


def score_owasp_findings(
    cases: list[dict[str, Any]],
    findings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Score normalized findings against OWASP expected results (TP/FP/FN/TN/F1/FPR/Youden)."""
    by_test = _index_finding_cwes(findings)
    tp = fp = fn = tn = 0
    by_cwe: dict[str, dict[str, int]] = {}

    for case in cases:
        hit_cwes = by_test.get(case["test_name"], set())
        matched = bool(case["cwe"]) and (case["cwe"] in hit_cwes)
        bucket = by_cwe.setdefault(case["cwe"], {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
        if case["is_vuln"]:
            if matched:
                tp += 1
                bucket["tp"] += 1
            else:
                fn += 1
                bucket["fn"] += 1
        else:
            if matched:
                fp += 1
                bucket["fp"] += 1
            else:
                tn += 1
                bucket["tn"] += 1

    precision = _pct(tp, tp + fp)
    recall = _pct(tp, tp + fn)
    fpr = _pct(fp, fp + tn)
    f1 = round((2.0 * precision * recall) / (precision + recall), 2) if (precision + recall) > 0 else 0.0
    youden = round(recall - fpr, 2)
    return {
        "total_cases": len(cases),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision,
        "recall": recall,
        "fpr": fpr,
        "f1": f1,
        "youden_j": youden,
        "by_cwe": by_cwe,
        "published_baselines": PUBLISHED_BASELINES,
    }


def ensure_owasp_corpus(corpus_dir: Path) -> Path:
    """Shallow-clone OWASP BenchmarkJava into `corpus_dir` if not already present."""
    csv_path = corpus_dir / "expectedresults-1.2.csv"
    if csv_path.is_file():
        return corpus_dir
    corpus_dir.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "clone", "--depth", "1", OWASP_REPO_URL, str(corpus_dir)],
        check=True, capture_output=True, text=True, timeout=300,
    )
    return corpus_dir


def _scan_owasp_file(fpath: Path, corpus_dir: Path) -> list[dict[str, Any]]:
    """Run repo-guard's offline Java security scanners on one OWASP Benchmark test file."""
    import security_rules
    import slop_security
    import ts_engine

    source = fpath.read_text(encoding="utf-8", errors="replace")
    rel = str(fpath.relative_to(corpus_dir))
    lang = ts_engine.language_for_ext(fpath.suffix)
    ranges_list, parsed_ts = slop_security.comment_byte_ranges(source, lang)
    ranges = ranges_list if parsed_ts else None

    raw_hits: list[Any] = []
    if lang:
        slop_security.scan_ts_dangerous_calls(source, lang, rel, raw_hits)
    raw_hits.extend(security_rules.scan_universal_security_patterns(source, rel, comment_ranges=ranges))

    out: list[dict[str, Any]] = []
    for item in raw_hits:
        d = item.to_dict() if hasattr(item, "to_dict") else dict(item)
        enriched = security_rules.enrich_finding(d)
        if enriched.get("cwe"):
            out.append({
                "file": str(fpath),
                "cwe": enriched["cwe"],
                "category": enriched.get("category", "security"),
                "severity": enriched.get("severity", "medium"),
            })
    return out


def run_benchmark(corpus_dir: Path, *, limit: int = 0, include_sast: bool = False) -> dict[str, Any]:
    """Execute repo-guard static analysis over OWASP Benchmark v1.2 and return scorecard."""
    import security_bridge

    csv_path = corpus_dir / "expectedresults-1.2.csv"
    cases = load_expected_results(csv_path, limit=limit)
    testcode_dir = corpus_dir / "src" / "main" / "java" / "org" / "owasp" / "benchmark" / "testcode"
    target_files = [testcode_dir / f"{c['test_name']}.java" for c in cases if (testcode_dir / f"{c['test_name']}.java").is_file()]

    t0 = time.perf_counter()
    findings: list[dict[str, Any]] = []
    for fpath in target_files:
        findings.extend(_scan_owasp_file(fpath, corpus_dir))
    if include_sast and security_bridge.available() and target_files:
        sast_targets = [str(testcode_dir)] if limit == 0 else [str(p) for p in target_files]
        for hit in security_bridge.run_sast_engine(sast_targets, root=corpus_dir, timeout=300):
            findings.append(hit.to_dict())
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    scored = score_owasp_findings(cases, findings)
    return {
        "suite": "OWASP Benchmark v1.2",
        "corpus_dir": str(corpus_dir),
        "files_scanned": len(target_files),
        "include_sast": include_sast,
        "sast_engine": security_bridge.active_engine() if include_sast else "builtin-only",
        "elapsed_ms": elapsed_ms,
        **scored,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run_owasp_bench", description="Run reproducible OWASP Benchmark v1.2 evaluation.")
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--limit", type=int, default=0, help="Evaluate first N cases (0 = all 2,740)")
    parser.add_argument("--include-sast", action="store_true", help="Include Opengrep/Semgrep SAST bridge")
    parser.add_argument("--json", dest="as_json", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    ensure_owasp_corpus(args.corpus_dir)
    rep = run_benchmark(args.corpus_dir, limit=args.limit, include_sast=args.include_sast)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    if args.as_json:
        print(json.dumps(rep, indent=2))
    else:
        print(
            f"OWASP Benchmark v1.2 ({rep['files_scanned']} files, {rep['elapsed_ms']}ms): "
            f"F1={rep['f1']}% Recall={rep['recall']}% FPR={rep['fpr']}% Youden={rep['youden_j']}%"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
