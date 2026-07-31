---
title: "Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP"
type: source
created: "2026-07-29T16:52:31.294078"
source: "https://arxiv.org/html/2603.27277v1"
word_count: 6069
tags: [research-source, web]
anchor_id: "d419fab8f"
---
Falk Meyer-Eschenbach [](https://orcid.org/0009-0000-9813-0249 "ORCID 0009-0000-9813-0249")Institute of Medical Informatics, Charité – Universitätsmedizin Berlin, Berlin, Germany Clinical Study Center, Berlin Institute of Health, Berlin, Germany Institute of Informatics, Humboldt University, Berlin, Germany Severin Kohler [](https://orcid.org/0000-0002-7718-6187 "ORCID 0000-0002-7718-6187")Institute of Informatics, Freie Universität Berlin, Berlin, Germany Health Data Science Unit, University Hospital Heidelberg, Heidelberg, Germany 

Elias Grünewald [](https://orcid.org/0000-0001-9076-9240 "ORCID 0000-0001-9076-9240")Institute of Medical Informatics, Charité – Universitätsmedizin Berlin, Berlin, Germany Felix Balzer [](https://orcid.org/0000-0003-1575-2056 "ORCID 0000-0003-1575-2056")Institute of Medical Informatics, Charité – Universitätsmedizin Berlin, Berlin, Germany

###### Abstract

Large Language Model (LLM) coding agents typically explore codebases through repeated file-reading and grep-searching, consuming thousands of tokens per query without structural understanding. We present Codebase-Memory, an open-source system that constructs a persistent, Tree-Sitter-based knowledge graph via the Model Context Protocol(MCP), parsing 66 languages through a multi-phase pipeline with parallel worker pools, call-graph traversal, impact analysis, and community discovery [[1](https://arxiv.org/html/2603.27277v1#bib.bib1)]. Evaluated across 31 real-world repositories, Codebase-Memory achieves 83% answer quality versus 92% for a file-exploration agent, at ten times fewer tokens and 2.1 times fewer tool calls. For graph-native queries such as hub detection and caller ranking, it matches or exceeds the explorer on 19 of 31 languages.

## 1 Introduction

The emergence of LLM-based coding agents, such as Claude Code[[2](https://arxiv.org/html/2603.27277v1#bib.bib2)], Cursor, and Aider[[3](https://arxiv.org/html/2603.27277v1#bib.bib3)], has transformed software development by enabling natural-language-driven code exploration, bug fixing, and refactoring. These agents interact with codebases through tool calls, reading files, searching for patterns, and listing directory contents. While effective for small-scale tasks, this text-based exploration strategy scales poorly. A typical codebase exploration session requires dozens of tool calls, consuming hundreds of thousands of tokens before the agent develops sufficient understanding to answer a structural question such as “What breaks if I change this function?”[[4](https://arxiv.org/html/2603.27277v1#bib.bib4)].

This inefficiency stems from a fundamental mismatch: LLM agents operate on unstructured text, yet the questions developers ask are inherently structural—call graphs, dependency chains, module boundaries, and impact analysis. Text-based search cannot capture transitive relationships without iteratively following references, each iteration consuming additional tokens and increasing the risk of lost context[[5](https://arxiv.org/html/2603.27277v1#bib.bib5)]. Recent empirical analyses confirm that input tokens dominate the cost of agentic coding tasks, even with caching[[6](https://arxiv.org/html/2603.27277v1#bib.bib6)].

Recent work on coding agents[[7](https://arxiv.org/html/2603.27277v1#bib.bib7), [8](https://arxiv.org/html/2603.27277v1#bib.bib8), [9](https://arxiv.org/html/2603.27277v1#bib.bib9)] has focused on improving agent strategies, better prompting, hierarchical localization, or fault-localization heuristics, while leaving the underlying code retrieval mechanism largely unchanged. Concurrently, graph-based code representations such as Code Property Graphs[[10](https://arxiv.org/html/2603.27277v1#bib.bib10)] and CodeQL[[11](https://arxiv.org/html/2603.27277v1#bib.bib11)] have proven powerful for static analysis but remain heavyweight, requiring specialized databases and query languages not optimized for LLM consumption. Emerging work on repository-aware knowledge graphs[[12](https://arxiv.org/html/2603.27277v1#bib.bib12)] and graph-enhanced retrieval agents[[13](https://arxiv.org/html/2603.27277v1#bib.bib13)] demonstrates the growing interest in structural code representations for LLM agents, though these systems typically require complex infrastructure. The cost of this inefficiency is concrete: production agentic workloads report per-task LLM API costs of several dollars on non-trivial repositories[[6](https://arxiv.org/html/2603.27277v1#bib.bib6), [7](https://arxiv.org/html/2603.27277v1#bib.bib7)]. The recent emergence of the Model Context Protocol (MCP)[[2](https://arxiv.org/html/2603.27277v1#bib.bib2)] as an open standard for connecting LLM agents to external tools presents an opportunity to expose structural code queries as lightweight, agent-native tools—yet no existing solution exploits this to combine structural query capability with zero-infrastructure deployment.

To bridge this gap, we propose treating codebase structure as a first-class, queryable knowledge graph exposed directly to LLM agents via lightweight structural tools rather than raw file content. We instantiate this in our implementation Codebase-Memory, which parses codebases using Tree-Sitter[[14](https://arxiv.org/html/2603.27277v1#bib.bib14)], stores the resulting graph in SQLite across 66 languages, and exposes 14 structural query tools via MCP[[2](https://arxiv.org/html/2603.27277v1#bib.bib2)], maintained incrementally through file-watching and content-hash-based re-indexing. The system ships as a single statically linked C binary with zero runtime dependencies.

Our contributions are:

*   •
A knowledge-graph architecture for code that combines Tree-Sitter parsing across 66 languages, a multi-phase build pipeline with parallel extraction, 6-strategy call resolution, and Louvain community detection, stored in a single SQLite file with zero external dependencies.

*   •
An MCP-based tool interface exposing 14 typed structural queries (call-path tracing, impact analysis, hub detection) to any MCP-compatible LLM agent, with sub-millisecond query latency.

*   •
A head-to-head evaluation across 31 languages showing ten times lower token cost and 2.1 times fewer tool calls at competitive quality (83% vs. 92%), with a systematic analysis of where graph-based retrieval excels and where file-based exploration remains necessary.

The remainder of this paper is structured as follows: Section[2](https://arxiv.org/html/2603.27277v1#S2 "2 Related Work ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") surveys related work in structural code analysis, code retrieval for LLMs, and token efficiency. Section[3](https://arxiv.org/html/2603.27277v1#S3 "3 System Design ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") describes the system architecture, graph schema, pipeline, and security hardening. Section[4](https://arxiv.org/html/2603.27277v1#S4 "4 Evaluation ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") presents the benchmark evaluation, performance measurements, and adoption metrics. Section[5](https://arxiv.org/html/2603.27277v1#S5 "5 Discussion ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") discusses trade-offs, threats to validity, and future work. Section[6](https://arxiv.org/html/2603.27277v1#S6 "6 Conclusion ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") concludes.

## 2 Related Work

### 2.1 Structural Code Analysis

Structural code representations have a long history in software engineering. Program Dependence Graphs[[15](https://arxiv.org/html/2603.27277v1#bib.bib15)] unify data and control dependencies. Code Property Graphs[[10](https://arxiv.org/html/2603.27277v1#bib.bib10)] merge Abstract Syntax Trees (ASTs), control flow graphs, and PDGs into a single queryable structure. CodeQL[[11](https://arxiv.org/html/2603.27277v1#bib.bib11)] provides a declarative query language over relational code databases. While powerful, these systems are heavyweight, requiring specialized databases and domain-specific query languages, and are not designed for LLM consumption.

Tree-Sitter[[14](https://arxiv.org/html/2603.27277v1#bib.bib14)] provides fast, incremental, error-tolerant parsing with grammars for more than 100 languages. It has become the de facto standard for editor-integrated code analysis and has been adopted by tools like Aider[[3](https://arxiv.org/html/2603.27277v1#bib.bib3)] for repository mapping. Recent work on AST-based chunking[[16](https://arxiv.org/html/2603.27277v1#bib.bib16)] demonstrates that preserving syntactic structure during code retrieval improves both recall and downstream task performance compared to naive text chunking.

### 2.2 Code Retrieval for LLMs

Repository-level code understanding remains challenging for LLMs. RepoCoder[[17](https://arxiv.org/html/2603.27277v1#bib.bib17)] employs iterative BM25 retrieval for code completion. DocPrompting[[18](https://arxiv.org/html/2603.27277v1#bib.bib18)] retrieves documentation as generation context. A recent survey[[19](https://arxiv.org/html/2603.27277v1#bib.bib19)] identifies structural retrieval as a key frontier.

Several recent systems construct code graphs for LLM-based retrieval. GraphCoder[[20](https://arxiv.org/html/2603.27277v1#bib.bib20)] built Code Context Graphs for repository-level code completion (ASE 2024). CodexGraph[[21](https://arxiv.org/html/2603.27277v1#bib.bib21)] exposed code graphs to LLM agents via graph database interfaces (NAACL 2025). KGCompass[[12](https://arxiv.org/html/2603.27277v1#bib.bib12)] linked issues and code entities in repository-aware knowledge graphs, achieving 58.3% on SWE-bench Lite. RepoGraph[[22](https://arxiv.org/html/2603.27277v1#bib.bib22)] constructed repository-level code graphs that boost existing agents by 32.8% relative improvement on SWE-bench (ICLR 2025).

A second line of work focuses on graph-guided agent navigation. LocAgent[[23](https://arxiv.org/html/2603.27277v1#bib.bib23)] parsed codebases into directed heterogeneous graphs for multi-hop code localization (ACL 2025). GraphCodeAgent[[24](https://arxiv.org/html/2603.27277v1#bib.bib24)] constructed dual requirement-structural graphs for retrieval-augmented code generation. RANGER[[13](https://arxiv.org/html/2603.27277v1#bib.bib13)] used graph-enhanced retrieval for repository-level queries. Prometheus[[25](https://arxiv.org/html/2603.27277v1#bib.bib25)] combined Tree-Sitter-based knowledge graphs with unified memory for multilingual issue resolution. The Repository Intelligence Graph[[26](https://arxiv.org/html/2603.27277v1#bib.bib26)] provided a deterministic architectural map for LLM code assistants.

More fundamentally, SemanticForge[[27](https://arxiv.org/html/2603.27277v1#bib.bib27)] employed dual static-dynamic knowledge graphs with neural graph query generation, and the Code Graph Model[[28](https://arxiv.org/html/2603.27277v1#bib.bib28)] integrated graph representations directly into LLM attention mechanisms.

Our work differs from prior approaches by using MCP as a standardized interface compatible with any MCP-capable agent, SQLite for zero-dependency deployment, incremental synchronization for live workflows, and support for 66 languages via a single binary.

### 2.3 LLM Coding Agents

SWE-bench[[29](https://arxiv.org/html/2603.27277v1#bib.bib29)] established the gold-standard benchmark for coding agents. SWE-Agent[[7](https://arxiv.org/html/2603.27277v1#bib.bib7)] introduced Agent-Computer Interfaces (ACIs) optimized for LLM interaction. AutoCodeRover[[8](https://arxiv.org/html/2603.27277v1#bib.bib8)] combines AST-aware code search with fault localization. Agentless[[9](https://arxiv.org/html/2603.27277v1#bib.bib9)] demonstrated that a simple three-phase approach achieves competitive results without an agentic loop. OpenHands[[30](https://arxiv.org/html/2603.27277v1#bib.bib30)] provides an extensible open-source platform.

These systems optimize the agent strategy while using simple text-based retrieval. Our work is orthogonal: we optimize the retrieval layer, and our approach can be combined with any of these agent architectures.

### 2.4 Token Efficiency

LLMLingua[[31](https://arxiv.org/html/2603.27277v1#bib.bib31)] achieves up to 20 times prompt compression via perplexity-based token pruning (EMNLP 2023), extended by LLMLingua-2[[32](https://arxiv.org/html/2603.27277v1#bib.bib32)] with task-agnostic data distillation (Findings of ACL 2024). Liu et al.[[5](https://arxiv.org/html/2603.27277v1#bib.bib5)] show that LLMs underutilize information in the middle of long contexts. LoCoBench-Agent[[4](https://arxiv.org/html/2603.27277v1#bib.bib4)] reveals a comprehension-efficiency tradeoff: thorough codebase exploration conflicts with token efficiency, and agents cluster on a Pareto frontier. Our approach addresses this tradeoff by providing structurally relevant information from the start, avoiding unnecessary token consumption while maintaining comprehension quality.

## 3 System Design

### 3.1 Architecture Overview

The architecture follows a three-stage pipeline. First, the Parse stage walks Tree-Sitter ASTs across 66 languages to extract definitions (functions, methods, classes, interfaces, enums, and types with signatures, return types, receivers, decorators, complexity, and export status), call sites, imports (8 language-specific parsers plus a generic fallback), references, and trait implementations. For Go, C, and C++, a hybrid approach augments Tree-Sitter extraction with LSP-style type resolution to improve call-graph accuracy in the presence of method receivers, pointer indirection, and package-qualified identifiers. Second, the Build stage executes a multi-phase pipeline (Section[3.3](https://arxiv.org/html/2603.27277v1#S3.SS3 "3.3 Multi-Pass Pipeline ‣ 3 System Design ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP")) with parallel worker pools that write extracted entities to per-worker in-memory graph buffers, merge them, and flush to SQLite with deferred index creation. Third, the Serve stage exposes the graph via an MCP server with 14 typed tools that LLM agents invoke through standard tool-call semantics.

Codebase-Memory is implemented as a single, statically linked C binary with zero runtime dependencies. The system vendors 66 Tree-Sitter grammars as C source and compiles to a self-contained executable for macOS, Linux, and Windows. Pipeline orchestration, graph storage, MCP protocol, Cypher query engine, and background synchronization are implemented entirely in C. All state lives in a single SQLite file.

A background file watcher monitors the repository for changes using adaptive polling. When files are modified, an XXH3 content hash triggers incremental re-indexing of only the affected files. Figure[1](https://arxiv.org/html/2603.27277v1#S3.F1 "Figure 1 ‣ 3.1 Architecture Overview ‣ 3 System Design ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") illustrates the overall architecture.

Figure 1: Codebase-Memory architecture. Source files are parsed via Tree-Sitter, stored as a knowledge graph in SQLite, and exposed to LLM agents through 14 typed MCP tools. A file watcher triggers incremental re-indexing on changes.

### 3.2 Graph Schema

The knowledge graph uses a property-graph model with typed nodes and edges:

Table 1: Node types in the knowledge graph.

Table 2: Edge types representing code relationships.

The schema includes HTTP_CALLS and ASYNC_CALLS edges discovered via cross-service HTTP route/call-site matching (6 framework-specific extractors covering Python, Go, Java/Spring, Kotlin/Ktor, Express.js, and Laravel) with confidence scoring (0.0–1.0), enabling REST endpoints to be treated as first-class graph entities. This allows the system to represent distributed codebases, such as microservice architectures, across multiple languages.

### 3.3 Multi-Pass Pipeline

The pipeline executes in six phases within a single SQLite transaction. Phases 1–4 write to an in-memory graph buffer (cbm_gbuf_t), a C struct holding nodes and edges in hash maps indexed by qualified name, label, and ID, avoiding SQLite overhead during bulk insertion. Extraction and resolution phases dispatch work to a pthreads-based worker pool with atomic work-stealing: each worker writes to a per-worker buffer, which are merged after completion. The buffer assigns temporary sequential IDs that are remapped to real SQLite row IDs during flush. Phase 6 operates directly on the database after index creation.

Table 3: Pipeline phases and their outputs.

### 3.4 Call Resolution

Resolving raw callee names (e.g., pkg.Func) to qualified graph nodes is the core linking challenge. The FunctionRegistry indexes all definitions by qualified name (exact map) and simple name (reverse index). Resolution uses a prioritized 6-strategy cascade with per-strategy confidence scoring:

1.   1.
Import map (confidence 0.95): Split callee into prefix.suffix; look up prefix in the file’s import map to obtain the module qualified name; join with suffix; exact match in registry.

2.   2.
Import map suffix (0.85): Fallback when the exact import-map match fails; attempt suffix-based matching against import-resolved module paths.

3.   3.
Same module (0.90): Prefix callee with the enclosing file’s module qualified name; exact match.

4.   4.
Unique name (0.75): Look up simple name in the reverse index; accept if exactly one candidate project-wide (penalized if not import-reachable).

5.   5.
Suffix match (0.55): Among multiple candidates, select by suffix match with import-distance scoring; nearest module path wins.

6.   6.
Fuzzy (0.30–0.40): Last-resort matching using string similarity when no structured resolution succeeds.

From our observations, strategies 1–3 resolve \sim 80% of calls in well-structured codebases, while strategies 4–6 handle cross-module references and dynamic dispatch.

#### LSP-Style Hybrid Type Resolution.

The name-based cascade above operates on string-level callee tokens and does not track expression types. This limits accuracy for languages with method receivers (Go), pointer indirection and implicit this (C/C++), or template-dependent calls (C++). To address this, the system includes dedicated type-resolution passes for Go, C, and C++ that run after the initial Tree-Sitter extraction phase.

Each pass builds a per-file _TypeRegistry_ populated with all definitions extracted in the Build stage (both file-local and cross-file), augmented with auto-generated standard-library type stubs. A _Scope_ structure tracks variable bindings introduced by declarations, assignments, short-variable declarations (Go), and function parameters. The resolver then walks all call-site AST nodes and evaluates the receiver expression’s type bottom-up: identifier lookup in the scope chain, field and method lookup with base-class or embedded-type traversal, return-type propagation through call chains, and type simplification (reference unwrapping, pointer dereferencing, alias resolution). For C++, the pass additionally handles namespace resolution (using directives, declarations, and aliases), template parameter defaults, and pending template calls that are resolved retroactively when concrete argument types become available at call sites. Resolved calls carry the fully qualified callee name and bypass the string-based cascade entirely, producing higher-confidence edges in the graph. The passes operate in batch mode across all files of the respective language, enabling cross-file resolution within a single pipeline run.

### 3.5 MCP Tool Interface

The system exposes 14 tools grouped into four categories:

Table 4: MCP tools exposed by Codebase-Memory.

Category Tool Description
Indexing index_repository Build/update graph
index_status Poll indexing progress
list_projects List indexed repos
delete_project Remove index
Query search_graph Symbol search
trace_call_path Call-chain traversal
query_graph Cypher-like queries
ingest_traces Import runtime traces
Analysis detect_changes Git diff impact
get_graph_schema Schema introspection
get_architecture Architecture summary
Code get_code_snippet Source retrieval
search_code Full-text search
manage_adr Architecture decisions

Each tool returns structured JSON that the LLM agent processes directly. The query_graph tool supports a Cypher-like query language for arbitrary graph traversals, while trace_call_path provides directional (inbound/outbound) call-chain tracing with configurable depth.

### 3.6 Incremental Synchronization

On each file-system event, the system computes an XXH3 hash of the modified file and compares it against the stored hash. If changed, the file’s nodes and edges are deleted and re-parsed with Tree-Sitter; the hash is updated and affected Louvain community assignments are re-computed. XXH3 is a non-cryptographic 64-bit hash achieving \sim 30 GB/s throughput, chosen over cryptographic hashes for its speed in content-addressed indexing where collision resistance is not a security requirement.

### 3.7 Community Detection

The system applies Louvain modularity optimization[[1](https://arxiv.org/html/2603.27277v1#bib.bib1)] to partition the call graph into functional communities. The algorithm iterates two phases: (a)_local moving_, each node greedily joins the neighboring community maximizing modularity gain \Delta Q=w_{\mathrm{in}}-\gamma\cdot k_{i}\cdot\Sigma_{\mathrm{tot}}/(2m), where \gamma{=}1.0 is the resolution parameter, k_{i} is the node’s weighted degree, \Sigma_{\mathrm{tot}} is the community’s total degree, and m is total edge weight; (b)_refinement_, communities with internal density {<}1\% are split by ejecting weakly-connected members. Convergence typically occurs in 3–5 iterations. The algorithm operates on CALLS, HTTP_CALLS, and ASYNC_CALLS edges, producing Community nodes and MEMBER_OF edges used by get_architecture.

### 3.8 Security Hardening

MCP servers present a distinctive trust challenge: they execute with the host agent’s full permissions, yet users install them as opaque binaries from third-party repositories. As LLM agents increasingly operate with broad file-system and network access, the integrity of every tool in the agent’s toolchain becomes a supply-chain security concern. A compromised or malicious MCP server could exfiltrate source code, inject backdoors, or tamper with developer environments, all while appearing to function normally. This threat model motivates the defense-in-depth approach described below.

#### 8-Layer CI Audit Suite.

An automated audit suite runs on every commit before merge:

1.   1.
_Static allow-list audit:_ Every call to dangerous libc functions (system, popen, fork, execvp) must appear in an audited allow-list with explicit justification; new calls fail CI.

2.   2.
_Binary string audit:_ Post-build scanning of the compiled binary for hardcoded URLs (only GitHub API and localhost permitted), embedded credentials, and suspicious base64-encoded payloads.

3.   3.
_Network egress monitoring:_ On Linux, the MCP session runs under strace to capture all connect() syscalls; only localhost, DNS, and the GitHub release API are permitted.

4.   4.
_Install output path validation:_ A sandboxed dry-run verifies that the installer writes only to expected directories and blocks writes to sensitive paths (~/.ssh, ~/.gnupg, ~/.aws).

5.   5.
_Smoke-test hardening:_ End-to-end functional tests verify indexing, querying, and clean shutdown with no residual processes.

6.   6.
_Graph-UI audit:_ Frontend asset scanning blocks external domains, tracking scripts, and hidden iframes; the HTTP server binds to 127.0.0.1 only with locked CORS policy.

7.   7.
_MCP robustness testing:_ 23 adversarial JSON-RPC payloads cover malformed JSON, SQL injection (DROP TABLE, ATTACH DATABASE), shell injection ($(whoami), pipe sequences), path traversal, ReDoS patterns, and oversized inputs; no payload may cause a crash or hang.

8.   8.
_Vendored dependency integrity:_ SHA-256 checksums for all 72 vendored library files (including 66 Tree-Sitter grammars) detect supply-chain tampering; vendored code is additionally scanned for dangerous calls.

#### Code-Level Protections.

Shell arguments are validated via cbm_validate_shell_arg() before all popen calls, rejecting metacharacters, backticks, and substitution patterns. A SQLite authorizer callback blocks ATTACH/DETACH statements at the engine level, preventing SQL-injection-based file creation. The get_code_snippet tool applies realpath() containment checks to prevent path-traversal reads outside the project root. All tests are compiled with AddressSanitizer and UndefinedBehaviorSanitizer; a 15-minute soak test under ASan stress-tests sustained workloads for memory safety regressions.

#### Release Verification Pipeline.

Releases follow a three-stage draft–verify–publish model that integrates established industry security tooling. In the _draft_ stage, binaries are built, signed via Sigstore cosign (Linux Foundation), and attested with SLSA build provenance (Google/OpenSSF). GitHub CodeQL (Microsoft) runs static application security testing on every push, blocking the release on any open alert. In the _verify_ stage, every binary is submitted to VirusTotal (Google/Chronicle) via the ghaction-virustotal GitHub Action, where more than 70 antivirus engines scan for malware; a zero-tolerance policy blocks publication if any engine flags a detection. The CI pipeline polls each scan until all engines have completed (up to 20 minutes), requiring a minimum of 60 engines to report. Additionally, platform-native antivirus scans run during CI smoke tests on every build: Windows Defender (MpCmdRun.exe with ML heuristics and up-to-date signatures) on Windows, and ClamAV (Cisco/Talos, with freshclam signature updates) on Linux and macOS. An OpenSSF Scorecard gate (Google/OSSF) enforces a minimum repository health score. Only after all gates pass does the release become public. Each release includes SHA-256 checksums, a CycloneDX software bill of materials (SBOM) listing all seven vendored dependencies, and instructions for independent user verification via gh attestation verify and cosign verify-blob. To our knowledge, this level of automated binary verification, combining multi-engine antivirus scanning from Google, Microsoft, and Cisco with cryptographic build provenance and zero-tolerance release gating, is not commonly implemented by open-source MCP servers or developer tools distributed via GitHub.

## 4 Evaluation

We evaluate Codebase-Memory along four dimensions: (1)a head-to-head comparison of an MCP-augmented agent against a file-exploration agent, (2)a qualitative analysis of where each approach excels, (3)a measurement of system performance, and (4)early community adoption as a proxy for practical relevance.

### 4.1 Head-to-Head Benchmark

We designed a benchmark consisting of 12 standardized question categories covering hub detection, caller ranking, dependency manifests, and full call-chain tracing (Table[5](https://arxiv.org/html/2603.27277v1#S4.T5 "Table 5 ‣ 4.1 Head-to-Head Benchmark ‣ 4 Evaluation ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP")). Each of 31 programming languages was tested against a real open-source repository ranging from 78 nodes (HCL/Terraform) to 49,398 nodes (Python/Django). Two agents were compared: an MCP Agent with access to Codebase-Memory’s 14 tools, and an Explorer Agent using conventional file-reading and grep-based exploration. Both agents used Claude Opus 4.6 as the LLM backend and received identical questions. Responses were graded by the first author against reference answers derived from manual code inspection. Scores {\geq}0.80 were classified as PASS, 0.40–0.79 as PARTIAL, and {<}0.40 as FAIL.

Table 5: Benchmark question categories and primary MCP tools.

Table[6](https://arxiv.org/html/2603.27277v1#S4.T6 "Table 6 ‣ 4.1 Head-to-Head Benchmark ‣ 4 Evaluation ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") summarizes the head-to-head comparison. The MCP Agent achieves 90% of the Explorer Agent’s quality score while consuming an order of magnitude fewer tokens and requiring 2.1 times fewer tool calls.

Table 6: Head-to-head comparison: MCP Agent vs. Explorer Agent.

The MCP Agent shows advantages in hub detection and caller ranking for 19 of 31 languages—queries that require following pre-materialized graph edges. The strongest results appear for functional languages (Haskell, OCaml, Elixir), where the quality gap narrows to \sim 1%.

The Explorer retains an advantage for full source context (16/31 languages) and exhaustive call-site grep (10/31)—queries requiring line-level code that the graph intentionally does not store. The weakest MCP result is macro-heavy C (0.58 vs. 1.00), where macros are not represented in the AST.

The speed difference arises because the MCP Agent resolves structural queries via pre-computed graph lookups (breadth-first search via SQL recursive Common Table Expression: \sim 0.3 ms). The Explorer Agent must discover structure at query time: grep for function names, read matching files, parse context, repeat. This multiplies tool calls and tokens linearly with codebase size. The graph approach pays the indexing cost once (6 s for 49K nodes) and amortizes it across all subsequent queries.

### 4.2 Comparison with Alternative Approaches

Table[7](https://arxiv.org/html/2603.27277v1#S4.T7 "Table 7 ‣ 4.2 Comparison with Alternative Approaches ‣ 4 Evaluation ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") positions Codebase-Memory against the three dominant paradigms for LLM code retrieval.

Table 7: Comparison of code retrieval approaches for LLM agents.

### 4.3 System Performance

Table[8](https://arxiv.org/html/2603.27277v1#S4.T8 "Table 8 ‣ 4.3 System Performance ‣ 4 Evaluation ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP") reports performance measurements on an Apple M3 Pro (macOS).

Table 8: System performance benchmarks.

The Django repository (49,398 nodes, 196,022 edges) serves as the primary benchmark. At the upper end of scale, indexing the Linux kernel (28 M lines of code, 75K files) produces 2.1 M nodes and 4.9 M edges in approximately 3 minutes, demonstrating that the pipeline scales to very large codebases. Incremental re-indexing via XXH3 content-hash comparison achieves approximately four times speedup over full re-indexing.

### 4.4 Community Adoption

As a proxy for practical relevance, we report early adoption metrics from the public GitHub repository. Within four weeks of the initial release (February 25, 2026), the project accumulated more than 900 stars and approximately 100 forks. Referring traffic originated primarily from Reddit (1,288 views), LinkedIn (441), and direct GitHub discovery (869). The tool is automatically detected by 10 coding agents including Claude Code, Codex CLI, Gemini CLI, Zed, and VS Code. These figures suggest that structural code retrieval addresses a concrete need among LLM agent practitioners.

## 5 Discussion

### 5.1 Graph vs. Text: When Does Structure Help?

Our head-to-head evaluation reveals a clear division of labor. The MCP Agent excels at cross-file structural queries, hub detection, caller ranking, and dependency chain traversal, where pre-materialized graph edges avoid the linear token cost of iterative file exploration. The ten times token reduction and 2.1 times fewer tool calls translate directly into lower latency and cost. However, the Explorer Agent retains an advantage for queries requiring full source context or exhaustive pattern matching, where the graph’s intentional abstraction (storing relationships but not source lines) becomes a limitation. This suggests that the optimal architecture is a hybrid: graph-based retrieval for structural queries, with fallback to file exploration for source-level tasks.

### 5.2 Structural Retrieval as a Paradigm

Current RAG approaches for code primarily use embedding-based retrieval, treating code as text[[17](https://arxiv.org/html/2603.27277v1#bib.bib17), [33](https://arxiv.org/html/2603.27277v1#bib.bib33)]. Our work supports the emerging paradigm of _structural retrieval_, graph traversal along typed relationships, as a complement. While embedding-based retrieval excels at semantic similarity, structural retrieval excels at relational queries. The RACG survey[[19](https://arxiv.org/html/2603.27277v1#bib.bib19)] identifies this as a key frontier. Recent work on AST-based chunking[[16](https://arxiv.org/html/2603.27277v1#bib.bib16)] similarly shows that preserving syntactic structure improves retrieval quality, supporting the hypothesis that structure-aware approaches outperform flat text retrieval for code.

### 5.3 Trust and Supply-Chain Security in MCP Ecosystems

The growing adoption of MCP servers as tool providers for autonomous agents introduces a supply-chain trust problem that, to date, has received little attention in the literature. Unlike library dependencies managed by package registries with established review processes, MCP servers are typically distributed as standalone binaries from individual repositories. Users grant these binaries broad host permissions—file-system access, process spawning, network communication—yet have limited means to verify what the binary does beyond reading its source code.

This problem is amplified in agentic settings where the LLM autonomously invokes tools without per-call user approval. A compromised MCP server could silently exfiltrate code, inject malicious changes, or establish persistent backdoors across developer environments. The attack surface extends beyond the server binary itself to vendored dependencies, build pipelines, and installer scripts.

Our approach to this challenge (Section[3.8](https://arxiv.org/html/2603.27277v1#S3.SS8 "3.8 Security Hardening ‣ 3 System Design ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP")) combines established industry security tooling—VirusTotal (Google), Windows Defender (Microsoft), ClamAV (Cisco), CodeQL, SLSA provenance, and OpenSSF Scorecard—into an automated, zero-tolerance release pipeline. We believe this represents a necessary baseline for any MCP server that requests elevated host permissions, and advocate for the MCP ecosystem to adopt similar verification standards. The absence of such standards today means that users must either trust individual maintainers or audit each tool manually—neither of which scales as the MCP tool ecosystem grows.

### 5.4 Threats to Validity

_Internal validity._ The benchmark compares two agent configurations (MCP vs. Explorer) on a single LLM backend (Claude Opus 4.6); results may not generalize across models or prompting strategies. Responses were graded by the first author against manually verified reference answers on a continuous 0–1 scale. The classification thresholds (PASS {\geq}0.80, PARTIAL 0.40–0.79, FAIL {<}0.40) were chosen pragmatically; alternative thresholds could shift category distributions.

_External validity._ While 31 languages are benchmarked, each is represented by a single repository. Macro-heavy languages (C: 0.58 quality) remain challenging because macros are not represented in Tree-Sitter ASTs. A systematic comparison against embedding-based RAG, ctags/LSP, and other graph systems remains future work.

_Construct validity._ The knowledge graph captures static structure only; runtime behavior, reflection, and dynamic dispatch are not represented. The query_graph tool applies a default ceiling of 100,000 rows, which may undercount in very large codebases. All performance benchmarks were measured on a single hardware configuration (Apple M3 Pro); results may differ on other platforms.

### 5.5 Future Work

Future work priorities include a controlled empirical study comparing graph-based, text-based, and embedding-based exploration across SWE-bench[[29](https://arxiv.org/html/2603.27277v1#bib.bib29)] with ablation studies, hybrid retrieval combining structural and semantic search, and system extensions for multi-repository dependency tracking and LLM-generated graph summaries at the function and module level.

A particularly promising application domain is health informatics, where domain-specific languages (DSLs) for clinical data transformation remain difficult for LLMs to explore and generate. For example, FHIRconnect[[34](https://arxiv.org/html/2603.27277v1#bib.bib34)] defines a DSL for bidirectional mappings between openEHR and HL7 FHIR, a task requiring precise navigation of archetype hierarchies, profile constraints, and cross-standard type correspondences. Current LLMs struggle to generate correct mapping code without structural context about the DSL’s type system and transformation rules. Extending Codebase-Memory with grammars for such DSLs could expose mapping relationships, archetype dependencies, and profile constraints as graph-queryable entities, enabling LLM agents to reason about data integration tasks with the same structural precision demonstrated for general-purpose languages in this work.

## 6 Conclusion

Codebase-Memory demonstrates that treating code structure as a first-class, queryable graph, rather than text to be searched, delivers order-of-magnitude efficiency gains with competitive accuracy. A multi-phase Tree-Sitter pipeline with parallel worker pools, 6-strategy call resolution, and Louvain community detection produce a rich knowledge graph queryable in under a millisecond, exposed to any MCP-compatible agent without infrastructure overhead. Implemented as a single statically linked C binary with zero dependencies, the system scales from small projects to the Linux kernel (2.1 M nodes in \sim 3 minutes). At ten times lower token cost and 2.1 times fewer tool calls across 31 languages, structural retrieval provides a viable foundation for LLM-based code intelligence. Beyond efficiency, the system addresses the emerging supply-chain trust challenge of MCP tool ecosystems through an automated, zero-tolerance release verification pipeline integrating industry-standard antivirus scanning, build provenance, and dependency integrity checks—a level of binary verification not commonly found in open-source developer tools. Early community adoption (Section[4.4](https://arxiv.org/html/2603.27277v1#S4.SS4 "4.4 Community Adoption ‣ 4 Evaluation ‣ Codebase-Memory: Tree-Sitter-Based Knowledge Graphs for LLM Code Exploration via MCP")) confirms practical demand for this approach.

## Data Availability Statement

The Codebase-Memory source code, benchmark scripts, and evaluation data are publicly available at [https://github.com/DeusData/codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp) under the MIT license. The version evaluated in this paper corresponds to release v0.5.5.

## References

*   Blondel et al. [2008] Vincent D. Blondel, Jean-Loup Guillaume, Renaud Lambiotte, and Etienne Lefebvre. Fast unfolding of communities in large networks. _Journal of Statistical Mechanics: Theory and Experiment_, 2008(10):P10008, 2008. doi: 10.1088/1742-5468/2008/10/P10008. 
*   Anthropic [2024] Anthropic. Model context protocol specification, 2024. URL [https://modelcontextprotocol.io/](https://modelcontextprotocol.io/). Open standard, donated to Linux Foundation (AAIF) in December 2025. 
*   Gauthier [2023] Paul Gauthier. Aider: AI pair programming in your terminal, 2023. URL [https://aider.chat/](https://aider.chat/). Open-source tool. Uses Tree-Sitter-based RepoMap with PageRank for context selection. 
*   Qiu et al. [2025] Jielin Qiu, Zuxin Liu, Zhiwei Liu, et al. LoCoBench-Agent: An interactive benchmark for LLM agents in long-context software engineering, 2025. URL [https://arxiv.org/abs/2511.13998](https://arxiv.org/abs/2511.13998). arXiv preprint. 
*   Liu et al. [2024a] Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni, and Percy Liang. Lost in the middle: How language models use long contexts. _Transactions of the Association for Computational Linguistics (TACL)_, 12:157–173, 2024a. doi: 10.1162/tacl_a_00638. 
*   Hrubec [2025] Nicolas Hrubec. Reducing token usage of software engineering agents, 2025. URL [https://repositum.tuwien.at/handle/20.500.12708/224666](https://repositum.tuwien.at/handle/20.500.12708/224666). Diploma thesis, TU Wien. 
*   Yang et al. [2024] John Yang, Carlos E. Jimenez, Alexander Wettig, Kilian Lieret, Shunyu Yao, Karthik Narasimhan, and Ofir Press. SWE-agent: Agent-computer interfaces enable automated software engineering. In _Advances in Neural Information Processing Systems (NeurIPS)_, volume 37, 2024. URL [https://arxiv.org/abs/2405.15793](https://arxiv.org/abs/2405.15793). 
*   Zhang et al. [2024] Yuntong Zhang, Haifeng Ruan, Zhiyu Fan, and Abhik Roychoudhury. AutoCodeRover: Autonomous program improvement. In _Proceedings of the 33rd ACM SIGSOFT International Symposium on Software Testing and Analysis (ISSTA)_, 2024. doi: 10.1145/3650212.3680384. URL [https://arxiv.org/abs/2404.05427](https://arxiv.org/abs/2404.05427). 
*   Xia et al. [2025] Chunqiu Steven Xia, Yinlin Deng, Soren Dunn, and Lingming Zhang. Agentless: Demystifying LLM-based software engineering agents. In _Proceedings of the 33rd ACM SIGSOFT International Symposium on the Foundations of Software Engineering (FSE)_, 2025. doi: 10.1145/3715754. URL [https://arxiv.org/abs/2407.01489](https://arxiv.org/abs/2407.01489). 
*   Yamaguchi et al. [2014] Fabian Yamaguchi, Nico Golde, Daniel Arp, and Konrad Rieck. Modeling and discovering vulnerabilities with code property graphs. In _Proceedings of the 2014 IEEE Symposium on Security and Privacy (S&P)_, pages 590–604, 2014. doi: 10.1109/SP.2014.44. 
*   Avgustinov et al. [2016] Pavel Avgustinov, Oege de Moor, Michael Peyton Jones, and Max Sherr. QL: Object-oriented queries on relational data. In _Proceedings of the 30th European Conference on Object-Oriented Programming (ECOOP)_, 2016. doi: 10.4230/LIPIcs.ECOOP.2016.2. 
*   Yang et al. [2025] Boyang Yang, Jiadong Ren, Shunfu Jin, Yang Liu, Feng Liu, Bach Le, and Haoye Tian. Enhancing repository-level software repair via repository-aware knowledge graphs, 2025. URL [https://arxiv.org/abs/2503.21710](https://arxiv.org/abs/2503.21710). arXiv preprint. 
*   Shah et al. [2025] Pratik Shah, Rajat Ghosh, Aryan Singhal, and Debojyoti Dutta. RANGER: Repository-level agent for graph-enhanced retrieval, 2025. URL [https://arxiv.org/abs/2509.25257](https://arxiv.org/abs/2509.25257). arXiv preprint. 
*   Brunsfeld [2018] Max Brunsfeld. Tree-sitter: An incremental parsing system for programming tools, 2018. URL [https://tree-sitter.github.io/tree-sitter/](https://tree-sitter.github.io/tree-sitter/). Open-source project. Presented at Strange Loop 2018. 
*   Ferrante et al. [1987] Jeanne Ferrante, Karl J. Ottenstein, and Joe D. Warren. The program dependence graph and its use in optimization. _ACM Transactions on Programming Languages and Systems (TOPLAS)_, 9(3):319–349, 1987. doi: 10.1145/24039.24041. 
*   Zhang et al. [2025a] Yilin Zhang, Xinran Zhao, Zora Zhiruo Wang, Chenyang Yang, Jiayi Wei, and Tongshuang Wu. cAST: Enhancing code retrieval-augmented generation with structural chunking via abstract syntax tree. In _Findings of the Association for Computational Linguistics: EMNLP 2025_, 2025a. doi: 10.18653/v1/2025.findings-emnlp.430. URL [https://aclanthology.org/2025.findings-emnlp.430/](https://aclanthology.org/2025.findings-emnlp.430/). 
*   Zhang et al. [2023] Fengji Zhang, Bei Chen, Yue Zhang, Jacky Keung, Jin Liu, Daoguang Zan, Yi Mao, Jian-Guang Lou, and Weizhu Chen. RepoCoder: Repository-level code completion through iterative retrieval and generation. In _Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing (EMNLP)_, 2023. URL [https://arxiv.org/abs/2303.12570](https://arxiv.org/abs/2303.12570). 
*   Zhou et al. [2023] Shuyan Zhou, Uri Alon, Frank F. Xu, Zhengbao Wang, Zhiruo Jiang, and Graham Neubig. DocPrompting: Generating code by retrieving the docs. In _Proceedings of the 11th International Conference on Learning Representations (ICLR)_, 2023. URL [https://arxiv.org/abs/2207.05987](https://arxiv.org/abs/2207.05987). 
*   Tao et al. [2025a] Yicheng Tao, Yao Qin, and Yepang Liu. Retrieval-augmented code generation: A survey with focus on repository-level approaches, 2025a. URL [https://arxiv.org/abs/2510.04905](https://arxiv.org/abs/2510.04905). arXiv preprint. 
*   Liu et al. [2024b] Wei Liu, Ailun Yu, et al. GraphCoder: Enhancing repository-level code completion via coarse-to-fine retrieval based on code context graph. In _Proceedings of the 39th IEEE/ACM International Conference on Automated Software Engineering (ASE)_, 2024b. doi: 10.1145/3691620.3695054. URL [https://arxiv.org/abs/2406.07003](https://arxiv.org/abs/2406.07003). 
*   Liu et al. [2025] Xiangyan Liu, Bo Peng, et al. CodexGraph: Bridging large language models and code repositories via code graph databases. In _Proceedings of the 2025 Annual Conference of the North American Chapter of the Association for Computational Linguistics (NAACL)_, 2025. URL [https://arxiv.org/abs/2408.03910](https://arxiv.org/abs/2408.03910). 
*   Ouyang et al. [2025] Sichao Ouyang, Dong Wang, Rongxin Weng, Xiaobo Long, Yukun Xue, Haina Gao, Shaoguang Zhong, Wenjie Liu, Chengcheng Li, and Gang Cui. RepoGraph: Enhancing AI software engineering with repository-level code graph. In _Proceedings of the 13th International Conference on Learning Representations (ICLR)_, 2025. URL [https://arxiv.org/abs/2410.14684](https://arxiv.org/abs/2410.14684). 
*   Chen et al. [2025] Zhaoling Chen, Robert Tang, Gangda Deng, Fang Wu, Jialong Wu, Zhiwei Jiang, Viktor Prasanna, Arman Cohan, and Xingyao Wang. LocAgent: Graph-guided LLM agents for code localization. In _Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (ACL)_, 2025. URL [https://aclanthology.org/2025.acl-long.426/](https://aclanthology.org/2025.acl-long.426/). 
*   Li et al. [2025] Jia Li et al. GraphCodeAgent: Dual graph-guided LLM agent for retrieval-augmented repo-level code generation, 2025. URL [https://arxiv.org/abs/2504.10046](https://arxiv.org/abs/2504.10046). arXiv preprint. 
*   Pan et al. [2025] Yue Pan, Zhaoling Chen, Arman Cohan, and Xingyao Wang. Prometheus: Towards long-horizon codebase navigation via unified knowledge graphs for multilingual issue resolution, 2025. URL [https://arxiv.org/abs/2507.19942](https://arxiv.org/abs/2507.19942). arXiv preprint. 
*   Cherny-Shahar and Yehudai [2026] Tsvi Cherny-Shahar and Amiram Yehudai. Repository intelligence graph: Deterministic architectural map for LLM code assistants, 2026. URL [https://arxiv.org/abs/2601.10112](https://arxiv.org/abs/2601.10112). arXiv preprint. 
*   Zhang et al. [2025b] Wuyang Zhang, Chenkai Zhang, Zhen Luo, Jianming Ma, Wangming Yuan, Chuqiao Gu, and Chenwei Feng. SemanticForge: Repository-level code generation through semantic knowledge graphs and constraint satisfaction, 2025b. URL [https://arxiv.org/abs/2511.07584](https://arxiv.org/abs/2511.07584). arXiv preprint. 
*   Tao et al. [2025b] Hongyuan Tao, Ying Zhang, Zhenhao Tang, Hongen Peng, Xukun Zhu, Bingchang Liu, Yingguang Yang, Ziyin Zhang, Zhaogui Xu, Haipeng Zhang, Linchao Zhu, Rui Wang, Hang Yu, Jianguo Li, and Peng Di. Code graph model (CGM): A graph-integrated large language model for repository-level software engineering tasks, 2025b. URL [https://openreview.net/forum?id=b98ODdeYq5](https://openreview.net/forum?id=b98ODdeYq5). OpenReview submission. 
*   Jimenez et al. [2024] Carlos E. Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, and Karthik Narasimhan. SWE-bench: Can language models resolve real-world GitHub issues? In _Proceedings of the 12th International Conference on Learning Representations (ICLR)_, 2024. URL [https://arxiv.org/abs/2310.06770](https://arxiv.org/abs/2310.06770). 
*   Wang et al. [2025] Xingyao Wang, Yangyi Chen, Lifan Yuan, Yizhe Zhang, Yunzhu Li, Hao Peng, and Heng Ji. OpenHands: An open platform for AI software developers as generalist agents. In _Proceedings of the 13th International Conference on Learning Representations (ICLR)_, 2025. URL [https://arxiv.org/abs/2407.16741](https://arxiv.org/abs/2407.16741). 
*   Jiang et al. [2023] Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, and Lili Qiu. LLMLingua: Compressing prompts for accelerated inference of large language models. In _Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing (EMNLP)_, 2023. URL [https://arxiv.org/abs/2310.05736](https://arxiv.org/abs/2310.05736). 
*   Pan et al. [2024] Zhuoshi Pan, Qianhui Wu, Huiqiang Jiang, et al. LLMLingua-2: Data distillation for efficient and faithful task-agnostic prompt compression. In _Findings of the 62nd Annual Meeting of the Association for Computational Linguistics (ACL)_, 2024. URL [https://arxiv.org/abs/2403.12968](https://arxiv.org/abs/2403.12968). 
*   Lu et al. [2022] Shuai Lu, Daya Guo, Shuo Ren, Junjie Huang, Alexey Svyatkovskiy, Ambrosio Blanco, Colin Clement, Dawn Drain, Daxin Jiang, Duyu Tang, Ge Li, Lidong Zhou, Linjun Shou, Long Zhou, Michele Tufano, Ming Gong, Ming Zhou, Nan Duan, Neel Sundaresan, Shao Kun Deng, Shengyu Fu, and Shujie Liu. ReACC: A retrieval-augmented code completion framework. In _Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (ACL)_, 2022. URL [https://arxiv.org/abs/2203.07722](https://arxiv.org/abs/2203.07722). 
*   Kohler et al. [2025] Severin Kohler, Raphael Bild, Alexander Kiel, Stefan Stengel, and Dominik Heider. FHIRconnect: A bidirectional transformation engine between openEHR and HL7 FHIR. _arXiv preprint arXiv:2511.14618_, 2025. URL [https://arxiv.org/abs/2511.14618](https://arxiv.org/abs/2511.14618).