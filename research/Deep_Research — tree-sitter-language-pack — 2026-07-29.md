---
title: "tree-sitter-language-pack"
type: source
created: "2026-07-29T20:41:28.428316"
source: "https://docs.tree-sitter-language-pack.xberg.io/"
word_count: 610
tags: [research-source, web]
anchor_id: "dc0b11bab"
---
![Image 1](https://docs.tree-sitter-language-pack.xberg.io/_astro/hero-logo.BzzgSAoX_SMe1d.svg)![Image 2](https://docs.tree-sitter-language-pack.xberg.io/_astro/hero-logo-light.BDEMyxhS_SMe1d.svg)

Parse and understand source code in 306 languages, from the language you already work in. Install once, call one API, and get back syntax trees, functions, imports, symbols, and LLM-ready chunks — no grammars to compile, no toolchain to wire up.

[Quick Start](https://docs.tree-sitter-language-pack.xberg.io/getting-started/quickstart/)[Installation](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/)[View on GitHub](https://github.com/xberg-io/tree-sitter-language-pack)

## Why tree-sitter-language-pack

[Section titled “Why tree-sitter-language-pack”](https://docs.tree-sitter-language-pack.xberg.io/#why-tree-sitter-language-pack)

Parse any language without wiring up grammars

One install covers 306 languages — Python, Rust, Go, Java, TypeScript, C++, Kotlin, Swift, Zig, Elixir, Haskell, Julia, R, and hundreds more. Nothing to compile, nothing to fetch by hand.

Fast enough for real-time tooling

Parsing keeps up with editor keystrokes and large-repo scans, so you can build linters, formatters, and analysis that respond instantly.

Only download the parsers you use

The base install stays small. Each parser is fetched and cached the first time you touch its language, so you never ship 305 grammars you don’t need.

Find functions, classes, and imports in one call

Go past raw syntax trees: pull functions, classes, imports, exports, symbols, comments, and docstrings out of any file with a single call.

Chunk code your LLM can actually use

Split source at real boundaries — functions, classes, blocks — so each chunk stays whole for embeddings and prompt windows instead of cutting mid-statement.

Use your language's own parser types

In Python, Node.js, Go, Java, C#, Kotlin, Swift, Zig, and C, `get_language()` hands back your ecosystem’s native `Language` object, ready to pass to your existing parser.

| Language | Install | Docs |
| --- | --- | --- |
| **Python** | `pip install tree-sitter-language-pack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-python/) |
| **TypeScript / Node.js** | `npm install @xberg-io/tree-sitter-language-pack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-typescript/) |
| **Rust** | `cargo add tree-sitter-language-pack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-rust/) |
| **Go** | `go get github.com/xberg-io/tree-sitter-language-pack/packages/go` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-go/) |
| **Java** | Maven Central `io.xberg.treesitterlanguagepack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-java/) |
| **Kotlin (Android)** | Maven `io.xberg.tslp.android:tree-sitter-language-pack-android` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-kotlin-android/) |
| **C#** | `dotnet add package XbergIo.TreeSitterLanguagePack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-csharp/) |
| **Ruby** | `gem install tree_sitter_language_pack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-ruby/) |
| **PHP** | `composer require xberg-io/tree-sitter-language-pack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-php/) |
| **Elixir** | `{:tree_sitter_language_pack, "~> 1.9"}` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-elixir/) |
| **Dart / Flutter** | `dart pub add tree_sitter_language_pack` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-dart/) |
| **Swift** | Swift Package Manager | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-swift/) |
| **Zig** | `zig fetch --save` from GitHub | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-zig/) |
| **WebAssembly** | `npm install @xberg-io/tree-sitter-language-pack-wasm` | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-wasm/) |
| **C (FFI)** | Shared library + header | [API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-c/) |
| **CLI** | `brew install xberg-io/homebrew-tap/ts-pack` | [CLI Guide](https://docs.tree-sitter-language-pack.xberg.io/guides/cli/) |

[See all 306 supported languages →](https://docs.tree-sitter-language-pack.xberg.io/languages/)

*   [Python](https://docs.tree-sitter-language-pack.xberg.io/#tab-panel-530)
*   [Node.js](https://docs.tree-sitter-language-pack.xberg.io/#tab-panel-531)
*   [Rust](https://docs.tree-sitter-language-pack.xberg.io/#tab-panel-532)

`import tree_sitter_language_pack as tslp# Parsers download automatically on first useresult = tslp.process(    "def hello():\n    print('world')\n",    tslp.ProcessConfig(language="python", structure=True, imports=True),)print(f"Language: {result.language}")print(f"Functions: {len(result.structure)}")`

[Xberg](https://github.com/xberg-io/xberg)Document intelligence: text, tables, metadata from 98+ formats with optional OCR.

[Xberg Enterprise](https://github.com/xberg-io/xberg-enterprise)Managed extraction API with SDKs, dashboards, and observability.

[crawlberg](https://github.com/xberg-io/crawlberg)Web crawling and scraping with HTML→Markdown and headless-Chrome fallback.

[liter-llm](https://github.com/xberg-io/liter-llm)Universal LLM API client with native bindings for 14 languages and 143 providers.

[alef](https://github.com/xberg-io/alef)The polyglot binding generator that produces every per-language binding across the 5 polyglot repos.

[Get Started](https://docs.tree-sitter-language-pack.xberg.io/getting-started/quickstart/)Install for your language, download parsers, and parse your first file in minutes.

[Parsing](https://docs.tree-sitter-language-pack.xberg.io/guides/parsing/)Build syntax trees, choose a language, walk nodes, and handle parse errors.

[Code Intelligence](https://docs.tree-sitter-language-pack.xberg.io/guides/intelligence/)Structure, imports, exports, symbols, comments, and docstrings — not just raw nodes.

[Chunking for LLMs](https://docs.tree-sitter-language-pack.xberg.io/guides/chunking/)Split source at natural boundaries so chunks stay semantically intact.

[Concepts](https://docs.tree-sitter-language-pack.xberg.io/concepts/architecture/)Architecture, download model, ABI compatibility, and language passthrough interop.

[API Reference](https://docs.tree-sitter-language-pack.xberg.io/reference/api-python/)Complete reference for every binding across 15 language surfaces.

*   **Bugs & feature requests** — [Open an issue on GitHub](https://github.com/xberg-io/tree-sitter-language-pack/issues)
*   **Community chat** — [Join the Discord](https://discord.gg/xt9WY3GnKR)
*   **Contributing** — [Read the contributor guide](https://docs.tree-sitter-language-pack.xberg.io/contributing/)