#!/usr/bin/env python3
"""Function-name resolution across languages.

Every one of these bugs was found by running on real repositories, not by the
unit suite — the suite was green throughout. They share a failure mode: the
tool still produced findings, but attributed them to a symbol that does not
exist, so a reader could not act on the report.
"""
import pathlib
import sys
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import ts_engine as ts  # noqa: E402


class TestCFunctionNamesAreNotReturnTypes(unittest.TestCase):
    """C has no `name` field on `function_definition` — the name lives under
    `declarator`. Taking the first identifier instead yielded the RETURN TYPE:
    23 of sds.c's 45 functions all reported as 'sds'.
    """

    def test_pointer_return_type_is_not_mistaken_for_the_name(self):
        names = [n for n, _, _ in ts.extract_functions(
            "sds *sdssplitargs(const char *line, int *argc) {\n"
            "    return NULL;\n}\n", "c")]
        self.assertEqual(names, ["sdssplitargs"])

    def test_plain_return_type(self):
        names = [n for n, _, _ in ts.extract_functions(
            "int hex_digit_to_int(char c) {\n    return 0;\n}\n", "c")]
        self.assertEqual(names, ["hex_digit_to_int"])

    def test_double_pointer_return_type(self):
        names = [n for n, _, _ in ts.extract_functions(
            "char **split_lines(char *s) {\n    return 0;\n}\n", "c")]
        self.assertEqual(names, ["split_lines"])

    def test_struct_return_type(self):
        names = [n for n, _, _ in ts.extract_functions(
            "struct token *next_token(struct lexer *lx) {\n    return 0;\n}\n", "c")]
        self.assertEqual(names, ["next_token"])

    def test_parameters_are_counted_through_the_declarator(self):
        """C nests `parameter_list` inside `function_declarator`, so a
        direct-children scan reported 0 params for every C function and the
        max-parameters rule never fired for the language at all."""
        for src, want in [
            ("int f(void) { return 0; }\n", 0),
            ("int f(int a) { return 0; }\n", 1),
            ("int f(int a, int b, char *c) { return 0; }\n", 3),
            ("sds *g(const char *line, int *argc) { return 0; }\n", 2),
        ]:
            with self.subTest(src=src):
                self.assertEqual(ts.function_metrics(src, "c")[0]["params"], want)

    def test_several_functions_get_distinct_names(self):
        src = ("sds sdscatlen(sds s, const void *t, size_t len) {\n    return s;\n}\n"
               "sds sdsnew(const char *init) {\n    return 0;\n}\n"
               "void sdsfree(sds s) {\n    return;\n}\n")
        self.assertEqual(sorted(n for n, _, _ in ts.extract_functions(src, "c")),
                         ["sdscatlen", "sdsfree", "sdsnew"])

    def test_metrics_carry_the_same_corrected_names(self):
        m = ts.function_metrics(
            "sds *sdssplitargs(const char *line, int *argc) {\n"
            "    if (line) { return NULL; }\n    return NULL;\n}\n", "c")
        self.assertEqual([f["name"] for f in m], ["sdssplitargs"])
        self.assertEqual(m[0]["params"], 2)

    def test_cpp_method_definition(self):
        names = [n for n, _, _ in ts.extract_functions(
            "int Parser::parse(const char *s) {\n    return 0;\n}\n", "cpp")]
        # The qualified form is kept deliberately: `parse` alone would collide
        # with every other class's `parse` in a clone or naming report.
        self.assertEqual(names, ["Parser::parse"])


