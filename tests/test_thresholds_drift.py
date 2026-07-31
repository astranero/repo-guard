#!/usr/bin/env python3
"""Systematic boundary coverage for drift_detector (15.0% of all mutation sites).

Same method as test_thresholds_slop: every threshold gets at / below / above,
and assertions state exact expected outcomes. Relative assertions ("more than
zero findings") survive most mutations and are therefore avoided.
"""
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import drift_detector as dd  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


def run(files: dict, cfg=None):
    root = mkproj(files)
    det = dd.DriftDetector(root)
    if cfg:
        det.cfg.update(cfg)
    paths = [root / rel for rel in files if not rel.startswith(".")]
    return det.analyze_files(paths)


def cats(rep):
    return sorted({f.category for f in rep.findings})


def msgs(rep, category):
    return [f.message for f in rep.findings if f.category == category]


class TestPatternFragmentation(unittest.TestCase):
    """`len(locs) > 2` per keyword, then `len(styles_present) >= 3` keywords."""

    @staticmethod
    def _src(per_keyword, n_keywords):
        kws = ["error", "exception", "panic", "unwrap", "throw"]
        out = []
        for kw in kws[:n_keywords]:
            out += [f"# handle {kw} case {i}" for i in range(per_keyword)]
        return "\n".join(out) + "\n"

    def test_occurrences_per_keyword_triple(self):
        # A keyword only counts as a "style present" at >2 occurrences.
        for per, expected in [(2, False), (3, True), (4, True)]:
            rep = run({"m.py": self._src(per, 3)})
            got = "pattern_fragmentation" in cats(rep)
            self.assertEqual(got, expected, f"{per} occurrences per keyword")

    def test_distinct_style_count_triple(self):
        for n, expected in [(2, False), (3, True), (4, True)]:
            rep = run({"m.py": self._src(3, n)})
            got = "pattern_fragmentation" in cats(rep)
            self.assertEqual(got, expected, f"{n} distinct styles")

    def test_reports_earliest_line_not_the_last(self):
        rep = run({"m.py": self._src(3, 3)})
        finding = [f for f in rep.findings
                   if f.category == "pattern_fragmentation"][0]
        self.assertEqual(finding.line, 1)


class TestNamingDriftThresholds(unittest.TestCase):
    """`total >= 5` population gate, then `ratio > 0.30` per offending style."""

    @staticmethod
    def _py(n_snake, n_camel):
        parts = [f"def snake_fn_{i}():\n    return {i}\n" for i in range(n_snake)]
        parts += [f"def camelFn{i}():\n    return {i}\n" for i in range(n_camel)]
        return "\n".join(parts)

    def test_population_gate_triple(self):
        # 4 functions is below the gate even when every one deviates.
        for n_camel, n_snake, expected in [(4, 0, False), (5, 0, True), (6, 0, True)]:
            rep = run({"m.py": self._py(n_snake, n_camel)})
            self.assertEqual("naming_drift" in cats(rep), expected,
                             f"{n_camel} camel + {n_snake} snake")

    def test_offender_ratio_triple(self):
        # Python's canonical style is snake_case; camelCase are the offenders.
        cases = [
            (7, 3, True),    # 3/10 = 0.30 exactly — NOT > 0.30 → clean
            (6, 4, True),    # 0.40 → flagged
            (9, 1, True),    # 0.10 → clean
        ]
        expectations = {10: None}
        del expectations
        results = {}
        for n_snake, n_camel, _ in cases:
            rep = run({"m.py": self._py(n_snake, n_camel)})
            results[(n_snake, n_camel)] = "naming_drift" in cats(rep)
        self.assertFalse(results[(7, 3)], "ratio of exactly 0.30 is not over the limit")
        self.assertTrue(results[(6, 4)], "ratio 0.40 must be flagged")
        self.assertFalse(results[(9, 1)], "ratio 0.10 is within tolerance")

    def test_test_files_are_exempt(self):
        """unittest camelCase alongside pytest snake_case is normal, not drift."""
        src = self._py(3, 5)
        self.assertIn("naming_drift", cats(run({"m.py": src})))
        self.assertNotIn("naming_drift", cats(run({"test_m.py": src})))

    def test_message_states_the_canonical_style(self):
        rep = run({"m.py": self._py(6, 4)})
        self.assertIn("convention is snake_case", msgs(rep, "naming_drift")[0])


class TestImportRatioThresholds(unittest.TestCase):
    """`len(import_patterns) > 20 and len(lines) < 200` then `ratio > 0.3`."""

    @staticmethod
    def _src(n_imports, n_code):
        return ("".join(f"import mod{i}\n" for i in range(n_imports))
                + "".join(f"x{i} = {i}\n" for i in range(n_code)))

    def test_import_count_gate_triple(self):
        for n, expected in [(20, False), (21, True), (25, True)]:
            rep = run({"m.py": self._src(n, 10)})
            self.assertEqual("import_ratio" in cats(rep), expected, f"{n} imports")

    def test_file_length_gate_triple(self):
        # Hold the ratio well above 0.3 (70 imports) and vary only the length,
        # so the assertion isolates `len(lines) < 200`.
        for code, total, expected in [(128, 198, True), (129, 199, True),
                                      (130, 200, False)]:
            rep = run({"m.py": self._src(70, code)})
            self.assertEqual("import_ratio" in cats(rep), expected,
                             f"{total} lines")

    def test_ratio_gate(self):
        # 21 imports in 70 lines = 0.30 exactly → not over the limit.
        self.assertNotIn("import_ratio", cats(run({"m.py": self._src(21, 49)})))
        # 21 imports in 60 lines = 0.35 → flagged.
        self.assertIn("import_ratio", cats(run({"m.py": self._src(21, 39)})))

    def test_duplicate_imports_count_once(self):
        """`import_patterns` is a set — repetition must not inflate the count."""
        src = "import same\n" * 30 + "x = 1\n"
        self.assertNotIn("import_ratio", cats(run({"m.py": src})))


