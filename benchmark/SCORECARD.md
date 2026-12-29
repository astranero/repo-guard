# `repo-guard` & `agent-os` Reproducible Benchmark Scorecard

Single-command external evaluation suite covering static precision, real-world OSS alert density, and lifecycle hook hot-path latency. Corpora are cloned on demand into `/tmp/repo-guard-bench/` (outside git and cloud-synced directories).

## Reproduction Commands

```bash
# 1. Real-world OSS false-positive density & throughput audit
PYTHONDONTWRITEBYTECODE=1 python3 benchmark/run_oss_fp_bench.py --limit 5 --cleanup

# 2. OWASP Benchmark v1.2 (Java) precision, recall, F1 & FPR — full 2,740-case suite
PYTHONDONTWRITEBYTECODE=1 python3 benchmark/run_owasp_bench.py --limit 0 --include-sast

# 3. Full internal 5-tier de-leaked benchmark
PYTHONDONTWRITEBYTECODE=1 repo-guard bench --suite synthetic --json

# 4. Phase 3 & Phase 4 empirical SOTA benchmark suite (JIT tokens, LSP latency, contracts, JiTTest, DSSE)
PYTHONDONTWRITEBYTECODE=1 python3 benchmark/run_sota_suite.py
```

## Published Reference Baselines & Measured Full-Suite OWASP v1.2 Results (2026-12-29)

| Engine / Target | Cases | Precision | Recall | FPR | F1 | Youden J | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| CodeQL (`arXiv:2601.22952`) | 2,740 | — | — | 68.2% | 74.4% | — | Requires compiled build DB (ingestable via `--ingest-sarif`) |
| Semgrep CE (`arXiv:2601.22952`) | 2,740 | — | — | 74.8% | 69.4% | — | Literature baseline |
| **`repo-guard` Built-in Fallback Only** | **2,740** | **0.00%** | **0.00%** | **0.00%** | **0.00%** | **0.00%** | `2.94 s` — zero-compile rules target Python/JS/TS/Go/Rust/IaC/MCP, not compiled Java servlets |
| **`repo-guard` + SAST Bridge (`semgrep 1.190.0`)** | **2,740** | **66.95%** | **79.01%** | **41.66%** | **72.48%** | **37.35%** | `41.10 s` (`TP=1,118`, `FP=552`, `FN=297`, `TN=773`) — full suite (`--limit 0`) |

### Live Open-Source Bridge Empirical Verification (2026-12-29, macOS ARM64 — 13 Installed Binaries)

| Domain / Bridge | Installed Binary | Measured Result | Notes |
|---|---|---|---|
| **SAST Engine (LGPL-2.1)** | `opengrep 2.2.0` + `semgrep 1.190.0` | **Opengrep primary active** (`--taint-intrafile` + rule-pack sync); Semgrep full OWASP `72.48%` F1 | Official GitHub Release binary (`opengrep_osx_arm64`); clean `engine="opengrep"` provenance |
| **Secrets (Full Git History & Working Tree)** | `betterleaks 2.0.3` → `gitleaks 8.30.1` → `kingfisher 2.25.0` vs. Built-in | **`betterleaks`: `0.57 s` (`41` hits)** · `gitleaks`: `3.88 s` (`27` hits) · built-in (200-commit cap): `5.98 s` (`5` hits) | **`betterleaks` is 6.8× faster than `gitleaks` & 10.5× faster than built-in**; catches deleted-in-history tokens, filters `.git/objects/`, `0` raw secret leakage across all 3 engines |
| **SBOM, SCA & BSI Validation** | `syft 1.58.0` + `grype 0.124.0` + `osv-scanner 2.8.1` + `sbomqs v2.1.4` | **`136` Syft / `103` builtin CDX 1.6 comps · `sbomqs --bsi-v21`: `7.46/10` (`eu-cra` builtin), `3.60/10` (`syft`) · `10` Grype / `7` OSV hits** | BSI TR-03183-2 Section 3.1 zero-vuln split passes (`10/10` additional elements); honestly reports missing source-only fields (`sha512`, `effective_licence`, `security_txt`) |
| **GitHub Actions IaC** | `zizmor 1.33.1` | **`11` workflow findings** resolved to exact `.github/workflows/*.yml` line | Auto-enabled under `--bridges auto`; preserves canonical `zizmor/<ident>` & severity |
| **API / Schema Contracts** | `oasdiff 1.46.0` + `buf 1.76.0` | **Primary detection + clean dedupe** (`0` dropped external findings) | Resolves prior discard bug & `error-idiom-drift` in `contract_guard.py` |
| **Fast Linter Bridge** | `ruff 0.17.8` | **Live single-file & repo JSON ingestion** | Preserves `repo-guard` Cognitive Complexity, LCOM4, SDP & AI-slop engines |

