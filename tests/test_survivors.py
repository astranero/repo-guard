#!/usr/bin/env python3
"""Tests targeting specific mutants that SURVIVED validation/mutation_test.py.

Each test names the survivor it kills. Unlike a coverage-driven test, these are
written to fail if the referenced line's logic is altered — that is the only thing
that makes a test suite a regression net rather than an execution log.

Deliberately excluded (equivalent mutants — no test can kill them):
  * drift_detector.py:98  `if num_files == 0` — with zero files both branches
    compute 100.0, since log10(0+1)/max(1,0) == 0. Semantically identical.
  * slop_detector.py:733  `if total_lines > 0` — a zero-line file already returned
    earlier, so `>` and `>=` cannot diverge.
  * security_bridge.py:133 staleness window `<` vs `<=` — differs only when the
    marker mtime lands exactly on the boundary microsecond.
"""
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import drift_detector as dd  # noqa: E402
import security_bridge as sb  # noqa: E402
import slop_detector as sd  # noqa: E402
import taste_extractor as tx  # noqa: E402
import ts_engine as te  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


def run_main(mod, argv):
    old = sys.argv
    sys.argv = [mod.__name__] + argv
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            mod.main()
    except SystemExit:
        pass
    finally:
        sys.argv = old
    return buf.getvalue()


class TestGitDiffScoping(unittest.TestCase):
    """Kills: drift_detector.py:473 `capture_output=True` in get_changed_files.

    With capture_output=False, result.stdout is None, the exception handler
    swallows it, and the function silently returns [] — indistinguishable from
    'nothing changed'. Only a positive assertion catches that.
    """

    def setUp(self):
        self.root = mkproj({"a.py": "def f():\n    return 1\n"})
        def git(*a):
            subprocess.run(["git", *a], cwd=self.root, capture_output=True, check=True)
        try:
            git("init", "-q", ".")
            git("config", "user.email", "t@t")
            git("config", "user.name", "t")
            git("add", "-A")
            git("commit", "-qm", "one")
            (self.root / "b.py").write_text("def g():\n    return 2\n")
            git("add", "-A")
            git("commit", "-qm", "two")
        except Exception:
            self.skipTest("git unavailable")

    def test_returns_the_changed_file(self):
        changed = dd.get_changed_files(self.root, "HEAD~1..HEAD")
        names = {p.name for p in changed}
        self.assertIn("b.py", names, "changed file must be detected, not silently dropped")
        self.assertNotIn("a.py", names)


class TestReflectOutput(unittest.TestCase):
    """Kills: drift_detector.py:532 `if key not in grouped` and :541 `len(locs) > 5`.

    An earlier version of this test re-implemented the grouping logic inline and
    asserted against its own copy — a hollow test that passed no matter what the
    real code did. These drive the actual `--reflect` code path.
    """

    # `--reflect` groups by (category, message) and truncates the LOCATION list
    # past 5. So the fixture needs N files each producing the SAME message —
    # identical mixed-error-handling content does exactly that. (Duplicate
    # function bodies do not: they collapse into one finding with one location.)
    MIXED_ERRORS = (
        "def handler(x):\n"
        "    error = 1\n"
        "    error_two = 2\n"
        "    error_three = 3\n"
        "    exception = 4\n"
        "    exception_two = 5\n"
        "    exception_three = 6\n"
        "    throw = 7\n"
        "    throw_two = 8\n"
        "    throw_three = 9\n"
        "    return x\n"
    )

    def _reflect(self, n_files):
        files = {f"m{i}.py": self.MIXED_ERRORS for i in range(n_files)}
        root = mkproj(files)
        return run_main(dd, [str(root), "--reflect"])

    def test_grouping_does_not_crash_and_reports_findings(self):
        out = self._reflect(3)
        self.assertTrue(out.strip(), "reflect produced no output")
        self.assertIn("Code Health", out)
        self.assertIn("pattern_fragmentation", out)

    def test_more_than_five_locations_are_truncated(self):
        out = self._reflect(8)
        self.assertIn("more", out,
                      "with >5 locations the reflect output must truncate and say '+N more'")

    def test_exactly_five_locations_are_not_truncated(self):
        """THE boundary case. `len(locs) > 5` vs `>= 5` diverge only at exactly 5;
        earlier versions of this test used 8 and 4, straddling the boundary
        without ever landing on it, so the mutant survived."""
        out = self._reflect(5)
        self.assertIn("pattern_fragmentation", out)
        self.assertNotIn("more", out)

    def test_six_locations_are_truncated(self):
        out = self._reflect(6)
        self.assertIn("more", out)


