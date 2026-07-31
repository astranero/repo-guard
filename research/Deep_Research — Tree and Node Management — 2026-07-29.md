---
title: "Tree and Node Management"
type: source
created: "2026-07-29T20:42:55.526938"
source: "https://deepwiki.com/tree-sitter/tree-sitter/2.3-tree-and-node-management"
word_count: 858
tags: [research-source, web]
anchor_id: "d218b36ca"
---
Relevant source files
*   [crates/cli/src/fuzz/allocations.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/crates/cli/src/fuzz/allocations.rs)
*   [crates/cli/src/fuzz/corpus_test.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/crates/cli/src/fuzz/corpus_test.rs)
*   [crates/cli/src/input.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/crates/cli/src/input.rs)
*   [crates/cli/src/tests/helpers.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/crates/cli/src/tests/helpers.rs)
*   [lib/binding_rust/build.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/build.rs)
*   [lib/binding_rust/ffi.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs)
*   [lib/binding_rust/util.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/util.rs)
*   [lib/binding_rust/wasm_language.rs](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/wasm_language.rs)
*   [lib/src/get_changed_ranges.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/get_changed_ranges.c)
*   [lib/src/node.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/node.c)
*   [lib/src/parser.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/parser.c)
*   [lib/src/stack.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c)
*   [lib/src/subtree.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c)
*   [lib/src/subtree.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h)
*   [lib/src/tree.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c)
*   [lib/src/tree.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.h)
*   [lib/src/tree_cursor.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.c)
*   [lib/src/tree_cursor.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.h)
*   [lib/src/wasm_store.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/wasm_store.h)

This document explains how Tree-sitter represents and manages syntax trees internally and exposes them through the public API. It covers the `Subtree` internal representation, the `TSNode` and `TSTree` public interfaces, and the `TSTreeCursor` navigation mechanism.

