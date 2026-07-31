---
title: "Parsing expression grammar"
type: source
created: "2026-07-29T16:53:23.588702"
source: "https://en.wikipedia.org/wiki/Parsing_expression_grammar"
word_count: 6776
tags: [research-source, web]
anchor_id: "deff98d64"
---
In [computer science](https://en.wikipedia.org/wiki/Computer_science "Computer science"), a **parsing expression grammar** (**PEG**) is a type of [analytic](https://en.wikipedia.org/wiki/Formal_grammar#Analytic_grammars "Formal grammar")[formal grammar](https://en.wikipedia.org/wiki/Formal_grammar "Formal grammar"), i.e. it describes a [formal language](https://en.wikipedia.org/wiki/Formal_language "Formal language") in terms of a set of rules for recognizing [strings](https://en.wikipedia.org/wiki/String_(computer_science) "String (computer science)") in the language. The formalism was introduced by Bryan Ford in 2004[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1) and is closely related to the family of [top-down parsing languages](https://en.wikipedia.org/wiki/Top-down_parsing_language "Top-down parsing language") introduced in the early 1970s. Syntactically, PEGs also look similar to [context-free grammars](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar") (CFGs), but they have a different interpretation: the choice operator selects the first match in PEG, while it is ambiguous in CFG. This is closer to how string recognition tends to be done in practice, e.g. by a [recursive descent parser](https://en.wikipedia.org/wiki/Recursive_descent_parser "Recursive descent parser").

Unlike CFGs, PEGs cannot be [ambiguous](https://en.wikipedia.org/wiki/Ambiguous_grammar "Ambiguous grammar"); a string has exactly one valid [parse tree](https://en.wikipedia.org/wiki/Parse_tree "Parse tree") or none. It is conjectured that there exist context-free languages that cannot be recognized by a PEG, but this is not yet proven.[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1) PEGs are well suited to parsing computer languages (and artificial human languages such as [Lojban](https://en.wikipedia.org/wiki/Lojban "Lojban")) where multiple interpretation alternatives can be disambiguated locally, but are less likely to be useful for parsing [natural languages](https://en.wikipedia.org/wiki/Natural_language "Natural language") where disambiguation may have to be global.[[2]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-pegs-2)

A **parsing expression** is a kind of pattern that each string may either **match** or **not match**. In case of a match, there is a unique prefix of the string (which may be the whole string, the empty string, or something in between) which has been _consumed_ by the parsing expression; this prefix is what one would usually think of as having matched the expression. However, whether a string matches a parsing expression _may_ (because of look-ahead predicates) depend on parts of it which come after the consumed part. A **parsing expression language** is a set of all strings that match some specific parsing expression.[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1):Sec.3.4

A **parsing expression grammar** is a collection of named parsing expressions, which may reference each other. The effect of one such reference in a parsing expression is as if the whole referenced parsing expression was given in place of the reference. A parsing expression grammar also has a designated **starting expression**; a string matches the grammar if it matches its starting expression.[_[citation needed](https://en.wikipedia.org/wiki/Wikipedia:Citation\_needed "Wikipedia:Citation needed")_]

An element of a string matched is called a _[terminal symbol](https://en.wikipedia.org/wiki/Terminal\_symbol "Terminal symbol")_, or **terminal** for short. Likewise the names assigned to parsing expressions are called _[nonterminal symbols](https://en.wikipedia.org/wiki/Nonterminal\_symbol "Nonterminal symbol")_, or **nonterminals** for short. These terms would be descriptive for [generative grammars](https://en.wikipedia.org/wiki/Chomsky_hierarchy "Chomsky hierarchy"), but in the case of parsing expression grammars they are merely terminology, kept mostly because of being near ubiquitous in discussions of [parsing](https://en.wikipedia.org/wiki/Parsing "Parsing") algorithms.[_[citation needed](https://en.wikipedia.org/wiki/Wikipedia:Citation\_needed "Wikipedia:Citation needed")_]

Both _abstract_ and _concrete_ syntaxes of parsing expressions are seen in the literature, and in this article. The abstract syntax is essentially a [mathematical formula](https://en.wikipedia.org/wiki/Expression_(mathematics) "Expression (mathematics)") and primarily used in theoretical contexts, whereas concrete syntax parsing expressions could be used directly to control a [parser](https://en.wikipedia.org/wiki/Parser "Parser"). The primary concrete syntax is that defined by Ford,[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1):Fig.1 although many tools have their own dialect of this. Other tools[[3]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-3) can be closer to using a programming-language native encoding of abstract syntax parsing expressions as their concrete syntax.

#### Atomic parsing expressions

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=3 "Edit section: Atomic parsing expressions")]

The two main kinds of parsing expressions not containing another parsing expression are individual terminal symbols and nonterminal symbols. In concrete syntax, terminals are placed inside quotes (single or double), whereas identifiers not in quotes denote nonterminals:

  "terminal" Nonterminal 'another terminal'

In the abstract syntax there is no formalised distinction, instead each symbol is supposedly defined as either terminal or nonterminal, but a common convention is to use upper case for nonterminals and lower case for terminals.

The concrete syntax also has a number of forms for classes of terminals:

*   A `.` (period) is a parsing expression matching any single terminal.
*   Brackets around a list of characters `[abcde]` form a parsing expression matching one of the numerated characters. As in [regular expressions](https://en.wikipedia.org/wiki/Regular_expression "Regular expression"), these classes may also include ranges `[0-9A-Za-z]` written as a hyphen with the range endpoints before and after it. (Unlike the case in regular expressions, bracket character classes do not have `^` for negation; that end can instead be had via not-predicates.)
*   Some dialects have further notation for predefined classes of characters, such as letters, digits, punctuation marks, or spaces; this is again similar to the situation in regular expressions.

In abstract syntax, such forms are usually formalised as nonterminals whose exact definition is elided for brevity; in Unicode, there are tens of thousands of characters that are letters. Conversely, theoretical discussions sometimes introduce atomic abstract syntax for concepts that can alternatively be expressed using composite parsing expressions. Examples of this include:

*   the empty string ε (as a parsing expression, it matches every string and consumes no characters),
*   end of input _E_ (concrete syntax equivalent is `!.`), and
*   failure ![Image 1: {\displaystyle \bot }](https://wikimedia.org/api/rest_v1/media/math/render/svg/f282c7bc331cc3bfcf1c57f1452cc23c022f58de) (matches nothing).

In the concrete syntax, quoted and bracketed terminals have [backslash](https://en.wikipedia.org/wiki/Backslash "Backslash") escapes, so that "[line feed](https://en.wikipedia.org/wiki/Line_feed "Line feed") or [carriage return](https://en.wikipedia.org/wiki/Carriage_return "Carriage return")" may be written `[\n\r]`. The abstract syntax counterpart of a quoted terminal of length greater than one would be the sequence of those terminals; `"bar"` is the same as `"b" "a" "r"`. The primary concrete syntax assigns no distinct meaning to terminals depending on whether they use single or double quotes, but some dialects treat one as case-sensitive and the other as case-insensitive.

#### Composite parsing expressions

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=4 "Edit section: Composite parsing expressions")]

Given any existing parsing expressions _e_, _e_ 1, and _e_ 2, a new parsing expression can be constructed using the following operators:

*   _Sequence_: _e_ 1 _e_ 2
*   _Ordered choice_: _e_ 1 / _e_ 2
*   _Zero-or-more_: _e_*
*   _One-or-more_: _e_+
*   _Optional_: _e_?
*   _And-predicate_: &_e_
*   _Not-predicate_:!_e_
*   _Group_: (_e_)

Operator priorities are as follows, based on Table 1 in:[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1)

| Operator | Priority |
| --- | --- |
| (_e_) | 5 |
| _e_*, _e_+, _e_? | 4 |
| &_e_,!_e_ | 3 |
| _e_ 1 _e_ 2 | 2 |
| _e_ 1 / _e_ 2 | 1 |

In the concrete syntax, a parsing expression grammar is simply a sequence of nonterminal definitions, each of which has the form

  Identifier LEFTARROW Expression

The `Identifier` is the nonterminal being defined, and the `Expression` is the parsing expression it is defined as referencing. The `LEFTARROW` varies a bit between dialects, but is generally some left-pointing arrow or assignment symbol, such as `<-`, `←`, `:=`, or `=`. One way to understand it is precisely as making an assignment or definition of the nonterminal. Another way to understand it is as a contrast to the right-pointing arrow → used in the rules of a [context-free grammar](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar"); with parsing expressions the flow of information goes from expression to nonterminal, not nonterminal to expression.

As a [mathematical object](https://en.wikipedia.org/wiki/Mathematical_object "Mathematical object"), a parsing expression grammar is a [tuple](https://en.wikipedia.org/wiki/Tuple "Tuple")![Image 2: {\displaystyle (N,\Sigma ,P,e_{S})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/d5618f4d62c680b18a6b5880639d33afbd2de1a5), where ![Image 3: {\displaystyle N}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f5e3890c981ae85503089652feb48b191b57aae3) is the set of nonterminal symbols, ![Image 4: {\displaystyle \Sigma }](https://wikimedia.org/api/rest_v1/media/math/render/svg/9e1f558f53cda207614abdf90162266c70bc5c1e) is the set of terminal symbols, ![Image 5: {\displaystyle P}](https://wikimedia.org/api/rest_v1/media/math/render/svg/b4dc73bf40314945ff376bd363916a738548d40a) is a [function](https://en.wikipedia.org/wiki/Function_(mathematics) "Function (mathematics)") from ![Image 6: {\displaystyle N}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f5e3890c981ae85503089652feb48b191b57aae3) to the set of parsing expressions on ![Image 7: {\displaystyle N\cup \Sigma }](https://wikimedia.org/api/rest_v1/media/math/render/svg/6fe6bdfc3dd81038662f74886bdcc7e1f22284ed), and ![Image 8: {\displaystyle e_{S}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/bddbc1467a08ff3ddf050762c38ff7af0f7cd0b2) is the starting parsing expression. Some concrete syntax dialects give the starting expression explicitly,[[4]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-ptKupries-4) but the primary concrete syntax instead has the implicit rule that the first nonterminal defined is the starting expression.

It is worth noticing that the primary dialect of concrete syntax parsing expression grammars does not have an explicit definition terminator or separator between definitions, although it is customary to begin a new definition on a new line; the `LEFTARROW` of the next definition is sufficient for finding the boundary, if one adds the constraint that a nonterminal in an `Expression` must not be followed by a `LEFTARROW`. However, some dialects may allow an explicit terminator, or outright require[[4]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-ptKupries-4) it.

This is a PEG that recognizes mathematical formulas that apply the basic five operations to non-negative integers.

Expr    ← Sum
Sum     ← Product (('+' / '-') Product)*
Product ← Power (('*' / '/') Power)*
Power   ← Value ('^' Power)?
Value   ← [0-9]+ / '(' Expr ')'

In the above example, the terminal symbols are characters of text, represented by characters in single quotes, such as `'('` and `')'`. The range `[0-9]` is a shortcut for the ten characters from `'0'` to `'9'`. (This range syntax is the same as the syntax used by [regular expressions](https://en.wikipedia.org/wiki/Regular_expression "Regular expression").) The nonterminal symbols are the ones that expand to other rules: _Value_, _Power_, _Product_, _Sum_, and _Expr_. Note that rules _Sum_ and _Product_ don't lead to desired left-associativity of these operations (they don't deal with associativity at all, and it has to be handled in post-processing step after parsing), and the _Power_ rule (by referring to itself on the right) results in desired right-associativity of exponent. Also note that a rule like `Sum ← Sum (('+' / '-') Product)?` (with intention to achieve left-associativity) would cause infinite recursion, so it cannot be used in practice even though it can be expressed in the grammar.

The fundamental difference between [context-free grammars](https://en.wikipedia.org/wiki/Context-free_grammars "Context-free grammars") and parsing expression grammars is that the PEG's choice operator is _ordered_. If the first alternative succeeds, the second alternative is ignored. Thus ordered choice is not [commutative](https://en.wikipedia.org/wiki/Commutativity "Commutativity"), unlike unordered choice as in context-free grammars. Ordered choice is analogous to [soft cut](https://en.wikipedia.org/wiki/Cut_(logic_programming) "Cut (logic programming)") operators available in some [logic programming](https://en.wikipedia.org/wiki/Logic_programming "Logic programming") languages.

The consequence is that if a CFG is transliterated directly to a PEG, any ambiguity in the former is resolved by deterministically picking one parse tree from the possible parses. By carefully choosing the order in which the grammar alternatives are specified, a programmer has a great deal of control over which parse tree is selected.

Parsing expression grammars also add the and- and not- [syntactic predicates](https://en.wikipedia.org/wiki/Syntactic_predicate "Syntactic predicate"). Because they can use an arbitrarily complex sub-expression to "look ahead" into the input string without actually consuming it, they provide a powerful syntactic [lookahead](https://en.wikipedia.org/wiki/Parsing#Lookahead "Parsing") and disambiguation facility, in particular when reordering the alternatives cannot specify the exact parse tree desired.

### Operational interpretation of parsing expressions

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=8 "Edit section: Operational interpretation of parsing expressions")]

Each nonterminal in a parsing expression grammar essentially represents a parsing [function](https://en.wikipedia.org/wiki/Function_(mathematics) "Function (mathematics)") in a [recursive descent parser](https://en.wikipedia.org/wiki/Recursive_descent_parser "Recursive descent parser"), and the corresponding parsing expression represents the "code" comprising the function. Each parsing function conceptually takes an input string as its argument, and yields one of the following results:

*   _success_, in which the function may optionally move forward or _consume_ one or more characters of the input string supplied to it, or
*   _failure_, in which case no input is consumed.

An atomic parsing expression consisting of a single **terminal** (i.e. literal) succeeds if the first character of the input string matches that terminal, and in that case consumes the input character; otherwise the expression yields a failure result. An atomic parsing expression consisting of the **empty** string always trivially succeeds without consuming any input.

An atomic parsing expression consisting of a **nonterminal**_A_ represents a [recursive](https://en.wikipedia.org/wiki/Recursion "Recursion") call to the nonterminal-function _A_. A nonterminal may succeed without actually consuming any input, and this is considered an outcome distinct from failure.

The **sequence** operator _e_ 1 _e_ 2 first invokes _e_ 1, and if _e_ 1 succeeds, subsequently invokes _e_ 2 on the remainder of the input string left unconsumed by _e_ 1, and returns the result. If either _e_ 1 or _e_ 2 fails, then the sequence expression _e_ 1 _e_ 2 fails (consuming no input).

The **choice** operator _e_ 1 / _e_ 2 first invokes _e_ 1, and if _e_ 1 succeeds, returns its result immediately. Otherwise, if _e_ 1 fails, then the choice operator [backtracks](https://en.wikipedia.org/wiki/Backtracking "Backtracking") to the original input position at which it invoked _e_ 1, but then calls _e_ 2 instead, returning _e_ 2's result.

The **zero-or-more**, **one-or-more**, and **optional** operators consume zero or more, one or more, or zero or one consecutive repetitions of their sub-expression _e_, respectively. Unlike in [context-free grammars](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar") and [regular expressions](https://en.wikipedia.org/wiki/Regular_expression "Regular expression"), however, these operators _always_ behave [greedily](https://en.wikipedia.org/wiki/Greedy_algorithm "Greedy algorithm"), consuming as much input as possible and never backtracking. (Regular expression matchers may start by matching greedily, but will then backtrack and try shorter matches if they fail to match.) For example, the expression a* will always consume as many a's as are consecutively available in the input string, and the expression (a* a) will always fail because the first part (a*) will never leave any a's for the second part to match.

The **and-predicate** expression &_e_ invokes the sub-expression _e_, and then succeeds if _e_ succeeds and fails if _e_ fails, but in either case _never consumes any input_.

The **not-predicate** expression!_e_ succeeds if _e_ fails and fails if _e_ succeeds, again consuming no input in either case.

The following recursive rule matches standard C-style if/then/else statements in such a way that the optional "else" clause always binds to the innermost "if", because of the implicit prioritization of the '/' operator. (In a [context-free grammar](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar"), this construct yields the classic [dangling else ambiguity](https://en.wikipedia.org/wiki/Dangling_else "Dangling else").)

S ← 'if' C 'then' S 'else' S / 'if' C 'then' S

The following recursive rule matches Pascal-style nested comment syntax, `(* which can (* nest *) like this *)`. Recall that `.` matches any single character.

C     ← Begin N* End
Begin ← '(*'
End   ← '*)'
N     ← C / (!Begin !End .)

The parsing expression `foo &(bar)` matches and consumes the text "foo" but only if it is followed by the text "bar". The parsing expression `foo !(bar)` matches the text "foo" but only if it is _not_ followed by the text "bar". The expression `!(a+ b) a` matches a single "a" but only if it is not part of an arbitrarily long sequence of a's followed by a b.

The parsing expression `('a'/'b')*` matches and consumes an arbitrary-length sequence of ![Image 9: {\displaystyle a}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ffd2487510aa438433a2579450ab2b3d557e5edc)'s and ![Image 10: {\displaystyle b}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f11423fbb2e967f986e36804a8ae4271734917c3)'s. The [production rule](https://en.wikipedia.org/wiki/Formal_grammar#The_syntax_of_grammars "Formal grammar")`S ← ('a' S 'b')?` matches the simple [context-free language](https://en.wikipedia.org/wiki/Context-free_language "Context-free language")![Image 11: {\displaystyle \{a^{n}b^{n}:n\geq 0\}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/60bf05fe2dd369bcaa4a3f9e6572418062dc702f).

The following parsing expression grammar describes the classic non-context-free language ![Image 12: {\displaystyle \{a^{n}b^{n}c^{n}:n\geq 0\}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/0eec1a8f2bd960987c4b9fe92d036b03e6fc0ee8):[[5]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-:0-5)

S ← &(A !('a'/'b')) 'a'* B !.
A ← ('a' A 'b')?
B ← ('b' B 'c')?

## Implementing parsers from parsing expression grammars

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=10 "Edit section: Implementing parsers from parsing expression grammars")]

Any parsing expression grammar can be converted directly into a [recursive descent parser](https://en.wikipedia.org/wiki/Recursive_descent_parser "Recursive descent parser").[[6]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-ford02-6) Due to the unlimited [lookahead](https://en.wikipedia.org/wiki/Parsing#Lookahead "Parsing") capability that the grammar formalism provides, however, the resulting parser could exhibit [exponential time](https://en.wikipedia.org/wiki/Exponential_time "Exponential time") performance in the worst case.

It is possible to obtain better performance for any parsing expression grammar by converting its recursive descent parser into a _[packrat parser](https://en.wikipedia.org/wiki/Packrat\_parser "Packrat parser")_, which always runs in [linear time](https://en.wikipedia.org/wiki/Linear_time "Linear time"), at the cost of substantially greater storage space requirements. A packrat parser[[6]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-ford02-6) is a form of [parser](https://en.wikipedia.org/wiki/Parsing "Parsing") similar to a recursive descent parser in construction, except that during the parsing process it [memoizes](https://en.wikipedia.org/wiki/Memoization "Memoization") the intermediate results of all invocations of the [mutually recursive](https://en.wikipedia.org/wiki/Mutual_recursion "Mutual recursion") parsing functions, ensuring that each parsing function is only invoked at most once at a given input position. Because of this memoization, a packrat parser has the ability to parse many [context-free grammars](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar") and _any_ parsing expression grammar (including some that do not represent context-free languages) in linear time. Examples of memoized recursive descent parsers are known from at least as early as 1993.[[7]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-merritt01-7) This analysis of the performance of a packrat parser assumes that enough memory is available to hold all of the memoized results; in practice, if there is not enough memory, some parsing functions might have to be invoked more than once at the same input position, and consequently the parser could take more than linear time.

It is also possible to build [LL parsers](https://en.wikipedia.org/wiki/LL_parser "LL parser") and [LR parsers](https://en.wikipedia.org/wiki/LR_parser "LR parser") from parsing expression grammars,[_[citation needed](https://en.wikipedia.org/wiki/Wikipedia:Citation\_needed "Wikipedia:Citation needed")_] with better worst-case performance than a recursive descent parser without memoization, but the unlimited lookahead capability of the grammar formalism is then lost. Therefore, not all languages that can be expressed using parsing expression grammars can be parsed by LL or LR parsers.

### Bottom-up PEG parsing

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=11 "Edit section: Bottom-up PEG parsing")]

A pika parser[[8]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-Hut20-8) uses [dynamic programming](https://en.wikipedia.org/wiki/Dynamic_programming "Dynamic programming") to apply PEG rules bottom-up and right to left, which is the inverse of the normal recursive descent order of top-down, left to right. Parsing in reverse order solves the left recursion problem, allowing left-recursive rules to be used directly in the grammar without being rewritten into non-left-recursive form, and also confers optimal error recovery capabilities upon the parser, which historically proved difficult to achieve for recursive descent parsers.

### No compilation required

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=13 "Edit section: No compilation required")]

Many parsing algorithms require a preprocessing step where the grammar is first compiled into an opaque executable form, often some sort of automaton. Parsing expressions can be executed directly (even if it is typically still advisable to transform the human-readable PEGs shown in this article into a more native format, such as [S-expressions](https://en.wikipedia.org/wiki/Lisp_(programming_language)#Symbolic_expressions_(S-expressions) "Lisp (programming language)"), before evaluating them).

### Compared to regular expressions

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=14 "Edit section: Compared to regular expressions")]

Compared to pure [regular expressions](https://en.wikipedia.org/wiki/Regular_expressions "Regular expressions") (i.e., describing a language recognisable using a [finite automaton](https://en.wikipedia.org/wiki/Finite_automaton "Finite automaton")), PEGs are vastly more powerful. In particular they can handle unbounded recursion, and so match parentheses down to an arbitrary nesting depth; regular expressions can at best keep track of nesting down to some fixed depth, because a finite automaton (having a [finite set](https://en.wikipedia.org/wiki/Finite_set "Finite set") of internal states) can only distinguish finitely many different nesting depths. In more theoretical terms, ![Image 13: {\displaystyle \{a^{n}b^{n}\}_{n\geqslant 0}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/5ce6b80aa015709aa8ff53e8b1cff86eaccfec77) (the language of all strings of zero or more ![Image 14: {\displaystyle a}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ffd2487510aa438433a2579450ab2b3d557e5edc)'s, followed by an _equal number_ of ![Image 15: {\displaystyle b}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f11423fbb2e967f986e36804a8ae4271734917c3)s) is not a [regular language](https://en.wikipedia.org/wiki/Regular_language "Regular language"), but it is easily seen to be a parsing expression language, matched by the grammar

start   ← AB !.
AB ← ('a' AB 'b')?

Here `AB !.` is the starting expression. The `!.` part enforces that the input ends after the `AB`, by saying "there is no next character"; unlike regular expressions, which have magic constraints `$` or `\Z` for this, parsing expressions can express the end of input using only the basic primitives.

The `*`, `+`, and `?` of parsing expressions are similar to those in regular expressions, but a difference is that these operate strictly in a greedy mode. This is ultimately due to `/` being an ordered choice. A consequence is that something can match as a regular expression which does not match as parsing expression:

`[ab]?[bc][cd]`
is both a valid regular expression and a valid parsing expression. As regular expression, it matches `bc`, but as parsing expression it does not match, because the `[ab]?` will match the `b`, then `[bc]` will match the `c`, leaving nothing for the `[cd]`, so at that point matching the sequence fails. "Trying again" with having `[ab]?` match the empty string is explicitly against the semantics of parsing expressions; this is not an [edge case](https://en.wikipedia.org/wiki/Edge_case "Edge case") of a particular matching algorithm, instead it is the sought behaviour.

Even regular expressions that depend on nondeterminism _can_ be compiled into a parsing expression grammar, by having a separate nonterminal for every state of the corresponding [nondeterministic finite automaton](https://en.wikipedia.org/wiki/Nondeterministic_finite_automaton "Nondeterministic finite automaton") (NFA for short) and encoding its transition function into the definitions of these nonterminals —

A  ← 'x' B / 'x' C / 'y' D

is effectively saying "from state A transition to state B or C if the next character is x, or to state D if the next character is y". It would not make use of the parsing expression variants of the repetition operations.

For accepting states of the NFA, the definition of the nonterminal should be surrounded by `?`. Concerning the entry states of the NFA, they should all be listed, separated by `/`, in the definition of the starting non-terminal.

Note that while it's possible to transform a regular expression into a [_deterministic_ finite automaton](https://en.wikipedia.org/wiki/Deterministic_finite_automaton "Deterministic finite automaton") (DFA for short) instead of an NFA, this should be _avoided_ because the DFA equivalent of a regular expression can be exponentially larger. In fact, there is a sequence of regular expressions for which all of the DFA equivalents are exponentially larger.

### Compared to context-free grammars

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=15 "Edit section: Compared to context-free grammars")]

PEGs can comfortably be given in terms of characters, whereas [context-free grammars](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar") (CFGs) are usually given in terms of tokens, thus requiring an extra step of tokenisation in front of parsing proper.[[9]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-9) An advantage of not having a separate tokeniser is that different parts of the language (for example embedded [mini-languages](https://en.wikipedia.org/wiki/Domain-specific_language "Domain-specific language")) can easily have different tokenisation rules.

In the strict formal sense, PEGs are likely incomparable to CFGs, but practically there are many things that PEGs can do which pure CFGs cannot, whereas it is difficult to come up with examples of the contrary. In particular PEGs can be crafted to natively resolve ambiguities, such as the "[dangling else](https://en.wikipedia.org/wiki/Dangling_else "Dangling else")" problem in C, C++, and Java, whereas CFG-based parsing often needs a rule outside of the grammar to resolve them. Moreover any PEG can be parsed in linear time by using a packrat parser, as described above, whereas parsing according to a general CFG is asymptotically equivalent[[10]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-10) to [boolean matrix](https://en.wikipedia.org/wiki/Logical_matrix "Logical matrix") multiplication (thus likely between quadratic and cubic time).

One classical example of a formal language which is provably not context-free is the language ![Image 16: {\displaystyle \{a^{n}b^{n}c^{n}:n\geq 0\}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/0eec1a8f2bd960987c4b9fe92d036b03e6fc0ee8): an arbitrary number of ![Image 17: {\displaystyle a}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ffd2487510aa438433a2579450ab2b3d557e5edc)'s are followed by an equal number of ![Image 18: {\displaystyle b}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f11423fbb2e967f986e36804a8ae4271734917c3)'s, which in turn are followed by an equal number of ![Image 19: {\displaystyle c}](https://wikimedia.org/api/rest_v1/media/math/render/svg/86a67b81c2de995bd608d5b2df50cd8cd7d92455)'s. This, too, is a parsing expression language, matched by the grammar:[[5]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-:0-5)

S ← &(A !('a'/'b')) 'a'* B !.
A ← ('a' A 'b')?
B ← ('b' B 'c')?

For `A` to match, the first stretch of ![Image 20: {\displaystyle a}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ffd2487510aa438433a2579450ab2b3d557e5edc)'s must be followed by exactly the same number of ![Image 21: {\displaystyle b}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f11423fbb2e967f986e36804a8ae4271734917c3)'s and no more, and in addition `B` has to match where the ![Image 22: {\displaystyle a}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ffd2487510aa438433a2579450ab2b3d557e5edc)'s switch to ![Image 23: {\displaystyle b}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f11423fbb2e967f986e36804a8ae4271734917c3)'s, which means those ![Image 24: {\displaystyle b}](https://wikimedia.org/api/rest_v1/media/math/render/svg/f11423fbb2e967f986e36804a8ae4271734917c3)'s are followed by an equal number of ![Image 25: {\displaystyle c}](https://wikimedia.org/api/rest_v1/media/math/render/svg/86a67b81c2de995bd608d5b2df50cd8cd7d92455)'s.

PEG parsing is typically carried out via _packrat parsing_, which uses [memoization](https://en.wikipedia.org/wiki/Memoization "Memoization")[[11]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-11)[[12]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-12) to eliminate redundant parsing steps. Packrat parsing requires internal storage proportional to the total input size, rather than to the depth of the parse tree as with LR parsers. Whether this is a significant difference depends on circumstances; if parsing is a service provided as a [function](https://en.wikipedia.org/wiki/Function_(computer_programming) "Function (computer programming)") then the parser will have stored the full parse tree up until returning it, and already that parse tree will typically be of size proportional to the total input size. If parsing is instead provided as a [generator](https://en.wikipedia.org/wiki/Generator_(computer_programming) "Generator (computer programming)") then one might get away with only keeping parts of the parse tree in memory, but the feasibility of this depends on the grammar. A parsing expression grammar can be designed so that only after consuming the full input will the parser discover that it needs to backtrack to the beginning,[[13]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-13) which again could require storage proportional to total input size.

For recursive grammars and some inputs, the depth of the parse tree can be proportional to the input size,[[14]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-14) so both an LR parser and a packrat parser will appear to have the same worst-case asymptotic performance. However, in many domains, for example hand-written [source code](https://en.wikipedia.org/wiki/Source_code "Source code"), the expression nesting depth has an effectively constant bound quite independent of the length of the program, because expressions nested beyond a certain depth tend to get [refactored](https://en.wikipedia.org/wiki/Refactor "Refactor"). When it is not necessary to keep the full parse tree, a more accurate analysis would take the depth of the parse tree into account separately from the input size.[[15]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-15)

### Computational model

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=18 "Edit section: Computational model")]

In order to attain linear overall complexity, the storage used for memoization must furthermore provide [amortized constant time](https://en.wikipedia.org/wiki/Amortized_analysis "Amortized analysis") access to individual data items memoized. In practice that is no problem—for example a dynamically sized [hash table](https://en.wikipedia.org/wiki/Hash_table "Hash table") attains this—but that makes use of [pointer](https://en.wikipedia.org/wiki/Pointer_(computer_programming) "Pointer (computer programming)") arithmetic, so it presumes having a [random-access machine](https://en.wikipedia.org/wiki/Random-access_machine "Random-access machine"). Theoretical discussions of data structures and algorithms have an unspoken tendency to presume a more restricted model (possibly that of [lambda calculus](https://en.wikipedia.org/wiki/Lambda_calculus "Lambda calculus"), possibly that of [Scheme](https://en.wikipedia.org/wiki/Scheme_(programming_language) "Scheme (programming language)")), where a sparse table rather has to be built using trees, and data item access is not constant time. Traditional parsing algorithms such as the [LL parser](https://en.wikipedia.org/wiki/LL_parser "LL parser") are not affected by this, but it becomes a penalty for the reputation of packrat parsers: they rely on operations of seemingly ill repute.

Viewed the other way around, this says packrat parsers tap into computational power readily available in real life systems, that older parsing algorithms do not understand to employ.

### Indirect left recursion

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=19 "Edit section: Indirect left recursion")]

A PEG is called _well formed_[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1) if it contains no _[left-recursive](https://en.wikipedia.org/wiki/Left\_recursion "Left recursion")_ rules, i.e., rules that allow a nonterminal to expand to an expression in which the same nonterminal occurs as the leftmost symbol. For a left-to-right top-down parser, such rules cause infinite regress: parsing will continually expand the same nonterminal without moving forward in the string. Therefore, to allow packrat parsing, left recursion must be eliminated.

#### Practical significance

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=20 "Edit section: Practical significance")]

Direct recursion, be that left or right, is important in context-free grammars, because there recursion is the only way to describe repetition:

Sum   → Term | Sum '+' Term | Sum '-' Term
Args  → Arg | Arg ',' Args

People trained in using context-free grammars often come to PEGs expecting to use the same idioms, but parsing expressions can do repetition without recursion:

Sum   ← Term ( '+' Term / '-' Term )*
Args  ← Arg ( ',' Arg )*

A difference lies in the [abstract syntax trees](https://en.wikipedia.org/wiki/Abstract_syntax_tree "Abstract syntax tree") generated: with recursion each `Sum` or `Args` can have at most two children, but with repetition there can be arbitrarily many. If later stages of processing require that such lists of children are recast as trees with bounded [degree](https://en.wikipedia.org/wiki/Degree_(graph_theory) "Degree (graph theory)"), for example microprocessor instructions for addition typically only allow two operands, then properties such as [left-associativity](https://en.wikipedia.org/wiki/Left-associative "Left-associative") would be imposed after the PEG-directed parsing stage.

Therefore left-recursion is practically less likely to trouble a PEG packrat parser than, say, an LL(k) context-free parser, unless one insists on using context-free idioms. However, not all cases of recursion are about repetition.

#### Non-repetition left-recursion

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=21 "Edit section: Non-repetition left-recursion")]

For example, in the arithmetic grammar above, it could seem tempting to express operator precedence as a matter of ordered choice—`Sum / Product / Value` would mean first try viewing as `Sum` (since we parse top–down), second try viewing as `Product`, and only third try viewing as `Value`—rather than via nesting of definitions. This (non-well-formed) grammar seeks to keep precedence order only in one line:

Value   ← [0-9.]+ / '(' Expr ')'
Product ← Expr (('*' / '/') Expr)+
Sum     ← Expr (('+' / '-') Expr)+
Expr    ← Sum / Product / Value

Unfortunately matching an `Expr` requires testing if a `Sum` matches, while matching a `Sum` requires testing if an `Expr` matches. Because the term appears in the leftmost position, these rules make up a [circular definition](https://en.wikipedia.org/wiki/Circular_definition "Circular definition") that cannot be resolved. (Circular definitions that can be resolved exist—such as in the original formulation from the first example—but such definitions are required not to exhibit pathological recursion.) However, left-recursive rules can always be rewritten to eliminate left-recursion.[[2]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-pegs-2)[[16]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-AhoSethiUllman_1986-16) For example, the following left-recursive CFG rule:

string-of-a ← string-of-a 'a' | 'a'

can be rewritten in a PEG using the plus operator:

string-of-a ← 'a'+

The process of rewriting [_indirectly_ left-recursive](https://en.wikipedia.org/wiki/Left_recursion#Indirect_left_recursion "Left recursion") rules is complex in some packrat parsers, especially when semantic actions are involved.

With some modification, traditional packrat parsing can support direct left recursion,[[6]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-ford02-6)[[17]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-warth08-17)[[18]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-ruediste09-18) but doing so results in a loss of the linear-time parsing property[[17]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-warth08-17) which is generally the justification for using PEGs and packrat parsing in the first place. Only the [OMeta](https://en.wikipedia.org/wiki/OMeta "OMeta") parsing algorithm[[17]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-warth08-17) supports full direct and indirect left recursion without additional attendant complexity (but again, at a loss of the linear time complexity), whereas all [GLR parsers](https://en.wikipedia.org/wiki/GLR_parser "GLR parser") support left recursion.

## Unexpected behaviour

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=22 "Edit section: Unexpected behaviour")]

A common first impression of PEGs is that they look like CFGs with certain convenience features—repetition operators `*+?` as in regular expressions and lookahead predicates `&!`—plus ordered choice for disambiguation. This understanding can be sufficient when one's goal is to create a parser for a language, but it is not sufficient for more theoretical discussions of the computational power of parsing expressions. In particular the [nondeterminism](https://en.wikipedia.org/wiki/Nondeterministic_Turing_machine "Nondeterministic Turing machine") inherent in the unordered choice `|` of context-free grammars makes it very different from the deterministic ordered choice `/`.

### The midpoint problem

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=23 "Edit section: The midpoint problem")]

PEG packrat parsers cannot recognize some unambiguous nondeterministic CFG rules, such as the following:[[2]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-pegs-2)

S ← 'x' S 'x' | 'x'

Neither [LL(k)](https://en.wikipedia.org/wiki/LL(k) "LL(k)") nor LR(k) parsing algorithms are capable of recognizing this example. However, this grammar can be used by a general CFG parser like the [CYK algorithm](https://en.wikipedia.org/wiki/CYK_algorithm "CYK algorithm"). However, the _language_ in question can be recognised by all these types of parser, since it is in fact a regular language (that of strings of an odd number of x's).

It is instructive to work out exactly what a PEG parser does when attempting to match

S ← 'x' S 'x' / 'x'

against the string `xxxxxq`. As expected, it recursively tries to match the nonterminal `S` at increasing positions in this string, until failing the match against the `q`, and after that begins to backtrack. This goes as follows:

Position:  123456
  String:  xxxxxq
 Results:       ↑ Pos.6: Neither branch of S matches
               ↑ Pos.5: First branch of S fails, second branch succeeds, yielding match of length 1.
              ↑ Pos.4: First branch of S fails, second branch succeeds, yielding match of length 1.
             ↑ Pos.3: First branch of S succeeds, yielding match of length 3.
            ↑ Pos.2: First branch of S fails, because after the S match at 3 comes a q.
              Second branch succeeds, yielding match of length 1.
           ↑ Pos.1: First branch of S succeeds, yielding match of length 3.
Matching against a parsing expression is [greedy](https://en.wikipedia.org/wiki/Greedy_algorithm "Greedy algorithm"), in the sense that the first success encountered is the only one considered. Even if locally the choices are ordered longest first, there is no guarantee that this greedy matching will find the globally longest match.

### Ambiguity detection and influence of rule order on language that is matched

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=24 "Edit section: Ambiguity detection and influence of rule order on language that is matched")]

LL(k) and LR(k) parser generators will fail to complete when the input grammar is ambiguous. This is a feature in the common case that the grammar is intended to be unambiguous but is defective. A PEG parser generator will resolve unintended ambiguities earliest-match-first, which may be arbitrary and lead to surprising parses.

The ordering of productions in a PEG grammar affects not only the resolution of ambiguity, but also the _language matched_. For example, consider the first PEG example in Ford's paper[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1) (example rewritten in pegjs.org/online notation, and labelled ⁠![Image 26: {\displaystyle G_{1}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/e6ea4f4668b8334c8a7d3d284b0fd22131ef5f52)⁠ and ⁠![Image 27: {\displaystyle G_{2}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/645011b0c6933a02f5f7d84624f78220d747427e)⁠):

Ford notes that _The second alternative in the latter PEG rule will never succeed because the first choice is always taken if the input string ... begins with 'a'._.[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1) Specifically, ⁠![Image 28: {\displaystyle L(G_{1})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/a3a1fea2d864551e5e5bf2a5dc3d6286a1539690)⁠ (i.e., the language matched by ⁠![Image 29: {\displaystyle G_{1}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/e6ea4f4668b8334c8a7d3d284b0fd22131ef5f52)⁠) includes the input "ab", but ⁠![Image 30: {\displaystyle L(G_{2})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4184a07f188b24b2aa85879206dbf280cbf48db2)⁠ does not. Thus, adding a new option to a PEG grammar can _remove_ strings from the language matched, e.g. ⁠![Image 31: {\displaystyle G_{2}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/645011b0c6933a02f5f7d84624f78220d747427e)⁠ is the addition of a rule to the single-production grammar`A = "a" "b"`, which contains a string not matched by ⁠![Image 32: {\displaystyle G_{2}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/645011b0c6933a02f5f7d84624f78220d747427e)⁠. Furthermore, constructing a grammar to match ⁠![Image 33: {\displaystyle L(G_{1})\cup L(G_{2})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/8e49c0343a4f9bf2c00a24a4fbbb87b38ca0584c)⁠ from PEG grammars ⁠![Image 34: {\displaystyle G_{1}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/e6ea4f4668b8334c8a7d3d284b0fd22131ef5f52)⁠ and ⁠![Image 35: {\displaystyle G_{2}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/645011b0c6933a02f5f7d84624f78220d747427e)⁠ is not always a trivial task. This is in stark contrast to CFG's, in which the addition of a new production cannot remove strings (though, it can introduce problems in the form of ambiguity), and a (potentially ambiguous) grammar for ⁠![Image 36: {\displaystyle L(G_{1})\cup L(G_{2})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/8e49c0343a4f9bf2c00a24a4fbbb87b38ca0584c)⁠ can be constructed

S → start(G1) | start(G2)

## Theory of parsing expression grammars

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=25 "Edit section: Theory of parsing expression grammars")]

It is an [open problem](https://en.wikipedia.org/wiki/Open_problem "Open problem") to give a concrete example of a context-free language which cannot be recognized by a parsing expression grammar.[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1) In particular, it is open whether a parsing expression grammar can recognize the language of palindromes.[[19]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-19)

The class of parsing expression languages is closed under set intersection and complement, thus also under set union.[[1]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-For04-1):Sec.3.4

### Undecidability of emptiness

[[edit](https://en.wikipedia.org/w/index.php?title=Parsing_expression_grammar&action=edit&section=26 "Edit section: Undecidability of emptiness")]

In stark contrast to the case for context-free grammars, it is not possible to generate elements of a parsing expression language from its grammar. Furthermore, it is algorithmically [undecidable](https://en.wikipedia.org/wiki/Undecidable_problem "Undecidable problem") whether the language recognized by a parsing expression grammar is empty. One reason for this is that any instance of the [Post correspondence problem](https://en.wikipedia.org/wiki/Post_correspondence_problem "Post correspondence problem") reduces to an instance of the problem of deciding whether a parsing expression language is empty.

Recall that an instance of the Post correspondence problem consists of a list ![Image 37: {\displaystyle (\alpha _{1},\beta _{1}),(\alpha _{2},\beta _{2}),\dotsc ,(\alpha _{n},\beta _{n})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/8cf3fe3e7bc402f12a6235614efc0f86e290de29) of pairs of strings (of terminal symbols). The problem is to determine whether there exists a sequence ![Image 38: {\displaystyle \{k_{i}\}_{i=1}^{m}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/d721fc3c4c38e487c59c818aecdbed2acd3f9b75) of indices in the range ![Image 39: {\displaystyle \{1,\dotsc ,n\}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/6c266f6754cf30ea783ecc0db3b4b9ae92a1badb) such that ![Image 40: {\displaystyle \alpha _{k_{1}}\alpha _{k_{2}}\dotsb \alpha _{k_{m}}=\beta _{k_{1}}\beta _{k_{2}}\dotsb \beta _{k_{m}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ed7e43c2e5e0a7cde9df150d753e0d7fac3070d0). To [reduce](https://en.wikipedia.org/wiki/Reduction_(complexity) "Reduction (complexity)") this to a parsing expression grammar, let ![Image 41: {\displaystyle \gamma _{0},\gamma _{1},\dotsc ,\gamma _{n}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/ade6abc449a4d10a5881b4cb740a9327a3cdf087) be arbitrary pairwise distinct equally long strings of terminal symbols (already with ![Image 42: {\displaystyle 2}](https://wikimedia.org/api/rest_v1/media/math/render/svg/901fc910c19990d0dbaaefe4726ceb1a4e217a0f) distinct symbols in the terminal symbol alphabet, length ![Image 43: {\displaystyle \lceil \log _{2}(n+1)\rceil }](https://wikimedia.org/api/rest_v1/media/math/render/svg/2efef79179b4f80a76a778f3e08d40e7d47228d3) suffices) and consider the parsing expression grammar ![Image 44: {\displaystyle {\begin{aligned}S&\leftarrow \&(A\,!.)\&(B\,!.)(\gamma _{1}/\dotsb /\gamma _{n})^{+}\gamma _{0}\\A&\leftarrow \gamma _{0}/\gamma _{1}A\alpha _{1}/\dotsb /\gamma _{n}A\alpha _{n}\\B&\leftarrow \gamma _{0}/\gamma _{1}B\beta _{1}/\dotsb /\gamma _{n}B\beta _{n}\end{aligned}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/b997fab3ccb4a63d0987d28841fb568945c2f76d) Any string matched by the nonterminal ![Image 45: {\displaystyle A}](https://wikimedia.org/api/rest_v1/media/math/render/svg/7daff47fa58cdfd29dc333def748ff5fa4c923e3) has the form ![Image 46: {\displaystyle \gamma _{k_{m}}\dotsb \gamma _{k_{2}}\gamma _{k_{1}}\gamma _{0}\alpha _{k_{1}}\alpha _{k_{2}}\dotsb \alpha _{k_{m}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/6fbf9afbf72965aa98770a193cf495bca021755d) for some indices ![Image 47: {\displaystyle k_{1},k_{2},\dotsc ,k_{m}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/e88073db1787e5b9b76078fd83747cf6818a8053). Likewise any string matched by the nonterminal ![Image 48: {\displaystyle B}](https://wikimedia.org/api/rest_v1/media/math/render/svg/47136aad860d145f75f3eed3022df827cee94d7a) has the form ![Image 49: {\displaystyle \gamma _{k_{m}}\dotsb \gamma _{k_{2}}\gamma _{k_{1}}\gamma _{0}\beta _{k_{1}}\beta _{k_{2}}\dotsb \beta _{k_{m}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/c218b199ee5103eec6b29868a0920e0f67927088). Thus any string matched by ![Image 50: {\displaystyle S}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4611d85173cd3b508e67077d4a1252c9c05abca2) will have the form ![Image 51: {\displaystyle \gamma _{k_{m}}\dotsb \gamma _{k_{2}}\gamma _{k_{1}}\gamma _{0}\rho }](https://wikimedia.org/api/rest_v1/media/math/render/svg/458e76e1ce9a3f34dd33b78c5439450a405bbff0) where ![Image 52: {\displaystyle \rho =\alpha _{k_{1}}\alpha _{k_{2}}\dotsb \alpha _{k_{m}}=\beta _{k_{1}}\beta _{k_{2}}\dotsb \beta _{k_{m}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/6f3ce86bcec07bfc854c9ea6148c2ec75176cb12).

*   [Python](https://en.wikipedia.org/wiki/Python_(programming_language) "Python (programming language)")[reference implementation](https://en.wikipedia.org/wiki/Reference_implementation "Reference implementation")[CPython](https://en.wikipedia.org/wiki/CPython "CPython") introduced a PEG parser in version 3.9 as an alternative to the [LL(1) parser](https://en.wikipedia.org/wiki/LL_parser "LL parser") and uses just PEG from version 3.10.[[20]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-20)

*   The [jq programming language](https://en.wikipedia.org/wiki/Jq_(programming_language)#Parsing_Expression_Grammars "Jq (programming language)") uses a formalism closely related to PEG.[_[citation needed](https://en.wikipedia.org/wiki/Wikipedia:Citation\_needed "Wikipedia:Citation needed")_]

*   The [Lua](https://en.wikipedia.org/wiki/Lua_(programming_language) "Lua (programming language)") authors created [LPeg](https://www.inf.puc-rio.br/~roberto/lpeg/), a [pattern-matching](https://en.wikipedia.org/wiki/Pattern-matching "Pattern-matching") library that uses PEG instead of [regular expressions](https://en.wikipedia.org/wiki/Regular_expressions "Regular expressions"),[[21]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-21) as well as the [re](https://www.inf.puc-rio.br/~roberto/lpeg/re.html) module which implements a regular-expression-like syntax utilizing the LPeg library.[[22]](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_note-22)

*   [Boolean grammar](https://en.wikipedia.org/wiki/Boolean_grammar "Boolean grammar")
*   [Compiler Description Language](https://en.wikipedia.org/wiki/Compiler_Description_Language "Compiler Description Language") (CDL)
*   [Formal grammar](https://en.wikipedia.org/wiki/Formal_grammar "Formal grammar")
*   [Regular expression](https://en.wikipedia.org/wiki/Regular_expression "Regular expression")
*   [Top-down parsing language](https://en.wikipedia.org/wiki/Top-down_parsing_language "Top-down parsing language")
*   [Comparison of parser generators](https://en.wikipedia.org/wiki/Comparison_of_parser_generators "Comparison of parser generators")
*   [Parser combinator](https://en.wikipedia.org/wiki/Parser_combinator "Parser combinator")

1.   [1](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-0)[2](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-1)[3](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-2)[4](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-3)[5](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-4)[6](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-5)[7](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-6)[8](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-7)[9](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-8)[10](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-For04_1-9)Ford, Bryan (January 2004). ["Parsing Expression Grammars: A Recognition Based Syntactic Foundation"](https://bford.info/pub/lang/peg.pdf)(PDF). _Proceedings of the 31st ACM SIGPLAN-SIGACT Symposium on Principles of Programming Languages_. [ACM](https://en.wikipedia.org/wiki/Association_for_Computing_Machinery "Association for Computing Machinery"). pp.111–122. [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1145/964001.964011](https://doi.org/10.1145%2F964001.964011). [ISBN](https://en.wikipedia.org/wiki/ISBN_(identifier) "ISBN (identifier)")[1-58113-729-X](https://en.wikipedia.org/wiki/Special:BookSources/1-58113-729-X "Special:BookSources/1-58113-729-X").
2.   [1](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-pegs_2-0)[2](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-pegs_2-1)[3](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-pegs_2-2)Ford, Bryan (September 2002). ["Packrat parsing: simple, powerful, lazy, linear time, functional pearl"](http://pdos.csail.mit.edu/~baford/packrat/icfp02/packrat-icfp02.pdf)(PDF). _ACM SIGPLAN Notices_. **37** (9). [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1145/583852.581483](https://doi.org/10.1145%2F583852.581483).
3.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-3)Sirthias, Mathias. ["Parboiled: Rule Construction in Java"](https://github.com/sirthias/parboiled/wiki/Rule-Construction-in-Java). _[GitHub](https://en.wikipedia.org/wiki/GitHub "GitHub")_. Retrieved 13 January 2024.
4.   [1](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-ptKupries_4-0)[2](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-ptKupries_4-1)Kupries, Andreas. ["pt::peg_language - PEG Language Tutorial"](https://core.tcl-lang.org/tcllib/doc/tcllib-1-21/embedded/md/tcllib/files/modules/pt/pt_peg_language.md). _Tcl Library Source Code_. Retrieved 14 January 2024.
5.   [1](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-:0_5-0)[2](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-:0_5-1)Martens, Jan (January 23, 2017). [_Parsing expression grammars, constructing a linear-time parser_](https://www.cs.ru.nl/bachelors-theses/2017/Jan_Martens___s348435___Parsing-expression-grammars-constructing-a-linear-time-parser.pdf)(PDF) (Bachelor thesis). Radboud University. Retrieved 2026-03-13.
6.   [1](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-ford02_6-0)[2](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-ford02_6-1)[3](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-ford02_6-2)Ford, Bryan (September 2002). [_Packrat Parsing: a Practical Linear-Time Algorithm with Backtracking_](http://pdos.csail.mit.edu/~baford/packrat/thesis) (Thesis). Massachusetts Institute of Technology. Retrieved 2007-07-27.
7.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-merritt01_7-0)Merritt, Doug (November 1993). ["Transparent Recursive Descent"](http://compilers.iecc.com/comparch/article/93-11-012). Usenet group comp.compilers. Retrieved 2009-09-04.
8.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-Hut20_8-0)Hutchison, Luke A. D. (2020). "Pika parsing: parsing in reverse solves the left recursion and error recovery problems". [arXiv](https://en.wikipedia.org/wiki/ArXiv_(identifier) "ArXiv (identifier)"):[2005.06444](https://arxiv.org/abs/2005.06444) [[cs.PL](https://arxiv.org/archive/cs.PL)].
9.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-9)CFGs _can_ be used to describe the syntax of common programming languages down to the character level, but doing so is rather cumbersome, because the standard tokenisation rule that a token consists of the longest consecutive sequence of characters of the same kind does not mesh well with the nondeterministic side of CFGs. To formalise that whitespace between two adjacent tokens is mandatory if the characters on both sides of the token boundary are letters, but optional if they are non-letters, a CFG needs multiple variants of most nonterminals, to keep track of what kind of character has to be at the boundary. If there are ![Image 53: {\displaystyle 3}](https://wikimedia.org/api/rest_v1/media/math/render/svg/991e33c6e207b12546f15bdfee8b5726eafbbb2f) different kinds of non-whitespace characters, that adds up to ![Image 54: {\displaystyle 3^{2}=9}](https://wikimedia.org/api/rest_v1/media/math/render/svg/6ce3bb0717e9aa3fd7c54d6676a7a7fe15e78e66) possible variants per nonterminal — significantly bloating the grammar.
10.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-10)Lee, Lillian (January 2002). "Fast Context-free Grammar Parsing Requires Fast Boolean Matrix Multiplication". _J. ACM_. **49** (1): 1–15. [arXiv](https://en.wikipedia.org/wiki/ArXiv_(identifier) "ArXiv (identifier)"):[cs/0112018](https://arxiv.org/abs/cs/0112018). [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1145/505241.505242](https://doi.org/10.1145%2F505241.505242).
11.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-11)Ford, Bryan. ["The Packrat Parsing and Parsing Expression Grammars Page"](https://bford.info/packrat/). _BFord.info_. Retrieved 23 Nov 2010.
12.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-12)Jelliffe, Rick (10 March 2010). ["What is a Packrat Parser? What are Brzozowski Derivatives?"](https://web.archive.org/web/20110728124552/http://broadcast.oreilly.com/2010/03/what-is-a-packrat-parser-what.html). Archived from [the original](http://broadcast.oreilly.com/2010/03/what-is-a-packrat-parser-what.html) on 28 July 2011.
13.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-13)For example, there could at the very end of input be a directive to the effect that “in this file, comma is a [decimal separator](https://en.wikipedia.org/wiki/Decimal_separator "Decimal separator"), so all those function calls f(3,14*r) you thought had two arguments? They don't. Now go back to the start of input and parse it all again.” Arguably that would be a poor design of the input language, but the point is that parsing expression grammars are powerful enough to handle this, purely as a matter of syntax.
14.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-14)for example, the LISP expression (x (x (x (x ....))))
15.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-15)This is similar to a situation which arises in [graph algorithms](https://en.wikipedia.org/wiki/Graph_algorithms "Graph algorithms"): the [Bellman–Ford algorithm](https://en.wikipedia.org/wiki/Bellman%E2%80%93Ford_algorithm "Bellman–Ford algorithm") and [Floyd–Warshall algorithm](https://en.wikipedia.org/wiki/Floyd%E2%80%93Warshall_algorithm "Floyd–Warshall algorithm") appear to have the same running time (![Image 55: {\displaystyle O(|V|^{3})}](https://wikimedia.org/api/rest_v1/media/math/render/svg/04ad8b53a2cea864c6d746895cc7397971f72912)) if only the number of vertices is considered. However, a more precise analysis which accounts for the number of edges as a separate parameter assigns the [Bellman–Ford algorithm](https://en.wikipedia.org/wiki/Bellman%E2%80%93Ford_algorithm "Bellman–Ford algorithm") a time of ![Image 56: {\displaystyle O(|V|*|E|)}](https://wikimedia.org/api/rest_v1/media/math/render/svg/6a4bbdb7c1037fe2c9ce73f21f48508438e8fdd9), which is quadratic for sparse graphs with ![Image 57: {\displaystyle |E|\in O(|V|)}](https://wikimedia.org/api/rest_v1/media/math/render/svg/dd72d26408256c583a5a7f9aa4c91eac7d786ef9).
16.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-AhoSethiUllman_1986_16-0)Aho, A.V.; Sethi, R.; Ullman, J.D. (1986). [_Compilers: Principles, Techniques, and Tools_](https://archive.org/details/compilersprincip0000ahoa/). Boston, MA, USA: [Addison-Wesley Longman](https://en.wikipedia.org/wiki/Addison-Wesley_Longman "Addison-Wesley Longman"). [ISBN](https://en.wikipedia.org/wiki/ISBN_(identifier) "ISBN (identifier)")[0-201-10088-6](https://en.wikipedia.org/wiki/Special:BookSources/0-201-10088-6 "Special:BookSources/0-201-10088-6").
17.   [1](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-warth08_17-0)[2](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-warth08_17-1)[3](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-warth08_17-2)Warth, Alessandro; Douglass, James R.; Millstein, Todd (January 2008). ["Packrat Parsers Can Support Left Recursion"](http://www.vpri.org/pdf/tr2007002_packrat.pdf)(PDF). _Proceedings of the 2008 ACM SIGPLAN symposium on Partial evaluation and semantics-based program manipulation_. PEPM '08. [ACM](https://en.wikipedia.org/wiki/Association_for_Computing_Machinery "Association for Computing Machinery"). pp.103–110. [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1145/1328408.1328424](https://doi.org/10.1145%2F1328408.1328424). [ISBN](https://en.wikipedia.org/wiki/ISBN_(identifier) "ISBN (identifier)")[9781595939777](https://en.wikipedia.org/wiki/Special:BookSources/9781595939777 "Special:BookSources/9781595939777"). Retrieved 2008-10-02.
18.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-ruediste09_18-0)Steinmann, Ruedi (March 2009). ["Handling Left Recursion in Packrat Parsers"](https://web.archive.org/web/20110706232049/http://n.ethz.ch/~ruediste/packrat.pdf)(PDF). _n.ethz.ch_. Archived from [the original](http://n.ethz.ch/~ruediste/packrat.pdf)(PDF) on 2011-07-06.
19.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-19)Loff, Bruno; Moreira, Nelma; Reis, Rogério (2020-02-14). "The computational power of parsing expression grammars". [arXiv](https://en.wikipedia.org/wiki/ArXiv_(identifier) "ArXiv (identifier)"):[1902.08272](https://arxiv.org/abs/1902.08272) [[cs.FL](https://arxiv.org/archive/cs.FL)].
20.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-20)["PEP 617 – New PEG parser for CPython"](https://peps.python.org/pep-0617/). _peps.python.org_. Retrieved 2023-01-16.
21.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-21)Ierusalimschy, Roberto (10 March 2009). ["A text pattern-matching tool based on Parsing Expression Grammars"](https://onlinelibrary.wiley.com/doi/10.1002/spe.892). _Software: Practice and Experience_. **39** (3): 221–258. [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1002/spe.892](https://doi.org/10.1002%2Fspe.892). [ISSN](https://en.wikipedia.org/wiki/ISSN_(identifier) "ISSN (identifier)")[0038-0644](https://search.worldcat.org/issn/0038-0644).
22.   [↑](https://en.wikipedia.org/wiki/Parsing_expression_grammar#cite_ref-22)Ierusalimschy, Roberto. ["LPeg.re - Regex syntax for LPEG"](https://www.inf.puc-rio.br/~roberto/lpeg/re.html). _inf.puc-rio.br_.

*   [Converting a string expression into a lambda expression using an expression parser](https://web.archive.org/web/20131103083443/http://mathosproject.com/updates/convert-a-string-expression-into-a-lambda-expression/)
*   [The Packrat Parsing and Parsing Expression Grammars Page](http://bford.info/packrat/)
*   The [constructed language](https://en.wikipedia.org/wiki/Constructed_language "Constructed language")[Lojban](https://en.wikipedia.org/wiki/Lojban "Lojban") has a [fairly large PEG grammar](http://www.digitalkingdom.org/~rlpowell/hobbies/lojban/grammar/) allowing unambiguous parsing of Lojban text.
*   [An illustrative implementation of a PEG in Guile scheme](https://www.gnu.org/software/guile/manual/html_node/PEG-Parsing.html)