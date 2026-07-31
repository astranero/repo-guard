---
title: "Installation"
type: source
created: "2026-07-29T20:41:53.904709"
source: "https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/"
word_count: 568
tags: [research-source, web]
anchor_id: "de7524217"
---
## Install using the CLI

[Section titled “Install using the CLI”](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#install-using-the-cli)

The `ts-pack` CLI allows you to manage parsers and run code analysis directly from your terminal. You can use it in CI pipelines, automation scripts, or to explore and experiment with **306 supported languages**.

*   [Homebrew](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-428)
*   [Cargo](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-429)

`brew tap xberg-io/homebrew-tapbrew install xberg-io/homebrew-tap/ts-pack`

`ts-pack --versionts-pack list | wc -l   # → 306`

### Run the MCP Server

[Section titled “Run the MCP Server”](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#run-the-mcp-server)

The CLI bundles an MCP server for AI agents:

`ts-pack mcp`

See the [MCP Server guide](https://docs.tree-sitter-language-pack.xberg.io/guides/mcp-server/) for integration with Claude Code, Cursor, VS Code, and other tools.

* * *

## Language Bindings

[Section titled “Language Bindings”](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#language-bindings)

Tree-sitter-language-pack is available for every major ecosystem. All packages share the same version and API surface.

* * *

Requires Python 3.10+.

*   [pip](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-430)
*   [uv](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-431)
*   [poetry](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-432)

`pip install tree-sitter-language-pack`

Verify:

`import tree_sitter_language_pack as tslpprint(tslp.language_count())  # 306`

* * *

Requires Node.js 18+. Pre-built binaries for Linux (x64, arm64), macOS (x64, arm64), and Windows (x64).

*   [npm](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-433)
*   [pnpm](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-434)
*   [Yarn](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-435)

`npm install @xberg-io/tree-sitter-language-pack`

Verify:

`const tslp = require("@xberg-io/tree-sitter-language-pack");console.log(tslp.languageCount()); // 306`

* * *

Requires Rust 1.85+.

*   [Cargo CLI](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-436)
*   [Cargo.toml](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-437)

`cargo add tree-sitter-language-pack`

Verify:

`fn main() {    println!("{}", tree_sitter_language_pack::language_count()); // 306}`

* * *

Requires Go 1.26+. The binding uses cgo and links against the pre-compiled C FFI library.

`go get github.com/xberg-io/tree-sitter-language-pack/packages/go`

`import tslp "github.com/xberg-io/tree-sitter-language-pack/packages/go"func main() {    fmt.Println(tslp.LanguageCount()) // 306}`

* * *

Requires JDK 25+ (uses Panama FFM API).

*   [Maven](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-438)
*   [Gradle (Kotlin)](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-439)
*   [Gradle (Groovy)](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-440)

`<dependency>    <groupId>io.xberg.treesitterlanguagepack</groupId>    <artifactId>tree-sitter-language-pack</artifactId>    <version>1.12.5</version></dependency>`

Verify:

`import io.xberg.treesitterlanguagepack.TreeSitterLanguagePack;public class Main {    public static void main(String[] args) {        System.out.println(TreeSitterLanguagePack.languageCount()); // 306    }}`

* * *

Requires .NET 10.

`dotnet add package XbergIo.TreeSitterLanguagePack --version 1.12.5`

Verify:

`using TreeSitterLanguagePack;Console.WriteLine(TreeSitterLanguagePackConverter.LanguageCount()); // 306`

The NuGet package includes native runtime assets for Windows, Linux, and macOS.

* * *

Requires Ruby 3.2+.

*   [gem](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-441)
*   [Gemfile](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-442)

`gem install tree_sitter_language_pack`

Verify:

`require "tree_sitter_language_pack"puts TreeSitterLanguagePack.language_count # 306`

* * *

Requires Elixir 1.14+ and OTP 25+.

*   [mix.exs](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-427)

`defp deps do  [    {:tree_sitter_language_pack, "~> 1.9"}  ]end`

`mix deps.get`

Verify:

`IO.puts TreeSitterLanguagePack.language_count() # 306`

* * *

Requires PHP 8.2+. This package is a native PHP extension (`type: php-ext`). Install [`mlocati/php-extension-installer`](https://github.com/mlocati/php-extension-installer) first so Composer can download and register the compiled `.so`/`.dll`:

`composer require mlocati/php-extension-installer`

*   [Composer](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-443)
*   [composer.json](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-444)

`composer require xberg-io/tree-sitter-language-pack`

Verify:

`<?phpecho \ts_pack_language_count(); // 306`

* * *

Requires Dart 3.11+.

`dart pub add tree_sitter_language_pack`

* * *

Requires Android minSdk 21 and Java 17 bytecode.

`implementation("io.xberg.tslp.android:tree-sitter-language-pack-android:1.12.5")`

This is an Android AAR. Kotlin/JVM users should use the Java artifact.

* * *

Requires Swift 6.0+.

`.package(    url: "https://github.com/xberg-io/tree-sitter-language-pack",    exact: "1.12.5")`

* * *

Requires Zig 0.16+.

`zig fetch --save <release tarball url>`

The package name is `tree_sitter_language_pack`.

* * *

Download the shared library and generated C header from GitHub Releases. The C FFI is the stable native contract used by the generated native packages.

* * *

Use from any JavaScript environment — browsers, Deno, and Cloudflare Workers.

*   [npm](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-445)
*   [CDN (browser)](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-446)
*   [Deno](https://docs.tree-sitter-language-pack.xberg.io/getting-started/installation/#tab-panel-447)

`npm install @xberg-io/tree-sitter-language-pack-wasm`

The WASM package is a static curated subset of parsers compiled into the module. It does not expose the native download/cache helpers.

* * *

*   [Quick Start](https://docs.tree-sitter-language-pack.xberg.io/getting-started/quickstart/) — parse your first file in 5 minutes
*   [Download parsers](https://docs.tree-sitter-language-pack.xberg.io/getting-started/quickstart/#2-download-parsers) — pre-download grammars for production, CI, or offline use
*   [Download model](https://docs.tree-sitter-language-pack.xberg.io/concepts/download-model/) — understand how parser caching works
*   [Languages](https://docs.tree-sitter-language-pack.xberg.io/languages/) — full list of 306 supported languages