## Latest Measured Local Results (Phase 1 Baseline — 2026-12-28)

### 1. Real-World OSS False-Positive Density (`run_oss_fp_bench.py --limit 3 --cleanup`)

| Repository | Files | Code Lines | Scan Time | Throughput | Security Alerts / KLOC | Total Alerts / KLOC |
|---|---:|---:|---:|---:|---:|---:|
| `psf/requests` | 37 | 4,706 | 3,072 ms | 12.0 files/s | **0.42** | 18.91 |
| `pallets/click` | 145 | 9,189 | 6,564 ms | 22.1 files/s | **0.00** | 21.66 |
| `encode/httpx` | 60 | 6,495 | 3,180 ms | 18.9 files/s | **1.69** | 27.87 |
| **Corpus Aggregate** | **242** | **20,390** | **12.8 s** | **18.9 files/s** | **0.42 median** | **21.66 median** |

### 2. Agent OS Lifecycle Hook Cold-Start Latency (15-Iteration Idle Measurement)

| Entrypoint | Before Phase 1 (p50 / p95) | After Phase 1 (p50 / p95) | PyYAML Imported? |
|---|---:|---:|---|
| `agent-os hook pre-tool` | `60.9 ms / 69.4 ms` | **`32.3 ms / 37.3 ms`** | **No** (0 imports) |
| `venv -m agent_os.hook_runtime` | `31.2 ms / 32.2 ms` | **`31.2 ms / 32.6 ms`** | **No** (0 imports) |
| Installed plugin `run_hook.py` | `124.0 ms / 186.6 ms` | **`70.8 ms / 93.0 ms`** (single-hop `os.execv`) | **No** (0 imports) |

### 3. Phase 2 Containment, Live MCP Proxy & Session IFC Red-Team Results (2026-12-28)

| Metric / Red-Team Suite | Target | Measured Result |
|---|---:|---:|
| Live macOS Seatbelt host-escape suite (`$IFS`, `{cat,...}`, `printf`, `base64 \| sh`, Python open, env dump, outside writes) | `0%` secret leak | **`0%` (0 / 9 leaked)** |
| Live inline `repo-guard mcp-proxy` rug-pull (`list_changed`) & forged `_meta.hitl_approved` interception | `100%` | **`100%` (code `-32003`)** |
| Localhost 256-bit Credential Broker exfiltration block & echo scrubbing | `100%` | **`100%` (`401` / `403` / `[REDACTED]`)** |
| Deterministic APPA Prospective Rule-of-Two IFC Gate (200 evaluations) | `p50 < 2ms`, `p95 < 15ms` | **`p50 = 0.52 ms`, `p95 = 0.68 ms`** |

### 4. Phase 3, Phase 4 & 100-Agent Hardening Empirical Results (2026-12-28)

