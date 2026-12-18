#!/usr/bin/env python3
"""
mutation_test — do the tests actually catch bugs, or do they just execute code?

A passing test suite proves nothing on its own: a test that calls a function and
asserts `is not None` passes whether the logic is right or catastrophically wrong.
Mutation testing is the standard answer. We deliberately inject a bug (a
"mutant") into the source and re-run the suite:

  * suite FAILS  → mutant KILLED   → the tests genuinely constrain that logic
  * suite PASSES → mutant SURVIVED → that line is untested in any meaningful sense

Mutation score = killed / total. Survivors are the actionable output: each one is
a specific line where the tests would not notice a regression.

Everything runs against a COPY of the repo, so the real source is never modified.

Usage:
  python validation/mutation_test.py                 # default budget
  python validation/mutation_test.py --max 40 --module slop_detector
  python validation/mutation_test.py --json report.json
"""
import argparse
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Equivalent-mutant suppression (research: EMS keeps equivalent mutants from
# depressing the score and wasting triage). Each entry is a mutant PROVEN to
# leave behaviour unchanged, with the proof — never a mutant that is merely
# inconvenient to kill.
EQUIVALENT = {
    ("src/drift_detector.py", "eq->ne", "if num_files == 0:"):
        "with 0 files both branches yield 100.0 (log10(0+1)/max(1,0) == 0)",
    ("src/slop_detector.py", "gt->ge", "if total_lines > 0:"):
        "a zero-line file already returned earlier, so > and >= cannot diverge",
    ("src/security_bridge.py", "True->False", "path.parent.mkdir(parents=True, exist_ok=True)"):
        "mutation hits parents=, not exist_ok=; the parent directory always exists",
    ("src/taste_extractor.py", "True->False", "filepath.parent.mkdir(parents=True, exist_ok=True)"):
        "output_dir and output_dir/'rules' are both created earlier in main(), and "
        "root-level formats write beside an existing root, so the parent always exists",
    ("src/ts_engine.py", "and->or", "if not has_underscore and not has_upper:"):
        "reached only when the two preceding guards failed, which leaves exactly two "
        "states: both flags True (and->F, or->F) or both False (and->T, or->T) — "
        "identical on every reachable input",
    ("src/ts_engine.py", "or->and", "if not HAS_TS or not lang:"):
        "with tree-sitter installed `not HAS_TS` is False, so the mutant skips the "
        "early return and falls into `_parser(lang)`, which raises TypeError for a "
        "falsy lang and is caught by `except Exception: return out` — same empty result",
    ("src/slop_detector.py", "and->or", "if long_lines > 0 and total_lines > 0:"):
        "`if total_lines == 0` returned earlier, so total_lines > 0 always holds; when "
        "long_lines is 0 the mutant enters the block but long_ratio is 0.0, which "
        "fails the `> 0.15` test — no finding either way, and no division by zero",
    ("src/metrics.py", "or->and", "if total <= 0 or distinct <= 1:"):
        "token counts are non-negative and a counted token implies a distinct one, "
        "so the only reachable disagreements are total==0 (product 0.0 either way) "
        "and distinct==1 (log2(1)==0, product 0.0 either way); the diverging case "
        "total>=1 with distinct==0 cannot occur",
    ("src/taste_extractor.py", "gt->ge", "if total_fb > 0:"):
        "the block runs only after `feedback_data.append(entry)`, so total_fb >= 1 "
        "always and `> 0` / `>= 0` cannot disagree",
    ("src/drift_detector.py", "lt->le", "if style_first[style] == 0 or ln < style_first[style]:"):
        "the guarded body is `style_first[style] = ln`; the two forms differ only when "
        "ln == style_first[style], where the assignment rewrites the same value",
}

# Mutants on lines that CANNOT execute in this environment — an optional
# dependency's import-failure fallback, or a code path gated on a tool that is
# not installed. Distinct from EQUIVALENT: these mutants may well be killable
# elsewhere, so they are reported separately rather than silently absolved.
UNREACHABLE = {
    ("src/ts_engine.py", "HAS_TS = False"):
        "the `except ImportError` fallback; tree-sitter IS installed here, so the "
        "line never executes",
    ("src/security_bridge.py", "if not force and marker.exists():"):
        "update_semgrep returns at `if not available()`; semgrep is not installed here",
    ("src/security_bridge.py", "if (time.time() - marker.stat().st_mtime) < max_age_hours * 3600:"):
        "same gate as above — unreachable without semgrep on PATH",
    ("src/security_bridge.py", "proc = subprocess.run(cmd, capture_output=True, text=True"):
        "semgrep is absent, so subprocess.run raises OSError and the except branch "
        "returns [] regardless of the keyword values",
}


def is_unreachable(rel: str, code: str):
    """Return the reason this line cannot execute here, else None."""
    for (f, snippet), why in UNREACHABLE.items():
        if rel == f and snippet in code:
            return why
    return None


def is_equivalent(rel: str, label: str, code: str):
    """Return the proof string if this mutant is a known equivalent, else None."""
    for (f, lab, snippet), why in EQUIVALENT.items():
        if rel == f and label == lab and snippet in code:
            return why
    return None

# Mutation catalog: (regex, replacement, label). Each flips real semantics —
# boundary conditions, comparison direction, boolean logic, return values.
MUTATIONS = [
    (r'(?<![<>!=])>=(?!=)', '>', 'ge->gt'),
    (r'(?<![<>!=])<=(?!=)', '<', 'le->lt'),
    (r'(?<![<>!=+\-*/])>(?![=>])', '>=', 'gt->ge'),
    (r'(?<![<>!=+\-*/])<(?![=<])', '<=', 'lt->le'),
    (r'(?<![<>!=])==(?!=)', '!=', 'eq->ne'),
    (r'!=', '==', 'ne->eq'),
    (r'\band\b', 'or', 'and->or'),
    (r'\bor\b', 'and', 'or->and'),
    (r'\bnot\s+', '', 'drop-not'),
    (r'\bTrue\b', 'False', 'True->False'),
    (r'\bFalse\b', 'True', 'False->True'),
    (r'\+', '-', 'add->sub'),
]

# Lines we must not mutate: comments, imports, decorators.
SKIP_LINE = re.compile(r'^\s*(#|import |from |@)')


def _string_literal_lines(path: Path) -> set:
    """Line numbers occupied by string literals (docstrings, usage text, etc.).

    Mutating prose inside a string can never be caught by a test, so counting it
    as a "surviving mutant" understates the real mutation score. An earlier
    version of this script skipped only lines *starting* with a quote, so it
    mutated the interiors of multi-line docstrings and reported 5 bogus
    survivors — hence the AST-based range check here.
    """
    import ast
    lines = set()
    try:
        tree = ast.parse(path.read_text())
    except (SyntaxError, OSError):
        return lines
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            start = getattr(node, "lineno", None)
            end = getattr(node, "end_lineno", start)
            if start:
                lines.update(range(start, (end or start) + 1))
    return lines


def candidate_sites(path: Path):
    """Yield (line_no, line_text, mutation) for every applicable mutation site."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return
    literal_lines = _string_literal_lines(path)
    for i, line in enumerate(lines, 1):
        if not line.strip() or SKIP_LINE.match(line) or i in literal_lines:
            continue
        code = line.split('#')[0]
        for pattern, repl, label in MUTATIONS:
            if re.search(pattern, code):
                yield (i, line, (pattern, repl, label))


def apply_mutation(text: str, line_no: int, mutation) -> str:
    pattern, repl, _label = mutation
    lines = text.splitlines(keepends=True)
    target = lines[line_no - 1]
    newline = '\n' if target.endswith('\n') else ''
    body = target.rstrip('\n')
    mutated = re.sub(pattern, repl, body, count=1)
    if mutated == body:
        return text
    lines[line_no - 1] = mutated + newline
    return ''.join(lines)


def run_suite(workdir: Path, timeout: int = 300) -> bool:
    """True if the test suite PASSES in workdir."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-x", "-q",
             "--no-header", "-p", "no:cacheprovider"],
            cwd=workdir, capture_output=True, text=True, timeout=timeout)
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        return False          # a hang counts as caught (behaviour changed)
    except OSError:
        return True           # could not run → do not claim a kill


