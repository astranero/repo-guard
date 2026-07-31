#!/usr/bin/env python3
"""Tests for the tree-sitter multi-language engine (src/ts_engine.py)."""
import unittest
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "src"))
import ts_engine  # noqa: E402


class TestStyleOf(unittest.TestCase):
    def test_single_lowercase_word_is_neutral(self):
        # A bare lowercase word is ambiguous (valid in any convention) → 'lower'.
        self.assertEqual(ts_engine.style_of("main"), "lower")
        self.assertEqual(ts_engine.style_of("rpad"), "lower")

    def test_snake_multi_word(self):
        self.assertEqual(ts_engine.style_of("do_the_thing"), "snake_case")

    def test_camel(self):
        self.assertEqual(ts_engine.style_of("getUserName"), "camelCase")

    def test_pascal(self):
        self.assertEqual(ts_engine.style_of("MyClass"), "PascalCase")

    def test_dunder_single_word_is_neutral(self):
        self.assertEqual(ts_engine.style_of("__init__"), "lower")

    def test_lower_allowed_in_every_language(self):
        for lang in ("go", "typescript", "rust", "python"):
            self.assertIn("lower", ts_engine.allowed_styles(lang))

    def test_empty(self):
        self.assertEqual(ts_engine.style_of(""), "other")


class TestExtraction(unittest.TestCase):
    def setUp(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter-language-pack not installed")

    def test_python(self):
        sym = ts_engine.extract_symbols("def foo_bar():\n pass\nclass MyC:\n def m(self): pass\n", "python")
        fnames = {n for n, _, _ in sym["functions"]}
        cnames = {n for n, _, _ in sym["classes"]}
        self.assertEqual(fnames, {"foo_bar", "m"})
        self.assertEqual(cnames, {"MyC"})  # module root must NOT leak in as a class

    def test_rust_snake(self):
        funcs = ts_engine.extract_functions("pub fn do_it(){}\nfn run(){}\n", "rust")
        styles = {n: s for n, _, s in funcs}
        self.assertEqual(styles["do_it"], "snake_case")
        self.assertEqual(styles["run"], "lower")  # single word — neutral
        # None are foreign to Rust (no camelCase).
        self.assertNotIn("camelCase", styles.values())

    def test_go_mixedcaps(self):
        funcs = ts_engine.extract_functions("func GetUser(){}\nfunc doIt(){}\n", "go")
        styles = {n: s for n, _, s in funcs}
        self.assertEqual(styles["GetUser"], "PascalCase")
        self.assertEqual(styles["doIt"], "camelCase")

    def test_c_nested_declarator(self):
        funcs = ts_engine.extract_functions("int do_thing(int a){ return a; }\n", "c")
        self.assertIn("do_thing", {n for n, _, _ in funcs})

    def test_language_for_ext(self):
        self.assertEqual(ts_engine.language_for_ext(".ts"), "typescript")
        self.assertEqual(ts_engine.language_for_ext(".RS"), "rust")
        self.assertIsNone(ts_engine.language_for_ext(".zzz"))

    def test_never_raises(self):
        # Garbage / empty / unknown must return empty, not raise.
        self.assertEqual(ts_engine.extract_symbols("def (((", "python")["functions"], [])
        self.assertEqual(ts_engine.extract_symbols("", "python")["functions"], [])
        self.assertEqual(ts_engine.extract_symbols("x", None)["functions"], [])


if __name__ == "__main__":
    unittest.main()
