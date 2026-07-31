---
title: "Incremental Parsing"
type: source
created: "2026-07-29T16:52:35.181856"
source: "https://deepwiki.com/tree-sitter/py-tree-sitter/4.2-incremental-parsing"
word_count: 539
tags: [research-source, web]
anchor_id: "d49cb7927"
---
Relevant source files
*   [README.md](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1)
*   [examples/usage.py](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/usage.py)
*   [examples/walk_tree.py](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/walk_tree.py)
*   [tree_sitter/binding/parser.c](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/tree_sitter/binding/parser.c)
*   [tree_sitter/binding/range.c](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/tree_sitter/binding/range.c)
*   [tree_sitter/binding/tree.c](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/tree_sitter/binding/tree.c)

This document covers incremental parsing functionality in py-tree-sitter, which enables efficient re-parsing of source code after modifications. Incremental parsing reuses portions of existing syntax trees when re-parsing modified source code, resulting in significant performance improvements compared to parsing from scratch.

For information about basic parsing operations, see [Parser](https://deepwiki.com/tree-sitter/py-tree-sitter/3.1-language). For details about tree manipulation and navigation, see [Tree](https://deepwiki.com/tree-sitter/py-tree-sitter/3.2-parser).

## Overview

Incremental parsing is a two-phase process that maintains synchronization between source code modifications and syntax trees. When source code changes, the existing tree is first updated with edit information, then re-parsed using the modified tree as a starting point rather than parsing entirely from scratch.

**Incremental Parsing Workflow**

Sources: [README.md 210-247](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1#L210-L247)[examples/usage.py 119-139](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/usage.py#L119-L139)

## Edit Information Structure

The `Tree.edit()` method requires precise information about source code modifications. This includes both byte-based and point-based coordinates for the start and end positions of the edit operation.

| Parameter | Type | Description |
| --- | --- | --- |
| `start_byte` | int | Byte offset where edit begins |
| `old_end_byte` | int | Original byte offset where edit ended |
| `new_end_byte` | int | New byte offset where edit ends |
| `start_point` | tuple | (row, column) where edit begins |
| `old_end_point` | tuple | Original (row, column) where edit ended |
| `new_end_point` | tuple | New (row, column) where edit ends |

**Tree.edit() Parameter Flow**

Sources: [README.md 218-226](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1#L218-L226)[examples/usage.py 122-129](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/usage.py#L122-L129)

## Incremental Re-parsing Process

The `Parser.parse()` method accepts an optional second parameter containing the previously edited tree. This enables the parser to reuse unchanged portions of the syntax tree structure during re-parsing.

**Incremental Parsing Sequence**

The key method signature for incremental parsing:

*   `parser.parse(source, old_tree=None)` - when `old_tree` is provided, performs incremental parsing

Sources: [README.md 229-233](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1#L229-L233)[examples/usage.py 131](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/usage.py#L131-L131)

## Change Detection

After incremental parsing, the `Tree.changed_ranges()` method identifies ranges where the syntactic structure differs between the old and new trees. This method must be called on the original tree and passed the new tree as a parameter.

**Changed Ranges Detection**

Each `Range` object contains:

*   `start_point`: Starting (row, column) position
*   `start_byte`: Starting byte offset
*   `end_point`: Ending (row, column) position
*   `end_byte`: Ending byte offset

Sources: [README.md 237-247](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1#L237-L247)[examples/usage.py 134-139](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/usage.py#L134-L139)

## Implementation Example

The complete incremental parsing workflow demonstrates the coordination between source modification, tree editing, re-parsing, and change detection:

**Complete Incremental Parsing Implementation**

The example demonstrates a case where characters at byte positions 5-7 are modified (converted to uppercase), requiring corresponding adjustments to both byte and point coordinates for the edit operation.

Sources: [README.md 216-247](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1#L216-L247)[examples/usage.py 120-139](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/examples/usage.py#L120-L139)

## Performance Characteristics

Incremental parsing provides significant performance advantages for large codebases and frequent modifications. The parser reuses unchanged subtrees from the original parse, avoiding redundant parsing operations for unmodified portions of the source code.

Key performance benefits:

*   **Subtree Reuse**: Unchanged portions of the syntax tree are preserved
*   **Localized Re-parsing**: Only modified regions require full re-parsing
*   **Memory Efficiency**: Existing tree nodes are reused when possible
*   **Change Tracking**: Precise identification of modified ranges

The effectiveness of incremental parsing depends on the scope and nature of source code modifications - smaller, localized changes provide greater performance benefits than extensive restructuring.

Sources: [README.md 235-236](https://github.com/tree-sitter/py-tree-sitter/blob/86f77555/README.md?plain=1#L235-L236)