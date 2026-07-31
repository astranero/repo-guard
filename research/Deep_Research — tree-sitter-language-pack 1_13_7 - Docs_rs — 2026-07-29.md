---
title: "tree-sitter-language-pack 1.13.7 - Docs.rs"
type: source
created: "2026-07-29T20:41:37.238055"
source: "https://docs.rs/crate/tree-sitter-language-pack/latest"
word_count: 437
tags: [research-source, web]
anchor_id: "df6c7bc34"
---
docs.rs failed to build tree-sitter-language-pack-1.13.7 

 Please check the [build logs](https://docs.rs/crate/tree-sitter-language-pack/latest/builds) for more information. 

 See [Builds](https://docs.rs/about/builds) for ideas on how to fix a failed build, or [Metadata](https://docs.rs/about/metadata) for how to configure docs.rs builds. 

 If you believe this is docs.rs' fault, [open an issue](https://github.com/rust-lang/docs.rs/issues/new/choose).

## Rust

```
<!-- Project Info -->
<a href="https://github.com/xberg-io/tree-sitter-language-pack/blob/main/LICENSE">
	<img src="https://img.shields.io/badge/License-MIT-007ec6" alt="License" />
</a>
<a href="https://docs.tree-sitter-language-pack.xberg.io">
	<img src="https://img.shields.io/badge/Docs-tree--sitter--language--pack-007ec6" alt="Documentation" />
</a>
```

Pre-compiled tree-sitter grammars for 306 programming languages, with on-demand download and caching. Polyglot core that powers every binding in the xberg.io ecosystem.

## What This Package Provides

*   **Parser access** — load a tree-sitter language parser by name without wiring individual grammar crates or packages.
*   **Code intelligence primitives** — parse trees, functions, classes, imports, exports, symbols, docstrings, diagnostics, and syntax-aware chunks.
*   **Shared cache model** — parsers are fetched and cached once, then reused by every call in the process.
*   **Same catalog as every binding** — Rust, Python, Node.js, Go, Java, PHP, Ruby, .NET, Elixir, WASM, Dart, Kotlin Android, Swift, Zig, and C FFI use the same grammar set.
*   **Rust crate** — canonical API used by the other bindings and by Xberg code intelligence.

## Installation

```
cargo add tree-sitter-language-pack
```

## Quick Start

```
use tree_sitter_language_pack::{get_language, get_parser};

let mut parser = get_parser("python").expect("language available");
let tree = parser.parse("def hello(): pass", None).unwrap();
println!("{}", tree.root_node().to_sexp());
```

## Features

*   **306 languages** — pre-compiled tree-sitter grammars covering every major programming language and many minor ones.
*   **On-demand download + cache** — parsers fetched at first use; subsequent runs hit the local cache.
*   **Code intelligence** — extract functions, classes, imports, exports, symbols, docstrings, and diagnostics with one API.
*   **Syntax-aware chunking** — semantic chunks for RAG/LLM pipelines.
*   **Polyglot bindings** — native APIs across 15 languages: Rust, Python, TypeScript/Node.js, Go, Java, C#, Ruby, PHP, Elixir, WebAssembly, Dart, Kotlin, Swift, Zig, and C/C++ via [alef](https://github.com/xberg-io/alef).

## Documentation

*   **[Documentation](https://docs.tree-sitter-language-pack.xberg.io/)** -- Full docs and API reference
*   **[GitHub Repository](https://github.com/xberg-io/tree-sitter-language-pack)** -- Source, issues, and discussions

## Part of Xberg

*   [Xberg](https://github.com/xberg-io/xberg) — document intelligence: text, tables, metadata from 91+ formats with optional OCR.
*   [Xberg Enterprise](https://github.com/xberg-io/xberg-enterprise) — managed extraction API with SDKs, dashboards, and observability.
*   [crawlberg](https://github.com/xberg-io/crawlberg) — web crawling and scraping with HTML→Markdown and headless-Chrome fallback.
*   [html-to-markdown](https://github.com/xberg-io/html-to-markdown) — fast, lossless HTML→Markdown engine.
*   [liter-llm](https://github.com/xberg-io/liter-llm) — universal LLM API client with native bindings for 14 languages and 143 providers.
*   [alef](https://github.com/xberg-io/alef) — the polyglot binding generator that produces this README and all per-language bindings.
*   [Discord](https://discord.gg/xt9WY3GnKR) — community, roadmap, announcements.

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](https://github.com/xberg-io/tree-sitter-language-pack/blob/main/CONTRIBUTING.md) for guidelines.

Join our [Discord community](https://discord.gg/xt9WY3GnKR) for questions and discussion.

## License

MIT -- see [LICENSE](https://github.com/xberg-io/tree-sitter-language-pack/blob/main/LICENSE) for details.