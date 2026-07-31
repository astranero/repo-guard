---
title: "AGENTS.md Reaches 60K Repos: The New Standard for AI Agent Instructions"
type: source
created: "2026-07-30T06:30:46.048886"
source: "https://agentmarketcap.ai/blog/2026/04/05/agents-md-new-standard-repository-agent-instructions"
word_count: 1645
tags: [research-source, web]
anchor_id: "d78e04993"
---
Every AI coding agent starts each session with amnesia. No memory of your tech stack, your testing conventions, your deployment rules, or the fact that your team uses tabs instead of spaces. Without explicit guidance, agents guess — and guessing at scale produces inconsistent, often wrong code.

AGENTS.md solves this with a deceptively simple idea: a Markdown file, checked into version control alongside your README, that tells any AI agent how to work with your codebase. Launched by OpenAI in August 2025 for Codex CLI, it has since been adopted by over 60,000 repositories on GitHub and is natively supported by every major coding agent on the market.

## From OpenAI Internal Tool to Linux Foundation Standard

AGENTS.md started as a practical fix inside OpenAI. When Codex CLI launched, engineers needed a way to communicate project-specific context — build commands, test suites, code style, directory structure — without repeating it in every prompt. The solution was a simple Markdown file that Codex would automatically discover and read at session start.

The format resonated immediately. Within weeks, Sourcegraph, Google, Factory, and Cursor joined a working group to co-develop the specification. By late 2025, the standard had enough momentum that on December 9, 2025, OpenAI and Anthropic jointly donated AGENTS.md to the newly formed Agentic AI Foundation (AAIF) under the Linux Foundation — alongside Anthropic's Model Context Protocol (MCP) and Block's goose.

The AAIF's founding members read like a who's-who of AI infrastructure: OpenAI, Anthropic, Block, Google, Microsoft, Amazon, Intuit, Samsung, and others. The message was clear: the industry agreed that agent interoperability required vendor-neutral standards, and AGENTS.md was one of the first three projects to anchor that vision.

## What AGENTS.md Actually Contains

At its core, AGENTS.md is a structured Markdown file placed at the root of a repository. It answers the questions that every new developer — human or AI — needs answered before they can contribute safely. The most effective files cover six areas:

| Section | Purpose | Example |
| --- | --- | --- |
| **Commands** | Build, test, lint, deploy | `yarn build && yarn test` |
| **Testing** | How to run tests, what framework, coverage expectations | "Run `pytest -x` for unit tests; integration tests require Docker" |
| **Project Structure** | Directory layout, key files, module boundaries | "`src/api/` handles REST endpoints; `src/core/` is shared logic" |
| **Code Style** | Formatting, naming conventions, patterns | "Use camelCase for variables, PascalCase for components" |
| **Git Workflow** | Branch naming, commit message format, PR process | "Prefix commits with `feat:`, `fix:`, or `chore:`" |
| **Boundaries** | What agents should never touch | "Never modify files in `vendor/`; never commit `.env` files" |

The best AGENTS.md files lead with commands rather than prose. One real code snippet showing your project's style is worth three paragraphs describing it. GitHub's analysis of over 2,500 repositories found that files following this structure produced measurably better agent output.

The recommended length? Under 150 lines. Agents load these files into their context windows, and excessive length wastes tokens while burying critical information under boilerplate.

## Hierarchical Discovery: Context That Scales With Your Codebase

One of AGENTS.md's most powerful features is hierarchical discovery. Agents don't just read a single root file — they walk the directory tree from root to the current working directory, building a chain of instructions.

This means a monorepo can have a root-level AGENTS.md with shared conventions, plus package-specific files that override or extend those instructions:

```
repo/
├── AGENTS.md              # Shared: language, CI, commit style
├── packages/
│   ├── api/
│   │   └── AGENTS.md      # API-specific: "Run `go test ./...`"
│   └── frontend/
│       └── AGENTS.md      # Frontend-specific: "Use React 19, Tailwind 4"
```

The closest file takes precedence. OpenAI's own Codex repository contains 88 AGENTS.md files — a practical demonstration that the format scales from single-package projects to complex monorepos.

Override files (`AGENTS.override.md`) add another layer, allowing user-level or environment-specific instructions without modifying shared configuration.

## The Fragmentation Problem: AGENTS.md vs. CLAUDE.md vs. Copilot Instructions

AGENTS.md's ambition is universality, but the reality in early 2026 is a landscape of overlapping configuration formats:

| Tool | Native Config File | Also Reads AGENTS.md? |
| --- | --- | --- |
| OpenAI Codex CLI | AGENTS.md | Yes (native) |
| GitHub Copilot | `.github/copilot-instructions.md` | Yes |
| Cursor | `.cursor/rules` | Yes |
| Claude Code | `CLAUDE.md` | Via reference |
| Windsurf | `.windsurfrules` | Yes |
| Google Jules | — | Yes |
| Gemini CLI | — | Yes |
| Amp | — | Yes |
| Devin | — | Yes |

