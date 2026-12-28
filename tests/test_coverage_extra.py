#!/usr/bin/env python3
"""Broad unit tests to exercise the newer surface: config, metrics, signatures,
hygiene, formatting, CLI dispatch, taste formatters, security baseline."""
import io
import json
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "benchmark"))

import config as cfgmod  # noqa: E402
import ts_engine as te  # noqa: E402
import slop_detector as sd  # noqa: E402
import drift_detector as dd  # noqa: E402
import structure_detector as st  # noqa: E402
import security_bridge as sb  # noqa: E402
import taste_extractor as tx  # noqa: E402
import ai_repo_cli as cli  # noqa: E402


class TestConfig(unittest.TestCase):
    def test_defaults_when_missing(self):
        c = cfgmod.load(pathlib.Path(tempfile.mkdtemp()))
        self.assertEqual(c["complexity"]["max_complexity"], 12)
        self.assertEqual(c["disabled"], [])

    def test_deep_merge_override(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / ".ai").mkdir()
        (root / ".ai" / "config.json").write_text(json.dumps(
            {"complexity": {"max_complexity": 20}, "disabled": ["docs"]}))
        c = cfgmod.load(root)
        self.assertEqual(c["complexity"]["max_complexity"], 20)
        self.assertEqual(c["complexity"]["max_length"], 60)  # untouched default kept
        self.assertTrue(cfgmod.is_disabled(c, "docs"))

    def test_bad_json_falls_back(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / ".ai").mkdir()
        (root / ".ai" / "config.json").write_text("{ not json")
        c = cfgmod.load(root)
        self.assertEqual(c["complexity"]["max_complexity"], 12)

    def test_filter_disabled(self):
        class F:
            def __init__(self, cat):
                self.category = cat
        out = cfgmod.filter_disabled({"disabled": ["x"]}, [F("x"), F("y")])
        self.assertEqual([f.category for f in out], ["y"])


class TestTsEngineMetrics(unittest.TestCase):
    def setUp(self):
        if not te.HAS_TS:
            self.skipTest("no tree-sitter")

    def test_metrics_fields(self):
        m = te.function_metrics("def f(a, b):\n    if a:\n        return b\n    return a\n", "python")
        self.assertEqual(m[0]["params"], 2)
        self.assertGreaterEqual(m[0]["complexity"], 2)

    BIG_FN = (
        "def f(x):\n"
        "    y = x + 1\n"
        "    z = y * 2\n"
        "    w = z - 3\n"
        "    q = w / 4\n"
        "    return q\n"
    )

    def test_signatures_and_jaccard(self):
        sigs = te.function_signatures(self.BIG_FN, "python")
        self.assertTrue(sigs)
        self.assertIn("raw", sigs[0])
        self.assertIn("struct", sigs[0])
        self.assertEqual(te.jaccard(frozenset(), frozenset("a")), 0.0)
        self.assertEqual(te.jaccard(frozenset("ab"), frozenset("ab")), 1.0)

    def test_fingerprints(self):
        fps = te.extract_function_fingerprints(self.BIG_FN, "python")
        self.assertTrue(fps)


class TestSlopHelpers(unittest.TestCase):
    def _findings(self, code, name="x.py"):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / name).write_text(code)
        return sd.PythonSlopDetector(tmp, {}).analyze_files([tmp / name]).findings

    def test_complexity_flagged(self):
        code = "def f(a,b,c,d,e,f,g):\n" + "".join(
            f"    if a=={i}:\n        return {i}\n" for i in range(14))
        cats = {x.category for x in self._findings(code)}
        self.assertIn("complexity", cats)

    def test_unused_import_and_docs(self):
        code = "import os\n" + "".join(f"def fn{i}(): return {i}\n" for i in range(6))
        cats = {x.category for x in self._findings(code)}
        self.assertIn("convention", cats)  # unused os
        self.assertIn("docs", cats)

    def test_formatting_mixed_indent(self):
        f = []
        sd.check_formatting_consistency("\tx\n\ty\n\tz\n a\n b\n c\n", "m.py", f)
        self.assertTrue(any("indent" in x.message.lower() for x in f))

    def test_rescore_and_merge(self):
        rep = sd.SlopReport(project_name="p")
        rep.files_analyzed = ["a.py"]
        rep.findings = []
        sd._rescore(rep)
        self.assertEqual(rep.score, 100.0)

    def test_taste_loader_claude(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / "CLAUDE.md").write_text("- **Naming:** Use snake_case\n")
        prof = sd.TasteProfileLoader.load(tmp / "CLAUDE.md")
        self.assertTrue(prof["conventions"])


