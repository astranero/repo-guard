---
title: "GitHub - KirikaeLabs/UCHIKOMI: High-performance code risk telemetry engine for structural hotspot analysis. Correlates AST-based complexity metrics with Git churn signals to identify volatile, high-risk code regions."
type: source
created: "2026-07-29T17:10:07.837019"
source: "https://github.com/KirikaeLabs/UCHIKOMI"
word_count: 1139
tags: [research-source, web]
anchor_id: "dc1f6f6a8"
---
[![Image 1: Uchikomi](https://github.com/KirikaeLabs/UCHIKOMI/raw/master/UCHIKOMI.png)](https://github.com/KirikaeLabs/UCHIKOMI/blob/master/UCHIKOMI.png)

Uchikomi is a high-performance, deterministic telemetry engine written in Rust. It serves as the **ground truth** for autonomous AI refactoring agents by correlating Abstract Syntax Tree (AST) complexity with historical change patterns (Git).

Unlike traditional human-centric linters, Uchikomi produces structured, normalized, machine-first JSON designed to drive iterative automation loops, allowing agents to prioritize, execute, and validate code improvements.

* * *

## Scope

[](https://github.com/KirikaeLabs/UCHIKOMI#scope)
Uchikomi processes codebases to generate function-level telemetry, featuring:

*   **Multi-Language AST Analysis:** Extensible parsing for Rust, TypeScript/JavaScript, and C via `tree-sitter`.
*   **Historical Churn:** Line-level attribution, volatility tracking, and bug-fix density via `libgit2`.
*   **Global Normalization & Outlier Protection:** Metrics scaled [0.0, 1.0] with logarithmic scaling and cap thresholds to handle "God Functions".
*   **Risk Scoring:** Multi-factored risk assessment amplified by non-recursive nesting depth and fan-in multipliers.
*   **Telemetry Convergence:** Fast feedback loops verified by stable function body hashing.

* * *

## Installation

[](https://github.com/KirikaeLabs/UCHIKOMI#installation)
### From crates.io

[](https://github.com/KirikaeLabs/UCHIKOMI#from-cratesio)

cargo install uchikomi

### From source

[](https://github.com/KirikaeLabs/UCHIKOMI#from-source)
Build the optimized binary from the workspace root:

cargo build --release

The binary will be available at `./target/release/uchikomi`.

* * *

## Usage

[](https://github.com/KirikaeLabs/UCHIKOMI#usage)

uchikomi [PATH] --sort risk --limit 100 > report.json

*   `PATH`: Root of the Git repository to analyze (defaults to `.`).
*   `--sort`: `file`, `risk`, `churn_score`, `cognitive`, `cyclomatic`, or `loc`.
*   `--limit`: Optional maximum number of functions in the report.

* * *

## Core Architecture & Module Breakdown

[](https://github.com/KirikaeLabs/UCHIKOMI#core-architecture--module-breakdown)
### 1. Static Analysis Layer: AST Engine (`ast/`)

[](https://github.com/KirikaeLabs/UCHIKOMI#1-static-analysis-layer-ast-engine-ast)
Uchikomi employs a stack-based, non-recursive tree traversal engine (`ComplexityEngine`) that manages an isolated `function_stack` to decouple metrics of nested functions from their parents.

#### Language Targets & Complexity Rules

[](https://github.com/KirikaeLabs/UCHIKOMI#language-targets--complexity-rules)
*   **Rust (`rust.rs`)**: Targets `function_item` and `method_declaration`. Evaluates complexity via `if_expression`, `if_let_expression`, `match_expression`, `for_expression`, `while_expression`, `loop_expression`, `match_arm`, `match_pattern`, and the `?` operator.
*   **TypeScript / JavaScript (`typescript.rs`)**: Targets `function_declaration`, `arrow_function`, and `method_definition`. Evaluates complexity via `if`, `for`, `while`, `do`, `case`, `catch`, `&&`, `||`, and `?`. Implements name-resolution heuristics for anonymous functions assigned to variables.
*   **C (`c.rs`)**: Targets `function_definition` and evaluates standard C control flow structures.

#### Body Quality Indicators

[](https://github.com/KirikaeLabs/UCHIKOMI#body-quality-indicators)
*   **`body_hash`**: A stable, 128-bit `XXHash3` execution hash of the exact function body. Used by autonomous reviewers to verify state transformation post-refactor.
*   **Executable Statements**: Accurate statement counting (returns, declarations, expressions, assignments, calls, and control flow). Detects _Hollow Functions_ (`none`, `empty`, or `comment_only`).
*   **Documentation & Identifiers**: Analyzes leading RustDoc/JSDoc structures to score `documentation_quality` (`missing`, `sparse`, or `adequate`), and computes average identifier lengths (`identifier_verbosity`).

### 2. Historical Analysis Layer: Git Analyzer (`git/`)

[](https://github.com/KirikaeLabs/UCHIKOMI#2-historical-analysis-layer-git-analyzer-git)
Leverages `libgit2` for high-fidelity repository mining with precise line-to-AST mapping via `DiffHunk` validation.

*   **Incremental Traversal:** Uses local cached OIDs inside `.uchikomi/cache.bin` to process only new commits since the last analysis run.
*   **Merge and Rename Tracking:** Compares merge commits against all parents to preserve attribution. Historical metrics are explicitly propagated across file renames.
*   **Refined Churn Formula:**

$$\mathrm{churn_score} = (\mathrm{modifications} + (\mathrm{bug_fixes} \times 2)) \times \log_{10}(\mathrm{authors} + 1)$$

*   **Velocity Metrics:** Tracks code acceleration by comparing the 7-day modification rate against the 90-day baseline, classifying files into `accelerating` (ratio > 1.25), `cooling` (ratio < 0.75), or `stable`.

### 3. Persistence Layer (`cache.rs`)

[](https://github.com/KirikaeLabs/UCHIKOMI#3-persistence-layer-cachers)
Ensures rapid feedback loops for iterative agents. The cache binary starts with magic bytes `CHRN` (`0x4348524E`) + `CACHE_VERSION`. It is automatically invalidated on shifts in repository root, branch head OID, file hash mismatches, or modifications to the `bug_fix_patterns` configuration.

### 4. Global Normalization & Outlier Protection

[](https://github.com/KirikaeLabs/UCHIKOMI#4-global-normalization--outlier-protection)
To prevent extreme outliers ("God Functions") from compressing the rest of the repository's metrics, Uchikomi applies strict outlier capping:

*   If a maximum value exceeds $3\times$ the 95th percentile ($p95$), the denominator is capped at the 99th percentile ($p99$).
*   All metrics are then globally scaled between $[0.0, 1.0]$ using logarithmic smoothing:

$$\mathrm{normalized} = \frac{\ln(1 + \mathrm{value})}{\ln(1 + \mathrm{cap})}$$

### 5. Risk Scoring Framework

[](https://github.com/KirikaeLabs/UCHIKOMI#5-risk-scoring-framework)
The engine derives a multi-factored risk profile:

$$\mathrm{FinalRisk} = \mathrm{BaseScore} \times \mathrm{NestingPenalty} \times \mathrm{FanInMultiplier}$$

*   **Base Score Weights:** Cognitive Complexity (30%), Historical Churn (20%), Recent Churn (15%), Cyclomatic Complexity (10%), Fan-In (10%), Lines of Code (5%), Unique Authors (5%), and Coverage Gap (5%).
*   **Nesting Penalty:**$\displaystyle 1.0 + \left(\frac{max_depth}{4}\right)^2 \times 0.20$
*   **Fan-In Multiplier:**$1.0 + (normalized_fan_in \times 0.25)$
*   **Primary Driver:** The telemetry object identifies the exact metric that contributed most heavily to the `BaseScore` to give downstream agents a clear target.

* * *

## Output Contract (JSON Schema Top-Level)

[](https://github.com/KirikaeLabs/UCHIKOMI#output-contract-json-schema-top-level)
Uchikomi produces a single, machine-consumable JSON document optimized for pipeline ingestion.

{
  "schema_version": "0.4.0",
  "analysis": {
    "repository": "string (path)",
    "commit": "string",
    "branch": "string",
    "timestamp": "RFC3339"
  },
  "scoring_policy": {
    "weights": {
      "cognitive": 0.30,
      "cyclomatic": 0.10,
      "churn": 0.20,
      "churn_recent": 0.15,
      "fan_in": 0.10,
      "loc": 0.05,
      "authors": 0.05,
      "coverage_gap": 0.05
    },
    "thresholds": { "critical": 95.0, "high": 80.0, "medium": 50.0 }
  },
  "summary": {
    "total_functions": integer,
    "project_stats": {
      "total_unique_authors": integer,
      "bus_factor": integer,
      "tech_debt_density": number,
      "top_hotspots": [],
      "dead_code": {
        "unreachable_private": integer,
        "unreachable_export": integer,
        "functions": [
          {
            "id": "string",
            "name": "string",
            "file": "string",
            "line": integer,
            "lines_of_code": integer,
            "kind": "string"
          }
        ]
      }
    },
    "coverage": null,
    "max_values": { "cyclomatic", "cognitive", "churn", "loc" },
    "distributions": { "risk_p95", "churn_p95", "cognitive_p95" }
  },
  "quality": {
    "status": "complete | partial",
    "git": { "available": true, "partial": false, "cache_reset": false, "processed_commits": 0 },
    "cache": { "enabled": true, "loaded": true, "saved": true, "ast_hits": 0, "ast_misses": 0 },
    "warnings": [],
    "skipped_files": []
  },
  "functions": [
    {
      "id": "string",
      "name": "string",
      "file": "string",
      "line": 42,
      "end_line": 88,
      "body_hash": "string (xxhash3_128)",
      "executable_statements": 24,
      "is_hollow": false,
      "hollow_kind": "none",
      "comment_ratio": 0.15,
      "placeholder_count": 0,
      "has_docstring": true,
      "documentation_quality": "adequate",
      "identifier_verbosity": 12.4,
      "churn": { "score": 4.2, "velocity": "stable" },
      "coupling": { "fan_in": 3, "fan_out": 5, "instability": 0.625 },
      "reachability": { "kind": "exported" },
      "churn_score": 4.2,
      "normalized": {
        "cognitive": 0.32,
        "churn": 0.45,
        "churn_recent": 0.12,
        "fan_in": 0.08,
        "coverage_gap": 0.05
      },
      "risk": { "base_score": 0.38, "nesting_penalty": 1.05, "final_score": 0.40, "primary_driver": "cognitive" },
      "percentile": { "risk": 84.5, "churn": 72.1, "cognitive": 91.0 }
    }
  ]
}

* * *

## Configuration (`uchikomi.toml`)

[](https://github.com/KirikaeLabs/UCHIKOMI#configuration-uchikomitoml)
Configure custom analysis properties at the repository root:

[git]
# Custom regex for bug-fix identification
bug_fix_patterns = ["(?i)\\bfix(?:e[sd])?\\b", "JIRA-[0-9]+"]

When `bug_fix_patterns` is omitted, Uchikomi defaults to its core built-in tokens: `fix`, `bug`, `issue`, `close`, and `resolve`.

* * *

## Characteristics & Operational Constraints

[](https://github.com/KirikaeLabs/UCHIKOMI#characteristics--operational-constraints)
*   **Autonomous Refactoring Ecosystem Ecosystem-Ready:** Designed specifically to power the _Analyze $\rightarrow$ Augment $\rightarrow$ Refactor $\rightarrow$ Validate $\rightarrow$ Converge_ automation pipeline loop.
*   **Deterministic:** Output is strictly identical for the same input repository state, execution configuration, and engine version.
*   **Performance-First Engine:** Uses `Rayon` for safe multi-threaded parsing traversal and `memmap2` for zero-copy file reads of source files $\ge$ 1 MiB.
*   **Machine-First Constraint:** No human-readable text tables or Markdown layouts are exposed; output is strictly JSON data payloads for pipeline automation.
*   **Best-Effort Limits:** Static reachability, fan-in mappings, and coupling bounds are evaluated purely on supported AST nodes; dynamic dispatch, runtime reflections, or meta-programming elements are intentionally not resolved.

* * *

## License

[](https://github.com/KirikaeLabs/UCHIKOMI#license)
MIT License. See `LICENSE` for details.