#!/usr/bin/env python3
"""False-positive classes found by running on real repositories.

Every case here was green in the unit suite and wrong on real code. False
positives are the failure mode that kills a static analyser: research on alert
fatigue is unambiguous that developers stop reading a tool that cries wolf, so a
false positive costs more than a missed finding.

Each test names the repository that exposed it.
"""
import pathlib
import sys
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import slop_detector as sd  # noqa: E402


def unused_imports(source, rel_path="m.py"):
    out = []
    sd.python_hygiene_checks(source, rel_path, out)
    return sorted(f.message for f in out if f.message.startswith("Unused import"))


class TestFutureImports(unittest.TestCase):
    """requests/src/requests/auth.py — `from __future__ import annotations`.

    The old guard compared the IMPORTED NAME against '__future__', which never
    matches: the name is 'annotations'. Every modern typed module was flagged.
    """

    def test_future_annotations_is_not_an_unused_import(self):
        self.assertEqual(unused_imports("from __future__ import annotations\n\nx = 1\n"), [])

    def test_other_future_directives_too(self):
        self.assertEqual(unused_imports("from __future__ import division\n\nx = 1\n"), [])

    def test_a_genuinely_unused_import_alongside_it_is_still_flagged(self):
        self.assertEqual(
            unused_imports("from __future__ import annotations\nimport os\n\nx = 1\n"),
            ["Unused import 'os'"])


class TestStringAnnotations(unittest.TestCase):
    """requests/src/requests/auth.py — `cast("CookieJar", prep._cookies)`.

    A name used only inside a string annotation has no `Name` node. Deferred
    annotation evaluation is the modern default, so this was not an edge case.
    """

    def test_name_used_in_a_cast_string_counts_as_used(self):
        src = ('from http.cookiejar import CookieJar\n'
               'from typing import cast\n\n\n'
               'def f(x):\n    return cast("CookieJar", x)\n')
        self.assertEqual(unused_imports(src), [])

    def test_forward_reference_annotation_counts_as_used(self):
        src = ('from decimal import Decimal\n\n\n'
               'def f(x: "Decimal") -> "Decimal":\n    return x\n')
        self.assertEqual(unused_imports(src), [])

    def test_a_name_in_no_string_at_all_is_still_flagged(self):
        self.assertEqual(unused_imports('from decimal import Decimal\n\nx = 1\n'),
                         ["Unused import 'Decimal'"])


class TestSecretsInTestFiles(unittest.TestCase):
    """requests/tests/test_utils.py — `USER = PASSWORD = "%!*'();:@&=+$,/?#[] "`.

    That is a URL-encoding fixture, not a credential. Every sibling
    secret/dangerous-call check already exempted test paths; this one did not.
    """

    def _secrets(self, source, name):
        root = pathlib.Path(__import__("tempfile").mkdtemp())
        (root / name).write_text(source)
        rep = sd.PythonSlopDetector(root, {}).analyze_files([root / name])
        return [f.message for f in rep.findings if f.category == "security"]

    SECRET = 'PASSWORD = "hunter2"\n'

    def test_fixture_in_a_test_file_is_not_a_leaked_credential(self):
        self.assertEqual(self._secrets(self.SECRET, "test_utils.py"), [])

    def test_the_same_line_in_production_code_is_still_reported(self):
        found = self._secrets(self.SECRET, "config.py")
        self.assertEqual(len(found), 1)
        self.assertIn("PASSWORD", found[0])


class TestReExportModules(unittest.TestCase):
    """requests/src/requests/compat.py — 24 of the repo's 25 unused-import
    findings came from one re-export shim ("Keep OrderedDict for backwards
    compatibility"). It has no `__all__` and is not named `__init__.py`.

    Detected by shape rather than filename. The import-to-CODE ratio does not
    work: `models.py` (0.75) and flask's `app.py` (0.85) both score higher than
    the shim (0.55). What separates them is how many imports the module uses
    itself — a shim uses almost none.
    """

    @staticmethod
    def _module(n_imports, n_used):
        names = [f"mod{i}" for i in range(n_imports)]
        src = "".join(f"import {n}\n" for n in names)
        if n_used:
            src += "print(" + ", ".join(names[:n_used]) + ")\n"
        return src

    def test_a_shim_that_uses_almost_nothing_is_not_flagged(self):
        self.assertEqual(unused_imports(self._module(10, 1)), [])

    def test_a_normal_module_with_one_stray_import_is_flagged(self):
        self.assertEqual(unused_imports(self._module(6, 5)), ["Unused import 'mod5'"])

    def test_the_boundary_is_sixty_percent_unused(self):
        # 6 unused of 10 = 0.60 → treated as a re-export surface.
        self.assertEqual(unused_imports(self._module(10, 4)), [])
        # 5 unused of 10 = 0.50 → still ordinary carelessness.
        self.assertEqual(len(unused_imports(self._module(10, 5))), 5)

    def test_small_modules_are_never_treated_as_shims(self):
        """Below 5 imports there is not enough evidence to infer intent."""
        self.assertEqual(unused_imports("import os\nimport sys\n\nprint(os)\n"),
                         ["Unused import 'sys'"])

    def test_init_files_remain_exempt_regardless(self):
        self.assertEqual(unused_imports(self._module(6, 5), "pkg/__init__.py"), [])


class TestTsxQuotesAndEmbeddedStrings(unittest.TestCase):
    """Dogfood regressions: JSX double-quoted props and JS strings inside Python."""

    def test_tsx_jsx_double_quoted_attributes_do_not_trigger_quote_drift(self):
        import slop_models
        lines = [f"import x{i} from './m{i}';" for i in range(12)]
        lines += [f'<div className="p-{i}" aria-label="item {i}" data-id="id-{i}" />' for i in range(6)]
        findings = []
        slop_models.check_formatting_consistency("\n".join(lines), "frontend/src/App.tsx", findings)
        self.assertFalse(any("quote" in f.message for f in findings))

    def test_tsx_truly_mixed_code_strings_still_flag(self):
        import slop_models
        lines = [f'const a{i} = "val{i}";' for i in range(12)] + [f"const b{i} = 'val{i}';" for i in range(10)]
        findings = []
        slop_models.check_formatting_consistency("\n".join(lines), "frontend/src/App.tsx", findings)
        self.assertTrue(any("quote" in f.message for f in findings))

    def test_python_constant_file_with_embedded_js_is_not_flagged_for_camel_case(self):
        import tempfile
        import drift_detector
        import ts_engine
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        js_blob = "\n".join(f"function renderItem{i}() {{ return {i}; }}" for i in range(8))
        py_src = f'JS_TEMPLATE = """\n{js_blob}\n"""\n'
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / "assets.py"
            target.write_text(py_src, encoding="utf-8")
            rep = drift_detector.DriftDetector(root).analyze_files([target])
        self.assertFalse(any(f.category == "naming_drift" for f in rep.findings))


if __name__ == "__main__":
    unittest.main()
