#!/usr/bin/env python3
"""Guard rails derived from the security benchmark: no false positives, and the
CWEs the built-in engine claims to catch stay caught."""
import unittest
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "benchmark"))
import run_benchmark as bench  # noqa: E402


class TestBenchmark(unittest.TestCase):
    def setUp(self):
        self.tot = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
        self.by = {}
        for cwe, label, lang, code in bench.CASES:
            found = bench._has_security_finding(code, lang)
            key = ("bad" if label == "bad" else "good", found)
            self.by.setdefault(cwe, []).append((label, found))
            if label == "bad":
                self.tot["tp" if found else "fn"] += 1
            else:
                self.tot["fp" if found else "tn"] += 1

    def test_zero_false_positives(self):
        # A safe (good) case must never be flagged.
        self.assertEqual(self.tot["fp"], 0, "benchmark produced a false positive on safe code")

    def test_catches_injection_and_secrets(self):
        catchable = ["CWE-95 eval-injection", "CWE-95 exec", "CWE-95 js-eval",
                     "CWE-798 hardcoded-secret", "CWE-703 bare-except"]
        for cwe in catchable:
            bad_found = [f for (l, f) in self.by[cwe] if l == "bad"]
            self.assertTrue(all(bad_found), f"{cwe} vulnerable case not detected")

    def test_known_gaps_documented(self):
        # These SHOULD miss with the built-in engine (needs Semgrep) — assert the
        # benchmark still reflects that honestly rather than silently "passing".
        for cwe in ("CWE-89 sql-injection", "CWE-79 xss"):
            bad_found = [f for (l, f) in self.by[cwe] if l == "bad"]
            self.assertFalse(any(bad_found), f"{cwe} unexpectedly detected — update benchmark expectations")


if __name__ == "__main__":
    unittest.main()