def main() -> int:
    ap = argparse.ArgumentParser(description="Mutation-test the ai-repo test suite")
    ap.add_argument("--max", type=int, default=30, help="mutants to run")
    ap.add_argument("--module", action="append", default=None,
                    help="restrict to src/<name>.py (repeatable)")
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    targets = ([REPO / "src" / f"{m}.py" for m in args.module] if args.module
               else sorted((REPO / "src").glob("*.py")))
    targets = [t for t in targets if t.is_file()]

    sites = []
    for t in targets:
        for line_no, line, mutation in candidate_sites(t):
            sites.append((t, line_no, line, mutation))
    if not sites:
        print("No mutation sites found.")
        return 1

    random.Random(args.seed).shuffle(sites)
    sites = sites[:args.max]

    print(f"Mutation testing — {len(sites)} mutants across {len(targets)} module(s)")
    print("Baseline: verifying the suite passes UNMUTATED first...")
    base = Path(tempfile.mkdtemp()) / "repo"
    shutil.copytree(REPO, base, ignore=shutil.ignore_patterns(
        '.git', '__pycache__', '*.pyc', '.pytest_cache', 'research', 'venv', '.venv', 'node_modules'))
    if not run_suite(base):
        print("ABORT: suite does not pass on unmutated copy — fix that first.")
        return 2
    print("  baseline OK\n")

    killed, survived, equivalent, unreachable, results = 0, [], [], [], []
    for n, (path, line_no, line, mutation) in enumerate(sites, 1):
        rel = path.relative_to(REPO)
        label = mutation[2]
        original = (base / rel).read_text()
        mutated = apply_mutation(original, line_no, mutation)
        if mutated == original:
            continue
        (base / rel).write_text(mutated)
        passed = run_suite(base)
        (base / rel).write_text(original)          # always restore

        equiv = is_equivalent(str(rel), label, line.strip()) if passed else None
        unreach = is_unreachable(str(rel), line.strip()) if passed and not equiv else None
        if unreach:
            status = "unreachable"
            unreachable.append((str(rel), line_no, label, unreach))
        elif equiv:
            status = "equivalent"
            equivalent.append((str(rel), line_no, label, equiv))
        elif passed:
            status = "SURVIVED"
            survived.append((str(rel), line_no, label, line.strip()[:70]))
        else:
            status = "killed"
            killed += 1
        results.append({"file": str(rel), "line": line_no, "mutation": label,
                        "killed": not passed, "equivalent": bool(equiv),
                        "code": line.strip()[:100]})
        print(f"  [{n}/{len(sites)}] {status:8} {rel}:{line_no} ({label})")

    # Two scores, because collapsing them into one would hide a judgement call.
    #   strict  — counts environment-unreachable mutants against us
    #   adjusted— excludes them, as they are not test-suite gaps here
    # Proven-equivalent mutants are excluded from both: no test can kill them.
    strict_total = killed + len(survived) + len(unreachable)
    total = killed + len(survived)
    score = (killed / total * 100) if total else 0.0
    strict_score = (killed / strict_total * 100) if strict_total else 0.0
    print(f"\n{'='*66}")
    print(f"Mutation score: {score:.1f}%  ({killed} killed / {total} killable mutants"
          + (f", {len(equivalent)} equivalent excluded)" if equivalent else ")"))
    if unreachable:
        print(f"  strict:       {strict_score:.1f}%  "
              f"({len(unreachable)} environment-unreachable mutant(s) counted as survivors)")
    print(f"{'='*66}")
    if unreachable:
        print(f"\n{len(unreachable)} mutant(s) on lines that cannot execute in this environment:")
        for rel, line_no, label, why in unreachable:
            print(f"  {rel}:{line_no}  [{label}]  {why}")
    if equivalent:
        print(f"\n{len(equivalent)} equivalent mutant(s) excluded from the score:")
        for rel, line_no, label, why in equivalent:
            print(f"  {rel}:{line_no}  [{label}]  {why}")
    if survived:
        print(f"\n{len(survived)} SURVIVING mutant(s) — tests do not constrain these lines:")
        for rel, line_no, label, code in survived:
            print(f"  {rel}:{line_no}  [{label}]  {code}")
    else:
        print("\nNo survivors: every injected bug was caught by the suite.")

    if args.json:
        Path(args.json).write_text(json.dumps(
            {"score": score, "strict_score": strict_score,
             "killed": killed, "total": total, "strict_total": strict_total,
             "equivalent_excluded": len(equivalent),
             "unreachable": [{"file": f, "line": ln, "mutation": lb, "reason": w}
                             for f, ln, lb, w in unreachable],
             "results": results},
            indent=2))
        print(f"\nJSON written: {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