For information about constructing trees during parsing, see [Parser Engine](https://deepwiki.com/tree-sitter/tree-sitter/2.2-parser-engine). For information about modifying trees after edits, see [Incremental Parsing](https://deepwiki.com/tree-sitter/tree-sitter/2.4-incremental-parsing).

## Core Data Structures

Tree-sitter's tree representation uses distinct internal and external data structures to optimize memory usage and API ergonomics.

### Natural Language to Code Entity Mapping

The following diagram bridges conceptual tree components to their specific implementation structures in the C source code.

**Sources:**[lib/src/tree.h 17-22](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.h#L17-L22)[lib/include/tree_sitter/api.h 126-136](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/include/tree_sitter/api.h#L126-L136)[lib/src/tree_cursor.h 14-18](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.h#L14-L18)

### Subtree: Internal Representation

The `Subtree` union is the fundamental building block of syntax trees internally. It uses a discriminated union to represent nodes either inline or via a heap pointer.

| Component | Type | Purpose |
| --- | --- | --- |
| `SubtreeInlineData` | Inline struct | Small leaf nodes (typically ≤255 bytes) |
| `SubtreeHeapData*` | Heap pointer | Parent nodes, large nodes, errors |
| Discriminator | `is_inline` bit | Overlaps with pointer LSB (always 0 for valid pointers) |

**Sources:**[lib/src/subtree.h 39-160](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L39-L160)

### TSNode: Public Interface

`TSNode` is a lightweight handle to a node in a syntax tree, designed to be passed by value. It encodes position information and references to the underlying tree structure.

`typedef struct TSNode {  uint32_t context[4];  // [start_byte, start_row, start_column, alias_symbol]  const void *id;       // Pointer to Subtree  const TSTree *tree;   // Pointer to owning tree} TSNode;`
**Key Properties:**

*   Passed by value (no allocation) [lib/binding_rust/ffi.rs 109-125](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs#L109-L125)
*   Immutable - does not modify the tree.
*   Contains cached position to avoid recomputation [lib/src/node.c 39-45](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/node.c#L39-L45)
*   Points to both `Subtree` and `TSTree` for context [lib/src/node.c 20-31](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/node.c#L20-L31)

**Sources:**[lib/include/tree_sitter/api.h 126-130](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/include/tree_sitter/api.h#L126-L130)[lib/binding_rust/ffi.rs 109-125](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs#L109-L125)[lib/src/node.c 20-31](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/node.c#L20-L31)

### TSTree: Container Structure

`TSTree` represents a complete syntax tree parsed from a document.

**Sources:**[lib/src/tree.h 17-22](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.h#L17-L22)[lib/src/tree.c 9-20](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L9-L20)

## Subtree Representation Details

### Memory Layout

The inline/heap discriminator relies on pointer alignment. Valid heap pointers always have LSB=0, so `is_inline=1` distinguishes inline data [lib/src/subtree.h 44-49](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L44-L49)

**SubtreeInlineData Layout:** The `SubtreeInlineData` structure packs flags and small dimensions into a compact format. It tracks visibility, naming, and "extra" status alongside a 1-byte symbol and 2-byte parse state [lib/src/subtree.h 93-101](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L93-L101)

**SubtreeHeapData Layout:** This structure is used for internal nodes and large leaf nodes. It contains atomic reference counts, `Length` structures for size and padding, and a union for child data or scanner state [lib/src/subtree.h 111-154](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L111-L154)

**Sources:**[lib/src/subtree.h 44-154](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L44-L154)

## Node Interface Operations

The `TSNode` API provides navigation and querying operations.

### Common Node Operations

The public API allows retrieving the root node of a tree via `ts_tree_root_node`.

`TSNode ts_tree_root_node(const TSTree *self) {  return ts_node_new(self, &self->root, ts_subtree_padding(self->root), 0);}`
**Sources:**[lib/src/tree.c 38-40](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L38-L40)[lib/src/tree.h 25](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.h#L25-L25)

## Tree Cursor Navigation

`TSTreeCursor` provides efficient tree traversal without repeatedly allocating `TSNode` instances. It maintains a stack of `TreeCursorEntry` items.

### TreeCursor Implementation

**Key Optimization:**

*   `TSTreeCursor` maintains a `stack` of entries to allow upward and downward traversal without re-calculating positions from the root [lib/src/tree_cursor.c 172-186](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.c#L172-L186)
*   The cursor handles "hidden" nodes (nodes not visible in the final syntax tree) by skipping them during traversal using `TreeCursorStep` flags [lib/src/tree_cursor.c 195-211](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.c#L195-L211)

**Sources:**[lib/src/tree_cursor.h 1-24](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.h#L1-L24)[lib/src/tree_cursor.c 159-211](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.c#L159-L211)

### Cursor Iteration

Internally, the cursor uses a `CursorChildIterator` to walk through children of a subtree, applying alias sequences and calculating positions on the fly.

`static inline bool ts_tree_cursor_child_iterator_next(  CursorChildIterator *self,  TreeCursorEntry *result,  bool *visible) {  if (!self->parent.ptr || self->child_index == self->parent.ptr->child_count) return false;  const Subtree *child = &ts_subtree_children(self->parent)[self->child_index];  // ... calculates position and checks visibility  self->position = length_add(self->position, ts_subtree_size(*child));  self->child_index++;  return true;}`
**Sources:**[lib/src/tree_cursor.c 65-102](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree_cursor.c#L65-L102)

## Memory Management

### Reference Counting and Deletion

Trees and subtrees are reference-counted. Deleting a `TSTree` releases its root subtree and associated language using a `SubtreePool` to reclaim memory [lib/src/tree.c 27-36](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L27-L36)

`void ts_tree_delete(TSTree *self) {  if (!self) return;  SubtreePool pool = ts_subtree_pool_new(0);  ts_subtree_release(&pool, self->root);  ts_subtree_pool_delete(&pool);  ts_language_delete(self->language);  ts_free(self->included_ranges);  ts_free(self);}`
**Sources:**[lib/src/tree.c 27-36](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L27-L36)[lib/src/subtree.c 121-135](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L121-L135)

### Rust FFI Wrappers

The Rust bindings provide safe wrappers around these C structures, using `ManuallyDrop` and `NonNull` to manage the lifecycle of `TSTree`, `TSNode`, and `TSTreeCursor`.

| Rust Type | C Underlying Type | FFI Mapping |
| --- | --- | --- |
| `Tree` | `TSTree` | [lib/binding_rust/ffi.rs 91-107](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs#L91-L107) |
| `Node` | `TSNode` | [lib/binding_rust/ffi.rs 109-125](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs#L109-L125) |
| `TreeCursor` | `TSTreeCursor` | [lib/binding_rust/ffi.rs 127-143](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs#L127-L143) |

**Sources:**[lib/binding_rust/ffi.rs 91-143](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/ffi.rs#L91-L143)

## Tree Operations

### Tree Editing

When source code is edited, trees are updated via `ts_tree_edit()` which applies `TSInputEdit` to adjust positions and mark nodes as changed [lib/src/tree.c 55-63](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L55-L63) This process recursively updates the `Subtree` hierarchy via `ts_subtree_edit`[lib/src/subtree.c 225](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L225-L225)

**Sources:**[lib/src/tree.c 55-63](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L55-L63)

### Changed Range Detection

Tree-sitter can compare two versions of a tree (old and new) to determine which byte ranges have changed. This is used for incremental processing in tools like IDEs.

`TSRange *ts_tree_get_changed_ranges(const TSTree *old_tree, const TSTree *new_tree, uint32_t *length) {  TreeCursor cursor1 = {NULL, array_new(), 0};  TreeCursor cursor2 = {NULL, array_new(), 0};  ts_tree_cursor_init(&cursor1, ts_tree_root_node(old_tree));  ts_tree_cursor_init(&cursor2, ts_tree_root_node(new_tree));  // ... compares subtrees using iterators}`
**Sources:**[lib/src/tree.c 72-95](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L72-L95)[lib/src/get_changed_ranges.c 148-167](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/get_changed_ranges.c#L148-L167)