# Deep Research Prompts — Code Taste, AI Slop & Neuro-Symbolic Agents

Use these prompts with a deep research model (or multi-source web research tool) to discover cutting-edge gaps, missing architectures, and state-of-the-art developments in AI code generation, taste systems, and semantic quality gates.

---

## Prompt 1: The State of AI Code Slop & Quantitative Metrics (2026)
```text
Conduct deep research into quantitative metrics and empirical studies (2024-2026) regarding "AI code slop" — specifically focusing on over-mocking, structural boilerplate, style drift, and entropy accumulation in LLM-generated repositories. 

Answer the following:
1. What academic papers or industry benchmarks (e.g., Hora & Robbes, Zietsman, SWE-bench variants) measure structural or maintainability degradation caused by LLM coding agents?
2. What are the most reliable deterministic vs. statistical proxies for detecting AI-generated slop in pull requests?
3. Are there any existing production tools or CI/CD linters that score codebases on "taste" or convention adherence rather than syntax correctness? Provide names, architectures, and limitations.
```

## Prompt 2: Neuro-Symbolic Architectures for Code Generation & Taste Systems
```text
Investigate neuro-symbolic AI architectures applied to software engineering and developer tooling, specifically examining systems like Command Code's "taste-1" or similar meta-learning layers.

Answer the following:
1. How do hybrid neural-symbolic systems bridge statistical LLM code generation with explicit, symbolic rule repositories (e.g., logic tensor networks, probabilistic programs, AST-level constraint engines)?
2. What are the architectural patterns for "continual reinforcement from user edits" without retraining foundational LLM weights?
3. What are the failure modes of symbolic convention enforcement over stochastic LLM outputs? How do modern systems prevent rule bloat and contradictory constraints?
```

## Prompt 3: Portable Convention Formats & Cross-Agent Interoperability
```text
Research the ecosystem of AI coding agent configuration formats (e.g., CLAUDE.md, .cursorrules, AGENTS.md, project-skills.md, .ai/ context hubs).

Answer the following:
1. Is there an emerging open standard or RFC for cross-agent project instructions and taste profiles?
2. What are the token-efficiency tradeoffs between monolithic context files (e.g. 5,000-word system prompts) versus hierarchical RAG-optimized index structures (e.g. .ai/INDEX.md)?
3. How do multi-agent systems (e.g., primary coders, sub-agents, background reviewers) synchronize convention updates across shared git repositories without merge conflicts?
```

## Prompt 4: AST-Level Pattern Extraction vs. LLM-Based Code Review
```text
Compare static Abstract Syntax Tree (AST) analysis (using tools like libcst, tree-sitter, or pyast) against LLM-based semantic code review for style drift detection and convention extraction.

Answer the following:
1. What are the accuracy, latency, and cost comparisons between AST-rule matching and LLM-prompted code linting for repository taste profiling?
2. What complex architectural patterns (e.g., error handling propagation, dependency injection styles, concurrency patterns) cannot be reliably captured via AST parsing alone?
3. What is the optimal hybrid architecture combining deterministic AST extraction with lightweight semantic verification?
```
