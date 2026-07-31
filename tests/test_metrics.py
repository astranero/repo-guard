#!/usr/bin/env python3
"""Tests for SPEC §3 — Maintainability Index and Technical Debt Ratio."""
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import metrics as M  # noqa: E402

CLEAN = '''"""Module docstring."""


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


def sub(a: int, b: int) -> int:
    """Subtract two numbers."""
    return a - b
'''

MESSY = "def f(a, b, c, d, e):\n" + "".join(
    f"    if a == {i}:\n        for j in range(b):\n"
    f"            if j > c:\n                return j\n" for i in range(25))


class TestMaintainabilityIndex(unittest.TestCase):
    def test_clean_scores_higher_than_messy(self):
        clean = M.file_metrics(CLEAN, "python")["mi"]
        messy = M.file_metrics(MESSY, "python")["mi"]
        self.assertGreater(clean, messy)

    def test_bands_use_normalized_vs_scale(self):
        """Regression: the >85/65 thresholds belong to the RAW 0-171 scale. On the
        normalized 0-100 scale, well-engineered code lands in the teens/twenties,
        so VS/radon bands apply (>=20 good). Using raw thresholds rated click and
        cobra 'difficult', which was wrong."""
        self.assertEqual(M.mi_band(27.0), "good")
        self.assertEqual(M.mi_band(20.0), "good")
        self.assertEqual(M.mi_band(14.0), "moderate")
        self.assertEqual(M.mi_band(3.0), "poor")

    def test_mi_is_clamped_to_range(self):
        self.assertEqual(M.maintainability_index(1e9, 500, 100000, 0.0), 0.0)
        self.assertLessEqual(M.maintainability_index(1.0, 1, 1, 1.0), 100.0)

    def test_empty_file_is_not_penalized(self):
        self.assertEqual(M.maintainability_index(0, 1, 0, 0), 100.0)

    def test_comments_improve_mi(self):
        code = "def f(a, b):\n    x = a + b\n    y = x * 2\n    return y\n"
        commented = "# explain\n# more\n# detail\n" + code
        self.assertGreater(
            M.file_metrics(commented, "python")["mi"],
            M.file_metrics(code, "python")["mi"])

    def test_file_metrics_fields(self):
        m = M.file_metrics(CLEAN, "python")
        for key in ("loc", "code_lines", "comment_lines", "comment_ratio",
                    "avg_complexity", "volume", "functions", "mi"):
            self.assertIn(key, m)
        self.assertEqual(m["functions"], 2)


class TestHalstead(unittest.TestCase):
    def test_volume_grows_with_code(self):
        small = M.halstead_volume("x = 1\n", "python")
        big = M.halstead_volume(MESSY, "python")
        self.assertGreater(big, small)

    def test_unknown_language_is_zero(self):
        self.assertEqual(M.halstead_volume("x = 1", None), 0.0)


class TestTechnicalDebtRatio(unittest.TestCase):
    FINDINGS = [{"severity": "high"}, {"severity": "medium"}, {"severity": "low"}]

    def test_ratio_scales_inversely_with_size(self):
        small = M.technical_debt_ratio(self.FINDINGS, 100)
        large = M.technical_debt_ratio(self.FINDINGS, 10000)
        self.assertGreater(small["ratio_percent"], large["ratio_percent"])

    def test_no_findings_is_zero(self):
        self.assertEqual(M.technical_debt_ratio([], 500)["ratio_percent"], 0.0)

    def test_rating_scale(self):
        self.assertEqual(M.tdr_rating(3), "A")
        self.assertEqual(M.tdr_rating(8), "B")
        self.assertEqual(M.tdr_rating(15), "C")
        self.assertEqual(M.tdr_rating(40), "D")
        self.assertEqual(M.tdr_rating(80), "E")

    def test_remediation_weights_configurable(self):
        cfg = {"metrics": {"remediation_minutes": {"high": 600}}}
        base = M.technical_debt_ratio([{"severity": "high"}], 100)
        tuned = M.technical_debt_ratio([{"severity": "high"}], 100, cfg)
        self.assertGreater(tuned["ratio_percent"], base["ratio_percent"])

    def test_accepts_objects(self):
        class F:
            severity = "high"
        self.assertGreater(M.technical_debt_ratio([F()], 100)["ratio_percent"], 0)


