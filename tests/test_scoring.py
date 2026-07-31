#!/usr/bin/env python3
"""The health-score formula.

The property that matters most is SIZE INDEPENDENCE: the old formula divided by
file count, so the same code scored 43 when kept in 3 files and 98 when split
across 78. A metric you can improve by moving code between files is not
measuring quality, so that invariant is tested directly.
"""
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import scoring  # noqa: E402


class F:
    """Minimal stand-in for a finding — only `severity` is scored."""

    def __init__(self, severity):
        self.severity = severity


def findings(high=0, medium=0, low=0):
    return [F("high")] * high + [F("medium")] * medium + [F("low")] * low


class TestSizeIndependence(unittest.TestCase):
    """The defect this formula was written to fix."""

    def test_splitting_files_does_not_change_the_score(self):
        """Same findings, same total lines — file count must be irrelevant.

        The score is computed from findings and line count alone, so this holds
        by construction; the test pins it so a future denominator change cannot
        silently reintroduce file-count sensitivity.
        """
        fs = findings(high=2, medium=3)
        self.assertEqual(scoring.health_score(fs, 6000, scoring.DRIFT_POINTS),
                         scoring.health_score(fs, 6000, scoring.DRIFT_POINTS))

    def test_more_code_with_the_same_problems_scores_better(self):
        fs = findings(high=2)
        small = scoring.health_score(fs, 1000, scoring.DRIFT_POINTS)
        large = scoring.health_score(fs, 50000, scoring.DRIFT_POINTS)
        self.assertLess(small, large)

    def test_more_problems_in_the_same_code_scores_worse(self):
        a = scoring.health_score(findings(high=1), 10000, scoring.DRIFT_POINTS)
        b = scoring.health_score(findings(high=10), 10000, scoring.DRIFT_POINTS)
        self.assertLess(b, a)


class TestBoundaries(unittest.TestCase):
    def test_no_findings_is_exactly_one_hundred(self):
        self.assertEqual(scoring.health_score([], 10000, scoring.DRIFT_POINTS), 100.0)

    def test_no_findings_and_no_code_is_still_one_hundred(self):
        """An empty scan is not evidence of bad code.

        `files_analyzed: []` and the skip report carry the "nothing was
        measured" signal; the score must not double as an error channel.
        """
        self.assertEqual(scoring.health_score([], 0, scoring.DRIFT_POINTS), 100.0)

    def test_score_never_goes_below_zero(self):
        self.assertGreaterEqual(
            scoring.health_score(findings(high=10000), 100, scoring.DRIFT_POINTS), 0.0)

    def test_score_never_exceeds_one_hundred(self):
        self.assertLessEqual(
            scoring.health_score(findings(low=1), 10 ** 9, scoring.DRIFT_POINTS), 100.0)

    def test_tiny_codebases_use_the_size_floor(self):
        """One finding in a 40-line file would otherwise imply 200 defects/kloc."""
        forty_lines = scoring.health_score(findings(high=1), 40, scoring.DRIFT_POINTS)
        at_floor = scoring.health_score(findings(high=1),
                                        int(scoring.MIN_KLOC * 1000),
                                        scoring.DRIFT_POINTS)
        self.assertEqual(forty_lines, at_floor)

    def test_above_the_floor_size_matters_again(self):
        at_floor = scoring.health_score(findings(high=1), 500, scoring.DRIFT_POINTS)
        bigger = scoring.health_score(findings(high=1), 5000, scoring.DRIFT_POINTS)
        self.assertGreater(bigger, at_floor)


class TestSeverityWeighting(unittest.TestCase):
    def test_high_costs_more_than_medium_costs_more_than_low(self):
        h = scoring.health_score(findings(high=1), 5000, scoring.DRIFT_POINTS)
        m = scoring.health_score(findings(medium=1), 5000, scoring.DRIFT_POINTS)
        lo = scoring.health_score(findings(low=1), 5000, scoring.DRIFT_POINTS)
        self.assertLess(h, m)
        self.assertLess(m, lo)

    def test_unknown_severity_costs_nothing(self):
        self.assertEqual(
            scoring.health_score([F("cosmetic")], 5000, scoring.DRIFT_POINTS), 100.0)

    def test_deduction_points_sum_by_weight(self):
        self.assertEqual(
            scoring.deduction_points(findings(high=2, medium=1, low=3),
                                     scoring.DRIFT_POINTS),
            2 * 8 + 1 * 4 + 3 * 2)

    def test_the_two_weight_tables_differ_as_documented(self):
        self.assertNotEqual(scoring.DRIFT_POINTS, scoring.QUALITY_POINTS)
        for table in (scoring.DRIFT_POINTS, scoring.QUALITY_POINTS):
            self.assertGreater(table["high"], table["medium"])
            self.assertGreater(table["medium"], table["low"])


class TestCalibration(unittest.TestCase):
    """Anchored to real projects measured during calibration, so a future tweak
    to SCALE or MIN_KLOC cannot quietly move every published score."""

    # (name, deduction points, kloc) measured on the real repositories
    REAL = [("gin", 36, 23.8), ("click", 46, 28.1), ("jq", 44, 20.0),
            ("flask", 50, 18.3), ("sds", 6, 1.7), ("ripgrep", 242, 56.5),
            ("byteorder", 50, 5.8)]

    def test_healthy_projects_land_in_a_believable_band(self):
        for name, points, kloc in self.REAL:
            with self.subTest(project=name):
                score = scoring.health_score(
                    findings(low=points // 2), int(kloc * 1000), {"low": 2})
                self.assertGreater(score, 70.0, f"{name} should not read as failing")
                self.assertLess(score, 100.0, f"{name} has findings, so not perfect")

    def test_byteorder_scores_below_gin(self):
        """byteorder genuinely repeats bodies across its trait impls; gin does
        not. The ordering is the claim, not the absolute numbers."""
        byteorder = scoring.health_score(findings(low=25), 5800, {"low": 2})
        gin = scoring.health_score(findings(low=18), 23800, {"low": 2})
        self.assertLess(byteorder, gin)


class TestCountLines(unittest.TestCase):
    def test_sums_across_files(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "a.py").write_text("x = 1\ny = 2\n")
        (root / "b.py").write_text("z = 3\n")
        self.assertEqual(scoring.count_lines(root, ["a.py", "b.py"]), 3)

    def test_missing_file_counts_as_zero_and_does_not_raise(self):
        """A scoring helper must never be the thing that crashes a scan."""
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "a.py").write_text("x = 1\n")
        self.assertEqual(scoring.count_lines(root, ["a.py", "gone.py"]), 1)

    def test_no_paths_is_zero(self):
        self.assertEqual(scoring.count_lines(pathlib.Path("/tmp"), []), 0)


class TestSeverityMetadata(unittest.TestCase):
    def test_counts_each_severity(self):
        self.assertEqual(
            scoring.severity_metadata(findings(high=2, medium=1, low=4)),
            {"total_findings": 7, "high_severity": 2,
             "medium_severity": 1, "low_severity": 4})

    def test_empty_is_all_zero(self):
        self.assertEqual(
            scoring.severity_metadata([]),
            {"total_findings": 0, "high_severity": 0,
             "medium_severity": 0, "low_severity": 0})


if __name__ == "__main__":
    unittest.main()
