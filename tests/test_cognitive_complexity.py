#!/usr/bin/env python3
"""Unit tests for SonarSource Cognitive Complexity (src/cognitive_complexity.py).

Verifies the G. Ann Campbell SonarSource Cognitive Complexity specification
across Python, TypeScript, JavaScript, Rust, and Go (plus Java/C/Swift),
including canonical whitepaper examples and `slop_detector` integration.
"""
import json
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import cognitive_complexity as cc  # noqa: E402
import slop_detector as sd  # noqa: E402
import ts_engine  # noqa: E402


def _scores(source: str, lang: str) -> dict[str, int]:
    """Map function name -> cognitive complexity for a source snippet."""
    return {
        str(m["name"]): int(m["cognitive_complexity"])
        for m in cc.function_cognitive_complexity(source, lang)
    }


class TestPythonCognitiveComplexity(unittest.TestCase):
    """Exact SonarSource rules verified on Python AST."""

    def test_empty_and_syntax_error_return_empty(self):
        self.assertEqual(cc.analyze_python(""), [])
        self.assertEqual(cc.analyze_python("def broken(:"), [])

    def test_linear_function_is_zero(self):
        src = (
            "def add(a: int, b: int) -> int:\n"
            "    total = a + b\n"
            "    return total\n"
        )
        self.assertEqual(_scores(src, "python"), {"add": 0})

    def test_nested_loops_and_if_with_unlabeled_break(self):
        src = (
            "def check_primes(limit: int) -> int:\n"
            "    total = 0\n"
            "    for i in range(1, limit + 1):\n"   # +1 (nesting 0)
            "        for j in range(2, i):\n"       # +2 (nesting 1)
            "            if i % j == 0:\n"          # +3 (nesting 2)
            "                break\n"               # +0 (unlabeled break)
            "        total += i\n"
            "    return total\n"
        )
        self.assertEqual(_scores(src, "python"), {"check_primes": 6})

    def test_hybrid_elif_and_else_versus_nested_else_if(self):
        src = (
            "def hybrid_chain(x: int) -> int:\n"
            "    if x == 1:\n"          # +1
            "        return 1\n"
            "    elif x == 2:\n"        # +1 (hybrid: no nesting penalty)
            "        return 2\n"
            "    elif x == 3:\n"        # +1 (hybrid: no nesting penalty)
            "        if x > 0:\n"       # +2 (+1 + nesting 1)
            "            return 3\n"
            "    else:\n"               # +1 (hybrid: no nesting penalty)
            "        return 0\n"
            "\n"
            "def nested_else_if(x: int, y: int) -> int:\n"
            "    if x == 1:\n"          # +1
            "        return 1\n"
            "    else:\n"               # +1 (hybrid, increases nesting to 1)
            "        if y == 2:\n"      # +2 (+1 + nesting 1)
            "            return 2\n"
            "    return 0\n"
        )
        self.assertEqual(
            _scores(src, "python"),
            {"hybrid_chain": 6, "nested_else_if": 4},
        )

    def test_logical_operator_sequences_and_negation(self):
        src = (
            "def homogeneous(a, b, c, d):\n"
            "    return a and b and c and d\n"              # +1
            "\n"
            "def single_switch(a, b, c):\n"
            "    return a and b or c\n"                     # +2
            "\n"
            "def sonarsource_chain(a, b, c, d, e, f):\n"
            "    if a and b and c or d or e and f:\n"       # +1 (if) + 3 (and, or, and) = 4
            "        return 1\n"
            "    return 0\n"
            "\n"
            "def alternating_precedence(a, b, c, d):\n"
            "    return a or b and c or d\n"                # +3 (or, and, or)
            "\n"
            "def negated_group(a, b, c):\n"
            "    return a and not (b and c)\n"              # +2 (`not` breaks sequence)
            "\n"
            "def parenthesized_same_op(a, b, c):\n"
            "    return a and (b and c)\n"                  # +1 (same operator)
        )
        self.assertEqual(
            _scores(src, "python"),
            {
                "homogeneous": 1,
                "single_switch": 2,
                "sonarsource_chain": 4,
                "alternating_precedence": 3,
                "negated_group": 2,
                "parenthesized_same_op": 1,
            },
        )

    def test_match_counted_once_and_increases_nesting(self):
        src = (
            "def get_words(n: int) -> str:\n"
            "    match n:\n"            # +1 ONCE (not per case)
            "        case 1:\n"
            "            return 'one'\n"
            "        case 2:\n"
            "            return 'two'\n"
            "        case 3:\n"
            "            return 'three'\n"
            "        case _:\n"
            "            return 'lots'\n"
            "\n"
            "def match_with_nested_if(n: int, flag: bool) -> int:\n"
            "    match n:\n"            # +1 (nesting 0 -> body nesting 1)
            "        case 1:\n"
            "            if flag:\n"    # +2 (+1 + nesting 1)
            "                return 1\n"
            "        case _:\n"
            "            return 0\n"
        )
        self.assertEqual(
            _scores(src, "python"),
            {"get_words": 1, "match_with_nested_if": 3},
        )

    def test_try_except_else_finally_rules(self):
        src = (
            "def handle(x: int) -> int:\n"
            "    try:\n"                # +0, nesting stays 0
            "        if x > 0:\n"       # +1 (nesting 0)
            "            return x\n"
            "    except ValueError:\n"  # +1 (nesting 0 -> body nesting 1)
            "        if x < 0:\n"       # +2 (+1 + nesting 1)
            "            return -x\n"
            "    else:\n"               # +1 (hybrid -> body nesting 1)
            "        return 0\n"
            "    finally:\n"            # +0, nesting stays 0
            "        if x == 0:\n"      # +1 (nesting 0)
            "            pass\n"
            "    return 0\n"
        )
        self.assertEqual(_scores(src, "python"), {"handle": 6})

    def test_nested_functions_lambdas_and_ternary(self):
        src = (
            "def with_nested_fn(x: int) -> int:\n"
            "    def helper(y: int) -> int:\n"      # +0, nesting becomes 1
            "        if y > 0:\n"                   # +2 (+1 + nesting 1)
            "            return y\n"
            "        return 0\n"
            "    return helper(x)\n"
            "\n"
            "def with_lambda(x: int) -> int:\n"
            "    fn = lambda v: v if v > 0 else -v\n"  # lambda nesting 1 -> ternary +2
            "    return fn(x)\n"
            "\n"
            "def nested_ternary(a: bool, b: bool) -> int:\n"
            "    return 1 if a else (2 if b else 3)\n"  # outer +1, inner +2 = 3
        )
        self.assertEqual(
            _scores(src, "python"),
            {"with_nested_fn": 2, "with_lambda": 2, "nested_ternary": 3},
        )

    def test_direct_recursion_counted_once_flat(self):
        src = (
            "def fib(n: int) -> int:\n"
            "    if n <= 1:\n"                      # +1
            "        return n\n"
            "    return fib(n - 1) + fib(n - 2)\n"  # +1 ONCE (despite 2 calls)
            "\n"
            "class Tree:\n"
            "    def depth(self, node):\n"
            "        if node is None:\n"            # +1
            "            return 0\n"
            "        for child in node:\n"          # +1
            "            self.depth(child)\n"       # +1 ONCE (flat, no nesting penalty)
            "        return 1\n"
        )
        self.assertEqual(_scores(src, "python"), {"fib": 2, "depth": 3})

    def test_python_ast_and_treesitter_parity(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        src = (
            "def parity(a, b, c):\n"
            "    if a and b or c:\n"
            "        return 1\n"
            "    elif a:\n"
            "        return 2\n"
            "    else:\n"
            "        if b:\n"
            "            return 3\n"
            "    for i in range(3):\n"
            "        if i > 1:\n"
            "            return i\n"
            "    return 0\n"
        )
        self.assertEqual(cc.analyze_python(src), cc.analyze_tree_sitter(src, "python"))


class TestMultiLanguageCognitiveComplexity(unittest.TestCase):
    """Verify SonarSource canonical examples across TypeScript, JS, Rust, Go, and Java."""

    def setUp(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter-language-pack unavailable")

    def test_typescript_canonical_examples(self):
        src = (
            "function sumOfPrimes(max: number): number {\n"
            "    let total = 0;\n"
            "    OUT: for (let i = 1; i <= max; ++i) {\n"      # +1
            "        for (let j = 2; j < i; ++j) {\n"          # +2
            "            if (i % j === 0) {\n"                 # +3
            "                continue OUT;\n"                  # +1 (labeled jump)
            "            }\n"
            "        }\n"
            "        total += i;\n"
            "    }\n"
            "    return total;\n"
            "}\n"
            "\n"
            "function getWords(n: number): string {\n"
            "    switch (n) {\n"                               # +1 ONCE
            "        case 1: return 'one';\n"
            "        case 2: return 'two';\n"
            "        case 3: return 'a few';\n"
            "        default: return 'lots';\n"
            "    }\n"
            "}\n"
            "\n"
            "function logicalAndHybrid(a: boolean, b: boolean, c: boolean): number {\n"
            "    if (a && b && c) {\n"                         # +1 (if) + 1 (&&) = 2
            "        return 1;\n"
            "    } else if (a && b || c) {\n"                  # +1 (else if) + 2 (&&, ||) = 3
            "        return 2;\n"
            "    } else {\n"                                   # +1 (else)
            "        return a ? 3 : 4;\n"                      # +2 (ternary at nesting 1)
            "    }\n"
            "}\n"
            "\n"
            "function nullishShorthand(x: number | null, y: number): number {\n"
            "    return x ?? y;\n"                             # 0 (shorthand ignored)
            "}\n"
            "\n"
            "function arrowNesting(xs: number[]): number[] {\n"
            "    return xs.map((x) => {\n"                     # +0, nesting 1
            "        if (x > 0) { return x; }\n"               # +2
            "        return 0;\n"
            "    });\n"
            "}\n"
            "\n"
            "function factorial(n: number): number {\n"
            "    if (n <= 1) return 1;\n"                      # +1
            "    return n * factorial(n - 1);\n"               # +1 (recursion)
            "}\n"
        )
        self.assertEqual(
            _scores(src, "typescript"),
            {
                "sumOfPrimes": 7,
                "getWords": 1,
                "logicalAndHybrid": 8,
                "nullishShorthand": 0,
                "arrowNesting": 2,
                "factorial": 2,
            },
        )

    def test_javascript_canonical_examples(self):
        src = (
            "const arrowTernary = (x) => x > 0 ? 1 : 0;\n"              # +1
            "const arrowNot = (a, b, c) => a && !(b && c);\n"           # +2
            "function tryCatchFinally(x) {\n"
            "    try {\n"                                               # +0
            "        if (x) { return 1; }\n"                            # +1
            "    } catch (e) {\n"                                       # +1 (body nesting 1)
            "        if (e) { return 2; }\n"                            # +2
            "    } finally {\n"                                         # +0
            "        if (x) { console.log(x); }\n"                      # +1
            "    }\n"
            "}\n"
            "function elseBlockIf(a, b) {\n"
            "    if (a) {\n"                                            # +1
            "        return 1;\n"
            "    } else {\n"                                            # +1 (body nesting 1)
            "        if (b) { return 2; }\n"                            # +2
            "    }\n"
            "}\n"
            "function doWhileLoop(x) {\n"
            "    do {\n"                                                # +1
            "        if (x > 0) { x--; }\n"                             # +2
            "    } while (x > 0);\n"
            "}\n"
        )
        self.assertEqual(
            _scores(src, "javascript"),
            {
                "arrowTernary": 1,
                "arrowNot": 2,
                "tryCatchFinally": 5,
                "elseBlockIf": 4,
                "doWhileLoop": 3,
            },
        )

    def test_rust_canonical_examples(self):
        src = (
            "fn sum_of_primes(max: i32) -> i32 {\n"
            "    let mut total = 0;\n"
            "    'outer: for i in 1..=max {\n"                 # +1
            "        for j in 2..i {\n"                        # +2
            "            if i % j == 0 {\n"                    # +3
            "                continue 'outer;\n"               # +1 (labeled continue)
            "            }\n"
            "        }\n"
            "        total += i;\n"
            "    }\n"
            "    total\n"
            "}\n"
            "\n"
            "fn match_words(n: i32) -> &'static str {\n"
            "    match n {\n"                                  # +1 ONCE
            "        1 => \"one\",\n"
            "        2 => \"two\",\n"
            "        _ => \"lots\",\n"
            "    }\n"
            "}\n"
            "\n"
            "fn closure_and_logic(a: bool, b: bool, c: bool) -> i32 {\n"
            "    let f = |x: bool| {\n"                        # nesting +1
            "        if x && a || b {\n"                       # +2 (if) + 2 (&&, ||) = 4
            "            1\n"
            "        } else {\n"                               # +1 (else)
            "            0\n"
            "        }\n"
            "    };\n"
            "    f(c)\n"
            "}\n"
            "\n"
            "fn fib(n: i32) -> i32 {\n"
            "    if n <= 1 { return n; }\n"                    # +1
            "    fib(n - 1) + fib(n - 2)\n"                    # +1 (recursion once)
            "}\n"
            "\n"
            "fn unlabeled_loop_break(x: i32) -> i32 {\n"
            "    loop {\n"                                     # +1
            "        break x;\n"                               # +0 (value break, not labeled!)
            "    }\n"
            "}\n"
        )
        self.assertEqual(
            _scores(src, "rust"),
            {
                "sum_of_primes": 7,
                "match_words": 1,
                "closure_and_logic": 5,
                "fib": 2,
                "unlabeled_loop_break": 1,
            },
        )

    def test_go_canonical_examples(self):
        src = (
            "package main\n"
            "\n"
            "func sumOfPrimes(max int) int {\n"
            "    total := 0\n"
            "OUT:\n"
            "    for i := 1; i <= max; i++ {\n"                # +1
            "        for j := 2; j < i; j++ {\n"               # +2
            "            if i%j == 0 {\n"                      # +3
            "                continue OUT\n"                   # +1
            "            }\n"
            "        }\n"
            "        total += i\n"
            "    }\n"
            "    return total\n"
            "}\n"
            "\n"
            "func getWords(n int) string {\n"
            "    switch n {\n"                                 # +1 ONCE
            "    case 1:\n"
            "        return \"one\"\n"
            "    case 2:\n"
            "        return \"two\"\n"
            "    default:\n"
            "        return \"lots\"\n"
            "    }\n"
            "}\n"
            "\n"
            "func hybridAndGoto(a, b, c bool) int {\n"
            "    if a && b || c {\n"                           # +1 + 2 = 3
            "        return 1\n"
            "    } else if b {\n"                              # +1
            "        return 2\n"
            "    } else {\n"                                   # +1
            "        if c {\n"                                 # +2
            "            goto DONE\n"                          # +1
            "        }\n"
            "    }\n"
            "DONE:\n"
            "    return 0\n"
            "}\n"
            "\n"
            "type Node struct{ Next *Node }\n"
            "func (n *Node) count() int {\n"
            "    if n == nil { return 0 }\n"                   # +1
            "    return 1 + n.count()\n"                       # +1 (receiver recursion)
            "}\n"
        )
        self.assertEqual(
            _scores(src, "go"),
            {
                "sumOfPrimes": 7,
                "getWords": 1,
                "hybridAndGoto": 8,
                "count": 2,
            },
        )

    def test_java_whitepaper_overridden_symbol_from_equals_19(self):
        """G. Ann Campbell whitepaper canonical example: Cognitive Complexity = 19."""
        src = (
            "class Resolver {\n"
            "    MethodJavaSymbol overriddenSymbolFrom(ClassJavaType classType) {\n"
            "        if (classType.isUnknown()) {\n"                           # +1
            "            return Symbols.unknownMethodSymbol;\n"
            "        }\n"
            "        boolean unknownFound = false;\n"
            "        List<JavaSymbol> symbols = classType.getSymbol().members().lookup(name);\n"
            "        for (JavaSymbol overrideSymbol : symbols) {\n"            # +1
            "            if (overrideSymbol.isKind(JavaSymbol.MTH)\n"          # +2
            "                && !overrideSymbol.isStatic()) {\n"               # +1
            "                MethodJavaSymbol methodJavaSymbol = (MethodJavaSymbol) overrideSymbol;\n"
            "                if (canOverride(methodJavaSymbol)) {\n"           # +3
            "                    Boolean overriding = checkOverridingParameters(methodJavaSymbol, classType);\n"
            "                    if (overriding == null) {\n"                  # +4
            "                        if (!unknownFound) {\n"                   # +5
            "                            unknownFound = true;\n"
            "                        }\n"
            "                    } else if (overriding) {\n"                   # +1
            "                        return methodJavaSymbol;\n"
            "                    }\n"
            "                }\n"
            "            }\n"
            "        }\n"
            "        if (unknownFound) {\n"                                    # +1
            "            return Symbols.unknownMethodSymbol;\n"
            "        }\n"
            "        return null;\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(_scores(src, "java"), {"overriddenSymbolFrom": 19})

    def test_ruby_case_else_matches_other_languages_and_keeps_if_else_hybrid(self):
        src = (
            "def get_words(n)\n"
            "  case n\n"                        # +1 ONCE (else is default arm, +0)
            "  when 1 then 'one'\n"
            "  when 2 then 'two'\n"
            "  else 'lots'\n"
            "  end\n"
            "end\n"
            "def case_with_nested_ifs(n, flag)\n"
            "  case n\n"                        # +1 (nesting 0)
            "  when 1\n"
            "    if flag then 1 end\n"          # +2 (+1 + nesting 1)
            "  else\n"                          # +0 (body still at nesting 1)
            "    if flag then 2 end\n"          # +2 (+1 + nesting 1)
            "  end\n"
            "end\n"
            "def case_match_words(x)\n"
            "  case x\n"                        # +1 ONCE (Ruby 3 pattern match)
            "  in 1 then 'one'\n"
            "  else 'other'\n"
            "  end\n"
            "end\n"
            "def if_elsif_else(x)\n"
            "  if x == 1 then 1\n"              # +1
            "  elsif x == 2 then 2\n"           # +1 (hybrid)
            "  else 0\n"                        # +1 (hybrid)
            "  end\n"
            "end\n"
        )
        self.assertEqual(
            _scores(src, "ruby"),
            {"get_words": 1, "case_with_nested_ifs": 5, "case_match_words": 1, "if_elsif_else": 3},
        )


class TestSlopDetectorCognitiveIntegration(unittest.TestCase):
    """Cognitive complexity integrates cleanly into slop_detector and .ai/config.json."""

    @staticmethod
    def _nested_if_fn(depth: int) -> str:
        """Build a Python function with `depth` nested ifs (cog = depth*(depth+1)/2)."""
        lines = ["def deeply_nested(x: int) -> int:"]
        for d in range(depth):
            lines.append("    " * (d + 1) + f"if x > {d}:")
        lines.append("    " * (depth + 1) + "return 1")
        lines.append("    return 0")
        return "\n".join(lines) + "\n"

    def test_default_threshold_15_boundary(self):
        # depth=5 => cognitive complexity 1+2+3+4+5 = 15 (exactly at limit => clean)
        out_at: list = []
        sd.check_function_metrics(self._nested_if_fn(5), "python", "m.py", out_at)
        cog_at = [f for f in out_at if "cognitive complexity" in f.message]
        self.assertEqual(cog_at, [], "cognitive complexity 15 must pass default limit 15")

        # depth=6 => cognitive complexity 1+2+3+4+5+6 = 21 (> 15 => flagged)
        out_over: list = []
        sd.check_function_metrics(self._nested_if_fn(6), "python", "m.py", out_over)
        cog_over = [f for f in out_over if "cognitive complexity" in f.message]
        self.assertEqual(len(cog_over), 1)
        self.assertEqual(cog_over[0].category, "complexity")
        self.assertEqual(cog_over[0].severity, "medium")
        self.assertIn("21 (> 15)", cog_over[0].message)

    def test_config_override_controls_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / ".ai").mkdir()
            (root / ".ai" / "config.json").write_text(
                json.dumps({"complexity": {"max_cognitive_complexity": 5}})
            )
            # depth=3 => cognitive complexity 1+2+3 = 6 (> 5)
            (root / "app.py").write_text(self._nested_if_fn(3))
            rep = sd.PythonSlopDetector(root, {}).analyze_files([root / "app.py"])
            cog = [f for f in rep.findings if "cognitive complexity" in f.message]
            self.assertEqual(len(cog), 1)
            self.assertIn("6 (> 5)", cog[0].message)

    def test_typescript_cognitive_complexity_flagged_in_universal_detector(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # 6 nested ifs => cognitive complexity 21 (> 15)
            src = (
                "export function complexTs(x: number): number {\n"
                "  if (x > 0) {\n"
                "    if (x > 1) {\n"
                "      if (x > 2) {\n"
                "        if (x > 3) {\n"
                "          if (x > 4) {\n"
                "            if (x > 5) { return 1; }\n"
                "          }\n"
                "        }\n"
                "      }\n"
                "    }\n"
                "  }\n"
                "  return 0;\n"
                "}\n"
            )
            (root / "app.ts").write_text(src)
            rep = sd.UniversalSlopDetector(root).analyze_files([root / "app.ts"])
            cog = [f for f in rep.findings if "cognitive complexity" in f.message]
            self.assertEqual(len(cog), 1)
            self.assertIn("21 (> 15)", cog[0].message)


if __name__ == "__main__":
    unittest.main()
