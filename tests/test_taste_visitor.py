#!/usr/bin/env python3
"""Coverage for the libcst visitor — taste_extractor's data-collection core.

Every convention the tool emits is computed from the counters this visitor
fills, so a miscount here is invisible downstream: the profile still looks
plausible, just wrong. The conventions themselves were covered by
`test_thresholds_taste.py`; this covers the layer that feeds them.

Each test asserts the exact counter value, not merely that a counter moved.
"""
import pathlib
import sys
import tempfile
import unittest
from collections import Counter, defaultdict

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import taste_extractor as te  # noqa: E402


def stats_for(source: str, filename: str = "m.py") -> dict:
    """Run the visitor over `source` and return the raw statistics table."""
    root = pathlib.Path(tempfile.mkdtemp())
    path = root / filename
    path.write_text(source)
    ex = te.PythonConventionExtractor(root)
    ex._stats = defaultdict(Counter)
    ex._analyze_file(path)
    return ex._stats


class TestImportClassification(unittest.TestCase):
    """`node.relative` splits absolute from relative; both feed the ratio that
    decides the headline "prefer absolute imports" convention."""

    def test_plain_import_counts_as_absolute(self):
        s = stats_for("import os\n")
        self.assertEqual(s['imports']['absolute'], 1)
        self.assertEqual(s['imports']['relative'], 0)

    def test_from_import_counts_as_absolute(self):
        s = stats_for("from os import path\n")
        self.assertEqual(s['imports']['absolute'], 1)
        self.assertEqual(s['imports']['relative'], 0)

    def test_single_dot_relative_import(self):
        s = stats_for("from . import sibling\n")
        self.assertEqual(s['imports']['relative'], 1)
        self.assertEqual(s['imports']['absolute'], 0)

    def test_double_dot_relative_import(self):
        s = stats_for("from ..pkg import thing\n")
        self.assertEqual(s['imports']['relative'], 1)
        self.assertEqual(s['imports']['absolute'], 0)

    def test_mixed_file_counts_each_kind(self):
        s = stats_for("import os\nfrom sys import argv\nfrom . import x\n")
        self.assertEqual(s['imports']['absolute'], 2)
        self.assertEqual(s['imports']['relative'], 1)


class TestStarImports(unittest.TestCase):
    """`node.names and isinstance(node.names, cst.ImportStar)` — a named-import
    list is truthy too, so the isinstance check is what distinguishes them."""

    def test_star_import_is_counted(self):
        self.assertEqual(stats_for("from os import *\n")['imports']['star_imports'], 1)

    def test_named_import_is_not_a_star_import(self):
        self.assertEqual(stats_for("from os import path\n")['imports']['star_imports'], 0)

    def test_multiple_named_imports_are_not_star_imports(self):
        s = stats_for("from os import path, sep, curdir\n")
        self.assertEqual(s['imports']['star_imports'], 0)
        self.assertEqual(s['imports']['absolute'], 1)

    def test_relative_star_import_counts_as_both(self):
        s = stats_for("from . import *\n")
        self.assertEqual(s['imports']['star_imports'], 1)
        self.assertEqual(s['imports']['relative'], 1)


class TestStdlibClassification(unittest.TestCase):
    """`node.module and not node.relative` gates stdlib/third-party tallying."""

    def test_stdlib_module_is_recognised(self):
        s = stats_for("from os import path\n")
        self.assertEqual(s['imports']['stdlib'], 1)
        self.assertEqual(s['imports']['third_party'], 0)

    def test_third_party_module_is_recognised(self):
        s = stats_for("from requests import get\n")
        self.assertEqual(s['imports']['third_party'], 1)
        self.assertEqual(s['imports']['stdlib'], 0)

    def test_relative_import_is_neither(self):
        """A relative import has no distinguishable origin — count neither."""
        s = stats_for("from .local import thing\n")
        self.assertEqual(s['imports']['stdlib'], 0)
        self.assertEqual(s['imports']['third_party'], 0)

    def test_bare_relative_import_has_no_module(self):
        s = stats_for("from . import sibling\n")
        self.assertEqual(s['imports']['stdlib'], 0)
        self.assertEqual(s['imports']['third_party'], 0)


