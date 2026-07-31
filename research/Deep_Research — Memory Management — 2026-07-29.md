---
title: "Memory Management"
type: source
created: "2026-07-29T20:42:51.263223"
source: "https://deepwiki.com/tree-sitter/tree-sitter/7.3-memory-management"
word_count: 718
tags: [research-source, web]
anchor_id: "dff743673"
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
*   [lib/src/alloc.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/alloc.c)
*   [lib/src/alloc.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/alloc.h)
*   [lib/src/get_changed_ranges.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/get_changed_ranges.c)
*   [lib/src/lib.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/lib.c)
*   [lib/src/node.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/node.c)
*   [lib/src/parser.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/parser.c)
*   [lib/src/stack.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c)
*   [lib/src/subtree.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c)
*   [lib/src/subtree.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h)
*   [lib/src/tree.c](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c)
*   [lib/src/tree.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.h)
*   [lib/src/wasm_store.h](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/wasm_store.h)

Tree-sitter implements a high-performance memory management system optimized for the frequent allocation and deallocation of syntax tree nodes during incremental parsing. The architecture combines a pluggable global allocator interface with specialized memory pools (`SubtreePool`), reference counting for structural sharing, and stack-based allocation for LR parsing operations.

## Core Allocation Interface

The allocation system is built on four global function pointers defined in [lib/src/alloc.h 18-21](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/alloc.h#L18-L21) This design allows embedders (such as the Rust bindings or WASM runtime) to provide custom allocation logic via `ts_set_allocator`[lib/src/alloc.c 38-48](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/alloc.c#L38-L48)

`TS_PUBLIC extern void *(*ts_current_malloc)(size_t size);TS_PUBLIC extern void *(*ts_current_calloc)(size_t count, size_t size);TS_PUBLIC extern void *(*ts_current_realloc)(void *ptr, size_t size);TS_PUBLIC extern void (*ts_current_free)(void *ptr);`
### Allocation Flow and Overrides

The following diagram illustrates how internal code calls map to physical memory operations through the `TSParser` and global state.

**Title: Global Allocator Routing**

**Sources:**[lib/src/alloc.h 18-35](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/alloc.h#L18-L35)[lib/src/alloc.c 5-48](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/alloc.c#L5-L48)

## Subtree Optimization: Inline vs. Heap

Tree-sitter minimizes heap allocations by using a union-based "tagged pointer" for the `Subtree` type [lib/src/subtree.h 157-160](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L157-L160) Small terminal nodes (leaves) are stored "inline" within the pointer-sized value itself, while larger nodes or non-terminals are heap-allocated.

### Memory Layouts

| Type | Storage | Criteria | Structure |
| --- | --- | --- | --- |
| **Inline Subtree** | Stack/Value | Small padding/size, no external tokens, symbol < 255 | `SubtreeInlineData`[lib/src/subtree.h 93-101](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L93-L101) |
| **Heap Subtree** | Heap | Large nodes, non-terminals, or external scanner state | `SubtreeHeapData`[lib/src/subtree.h 111-154](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L111-L154) |

The `is_inline` bit [lib/src/subtree.h 94](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L94-L94) is positioned to coincide with the least significant bit of a pointer. Because of alignment, for any valid pointer this bit will be 0, allowing the library to distinguish between a `SubtreeHeapData` pointer and inline data [lib/src/subtree.h 44-49](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L44-L49)

### Allocation Logic

The function `ts_subtree_new_leaf` determines the storage strategy [lib/src/subtree.c 166-224](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L166-L224):

1.   It checks if the leaf can be inlined using `ts_subtree_can_inline`[lib/src/subtree.c 155-164](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L155-L164)
2.   If true, it returns a `Subtree` with `is_inline = true`[lib/src/subtree.c 181-197](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L181-L197)
3.   If false, it requests a `SubtreeHeapData` from the `SubtreePool` via `ts_subtree_pool_allocate`[lib/src/subtree.c 198-223](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L198-L223)

**Sources:**[lib/src/subtree.h 40-160](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L40-L160)[lib/src/subtree.c 155-224](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L155-L224)

## SubtreePool and Recycling

To avoid the overhead of constant `malloc`/`free` calls during the high-frequency inner loops of the parser, the `TSParser` maintains a `SubtreePool`[lib/src/parser.c 92](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/parser.c#L92-L92)

### Pool Mechanism

The pool manages two arrays: `free_trees` (reusable `SubtreeHeapData` objects) and `tree_stack` (used for internal stack operations) [lib/src/subtree.h 171-174](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L171-L174)

**Title: Subtree Recycling Data Flow**

When a heap-allocated subtree's reference count reaches zero, `ts_subtree_release`[lib/src/subtree.c 458-480](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L458-L480) eventually calls `ts_subtree_pool_free`, which attempts to push the `SubtreeHeapData` back into the `free_trees` array if it is below `TS_MAX_TREE_POOL_SIZE` (32) [lib/src/subtree.c 23-24](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L23-L24)[lib/src/subtree.c 145-151](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L145-L151)

**Sources:**[lib/src/subtree.c 121-151](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L121-L151)[lib/src/parser.c 89-114](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/parser.c#L89-L114)[lib/src/subtree.h 171-174](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.h#L171-L174)

## Reference Counting and Immutability

Syntax trees in Tree-sitter are largely immutable and use reference counting for structural sharing, which is critical for efficient incremental parsing.

1.   **`ts_subtree_retain`**: Increments the `ref_count` of a `SubtreeHeapData`[lib/src/subtree.c 451-456](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L451-L456)
2.   **`ts_subtree_release`**: Decrements the count. If it hits zero, it recursively releases all children [lib/src/subtree.c 465-469](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L465-L469) before returning the node to the pool or freeing it [lib/src/subtree.c 471-479](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L471-L479)
3.   **`ts_subtree_make_mut`**: Implements copy-on-write (CoW). If a node is shared (`ref_count > 1`), it creates a new copy before allowing modifications [lib/src/subtree.c 482-508](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L482-L508)

### Stack Node Management

The parsing stack also uses reference counting for its nodes (`StackNode`) [lib/src/stack.c 29-38](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c#L29-L38) This allows multiple "versions" of the parse stack to share common prefixes during ambiguous parsing (GLR).

*   **`stack_node_retain`**: Increments `ref_count`[lib/src/stack.c 82-88](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c#L82-L88)
*   **`stack_node_release`**: Decrements `ref_count`. When zero, it recursively releases predecessors and subtrees associated with its links [lib/src/stack.c 90-122](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c#L90-L122)
*   **`node_pool`**: Similar to subtrees, `Stack` maintains a `node_pool` to recycle `StackNode` allocations [lib/src/stack.c 68](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c#L68-L68) limited to `MAX_NODE_POOL_SIZE` (50) [lib/src/stack.c 12](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c#L12-L12)

**Sources:**[lib/src/subtree.c 451-508](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/subtree.c#L451-L508)[lib/src/stack.c 12-122](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/stack.c#L12-L122)

## Web-Tree-Sitter and Garbage Collection

In WebAssembly environments, Tree-sitter must bridge the gap between JavaScript's garbage collection and the library's manual memory management.

1.   **`WasmStore`**: In the Rust/C glue layer, the `WasmStore` manages the loading and lifecycle of language modules within the WASM runtime [lib/binding_rust/wasm_language.rs 27](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/wasm_language.rs#L27-L27)
2.   **`ts_wasm_store_delete`**: When a `WasmStore` is dropped in Rust, it calls the underlying C function to free the store [lib/binding_rust/wasm_language.rs 134](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/wasm_language.rs#L134-L134)
3.   **Manual Deletion**: Objects like `TSTree` and `TSParser` must be manually deleted to avoid leaks in the WASM heap [lib/src/tree.c 27-36](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L27-L36)

**Sources:**[lib/binding_rust/wasm_language.rs 27-135](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/binding_rust/wasm_language.rs#L27-L135)[lib/src/parser.c 89-114](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/parser.c#L89-L114)[lib/src/tree.c 27-36](https://github.com/tree-sitter/tree-sitter/blob/1ffd612b/lib/src/tree.c#L27-L36)