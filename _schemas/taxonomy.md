# Type Taxonomy

> **LLM entry point:** `_schemas/llm-instructions.md` — read this first for navigation rules.

Every file declares `type` AND `project` in frontmatter. This makes the schema system portable across any number of projects.

## Core types (any project)

```
spec              # Specifications — design docs, architecture, requirements
  ├── game         # Game design (mechanics, systems, world)
  ├── feature      # Feature spec (user story, acceptance criteria)
  ├── system       # Technical system design (economy, AI, networking)
  └── content      # Content spec (quests, characters, levels)

research          # AI-generated or human-written research
  ├── deep         # Multi-source deep dive report
  ├── standard     # Single-pass research
  ├── source       # Raw source collection (links, annotations)
  └── synthesis    # Cross-project index / master doc

capture           # External content captured for reference
  ├── youtube     # YouTube transcript + notes
  ├── article     # Web article
  ├── chat        # AI chat log
  └── screenshot  # Image capture with OCR notes

analysis          # Human-written analysis of captures or research
                  # Highest-value in RAG — your synthesized thinking

prompt-lib        # LLM prompt collections, organized by domain

adr               # Architecture Decision Records
                  # Why a decision was made, what was rejected
```

## The `project` field

```yaml
---
type: game-spec
project: groundtruth     # ← which project this belongs to
title: "Companion Gacha System"
status: draft
---
```

RAG filters: `project:groundtruth type:game-spec` — returns only Groundtruth game specs.
Same vault can hold: `project:magpie` (tool docs), `project:groundtruth` (game), `project:side-project` (another game).

## Project-specific sub-types

Some projects need domain-specific types. These extend core types:

**Game project** (`project:*game*`):
```
game-spec    → spec/game      # Design doc, pillars, mechanics
world-lore   → spec/content   # Factions, history, artifacts
quest-design → spec/content   # Quest templates, vignettes
companion    → spec/content   # Companion creature concepts
system       → spec/system    # Economy, progression, AI director
```

**Research project** (`project:magpie`):
```
tool-spec    → spec/system    # Tool architecture
research     → research       # Papers, experiments
```

**Writing project** (`project:*novel*`):
```
scene        → spec/content   # Scene outline
character    → spec/content   # Character bio
plot-arc     → spec           # Act structure
```

Add new sub-types by creating `_schemas/<sub-type>.md` extending the parent schema.

## Type selection (quick reference)

| You're writing... | type | project |
|---|---|---|
| Game design doc | `game-spec` | your-game-name |
| World lore / factions | `world-lore` | your-game-name |
| Quest or vignette | `quest-design` | your-game-name |
| Mechanic / economy spec | `system` | your-game-name |
| Companion creature | `companion` | your-game-name |
| Research report | `deep-research` or `standard` | *project* |
| YouTube capture | `youtube` | *project* |
| Source collection | `source` | *project* |
| Analysis of something | `analysis` | *project* |
| Prompt library | `prompt-lib` | *project* |
| Design decision | `adr` | *project* |
| Master index | `synthesis` | *project* |

## Setting up a new project

1. Copy `_schemas/` to your new vault
2. Pick your types from the taxonomy
3. Add `project: <name>` to every file
4. That's it — the schema system works immediately