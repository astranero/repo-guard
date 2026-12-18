# repo-guard

**Repository quality, security, drift, and taste auditor** (CLI entry points: `repo-guard` and `ai-repo`).

Inspect code quality, SonarSource cognitive complexity, structural drift, code clones, dependency vulnerabilities, and AI-agent readiness across 35+ languages — in pure Python with zero Bash dependency.

```bash
repo-guard check .                                    # all checks: quality + SAST + AI guard + drift + git forensics + SCA/KEV/EPSS + SBOM
repo-guard check . --sarif report.sarif --html report.html --sbom bom.cdx.json --sbom-profile eu-cra --vex bom.openvex.json
repo-guard check . --format agent-plan                # Persona-3 CodeReduce minimal-context fix plan JSON for AI agents
repo-guard sbom . --format cyclonedx --profile eu-cra -o bom.cdx.json  # BSI TR-03183-2 EU CRA CycloneDX 1.6 or SPDX 2.3 SBOM
repo-guard vex . -o .ai/vex.openvex.json              # CISA OpenVEX 0.2.0 Living VEX with 90d validity horizons
repo-guard ai-guard .                                 # Trojan Source, AI rules, MCP ASI01-10, hooks, CI/CD & Docker audit
repo-guard mcp-pin .                                  # SHA-256 pin MCP configs into .ai/mcp-lock.json (CVE-2025-54136)
repo-guard serve ~/projects --project ~/projects/my-app --port 18768  # Live React 19 Workbench + Live Watch + Auth/CSRF + MCP (/mcp)
repo-guard doctor .                                   # 7-point diagnostic: offline AST, Semgrep, SQLite cache, hooks & MCP locks
repo-guard install-mcp --target antigravity --workspace ~/projects    # Register 8-tool MCP server in Antigravity, Claude, or Cursor
repo-guard mcp-serve .                                # Start native zero-dependency MCP JSON-RPC 2.0 stdio server (8 tools)
repo-guard install-hooks . --target claude            # Install PreToolUse/PostToolUse hooks (claude|cursor|codex)
repo-guard quality --no-security src/scoring.py       # single-file scan (flags work before or after path)
repo-guard quality . --format sarif                   # GitHub Code Scanning SARIF 2.1.0 on stdout
repo-guard drift . --threshold 70                     # structural drift, cycles & multi-tier clone detection
repo-guard taste .                                    # extract conventions → AGENTS.md, CLAUDE.md, .cursorrules, .ai/
repo-guard baseline .                                 # accept existing debt; gate future runs on NEW debt only
repo-guard reflect .                                  # condensed quality + drift loop for AI coding agents
repo-guard init .                                     # add .ai/ context hub to an existing repo
repo-guard ci . --threshold 75                        # generate safe GitHub Actions PR workflow
repo-guard sync .                                     # validate AGENTS.md ↔ CLAUDE.md ↔ .cursorrules alignment
repo-guard health .                                   # inspect AI readiness & quick Code Health score
repo-guard new my-api --lang py                       # scaffold new project + .ai/ hub
```

> Both `repo-guard` and `ai-repo` invoke the exact same pure-Python CLI (`src/ai_repo_cli.py`).

## Commands