class TestNamedFunctionExpressions(unittest.TestCase):
    """`const f = () => {}` dominates modern JS/TS. Recognising only
    `function_declaration` left ky's `index.ts` reporting ZERO functions.
    """

    ARROW = "const createInstance = (a, b) => {\n    return a + b;\n};\n"

    def test_arrow_function_bound_to_a_const_is_a_declaration(self):
        self.assertEqual([n for n, _, _ in ts.extract_functions(self.ARROW, "typescript")],
                         ["createInstance"])

    def test_function_expression_bound_to_a_const(self):
        names = [n for n, _, _ in ts.extract_functions(
            "export const helper = function (y) { return y; };\n", "typescript")]
        self.assertEqual(names, ["helper"])

    def test_object_property_arrow_is_named_by_its_key(self):
        names = [n for n, _, _ in ts.extract_functions(
            "const handlers = { onClick: () => 1 };\n", "typescript")]
        self.assertEqual(names, ["onClick"])

    def test_anonymous_inline_callback_is_not_a_declaration(self):
        """`xs.map(x => x * 2)` is an expression, not a declared function.

        Counting it would flood naming statistics and clone detection with
        entries no reader could act on.
        """
        self.assertEqual(ts.extract_functions(
            "const doubled = [1, 2].map(x => x * 2);\n", "typescript"), [])

    def test_arrow_metrics_are_measured_not_skipped(self):
        m = ts.function_metrics(
            "const f = (a, b) => {\n"
            "    if (a) { return a; }\n"
            "    return b;\n"
            "};\n", "typescript")
        self.assertEqual(len(m), 1)
        self.assertEqual(m[0]["name"], "f")
        self.assertEqual(m[0]["params"], 2)
        self.assertEqual(m[0]["complexity"], 2)

    def test_arrows_participate_in_clone_detection(self):
        sigs = ts.function_signatures(self.ARROW, "typescript",
                                      min_lines=1, min_tokens=1)
        self.assertEqual([s["name"] for s in sigs], ["createInstance"])

    def test_javascript_too(self):
        self.assertEqual([n for n, _, _ in ts.extract_functions(
            "const go = () => {\n    return 1;\n};\n", "javascript")], ["go"])


class TestKeywordTokensAreNotFunctions(unittest.TestCase):
    """`FUNC_TYPES` contains 'function' for grammars whose function node is
    named that — but in JS/TS the `function` KEYWORD is also a node of type
    'function'. Every keyword was counted as a 1-line, complexity-1 function
    named '?', inflating counts and polluting metrics.
    """

    def test_no_unnamed_phantom_functions(self):
        src = ("function classic(z) { return z; }\n"
               "const helper = function (y) { return y; };\n")
        m = ts.function_metrics(src, "typescript")
        # Traversal order is not source order, so compare as a set.
        self.assertEqual(sorted(f["name"] for f in m), ["classic", "helper"])
        self.assertNotIn("?", [f["name"] for f in m])

    def test_count_matches_the_declarations_present(self):
        src = ("function a() { return 1; }\n"
               "function b() { return 2; }\n"
               "function c() { return 3; }\n")
        self.assertEqual(len(ts.function_metrics(src, "typescript")), 3)

    def test_javascript_keyword_is_also_excluded(self):
        m = ts.function_metrics("function f() { return 1; }\n", "javascript")
        self.assertEqual([x["name"] for x in m], ["f"])


class TestOtherLanguagesUnaffected(unittest.TestCase):
    """The declarator walk and the expression handling must not disturb the
    languages that already worked."""

    CASES = [
        ("python", "def do_thing(a, b):\n    return a\n", ["do_thing"]),
        ("go", "func DoThing(a int) int {\n    return a\n}\n", ["DoThing"]),
        ("rust", "fn do_thing(a: u32) -> u32 {\n    a\n}\n", ["do_thing"]),
        ("java", "class K { int doThing(int a) { return a; } }\n", ["doThing"]),
        ("ruby", "def do_thing(a)\n  a\nend\n", ["do_thing"]),
    ]

    def test_declaration_names_are_unchanged(self):
        for lang, src, expected in self.CASES:
            with self.subTest(lang=lang):
                self.assertEqual(
                    [n for n, _, _ in ts.extract_functions(src, lang)], expected)


if __name__ == "__main__":
    unittest.main()