class TestSecurityBaseline(unittest.TestCase):
    def test_baseline_roundtrip(self):
        root = pathlib.Path(tempfile.mkdtemp())
        findings = sb.parse_semgrep_json({"results": [
            {"check_id": "r", "path": "a.py", "start": {"line": 1},
             "extra": {"severity": "ERROR", "message": "m"}}]})
        sb.write_baseline(root, findings)
        self.assertEqual(len(sb.load_baseline(root)), 1)
        self.assertEqual(sb.apply_baseline(findings, sb.load_baseline(root)), [])

    def test_update_noop_without_semgrep(self):
        if sb.available():
            self.skipTest("semgrep installed")
        self.assertFalse(sb.update_semgrep(pathlib.Path(tempfile.mkdtemp())))


class TestTasteFormatters(unittest.TestCase):
    def test_python_extract_and_formats(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "src").mkdir()
        (root / "src" / "m.py").write_text(
            "MAX = 3\n\nclass Widget:\n    def do_it(self, a: int) -> int:\n        return a\n")
        prof = tx.PythonConventionExtractor(root).extract()
        self.assertEqual(prof.language, "python")
        # exercise the formatters that turn a profile into files
        for fn in (tx.format_taste_md, tx.format_claude_md, tx.format_cursorrules,
                   tx.format_agents_md, tx.format_conventions_md):
            out = fn(prof)
            self.assertIsInstance(out, str)
            self.assertTrue(out)


class TestCli(unittest.TestCase):
    def test_normalize_dir_flag(self):
        path, rest = cli._normalize(["--dir", "/tmp/x", "--json"])
        self.assertEqual(path, "/tmp/x")
        self.assertEqual(rest, ["--json"])

    def test_main_help_returns_zero(self):
        old = sys.argv
        sys.argv = ["ai-repo", "--help"]
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main()
            self.assertEqual(rc, 0)
            self.assertIn("ai-repo", buf.getvalue())
        finally:
            sys.argv = old

    def test_cmd_check_runs(self):
        root = pathlib.Path(tempfile.mkdtemp())
        body = "    r = x * 2\n    if r > 3:\n        r += 1\n    return r\n"
        (root / "a.py").write_text("def alpha(x):\n" + body)
        (root / "b.py").write_text("def beta(x):\n" + body)
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.cmd_check([str(root)])
        out = buf.getvalue()
        self.assertIn("all checks", out.lower())


def _run_main(mod, argv):
    """Invoke a module's main() with argv, capturing stdout; swallow SystemExit."""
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


