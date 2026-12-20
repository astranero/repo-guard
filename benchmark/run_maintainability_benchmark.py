#!/usr/bin/env python3
"""
Maintainability-rule benchmark for ai-repo (SPEC §2.1-2.5).

WHY THIS EXISTS
===============
Security had a measured precision/recall figure; the maintainability rules did
not. Those rules GATE BUILDS — complexity, duplication, coupling, naming, dead
code — so shipping them with no accuracy number meant asking people to fail
their pipeline on an unmeasured signal. This closes that gap.

METHOD
======
Same design as the security benchmark: paired cases per rule.

    bad  case + finding  -> TP     bad  case + no finding -> FN
    good case + finding  -> FP     good case + no finding -> TN

The GOOD case of each pair is deliberately adversarial — it sits just inside the
threshold, or looks superficially like the bad case. A benchmark whose negatives
are trivially clean measures nothing: it would report precision 1.00 for a rule
that fires on almost anything.

Cases are labelled by hand from the rule's own definition, so this measures
"does the implementation match its specification", not "is the threshold wise".
Whether a cyclomatic limit of 12 is the right limit is a separate question that
no amount of unit testing can answer.

Usage:
    python benchmark/run_maintainability_benchmark.py
    python benchmark/run_maintainability_benchmark.py --verbose   # list misses
"""
import argparse
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import drift_detector as dd  # noqa: E402
import slop_detector as sd  # noqa: E402


# ─── helpers to build cases ──────────────────────────────────────────────────

def py_fn(name: str, branches: int = 0, body_lines: int = 1, params: int = 0,
          depth: int = 0) -> str:
    """A Python function with a requested shape."""
    args = ", ".join(f"a{i}" for i in range(params))
    out = [f"def {name}({args}):"]
    for i in range(branches):
        out.append(f"    if a0 == {i}:")
        out.append(f"        return {i}")
    if depth:
        for d in range(depth):
            out.append("    " * (d + 1) + f"if a0 > {d}:")
        out.append("    " * (depth + 1) + "return 1")
    for i in range(body_lines):
        out.append(f"    x{i} = {i}")
    out.append("    return 0")
    return "\n".join(out) + "\n"


DUP_BODY = ("    total = 0\n"
            "    for item in values:\n"
            "        total += item * factor\n"
            "        total -= 1\n"
            "    return total\n")

DIFFERENT_BODY = ("    words = text.split(',')\n"
                  "    joined = '-'.join(words)\n"
                  "    trimmed = joined.strip()\n"
                  "    return trimmed.upper()\n")


# ─── per-rule case tables ────────────────────────────────────────────────────
# Each entry: (rule, label, {filename: source})
# `bad` must produce a finding of the rule's category; `good` must not.

QUALITY_CASES = [
    # ── §2.1 complexity — cyclomatic, default limit 12 ──
    ("complexity/cyclomatic", "bad",
     {"m.py": py_fn("f", branches=15, params=1)}),
    ("complexity/cyclomatic", "good",          # 11 branches: just inside
     {"m.py": py_fn("f", branches=11, params=1)}),

    # ── §2.1 complexity — function length, default limit 60 ──
    ("complexity/length", "bad",
     {"m.py": py_fn("f", body_lines=70)}),
    ("complexity/length", "good",              # 55 lines: just inside
     {"m.py": py_fn("f", body_lines=55)}),

    # ── §2.1 complexity — nesting depth, default limit 5 ──
    ("complexity/nesting", "bad",
     {"m.py": py_fn("f", depth=7, params=1)}),
    ("complexity/nesting", "good",
     {"m.py": py_fn("f", depth=4, params=1)}),

    # ── §2.1 complexity — parameter count, default limit 6 ──
    ("complexity/params", "bad",
     {"m.py": py_fn("f", params=9)}),
    ("complexity/params", "good",              # exactly at the limit
     {"m.py": py_fn("f", params=6)}),

    # ── §2.4 naming — meaningless identifiers ──
    ("naming/meaningless", "bad",
     {"m.py": "def data2():\n    return 1\n"}),
    ("naming/meaningless", "good",             # a real domain name
     {"m.py": "def parse_invoice_total():\n    return 1\n"}),

    # ── §2.2 unused imports ──
    ("hygiene/unused-import", "bad",
     {"m.py": "import os\nimport sys\n\nprint(sys.argv)\n"}),
    ("hygiene/unused-import", "good",          # used only in a STRING annotation
     {"m.py": "from decimal import Decimal\n\n\n"
              "def f(x: 'Decimal') -> 'Decimal':\n    return x\n"}),

    # ── §2.3 docstring coverage, floor 0.5 ──
    ("docs/docstring-coverage", "bad",
     {"m.py": "".join(f"def fn{i}():\n    return {i}\n\n" for i in range(8))}),
    ("docs/docstring-coverage", "good",
     {"m.py": "".join(f'def fn{i}():\n    """Doc."""\n    return {i}\n\n'
                      for i in range(8))}),

    # ── §2.3 type-hint coverage, floor 0.5 ──
    ("docs/typehint-coverage", "bad",
     {"m.py": "def f(" + ", ".join(f"a{i}" for i in range(12)) + "):\n    return 1\n"}),
    ("docs/typehint-coverage", "good",
     {"m.py": "def f(" + ", ".join(f"a{i}: int" for i in range(12)) + "):\n    return 1\n"}),
]