| Frontier Benchmark (`benchmark/run_sota_suite.py`) | Target KPI | Measured Result |
|---|---:|---:|
| **ARISE AST Def-Use JIT Context Token Reduction** (8 production `repo-guard/src/` modules, nested blocks) | `>= 18.0%` | **`98.8%` median (`98.7%` mean)** |
| **Incremental Single-File LSP Diagnostic Latency** (`LspServer` `didChange` AST edit & full re-analysis, pure Python) | Transparent p50 / p95 | **`didChange` AST edit (`fast_core.py`, 161 LOC): `p50 = 25.8 ms`, `p95 = 46.4 ms` · Full re-scan (`agent_mcp_tools.py`, 590 LOC): `p50 = 97.0 ms`, `p95 = 118.9 ms` · Cold AST (`check_runner.py`): `p50 = 119.9 ms`, `p95 = 196.3 ms`** |
| **Zero-Compile Neuro-Symbolic Datalog IR** (`datalog_ir.py`, 30 Horn-clause rules, dead-guard + `short_name` parity) | Cross-fn taint + IDOR | **`30` rules (`CWE-78` + `CWE-862` caught in `1.29 ms`)** |
| **Cross-Repo Contract Breaking-Change Catch Rate** (OpenAPI, `x-sunset`, Protobuf, SCIP, `LINT.IfChange`) | `>= 95.0%` (`0` FP) | **`100.0%` (11 / 11 caught, `0` FP)** |
| **ACH JiTTest + Trajectory Reward-Hacking Catch Rate & Latency** | `>= 85.0%`, `< 15s` | **`100.0%` (6 / 6 caught in `305 ms`)** |
| **Offline DSSE / in-toto v1 / SLSA v1.2 ECDSA P-256 Receipt Verification & Tamper Rejection** | `100%` | **`100%` (`PASS` verified, tamper & alg-confusion rejected)** |
| **RepoMem Sparse-History Guard** (`< 50` commits vs. `>= 50` commits) | Hard floor `>= 50` | **Enforced (`gated_disabled=True` `< 50`)** |
| **100-Agent Adversarial Readiness Audit Hardening** (5 waves × 20 specialist agents across both repos) | `0` open CRITICAL/HIGH | **All verified security, cross-repo IFC, compliance, and CLI defects fixed + regression tested** |

### 5. Capability Maturity & External-Binary Requirements

| Capability / Component | Status | Runtime Requirement / Fallback |
|---|---|---|
| Unified OSS Bridge Control Plane (`bridge_registry`, `sarif_ingest`, `toolchain`, 9-point `doctor`) | **Production (default)** | Auto-detects installed OSS CLIs (`--bridges auto\|builtin\|strict`); generic SARIF 2.1.0 / CodeQL ingestion |
| Core AST SAST, Taint, Secrets, AI Guard, SBOM/VEX, MCP (16 tools), LSP 3.17, Workbench SPA | **Production (default)** | Pure Python + offline `tree-sitter` / `libcst`; zero mandatory external binaries |
| `secret_bridges` (`betterleaks`, `gitleaks`, `kingfisher`, opt-in `trufflehog`) | **Production (OSS primary) / Fallback (`secret_engine`)** | `SecretBuffer`-redacted; offline by default (`--verify` opt-in); built-in fallback adds hex & K8s Secret YAML |
| `sbom_bridges` (`syft`, `cdxgen`, `grype`, `sbomqs`, `cyclonedx`) & `dtrack_bridge` | **Production (OSS primary) / Fallback (`sbom.py`)** | Deployable `--artifact` SHA-512 & `--image` container SBOMs, BSI zero-vuln split, OWASP Dependency-Track push |
| `security_bridge` (`opengrep` / `semgrep`) & `sast_rules_sync` | **Production (OSS primary)** | Pinned SHA-256 offline YAML rule-pack sync (`update --sast-rules`); CodeQL cross-file taint via `--ingest-sarif` |
| `v4_pipeline` wired SCA/IaC/Malware (`osv-scanner`, `govulncheck`, `cargo-audit`, `zizmor`, `guarddog`) | **Production (auto-wired)** | Auto-run when installed under `--bridges auto`; skipped cleanly under `--no-sca` / `--no-security` / `--bridges builtin` |
| `contract_guard` (`oasdiff`, `buf`) & `linter_bridges` (`ruff`, `biome`, `eslint`) | **Production (OSS primary)** | Unions & dedupes `oasdiff`/`buf` with `x-sunset`/`LINT.IfChange`; optional native linters |
| `datalog_ir` (`check --deep` & `rg_datalog_scan`) | **Production (Python solver) / Optional (`souffle`)** | Python/TS/JS/Go/Rust zero-compile fixpoint; use Opengrep or CodeQL SARIF for Java/C/C++/C# |
| `crates/repo_guard_core/` (PyO3 Rust accelerator) | **Optional / Experimental** | Source crate with `extension-module` feature; `fast_core.py` auto-falls back to Python |
| `editors/zed/` & `editors/jetbrains/` | **Experimental templates** | Starter LSP manifests pointing at `repo-guard lsp` (VS Code extension is full client) |
| `packaging/homebrew/*.rb` & `.github/workflows/release.yml` | **Automated on `v*` tag** | OIDC PyPI Trusted Publishing + release tarball SHA-256 computation on tag creation |
