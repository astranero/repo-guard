# ai-repo SPEC — Maintainable-by-Default Standard

**Purpose.** A concrete, machine-checkable standard for keeping a codebase
understandable and manageable — especially one written largely by AI models.
Every rule has a threshold, a severity, and an **implementation status**, so
"are we deviating from best practice?" is answered deterministically.

**Status legend.** `[E]` = enforced today by ai-repo · `[P]` = planned.
As of this revision **every rule is `[E]`** — nothing here is aspirational.

## Why this exists (research, 2026)

Three findings reframe what to measure. Each is **evidence, not law** — noted
where a claim rests on a single study.

1. **Architecture erosion is AI-specific.** Under Hexagonal constraints, a
   frontier model held a 0% architectural-violation rate while a smaller
   open-weight model hit ~80% — circular Domain↔Infrastructure dependencies and
   bypassed interface adapters. *Single comparative study; treat the magnitude as
   indicative, the direction as credible.* Deferring architecture reduces early
   friction but accelerates velocity decay; enforcement breaks even at 12–18
   months.
2. **AI code is locally simple, globally degraded.** Repository-scale tracking
   reports ~8× more adjacent code duplication and fewer refactored blocks under
   LLM assistance. *Single large-scale study.* Implication: per-function
   complexity looks fine while the system rots — duplication and system-level
   indices are the load-bearing signals.
3. **Fitness functions die of false positives.** Rules-as-CI-tests catch drift at
   commit time, but over-approximation causes alert fatigue and teams disable the
   gate. *Consistent across multiple sources.* Therefore every rule here must be
   **baseline-aware**: gate on *new* violations, never the existing backlog.

---

## 1. Principles

1. **Small units.** A function/file you can hold in your head.
2. **No duplication.** Say it once. Identical and near-identical logic is a refactor signal.
3. **Explicit boundaries.** Modules depend in one direction. No cycles.
4. **Self-describing.** Public API documented and typed. Entry points obvious.
5. **Tested and verified.** Tests exist, assert (not merely execute), and cover the code.
6. **Secure by default.** No injection sinks, secrets, or known-CWE patterns.
7. **Consistent.** One naming style per language, one format, one error pattern.
8. **Gate new debt, not old.** Baseline the backlog; fail CI only on regressions.

---

## 2. Rules & thresholds

Defaults, tunable per project via `.repo-guard/config.json` (with legacy `.ai/config.json` read fallback).

### 2.1 Size & complexity
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Cyclomatic complexity (per function) | ≤ 12 | medium | `[E]` |
| Function length | ≤ 60 lines | low | `[E]` |
| Nesting depth | ≤ 5 | low | `[E]` |
| Parameter count | ≤ 6 | low | `[E]` |
| File length (god-file) | ≤ 600 lines | low | `[E]` |

*Threshold basis:* McCabe's original paper proposed 10 as a complexity limit;
SonarQube's default cognitive-complexity threshold is 15. We use **12** as a
deliberate midpoint — it is a convention, not a derived constant. Length/nesting/
param limits are ai-repo defaults chosen for agent-context readability, and are
the values most likely to need per-project tuning.

### 2.2 Duplication & reuse
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Identical function body (Type-1) | 0 copies | medium if >2 copies, else low | `[E]` |
| Structurally identical / renamed (Type-2) | 0 copies | low | `[E]` |
| Near-similar functions (Type-3, Jaccard ≥ 0.80) | advisory | info | `[E]` |

Type-3 is a **suggestion**, never a gate failure — it invites extracting shared
logic. Jaccard 0.80 over 5-gram AST-leaf shingles is an empirical default tuned
to avoid false pairs on this codebase; expect to tune it.

### 2.3 Architecture & dependencies
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Circular module dependencies | 0 | high | `[E]` |
| Layer-boundary violations (config-declared) | 0 | high | `[E]` |
| Layer violation (built-in: Python `/api/` or `/routes/` importing a DB module) | 0 | high | `[E]` |
| God-module import ratio | >20 unique imports **and** <200 lines **and** ratio >0.30 | low | `[E]` |

