#!/usr/bin/env python3
"""Systematic boundary coverage for taste_extractor (16.3% of all mutation sites).

`_compute_conventions` is driven directly by seeding `_stats`, which pins each
ratio to an exact value instead of hoping a hand-written fixture lands on the
boundary. Confidence values are asserted exactly — they are the arithmetic most
likely to be silently wrong, and a "confidence is a float" assertion catches
nothing.
"""
import pathlib
import sys
import tempfile
import unittest
from collections import Counter, defaultdict

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import taste_extractor as te  # noqa: E402


def conventions_for(**sections):
    """Run _compute_conventions over a hand-seeded statistics table."""
    ex = te.PythonConventionExtractor(pathlib.Path("/nonexistent"))
    stats = defaultdict(Counter)
    for section, counts in sections.items():
        stats[section] = Counter(counts)
    ex._stats = stats
    ex._compute_conventions()
    return ex.conventions


def patterns(convs):
    return [c.pattern for c in convs]


def by_pattern(convs, needle):
    hits = [c for c in convs if needle in c.pattern]
    return hits[0] if hits else None


class TestImportRatioThresholds(unittest.TestCase):
    """`abs_ratio > 0.5` claims absolute; `< 0.3` claims relative; between = neither."""

    def test_absolute_boundary_triple(self):
        for absolute, relative, expected in [(4, 6, False), (5, 5, False), (6, 4, True)]:
            convs = conventions_for(imports={"absolute": absolute, "relative": relative})
            got = any("absolute imports" in p for p in patterns(convs))
            self.assertEqual(got, expected, f"{absolute}/{absolute + relative}")

    def test_relative_boundary_triple(self):
        for absolute, relative, expected in [(2, 8, True), (3, 7, False), (4, 6, False)]:
            convs = conventions_for(imports={"absolute": absolute, "relative": relative})
            got = any("relative imports" in p for p in patterns(convs))
            self.assertEqual(got, expected, f"ratio {absolute / 10}")

    def test_ambiguous_band_claims_nothing(self):
        # 0.3 <= ratio <= 0.5 is not enough evidence for either convention.
        for absolute in (3, 4, 5):
            convs = conventions_for(imports={"absolute": absolute,
                                             "relative": 10 - absolute})
            self.assertEqual([p for p in patterns(convs) if "import" in p.lower()], [],
                             f"absolute={absolute}")

    def test_confidence_equals_the_measured_ratio(self):
        c = by_pattern(conventions_for(imports={"absolute": 8, "relative": 2}),
                       "absolute imports")
        self.assertEqual(c.confidence, 0.8)
        self.assertEqual(c.sample_count, 8)
        self.assertEqual(c.total_count, 10)

    def test_relative_confidence_is_the_complement(self):
        c = by_pattern(conventions_for(imports={"absolute": 1, "relative": 9}),
                       "relative imports")
        self.assertEqual(c.confidence, 0.9)
        self.assertEqual(c.sample_count, 9)

    def test_zero_imports_produces_no_import_convention(self):
        convs = conventions_for(imports={"absolute": 0, "relative": 0})
        self.assertEqual([p for p in patterns(convs) if "import" in p.lower()], [])


class TestStarImportThresholds(unittest.TestCase):
    """Confidence is `min(0.95, star / max(1, total))` — the cap matters."""

    def test_confidence_is_capped_at_point_nine_five(self):
        c = by_pattern(conventions_for(
            imports={"absolute": 1, "relative": 0, "star_imports": 50}), "import *")
        self.assertEqual(c.confidence, 0.95)

    def test_uncapped_confidence_is_the_raw_ratio(self):
        c = by_pattern(conventions_for(
            imports={"absolute": 8, "relative": 2, "star_imports": 5}), "import *")
        self.assertEqual(c.confidence, 0.5)

    def test_no_star_imports_no_convention(self):
        convs = conventions_for(imports={"absolute": 8, "relative": 2, "star_imports": 0})
        self.assertIsNone(by_pattern(convs, "import *"))