class TestAssertionCounting(unittest.TestCase):
    """Assertions are only counted in test files, and only for `assert*` calls.

    This feeds the mock-to-assertion ratio, so an over-count silently relaxes
    the mocking check for everyone.
    """

    def test_bare_assert_statement_in_a_test_file(self):
        s = stats_for("def test_a():\n    assert True\n", "test_m.py")
        self.assertEqual(s['test_patterns']['assertions'], 1)

    def test_self_dotted_unittest_assertion(self):
        s = stats_for("class T:\n    def test_a(self):\n        self.assertEqual(1, 1)\n",
                      "test_m.py")
        self.assertEqual(s['test_patterns']['assertions'], 1)

    def test_bare_named_unittest_assertion(self):
        s = stats_for("def test_a():\n    assertEqual(1, 1)\n", "test_m.py")
        self.assertEqual(s['test_patterns']['assertions'], 1)

    def test_non_assert_call_is_not_counted(self):
        s = stats_for("def test_a():\n    self.setUp()\n    helper(1)\n", "test_m.py")
        self.assertEqual(s['test_patterns']['assertions'], 0)

    def test_calls_in_a_non_test_file_are_ignored(self):
        s = stats_for("def f():\n    obj.assertEqual(1, 1)\n", "app.py")
        self.assertEqual(s['test_patterns']['assertions'], 0)

    def test_several_assertions_are_each_counted(self):
        src = ("class T:\n    def test_a(self):\n"
               "        self.assertEqual(1, 1)\n"
               "        self.assertTrue(True)\n"
               "        assert 1 == 1\n")
        self.assertEqual(stats_for(src, "test_m.py")['test_patterns']['assertions'], 3)


class TestFileRoleClassification(unittest.TestCase):
    """Filename decides which structure counter moves — the branches are
    mutually exclusive, so each needs its own case."""

    def test_test_prefix(self):
        self.assertEqual(stats_for("x = 1\n", "test_m.py")['structure']['test_file_prefix'], 1)

    def test_test_suffix(self):
        self.assertEqual(stats_for("x = 1\n", "m_test.py")['structure']['test_file_suffix'], 1)

    def test_init_file(self):
        self.assertEqual(stats_for("x = 1\n", "__init__.py")['structure']['init_files'], 1)

    def test_conftest_file(self):
        self.assertEqual(stats_for("x = 1\n", "conftest.py")['structure']['conftest_files'], 1)

    def test_ordinary_module_moves_no_role_counter(self):
        s = stats_for("x = 1\n", "app.py")
        for key in ('test_file_prefix', 'test_file_suffix', 'init_files', 'conftest_files'):
            self.assertEqual(s['structure'][key], 0, key)


class TestUnittestDetection(unittest.TestCase):
    """Both `import unittest` and `from unittest import ...` must register."""

    def test_plain_import_form(self):
        s = stats_for("import unittest\n", "test_m.py")
        self.assertEqual(s['test_patterns']['unittest_usage'], 1)

    def test_from_import_form(self):
        s = stats_for("from unittest import TestCase\n", "test_m.py")
        self.assertEqual(s['test_patterns']['unittest_usage'], 1)

    def test_submodule_import_form(self):
        s = stats_for("from unittest.mock import patch\n", "test_m.py")
        self.assertEqual(s['test_patterns']['unittest_usage'], 1)

    def test_pytest_only_file_does_not_register_unittest(self):
        s = stats_for("import pytest\n", "test_m.py")
        self.assertEqual(s['test_patterns']['unittest_usage'], 0)


class TestNamingCounters(unittest.TestCase):
    """Function/class naming counters feed the two headline naming conventions."""

    def test_snake_case_function(self):
        s = stats_for("def do_thing():\n    pass\n")
        self.assertEqual(s['naming']['snake_case_functions'], 1)
        self.assertEqual(s['naming']['public_functions'], 1)
        self.assertEqual(s['naming']['private_functions'], 0)

    def test_private_function_is_tallied_separately(self):
        s = stats_for("def _helper():\n    pass\n")
        self.assertEqual(s['naming']['private_functions'], 1)
        self.assertEqual(s['naming']['public_functions'], 0)

    def test_pascal_case_class(self):
        s = stats_for("class MyThing:\n    pass\n")
        self.assertEqual(s['naming']['pascal_case_classes'], 1)

    def test_snake_case_class_is_counted_as_a_deviation(self):
        s = stats_for("class my_thing:\n    pass\n")
        self.assertEqual(s['naming']['snake_case_classes'], 1)
        self.assertEqual(s['naming']['pascal_case_classes'], 0)


class TestErrorHandlingCounters(unittest.TestCase):
    def test_try_and_bare_except(self):
        s = stats_for("try:\n    f()\nexcept:\n    pass\n")
        self.assertEqual(s['error_handling']['try_blocks'], 1)
        self.assertEqual(s['error_handling']['bare_except'], 1)

    def test_typed_except_is_not_bare(self):
        s = stats_for("try:\n    f()\nexcept ValueError:\n    pass\n")
        self.assertEqual(s['error_handling']['try_blocks'], 1)
        self.assertEqual(s['error_handling']['bare_except'], 0)

    def test_named_exception_type_is_recorded(self):
        s = stats_for("try:\n    f()\nexcept KeyError:\n    pass\n")
        self.assertEqual(s['error_handling']['except_KeyError'], 1)


if __name__ == "__main__":
    unittest.main()
