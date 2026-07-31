# Validation — how we know the tool actually works

A passing test suite is not evidence. A test can call a function and assert
`is not None`, passing whether the logic is correct or catastrophically wrong.
Worse, a test written *against* a buggy implementation faithfully encodes the bug.

So we validate three independent ways, each answering a different question.

| Question | Method | Tool |
|---|---|---|
| Do our tests actually constrain our code? | Mutation testing | `mutation_test.py` |
| Are our *answers* correct? | Differential testing vs independent implementations | `differential_test.py` |
| What is our detection rate on labeled data? | Ground-truth benchmark | `../benchmark/run_benchmark.py` |

## 1. Mutation testing — "are the tests real?"

Inject a deliberate bug, re-run the suite. If the suite still passes, that line is
untested in any meaningful sense.

```bash
python validation/mutation_test.py --max 40 --seed 1234
```

### The headline number, honestly

| Sample | Score | What it means |
|---|---|---|
| seed 1234, 40 mutants | 75.0% | the sample I **wrote tests against** — ignore |
| seed 777, 100 mutants (held-out) | 49.0% | unbiased, before the threshold-test campaign |
| seed 999, 100 mutants (held-out) | 47.0% | unbiased, **independent replication** |
| **seed 55501, 60 mutants (held-out)** | **81.0%** | after the campaign |
| **seed 77213, 60 mutants (held-out)** | **75.0%** | independent replication (strict 73.7%) |
| seed 31337, 60 mutants | 81.4% → 98.2% | held-out once, then **tuned against** — no longer quotable |
| **seed 90210, 60 mutants (held-out)** | **89.7%** | **current honest figure** (strict 88.1%) |

**The current figure is 89.7%, from seed 90210 — the only seed measured after
the second round of survivor work and never used to write a test.**

Seed 31337 illustrates the trap in one row: it read 81.4% as a held-out sample,
its 11 survivors were then worked, and it now reads 98.2%. That 98.2% is
meaningless as an estimate — it is the training score. Once you tune against a
seed, retire it.

Iterating against a seed and then reporting that seed's score is the
mutation-testing equivalent of evaluating on your training set. Every number in
the table above except the first comes from a seed never used to write a test —
the tuning seed reads 78.3% and is deliberately excluded.

The jump from ~48% to ~90% came from 165 tests added in six systematic passes
(below), not from chasing the named survivors of any one sample. Two pieces of
evidence that it generalised rather than overfit: the held-out runs' survivors sit
on **entirely different lines** from the tuning seed's, and three independent
seeds agree to within 6 points.

### What actually raised the score

| Pass | Tests | Method |
|---|---|---|
| `test_thresholds_slop.py` | 17 | every threshold gets a **triple** — exactly at, just below, just above |
| `test_thresholds_drift.py` | 28 | same, plus exact line-number and severity assertions |
| `test_thresholds_taste.py` | 29 | drive `_compute_conventions` off a seeded stats table; assert confidences **exactly** |
| `test_mutation_kills.py` | 36 | one test per named survivor, each documenting the mutant it kills |
| `test_taste_visitor.py` | 35 | the libcst visitor — the data-collection core every convention is computed from |
| `test_mutation_kills_2.py` | 20 | second survivor round; two of that round's survivors were instead **proven equivalent** |

The four techniques that did the work:

1. **Boundary triples.** A mid-range case cannot distinguish `>` from `>=`.
2. **Exact values, never relative.** `assertEqual(depth, 4)` kills an off-by-one;
   `assertGreater(depth, 0)` does not.
3. **Structured-output equality.** Comparing a whole dict pins every field at once.
4. **One test per code path** — several survivors lived in a branch a
   superficially-related test never entered.

### Progress on the worked sample (seed 1234, same 40 mutants throughout)

| Run | Score | Note |
|---|---|---|
| initial | 23.3% | **harness bug** — mutated docstring prose, which no test can catch |
| harness fixed (AST string-literal exclusion) | 40.0% | first trustworthy number |
| + `tests/test_boundaries.py` | 47.5% | |
| + `tests/test_survivors.py` | 65.0% | |
| + fixed 4 weak tests found by re-measuring | 75.0% | on this sample only |

### Where the real gaps are (independent 100-mutant sample)

