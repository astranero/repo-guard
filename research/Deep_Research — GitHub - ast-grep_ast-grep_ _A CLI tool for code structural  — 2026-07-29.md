---
title: "GitHub - ast-grep/ast-grep: ⚡A CLI tool for code structural search, lint and rewriting. Written in Rust"
type: source
created: "2026-07-29T17:09:35.178016"
source: "https://github.com/ast-grep/ast-grep"
word_count: 526
tags: [research-source, web]
anchor_id: "d9f210892"
---
[![Image 1: ast-grep](https://camo.githubusercontent.com/4f29762dcf5304a7b84ef6a86572dc0df562680b896ba67c86c7cec0eaeafa2e/68747470733a2f2f6173742d677265702e6769746875622e696f2f6c6f676f2e737667)](https://camo.githubusercontent.com/4f29762dcf5304a7b84ef6a86572dc0df562680b896ba67c86c7cec0eaeafa2e/68747470733a2f2f6173742d677265702e6769746875622e696f2f6c6f676f2e737667)

[![Image 2: coverage badge](https://github.com/ast-grep/ast-grep/actions/workflows/coverage.yaml/badge.svg)](https://github.com/ast-grep/ast-grep/actions/workflows/coverage.yaml/badge.svg)[![Image 3](https://camo.githubusercontent.com/6563135f86d78a0abe619f853347bac1da2ebc86ee881a6f43b5776ad8c2451e/68747470733a2f2f636f6465636f762e696f2f67682f6173742d677265702f6173742d677265702f6272616e63682f6d61696e2f67726170682f62616467652e7376673f746f6b656e3d33375658384832455756)](https://app.codecov.io/gh/ast-grep/ast-grep)[![Image 4: Discord](https://camo.githubusercontent.com/4f67ada65ffc34378962207c5c4bdc39d4e01bc8c4c28df17df321cb4d26463c/68747470733a2f2f696d672e736869656c64732e696f2f646973636f72642f313130373734393834373732323838393231373f6c6162656c3d446973636f7264)](https://discord.gg/4YZjf6htSQ)[![Image 5: Repology](https://camo.githubusercontent.com/471fac41e0b6b074ce9e10c7322e7b5876f2a98564e7cb9e355ef680b63bab3e/68747470733a2f2f7265706f6c6f67792e6f72672f62616467652f74696e792d7265706f732f6173742d677265702e737667)](https://repology.org/project/ast-grep/versions)[![Image 6: Badge](https://camo.githubusercontent.com/1fad1bc183d4f64559efc06e2df4422771505596458cdd470362005801d0f86f/68747470733a2f2f696d672e736869656c64732e696f2f6769746875622f73746172732f6173742d677265702f6173742d677265703f7374796c653d736f6369616c)](https://github.com/ast-grep/ast-grep/stargazers)[![Image 7: Badge](https://camo.githubusercontent.com/5321ca84496e35e39de4eb0eb99216390fd879808acff8eb15867cc344972958/68747470733a2f2f696d672e736869656c64732e696f2f6769746875622f666f726b732f6173742d677265702f6173742d677265703f7374796c653d736f6369616c)](https://github.com/ast-grep/ast-grep/network/members)[![Image 8: GitHub Sponsors](https://camo.githubusercontent.com/0cc1dfb10535530f5b4da7048a813befec3a9f3ebaa03739ed76620f648276ad/68747470733a2f2f696d672e736869656c64732e696f2f6769746875622f73706f6e736f72732f48657272696e67746f6e4461726b686f6c6d653f7374796c653d736f6369616c)](https://github.com/sponsors/HerringtonDarkholme)[![Image 9: Gurubase](https://camo.githubusercontent.com/c4a46884f4e009db17b6e8babe393248ca70d4511ca6a8803b49d0f95bafd286/68747470733a2f2f696d672e736869656c64732e696f2f62616467652f47757275626173652d41736b2532306173742d2d67726570253230477572752d303036424646)](https://gurubase.io/g/ast-grep)

ast-grep(sg) is a CLI tool for code structural search, lint, and rewriting.

## Introduction

[](https://github.com/ast-grep/ast-grep#introduction)
ast-grep is an [abstract syntax tree](https://dev.to/balapriya/abstract-syntax-tree-ast-explained-in-plain-english-1h38) based tool to search code by pattern code. Think of it as your old-friend [`grep`](https://en.wikipedia.org/wiki/Grep#:~:text=grep%20is%20a%20command%2Dline,which%20has%20the%20same%20effect.), but matching AST nodes instead of text. You can write patterns as if you are writing ordinary code. It will match all code that has the same syntactical structure. You can use `$` sign + upper case letters as a [wildcard](https://en.wikipedia.org/wiki/Wildcard_character), e.g. `$MATCH`, to match any single AST node. Think of it as [regular expression dot](https://regexone.com/lesson/wildcards_dot)`.`, except it is not textual.

Try the [online playground](https://ast-grep.github.io/playground.html) for a taste!

## Screenshot

[](https://github.com/ast-grep/ast-grep#screenshot)
[![Image 10: demo](https://camo.githubusercontent.com/e5c8493c7217de80311d47fc5786c4fa4546f8d0dc12c1df0a01ebceb4eec90e/68747470733a2f2f6173742d677265702e6769746875622e696f2f696d6167652f7365617263682d7265706c6163652e706e67)](https://camo.githubusercontent.com/e5c8493c7217de80311d47fc5786c4fa4546f8d0dc12c1df0a01ebceb4eec90e/68747470733a2f2f6173742d677265702e6769746875622e696f2f696d6167652f7365617263682d7265706c6163652e706e67)

See more screenshots on the [website](https://ast-grep.github.io/).

## Installation

[](https://github.com/ast-grep/ast-grep#installation)
You can install it from [npm](https://docs.npmjs.com/downloading-and-installing-node-js-and-npm), [pip](https://pypi.org/), [cargo](https://doc.rust-lang.org/cargo/getting-started/installation.html), [cargo-binstall](https://github.com/cargo-bins/cargo-binstall), [homebrew](https://brew.sh/), [scoop](https://scoop.sh/), [mise](https://github.com/jdx/mise) or [MacPorts](https://www.macports.org/)!

npm install --global @ast-grep/cli
# `pnpm approve-builds` may be needed
pip install ast-grep-cli
brew install ast-grep

Click for more installation methods

cargo install ast-grep --locked
cargo binstall ast-grep

# install via scoop, thank @brian6932
scoop install main/ast-grep

# install via MacPorts
sudo port install ast-grep

# try ast-grep in nix-shell
nix-shell -p ast-grep

# try ast-grep with mise
mise use -g ast-grep

Or you can build ast-grep from source. You need to install rustup, clone the repository and then

cargo install --path ./crates/cli --locked

[Packages](https://repology.org/project/ast-grep/versions) are available on other platforms too.

## Command line usage example

[](https://github.com/ast-grep/ast-grep#command-line-usage-example)
ast-grep has following form.

```
ast-grep --pattern 'var code = $PATTERN' --rewrite 'let code = new $PATTERN' --lang ts
```

### Example

[](https://github.com/ast-grep/ast-grep#example)
*   [Rewrite code in null coalescing operator](https://twitter.com/Hchan_mgn/status/1547061516993699841?s=20&t=ldDoj4U2nq-FRKQkU5GWXA)

ast-grep -p '$A && $A()' -l ts -r '$A?.()'

*   [Rewrite](https://twitter.com/Hchan_mgn/status/1561802312846278657)[Zodios](https://github.com/ecyrbe/zodios#migrate-to-v8)

ast-grep -p 'new Zodios($URL, $CONF as const,)' -l ts -r 'new Zodios($URL, $CONF)' -i

*   [Implement eslint rule using YAML.](https://twitter.com/Hchan_mgn/status/1560108625460355073)

## Sponsor

[](https://github.com/ast-grep/ast-grep#sponsor)
[![Image 11: Sponsors](https://raw.githubusercontent.com/HerringtonDarkholme/sponsors/main/sponsorkit/sponsors.svg)](https://raw.githubusercontent.com/HerringtonDarkholme/sponsors/main/sponsorkit/sponsors.svg)

If you find ast-grep interesting and useful for your work, please [buy me a coffee](https://github.com/sponsors/HerringtonDarkholme) so I can spend more time on the project!

## Feature Highlight

[](https://github.com/ast-grep/ast-grep#feature-highlight)
ast-grep's core is an algorithm to search and replace code based on abstract syntax tree produced by tree-sitter. It can help you to do lightweight static analysis and massive scale code manipulation in an intuitive way.

Key highlights:

*   An intuitive pattern to find and replace AST. ast-grep's pattern looks like ordinary code you would write every day (you could say the pattern is isomorphic to code).

*   jQuery like API for AST traversal and manipulation.

*   YAML configuration to write new linting rules or code modification.

*   Written in compiled language, with tree-sitter based parsing and utilizing multiple cores.

*   Beautiful command line interface :)

ast-grep's vision is to democratize abstract syntax tree magic and to liberate one from cumbersome AST programming!

*   If you are an open-source library author, ast-grep can help your library users adopt breaking changes more easily.
*   if you are a tech lead in your team, ast-grep can help you enforce code best practice tailored to your business need.
*   If you are a security researcher, ast-grep can help you write rules much faster.