class TestNamingThresholds(unittest.TestCase):
    """snake_case functions `> 0.7`; PascalCase classes `> 0.9`."""

    def test_function_naming_triple(self):
        # total_funcs = public_functions + private_functions
        for snake, expected in [(7, False), (8, True), (10, True)]:
            convs = conventions_for(naming={"snake_case_functions": snake,
                                            "public_functions": 10,
                                            "private_functions": 0})
            got = any("snake_case for function" in p for p in patterns(convs))
            self.assertEqual(got, expected, f"{snake}/10 snake_case")

    def test_class_naming_triple(self):
        # total_classes = pascal_case_classes + snake_case_classes
        for pascal, expected in [(9, False), (10, True)]:
            convs = conventions_for(naming={"pascal_case_classes": pascal,
                                            "snake_case_classes": 10 - pascal})
            got = any("PascalCase for class" in p for p in patterns(convs))
            self.assertEqual(got, expected, f"{pascal}/10 PascalCase")

    def test_class_naming_is_stricter_than_function_naming(self):
        """0.8 satisfies the function rule but not the stricter class rule."""
        convs = conventions_for(naming={"snake_case_functions": 8,
                                        "public_functions": 10, "private_functions": 0,
                                        "pascal_case_classes": 8,
                                        "snake_case_classes": 2})
        self.assertTrue(any("snake_case for function" in p for p in patterns(convs)))
        self.assertFalse(any("PascalCase for class" in p for p in patterns(convs)))

    def test_constant_confidence_step_at_five(self):
        for n, want in [(5, 0.60), (6, 0.85)]:
            c = by_pattern(conventions_for(naming={"constants": n}), "UPPER_SNAKE_CASE")
            self.assertEqual(c.confidence, want, f"{n} constants")

    def test_zero_constants_no_convention(self):
        self.assertIsNone(by_pattern(conventions_for(naming={"constants": 0}),
                                     "UPPER_SNAKE_CASE"))


class TestErrorHandlingThresholds(unittest.TestCase):
    """bare-except confidence `min(0.95, bare/try)`; custom-exception step at 3."""

    def test_bare_except_confidence_is_capped(self):
        c = by_pattern(conventions_for(
            error_handling={"try_blocks": 2, "bare_except": 10}), "bare 'except:'")
        self.assertEqual(c.confidence, 0.95)

    def test_bare_except_confidence_below_the_cap(self):
        c = by_pattern(conventions_for(
            error_handling={"try_blocks": 10, "bare_except": 4}), "bare 'except:'")
        self.assertEqual(c.confidence, 0.4)

    def test_custom_exception_confidence_step_at_three(self):
        # custom_exc sums every `except_<Name>` key except the two catch-alls.
        for n, want in [(3, 0.50), (4, 0.75)]:
            stats = {"try_blocks": 10, "except_ValueError": n}
            c = by_pattern(conventions_for(error_handling=stats), "custom exception")
            self.assertEqual(c.confidence, want, f"{n} custom exceptions")

    def test_broad_catches_are_excluded_from_the_custom_count(self):
        """`except Exception` is the opposite of a domain-specific exception."""
        convs = conventions_for(error_handling={"try_blocks": 10,
                                                "except_Exception": 9,
                                                "except_BaseException": 9})
        self.assertIsNone(by_pattern(convs, "custom exception"))

    def test_no_try_blocks_means_no_error_conventions(self):
        convs = conventions_for(error_handling={"try_blocks": 0, "bare_except": 5,
                                                "except_ValueError": 5})
        self.assertIsNone(by_pattern(convs, "bare 'except:'"))
        self.assertIsNone(by_pattern(convs, "custom exception"))