class TestCouplingThreshold(unittest.TestCase):
    """`len(deps) > max_fanout` (default 12)."""

    @staticmethod
    def _proj(n_deps):
        files = {f"dep{i}.py": f"VALUE = {i}\n" for i in range(n_deps)}
        files["hub.py"] = "".join(f"import dep{i}\n" for i in range(n_deps))
        return files

    def test_fanout_triple_at_default(self):
        for n, expected in [(11, False), (12, False), (13, True)]:
            rep = run(self._proj(n))
            self.assertEqual("coupling" in cats(rep), expected, f"fan-out {n}")

    def test_configured_fanout_is_honoured(self):
        rep = run(self._proj(5), cfg={"architecture": {"max_fanout": 4}})
        self.assertIn("coupling", cats(rep))
        self.assertIn("imports 5 internal", msgs(rep, "coupling")[0])

    def test_message_quotes_the_configured_limit(self):
        rep = run(self._proj(13))
        self.assertIn("(> 12)", msgs(rep, "coupling")[0])


class TestCycleDetection(unittest.TestCase):
    def test_two_module_cycle_is_reported_as_high(self):
        rep = run({"a.py": "import b\n", "b.py": "import a\n"})
        found = [f for f in rep.findings if f.category == "circular_dependency"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "high")
        self.assertIn("across 2 modules", found[0].message)

    def test_acyclic_imports_are_clean(self):
        rep = run({"a.py": "import b\n", "b.py": "X = 1\n"})
        self.assertNotIn("circular_dependency", cats(rep))

    def test_long_cycle_truncates_the_display_at_four(self):
        # 5-module cycle: message shows the first four then an ellipsis.
        files = {f"m{i}.py": f"import m{(i + 1) % 5}\n" for i in range(5)}
        rep = run(files)
        msg = msgs(rep, "circular_dependency")[0]
        self.assertIn("across 5 modules", msg)
        self.assertIn("→ …", msg)
        self.assertEqual(msg.count(" → "), 4)   # 4 separators = 4 names + ellipsis

    def test_exactly_four_module_cycle_has_no_ellipsis(self):
        files = {f"m{i}.py": f"import m{(i + 1) % 4}\n" for i in range(4)}
        rep = run(files)
        self.assertNotIn("→ …", msgs(rep, "circular_dependency")[0])

    def test_detection_can_be_disabled(self):
        rep = run({"a.py": "import b\n", "b.py": "import a\n"},
                  cfg={"architecture": {"detect_cycles": False}})
        self.assertNotIn("circular_dependency", cats(rep))


class TestCloneSeverityThresholds(unittest.TestCase):
    """`sev = "medium" if n > 2 else "low"` for identical clones."""

    @staticmethod
    def _copies(n):
        body = ("    total = 0\n    for i in range(10):\n"
                "        total += i * 2\n    return total\n")
        return {f"m{i}.py": f"def compute():\n{body}" for i in range(n)}

    def test_two_copies_are_low_three_are_medium(self):
        rep = run(self._copies(2))
        dup = [f for f in rep.findings if f.category == "duplicate_code"]
        self.assertTrue(dup)
        self.assertEqual(dup[0].severity, "low")

        rep = run(self._copies(3))
        dup = [f for f in rep.findings if f.category == "duplicate_code"]
        self.assertEqual(dup[0].severity, "medium")

    def test_single_definition_is_not_a_clone(self):
        self.assertNotIn("duplicate_code", cats(run(self._copies(1))))

    def test_message_reports_the_copy_count(self):
        rep = run(self._copies(3))
        self.assertIn("3 identical copies", msgs(rep, "duplicate_code")[0])


class TestSeverityScoring(unittest.TestCase):
    """Metadata severity counters feed the score; each must count exactly."""

    def test_counts_match_the_findings(self):
        rep = run({"a.py": "import b\n", "b.py": "import a\n"})
        want_high = len([f for f in rep.findings if f.severity == "high"])
        self.assertEqual(rep.metadata["high_severity"], want_high)
        self.assertEqual(rep.metadata["total_findings"], len(rep.findings))

    def test_clean_project_scores_exactly_one_hundred(self):
        rep = run({"a.py": '"""Doc."""\n\n\ndef f():\n    return 1\n'})
        self.assertEqual(rep.score, 100.0)
        self.assertEqual(rep.metadata["total_findings"], 0)

    def test_findings_lower_the_score_below_one_hundred(self):
        rep = run({"a.py": "import b\n", "b.py": "import a\n"})
        self.assertLess(rep.score, 100.0)
        self.assertGreaterEqual(rep.score, 0.0)


class TestAnalyzableExtensions(unittest.TestCase):
    """A single source of truth for extensions — a second hardcoded list once
    caused 147 Ruby files to be skipped while the report said 100/100."""

    def test_ruby_is_analyzed(self):
        rep = run({"app.rb": "def snake_one\n  1\nend\n"})
        self.assertEqual(rep.files_analyzed, ["app.rb"])

    def test_c_headers_are_analyzable(self):
        for ext in (".h", ".hpp", ".hh"):
            self.assertIn(ext, dd.ANALYZABLE_EXTS, ext)

    def test_vendor_dirs_come_from_the_vendoring_module(self):
        import vendoring
        self.assertIs(dd.VENDOR_DIRS, vendoring.VENDOR_DIRS)


if __name__ == "__main__":
    unittest.main()