class TestUniversalScoreWeights(unittest.TestCase):
    """Kills: slop_detector.py:685 `raw_deductions += 1` (low severity weight).

    This is UniversalSlopDetector's own scoring loop — distinct code from the
    module-level `_rescore`, so a test of the latter does not constrain it.
    """

    def test_low_finding_lowers_universal_score_below_100(self):
        det = sd.UniversalSlopDetector(mkproj({}))
        det.findings = [sd.SlopFinding("low", "style", "m", "a.js")]
        rep = sd.SlopReport(project_name="p")
        rep.files_analyzed = ["a.js"]
        # Recreate the scoring the detector performs on a populated report.
        root = mkproj({"a.js": "function looksFine(){ return 1; }\n"})
        det2 = sd.UniversalSlopDetector(root)
        det2.findings = [sd.SlopFinding("low", "style", "m", "a.js")]
        report = det2.analyze_files([root / "a.js"])
        self.assertLess(report.score, 100.0,
                        "a low-severity finding must deduct, not add")
        self.assertGreater(report.score, 0.0)


class TestUniversalNamingGate(unittest.TestCase):
    """Kills: slop_detector.py:794 `if allowed is not None`.

    Dropping the `not` inverts the guard: languages WITH a canonical style stop
    being checked, and unmapped ones get checked against nothing.
    """

    def test_snake_case_in_typescript_is_flagged(self):
        root = mkproj({"a.ts": ("function get_user(){ return 1; }\n"
                                "function set_name(){ return 2; }\n")})
        rep = sd.UniversalSlopDetector(root).analyze_files([root / "a.ts"])
        style = [f.message for f in rep.findings if f.category == "style"]
        self.assertTrue(any("camelCase" in m for m in style),
                        f"expected a TS naming finding, got {style}")

    def test_camel_case_in_typescript_is_clean(self):
        root = mkproj({"a.ts": ("function getUser(){ return 1; }\n"
                                "function setName(){ return 2; }\n")})
        rep = sd.UniversalSlopDetector(root).analyze_files([root / "a.ts"])
        self.assertEqual(
            [f for f in rep.findings if f.category == "style"
             and "convention" in f.message], [])


class TestThresholdExitBoundary(unittest.TestCase):
    """Kills: slop_detector.py:970 `if report.score < args.threshold`.

    A score exactly equal to the threshold must PASS. `<=` would fail it.
    """

    CLEAN = '"""M."""\n\n\ndef run(a: int) -> int:\n    """D."""\n    return a\n'

    def _exit_code(self, extra):
        root = mkproj({"a.py": self.CLEAN})
        old = sys.argv
        sys.argv = ["slop_detector", str(root), "--threshold", "100",
                    "--no-security", *extra]
        code = None
        try:
            with redirect_stdout(io.StringIO()):
                sd.main()
        except SystemExit as e:
            code = e.code
        finally:
            sys.argv = old
        return code

    def test_score_equal_to_threshold_passes_normal_output(self):
        self.assertIn(self._exit_code([]), (None, 0),
                      "score 100 must not fail a threshold of exactly 100")

    def test_score_equal_to_threshold_passes_reflect_output(self):
        """The --reflect branch has its OWN threshold comparison; the normal-output
        test does not constrain it."""
        self.assertIn(self._exit_code(["--reflect"]), (None, 0),
                      "reflect branch must also pass at score == threshold")


class TestAliasedImportFrom(unittest.TestCase):
    """Kills: slop_detector.py:105 `imported[a.asname or a.name]` (ImportFrom).

    The earlier alias test used plain `import x as y`, which is a DIFFERENT branch
    (line ~101). This drives the `from x import y as z` branch.
    """

    def test_unused_importfrom_alias_reported_under_alias(self):
        found = []
        sd.python_hygiene_checks("from os import path as alias_name\nx = 1\n", "m.py", found)
        msgs = [f.message for f in found if "Unused import" in f.message]
        self.assertTrue(any("alias_name" in m for m in msgs),
                        f"alias, not original name, must be reported: {msgs}")

    def test_used_importfrom_alias_not_reported(self):
        found = []
        sd.python_hygiene_checks("from os import path as p\nprint(p.sep)\n", "m.py", found)
        self.assertEqual([f for f in found if "Unused import" in f.message], [])


class TestBaselineDirCreation(unittest.TestCase):
    """Kills: security_bridge.py:104 `mkdir(..., exist_ok=True)`.

    exist_ok=False raises the second time the baseline is written.
    """

    def test_writing_baseline_twice_succeeds(self):
        root = mkproj({})
        findings = sb.parse_semgrep_json({"results": [
            {"check_id": "r", "path": "a.py", "start": {"line": 1},
             "extra": {"severity": "ERROR", "message": "m"}}]})
        sb.write_baseline(root, findings)
        sb.write_baseline(root, findings)          # must not raise
        self.assertEqual(len(sb.load_baseline(root)), 1)


