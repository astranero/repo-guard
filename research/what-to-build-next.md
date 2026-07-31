# Research Synthesis — What to Build Next

Aggregated from all deep research. Key gaps and opportunities.

---

## What the research says is MISSING

### 1. No dedicated "slop detector" exists
The research (Hora & Robbes 2026, Zietsman 2026) shows measurable slop signals — over-mocking (1.38× more), style deviation, boilerplate waste, same-family review echo errors — but no tool measures these. No production tool answers: *"Is this PR slop?"*

**Opportunity:** A CLI/PR-check that scores diffs on a slop scale.

### 2. No "taste extraction" tool exists
Command Code's taste-1 learns implicitly from accepts/rejects. Claude Code uses CLAUDE.md (manual). No tool **reverse-engineers** an existing codebase into explicit convention files.

**Opportunity:** `ai-repo taste` — analyze a codebase, generate taste.md + CLAUDE.md + .cursorrules from observed patterns (naming, structure, test style, imports).

### 3. No cross-agent convention format exists
Each tool has its own format: `taste.md`, `CLAUDE.md`, `.cursorrules`, `AGENTS.md`. They all express similar things differently. No transpiler exists.

**Opportunity:** A single source of truth (`.ai/rules/`) that generates agent-specific configs.

### 4. No AI-friendly repo structure standard exists
The `.ai/` convention hub is novel. No tool generates it for existing projects (`ai-repo init`). No standard exists for what an "AI-optimized" repo looks like.

**Opportunity:** This is the baseline — a project structure that all AI agents understand.

---

## What ai-repo v2 implements (DONE)

| Command | Status | Purpose |
|---------|--------|---------|
| `ai-repo new` | ✅ Implemented | Create project with native tools (uv, npm, cargo, go) + `.ai/` hub |
| `ai-repo init` | ✅ Implemented | Add `.ai/` to existing project |
| `ai-repo taste` | ✅ Implemented | Extract conventions → taste.md + CLAUDE.md + .cursorrules + project-skills.md |
| `ai-repo slop` | ✅ Implemented | Detect AI slop (over-mocking, style drift, boilerplate, bare excepts) + security checks (eval/exec, hardcoded secrets) |
| `ai-repo ci` | ✅ Implemented | Generate GitHub Actions PR quality gate workflow |
| `ai-repo health` | ✅ Implemented | Inspect project AI readiness and taste score |

**Test suite:** 7/7 passing (test_detector.py + test_edge_cases.py)
**Extractor:** `PythonConventionExtractor` (libcst AST) + `UniversalConventionExtractor` (regex/line-based, multi-language)
**Security:** eval/exec detection, hardcoded secrets, bare except, dangerous imports

---

## What's still novel to build

**1. Convention extractor v2 (beyond regex)**
- AST-level pattern analysis for TS, Rust, Go, C/C++, Java
- Generate confidence-weighted taste profiles for non-Python languages
- Compare a project's taste profile against team standards

**2. Slop CI gate with PR comment integration**
- Post slop scores as PR comments instead of just failing CI
- Track slop score history across PRs
- Auto-annotate specific lines with slop findings

**3. Vault-aware project generator**
- Coding projects that understand vault schemas
- Cross-reference code ↔ research via magpie-rag
- Auto-generate research notes from code patterns