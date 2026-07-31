# Vault Schema System

Every file declares its `type` and `project` in YAML frontmatter. The `_schemas/` directory defines what each type expects — required fields, section structure, cross-reference patterns, and embedding hints for RAG.

## How it works

```yaml
---
type: game-spec        # ← maps to _schemas/game-spec.md
project: groundtruth   # ← which project this belongs to
version: 1.0
status: draft
tags: [worldbuilding, faction]
---
```

An LLM reads the schema, knows exactly what structure to expect, generate, or validate against. magpie-mcp's RAG uses `type` + `project` for filtered retrieval (`project:groundtruth type:game-spec` returns only Groundtruth game design docs).

## Schema anatomy

Each schema file at `_schemas/<type>.md` defines:

| Field | Purpose |
|---|---|
| `frontmatter.required` | Non-negotiable fields LLM must include |
| `frontmatter.optional` | Nice-to-have fields |
| `sections` | Expected markdown headings and their purpose |
| `cross_references` | How this type links to others |
| `rag.hints` | Chunk strategy, priority, filter behavior |

## The `project` field

Always set `project` to the name of the game, tool, or subject area. This scopes files so RAG can retrieve only what's relevant to the current context.

- One vault can hold multiple projects: `project:groundtruth`, `project:magpie`, `project:side-game`
- RAG query: `project:groundtruth` returns only that project's content
- LLM generation: `project:<name>` tells the LLM which world/context to design for

## Why filesystem schemas (not JSON/YAML)

Markdown schemas are readable by both humans and LLMs, require no tooling to parse, and can be included in LLM context directly. The LLM reads the schema as natural language — no schema compiler needed.

## Adding a new type

1. Create `_schemas/<new-type>.md`
2. Define frontmatter, sections, cross-refs
3. Add it to the taxonomy in `_schemas/taxonomy.md`
4. Start using `type: <new-type>` in files

## Current types

See `_schemas/taxonomy.md` for full list.

## Integration with magpie-mcp

magpie-mcp RAG should:
1. Parse `type` from frontmatter on ingest
2. Read the corresponding `_schemas/<type>.md` for chunking hints
3. Store type as a top-level filterable field
4. On retrieval, allow `type:<value>` filter in queries
5. Validate structure when writing new files (warn if required frontmatter missing)