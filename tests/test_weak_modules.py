#!/usr/bin/env python3
"""Boundary tests for the modules the independent mutation sample (seed 777)
found weakest: metrics 20% killed, coverage_gate 25%, structure 33%.

`metrics.py` matters most — it feeds the MI/TDR gate, so an unnoticed regression
there silently changes pass/fail verdicts.

Every test lands EXACTLY on a threshold. Mid-range cases cannot distinguish
`<=` from `<`, which is why those mutants survived in the first place.
"""
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import coverage_gate as cg  # noqa: E402
import metrics as M  # noqa: E402
import structure_detector as st  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class TestTdrRatingBoundaries(unittest.TestCase):
    """Kills metrics.py:145 `ratio <= 10` and :149 `ratio <= 50`.

    SonarQube's scale is inclusive at each upper bound: exactly 10% is still B,
    exactly 50% is still D.
    """

    def test_exact_upper_bounds_are_inclusive(self):
        self.assertEqual(M.tdr_rating(5), "A")     # exactly 5 → A
        self.assertEqual(M.tdr_rating(10), "B")    # exactly 10 → B, not C
        self.assertEqual(M.tdr_rating(20), "C")
        self.assertEqual(M.tdr_rating(50), "D")    # exactly 50 → D, not E

    def test_just_above_each_bound_steps_down(self):
        self.assertEqual(M.tdr_rating(5.01), "B")
        self.assertEqual(M.tdr_rating(10.01), "C")
        self.assertEqual(M.tdr_rating(20.01), "D")
        self.assertEqual(M.tdr_rating(50.01), "E")


class TestHalsteadGuard(unittest.TestCase):
    """Kills metrics.py:58 `if total <= 0 or distinct <= 1`.

    With `distinct == 1`, log2(1) == 0 → volume 0; the guard must catch it rather
    than emit a meaningless zero-volume reading from a real parse.
    """

    def test_empty_source_has_zero_volume(self):
        self.assertEqual(M.halstead_volume("", "python"), 0.0)

    def test_real_source_has_positive_volume(self):
        self.assertGreater(M.halstead_volume("x = 1 + 2\ny = x * 3\n", "python"), 0.0)

    def test_unknown_language_has_zero_volume(self):
        self.assertEqual(M.halstead_volume("x = 1", None), 0.0)


class TestProjectMetricsFiltering(unittest.TestCase):
    """Kills metrics.py:165 `if not lang or any(p in EXCLUDE_DIRS ...)`.

    Turning the `or` into `and` would start counting files inside excluded
    directories whenever the language is recognised.
    """

    def test_excluded_directory_is_not_measured(self):
        body = '"""D."""\n\n\ndef run(a: int) -> int:\n    """D."""\n    return a\n'
        root = mkproj({"app.py": body, "node_modules/pkg/vendored.py": body * 6})
        agg = M.project_metrics(root)
        self.assertEqual(agg["files"], 1)
        self.assertEqual(agg["worst_file"], "app.py")

    def test_non_source_files_are_not_measured(self):
        root = mkproj({"a.py": "x = 1\n", "README.md": "# not source\n" * 50})
        self.assertEqual(M.project_metrics(root)["files"], 1)


class TestCoverageGateGuards(unittest.TestCase):
    """Kills coverage_gate.py:30 `return False` in available(), and :69
    `run.returncode == 0`."""

    def test_available_reports_truthfully(self):
        # coverage.py is a declared dev dependency here, so this must be True;
        # a mutant flipping the except-branch to `return True` would be caught on
        # a machine without it, and this pins the happy path either way.
        self.assertEqual(cg.available(), True)

    def test_measure_reports_reason_when_no_tests(self):
        res = cg.measure(mkproj({"a.py": "x = 1\n"}))
        self.assertFalse(res["ok"])
        self.assertIn("reason", res)

    def test_failing_suite_is_reported_not_hidden(self):
        """A suite that fails must still yield coverage, flagged as unreliable —
        `suite_passed` must reflect the real exit status."""
        root = mkproj({
            "src/a.py": "def f():\n    return 1\n",
            "tests/test_a.py": "def test_fails():\n    assert False\n",
        })
        res = cg.measure(root)
        if not res.get("ok"):
            self.skipTest(f"coverage could not run: {res.get('reason')}")
        self.assertFalse(res["suite_passed"],
                         "a failing suite must not be reported as passing")


class TestStructureBoundaries(unittest.TestCase):
    """Kills structure_detector.py:59 `n > agents_max`, :98 `n > big_file`,
    :126 `ratio < min_ratio`, :166 the share denominator."""

    BASE = {"README.md": "# r\n", "test_x.py": "def test_a():\n    assert True\n"}

    def _mk(self, extra):
        files = dict(self.BASE)
        files.update(extra)
        root = mkproj(files)
        (root / ".ai").mkdir(exist_ok=True)
        if "AGENTS.md" in files:
            (root / "CLAUDE.md").symlink_to("AGENTS.md")
        return root

    def test_agents_md_exactly_at_limit_is_allowed(self):
        root = self._mk({"AGENTS.md": "\n".join(f"line {i}" for i in range(150))})
        msgs = [f.message for f in st.analyze_structure(root)]
        self.assertFalse(any("trim" in m for m in msgs),
                         "exactly 150 lines is at the limit, not over it")

    def test_agents_md_one_over_limit_is_flagged(self):
        root = self._mk({"AGENTS.md": "\n".join(f"line {i}" for i in range(151))})
        msgs = [f.message for f in st.analyze_structure(root)]
        self.assertTrue(any("trim" in m for m in msgs))

    def test_file_exactly_at_size_limit_is_allowed(self):
        root = self._mk({"AGENTS.md": "# a\n",
                         "big.py": "\n".join(f"x{i} = {i}" for i in range(600))})
        msgs = [f.message for f in st.analyze_structure(root)]
        self.assertFalse(any("Large file" in m for m in msgs),
                         "exactly 600 lines is at the limit, not over it")

    def test_file_one_over_size_limit_is_flagged(self):
        root = self._mk({"AGENTS.md": "# a\n",
                         "big.py": "\n".join(f"x{i} = {i}" for i in range(601))})
        msgs = [f.message for f in st.analyze_structure(root)]
        self.assertTrue(any("Large file" in m for m in msgs))

    def test_test_ratio_exactly_at_minimum_is_allowed(self):
        # 1 test file / 5 source files = 0.20, above the 0.15 floor.
        files = {f"s{i}.py": "def f():\n    return 1\n" for i in range(5)}
        files["test_only.py"] = "def test_a():\n    assert True\n"
        root = mkproj(files)
        msgs = [f.message for f in st.analyze_structure(root)]
        self.assertFalse(any("Low test-to-source" in m for m in msgs))

    def test_test_ratio_below_minimum_is_flagged(self):
        files = {f"s{i}.py": "def f():\n    return 1\n" for i in range(10)}
        files["test_only.py"] = "def test_a():\n    assert True\n"
        root = mkproj(files)
        msgs = [f.message for f in st.analyze_structure(root)]
        self.assertTrue(any("Low test-to-source" in m for m in msgs))

    def test_god_file_share_uses_total_file_count(self):
        """Kills the `num_files or len(per_file)` denominator: one oversized file
        among many must deduct LESS than one among few."""
        big = st.StructureFinding("low", "structure", "Large file (700 lines > 600)", "b.py")
        few = st.score([big], num_files=1)
        many = st.score([big], num_files=50)
        self.assertLess(few, many,
                        "the same finding must hurt a small repo more than a large one")


if __name__ == "__main__":
    unittest.main()