DRIFT_CASES = [
    # ── §2.2 duplication — Type-1, identical bodies ──
    ("duplication/identical", "bad",
     {"a.py": f"def calc_a(values, factor):\n{DUP_BODY}",
      "b.py": f"def calc_b(values, factor):\n{DUP_BODY}"}),
    ("duplication/identical", "good",          # same SIZE, different logic
     {"a.py": f"def calc_a(values, factor):\n{DUP_BODY}",
      "b.py": f"def format_b(text):\n{DIFFERENT_BODY}"}),

    # ── §2.5 circular dependencies ──
    ("architecture/cycle", "bad",
     {"a.py": "import b\n\n\ndef f():\n    return b\n",
      "b.py": "import a\n\n\ndef g():\n    return a\n"}),
    ("architecture/cycle", "good",             # a chain, not a cycle
     {"a.py": "import b\n\n\ndef f():\n    return b\n",
      "b.py": "import c\n\n\ndef g():\n    return c\n",
      "c.py": "VALUE = 1\n"}),

    # ── §2.5 coupling — fan-out, default limit 12 ──
    ("architecture/coupling", "bad",
     dict({f"dep{i}.py": f"VALUE = {i}\n" for i in range(15)},
          **{"hub.py": "".join(f"import dep{i}\n" for i in range(15))})),
    ("architecture/coupling", "good",          # 11 imports: just inside
     dict({f"dep{i}.py": f"VALUE = {i}\n" for i in range(11)},
          **{"hub.py": "".join(f"import dep{i}\n" for i in range(11))})),

    # ── §2.2 dead code — unreferenced private helper ──
    ("dead-code/private", "bad",
     {"a.py": "def _never_called():\n    return 1\n\n\ndef public():\n    return 2\n"}),
    ("dead-code/private", "good",              # referenced from a SIBLING module
     {"a.py": "def _helper():\n    return 1\n",
      "b.py": "from a import _helper\n\n\ndef use():\n    return _helper()\n"}),

    # ── §2.4 naming drift — wrong convention for the language ──
    ("naming/convention", "bad",
     {"m.py": "".join(f"def snakeOne{i}():\n    return {i}\n\n" for i in range(6))}),
    ("naming/convention", "good",
     {"m.py": "".join(f"def snake_one_{i}():\n    return {i}\n\n" for i in range(6))}),
]

# ─── HARD tier ───────────────────────────────────────────────────────────────
# Cases aimed at known-weak spots rather than the happy path. A benchmark that
# only uses clean pairs measures the fixture writer, not the tool.

