---
type: schema
for: analysis
---

# Analysis Schema

Human-written analysis of captured content. These are the most RAG-valuable files — they contain your original thinking, not raw transcripts.

## Frontmatter

**Required:**
- `type`: `analysis`
- `title`: What this analyzes
- `created`: ISO date
- `source`: What content this analyzes (file name or URL)

**Optional:**
- `tags`: Topics covered
- `references`: Related files

## Expected sections

No fixed structure — analysis follows the content. Common patterns:
- Breakdown of what makes the source work
- Specific techniques to extract
- How to apply it in your game
- Concrete examples from the source

## Cross-references

Analysis always references its source material (the `source` field). It may also reference:
- `game-spec` — when applying insights to design
- `prompt-lib` — when suggesting new prompts based on analysis

## RAG hints

- **Chunk size:** Whole file (analysis is typically short and dense)
- **Priority:** Highest — these contain your synthesized thinking
- **Filter query:** `type:analysis`
- **Why highest priority:** Analysis is human-written, focused on application, and already compressed. It's the best source for an LLM to understand your intent.