#!/usr/bin/env python3
"""Tests for the later SPEC additions: coverage gate, SCA, dead code,
meaningless identifiers, coupling."""
import json
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import coverage_gate  # noqa: E402
import drift_detector as dd  # noqa: E402
import sca  # noqa: E402
import slop_detector as sd  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class TestCoverageGate(unittest.TestCase):
    def test_parse_total(self):
        table = ("Name      Stmts   Miss  Cover\n"
                 "-----------------------------\n"
                 "a.py         10      2    80%\n"
                 "TOTAL        10      2    80%\n")
        self.assertEqual(coverage_gate._parse_total(table), 80.0)

    def test_parse_total_missing(self):
        self.assertIsNone(coverage_gate._parse_total("no table here"))

    def test_no_tests_dir_is_clean_failure(self):
        res = coverage_gate.measure(mkproj({"a.py": "x = 1\n"}))
        self.assertFalse(res["ok"])
        self.assertIn("no tests", res["reason"])

    def test_check_reports_minimum(self):
        res = coverage_gate.check(mkproj({"a.py": "x = 1\n"}),
                                  {"testing": {"min_line_coverage": 55}})
        self.assertEqual(res["minimum"], 55)
        self.assertFalse(res.get("ok"))     # no tests → not measured, not fabricated


class TestScaParsing(unittest.TestCase):
    def test_requirements_pins_and_unpinned(self):
        root = mkproj({"requirements.txt": "django==3.0.0\nrequests>=2.0\n# c\n-e .\n"})
        p = sca.parse_manifests(root)
        self.assertIn(("PyPI", "django", "3.0.0"), p["deps"])
        self.assertTrue(any("requests" in u for u in p["unpinned"]))

    def test_package_json_semver_cleaned(self):
        root = mkproj({"package.json": json.dumps(
            {"dependencies": {"lodash": "^4.17.11", "x": ">=1.0"}})})
        p = sca.parse_manifests(root)
        self.assertIn(("npm", "lodash", "4.17.11"), p["deps"])
        self.assertTrue(any("x" in u for u in p["unpinned"]))

    def test_lockfile_preferred_over_package_json(self):
        root = mkproj({
            "package.json": json.dumps({"dependencies": {"a": "^1.0.0"}}),
            "package-lock.json": json.dumps(
                {"packages": {"node_modules/a": {"version": "1.2.3"}}}),
        })
        p = sca.parse_manifests(root)
        self.assertIn(("npm", "a", "1.2.3"), p["deps"])
        self.assertNotIn("package.json", p["files"])

    def test_cargo_and_go(self):
        root = mkproj({
            "Cargo.lock": '[[package]]\nname = "serde"\nversion = "1.0.100"\n',
            "go.mod": "module x\nrequire github.com/gin-gonic/gin v1.6.0\n",
        })
        p = sca.parse_manifests(root)
        self.assertIn(("crates.io", "serde", "1.0.100"), p["deps"])
        self.assertIn(("Go", "github.com/gin-gonic/gin", "v1.6.0"), p["deps"])

    def test_no_manifests_is_empty_not_error(self):
        out = sca.scan(mkproj({"a.py": "x = 1\n"}))
        self.assertEqual(out["dependencies"], 0)
        self.assertIsNone(out["error"])

    def test_offline_is_reported_not_fabricated(self):
        """A failed lookup must surface an error, never an empty 'all clear'."""
        results, err = sca.query_osv([("PyPI", "django", "3.0.0")],
                                     url="http://127.0.0.1:9/nope", timeout=1)
        self.assertEqual(results, [])
        self.assertIsNotNone(err)


class TestNamingQuality(unittest.TestCase):
    def _find(self, src):
        out = []
        sd.check_naming_quality(src, "m.py", out)
        return [f.message for f in out]

    def test_flags_placeholder_names(self):
        msgs = self._find("def do_stuff():\n    pass\ndef helper():\n    pass\n")
        self.assertEqual(len(msgs), 2)

    def test_flags_numbered_variants(self):
        self.assertTrue(self._find("def get_user2():\n    pass\n"))

    def test_does_not_flag_wrapper_or_processor(self):
        """Regression: `wrapper` is the idiomatic functools.wraps name and
        `processor` is a legitimate domain term — both were false positives."""
        self.assertEqual(self._find("def wrapper():\n    pass\n"), [])
        self.assertEqual(self._find("def processor():\n    pass\n"), [])
        self.assertEqual(self._find("def process_data(x):\n    return x\n"), [])

    def test_does_not_flag_real_names(self):
        self.assertEqual(self._find("def calculate_invoice_total():\n    pass\n"), [])

    def test_skips_test_files(self):
        out = []
        sd.check_naming_quality("def do_stuff():\n    pass\n", "test_m.py", out)
        self.assertEqual(out, [])


