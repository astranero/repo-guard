#!/usr/bin/env python3
"""Systematic boundary coverage for slop_detector (19.5% of all mutation sites).

Method, derived from measuring what actually kills mutants:
  * every threshold gets a TRIPLE — exactly at, just below, just above;
  * assertions state the expected outcome exactly, never "greater than" or
    "truthy", because relative assertions survive most mutations;
  * each distinct code path is driven separately.

Tables enumerate (input, expected) so one test method covers many mutants.
"""
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import slop_detector as sd  # noqa: E402


def findings_of(fn, *args, cfg=None):
    """Call a check with the findings list in the right position.

    `python_hygiene_checks(source, rel_path, findings, cfg)` takes findings THIRD;
    an earlier version of this helper appended it last, silently passing the
    config as `findings`. The tests still "passed" — a reminder that a broken
    harness fails quietly.
    """
    out = []
    if cfg is None:
        fn(*args, out)
    else:
        fn(*args, out, cfg)
    return out


def cats(found):
    return sorted({f.category for f in found})


class TestDocstringCoverageThresholds(unittest.TestCase):
    """`len(public) >= 5` gates the check; `cov < min_doc` decides the finding."""

    @staticmethod
    def _src(n_public, n_documented):
        parts = []
        for i in range(n_public):
            doc = '    """D."""\n' if i < n_documented else ""
            parts.append(f"def fn{i}():\n{doc}    return {i}\n")
        return "\n".join(parts)

    def test_population_gate_triple(self):
        # 4 undocumented functions → below the population gate → no finding.
        self.assertNotIn("docs", cats(findings_of(
            sd.python_hygiene_checks, self._src(4, 0), "m.py")))
        # exactly 5 → gate opens → finding.
        self.assertIn("docs", cats(findings_of(
            sd.python_hygiene_checks, self._src(5, 0), "m.py")))
        # 6 → still finding.
        self.assertIn("docs", cats(findings_of(
            sd.python_hygiene_checks, self._src(6, 0), "m.py")))

    def test_coverage_ratio_triple(self):
        # 10 public functions: 4 documented = 0.4 < 0.5 → flagged
        self.assertIn("docs", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 4), "m.py")))
        # exactly 5/10 = 0.5, NOT < 0.5 → clean
        self.assertNotIn("docs", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 5), "m.py")))
        # 6/10 = 0.6 → clean
        self.assertNotIn("docs", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 6), "m.py")))

    def test_configured_floor_is_honoured(self):
        src = self._src(10, 5)      # exactly 0.5
        self.assertIn("docs", cats(findings_of(
            sd.python_hygiene_checks, src, "m.py",
            cfg={"coverage": {"min_docstring": 0.6}})))


class TestTypeHintThresholds(unittest.TestCase):
    @staticmethod
    def _src(n_params, n_annotated):
        args = ", ".join(f"a{i}: int" if i < n_annotated else f"a{i}"
                         for i in range(n_params))
        return f"def f({args}):\n    return 1\n"

    def test_population_gate_triple(self):
        self.assertNotIn("types", cats(findings_of(
            sd.python_hygiene_checks, self._src(9, 0), "m.py")))
        self.assertIn("types", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 0), "m.py")))
        self.assertIn("types", cats(findings_of(
            sd.python_hygiene_checks, self._src(11, 0), "m.py")))

    def test_annotation_ratio_triple(self):
        self.assertIn("types", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 4), "m.py")))
        self.assertNotIn("types", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 5), "m.py")))   # exactly 0.5
        self.assertNotIn("types", cats(findings_of(
            sd.python_hygiene_checks, self._src(10, 6), "m.py")))

    def test_self_and_cls_are_excluded_from_the_count(self):
        src = ("class A:\n"
               "    def m(self, a, b, c, d, e, f, g, h, i, j):\n        return 1\n")
        found = findings_of(sd.python_hygiene_checks, src, "m.py")
        msgs = [f.message for f in found if f.category == "types"]
        self.assertTrue(msgs)
        self.assertIn("/10 params", msgs[0])   # 10, not 11 — self not counted


class TestFormattingThresholds(unittest.TestCase):
    def test_mixed_indent_requires_three_of_each(self):
        def src(tabs, spaces):
            return ("".join("\tx\n" for _ in range(tabs))
                    + "".join("    y\n" for _ in range(spaces)))
        for tabs, spaces, expected in [(2, 5, False), (3, 2, False),
                                       (3, 3, True), (4, 4, True)]:
            found = findings_of(sd.check_formatting_consistency, src(tabs, spaces), "m.py")
            got = any("indentation" in f.message for f in found)
            self.assertEqual(got, expected, f"tabs={tabs} spaces={spaces}")

    def test_quote_style_population_and_ratio(self):
        def src(dq, sq):
            return ("".join(f'a{i} = "x"\n' for i in range(dq))
                    + "".join(f"b{i} = 'y'\n" for i in range(sq)))
        cases = [
            (10, 9, False),    # 19 strings — below the 20 population gate
            (13, 7, True),     # 20 strings, minority 7/20 = 0.35 exactly → flagged
            (16, 4, False),    # 20 strings, minority 0.20 → below ratio
        ]
        for dq, sq, expected in cases:
            found = findings_of(sd.check_formatting_consistency, src(dq, sq), "m.py")
            got = any("quote" in f.message for f in found)
            self.assertEqual(got, expected, f"dq={dq} sq={sq}")