Layer rules are declared in `.repo-guard/config.json` (or legacy `.ai/config.json`) under `architecture.layers` as
`{ name, path, may_depend_on: [...] }`; any import crossing a disallowed edge is a
violation. Same-layer and unlayered files are never flagged.

Cycle detection graphs **intra-project imports only** (Python via AST, JS/TS via
relative specifiers) and deliberately **excludes** imports that do not create a
runtime cycle: `if TYPE_CHECKING:` blocks and function-level (lazy) imports —
both are standard cycle-breaking techniques. Counting them produced false
11- and 15-module "cycles" on real repos during development.

### 2.4 Documentation & types (per file, Python)
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Public-function docstring coverage | ≥ 50% (files with ≥5 public fns) | low | `[E]` |
| Parameter type-hint coverage | ≥ 50% (files with ≥10 params) | low | `[E]` |
| Unused imports | 0 | low | `[E]` |

Minimum-population guards exist so tiny files don't trip coverage rules.

### 2.5 Testing
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Test files present | required | high | `[E]` |
| Test-to-source file ratio | ≥ 0.15 | medium | `[E]` |
| Assertion density (asserts / test fn) | ≥ 1.0 | medium | `[E]` |
| Line coverage (opt-in `--coverage`) | ≥ 80% | medium | `[E]` |

Assertion density is the anti-"coverage-theater" rule: it catches tests that
execute code without verifying anything. Line coverage executes the suite, so it
is **opt-in** (`ai-repo check --coverage`) and never part of a default scan; when
it cannot be measured (no `tests/`, coverage.py absent) it reports "not measured"
rather than fabricating a number.

### 2.6 Security
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Injection sinks (bare `eval`/`exec`) | 0 | high | `[E]` |
| Hardcoded secrets | 0 | high | `[E]` |
| Bare catch-all exception (category: `convention`) | 0 | high | `[E]` |
| Semgrep CWE findings (SQLi, XSS, deserialization, crypto…) | 0 new | high | `[E]` (requires semgrep installed) |
| Vulnerable dependencies (SCA, OSV.dev) | 0 known advisories | high | `[E]` |

Security checks are skipped in test/spec files, where secrets and `eval` are
intentional fixtures. Without semgrep installed, deep CWE classes (SQLi/XSS) are
**not detected** — measured recall drops from 0.86 to 0.71 (§8).

### 2.9 Dead code, naming quality & coupling
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Unreachable code (after return/raise/break) | 0 | medium | `[E]` |
| Unused private function (project-wide) | 0 | low | `[E]` |
| Placeholder identifiers (`data`, `tmp`, `helper`, `do_stuff`…) | 0 | low | `[E]` |
| Numbered-variant identifiers (`get_user2`) | 0 | low | `[E]` |
| Module fan-out / coupling (internal imports per module) | ≤ 12 | low | `[E]` |

Dead-private detection is **project-wide, not per-file**: Python's `_name`
convention is advisory and sibling modules import private helpers freely — a
per-file check reported 7 live helpers in click's `utils.py` as dead. Naming
quality flags only unambiguous placeholders; `wrapper` (the idiomatic
`functools.wraps` name), `processor`, `manager` and `process_data` are
deliberately **not** flagged after they produced false positives on real code.

### 2.7 Consistency
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| Function naming vs language canonical | flagged per offending function | medium | `[E]` |
| Naming drift within a file | minority style >30% of functions | low | `[E]` |
| Mixed indentation | ≥3 tab- and ≥3 space-indented lines | low | `[E]` |
| Mixed quote style | minority ≥35% of ≥20 strings | low | `[E]` |
| Mixed error-handling patterns in one file | ≥3 styles | medium | `[E]` |

A bare lowercase word (`main`, `run`, `rpad`) is convention-neutral and never
flagged. PascalCase is accepted in camelCase languages (constructors/factories).