class TestStructureThresholds(unittest.TestCase):
    """`class_func_ratio < 0.3` claims a functional style; test-prefix needs `>`."""

    def test_functional_style_boundary_triple(self):
        for classes, funcs, expected in [(2, 10, True), (3, 10, False), (4, 10, False)]:
            convs = conventions_for(structure={"classes": classes,
                                               "functions": funcs})
            got = any("functional style" in p for p in patterns(convs))
            self.assertEqual(got, expected, f"{classes}/{funcs} = {classes / funcs}")

    def test_test_prefix_requires_a_strict_majority(self):
        # A tie is not evidence for either naming scheme.
        self.assertIsNone(by_pattern(
            conventions_for(structure={"test_file_prefix": 5, "test_file_suffix": 5}),
            "test_ prefix"))
        c = by_pattern(
            conventions_for(structure={"test_file_prefix": 6, "test_file_suffix": 4}),
            "test_ prefix")
        self.assertEqual(c.confidence, 0.6)

    def test_no_test_files_no_structure_convention(self):
        convs = conventions_for(structure={"test_file_prefix": 0, "test_file_suffix": 0})
        self.assertIsNone(by_pattern(convs, "test_ prefix"))


class TestMockRatioConvention(unittest.TestCase):
    def test_ratio_is_reported_as_a_baseline(self):
        c = by_pattern(conventions_for(
            test_patterns={"mock_imports": 5, "assertions": 20}), "Mock-to-assertion")
        self.assertIn("0.25", c.pattern)
        self.assertEqual(c.confidence, 0.80)

    def test_zero_assertions_avoids_division(self):
        convs = conventions_for(test_patterns={"mock_imports": 5, "assertions": 0})
        self.assertIsNone(by_pattern(convs, "Mock-to-assertion"))


class TestUniversalExtractorThresholds(unittest.TestCase):
    """`total_funcs >= 3` gate then dominant-style `ratio > 0.6`."""

    def _profile(self, source, name="a.js"):
        root = pathlib.Path(tempfile.mkdtemp())
        (root / name).write_text(source)
        return te.UniversalConventionExtractor(root, "javascript").extract()

    @staticmethod
    def _js(n_camel, n_snake):
        parts = [f"function camelFn{i}() {{ return {i}; }}" for i in range(n_camel)]
        parts += [f"function snake_fn_{i}() {{ return {i}; }}" for i in range(n_snake)]
        return "\n".join(parts) + "\n"

    def test_population_gate_triple(self):
        for n, expected in [(2, False), (3, True), (4, True)]:
            prof = self._profile(self._js(n, 0))
            got = any(c.category == "naming" for c in prof.conventions)
            self.assertEqual(got, expected, f"{n} functions")

    def test_dominance_ratio_triple(self):
        # 6/10 = 0.60 exactly is NOT > 0.60; 7/10 is.
        for camel, snake, expected in [(6, 4, False), (7, 3, True)]:
            prof = self._profile(self._js(camel, snake))
            got = any(c.category == "naming" for c in prof.conventions)
            self.assertEqual(got, expected, f"{camel}/{camel + snake}")

    def test_confidence_equals_the_dominance_ratio(self):
        prof = self._profile(self._js(8, 2))
        c = [c for c in prof.conventions if c.category == "naming"][0]
        self.assertEqual(c.confidence, 0.8)


class TestConventionSerialisation(unittest.TestCase):
    def test_confidence_is_rounded_to_two_places(self):
        c = te.Convention(category="x", pattern="p", evidence="e",
                          confidence=0.8666, sample_count=1, total_count=2)
        self.assertEqual(c.to_dict()["confidence"], 0.87)

    def test_all_fields_survive_the_round_trip(self):
        c = te.Convention(category="imports", pattern="p", evidence="e",
                          confidence=0.5, sample_count=3, total_count=6)
        self.assertEqual(c.to_dict(), {"category": "imports", "pattern": "p",
                                       "evidence": "e", "confidence": 0.5,
                                       "sample_count": 3, "total_count": 6})


if __name__ == "__main__":
    unittest.main()