| Command | Purpose |
|---------|---------|
| `serve` | Launch the local **React 19 + Tailwind v4 Engineering Workbench** (`127.0.0.1`, per-session 256-bit auth + CSRF guard) with multi-project Portfolio, Branch Diff scope, live SSE streaming scans, Live Watch auto-rescan, atomic Baseline/Snooze/Not-Useful/OpenVEX write-back, 22+ deterministic Autofix codemods + Local Test Proof runner, Attack-Path DAGs, Circle-Pack + HEB Coupling maps, and Streamable HTTP MCP (`/mcp`). |
| `doctor` | Run a 7-point diagnostic verifying offline Tree-sitter/LibCST engines, Semgrep bridge, SQLite content-hash AST cache, React SPA bundle, agent lifecycle hooks, and MCP rug-pull lock integrity. |
| `mcp-serve` | Run the native zero-dependency **MCP JSON-RPC 2.0 stdio server** exposing 8 tools (`rg_analyze_project`, `rg_list_projects`, `rg_check_diff`, `rg_verify_package`, `rg_hotspot_context`, `rg_audit_mcp`, `rg_generate_sbom`, `rg_fix_plan`). |
| `install-mcp` | Register `repo-guard` automatically in Antigravity, Claude Code/Desktop, or Cursor MCP configuration (`--target antigravity|claude|cursor`). |
| `check` | **Everything at once** — quality + offline OWASP/CWE SAST + Semgrep + AI Guard + drift + structure + MI/TDR + SCA + SBOM. Alias: `all`. |
| `sbom` | Generate **CycloneDX 1.6 (ECMA-424)** or **SPDX 2.3** SBOMs across Python (`uv.lock`, `poetry.lock`, `Pipfile.lock`, `requirements*.txt`, `pyproject.toml`), JS/TS (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`), Rust, Go, Ruby, PHP, and GitHub Actions, with OSV vulnerability enrichment and NTIA quality scoring. |
| `ai-guard` | Audit **Trojan Source** Bidi / invisible Unicode Tag smuggling (`U+E0000–U+E01EF`), AI rules-file poisoning (`AGENTS.md`, `.cursorrules`, `SKILL.md`), GitHub Actions CI injection/pinning, and Dockerfile hardening. |
| `quality` | Code quality + Cognitive & Cyclomatic Complexity + offline OWASP/CWE SAST + Semgrep SAST. Aliases: `slop`, `lint`. |
| `drift` | Structural drift: naming drift, pattern fragmentation, circular dependencies, layer rules, and 3-tier clone detection. |
| `taste` | Extract 8+ convention categories → `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.ai/taste.md`. Alias: `scan`. |
| `baseline` | Record current findings in `.ai/quality-baseline.json`; subsequent `check` runs gate on **new** debt only. |
| `reflect` | Condensed `quality` + `drift` output shaped for an autonomous agent's fix loop. |
| `init` | Add a `.ai/` context hub to an existing project (pure Python, cross-platform). |
| `ci` | Generate a safe `.github/workflows/slop-check.yml` PR quality gate (no CWE-78 ref injection). |
| `sync` | Validate `AGENTS.md` ↔ `CLAUDE.md` symlink ↔ `.cursorrules` alignment. |
| `health` | Inspect `.ai/` context hub, rule files, tracked files, and quick Code Health score. |
| `new` | Create a new Python, TypeScript, Rust, or Go project with `.ai/` hub. Alias: `create`. |

**Structure** is reported as one of the three health scores inside `check` (alongside quality and drift), covering `AGENTS.md` token-budget size, `.ai/` hub, god-files (>600 lines), and test health.

## Install

Pure-Python install — provides **100% of analysis and scaffolding commands** on macOS, Linux, and Windows with zero Bash dependency:

```bash
uv tool install repo-guard
```

Alternatives:

```bash
pipx install repo-guard
pip install repo-guard
```

Optional SOTA SAST scanning (Semgrep bridge):

```bash
uv tool install "repo-guard[security]"
```

From a source checkout, `./ai-repo.sh` remains available as a thin wrapper around the pure-Python CLI:

```bash
ln -sf "$(pwd)/ai-repo.sh" ~/.local/bin/repo-guard
```

## Key Capabilities

### Cognitive Complexity & Multi-Language ASTs
- Parses **35+ languages** with real Tree-sitter ASTs (`tree-sitter-language-pack`) and LibCST for Python.
- Measures **SonarSource Cognitive Complexity** (default limit `15`, configurable via `.ai/config.json`) alongside McCabe Cyclomatic Complexity (`12`), function length (`60`), nesting depth (`5`), and parameter count (`6`).
- Checks naming conventions deterministically per language (PEP 8 `snake_case`, Go `MixedCaps`, TS/JS `camelCase`, etc.).

### `.gitignore` & Vendoring Awareness
- Respects nested `.gitignore` files, negation (`!`) rules, directory rules, and `.gitattributes` (`linguist-vendored`, `linguist-generated`) across all detectors and metric walkers.
- Explicit `--files` and single-file invocations (`repo-guard quality --no-security src/scoring.py`) always analyze the requested target directly.

### Local React 19 Workbench, MCP Server & Static HTML Export
- **Live Interactive Workbench (`repo-guard serve <workspace>`):** Offline-bundled React 19 + Tailwind v4 SPA (`Obsidian Instrument` OKLCH dark/light theme, dual-viewport side-pane + desktop split-pane layout, `⌘K` universal command palette, WCAG 2.1.4 keyboard shortcuts). Supports on-demand project switching, Git-Diff ("Clean as You Code") scoping, SSE streaming scans, atomic write-back (Baseline, Snooze, Tricorder "Not Useful" telemetry, guided CISA OpenVEX 0.2.0 attestation), SHA-256-guarded Autofix diffs with undo, Reachability Attack-Path DAGs, `d3-hierarchy` Circle-Pack + HEB Change-Coupling maps, and live MCP tool telemetry.
- **Native MCP Server (`repo-guard mcp-serve` & `POST /mcp`):** Exposes 8 tools (`rg_analyze_project`, `rg_list_projects`, `rg_check_diff`, `rg_verify_package`, `rg_hotspot_context`, `rg_audit_mcp`, `rg_generate_sbom`, `rg_fix_plan`) over both stdio JSON-RPC 2.0 and Streamable HTTP.
- **SARIF 2.1.0 (`--format sarif` or `--sarif <path>`):** GitHub Code Scanning compliant output with deduplicated `driver.rules`, POSIX relative URIs, deterministic SHA-256 `partialFingerprints["primaryLocationLineHash"]`, and `relatedLocations` linking duplicate/similar code sites.
- **Self-Contained WCAG 2.2 HTML Dashboard (`--html <path>`):** Zero external CDN dependencies, strict `html.escape()` XSS protection on all interpolated paths/messages/symbols, dark/light `prefers-color-scheme`, `prefers-reduced-motion`, `:focus-visible`, SVG gauges (Quality, Drift, Structure, MI, TDR), and progressive-enhancement severity/category/search filters.

### Security (Built-in AST + Semgrep SAST + SCA)
- AST/Tree-sitter call-site detection catches `eval()`, `exec()`, `child_process.exec`/`execSync`, `subprocess(..., shell=True)`, and hardcoded secrets with zero false positives on declarations, comments, docstrings, `RegExp.exec()`, or empty placeholders.
- Integrates [Semgrep](https://semgrep.dev) automatically when installed, with configurable `--security-timeout <sec>` (default `60s`), `--no-security` offline skip, and `.ai/security-baseline.json` suppression.
- `check` runs optional OSV.dev dependency vulnerability scanning (`--no-sca` to skip).

### CLI Ergonomics
- Proper `argparse` parsing across all subcommands: flags work identically before or after paths (`repo-guard quality --no-security src/scoring.py` and `repo-guard quality src/scoring.py --no-security`).
- Single-file paths work directly on `quality`/`slop`/`lint` and `drift`.

## SPEC Compliance & Benchmarks

[SPEC.md](SPEC.md) defines the ~35 rules enforced by `repo-guard check`:

```bash
repo-guard check .                                    # all checks + MI/TDR + SCA
repo-guard check . --coverage                         # + line coverage floor
repo-guard check . --diff HEAD~1..HEAD                # gate only NEW violations in CI
repo-guard baseline .                                 # record existing backlog once
```

Run the bundled benchmarks:

```bash
python3 benchmark/run_benchmark.py                    # paired CWE security suite (7/7 CWEs, 1.00 F1)
python3 benchmark/run_maintainability_benchmark.py    # 36-case maintainability suite (1.00 F1)
python3 benchmark/run_external_benchmark.py           # 100-case multi-file taint + CredData secrets + OWASP/AI Guard suite (1.00 F1, 0.00 FPR)
```

## Architecture

- **`src/ai_repo_cli.py` + `src/cli_scaffolding.py`**: Pure-Python CLI dispatcher and cross-platform scaffolding (`init`, `ci`, `sync`, `health`, `new`).
- **`src/reporters.py` + `src/sarif_reporter.py`**: SARIF 2.1.0 and zero-CDN WCAG 2.2 HTML dashboard reporters.
- **`src/slop_detector.py`** (facade over `slop_models`, `slop_python`, `slop_universal`, `slop_security`): Python CST + universal Tree-sitter + Semgrep quality/security engine.
- **`src/taste_extractor.py`** (facade over `taste_render`, `taste_python`, `taste_universal`): Confidence-weighted convention profiler and rule writer.
- **`src/drift_detector.py` + `src/dep_graph.py` + `src/ts_engine.py`**: Multi-language clone, naming-drift, dead-code, and architecture cycle/layer engine.
- **`src/cognitive_complexity.py` + `src/gitignore_filter.py` + `src/metrics.py` + `src/scoring.py` + `src/structure_detector.py` + `src/sca.py` + `src/vendoring.py`**: Complexity, gitignore filtering, MI/TDR, unified defect-density scoring, structure audit, SCA, and vendoring classification.
