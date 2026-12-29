---
name: repo-guard-workflow
description: Step-by-step workflow for using repo-guard MCP tools and CLI across planning, implementation, verified security/architecture fixing, SBOM/VEX compliance, and DORA value-stream optimization. Use when planning project changes, running a repo-guard fix plan, auditing code quality/security/supply chain, verifying new dependencies, or onboarding a repository to repo-guard.
---

# repo-guard Development & Verified Fix-Plan Playbook

Use this playbook to integrate `repo-guard` cleanly into every phase of software delivery without alert fatigue or broken gates.

## 1. Tool Map (MCP First, CLI Fallback)

Always prefer the local `repo-guard` MCP server tools (`call_mcp_tool` on `ServerName: "repo-guard"`); fall back to the `repo-guard` CLI when streaming output or custom flags are needed.

| Development Phase | MCP Tool (`repo-guard`) | CLI Equivalent | Purpose |
| :--- | :--- | :--- | :--- |
| Discover repos | `rg_list_projects` | `repo-guard serve <workspace>` | List analyzable repositories in workspace |
| Baseline / Gate | `rg_analyze_project` | `repo-guard check . --format json` | Full Quality, Security, Drift, Architecture, SBOM & Flow gate |
| Value Stream & Bottleneck | `rg_value_stream` | `repo-guard value-stream . --json` | DORA delivery flow, AI vs. human batch/rework, test integrity, #1 bottleneck |
| Architecture Audit | `rg_arch_health` | `repo-guard arch . --json` | God-classes (LCOM4), SDP/instability, private imports, error-idiom drift |
| Pre-Edit Risk Context | `rg_hotspot_context` | `repo-guard check . --no-sca` | Git churn hotspot score, bus factor, temporal change-coupled files |
| New Dependency Guard | `rg_verify_package` | `repo-guard malware . --json` | Block slopsquatting, hallucinated packages, <30-day cooldowns |
| Fast Edit Check | `rg_check_diff` | `repo-guard check . --diff HEAD` | Sub-second incremental check on touched files |
| Prioritized Fix Plan | `rg_fix_plan` | `repo-guard check . --format agent-plan` | Machine-actionable findings grouped by file with code slices |
| Minimal Repair Slice | `repo_guard_get_repair_slice` | — | AST-anchored minimal context for fixing a single finding |
| 4-Gate Verified Patch | `repo_guard_apply_and_verify` | — | Shadow oracle: syntax, security delta, typecheck, unit tests + atomic commit |
| Agent & MCP Security | `rg_audit_mcp` | `repo-guard audit-agent-env .` | Audit MCP configs, SHA-256 pin drift, hooks, OWASP ASI01–ASI10 |
| Contract Drift & Service Boundaries | `rg_contract_impact` | `repo-guard contracts . --catalog --base <ref>` | Catalog OpenAPI/Protobuf/AsyncAPI breaking diffs, MAJOR+ADR gate & service boundaries |
| Diff-Aware Test Tampering | — | `repo-guard test-tampering --base <ref>` | Flag deleted tests, newly added skips/xfails, and net-removed assertions vs git base |
| IaC / CI Security | `rg_audit_iac` | `repo-guard iac . --json` | Audit Dockerfile, Terraform, K8s, GitHub Actions without Docker |
| Compliance Artifacts | `rg_generate_sbom` | `repo-guard sbom . --profile eu-cra` | CycloneDX 1.6 (EU CRA/BSI), SPDX 3.0.1, OpenVEX 0.2.0, CSAF 2.0 |

## 2. Standard Plan Template (Include in Every Feature / Fix Plan)

When authoring any implementation or remediation plan, include this block:

```markdown
## repo-guard Quality, Security & Fix Plan
- **Baseline Gate:** `PASSED` / `BLOCKED` · Quality `X` · Security `X` · Architecture `X` · Supply Chain `X` · Flow `X`
- **#1 Value-Stream Bottleneck:** `<title>` (`<evidence>`) — `<in-scope or deferred rationale>`
- **Fix Plan Items Included in This Task:**
  1. `[HIGH/MEDIUM]` `<file>:<line>` (`<rule_id>`) — `<fix approach>`
- **Dependency Verification:** Every new package checked via `rg_verify_package` before install.
- **Verification Gate Before Handoff:**
  - `<repo unit/integration test command>`
  - `repo-guard check . --diff <base>` (or `repo-guard check .`) — 0 new HIGH/CRITICAL findings, Release Gate `PASSED`
```

## 3. Deterministic Fix-Plan Execution Loop

When resolving issues from a `repo-guard` Fix Plan (either user-pasted or generated via `rg_fix_plan`):

1. **Order strictly by leverage:** `CRITICAL` / `HIGH` security & architecture blockers first → `MEDIUM` security / error-idiom / complexity → `LOW` structural hygiene.
2. **Inspect hotspot coupling first:** Call `rg_hotspot_context` on high-churn files before splitting God-classes or modules so callers and tests stay synchronized.
3. **Repair in small verifiable batches:**
   - For isolated findings, call `repo_guard_get_repair_slice` then test candidate edits with `repo_guard_apply_and_verify(..., commit=True, run_tests=True)`.
   - For multi-file refactors (e.g., splitting a God-class or >600-line module), keep public exports backwards-compatible, keep every new helper `<= 60` lines (Cyclomatic `<= 12`, Cognitive `<= 15`), and run `rg_check_diff` after each file batch.
4. **Verify test integrity:** Never leave assertion-free tests or tautological assertions (`assert True`, `assert x == x`). Every security or bug fix must include a regression test that asserts the fixed behavior.
5. **Re-run full verification after the LAST edit:**
   - Run the project's test suite (`pytest`, `npm test`, `cargo test`, `go test ./...`).
   - Run `repo-guard check .` (or `--diff`) and verify zero regressions across Quality, Security, Architecture, Supply Chain, and Flow.

## 4. Onboarding a New or Existing Repository

When starting a new project or adding guardrails to an existing repo:

1. Run `repo-guard init <path>` to generate a concise, command-backed `AGENTS.md` and `CLAUDE.md -> AGENTS.md` symlink (or `repo-guard new <name> --lang py|ts|rs|go`; pass `--with-agents-dir` for opt-in `.agents/` progressive disclosure). For older repos with legacy `.ai/` directories, run `repo-guard migrate <path> --remove-boilerplate`.
2. Run `repo-guard ci <path>` to add a diff-scoped GitHub Actions quality gate.
3. Run `repo-guard value-stream <path>` to check all 6 DORA AI-era foundational capabilities (`automated_tests`, `ci_quality_gate`, `supply_chain_pinning`, `scoped_agent_context`, `active_guardrails`, `modular_architecture`) and tackle the #1 bottleneck first.

## 5. Pre-Handoff Verification Receipt

End every coding or fix-plan task with a concise receipt:

```text
Verification Receipt
- Tests: `<command>` (<passed>/<total>)
- repo-guard Gate: `PASSED` / `BLOCKED` (Quality X · Security X · Architecture X · Supply Chain X · Flow X)
- Remaining Fix Plan: none (or `<N>` pre-existing items outside scope; top blocker: `<summary>`)
```
