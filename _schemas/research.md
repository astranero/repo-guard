---
type: schema
for: deep-research, standard, source
---

# Research Schema

AI-generated research reports, source collections, and cross-cutting syntheses.

## Frontmatter

**Required:**
- `type`: `deep-research` | `standard` | `source` | `synthesis`
- `title`: Short descriptive name
- `created`: ISO date of generation

**Optional:**
- `sources`: Count of sources used
- `stages`: Stages completed (for AI pipeline)
- `tags`: Research domains covered
- `references`: Related files

## Expected sections

### deep-research
- `## Executive Summary` — Condensed findings (max 3 paragraphs)
- `## Key Findings` — Per-theme breakdown with citations
- `## Contradictions & Debate` — Conflicting viewpoints
- `## Sources` — List with URLs

### standard
- Same as deep-research but shorter. One-pass analysis.

### source
- `## Sources` — List with URLs, each with brief content summary
- No analysis/synthesis — raw material for downstream use

### synthesis (projects/<project>/synthesis.md)
- `## Vault Overview` — What this vault contains
- `## File Map` — Directory structure
- `## [Pillar N]` — Per-domain synthesis
- `## Research Gaps` — What's missing
- `## Navigation` — Where to start per domain
- `## Blocked Deliverables` — What's unfinished

## Cross-references

Research commonly links to:
- `game-spec` — when research produces design requirements
- `synthesis` — master index
- `prompt-lib` — when research was generated from a prompt

## RAG hints

- **Chunk size:** Per-theme (headings at ## level)
- **Priority:** High for synthesis, medium for individual reports
- **Filter query:** `type:deep-research OR type:standard OR type:synthesis`
- **Warning:** Source files (`type:source`) are raw scrapes — low relevance in RAG. Consider excluding from general retrieval.
- **Deduplication:** deep-research supersedes standard on same topic. Prefer deep-research in results.