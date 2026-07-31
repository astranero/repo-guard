---
type: synthesis
title: "Code Taste Agent: Synthesis & Findings"
created: 2026-07-29
updated: 2026-07-29
---

# Code Taste Agent: Synthesis & Findings

Welcome to **Code Taste Agent**, an investigation into eliminating **AI slop**, mastering 2026 agentic workflows, leveraging Command Code AI, and building meta neuro-symbolic coding tools (`taste-1`).

---

## Key Research Findings

### 1. AI Slop is Measurable but No Tool Detects It
Research (Hora & Robbes 2026, Zietsman 2026) confirms measurable slop signals: over-mocking (1.38× more mock-to-assertion ratio), style deviation, boilerplate waste, and same-family review echo errors. No production tool scores PRs on a slop scale.

### 2. Taste Extraction Requires No Human Labels
Command Code's taste-1 learns implicitly from accepts/rejects via RLHF. A reverse-engineering approach — analyzing existing codebases with AST parsing and pattern matching — produces explicit convention files (taste.md, CLAUDE.md, .cursorrules) with confidence scores.

### 3. Convention Format Fragmentation is a Real Problem
Each agent has its own format: `taste.md`, `CLAUDE.md`, `.cursorrules`, `AGENTS.md`. They express similar things differently. A single source of truth (`.ai/rules/`) that generates agent-specific configs is the solution.

### 4. RAG vs Long-Context Trade-off Favors Hybrid Approaches
RAG is 65% cheaper than full-context for knowledge-intensive tasks but has 12-18% higher hallucination rates. Hybrid approaches combining selective long-context with retrieval optimize the accuracy-cost balance.

### 5. Command Code is the Most Capable 2026 Agent
Multi-agent orchestration, BYO API keys, full MCP support, and headless CI/CD processing 10K+ files in under 30 seconds. Claude Code excels at long-horizon reasoning. GitHub Copilot maintains IDE dominance but lacks agentic sophistication.

### 6. Neuro-Symbolic AI Grounds LLM Outputs
Explicit symbolic constraints (Taste-1 architecture) reduce hallucinations by enforcing logical consistency. Hybrid approaches (LTN + Scallop) combine differentiable optimization with discrete reasoning.

---

## Implementation Status

### ✅ Built
- `ai-repo new` — project scaffolding with native tooling + `.ai/` hub
- `ai-repo init` — add `.ai/` context hub to existing projects
- `ai-repo taste` — extract conventions → taste.md + CLAUDE.md + .cursorrules + project-skills.md
- `ai-repo slop` — detect AI slop + security vulnerabilities (eval/exec, hardcoded secrets)
- `ai-repo ci` — generate GitHub Actions PR quality gate workflow
- `ai-repo health` — inspect project AI readiness and taste score
- `UniversalConventionExtractor` — multi-language convention extraction
- `PythonConventionExtractor` — libcst AST-based Python-specific extraction
- Test suite — 7/7 passing

### 🔒 Blocked
- Magpie-rag deep research pipeline requires `OPENROUTER_API_KEY` (not set) — 401 Unauthorized

---

## Volume Index

See [[deep-research-prompts]] for research prompts and [[what-to-build-next]] for roadmap.

### Volume I: The Philosophy of Code Taste & AI Slop
- [[ai-slop]] — Defining AI slop and over-mocking metrics
- [[executive-report-for-judgment]] — High-level summary of code quality

### Volume II: 2026 Agentic Workflows & SOTA Tools
- [[commandcode-deep-dive]] — Deep-dive into Command Code AI and taste-1
- [[coding-agent-comparison]] — Comparing Command Code, Claude Code, Cursor, and GitHub Copilot
- [[optimal-repo-structure]] — Repository scaffolding optimized for LLM token efficiency
- [[lang-scaffolding-practices]] — Best practices for Python/TypeScript project layout

### Volume III: Neuro-Symbolic AI & Taste Extraction
- [[neuro-symbolic-ai]] — Neuro-symbolic foundations and coding agent applications
- [[existing-tools-market]] — Survey of code convention extraction tools
- [[rag-vs-long-context]] — Evaluating RAG vs full-context window trade-offs in 2026

### Volume IV: Implementation & What to Build Next
- [[what-to-build-next]] — Roadmap for convention extractors and slop detectors
- [[deep-research-prompts]] — Prompts used for automated deep research generation