class TestProjectMetrics(unittest.TestCase):
    def _proj(self, files):
        root = pathlib.Path(tempfile.mkdtemp())
        for rel, text in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        return root

    def test_empty_project_returns_empty(self):
        self.assertEqual(M.project_metrics(self._proj({})), {})

    def test_aggregates_and_reports_worst_file(self):
        root = self._proj({"good.py": CLEAN, "bad.py": MESSY})
        agg = M.project_metrics(root)
        self.assertEqual(agg["files"], 2)
        self.assertEqual(agg["worst_file"], "bad.py")
        self.assertIn(agg["mi_band"], ("good", "moderate", "poor"))

    def test_test_files_excluded_from_mi(self):
        root = self._proj({"m.py": CLEAN, "test_m.py": MESSY})
        agg = M.project_metrics(root)
        self.assertEqual(agg["files"], 1)          # test file skipped
        self.assertEqual(agg["worst_file"], "m.py")

    def test_degraded_project_scores_below_clean(self):
        messy = M.project_metrics(self._proj({f"m{i}.py": MESSY for i in range(3)}))
        clean = M.project_metrics(self._proj({f"c{i}.py": CLEAN for i in range(3)}))
        self.assertLess(messy["maintainability_index"], clean["maintainability_index"])

    def test_mi_is_size_dominated_not_a_complexity_detector(self):
        """Documents a real limitation: the Coleman-Oman complexity term
        (-0.23*CC) is weak next to the ln(LOC)/ln(volume) terms, so a single
        hyper-complex function can still score 'good'. Per-function complexity is
        gated separately (SPEC §2.1) — MI must not be trusted for that job."""
        single = M.file_metrics(MESSY, "python")
        self.assertGreater(single["avg_complexity"], 50)      # genuinely complex
        self.assertGreaterEqual(single["mi"], 20)             # yet MI reads 'good'
        # Size, by contrast, does move MI into 'poor'.
        huge = M.file_metrics(MESSY * 8, "python")
        self.assertLess(huge["mi"], single["mi"])


class TestCheckIntegration(unittest.TestCase):
    """MI/TDR gating semantics in `ai-repo check`."""

    def setUp(self):
        import io
        import ai_repo_cli as cli
        self.cli = cli
        self.io = io
        self.root = pathlib.Path(tempfile.mkdtemp())

    def _check(self, extra=None):
        from contextlib import redirect_stdout
        buf = self.io.StringIO()
        with redirect_stdout(buf):
            rc = self.cli.cmd_check([str(self.root), *(extra or [])])
        return rc, buf.getvalue()

    def test_tiny_project_metrics_are_advisory_not_gating(self):
        """A 2-line project computes a 50% debt ratio — statistically meaningless.
        It must be reported but must NOT fail the build."""
        (self.root / "m.py").write_text('"""M."""\n\n\ndef run(a: int) -> int:\n    """D."""\n    return a\n')
        (self.root / "test_m.py").write_text("def test_run():\n    assert True\n")
        rc, out = self._check()
        self.assertIn("advisory only", out)
        self.assertEqual(rc, 0)

    def test_metrics_reported_for_normal_project(self):
        for i in range(20):   # must exceed min_code_lines_for_gate (200)
            (self.root / f"m{i}.py").write_text(
                '"""Mod."""\n\n\n' + "".join(
                    f'def fn{j}(a: int) -> int:\n    """Doc."""\n    return a + {j}\n\n\n'
                    for j in range(10)))
        (self.root / "test_m.py").write_text("def test_x():\n    assert True\n")
        rc, out = self._check()
        self.assertIn("Maintainability — MI:", out)
        self.assertNotIn("advisory only", out)   # big enough to gate

    def test_diff_mode_skips_project_metrics(self):
        """MI/TDR are whole-project measures; they cannot be scoped to a diff, and
        diff mode exists to gate new debt only."""
        import subprocess
        try:
            for a in (["init", "-q", "."], ["config", "user.email", "t@t"],
                      ["config", "user.name", "t"]):
                subprocess.run(["git", *a], cwd=self.root, capture_output=True, check=True)
            (self.root / "a.py").write_text("def f():\n    return 1\n")
            (self.root / "test_a.py").write_text("def test_f():\n    assert True\n")
            subprocess.run(["git", "add", "-A"], cwd=self.root, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-qm", "b"], cwd=self.root, capture_output=True, check=True)
            (self.root / "b.py").write_text("def g():\n    return 2\n")
            subprocess.run(["git", "add", "-A"], cwd=self.root, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-qm", "c"], cwd=self.root, capture_output=True, check=True)
        except Exception:
            self.skipTest("git unavailable")
        _rc, out = self._check(["--diff", "HEAD~1..HEAD"])
        self.assertNotIn("Maintainability", out)
        self.assertIn("Scope", out)


if __name__ == "__main__":
    unittest.main()
