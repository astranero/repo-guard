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
