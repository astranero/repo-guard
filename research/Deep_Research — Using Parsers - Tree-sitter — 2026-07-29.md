---
title: "Using Parsers - Tree-sitter"
type: source
created: "2026-07-29T20:42:28.206651"
source: "https://tree-sitter.github.io/tree-sitter/using-parsers/index.html"
word_count: 326
tags: [research-source, web]
anchor_id: "d986c95fb"
---
## Keyboard shortcuts

Press ← or → to navigate between chapters

Press S or / to search in the book

Press ? to show this help

Press Esc to hide this help

1.   [Introduction](https://tree-sitter.github.io/tree-sitter/index.html)

3.   User Guide
4.   [**1.** Using Parsers](https://tree-sitter.github.io/tree-sitter/using-parsers/index.html)
5.       1.   [**1.1.** Getting Started](https://tree-sitter.github.io/tree-sitter/using-parsers/1-getting-started.html)
    2.   [**1.2.** Basic Parsing](https://tree-sitter.github.io/tree-sitter/using-parsers/2-basic-parsing.html)
    3.   [**1.3.** Advanced Parsing](https://tree-sitter.github.io/tree-sitter/using-parsers/3-advanced-parsing.html)
    4.   [**1.4.** Walking Trees](https://tree-sitter.github.io/tree-sitter/using-parsers/4-walking-trees.html)
    5.   [**1.5.** Queries](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/index.html)
    6.           1.   [**1.5.1.** Basic Syntax](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/1-syntax.html)
        2.   [**1.5.2.** Operators](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/2-operators.html)
        3.   [**1.5.3.** Predicates and Directives](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/3-predicates-and-directives.html)
        4.   [**1.5.4.** API](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/4-api.html)

    7.   [**1.6.** Static Node Types](https://tree-sitter.github.io/tree-sitter/using-parsers/6-static-node-types.html)
    8.   [**1.7.** ABI versions](https://tree-sitter.github.io/tree-sitter/using-parsers/7-abi-versions.html)

6.   [**2.** Creating Parsers](https://tree-sitter.github.io/tree-sitter/creating-parsers/index.html)
7.       1.   [**2.1.** Getting Started](https://tree-sitter.github.io/tree-sitter/creating-parsers/1-getting-started.html)
    2.   [**2.2.** The Grammar DSL](https://tree-sitter.github.io/tree-sitter/creating-parsers/2-the-grammar-dsl.html)
    3.   [**2.3.** Writing the Grammar](https://tree-sitter.github.io/tree-sitter/creating-parsers/3-writing-the-grammar.html)
    4.   [**2.4.** External Scanners](https://tree-sitter.github.io/tree-sitter/creating-parsers/4-external-scanners.html)
    5.   [**2.5.** Writing Tests](https://tree-sitter.github.io/tree-sitter/creating-parsers/5-writing-tests.html)
    6.   [**2.6.** Publishing Parsers](https://tree-sitter.github.io/tree-sitter/creating-parsers/6-publishing.html)

8.   [**3.** Syntax Highlighting](https://tree-sitter.github.io/tree-sitter/3-syntax-highlighting.html)
9.   [**4.** Code Navigation](https://tree-sitter.github.io/tree-sitter/4-code-navigation.html)
10.   [**5.** Implementation](https://tree-sitter.github.io/tree-sitter/5-implementation.html)
11.   [**6.** Contributing](https://tree-sitter.github.io/tree-sitter/6-contributing.html)
12.   [**7.** Playground](https://tree-sitter.github.io/tree-sitter/7-playground.html)

14.   Reference Guide
15.   [**8.** Command Line Interface](https://tree-sitter.github.io/tree-sitter/cli/index.html)
16.       1.   [**8.1.** Init Config](https://tree-sitter.github.io/tree-sitter/cli/init-config.html)
    2.   [**8.2.** Init](https://tree-sitter.github.io/tree-sitter/cli/init.html)
    3.   [**8.3.** Generate](https://tree-sitter.github.io/tree-sitter/cli/generate.html)
    4.   [**8.4.** Build](https://tree-sitter.github.io/tree-sitter/cli/build.html)
    5.   [**8.5.** Parse](https://tree-sitter.github.io/tree-sitter/cli/parse.html)
    6.   [**8.6.** Test](https://tree-sitter.github.io/tree-sitter/cli/test.html)
    7.   [**8.7.** Version](https://tree-sitter.github.io/tree-sitter/cli/version.html)
    8.   [**8.8.** Fuzz](https://tree-sitter.github.io/tree-sitter/cli/fuzz.html)
    9.   [**8.9.** Query](https://tree-sitter.github.io/tree-sitter/cli/query.html)
    10.   [**8.10.** Highlight](https://tree-sitter.github.io/tree-sitter/cli/highlight.html)
    11.   [**8.11.** Tags](https://tree-sitter.github.io/tree-sitter/cli/tags.html)
    12.   [**8.12.** Playground](https://tree-sitter.github.io/tree-sitter/cli/playground.html)
    13.   [**8.13.** Dump Languages](https://tree-sitter.github.io/tree-sitter/cli/dump-languages.html)
    14.   [**8.14.** Complete](https://tree-sitter.github.io/tree-sitter/cli/complete.html)

## Tree-sitter

[](https://tree-sitter.github.io/tree-sitter/print.html "Print this book")[](https://github.com/tree-sitter/tree-sitter "Git repository")[](https://github.com/tree-sitter/tree-sitter/edit/master/docs/src/using-parsers/index.md "Suggest an edit")

## [Using Parsers](https://tree-sitter.github.io/tree-sitter/using-parsers/index.html#using-parsers)

This guide covers the fundamental concepts of using Tree-sitter, which is applicable across all programming languages. Although we'll explore some C-specific details that are valuable for direct C API usage or creating new language bindings, the core concepts remain the same.

Tree-sitter's parsing functionality is implemented through its C API, with all functions documented in the [tree_sitter/api.h](https://github.com/tree-sitter/tree-sitter/blob/master/lib/include/tree_sitter/api.h) header file, but if you're working in another language, you can use one of the following bindings found [here](https://tree-sitter.github.io/tree-sitter/index.html#language-bindings), each providing idiomatic access to Tree-sitter's functionality. Of these bindings, the official ones have their own API doc hosted online at the following pages:

*   [Go](https://pkg.go.dev/github.com/tree-sitter/go-tree-sitter)
*   [Java](https://tree-sitter.github.io/java-tree-sitter)
*   [JavaScript (Node.js)](https://tree-sitter.github.io/node-tree-sitter)
*   [Kotlin](https://tree-sitter.github.io/kotlin-tree-sitter)
*   [Python](https://tree-sitter.github.io/py-tree-sitter)
*   [Rust](https://docs.rs/tree-sitter)
*   [Zig](https://tree-sitter.github.io/zig-tree-sitter)

[](https://tree-sitter.github.io/tree-sitter/index.html "Previous chapter")[](https://tree-sitter.github.io/tree-sitter/using-parsers/1-getting-started.html "Next chapter")

[](https://tree-sitter.github.io/tree-sitter/index.html "Previous chapter")[](https://tree-sitter.github.io/tree-sitter/using-parsers/1-getting-started.html "Next chapter")