HARD_QUALITY_CASES = [
    # Comprehension clauses ARE branches. Missing them under-counted complexity
    # and silently skipped violations — found by differential-testing radon.
    ("complexity/cyclomatic", "bad",
     {"m.py": "def f(xs):\n    return [" + " ".join(
         f"x for x in xs if x != {i} and" for i in range(14)) + " x]\n"}),

    # A name that is vague in the abstract but precise in context. `data` as a
    # parameter of a serializer is the correct name for the thing.
    ("naming/meaningless", "good",
     {"m.py": '"""Serializer."""\n\n\ndef serialize(data):\n'
              '    """Return the wire form of data."""\n    return repr(data)\n'}),

    # Re-exported through __all__: unused inside the module, part of its API.
    ("hygiene/unused-import", "good",
     {"m.py": "from os import path\n\n__all__ = ['path']\n"}),

    # An availability probe the author already annotated.
    ("hygiene/unused-import", "good",
     {"m.py": "import json  # noqa: F401\n\nx = 1\n"}),

    # Test files legitimately mix conventions and skip docstrings.
    ("docs/docstring-coverage", "good",
     {"test_m.py": "".join(f"def test_{i}():\n    assert True\n\n" for i in range(8))}),
]

HARD_DRIFT_CASES = [
    # Type-2: identical STRUCTURE, renamed identifiers. Copy-paste-and-rename is
    # the commonest real duplication and the one a hash of the raw body misses.
    ("duplication/identical", "bad",
     {"a.py": "def total_price(values, factor):\n    total = 0\n"
              "    for item in values:\n        total += item * factor\n"
              "        total -= 1\n    return total\n",
      "b.py": "def sum_weights(numbers, weight):\n    acc = 0\n"
              "    for entry in numbers:\n        acc += entry * weight\n"
              "        acc -= 1\n    return acc\n"}),

    # A three-module cycle: a->b->c->a. Only pairwise detection would miss it.
    ("architecture/cycle", "bad",
     {"a.py": "import b\n\n\ndef f():\n    return b\n",
      "b.py": "import c\n\n\ndef g():\n    return c\n",
      "c.py": "import a\n\n\ndef h():\n    return a\n"}),

    # Private helper reached only through the class that uses it — still live.
    ("dead-code/private", "good",
     {"a.py": "def _fmt(v):\n    return str(v)\n\n\n"
              "class Report:\n    def render(self):\n        return _fmt(1)\n"}),

    # Test files mix unittest camelCase with pytest snake_case by convention.
    ("naming/convention", "good",
     {"test_m.py": "".join(f"def testOne{i}():\n    return {i}\n\n" for i in range(6))}),

    # Vendored code must not be judged as the project's own.
    ("duplication/identical", "good",
     {"app.py": f"def calc_a(values, factor):\n{DUP_BODY}",
      "node_modules/lib/index.py": f"def calc_b(values, factor):\n{DUP_BODY}"}),
]


# What counts as a hit for each rule: (allowed categories, message substring).
#
# Matching on CATEGORY ALONE was wrong and the sabotage check caught it. All four
# complexity sub-rules share the category "complexity", and a 15-branch function
# is also a long one — so a *length* finding was scored as a cyclomatic hit, and
# raising COMPLEXITY_MAX to 999 changed nothing in the results. A benchmark that
# cannot fail when the rule is broken is measuring nothing.
RULE_SIGNATURE = {
    "complexity/cyclomatic":   ({"complexity"}, "cyclomatic complexity"),
    "complexity/length":       ({"complexity"}, "lines (>"),
    "complexity/nesting":      ({"complexity"}, "nests"),
    "complexity/params":       ({"complexity"}, "params (>"),
    "naming/meaningless":      ({"naming"}, "Identifier"),
    "naming/convention":       ({"naming_drift"}, "convention is"),
    "hygiene/unused-import":   ({"convention"}, "Unused import"),
    "docs/docstring-coverage": ({"docs"}, "docstring coverage"),
    "docs/typehint-coverage":  ({"types"}, "type-hint coverage"),
    "duplication/identical":   ({"duplicate_code"}, ""),
    "architecture/cycle":      ({"circular_dependency"}, "Circular import"),
    "architecture/coupling":   ({"coupling"}, "High coupling"),
    "dead-code/private":       ({"dead_code"}, "never referenced"),
}