| Module | Killed |
|---|---|
| `dep_graph.py` | 89% |
| `ai_repo_cli.py` | 62% |
| `ts_engine.py` | 57% |
| `slop_detector.py` | 44% |
| `sca.py`, `taste_extractor.py` | 40% |
| `drift_detector.py`, `structure_detector.py`, `security_bridge.py` | 33% |
| `coverage_gate.py` | 25% |
| `metrics.py` | 20% |

`metrics.py` and `coverage_gate.py` are the weakest — and `metrics.py` feeds a
**gated** number (MI/TDR), so a silent regression there changes pass/fail verdicts.

Of the 10 remaining survivors, **6 are equivalent mutants** — provably unkillable:

| Survivor | Why no test can kill it |
|---|---|
| `drift_detector.py:98` `num_files == 0` | with 0 files both branches yield 100.0 (`log10(1)/max(1,0) == 0`) |
| `slop_detector.py:733` `total_lines > 0` | a zero-line file already returned earlier |
| `security_bridge.py:104` | the mutation hits `parents=`, not `exist_ok=`; the parent dir always exists |
| `security_bridge.py:133` `<` vs `<=` | diverges only on the exact boundary microsecond |
| `security_bridge.py:144` | only reachable by running a real `uv/pip install` |
| `drift_detector.py:452` `comparisons += 1` | affects only a performance cap, never output |

So the effective score against *killable* mutants is **30/34 ≈ 88%**. The 4 genuinely
open gaps are in `taste_extractor` (two `> 0` guards, one `and`) and the semgrep
availability guard.

### Re-measuring exposed 4 of my own tests as too weak

Writing a test for a survivor is not the same as killing it. Re-running with the
same seed proved these did nothing, and each failure mode is worth knowing:

| Test | Why it failed to constrain the code |
|---|---|
| reflect truncation | asserted at 8 and 4 locations — **straddled** the `> 5` boundary without landing on 5 |
| `node_modules` exclusion | asserted `files_analyzed == 1`; dropping the `not` also yields 1 file — just the wrong one |
| threshold exit code | exercised the normal-output branch; the mutant was in the **`--reflect`** branch's own comparison |
| line numbers | tested `function_signatures`; the mutant was in `extract_symbols`' separate conversion |

The lesson generalises: a boundary test must land **exactly on** the boundary, and
an assertion must distinguish the mutant's output from the correct output.

### Chasing survivors doesn't scale; enumerating thresholds does

An early attempt added 23 tests aimed at named survivors in the weakest modules.
The worked sample went 65% → 75%; the held-out estimate stayed at ~48%. Fixing
the survivors a sample happens to name only fixes those survivors.

What worked instead was picking the modules holding the most mutation sites and
enumerating **every threshold in them**, boundary by boundary, whether or not a
sample had flagged it. `slop_detector` (19.5% of all sites), `taste_extractor`
(16.3%) and `drift_detector` (15.0%) together account for half the codebase's
mutable surface; covering their thresholds systematically moved the held-out
score from ~48% to 81%.

The distinction matters: a survivor list is a *sample* of your weaknesses, not an
inventory. Work the inventory.

## 2. Differential testing — "are the answers right?"

Our own tests cannot establish correctness. An external oracle can.

| Our metric | Oracle | Result |
|---|---|---|
| Cyclomatic complexity | `radon cc` | **97.3% agreement** (147 functions) |
| Maintainability Index | `radon mi` | **Spearman ρ = 0.978** rank agreement |
| Unused imports | `pylint W0611` | we found 5 pylint missed; hand-verified correct |
| Circular imports | `pylint R0401` | both report 0 on our source |
| Security findings | `bandit` | bandit's extras are outside our documented scope |
| Vulnerable deps | `pip-audit` | **exact agreement** on the vulnerable set |

```bash
python validation/differential_test.py src
```

### Bugs found by installing semgrep and running it for real

The bridge passed every test while semgrep was absent. Three defects appeared
within minutes of it being present:

- **Semgrep paths were absolute, built-in paths relative.** One report mixed
  `vuln.py:9` with `/private/var/folders/.../vuln.py:5` — unusable in CI, and it
  breaks any grouping or deduplication keyed on file.
