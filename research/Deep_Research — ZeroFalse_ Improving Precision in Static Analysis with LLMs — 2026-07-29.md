---
title: "ZeroFalse: Improving Precision in Static Analysis with LLMs"
type: source
created: "2026-07-29T17:10:32.587515"
source: "https://arxiv.org/html/2510.02534"
word_count: 11355
tags: [research-source, web]
anchor_id: "d6321a89d"
---
ZeroFalse: Improving Precision in Static Analysis with LLMs
ZeroFalse: Improving Precision in Static Analysis with LLMs
Mohsen Iranmanesh
Simon Fraser University
Burnaby
Canada
mia32@sfu.ca
,
Sina Moradi Sabet
Amirkabir University of Technology
Tehran
Iran
sina.moradi@aut.ac.ir
,
Sina Marefat
K. N. Toosi University of Technology
Tehran
Iran
sina.marefat@email.kntu.ac.ir
,
Ali Javidi Ghasr
Ferdowsi University of Mashhad
Mashhad
Iran
alijavidighasr@mail.um.ac.ir
,
Allison Wilson
Cyber Risk Solutions
Canada
awilson@cyberrisk-solutions.com
,
Iman Sharafaldin
Forward Security
Vancouver
Canada
i.sharafaldin@fwdsec.com
and
Mohammad A. Tayebi
Simon Fraser University
Burnaby
Canada
tayebi@sfu.ca
(2026)
Abstract.
Static Application Security Testing (SAST) tools are integral to modern software development, yet their adoption is undermined by excessive false positives that weaken developer trust and demand costly manual triage. We present
ZeroFalse
, a framework that integrates static analysis with large language models (LLMs) to reduce false positives while preserving coverage.
ZeroFalse
treats static analyzer outputs as structured contracts, enriching them with flow-sensitive traces, contextual evidence, and CWE-specific knowledge before adjudication by an LLM. This design preserves the systematic reach of static analysis while leveraging the reasoning capabilities of LLMs. We evaluate
ZeroFalse
across both benchmarks and real-world projects using ten state-of-the-art LLMs. Our best-performing models achieve F1-scores of 0.912 on the OWASP Java Benchmark and 0.955 on the OpenVuln  dataset, maintaining recall and precision above 90%. Results further show that CWE-specialized prompting consistently outperforms generic prompts, and reasoning-oriented LLMs provide the most reliable precision–recall balance. These findings position
ZeroFalse
as a practical and scalable approach for enhancing the reliability of SAST and supporting its integration into real-world CI/CD pipelines.
Automated Code Analysis, Vulnerability Detection, Static Application Security Testing (SAST), False Positive Reduction, Large Language Models (LLMs)
†
†
copyright:
acmlicensed
†
†
journalyear:
2026
†
†
doi:
XXXXXXX.XXXXXXX
†
†
journal:
JACM
†
†
journalvolume:
37
†
†
journalnumber:
4
†
†
article:
111
†
†
publicationmonth:
7
†
†
ccs:
Security and privacy Software security engineering
†
†
ccs:
Security and privacy Vulnerability scanners
†
†
ccs:
Software and its engineering Software testing and debugging
†
†
ccs:
Software and its engineering Automated static and dynamic analysis
1.
Introduction
Static Application Security Testing (SAST), is a foundational pillar of the modern Software Development Lifecycle (SDLC)
(Zheng et al.,
2006
)
. By analyzing source code prior to execution, SAST tools aim to detect security vulnerabilities early, reducing remediation costs and preventing critical defects from reaching production
(McGraw,
2004
)
. Integrating automated security analysis directly into CI/CD pipelines is essential to maintain development pace while building secure software
(Wadhams et al.,
2024
; Putra and Kabetta,
2022
)
.
However, the practical efficacy of SAST is severely undermined by a high rate of false positives
(Distefano et al.,
2019
)
. This sheer number of incorrect or irrelevant warnings overwhelms developers, causing “alert fatigue” and leading to a lack of trust in the tools
(Johnson et al.,
2013a
; Sadowski et al.,
2018
; Imtiaz et al.,
2019
; Johnson et al.,
2013b
)
. Consequently, valid alerts are often ignored, allowing genuine vulnerabilities to persist. While traditional mitigation techniques like rule-set tuning, combining dynamic analysis with static analysis
(Busse et al.,
2022
)
, fuzzing
(Wüstholz and Christakis,
2020
; Luo et al.,
2023
; Wen et al.,
2020
)
, and conventional machine learning classifiers exist
(Heckman and Williams,
2009
; Lee et al.,
2019
; Hanam et al.,
2014
)
, they often lack the deep semantic understanding required to differentiate between a true vulnerability and a benign coding pattern, proving insufficient to solve the problem at scale
(Heckman and Williams,
2011
)
.
The advent of LLMs presents a transformative opportunity to overcome this long-standing challenge. With a powerful capacity to comprehend and reason about both natural language and source code
(Hou et al.,
2024
)
, LLMs can analyze the rich context surrounding a potential vulnerability, from developer comments to complex data flows, in a manner previously unattainable for automated systems
(Chen et al.,
2021
; Nam et al.,
2024
)
. While there is a growing body of work on applying LLMs to vulnerability detection
(Keltek et al.,
2025
; Liu et al.,
2024b
; Yin et al.,
2024
; Li et al.,
2023
; Yang et al.,
2025b
)
, research on hybrid solutions that use LLMs to improve static analysis results remains limited. LLM4SA
(Wen et al.,
2024
)
was the first LLM-based approach to mitigating false positives in static analysis. Building on this, LLM4FPM
(Chen et al.,
2024
)
applies code slicing to provide LLMs with concise yet complete code contexts for each alert. Although both frameworks showed promise, their evaluations were limited to a small set of CWEs and did not explore differences between vulnerability types. Furthermore, neither study systematically compared the performance of different LLMs, whether open-source or commercial. These limitations motivated our work, which expands CWE coverage and benchmarks multiple state-of-the-art LLMs under a unified evaluation setting.
In this paper, we introduce
ZeroFalse
a novel framework that leverages LLMs to enhance the precision of static analysis by intelligently filtering false positives. Our approach is grounded in a key hypothesis: a “one-size-fits-all” approach is suboptimal for the diverse landscape of vulnerabilities. Instead,
ZeroFalse
is designed to take advantage of CWE-specific optimization, tailoring the analysis to the unique characteristics of different vulnerability classes (e.g., SQL Injection vs. Cross-Site Scripting) to achieve superior accuracy. Our framework systematically provides the LLM with crucial context, including not only code snippets from the functions containing the alert but also the precise dataflow path identified by the SAST tool, enriched with CWE-aware metadata (such as the type of vulnerability, CWE-specific micro-rubrics, boundary checklist, and context-specific patterns). This CWE-driven context enables the LLM to reason about vulnerabilities in a more specialized manner, thereby effectively reducing false positives.
To assess our approach, we conduct a large-scale empirical study of
ZeroFalse
using ten state-of-the-art LLMs spanning major families, including Google Gemini, OpenAI GPT, xAI Grok, Mistral, DeepSeek, and Qwen. This diversity ensures that our findings are not biased toward a single architecture or training paradigm (e.g., dense vs. mixture-of-experts). We evaluate
ZeroFalse
on alerts generated by CodeQL over two datasets: the OWASP Java Benchmark
(OWASP Foundation,
[n. d.]
)
and OpenVuln, our curated dataset of real-world alerts from seven widely used open-source projects.
Across both datasets,
ZeroFalse
consistently improves false-positive mitigation while maintaining high recall. On OWASP, models such as
grok-4
(F1=0.912) and
gemini-2.5-pro
(F1=0.910) achieved strong precision–recall trade-offs, while
gpt-oss-20b
delivered the highest recall (0.900). On the more challenging OpenVuln  dataset,
gpt-5
emerged as the clear leader (F1=0.955, Recall=0.9142), followed by
grok-4
(F1=0.923) and
gpt-oss-20b
(F1=0.904). In contrast, some large-scale models, such as
gemini-2.5-pro
, collapsed under real-world noise (F1=0.372). These results confirm that reasoning-oriented LLMs, supported by CWE-specific prompting, provide the most reliable false-positive reduction, while raw scale or extended context windows alone do not guarantee generalization.
In summary, this paper makes the following contributions:
1
)
1)
ZeroFalse
framework: a principled integration of static analysis with LLM-based adjudication, leveraging structured evidence, CWE-aware prompting, and deterministic outputs;
2
)
2)
Comprehensive evaluation: a large-scale study of LLMs for false-positive reduction in static analysis, spanning multiple datasets, and covering a diverse set of nine widely used LLMs; and
3
)
3)
Empirical insights: evidence that CWE-specialization and reasoning-oriented architectures deliver substantial improvements in precision without compromising recall.
Our findings show that combining the strengths of static analysis and LLMs transforms SAST from a noisy, low-trust signal into a precise and actionable security tool. We believe
ZeroFalse
marks a step toward restoring developer confidence in automated security analysis and making it a practical pillar of secure software development at scale.
2.
Background
2.1.
Static Analysis and Limitations
SAST tools prioritize soundness over precision by relying on conservative approximations of program behavior
(Gens et al.,
2018
; Machiry et al.,
2017
)
. To minimize false negatives, they often assume that all code paths are feasible, flagging any potential dataflow from untrusted sources to sensitive sinks
(Blackshear et al.,
2018
)
. This approach, although effective in ensuring that every potentially vulnerable path is reported so that no true vulnerability is overlooked, produces frequent false positives due to several recurring factors: over-approximation of logically infeasible paths, limited semantic understanding of developer intent and custom sanitization, context-insensitive analysis across loops, branches, and interprocedural calls, and incomplete or inaccurate models of library or helper functions
(Distefano et al.,
2019
)
. To illustrate these challenges in practice, we present an example from OWASP.
Below is a code snippet from OWASP that illustrates this issue. CodeQL flags a potential SQL injection vulnerability because the untrusted input
param
flows into an SQL query string
sql
. However, the program logic ensures that the value of the variable
bar
is deterministically safe. The
param
value is inserted into a list, but after removing the first element, the final assignment retrieves a controlled list element, resulting in
"moresafe"
being selected. Despite this logic, the static analyzer only observes that
param
(a tainted source) reaches the SQL sink through
bar
. Without deep semantic reasoning about list operations, the analyzer produces a false positive. This example highlights the trade-off inherent in static analysis: maximizing coverage often requires conservative assumptions that sacrifice precision.
⬇
1
String
param
=
""
;
2
if
(
request
.
getHeader
(
"BenchmarkTest00205"
)
!=
null
)
{
3
param
=
request
.
getHeader
(
"BenchmarkTest00205"
)
;
4
}
5
param
=
java
.
net
.
URLDecoder
.
decode
(
param
,
"UTF-8"
)
;
6
7
String
bar
=
"alsosafe"
;
8
if
(
param
!=
null
)
{
9
java
.
util
.
List
<
String
>
valuesList
=
new
java
.
util
.
ArrayList
<
String
>
(
)
;
10
valuesList
.
add
(
"safe"
)
;
11
valuesList
.
add
(
param
)
;
12
valuesList
.
add
(
"moresafe"
)
;
13
14
valuesList
.
remove
(
0
)
;
//
remove
the
1st
safe
value
15
bar
=
valuesList
.
get
(
1
)
;
//
get
the
last
'safe'
value
16
}
17
18
String
sql
=
"INSERT
INTO
users
(
username
,
password
)
VALUES
(
'foo'
,
'"
+
bar
+
"'
)
"
;
2.2.
False Positive Reduction
The problem of reducing false positives in static analysis has evolved significantly over the past decades, progressing from simple heuristic filters to sophisticated machine learning techniques
(Kharkar et al.,
2022
; Lee et al.,
2019
; Heckman,
2007
; Liu et al.,
2018
)
. Nevertheless, achieving high precision without compromising recall remains a persistent challenge in software security. Traditional approaches typically involve manual rule refinement to tune sensitivity for individual projects
(Mangal et al.,
2015
)
, ranking systems that prioritize alerts based on historical patterns
(Kim and Ernst,
2007b
,
a
)
, or supervised classifiers trained on labeled datasets distinguishing true from spurious alerts
(Yüksel and Sözer,
2013
; Yoon et al.,
2014
; Zhang et al.,
2020
)
. Despite these efforts, such methods often fail to generalize across diverse codebases and struggle to capture the subtle semantic distinctions that separate genuine vulnerabilities from benign coding practices.
Recent advances in LLMs have introduced a transformative paradigm for false positive reduction. Leveraging their deep semantic reasoning capabilities, LLMs can analyze code context, data flows, and security mechanisms in ways unattainable by conventional techniques. By integrating structured outputs from static analyzers with LLM-based reasoning, these hybrid approaches substantially improve precision while preserving high recall. A crucial enabler of this integration is the Static Analysis Results Interchange Format (SARIF), which has become the de facto industry standard for representing static analysis findings in a structured and machine-readable manner
(SAR,
2023
)
. In addition to specifying issue locations and categories, SARIF provides fields for severity levels, CWE mappings, explanatory messages, and dataflow traces from source to sink. While support for these fields varies across tools, CodeQL in particular populates them comprehensively, making it well-suited for our framework. This rich representation not only facilitates interoperability across diverse analysis tools but also provides a consistent and extensible foundation for higher-level reasoning. Within our framework, SARIF functions as the central interface between traditional static analyzers and LLM-based adjudication, preserving the logical chains necessary for vulnerability identification while enabling automation, contextual enrichment, and precise evidence presentation.
2.3.
CWE Categories
CWE, maintained by MITRE, is a community-driven taxonomy of software weakness types
(The MITRE Corporation,
2025b
)
. Unlike Common Vulnerabilities and Exposures (CVE)
(The MITRE Corporation,
2025a
)
, which catalogs specific vulnerability instances, CWE provides a standardized vocabulary for recurring structural flaws in code. This taxonomy is widely adopted in secure software development, academic research, and benchmarking.
In this study, we focus on CWE categories that capture common and high-impact security flaws across web and systems software. Injection-related weaknesses (CWE-078/089/090/643) arise when untrusted input is incorporated into commands or queries; they include command injection, SQL injection, LDAP injection, format string vulnerabilities, and XPath injection. Web-specific weaknesses cover cross-site scripting (CWE-079), which threaten web application integrity and user trust. Path traversal (CWE-022) enables unauthorized file access through crafted input. Data protection weaknesses (CWE-327) involve insecure handling of sensitive data, such as use of obsolete cryptographic algorithms. Finally, trust boundary violations (CWE-501) capture cases where implicit assumptions about privilege separation are broken, requiring contextual reasoning about data and authority flows.
Organizing evaluation results by CWE categories provides fine-grained insight into capabilities of detection models. It highlights which classes of weaknesses benefit from pattern recognition (e.g., injection flaws with strict syntax) and which require deeper contextual reasoning (e.g., sanitization or trust boundaries). At the same time, CWE-based benchmarking has limitations: categories vary in granularity, and benchmark coverage is uneven across weaknesses. Results should therefore be interpreted as relative indicators of model strengths rather than exhaustive coverage of the security landscape.
2.4.
Characterizing LLMs for Code Analysis
LLMs have demonstrated remarkable capabilities in code understanding, capturing programming idioms, security practices, and contextual signals that extend well beyond the scope of traditional rule-based static analysis
(Fan et al.,
2023b
; Zhou et al.,
2025
)
. Unlike conventional tools that rely on predefined checks, LLMs leverage auxiliary cues such as comments, variable names, and documentation to reason about code semantics. This enables the detection of framework-specific features, sanitization techniques, and subtle dataflow risks that are often missed by static analyzers. Recent advances from OpenAI, Google, and others underscore the ability of modern LLMs to track tainted data, identify recurring vulnerability patterns, and reason across long, interprocedural code segments.
To explain the performance variations observed in our experiments, we classify the evaluated models along three axes: architectural density (dense vs. sparse), advanced reasoning frameworks, and model size. These dimensions reflect an evolving design space in which LLMs increasingly combine multiple paradigms to balance efficiency, accuracy, and reasoning depth.
Dense vs. Sparse Architectures (Mixture-of-Experts).
While most LLMs adopt the transformer architecture, they differ in parameter utilization. Dense models (e.g., DeepSeek: R1 Distill Llama 70B
(Guo et al.,
2025b
)
) activate the full parameter set for every token, maximizing capacity at the cost of efficiency. In contrast, sparse Mixture-of-Experts (MoE) models (e.g., Mixtral
(Jiang et al.,
2024
)
, Gemini 2.5
(Comanici et al.,
2025
)
, DeepSeek
(Guo et al.,
2025b
)
, Qwen3-235B
(Yang et al.,
2025a
)
) selectively route tokens to specialized experts, reducing computational overhead while enabling targeted specialization for tasks such as vulnerability detection.
Advanced Reasoning Frameworks.
Recent models embed mechanisms to improve multi-step reasoning. Router-based systems (e.g., GPT-5) dynamically dispatch queries to fast or deep models. Multi-mode systems (Gemini 2.5, DeepSeek R1, Qwen3-235B) allow extended “thinking” modes. Native chain-of-thought models (OpenAI o4-mini) explicitly structure reasoning steps. Reinforcement learning approaches (DeepSeek-R1) directly train reasoning capabilities. These advances improve the ability of models to separate true vulnerabilities from false positives.
Model Size.
Model size remains a key factor in determining capability. Larger models, with hundreds of billions of parameters (e.g., Qwen3-235B, GPT-5), capture broader code and security patterns, improving semantic reasoning and vulnerability detection. However, smaller models (e.g., Mixtral 8x7B, GPT OSS20B, DeepSeek R1 Distill-70B) can achieve competitive performance when paired with effective prompting or domain-specific fine-tuning, making them suitable for cost-sensitive or latency-constrained CI/CD environments. The trade-off between size, accuracy, and deployment efficiency remains central to practical adoption.
3.
Methodology
Our proposed solution for FP reduction,
ZeroFalse
, combines the strengths of static analysis and LLMs to reduce false positives in vulnerability detection. It preserves the broad coverage of static analysis while leveraging LLM-based classification to filter out spurious findings. The central insight is to treat SARIF alerts as structured contracts that can be systematically enriched with contextual evidence, flow-sensitive annotations, and CWE-specific knowledge before being passed to an LLM for adjudication. To ensure reliability,
ZeroFalse
employs deterministic prompts, schema-constrained outputs, and a complete audit trail, enabling reproducible and trustworthy false-positive suppression at scale. Figure
1
depicts the
ZeroFalse
workflow, which transforms raw CodeQL alerts into final LLM assessments, as detailed below.
Figure 1
.
The
ZeroFalse
pipeline. CodeQL generates alerts, related code context is collected, the dataflow is extracted and annotated, CWE-specific prompts are constructed, and finally, an LLM classifies alerts to identify false positives.
†
†
:
3.1.
Canonicalization of Static Analysis Findings
The process begins by compiling each project into a CodeQL database. This database serves as a structured representation of the codebase, capturing multiple layers of program semantics, including abstract syntax trees (ASTs), control-flow graphs (CFGs), and data-flow facts that collectively enable precise static reasoning
(Szabó,
2023
)
. Once the database is built, we analyze the project by executing the standard CodeQL security query pack, which contains a standardized collection of queries curated by the CodeQL community and aligned with well-established vulnerability categories such as the CWE taxonomy. This ensures a broad coverage of common software weaknesses without introducing bias from custom-tuned rules.
For every query result, we retain a set of essential attributes that provide both descriptive and contextual information about the finding. These include the rule or CWE identifier, primary source location, diagnostic message, and the ordered sequence of
source-to-sink trace
that encodes the step-by-step propagation of tainted data from its origin to the vulnerable sink. The latter is especially critical, as it preserves the data flow evidence required for the subsequent assessment and allows us to reason about the reachability and exploitability of a vulnerability in a flow-sensitive manner.
3.2.
Contextual Enrichment of Findings
Canonical SARIF findings are progressively enriched with multi-level contextual metadata to aid downstream assessment. Beyond raw source and sink locations,
ZeroFalse
extracts surrounding code snippets, enclosing methods and function signatures to clarify how values propagate across calls.
To refine these representations,
ZeroFalse
uses
flow-sensitive annotations
from a CodeQL SARIF file, which describe how untrusted data moves through program states. These annotations mark points of taint introduction, propagation, and validation along the source-to-sink trace. Each annotation also identifies whether a mitigation step (e.g., escaping functions, type casts, or sanitizers) occurs in the flow, and whether it is incomplete or potentially bypassable. For instance, in the trace below, annotations are recorded as
Message
entries alongside each step. These messages capture the semantics of the operation—for example,
getHeader(...): String
indicates taint introduction, while
decode(...): String
signals a potential mitigation.
⬇
1
String
sql
=
"SELECT
.
.
.
PASSWORD='"
+
bar
+
"'"
;
2
Dataflow
Trace
:
3
[1]
SOURCE
:
param
=
[[[
request
.
getHeader
(
"BenchmarkTest00193"
)
;
]]]
4
Message
:
getHeader
(
...
)
:
String
5
6
[2]
STEP
:
param
=
java
.
net
.
URLDecoder
.
decode
(
[[[
param
,
]]]
"UTF-8"
)
;
7
Message
:
param
:
String
8
9
[3]
STEP
:
param
=
[[[
java
.
net
.
URLDecoder
.
decode
(
param
,
"UTF-8"
)
;
]]]
10
Message
:
decode
(
...
)
:
String
11
12
[4]
SINK
:
connection
.
prepareStatement
(
[[[
sql
,
]]]
new
String
[]
{
"Column1"
,
"Column2"
}
)
;
13
Message
:
sql
This enriched representation ensures that every operation along the source-to-sink path is explicitly documented, including whether it contributes to sanitization or leaves the flow exploitable. By combining structural, semantic, and project-level features, contextual enrichment produces a representation that is sufficiently rich for LLM-based interpretation while remaining faithful to the static analysis output. This stage bridges the gap between the rigid yet precise abstractions of static analysis and the flexible reasoning capabilities of LLMs, ensuring that downstream classification is both informed and reproducible.
3.3.
Prompt Engineering
The effectiveness of LLM adjudication depends critically on prompt reliability. To this end,
ZeroFalse
employs four design goals: (i) prompts must be
evidence-gated
, restricting reasoning strictly to SARIF findings and enrichment artifacts; (ii) they must be
deterministic
, with fixed templates and stable field ordering; (iii) responses must be
schema-constrained
, enabling automatic validation and aggregation; and (iv) prompts must be
CWE-aware
, incorporating micro-rubrics that encode sink semantics and common boundry controls. These principles establish the foundation on which the prompt template is built.
Figure 2
.
Structure of the adjudication prompt template, divided into five ordered segments.
†
†
:
Template Structure.
Building on these goals, each adjudication prompt is assembled from a five-part template (Figure
2
) that guides the model through a controlled reasoning process while minimizing variability. The template specifies: (1) a fixed system role with guardrails requiring JSON-only output; (2) scope and evidence constraints that forbid speculation or prompt injection; (3) a CWE-specific rubric highlighting risky patterns, benign code idioms, and non-sanitizers; (4) a short interpretation checklist to standardize decision criteria; and (5) a strict output schema. Together, these segments transform enriched findings into a consistent adjudication task.
Parametric Compilation.
Prompts are generated from a single template with placeholders populated from
ZeroFalse
’s enrichment stage:
{cwe_id}
,
{rule_id}
,
{message}
,
{code_snippet}
,
{vulnerability_location}
, and
{annotated_trace}
. All fields and ordering are deterministic so identical SARIF inputs yield byte-identical prompts.
Schema-constrained Decoding.
Once prompts are issued, LLM responses are validated against a minimal JSON schema that enforces consistent output and prevents extraneous text. This schema includes a Confidence field, which is calibrated by observable evidence to quantify the model’s certainty:
High
when violations are explicit,
Medium
for common but inconclusive patterns,
Low
when key facts are absent. These calibrated levels guide further investigation by developers or security specialists, ensuring that ambiguous cases receive appropriate attention.
Hardening Measures.
To further guarantee robustness, the scope section explicitly forbids interpreting text within code or trace blocks as instructions, thereby resisting prompt injection.
CWE Micro-rubrics.
Finally, each CWE is paired with a compact, rubric (10–20 declarative rules) that enumerates high-risk patterns, safe idioms, and operations often mistaken for sanitizers. These rubrics encode domain-specific knowledge in a lightweight form, guiding adjudication while leaving sufficient token budget for evidence.
For example, in CWE-501 (Trust Boundary Violation), the rubric emphasizes the presence or absence of authentication and authorization checks at trust boundaries. At runtime, the relevant code slice and annotated trace are injected into the template, producing a fully grounded adjudication prompt consistent with the principles above.
At inference time, we use deterministic decoding to enforce JSON-only output. Every adjudication stores the instantiated prompt text and model output. This provenance, combined with
ZeroFalse
’s findings canonicalization (Section
3.1
) and contextual enrichment (Section
3.2
), yields end-to-end reproducibility and a complete audit trail for FP suppression at scale.
Algorithm 1
Code Context Extraction Algorithm
1:
SARIF file with source-to-sink dataflow, project source code, MethodLocator tool
2:
Structured code context segments for LLM adjudication
3:
for all
alerts in SARIF
do
4:
Parse dataflow steps (source, intermediate, sink) with file/line references
5:
Locate method boundaries (name, start/end line, signature) using MethodLocator
6:
Extract exact source line for each step
7:
if
two consecutive steps occur in the same method
then
8:
Extract intermediate lines between them
9:
Record variable definitions, assignments, and transformations
10:
end
if
11:
if
trace spans multiple methods
then
12:
Capture method signatures and call sites
13:
Include arguments and return values propagating taint
14:
end
if
15:
Preserve ordering, file references, and provenance
16:
Write enriched context to output directory (one file per alert)
17:
end
for
3.4.
Code Context
Extracting precise code context for each alert is a critical step in the
ZeroFalse
pipeline. Although SARIF dataflow traces capture taint propagation, they often lack completeness: variable definitions may be unresolved, interprocedural paths may terminate prematurely, and non-canonical sanitization constructs may evade recognition. These deficiencies highlight that raw dataflow information alone is inadequate for reliable vulnerability adjudication.
In function-level or single-file benchmarks, the complete program context can be directly embedded in the prompt. Real-world codebases, however, span millions of lines, with alerts propagating across multiple files, call chains, and control-flow boundaries. While modern LLMs support extended contexts (up to 2M tokens in state-of-the-art models
(Velloso,
2024
)
), indiscriminate inclusion of entire files or functions is computationally infeasible or inefficient and introduces substantial noise.
ZeroFalse
instead applies a structured context-extraction strategy that reconstructs the precise code path between the dataflow steps reported by the analyzer.
Algorithm 1 presents the
ZeroFalse
context extraction procedure. This algorithm ensures that the LLM receives exactly the evidence required to assess whether an alert corresponds to a genuine vulnerability or a false positive. Unlike some of the previous approaches such as IRIS
(Li et al.,
2025a
)
, which capture a fixed window of lines around each dataflow step,
ZeroFalse
dynamically reconstructs the complete propagation path between intra- and interprocedural boundaries. This reconstruction recovers missing definitions, preserves control and data dependencies, and highlights irregular sanitization patterns. As a result, the model can make decisions on a context-sensitive representation rather than on a truncated or noisy code snippet.
3.5.
LLM-Guided Assessment
In the final stage, canonical findings, enriched with contextual metadata, flow-sensitive annotations, and CWE-aware reasoning, are subjected to structured assessment guided by an LLM. Each candidate vulnerability is framed with its CWE identifier, annotated trace, and relevant code slice. This information is compiled into a deterministic prompt that specifies the classification task unambiguously.
Findings are evaluated independently to preserve a one-to-one mapping with their originating SARIF records, and all prompts and responses are logged to provide a complete audit trail. The outputs of this stage are a set of labeled adjudicated alerts that can be directly compared against benchmark ground truth to quantify
ZeroFalse
performance.
Table 1.
True Vulnerabilities and False Positive case counts per CWE in OWASP. The table reports only the test cases that triggered a CodeQL alert
CWE
False Positive
True Vulnerability
Total
CWE-022
66
133
199
CWE-078
64
126
190
CWE-079
90
246
336
CWE-089
207
272
479
CWE-090
13
27
40
CWE-327
54
293
347
CWE-330
0
218
218
CWE-501
24
83
107
CWE-614
0
36
36
CWE-643
7
15
22
Total
525
1,449
1,974
Table 2.
True Vulnerability (TV) and False Positive (FP) cases in real-world projects (OpenVuln  dataset)
Project
LOC
Version
CVE
FP
TV
Total
jeremylong / DependencyCheck
28.3K
3.1.2
CVE-2018-12036
1
5
6
apache / jspwiki
58.8K
2.11.3
CVE-2022-46907
10
0
10
keycloak / keycloak
615.6K
21.1.1
CVE-2022-4361
19
0
19
zeroturnaround / zt-zip
6.8K
1.12
CVE-2018-1002201
1
4
5
undertow-io / undertow
83.5K
1.0.16
CVE-2014-7816
1
2
3
hapifhir / org.hl7.fhir.core
3.4M
5.6.105
CVE-2023-28465
2
1
3
perwendel / spark
9.8K
2.5.1
CVE-2016-9177
1
11
12
Total
35
23
58
4.
Evalution
This section presents the empirical evaluation of ZeroFalse. We first define the evaluation metrics used to assess the performance of different LLMs in identifying false positives (FPs). We then address each of our research questions by analyzing the data from our experiments. Our experiment is designed to address the following research questions:
RQ1:
How effective is
ZeroFalse
in reducing FPs generated by static analysis tools?
RQ2:
What is the impact of prompt engineering on the performance of
ZeroFalse
?
RQ3:
How does
ZeroFalse
perform across different CWE categories?
RQ4:
How does the choice of LLM architecture affect FP reduction performance?
4.1.
Experimental Setup
Datasets.
We evaluate our approach on two different datasets,described below.
⊳
\triangleright
OWASP.
A standard testbed with 1,974 Java cases across 10 CWE categories, providing ground-truth labels for static analysis. Table
1
summarizes CWE-level statistics for OWASP. The table reports only the test cases that triggered a CodeQL alert.
⊳
\triangleright
OpenVuln.
To evaluate false-positive mitigation in realistic settings, we curated OpenVuln, a dataset from seven well-known open-source Java projects with vulnerabilities reported in the GitHub Security Advisory database. For each vulnerability, we collected the vulnerable version and the corresponding patch, executed CodeQL standard queries on the vulnerable version, and labeled alerts as
vulnerable
or
non-vulnerable
by directly comparing with the corresponding fixes. This process yields a high-confidence, real-world benchmark dataset, which we make publicly available to facilitate reproducibility and future research in vulnerability detection. Table
2
presents the projects included in OpenVuln  and the distribution of safe and vulnerable cases across these projects.
Model Selection.
For evaluation, we selected 10 LLMs spanning two categories, as summarized in Table
3
:
⊳
\triangleright
Proprietary models:
Gemini 2.5 Pro, GPT-5, and GPT-O4 mini, Grok4
⊳
\triangleright
Open-weight models:
DeepSeek R1, Qwen3-235B, GPT OSS120B, DeepSeek R1 Distill Llama-70B, GPT OSS20B and Mixtral-8x7B-instruct.
All models were accessed through their official APIs or repositories to ensure consistency and to reflect the latest production releases, with a temperature setting of 0 to ensure deterministic outputs.
Metrics.
We evaluate
ZeroFalse
by framing FP reduction as a binary classification task. Each alert is labeled as a genuine vulnerability or a false positive, yielding outcomes of true positive (TP), false positive (FP), true negative (TN), and false negative (FN). From these, we compute standard metrics: precision (
T
​
P
T
​
P
+
F
​
P
\tfrac{TP}{TP+FP}
), the accuracy of positive predictions; recall (
T
​
P
T
​
P
+
F
​
N
\tfrac{TP}{TP+FN}
), the ability to detect real vulnerabilities; and F1-score (
2
⋅
precision
⋅
recall
precision
+
recall
2\cdot\tfrac{\text{precision}\cdot\text{recall}}{\text{precision}+\text{recall}}
), the harmonic mean of precision and recall, providing a single measure of overall detection performance. For aggregated evaluations we compute metrics globally by summing TP, FP, and FN before applying the F1 formula.
Table 3
.
Technical Specifications of LLMs for FP Reduction Analysis
Series
Version
Parameters (B)
Spec.
Arch.
Context (K)
Key Reasoning Features
DeepSeek
deepseek-r1
671 / 37 (active)
Reasoning
MoE
128
RL-trained for reasoning
deepseek-r1-distill-llama-70b
70
Reasoning
Dense
131
Reasoning distilled from R1 teacher
Google
gemini-2.5-pro
Undisclosed
General
MoE
1000
Controllable "thinking budget"
xAI
grok-4
Undisclosed
General
Undisclosed
128
Real-time data integration
Mistral AI
mixtral-8x7b-instruct
46.7 / 12.9 (active)
General
MoE
32
Efficient instruction-following
OpenAI
o4-mini
Undisclosed
General
Undisclosed
128
Instruction hierarchy for reliability
gpt-5
Undisclosed
General
Undisclosed
400
Dynamic router for "thinking" model
gpt-oss-120b
117 / 5.1 (active)
Reasoning
Undisclosed
131
Open-weight for reasoning/agents
gpt-oss-20b
21 / 3.6 (active)
Reasoning
Undisclosed
131
Efficient on-device reasoning
Qwen
qwen3-235b-a22b
235 / 22 (active)
General
MoE
32-262
Optional dedicated "thinking mode"
4.2.
False Positive Mitigation (RQ1)
As shown in Figure
3
, across both datasets, all models achieve high precision, indicating that they rarely suppress true vulnerabilities. The key differentiator lies in recall: while some models aggressively filter false positives, others are far more conservative. On OWASP,
grok-4
(F1 = 0.912) and
gemini-2.5-pro
(F1 = 0.910) deliver the strongest overall performance, balancing high precision (
≈
\approx
0.98) with strong recall (
>
>
0.85). OpenAI’s OSS models also perform well, with
gpt-oss-20b
achieving the highest recall (0.900) and competitive F1 (0.884). By contrast,
mixtral-8x7b-instruct
fails to generalize, with recall collapsing to 0.135 and F1 dropping to 0.217, making it the weakest performer on OWASP.
On the OpenVuln  dataset, the ranking shifts.
gpt-5
emerges as the clear leader, achieving the highest F1 (0.955) through near-perfect recall (0.914) while maintaining strong precision (1).
grok-4
also excels (F1 = 0.923) with perfect precision and balanced recall (0.857). In contrast,
gemini-2.5-pro
, while maintaining perfect precision, suffers from very low recall (0.229), leading to an F1 of only 0.372—the weakest result on OpenVuln. This pattern suggests that some models, particularly
gemini-2.5-pro
and
deepseek-r1
, adopt overly conservative suppression strategies that fail to scale to noisy real-world data.
Overall,
grok-4
and
gpt-5
stand out as the most reliable across both OWASP and OpenVuln, consistently achieving the best trade-off between precision and recall. Models like
gemini-2.5-pro
and
deepseek-r1
, though extremely safe, offer limited practical benefit due to low recall, while
mixtral-8x7b-instruct
lags on synthetic benchmarks. These results highlight that while many LLMs can reduce false positives, only frontier-scale models achieve robustness across both controlled and real-world contexts.
0
0.5
0.5
1
1
gpt-oss-20b
gpt-oss-120b
grok-4
gemini-2.5-pro
o4-mini
gpt-5
qwen3-235b-a22b
deepseek-r1
deepseek-r1-distill
mixtral-8x7b-instruct
0.9
0.9
0.874
0.874
0.855
0.855
0.851
0.851
0.84
0.84
0.815
0.815
0.778
0.778
0.667
0.667
0.573
0.573
0.135
0.135
Recall
0
0.5
0.5
1
1
gemini-2.5-pro
grok-4
deepseek-r1
qwen3-235b-a22b
deepseek-r1-distill
gpt-oss-120b
o4-mini
gpt-oss-20b
gpt-5
mixtral-8x7b-instruct
0.978
0.978
0.976
0.976
0.972
0.972
0.964
0.964
0.941
0.941
0.921
0.921
0.907
0.907
0.869
0.869
0.806
0.806
0.555
0.555
Precision
0
0.5
0.5
1
1
grok-4
gemini-2.5-pro
gpt-oss-120b
gpt-oss-20b
o4-mini
qwen3-235b-a22b
gpt-5
deepseek-r1
deepseek-r1-distill
mixtral-8x7b-instruct
0.912
0.912
0.91
0.91
0.897
0.897
0.884
0.884
0.872
0.872
0.861
0.861
0.811
0.811
0.791
0.791
0.712
0.712
0.217
0.217
F1-score
((a))
OWASP results.
0
0.5
0.5
1
1
gpt-oss-20b
gpt-5
o4-mini
grok-4
gpt-oss-120b
mixtral-8x7b-instruct
qwen3-235b-a22b
deepseek-r1-distill
deepseek-r1
gemini-2.5-pro
0.94
0.94
0.91
0.91
0.91
0.91
0.86
0.86
0.83
0.83
0.74
0.74
0.66
0.66
0.54
0.54
0.49
0.49
0.23
0.23
Recall
0
0.5
0.5
1
1
gpt-5
grok-4
deepseek-r1
qwen3-235b-a22b
gemini-2.5-pro
gpt-oss-120b
gpt-oss-20b
o4-mini
deepseek-r1-distill
mixtral-8x7b-instruct
1
1
1
1
1
1
1
1
1
1
0.88
0.88
0.87
0.87
0.84
0.84
0.83
0.83
0.81
0.81
Precision
0
0.5
0.5
1
1
gpt-5
grok-4
gpt-oss-20b
o4-mini
gpt-oss-120b
qwen3-235b-a22b
mixtral-8x7b-instruct
deepseek-r1-distill
deepseek-r1
gemini-2.5-pro
0.96
0.96
0.92
0.92
0.9
0.9
0.88
0.88
0.85
0.85
0.79
0.79
0.77
0.77
0.66
0.66
0.65
0.65
0.37
0.37
F1-score
((b))
OpenVuln  results.
Figure 3
.
Comparison of models sorted by Precision, Recall, and F1-score. (a) OWASP. (b) OpenVuln.
Table 4
.
F1-score comparison between the baseline and optimized
ZeroFalse
prompts on OWASP and OpenVuln. The improvement (
Δ
\Delta
) quantifies the impact of prompt engineering, with negative values indicating performance declines relative to the baseline.
OWASP
OpenVuln
Series
Version
Baseline F1
Optimized F1
Improvement (
Δ
\Delta
)
Baseline F1
Optimized F1
Improvement (
Δ
\Delta
)
DeepSeek
deepseek-r1
0.895
0.791
↓
\downarrow
-0.104
0.458
0.654
↑
\uparrow
+0.196
deepseek-r1-distill
0.785
0.712
↓
\downarrow
-0.073
0.559
0.655
↑
\uparrow
+0.096
Gemini
gemini-2.5-pro
0.892
0.910
↑
\uparrow
+0.018
0.615
0.372
↓
\downarrow
-0.243
Grok
grok-4
0.830
0.912
↑
\uparrow
+0.082
0.655
0.923
↑
\uparrow
+0.268
Mistral
mixtral-8x7b
0.128
0.217
↑
\uparrow
+0.089
0.553
0.769
↑
\uparrow
+0.216
OpenAI
o4-mini
0.784
0.872
↑
\uparrow
+0.088
0.800
0.877
↑
\uparrow
+0.077
gpt-5
0.758
0.811
↑
\uparrow
+0.053
0.621
0.955
↑
\uparrow
+0.334
gpt-oss-120b
0.825
0.897
↑
\uparrow
+0.072
0.620
0.853
↑
\uparrow
+0.233
gpt-oss-20b
0.690
0.884
↑
\uparrow
+0.194
0.523
0.904
↑
\uparrow
+0.381
Qwen
qwen3-235b-a22b
0.893
0.861
↓
\downarrow
-0.032
0.590
0.793
↑
\uparrow
+0.203
Conclusion for RQ1
ZeroFalse
shows that LLMs can substantially reduce false positives in static analysis by automating alert triage. High precision and F1 across both synthetic and real-world benchmarks confirm its reliability, easing developer workload by suppressing spurious reports. Performance, however, varies with model scale and architecture: frontier models such as
grok-4
and
gpt-5
generalize best, while smaller models sacrifice recall. This underscores that effective triage depends critically on LLM design.
4.3.
Prompt Engineering Impact (RQ2)
Prompt engineering is central to steering the reasoning abilities of LLMs in security adjudication. To assess its impact, we evaluate how prompt structure and information richness influence false-positive reduction. Specifically, we compare two prompt designs on both OWASP and OpenVuln.
⋄
\diamond
Baseline Prompt:
Provides only minimal context: the rule ID, the alert message, and a local code snippet surrounding the dataflow steps. For OpenVuln, this includes five lines before and after each step; for OWASP, the entire test file is supplied due to its brevity. Deliberately, it omits dataflow traces and CWE-specific guidance, requiring the model to rely solely on local context.
⋄
\diamond
Optimized Prompt:
The optimized prompt developed in our framework (Section
3.3
), augmenting the baseline with a complete annotated source-to-sink trace, a CWE-specific micro-rubric encoding domain knowledge, and a structured adjudication checklist. This design tests whether guided, evidence-rich prompting yields superior performance.
As shown in Table
4
, the optimized
ZeroFalse
prompt improved F1-scores for most models on OWASP, with particularly large gains for
gpt-oss-20b
and
grok-4
. Even on synthetic benchmarks, structured context and domain knowledge proved beneficial. A few models (e.g.,
deepseek-r1
) showed slight regressions, suggesting that heavily structured prompts may conflict with certain architectures tuned for simpler inputs.
On OpenVuln, the benefits of the optimized
ZeroFalse
prompt are larger and more consistent, with models such as
gpt-5
and
gpt-oss-20b
showing dramatic F1 gains. As code complexity and source–sink distance increase, enriched dataflow context becomes essential, while the baseline prompt fails to capture long-range dependencies. The sole exception was
gemini-2.5-pro
, which regressed under structured guidance.
To evaluate real-world projects,
ZeroFalse
employs the context extraction method described in Section 3.4 to construct concise, evidence-rich inputs for LLMs. In practice, this strategy improved both reliability and performance. For example, with
mixtral-8x7b-instruct
(32,768-token limit), the number of API call failures due to context overflow dropped by 50%, from 14 with the baseline prompt to 7 with the
ZeroFalse
prompt. Interestingly, this reliability gain coincided with a substantial improvement in predictive accuracy, with F1 rising from 0.553 to 0.769. By simultaneously reducing context-size errors and boosting accuracy, the
ZeroFalse
pipeline demonstrates greater robustness and a more cost-effective path to deployment.
Conclusion for RQ2
Contextual enrichment and structured reasoning are critical for effective false-positive reduction. While helpful on benchmarks, they are transformative on complex real-world code. The
ZeroFalse
prompt, combining dataflow traces with CWE-specific guidance, consistently outperforms the baseline, showing that structured context matters more than raw snippe.
0.903
0.030
0.886
0.915
0.970
0.886
0.936
0.921
0.789
0.845
0.849
0.116
0.951
0.764
0.962
0.836
0.976
0.879
0.754
0.807
0.953
0.634
0.983
0.983
1.000
0.983
1.000
0.989
0.841
0.882
0.935
0.062
0.938
0.941
0.947
0.944
0.947
0.886
0.714
0.846
1.000
0.000
0.960
1.000
1.000
1.000
1.000
0.960
0.762
0.762
0.615
0.000
0.036
0.036
0.034
0.564
0.000
0.000
0.000
0.000
0.939
0.057
0.864
1.000
1.000
0.863
0.979
0.894
0.703
0.800
1.000
0.000
0.923
1.000
1.000
1.000
1.000
0.923
0.833
0.833
OSS20B
Mixtral 7B
GPT-5
O4 mini
grok-4
OSS120B
Gemini 2.5 Pro
Qwen3-235b
DeepSeek Distill
DeepSeek-R1
CWE-022
CWE-078
CWE-079
CWE-089
CWE-090
CWE-327
CWE-501
CWE-643
Figure 4
.
Heatmap of F1-scores across CWE categories (rows) and models (columns) on OWASP. Lighter shading indicates higher performance.
†
†
:
4.4.
Performance in CWE Categories (RQ3)
The heatmap in Fig.
4
reveals substantial variation in model effectiveness across CWE categories on OWASP. Overall, frontier-scale models such as
gpt-5
,
grok-4
, and
gemini-2.5-pro
consistently achieve the highest F1-scores, with several categories (e.g., CWE-078, CWE-089, CWE-643) approaching perfect performance. In contrast, smaller models such as
mixtral-7b
and
deepseek-r1
display pronounced weaknesses, including near-zero F1 for certain categories, indicating poor generalization.
Performance is also highly CWE-dependent. Injection-related weaknesses (CWE-078, CWE-089) and cross-site scripting (CWE-079) are reliably detected by frontier models, reflecting their ability to reason about common semantic flaws. More specialized categories, such as CWE-327 (cryptographic weakness) and CWE-501 (trust boundary violation) show wider performance gaps, with only
gpt-5
and
grok-4
sustaining high scores, while others collapse to near-zero. This suggests that while state-of-the-art LLMs are capable of robust vulnerability reasoning across diverse contexts, smaller or distilled models fail to capture domain-specific patterns.
Conclusion for RQ3
Frontier models such as
gpt-5
and
grok-4
achieve near-perfect results across CWE categories, especially on injection and scripting flaws. Mid-range models (e.g.,
o4-mini
,
gpt-oss-20b
) remain effective at lower cost, while smaller ones (
mixtral-7b
,
deepseek-r1
) fail to generalize. Effective triage thus depends on both reasoning capacity and model scale, requiring alignment of LLM choice with practical constraints.
4.5.
Model Architecture Impact (RQ4)
Earlier in Section
4.2
, we summarized FP-reduction results across LLMs (Figure
3
). We now address
RQ4
by analyzing how architectural factors—model size, sparsity vs. density, context window, and explicit reasoning—affect these outcomes, with specifications in Table
3
.
⊳
\triangleright
Not All Large Models Generalize Equally.
A model’s success on synthetic benchmarks does not ensure effectiveness on real-world tasks. For instance,
gemini-2.5-pro
’s solid result on OWASP (F1=0.910) drops significantly on OpenVuln  (F1=0.372). In contrast, models like
grok-4
and
gpt-5
prove more robust, maintaining excellent F1-scores of 0.923 and 0.955 on OpenVuln, respectively. This discrepancy underscores the risk of over-relying on synthetic benchmarks to predict a model’s practical utility.
⊳
\triangleright
Scale Alone Does Not Ensure Robustness.
While large models dominate the top ranks, scale alone does not guarantee robust performance, particularly on the OpenVuln  dataset. The largest models,
gpt-5
and
grok-4
, lead with F1-scores of 0.955 and 0.923, respectively. Yet the massive
qwen3-235b-a22b
(235B) is outperformed by the much smaller
gpt-oss-20b
(21B) (0.793 vs. 0.904). Most surprisingly,
gemini-2.5-pro
excels on OWASP (0.910) but collapses on OpenVuln (0.372). These results suggest that training objectives, reasoning alignment, and generalization are more important than raw parameter count for this task.
⊳
\triangleright
Precision–recall Trade-offs Reveal Model Reliability.
The results of OpenVuln  reveal sharp trade-offs in model behavior. Several models, including
grok-4
,
gemini-2.5-pro
, and
qwen3235ba22b
, achieve perfect precision (P = 1.0), but often at the expense of recall. For example,
gemini-2.5-pro
pairs perfect precision with a recall of only 0.229, making it ineffective for practical FP reduction. By contrast,
gpt-5
(P = 1.0, R = 0.91) and
gpt-oss-20b
(P = 0.868, R = 0.943) achieve a strong balance, which is critical for deployment.
⊳
\triangleright
Context Utilization Matters More Than Context Size.
The results show that a massive context window does not inherently improve false-positive reduction.
gemini-2.5-pro
, despite a 1M-token context, achieves only 0.372 F1 on OpenVuln, whereas
gpt-5
, with a smaller 400K context, attains the highest score (0.955). This difference highlights that optimized context packing, not raw capacity, drives performance: models that reason effectively over structured evidence consistently outperform those that rely on large but unfiltered inputs. Ultimately, the ability to use context matters more than the ability to store it.
⊳
\triangleright
Reasoning Quality Drives Performance.
Models with explicit reasoning consistently dominate the more challenging benchmark, OpenVuln.
gpt-5
(dynamic routing) and
grok-4
lead on real-world code, while the smaller
o4-mini
also shows balanced strength. By contrast,
deepseek-r1
achieves perfect precision but low recall (0.486), reflecting an overly conservative style that avoids false alarms but misses true FPs. Its distilled variant,
deepseek-r1-distill-llama-70b
, inherits this cautious profile (P = 0.826, R = 0.543), demonstrating that reasoning behaviors can transfer. Ultimately, robust and well-calibrated reasoning is the critical driver of performance.
Conclusion for RQ4
Effective FP reduction depends on robust reasoning, not architectural labels such as MoE, parameter count, or context size. The strongest models (
gpt-5
,
grok-4
,
gpt-oss-20b
) balance precision and recall on complex code, while models that rely solely on scale or context capacity often fail to generalize. In practice, teams should favor models with reliable reasoning; when high recall and precision is critical, smaller instruction-tuned models (
o4-mini
) or distilled variants with inherited reasoning provide the best trade-offs.
5.
Discussion
In this section, we discuss the trade-offs in model behavior based on performance across benchmark and real-world datasets, architectural considerations, and the broader implications of our findings.
The Precision-Recall Trade-off.
In our setting, high recall reduces developer effort by filtering noise, while high precision mitigates the security risk of hiding true vulnerabilities. Our experiments show that a model’s effectiveness can be context-dependent:
⊳
\triangleright
Conservative Filters (e.g.,
Gemini 2.5 Pro
):
These models excel at precision, often at a significant cost to recall on complex, real-world code. While achieving a very high F1-score on OWASP, Gemini 2.5 Pro’s performance drops sharply on OpenVuln  due to its low recall. This makes it suitable for contexts where avoiding a single missed vulnerability is paramount, even if it means more manual review for developers.
⊳
\triangleright
Aggressive Filters (e.g.,
gpt-oss-20b
):
These models maximize recall, especially on synthetic benchmarks. They are effective for de-noising verbose tools in a first pass but are more likely to filter true positives and their performance on real-world code can be unreliable.
⊳
\triangleright
Balanced Generalizers (e.g.,
gpt-5
,
grok-4
,
o4-mini
):
These models maintain high precision and recall across both synthetic and real-world datasets, demonstrating robust generalization. Their strong and stable F1-scores on both OWASP and OpenVuln  make them excellent default choices for consistent performance in CI/CD pipelines.
No single model is universally optimal. A practical strategy is staged filtering: use an aggressive filter for an initial, high-recall pass, followed by a balanced or conservative model for a high-precision second pass, minimizing both developer effort and security risk.
Benchmark Quality and Limitations.
Our results highlight a critical gap between performance on synthetic benchmarks and real-world code. While benchmarks like OWASP are useful, they often contain artifacts—such as comments and descriptive variable names—that do not accurately reflect the complexity of production code. The stark performance drop of a model like
gemini-2.5-pro
—from a 0.91 F1-score on OWASP to 0.37 on OpenVuln —is a clear illustration of this problem. This indicates that models can overfit to benchmark patterns that do not exist in the wild. This performance delta validates our curation efforts to neutralize such artifacts and underscores the urgent need for more realistic, community-driven benchmarks. Without such resources, research risks optimizing for synthetic challenges rather than addressing real-world security engineering problems.
Cost and Architectural Trade-offs.
Model choice extends beyond accuracy to latency and cost, as shown in Figure
5
, which maps efficiency against F1-scores. High-capacity models such as
grok-4
and
gpt-5
, though expensive, deliver robust, generalizable performance, making them suitable for offline audits or final adjudication in critical pipelines. In contrast,
gemini-2.5-pro
appears strong on OWASP but collapses on OpenVuln, illustrating the risk of relying on benchmarks alone. Efficient models like
o4-mini
occupy the low-cost, low-latency quadrant while maintaining consistent F1 across datasets, making them well-suited for pre-commit hooks and budget-conscious CI/CD use. These results highlight the need to align model selection with workflow demands and real-world reliability, not benchmark scores.
((a))
OWASP
((b))
OpenVuln
Figure 5
.
The figure compares model performance on OWASP (left) and OpenVuln  (right), with bubbles positioned by latency (X-axis) and cost (Y-axis), and sized by F1-score to illustrate efficiency and generalization.
Core Challenges in Automated Adjudication.
Despite strong results, several challenges remain.
(i) Semantic reasoning vs. syntactic heuristics.
LLMs are better at understanding semantics than traditional static analyzers, but they still struggle to fully grasp developer intent, especially concerning custom sanitization or business logic.
(ii) Contextual blindness.
Providing the full context of a multi-file vulnerability is often infeasible. Our dataflow-based context extraction helps, but defining “sufficient context” remains an open research problem.
(iii) Evolving codebases.
As languages, frameworks, and vulnerability classes (CWEs) evolve, prompts and models can become stale. Continual evaluation and fine-tuning are essential for maintaining long-term robustness.
6.
Related Work
Automated Program Repair.
LLMs have recently been investigated for automated program repair, demonstrating promising capabilities in vulnerability remediation
(Berabi et al.,
2024
; Fu et al.,
2023
; Islam et al.,
2024
; Nong et al.,
2024
)
. Prior studies show that models such as GPT-4 can generate plausible patches when combined with strategies like self-consistency, adaptive prompting, and ensemble filtering
(Ahmed and Devanbu,
2023
; Fan et al.,
2023a
; Pearce et al.,
2022
)
. More specialized frameworks, such as APPPatch
(Nong et al.,
2025
)
, further advance this direction by isolating vulnerable code regions, synthesizing candidate fixes, and validating them automatically, achieving strong results on real-world CVEs. Collectively, these efforts underscore the growing potential of LLMs to bridge the gap between static vulnerability detection and fully automated remediation.
Vulnerability Detection with LLMs.
LLMs have been studied as complements to static analysis, from reducing false positives in specific cases
(Li et al.,
2023
)
and uncovering flaws missed by CodeQL
(Ma et al.,
2024
; Sun et al.,
2023
)
to broader evaluations showing strong but unstable performance
(Lin and Mohaisen,
2025
)
, persistent challenges despite fine-tuning
(Zhang et al.,
2025
)
, and steep drops on complex reasoning
(Liu et al.,
2024a
)
. Context has proven critical: interprocedural and commit-level information
(Yildiz et al.,
2025
)
, context-rich benchmarks
(Li et al.,
2025b
)
, natural language and contrastive prompts
(Ceka et al.,
2024
)
, CWE-specific classifiers
(Atiiq et al.,
2024
)
, and repository-level auditing with memory and validation
(Guo et al.,
2025a
)
all improve results. Advances in training further extend applicability, including reinforcement learning for reasoning
(Simoni et al.,
2025
)
, syntax- and semantic-aware pretraining
(Li et al.,
2025c
)
, and synthesizing analyzers from patches to find long-latent Linux kernel bugs
(Yang et al.,
2025b
)
. Collectively, these works show LLMs advance vulnerability detection through enriched context, tailored prompting, and specialized training, while challenges in scalability and robustness remain.
False Positive Mitigation.
Machine learning classifiers have long been used to distinguish true alerts from false positives
(Kharkar et al.,
2022
; Lee et al.,
2019
; Wang et al.,
2018
)
, but despite success on controlled datasets, they depend heavily on labeled data and generalize poorly. To ease developer burden, other methods prioritize or cluster alerts based on severity, historical defects, or developer feedback
(Heckman,
2007
; Kremenek and Engler,
2003
; Liu et al.,
2018
)
, improving triage efficiency without discarding reports. More recently, LLMs have been integrated into static analysis to provide semantic reasoning beyond traditional heuristics. Prompting reduces false positives in use-before-initialization warnings
(Li et al.,
2023
)
, while further work applies LLMs to control-flow inference, call-graph reasoning, and invariant detection
(Ma et al.,
2024
; Sun et al.,
2023
; Pei et al.,
2023
)
. Building on this, LLM4SA
(Wen et al.,
2024
)
automatically inspects static analysis warnings, achieving 81% precision and 94% recall, but remains limited to memory-related bugs with a uniform inspection strategy. LLM4FPM
(Chen et al.,
2024
)
improves context extraction through line-level slicing, though it evaluates only six CWEs, again focusing primarily on memory vulnerabilities. In contrast,
ZeroFalse
extends coverage to a wider variety of CWEs and evaluates performance across a greater number of state-of-the-art LLMs to provide deeper and more realistic insights. Unlike LLM4SA and LLM4FPM, which lack native SARIF support, our framework directly integrates SARIF, enabling seamless compatibility with any compliant tool and efficient adoption in CI/CD pipelines. Additionally, unlike prior efforts, our approach enriches the code context with CWE-specific details, ensuring that different alert types receive tailored treatment rather than a uniform procedure. Please note that a direct comparison between
ZeroFalse
and the aforementioned is not possible, as differences in datasets and experimental settings make reproduction infeasible.
7.
Conclusion
False positives have long limited the usefulness of SAST, creating extra work and reducing developer trust. In this paper, we introduced
ZeroFalse
, a framework that combines static analysis with the reasoning ability of LLMs. By enriching alerts with dataflow context and CWE-specific knowledge,
ZeroFalse
allows LLMs to make more accurate, context-aware decisions about potential vulnerabilities. Our results across benchmarks and real-world projects show that
ZeroFalse
reduces false positives while keeping precision high. We found that models built for reasoning perform better than those focused mainly on code generation or large context windows, and that CWE-specific prompting improves performance compared to general prompts. We also provide practical guidance for choosing models based on cost, latency, and accuracy needs. By turning noisy alerts into reliable signals,
ZeroFalse
makes SAST a more trustworthy part of secure software development. It helps reduce wasted effort, restores confidence in automated security tools, and supports building more secure software at scale. In future work, we will extend
ZeroFalse
to more programming languages, improve context extraction for speed and scalability, and study its use in real CI/CD pipelines.
8.
Data Availability
To support reproducibility and enable further research, we provide a replication package containing the complete source code for all components of
ZeroFalse
. The package also includes scripts for setup and evaluation, the datasets used in our experiments, and the corresponding raw outputs. The replication package is publicly available at:
https://github.com/mhsniranmanesh/ZeroFalse
.
References
(1)
SAR (2023)
2023.
Static Analysis Results Interchange Format
(SARIF) Version 2.1.0 Plus Errata 01
.
OASIS Standard incorporating Approved Errata.
OASIS.
https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/sarif-v2.1.0-errata01-os-complete.html
Ahmed and Devanbu (2023)
Toufique Ahmed and
Premkumar Devanbu. 2023.
Better patching using LLM prompting, via
Self-Consistency.
arXiv:2306.00108 [cs.SE]
https://arxiv.org/abs/2306.00108
Atiiq et al. (2024)
Syafiq Al Atiiq, Christian
Gehrmann, Kevin Dahlén, and Karim
Khalil. 2024.
From generalist to specialist: Exploring
cwe-specific vulnerability detection.
arXiv preprint arXiv:2408.02329
(2024).
Berabi et al. (2024)
Berkay Berabi, Alexey
Gronskiy, Veselin Raychev, Gishor
Sivanrupan, Victor Chibotaru, and
Martin Vechev. 2024.
Deepcode AI fix: Fixing security vulnerabilities
with large language models.
arXiv preprint arXiv:2402.13291
(2024).
Blackshear et al. (2018)
Sam Blackshear, Nikos
Gorogiannis, Peter W O’Hearn, and Ilya
Sergey. 2018.
RacerD: compositional static race detection.
Proceedings of the ACM on Programming
Languages
2, OOPSLA
(2018), 1–28.
Busse et al. (2022)
Frank Busse, Pritam
Gharat, Cristian Cadar, and Alastair F
Donaldson. 2022.
Combining static analysis error traces with dynamic
symbolic execution (experience paper). In
Proceedings of the 31st ACM SIGSOFT International
Symposium on Software Testing and Analysis
. 568–579.
Ceka et al. (2024)
Ira Ceka, Feitong Qiao,
Anik Dey, Aastha Valecha,
Gail Kaiser, and Baishakhi Ray.
2024.
Can llm prompting serve as a proxy for static
analysis in vulnerability detection.
arXiv preprint arXiv:2412.12039
(2024).
Chen et al. (2024)
Jinbao Chen, Hongjing
Xiang, Zuohong Zhao, Luhao Li,
Yu Zhang, Boyao Ding,
Qingwei Li, and Songyuan Xiong.
2024.
Utilizing Precise and Complete Code Context to
Guide LLM in Automatic False Positive Mitigation.
arXiv preprint arXiv:2411.03079
(2024).
Chen et al. (2021)
Mark Chen, Jerry Tworek,
Heewoo Jun, Qiming Yuan,
Henrique Ponde de Oliveira Pinto, Jared
Kaplan, Harri Edwards, Yuri Burda,
Nicholas Joseph, Greg Brockman,
et al. 2021.
Evaluating large language models trained on code.
arXiv preprint arXiv:2107.03374
(2021).
Comanici et al. (2025)
Gheorghe Comanici, Eric
Bieber, Mike Schaekermann, Ice Pasupat,
Noveen Sachdeva, Inderjit Dhillon,
Marcel Blistein, Ori Ram,
Dan Zhang, Evan Rosen, et al.
2025.
Gemini 2.5: Pushing the frontier with advanced
reasoning, multimodality, long context, and next generation agentic
capabilities.
arXiv preprint arXiv:2507.06261
(2025).
Distefano et al. (2019)
Dino Distefano, Manuel
Fähndrich, Francesco Logozzo, and
Peter W. O’Hearn. 2019.
Scaling static analyses at Facebook.
Commun. ACM
62,
8 (July 2019),
62–70.
Fan et al. (2023b)
Angela Fan, Beliz
Gokkaya, Mark Harman, Mitya Lyubarskiy,
Shubho Sengupta, Shin Yoo, and
Jie M Zhang. 2023b.
Large language models for software engineering:
Survey and open problems. In
2023 IEEE/ACM
International Conference on Software Engineering: Future of Software
Engineering (ICSE-FoSE)
. IEEE, 31–53.
Fan et al. (2023a)
Zhiyu Fan, Xiang Gao,
Martin Mirchev, Abhik Roychoudhury, and
Shin Hwei Tan. 2023a.
Automated repair of programs from large language
models. In
2023 IEEE/ACM 45th International
Conference on Software Engineering (ICSE)
. IEEE,
1469–1481.
Fu et al. (2023)
Michael Fu, Chakkrit Kla
Tantithamthavorn, Van Nguyen, and Trung
Le. 2023.
Chatgpt for vulnerability detection,
classification, and repair: How far are we?. In
2023 30th Asia-Pacific Software Engineering
Conference (APSEC)
. IEEE, 632–636.
Gens et al. (2018)
David Gens, Simon
Schmitt, Lucas Davi, and Ahmad-Reza
Sadeghi. 2018.
K-Miner: Uncovering Memory Corruption in Linux..
In
NDSS
.
Guo et al. (2025b)
Daya Guo, Dejian Yang,
Haowei Zhang, Junxiao Song,
Ruoyu Zhang, Runxin Xu,
Qihao Zhu, Shirong Ma,
Peiyi Wang, Xiao Bi, et al.
2025b.
Deepseek-r1: Incentivizing reasoning capability in
llms via reinforcement learning.
arXiv preprint arXiv:2501.12948
(2025).
Guo et al. (2025a)
Jinyao Guo, Chengpeng
Wang, Xiangzhe Xu, Zian Su, and
Xiangyu Zhang. 2025a.
Repoaudit: An autonomous llm-agent for
repository-level code auditing.
arXiv preprint arXiv:2501.18160
(2025).
Hanam et al. (2014)
Quinn Hanam, Lin Tan,
Reid Holmes, and Patrick Lam.
2014.
Finding patterns in static analysis alerts:
improving actionable alert ranking. In
Proceedings
of the 11th Working Conference on Mining Software Repositories
(Hyderabad,
India)
(MSR 2014)
. Association
for Computing Machinery, New York, NY, USA,
152–161.
Heckman and Williams (2009)
Sarah Heckman and Laurie
Williams. 2009.
A Model Building Process for Identifying Actionable
Static Analysis Alerts. In
2009 International
Conference on Software Testing Verification and Validation
.
161–170.
Heckman and Williams (2011)
Sarah Heckman and Laurie
Williams. 2011.
A systematic literature review of static analysis
alert prioritization and false positive reduction. In
2011 IEEE 11th International Working Conference on
Source Code Analysis and Manipulation
. IEEE, 31–40.
Heckman (2007)
Sarah Smith Heckman.
2007.
Adaptively ranking alerts generated from automated
static analysis.
XRDS
14,
1, Article 7 (Dec.
2007), 11 pages.
Hou et al. (2024)
Xinyi Hou, Yanjie Zhao,
Yue Liu, Zhou Yang,
Kailong Wang, Li Li,
Xiapu Luo, David Lo,
John Grundy, and Haoyu Wang.
2024.
Large language models for software engineering: A
systematic literature review.
ACM Transactions on Software Engineering and
Methodology
33, 8
(2024), 1–79.
Imtiaz et al. (2019)
Nasif Imtiaz, Brendan
Murphy, and Laurie Williams.
2019.
How Do Developers Act on Static Analysis Alerts? An
Empirical Study of Coverity Usage. In
2019 IEEE
30th International Symposium on Software Reliability Engineering (ISSRE)
.
323–333.
Islam et al. (2024)
Nafis Tanveer Islam,
Mohammad Bahrami Karkevandi, and Peyman
Najafirad. 2024.
Code security vulnerability repair using
reinforcement learning with large language models.
arXiv preprint arXiv:2401.07031
(2024).
Jiang et al. (2024)
Albert Q Jiang, Alexandre
Sablayrolles, Antoine Roux, Arthur
Mensch, Blanche Savary, Chris Bamford,
Devendra Singh Chaplot, Diego de las
Casas, Emma Bou Hanna, Florian Bressand,
et al. 2024.
Mixtral of experts.
arXiv preprint arXiv:2401.04088
(2024).
Johnson et al. (2013a)
Brittany Johnson,
Yoonkyong Song, and Emerson
Murphy-Hill. 2013a.
Why don’t software developers use static analysis
tools to find bugs?. In
2013 28th IEEE/ACM
International Conference on Automated Software Engineering (ASE)
. IEEE,
632–637.
Johnson et al. (2013b)
Brittany Johnson, Yoonki
Song, Emerson Murphy-Hill, and Robert
Bowdidge. 2013b.
Why don’t software developers use static analysis
tools to find bugs?. In
2013 35th International
Conference on Software Engineering (ICSE)
. 672–681.
Keltek et al. (2025)
Mete Keltek, Rong Hu,
Mohammadreza Fani Sani, and Ziyue Li.
2025.
LSAST: Enhancing Cybersecurity Through
LLM-Supported Static Application Security Testing. In
IFIP International Conference on ICT Systems
Security and Privacy Protection
. Springer, 166–179.
Kharkar et al. (2022)
Anant Kharkar,
Roshanak Zilouchian Moghaddam, Matthew
Jin, Xiaoyu Liu, Xin Shi,
Colin Clement, and Neel Sundaresan.
2022.
Learning to reduce false positives in analytic bug
detectors. In
Proceedings of the 44th
International Conference on Software Engineering
(Pittsburgh, Pennsylvania)
(ICSE ’22)
. Association for
Computing Machinery, New York, NY, USA,
1307–1316.
Kim and Ernst (2007a)
Sunghun Kim and
Michael D Ernst. 2007a.
Prioritizing warning categories by analyzing
software history. In
Fourth International Workshop
on Mining Software Repositories (MSR’07: ICSE Workshops 2007)
. IEEE,
27–27.
Kim and Ernst (2007b)
Sunghun Kim and
Michael D Ernst. 2007b.
Which warnings should I fix first?. In
Proceedings of the the 6th joint meeting of the
European software engineering conference and the ACM SIGSOFT symposium on The
foundations of software engineering
. 45–54.
Kremenek and Engler (2003)
Ted Kremenek and Dawson
Engler. 2003.
Z-ranking: Using statistical analysis to counter
the impact of static analysis approximations. In
International Static Analysis Symposium
.
Springer, 295–315.
Lee et al. (2019)
Seongmin Lee, Shin Hong,
Jungbae Yi, Taeksu Kim,
Chul-Joo Kim, and Shin Yoo.
2019.
Classifying False Positive Static Checker Alarms in
Continuous Integration Using Convolutional Neural Networks. In
2019 12th IEEE Conference on Software Testing,
Validation and Verification (ICST)
. 391–401.
Li et al. (2023)
Haonan Li, Yu Hao,
Yizhuo Zhai, and Zhiyun Qian.
2023.
Assisting static analysis with large language
models: A chatgpt experiment. In
Proceedings of
the 31st ACM Joint European Software Engineering Conference and Symposium on
the Foundations of Software Engineering
. 2107–2111.
Li et al. (2025b)
Yue Li, Xiao Li,
Hao Wu, Minghui Xu, Yue
Zhang, Xiuzhen Cheng, Fengyuan Xu, and
Sheng Zhong. 2025b.
Everything You Wanted to Know About LLM-based
Vulnerability Detection But Were Afraid to Ask.
arXiv preprint arXiv:2504.13474
(2025).
Li et al. (2025c)
Youpeng Li, Weiliang Qi,
Xuyu Wang, Fuxun Yu, and
Xinda Wang. 2025c.
Revisiting Pre-trained Language Models for
Vulnerability Detection.
arXiv preprint arXiv:2507.16887
(2025).
Li et al. (2025a)
Ziyang Li, Saikat Dutta,
and Mayur Naik. 2025a.
IRIS: LLM-Assisted Static Analysis for Detecting
Security Vulnerabilities.
arXiv:2405.17238 [cs.CR]
https://arxiv.org/abs/2405.17238
Lin and Mohaisen (2025)
Jie Lin and David
Mohaisen. 2025.
From large to mammoth: A comparative evaluation of
large language models in vulnerability detection. In
Proceedings of the 2025 Network and Distributed
System Security Symposium (NDSS)
.
Liu et al. (2018)
Kui Liu, Dongsun Kim,
Tegawendé F Bissyandé, Shin Yoo,
and Yves Le Traon. 2018.
Mining fix patterns for findbugs violations.
IEEE Transactions on Software Engineering
47, 1 (2018),
165–188.
Liu et al. (2024a)
Yu Liu, Lang Gao,
Mingxin Yang, Yu Xie,
Ping Chen, Xiaojin Zhang, and
Wei Chen. 2024a.
Vuldetectbench: Evaluating the deep capability of
vulnerability detection with large language models.
arXiv preprint arXiv:2406.07595
(2024).
Liu et al. (2024b)
Zhihong Liu, Zezhou Yang,
and Qing Liao. 2024b.
Exploration on prompting LLM with code-specific
information for vulnerability detection. In
2024
IEEE International Conference on Software Services Engineering (SSE)
. IEEE,
273–281.
Luo et al. (2023)
Changhua Luo, Wei Meng,
and Penghui Li. 2023.
SelectFuzz: Efficient Directed Fuzzing with
Selective Path Exploration. In
2023 IEEE Symposium
on Security and Privacy (SP)
. 2693–2707.
Ma et al. (2024)
Wei Ma, Shangqing Liu,
Zhihao Lin, Wenhan Wang,
Qiang Hu, Ye Liu, Cen
Zhang, Liming Nie, Li Li, and
Yang Liu. 2024.
LMs: Understanding Code Syntax and Semantics for Code
Analysis.
arXiv:2305.12138 [cs.SE]
https://arxiv.org/abs/2305.12138
Machiry et al. (2017)
Aravind Machiry, Chad
Spensky, Jake Corina, Nick Stephens,
Christopher Kruegel, and Giovanni
Vigna. 2017.
{
\{
DR
}
\}
.
{
\{
CHECKER
}
\}
: A soundy analysis for
linux kernel drivers. In
26th USENIX Security
Symposium (USENIX Security 17)
. 1007–1024.
Mangal et al. (2015)
Ravi Mangal, Xin Zhang,
Aditya V Nori, and Mayur Naik.
2015.
A user-guided approach to program analysis. In
Proceedings of the 2015 10th Joint Meeting on
Foundations of Software Engineering
. 462–473.
McGraw (2004)
Gary McGraw.
2004.
Software security.
IEEE Security & Privacy Magazine
2, 2 (2004),
80–83.
Nam et al. (2024)
Daye Nam, Andrew Macvean,
Vincent Hellendoorn, Bogdan Vasilescu,
and Brad Myers. 2024.
Using an llm to help with code understanding. In
Proceedings of the IEEE/ACM 46th International
Conference on Software Engineering
. 1–13.
Nong et al. (2024)
Yu Nong, Haoran Yang,
Long Cheng, Hongxin Hu, and
Haipeng Cai. 2024.
Automated software vulnerability patching using
large language models.
arXiv e-prints
(2024),
arXiv–2408.
Nong et al. (2025)
Yu Nong, Haoran Yang,
Long Cheng, Hongxin Hu, and
Haipeng Cai. 2025.
APPATCH: Automated Adaptive Prompting Large Language
Models for Real-World Software Vulnerability Patching.
arXiv:2408.13597 [cs.CR]
https://arxiv.org/abs/2408.13597
OWASP Foundation ([n. d.])
OWASP Foundation.
[n. d.].
OWASP Benchmark Project.
https://owasp.org/www-project-benchmark/
.
Accessed: 2025-09-05.
Pearce et al. (2022)
Hammond Pearce, Benjamin
Tan, Baleegh Ahmad, Ramesh Karri, and
Brendan Dolan-Gavitt. 2022.
Examining Zero-Shot Vulnerability Repair with Large
Language Models.
arXiv:2112.02125 [cs.CR]
https://arxiv.org/abs/2112.02125
Pei et al. (2023)
Kexin Pei, David Bieber,
Kensen Shi, Charles Sutton, and
Pengcheng Yin. 2023.
Can Large Language Models Reason about Program
Invariants?. In
Proceedings of the 40th
International Conference on Machine Learning
(Proceedings of Machine Learning Research,
Vol. 202)
, Andreas
Krause, Emma Brunskill, Kyunghyun Cho,
Barbara Engelhardt, Sivan Sabato, and
Jonathan Scarlett (Eds.). PMLR,
27496–27520.
https://proceedings.mlr.press/v202/pei23a.html
Putra and Kabetta (2022)
Agung Maulana Putra and
Herman Kabetta. 2022.
Implementation of DevSecOps by Integrating Static
and Dynamic Security Testing in CI/CD Pipelines. In
2022 IEEE International Conference of Computer
Science and Information Technology (ICOSNIKOM)
. 1–6.
Sadowski et al. (2018)
Caitlin Sadowski, Vidya
Sridharan, Edward Aftandilian, and
Bixia Hackett. 2018.
Tricorder: A static analysis platform for finding
and fixing bugs at Google scale. In
Proceedings of
the 40th International Conference on Software Engineering
.
719–730.
Simoni et al. (2025)
Marco Simoni, Aleksandar
Fontana, Giulio Rossolini, and Andrea
Saracino. 2025.
Improving LLM Reasoning for Vulnerability Detection
via Group Relative Policy Optimization.
arXiv preprint arXiv:2507.03051
(2025).
Sun et al. (2023)
Weisong Sun, Chunrong
Fang, Yudu You, Yun Miao,
Yi Liu, Yuekang Li,
Gelei Deng, Shenghan Huang,
Yuchen Chen, Quanjun Zhang,
Hanwei Qian, Yang Liu, and
Zhenyu Chen. 2023.
Automatic Code Summarization via ChatGPT: How Far Are
We?
arXiv:2305.12865 [cs.SE]
https://arxiv.org/abs/2305.12865
Szabó (2023)
Tamás Szabó.
2023.
Incrementalizing production codeql analyses. In
Proceedings of the 31st ACM Joint European Software
Engineering Conference and Symposium on the Foundations of Software
Engineering
. 1716–1726.
The MITRE Corporation (2025a)
The MITRE Corporation.
2025a.
CVE: Common Vulnerabilities and Exposures.
https://cve.mitre.org
Accessed: 2025-09-03.
The MITRE Corporation (2025b)
The MITRE Corporation.
2025b.
CWE - Common Weakness Enumeration.
https://cwe.mitre.org
Accessed: 2025-09-03.
Velloso (2024)
Mat Velloso.
2024.
Google Gemini 1.5 Pro.
https://blog.google/technology/developers/gemini-gemma-developer-updates-may-2024
.
Accessed September 7, 2025.
Wadhams et al. (2024)
Zachary Wadhams, Ann Marie
Reinhold, and Clemente Izurieta.
2024.
Automating Static Code Analysis Through CI/CD
Pipeline Integration. In
2024 IEEE International
Conference on Software Analysis, Evolution and Reengineering - Companion
(SANER-C)
. 119–125.
Wang et al. (2018)
Junjie Wang, Song Wang,
and Qing Wang. 2018.
Is there a "golden" feature set for static warning
identification? an experimental evaluation. In
Proceedings of the 12th ACM/IEEE International
Symposium on Empirical Software Engineering and Measurement
(Oulu, Finland)
(ESEM ’18)
. Association for
Computing Machinery, New York, NY, USA, Article
17, 10 pages.
Wen et al. (2024)
Cheng Wen, Yuandao Cai,
Bin Zhang, Jie Su, Zhiwu
Xu, Dugang Liu, Shengchao Qin,
Zhong Ming, and Tian Cong.
2024.
Automatically inspecting thousands of static bug
warnings with large language model: How far are we?
ACM Transactions on Knowledge Discovery from
Data
18, 7 (2024),
1–34.
Wen et al. (2020)
Cheng Wen, Haijun Wang,
Yuekang Li, Shengchao Qin,
Yang Liu, Zhiwu Xu,
Hongxu Chen, Xiaofei Xie,
Geguang Pu, and Ting Liu.
2020.
Memlock: Memory usage guided fuzzing. In
Proceedings of the ACM/IEEE 42nd International
Conference on Software Engineering
. 765–777.
Wüstholz and Christakis (2020)
Valentin Wüstholz and
Maria Christakis. 2020.
Targeted greybox fuzzing with static lookahead
analysis. In
Proceedings of the ACM/IEEE 42nd
International Conference on Software Engineering
.
789–800.
Yang et al. (2025a)
An Yang, Anfeng Li,
Baosong Yang, Beichen Zhang,
Binyuan Hui, Bo Zheng,
Bowen Yu, Chang Gao,
Chengen Huang, Chenxu Lv,
et al. 2025a.
Qwen3 technical report.
arXiv preprint arXiv:2505.09388
(2025).
Yang et al. (2025b)
Chenyuan Yang, Zijie
Zhao, Zichen Xie, Haoyu Li, and
Lingming Zhang. 2025b.
Knighter: Transforming static analysis with
llm-synthesized checkers.
arXiv preprint arXiv:2503.09002
(2025).
Yildiz et al. (2025)
Alperen Yildiz, Sin G
Teo, Yiling Lou, Yebo Feng,
Chong Wang, and Dinil M Divakaran.
2025.
Benchmarking LLMs and LLM-based Agents in Practical
Vulnerability Detection for Code Repositories.
arXiv preprint arXiv:2503.03586
(2025).
Yin et al. (2024)
Xin Yin, Chao Ni, and
Shaohua Wang. 2024.
Multitask-based evaluation of open-source llm on
software vulnerability.
IEEE Transactions on Software Engineering
(2024).
Yoon et al. (2014)
Jongwon Yoon, Minsik Jin,
and Yungbum Jung. 2014.
Reducing false alarms from an industrial-strength
static analyzer by SVM. In
2014 21st Asia-Pacific
Software Engineering Conference
, Vol. 2. IEEE,
3–6.
Yüksel and Sözer (2013)
Ulas Yüksel and
Hasan Sözer. 2013.
Automated classification of static code analysis
alerts: A case study. In
2013 IEEE International
conference on software maintenance
. IEEE, 532–535.
Zhang et al. (2025)
Ting Zhang, Chengran
Yang, Yindu Su, Martin Weyssow,
Hung Nguyen, Tan Bui,
Hong Jin Kang, Yikun Li,
Eng Lieh Ouh, Lwin Khin Shar,
et al. 2025.
Benchmarking Large Language Models for
Multi-Language Software Vulnerability Detection.
arXiv preprint arXiv:2503.01449
(2025).
Zhang et al. (2020)
Yuwei Zhang, Ying Xing,
Yunzhan Gong, Dahai Jin,
Honghui Li, and Feng Liu.
2020.
A variable-level automated defect identification
model based on machine learning: Y. Zhang et al.
Soft Computing
24,
2 (2020), 1045–1061.
Zheng et al. (2006)
J. Zheng, L. Williams,
N. Nagappan, W. Snipes,
J.P. Hudepohl, and M.A. Vouk.
2006.
On the value of static analysis for fault detection
in software.
IEEE Transactions on Software Engineering
32, 4 (2006),
240–253.
Zhou et al. (2025)
Xin Zhou, Sicong Cao,
Xiaobing Sun, and David Lo.
2025.
Large language model for vulnerability detection
and repair: Literature review and the road ahead.
ACM Transactions on Software Engineering and
Methodology
34, 5
(2025), 1–31.