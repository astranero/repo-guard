---
title: "Adding Heuristics"
type: source
created: "2026-07-30T15:19:28.094927"
source: "https://deepwiki.com/github-linguist/linguist/6.2-adding-heuristics"
word_count: 1164
tags: [research-source, web]
anchor_id: "d14f7b1af"
---
Relevant source files
*   [.gitmodules](https://github.com/github-linguist/linguist/blob/004a64b5/.gitmodules)
*   [grammars.yml](https://github.com/github-linguist/linguist/blob/004a64b5/grammars.yml)
*   [lib/linguist/generic.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/generic.yml)
*   [lib/linguist/heuristics.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb)
*   [lib/linguist/heuristics.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml)
*   [lib/linguist/languages.yml](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/languages.yml)
*   [lib/linguist/shebang.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/shebang.rb)
*   [lib/linguist/strategy/extension.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/extension.rb)
*   [lib/linguist/strategy/filename.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/filename.rb)
*   [lib/linguist/strategy/xml.rb](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/xml.rb)
*   [samples/C++/runtime-compiler.cc](https://github.com/github-linguist/linguist/blob/004a64b5/samples/C++/runtime-compiler.cc)
*   [samples/Hosts File/filenames/hosts](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Hosts%20File/filenames/hosts)
*   [samples/Hosts File/filenames/hosts.txt](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Hosts%20File/filenames/hosts.txt)
*   [samples/INI/filenames/hosts](https://github.com/github-linguist/linguist/blob/004a64b5/samples/INI/filenames/hosts)
*   [samples/JavaScript/merge.js](https://github.com/github-linguist/linguist/blob/004a64b5/samples/JavaScript/merge.js)
*   [samples/OverpassQL/complex.overpassql](https://github.com/github-linguist/linguist/blob/004a64b5/samples/OverpassQL/complex.overpassql)
*   [samples/OverpassQL/simple.overpassql](https://github.com/github-linguist/linguist/blob/004a64b5/samples/OverpassQL/simple.overpassql)
*   [samples/Ruby/ruby3](https://github.com/github-linguist/linguist/blob/004a64b5/samples/Ruby/ruby3)
*   [samples/XML/MainView.axaml](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/MainView.axaml)
*   [samples/XML/demo.hzp](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/demo.hzp)
*   [samples/XML/psd-data.xmp](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/psd-data.xmp)
*   [samples/XML/route-gas-works-lake-union-loop.gpx](https://github.com/github-linguist/linguist/blob/004a64b5/samples/XML/route-gas-works-lake-union-loop.gpx)
*   [test/fixtures/CMake/CMakeLists.txt](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/CMake/CMakeLists.txt)
*   [test/fixtures/CoffeeScript/Cakefile](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/CoffeeScript/Cakefile)
*   [test/fixtures/Dockerfile/Dockerfile](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Dockerfile/Dockerfile)
*   [test/fixtures/Makefile/Makefile](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Makefile/Makefile)
*   [test/fixtures/Maven POM/pom.xml](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Maven%20POM/pom.xml)
*   [test/fixtures/Perl/01-methods.pl](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/Perl/01-methods.pl)
*   [test/fixtures/XML/AssertionIDRequestOptionalAttributes.xml.svn-base](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/XML/AssertionIDRequestOptionalAttributes.xml.svn-base)
*   [test/fixtures/XML/app.config](https://github.com/github-linguist/linguist/blob/004a64b5/test/fixtures/XML/app.config)
*   [test/test_heuristics.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb)
*   [test/test_strategies.rb](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_strategies.rb)
*   [vendor/README.md](https://github.com/github-linguist/linguist/blob/004a64b5/vendor/README.md?plain=1)
*   [vendor/licenses/git_submodule/language-etc.dep.yml](https://github.com/github-linguist/linguist/blob/004a64b5/vendor/licenses/git_submodule/language-etc.dep.yml)
*   [vendor/licenses/git_submodule/overpassql-tmlanguage.dep.yml](https://github.com/github-linguist/linguist/blob/004a64b5/vendor/licenses/git_submodule/overpassql-tmlanguage.dep.yml)

This document explains how to create and add heuristics to GitHub Linguist for disambiguating languages that share the same file extension. If you're looking for information about the general language detection process, see [Detection Strategies](https://deepwiki.com/github-linguist/linguist/2.2-detection-strategies).

## What are Heuristics in Linguist?

In Linguist, heuristics are content-based rules that help determine which language a file belongs to when multiple languages share the same file extension. For example, `.as` files could be either ActionScript or AngelScript, and `.cls` files could be TeX, ObjectScript, Visual Basic, or several other languages.

Heuristics examine file content using regular expressions to find language-specific patterns, helping Linguist make more accurate language identifications.

Sources: [lib/linguist/heuristics.rb 4-6](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L4-L6)[lib/linguist/heuristics.yml 1-3](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L1-L3)

## When to Add Heuristics

You should consider adding a heuristic when:

1.   Multiple languages share the same file extension
2.   Files are being misidentified because Linguist can't distinguish between these languages based on extension alone
3.   The languages have distinctive patterns that can be identified with regular expressions

Note that Linguist will only use heuristics when a file extension is ambiguous and earlier detection strategies (shebang, modeline, filename) didn't yield a definitive result.

Sources: [lib/linguist/heuristics.rb 8-35](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L8-L35)[lib/linguist/generic.yml 1-5](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/generic.yml#L1-L5)

## How Heuristics Fit into Language Detection

Heuristics are one part of Linguist's multi-stage language detection strategy:

Heuristics are applied only when a file extension is associated with multiple languages and earlier detection strategies couldn't determine the language definitively.

Sources: [lib/linguist/heuristics.rb 20-35](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L20-L35)[lib/linguist/shebang.rb 16-22](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/shebang.rb#L16-L22)[lib/linguist/strategy/filename.rb 12-17](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/filename.rb#L12-L17)[lib/linguist/strategy/extension.rb 15-24](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/strategy/extension.rb#L15-L24)

## Heuristic Structure

Heuristics are defined in `lib/linguist/heuristics.yml`. The file contains two top-level sections:

1.   `named_patterns`: Reusable regex patterns that can be referenced by multiple heuristics
2.   `disambiguations`: Rules for specific file extensions that help distinguish between languages

Here's a simplified view of the heuristics structure:

Each disambiguation entry includes:

*   A list of file extensions it applies to
*   A list of rules to be checked in order
*   For each rule, a language to assign if the rule matches, and a pattern to check for

Sources: [lib/linguist/heuristics.yml 4-26](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L4-L26)[lib/linguist/heuristics.rb 45-63](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L45-L63)

## Adding a New Heuristic

### Step 1: Identify Distinctive Patterns

Examine sample files from each language sharing the extension. Look for distinctive patterns that appear consistently in one language but not in others, such as:

*   Language-specific keywords or syntax
*   Comment styles
*   Import or include statements
*   Declaration patterns

### Step 2: Add the Heuristic to heuristics.yml

Add a new entry to the `disambiguations` section of `heuristics.yml` or modify an existing one:

`- extensions: ['.ext']  rules:  - language: Language1    pattern: 'distinctive pattern for Language1'  - language: Language2    pattern: 'distinctive pattern for Language2'`
Make sure to follow these guidelines:

*   Place the new entry in alphabetical order by extension
*   Ensure the regex patterns are specific enough to avoid false positives
*   Put the most specific rules first in the list

Sources: [lib/linguist/heuristics.yml 29-31](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L29-L31)[lib/linguist/heuristics.rb 88-95](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L88-L95)

### Step 3: Test Your Heuristic

Create tests in `test/test_heuristics.rb` to verify your heuristic works correctly:

`def test_ext_by_heuristics  assert_heuristics({    "Language1" => all_fixtures("Language1", "*.ext"),    "Language2" => all_fixtures("Language2", "*.ext")  })end`
This will test that all sample files with the given extension in the respective language directories are correctly identified.

Sources: [test/test_heuristics.rb 48-66](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L48-L66)[test/test_heuristics.rb 233-413](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L233-L413)

### Step 4: Add Sample Files

Add sample files for each language to `samples/` to ensure your heuristic has test coverage. These should be real-world examples of the languages that clearly demonstrate the distinguishing patterns.

## Advanced Heuristic Techniques

### Named Patterns

For frequently used patterns, you can define them once in the `named_patterns` section and reference them in multiple rules:

`named_patterns:  fortran: '^(?i:[c*][^a-z0-9]|      (subroutine|program|end|function))'disambiguations:- extensions: ['.f']  rules:  - language: Fortran    named_pattern: fortran`
Sources: [lib/linguist/heuristics.yml 52-69](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L52-L69)[lib/linguist/heuristics.rb 78-80](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L78-L80)

### AND Logic

You can require multiple patterns to all match using the `and` key:

`- language: FreeBASIC  and:  - pattern: '(?i)^[ \t]*return '  - negative_pattern: '(?i)[ \t]*gosub '`
Sources: [lib/linguist/heuristics.yml 98-134](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L98-L134)[lib/linguist/heuristics.rb 70-72](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L70-L72)[lib/linguist/heuristics.rb 142-150](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L142-L150)

### Negative Patterns

You can match when a pattern is NOT found using `negative_pattern`:

`- language: FreeBASIC  and:  - pattern: '(?i)^[ \t]*return '  - negative_pattern: '(?i)[ \t]*gosub '`
Sources: [lib/linguist/heuristics.yml 132-134](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L132-L134)[lib/linguist/heuristics.rb 75-77](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L75-L77)[lib/linguist/heuristics.rb 160-169](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L160-L169)

## Real World Examples

Let's look at some practical examples of effective heuristics:

### Example 1: ActionScript vs. AngelScript (.as)

`- extensions: ['.as']  rules:  - language: ActionScript    pattern: '^\s*(?:package\s+[\w.]+\s+(?:\{|$)|import\s+[\w.*]+\s*;|(?:intrinsic\s+)?class\s+[\w<>.]+|\s+class\s+extends\s+[\w<>.]+)'`
This pattern looks for ActionScript-specific syntax like package declarations, imports, and class definitions.

Sources: [lib/linguist/heuristics.yml 68-72](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L68-L72)[test/test_heuristics.rb 247-252](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L247-L252)

### Example 2: C# vs. Smalltalk (.cs)

`- extensions: ['.cs']  rules:  - language: Smalltalk    pattern: '![\w\s]+methodsFor: '  - language: 'C#'    pattern: '^\s*(using\s+[A-Z][\s\w.]+;|namespace\s*[\w\.]+\s*(\{|;)|\/\/)'`
The first rule checks for Smalltalk method definitions, and if that doesn't match, the second rule looks for C# using directives, namespace declarations, or comments.

Sources: [lib/linguist/heuristics.yml 184-190](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L184-L190)[test/test_heuristics.rb 367-372](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L367-L372)

## Best Practices

1.   **Be specific**: Create patterns that uniquely identify a language without accidentally matching others
2.   **Order matters**: Rules are checked in order, so put the most specific rules first
3.   **Use multiple indicators**: When possible, check for multiple language features rather than just one
4.   **Test thoroughly**: Include positive and negative test cases
5.   **Check for edge cases**: Consider empty files, comment-only files, and non-standard code styles
6.   **Performance**: Keep regular expressions as simple as possible while maintaining accuracy
7.   **Maintainability**: Add comments to complex patterns explaining what they're matching

Sources: [lib/linguist/heuristics.rb 126-139](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L126-L139)[test/test_heuristics.rb 74-87](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L74-L87)

## Troubleshooting

### Common Issues

1.   **Overlapping patterns**: If your pattern matches multiple languages, make it more specific
2.   **Missing matches**: If valid files aren't being detected, your pattern may be too restrictive
3.   **Regular expression timeout**: Overly complex regex can cause timeouts in rare cases
4.   **Test failures**: Ensure your test fixtures accurately represent real-world code

### Debugging Tips

*   Add the file that's being misidentified to the samples directory
*   Use the `github-linguist` command-line tool to debug: 
```
github-linguist --breakdown path/to/file
```
*   Check if the file has a recognized extension in `lib/linguist/languages.yml`
*   Ensure the extension is in the correct disambiguation block in `heuristics.yml`

Sources: [lib/linguist/heuristics.rb 33-34](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.rb#L33-L34)[test/test_heuristics.rb 38-42](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L38-L42)

## Examples from the Wild

Here's how real-world heuristics have resolved disambiguation issues:

### Example: Cairo vs. Cairo Zero

Both languages share the `.cairo` extension but can be distinguished by specific language constructs:

`- extensions: ['.cairo']  rules:    - language: Cairo Zero      pattern: '(^(\s*)%lang(\s+)([A-Za-z0-9_]+))|(^(\s*)%builtins(\s+)([A-Za-z0-9_]+\s*)*$)|(^(\s*)from(\s+)starkware\.(cairo|starknet)\.([A-Za-z0-9_.\s]+?)import)|(,\s*ap\+\+;$)|(;\s*ap\+\+$)'    - language: Cairo`
This example shows how heuristics can distinguish between different versions of the same language family based on version-specific syntax.

Sources: [lib/linguist/heuristics.yml 151-156](https://github.com/github-linguist/linguist/blob/004a64b5/lib/linguist/heuristics.yml#L151-L156)[test/test_heuristics.rb 327-330](https://github.com/github-linguist/linguist/blob/004a64b5/test/test_heuristics.rb#L327-L330)

## Conclusion

Heuristics are a powerful tool for improving language detection accuracy in Linguist. By following the guidelines in this document, you can contribute effective heuristics that help correctly identify languages even when they share the same file extension.

Remember to focus on creating specific, efficient patterns and to thoroughly test your additions to ensure they work as expected.