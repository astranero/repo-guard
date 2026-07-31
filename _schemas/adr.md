---
type: schema
for: adr
---

# Architecture Decision Record Schema

Records of design decisions — why something was chosen, what was rejected, and the context.

## Frontmatter

**Required:**
- `type`: `adr`
- `title`: Decision title
- `status`: `proposed` | `accepted` | `deprecated` | `superseded`
- `date`: ISO date

**Optional:**
- `superseded_by`: If deprecated, link to replacement ADR
- `tags`: Affected domains

## Expected sections

- `## Context` — What prompted this decision
- `## Decision` — What was chosen
- `## Rationale` — Why this option over others
- `## Consequences` — What this enables or closes off
- `## Rejected Options` — What was considered and set aside

## Cross-references

ADRs link TO:
- The specs they affect (`game-spec`, `system`, etc.)

ADRs are referenced BY:
- Future ADRs (superseding)
- Synthesis docs

## RAG hints

- **Chunk size:** Whole file (ADRs are short)
- **Priority:** Medium — important during design phase, less relevant during implementation
- **Filter query:** `type:adr`
- **Special:** RAG should prefer accepted ADRs over proposed/deprecated ones. Check `status` field.