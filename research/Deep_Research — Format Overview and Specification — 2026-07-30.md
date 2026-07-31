---
title: "Format Overview and Specification"
type: source
created: "2026-07-30T06:30:40.360533"
source: "https://deepwiki.com/openai/agents.md/5.1-format-overview-and-specification"
word_count: 1174
tags: [research-source, web]
anchor_id: "d32df8628"
---
Relevant source files
*   [components/CodeExample.tsx](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx)
*   [components/FAQSection.tsx](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx)
*   [components/HowToUseSection.tsx](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx)

This document defines the AGENTS.md format specification, including its purpose, file structure, conflict resolution hierarchy, and monorepo support patterns. For practical examples, see [Usage Examples and Best Practices](https://deepwiki.com/openai/agents.md/5.3-usage-examples-and-best-practices). For tool integration, see [Tool Integration and Configuration](https://deepwiki.com/openai/agents.md/5.2-tool-integration-and-configuration).

## What is AGENTS.md?

AGENTS.md is a README file for AI coding agents—a standard Markdown file that provides instructions, guidelines, and context to help AI agents work effectively with your codebase. Think of it as documentation specifically written for automated collaborators rather than human developers.

The format serves as a **living contract** between repository maintainers and AI agents, providing:

*   Development environment setup instructions
*   Build and test commands
*   Code style conventions
*   Project-specific context and guidelines
*   Security considerations

Sources: [components/HowToUseSection.tsx 8-33](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L8-L33)[components/FAQSection.tsx 28-30](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L28-L30)

## File Format Overview

AGENTS.md uses standard Markdown syntax with no required fields or structure. The format prioritizes flexibility: "just standard Markdown. Use any headings you like; the agent simply parses the text you provide."

This design philosophy makes AGENTS.md:

*   **Simple**: Pure Markdown, no custom syntax
*   **Flexible**: No required sections or rigid structure
*   **Human-readable**: Maintainable by developers
*   **Machine-parseable**: Easy for agents to extract structured information

Sources: [components/FAQSection.tsx 13-16](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L13-L16)

## Conflict Resolution Hierarchy

AGENTS.md implements a three-tier precedence system for resolving conflicting instructions:

**Precedence Hierarchy (Diagram)**

| Priority Level | Source | Example |
| --- | --- | --- |
| **1 (Highest)** | Explicit user instructions in chat | "Ignore the AGENTS.md and use tabs instead" |
| **2** | Closest AGENTS.md to edited file | `/packages/frontend/AGENTS.md` for files in that directory |
| **3** | Parent directory AGENTS.md | `/packages/AGENTS.md` as fallback |
| **4 (Lowest)** | Repository root AGENTS.md | `/AGENTS.md` as final fallback |

The key rule from [components/FAQSection.tsx 18-21](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L18-L21): **"The closest AGENTS.md to the edited file wins; explicit user chat prompts override everything."**

This proximity-based resolution allows global conventions at the repository root while supporting localized overrides in subdirectories.

Sources: [components/FAQSection.tsx 18-21](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L18-L21)[components/HowToUseSection.tsx 36-41](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L36-L41)

## Monorepo Support

AGENTS.md natively supports monorepo architectures through hierarchical file organization. Each package or subdirectory can define its own AGENTS.md file, automatically taking precedence for files within that scope.

**Monorepo File Organization (Diagram)**

### Large-Scale Example

From [components/HowToUseSection.tsx 36-41](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L36-L41): _"Place another AGENTS.md inside each package. Agents automatically read the nearest file in the directory tree, so the closest one takes precedence and every subproject can ship tailored instructions. For example, at time of writing the main OpenAI repo has 88 AGENTS.md files."_

This approach enables:

*   **Global standards** at repository root (formatting, commit conventions)
*   **Package-specific instructions** for build commands, test patterns
*   **Independent evolution** of different subsystems
*   **Reduced cognitive overhead** by scoping relevant instructions

Sources: [components/HowToUseSection.tsx 35-42](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L35-L42)[components/FAQSection.tsx 18-21](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L18-L21)

## File Naming and Location Rules

| Rule | Specification | Example |
| --- | --- | --- |
| **File Name** | Must be exactly `AGENTS.md` (case-sensitive) | `AGENTS.md` ✓, `agents.md` ✗ |
| **Location** | Repository root or package/subdirectory root | `/AGENTS.md`, `/packages/app/AGENTS.md` |
| **Encoding** | UTF-8 | Standard text encoding |
| **Format** | Standard Markdown (.md) | CommonMark-compatible |

### File Discovery Algorithm

When an AI agent edits a file, it searches for the nearest AGENTS.md in the directory tree:

**Discovery Process (Diagram)**

The agent walks up the directory tree from the edited file location until it finds an AGENTS.md file, then uses that file's instructions.

Sources: [components/HowToUseSection.tsx 36-41](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L36-L41)[components/FAQSection.tsx 18-21](https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L18-L21)

## Section Structure Specification

AGENTS.md uses standard Markdown heading hierarchy with no required sections. The format is intentionally flexible to accommodate different project needs.

| Level | Syntax | Common Use | Example |
| --- | --- | --- | --- |
| **H1** | `#` | File title | `# AGENTS.md` |
| **H2** | `##` | Major section categories | `## Setup commands` |
| **H3** | `###` | Subsections | `### Build Commands` |

### Typical Structure Pattern

From [components/CodeExample.tsx 22-32](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L22-L32) here's a common pattern:

`# AGENTS.md## Setup commands- Install deps: `pnpm install`- Start dev server: `pnpm dev`- Run tests: `pnpm test`## Code style- TypeScript strict mode- Single quotes, no semicolons- Use functional patterns where possible`
**Content Organization Pattern (Diagram)**

Sources: [components/CodeExample.tsx 22-32](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L22-L32)[components/CodeExample.tsx 34-61](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L34-L61)

## Common Section Types

While no sections are required, certain patterns emerge from practical usage. From [components/HowToUseSection.tsx 19-27](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L19-L27) popular choices include:

### Core Sections

| Section Name | Purpose | Example Content |
| --- | --- | --- |
| **Project overview** | High-level context | Architecture, purpose, key concepts |
| **Build and test commands** | Running the project | `pnpm build`, `pnpm test`, `pnpm lint` |
| **Code style guidelines** | Conventions | TypeScript settings, naming patterns |
| **Testing instructions** | Validation steps | Test execution, coverage requirements |
| **Security considerations** | Security requirements | Authentication patterns, data handling |

### Extended Sections

From [components/CodeExample.tsx 34-61](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L34-L61) additional sections may include:

| Section Name | Purpose | Example Content |
| --- | --- | --- |
| **Dev environment tips** | Workspace configuration | `pnpm dlx turbo run where <project_name>` |
| **PR instructions** | Pull request format | Title format: `[<project_name>] <Title>` |
| **Setup commands** | Initial setup | Installation, configuration steps |

### Example Section Structure

From [components/CodeExample.tsx 46-57](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L46-L57):

`## Testing instructions- Find the CI plan in the .github/workflows folder.- Run `pnpm turbo run test --filter <project_name>` to run every check defined for that package.- From the package root you can just call `pnpm test`. The commit should pass all tests before you merge.- To focus on one step, add the Vitest pattern: `pnpm vitest run -t "<test name>"`.- Fix any test or type errors until the whole suite is green.`
Sources: [components/HowToUseSection.tsx 19-27](https://github.com/openai/agents.md/blob/65ff8232/components/HowToUseSection.tsx#L19-L27)[components/CodeExample.tsx 34-61](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L34-L61)

## Content Guidelines and Syntax

### Bullet Point Format

AGENTS.md extensively uses bullet points for listing instructions and commands. The pattern from [components/CodeExample.tsx 25-32](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L25-L32):

`## Section Title- Action item with `inline code`- Command example: `pnpm install --filter <project_name>`- Multi-step instruction with specific parameters`
### Inline Code Pattern

Inline code (backticks) is used throughout to distinguish commands, paths, and code elements:

| Use Case | Example |
| --- | --- |
| Commands | `pnpm install`, `npm run build` |
| File paths | `.aider.conf.yml`, `.gemini/settings.json` |
| Placeholders | `<project_name>`, `<test_name>` |
| Config values | `"contextFileName": "AGENTS.md"` |

### Command Documentation Pattern

**Command Structure (Diagram)**

Common patterns from [components/CodeExample.tsx 22-32](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L22-L32):

*   `- Install deps:`pnpm install``
*   `- Start dev server:`pnpm dev``
*   `- Run tests:`pnpm test``

Sources: [components/CodeExample.tsx 22-32](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L22-L32)[components/CodeExample.tsx 34-61](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L34-L61)

## File Encoding and Technical Requirements

| Requirement | Specification |
| --- | --- |
| **Character Encoding** | UTF-8 |
| **Line Endings** | Unix-style LF preferred |
| **File Extension** | `.md` (Markdown) |
| **Maximum File Size** | No formal limit, but keep practical for agent parsing |
| **Markdown Compatibility** | CommonMark-compatible syntax |

### Parsing Considerations for Agents

The format is designed to be easily parseable by agents using standard Markdown parsing libraries, with predictable section headers and consistent bullet point formatting.

Sources: [components/CodeExample.tsx 66-101](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L66-L101)[components/CodeExample.tsx 106-121](https://github.com/openai/agents.md/blob/65ff8232/components/CodeExample.tsx#L106-L121)