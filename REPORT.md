# ai-repo: State of the Project

**Date:** 2026-07-31
**Scope:** what was verified, how, what it cost, and what remains unknown.

---

## 0. Summary

ai-repo is a deterministic, multi-language code-quality and security gate: 15
modules, ~5 500 lines of source, ~5 700 lines of tests, 19 languages via
tree-sitter.

| Claim | Value | How established |
|---|---|---|
| Test suite | 509 pass, 3 skipped | run |
| Line coverage of `src/` | 87% | coverage.py |
| Mutation score (held-out) | 89.7% | seed 90210, never used to write a test |
| Security detection | P 1.00 / R 0.86 / F1 0.92, acc 93% | benchmark vs real semgrep 1.172.0 |
| Maintainability rules | P 1.00 / R 1.00, 36 labelled cases | benchmark, sabotage-verified |
| Real repositories exercised | 14, across 8 languages | run, output inspected by hand |
| Out-of-box install | verified | clean venv, `env -i`, every subcommand |

**The single most important finding of this work is methodological**, and it is
uncomfortable: a green test suite and a high mutation score did not prevent
roughly twenty real defects. Every one was found by *running the thing for
real* — against unfamiliar repositories, with the optional dependency actually
installed, from a clean install, or by deliberately sabotaging a rule.

---

## 1. What the numbers mean, and what they do not

### 1.1 Mutation score: 89.7%

Mutation testing injects a deliberate bug and re-runs the suite. If the suite
still passes, that line is untested in any meaningful sense.

| Seed | Score | Status |
|---|---|---|
| 1234 | 75.0% | tuning seed — **retired, do not quote** |
| 777 / 999 | 49.0% / 47.0% | held-out, before the threshold campaign |
| 55501 / 77213 / 31337 | 81.0% / 75.0% / 81.4% | held-out, after campaign |
| 31337 (re-run) | 98.2% | **retired** — tuned against, this is a training score |
| **90210** | **89.7%** (strict 88.1%) | **current honest figure** |

Two disciplines make these numbers trustworthy rather than decorative:

- **Retire a seed once you tune against it.** Seed 31337 read 81.4% as a
  held-out sample; after its survivors were worked it read 98.2%. That second
  number is meaningless as an estimate — it is the training score. The trap is
  easy to fall into and produces very flattering graphs.
- **Separate *equivalent* from *unreachable*.** Proven-equivalent mutants
  (no test can kill them) are excluded with a written proof. Environment-gated
  ones — an optional dependency's `except ImportError` fallback — are reported
  *separately*, with a stricter score alongside, because folding them into
  "equivalent" would quietly inflate the result.

**What it does not mean:** mutation score measures whether tests *constrain* the
code, not whether the code is *correct*. It did not catch a single one of the
defects in §2.

### 1.2 Security: F1 0.92

Verified against a real semgrep 1.172.0. Until that install happened, the bridge
had only ever been exercised through an injected fake, so the figure was a
projection. It reproduces exactly.

| Engine | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| built-in | 1.00 | 0.71 | 0.83 | 86% |
| + semgrep | 1.00 | 0.86 | 0.92 | 93% |

The one remaining miss is CWE-79 (XSS), and it is not ours: semgrep's `auto`
config returns zero results for a bare `el.innerHTML = s` in a standalone `.js`
file — those rules want framework context or a taint source. Verified directly
rather than assumed.

### 1.3 Maintainability: F1 1.00 over 36 cases

This closed the largest documentation gap: rules that **gate builds** shipped
with no measured accuracy at all.

Negatives are adversarial by construction — they sit *exactly on* the limit
(complexity 12, depth 5, params 6), not comfortably inside it. A hard tier
covers known-weak spots: comprehension complexity, Type-2 renamed clones,
three-module cycles, `__all__` re-exports, `# noqa`, test-file exemptions,
vendored code.

**Caveat, stated plainly:** this measures whether each rule matches *its own
definition*. Whether a cyclomatic limit of 12 is the *right* limit is a
different question, and no benchmark of this shape can answer it. That needs
defect data from real projects over time.

---

## 2. What worked

Ranked by defects found per unit of effort.

### 2.1 Running against unfamiliar real repositories — highest yield

Fourteen repositories across Python, JS/TS, Go, Rust, C, Ruby, Java, C#, PHP,
Kotlin, Swift, Scala, Lua, C++. This found what the unit suite could not:

