#!/usr/bin/env python3
"""Tests for structure_detector and drift clone detection."""
import unittest
import tempfile
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "src"))
import structure_detector as st  # noqa: E402
import drift_detector as dd  # noqa: E402


class TestStructure(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_agents_is_advisory(self):
        """SPEC 2.8: AI-readiness findings are advisory (low), never blockers —
        a well-engineered repo without AGENTS.md is not defective."""
        findings = st.analyze_structure(self.root)
        agents = [f for f in findings if "No AGENTS.md" in f.message]
        self.assertEqual(len(agents), 1)
        self.assertEqual(agents[0].severity, "low")
        # No structure-category finding may be high severity.
        self.assertEqual([f for f in findings if f.category == "structure" and f.severity == "high"], [])

    def test_oversized_agents_flagged(self):
        (self.root / "AGENTS.md").write_text("\n".join(f"line {i}" for i in range(200)))
        findings = st.analyze_structure(self.root)
        self.assertTrue(any("150" in f.message for f in findings))

    def test_clean_structure_scores_high(self):
        (self.root / "AGENTS.md").write_text("# Agents\nshort context\n")
        (self.root / "README.md").write_text("# Project\n")
        (self.root / ".ai").mkdir()
        # symlink CLAUDE.md -> AGENTS.md
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")
        findings = st.analyze_structure(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(st.score(findings), 100.0)

    def test_untested_project_flagged(self):
        (self.root / "a.py").write_text("def f(): return 1\n")
        (self.root / "b.py").write_text("def g(): return 2\n")
        findings = st.analyze_structure(self.root)
        testing = [f for f in findings if f.category == "testing"]
        self.assertTrue(any("untested" in f.message for f in testing))
        self.assertTrue(any(f.severity == "high" for f in testing))

    def test_weak_tests_flagged(self):
        (self.root / "a.py").write_text("def f(): return 1\n")
        # test file with functions but no assertions = coverage theater
        (self.root / "test_a.py").write_text(
            "def test_one():\n    f()\ndef test_two():\n    f()\n")
        findings = st.analyze_structure(self.root)
        self.assertTrue(any("Weak tests" in f.message for f in findings if f.category == "testing"))

    def test_good_tests_not_flagged(self):
        (self.root / "a.py").write_text("def f(): return 1\n")
        (self.root / "test_a.py").write_text(
            "def test_one():\n    assert f() == 1\ndef test_two():\n    assert f() != 2\n")
        testing = [f for f in st.analyze_structure(self.root) if f.category == "testing"]
        self.assertEqual(testing, [])

    def test_big_file_flagged(self):
        (self.root / "AGENTS.md").write_text("x\n")
        (self.root / "README.md").write_text("x\n")
        (self.root / ".ai").mkdir()
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")
        (self.root / "huge.py").write_text("\n".join("x = 1" for _ in range(700)))
        findings = st.analyze_structure(self.root)
        self.assertTrue(any("Large file" in f.message for f in findings))


class TestClones(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_detects_cross_file_clone(self):
        body = (
            "    result = price * (1 - rate)\n"
            "    if tier == 'gold':\n"
            "        result *= 0.9\n"
            "    return round(result, 2)\n"
        )
        (self.root / "a.py").write_text("def calc_a(price, rate, tier):\n" + body)
        (self.root / "b.py").write_text("def calc_b(price, rate, tier):\n" + body)
        det = dd.DriftDetector(self.root)
        report = det.analyze_files([self.root / "a.py", self.root / "b.py"])
        clones = [f for f in report.findings if f.category == "duplicate_code"]
        self.assertEqual(len(clones), 1)
        # The message names every member of the clone group: a group commonly
        # spans DIFFERENT names, and naming only the first read as "N functions
        # called <first>", sending readers after something that doesn't exist.
        self.assertIn("'calc_a'", clones[0].message)
        self.assertIn("'calc_b'", clones[0].message)
        self.assertIn("identical body", clones[0].message)

    def test_no_clone_for_distinct_bodies(self):
        (self.root / "a.py").write_text("def a():\n    return sum(range(10)) + 1\n    # unique body here\n")
        (self.root / "b.py").write_text("def b():\n    return max(range(20)) - 3\n    # totally different\n")
        det = dd.DriftDetector(self.root)
        report = det.analyze_files([self.root / "a.py", self.root / "b.py"])
        self.assertEqual([f for f in report.findings if f.category == "duplicate_code"], [])


if __name__ == "__main__":
    unittest.main()
