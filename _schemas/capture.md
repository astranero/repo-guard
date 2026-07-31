---
type: schema
for: youtube, chat, article
---

# Capture Schema

External content captured for reference (transcripts, articles, chat logs).

## Frontmatter

**Required:**
- `type`: `youtube` | `chat` | `article`
- `title`: Original content title
- `source`: URL of original content
- `captured`: ISO date of capture

**Optional:**
- `author`: Content creator name
- `channel`: YouTube channel / publication
- `word_count`: Length of content
- `tags`: Topics covered
- `synthesized`: `true` if human has added notes

## Expected sections

### youtube
- `## Notes` — Human-added observations (if synthesized)
- `## Transcript` — Full raw transcript

### chat
- `## Conversation` — Full chat log
- No analysis — raw reference

### article
- `## Notes` — Human-added observations
- `## Content` — Full article text

## Cross-references

Captures are leaf nodes — they don't link to other files but are referenced BY:
- `source` research files (which cite captures)
- `synthesis` (which indexes insights from captures)
- `analysis` (which analyzes capture content)

## RAG hints

- **Chunk size:** Large (whole transcript is one chunk) — transcripts are sequential, splitting loses context
- **Priority:** Low — these are reference material, not working documents
- **Filter query:** `type:youtube`
- **Best practice:** When capturing, add a `## Notes` section at top with your takeaways. RAG will prioritize that over the raw transcript. Set `synthesized: true` when you do.