---
title: "Speed Up Local LLMs: Headroom Cuts Agent Context 95% (2026)"
type: source
created: "2026-07-30T06:29:25.447922"
source: "https://xxxmac.com/en/blog/articles/2026-06-08-headroom-local-llm-tool-compression-agent-latency-2026.html"
word_count: 855
tags: [research-source, web]
anchor_id: "d54166be9"
---
Your **local LLM** on a **Mac mini** was fast—until the agent **read a monorepo**, **dumped CI logs**, or returned **thousands of `rg` hits** into context. Prefill jumps from **8K to 80K+ tokens**; **Ollama**, **Llama**, or **DeepSeek** endpoints look **frozen** for minutes. That is often **tool-output bloat**, not a crash.

[Headroom](https://github.com/chopratejas/headroom) compresses **tool outputs, logs, diffs, and RAG chunks** before they reach the model—**60–95%** fewer tokens with **CCR (Compress-Cache-Retrieve)** so agents can pull originals on demand. This guide is for **OpenClaw**, **Continue**, or custom agents on **local inference**. Pair with [OpenClaw + Ollama](https://xxxmac.com/en/blog/articles/2026-openclaw-ollama-local-ai-agent-workspace-guide.html), [8 GB memory tuning](https://xxxmac.com/en/blog/articles/2026-06-04-mac-mini-openclaw-8gb-swap-unified-memory-optimize-2026.html), and [tool concurrency caps](https://xxxmac.com/en/blog/articles/2026-05-08-openclaw-gateway-tool-call-concurrency-queue-backpressure-mac-mini-m4.html). Proxy reference: [Headroom proxy docs](https://headroom-docs.vercel.app/docs/proxy).

**Disclosure:** xxxMac rents Mac mini seats when local hardware is out of RAM; Headroom runs on your machine. Not affiliated with the Headroom project.

## Why Local Agents “Fake Death” on Big Tool Outputs

| Symptom | Likely cause | Not the real fix |
| --- | --- | --- |
| Spinner 3–15 min after `read_file` / `rg` | **Prefill** on 50K+ tokens | Restart Ollama only |
| RAM pegged, no response | Unified memory full + swap | Bigger model |
| Works on 1 file, dies on monorepo | Cumulative tool messages | “Smarter” prompt |
| Second turn fast, first brutal | Cold KV + huge turn 1 | More threads |

On **M-series Mac mini**, a **7B–8B** model can drop from **~40 tok/s** to **~3–8 tok/s** prefill when logs flood context.

```
[rg across repo] → 12,000 lines (~180K chars)
  without Headroom → 45K token prefill → 8+ min "frozen"
  with Headroom    → ~2K tokens + CCR hash → ~25s prefill
```

## Headroom Architecture: Compress Before the Model

| Layer | Role |
| --- | --- |
| Content router | Detects JSON, code, logs, grep, diffs |
| Compressors | `LogCompressor` (85–95%), `SearchCompressor`, `CodeCompressor`, `SmartCrusher` |
| CCR store | Originals cached; `retrieve_compressed(hash)` on demand |
| Proxy / MCP / SDK | `headroom proxy --port 8787` or MCP tools |

Published example: **10,144 → 1,260 tokens** on fatal-log triage—same answer ([GitHub](https://github.com/chopratejas/headroom)).

## Integration Matrix on Mac mini

| Stack | Mode | Change |
| --- | --- | --- |
| OpenClaw → Ollama | **Proxy** | `OPENAI_BASE_URL=http://127.0.0.1:8787/v1` → Headroom → `:11434` |
| Python agent | **Library** | `pip install headroom-ai`; `compress(messages)` |
| Desktop agents | **wrap / proxy** | `headroom wrap` or base URL |
| MCP-native | **MCP** | `headroom_compress`, `headroom_retrieve` |
| Debug | **Passthrough** | `headroom proxy --no-optimize` |

**First run:** ML extras may download **~500 MB** once—plan disk on 8 GB Mac mini.

## Eight-Step Runbook: Headroom + Ollama on macOS

### Step 1 — Install

```
python3 -m venv ~/.headroom-venv
source ~/.headroom-venv/bin/activate
pip install "headroom-ai[proxy,code]"
```

### Step 2 — Start proxy → Ollama

```
ollama serve
ollama pull llama3.2:3b

source ~/.headroom-venv/bin/activate
export OPENAI_TARGET_API_URL=http://127.0.0.1:11434/v1
headroom proxy --port 8787 --log-file ~/.headroom/proxy.jsonl
curl -s http://127.0.0.1:8787/health | jq .
```

### Step 3 — Point agent at proxy

```
export OPENAI_BASE_URL=http://127.0.0.1:8787/v1
export OPENAI_API_KEY=ollama
```

Set OpenClaw provider base URL in `~/.openclaw/openclaw.json`; verify with `openclaw doctor`.

### Step 4 — Baseline (before compression)

Run one repo-wide search; note wall time and context bloat.

### Step 5 — Rerun with compression

Inspect `~/.headroom/proxy.jsonl` for ratios. Expect **60–90%** on grep/logs per [compressor docs](https://headroom-docs.vercel.app/docs/text-and-logs).

### Step 6 — Verify CCR retrieval

If line numbers are missing, model should `retrieve_compressed`—not reread full files.

### Step 7 — Cap parallel tools

Keep `maxConcurrent: 2` on 8 GB—Headroom shrinks each output, not parallel count.

### Step 8 — launchd persistence

```
# ~/Library/LaunchAgents/ai.headroom.proxy.plist (illustrative)
# ProgramArguments: headroom proxy --port 8787
# OPENAI_TARGET_API_URL=http://127.0.0.1:11434/v1
launchctl bootstrap gui/$UID ~/Library/LaunchAgents/ai.headroom.proxy.plist
```

[Mac mini specs](https://www.apple.com/mac-mini/specs/) for RAM sizing—compression does not replace weight memory.

## Scenario A: OpenClaw + llama3.2:3b on 16 GB

**12k-line** monorepo `rg`. Without Headroom: **~9 min** prefill. With proxy: **~1.4K tokens**, **~35 s** to first token; CCR retrieves one slice for patch.

## Scenario B: DeepSeek / Llama OpenAI-compatible port

Local server on `:8080/v1`—set `OPENAI_TARGET_API_URL` accordingly; same **8787** proxy pattern.

## Recommended Path

*   **If** stalls follow big `rg`/logs → **proxy first**, read JSONL stats.
*   **If** 8 GB + 8B model → smaller quant **and** Headroom.
*   **If** answers lose detail → enable **CCR retrieve**.
*   **If** debugging → `--no-optimize` passthrough A/B.
*   **If** retry loops persist → [dead-loop guards](https://xxxmac.com/en/blog/articles/2026-06-02-hermes-agent-self-correction-dead-loop-token-waste-guide.html) separately.

## Troubleshooting

### No compression in logs

Content under ~100 chars or `--no-optimize`. Install `[code]` extra for AST paths.

### Frozen first request after install

ML model download + cold Ollama. Warm with `ollama run llama3.2:3b "hi"` first.

### Wrong answer after compression

Prompt retrieval usage; or raise `compression_ratio_target` toward **0.5**.

## FAQ

### Does Headroom replace a bigger Mac mini?

**No** for weights RAM; **yes** for making **8 GB + 3B** agent coding viable where raw dumps stalled.

### Works with Ollama only?

**Any OpenAI-compatible local endpoint** via `OPENAI_TARGET_API_URL`.

### Is compression lossy?

Display context compressed; originals in **CCR cache** for retrieval.

### OpenClaw hook?

Route through `localhost:8787` or Headroom **MCP** on the allowlist.

### Expected M4 speedup?

Often **10× faster prefill** when grep/logs drop **80–95%**—not on tiny outputs.