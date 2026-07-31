---
title: "AGENTS.md Format Documentation | openai/agents.md | DeepWiki"
type: source
created: "2026-07-30T06:30:38.491419"
source: "https://deepwiki.com/openai/agents.md/5-agents.md-format-documentation"
word_count: 1545
tags: [research-source, web]
anchor_id: "d64774e55"
---
AGENTS.md Format Documentation | openai/agents.md | DeepWiki
Loading...
Index your code with Devin
DeepWiki
DeepWiki
openai/agents.md
Index your code with
Devin
Edit Wiki
Share
Loading...
Last indexed:
26 October 2025
(
65ff82
)
Overview
Application Architecture
Next.js Application Entry Point
Build System and Dependencies
Global Styling and Theming
Component Library
Hero and Layout Components
CompatibilitySection Deep Dive
Content Section Components
Code Display Components
Visual Assets and Theme System
Logo Asset Architecture
Theme-Aware Asset Pattern
Complete Logo Catalog
AGENTS.md Format Documentation
Format Overview and Specification
Tool Integration and Configuration
Usage Examples and Best Practices
Frequently Asked Questions
Development Guide
Getting Started
Agent Development Workflow
Project Configuration Files
Menu
AGENTS.md Format Documentation
Relevant source files
components/FAQSection.tsx
components/HowToUseSection.tsx
This document provides comprehensive documentation of the AGENTS.md format - an open standard for providing instructions to AI coding agents. This page covers the format specification, structure, conflict resolution rules, tool integration methods, and best practices.
For information about the Next.js website that documents this format (the agents.md domain), see
Application Architecture
. For examples of AGENTS.md content and usage patterns, see
Usage Examples and Best Practices
.
Format Purpose and Design Philosophy
The AGENTS.md format serves as a "README for AI agents" - a standardized way to provide context, conventions, and instructions to automated coding assistants working on a codebase. The format is intentionally minimal: it is simply a Markdown file with no required structure or fields, allowing projects to document whatever information is most relevant for their context.
Key Design Principles:
Principle
Implementation
No Required Structure
Standard Markdown; use any headings or organization
Proximity-Based Resolution
Closest AGENTS.md to edited file takes precedence
User Override Priority
Explicit chat prompts always override file content
Monorepo Friendly
Nested files allow subproject-specific instructions
Living Documentation
Designed to evolve with the project
The format is consumed by 20,000+ open source projects and supported by major AI coding agents including Aider, Gemini CLI, Cursor, VS Code extensions, and others.
Sources:
components/FAQSection.tsx
13-16
components/HowToUseSection.tsx
7-33
Format Specification
File Naming and Location
The canonical filename is
AGENTS.md
(plural, uppercase). The file should be placed at the repository root for project-wide instructions:
repository-root/
├── AGENTS.md          # Primary instructions file
├── src/
├── tests/
└── package.json
For monorepos or large projects, additional
AGENTS.md
files can be placed in subdirectories to provide localized instructions for specific subprojects or modules.
Sources:
components/HowToUseSection.tsx
7-13
Content Structure
AGENTS.md files use standard Markdown syntax with no required fields or sections. Common content categories include:
Section Type
Purpose
Example Headings
Project Context
Overview and architecture
# Overview
,
# Architecture
Build Instructions
Commands to build and run
# Build Commands
,
# Development Setup
Testing
Test execution and validation
# Testing
,
# Running Tests
Code Style
Conventions and guidelines
# Code Style
,
# Formatting Rules
Security
Security considerations
# Security
,
# Authentication Flow
Workflow
Git, PR, and commit conventions
# Pull Request Guidelines
,
# Commit Messages
The format imposes no constraints on heading names, nesting levels, or section order. Projects define their own structure based on what information is most valuable for agents working on their codebase.
Sources:
components/HowToUseSection.tsx
17-26
components/HowToUseSection.tsx
30-33
Conflict Resolution and Precedence Hierarchy
Precedence Rules
The AGENTS.md format implements a three-tier conflict resolution hierarchy to handle cases where multiple instruction sources may provide conflicting guidance:
Diagram: AGENTS.md Conflict Resolution Hierarchy
Sources:
components/FAQSection.tsx
18-21
Proximity-Based Resolution
When an agent edits a file, it reads AGENTS.md files by traversing up the directory tree from the edited file's location. The first AGENTS.md file encountered takes precedence:
Diagram: Directory Traversal for AGENTS.md Discovery
This proximity-based approach allows monorepos to define global conventions at the root while providing specialized instructions for individual packages or modules.
Sources:
components/FAQSection.tsx
18-21
components/HowToUseSection.tsx
35-40
User Prompt Override
Explicit instructions provided by the user in chat prompts always take precedence over any AGENTS.md content. This allows developers to provide one-off guidance without modifying files.
Sources:
components/FAQSection.tsx
18-21
Monorepo Support
Nested File Architecture
The AGENTS.md format natively supports monorepo structures through nested files. Each subdirectory can contain its own AGENTS.md file with subproject-specific instructions:
Diagram: Monorepo AGENTS.md File Hierarchy
This hierarchical structure enables:
Global Conventions
: Root-level AGENTS.md defines repository-wide standards
Package-Specific Instructions
: Each package provides its own build/test/style guidance
Module-Specific Details
: Deeply nested modules can override parent instructions
Real-World Scale Example
: The OpenAI main repository contains 88 AGENTS.md files at time of writing, demonstrating the format's ability to scale to large monorepo structures.
Sources:
components/HowToUseSection.tsx
35-40
Tool Integration and Configuration
Supported Tools
The AGENTS.md format is supported by multiple AI coding agents through tool-specific configuration. Each tool requires configuration to read AGENTS.md files:
Diagram: Tool Integration Architecture
Sources:
components/FAQSection.tsx
50-86
Aider Configuration
Aider reads AGENTS.md files when configured via
.aider.conf.yml
:
Place this configuration file at the repository root. Aider will automatically load and parse the AGENTS.md content when starting a coding session.
Configuration File:
.aider.conf.yml
(repository root)
Syntax:
YAML
Key:
read
Value:
AGENTS.md
(or path to alternative file)
Sources:
components/FAQSection.tsx
50-66
Gemini CLI Configuration
Gemini CLI uses a JSON configuration file in the
.gemini
directory:
Configuration File:
.gemini/settings.json
Syntax:
JSON
Key:
contextFileName
Value:
"AGENTS.md"
(or alternative filename)
Sources:
components/FAQSection.tsx
68-86
Generic Integration Pattern
For agents without explicit AGENTS.md support, the file can be manually included in context through:
Tool-specific "read file" commands
Custom initialization scripts
IDE extension configurations
Automatic Command Execution
Agents can automatically execute commands found in AGENTS.md files, particularly testing and validation commands. When an agent completes a code change, it will:
Parse AGENTS.md for test commands
Execute relevant programmatic checks
Analyze test failures
Attempt to fix failures before considering the task complete
This automation enables agents to validate their changes without explicit user instruction for each testing cycle.
Example Testing Section:
Run specific test files:
**Sources:** <FileRef file-url="https://github.com/openai/agents.md/blob/65ff8232/components/FAQSection.tsx#L23-L26" min=23 max=26 file-path="components/FAQSection.tsx">Hii</FileRef>

