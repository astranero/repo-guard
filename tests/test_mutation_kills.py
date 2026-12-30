#!/usr/bin/env python3
"""Tests written against specific surviving mutants.

Each test names the mutation it kills. That traceability matters: a test written
"for coverage" often executes a line without constraining it, which is exactly
how a suite reaches high coverage and low mutation score. Every assertion here
states an exact value, because the mutants that survive longest are the ones
that only shift a number.

Run `python3 validation/mutation_test.py --seed <n>` to regenerate the survivor
list this file is aimed at.
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import dep_graph  # noqa: E402
import drift_detector as dd  # noqa: E402
import sca  # noqa: E402
import security_bridge  # noqa: E402
import slop_detector as sd  # noqa: E402
import taste_extractor as te  # noqa: E402
import ts_engine as ts  # noqa: E402

NESTED = """def outer(a, b):
    if a:
        for i in range(b):
            if i:
                return i
    return 0
"""


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


class TestFunctionMetricArithmetic(unittest.TestCase):
    """Kills ts_engine.py:445 [add->sub] and :419 [add->sub].

    Both mutants only shift a number, so any assertion of the form
    "length > 0" survives them. The exact values are asserted instead.
    """

    def test_length_spans_first_to_last_line_inclusive(self):
        m = ts.function_metrics(NESTED, "python")[0]
        self.assertEqual(m["length"], 6)      # lines 1..6 inclusive — not 4

    def test_nesting_depth_increments_per_block(self):
        m = ts.function_metrics(NESTED, "python")[0]
        self.assertEqual(m["depth"], 4)       # def → if → for → if

    def test_flat_function_has_minimal_depth(self):
        m = ts.function_metrics("def f():\n    return 1\n", "python")[0]
        self.assertEqual(m["depth"], 1)
        self.assertEqual(m["length"], 2)

    def test_all_metrics_together(self):
        m = ts.function_metrics(NESTED, "python")[0]
        self.assertEqual(
            {k: m[k] for k in ("name", "line", "length", "params", "complexity", "depth")},
            {"name": "outer", "line": 1, "length": 6, "params": 2,
             "complexity": 4, "depth": 4})


class TestShingleConstruction(unittest.TestCase):
    """Kills ts_engine.py:272 [or->and].

    `frozenset(5-grams) or frozenset(1-grams)` degrades to single tokens under
    `and`, which silently destroys Type-3 similarity: any two functions sharing
    a vocabulary would look alike regardless of structure.
    """

    def test_shingles_are_five_token_windows(self):
        sig = ts.function_signatures(NESTED, "python", min_lines=1, min_tokens=1)[0]
        self.assertTrue(sig["shingles"])
        self.assertEqual({len(s) for s in sig["shingles"]}, {5})

    def test_short_function_falls_back_to_single_tokens(self):
        """Fewer than 5 leaves yields no 5-gram, so the fallback must engage."""
        sig = ts.function_signatures("def f():\n    pass\n", "python",
                                     min_lines=1, min_tokens=1)[0]
        self.assertTrue(sig["shingles"], "fallback must not produce an empty set")
        self.assertEqual({len(s) for s in sig["shingles"]}, {1})

    def test_reordered_tokens_are_not_identical_under_five_grams(self):
        a = ts.function_signatures("def f(x):\n    y = x + 1\n    z = y * 2\n    return z\n",
                                   "python", min_lines=1, min_tokens=1)[0]
        b = ts.function_signatures("def f(x):\n    z = x * 2\n    y = z + 1\n    return y\n",
                                   "python", min_lines=1, min_tokens=1)[0]
        self.assertLess(ts.jaccard(a["shingles"], b["shingles"]), 1.0)


class TestTarjanStackState(unittest.TestCase):
    """Kills dep_graph.py:278 [False->True].

    Leaving a node marked on-stack after popping it corrupts every later
    component, so a second independent cycle is mis-detected. One cycle in the
    fixture would not expose it — two are required.
    """

    def test_two_independent_cycles_are_both_found(self):
        root = mkproj({"a.py": "import b\n", "b.py": "import a\n",
                       "c.py": "import d\n", "d.py": "import c\n",
                       "e.py": "X = 1\n"})
        edges, _ = dep_graph.build_graph(root)
        self.assertEqual(dep_graph.find_cycles(edges),
                         [["a.py", "b.py"], ["c.py", "d.py"]])

    def test_second_cycle_survives_an_edge_into_a_finished_component(self):
        """The case that actually exercises the on-stack flag.

        Two DISJOINT cycles do not distinguish it — the flag is only read when a
        node points at one already visited. Here `d` also imports `a`, which is
        finished; if `a` were still marked on-stack the c/d component would be
        folded away and reported as no cycle at all.
        """
        edges = {"a": {"b"}, "b": {"a"}, "c": {"d"}, "d": {"c", "a"}}
        self.assertEqual(dep_graph.find_cycles(edges), [["a", "b"], ["c", "d"]])

    def test_acyclic_graph_yields_no_components(self):
        root = mkproj({"a.py": "import b\n", "b.py": "import c\n", "c.py": "X = 1\n"})
        edges, _ = dep_graph.build_graph(root)
        self.assertEqual(dep_graph.find_cycles(edges), [])

    def test_self_import_counts_as_a_cycle(self):
        edges = {"a.py": {"a.py"}}
        self.assertEqual(dep_graph.find_cycles(edges), [["a.py"]])


class TestDriftLineNumbers(unittest.TestCase):
    """Kills drift_detector.py:209 [or->and] and :275 [add->sub].

    A finding that points at the wrong line is worse than no finding — the
    reader stops trusting the tool. Both mutants leave the finding intact and
    only corrupt its location, so only an exact line assertion catches them.
    """

    def test_naming_drift_points_at_the_first_offender(self):
        # snake_case first, camelCase offenders start at line 13.
        src = "".join(f"def snake_{i}():\n    return {i}\n\n" for i in range(6))
        first_camel_line = src.count("\n") + 1
        src += "".join(f"def camelFn{i}():\n    return {i}\n\n" for i in range(4))
        root = mkproj({"m.py": src})
        rep = dd.DriftDetector(root).analyze_files([root / "m.py"])
        found = [f for f in rep.findings if f.category == "naming_drift"]
        self.assertTrue(found)
        self.assertEqual(found[0].line, first_camel_line)

    def test_architecture_violation_points_at_the_import_line(self):
        src = ('"""Route module."""\n'
               "import os\n"
               "import sys\n"
               "from sqlalchemy import create_engine\n")
        root = mkproj({"api/routes.py": src})
        rep = dd.DriftDetector(root).analyze_files([root / "api/routes.py"])
        found = [f for f in rep.findings if f.category == "architecture_violation"]
        self.assertTrue(found)
        self.assertEqual(found[0].line, 4)


class TestSlopLineLengthBoundary(unittest.TestCase):
    """Kills slop_detector.py:721 [gt->ge].

    An earlier test used a file whose long-line RATIO stayed below 0.15, so the
    outer guard short-circuited and the boundary was never reached. The ratio
    must clear 0.15 for the comparison under test to matter.
    """

    def _run(self, text):
        root = mkproj({"a.js": text})
        return sd.UniversalSlopDetector(root).analyze_files([root / "a.js"]).findings

    def test_exactly_one_hundred_twenty_chars_is_within_the_limit(self):
        # 1 of 4 lines = 0.25 ratio, well over the 0.15 gate, so only the
        # per-line comparison decides the outcome.
        text = "var a = 1;\nvar b = 2;\nvar c = 3;\n" + "x" * 120 + "\n"
        self.assertEqual([f for f in self._run(text) if "120 chars" in f.message], [])

    def test_one_hundred_twenty_one_chars_exceeds_the_limit(self):
        text = "var a = 1;\nvar b = 2;\nvar c = 3;\n" + "x" * 121 + "\n"
        found = [f for f in self._run(text) if "120 chars" in f.message]
        self.assertEqual(len(found), 1)
        self.assertIn("1 lines exceed 120 chars", found[0].message)


class TestSlopCliThresholdBoundary(unittest.TestCase):
    """Kills slop_detector.py:988 [ge->gt].

    A score exactly equal to the threshold must PASS. Every fixture that scores
    strictly above or below leaves this mutant alive.
    """

    def _summary(self, threshold):
        root = mkproj({"a.py": '"""Doc."""\n\n\ndef f():\n    """D."""\n    return 1\n'})
        proc = subprocess.run(
            [sys.executable, str(SRC / "slop_detector.py"), str(root),
             "--annotations", "--threshold", str(threshold)],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.stdout

    def test_score_equal_to_threshold_passes(self):
        out = self._summary(100.0)
        self.assertIn("Score: 100.0/100", out)
        self.assertIn("✅ PASS", out)

    def test_score_below_threshold_fails(self):
        self.assertIn("❌ FAIL", self._summary(100.1))


class TestScaEmptyDependencies(unittest.TestCase):
    """Kills sca.py:180 [drop-not].

    Inverting the guard makes the scanner return before querying anything, so a
    project WITH dependencies silently reports zero vulnerabilities — a
    fail-open path. Asserting on the empty case alone would not catch it.
    """

    def test_no_manifests_reports_zero_dependencies(self):
        out = sca.scan(mkproj({"a.py": "x = 1\n"}))
        self.assertEqual(out["dependencies"], 0)
        self.assertEqual(out["manifests"], [])
        self.assertIsNone(out["error"])

    def test_dependencies_are_parsed_and_queried(self):
        """With deps present the scanner must go past the early return.

        `query_osv` is replaced so the test is deterministic and offline; the
        point is that it is REACHED, which the mutant prevents.
        """
        root = mkproj({"requirements.txt": "requests==2.32.3\njinja2==3.1.4\n"})
        calls = []
        original = sca.query_osv
        sca.query_osv = lambda deps: (calls.append(list(deps)), ([], None))[1]
        try:
            out = sca.scan(root)
        finally:
            sca.query_osv = original
        self.assertEqual(len(calls), 1, "query_osv must be reached when deps exist")
        self.assertEqual(out["dependencies"], 2)


class TestSecurityScanPathDefault(unittest.TestCase):
    """Kills security_bridge.py:190 [or->and].

    `paths or [root]` becomes `paths and [root]`, which passes None and makes
    the scan silently fall back to the process CWD instead of the project root —
    the tool would report clean because it scanned the wrong directory.
    """

    def test_omitted_paths_default_to_the_project_root(self):
        root = mkproj({"a.py": "x = 1\n"})
        seen = {}
        original = security_bridge.run_semgrep

        def capture(paths, **kw):
            seen["paths"] = paths
            return []

        security_bridge.run_semgrep = capture
        try:
            security_bridge.scan(root, use_baseline=False)
        finally:
            security_bridge.run_semgrep = original
        self.assertEqual(seen["paths"], [root])

    def test_explicit_paths_are_passed_through(self):
        root = mkproj({"a.py": "x = 1\n"})
        seen = {}
        original = security_bridge.run_semgrep
        security_bridge.run_semgrep = lambda paths, **kw: (seen.update(paths=paths), [])[1]
        try:
            security_bridge.scan(root, paths=[root / "a.py"], use_baseline=False)
        finally:
            security_bridge.run_semgrep = original
        self.assertEqual(seen["paths"], [root / "a.py"])


class TestTasteHardDependency(unittest.TestCase):
    """Kills taste_extractor.py:33 [True->False].

    libcst is a hard requirement — an earlier version degraded silently when it
    was missing, producing empty profiles that looked like clean codebases.
    """

    def test_libcst_is_present_and_flagged(self):
        self.assertTrue(te.HAS_LIBCST)

    def test_extraction_actually_produces_conventions(self):
        root = mkproj({"m.py": "".join(
            f"def snake_fn_{i}():\n    return {i}\n\n" for i in range(10))})
        prof = te.PythonConventionExtractor(root).extract()
        self.assertNotIn("error", prof.metadata)
        self.assertTrue(any(c.category == "naming" for c in prof.conventions))


class TestTasteStructureGuard(unittest.TestCase):
    """Kills taste_extractor.py:422 [gt->ge].

    `total_funcs >= 0` is always true, so a class-only module divides by zero.
    """

    def test_module_with_classes_but_no_functions_does_not_divide_by_zero(self):
        ex = te.PythonConventionExtractor(pathlib.Path("/nonexistent"))
        from collections import Counter, defaultdict
        stats = defaultdict(Counter)
        stats["structure"] = Counter({"classes": 3, "functions": 0})
        ex._stats = stats
        ex._compute_conventions()      # must not raise ZeroDivisionError
        self.assertEqual([c for c in ex.conventions if "functional style" in c.pattern], [])

    def test_module_with_functions_but_no_classes_is_also_safe(self):
        ex = te.PythonConventionExtractor(pathlib.Path("/nonexistent"))
        from collections import Counter, defaultdict
        stats = defaultdict(Counter)
        stats["structure"] = Counter({"classes": 0, "functions": 5})
        ex._stats = stats
        ex._compute_conventions()
        self.assertEqual([c for c in ex.conventions if "functional style" in c.pattern], [])


class TestTasteFeedbackWeighting(unittest.TestCase):
    """Kills taste_extractor.py:898 [add->sub] and :900 [add->sub].

    An ACCEPT cannot distinguish either mutant — accepts and rejects are
    symmetric until one of them is negated. A REJECT does: negating it drives
    the weighted total below the 0.5 activation floor, so the mutant silently
    stops applying feedback at all while still reporting success.
    """

    SRC_FIXTURE = "".join(f"def snake_{c}():\n    return 1\n\n" for c in "abcde")

    def _confidences(self, feedback=None):
        root = mkproj({"m.py": self.SRC_FIXTURE})
        cmd = [sys.executable, str(SRC / "taste_extractor.py"), str(root),
               "--format", "json"]
        if feedback:
            cmd += ["--feedback", feedback]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        profile = json.loads(proc.stdout)
        return {c["category"]: c["confidence"] for c in profile["conventions"]}

    def test_reject_lowers_confidence_by_the_weighted_formula(self):
        self.assertEqual(self._confidences()["naming"], 1.0)
        after = self._confidences("reject naming:Use snake_case for function names")
        # conf*0.7 + 0.3*accept_ratio, with accept_ratio 0 → 1.0*0.7 = 0.7
        self.assertEqual(after["naming"], 0.7)

    def test_feedback_does_not_bleed_into_other_conventions(self):
        """Matching on the raw argument re-scored every convention at once."""
        before = self._confidences()
        after = self._confidences("reject naming:Use snake_case for function names")
        self.assertEqual(after["documentation"], before["documentation"])


class TestSlopBaselineDiscovery(unittest.TestCase):
    """Kills slop_detector.py:876 [drop-not].

    Inverting the guard skips auto-discovery, so a project with a committed
    taste profile is silently analysed against defaults instead.
    """

    def test_taste_profile_is_discovered_without_an_explicit_flag(self):
        root = mkproj({
            "m.py": "def snake_a():\n    return 1\n",
            ".ai/taste.md": ("# Taste\n\n## naming\n"
                             "- Use snake_case for function names (confidence: 1.00)\n"),
        })
        proc = subprocess.run(
            [sys.executable, str(SRC / "slop_detector.py"), str(root), "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Loaded taste profile from .ai/taste.md", proc.stderr)

    def test_absent_profile_is_not_reported_as_loaded(self):
        root = mkproj({"m.py": "def snake_a():\n    return 1\n"})
        proc = subprocess.run(
            [sys.executable, str(SRC / "slop_detector.py"), str(root), "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertNotIn("Loaded taste profile", proc.stderr)


class TestTasteOutputDirectories(unittest.TestCase):
    """Kills taste_extractor.py:958 [True->False].

    `mkdir(parents=True)` matters only when the output path is nested more than
    one level below an existing directory — the common `.ai/rules/` case.
    """

    def test_writes_into_a_nested_output_directory(self):
        """`conventions` lands at .ai/rules/conventions.md — two levels deep."""
        root = mkproj({"m.py": "".join(
            f"def snake_fn_{i}():\n    return {i}\n\n" for i in range(6))})
        proc = subprocess.run(
            [sys.executable, str(SRC / "taste_extractor.py"), str(root),
             "--format", "conventions"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        written = list(root.rglob("conventions.md"))
        self.assertEqual(len(written), 1, f"stdout={proc.stdout} stderr={proc.stderr}")
        self.assertTrue(written[0].read_text().strip())


if __name__ == "__main__":
    unittest.main()


class TestNoqaSuppression(unittest.TestCase):
    """An availability probe (`try: import coverage  # noqa: F401`) is deliberate.

    Our detector correctly found five unused imports that pylint missed, but one
    of them carried an explicit `# noqa: F401`. Flagging an import the author
    already annotated is a false positive — and false positives are what train
    people to ignore the tool.
    """

    def _unused(self, source):
        out = []
        sd.python_hygiene_checks(source, "m.py", out)
        return [f.message for f in out if f.message.startswith("Unused import")]

    def test_plain_unused_import_is_still_reported(self):
        self.assertEqual(self._unused("import os\n\nx = 1\n"),
                         ["Unused import 'os'"])

    def test_noqa_f401_suppresses_the_finding(self):
        self.assertEqual(self._unused("import os  # noqa: F401\n\nx = 1\n"), [])

    def test_bare_noqa_suppresses_everything(self):
        self.assertEqual(self._unused("import os  # noqa\n\nx = 1\n"), [])

    def test_noqa_for_an_unrelated_code_does_not_suppress(self):
        self.assertEqual(self._unused("import os  # noqa: E501\n\nx = 1\n"),
                         ["Unused import 'os'"])

    def test_code_list_containing_f401_suppresses(self):
        self.assertEqual(self._unused("import os  # noqa: E501,F401\n\nx = 1\n"), [])

    def test_helper_matches_codes_case_insensitively(self):
        self.assertTrue(sd._noqa_suppresses("import x  # NOQA: f401", "F401"))
        self.assertFalse(sd._noqa_suppresses("import x", "F401"))