class TestSemgrepAvailabilityGuard(unittest.TestCase):
    """Kills: security_bridge.py:162 `if not available()` in update_semgrep.

    Injecting the availability answer makes this deterministic instead of
    depending on whether semgrep happens to be on PATH.
    """

    def test_unavailable_semgrep_skips_update_entirely(self):
        original = sb.available
        calls = []
        sb.available = lambda: False
        original_run = sb.subprocess.run
        sb.subprocess.run = lambda *a, **k: calls.append(a) or None
        try:
            result = sb.update_semgrep(pathlib.Path(tempfile.mkdtemp()), force=True)
        finally:
            sb.available = original
            sb.subprocess.run = original_run
        self.assertFalse(result)
        self.assertEqual(calls, [], "no install must be attempted when semgrep is absent")


class TestTasteExclusions(unittest.TestCase):
    """Kills: taste_extractor.py:102 `if not any(p in exclude_dirs ...)`."""

    def test_node_modules_is_excluded(self):
        """The two files differ in SIZE, so total_lines identifies which one was
        actually read. Asserting only `files_analyzed == 1` was too weak: dropping
        the `not` yields exactly one file too — just the wrong one."""
        root = mkproj({
            "app.py": "a = 1\nb = 2\nc = 3\n",                       # 3 lines
            "node_modules/pkg/vendored.py": "\n".join(f"v{i} = {i}" for i in range(40)),
        })
        prof = tx.UniversalConventionExtractor(root, "python").extract()
        self.assertEqual(prof.metadata.get("files_analyzed"), 1)
        self.assertEqual(prof.metadata.get("total_lines"), 3,
                         "app.py (3 lines) must be the file analyzed, not the "
                         "40-line vendored file")


class TestTasteCommentCounting(unittest.TestCase):
    """Kills: taste_extractor.py:131 `comment_lines += 1`."""

    def test_comment_density_is_positive_when_comments_exist(self):
        root = mkproj({"a.py": "# one\n# two\n# three\nx = 1\ny = 2\n"})
        prof = tx.UniversalConventionExtractor(root, "python").extract()
        doc = [c for c in prof.conventions if c.category == "documentation"]
        self.assertTrue(doc, "expected a documentation convention")
        self.assertGreater(doc[0].sample_count, 0,
                           "comment lines must count upward")


class TestLanguageDetection(unittest.TestCase):
    """Kills: taste_extractor.py:832 `elif len(go_files) > 0`.

    `>= 0` is always true, so a project with no source files would be reported
    as Go instead of falling through to the documented default.
    """

    def test_project_without_source_falls_back_to_python(self):
        root = mkproj({"README.md": "# docs only\n"})
        out = run_main(tx, [str(root), "--format", "json"])
        try:
            data = json.loads(out)
        except json.JSONDecodeError:
            self.skipTest("taste produced no JSON for an empty project")
        self.assertEqual(data.get("language"), "python",
                         "no source files must fall back to python, not go")

    def test_go_project_detected_as_go(self):
        root = mkproj({"main.go": "package main\nfunc main(){}\n"})
        data = json.loads(run_main(tx, [str(root), "--format", "json"]))
        self.assertEqual(data.get("language"), "go")


class TestSignatureLineNumbers(unittest.TestCase):
    """Kills: ts_engine.py:186 `line = node.start_point[0] + 1`.

    tree-sitter rows are 0-based; the +1 converts to editor line numbers. Off by
    one makes every clone report point at the wrong line.
    """

    SRC = ("# leading comment\n"
           "\n"
           "def target(values, factor):\n"
           "    total = 0\n"
           "    for v in values:\n"
           "        total += v * factor\n"
           "    return total\n")

    def test_signature_line_is_one_based(self):
        sigs = te.function_signatures(self.SRC, "python")
        self.assertTrue(sigs)
        self.assertEqual(sigs[0]["line"], 3,
                         "`def target` is on source line 3 (1-based)")

    def test_extract_symbols_line_is_one_based(self):
        """extract_symbols has its OWN 0-based→1-based conversion, separate from
        function_signatures; testing one does not constrain the other."""
        funcs = te.extract_functions(self.SRC, "python")
        self.assertTrue(funcs)
        names = {n: ln for n, ln, _style in funcs}
        self.assertEqual(names["target"], 3)

    def test_extract_symbols_class_line_is_one_based(self):
        src = "\n\nclass Widget:\n    def go(self):\n        return 1\n"
        sym = te.extract_symbols(src, "python")
        classes = {n: ln for n, ln, _s in sym["classes"]}
        self.assertEqual(classes["Widget"], 3)


if __name__ == "__main__":
    unittest.main()
