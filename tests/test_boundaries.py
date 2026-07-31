#!/usr/bin/env python3
"""Boundary tests written to KILL specific surviving mutants.

Each test here targets a line that mutation testing (validation/mutation_test.py)
proved was unconstrained: the suite passed with the logic deliberately broken.
Boundary conditions are what kill comparison-operator mutants — asserting
behaviour exactly AT a threshold pins `>` vs `>=` in a way that a mid-range case
never can.

Format: each test names the mutant it kills, so the link stays auditable.
"""
import json
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import baseline as bl  # noqa: E402
import drift_detector as dd  # noqa: E402
import metrics as M  # noqa: E402
import slop_detector as sd  # noqa: E402
import structure_detector as st  # noqa: E402
import ts_engine as te  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class TestScoreBoundaries(unittest.TestCase):
    """Kills: drift `if num_files == 0` (eq->ne), slop severity weights."""

    def test_zero_files_scores_exactly_100(self):
        root = mkproj({})
        rep = dd.DriftDetector(root).analyze_files([])
        self.assertEqual(rep.score, 100.0)
        self.assertEqual(rep.files_analyzed, [])

    def test_one_file_no_findings_scores_exactly_100(self):
        root = mkproj({"a.py": "def f():\n    return 1\n"})
        rep = dd.DriftDetector(root).analyze_files([root / "a.py"])
        self.assertEqual(rep.score, 100.0)

    def test_low_severity_weight_is_one_point(self):
        """Kills: slop `raw_deductions += 1` (add->sub) — a negative deduction
        would push the score ABOVE 100."""
        rep = sd.SlopReport(project_name="p")
        rep.files_analyzed = ["a.py"]
        rep.findings = [sd.SlopFinding("low", "style", "m", "a.py")]
        sd._rescore(rep)
        self.assertLess(rep.score, 100.0)
        self.assertGreater(rep.score, 0.0)

    def test_severity_weights_are_ordered(self):
        """A high finding must cost strictly more than a low one."""
        def score_for(sev):
            rep = sd.SlopReport(project_name="p")
            rep.files_analyzed = ["a.py"]
            rep.findings = [sd.SlopFinding(sev, "style", "m", "a.py")]
            sd._rescore(rep)
            return rep.score
        self.assertLess(score_for("high"), score_for("medium"))
        self.assertLess(score_for("medium"), score_for("low"))


class TestFanoutBoundary(unittest.TestCase):
    """Kills: drift `if len(deps) > max_fanout` (gt->ge)."""

    def _fanout(self, n_deps, max_fanout):
        files = {f"m{i}.py": "def f(): pass\n" for i in range(n_deps)}
        files["hub.py"] = "".join(f"import m{i}\n" for i in range(n_deps))
        files[".ai/config.json"] = json.dumps({"architecture": {"max_fanout": max_fanout}})
        root = mkproj(files)
        targets = [root / n for n in files if n != ".ai/config.json"]
        rep = dd.DriftDetector(root).analyze_files(targets)
        return [f for f in rep.findings if f.category == "coupling"]

    def test_exactly_at_threshold_is_allowed(self):
        self.assertEqual(self._fanout(5, 5), [])

    def test_one_over_threshold_is_flagged(self):
        self.assertEqual(len(self._fanout(6, 5)), 1)


class TestAssertionDensityBoundary(unittest.TestCase):
    """Kills: structure `if test_funcs > 0` (gt->ge) and the density comparison."""

    def test_exactly_at_min_density_passes(self):
        # 2 test functions, 2 assertions → density exactly 1.0 → must NOT flag.
        root = mkproj({
            "a.py": "def f():\n    return 1\n",
            "test_a.py": "def test_one():\n    assert True\ndef test_two():\n    assert True\n",
        })
        findings = st.analyze_structure(root)
        self.assertEqual([f for f in findings if "Weak tests" in f.message], [])

    def test_just_below_min_density_flags(self):
        # 2 test functions, 1 assertion → 0.5 → must flag.
        root = mkproj({
            "a.py": "def f():\n    return 1\n",
            "test_a.py": "def test_one():\n    assert True\ndef test_two():\n    pass\n",
        })
        findings = st.analyze_structure(root)
        self.assertTrue([f for f in findings if "Weak tests" in f.message])

    def test_no_test_functions_does_not_divide_by_zero(self):
        root = mkproj({"a.py": "def f():\n    return 1\n",
                       "test_a.py": "# no test functions here\nassert True\n"})
        st.analyze_structure(root)   # must not raise