---

## Migration and Backward Compatibility

### Migrating from Existing Formats

Projects using alternative naming conventions (e.g., `AGENT.md`, `AI_CONTEXT.md`) can migrate while maintaining backward compatibility:

```bash
mv AGENT.md AGENTS.md && ln -s AGENTS.md AGENT.md
This approach:
Renames the file to the standard
AGENTS.md
format
Creates a symbolic link with the old name
Ensures tools expecting the old filename continue to work
Gradually transitions the ecosystem to the standard format
Sources:
components/FAQSection.tsx
33-47
Best Practices
Content Guidelines
Practice
Rationale
Include Build Commands
Agents need to know how to compile/run the project
Document Testing
Enable automated validation of agent changes
Specify Code Style
Maintain consistency without manual review
List Security Considerations
Prevent agents from introducing vulnerabilities
Add PR Guidelines
Help agents format commits and pull requests correctly
Sources:
components/HowToUseSection.tsx
17-33
Maintaining Living Documentation
AGENTS.md should evolve with the project:
Update During Refactors
: When architecture changes, update AGENTS.md
Add New Sections
: As new patterns emerge, document them
Remove Obsolete Content
: Delete outdated instructions to prevent confusion
Version Control
: Commit AGENTS.md changes with related code changes
AGENTS.md is not a one-time setup - it should be maintained as actively as README.md or other developer documentation.
Sources:
components/FAQSection.tsx
28-30
Scaffolding New Files
Many AI coding agents can generate initial AGENTS.md files when asked. Example prompt:
"Create an AGENTS.md file for this project with sections for build commands, testing, and code style."
Agents familiar with the repository can scaffold appropriate content automatically.
Sources:
components/HowToUseSection.tsx
10-13
Frequently Asked Questions
Are there required fields in AGENTS.md?
No. AGENTS.md uses standard Markdown with no required structure. Projects define their own sections and headings based on what information is most valuable for agents working on the codebase.
Sources:
components/FAQSection.tsx
13-16
What if instructions conflict between files?
The closest AGENTS.md to the edited file wins. Explicit user chat prompts override all file content. This proximity-based resolution ensures agents receive the most specific and relevant guidance for the code they're modifying.
Sources:
components/FAQSection.tsx
18-21
Will agents automatically run testing commands?
Yes, if testing commands are listed in AGENTS.md. Agents will attempt to execute relevant programmatic checks and fix failures before finishing a task. This enables automated validation without requiring users to manually instruct the agent to run tests after every change.
Sources:
components/FAQSection.tsx
23-26
Can AGENTS.md be updated later?
Absolutely. AGENTS.md is designed as living documentation that evolves with the project. Update it whenever project structure, conventions, or requirements change.
Sources:
components/FAQSection.tsx
28-30
How should monorepos use AGENTS.md?
Place nested AGENTS.md files in subdirectories for subproject-specific instructions. Agents automatically read the nearest file in the directory tree, allowing each package to ship tailored instructions while maintaining global conventions at the root.
Sources:
components/HowToUseSection.tsx
35-40
Related Documentation
For the Next.js website architecture, see
Application Architecture
For specific tool configuration details, see
Tool Integration and Configuration
For practical AGENTS.md examples, see
Usage Examples and Best Practices
For detailed FAQ content, see
Frequently Asked Questions
Dismiss
Refresh this wiki
Enter email to refresh
On this page
AGENTS.md Format Documentation
Format Purpose and Design Philosophy
Format Specification
File Naming and Location
Content Structure
Conflict Resolution and Precedence Hierarchy
Precedence Rules
Proximity-Based Resolution
User Prompt Override
Monorepo Support
Nested File Architecture
Tool Integration and Configuration
Supported Tools
Aider Configuration
Gemini CLI Configuration
Generic Integration Pattern
Automatic Command Execution
Best Practices
Content Guidelines
Maintaining Living Documentation
Scaffolding New Files
Frequently Asked Questions
Are there required fields in AGENTS.md?
What if instructions conflict between files?
Will agents automatically run testing commands?
Can AGENTS.md be updated later?
How should monorepos use AGENTS.md?
Related Documentation