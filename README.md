<p align="center">
  <img src="docs/assets/hero-banner.jpg" alt="repo-guard — Local-First AI-Native DevSecOps, Architecture & Supply-Chain Workbench" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/license-MIT-10B981?style=flat-square" alt="MIT License" />
  <img src="https://img.shields.io/badge/languages-19%2B%20AST%20(28%20exts)-06B6D4?style=flat-square" alt="19+ AST Languages" />
  <img src="https://img.shields.io/badge/security-OWASP%202025%20%26%20ASI01--10-6366F1?style=flat-square" alt="OWASP 2025 & ASI01-10" />
  <a href="https://github.com/astranero/agent-os"><img src="https://img.shields.io/badge/companion-Agent%20OS-8B5CF6?style=flat-square" alt="Companion: Agent OS" /></a>
</p>

# repo-guard

**Local-First AI-Native Code Quality, AppSec, Architecture, Agentic Guard & Supply-Chain Workbench** (CLI entry points: `repo-guard` and `ai-repo`).

Analyze **19 Tree-sitter AST languages (28 extensions) + LibCST** offline, catch cross-file taint and AI-agent supply-chain threats, generate EU CRA / CycloneDX 1.6 / SPDX 3.0.1 / CSAF 2.0 VEX artifacts, track DORA 2025 + DX Core 4 delivery flow, and keep threat-intel feeds and scanners automatically fresh — all local-first with zero cloud lock-in.

---

## Quickstart

```bash
# Install from GitHub with uv (recommended) or pipx / pip
uv tool install git+https://github.com/astranero/repo-guard.git

# Run the full quality, security, architecture, AI-guard, SBOM & flow gate
repo-guard check .

# Launch the local interactive React 19 Workbench UI + Streamable HTTP MCP (/mcp)
repo-guard serve ~/projects --project ~/projects/my-app --open

# Keep threat-intel feeds (KEV, SPDX, top packages) & scanners automatically fresh
repo-guard update --all --force
repo-guard update --schedule daily

# Verify all 8 local engines, caches, plugins, MCP locks & feed freshness
repo-guard doctor .
```

Optional Opengrep (preferred, LGPL-2.1) or Semgrep SAST bridge (raises security recall via cross-function taint):

```bash
# Preferred (LGPL-2.1, intra-file cross-function taint)
brew install opengrep/tap/opengrep
# Or fallback:
uv tool install semgrep
```

---

## Local Interactive Workbench (`repo-guard serve`)

<p align="center">
  <img src="docs/assets/workbench-preview.jpg" alt="repo-guard Interactive React 19 Workbench Preview" width="100%" />
</p>

`repo-guard serve` ships an **offline-bundled React 19 + Tailwind v4 SPA** (`127.0.0.1`, per-session 256-bit auth token + `Origin`/`Sec-Fetch-Site` CSRF guard):

- **Overview & DORA 2025 Value-Stream:** Quality, Security, Drift, Structure, Architecture, SBOM, and Flow scores, 6 foundational AI-era capabilities, and automatic #1 bottleneck diagnosis.
- **Closed-Loop Triage & Deterministic Autofix:** Git-diff ("Clean as You Code") scoping, SSE streaming scans, Live Watch auto-rescan, atomic Baseline/Snooze/Not-Useful/OpenVEX write-back, and **22+ SHA-256-guarded autofix codemods** with local test-proof verification and undo.
- **Deep Security & Architecture Maps:** Reachability Attack-Path DAGs, `d3-hierarchy` Circle-Pack + HEB temporal change-coupling views, and live MCP tool telemetry.

---

## Automatic Periodic Security Updates (`repo-guard update`)

Stay current without slowing down scans or mutating repositories:

- **Daily data-only HTTPS feeds (`>= 24h`):** Atomically refreshes **CISA KEV** (1,867+ CVEs with stale-disk offline fallback), **Official SPDX License & Exception Lists** (745+ licenses / 86+ exceptions), **two-tier Popular PyPI/npm Package Lists** (high-value typosquat targets + 8,000-package known-legitimate allowlist), and optional **ReDoS-verified declarative JSON rule packs**.
- **Weekly ownership-aware scanner upgrades (`>= 7d`):** Detects which package manager owns already-installed scanners (`uv tool`, `brew`, `pipx`, `cargo`, `go`) and upgrades them safely without installing duplicate shadow binaries.
- **Zero-restart hot-reload:** `analysis_cache.py`, `query_engine.py`, and `security_rules.py` invalidate and reload automatically when feeds update on disk — active MCP, LSP, Daemon, and Workbench processes pick up new rules immediately.
- **Background macOS scheduling:** `repo-guard update --schedule daily|weekly` installs a `launchd` LaunchAgent (`com.repo-guard.update`, automatically catching up after sleep) with advisory file locking and 1 MiB log rotation.