class TestStructureScoreCap(unittest.TestCase):
    """Kills: structure `deduction += min(20.0, share * 40.0)` (add->sub)."""

    def test_god_file_deduction_is_capped_at_20_points(self):
        big = "\n".join(f"x{i} = {i}" for i in range(700))
        # Include a real test file so the §2.5 testing findings do not also
        # deduct — this isolates the god-file cap.
        root = mkproj({"AGENTS.md": "# a\n", "README.md": "# r\n",
                       "big1.py": big, "big2.py": big,
                       "test_big.py": "def test_a():\n    assert True\n"})
        (root / ".ai").mkdir(exist_ok=True)
        (root / "CLAUDE.md").symlink_to("AGENTS.md")
        findings = st.analyze_structure(root)
        self.assertEqual([f for f in findings if "Large file" not in f.message], [],
                         "fixture should only produce god-file findings")
        score = st.score(findings, num_files=2)
        self.assertLess(score, 100.0)         # a deduction happened
        self.assertGreaterEqual(score, 80.0)  # capped at 20 points, never more

    def test_no_findings_scores_exactly_100(self):
        self.assertEqual(st.score([], num_files=5), 100.0)


class TestBaselineGrouping(unittest.TestCase):
    """Kills: baseline `if key not in grouped` style membership inversions."""

    def test_duplicate_fingerprints_collapse(self):
        f = {"category": "c", "file": "a.py", "message": "m"}
        root = mkproj({})
        bl.write(root, [f, dict(f), dict(f)])
        self.assertEqual(len(bl.load(root)), 1)

    def test_distinct_findings_do_not_collapse(self):
        root = mkproj({})
        bl.write(root, [{"category": "c", "file": "a.py", "message": "m1"},
                        {"category": "c", "file": "a.py", "message": "m2"}])
        self.assertEqual(len(bl.load(root)), 2)


class TestAliasedImports(unittest.TestCase):
    """Kills: slop `imported[a.asname or a.name]` (or->and)."""

    def test_aliased_unused_import_reported_under_alias(self):
        found = []
        sd.python_hygiene_checks("import os as operating_system\nx = 1\n", "m.py", found)
        msgs = [f.message for f in found]
        self.assertTrue(any("operating_system" in m for m in msgs),
                        f"expected alias name in {msgs}")

    def test_aliased_used_import_not_reported(self):
        found = []
        sd.python_hygiene_checks("import os as o\nprint(o.sep)\n", "m.py", found)
        self.assertEqual([f for f in found if "Unused import" in f.message], [])


class TestComplexityBoundary(unittest.TestCase):
    """Kills comparison mutants in check_function_metrics thresholds."""

    def _flags(self, src, cfg):
        out = []
        sd.check_function_metrics(src, "python", "m.py", out, cfg)
        return [f.message for f in out]

    def test_exactly_at_param_limit_allowed(self):
        cfg = {"complexity": {"max_params": 3}}
        self.assertEqual(self._flags("def f(a, b, c):\n    return a\n", cfg), [])

    def test_one_over_param_limit_flagged(self):
        cfg = {"complexity": {"max_params": 3}}
        self.assertTrue(self._flags("def f(a, b, c, d):\n    return a\n", cfg))

    def test_comprehension_counts_toward_complexity(self):
        """Regression from differential testing vs radon: comprehension `for`/`if`
        clauses are branches. Omitting them under-reported complexity as 1."""
        src = "def f(xs, ex):\n    return [x for x in xs if not any(p in ex for p in x)]\n"
        cx = te.function_metrics(src, "python")[0]["complexity"]
        self.assertGreaterEqual(cx, 4)


class TestMetricsBoundary(unittest.TestCase):
    """Kills: metrics `if worst is None or m['mi'] < worst[1]` (lt->le)."""

    def test_worst_file_is_the_lowest_mi(self):
        good = '"""D."""\n\n\ndef a(x: int) -> int:\n    """D."""\n    return x\n'
        bad = "def b(x):\n" + "".join(
            f"    if x == {i}:\n        return {i}\n" for i in range(30))
        root = mkproj({"good.py": good, "bad.py": bad})
        agg = M.project_metrics(root)
        self.assertEqual(agg["worst_file"], "bad.py")
        self.assertLess(agg["worst_file_mi"],
                        M.file_metrics(good, "python")["mi"])

    def test_single_file_is_its_own_worst(self):
        root = mkproj({"only.py": "def f():\n    return 1\n"})
        self.assertEqual(M.project_metrics(root)["worst_file"], "only.py")


# NOTE: reflect-output truncation is covered by tests/test_survivors.py
# (TestReflectOutput), which drives the real `--reflect` code path.
#
# An earlier version of that coverage lived here and was HOLLOW: it rebuilt the
# grouping/truncation expression inline and asserted against its own copy, so it
# passed regardless of what drift_detector actually did. Mutation testing exposed
# it — the corresponding mutant survived. Kept as a note because "the test
# re-implements the code it is testing" is an easy trap to fall back into.


if __name__ == "__main__":
    unittest.main()
