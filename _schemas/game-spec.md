---
type: schema
for: game-spec
---

# Game Spec Schema

Files describing game design, mechanics, lore, or world systems.

## Frontmatter

**Required:**
- `type`: `game-spec`, `world-lore`, `quest-design`, `companion`, or `system`
- `project`: Game project name (e.g. `groundtruth`, `side-game`)
- `title`: Short descriptive name
- `status`: `draft` | `review` | `final`
- `tags`: Array of relevant tags

**Optional:**
- `version`: Semantic version (e.g. `0.2`)
- `created`: ISO date
- `updated`: ISO date
- `references`: Array of related file paths

## Expected sections

Headings an LLM should expect based on subtype:

### game-spec (GAME_DESIGN.md level)
- `## Elevator Pitch` — One-paragraph concept
- `## Tone & Aesthetic` — Visual/emotional direction
- `## Core Pillars` — 4-6 core gameplay pillars
- `## World & Setting` — Where it takes place
- `## Mechanics` — Key systems
- `## Roadmap` — Development phases

### world-lore
- `## Eras` — Historical periods
- `## Factions` — Named groups with philosophy, aesthetic, territory
- `## Rules` — Internal logic constraints
- `## Artifacts` — Unique items/technology
- `## Cross-References` — Links to related specs

### quest-design
- `## Template` — Reusable structure
- `## Acts` — Per-act breakdown
- `## Tone Targets` — Emotional calibration
- `## Worked Example` — Concrete instance

### companion
- `## Concept` — Species, role, rarity
- `## Personality` — Behavioral traits
- `## Utility` — Traversal, combat, puzzle
- `## Bonding` — Relationship mechanics

### system
- `## Purpose` — What this system enables
- `## Mechanics` — Rules and interactions
- `## Economy` — Resources, costs, loops
- `## Edge Cases` — Failure states, exploits

## Cross-references

Game specs commonly link to:
- `synthesis` (master index)
- `source` (research backing a design decision)
- `adr` (design decisions about this system)

## RAG hints

- **Chunk size:** Keep section-level (don't split within sections)
- **Priority:** High — these are the primary working documents
- **Filter query:** `type:game-spec OR type:world-lore OR type:quest-design OR type:companion OR type:system`
- **Relations:** These are the source of truth for code generation — RAG should return full sections, not snippets