```bash
repo-guard update --all --force --json        # refresh feeds, upgrade installed tools, run self-SCA
repo-guard update --feeds-only --check-only   # inspect staleness without writing disk
repo-guard update --schedule daily --hour 9   # install daily macOS LaunchAgent (prints cron on Linux)
repo-guard update --schedule-status           # verify schedule and launchctl state
```

---

## Works Seamlessly with [Agent OS](https://github.com/astranero/agent-os)

<p align="center">
  <img src="docs/assets/architecture.jpg" alt="Control Plane (Agent OS) + Analysis Engine (repo-guard) Architecture" width="100%" />
</p>

`repo-guard` works completely standalone **and** pairs natively with **[Agent OS](https://github.com/astranero/agent-os)** under a clean **Control Plane + Analysis Engine** boundary:

- **Zero-overlap hooks (`engine` mode):** When `agent-os` hooks are active, `repo-guard` automatically runs in `engine` mode (slopsquatting package installs, 17+ auto-updated provider secrets, LibCST/Tree-sitter SAST, invisible Unicode smuggling, JIT coupling/layer hints, and 24h feed freshness notices) while yielding shell/git/SQL/role safety and the authoritative `Stop` gate to `agent-os`.
- **Clean repo state boundary:** `.ai/` stays owned by `agent-os` governance (preserved cleanly by `repo-guard doctor`, `migrate`, and `init`); `.repo-guard/` holds ephemeral/tool analysis baselines, VEX attestations, and configs.
- **1-command combined machine setup:** `agent-os setup --harness auto --with-repo-guard`.

---

## Core Capabilities & Commands

| Area | Commands | Highlights |
|---|---|---|
| **Unified Gate & Exports** | `check`, `quality`, `drift`, `baseline`, `reflect` | 19 Tree-sitter AST languages (28 extensions, offline `tree-sitter-language-pack<=1.14.1`) + LibCST, SonarSource Cognitive Complexity (`<= 15`), Cyclomatic (`<= 12`), MI/TDR, `--deep` Datalog IR, Tricorder `<10%` effective-FP governance, SARIF 2.1.0, WCAG 2.2 HTML, Persona-3 `--format agent-plan` |
| **AppSec, Datalog & AI Guard** | `ai-guard`, `ai-appsec`, `polyglot-taint`, `datalog`, `mcp-proxy`, `iac`, `audit-agent-env`, `malware`, `verify-secrets` | Opengrep-first LGPL-2.1 SAST bridge, 30-rule zero-compile Souffle-compatible Datalog IR (taint/alias/missing-auth), live `mcp-proxy` stdio rug-pull firewall, OWASP 2025 + LLM01–10 + Agentic ASI01–10, Trojan Source & Unicode Tag smuggling, slopsquatting cooldowns, GitHub Actions/Terraform/K8s/OCI IaC audit |
| **Supply Chain, Runtime & CRA** | `sbom`, `spdx3`, `vex`, `csaf-vex`, `runtime-trace`, `verify-provenance` | CycloneDX 1.6 (EU CRA BSI TR-03183-2 zero-vuln split), SPDX 2.3 & SPDX 3.0.1 JSON-LD, OpenVEX 0.2.0, CSAF 2.0 VEX, NIST SP 800-218A + OWASP ASVS 5.0 map, conservative 4-verdict reachability, Tier-3 eBPF trace importer (Tetragon/Falco/Kubescape), TUF-aligned & Sigstore feed trust |
| **Architecture, Contracts & DX4** | `arch`, `value-stream`, `contracts`, `symbols`, `jit-context`, `taste`, `rule` | LCOM4 cohesion, Robert Martin SDP, DORA 2025 + DX Core 4 oppositional Goodhart checks, cross-repo OpenAPI (`x-sunset`)/Protobuf/SCIP/`LINT.IfChange` contract guard, ARISE AST def-use slices & commit-gated RepoMem (`>=50` commits), proof-carrying autofix Gate 4 |
| **IDE, MCP, Daemon & Distro** | `serve`, `mcp-serve`, `daemon`, `lsp`, `fleet`, `bench` | Native 16-tool MCP JSON-RPC 2.0 server (`rg_datalog_scan`, `rg_jit_context`, `rg_contract_impact`, etc.), incremental LSP 3.17 server (`editors/vscode/` + experimental `zed`/`jetbrains` templates), optional PyO3 Rust crate (`crates/repo_guard_core/`), pre-release Homebrew formula (`packaging/homebrew/`), drop-in GitHub Action (`.github/actions/repo-guard-action/`) |
| **Setup, Updates & Health** | `update`, `doctor`, `install-mcp`, `install-plugin`, `install-hooks`, `init`, `migrate`, `ci`, `sync`, `health`, `new` | 8-point `doctor`, portable Antigravity plugin installer, non-destructive hook merging (`claude`, `codex`, Cursor v1), TUF/Sigstore-verified feed & scanner scheduler |

---

### Optional / Experimental Integrations

`repo-guard` runs completely standalone in pure Python + offline Tree-sitter/LibCST. External accelerators and templates degrade gracefully when absent:

- **Optional external binaries:** `opengrep` / `semgrep` (cross-function SAST), `souffle` (native Datalog solver — built-in Python fixed-point solver runs by default), `oasdiff` / `buf` (CLI contract diffing — built-in Python OpenAPI/Protobuf diff runs by default).
- **Optional Rust hot-path accelerator:** `crates/repo_guard_core/` (`PyO3`/`Rayon` extension-module) is optional and experimental; `fast_core.py` automatically falls back to optimized Python when the compiled extension is not installed.
- **Pre-release packaging & editor templates:** `editors/zed/` and `editors/jetbrains/` are starter LSP integration templates; `packaging/homebrew/repo-guard.rb` contains pre-tag SHA-256 placeholders populated on release tag creation. See [benchmark/SCORECARD.md](benchmark/SCORECARD.md) for full capability maturity status.

---

## Benchmarks & Verification

[SPEC.md](SPEC.md) defines the core rules enforced by `repo-guard check`, and [benchmark/SCORECARD.md](benchmark/SCORECARD.md) tracks reproducible external & SOTA measurements:

```bash
python3 benchmark/run_sota_suite.py                 # Phase 3/4 KPIs: JIT tokens, <15ms LSP, contracts, JiTTest, DSSE
python3 benchmark/run_oss_fp_bench.py --limit 5     # Real-world OSS false-positive density audit
python3 benchmark/run_owasp_bench.py --limit 250    # OWASP Benchmark v1.2 F1 & FPR harness
python3 benchmark/run_benchmark.py                  # Paired CWE security suite (7/7 CWEs, 1.00 F1)
python3 benchmark/run_external_benchmark.py         # 100-case multi-file taint + CredData secrets + OWASP/AI Guard
```

---

## Architecture Overview

- **CLI & Orchestration:** `src/ai_repo_cli.py`, `src/v4_cli.py`, `src/check_runner.py`, `src/v4_pipeline.py`, `src/cli_scaffolding.py`, `src/state_paths.py`
- **AST, Quality & Architecture Engines:** `src/slop_detector.py`, `src/cognitive_complexity.py`, `src/drift_detector.py`, `src/arch_health.py`, `src/value_stream.py`, `src/test_integrity.py`, `src/ts_engine.py`, `src/analysis_cache.py`, `src/query_engine.py`
- **Security, Taint & Threat-Intel Feeds:** `src/security_rules.py`, `src/security_rule_catalog.py`, `src/security_feeds.py`, `src/security_updater.py`, `src/security_bridge.py`, `src/taint_engine.py`, `src/polyglot_taint.py`, `src/ai_guard.py`, `src/ai_appsec.py`, `src/iac_scanner.py`, `src/mcp_trust.py`, `src/package_malware.py`, `src/slopsquat_guard.py`
- **SBOM, VEX & Compliance:** `src/sbom.py`, `src/sca.py`, `src/reachability.py`, `src/vex.py`, `src/compliance_v4.py`, `src/sarif_reporter.py`, `src/reporters.py`
- **Workbench, MCP, LSP & Plugins:** `src/dashboard_server.py`, `src/workbench_*.py`, `src/agent_mcp_tools.py`, `src/agent_runtime.py`, `src/lsp_server.py`, `src/plugin_installer.py`, `src/repo_guard_plugin/`, `frontend/`

---

## Security & License

- See [SECURITY.md](SECURITY.md) for vulnerability reporting and security design invariants.
- Released under the [MIT License](LICENSE).