| Found on | Defect |
|---|---|
| sds.c | C function names were the **return type** — 23 of 45 functions all reported as `sds` |
| sds.c, jq | C parameters always counted 0 → the max-params rule had **never fired for C** |
| ky | `const f = () => {}` unrecognised — `index.ts` reported **zero** functions |
| ky | the `function` **keyword token** counted as a phantom 1-line function |
| requests | `from __future__ import annotations` flagged unused (the guard compared the *imported name* to `'__future__'`, which is `'annotations'`) |
| requests | names used only in string annotations (`cast("CookieJar", x)`) invisible |
| requests | a URL-encoding test fixture flagged as a leaked credential |
| requests | 24 of 25 unused-import findings came from one re-export shim |
| Alamofire | vendored jQuery/lunr and a generated Dash docset analysed as own code (231 → 86 findings) |
| byteorder | exposed that the score depended on **how files were split**, not their quality |

The pattern is consistent: each language added surfaced defects specific to that
language's grammar, and each real codebase surfaced conventions no synthetic
fixture contained.

### 2.2 Sabotage-testing the benchmark

The maintainability benchmark scored 100% on its first run — and was **blind**.
Sabotaging the cyclomatic limit to 999 changed nothing.

It matched findings by *category*, but all four complexity sub-rules share the
category `complexity`, and a 15-branch function is also a long one — so a
*length* finding scored as a cyclomatic hit. Matching now requires the rule's
specific message, and `tests/test_benchmark_sensitivity.py` sabotages each
threshold to prove the benchmark notices.

**A benchmark that cannot fail is not evidence.** This should be standard
practice for any measurement instrument, and it took a suspicious perfect score
to prompt it.

### 2.3 Installing the optional dependency

The semgrep bridge passed every test while semgrep was absent. Three defects
appeared within minutes of it being present: absolute-vs-relative path mixing,
the same defect reported (and scored) twice, and `uv pip install` failing
outside a virtualenv so the update path had never worked.

### 2.4 Clean-room installation

An empty venv, only the declared dependencies, every subcommand run under
`env -i`. This caught a packaging bug — `scoring.py` missing from `py-modules`,
so `ai-repo drift` died with `ModuleNotFoundError` for anyone who pip-installed
it. Invisible in a dev checkout, because `src/` is on `sys.path`.

### 2.5 Differential testing against independent oracles

radon, pylint, bandit, pip-audit. Agreement is evidence the *answers* are right,
which a test suite cannot establish — a suite only confirms the code does what
its author expected. This found complexity under-counting (comprehension
clauses were not treated as branches; agreement rose 86.4% → 97.3%) and
established that our unused-import detection finds true positives pylint misses.

### 2.6 Systematic threshold enumeration over survivor-chasing

An early attempt fixed the survivors a sample happened to name: the worked
sample went 65% → 75%, the held-out estimate stayed at ~48%. What actually
worked was picking the modules holding the most mutation *sites* and enumerating
**every threshold in them** — held-out 48% → 81%.

A survivor list is a *sample* of your weaknesses, not an inventory.

---

## 3. What did not work

### 3.1 Unit tests as evidence of correctness

509 tests pass. They did not catch any of §2.1. They cannot: a test encodes what
its author already believed, and every defect above lived in a gap between that
belief and reality.

### 3.2 Mutation score as a correctness proxy

89.7% and blind to all of them, for the same reason: it asks "do the tests
constrain this line", not "is this line right on real input".

### 3.3 Category-based matching in the benchmark

Described in §2.2. Too coarse by exactly one level of granularity, and the
resulting 100% looked like success.

### 3.4 Per-file score normalisation

`log10(deductions) / file_count` made the score depend on how source was split.
byteorder (3 files, 1 944 lines each) took a **26× harsher penalty per finding**
than click (78 files, 360 lines each) for comparable code. Splitting a file in
two would have improved the score without changing a line of logic.

Replaced with defect density per KLOC. Calibrated on nine real projects:

```
gin 90.0   click 89.5   cobra 89.3   jq 87.4   requests 86.9
flask 85.7   sds 83.6    ripgrep 81.9   byteorder 75.4
```

**Upgrade note:** large-project scores are now *lower* (click 97.9 → 89.5). The
old numbers were inflated by a denominator that grew with file count. Any
threshold above ~80 should be re-checked against a fresh run.

### 3.5 Import-to-code ratio for detecting re-export shims

