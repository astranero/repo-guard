# `repo-guard` & `agent-os` Reproducible Benchmark Scorecard

Single-command external evaluation suite covering static precision, real-world OSS alert density, and lifecycle hook hot-path latency. Corpora are cloned on demand into `/tmp/repo-guard-bench/` (outside git and cloud-synced directories).

## Reproduction Commands

```bash
# 1. Real-world OSS false-positive density & throughput audit
PYTHONDONTWRITEBYTECODE=1 python3 benchmark/run_oss_fp_bench.py --limit 5 --cleanup

# 2. OWASP Benchmark v1.2 (Java) precision, recall, F1 & FPR
PYTHONDONTWRITEBYTECODE=1 python3 benchmark/run_owasp_bench.py --limit 250 --include-sast

# 3. Full internal 5-tier de-leaked benchmark
PYTHONDONTWRITEBYTECODE=1 repo-guard bench --suite synthetic --json

# 4. Phase 3 & Phase 4 empirical SOTA benchmark suite (JIT tokens, LSP latency, contracts, JiTTest, DSSE)
PYTHONDONTWRITEBYTECODE=1 python3 benchmark/run_sota_suite.py
```

## Published Reference Baselines

| Engine / Target | OWASP v1.2 F1 | OWASP v1.2 FPR | Notes |
|---|---:|---:|---|
| CodeQL (`arXiv:2601.22952`) | 74.4% | 68.2% | Requires compiled build DB |
| Semgrep CE (`arXiv:2601.22952`) | 69.4% | 74.8% | Single-function taint only |
| **Phase 1 Target (`repo-guard` + Opengrep)** | **>= 82.0%** | **<= 12.0%** | Zero-compile local loop + Tricorder FP pruning |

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
| Core AST SAST, Taint, Secrets, AI Guard, SBOM/VEX, MCP (16 tools), LSP 3.17, Workbench SPA | **Production (default)** | Pure Python + offline `tree-sitter` / `libcst`; zero cloud calls |
| `datalog_ir` (`check --deep` & `rg_datalog_scan`) | **Production (Python solver) / Optional (`souffle`)** | Built-in Python fixed-point solver always active; `souffle` binary optional |
| `contract_guard` (`contracts` & `rg_contract_impact`) | **Production (Python diff) / Optional (`oasdiff`, `buf`)** | Invokes `oasdiff breaking` / `buf breaking` when installed, else built-in parser |
| `security_bridge` (Opengrep / Semgrep) | **Optional external binary** | Runs `opengrep` (LGPL-2.1) or `semgrep` if installed; offline AST/taint still runs without |
| `crates/repo_guard_core/` (PyO3 Rust accelerator) | **Optional / Experimental** | Source crate with `extension-module` feature; `fast_core.py` auto-falls back to Python |
| `agent-os airlock` Linux backends (`nono`, `bwrap`) & `witness` | **Optional external binary** | macOS uses built-in `/usr/bin/sandbox-exec`; Linux requires `nono` or `bwrap`; DSSE uses `openssl`/HMAC without `witness` |
| `editors/zed/` & `editors/jetbrains/` | **Experimental templates** | Starter LSP manifests pointing at `repo-guard lsp` (VS Code extension is full client) |
| `packaging/homebrew/*.rb` | **Pre-release template** | Contains `REPLACE_WITH_RELEASE_TARBALL_SHA256` until tagged GitHub release artifacts exist |
| `fleet_bench` Tier 2 default fallback (`--suite cve-pairs`) | **Synthetic offline fixtures** | Tagged `is_synthetic_fallback=True` unless real CVE pairs are supplied via `--pairs` |