### 2.8 Structure (AI-readiness)
| Rule | Threshold | Severity | Status |
|---|---|---|---|
| AGENTS.md (or CLAUDE.md / GEMINI.md) present | required | **low** | `[E]` |
| AGENTS.md size (token budget) | ≤ 150 lines | low | `[E]` |
| AGENTS.md has zero unfilled `TODO:`/`TBD` stubs | 0 stubs | low | `[E]` |
| AGENTS.md documents a runnable verify/test command | required | low | `[E]` |
| CLAUDE.md symlinked to AGENTS.md (when both exist) | recommended | low | `[E]` |

**These are advisory and excluded from the compliance gate (§5).** They describe
AI-agent readiness, not maintainability — a well-engineered repo without
AGENTS.md is not defective. (Earlier drafts rated these `high`, which made every
existing open-source repo instantly non-compliant. That was wrong.)

---

## 3. Maintainability aggregate  `[E]`

Per-rule gates miss system-level rot (research finding #2). Two indices:

- **Maintainability Index (MI)** — Coleman–Oman, **normalized to 0–100**, from a
  Halstead-volume token proxy, average cyclomatic complexity, LOC, and comment
  ratio. On the *normalized* scale the correct bands are the Visual Studio /
  radon convention: **≥20 good · 10–19 moderate · <10 poor**.
  ⚠ The familiar ">85 / 65–85 / <65" figures belong to the **raw 0–171** output.
  Applying them to normalized values initially rated click, cobra and byteorder
  all "difficult" — plainly wrong. Measured: click 20.4, cobra 27.7, ai-repo 24.0
  (good); ky 11.6, byteorder 14.3 (moderate); synthetic rotted code 0.0 (poor).
- **Technical Debt Ratio (TDR)** = estimated remediation effort ÷ development
  effort. SonarQube rating scale: **A ≤5% · B 6–10% · C 11–20% · D 21–50% · E >50%**.

**Gate: MI < 10 or TDR > 10% fails** (configurable via `metrics.*`), but only on
codebases of **≥ 200 code lines** — below that the aggregates are statistically
meaningless (a 6-line file with three advisory findings computes to a 17% debt
ratio), so they are reported as advisory and never gate. Both are also skipped
entirely under `--diff`, since neither can be scoped to a changed-file subset.

⚠ **MI is size-dominated — do not use it to catch complexity.** The formula's
complexity term is only `−0.23·CC`, swamped by `ln(LOC)` and `ln(volume)`: a
single function with cyclomatic complexity 76 still scores ~22 ("good"). MI tracks
size and comment density. Complexity is gated separately by §2.1, which is where
that rot is actually caught. Both indices are **estimates**, not measurements —
the Halstead term is a token proxy and the TDR effort weights are conventions.

---

## 4. Gating model  `[E]`

The anti-fatigue mechanism research says is mandatory. **Implemented.**

1. **Baseline once.** `repo-guard baseline` records current violations to
   `.repo-guard/quality-baseline.json` (and `security-baseline.json`, with legacy `.ai/` read fallback).
2. **Gate on new.** `ai-repo check --diff <range>` scopes to changed files and
   fails only on violations absent from the baseline.
3. **Burn down.** Review the baseline periodically; the file should shrink.
4. **Never silently cap.** If a scan skips or truncates, it says so.

---

## 5. Gating today (what actually happens)

`ai-repo check` runs quality + drift + structure and **exits non-zero when any
detector's Code Health score is below 70**, or when a detector crashes. Scores
are size-normalized (`log10` of weighted deductions ÷ file count), so a few
findings in a large repo score high.

**Compliance definition.** A project is SPEC-compliant when:
- no `high`-severity findings outside §2.8 (structure/AI-readiness is advisory), **and**
- quality and drift each score ≥ 70, **and**
- MI ≥ 10 and TDR ≤ 10%, **and**
- §2.5 testing gates pass.

Structure score is reported but never gates (§2.8 is advisory).

Note the two mechanisms differ by design: **severity** identifies what blocks;
**score** measures overall health. Low/medium findings degrade the score without
individually blocking — that is intentional, so a long tail of `low` findings can
still fail a project via the score.

---

## 6. Compliance mapping & gaps

| SPEC § | Enforced by | Status |
|---|---|---|
| 2.1 size/complexity | `quality` → `complexity` | ✅ |
| 2.2 duplication (3 tiers) | `drift` → `duplicate_code`, `similar_code` | ✅ |
| 2.3 circular deps | `drift` → `circular_dependency` (Tarjan SCC) | ✅ |
| 2.3 config layer rules | `drift` → `architecture_violation` (`architecture.layers`) | ✅ |
| 2.4 docs/types/unused | `quality` → `docs`, `types`, `convention` | ✅ Python only |
| 2.5 testing presence/density | `structure` → `testing` | ✅ |
| 2.5 line coverage | `check --coverage` → `coverage_gate` | ✅ |
| 2.6 security (source) | `quality` + Semgrep bridge | ✅ |
| 2.6 vulnerable deps (SCA) | `check` → `sca` (OSV.dev batch API) | ✅ |
| 2.7 consistency | `quality`/`drift` → `style`, `naming_drift`, `pattern_fragmentation` | ✅ |
| 2.8 structure | `structure` | ✅ (advisory) |
| 3 MI / TDR | `check` → `metrics` (Coleman-Oman MI + SonarQube TDR) | ✅ |
| 4 baseline + `--diff` gating | `baseline` cmd + `.repo-guard/quality-baseline.json`; `check --diff <range>` | ✅ |

### Roadmap

1. ~~Circular-dependency detection~~ — **done** (`dep_graph`, Tarjan SCC).
2. ~~Config-driven layer rules~~ — **done** (`architecture.layers`).
3. ~~MI + TDR~~ — **done** (`src/metrics.py`, surfaced by `check`).
4. ~~General quality baseline + working `--diff`~~ — **done**; §4 is live.
5. ~~Optional line coverage~~ — **done** (`--coverage`).
6. ~~Dependency scanning (SCA)~~ — **done** (OSV.dev).
7. ~~Dead code, meaningless identifiers, coupling~~ — **done** (§2.9).

**All SPEC rules are now enforced.** Remaining ideas, none implemented:

- **Public API surface size** — how much a module exposes.
- **Churn / change-coupling** — files that always change together (needs git history).
- **Module cohesion** (LCOM) — §2.9 measures fan-out, not internal cohesion.
- **Cross-language SCA breadth** — currently PyPI/npm/crates.io/Go; no Maven,
  NuGet, RubyGems, or Composer parsing.

---

## 7. Usage

Working today:

```bash
ai-repo check .                  # quality + security + drift + duplicates + structure
ai-repo quality . --no-security  # skip the Semgrep pass (offline / speed)
ai-repo drift .                  # structural drift + clone detection
ai-repo structure .              # AI-readiness audit
ai-repo quality . --update-baseline   # security baseline (semgrep) — works
```

```bash
ai-repo baseline .                    # record current findings as accepted baseline
ai-repo check . --diff HEAD~1..HEAD   # gate ONLY new violations (CI)
```

```bash
ai-repo check . --coverage       # + line coverage (runs the test suite)
ai-repo check . --no-sca         # skip the dependency (OSV) lookup
```

---

## 8. Measured performance

Security detection, SARD/Juliet-style paired vulnerable/safe cases
(`benchmark/run_benchmark.py`):

| Engine | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| built-in only | 1.00 | 0.71 | 0.83 | 86% |
| + Semgrep | 1.00 | 0.86 | 0.92 | 93% |

Zero false positives in both configurations. Misses without Semgrep are SQLi
(CWE-89) and XSS (CWE-79). This benchmark covers **security only** — no
maintainability rule in §2.1–2.5 has a measured precision/recall figure yet, and
claims about them should be read accordingly.
