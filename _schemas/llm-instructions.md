# LLM Instructions — Magpie Vault Navigation

You are operating in an Obsidian vault organized by project. Read this file first — it explains the layout, type system, and how to navigate.

---

## Vault Layout

```
_schemas/             ← Portable structure definitions (any project)
projects/<name>/      ← Per-project directories
  ├── _schemas/       ← Project-specific schemas (override root)
  ├── specs/          ← Design documents (source of truth)
  ├── research/       ← AI-generated reports and source collections
  ├── captures/       ← YouTube transcripts, articles, analysis
  ├── synthesis.md    ← Master index for this project
  └── decisions/      ← Architecture Decision Records
```

## How to navigate

Every file has frontmatter with `type` and `project`. Use these to filter:

- `project:groundtruth` — only Groundtruth game content
- `type:game-spec` — only game design documents  
- `project:groundtruth type:game-spec` — narrowest, most relevant

**Where to find things:**

| You need | Look in |
|----------|---------|
| Game design, mechanics, pillars | `projects/<name>/specs/` — files with `type: game-spec` or `type: world-lore` |
| AI research reports | `projects/<name>/research/` — files with `type: deep-research` or `type: standard` |
| Raw source material | `projects/<name>/research/` — files with `type: source` |
| YouTube transcripts | `projects/<name>/captures/` — files with `type: youtube` |
| Human-written analysis | `projects/<name>/captures/` — files with `type: analysis` |
| Prompt libraries | `projects/<name>/specs/` — files with `type: prompt-lib` |
| Master index | `projects/<name>/synthesis.md` — `type: synthesis` |
| Design decisions | `projects/<name>/decisions/` — `type: adr` |

## Reading schemas

Each schema file at `_schemas/<type>.md` defines the expected structure for that type:

```yaml
---
type: game-spec
project: groundtruth
title: "Companion Gacha System"
status: draft
tags: [companions, gacha]
---
```

When generating new content, read the schema for the type first. It tells you:
- Required frontmatter fields
- Expected section headings and their purpose
- Cross-reference patterns
- RAG priority hints

## RAG behavior

- **Highest priority:** `type: analysis` — human-written synthesis, your original thinking
- **High priority:** `type: game-spec`, `type: world-lore`, `type: system` — source of truth for design
- **Medium priority:** `type: deep-research`, `type: standard` — AI reports, useful but redundant
- **Low priority:** `type: source` — raw scrapes, noisy
- **Exclude from general retrieval:** `type: source` unless explicitly requested

## Generating new content

1. Identify the target type (game-spec, world-lore, quest-design, etc.)
2. Read `_schemas/<type>.md` for the structure contract
3. Include `project: <name>` in frontmatter
4. Follow the expected sections from the schema
5. Add cross-references to related files
6. Set `status: draft` initially

## Cross-references

When linking between files, use relative paths from the project root:
- `research/Deep Research — World Designer.md`
- `specs/world-lore.md`
- `captures/AI — Claude Code in Blender.md`

Use Obsidian-style `[[relative/path.md]]` links in capture files and research notes.
Use markdown `[text](relative/path.md)` links in specs and analysis.

## Type taxonomy (quick)

| type | Use for |
|------|---------|
| `game-spec` | Game design doc, mechanics, pillars |
| `world-lore` | Worldbuilding, factions, history |
| `quest-design` | Quest and vignette templates |
| `companion` | Companion creature concepts |
| `system` | Economy, progression, technical specs |
| `deep-research` | Multi-source AI research reports |
| `standard` | Single-pass AI research |
| `source` | Raw URL/source collections |
| `youtube` | Captured YouTube transcripts |
| `analysis` | Human-written analysis (highest RAG value) |
| `prompt-lib` | LLM prompt collections |
| `adr` | Design decisions |
| `synthesis` | Master project index |

## Starting a new project

```
mkdir -p projects/<name>/{specs,research,captures,decisions}
cp _schemas/*.md projects/<name>/_schemas/
```

Then write `projects/<name>/synthesis.md` as the master index.