---
title: "Detection Strategies"
type: source
created: "2026-07-30T15:19:32.208454"
source: "https://deepwiki.com/github-linguist/linguist/2.2-detection-strategies"
word_count: 1225
tags: [research-source, web]
anchor_id: "d4a29a14a"
---
Relevant source files
*   [lib/linguist.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb)
*   [lib/linguist/blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob.rb)
*   [lib/linguist/blob_helper.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb)
*   [lib/linguist/documentation.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/documentation.yml)
*   [lib/linguist/generated.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/generated.rb)
*   [lib/linguist/language.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/language.rb)
*   [lib/linguist/shebang.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/shebang.rb)
*   [lib/linguist/strategy/extension.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/extension.rb)
*   [lib/linguist/strategy/filename.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/filename.rb)
*   [lib/linguist/strategy/modeline.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/modeline.rb)
*   [lib/linguist/strategy/xml.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/xml.rb)
*   [lib/linguist/vendor.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/vendor.yml)
*   [samples/C++/runtime-compiler.cc](https://github.com/github-linguist/linguist/blob/004a64b5/samples/C++/runtime-compiler.cc)
*   [samples/Groovy/filenames/Jenkinsfile](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Groovy/filenames/Jenkinsfile)
*   [samples/JavaScript/merge.js](https://github.com/github-linguist/linguist/blob/004a64b5/samples/JavaScript/merge.js)
*   [samples/Markdown/minimal.md](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Markdown/minimal.md?plain=1)
*   [samples/Ruby/ruby3](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Ruby/ruby3)
*   [samples/TOML/filenames/uv.lock](https://github.com/github-linguist/linguist/blob/004a64b5/samples/TOML/filenames/uv.lock)
*   [samples/XML/MainView.axaml](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/MainView.axaml)
*   [samples/XML/demo.hzp](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/demo.hzp)
*   [samples/XML/psd-data.xmp](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/psd-data.xmp)
*   [samples/XML/route-gas-works-lake-union-loop.gpx](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/route-gas-works-lake-union-loop.gpx)
*   [samples/YAML/filenames/CITATION.cff](https://github.com/github-linguist/linguist/blob/004a64b5/samples/YAML/filenames/CITATION.cff)
*   [samples/YAML/filenames/pixi.lock](https://github.com/github-linguist/linguist/blob/004a64b5/samples/YAML/filenames/pixi.lock)
*   [test/fixtures/CMake/CMakeLists.txt](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/CMake/CMakeLists.txt)
*   [test/fixtures/CoffeeScript/Cakefile](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/CoffeeScript/Cakefile)
*   [test/fixtures/Data/Modelines/example_smalltalk.md](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/example_smalltalk.md?plain=1)
*   [test/fixtures/Data/Modelines/iamjs.pl](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/iamjs.pl)
*   [test/fixtures/Data/Modelines/iamjs2.pl](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/iamjs2.pl)
*   [test/fixtures/Data/Modelines/iamphp.inc](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/iamphp.inc)
*   [test/fixtures/Data/Modelines/not_perl.pl](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/not_perl.pl)
*   [test/fixtures/Data/Modelines/ruby](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby)
*   [test/fixtures/Data/Modelines/ruby10](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby10)
*   [test/fixtures/Data/Modelines/ruby11](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby11)
*   [test/fixtures/Data/Modelines/ruby12](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby12)
*   [test/fixtures/Data/Modelines/ruby2](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby2)
*   [test/fixtures/Data/Modelines/ruby3](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby3)
*   [test/fixtures/Data/Modelines/seeplusplus](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/seeplusplus)
*   [test/fixtures/Dockerfile/Dockerfile](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Dockerfile/Dockerfile)
*   [test/fixtures/Makefile/Makefile](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Makefile/Makefile)
*   [test/fixtures/Maven POM/pom.xml](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Maven%20POM/pom.xml)
*   [test/fixtures/Perl/01-methods.pl](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Perl/01-methods.pl)
*   [test/fixtures/XML/AssertionIDRequestOptionalAttributes.xml.svn-base](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/XML/AssertionIDRequestOptionalAttributes.xml.svn-base)
*   [test/fixtures/XML/app.config](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/XML/app.config)
*   [test/test_blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_blob.rb)
*   [test/test_file_blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_file_blob.rb)
*   [test/test_generated.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_generated.rb)
*   [test/test_language.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_language.rb)
*   [test/test_pedantic.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_pedantic.rb)
*   [test/test_strategies.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_strategies.rb)

This page explains how GitHub Linguist determines the programming language of a file. Detection strategies are methods used to identify the language of source code files, applied in a specific order until a definitive match is found. For information about language definitions themselves, see [Language Definitions](https://deepwiki.com/github-linguist/linguist/2.1-language-definitions).

## Detection Process Overview

When GitHub Linguist encounters a file, it applies a series of detection strategies in a specific order until a language is identified. If a strategy is unable to determine a single language, it may return multiple candidate languages to be further refined by subsequent strategies.

Sources: [lib/linguist.rb 20-49](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb#L20-L49)[lib/linguist.rb 62-71](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb#L62-L71)

## Strategy Execution Order

The detection strategies are executed in a predefined order, from most explicit to most inferential:

1.   **Modeline Strategy**: Examines editor modelines in the file
2.   **Filename Strategy**: Checks if the filename matches known patterns
3.   **Shebang Strategy**: Looks for interpreter directives at the file beginning
4.   **Extension Strategy**: Identifies language based on file extension
5.   **XML Strategy**: Examines XML files for identifying characteristics
6.   **Manpage Strategy**: Identifies manpages based on formatting
7.   **Heuristics**: Uses content-based rules to disambiguate languages
8.   **Statistical Classifier**: Uses Bayesian classification as a last resort

This order follows the principle of using the most explicit, user-provided information first before relying on more generic or statistical methods.

Sources: [lib/linguist.rb 62-71](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb#L62-L71)

## Strategy Implementation

Sources: [lib/linguist.rb 62-71](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb#L62-L71)[lib/linguist/strategy/modeline.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/modeline.rb)[lib/linguist/strategy/filename.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/filename.rb)[lib/linguist/shebang.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/shebang.rb)[lib/linguist/strategy/extension.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/extension.rb)

## Detailed Strategy Descriptions

### 1. Modeline Strategy

The Modeline strategy examines the first and last 5 lines of a file for editor modelines, which are special comments specifying the file's language.

#### Vim Modelines

Vim modelines specify file options including the filetype/syntax, typically appearing at the beginning or end of a file:

```
/* vim: set filetype=ruby: */
/* vim: ft=javascript */
```

#### Emacs Modelines

Emacs modelines specify the file's mode (language) with a different syntax:

```
-*- mode: ruby -*-
-*- ruby -*-
```

The strategy checks for these patterns and translates the specified filetype/mode to a Language object.

Sources: [lib/linguist/strategy/modeline.rb 4-162](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/modeline.rb#L4-L162)[test/fixtures/Data/Modelines/ruby](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/ruby)[test/fixtures/Data/Modelines/iamjs.pl](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Data/Modelines/iamjs.pl)

### 2. Filename Strategy

The Filename strategy identifies languages based on known filenames, regardless of file extension. For example:

| Filename | Language |
| --- | --- |
| Rakefile | Ruby |
| Gemfile | Ruby |
| Dockerfile | Dockerfile |
| Jenkinsfile | Groovy |
| CMakeLists.txt | CMake |
| .gitignore | Git Attributes |

This strategy is particularly useful for identifying configuration files, build scripts, and other files that follow naming conventions.

Sources: [lib/linguist/strategy/filename.rb 1-25](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/filename.rb#L1-L25)[test/test_language.rb 190-203](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_language.rb#L190-L203)

### 3. Shebang Strategy

The Shebang strategy identifies languages by examining interpreter directives at the beginning of script files. These directives start with `#!` followed by a path to an interpreter.

Examples:

`#!/usr/bin/env python#!/bin/ruby#!/usr/bin/perl#!perl`
The strategy extracts the interpreter name from the shebang and maps it to a Language object. It handles various formats including:

*   Direct interpreter paths: `#!/usr/bin/ruby`
*   Environment-based paths: `#!/usr/bin/env python`
*   Arguments and options: `#!/usr/bin/env -vS ruby -w`

Sources: [lib/linguist/shebang.rb 1-75](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/shebang.rb#L1-L75)[test/test_strategies.rb 129-173](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_strategies.rb#L129-L173)

### 4. Extension Strategy

The Extension strategy identifies languages based on file extensions. For example:

| Extension | Language(s) |
| --- | --- |
| .rb | Ruby |
| .py | Python |
| .js | JavaScript |
| .h | C, C++, Objective-C |

This strategy is the most commonly used for identifying languages, as most files follow standard extension conventions. When multiple languages share an extension (like .h), the returned candidates are passed to subsequent strategies for further disambiguation.

The strategy also checks for "generic" extensions that don't reliably indicate a specific language, such as .txt or .bin.

Sources: [lib/linguist/strategy/extension.rb 1-43](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/extension.rb#L1-L43)[test/test_language.rb 168-188](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_language.rb#L168-L188)

### 5. XML Strategy

The XML Strategy identifies XML-based languages by examining the root tag and other identifying characteristics of XML documents. This helps distinguish between various XML-based formats like SVG, XHTML, and Android layout files.

Sources: [lib/linguist/strategy/xml.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/xml.rb)[test/test_strategies.rb 176-199](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_strategies.rb#L176-L199)

### 6. Manpage Strategy

The Manpage Strategy identifies Unix manual pages (manpages) based on their specific format and section indicators. It looks for characteristic patterns that indicate a document is a manpage.

Sources: [test/test_strategies.rb 52-67](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_strategies.rb#L52-L67)

### 7. Heuristics

Heuristics are used when multiple languages share the same file extension. These content-based rules examine patterns in the file to determine the most likely language. For example:

*   For `.h` files, heuristics check for C++ keywords like `class` and `namespace` to distinguish between C and C++
*   For `.m` files, heuristics look for Objective-C patterns to distinguish it from MATLAB or other languages
*   For `.pl` files, heuristics examine for Prolog vs. Perl syntax

Heuristics are defined in YAML format and provide a powerful way to disambiguate languages with shared extensions.

Sources: [lib/linguist/heuristics.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml)[test/test_heuristics.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb)[test/test_pedantic.rb 41-45](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_pedantic.rb#L41-L45)

### 8. Statistical Classifier

When all other strategies fail to uniquely identify a language, the Statistical Classifier uses a Bayesian approach trained on sample code from various languages. It:

1.   Tokenizes the file content
2.   Compares token patterns to known language samples
3.   Returns the language with the highest probability match

This is the most computationally intensive strategy and is used only as a last resort.

Sources: [lib/linguist/classifier.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/classifier.rb)[lib/linguist/samples.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/samples.rb)

## Strategy Selection Process

The process of language detection follows this algorithm:

1.   Check if the file is binary or empty; if so, return nil
2.   Apply each strategy in order
3.   If a strategy returns exactly one language, return that language
4.   If a strategy returns multiple language candidates, pass them to the next strategy
5.   If a strategy returns no candidates, proceed to the next strategy
6.   If all strategies have been exhausted, return the first language from the last set of candidates (or nil if no candidates were found)

Sources: [lib/linguist.rb 20-49](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb#L20-L49)

## Using Detection in the Blob Helper

The `BlobHelper` module includes convenience methods that leverage the detection strategies. The `language` method calls `Linguist.detect(self)` to determine a blob's language:

`def language  @language ||= Linguist.detect(self)end`
This module is mixed into various blob classes throughout the system to provide language detection capabilities.

Sources: [lib/linguist/blob_helper.rb 362-370](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L362-L370)

## Examples of Detection in Action

| File | Primary Detection Method | Detected Language |
| --- | --- | --- |
| script.rb | Extension (.rb) | Ruby |
| Dockerfile | Filename | Dockerfile |
| script.pl with Prolog content | Heuristics | Prolog |
| script with `#!/usr/bin/env python` | Shebang | Python |
| file with `/* vim: set ft=cpp: */` | Modeline | C++ |
| .h file with C++ class definitions | Heuristics | C++ |
| file with ambiguous extension | Statistical Classifier | Most probable match |

## Conclusion

The detection strategy system in GitHub Linguist provides a comprehensive approach to language identification, combining explicit markers (like modelines and shebangs), naming conventions, content analysis, and statistical methods. This multi-layered approach enables accurate language detection across a wide variety of files, even in ambiguous cases.