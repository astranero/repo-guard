# ai-repo

**AI-friendly coding project toolkit.** Extract conventions, detect AI slop, measure structural drift, and validate agent config files.

```
ai-repo check                     # ← start here: every check, with scores
ai-repo baseline                  # accept today's debt; gate on new debt only
ai-repo new my-api --lang py      # Create project with .ai/ hub
ai-repo init                      # Add .ai/ to existing project
ai-repo taste                     # Extract conventions → AGENTS.md + CLAUDE.md + .cursorrules
ai-repo slop --threshold 70       # Detect AI slop (over-mocking, style drift, boilerplate)
ai-repo drift --threshold 70      # Detect structural drift (pattern fragmentation, naming drift)
ai-repo sync                      # Validate convention files are aligned
ai-repo ci                        # Generate GitHub Actions PR quality gate
ai-repo health                    # Check AI readiness & taste score
```

## Commands

| Command | Purpose |
|---------|---------|
| `check` | **Everything at once** — quality + security + drift + duplicates + structure, with scores. Alias: `all`. Start here; it is what CI and agents run. |
| `baseline` | Accept today's findings. `check` afterwards gates on **new** debt only. |
| `quality` | Code quality + Semgrep SAST (security on by default). Aliases: `slop`, `lint`. Reports 0–100 Code Health. |
| `drift` | Structural drift: naming drift, pattern fragmentation, architecture, **duplicate-code (clone) detection**. |
| `reflect` | Condensed `quality` + `drift`, shaped for an agent's fix loop rather than a human. |
| `taste` | Extract 8+ convention categories → AGENTS.md, CLAUDE.md, .cursorrules, .ai/taste.md. Alias: `scan`. |
| `new` | Create a project with native tooling (uv, npm, cargo, go) + `.ai/` context hub. Alias: `create`. |
| `init` | Add a `.ai/` context hub to an existing project. |
| `sync` | Validate convention files: AGENTS.md ↔ CLAUDE.md ↔ .cursorrules consistency. |
| `ci` | Generate `.github/workflows/slop-check.yml` with PR comment annotations. |
| `health` | Inspect project AI readiness (includes the security pass). |

**Structure** is not a command — it is one of the three scores `check` reports
(alongside quality and drift), covering AGENTS.md size, the `.ai/` hub, god-files
and test health.

### Exit codes

Every command exits **0 even when it reports issues**. Read the scores, not the
exit code; use `--threshold` to turn a score into a gate.

```bash
ai-repo quality --threshold 70    # non-zero exit below 70
```

## Install

Global install (recommended — analysis commands `taste`/`slop`/`drift`/`reflect`):

```bash
uv tool install ai-repo
```

`uv tool` is 10–100× faster than pipx and sidesteps PEP 668 (which breaks global
`pip install` on modern Linux). Alternatives:

```bash
pipx install ai-repo          # if you prefer pipx
pip install ai-repo           # into an active venv
```

Optional SOTA security scanning (Semgrep bridge):

```bash
uv tool install "ai-repo[security]"   # adds `slop --security`
```

Full shell CLI (scaffolding: `new`/`init`/`ci`/`sync`/`health`) from a source checkout:

```bash
ln -sf "$(pwd)/ai-repo.sh" ~/.local/bin/ai-repo
ai-repo --help
```

## Multi-language

`taste`, `slop`, and `drift` parse **35+ languages** with real tree-sitter ASTs
(via `tree-sitter-language-pack`) — Python, TypeScript/JS, Rust, Go, Java, C/C++,
Ruby, and more. Naming conventions are checked **deterministically per language**
(PEP 8 snake_case, Go MixedCaps, TS camelCase, …), not by statistical guessing —
so Rust `snake_case` and Go `PascalCase` are never false-flagged. Non-tree-sitter
languages fall back to regex line-matching.

## Security (optional)

`ai-repo slop --security` runs [Semgrep](https://semgrep.dev) (if installed) and
merges its findings. Alert-fatigue defenses:

```bash
ai-repo slop . --security                 # scan + merge SAST findings
ai-repo slop . --update-baseline          # accept current findings as baseline
ai-repo slop . --security --diff HEAD~1   # scan only changed files (CI)
```

Baselined findings (`.ai/security-baseline.json`) are suppressed, so only **new**
issues surface.

## What `quality` checks

Security (eval/exec injection, hardcoded secrets, bare except + Semgrep), naming
conventions, **cyclomatic complexity / function length / nesting depth / param
count**, over-mocking, **docstring & type-hint coverage** (Python), **unused
imports**, **mixed indentation & quote style**, boilerplate, TODO debt. `drift`
adds naming drift, pattern fragmentation, architecture, and **duplicate + similar
function detection** (identical, renamed, and near-similar "consider reuse"
suggestions).

## SPEC compliance

[SPEC.md](SPEC.md) is the machine-checkable standard this tool enforces: ~35 rules
with thresholds, severities, and an implementation status for each. `ai-repo check`
reports against it.

```bash
ai-repo check .                       # all checks + MI/TDR + dependency scan
ai-repo check . --coverage            # + line coverage (runs the test suite)
ai-repo check . --diff HEAD~1..HEAD   # gate only NEW violations (CI)
ai-repo baseline .                    # accept the existing backlog once
```

Covers: complexity/size, duplication (identical, renamed, near-similar),
circular dependencies + layer rules, dead code, naming quality, coupling,
docstring/type coverage, test health + line coverage, security (built-in +
Semgrep + OSV dependency advisories), consistency, and AI-readiness structure —
plus Maintainability Index and Technical Debt Ratio aggregates.

## Benchmark

`benchmark/run_benchmark.py` scores security detection SARD/Juliet-style (paired
vulnerable/safe cases per CWE) as a binary classifier:

```bash
python benchmark/run_benchmark.py             # built-in labeled suite
python benchmark/run_benchmark.py --sard DIR  # score a SARD/Juliet tree
```

Built-in engine: **precision 1.00, recall 0.71** — perfect on eval/exec/secrets/
bare-except with zero false positives; misses SQLi/XSS (install Semgrep to close
the gap). The benchmark measures the gap honestly rather than hiding it.

## Research

Deep research reports on AI slop, neuro-symbolic AI, convention formats, and AST vs LLM code review are in [`research/`](research/).

## How it works

- **`taste`**: libcst AST for Python; tree-sitter AST for 35+ other languages (regex fallback). Confidence-weighted convention profiles.
- **`slop`**: libcst AST for Python + tree-sitter AST naming checks for other languages + universal line-based signals. Optional Semgrep SAST bridge. 16+ signals.
- **`drift`**: Deterministic tree-sitter AST analysis + git history, with per-language canonical naming rules. No LLM needed.
- **`sync`**: Checks AGENTS.md is canonical source, CLAUDE.md is symlinked, convention counts match.