**AGENTS.md** aims to be the universal lowest common denominator — a single file that any tool can parse. It works for open-source projects where contributors bring their own agents, and for teams using multiple tools.

**CLAUDE.md** goes deeper. Anthropic's format is purpose-built for Claude Code with features that AGENTS.md intentionally avoids: hierarchical file inheritance with explicit scoping, user-level overrides stored outside version control (`.claude/settings.local.json`), import systems for composing instructions from multiple sources, and path-scoped rules that activate only when editing specific directories. For teams that have standardized on Claude Code, CLAUDE.md provides richer control.

**GitHub Copilot** maintains its own `.github/copilot-instructions.md` plus a newer `.github/instructions/*.instructions.md` system with YAML frontmatter for path-specific rules, while also reading AGENTS.md.

The pragmatic approach for most teams in 2026: put shared, tool-agnostic rules in AGENTS.md and tool-specific optimizations in the native format. Most agents read both, so there's no conflict — just layered context.

## Adoption by the Numbers

The growth trajectory of AGENTS.md tells a story about how quickly the agent ecosystem is standardizing:

*   **August 2025**: OpenAI launches AGENTS.md with Codex CLI
*   **September 2025**: Cursor, Windsurf, and Amp add native parsing
*   **October 2025**: GitHub Copilot ships AGENTS.md support
*   **December 2025**: AGENTS.md donated to the Agentic AI Foundation under the Linux Foundation
*   **March 2026**: 60,000+ repositories on GitHub include AGENTS.md files
*   **April 2026**: 10+ major coding agents support the format natively

Notable adopters include Apache Airflow, Temporal, and the OpenAI monorepo itself. The format has become a de facto checklist item for open-source maintainers who want their projects to be "agent-friendly."

GitHub's blog analyzed the patterns across 2,500+ AGENTS.md files and found that the most common — and most effective — instruction was also the simplest: "Never commit secrets." Clear boundaries, it turns out, matter more than elaborate style guides.

## Why This Matters for the Agent Economy

AGENTS.md represents something larger than a configuration file. It's the first concrete answer to a question the industry has been debating since coding agents went mainstream: **how do you make agents portable across tools without sacrificing project-specific context?**

The old approach — each tool with its own proprietary format — created lock-in. If your team invested hours crafting Cursor rules, switching to Claude Code meant starting from scratch. AGENTS.md breaks that cycle. Write your project's conventions once, and every agent that enters the repository reads the same playbook.

This has three implications for the broader agent market:

**1. Lower switching costs between agents.** When project context is portable, teams can evaluate agents on capability alone, not on the sunk cost of configuration. This intensifies competition among agent providers — which is good for developers.

**2. Open-source projects become agent-ready.** A well-written AGENTS.md file means any contributor can use any coding agent to contribute effectively. This lowers the barrier to contribution and could accelerate open-source development velocity.

**3. Agent quality becomes measurable.** With standardized instructions, you can benchmark how well different agents follow the same rules. Did Agent A respect the "no modifications to `vendor/`" boundary? Did Agent B correctly run the test suite before submitting? AGENTS.md provides the ground truth.

## Best Practices: Writing an AGENTS.md That Actually Works

Based on patterns from the most effective repositories, here are the guidelines that matter:

**Lead with commands.** Setup first, testing second, deployment third, debugging last. Agents need to know how to build and verify before they can write code.

**Be specific about your stack.** Write "React 19 with TypeScript 5.9, Vite 7, and Tailwind CSS 4" — not "React project." Include versions and key dependencies.

**Show, don't tell.** One code example demonstrating your naming convention is worth more than a paragraph explaining it:

```
## Code Style
// Good
function calculateTotalPrice(items: CartItem[]): number

// Bad
function calc(i: any): any
```

**Set explicit boundaries.** Tell agents what they must never do: don't modify generated files, don't commit secrets, don't touch the CI pipeline without approval.

**Keep it under 150 lines.** Every line consumes context window tokens. Ruthlessly prune anything that doesn't change agent behavior.

**Use nested files for monorepos.** Put shared conventions at root, package-specific instructions in subdirectories. The agent will read both.

## What Comes Next

The AGENTS.md specification is still evolving under the Agentic AI Foundation. The working group is exploring structured metadata (machine-readable sections for tool capabilities, required permissions, and agent skill declarations), tighter integration with MCP for tool discovery, and conformance testing to verify that agents actually follow instructions.

The longer-term vision is a world where every repository is agent-ready by default — where cloning a project and pointing any AI coding agent at it produces correct, convention-following code on the first attempt. AGENTS.md is the first step toward that future, and at 60,000 repositories and counting, it's already past the tipping point of adoption.

For teams evaluating coding agents, the message is clear: invest 30 minutes in writing an AGENTS.md file. It's the highest-leverage action you can take to improve agent output quality, regardless of which tool your team uses.

_Explore the full AI agent rankings at [AgentMarketCap](https://agentmarketcap.ai/) to compare benchmarks, capabilities, and valuations across 500+ agents._

AgentMarketCap — Track and discover AI agents. Scores are composite benchmarks and may not reflect real-world performance.