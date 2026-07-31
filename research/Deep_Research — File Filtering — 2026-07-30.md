---
title: "File Filtering"
type: source
created: "2026-07-30T15:19:49.796677"
source: "https://deepwiki.com/github-linguist/linguist/3.1-file-filtering"
word_count: 889
tags: [research-source, web]
anchor_id: "d952d93a0"
---
Loading...

Index your code with Devin

[DeepWiki](https://deepwiki.com/)

[DeepWiki](https://deepwiki.com/)
[github-linguist/linguist](https://github.com/github-linguist/linguist "Open repository")

Index your code with

Devin

Edit Wiki Share

Loading...

Last indexed: 20 April 2025 ([004a64](https://github.com/github-linguist/linguist/commits/004a64b5))

*   [Overview](https://deepwiki.com/github-linguist/linguist/1-overview)
*   [Language Detection System](https://deepwiki.com/github-linguist/linguist/2-language-detection-system)
*   [Language Definitions](https://deepwiki.com/github-linguist/linguist/2.1-language-definitions)
*   [Detection Strategies](https://deepwiki.com/github-linguist/linguist/2.2-detection-strategies)
*   [Statistical Classification](https://deepwiki.com/github-linguist/linguist/2.3-statistical-classification)
*   [Sample System](https://deepwiki.com/github-linguist/linguist/2.4-sample-system)
*   [Repository Analysis](https://deepwiki.com/github-linguist/linguist/3-repository-analysis)
*   [File Filtering](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering)
*   [Git Attributes](https://deepwiki.com/github-linguist/linguist/3.2-git-attributes)
*   [Command-line Tools](https://deepwiki.com/github-linguist/linguist/4-command-line-tools)
*   [github-linguist](https://deepwiki.com/github-linguist/linguist/4.1-github-linguist)
*   [git-linguist](https://deepwiki.com/github-linguist/linguist/4.2-git-linguist)
*   [Grammar System](https://deepwiki.com/github-linguist/linguist/5-grammar-system)
*   [Grammar Management](https://deepwiki.com/github-linguist/linguist/5.1-grammar-management)
*   [Extending Linguist](https://deepwiki.com/github-linguist/linguist/6-extending-linguist)
*   [Adding Languages](https://deepwiki.com/github-linguist/linguist/6.1-adding-languages)
*   [Adding Heuristics](https://deepwiki.com/github-linguist/linguist/6.2-adding-heuristics)
*   [Adding Grammars](https://deepwiki.com/github-linguist/linguist/6.3-adding-grammars)
*   [Build System & CI](https://deepwiki.com/github-linguist/linguist/7-build-system-and-ci)
*   [Sample Files](https://deepwiki.com/github-linguist/linguist/8-sample-files)

Menu

# File Filtering

Relevant source files
*   [lib/linguist.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist.rb)
*   [lib/linguist/blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob.rb)
*   [lib/linguist/blob_helper.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb)
*   [lib/linguist/documentation.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/documentation.yml)
*   [lib/linguist/file_blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/file_blob.rb)
*   [lib/linguist/generated.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/generated.rb)
*   [lib/linguist/language.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/language.rb)
*   [lib/linguist/lazy_blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/lazy_blob.rb)
*   [lib/linguist/repository.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/repository.rb)
*   [lib/linguist/source/diff.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/source/diff.rb)
*   [lib/linguist/source/repository.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/source/repository.rb)
*   [lib/linguist/source/rugged.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/source/rugged.rb)
*   [lib/linguist/vendor.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/vendor.yml)
*   [samples/Groovy/filenames/Jenkinsfile](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Groovy/filenames/Jenkinsfile)
*   [samples/Markdown/minimal.md](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Markdown/minimal.md?plain=1)
*   [samples/TOML/filenames/uv.lock](https://github.com/github-linguist/linguist/blob/004a64b5/samples/TOML/filenames/uv.lock)
*   [samples/YAML/filenames/CITATION.cff](https://github.com/github-linguist/linguist/blob/004a64b5/samples/YAML/filenames/CITATION.cff)
*   [samples/YAML/filenames/pixi.lock](https://github.com/github-linguist/linguist/blob/004a64b5/samples/YAML/filenames/pixi.lock)
*   [test/helper.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/helper.rb)
*   [test/test_blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_blob.rb)
*   [test/test_file_blob.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_file_blob.rb)
*   [test/test_generated.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_generated.rb)
*   [test/test_language.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_language.rb)
*   [test/test_pedantic.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_pedantic.rb)
*   [test/test_repository.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_repository.rb)

File filtering is a critical component of GitHub Linguist's repository analysis system that determines which files should be included or excluded from language statistics. This feature ensures that repository language breakdowns represent the actual project code rather than being skewed by vendored dependencies, generated files, or documentation.

For information about how Git attributes can override this filtering behavior, see [Git Attributes](https://deepwiki.com/github-linguist/linguist/3.2-git-attributes).

## Overview of File Filtering

The file filtering process examines each file in a repository and determines if it should be counted in language statistics based on several criteria. Files are excluded if they are:

1.   **Vendored** - Third-party code that is included in the repository (e.g., libraries, dependencies)
2.   **Generated** - Machine-generated code rather than human-written code
3.   **Documentation** - Files that document the codebase rather than form part of it

Sources: [lib/linguist/blob_helper.rb 341-386](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L341-L386)

## Implementation Architecture

The file filtering system is built on the `BlobHelper` module, which is incorporated into various blob classes (`FileBlob`, `LazyBlob`, and others). The core decision logic is implemented in the `include_in_language_stats?` method.

Sources: [lib/linguist/blob_helper.rb 17-42](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L17-L42)[lib/linguist/generated.rb 3-13](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/generated.rb#L3-L13)[lib/linguist/lazy_blob.rb 7-21](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/lazy_blob.rb#L7-L21)

## Detecting Vendored Files

Vendored files are identified using regular expression patterns defined in `vendor.yml`. These patterns match common conventions for including third-party code in repositories.

Common examples of vendored files include:

*   Package management directories (`node_modules/`, `vendor/`, `bower_components/`)
*   Third-party libraries (`jquery.js`, `bootstrap.min.css`)
*   External code directories (`extern/`, `third-party/`, `vendors/`)

The implementation loads these patterns into a regular expression and checks file paths against it:

Sources: [lib/linguist/blob_helper.rb 219-232](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L219-L232)[lib/linguist/vendor.yml 1-394](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/vendor.yml#L1-L394)

## Detecting Documentation Files

Similar to vendored files, documentation files are identified using patterns defined in `documentation.yml`. These patterns match common documentation conventions.

Common examples of documentation files include:

*   Documentation directories (`docs/`, `Documentation/`, `man/`)
*   Standard documentation files (`README`, `LICENSE`, `CHANGELOG`)
*   Examples and demos (`examples/`, `demos/`)

Sources: [lib/linguist/blob_helper.rb 234-247](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L234-L247)[lib/linguist/documentation.yml 1-35](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/documentation.yml#L1-L35)

## Detecting Generated Files

Generated files are detected using a more sophisticated approach combining filename patterns and content analysis. The `Generated` class implements numerous methods to identify different types of generated files.

Examples of generated files detected by Linguist include:

*   Minified JavaScript/CSS (detected by line length)
*   Files with source map references
*   Generated parsers (PEG.js, Jison, etc.)
*   Protocol Buffer/gRPC generated code
*   Compiled code from various systems

Sources: [lib/linguist/generated.rb 44-119](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/generated.rb#L44-L119)[lib/linguist/blob_helper.rb 350-360](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L350-L360)

## Git Attributes Overrides

The default filtering behavior can be overridden using Git attributes in a `.gitattributes` file. The `LazyBlob` class checks for these attributes and uses them to override the default behavior when present.

Supported attributes include:

*   `linguist-vendored` - Override vendored detection
*   `linguist-generated` - Override generated detection
*   `linguist-documentation` - Override documentation detection
*   `linguist-detectable` - Force a file to be included/excluded from statistics

Sources: [lib/linguist/lazy_blob.rb 48-88](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/lazy_blob.rb#L48-L88)

## The Decision Algorithm

The core decision of whether to include a file in language statistics is implemented in the `include_in_language_stats?` method:

The method checks each exclusion criterion in sequence, and if the file passes all checks, it verifies that the file has a language of a detectable type before including it in statistics.

Sources: [lib/linguist/blob_helper.rb 376-385](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/blob_helper.rb#L376-L385)

## Impact on Repository Statistics

The file filtering system directly affects the language statistics reported for a repository. By excluding vendored, generated, and documentation files, the statistics better represent the actual code written by the project's contributors.

In the `Repository` class, file filtering is applied when computing language statistics:

Sources: [lib/linguist/repository.rb 75-83](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/repository.rb#L75-L83)[lib/linguist/repository.rb 180-184](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/repository.rb#L180-L184)

## Testing File Filtering

Linguist includes extensive tests for each type of filtering. These tests ensure that the filtering system correctly identifies files that should be excluded from language statistics.

The test files demonstrate various real-world scenarios where filtering is applied, including:

*   Common vendor patterns like node_modules and jquery
*   Various generated files from different systems
*   Standard documentation files and directories
*   Overrides using Git attributes

Sources: [test/test_blob.rb 270-275](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_blob.rb#L270-L275)[test/test_generated.rb 51-219](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_generated.rb#L51-L219)[test/test_file_blob.rb 270-384](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_file_blob.rb#L270-L384)

## Summary

File filtering ensures accurate language statistics by excluding files that shouldn't be counted as part of the project's code. By filtering out vendored dependencies, generated code, and documentation, Linguist provides a more representative view of a repository's language composition.

The file filtering system demonstrates GitHub Linguist's focus on accuracy and usefulness, providing repository statistics that reflect the real code contributions rather than including all files indiscriminately.

Dismiss
Refresh this wiki

Enter email to refresh

### On this page

*   [File Filtering](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#file-filtering)
*   [Overview of File Filtering](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#overview-of-file-filtering)
*   [Implementation Architecture](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#implementation-architecture)
*   [Detecting Vendored Files](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#detecting-vendored-files)
*   [Detecting Documentation Files](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#detecting-documentation-files)
*   [Detecting Generated Files](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#detecting-generated-files)
*   [Git Attributes Overrides](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#git-attributes-overrides)
*   [The Decision Algorithm](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#the-decision-algorithm)
*   [Impact on Repository Statistics](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#impact-on-repository-statistics)
*   [Testing File Filtering](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#testing-file-filtering)
*   [Summary](https://deepwiki.com/github-linguist/linguist/3.1-file-filtering#summary)