class TestDeadCode(unittest.TestCase):
    def test_unreachable_after_return(self):
        out = []
        sd.check_dead_code("def f():\n    return 1\n    print('x')\n", "m.py", out)
        self.assertTrue(any("Unreachable" in f.message for f in out))

    def test_clean_function_no_finding(self):
        out = []
        sd.check_dead_code("def f():\n    x = 1\n    return x\n", "m.py", out)
        self.assertEqual(out, [])

    def test_syntax_error_safe(self):
        out = []
        sd.check_dead_code("def broken(", "m.py", out)
        self.assertEqual(out, [])

    def test_private_used_by_sibling_is_not_dead(self):
        """Regression: Python's `_name` convention does not stop sibling modules
        importing it. A per-file check called 7 live click helpers dead."""
        root = mkproj({
            "utils.py": "def _helper():\n    return 1\n",
            "core.py": "from utils import _helper\n\n\ndef run():\n    return _helper()\n",
        })
        rep = dd.DriftDetector(root).analyze_files([root / "utils.py", root / "core.py"])
        self.assertEqual([f for f in rep.findings if f.category == "dead_code"], [])

    def test_truly_unused_private_is_dead(self):
        root = mkproj({"utils.py": "def _orphan():\n    return 1\n\n\ndef run():\n    return 2\n"})
        rep = dd.DriftDetector(root).analyze_files([root / "utils.py"])
        dead = [f for f in rep.findings if f.category == "dead_code"]
        self.assertEqual(len(dead), 1)
        self.assertIn("_orphan", dead[0].message)


class TestLanguageCoverage(unittest.TestCase):
    """Regression: drift had TWO hardcoded extension lists (discovery + per-file
    filter), both out of sync with ts_engine. A Ruby project with 147 files
    reported '0 files analyzed' and a perfect score — a silent no-op on a language
    we advertise. Both lists are now derived from ANALYZABLE_EXTS.
    """

    def test_analyzable_exts_covers_every_ast_language(self):
        for ext in dd.ts_engine.EXT_LANG:
            self.assertIn(ext, dd.ANALYZABLE_EXTS,
                          f"{ext} is parsed by ts_engine but drift would skip it")

    def test_ruby_project_is_actually_analyzed(self):
        root = mkproj({
            "app.rb": "def do_the_thing\n  x = 1\n  x + 1\nend\n",
            "lib.rb": "def other_thing\n  y = 2\n  y * 2\nend\n",
        })
        rep = dd.DriftDetector(root).analyze_files([root / "app.rb", root / "lib.rb"])
        self.assertEqual(len(rep.files_analyzed), 2,
                         "Ruby files must be analyzed, not silently skipped")

    def test_php_and_csharp_are_analyzed(self):
        root = mkproj({"a.php": "<?php\nfunction doThing() { return 1; }\n",
                       "b.cs": "class A { void DoThing() { } }\n"})
        rep = dd.DriftDetector(root).analyze_files([root / "a.php", root / "b.cs"])
        self.assertEqual(len(rep.files_analyzed), 2)


class TestVendorExclusion(unittest.TestCase):
    """Regression: 7 of 8 naming-drift findings on jq came from `vendor/decNumber/`,
    and 469 duplicate findings on nlohmann/json came from the amalgamated
    `single_include/` build artifact — all real, all unactionable."""

    BODY = ("def compute(values, factor):\n"
            "    total = 0\n"
            "    for v in values:\n"
            "        total += v * factor\n"
            "    return total\n")

    def test_vendor_directory_is_skipped(self):
        root = mkproj({"app.py": self.BODY, "vendor/lib/copy.py": self.BODY})
        rep = dd.DriftDetector(root).analyze_files(
            [root / "app.py", root / "vendor/lib/copy.py"])
        self.assertEqual(rep.files_analyzed, ["app.py"])
        self.assertEqual([f for f in rep.findings if f.category == "duplicate_code"], [])

    def test_single_include_amalgamation_is_skipped(self):
        root = mkproj({"include/lib.py": self.BODY,
                       "single_include/lib.py": self.BODY})
        rep = dd.DriftDetector(root).analyze_files(
            [root / "include/lib.py", root / "single_include/lib.py"])
        self.assertEqual(rep.files_analyzed, ["include/lib.py"])

    def test_real_duplicate_outside_vendor_still_flagged(self):
        """The exclusion must not weaken genuine detection."""
        root = mkproj({"a.py": self.BODY, "b.py": self.BODY})
        rep = dd.DriftDetector(root).analyze_files([root / "a.py", root / "b.py"])
        self.assertTrue([f for f in rep.findings if f.category == "duplicate_code"])


class TestCoupling(unittest.TestCase):
    def test_high_fanout_flagged(self):
        files = {f"m{i}.py": "def f(): pass\n" for i in range(15)}
        files["hub.py"] = "".join(f"import m{i}\n" for i in range(15))
        root = mkproj(files)
        rep = dd.DriftDetector(root).analyze_files(
            [root / n for n in files])
        coupling = [f for f in rep.findings if f.category == "coupling"]
        self.assertEqual(len(coupling), 1)
        self.assertIn("hub.py", coupling[0].file)

    def test_low_fanout_not_flagged(self):
        files = {"a.py": "def f(): pass\n", "b.py": "import a\n"}
        root = mkproj(files)
        rep = dd.DriftDetector(root).analyze_files([root / n for n in files])
        self.assertEqual([f for f in rep.findings if f.category == "coupling"], [])

    def test_threshold_configurable(self):
        files = {f"m{i}.py": "def f(): pass\n" for i in range(5)}
        files["hub.py"] = "".join(f"import m{i}\n" for i in range(5))
        files[".ai/config.json"] = json.dumps({"architecture": {"max_fanout": 3}})
        root = mkproj(files)
        rep = dd.DriftDetector(root).analyze_files(
            [root / n for n in files if n != ".ai/config.json"])
        self.assertTrue([f for f in rep.findings if f.category == "coupling"])


if __name__ == "__main__":
    unittest.main()
