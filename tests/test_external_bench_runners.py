#!/usr/bin/env python3
"""Offline deterministic tests for Slice 1F: OWASP Benchmark v1.2 & Top-100 OSS FP runners."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "benchmark") not in sys.path:
    sys.path.insert(0, str(ROOT / "benchmark"))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


class TestExternalBenchRunners(unittest.TestCase):
    """Verify OWASP v1.2 scoring math, OSS alert-density aggregation, and manifest integrity."""

    def test_owasp_csv_scoring_computes_tp_fp_fn_tn_f1_fpr_and_youden(self) -> None:
        import run_owasp_bench as owb

        with tempfile.TemporaryDirectory() as tmp:
            corpus = pathlib.Path(tmp)
            csv_path = corpus / "expectedresults-1.2.csv"
            csv_path.write_text(
                "# test name, category, real vulnerability, cwe\n"
                "BenchmarkTest00001,sqli,true,89\n"
                "BenchmarkTest00002,sqli,false,89\n"
                "BenchmarkTest00003,cmdi,true,78\n"
                "BenchmarkTest00004,cmdi,false,78\n",
                encoding="utf-8",
            )
            cases = owb.load_expected_results(csv_path)
            self.assertEqual(len(cases), 4)

            # Findings hit Test00001 (TP) and Test00003 (TP), miss Test00002 (TN) and Test00004 (TN).
            findings = [
                {"file": "src/main/java/org/owasp/benchmark/testcode/BenchmarkTest00001.java", "cwe": "CWE-89", "category": "security"},
                {"file": "src/main/java/org/owasp/benchmark/testcode/BenchmarkTest00003.java", "cwe": "CWE-78", "category": "security"},
            ]
            score = owb.score_owasp_findings(cases, findings)
            self.assertEqual((score["tp"], score["fp"], score["fn"], score["tn"]), (2, 0, 0, 2))
            self.assertEqual(score["precision"], 100.0)
            self.assertEqual(score["recall"], 100.0)
            self.assertEqual(score["fpr"], 0.0)
            self.assertEqual(score["f1"], 100.0)
            self.assertEqual(score["youden_j"], 100.0)
            self.assertIn("published_baselines", score)

    def test_oss_fp_bench_aggregates_alert_density_and_manifest_loads(self) -> None:
        import run_oss_fp_bench as ossb

        manifest_path = ROOT / "benchmark" / "oss_corpus_manifest.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(manifest.get("repos") or []), 10)

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp) / "sample-repo"
            (repo / "src").mkdir(parents=True)
            (repo / "src" / "clean.py").write_text(
                '"""Clean helper."""\n\n\ndef add(a: int, b: int) -> int:\n    """Add."""\n    return a + b\n',
                encoding="utf-8",
            )
            res = ossb.benchmark_local_repo("sample-repo", repo, include_sast=False)
            self.assertEqual(res["name"], "sample-repo")
            self.assertGreaterEqual(res["code_lines"], 1)
            self.assertGreaterEqual(res["elapsed_ms"], 0.0)
            self.assertIn("alerts_per_kloc", res)
            self.assertIn("by_severity", res)

            agg = ossb.summarize_oss_results([res])
            self.assertEqual(agg["repos_scanned"], 1)
            self.assertIn("median_alerts_per_kloc", agg)


if __name__ == "__main__":
    unittest.main()