- **The same defect was reported twice.** One `eval()` appeared as both
  "Dangerous use of `eval()`" (built-in, high) and "Detected the use of eval()"
  (semgrep, medium), and the score was penalised twice for it. The built-in
  checks are a fallback for when semgrep is missing; they are now suppressed on
  lines semgrep also flags — carrying the stronger severity across, so the gate
  cannot silently weaken.
- **`uv pip install` requires an active virtualenv** and exits with "No virtual
  environment found" otherwise — the common case for a CLI run from a plain
  shell. The failure was swallowed as non-fatal, so the uv path silently never
  upgraded anything. `uv tool install` is now tried when no venv is active.

Also: `quality_check.py` allowed the unit suite 30 seconds and reported the
resulting **timeout as a test failure**. With semgrep installed the suite really
shells out to it and takes ~2 minutes. A timeout is not a failing test, and
saying so was a lie about what happened.

### Bugs this found in our code

- **Layer rule never fired for top-level directories.** The API-layer check tested
  `'/api/' in rel_path`, but a relative path has no leading slash — so the
  commonest layout of all, an `api/` directory at the repository root, was never
  checked. A DB import there passed silently. Now matched on path *components*.
- **Convention feedback bled across conventions.** `taste-extractor --feedback`
  matched entries with `entry["pattern"] == pattern`, where `pattern` was the raw
  argument — true for *every* convention. Rejecting one convention silently
  re-scored all the others. Now matches the qualified key or the bare pattern.
- **The libcst visitor never saw module-level imports.** Both the unittest and
  mock detectors walked `Module.body` testing `isinstance(stmt, cst.Import)` —
  but libcst wraps every module-level statement in a `SimpleStatementLine`, so
  the test could never match. `mock_imports` was therefore **always zero**, and
  the mock-to-assertion ratio (a real quality signal) was computed from a
  hard-zero numerator. This project's own generated profile said "0 mock imports
  / 400 assertions" and nobody questioned it. Detection moved into the
  `visit_Import` / `visit_ImportFrom` hooks libcst actually dispatches.
- **`# noqa: F401` was ignored.** An intentional availability probe
  (`try: import coverage  # noqa: F401`) was reported as an unused import — a
  false positive the author had already annotated against.
- **Complexity under-counted.** Comprehension `for`/`if` clauses were not treated
  as branches, so `[x for x in xs if not any(...)]` scored 1 where radon scored 4.
  Complexity is a *gated* metric, so we were silently **missing violations**.
  Fixed → agreement rose 86.4% → 97.3%.

### Bugs this found in the validation harness itself

- Mutating docstrings (understated the mutation score by ~17 points).
- pip-audit failing silently and being reported as "no vulnerabilities" — a
  **fabricated agreement**, the exact failure mode this harness exists to prevent.
  It now reports `oracle_failed` explicitly.

## 3. Ground-truth benchmark — "what is the detection rate?"

Paired vulnerable/safe cases per CWE, scored as a binary classifier.

```bash
python benchmark/run_benchmark.py              # built-in engine
python benchmark/run_benchmark.py --semgrep    # + Semgrep bridge
```

| Engine | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| built-in | 1.00 | 0.71 | 0.83 | 86% |
| + Semgrep | 1.00 | 0.86 | 0.92 | 93% |

**Verified against a real semgrep 1.172.0 (2026-07-31).** Until then the bridge
had only ever been exercised through an injected fake, so these numbers were
projections. They reproduce exactly. Semgrep closes the SQL-injection gap
(CWE-89 recall 0.00 → 1.00).

The remaining miss is **CWE-79 (XSS)**, and it is not our bug: semgrep's `auto`
config returns zero results for a bare `el.innerHTML = s` in a standalone `.js`
file — those rules want framework context or a taint source. Verified directly
rather than assumed.

Plus SCA controls: 5/5 known-vulnerable packages flagged, and the one genuinely
current package (`packaging==24.1`) correctly clean.

**A caution learned here:** four packages I labelled "clean" were flagged, and I
initially recorded them as false positives. They were not — `requests 2.32.3`,
`jinja2 3.1.4` and `urllib3 2.2.3` all carry real advisories. **My labels were
wrong, the tool was right.** Ground truth must come from the advisory database,
not from memory.

## 4. Maintainability benchmark — "are the GATING rules right?"