A plausible idea that measurement killed: `models.py` (0.75) and flask's
`app.py` (0.85) both score *higher* than the shim it was meant to detect (0.55).
The signal that does work is what fraction of a module's imports the module uses
*itself*.

Worth recording as a negative result — it looked right and was not.

### 3.6 Hand-maintained lists

Two failures from the same cause: `py-modules` in pyproject (a new module was
silently unpackaged) and duplicated threshold constants (see §4.2). Both now
have tests asserting the lists match reality.

---

## 4. Defects in our own code, found by our own tooling

### 4.1 The tool violates its own standard

Self-scan: **quality 74/100, drift 94/100, structure 97/100.**

`drift_detector._analyze_file` has cyclomatic complexity **51** and runs 160
lines; `slop_detector._analyze_file` is 32 and 105 lines. The default limits are
12 and 60. Three source files exceed the 600-line "agent context" limit.

These are true findings against our own code and they are not fixed. Reporting
them is more useful than quietly raising the thresholds.

### 4.2 Shadowed dead constants

`COMPLEXITY_MAX`, `LENGTH_MAX`, `DEPTH_MAX`, `PARAMS_MAX` were declared in
`slop_detector` and **never took effect**: `config.load()` always merges
`config.DEFAULTS`, so the `.get(key, CONSTANT)` fallback could not fire. A
maintainer editing the constant that looked authoritative would have seen no
change whatsoever. Found while chasing §2.2; now deleted.

### 4.3 Four copies of the scoring formula

The health-score calculation was copy-pasted in four places — precisely the
duplication this tool exists to detect, in the tool itself. Now `src/scoring.py`.

### 4.4 A shipped CI template that could never run

`.github/workflows/slop-check.yml` hardcoded an absolute path from a developer's
laptop (`/Users/<developer>/...`) and installed only `libcst`, missing both tree-sitter
dependencies.

---

## 5. Current state

### 5.1 Verified

- Runs without crashing on 14 real repositories across 8 languages.
- Installs and works from a clean environment; all five subcommands exercised.
- Degrades **loudly** when optional dependencies are absent — "not measured
  (…)", never a silent pass or a fake zero.
- Never reports "analysed nothing" as "found nothing": every skipped file is
  recorded with a reason and surfaced.
- Security and maintainability accuracy measured, and re-measured in CI.

### 5.2 Not verified

- **CI has never executed.** The YAML validates, the suite passes on Python
  3.11 locally, and the clean-install job was simulated by hand — but no run has
  happened on Linux or Windows. Windows is the real risk: path separators and
  the `relative_to` logic in scoring and vendoring are the likeliest breakage.
- **Mutation score predates the last change wave.** 89.7% was measured before
  the scoring rewrite, vendoring additions and the benchmark work. It needs
  re-measuring on a fresh seed.
- **11 of 19 languages have no real-repo coverage** for the *quality* detector
  specifically; drift was exercised on all of them.
- **Threshold values are unjustified.** Every limit (12, 60, 5, 6, 0.80) is a
  convention borrowed from the literature, not something measured against defect
  outcomes in this tool's own terms.

### 5.3 Known-noisy behaviour, deliberately not "fixed"

byteorder scores 75.4 on 21 *true* duplicate findings across its
`BigEndian`/`LittleEndian` trait impls. The findings are correct; the volume
reflects one architectural decision. Suppressing them would trade a true
positive for a prettier number.

---

## 6. Recommended next steps

1. **Run the CI matrix.** It is written and validated but unexecuted; it already
   caught one packaging bug in simulation. Highest value per unit of effort.
2. **Re-measure mutation score** on a fresh seed after this change wave.
3. **Fix our own complexity violations** (§4.1) — currently the tool asks of
   others what it does not do itself.
4. **Real-repo coverage for the quality detector** in the remaining languages.
5. **Justify the thresholds empirically**, or document them honestly as
   conventions. This is the deepest open question and the only one that needs
   longitudinal data rather than more engineering.

---

## 7. Method note

Where a claim in this report has a number, that number was produced by running
something, and the command is in `validation/README.md` or `benchmark/`. Where a
claim has no number, it is described as unverified.

Two habits did most of the work and are worth carrying forward:

- **Check the tool against an independent source of truth**, not against itself.
  Every oracle — radon, semgrep, a real repository, a sabotaged threshold —
  found something the suite could not.
- **Distrust a perfect score.** 100% on the maintainability benchmark and 98.2%
  on a mutation seed were both artefacts. Investigating *why* a result looked
  good found two real bugs.
