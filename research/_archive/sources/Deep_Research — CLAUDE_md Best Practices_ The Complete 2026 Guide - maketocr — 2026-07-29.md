---
title: "CLAUDE.md Best Practices: The Complete 2026 Guide - maketocreate.com"
type: source
created: "2026-07-29T08:44:43.605898"
source: "https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/"
word_count: 4829
tags: [research-source, web]
anchor_id: "d6d7fee48"
---
In this post

1.   [CLAUDE.md Best Practices: What Actually Moves the Needle](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-1-claudemd-best-practices-what-actually-moves-the-needle)
2.   [What Is CLAUDE.md and Where Does It Live?](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-2-what-is-claudemd-and-where-does-it-live)
3.   [Why CLAUDE.md Is the Most Underrated Claude Code Feature](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-3-why-claudemd-is-the-most-underrated-claude-code-feature)
4.   [How to Write a CLAUDE.md: The Step-by-Step Structure](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-4-how-to-write-a-claudemd-the-step-by-step-structure)
5.   [Real CLAUDE.md Examples: Laravel API, Next.js App, Python Pipeline](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-5-real-claudemd-examples-laravel-api-nextjs-app-python-pipelin)
6.   [CLAUDE.md Imports: Split the File with @path Syntax](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-6-claudemd-imports-split-the-file-with-path-syntax)
7.   [CLAUDE.md vs AGENTS.md: Best Practices for Multi-Tool Repos](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-7-claudemd-vs-agentsmd-best-practices-for-multi-tool-repos)
8.   [The 12 CLAUDE.md Best Practices I Follow Daily](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-8-the-12-claudemd-best-practices-i-follow-daily)
9.   [Common CLAUDE.md Mistakes (Before and After)](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-9-common-claudemd-mistakes-before-and-after)
10.   [When CLAUDE.md Outgrows 200 Lines: .claude/rules/ and Path-Scoped Loading](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-10-when-claudemd-outgrows-200-lines-clauderules-and-path-scoped)
11.   [Team CLAUDE.md Workflows: Committing, Code Review, Monorepos](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-11-team-claudemd-workflows-committing-code-review-monorepos)
12.   [The Three-File CLAUDE.md System: CLAUDE.md / Subagents / Per-Skill Markdown](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-12-the-three-file-claudemd-system-claudemd-subagents-per-skill-)
13.   [Auto Memory: The Notes Claude Writes for Itself](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-13-auto-memory-the-notes-claude-writes-for-itself)
14.   [Frequently Asked Questions](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-14-frequently-asked-questions)
15.   [The Bottom Line](https://maketocreate.com/claude-md-best-practices-the-complete-2026-guide/#section-15-the-bottom-line)

## CLAUDE.md Best Practices: What Actually Moves the Needle

A `CLAUDE.md` file is plain markdown that Claude Code reads at the start of every session, and it’s the single biggest lever you have over output quality. Get it right and Claude stops guessing your conventions. Get it wrong and you bloat the context window before you’ve typed a word. The best practice that matters most: keep it short, specific, and universally true for the project.

> **TL;DR**
> 
>  CLAUDE.md is project memory loaded into every Claude Code session. The best CLAUDE.md files are **under ~200 lines**, contain only **universally-applicable** rules (commands, architecture, conventions), point to detailed docs with file references instead of pasting them, and never duplicate what a linter already enforces. Bloated files trigger context rot. Chroma’s 2025 study found every one of 18 frontier models degrades as input grows, sometimes from 95% to 60% accuracy ([Chroma](https://www.trychroma.com/research/context-rot), 2025). Treat CLAUDE.md like code: commit it, review it, and prune it.

I’ve been editing CLAUDE.md files daily for over a year, across decade-old Laravel codebases (the Sivon API among them) and the Next.js blog publisher that runs maketocreate.com. This is the deep-dive the rest of my [real-world Claude Code workflow that CLAUDE.md plugs into](https://maketocreate.com/the-complete-claude-code-workflow-how-i-ship-10x-faster/) keeps pointing back to. If CLAUDE.md is one of seven moving parts there, here it gets the whole article.

> **Key Takeaways**
> 
> 
> *   CLAUDE.md loads on **every** session, so every line spends context budget, and Anthropic’s own guidance is to keep it concise ([Claude Code docs](https://code.claude.com/docs/en/best-practices), 2026).
> *   Frontier models reliably follow only ~**150–200 instructions**; Claude Code’s system prompt already uses ~50 ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025).
> *   Use **file:line references** and pointers to `agent_docs/`, never pasted code blocks. Progressive disclosure keeps the always-loaded file small.
> *   **CLAUDE.md ≠ AGENTS.md ≠ `.claude/agents/*.md`.** They’re distinct surfaces, and Claude Code only reads CLAUDE.md natively; if your repo standardized on AGENTS.md, a one-line `@AGENTS.md` import bridges them ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026).

* * *

## What Is CLAUDE.md and Where Does It Live?

CLAUDE.md is a markdown file Claude Code automatically loads into context at the start of every conversation, giving the model persistent, project-specific memory it can’t infer from code alone ([Claude Code docs](https://code.claude.com/docs/en/best-practices), 2026). Think of it as the briefing you’d give a senior contractor on day one, except Claude reads it fresh, every single session, forever.

The `claude md file` lives in a small hierarchy, and the layering is the part most people miss. There are three locations Claude Code checks, in increasing scope:

*   **Project memory**, `./CLAUDE.md` at the repo root. Committed to git, shared with the team. This is the one you’ll spend 90% of your time on.
*   **Local/project-private**, `./CLAUDE.local.md` (gitignored) for personal overrides you don’t want to commit.
*   **User memory**, `~/.claude/CLAUDE.md`, applied across every project on your machine. Good for personal preferences (“always explain before refactoring”) that aren’t repo-specific.

Claude Code also walks **up** the directory tree from wherever you launch it, loading every `CLAUDE.md` it finds above you in full. Files in subdirectories _below_ you behave differently: they load lazily, only when Claude reads files in that directory ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). That distinction matters in monorepos, and it has a compaction wrinkle too: after `/compact`, the project-root file gets re-injected automatically, but nested ones reload only when Claude next touches their directory. The filename is case-sensitive and exact: it’s `CLAUDE.md`, not `claude.md` or `claude .md`. If you’ve just installed the CLI and don’t have one yet, see my guide to [installing Claude Code if you haven’t yet](https://maketocreate.com/claude-code-installation-guide-every-platform-every-gotcha/), then run `/init` inside any repo and it scaffolds a starter file from your project structure.

CLAUDE.md is loaded into context on every Claude Code session as persistent project memory, layered across three scopes (project `./CLAUDE.md`, local `./CLAUDE.local.md`, and user `~/.claude/CLAUDE.md`), with narrower scopes overriding broader ones, exactly as documented in Anthropic’s Claude Code best-practices guide ([Anthropic](https://code.claude.com/docs/en/best-practices), 2026).

* * *

## Why CLAUDE.md Is the Most Underrated Claude Code Feature

Most developers install Claude Code, skip CLAUDE.md entirely, and then wonder why it keeps using the wrong test runner. That’s a mistake: 84% of developers now use or plan to use AI coding tools, yet only 33% trust their accuracy versus 46% who actively distrust it ([Stack Overflow Developer Survey](https://survey.stackoverflow.co/2025/ai/), 2025). A precise CLAUDE.md is the cheapest way to close that trust gap on your own codebase.

Here’s the mechanism. Claude Code is the most-loved AI coding tool of 2026, with a 46% “most loved” rating across 15,000 developers surveyed ([Pragmatic Engineer via UncoverAlpha](https://www.uncoveralpha.com/p/anthropics-claude-code-is-having), 2026), and it crossed a $2.5B revenue run-rate by February 2026 ([UncoverAlpha](https://www.uncoveralpha.com/p/anthropics-claude-code-is-having), 2026). But the model still doesn’t know that your project deploys with `make ship`, that `legacy/` is off-limits, or that you use Pest, not PHPUnit. Without CLAUDE.md it relearns (or mis-guesses) those facts every session.

The day it clicked for me was on the Sivon Laravel API. I’d been re-typing “use the repository pattern, not Eloquent in controllers” into every session for a week. I moved one line into CLAUDE.md and the correction stopped being necessary. That’s the underrated part: CLAUDE.md doesn’t make Claude smarter, it makes it _stop forgetting_. Every rule you write once is a correction you never type again.

> **My finding:** Across roughly 40 repos I’ve configured, the single highest-ROI line in any CLAUDE.md is the exact test command. Claude defaults to the ecosystem-common runner (`npm test`, `phpunit`) and gets it wrong constantly. One line, `Run tests with: npm run test:unit`, eliminates an entire class of wasted turns.

* * *

## How to Write a CLAUDE.md: The Step-by-Step Structure

Knowing how to write a CLAUDE.md comes down to one rule: include only what’s true across _every_ session, and structure it around three questions: what, why, and how ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025). Frontier models reliably follow only about 150–200 instructions, and Claude Code’s system prompt already consumes roughly 50 of those ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025). Your budget is smaller than you think.

So what actually goes in the file? Run `/init` first to scaffold, then rewrite it by hand. A good structure, top to bottom:

1.   **One-line project description:** what this repo _is_, in a sentence.
2.   **Tech stack:** framework, language, versions, the database. Facts Claude can’t reliably guess.
3.   **Commands:** build, test, lint, run, deploy. The exact invocations, not the conventional ones.
4.   **Architecture:** the 3–5 directories that matter and what each does. Point to files, don’t describe them in prose.
5.   **Conventions:** patterns the team enforces that a linter can’t (repository pattern, error-handling style, naming).
6.   **Boundaries:** what’s off-limits (`legacy/`, generated files, vendored code).
7.   **Pointers:** links to `agent_docs/` or deeper specs for anything detailed.

That last one is the technique that keeps the file small: **progressive disclosure**. Store detailed guidance in separate files and reference them with file paths, so Claude pulls them only when relevant ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025). A CLAUDE.md should be a map, not the whole territory.

The strongest CLAUDE.md files answer three questions (_what_ the project is, _why_ its components exist, and _how_ to build, test, and verify it) while pushing detailed guidance into referenced `agent_docs/` files. This progressive-disclosure pattern keeps the always-loaded file under the ~150-instruction ceiling frontier models reliably follow ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025).

* * *

## Real CLAUDE.md Examples: Laravel API, Next.js App, Python Pipeline

The fastest way to internalize CLAUDE.md best practices is to read good examples. Below are three condensed, real-shaped files from the stacks I work in. Notice what’s _absent_: no code style rules (the linter owns those), no pasted code, no task-specific instructions.

**Laravel API (`CLAUDE.md`):**

```
# Sivon API

Laravel 11 REST API for booking management. PHP 8.3, MySQL 8, Pest for tests.

## Commands
- Test: `php artisan test` (Pest, NOT PHPUnit directly)
- Lint: `./vendor/bin/pint`
- Migrate fresh: `php artisan migrate:fresh --seed`

## Architecture
- Controllers stay thin - business logic lives in `app/Services/`
- DB access through `app/Repositories/` only. Never use Eloquent in controllers.
- API resources in `app/Http/Resources/` shape every JSON response.

## Conventions
- Form Requests for all validation. No inline `$request->validate()`.
- New endpoints: add a route, a Form Request, a Service method, a Pest feature test.

## Off-limits
- `app/Legacy/` - frozen, do not modify. See agent_docs/legacy-migration.md.
```

**Next.js app (`CLAUDE.md`):**

```
# maketocreate Blog Publisher

Next.js 16 App Router + React 19 + TypeScript (strict). Tailwind v4. File-based JSON state, no DB.

## Commands
- Dev: `npm run dev` | Build: `npm run build` | Lint: `npm run lint`

## Architecture
- Articles: markdown in `articles/<category>/`. Parser: `lib/parser.ts`.
- Publishing pipeline: `lib/publish-orchestrator.ts`. Adapters in `lib/adapters/`.
- State persisted as JSON via `lib/store.ts`. No database.

## Conventions
- Tailwind v4 configured via `@theme` in `app/globals.css` - there is NO tailwind.config.ts.
- Dark mode is the default-supported path; test both themes.

## Off-limits
- `config.json` is gitignored - never commit API keys.
```

**Python data pipeline (`CLAUDE.md`):**

```
# Ingest Pipeline

Python 3.13 ETL. uv for deps, Polars (not pandas), Prefect for orchestration.

## Commands
- Install: `uv sync` | Test: `uv run pytest` | Run flow: `uv run python -m flows.daily`

## Architecture
- Extractors: `src/extract/` | Transforms: `src/transform/` (pure functions, Polars)
- Schemas validated with Pydantic v2 in `src/schemas/`.

## Conventions
- All transforms are pure and unit-tested. No I/O inside transform functions.
- Use Polars expressions, not pandas. Reject any pandas import in review.
```

These `claude.md examples` share a shape: scannable, command-first, pointer-driven. Each is well under 60 lines. HumanLayer’s own production CLAUDE.md is fewer than 60 lines, and that’s not an accident ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025).

![Image 1: Bar chart showing how much of Claude Code's context window a CLAUDE.md consumes as it grows in length: 50 lines uses about 1 percent, 200 lines about 4 percent, 500 lines about 11 percent, and 1000 lines about 22 percent, with adherence quality dropping as the file bloats](https://maketocreate.com/wp-content/uploads/2026/07/chart-0a0d976a2a577817.png)

_Illustrative estimate based on ~13 tokens/line and a 200K context window; Source: HumanLayer instruction-budget analysis, 2025_

* * *

## CLAUDE.md Imports: Split the File with @path Syntax

CLAUDE.md can import other files with `@path/to/file` syntax: imports expand at launch, resolve relative to the file that contains them, and can nest up to four hops deep ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). One line pulls in a README, a package.json, or a git workflow doc without pasting any of it:

```
See @README for project overview and @package.json for available npm commands.

# Additional Instructions
- git workflow: @docs/git-instructions.md
```

Two details save real confusion. Backticks make a path literal: ``@README`` stays text, while a bare `@README` imports the file. And the part people get wrong: **imports don’t save context.** Imported files load at launch right alongside CLAUDE.md, so `@` syntax buys organization, not budget; for a smaller context bill you want path-scoped rules (covered below).

One trick worth stealing: a gitignored `CLAUDE.local.md` exists only in the worktree where you created it, but `@~/.claude/my-project-instructions.md` resolves from your home directory in every worktree. External imports trigger a one-time approval dialog, then Claude Code remembers your answer.

* * *

## CLAUDE.md vs AGENTS.md: Best Practices for Multi-Tool Repos

This is where people get tangled, so let’s be precise. “Claude agents.md” can mean two different things, and CLAUDE.md is a third. They aren’t interchangeable; each loads at a different time for a different reason. The AGENTS.md open standard launched in 2025 backed by OpenAI, Google, Factory, Sourcegraph, and Cursor, and passed 20,000 adopting repositories by August 2025 ([Harness](https://www.harness.io/blog/the-agent-native-repo-why-agents-md-is-the-new-standard), 2026).

Here’s the distinction:

*   **CLAUDE.md:** Claude Code’s _native_ project memory. Loaded into the main session, always.
*   **AGENTS.md:** the _cross-tool_ open standard, readable by Codex, Cursor, Copilot, and others. Schema-free markdown, same job as CLAUDE.md but vendor-neutral. The catch: **Claude Code does not read AGENTS.md natively** ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026).
*   **`.claude/agents/*.md`:**_subagent_ definitions. Separate agents you delegate to, each with its own isolated context window and its own instructions.

So which one do you actually write? If your repo only uses Claude Code, write CLAUDE.md and move on. If multiple agents touch the repo, the pattern Anthropic’s docs now recommend is a CLAUDE.md that _imports_ the shared file, with any Claude-specific rules appended below it ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026):

```
@AGENTS.md

## Claude Code
Use plan mode for changes under `src/billing/`.
```

An earlier version of this guide recommended the symlink (`ln -s AGENTS.md CLAUDE.md`), and that still works when you have nothing Claude-specific to add. But the import wins in practice: it lets you layer Claude-only instructions on top of the shared base, and it sidesteps Windows, where creating a symlink needs Administrator rights or Developer Mode. Either way you get one source of truth that every tool reads. Running `/init` in a repo that already has an AGENTS.md reads it and folds the relevant parts into the generated CLAUDE.md, along with other tool configs like `.cursorrules` and `.windsurfrules`. In December 2025, AGENTS.md was donated to the Linux Foundation’s Agentic AI Foundation alongside Anthropic donating MCP, a signal the two ecosystems are converging, not competing ([Harness](https://www.harness.io/blog/the-agent-native-repo-why-agents-md-is-the-new-standard), 2026).

![Image 2: Comparison matrix of four markdown surfaces in Claude Code: CLAUDE.md, AGENTS.md, .claude/agents files, and per-skill SKILL.md, grouped into always-on files and lazy-loaded files, showing when each loads and what it is for](https://maketocreate.com/wp-content/uploads/2026/07/chart-dd3008282506eaa0.png)

_Source: Claude Code documentation and AGENTS.md specification, 2026_

The same matrix as a reference table, with `.claude/rules/` included:

| File | When it loads | What it’s for |
| --- | --- | --- |
| `CLAUDE.md` | Every session, in full | Claude Code’s native project memory |
| `AGENTS.md` | At launch, but only via `@AGENTS.md` import or symlink | Cross-tool standard; Claude Code doesn’t read it natively |
| `.claude/rules/*.md` | At launch, or lazily when `paths:` frontmatter matches | Modular, path-scoped instructions |
| `.claude/agents/*.md` | Only when you delegate | Subagent definitions with isolated context |
| `SKILL.md` | On demand, when the skill is invoked | Reusable multi-step workflows |

* * *

## The 12 CLAUDE.md Best Practices I Follow Daily

After more than a year of daily use, these are the Claude Code CLAUDE.md best practices I apply to every repo. They exist because each one fixed a real, repeated failure. The throughline: every line earns its context cost, because context rot is real. Chroma’s 2025 benchmark showed all 18 frontier models tested, including Claude Opus 4, lose accuracy as input grows, some dropping from 95% to 60% past a threshold ([Chroma](https://www.trychroma.com/research/context-rot), 2025).

1.   **Keep it under ~200 lines.** Shorter is better. If it scrolls more than a screen or two, you’re paying for it every session. One free exception: block-level HTML comments (`<!-- maintainer notes -->`) are stripped before the file hits context, so notes to humans cost zero tokens ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026).
2.   **Lead with commands.** Test, build, lint, run: the exact invocations. This is the highest-ROI section by a wide margin.
3.   **Never duplicate the linter.** Don’t write style rules a formatter enforces deterministically. LLMs are slow and expensive at jobs a linter does instantly ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025).
4.   **Use file:line references, not pasted code.**`See lib/parser.ts:42` beats a 30-line snippet that goes stale.
5.   **Only universal truths.** No task-specific instructions. “How to design the new billing schema” doesn’t belong here; it distracts every unrelated session.
6.   **Point to `agent_docs/`, or move it into `.claude/rules/`.** Detailed guidance lives in referenced files, loaded on demand. Path-scoped rules (next section) are now the native mechanism for this. Progressive disclosure keeps the core lean.
7.   **State what’s off-limits.** Frozen directories, generated files, vendored code. Boundaries prevent the most damaging mistakes.
8.   **Document domain jargon.** Map your internal terms to the code so Claude edits the right files.
9.   **Mention your MCP setup.** If the repo relies on specific servers, note them; see my [MCP server config that CLAUDE.md should mention](https://maketocreate.com/claude-code-mcp-server-configuration-2026-setup-guide/) for the configs themselves.
10.   **Prefer hooks for must-happen actions.** CLAUDE.md instructions are advisory; hooks are deterministic. If something must run every time, make it a hook, not a sentence.
11.   **Write imperatively.** “Use Pest” beats “We generally prefer Pest when possible.” Ambiguity costs adherence.
12.   **Revise it like code.** When Claude does something wrong twice, that’s a missing line. Add it. Prune what’s gone stale.

The defining trait of a strong CLAUDE.md is ruthless economy: under 200 lines, command-first, linter-free, and built on file references rather than pasted code, because Chroma’s 2025 study confirmed every frontier model, Claude Opus 4 included, degrades measurably as context fills, making each unnecessary line a tax on every future session ([Chroma](https://www.trychroma.com/research/context-rot), 2025).

* * *

## Common CLAUDE.md Mistakes (Before and After)

The most common CLAUDE.md mistake is treating it like documentation instead of working memory: dumping everything in, including the things that hurt. The “lost in the middle” effect means models attend poorly to the center of a long context, with accuracy drops exceeding 30% ([Morph](https://www.morphllm.com/context-rot), 2025). A bloated CLAUDE.md doesn’t just waste tokens, it buries the rules that matter.

Three before/after fixes I make constantly:

**Mistake 1: Pasting code.**

*   ❌ _Before:_ a 40-line code block showing “how our service layer works.”
*   ✅ _After:_`Business logic lives in app/Services/. Pattern example: app/Services/BookingService.php`

**Mistake 2: Re-stating style rules.**

*   ❌ _Before:_ “Use 4 spaces, single quotes, trailing commas, max line length 120…”
*   ✅ _After:_ delete it. `Run ./vendor/bin/pint before committing.` The linter is the source of truth.

**Mistake 3: Task-specific noise.**

*   ❌ _Before:_ “When building the new export feature, use streaming and chunk at 1000 rows…”
*   ✅ _After:_ delete it. That belongs in the prompt or a plan doc, not in every session’s memory.

Here’s the counterintuitive part: the worst CLAUDE.md files I’ve seen aren’t the empty ones; they’re the _thorough_ ones. A diligent developer documents everything, the file hits 600 lines, and adherence quietly drops because the important rules are now diluted among the trivia. An empty CLAUDE.md costs you nothing. A bloated one actively makes Claude worse. Less really is more here, and it’s measurable.

* * *

## When CLAUDE.md Outgrows 200 Lines: .claude/rules/ and Path-Scoped Loading

The fix for an oversized CLAUDE.md is the `.claude/rules/` directory: topic-specific markdown files that can be scoped to file paths, so instructions load only when Claude actually works on matching files ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). This is the context-saving mechanism imports aren’t.

Each rule file covers one topic (`testing.md`, `api-design.md`), and a `paths` field in YAML frontmatter makes it conditional:

```
---
paths:
  - "src/api/**/*.ts"
---

# API Development Rules
- All API endpoints must include input validation
- Use the standard error response format
```

Rules _without_ a `paths` field load at launch with the same priority as `.claude/CLAUDE.md`, so the scoping is the point: your API conventions stop taxing sessions that never touch the API. Globs cover the usual cases (`**/*.ts`, brace expansion like `src/**/*.{ts,tsx}`), discovery is recursive, and symlinks let you share rule sets across projects. Rules in `~/.claude/rules/` add a personal tier that loads before project rules, so the project wins conflicts.

Moving path-specific conventions out of CLAUDE.md and into scoped rules is how you get a core file back under 100 lines without losing a single instruction. That’s the whole progressive-disclosure thesis of this guide, now built into the tool.

* * *

## Team CLAUDE.md Workflows: Committing, Code Review, Monorepos

For teams, CLAUDE.md is shared infrastructure: commit it, review changes to it, and treat it as part of the codebase. With 84% of developers now using AI tools, an unmanaged CLAUDE.md means every engineer gets different agent behavior on the same repo ([Stack Overflow Developer Survey](https://survey.stackoverflow.co/2025/ai/), 2025). Consistency is the whole point.

The practices that scale to teams:

*   **Commit `CLAUDE.md`, gitignore `CLAUDE.local.md`.** The shared file is team policy; the local file is personal preference. Keep them separate.
*   **Review CLAUDE.md changes in PRs.** A new rule changes how Claude behaves for everyone. That deserves the same scrutiny as a code change, and it catches “rules” that are really one person’s opinion.
*   **Monorepos: layer, don’t centralize.** Put a lean root `CLAUDE.md` with org-wide conventions, then a focused `CLAUDE.md` inside each package. Claude Code reads up the tree and merges them, so each team owns its own context without one 1,000-line megafile. And when a neighboring team’s file keeps polluting your sessions, the `claudeMdExcludes` setting skips specific files by glob pattern ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026).
*   **Org-wide: deploy a managed-policy CLAUDE.md.** Enterprises can push a CLAUDE.md to a machine-level path (macOS: `/Library/Application Support/ClaudeCode/CLAUDE.md`, Linux: `/etc/claude-code/CLAUDE.md`) via MDM; it loads before user and project files and can’t be excluded ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). Use it for behavioral guidance; hard enforcement belongs in managed _settings_.
*   **Pair it with skills.** Reusable workflows belong in skills, not CLAUDE.md, so see my guide to [using skills, which reference CLAUDE.md project context](https://maketocreate.com/claude-skills-marketplace-skills-sh-shipping-your-own-skill/).

Treated as shared infrastructure, CLAUDE.md should be committed to git, reviewed in pull requests, and layered per-package in monorepos so Claude Code merges a lean root file with focused subdirectory files, giving every engineer identical agent behavior on the same codebase, a real concern given 84% of developers now use AI coding tools ([Stack Overflow Developer Survey](https://survey.stackoverflow.co/2025/ai/), 2025).

* * *

## The Three-File CLAUDE.md System: CLAUDE.md / Subagents / Per-Skill Markdown

The most effective Claude Code setups don’t cram everything into CLAUDE.md; they split context across three files that load at three different times, a pattern built directly on progressive disclosure ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025). This is the architecture that finally fixed my bloat problem: stop asking “what should I add to CLAUDE.md” and start asking “_when_ should this load.”

The three tiers:

1.   **`CLAUDE.md`, always loaded.** The lean briefing: what, why, how, and boundaries. Stays under ~200 lines because it pays context tax on every single turn.
2.   **`.claude/agents/*.md`, loaded on delegation.** Subagent definitions. When you delegate a focused job (a code review, a research sweep), that subagent gets its own context window and its own instructions, so the detail never touches your main session.
3.   **`SKILL.md` (per skill), loaded on demand.** A skill’s full instructions load only when the skill is invoked. This is where multi-step workflows and their detailed steps belong.

Since I first published this guide, the lazy tier has grown: path-scoped `.claude/rules/` files and auto memory topic files (both covered in this update) load exactly the same way, on demand. The pattern generalizes to every new surface Claude Code ships.

The mental model that unlocked this for me: CLAUDE.md is RAM, subagents and skills are disk. You don’t load your entire hard drive into memory on boot; you page in what you need. Treat your always-loaded CLAUDE.md as the precious, expensive tier it actually is, and push everything situational down into files that load lazily. The result is a smaller core file _and_ deeper capability, not a trade-off between them. More on the token economics of getting this wrong in my [breakdown of the cost implications of a bloated CLAUDE.md](https://maketocreate.com/claude-code-cost-in-2026-honest-pro-vs-max-vs-api-guide/).

![Image 3: Diagram of the three-tier Claude Code context system: CLAUDE.md always loaded as the lean core, .claude/agents files loaded only on delegation, and per-skill SKILL.md files loaded on demand, illustrating progressive disclosure from always-on to lazy-loaded](https://maketocreate.com/wp-content/uploads/2026/06/chart-b0b241d0bbdf240d-1.png)

_Source: Claude Code documentation; progressive-disclosure pattern per HumanLayer, 2025_

* * *

## Auto Memory: The Notes Claude Writes for Itself

Claude Code v2.1.59 added a second memory system alongside CLAUDE.md: auto memory, where Claude saves its own notes (build commands, debugging insights, preferences it picked up from your corrections) to `~/.claude/projects/<project>/memory/`, and reloads them every session ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). It’s on by default.

The division of labor is clean. CLAUDE.md is what _you_ write: rules and instructions. Auto memory is what _Claude_ writes: learnings and patterns, accumulated without you lifting a finger. A `MEMORY.md` file acts as the index, and only its first 200 lines (or 25KB) load at session start; anything bigger gets pushed into topic files like `debugging.md` that Claude reads on demand. Sound familiar? It’s the same progressive-disclosure architecture as everything else in this guide.

Everything is plain markdown you can audit, edit, or delete: run `/memory` to browse loaded files, toggle auto memory, or open anything in your editor. Worth knowing before you rely on it: auto memory is machine-local (worktrees share it, cloud environments don’t), and it’s advisory context, not enforcement. `autoMemoryEnabled: false` turns it off.

* * *

## Frequently Asked Questions

### What is a CLAUDE.md file?

A CLAUDE.md file is plain markdown that Claude Code automatically loads at the start of every session, giving the model persistent project memory: commands, architecture, and conventions it can’t infer from code. Anthropic’s own guidance is to keep it concise ([Claude Code docs](https://code.claude.com/docs/en/best-practices), 2026), since every line consumes context budget on each turn.

### How long should a CLAUDE.md be?

Aim for under ~200 lines; shorter is better. Frontier models reliably follow only about 150–200 instructions, and Claude Code’s system prompt already uses roughly 50 of them ([HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), 2025). Beyond a couple hundred lines you risk context rot, where the rules that matter get diluted and adherence quietly drops.

### Is CLAUDE.md the same as AGENTS.md?

No, but they do the same job. CLAUDE.md is Claude Code’s native memory file; AGENTS.md is the cross-tool open standard backed by OpenAI, Google, Cursor, and others, which passed 20,000 adopting repos by August 2025 ([Harness](https://www.harness.io/blog/the-agent-native-repo-why-agents-md-is-the-new-standard), 2026). Claude Code doesn’t read AGENTS.md natively, so bridge them with a CLAUDE.md containing `@AGENTS.md`, or a symlink if you have nothing Claude-specific to add.

### How do I create a CLAUDE.md file?

Run `/init` inside any repo and Claude Code scaffolds a starter file from your project structure, then rewrite it by hand. Structure it around three questions (what the project is, why its parts exist, and how to build and test it) per [HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md)‘s guidance (2025), then point to `agent_docs/` for anything detailed instead of pasting it inline.

### Does a bloated CLAUDE.md hurt performance?

Yes, measurably. Chroma’s 2025 study found all 18 frontier models tested, including Claude Opus 4, degrade as context grows, some dropping from 95% to 60% accuracy past a threshold ([Chroma](https://www.trychroma.com/research/context-rot), 2025). A long CLAUDE.md spends context budget every turn and buries critical rules through the “lost in the middle” effect, a 30%+ accuracy drop ([Morph](https://www.morphllm.com/context-rot), 2025).

### Should I commit CLAUDE.md to git?

Yes. Commit `CLAUDE.md` so the whole team gets consistent agent behavior, and gitignore `CLAUDE.local.md` for personal overrides. Review changes to it in pull requests, since a new rule changes how Claude behaves for every engineer, which matters when 84% of developers now use AI coding tools ([Stack Overflow Developer Survey](https://survey.stackoverflow.co/2025/ai/), 2025).

### Can CLAUDE.md import other files?

Yes. `@path/to/file` syntax imports another file, and imports can nest up to four hops deep ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). Wrap a path in backticks to keep it literal. One caveat: imported files still load at launch, so imports organize your instructions but don’t reduce context cost; use `.claude/rules/` with `paths` scoping for that.

### What’s the difference between CLAUDE.md and auto memory?

You write CLAUDE.md; Claude writes auto memory. Since v2.1.59, Claude Code saves its own learnings to `~/.claude/projects/<project>/memory/`, loading the first 200 lines (or 25KB) of its `MEMORY.md` index every session ([Claude Code docs](https://code.claude.com/docs/en/memory), 2026). Run `/memory` to audit, edit, or disable it.

* * *

## The Bottom Line

CLAUDE.md is the cheapest, highest-leverage configuration in Claude Code, and almost nobody treats it that way. The whole discipline fits in a sentence: write only what’s true every session, keep it under ~200 lines, point to detail instead of pasting it, and let linters and hooks do the deterministic work.

If you do nothing else after reading this:

*   Run `/init` in your main repo tonight, then cut the result in half.
*   Move your exact test and build commands to the top. That’s the single highest-ROI section.
*   Delete every style rule your linter already enforces.
*   Push detail down into `.claude/rules/`, subagents, and skills so the always-loaded file stays lean.
*   If your repo uses AGENTS.md, make CLAUDE.md a one-line `@AGENTS.md` import and stop maintaining two files.

The teams getting real value from Claude Code aren’t the ones with the longest CLAUDE.md. They’re the ones who treat it like working memory: precious, expensive, and ruthlessly pruned. Open yours, and ask of every line: does Claude need this on _every_ session? If not, it doesn’t belong there.