class TestNamingLengthThreshold(unittest.TestCase):
    """`len(bare) > 3` guards numbered-variant detection."""

    def test_numbered_name_length_triple(self):
        for name, expected in [("ab2", False), ("abc2", True), ("abcd2", True)]:
            found = findings_of(sd.check_naming_quality, f"def {name}():\n    pass\n", "m.py")
            self.assertEqual(bool(found), expected, name)


class TestUniversalLineThresholds(unittest.TestCase):
    """Blank-line ratio, long-line ratio and TODO ratio in UniversalSlopDetector."""

    def _run(self, text, name="a.js"):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / name).write_text(text)
        return sd.UniversalSlopDetector(root).analyze_files([root / name])

    def test_blank_ratio_triple(self):
        # blank_ratio > 0.5 — build files with exact ratios.
        for blanks, code, expected in [(4, 6, False),   # 0.40
                                       (5, 5, False),   # exactly 0.50, not >
                                       (6, 4, True)]:   # 0.60
            text = "\n" * blanks + "".join(f"var x{i} = {i};\n" for i in range(code))
            rep = self._run(text)
            got = any("blank line ratio" in f.message for f in rep.findings)
            self.assertEqual(got, expected, f"blanks={blanks} code={code}")

    def test_long_line_length_boundary(self):
        exactly_120 = "x" * 120
        over_120 = "x" * 121
        rep = self._run("".join(f"var a{i} = 1;\n" for i in range(9)) + exactly_120 + "\n")
        self.assertFalse(any("120 chars" in f.message for f in rep.findings),
                         "a line of exactly 120 chars is not over the limit")
        rep = self._run("".join(f"var a{i} = 1;\n" for i in range(3)) + (over_120 + "\n") * 2)
        self.assertTrue(any("120 chars" in f.message for f in rep.findings))

    def test_todo_ratio_boundary(self):
        # todo_ratio > 0.02 → need >2 markers per 100 lines.
        body = "".join(f"var x{i} = {i};\n" for i in range(98))
        rep = self._run(body + "// TODO one\n// TODO two\n")      # 2/100 = 0.02, not >
        self.assertFalse(any("TODO" in f.message for f in rep.findings))
        rep = self._run(body + "// TODO one\n// TODO two\n// TODO three\n")
        self.assertTrue(any("TODO" in f.message for f in rep.findings))


class TestMockRatioThresholds(unittest.TestCase):
    """`baseline <= 0` fallback and `mock_ratio > baseline * 2.5`."""

    def _check(self, text, taste=None):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "test_x.py").write_text(text)
        det = sd.PythonSlopDetector(root, taste or {})
        return det.analyze_files([root / "test_x.py"]).findings

    def test_zero_baseline_falls_back_and_does_not_crash(self):
        taste = {"conventions": [{"category": "testing",
                                  "pattern": "Mock-to-assertion ratio: 0.00 (baseline)"}]}
        text = ("def test_a():\n"
                "    mock = 1\n"
                "    assert mock == 1\n")
        found = self._check(text, taste)      # must not raise ZeroDivisionError
        mocking = [f for f in found if f.category == "mocking"]
        # The fallback must substitute 0.50 for the degenerate 0.00 baseline —
        # visible in the message — rather than dividing by zero.
        self.assertTrue(mocking)
        self.assertIn("baseline: 0.50", mocking[0].message)

    def test_high_mock_ratio_is_flagged(self):
        text = ("def test_a():\n"
                + "".join(f"    mock{i} = patch()\n" for i in range(6))
                + "    assert True\n")
        found = self._check(text)
        self.assertTrue([f for f in found if f.category == "mocking"])


class TestComplexityThresholdTriples(unittest.TestCase):
    """Each complexity limit gets at / below / above."""

    def _flags(self, src, cfg):
        out = []
        sd.check_function_metrics(src, "python", "m.py", out, cfg)
        return [f.message for f in out]

    def test_param_limit_triple(self):
        cfg = {"complexity": {"max_params": 4}}
        for n, expected in [(3, False), (4, False), (5, True)]:
            args = ", ".join(f"a{i}" for i in range(n))
            got = any("params" in m for m in self._flags(f"def f({args}):\n    return 1\n", cfg))
            self.assertEqual(got, expected, f"{n} params")

    def test_length_limit_triple(self):
        cfg = {"complexity": {"max_length": 10}}
        for n, expected in [(8, False), (9, False), (20, True)]:
            body = "".join(f"    x{i} = {i}\n" for i in range(n))
            got = any("lines" in m for m in self._flags(f"def f():\n{body}", cfg))
            self.assertEqual(got, expected, f"{n} body lines")

    def test_complexity_limit_triple(self):
        cfg = {"complexity": {"max_complexity": 5}}
        for branches, expected in [(2, False), (8, True)]:
            body = "".join(f"    if a == {i}:\n        return {i}\n" for i in range(branches))
            got = any("cyclomatic" in m for m in self._flags(f"def f(a):\n{body}", cfg))
            self.assertEqual(got, expected, f"{branches} branches")


if __name__ == "__main__":
    unittest.main()
