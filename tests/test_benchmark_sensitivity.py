#!/usr/bin/env python3
"""The maintainability benchmark must FAIL when a rule is broken.

A benchmark that reports 100% no matter what the code does measures nothing, and
the first version of this one did exactly that. It matched findings by CATEGORY,
but all four complexity sub-rules share the category "complexity" — and a
15-branch function is also a long one, so a *length* finding was scored as a
cyclomatic hit. Raising the cyclomatic limit to 999 changed the result not at
all.

Chasing that down turned up a second defect: `COMPLEXITY_MAX` and friends were
declared in slop_detector as module constants but never took effect, because
`config.load()` always merges `config.DEFAULTS` and the `.get(key, CONSTANT)`
fallback could not fire. Editing the constant that looked authoritative did
nothing.

These tests sabotage each threshold and assert the benchmark notices. They are
the benchmark's own regression suite.
"""
import copy
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "benchmark"))

import run_maintainability_benchmark as bench  # noqa: E402

import config  # noqa: E402


def totals(per_rule):
    out = {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
    for stats in per_rule.values():
        for k in out:
            out[k] += stats[k]
    return out


def measure():
    """Score the quality half of the benchmark, returning overall counts."""
    per_rule = bench.run(bench.QUALITY_CASES + bench.HARD_QUALITY_CASES,
                         bench.quality_findings)
    return totals(per_rule)


class TestBenchmarkDetectsBrokenRules(unittest.TestCase):
    def setUp(self):
        self._saved = copy.deepcopy(config.DEFAULTS)

    def tearDown(self):
        config.DEFAULTS.clear()
        config.DEFAULTS.update(self._saved)

    def test_baseline_is_clean(self):
        t = measure()
        self.assertEqual(t["FN"], 0, "unsabotaged run must miss nothing")
        self.assertEqual(t["FP"], 0, "unsabotaged run must not over-report")

    def _sabotage(self, key, value=999):
        config.DEFAULTS["complexity"][key] = value
        return measure()

    def test_raising_the_cyclomatic_limit_causes_misses(self):
        self.assertGreater(self._sabotage("max_complexity")["FN"], 0)

    def test_raising_the_parameter_limit_causes_misses(self):
        self.assertGreater(self._sabotage("max_params")["FN"], 0)

    def test_raising_the_depth_limit_causes_misses(self):
        self.assertGreater(self._sabotage("max_depth")["FN"], 0)

    def test_raising_the_length_limit_causes_misses(self):
        self.assertGreater(self._sabotage("max_length")["FN"], 0)

    def test_lowering_a_limit_causes_false_positives(self):
        """The negatives sit exactly ON the threshold, so tightening it by one
        must flip them. This is what proves they are adversarial rather than
        comfortably clean."""
        self.assertGreater(self._sabotage("max_params", 3)["FP"], 0)


class TestRuleSignaturesAreSpecific(unittest.TestCase):
    """Each rule must be identified by a distinct message, not just a category —
    the flaw that let the first version pass while blind."""

    def test_every_case_has_a_signature(self):
        rules = {rule for rule, _, _ in
                 bench.QUALITY_CASES + bench.HARD_QUALITY_CASES
                 + bench.DRIFT_CASES + bench.HARD_DRIFT_CASES}
        missing = rules - set(bench.RULE_SIGNATURE)
        self.assertEqual(missing, set(), f"cases with no signature: {missing}")

    def test_complexity_sub_rules_are_distinguishable(self):
        """All four share one category, so the message must separate them."""
        sub = [r for r in bench.RULE_SIGNATURE if r.startswith("complexity/")]
        self.assertGreater(len(sub), 1)
        needles = [bench.RULE_SIGNATURE[r][1] for r in sub]
        self.assertEqual(len(set(needles)), len(needles),
                         "complexity sub-rules must not share a message needle")
        for needle in needles:
            self.assertTrue(needle, "an empty needle matches every finding")

    def test_every_signature_names_a_category_the_tool_emits(self):
        import drift_detector as dd
        import slop_detector as sd
        import slop_models
        import slop_python
        import slop_security
        import slop_universal
        emitted = set()
        for module in (sd, slop_models, slop_python, slop_universal, slop_security, dd):
            src = pathlib.Path(module.__file__).read_text(encoding="utf-8")
            import re
            emitted.update(re.findall(r'category="([a-z_]+)"', src))
        for rule, (categories, _) in bench.RULE_SIGNATURE.items():
            with self.subTest(rule=rule):
                self.assertTrue(categories & emitted,
                                f"{rule} matches categories the tool never emits: {categories}")


class TestThresholdsHaveOneSourceOfTruth(unittest.TestCase):
    """Duplicated defaults drift apart, and the shadowed copy wins silently."""

    def test_slop_detector_declares_no_shadow_constants(self):
        import re
        for fname in ("slop_detector.py", "slop_models.py", "slop_python.py", "slop_universal.py"):
            src = (ROOT / "src" / fname).read_text(encoding="utf-8")
            for name in ("COMPLEXITY_MAX", "LENGTH_MAX", "DEPTH_MAX", "PARAMS_MAX"):
                with self.subTest(file=fname, constant=name):
                    self.assertIsNone(
                        re.search(rf"^{name}\s*=", src, re.MULTILINE),
                        f"{name} in {fname} shadows config.DEFAULTS and cannot take effect")

    def test_config_defaults_supply_every_complexity_limit(self):
        for key in ("max_complexity", "max_length", "max_depth", "max_params"):
            self.assertIn(key, config.DEFAULTS["complexity"])

    def test_changing_the_default_changes_behaviour(self):
        """The end-to-end property the shadowed constants failed to have."""
        saved = config.DEFAULTS["complexity"]["max_params"]
        try:
            before = measure()["FN"]
            config.DEFAULTS["complexity"]["max_params"] = 999
            after = measure()["FN"]
        finally:
            config.DEFAULTS["complexity"]["max_params"] = saved
        self.assertGreater(after, before)


if __name__ == "__main__":
    unittest.main()
