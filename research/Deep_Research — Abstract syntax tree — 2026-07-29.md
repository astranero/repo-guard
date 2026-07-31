---
title: "Abstract syntax tree"
type: source
created: "2026-07-29T16:53:18.841090"
source: "https://en.wikipedia.org/wiki/Abstract_syntax_tree"
word_count: 1698
tags: [research-source, web]
anchor_id: "d897b1929"
---
From Wikipedia, the free encyclopedia

For the trees used in linguistics, see [parse tree](https://en.wikipedia.org/wiki/Parse_tree "Parse tree").

[![Image 1](https://upload.wikimedia.org/wikipedia/commons/thumb/c/c7/Abstract_syntax_tree_for_Euclidean_algorithm.svg/500px-Abstract_syntax_tree_for_Euclidean_algorithm.svg.png)](https://en.wikipedia.org/wiki/File:Abstract_syntax_tree_for_Euclidean_algorithm.svg)

An abstract syntax tree for the following code for the [Euclidean algorithm](https://en.wikipedia.org/wiki/Euclidean_algorithm "Euclidean algorithm"):

while b != 0:
    if a > b:
        a := a - b
    else:
        b := b - a
return a

An **abstract syntax tree** (**AST**) is a data structure used in [computer science](https://en.wikipedia.org/wiki/Computer_science "Computer science") to represent the structure of a program or code snippet. It is a [tree](https://en.wikipedia.org/wiki/Tree_(data_structure) "Tree (data structure)") representation of the [abstract syntactic](https://en.wikipedia.org/wiki/Abstract_syntax "Abstract syntax") structure of text (often [source code](https://en.wikipedia.org/wiki/Source_code "Source code")) written in a [formal language](https://en.wikipedia.org/wiki/Formal_language "Formal language"). Each node of the tree denotes a construct occurring in the text. It is sometimes called just a **syntax tree**.

The syntax is "abstract" in the sense that it does not represent every detail appearing in the real syntax, but rather just the structural or content-related details. For instance, grouping [parentheses](https://en.wikipedia.org/wiki/Bracket#Parentheses "Bracket") are implicit in the tree structure, so these do not have to be represented as separate nodes. Likewise, a syntactic construct like an if-condition-then statement may be denoted by means of a single node with three branches.

This distinguishes abstract syntax trees from concrete syntax trees, traditionally designated [parse trees](https://en.wikipedia.org/wiki/Parse_tree "Parse tree"). Parse trees are typically built by a [parser](https://en.wikipedia.org/wiki/Parser "Parser") during the source code translation and [compiling](https://en.wikipedia.org/wiki/Compiler "Compiler") process. Once built, additional information is added to the AST by means of subsequent processing, e.g., [contextual analysis](https://en.wikipedia.org/wiki/Semantic_analysis_(compilers) "Semantic analysis (compilers)").

Abstract syntax trees are also used in [program analysis](https://en.wikipedia.org/wiki/Program_analysis "Program analysis") and [program transformation](https://en.wikipedia.org/wiki/Program_transformation "Program transformation") systems.

## Application in compilers

[[edit](https://en.wikipedia.org/w/index.php?title=Abstract_syntax_tree&action=edit&section=1 "Edit section: Application in compilers")]

Abstract syntax trees are [data structures](https://en.wikipedia.org/wiki/Data_structures "Data structures") widely used in [compilers](https://en.wikipedia.org/wiki/Compilers "Compilers") to represent the structure of program code. An AST is usually the result of the [syntax analysis](https://en.wikipedia.org/wiki/Syntax_analysis "Syntax analysis") phase of a compiler. It often serves as an intermediate representation of the program through several stages that the compiler requires, and has a strong effect on the final output of the compiler.

An AST has several properties that aid in the additional steps of the compilation process:

*   An AST can be edited and enhanced with information such as properties and annotations for every element it contains. Such editing and annotation is impossible with the source code of a program, since it would imply changing it.
*   Compared to the [source code](https://en.wikipedia.org/wiki/Source_code "Source code"), an AST does not include nonessential punctuation and delimiters (braces, semicolons, parentheses, etc.).
*   An AST usually contains extra information about the program, due to the consecutive stages of analysis by the compiler. For example, it may store the position of each element in the source code, allowing the compiler to print useful error messages.

Languages are often [ambiguous](https://en.wikipedia.org/wiki/Syntactic_ambiguity "Syntactic ambiguity") by nature. In order to avoid this ambiguity, programming languages are often specified as a [context-free grammar](https://en.wikipedia.org/wiki/Context-free_grammar "Context-free grammar") (CFG). However, there are often aspects of programming languages that a CFG can't express, but are part of the language and are documented in its specification. These are details that require a context to determine their validity and behavior. For example, if a language allows new types to be declared, a CFG cannot predict the names of such types nor the way in which they should be used. Even if a language has a predefined set of types, enforcing proper usage usually requires some context. Another example is [duck typing](https://en.wikipedia.org/wiki/Duck_typing "Duck typing"), where the type of an element can change depending on context. [Operator overloading](https://en.wikipedia.org/wiki/Operator_overloading "Operator overloading") is yet another case where correct usage and final function are context-dependent.

The design of an AST is often closely linked with the design of a compiler and its expected features.

Core requirements include the following:

*   Variable types must be preserved, as well as the location of each declaration in source code.
*   The order of executable statements must be explicitly represented and well defined.
*   Left and right components of binary operations must be stored and correctly identified.
*   Identifiers and their assigned values must be stored for assignment statements.

These requirements can be used to design the data structure for the AST.

Some operations will always require two elements, such as the two terms for addition. However, some language constructs require an arbitrarily large number of children, such as argument lists passed to programs from the [command shell](https://en.wikipedia.org/wiki/Command_shell "Command shell"). As a result, an AST used to represent code written in such a language has to also be flexible enough to allow for the quick addition of an unknown quantity of children.

To support compiler verification it should be possible to unparse an AST into source code form. The source code produced should be sufficiently similar to the original in appearance and identical in execution, upon recompilation. The AST is used intensively during [semantic analysis](https://en.wikipedia.org/wiki/Semantic_analysis_(compilers) "Semantic analysis (compilers)"), where the compiler checks for correct usage of the elements of the program and the language. The compiler also generates [symbol tables](https://en.wikipedia.org/wiki/Symbol_table "Symbol table") based on the AST during semantic analysis. A complete traversal of the tree allows verification of the correctness of the program.

After verifying correctness, the AST serves as the base for [code generation](https://en.wikipedia.org/wiki/Comparison_of_code_generation_tools "Comparison of code generation tools"). The AST is often used to generate an intermediate representation (IR), sometimes called an [intermediate language](https://en.wikipedia.org/wiki/Intermediate_language "Intermediate language"), for the [code generation](https://en.wikipedia.org/wiki/Comparison_of_code_generation_tools "Comparison of code generation tools").

AST differencing, or for short tree differencing, consists of computing the list of differences between two ASTs.[[1]](https://en.wikipedia.org/wiki/Abstract_syntax_tree#cite_note-1)[[2]](https://en.wikipedia.org/wiki/Abstract_syntax_tree#cite_note-2) This list of differences is typically called an edit script. The edit script directly refers to the AST of the code. For instance, an edit action may result in the addition of a new AST node representing a function.

An AST is a powerful abstraction to perform code [clone detection](https://en.wikipedia.org/wiki/Clone_detection "Clone detection").[[3]](https://en.wikipedia.org/wiki/Abstract_syntax_tree#cite_note-3)

Let ![Image 2: {\displaystyle S}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4611d85173cd3b508e67077d4a1252c9c05abca2) be a set of _sorts_, an _arity is a tuple_![Image 3: {\displaystyle (s_{1},\dots ,s_{n},s)}](https://wikimedia.org/api/rest_v1/media/math/render/svg/6783e4d2d516e73d2e970f770ced9c4191a1f7bc), for ![Image 4: {\displaystyle s_{1},\dots ,s_{n},s\in S}](https://wikimedia.org/api/rest_v1/media/math/render/svg/b14ff35367f9eba68a698ba3c55b54e505158971), also written as ![Image 5: {\displaystyle (s_{1},\dots ,s_{n})s}](https://wikimedia.org/api/rest_v1/media/math/render/svg/c2818ded13aa9096997bd1a19d17789b920fb97b). More precisely, ![Image 6: {\displaystyle \mathrm {Arity} (S):=\coprod _{n\in \mathbb {N} }S^{n+1}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/36b80a11757697f38acc88ac679ea069f0b13e2d).

Let ![Image 7: {\displaystyle {\mathcal {O}}=\{{\mathcal {O_{\alpha }}}\}_{\alpha \in \mathrm {Arity} (S)}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/7e115a12dcadd73c2fee64b30d38ac7d164d1b1f) be an ![Image 8: {\displaystyle \mathrm {Arity} (S)}](https://wikimedia.org/api/rest_v1/media/math/render/svg/86a8f7325d0d8ce2756a686210ca2208a52df627)-indexed family of disjoint sets of _operators_. If ![Image 9: {\displaystyle o}](https://wikimedia.org/api/rest_v1/media/math/render/svg/0c1031f61947aa3d1cf3a70ec3e4904df2c3675d) is an operator arity ![Image 10: {\displaystyle (s_{1},\dots ,s_{n})s}](https://wikimedia.org/api/rest_v1/media/math/render/svg/c2818ded13aa9096997bd1a19d17789b920fb97b) we say that ![Image 11: {\displaystyle o}](https://wikimedia.org/api/rest_v1/media/math/render/svg/0c1031f61947aa3d1cf3a70ec3e4904df2c3675d) has sort ![Image 12: {\displaystyle s}](https://wikimedia.org/api/rest_v1/media/math/render/svg/01d131dfd7673938b947072a13a9744fe997e632) and has ![Image 13: {\displaystyle n}](https://wikimedia.org/api/rest_v1/media/math/render/svg/a601995d55609f2d9f5e233e36fbe9ea26011b3b) arguments of sorts ![Image 14: {\displaystyle s_{1},\dots ,s_{n}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4762dfbc741e653099a090f875d5b5b2c87b04b3).

Fix ![Image 15: {\displaystyle S}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4611d85173cd3b508e67077d4a1252c9c05abca2) be a finite set of sorts, and ![Image 16: {\displaystyle {\mathcal {O}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/d6ae2ed4058fb748a183d9ada8aea50a00d0c89f) an ![Image 17: {\displaystyle \mathrm {Arity} (S)}](https://wikimedia.org/api/rest_v1/media/math/render/svg/86a8f7325d0d8ce2756a686210ca2208a52df627)-indexed family of disjoint sets of _operators_. Let ![Image 18: {\displaystyle {\mathcal {X}}=\{{\mathcal {X}}_{s}\}_{s\in S}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/9189f0f027437c89e964da154e1a68755894b310) be an ![Image 19: {\displaystyle S}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4611d85173cd3b508e67077d4a1252c9c05abca2)-indexed family of disjoint sets of variables. The family ![Image 20: {\displaystyle {\mathcal {A}}[{\mathcal {X}}]=\{{\mathcal {A}}[{\mathcal {X}}]_{s}\}_{s\in S}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/896cb8294a45e18cc5bce5f5c53accf42c78f955) of _**abstract syntax trees**_, or _**AST**_ s, is the smallest ![Image 21: {\displaystyle S}](https://wikimedia.org/api/rest_v1/media/math/render/svg/4611d85173cd3b508e67077d4a1252c9c05abca2)-indexed family of disjoint sets closed under the following conditions:

1.   **Variables are ASTs:** if ![Image 22: {\displaystyle x\in {\mathcal {X}}_{s}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/3ae2c444cae920bb00311a466bc991b240246357), then ![Image 23: {\displaystyle x\in {\mathcal {A}}[{\mathcal {X}}]_{s}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/7f4cef26579305d59779f78d98a0dd5cd25346f1).
2.   **Operators combine ASTs:** If ![Image 24: {\displaystyle o}](https://wikimedia.org/api/rest_v1/media/math/render/svg/0c1031f61947aa3d1cf3a70ec3e4904df2c3675d) is an operator of arity ![Image 25: {\displaystyle (s_{1},\dots ,s_{n})s}](https://wikimedia.org/api/rest_v1/media/math/render/svg/c2818ded13aa9096997bd1a19d17789b920fb97b), and ![Image 26: {\displaystyle a_{i}\in {\mathcal {A}}[{\mathcal {X}}]_{s_{i}}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/2fc2facf4e5d2b500199630d00867e10bf439032) for all ![Image 27: {\displaystyle 1\leq i\leq n}](https://wikimedia.org/api/rest_v1/media/math/render/svg/abbe58b9b83f8b6ec0da570e2249323a8930ef1e), then ![Image 28: {\displaystyle o(a_{1};\dots ;a_{n})\in {\mathcal {A}}[{\mathcal {X}}]_{s}}](https://wikimedia.org/api/rest_v1/media/math/render/svg/101bd02174b8684f02123da9320d293fa5157880).

*   [Abstract semantic graph](https://en.wikipedia.org/wiki/Abstract_semantic_graph "Abstract semantic graph") (ASG), also called _term graph_
*   [Composite pattern](https://en.wikipedia.org/wiki/Composite_pattern "Composite pattern")
*   [Control-flow graph](https://en.wikipedia.org/wiki/Control-flow_graph "Control-flow graph")
*   [Directed acyclic graph](https://en.wikipedia.org/wiki/Directed_acyclic_graph "Directed acyclic graph") (DAG)
*   [Document Object Model](https://en.wikipedia.org/wiki/Document_Object_Model "Document Object Model") (DOM)
*   [Expression tree](https://en.wikipedia.org/wiki/Expression_tree "Expression tree")
*   [Extended Backus–Naur form](https://en.wikipedia.org/wiki/Extended_Backus%E2%80%93Naur_form "Extended Backus–Naur form")
*   [Lisp](https://en.wikipedia.org/wiki/Lisp_(programming_language) "Lisp (programming language)"), a family of languages written in trees, with macros to manipulate code trees
*   [Parse tree](https://en.wikipedia.org/wiki/Parse_tree "Parse tree"), also known as _concrete syntax tree_
*   [Semantic resolution tree](https://en.wikipedia.org/wiki/Semantic_resolution_tree "Semantic resolution tree") (SRT)
*   [Shunting-yard algorithm](https://en.wikipedia.org/wiki/Shunting-yard_algorithm "Shunting-yard algorithm")
*   [Syntax (programming languages)](https://en.wikipedia.org/wiki/Syntax_(programming_languages) "Syntax (programming languages)")
*   [Symbol table](https://en.wikipedia.org/wiki/Symbol_table "Symbol table")
*   [TreeDL](https://en.wikipedia.org/wiki/TreeDL "TreeDL")
*   [Abstract Syntax Tree Interpreters](https://en.wikipedia.org/wiki/Interpreter_(computing)#Variations "Interpreter (computing)")

1.   [↑](https://en.wikipedia.org/wiki/Abstract_syntax_tree#cite_ref-1)Fluri, Beat; Wursch, Michael; PInzger, Martin; Gall, Harald (2007). ["Change Distilling:Tree Differencing for Fine-Grained Source Code Change Extraction"](https://dx.doi.org/10.1109/tse.2007.70731). _IEEE Transactions on Software Engineering_. **33** (11): 725–743. [Bibcode](https://en.wikipedia.org/wiki/Bibcode_(identifier) "Bibcode (identifier)"):[2007ITSEn..33..725F](https://ui.adsabs.harvard.edu/abs/2007ITSEn..33..725F). [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1109/tse.2007.70731](https://doi.org/10.1109%2Ftse.2007.70731). [ISSN](https://en.wikipedia.org/wiki/ISSN_(identifier) "ISSN (identifier)")[0098-5589](https://search.worldcat.org/issn/0098-5589). [S2CID](https://en.wikipedia.org/wiki/S2CID_(identifier) "S2CID (identifier)")[13659557](https://api.semanticscholar.org/CorpusID:13659557).
2.   [↑](https://en.wikipedia.org/wiki/Abstract_syntax_tree#cite_ref-2)Falleri, Jean-Rémy; Morandat, Floréal; Blanc, Xavier; Martinez, Matias; Monperrus, Martin (2014). "Fine-grained and accurate source code differencing". [_Proceedings of the 29th ACM/IEEE International Conference on Automated Software Engineering_](https://hal.science/hal-01054552). pp.313–324. [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1145/2642937.2642982](https://doi.org/10.1145%2F2642937.2642982). [ISBN](https://en.wikipedia.org/wiki/ISBN_(identifier) "ISBN (identifier)")[978-1-4503-3013-8](https://en.wikipedia.org/wiki/Special:BookSources/978-1-4503-3013-8 "Special:BookSources/978-1-4503-3013-8").
3.   [↑](https://en.wikipedia.org/wiki/Abstract_syntax_tree#cite_ref-3)Koschke, Rainer; Falke, Raimar; Frenzel, Pierre (2006). ["Clone Detection Using Abstract Syntax Suffix Trees"](https://dx.doi.org/10.1109/wcre.2006.18). _2006 13th Working Conference on Reverse Engineering_. IEEE. pp.253–262. [doi](https://en.wikipedia.org/wiki/Doi_(identifier) "Doi (identifier)"):[10.1109/wcre.2006.18](https://doi.org/10.1109%2Fwcre.2006.18). [ISBN](https://en.wikipedia.org/wiki/ISBN_(identifier) "ISBN (identifier)")[0-7695-2719-1](https://en.wikipedia.org/wiki/Special:BookSources/0-7695-2719-1 "Special:BookSources/0-7695-2719-1"). [S2CID](https://en.wikipedia.org/wiki/S2CID_(identifier) "S2CID (identifier)")[6985484](https://api.semanticscholar.org/CorpusID:6985484).

*   Jones, Joel. ["Abstract Syntax Tree Implementation Idioms"](https://web.archive.org/web/20240721094334/http://hillside.net/plop/plop2003/Papers/Jones-ImplementingASTs.pdf)(PDF). Archived from [the original](http://www.hillside.net/plop/plop2003/Papers/Jones-ImplementingASTs.pdf)(PDF) on 21 July 2024. Retrieved 9 November 2011. (overview of AST implementation in various language families)
*   Neamtiu, Iulian; Foster, Jeffrey S.; Hicks, Michael (May 17, 2005). _Understanding Source Code Evolution Using Abstract Syntax Tree Matching_. MSR'05. Saint Louis, Missouri: ACM. [CiteSeerX](https://en.wikipedia.org/wiki/CiteSeerX_(identifier) "CiteSeerX (identifier)")[10.1.1.88.5815](https://citeseerx.ist.psu.edu/viewdoc/summary?doi=10.1.1.88.5815).
*   Würsch, Michael. [_Improving Abstract Syntax Tree based Source Code Change Detection_](http://www.ifi.uzh.ch/seal/research/tools/archive/changeDetection.html) (Diploma thesis).
*   Lucas, Jason (16 August 2006). ["Thoughts on the Visual C++ Abstract Syntax Tree (AST)"](https://devblogs.microsoft.com/cppblog/thoughts-on-the-visual-c-abstract-syntax-tree-ast/).
*   [Robert Harper](https://en.wikipedia.org/wiki/Robert_Harper_(computer_scientist) "Robert Harper (computer scientist)") (2016). _[Practical Foundations for Programming Languages](https://www.cs.cmu.edu/~rwh/pfpl/) (Second Edition). Cambridge University Press._

*   [AST View](https://www.eclipse.org/jdt/ui/astview/index.php): an [Eclipse](https://en.wikipedia.org/wiki/Eclipse_(software) "Eclipse (software)") plugin to [visualize](https://en.wikipedia.org/wiki/Scientific_visualization "Scientific visualization") a [Java](https://en.wikipedia.org/wiki/Java_(programming_language) "Java (programming language)") abstract syntax tree
*   ["Abstract Syntax Tree and Java Code Manipulation in the Eclipse IDE"](https://www.eclipse.org/articles/Article-JavaCodeManipulation_AST/index.html). _eclipse.org_.
*   ["CAST representation"](http://www.cs.utah.edu/flux/flick/current/doc/guts/gutsch6.html). _cs.utah.edu_.
*   [eli project](https://eli-project.sourceforge.net/elionline/idem_3.html): Abstract Syntax Tree [Unparsing](https://en.wikipedia.org/wiki/Unparsing "Unparsing")
*   ["Architecture-Driven Modernization — ADM: Abstract Syntax Tree Metamodeling — ASTM"](http://www.omg.org/spec/ASTM/). ([OMG](https://en.wikipedia.org/wiki/Object_Management_Group "Object Management Group") standard).
*   [JavaParser](https://javaparser.org/): The JavaParser library provides you with an Abstract Syntax Tree of your Java code. The AST structure then allows you to work with your Java code in an easy programmatic way.
*   [Spoon](https://github.com/INRIA/spoon): A library to analyze, transform, rewrite, and transpile Java source code. It parses source files to build a well-designed AST with powerful analysis and transformation API.
*   [AST Explorer](https://astexplorer.net/): A website to help visualize ASTs in several popular languages such as Go, Python, Java, and JavaScript.