class TestMains(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        (self.root / "src").mkdir()
        (self.root / "src" / "m.py").write_text(
            "import os\n\n\ndef getData(a, b):\n    x = a + b\n    return x\n\n"
            "class thing:\n    def run(self):\n        try:\n            pass\n        except:\n            pass\n")
        (self.root / "AGENTS.md").write_text("# A\n")
        (self.root / "README.md").write_text("# R\n")

    def test_slop_main_modes(self):
        p = str(self.root)
        self.assertIn("Health", _run_main(sd, [p, "--no-security"]))
        self.assertIn("score", _run_main(sd, [p, "--json", "--no-security"]).lower())
        _run_main(sd, [p, "--reflect", "--no-security"])
        _run_main(sd, [p, "--annotations", "--no-security"])

    def test_drift_main_modes(self):
        p = str(self.root)
        data = json.loads(_run_main(dd, [p, "--json"]))
        self.assertIn("score", data)
        self.assertIsInstance(data["findings"], list)
        # our fixture has a bare except + camelCase getData → real findings exist
        text = _run_main(dd, [p])
        self.assertIn("HEALTH", text.upper())

    def test_taste_writes_convention_files(self):
        # Non-json formats WRITE files; assert the right file lands with content.
        p = str(self.root)
        cases = {
            "claude": self.root / "CLAUDE.md",
            "agents": self.root / "AGENTS.md",
            "cursor": self.root / ".cursorrules",
            "conventions": self.root / ".repo-guard" / "rules" / "conventions.md",
        }
        for fmt, path in cases.items():
            _run_main(tx, [p, "--format", fmt])
            self.assertTrue(path.exists(), f"{fmt} did not write {path.name}")
            self.assertGreater(len(path.read_text().strip()), 20, f"{fmt} wrote near-empty file")

    def test_taste_json_stdout(self):
        parsed = json.loads(_run_main(tx, [str(self.root), "--format", "json"]))
        self.assertIn("conventions", parsed)
        self.assertGreater(len(parsed["conventions"]), 0)

    def test_structure_main(self):
        self.assertIn("score", _run_main(st, [str(self.root), "--json"]).lower())


class TestDriftFindingTypes(unittest.TestCase):
    def test_pattern_fragmentation_and_naming(self):
        root = pathlib.Path(tempfile.mkdtemp())
        # camelCase functions in Python (naming drift) + mixed error handling
        code = "def getA():\n    raise Exception('e')\n"
        code += "def setB():\n    error = 1\n    throw = 2\n"
        code += "def runC():\n    pass\ndef loadD():\n    pass\ndef saveE():\n    pass\n"
        (root / "m.py").write_text(code)
        rep = dd.DriftDetector(root).analyze_files([root / "m.py"])
        cats = {f.category for f in rep.findings}
        self.assertIn("naming_drift", cats)

    def test_clone_tiers(self):
        root = pathlib.Path(tempfile.mkdtemp())
        body = "    r = x * 2\n    y = r + 1\n    z = y - 3\n    return z\n"
        (root / "a.py").write_text("def alpha(x):\n" + body)
        (root / "b.py").write_text("def beta(x):\n" + body)  # identical
        rep = dd.DriftDetector(root).analyze_files([root / "a.py", root / "b.py"])
        self.assertTrue(any(f.category == "duplicate_code" for f in rep.findings))


class TestUniversalDetector(unittest.TestCase):
    def test_universal_js(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "a.js").write_text("function get_thing(){ return eval('1'); }\n")
        rep = sd.UniversalSlopDetector(root).analyze_files([root / "a.js"])
        cats = {f.category for f in rep.findings}
        self.assertIn("security", cats)


class TestCliDispatch(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        (self.root / "m.py").write_text("def go():\n    return 1\n")

    def _main(self, argv):
        old = sys.argv
        sys.argv = ["ai-repo"] + argv
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                rc = cli.main()
        except SystemExit as e:
            rc = e.code
        finally:
            sys.argv = old
        return rc, buf.getvalue()

    def test_quality_and_alias(self):
        rc, _ = self._main(["quality", str(self.root), "--no-security"])
        self.assertIn(rc, (0, 1))
        rc, _ = self._main(["slop", str(self.root), "--no-security"])
        self.assertIn(rc, (0, 1))

    def test_drift_and_reflect(self):
        rc, out = self._main(["drift", str(self.root), "--json"])
        self.assertIn("score", out.lower())
        rc, out = self._main(["reflect", str(self.root)])
        # reflect runs both quality + drift sections
        self.assertIn("quality", out.lower())
        self.assertIn("drift", out.lower())

    def test_unknown_command(self):
        rc, out = self._main(["bogus"])
        self.assertEqual(rc, 2)  # unknown → non-zero (message goes to stderr)

    def test_shell_delegate_missing(self):
        # 'init' is shell-only; returns an int exit code and never raises.
        rc, out = self._main(["init", str(self.root)])
        self.assertIsInstance(rc, int)


class TestTasteExtras(unittest.TestCase):
    def test_universal_extractor_go(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "a.go").write_text("func GetUser(){}\nfunc DoWork(){}\nfunc Handle(){}\n")
        prof = tx.UniversalConventionExtractor(root, "go").extract()
        self.assertEqual(prof.language, "go")

    def test_feedback_loop_records(self):
        import contextlib
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "m.py").write_text("def a(): return 1\n")
        old = sys.argv
        sys.argv = ["taste", str(root), "--feedback", "accept naming:test"]
        err = io.StringIO()
        try:
            with redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                tx.main()
        except SystemExit:
            pass
        finally:
            sys.argv = old
        # Feedback must be persisted to the .repo-guard feedback log, and acknowledged.
        log = root / ".repo-guard" / "feedback-log.json"
        self.assertTrue(log.exists(), "feedback log not written")
        self.assertIn("test", log.read_text())


class TestMultiLanguageScan(unittest.TestCase):
    """Regression: quality must scan non-Python and mixed projects (was Python-only
    default scan → 'No files' → None score in `check`)."""

    def test_js_only_project_scored(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "app.js").write_text("function f(){ return eval('1'); }\n")
        out = _run_main(sd, [str(root), "--json", "--no-security"])
        data = json.loads(out)
        self.assertIsInstance(data["score"], (int, float))  # not None / no crash
        self.assertEqual(len(data["files_analyzed"]), 1)

    def test_mixed_project_analyzes_all(self):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "a.py").write_text("def f():\n    return eval('1')\n")
        (root / "b.js").write_text("function g(){ return eval('2'); }\n")
        data = json.loads(_run_main(sd, [str(root), "--json", "--no-security"]))
        self.assertEqual(set(data["files_analyzed"]), {"a.py", "b.js"})
        sec = [f for f in data["findings"] if f["category"] == "security"]
        self.assertGreaterEqual(len(sec), 2)  # eval flagged in BOTH files

    def test_empty_project_is_not_crash(self):
        root = pathlib.Path(tempfile.mkdtemp())
        data = json.loads(_run_main(sd, [str(root), "--json", "--no-security"]))
        self.assertEqual(data["score"], 100.0)  # nothing to scan → not an error
        self.assertEqual(data["files_analyzed"], [])

    def test_check_handles_empty_as_na(self):
        root = pathlib.Path(tempfile.mkdtemp())
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.cmd_check([str(root)])
        out = buf.getvalue()
        self.assertIn("n/a", out)          # quality/drift show n/a, not None
        self.assertNotIn("None", out)
        self.assertIn("No source code found", out)  # clear empty-project note

    def test_advisory_structure_does_not_fail_build(self):
        """SPEC §5: the structure score is advisory. A repo with clean code but no
        AGENTS.md/.ai must still pass."""
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "m.py").write_text('"""Mod."""\n\n\ndef run(a: int) -> int:\n    """Doc."""\n    return a\n')
        (root / "test_m.py").write_text("def test_run():\n    assert True\n")
        rc = cli.cmd_check([str(root)])
        self.assertEqual(rc, 0, "advisory structure findings must not fail the gate")

    def test_high_testing_finding_fails_build(self):
        """SPEC §2.5: missing tests is a blocking high finding."""
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "m.py").write_text("def run(a):\n    return a\n")
        self.assertEqual(cli.cmd_check([str(root)]), 1)

    def test_check_coverage_flag_reports_not_measured(self):
        """--coverage is implemented; with no tests/ dir it must say so plainly
        rather than fabricating a number or crashing."""
        root = pathlib.Path(tempfile.mkdtemp())
        (root / "a.py").write_text("def f():\n    return 1\n")
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.cmd_check([str(root), "--coverage"])
        self.assertIn("Line coverage", buf.getvalue())
        self.assertIn("not measured", buf.getvalue())

    def test_check_diff_requires_range(self):
        root = pathlib.Path(tempfile.mkdtemp())
        self.assertEqual(cli.cmd_check([str(root), "--diff"]), 2)

    def test_check_nonexistent_path(self):
        rc = cli.cmd_check([str(pathlib.Path(tempfile.mkdtemp()) / "nope")])
        self.assertEqual(rc, 2)

    def test_check_file_not_dir(self):
        f = pathlib.Path(tempfile.mkdtemp()) / "x.txt"
        f.write_text("hi")
        self.assertEqual(cli.cmd_check([str(f)]), 2)


class TestSecurityScan(unittest.TestCase):
    def test_scan_noop_without_semgrep(self):
        if sb.available():
            self.skipTest("semgrep installed")
        self.assertEqual(sb.scan(pathlib.Path(tempfile.mkdtemp())), [])

    def test_parse_and_fingerprint(self):
        f = sb.parse_semgrep_json({"results": [
            {"check_id": "x", "path": "p.py", "start": {"line": 5},
             "extra": {"severity": "WARNING", "message": "msg",
                       "metadata": {"cwe": "CWE-1"}}}]})
        self.assertEqual(f[0].severity, "medium")
        self.assertTrue(f[0].fingerprint())
        self.assertEqual(f[0].to_dict()["line"], 5)


if __name__ == "__main__":
    unittest.main()