def _write(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for name, src in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(src)
    return root


def quality_findings(files: dict):
    """Run PythonSlopDetector against an in-memory file mapping."""
    root = _write(files)
    return sd.PythonSlopDetector(root, {}).analyze_files(
        [root / n for n in files]).findings


def drift_findings(files: dict):
    """Run DriftDetector against an in-memory file mapping."""
    root = _write(files)
    return dd.DriftDetector(root).analyze_files([root / n for n in files]).findings


def _fires(findings, rule: str) -> bool:
    """Did the SPECIFIC rule fire — not merely something in its category?"""
    categories, needle = RULE_SIGNATURE[rule]
    return any(f.category in categories and needle in f.message for f in findings)


def _record_case(stats: dict, misses: list, rule: str, label: str, hit: bool, files: dict) -> None:
    if label == "bad":
        stats["TP" if hit else "FN"] += 1
        if not hit:
            misses.append(("FN", rule, files))
    else:
        stats["FP" if hit else "TN"] += 1
        if hit:
            misses.append(("FP", rule, files))


def _print_misses(misses: list) -> None:
    for kind, rule, files in misses:
        print(f"\n  {kind}  {rule}")
        for name, src in files.items():
            lines = src.splitlines()
            first = lines[0] if lines else ""
            print(f"      {name}: {first[:70]}")


def run(cases, classify, verbose=False):
    """Score one case table, returning per-rule and overall counts."""
    per_rule = {}
    misses = []
    for rule, label, files in cases:
        hit = _fires(classify(files), rule)
        stats = per_rule.setdefault(rule, {"TP": 0, "FP": 0, "TN": 0, "FN": 0})
        _record_case(stats, misses, rule, label, hit, files)
    if verbose:
        _print_misses(misses)
    return per_rule


def report(per_rule, title):
    """Print per-rule precision/recall/F1 table and return totals."""
    print(f"\n{title}")
    print("-" * 72)
    print(f"{'rule':32} {'TP':>3} {'FP':>3} {'TN':>3} {'FN':>3} "
          f"{'Prec':>6} {'Rec':>6} {'F1':>6}")
    print("-" * 72)
    tot = {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
    for rule in sorted(per_rule):
        s = per_rule[rule]
        for k in tot:
            tot[k] += s[k]
        print(f"{rule:32} {s['TP']:3} {s['FP']:3} {s['TN']:3} {s['FN']:3} "
              f"{_p(s):6.2f} {_r(s):6.2f} {_f1(s):6.2f}")
    print("-" * 72)
    print(f"{'OVERALL':32} {tot['TP']:3} {tot['FP']:3} {tot['TN']:3} {tot['FN']:3} "
          f"{_p(tot):6.2f} {_r(tot):6.2f} {_f1(tot):6.2f}")
    return tot


def _p(s):
    d = s["TP"] + s["FP"]
    return s["TP"] / d if d else 1.0


def _r(s):
    d = s["TP"] + s["FN"]
    return s["TP"] / d if d else 1.0


def _f1(s):
    p, r = _p(s), _r(s)
    return 2 * p * r / (p + r) if (p + r) else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verbose", action="store_true",
                    help="print the source of every false positive / negative")
    args = ap.parse_args()

    q = run(QUALITY_CASES + HARD_QUALITY_CASES, quality_findings, args.verbose)
    d = run(DRIFT_CASES + HARD_DRIFT_CASES, drift_findings, args.verbose)

    qt = report(q, "QUALITY rules (slop_detector)")
    dt = report(d, "DRIFT / ARCHITECTURE rules (drift_detector)")

    combined = {k: qt[k] + dt[k] for k in qt}
    n = sum(combined.values())
    acc = (combined["TP"] + combined["TN"]) / n if n else 0.0
    print(f"\nCOMBINED  precision {_p(combined):.2f}  recall {_r(combined):.2f}  "
          f"F1 {_f1(combined):.2f}  accuracy {acc:.0%}  ({n} labelled cases)")
    print("\nNOTE: this measures whether each rule matches its own definition. "
          "Whether the\nthresholds themselves are well chosen is a separate "
          "question, and not one any\nbenchmark of this shape can answer.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
