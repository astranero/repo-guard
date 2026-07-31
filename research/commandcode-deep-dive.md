# Command Code AI — Deep Research Report

> **Date**: 2026-07-27
> **Sources**: commandcode.ai/docs, commandcode.ai/launch, commandcode.ai/pricing, commandcode.ai/security, commandcode.ai/provider, github.com/CommandCodeAI/command-code
> **Status**: Comprehensive, with NO DATA FOUND markers where information was unavailable

---

## Table of Contents

1. [Architecture](#1-architecture)
2. [Taste-1 (Meta Neuro-Symbolic AI)](#2-taste-1-meta-neuro-symbolic-ai)
3. [Provider API](#3-provider-api)
4. [Limitations](#4-limitations)
5. [Company & Background](#5-company--background)
6. [Pricing & Plans](#6-pricing--plans)
7. [Security & Compliance](#7-security--compliance)
8. [Open Source vs Proprietary](#8-open-source-vs-proprietary)
9. [Competitive Positioning](#9-competitive-positioning)

---

## 1. Architecture

### 1.1 CLI Harness Loop

Command Code ships as a Node.js CLI installed via `npm i -g command-code`. The binary is `cmd` (macOS/Linux) or `cmdc` (Windows, to avoid conflict with `cmd.exe`). Source: [CLI Reference](https://commandcode.ai/docs/reference/cli)

The core execution loop:

1. **Session start** — System prompt assembled from: identity/behavior instructions, memory files (`AGENTS.md`), taste files (`taste.md`), tool definitions (built-in + MCP), skill catalog, subagent definitions.
2. **User input** — Via interactive prompt (with slash commands `/`, pipe `!`, file mention `@`) or headless `-p` flag.
3. **Model call** — Single LLM call with full context; model can produce text and/or tool calls.
4. **Tool execution** — Each tool call flows through: input repair → execution → output truncation (25K token cap) → repair notes. 40+ built-in tools. Source: [Tools Reference](https://commandcode.ai/docs/reference/tools)
5. **Loop** — Tool results feed back into context, model responds, up to `--max-turns` (default 100).
6. **Session persistence** — Transcript written to disk as append-only JSONL. Compaction events recorded as tree entries (original log never rewritten).

### 1.2 Built-in Tools (40+)

Source: [Tools Reference](https://commandcode.ai/docs/reference/tools)

**Filesystem**: `read_file`, `read_multiple_files`, `read_directory`, `write_file`, `edit_file`
**Search**: `glob`, `grep` (ripgrep-powered, with pure-runtime fallback)
**Shell & processes**: `shell_command`, `powershell` (Windows), `bash_output`, `monitor_command`, `monitor_events`, `shell_tasks`, `kill_shell`
**Work state**: `todo_write`, `task_create`, `task_update`, `task_list`, `task_get`, `task_output`, `task_stop`
**Scheduling**: `cron_create`, `cron_list`, `cron_delete`, `sleep`
**Web**: `web_search`, `web_fetch` (client-executed via Command Code's own server routes — every model gets web access)
**Sub-agents**: `agent`, `agent_output`, `activate_skill`
**Session**: `ask_user_question`, `enter_plan_mode` / `exit_plan_mode`, `plan_review`, `enter_worktree` / `exit_worktree`, `run_command`, `config`, `taste`, `get_diagnostics` (IDE only), `get_command_code_knowledge`
**MCP**: Tools from connected MCP servers register as `mcp__<server>__<tool>`

Key engineering features per tool call:
- **Input repair layer** — Heals malformed JSON, coerces types, renames parameter aliases (`path`→`file_path`, `query`→`pattern`), strips markdown-wrapped paths.
- **Output truncation** — Text results capped at 25,000 tokens. Over-limit output replaced with retry notice, not mid-thought slicing.
- **Workspace boundary** — Reads/writes confined to project directory (plus `--add-dir` directories). `--yolo`/bypass mode silently admits outside directories as new workspace roots.
- **Stale-write detection** — `write_file` and `edit_file` refuse if file changed on disk after recorded read.
- **Atomic writes** — Unique temp sibling + rename, file mode preserved, symlink targets handled correctly.
- **Secret scanning veto** — Before any disk write.
- **Read-before-overwrite guard** — Existing files must have been read this session; partial reads don't count.

### 1.3 Context Management & Compaction Strategy

Source: [Context & Compaction](https://commandcode.ai/docs/context)

**Context window structure** (every request):
- System prompt (identity, behavior, security)
- Memory (AGENTS.md files across tiers)
- Taste (taste.md, when learning is on)
- Tool definitions (built-in + MCP)
- Skills and subagents (catalog entries)
- Messages (conversation + tool results)

**Auto-compaction tiers** (reactive, progressive, keyed to model's window):

| Tier | Fires at | What it does | When |
|------|----------|-------------|------|
| 1 | ≥ 50% | Trim transcript to last 20 tool calls | `fast` mode only |
| 2 | ≥ 80% | Trim to last 10 tool calls | `fast` mode only |
| 3 | ≥ 90% | **Summarize** older messages into handoff brief | Always |

**Tier 3 summarization details**:
- Recent ~30K tokens / last 3 messages preserved verbatim
- Skill content exempt from trimming
- Images kept verbatim (summary can't reproduce pixels)
- Old summaries never feed new ones (dropped and replaced)
- Falls back to a second model if compaction model is down; if that fails, falls back to Tier-2 tool-call trim
- Scratchpad files indexed (names + metadata) in brief, not lost

**Manual compaction**: `/compact` runs Tier-3 immediately. `/compact-mode` selects `default` (summarize-only at 90%) or `fast` (all three tiers). Persistent in user config.

**Auto-recovery**: If provider rejects a request as "prompt too long", Command Code compacts on the spot and retries once.

**Model switch behavior**: Switching to smaller window → proactive summarization if usage > 90% of new window. Switching to larger window → nothing touched.

### 1.4 Memory Persistence

Source: [Memory](https://commandcode.ai/docs/memory)

Memory = plain Markdown files named `AGENTS.md` in three tiers (all loaded, additive):

| Tier | Path | Purpose |
|------|------|---------|
| User | `~/.commandcode/AGENTS.md` | Personal preferences across projects |
| Project | `<project>/AGENTS.md` or `<project>/.commandcode/AGENTS.md` | Team-shared instructions |
| Subdirectory | `<subdir>/AGENTS.md` | Per-package monorepo rules (loaded on demand when files mentioned) |

- Created via `/init` command
- Supports `@path` imports for composition (recursive up to 5 levels deep)
- Re-read every request — edits take effect mid-session
- Survives compaction (not conversation, never summarized)
- Costs tokens on every turn (shown in `/context` breakdown)

Session transcripts stored as **append-only JSONL** on disk. Compaction creates tree entries pointing at summary + first kept message; full history remains for checkpoint restore, `/rewind`, and session forking.

### 1.5 Configuration Files

Source: [Settings & Config](https://commandcode.ai/settings)

```
~/.commandcode/
  config.json          — Personal preferences (model, theme, compactMode, etc.)
  settings.json        — User-level settings (hooks, permissions)
  auth.json            — Credentials (managed by login/logout)
  keybindings.json     — Key overrides
  mcp.json             — User-scope MCP servers
  cron/jobs.json       — Scheduled jobs (machine-managed)
  AGENTS.md            — User memory
  taste/               — Global taste packages
  skills/              — User-level skills
  projects/{project}/
    config.json        — Per-project state
    mcp.json           — Local MCP servers

<project>/
  .commandcode/
    settings.json      — Project settings (commit this)
    settings.local.json — Personal overrides (gitignore this)
    AGENTS.md          — Project memory
    taste/             — Project taste packages
    skills/            — Project-level skills
    commands/          — Custom slash commands
    agents/            — Custom subagents
  .mcp.json            — Project MCP servers (commit this)
```

**Precedence** (high → low):
1. `.commandcode/settings.local.json`
2. `.commandcode/settings.json`
3. `~/.commandcode/settings.json`
4. `~/.commandcode/config.json` (legacy fields only)

Permission rule lists (`allow`, `ask`, `deny`) **union** across all layers. Maps deep-merge, scalars overwrite.

---

## 2. Taste-1 (Meta Neuro-Symbolic AI)

### 2.1 Architecture

Source: [Taste](https://commandcode.ai/docs/taste), [Launch Post](https://commandcode.ai/launch)

`taste-1` is described as a **meta neuro-symbolic AI model with continuous reinforcement learning (RL)**. The architecture separates learned constraints (symbolic) from generation capability (neural):

**Standard LLM generation**: `output = LLM(prompt)` — sampled from model's learned distribution shaped by internet-scale training.

**Conditioned generation with taste-1**: `output = LLM(prompt | taste(user))` — sampled from distribution conditioned on user-specific constraints. Symbolic layer encodes patterns as explicit structures.

**Training objective**: Meta neuro-symbolic RL objective. Edits, accepts, rejects become reward signals.

**Learning loop** (runs on every interaction — no batch, no scheduled updates):
1. LLM generates code conditioned on current taste constraints
2. User accepts, rejects, or edits
3. Symbolic layer extracts new constraints / updates existing ones
4. Constraints added to taste files & meta
5. Next generation incorporates updated constraints

### 2.2 Signal Sources

Every interaction generates signal:
- **Accepts** → pattern approval
- **Rejects** → pattern disapproval
- **Edits** → delta between generated and desired
- **Prompts** → intent and framing preferences

### 2.3 Storage Format

Source: [Taste](https://commandcode.ai/docs/taste), Launch post

Taste learnings stored as **human-readable `taste.md` files** with confidence scores (0–1):

```markdown
## TypeScript
- Use strict mode. Confidence: 0.80
- Prefer explicit return types on exported functions. Confidence: 0.65
- Use type imports for type-only imports. Confidence: 0.90

## CLI Conventions
- Use lowercase single-letter flags (-v, -h, -q). Confidence: 0.90
- Use full words for less common options (--output-dir). Confidence: 0.80
```

**File structure** (three types of taste packages):

| Type | Path | Purpose |
|------|------|---------|
| Project | `.commandcode/taste/` | Learnings unique to this codebase |
| Global | `~/.commandcode/taste/` | Personal taste across all projects |
| Remote | `commandcode.ai/username/taste` | Team sharing, backup, public packages |

```
.commandcode/taste/
  taste.md              # Main taste file
  cli/taste.md          # CLI-specific learnings
  typescript/taste.md   # TypeScript preferences
  architecture/taste.md # Architecture patterns
```

### 2.4 npx taste push/pull

Source: [Taste command reference](https://commandcode.ai/docs/taste#command-reference)

**Primary commands** (all available as both `npx taste` and `cmd taste`):

| Command | Description |
|---------|-------------|
| `npx taste enable` / `disable` | Turn taste learning on/off (project by default, `--user` for all) |
| `npx taste push [package] [options]` | Push to remote or global |
| `npx taste pull <namespace>/<package> [options]` | Pull from remote or global |
| `npx taste list [options]` | List local/global/remote packages |
| `npx taste lint <package>` | Validate taste file format |
| `npx taste open <package>` | Open in editor |

**Push options**: `--all` (entire project), `-g` (global), `--overwrite` (replace without merging), `--public` (discoverable)
**Pull options**: `--all` (all packages, global only), `-g` (global), `--overwrite` (replace without merging)

### 2.5 Conflict Resolution

By default, `taste push/pull` **intelligently merges**:
- New learnings added
- Updated learnings (changed confidence) updated
- Identical learnings unchanged
- `--overwrite` flag skips merge and replaces completely

The merge behavior uses confidence scores to resolve conflicts. Exact algorithm for conflicts (e.g., same preference with different confidence from different sources) is not publicly documented.

### 2.6 RL vs Pattern Matching Assessment

The documentation uses the language of **continuous reinforcement learning (RL)** and **meta neuro-symbolic AI**, but critically:

- No published papers, no benchmark scores against fine-tuning vs. RAG vs. prompt injection approaches (only internal correction-loop benchmarks)
- The launch post acknowledges: *"This is an early-stage research direction"* and *"We're being careful not to overstate this"*
- Taste files are plain text with confidence scores — more akin to a constrained preference store than a trained neural model
- The "RL" likely refers to the continuous signal processing loop (accept/reject/edit → update confidence) rather than a full PPO/DPO training pipeline
- The "neuro-symbolic" claim rests on the separation: LLM for generation (neural) + taste.md constraint system (symbolic)

**Verdict**: The system is effectively a **preference learning system with symbolic constraint encoding** that uses LLM-in-the-loop for generation. It is not, based on available evidence, a separately trained RL model that runs inference independently — the "training" is confidence score updates in markdown files.

### 2.7 Taste vs Rules (from launch post)

| Dimension | Rules | Taste |
|-----------|-------|-------|
| Source | What you write down | Continuously learned from you |
| Updates | When you remember (you won't) | Every session |
| Granularity | Broad guidelines | Micro-decisions |
| Trajectory | Decays | Compounds |

### 2.8 Taste vs Skills

| Dimension | Skills | Taste |
|-----------|--------|-------|
| Source | You configure it | Learned from you |
| Granularity | Workflows | Every keystroke decision |
| Maintenance | You update it (you won't) | Updates itself |
| Output | Same for everyone | Yours |

---

## 3. Provider API

### 3.1 BYO API Keys vs Managed

Source: [Provider API](https://commandcode.ai/provider), [Provider API Docs](https://commandcode.ai/docs/provider)

**Managed only** — You authenticate with a Command Code API key generated from Studio. The same key works for both CLI and Provider API. No BYO (bring-your-own) API key support for upstream providers.

Environment variable: `COMMAND_CODE_API_KEY` for CI/headless auth.

**Provider plan required**: $15/month + $1.01 processing fee. Includes $15 of API credit, pay as you go after.

### 3.2 Model List (All Models Available)

Source: [Available Models](https://commandcode.ai/docs/reference/cli/models), [Pricing & Limits](https://commandcode.ai/docs/resources/pricing-limits)

**Open-source models:**
- DeepSeek: V4 Pro, V4 Flash (default model)
- Moonshot/Kimi: K3 (1M ctx), K2.7 Code, K2.7 Code HighSpeed, K2.6, K2.5
- Z.ai/GLM: 5.2 (1M ctx), 5.2 Fast (1M ctx), 5.1, 5
- MiniMax: M3 (1M ctx), M2.7, M2.5
- Xiaomi: MiMo V2.5 Pro (1M ctx), MiMo V2.5 (1M ctx)
- Qwen: 3.7 Max (1M ctx), 3.7 Plus (1M ctx), 3.6 Max Preview, 3.6 Plus
- StepFun: Step 3.7 Flash, Step 3.5 Flash (1M ctx)
- Tencent: Hy3
- NVIDIA: Nemotron 3 Ultra (1M ctx)
- Sakana: Fugu Ultra
- Poolside: Laguna S 2.1 (free)
- inclusionAI: Ling 3.0 Flash (free until Aug 2, 2026)
- Thinking Machines: Inkling
- Meta: Muse Spark 1.1
- xAI: Grok 4.5

**Anthropic premium models:**
- Claude Sonnet 5 (1M ctx), Sonnet 4.6 (1M ctx)
- Claude Fable 5 (1M ctx)
- Claude Opus 5 (1M ctx), Opus 4.8 (1M ctx), Opus 4.7 (1M ctx)
- Claude Haiku 4.5 (200K ctx)

**OpenAI premium models:**
- GPT-5.6 Sol (1.1M ctx), GPT-5.6 Terra (1.1M ctx), GPT-5.6 Luna (1.1M ctx)
- GPT-5.5, GPT-5.4 (400K ctx), GPT-5.4 Mini (400K ctx), GPT-5.3 Codex (400K ctx)

**Google models:**
- Gemini 3.6 Flash (1M ctx), 3.5 Flash (1M ctx), 3.5 Flash Lite (1M ctx), 3.1 Flash Lite (1M ctx)

**Total: 50+ models** (26 on Go plan, all on Pro+).

### 3.3 Latency Characteristics

NO DATA FOUND on specific latency benchmarks or P50/P95 response times. The docs state "best-in-class speed and performance" but provide no quantitative latency data per model.

### 3.4 ZDR (Zero Data Retention) Enforcement

Source: [Provider API](https://commandcode.ai/docs/provider#zero-data-retention-zdr), [Pricing & Limits FAQ](https://commandcode.ai/docs/resources/pricing-limits#faqs)

**CLI**: `CMD_ZDR=1 cmd` — enforces zero data retention and no prompt training on every request.
**Provider API**: Header `x-cmd-zdr: 1` on any request.

Under ZDR:
- 99% of models route through ZDR-capable upstreams
- Models without ZDR-capable upstream → either route to a ZDR-capable provider or **fail** with `422` (`cmd_zdr_no_providers`)
- ZDR may change which upstream serves the request, potentially costing more
- Anthropic models on `/v1/messages` are zero-data-retention at account level (ZDR header accepted for parity but doesn't change routing)
- CLI feature models (title generation, compaction) are paused under ZDR since they may not have ZDR-capable providers

### 3.5 Vendor Lock-in Concerns

Source: [Provider API](https://commandcode.ai/provider) FAQ

The docs explicitly claim "no lock-in":
> "The provider api has both OpenAI and Anthropic compatible endpoints, any client or agent can use them. No lock-in. Use it anywhere."

Endpoints are standard OpenAI Chat Completions and Anthropic Messages formats. However:
- **No BYO keys** — you cannot bring your own Anthropic/OpenAI API key to use within the CLI
- Taste learning data stored locally in `.commandcode/taste/` is portable in theory (Markdown files)
- No model export/import that would let you take learned taste to a different agent platform (though taste files are plain text)

---

## 4. Limitations

### 4.1 Max Context / File Size

Source: [Pricing & Limits](https://commandcode.ai/docs/resources/pricing-limits)

**Context windows** (model-dependent):
- Up to **1M tokens**: Claude Fable 5, Sonnet 5, Sonnet 4.6, Opus 4.8, Opus 4.7, DeepSeek V4 Pro, GLM-5.2, MiniMax M3, Qwen 3.7 Max, MiMo V2.5 Pro, Gemini 3.6 Flash, Nemotron 3 Ultra
- GPT-5.6 Sol/Luna/Terra: **1.1M tokens**
- Smaller models: 200K–500K

**File size limits**:
- `read_file`: 128 KB byte cap, 2000-line window, 2000-char per-line clamp
- `read_multiple_files`: 1 MB aggregate cap
- Single tool output: 25,000 tokens cap
- `edit_file`: files over 10 MB rejected
- Workspace boundary enforced for all file operations

### 4.2 Image/Audio/PDF Support

Source: [Tools Reference](https://commandcode.ai/docs/reference/tools)

**Images**: Supported. `read_file` returns png/jpg/gif/webp/bmp/tiff as image blocks the model can see. ~1.5K tokens per image. Images are kept verbatim through compaction (never summarized).
- In Provider API: "Text and images" supported. Audio, file, and document parts rejected by schema.

**PDF**: `read_file` gives a "shell-extraction hint" for PDFs — not native PDF parsing, hints the model to use shell tools like `pdftotext`.

**Audio**: NO DATA FOUND on audio input support in CLI. Provider API explicitly rejects audio parts.

**Jupyter Notebooks**: Rendered as tagged cells with outputs. Supported.

### 4.3 Monorepo and Large Codebase Performance

Source: [Tools Reference](https://commandcode.ai/docs/reference/tools)

**Monorepo support via subdirectory memory**: When you `@`-mention a file (or agent reads one), Command Code walks from that directory up to project root and picks up any `AGENTS.md` found along the way (outermost first). Only directories inside the project count.

**Read_multiple_files**: Glob-based bulk reading with `defaultExclude` (skips `node_modules`, `dist`, `build`, `.git`, coverage, logs). Respects `.gitignore`. 1 MB aggregate cap.

**Grep**: ripgrep-powered with fallback to pure-runtime search. 20-second search deadline (60s on WSL). Partial-result salvage on timeout.

**Sub-agents for large-scale exploration**: Built-in **Explore** agent (read-only: `read_file`, `read_directory`, `read_multiple_files`, `grep`) delegates codebase sweeps to its own context window. Only final report enters main session.

**Performance caveats**: NO DATA FOUND on specific large-repo benchmarks. The `read_multiple_files` 1 MB cap could be limiting for very large monorepos.

### 4.4 Windows Support

Source: [Windows Guide](https://commandcode.ai/docs/troubleshooting/windows)

| Platform | Support Level |
|----------|--------------|
| macOS | ✅ Fully supported |
| Linux | ✅ Fully supported |
| WSL | ✅ Fully supported (recommended for Windows) |
| Native Windows | ⚠️ Alpha (PowerShell, Windows Terminal, Git Bash) |

**Key Windows limitations**:
- Binary is `cmdc` on Windows (not `cmd`, to avoid `cmd.exe` conflict)
- Native Windows requires PowerShell 7+ (`pwsh`)
- Powershell tool uses `-NoProfile -NonInteractive -EncodedCommand` to avoid cmd.exe quoting bugs
- Native Windows support is explicitly **alpha** — rough edges expected

### 4.5 Other Known Limitations

**No interactive prompts in headless mode**: `--resume` without id errors in print mode. Use `--continue` or explicit id.

**No audio/file/document parts** in Provider API messages (text and images only).

**Sub-agents one level deep**: Can't spawn sub-agents (agent tool removed from sub-agent tool set).

**Go plan**: Open-source models only. No Claude/GPT/Gemini premium models.

**Taste learning off by default** per-project (must be explicitly enabled).

---

## 5. Company & Background

### 5.1 Founder: Ahmad Awais

Source: [Launch Post](https://commandcode.ai/launch), [About](https://commandcode.ai/about)

- **25+ years** writing code
- Contributed code that flew on Mars with NASA (Ingenuity helicopter)
- Built hundreds of open-source packages (Shades of Purple VS Code theme, corona-cli)
- Pushed Meta to open-source React (as claimed in launch post)
- Learned 30+ programming languages
- Built first CLI coding agent (`clai`) with early GPT-3 access in July 2020 — before ChatGPT, before Copilot
- Authored courses: VSCode.pro, NodeCLI.com (50K+ developers)
- Previously **VP at a San Francisco unicorn** before leaving to launch Langbase
- Founded **Langbase** (OG AI cloud) — 850 TB of AI memory, 1.2 billion agent runs monthly

### 5.2 Team

Source: [About](https://commandcode.ai/about)

Known team members:
- **Ahmad Awais** — Founder & CEO
- **Saqib Ameen** — Founding Engineer (Univ of Alberta, Huawei)
- **Maedah Batool** — Founding Engineer (Vercel, Google, Sourcegraph)
- **Ahmad Bilal** — Founding Engineer (RapidAPI, Google)
- **Omar Imtiaz** — Founding Ops (Microsoft, RapidAPI)
- **Ashar Irfan** — Founding Engineer (Webdev, 10up)
- **Vipul Gupta** — DX Engineer (GitHub, Balena)
- **Obaid Nadeem** — Design Engineer (Y Combinator)
- **Naymur Rahman** — Software Engineer
- **Ali Arain** — Software Engineer
- **Shubham Yadav** — Software Engineer

### 5.3 $5M Seed Round

Source: [Launch Post](https://commandcode.ai/launch), [About](https://commandcode.ai/about)

**Lead**: PWV (Preston-Werner Ventures) by Tom Preston-Werner (co-founder & former CEO of GitHub) — invested in pre-seed and led the seed.

**Participating investors**:
- Firststreak Ventures
- ENEA
- Mento VC
- Banyan
- Alumni Ventures
- AltaIR Capital
- Multiple a16z scouts

**Notable angel investors**:
- **Tom Preston-Werner** — Co-Founder, GitHub
- **Luca Maestri** — CFO, Apple
- **Dane Knecht** — CTO, Cloudflare
- **Paul Copplestone** — CEO, Supabase
- **Amjad Masad** — CEO, Replit
- **Guy Podjarny** — Founder, Snyk; CEO, Tessl
- **Feross Aboukhadijeh** — CEO, Socket
- **Zeno Rocha** — CEO, Resend
- **David Mytton** — CEO, Arcjet
- **Logan Kilpatrick** — Google, ex-OpenAI
- **Theo Browne** — CEO, T3 Chat
- **Matt Mullenweg** — CEO, Automattic (WordPress)
- **Michele Catasta** — President AI, Replit
- **Paige Bailey** — AI Lead, Google DeepMind
- **Ahmad Nassri** — ex-CTO, npm/Kong
- And many more

No funding amount disclosed beyond "$5M seed round."

### 5.4 Open Source vs Proprietary

Source: [Pricing & Limits FAQs](https://commandcode.ai/docs/resources/pricing-limits#faqs)

> "Currently Command Code is not open source."

The GitHub repo at [github.com/CommandCodeAI/command-code](https://github.com/CommandCodeAI/command-code) contains:
- README and documentation only
- 21 commits on main branch
- 3.5K+ stars, 342 forks
- `readme.md` and `.github/` directory
- No source code — it's a marketing/documentation repo

The product is **proprietary, closed-source SaaS**:
- CLI binary distributed via npm (`npm i -g command-code`)
- Requires authentication (account on commandcode.ai)
- Taste data stored locally but pushed to cloud for sharing
- Provider API requires subscription
- Studio (web UI) for taste management, API keys, billing

---

## 6. Pricing & Plans

Source: [Pricing](https://commandcode.ai/pricing), [Pricing & Limits](https://commandcode.ai/docs/resources/pricing-limits)

### 6.1 Individual Plans

| Plan | Price/mo | Credits/mo | Est. Requests | Models |
|------|----------|-----------|---------------|--------|
| Go | $1 | $10 | ~15K | Open-source only |
| Pro | $15 | $30 | ~25K | Open-source + premium |
| Provider | $15 | Pay as you go | API access | Open-source + premium |
| Max 10× | $100 | $150 | ~110K | Open-source + premium |
| Max 20× | $200 | $300 | ~200K | Open-source + premium |

### 6.2 Team Plans

| Plan | Price/mo | Est. Requests | Models |
|------|----------|---------------|--------|
| Team Pro | $40 | ~35K | Open-source + premium |
| Enterprise | $5,000+ | Custom pool | Custom |

### 6.3 Usage Limits

Rolling windows (apply to included monthly credits only — on-demand credits never throttled):
- **5-hour limit**: 30% of monthly credits
- **Weekly limit**: 60% of monthly credits

Windows roll from first request, not fixed clock. Changing plans resets both windows.

### 6.4 Active Deals (Permanent)

| Model | Discount | Multiplier | Term |
|-------|----------|-----------|------|
| DeepSeek V4 Pro | 75% off | 4× usage | Permanent |
| MiniMax M3 | 50% off | 2× usage | Permanent |
| MiMo V2.5 Pro | Up to 99% off | Up to ~111× cache | Permanent |
| MiMo V2.5 | Up to 98% off | Up to ~57× cache | Permanent |
| Laguna S 2.1 | 100% off | Free | While capacity lasts |
| Ling 3.0 Flash | 100% off | Free | Through Aug 2, 2026 |

---

## 7. Security & Compliance

Source: [Security](https://commandcode.ai/security), [Provider API](https://commandcode.ai/provider)

### 7.1 Data Protection

- **Encryption at rest**: AES-256
- **Encryption in transit**: TLS
- **API keys**: Encrypted at application level before database storage
- **Payment processing**: Stripe (PCI Service Provider Level 1) — no credit card data stored by Command Code

### 7.2 Compliance

- SOC 2-aligned security practices (not yet formally certified — working toward certification)
- RBAC (Role-Based Access Control) for platform access
- Comprehensive audit logs of all user activity
- Security monitoring (real-time detection/response)
- Incident response plan

### 7.3 Data Privacy

- **No training on user code**: Explicitly stated and repeated across documentation
- **Taste data**: Stored locally in project directory (`.commandcode/taste/`). Only pushed to cloud on explicit `npx taste push`
- **ZDR**: `CMD_ZDR=1` enforces zero data retention
- **Telemetry**: `DO_NOT_TRACK` env var disables telemetry
- **Models**: Commercial models hosted by Anthropic, OpenAI, Google, Azure on US infrastructure (EU on demand). Open-source routes globally (US, EU, Singapore)

### 7.4 Enterprise

- Custom credits, seats, SLA guarantees, dedicated support engineer, priority infrastructure, custom training/onboarding
- Contact: sales@commandcode.ai

---

## 8. Open Source vs Proprietary — Detail

| Aspect | Detail |
|--------|--------|
| CLI source | Closed-source (npm binary) |
| GitHub repo | Marketing/docs only |
| Taste format | Open (plain Markdown) |
| Skills format | Open (Agent Skills standard, agentskills.io) |
| MCP support | Open protocol (Model Context Protocol) |
| API endpoints | OpenAI + Anthropic compatible (standard formats) |
| Data portability | Taste files are plain text; no export for learned model |
| Authentication | Required (commandcode.ai account) |

---

## 9. Competitive Positioning

Source: Inferred from documentation and launch post

Command Code positions itself as distinct from:
- **Claude Code** — No continuous learning, "rules decay"
- **GitHub Copilot / Cursor** — No taste learning, same output for all users
- **Aider / Open Interpreter** — Open-source alternatives without taste architecture
- **Codex CLI** — No neuro-symbolic preference learning

Key differentiator: **taste-1** continuous learning from behavior (accepts/rejects/edits) with symbolic constraint encoding in human-readable `taste.md` files, shareable via `npx taste push/pull`.

Secondary differentiator: **Model breadth** — 50+ models from a single provider, with OpenAI and Anthropic compatible endpoints.

---

## Appendix: Data Points Cited from Sources

| Fact | Source URL |
|------|-----------|
| CLI install: `npm i -g command-code` | https://commandcode.ai/docs |
| Default model: deepseek/deepseek-v4-flash | https://commandcode.ai/docs/reference/cli/models |
| Windows binary: cmdc | https://commandcode.ai/docs/troubleshooting/windows |
| 40+ built-in tools | https://commandcode.ai/docs/reference/tools |
| Tool output cap: 25,000 tokens | https://commandcode.ai/docs/reference/tools |
| Taste stored in `.commandcode/taste/taste.md` | https://commandcode.ai/docs/taste |
| Confidence scores: 0–1 | https://commandcode.ai/docs/taste |
| Taste merge: intelligent (new/update/identical) | https://commandcode.ai/docs/taste |
| `npx taste push --overwrite` skips merge | https://commandcode.ai/docs/taste |
| Provider API: $15/mo + $1.01 processing fee | https://commandcode.ai/provider |
| Provider endpoints: OpenAI + Anthropic compatible | https://commandcode.ai/docs/provider |
| ZDR: `CMD_ZDR=1` or `x-cmd-zdr: 1` header | https://commandcode.ai/docs/provider#zero-data-retention-zdr |
| 99% models ZDR-capable | https://commandcode.ai/docs/provider |
| Context windows up to 1M tokens | https://commandcode.ai/docs/resources/pricing-limits |
| Image support: ~1.5K tokens each | https://commandcode.ai/docs/reference/tools |
| Audio/file parts rejected | https://commandcode.ai/docs/provider |
| Memory: `AGENTS.md` in 3 tiers | https://commandcode.ai/docs/memory |
| Auto-compaction: 3 tiers (50%/80%/90%) | https://commandcode.ai/docs/context |
| Command Code is NOT open source | https://commandcode.ai/docs/resources/pricing-limits |
| $5M seed round led by PWV | https://commandcode.ai/launch |
| Ahmad Awais: 25 years, NASA, GPT-3 in July 2020 | https://commandcode.ai/launch |
| SOC 2-aligned, not yet certified | https://commandcode.ai/security |
| Go plan: $1/mo | https://commandcode.ai/pricing |
| Max 20×: $200/mo | https://commandcode.ai/pricing |
| Team Pro: $40/mo | https://commandcode.ai/pricing |
| Enterprise: $5,000+/mo | https://commandcode.ai/pricing |
| No training on user code | https://commandcode.ai/security |
| Native Windows: alpha | https://commandcode.ai/docs/troubleshooting/windows |
| 5-hour limit: 30% of monthly credits | https://commandcode.ai/docs/resources/usage-limits |
| Weekly limit: 60% of monthly credits | https://commandcode.ai/docs/resources/usage-limits |
| Sub-agents: General, Explore, Plan (built-in) | https://commandcode.ai/docs/agents |
| Sub-agents: one level deep only | https://commandcode.ai/docs/agents |
| Skills location: `.commandcode/skills/` or `~/.commandcode/skills/` | https://commandcode.ai/docs/skills |
| MCP: HTTP or Stdio transport, 3 scopes | https://commandcode.ai/docs/mcp |

---

## Appendix: Topics with NO DATA FOUND

The following specific questions could not be answered from the documentation fetched:

1. **Latency benchmarks**: No P50/P95 response times per model.
2. **taste-1 technical internals**: No paper, no architecture diagram beyond the high-level description. How exactly confidence scores are updated is unspecified.
3. **Conflict resolution algorithm**: Exact merge algorithm when same preference has different confidence from different sources.
4. **Number of users**: "29K+ developers" cited on pricing page and "104k+" on launch post — exact active user count unknown.
5. **Revenue / runway**: No public data beyond the $5M seed round.
6. **GPU/infrastructure ownership**: Whether Command Code owns inference hardware or pure resells upstream APIs.
7. **Audio input**: No mention of audio support in CLI (Provider API explicitly rejects it).
8. **Offline mode**: No mention of running without network connectivity.
9. **Enterprise SLA details**: No specific uptime percentages or response times published.
10. **SOC 2 timeline**: When formal certification is expected.
11. **Training data for taste-1 base model**: What data the initial taste-1 model was trained on before user-specific learning.
12. **Model routing algorithm**: How Command Code selects between upstream providers for open-source models.
13. **Cache hit rates**: No published cache read hit rate data.
14. **European data residency**: "EU on demand" mentioned but no specific process for enabling it.