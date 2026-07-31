---
title: "Semantic Code Indexing with AST and Tree-sitter for AI Agents (Part — 1 of 3)"
type: source
created: "2026-07-29T20:42:03.261078"
source: "https://medium.com/@email2dineshkuppan/semantic-code-indexing-with-ast-and-tree-sitter-for-ai-agents-part-1-of-3-eb5237ba687a"
word_count: 1056
tags: [research-source, web]
anchor_id: "deea147bb"
---
Abstract Syntax Tree

Tree Sitter

Ai Agents In Action

Semantic Search

Code Parsing

[![Image 1: Dineshkumar](https://miro.medium.com/v2/da:true/resize:fill:32:32/0*TEP4o-uJVMuJn9CG)](https://medium.com/@email2dineshkuppan?source=post_page---byline--eb5237ba687a---------------------------------------)

5 min read

Oct 1, 2025

## TL;DR

When I used to work on a large **payment service**, one of my biggest challenges wasn’t just writing new code — it was making sense of the mountain of existing code. We were also experimenting with training **LLM-powered agents** using a **Retrieval-Augmented Generation (RAG)** approach, which meant the models needed to “understand” our codebase in order to answer questions, suggest fixes, or explain flows.

That’s when I realized: code is more than text. An AI agent looking at thousands of `.java` ,`.py,`, and other files can’t simply memorize them; it needs structure. It needs to know **_what belongs where_, _what calls what_, and _how each piece fits into the bigger picture_.**

This is exactly where **ASTs** and **Tree-sitter** become critical. Both give structure to raw code, but they do it in different ways:

*   **ASTs** give a distilled view of what the code _means_ — ignoring punctuation, formatting, or braces.
*   **Tree-sitter** keeps the full fidelity of the source — every bracket, colon, and semicolon — so you can link analysis back to the exact source text.

**ASTs vs Tree-sitter**

**Abstract Syntax Trees****(ASTs)** capture the logical structure of code, while Tree-sitter produces concrete syntax trees with full fidelity to source code. ASTs are great for compilers and static analysis; **Tree-sitter** shines for editors, linters, and tools that need precise source locations.

## Who this is for

*   Developers building tools that analyze or transform code
*   Anyone curious about the differences between compiler ASTs and Tree-sitter parse trees
*   Intermediate programmers with some experience in Python and Java

## Environment

*   **Java**: OpenJDK 11 (onwards)
*   **Python**: Python 3.11
*   **Tree-sitter**: CLI `tree-sitter 0.20+`
*   **OS**: Linux/Unix, Windows, macOS

> **Tip:****Explore ASTs and Parse Trees Yourself check out**[AST Explorer](https://astexplorer.net/)

> It’s a web tool where you can paste code (**JavaScript, Python, Java, and many others**) and instantly view its **AST or parse tree**. It’s especially helpful for experimenting:
> 
> 
> 1. See how `if` statements, loops, and functions appear in different tree formats
> 
> 
> 2. Compare abstract vs concrete nodes
> 
> 
> 3. Test how small syntax changes (like adding braces or indentation) affect the parse
> 
> 
> This is the fastest way to get an intuition for why ASTs strip down to meaning, while Tree-sitter preserves full syntax.

## Step 1: A Simple Prime Number Program

**Python version**:

def is_prime(n):

 if n <= 1:

 return False

 for i in range(2, n):

 if n % i == 0:

 return False

 return True
**Java version**:

public class PrimeCheck {

 public static boolean isPrime(int n) {

 if (n <= 1) return false;

 for (int i = 2; i < n; i++) {

 if (n % i == 0) return false;

 }

 return true;

 }

}

## Excerpt of the AST:

![Image 2](https://miro.medium.com/v2/resize:fit:692/1*jAIG-kNAZRq7YCl9JpsIog.png)

Python Prime Number Program in AST view

**Tree-sitter Parse Trees**

Tree-sitter, on the other hand, was a better fit for **retrieval precision**. Since it keeps all tokens, whitespace, and delimiters, we could map search results back to the exact line and column in the source code.

## Get Dineshkumar’s stories in your inbox

Join Medium for free to get updates from this writer.

Remember me for faster sign in

This mattered in our payment system when an engineer asked an AI agent questions like:

*   “Where in the code do we check if a payment amount is negative?”
*   “Show me the exact `for` loop that validates transactions.”

Press enter or click to view image in full size

![Image 3](https://miro.medium.com/v2/resize:fit:700/1*WIpz8p37_dsLHP77Z7NqnA.png)

Tree-sitter visualization (Prime Number — Python) — _Mermaid_

## Why show the Tree-sitter or C**oncrete Syntax Trees** (CSTs)?

*   It preserves **every token and boundary** (great for precise snippet retrieval in **RAG**).
*   You can map nodes back to **exact byte/line/column** — useful for editor integrations, code folding, and targeted context for LLMs.

## When to Use What

**ASTs**

*   Good for compilers, static analysis, refactoring.
*   Abstracts away syntax noise.
*   Harder to map back to exact source code.

**Tree-sitter**

*   Good for IDEs, syntax highlighting, incremental parsing.
*   Keeps full syntax and source positions.
*   More verbose than ASTs.

Think of AST as _what the program means_ and Tree-sitter as _what the code looks like_.

## Conclusion

Working with existing codebases — whether in a payment service or any other large system — shows that code isn’t just text. It’s structure, intent, and convention. If you’re building AI agents that need to navigate and reason over code, picking the right representation matters.

*   **ASTs** give you a clean, semantic view of the code. They’re ideal for creating meaningful chunks for embeddings, so your RAG pipeline captures “what the program does.”
*   **Tree-sitter** preserves every token and boundary. That makes it perfect for retrieval, grounding, and showing developers the exact code snippet an agent is reasoning about.

In practice, the best results often come from **using both together**: ASTs for indexing, Tree-sitter for retrieval. That way, your AI agents understand the codebase at a logical level while staying firmly grounded in the original source.

If you want to explore further, try pasting your own functions into [AST Explorer](https://astexplorer.net/) or run Tree-sitter locally. Seeing how the same code looks in different trees is the fastest way to build intuition.

## Key Takeaways

*   Code for AI agents is best handled as **structured data**, not plain text.
*   **ASTs** capture program semantics — great for chunking and embeddings in RAG pipelines.
*   **Tree-sitter** preserves exact syntax and positions — great for retrieval, grounding, and editor-like tasks.
*   In large codebases, **use ASTs for indexing and Tree-sitter for retrieval** to get the best of both worlds.
*   Tools like [AST Explorer](https://astexplorer.net/) make it easy to experiment and build intuition about code trees.

## Alternatives & Trade-offs

*   ANTLR can generate both CSTs and ASTs but requires grammar writing.
*   Babel (JavaScript) works similarly to Python’s `ast` but for JS.
*   Tree-sitter is incremental, making it faster for large files in editors.

## Next Steps

*   Try modifying the Tree-sitter tree to rewrite code (e.g., rename variables).
*   Compare Python’s `ast` with `asttokens` to get closer to CST behavior.
*   Explore hybrid approaches: parse with Tree-sitter, then convert to AST.