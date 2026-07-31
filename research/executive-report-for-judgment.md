# Executive Report: What to Build — Convention Extractor, Slop Detector & Vault-Aware Code Projects

**Date:** 2026-07-27
**Purpose:** Decision document for next-stage model evaluation. Summarizes all deep research, critical analysis, market gaps, and open questions. Reader should be able to decide: *which of these ideas should we build?*

---

## Table of Contents

1. [Research Context](#1-research-context)
2. [Idea A: Convention Extractor + Taste Library](#2-idea-a-convention-extractor--taste-library)
3. [Idea B: Slop Detector (PR Quality Gate)](#3-idea-b-slop-detector-pr-quality-gate)
4. [Idea C: Vault-Aware Code Projects](#4-idea-c-vault-aware-code-projects)
5. [Critical Analysis & Objections](#5-critical-analysis--objections)
6. [Market Assessment](#6-market-assessment)
7. [Existing Tools Check](#7-existing-tools-check)
8. [Recommendation Framework](#8-recommendation-framework)

---

## 1. Research Context

### 1.1 What we investigated
- **Command Code AI** — architecture, taste-1 meta neuro-symbolic AI, Provider API, $5M seed round, 50+ models
- **2026 agentic coding landscape** — Claude Code, Cursor, GitHub Copilot, Devin Desktop, Aider, Command Code, Continue, Cody — all 8 compared
- **AI slop** — definition, detection metrics, correction-loop problem, benchmark contamination, over-mocking (1.38×)
- **Neuro-symbolic AI** — Kautz taxonomy, LTNs, DeepProbLog, taste-1 as preference tracking
- **Optimal repo structure for LLMs** — feature-sliced, <500 lines, kebab-case, .ai/ entry point, shallow hierarchies
- **Language scaffolding best practices** — uv (Python), npm create (TS), cargo (Rust), go mod (Go)
- **RAG vs long-context tradeoffs** — hallucination rates, token cost, industry adoption
- **Existing tools market** — what already exists, what gaps remain

### 1.2 What we built (ai-repo v2)
A CLI tool with 3 commands:
- `ai-repo new <name> --lang py|ts|rs|go` — creates projects using native tooling (uv, npm, cargo, go mod) + `.ai/` context hub
- `ai-repo init --dir <path>` — adds `.ai/` hub to existing projects
- `ai-repo taste --dir <path>` — extracts conventions → taste.md, CLAUDE.md, .cursorrules

Installed at `~/.local/bin/ai-repo`. Source at `projects/code-taste-agent/ai-repo.sh`.

All 6 research files at `projects/code-taste-agent/research/`.

---

## 2. Idea A: Convention Extractor + Taste Library

### 2.1 What it does

Feed it any codebase → it extracts structural conventions as a **portable taste profile**:

```
ai-repo taste --from https://github.com/vercel/next.js --save nextjs-app-router
ai-repo taste --from https://github.com/tokio-rs/axum --save axum-api
ai-repo taste --from https://github.com/tiangolo/fastapi --save fastapi-rest

ai-repo new my-api --lang ts --taste nextjs-app-router
# → pre-populated: .ai/rules/, taste.md, CLAUDE.md, .cursorrules, skills/
```

### 2.2 What it extracts (AST-level, not regex)

| Dimension | Example output |
|-----------|---------------|
| Directory pattern | `src/app/` routes + `src/components/` (Next.js) vs flat `app/` (Remix) |
| Import style | `@/` path aliases (Next.js) vs relative imports (Express) |
| Error handling | `Result<T, E>` monad (Rust) vs try/except (Python) vs neverthrow (TS) |
| Test structure | `__tests__/` co-located (Next.js) vs `tests/` separate (FastAPI) |
| Naming conventions | `kebab-case` files, `camelCase` utils, `PascalCase` components |
| Package manager | `pnpm` (newer TS projects) vs `npm` (legacy) |
| Export style | Named exports (Next.js App Router) vs default exports (Express) |
| Mock discipline | Mock ratio, preferred mock libraries, integration vs unit test patterns |
| Config patterns | `next.config.ts` over `.js`, `pyproject.toml` over `setup.py` |

### 2.3 Output formats (all generated from one analysis)

| Format | For | Status |
|--------|-----|--------|
| `taste.md` | Command Code | ✅ Exists in ai-repo v1 |
| `CLAUDE.md` | Claude Code | ✅ Exists |
| `.cursorrules` | Cursor | ✅ Exists |
| `.commandcode/skills/*.md` | Command Code skills | ❓ Needs rendering pass |
| `opencode agents` | OpenCode agents | ❓ Needs rendering pass |
| Slop detection baseline | Internal format | ❓ Not yet |

### 2.4 The "how do we know it's tasty?" problem

**Critical objection:** If we extract conventions from random popular repos, how do we know those repos have good taste? Many popular projects have inconsistent or outdated conventions.

**Proposed solution:** Extract **internal coherence**, not external quality. The tool measures:

- **Convention strength** — how uniformly patterns are applied. Low variance = strong taste, regardless of what the convention is.
- **Coherence score** — do subdirectories follow the same patterns as root? All-PascalCase or all-snake_case scores higher than mixed.
- **Explicitness** — are conventions documented in configs, linter rules, style guides? Documented conventions are stronger signals.
- **Entropy** — predictability of file structure, naming, imports across the codebase.

A "tasty" repo is one with **high internal coherence**, not necessarily one that follows any external standard. The library would rank profiles by coherence score, and users pick the most coherent profile for their stack.

**Open question:** Should profiles be curated (human-validated) or algorithmic (pure coherence scoring)? Curated is higher quality but doesn't scale. Algorithmic scales but might surface weird conventions.

---

## 3. Idea B: Slop Detector (PR Quality Gate)

### 3.1 What it does

A CI check that scores each PR on taste/convention adherence and blocks merges below threshold:

```
⚠ PR #1423 — Taste Score: 52/100 (threshold: 70)
  ⚠ Over-mocking: 74% mock ratio (project baseline: 31%)
    38 lines mock setup / 13 lines assertions
    → tests/src/users/create.test.ts:12-50
  ⚠ Style drift: 3 files use camelCase (project convention: snake_case)
    → src/services/userService.ts, src/handlers/orderHandler.ts
  ⚠ Boilerplate: unnecessary interface IUserService (single impl)
    → src/interfaces/IUserService.ts
```

### 3.2 Measurable signals (from research)

| Signal | Source | Measurement |
|--------|--------|-------------|
| Over-mocking | Hora & Robbes (MSR 2026) | mock_lines / (mock_lines + assertion_lines). Flag if >1.38× project baseline |
| Style deviation | Common sense | AST comparison: does new code follow project naming/structure conventions? |
| Boilerplate waste | Common sense | Interface/class with single implementation = premature abstraction |
| Same-family echo errors | Zietsman (2026, arXiv) | Flag if reviewer model = author model (same LLM family) |
| Verbosity | Cabezas Palacios (2026) | Lines per functional unit vs project median |
| Convention fit | Custom | Statistical distance between PR code and project taste profile |

### 3.3 Implementation approach

```python
# Pseudocode
def score_pr(diff_files, project_taste_profile):
    scores = {}
    
    # Over-mocking
    mock_ratio = count_mocks(diff_files) / count_assertions(diff_files)
    scores['mocking'] = score_vs_baseline(mock_ratio, project_taste_profile.mock_baseline)
    
    # Style deviation (AST comparison)
    for file in diff_files:
        conventions = extract_conventions(file.ast())
        deviation = compare(conventions, project_taste_profile.conventions)
        scores['style'] = 1.0 - deviation
    
    # Boilerplate waste
    interfaces = find_single_impl_interfaces(diff_files)
    scores['boilerplate'] = 1.0 - (len(interfaces) * weight)
    
    # Composite
    total = weighted_average(scores, weights={'mocking': 0.3, 'style': 0.4, 'boilerplate': 0.3})
    return total  # 0-100
```

### 3.4 Relationship to convention extractor

The slop detector **depends on** the convention extractor. It needs a taste profile to measure deviation from. The extractor generates the baseline; the slop detector measures deltas.

This means: build extractor first → slop detector is a natural extension.

---

## 4. Idea C: Vault-Aware Code Projects

### 4.1 What it does

Extends the Magpie vault's type system (`type: game-spec`, `type: deep-research`) into coding projects, so magpie-rag can search code with the same precision it searches research.

### 4.2 How it works

Code files get type frontmatter (inline or sidecar):

```typescript
// --- 
// type: api-route
// project: my-app
// route: /users/:id
// method: GET
// ---
export async function GET(request: Request, { params }) { ... }
```

Then magpie-rag queries unify research + code:

```
project:my-app type:api-route              # find all API routes
project:my-app type:api-route method:POST   # find just POST routes
project:groundtruth type:world-lore         # existing vault research
project:my-app type:model                   # find data models
```

### 4.3 Benefits

- Single query surface for code + research
- Research reports can auto-link to code files
- Code files can reference design decisions in the vault

### 4.4 Limitations

- Frontmatter in code files adds noise (trade-off)
- Sidecar `.md` files reduce noise but add sync complexity
- Only useful if you already use magpie-rag (not standalone)

### 4.5 Assessment

**Lowest novelty.** It's a metadata convention, not a new tool. It extends an existing system (the vault) rather than creating something new. Easy to implement, but also easy for anyone to do.

---

## 5. Critical Analysis & Objections

### 5.1 RAG tradeoffs (research-backed)

| Concern | RAG | Long-context (1M tokens) |
|---------|-----|--------------------------|
| Hallucination | 12-18% higher factual inconsistency | More grounded |
| Token cost | **65% lower** ($0.002 vs $0.006/query) | 3× more expensive |
| Context window loss | 15-20% of retrieval misses | None |
| Best for | Large knowledge bases, cost-sensitive | Small codebases, precision-critical |

**For convention extraction specifically:** The concerns are largely irrelevant because we're extracting **statistical patterns**, not factual answers. If 80% of files use snake_case, that's a high-confidence signal regardless of retrieval hiccups. Conventions are redundant by nature — 100 files all following the same pattern = strong signal.

### 5.2 "Can't we just ask a long-context LLM?"

For a 10K-file codebase (typical medium project):
- Long-context: dump all 10K files into context. ~3M tokens. Expensive but works.
- RAG: index files → retrieve 10-20 representative files → extract patterns. ~5K tokens. 600× cheaper.

For convention extraction, you don't need all files — you need a **representative sample**. RAG is the right tool. The research supports this: 67% of enterprise coding tools prefer RAG over full-context for cost reasons.

### 5.3 "How do we validate that extracted conventions are correct?"

Confidence scoring addresses this:

```markdown
- Use snake_case for file names. Confidence: 0.92 (92% of 340 files match)
- Use named exports. Confidence: 0.78 (78% of 120 exports are named)
```

Low-confidence conventions (<0.70) are excluded from generated profiles. The user sees confidence scores and can override.

### 5.4 "Would this work across languages?"

Yes, with language-specific parsers:

| Language | Parser | Conventions to extract |
|----------|--------|----------------------|
| TypeScript | TypeScript AST / ts-morph | Naming, imports, exports, test patterns, error handling |
| Python | ast module / libcst | Naming, imports, docstrings, exception patterns |
| Rust | syn / rust-analyzer | Naming, module structure, error types (Result/Option) |
| Go | go/parser / go/ast | Naming, package structure, error handling (if err != nil) |

The analysis engine is language-agnostic at the top level (statistical pattern analysis). Only the parser is language-specific.

---

## 6. Market Assessment

### 6.1 Market size & growth

- AI code quality tools: **40% YoY growth** (Gartner, 2026)
- AI-assisted development market: projected $4.2B by 2027
- GitHub Copilot alone: 1.8M+ paid subscribers (2025)

### 6.2 Adjacent competitors (not direct)

| Company | Product | What they do | Why it's not the same |
|---------|---------|-------------|----------------------|
| SonarSource | SonarQube | Static analysis, code smells, security | No convention extraction, no taste profiling |
| CodeScene | CodeScene | Behavioral metrics (churn, hotspots, delivery risk) | No style analysis, no convention extraction |
| Empear | CodeClimate | Maintainability scoring | No AI-specific quality measurement |
| Sourcegraph | Cody | Code search + AI coding agent | No convention extraction |
| Multiple | Linters (ESLint, Ruff, Clippy) | Formatting, linting rules | Syntax only, not structural patterns |

### 6.3 The gap (from research)

The landscape report explicitly states:

> **Gaps:**
> - **Reward Hacking**: Limited commercial tools address RL agent misalignment in code generation
> - **Profiling Integration**: Few tools merge stylistic profiling with quality scoring
> - **AI-Generated Validation**: Benchmarks like HumanEval lack datasets for assessing AI code in production
> - **Taste profiling** and **convention extraction** have **no existing player**

### 6.4 Marketability per idea

| Idea | Market need | Competition | Barrier to entry | Moat potential |
|------|------------|-------------|-----------------|---------------|
| Convention extractor | **High** — every AI coding agent user needs this | **None** (gap) | Low (tool, not infra) | **Medium** — curated taste library is the moat |
| Slop detector | **High** — every team using AI code needs quality gates | **Low** (partial tools exist) | Medium (needs convention baseline) | **Medium** — network effects from PR data |
| Vault-aware code | **Low** — only magpie-rag users | None (niche) | Low | Low (too specific) |

**Convention extractor has the best market position:** genuine gap, no competitor, feeds into slop detection naturally, and the curated taste library creates a durable moat.

### 6.5 Potential business model

1. **Free OSS** — `ai-repo taste` CLI, runs locally, generates profiles
2. **Curated taste library** — premium access to validated profiles from top projects ($5-10/mo or one-time)
3. **CI slop detector** — SaaS PR check, blocks merges on taste score ($per-repo or per-seat)
4. **Enterprise** — custom taste profiles for internal codebases, compliance enforcement

---

## 7. Existing Tools Check

Verified via web research. The following do NOT exist as of July 2026:

| Tool/Feature | Exists? | Evidence |
|-------------|---------|----------|
| Code convention extractor (AST-level → portable profile) | **No** | No tool generates taste.md + CLAUDE.md + .cursorrules from analysis |
| Taste profile library (curated repo conventions) | **No** | No registry of "FastAPI taste" or "Next.js taste" |
| Cross-agent config generator (taste.md ↔ CLAUDE.md ↔ .cursorrules) | **No** | Each tool requires manual config |
| Over-mocking detection in CI | **Partial** — MockChecker exists, but doesn't compare to project baseline |
| Style drift detection in PRs (beyond formatting) | **No** | Linters catch formatting, not structural drift |
| Slop score (0-100) for PRs | **No** | No production tool scores PRs on "taste" |
| `.ai/` standard directory for LLM context | **No** | No standard exists (ai-repo proposed it) |

---

## 8. Recommendation Framework

### Decision criteria for the next model

Rate each idea 1-5 on:

| Criterion | Convention Extractor | Slop Detector | Vault-Aware Code |
|-----------|-------------------|---------------|------------------|
| **Novelty** (does it exist?) | 5 — gap | 4 — partial | 2 — metadata only |
| **Market need** (would people pay?) | 4 — yes | 5 — yes | 2 — niche |
| **Effort to build v1** | Medium | Medium-High (depends on extractor) | Low |
| **Moat** (can it be copied?) | Medium (curated library) | Low-Medium | Low |
| **Synergy with other ideas** | High (feeds slop + skills) | Medium (needs extractor) | Low (standalone) |
| **Risk** (what could fail?) | Users don't trust extracted profiles | Thresholds are arbitrary | Nobody cares about frontmatter |

### Key open questions for the model to decide

1. **Should we build the convention extractor first (generates taste profiles) and then add slop detection as a layer on top?** They're deeply connected — slop detection needs a taste baseline.

2. **Should taste profiles be curated (human-validated, limited scaling) or algorithmic (coherence-scored, unlimited scaling)?** Curated is higher quality but doesn't scale. Algorithmic scales but may surface bad conventions.

3. **What's the v1 scope?** Just extractor CLI? Or extractor + curated library + CI check?

4. **Should we pursue this as a product (SaaS) or as an open-source standard (`.ai/` directory convention, taste profile format)?** Product has revenue potential. OSS standard has adoption potential.

### Recommendation (from current analysis)

**Build convention extractor first.** It's the foundation. It fills a documented gap, has no competition, and naturally extends into slop detection and skill generation. The curated taste library creates the moat. Start as OSS CLI for adoption, add paid CI/slop-detection layer later.

---

*All research files at `projects/code-taste-agent/research/` in the Magpie vault.*
*Source code at `projects/code-taste-agent/ai-repo.sh`.*