Security had measured precision/recall; SPEC §2.1-2.5 did not. Those rules gate
builds, so shipping them unmeasured meant asking people to fail a pipeline on an
unverified signal.

```bash
python benchmark/run_maintainability_benchmark.py
```

**36 labelled cases, precision 1.00, recall 1.00, accuracy 100%.**

The negatives are adversarial by construction — they sit exactly ON the limit
(complexity 12, depth 5, params 6), not comfortably inside it. A hard tier
covers the known-weak spots: comprehension complexity, Type-2 renamed clones,
three-module cycles, `__all__` re-exports, `# noqa`, test-file exemptions and
vendored code.

### The benchmark's own bug — and why a perfect score proved nothing

The first version scored 100% and was **blind**. Sabotaging the cyclomatic limit
to 999 changed the result not at all.

It matched findings by CATEGORY, but all four complexity sub-rules share the
category `complexity` — and a 15-branch function is also a long one, so a
*length* finding was being scored as a cyclomatic hit. Matching now requires the
rule's specific message.

Chasing that down exposed a real defect in the tool: `COMPLEXITY_MAX`,
`LENGTH_MAX`, `DEPTH_MAX` and `PARAMS_MAX` were declared in `slop_detector` as
module constants that **never took effect**. `config.load()` always merges
`config.DEFAULTS`, so the `.get(key, CONSTANT)` fallbacks could not fire — a
maintainer editing the constant that looked authoritative would have seen no
change whatsoever. The constants are gone; `config.DEFAULTS` is the one source.

`tests/test_benchmark_sensitivity.py` now sabotages each threshold and asserts
the benchmark notices, so it can never go blind again. **A benchmark that cannot
fail is not evidence.**

## Systemic fixes (researched, not guessed)

The individual bugs were fixable and are fixed. The *classes* they belong to
needed research; three findings drove three changes.

| Finding | Change |
|---|---|
| Static analysers miss 47–80% of vulnerabilities, and **22% of known-vulnerable commits produce zero warnings** — silent false negatives are weaponised | Every skipped file is now recorded with a reason and reported (`Not analyzed: 34 file(s) — gitattributes: 4, vendored: 30`). "Analyzed nothing" can no longer look like "found nothing" |
| A directory list is fragile; **GitHub Linguist** combines `.gitattributes` (`linguist-vendored` / `linguist-generated`) with generated-file headers | `src/vendoring.py` honours `.gitattributes`, detects generator headers (`@generated`, `DO NOT EDIT`, `Code generated by`), keeps paths as fallback, and is configurable (`vendoring.enabled`, `extra_dirs`). Validated on jq, which really does mark 4 files vendored |
| **Equivalent Mutant Suppression** stops unkillable mutants depressing the score | The harness carries a proven-equivalent list with the proof for each, excludes them from the denominator, and prints them separately |

Note the deliberate asymmetry: the vendor exclusion *creates* a
silent-false-negative risk of its own (a project's own `external/` directory
would be dropped), which is exactly why the skip report is mandatory rather than
optional.

## What none of this proves

- 89.7% means roughly **one injected bug in ten still passes unnoticed**. Untested ≠ incorrect, but untested means a future regression
  may pass silently. The remaining survivors cluster in CLI argument handling and
  the semgrep bridge.
- Some mutants cannot execute here at all: the `except ImportError` fallbacks of
  optional dependencies, and every semgrep code path when semgrep is not
  installed. The harness reports these **separately** (`UNREACHABLE`) rather than
  folding them into "equivalent" — they may well be killable on another machine,
  and quietly absolving them would inflate the score. A strict figure counting
  them as survivors is printed alongside.
- Differential agreement is evidence, not proof: two implementations can share a
  misconception. It is far stronger than a suite agreeing with itself.
- The benchmark covers **security only**. No maintainability rule (§2.1–2.5) has a
  measured precision/recall figure, and claims about them should be read that way.
- Real-repo testing (click, cobra, ky, byteorder, DVWA, NodeGoat) found **8
  false-positive classes** that unit tests never would have. Running against
  unfamiliar real code remains the highest-yield check available.

## Reproducing everything

```bash
uv pip install radon pylint bandit pip-audit coverage   # oracles
python validation/mutation_test.py --max 40 --seed 1234
python validation/differential_test.py src
python benchmark/run_benchmark.py
python -m pytest tests/ -q
```
