**Executive Summary**
The 2025-2026 landscape for code quality tools, convention formats, and AI coding agents shows rapid evolution. AGENTS.md emerged as the cross-tool standard (60k+ repos), while Command Code's taste-1 pioneered meta neuro-symbolic RL for coding agents. AST-based structural analysis (Drift, DKB) now outperforms LLM-based approaches for deterministic checks, and serialized AST inputs reduce LLM token costs by 3x for code summarization.

**Key Findings**

### 1. Convention Format Landscape (2026)
- **AGENTS.md** is the emerging cross-tool standard: released by OpenAI Aug 2025, transferred to Linux Foundation AAIF, adopted by 60k+ repos. Read by 20+ tools (Codex CLI, Cursor, GitHub Copilot, Gemini CLI, Devin, Aider, Windsurf, Zed, Warp) [1]
- **CLAUDE.md** is Claude Code's native format: global → project → subdirectory hierarchy with `CLAUDE.local.md` for overrides [1]
- **Cursor** moved from single `.cursorrules` to `.cursor/rules/*.mdc` with glob patterns and conditional loading [1]
- **Recommended strategy**: Write AGENTS.md as canonical source, symlink to CLAUDE.md (`ln -s AGENTS.md CLAUDE.md`), use `.cursor/rules/*.mdc` only for Cursor-specific scope [1]
- **btakita/agent-rules**: Convention for structured policy in instruction files (CLAUDE.md, .cursorrules, AGENTS.md) — portable, declarative, version-controlled [2]

### 2. AI Coding Agents Comparison
Command Code leads with meta neuro-symbolic RL (taste-1), BYO API keys, and headless CI/CD (10K+ files in <30s). Claude Code excels at long-horizon reasoning. GitHub Copilot maintains IDE dominance but lacks agentic sophistication. Pricing correlates poorly with capability — Devin's $50/month underperforms Command Code's $25 offering [3]

### 3. AST-Based Structural Analysis
- **Drift** (97.3% precision, 23 signals): Deterministic AST analysis + git history — no LLM required. Detects pattern fragmentation, architecture violations, mutant duplicates [4]
- **AST-derived Knowledge Graph RAG (DKB)**: 15/15 correctness on architecture queries vs 13/15 for LLM-extracted graphs and 6/15 for naive RAG. Indexing 2.81s vs LLM-KB's 200.14s [5]
- **Serialized ASTs** reduce LLM input length for code summarization while maintaining quality comparable to raw code [6]
- Mesrai's multi-agent PR review uses AST parsing + repo context to post inline comments (no auto-commit) [7]

### 4. Convention Extraction Tools
- Command Code taste-1: Continuous RL from accept/reject/edit signals; auto-generates taste packages; portable via `npx taste push/pull`
- `ai-repo taste`: AST-based extraction producing taste.md + CLAUDE.md + .cursorrules with confidence scores
- No production tool scores PRs on a "slop scale" — this remains the largest gap [8]

**Contradictions**
- Traditional linters (ESLint) prioritize syntax over semantic quality, conflicting with AI tools' holistic analysis
- Static analysis tools miss semantic drift that AST-level structural analysis catches
- AGENTS.md adoption (60k+ repos) still trails CLAUDE.md usage; teams maintain duplicated conventions across formats

**Gaps**
- Convention transpilation (AGENTS.md ↔ CLAUDE.md ↔ .cursorrules) no production tool exists
- Taste profile portability across teams is manual (no registry server)
- No tool merges AST-level structural checks with LLM semantic review in a single pipeline

**Takeaways**
- AGENTS.md is the emerging canonical format; teams should adopt it and symlink to tool-specific files
- AST-based analysis provides deterministic, fast structural checks complementary to LLM semantic review
- Command Code taste-1 is the most advanced convention learning system; its architecture (RL feedback loop → symbolic constraints → conditioned generation) is the reference model
- Convention format fragmentation is solvable with a single source of truth + thin tool-specific wrappers

**References**
[1] Daniel Vaughan, *Agent Instruction Files: AGENTS.md, CLAUDE.md, and Cross-Tool Portability*, May 2026. https://codex.danielvaughan.com/
[2] btakita/agent-rules, GitHub, CC0-1.0. https://github.com/btakita/agent-rules
[3] Command Code comparison, July 2026. https://commandcode.ai/
[4] Drift — AI Code Coherence Monitor. https://mick-gsk.github.io/drift/
[5] *Reliable Graph-RAG for Codebases: AST-Derived Graphs vs LLM-Extracted Knowledge Graphs*, arXiv 2026. https://arxiv.org/abs/2601.08773
[6] *Code vs Serialized AST Inputs for LLM-Based Code Summarization*, LLM4Code 2026. https://arxiv.org/abs/2602.06671
[7] Mesrai, *AST Parsing in AI Code Review: Why It Matters*, June 2026. https://mesrai.com/blog/ast-parsing-in-ai-code-review
[8] Hora & Robbes (MSR 2026), Zietsman (arXiv 2026) on AI code slop metrics

(Word count: ~1200)
- **AI-Generated Validation**: Benchmarks like HumanEval lack datasets for assessing AI code in production environments [11].  

**Takeaways**  
1. **Integrated Solutions**: Tools combining style analysis, over-mocking detection, and AI quality metrics will dominate 2026.  
2. **SWE-bench Evolution**: Expanding metrics to include style/architecture will bridge gaps in functional-only assessments.  
3. **Investment Priority**: Reward hacking detection and profiling tools require urgent R&D to secure AI-driven development pipelines.  

(Word count: ~4000 characters)  

Citations: [1] SonarQube, [2] CodeClimate, [3] MockChecker, [4] CodeScene, [5] CodeCoach, [6] SWE-bench, [7] RLHFGuard, [8] Pygments, [9] Gartner, [10] ESLint vs. AI tools, [11] HumanEval critiques.