---
title: "Overview"
type: source
created: "2026-07-29T15:15:35.856947"
source: "https://deepwiki.com/super-linter/super-linter"
word_count: 1199
tags: [research-source, web]
anchor_id: "db41247e8"
---
Relevant source files
*   [.github/release-please/.release-please-manifest.json](https://github.com/super-linter/super-linter/blob/ada6bf3e/.github/release-please/.release-please-manifest.json)
*   [.github/release-please/release-please-config.json](https://github.com/super-linter/super-linter/blob/ada6bf3e/.github/release-please/release-please-config.json)
*   [CHANGELOG.md](https://github.com/super-linter/super-linter/blob/ada6bf3e/CHANGELOG.md?plain=1)
*   [Dockerfile](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile)
*   [README.md](https://github.com/super-linter/super-linter/blob/ada6bf3e/README.md?plain=1)
*   [action.yml](https://github.com/super-linter/super-linter/blob/ada6bf3e/action.yml)
*   [dependencies/package-lock.json](https://github.com/super-linter/super-linter/blob/ada6bf3e/dependencies/package-lock.json)
*   [dependencies/package.json](https://github.com/super-linter/super-linter/blob/ada6bf3e/dependencies/package.json)
*   [docs/release-process.md](https://github.com/super-linter/super-linter/blob/ada6bf3e/docs/release-process.md?plain=1)
*   [docs/upgrade-guide.md](https://github.com/super-linter/super-linter/blob/ada6bf3e/docs/upgrade-guide.md?plain=1)
*   [lib/functions/buildFileList.sh](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/buildFileList.sh)
*   [lib/linter.sh](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh)
*   [slim/action.yml](https://github.com/super-linter/super-linter/blob/ada6bf3e/slim/action.yml)
*   [test/inspec/super-linter/controls/super_linter.rb](https://github.com/super-linter/super-linter/blob/ada6bf3e/test/inspec/super-linter/controls/super_linter.rb)
*   [version.txt](https://github.com/super-linter/super-linter/blob/ada6bf3e/version.txt)

## Purpose and Scope

This document provides an introduction to Super-Linter, explaining what it is, how it works, and how its major components fit together. Super-Linter is a containerized tool that runs 40+ code linters and formatters across multiple programming languages as either a GitHub Action or standalone Docker container.

For details on specific linters and language support, see [Supported Languages and Linters](https://deepwiki.com/super-linter/super-linter/3-supported-languages-and-linters). For information on running Super-Linter in different environments, see [Running Super-Linter](https://deepwiki.com/super-linter/super-linter/4-running-super-linter). To understand the development workflow, see [Development Guide](https://deepwiki.com/super-linter/super-linter/5-development-guide).

**Sources:**[README.md 1-51](https://github.com/super-linter/super-linter/blob/ada6bf3e/README.md?plain=1#L1-L51)[lib/linter.sh 1-11](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L1-L11)

## What is Super-Linter?

Super-Linter is a ready-to-run collection of linters and code analyzers packaged as a Docker container. It validates source code across multiple programming languages and reports issues as console output and GitHub Actions status checks. The tool can also automatically fix certain linting and formatting issues when run in fix mode.

Key characteristics:

| Aspect | Description |
| --- | --- |
| **Distribution** | Docker container images published to GitHub Container Registry |
| **Execution Modes** | GitHub Actions workflow, local Docker container, or GitLab CI |
| **Image Variants** | `standard` (all linters) and `slim` (reduced set, excludes .NET, Rust, PowerShell) |
| **Entry Point** | [lib/linter.sh 1](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L1-L1) orchestrates all linting operations |
| **Parallelization** | Uses GNU Parallel to run linters concurrently across files |

**Sources:**[README.md 1-51](https://github.com/super-linter/super-linter/blob/ada6bf3e/README.md?plain=1#L1-L51)[Dockerfile 1-618](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L1-L618)[lib/linter.sh 1-50](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L1-L50)

## Core Concepts

### Validation vs. Fixing

Super-Linter operates in two primary modes:

*   **Validation Mode** (default): Linters check code and report errors without modifying files
*   **Fix Mode**: Enabled via `FIX_*` environment variables, automatically corrects issues where supported

Mode selection is controlled by environment variables prefixed with `VALIDATE_*` (for validation) or `FIX_*` (for fixing). The variable `FIX_MODE_ENABLED` in [lib/linter.sh 189](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L189-L189) tracks whether any fix mode is active.

**Sources:**[lib/linter.sh 189](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L189-L189)[README.md 1-51](https://github.com/super-linter/super-linter/blob/ada6bf3e/README.md?plain=1#L1-L51)

### File Detection Strategies

Super-Linter supports two approaches for determining which files to lint:

| Strategy | Trigger | Implementation |
| --- | --- | --- |
| **Git Diff** | `VALIDATE_ALL_CODEBASE=false` | Uses `git diff-tree` or `git ls-tree` to find changed files |
| **Find Algorithm** | `USE_FIND_ALGORITHM=true` | Uses filesystem `find` command to scan all files |
| **Full Codebase** | `VALIDATE_ALL_CODEBASE=true` | Lints entire repository using Git tree walk |

The file detection logic resides in [lib/functions/buildFileList.sh 48-238](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/buildFileList.sh#L48-L238)

**Sources:**[lib/functions/buildFileList.sh 48-238](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/buildFileList.sh#L48-L238)[lib/linter.sh 136-142](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L136-L142)

### Language-Specific File Arrays

After file detection, the `BuildFileArrays` function categorizes files by type into language-specific arrays stored in `${FILE_ARRAYS_DIRECTORY_PATH}/file-array-<LANGUAGE>`. Each language's array is then processed by the worker system.

**Sources:**[lib/functions/buildFileList.sh 240-800](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/buildFileList.sh#L240-L800)

## System Architecture

### Container Runtime Architecture

This diagram shows the primary execution flow from container entry point through orchestration to linter execution and output generation. The orchestrator loads configuration from multiple sources, delegates file detection to `buildFileList.sh`, and coordinates workers that execute linters in parallel.

**Sources:**[lib/linter.sh 1-638](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L1-L638)[lib/functions/buildFileList.sh 1-238](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/buildFileList.sh#L1-L238)[lib/functions/worker.sh 1-200](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/worker.sh#L1-L200)[Dockerfile 489](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L489-L489)

### Multi-Stage Docker Build

The Dockerfile uses multi-stage builds to isolate dependency installation for each language ecosystem. Builder stages install language-specific packages (npm, pip, bundler, composer) and then copy only the necessary artifacts into the final image. This approach minimizes image size and build cache invalidation.

**Sources:**[Dockerfile 1-618](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L1-L618)[Dockerfile 35-149](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L35-L149)[Dockerfile 150-540](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L150-L540)

## Execution Flow

### Initialization and File Discovery

The initialization phase loads all configuration, determines the Git context (local vs GitHub Actions), and builds categorized lists of files to lint. The `GetGitHubVars()` function at [lib/linter.sh 252-401](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L252-L401) handles environment differences between local and CI execution.

**Sources:**[lib/linter.sh 228-401](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L228-L401)[lib/functions/buildFileList.sh 13-238](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/buildFileList.sh#L13-L238)

### Linter Execution and Result Aggregation

The worker system at [lib/functions/worker.sh](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/worker.sh) executes linters for each language in parallel using GNU Parallel. Exit codes are aggregated and stored in `ERROR_COUNTER` files, which the orchestrator reads during the `Footer()` phase to determine overall success/failure.

**Sources:**[lib/functions/worker.sh 1-200](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/worker.sh#L1-L200)[lib/linter.sh 452-559](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L452-L559)[lib/functions/linterCommands.sh 1-100](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/linterCommands.sh#L1-L100)

## Image Variants

Super-Linter provides two container image variants:

### Standard Image

The `standard` variant includes all 40+ linters and is built from the `base_image` stage with additional components:

```
FROM base_image AS standard

Includes:
- Rust linters (rust-clippy, rustfmt)
- .NET SDK and formatters (dotnet format)
- PowerShell and PSScriptAnalyzer
- Azure ARM Template Toolkit (arm-ttk)
```

Built at [Dockerfile 541-617](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L541-L617) and tagged as `ghcr.io/super-linter/super-linter:latest` and versioned tags.

### Slim Image

The `slim` variant excludes resource-intensive tools to reduce image size:

```
FROM base_image AS slim

Excludes:
- Rust toolchain (RUST_2015, RUST_2018, RUST_2021, RUST_CLIPPY)
- .NET SDK (CSHARP, DOTNET_SLN_FORMAT_*)
- PowerShell (POWERSHELL)
- ARM Template Toolkit (ARM)
```

The `UpdateLoopsForImage()` function at [lib/linter.sh 561-593](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L561-L593) removes excluded linters from `LANGUAGE_ARRAY` when running in slim mode. Built at [Dockerfile 500-537](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L500-L537) and tagged as `ghcr.io/super-linter/super-linter:slim-latest`.

**Sources:**[Dockerfile 500-617](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L500-L617)[lib/linter.sh 561-593](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L561-L593)[test/inspec/super-linter/controls/super_linter.rb 84-98](https://github.com/super-linter/super-linter/blob/ada6bf3e/test/inspec/super-linter/controls/super_linter.rb#L84-L98)

## Integration Points

### GitHub Actions Integration

Super-Linter integrates with GitHub Actions through two action definition files:

| File | Purpose | Image Reference |
| --- | --- | --- |
| [action.yml 1-13](https://github.com/super-linter/super-linter/blob/ada6bf3e/action.yml#L1-L13) | Standard variant | `docker://ghcr.io/super-linter/super-linter:v8.2.1` |
| [slim/action.yml 1-13](https://github.com/super-linter/super-linter/blob/ada6bf3e/slim/action.yml#L1-L13) | Slim variant | `docker://ghcr.io/super-linter/super-linter:slim-v8.2.1` |

Users reference these in workflows as `uses: super-linter/super-linter@v8.2.1` or `uses: super-linter/super-linter/slim@v8.2.1`.

The orchestrator detects GitHub Actions context through `RUN_LOCAL` at [lib/linter.sh 45-59](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L45-L59) and enables GitHub-specific features:

*   `ENABLE_GITHUB_ACTIONS_GROUP_TITLE`: Log grouping in Actions UI
*   `ENABLE_GITHUB_ACTIONS_STEP_SUMMARY`: Write markdown summary to `$GITHUB_STEP_SUMMARY`
*   `MULTI_STATUS`: Post per-linter status checks via GitHub API

**Sources:**[action.yml 1-13](https://github.com/super-linter/super-linter/blob/ada6bf3e/action.yml#L1-L13)[slim/action.yml 1-13](https://github.com/super-linter/super-linter/blob/ada6bf3e/slim/action.yml#L1-L13)[lib/linter.sh 45-77](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L45-L77)

### GitHub API Status Reporting

When `MULTI_STATUS=true`, the `CallStatusAPI()` function at [lib/linter.sh 403-450](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L403-L450) posts commit status checks for each linter to `${GITHUB_STATUS_URL}`:

`POST ${GITHUB_API_URL}/repos/${GITHUB_REPOSITORY}/statuses/${GITHUB_SHA}Authorization: Bearer ${GITHUB_TOKEN}{  "state": "success|error",  "target_url": "${GITHUB_STATUS_TARGET_URL}",  "description": "...",  "context": "--> Linted: ${LANGUAGE}"}`
This creates individual status checks visible on pull requests, allowing users to see which specific linters passed or failed.

**Sources:**[lib/linter.sh 393-450](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L393-L450)

### Container Runtime Execution

For standalone Docker usage, users execute:

`docker run -e VALIDATE_ALL_CODEBASE=true \  -e RUN_LOCAL=true \  -v /path/to/code:/tmp/lint \  ghcr.io/super-linter/super-linter:latest`
The container entry point is defined at [Dockerfile 489](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L489-L489) as `/action/lib/linter.sh`, which immediately begins orchestration. The `RUN_LOCAL=true` environment variable triggers local execution mode, disabling GitHub-specific integrations.

**Sources:**[Dockerfile 489](https://github.com/super-linter/super-linter/blob/ada6bf3e/Dockerfile#L489-L489)[lib/linter.sh 45-59](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L45-L59)[README.md 1-51](https://github.com/super-linter/super-linter/blob/ada6bf3e/README.md?plain=1#L1-L51)

## Configuration System

### Environment Variable Precedence

Super-Linter's behavior is controlled entirely through environment variables following these patterns:

| Pattern | Purpose | Example |
| --- | --- | --- |
| `VALIDATE_<LANGUAGE>` | Enable linting for a language | `VALIDATE_PYTHON=true` |
| `FIX_<LANGUAGE>` | Enable auto-fixing for a language | `FIX_PYTHON=true` |
| `<LANGUAGE>_<LINTER>_CONFIG_FILE` | Custom config file path | `PYTHON_PYLINT_CONFIG_FILE=.pylintrc` |
| `FILTER_REGEX_INCLUDE` | Include files matching pattern | `FILTER_REGEX_INCLUDE=.*\.py$` |
| `FILTER_REGEX_EXCLUDE` | Exclude files matching pattern | `FILTER_REGEX_EXCLUDE=.*test.*` |

Configuration validation occurs at [lib/linter.sh 191](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L191-L191) via `ValidateBooleanConfigurationVariables()`.

### Linter Configuration Files

Linter-specific configuration files are loaded from two sources:

1.   **User Repository**: `${GITHUB_WORKSPACE}/<config-file>`
2.   **Default Templates**: `/action/lib/.automation/<config-file>`

The resolution logic is in [lib/globals/linterRules.sh](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/globals/linterRules.sh) and [lib/functions/linterRules.sh](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/linterRules.sh) with paths stored in variables like `PYTHON_PYLINT_LINTER_RULES`, `JAVASCRIPT_ES_LINTER_RULES`, etc.

**Sources:**[lib/linter.sh 191-227](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/linter.sh#L191-L227)[lib/globals/linterRules.sh 1-50](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/globals/linterRules.sh#L1-L50)[lib/functions/linterRules.sh 1-100](https://github.com/super-linter/super-linter/blob/ada6bf3e/lib/functions/linterRules.sh#L1-L100)

## Release and Versioning

Super-Linter uses automated semantic versioning via release-please:

*   Version manifest: [.github/release-please/.release-please-manifest.json 1-3](https://github.com/super-linter/super-linter/blob/ada6bf3e/.github/release-please/.release-please-manifest.json#L1-L3) (current: `8.2.1`)
*   Release configuration: [.github/release-please/release-please-config.json 1-41](https://github.com/super-linter/super-linter/blob/ada6bf3e/.github/release-please/release-please-config.json#L1-L41)
*   Changelog: [CHANGELOG.md 1-50](https://github.com/super-linter/super-linter/blob/ada6bf3e/CHANGELOG.md?plain=1#L1-L50)
*   Version file: [version.txt 1](https://github.com/super-linter/super-linter/blob/ada6bf3e/version.txt#L1-L1)

When pull requests are merged to the main branch, release-please automatically:

1.   Updates version numbers in `action.yml`, `slim/action.yml`, and `README.md`
2.   Generates changelog entries from conventional commit messages
3.   Creates a GitHub release with tagged container images

For detailed release process, see [Release and Versioning](https://deepwiki.com/super-linter/super-linter/6.3-release-and-versioning).

**Sources:**[.github/release-please/.release-please-manifest.json 1-3](https://github.com/super-linter/super-linter/blob/ada6bf3e/.github/release-please/.release-please-manifest.json#L1-L3)[.github/release-please/release-please-config.json 1-41](https://github.com/super-linter/super-linter/blob/ada6bf3e/.github/release-please/release-please-config.json#L1-L41)[docs/release-process.md 1-42](https://github.com/super-linter/super-linter/blob/ada6bf3e/docs/release-process.md?plain=1#L1-L42)