# Default `repo-guard` Development & Fix-Plan Protocol

`repo-guard` is the default local quality, security, architecture, supply-chain, and value-stream guardrail for software development on this machine. Follow this protocol automatically on every coding, refactoring, debugging, review, or project-scaffolding task (skip only for pure non-code Q&A or unrelated tasks where no repository is inspected or modified).

## 1. Pre-Flight & Mandatory Fix-Plan Integration (Before Editing)

Before drafting an implementation plan or making non-trivial edits in a repository:

1. **Inspect baseline health with `repo-guard`:**
   - Prefer the `repo-guard` MCP server tools (`rg_value_stream`, `rg_arch_health`, `rg_hotspot_context`, `rg_fix_plan`, `rg_analyze_project`) or fall back to the local CLI (`repo-guard check . --no-sca --format json`, `repo-guard value-stream . --json`).
   - Before modifying an existing file, check hotspot churn and temporal coupling (`rg_hotspot_context`) so tightly coupled files are updated safely together.
2. **Include a `repo-guard` section in EVERY implementation or fix plan:**
   Every plan (whether an artifact or inline plan) MUST include a concise **`repo-guard Quality, Security & Fix Plan`** section covering:
   - **Current Gate & Primary Bottleneck:** Release Gate status (`PASSED`/`BLOCKED`), key scores (Quality / Security / Architecture / Supply Chain / Flow), and the #1 Value-Stream Primary Bottleneck.
   - **Scoped Fixes Included:** Any CRITICAL/HIGH blockers and touched-file MEDIUM findings from `rg_fix_plan` (security, architecture, complexity, test-integrity, or supply-chain) that will be fixed alongside the requested work.
   - **Verification Gate:** The exact `repo-guard` command (`repo-guard check --diff ...` or `repo-guard check .`) and test suite that must pass before handoff.

## 2. In-Loop Guardrails (While Coding & Fixing)

- **Verify every new dependency before installing:** Before running `pip install`, `uv add`, `npm install`, `pnpm add`, or `cargo add` for a newly introduced package, call `rg_verify_package` (or `repo-guard malware`) to block slopsquatting, hallucinated names, and <30-day release-age risks.
- **Write `repo-guard`-clean code by default:**
  - Keep functions `<= 60` lines, Cyclomatic Complexity `<= 12`, Cognitive Complexity `<= 15`, and source modules `<= 600` lines.
  - Preserve architectural boundaries: cohesive classes (`LCOM4 == 1`), no private cross-module imports, consistent error handling (never bare `except: pass`).
  - Enforce secure defaults: parameterized SQL, list-form `subprocess` calls (no `shell=True`), zero hardcoded secrets/tokens, safe deserialization, and path-traversal validation.
  - Write meaningful tests: every test must contain real behavioral assertions (never tautological assertions like `assert True` / `assert x == x` or assertion-free tests).
- **Use deterministic repair slices for fixes:** When resolving `repo-guard` findings, prefer `rg_fix_plan` -> `repo_guard_get_repair_slice` -> `repo_guard_apply_and_verify` (or `rg_check_diff`) to prove the target finding is eliminated without regressions.
- **Scaffold guardrails on new projects:** When creating a new codebase, initialize `repo-guard` readiness (`repo-guard init` for a concise, command-backed `AGENTS.md` + `CLAUDE.md` symlink, pinned lockfiles, and a local verify command — never generate unused `.ai/` prose hubs; machine state lives lazily in `.repo-guard/`).

## 3. Mandatory Pre-Handoff Verification & Remaining Fix Plan

- **Run `repo-guard` after the FINAL code edit:** Execute `repo-guard check` (or `repo-guard check --diff <base>`) alongside the project's automated tests. Do not declare code complete from prose inspection alone.
- **Contract Drift & Service Boundaries:** When the repo has `catalog-info.yaml`, run `repo-guard contracts . --catalog --base <ref>` (or MCP `rg_contract_impact`) to verify OpenAPI/Protobuf/AsyncAPI breaking diffs, MAJOR+ADR governance, and cross-service boundary isolation.
- **Diff-Aware Test Tampering:** Run `repo-guard test-tampering --base <ref>` on diffs touching tests to block deleted tests, new skips/xfails, and net-removed assertions.
- **No new blockers:** Never hand back code with newly introduced CRITICAL/HIGH findings or a newly broken Release Gate. Fix them in-loop first.
- **Report the Receipt & Remaining Fix Plan:** Include a concise `repo-guard` status line in every coding handoff (Gate, scores, tests run). If pre-existing issues remain outside the task's scope, summarize the remaining `repo-guard` Fix Plan (issue counts, top blockers, and follow-up command) so follow-up work stays tracked.
- **Never weaken checks:** Do not silence rules, raise complexity thresholds, delete failing tests, or add blanket ignores to force a green gate. Fix the root cause or record an explicit, justified baseline/OpenVEX attestation.

For detailed workflows, MCP tool schemas, SBOM/EU-CRA commands, and plan templates, read the `repo-guard-workflow` skill.
