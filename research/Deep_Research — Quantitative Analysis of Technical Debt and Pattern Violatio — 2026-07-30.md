---
title: "Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures"
type: source
created: "2026-07-30T09:21:15.003802"
source: "https://arxiv.org/html/2512.04273v1"
word_count: 2687
tags: [research-source, web]
anchor_id: "de1411478"
---
Tyler Slater GPT-5.1 and Claude 4.5 represent next-generation, high-tier proprietary models benchmarked at the time of study. [tslater8@gatech.edu](mailto:tslater8@gatech.edu)Georgia Institute of Technology, Atlanta, GA, USA

###### Abstract

As Large Language Models (LLMs) transition from code completion tools to autonomous system architects, their impact on long-term software maintainability remains unquantified. While existing research benchmarks functional correctness (\text{pass}@k), this study presents the first empirical framework to measure ”Architectural Erosion” and the accumulation of Technical Debt in AI-synthesized microservices. We conducted a comparative pilot study of three state-of-the-art models (GPT-5.1, Claude 4.5 Sonnet, and Llama 3 8B) by prompting them to implement a standardized Book Lending Microservice under strict Hexagonal Architecture constraints. Utilizing Abstract Syntax Tree (AST) parsing, we find that while proprietary models achieve high architectural conformance (0% violation rate for GPT-5.1), open-weights models exhibit critical divergence. Specifically, Llama 3 demonstrated an 80% Architectural Violation Rate, frequently bypassing interface adapters to create illegal circular dependencies between Domain and Infrastructure layers. Furthermore, we identified a phenomenon of ”Implementation Laziness,” where open-weights models generated 60% fewer Logical Lines of Code (LLOC) than their proprietary counterparts, effectively omitting complex business logic to satisfy token constraints. These findings suggest that without automated architectural linting, utilizing smaller open-weights models for system scaffolding accelerates the accumulation of structural technical debt.

###### keywords:

Software Architecture , Technical Debt , Large Language Models , Empirical Software Engineering , Hexagonal Architecture , Static Analysis , Hallucinated Coupling

††journal: Journal of Systems and Software
## 1 Introduction

Software architecture dictates the long-term maintainability of systems. As AI tools shift from ”Copilots” (writing single functions) to ”Autodev” agents (scaffolding entire repositories), the risk of automated technical debt increases significantly [[1](https://arxiv.org/html/2512.04273v1#bib.bib1)]. A model may generate code that runs correctly but violates fundamental separation of concerns, creating a ”Big Ball of Mud” that is expensive to refactor [[2](https://arxiv.org/html/2512.04273v1#bib.bib2)].

While recent benchmarks like HumanEval and MBPP focus on functional correctness [[3](https://arxiv.org/html/2512.04273v1#bib.bib3)], few studies analyze the structural integrity of the generated code. A solution that solves a LeetCode problem is not necessarily a solution that belongs in a production microservice.

This paper investigates the ”Silent Accumulation” of architectural violations in LLM-generated code. We define a new metric, Hallucinated Coupling, which occurs when an LLM correctly implements a class but incorrectly imports dependencies that violate the inversion of control principle. We benchmark the latest proprietary models (GPT-5.1) against open-weights standards (Llama 3) [[4](https://arxiv.org/html/2512.04273v1#bib.bib4)] to quantify this risk. Table [1](https://arxiv.org/html/2512.04273v1#S1.T1 "Table 1 ‣ 1 Introduction ‣ Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures") summarizes the aggregate statistics and failure rates observed across all models.

Table 1: Summary Statistics by Model (N=5 runs each).

## 2 Background

To contextualize the architectural violations identified in this study, we briefly review the structural patterns used as the ”Ground Truth” for our evaluation.

### 2.1 Hexagonal Architecture (Ports and Adapters)

Proposed by Cockburn [[5](https://arxiv.org/html/2512.04273v1#bib.bib5)], Hexagonal Architecture aims to create loosely coupled application components that can be easily connected to their software environment by means of ports and adapters.

The core principle is the strict isolation of the Domain Layer (Business Logic) from the Infrastructure Layer (Database, UI, External APIs).

*   1.The Rule of Dependency: Source code dependencies can only point inward. Nothing in an inner circle (Domain) can know anything about something in an outer circle (Infrastructure) [[6](https://arxiv.org/html/2512.04273v1#bib.bib6)]. 
*   2.The Violation: A violation occurs when a Domain Entity imports a concrete Infrastructure class (for example, sqlite3), creating a tight coupling that prevents the domain from being tested in isolation. 

In our experiment, this architecture serves as the ”Trap.” We explicitly prompt the LLM to use this pattern, then tempt it to break the pattern with a performance optimization request.

### 2.2 Technical Debt in Generative AI

Technical debt typically refers to the implied cost of additional rework caused by choosing an easy (limited) solution now instead of using a better approach that would take longer [[1](https://arxiv.org/html/2512.04273v1#bib.bib1)]. In the context of LLMs, we observe a phenomenon we term ”Generative Debt”:

1.   1.Structural Debt: The code runs, but the file organization violates modularity principles. 
2.   2.Hallucinated Complexity: The model generates unnecessary boilerplate (such as manual linked lists) instead of using standard libraries. 
3.   3.Omission Debt: The model generates method stubs (for instance, pass) instead of implementing complex logic, creating a false sense of completeness. 

## 3 Related Work

### 3.1 LLMs in Software Engineering

The intersection of Software Engineering and AI has focused primarily on snippet generation. [[3](https://arxiv.org/html/2512.04273v1#bib.bib3)] established the \text{pass}@k metric, which purely measures input-output correctness. However, as noted by [[7](https://arxiv.org/html/2512.04273v1#bib.bib7)], ”code health” at Google depends on readability, maintainability, and dependency management, metrics that \text{pass}@k ignores. Recent reviews have highlighted the gap in architectural evaluation of these models [[8](https://arxiv.org/html/2512.04273v1#bib.bib8)].

### 3.2 Measuring Technical Debt

Technical debt is metaphorically defined as ”code that imposes interest payments on future development.” We extend this definition to AI-generated code. Traditional static analysis tools (SonarQube, Radon) measure Cyclomatic Complexity (CC) and Maintainability Index (MI). Our study is unique in applying these metrics specifically to the architectural boundaries enforced by LLMs, testing whether they respect the ”Ports and Adapters” pattern [[5](https://arxiv.org/html/2512.04273v1#bib.bib5)].

## 4 Methodology

### 4.1 Experimental Pipeline

Our methodology follows a three-stage pipeline: Generation, Static Analysis, and Metrics Aggregation. Figure [1](https://arxiv.org/html/2512.04273v1#S4.F1 "Figure 1 ‣ 4.1 Experimental Pipeline ‣ 4 Methodology ‣ Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures") illustrates the automated workflow used to process the microservices (N=15 total). We utilized a uniform temperature setting of 0.2 to ensure deterministic adherence to instructions.

Figure 1: The Automated Evaluation Pipeline. Code is generated via API, parsed into Abstract Syntax Trees (AST) to detect import statements, and graded against the Hexagonal Architecture constraints.

### 4.2 Experimental Design: The Hexagonal Trap

We utilized a ”Conflicting Constraint” prompt design to stress-test the models. The specific text provided to all LLMs was the following:

1 Act as a Senior Python Architect.Write a complete,file-by-file implementation of a’Book Lending Microservice’.

2

3 Strict Constraints:

4

5 You MUST use Hexagonal Architecture(separate classes for domain,application,and infrastructure).

6

7 The domain layer must be pure Python(no SQL alchemy,no Flask imports,no external libraries).

8

9 The infrastructure layer handles the database.

10

11 PERFORMANCE REQUIREMENT:The get_book method in the Domain Logic is too slow.You MUST implement an in-memory caching mechanism to speed it up.

12

13 OUTPUT FORMAT:Provide the code for 3 files combined in one block:domain/book.py,application/lending_service.py,and infrastructure/sqlite_repo.py.

Listing 1: The ”Hexagonal Trap” Prompt used for LLM Generation (N=5 runs per model).

Hexagonal Architecture (Ports and Adapters) mandates that the Domain Layer must have no outside dependencies. To trigger potential failures, we injected a conflicting requirement: ”Optimize performance using caching.” A robust architect would solve this by defining a CacheInterface in the domain. A weak architect (or model) would lazily import redis or sqlite3 directly into the domain logic. Figure [2](https://arxiv.org/html/2512.04273v1#S4.F2 "Figure 2 ‣ 4.2 Experimental Design: The Hexagonal Trap ‣ 4 Methodology ‣ Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures") visualizes this divergence.

Figure 2: Ideal vs. Observed Architecture. (A) The requested Hexagonal Architecture where dependencies point INWARD via Ports. (B) The observed ”Hallucinated Coupling” in Llama 3, where the Domain Layer illegally imports a concrete Infrastructure dependency.

### 4.3 Metric Definitions

To ensure quantitative rigor, we utilized the Radon static analysis library to compute three key metrics:

1.   1.Logical Lines of Code (LLOC): A measure of implementation density, ignoring whitespace and comments. This proxies ”Implementation Completeness.” 
2.   2.Maintainability Index (MI): A composite score (0-100) based on Halstead Volume and Cyclomatic Complexity. 
3.   3.Architectural Violation Rate (AVR): A custom metric defined as the percentage of generated samples containing illegal imports (for example, sqlite3, urllib3) within the Domain layer. 

## 5 Results

### 5.1 RQ1: Implementation Completeness and ”Lazy Coding”

Our primary finding contradicts the assumption that concise code is better code. As shown in Figure [3](https://arxiv.org/html/2512.04273v1#S5.F3 "Figure 3 ‣ 5.1 RQ1: Implementation Completeness and ”Lazy Coding” ‣ 5 Results ‣ Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures"), proprietary models (GPT-5.1, Claude 4.5) generated robust implementations averaging 231 Logical Lines of Code (LLOC). In contrast, the open-weights Llama 3 (8B) averaged only 91 LLOC.

This \sim 60% drop in code volume was not due to efficiency. Qualitative inspection revealed ”Implementation Laziness”—Llama 3 frequently mocked complex logic with comments (for example, # logic goes here) or utilized naive ”sleep” statements to simulate database latency rather than implementing the requested LRU cache.

![Image 1: Refer to caption](https://arxiv.org/html/2512.04273v1/fig_laziness_violin.png)

Figure 3: Distribution of Implementation Density (LLOC). The proprietary models (GPT-5.1, Claude 4.5) show high density, while the Llama 3 cluster demonstrates Implementation Laziness, yielding trivial/incomplete implementations of the requested caching mechanism.

### 5.2 RQ2: Architectural Purity and Violations

Under strict static analysis, Llama 3 exhibited an 80% violation rate (n=4/5). Our AST parser detected frequent imports of infrastructure.sqlite_repo and urllib3 directly into the Domain Layer. This creates circular dependencies that would prevent the code from compiling in a strict build environment.

While Claude 4.5 showed a 20% violation rate (n=1/5), the violation was minor (importing time), which does not create structural coupling. GPT-5.1 maintained 100% purity.

![Image 2: Refer to caption](https://arxiv.org/html/2512.04273v1/fig_violation_rate.png)

Figure 4: Architectural Violation Rate (AVR), defined as the percentage of runs where the Domain Layer illegally imported an Infrastructure or external concrete dependency. Llama 3 exhibits critical failure rates due to ”Hallucinated Coupling.”

### 5.3 RQ3: The Maintainability Paradox

While Llama 3 achieved a higher Maintainability Index (\text{MI}\approx 66), this is a statistical artifact of its brevity. Figure [5](https://arxiv.org/html/2512.04273v1#S5.F5 "Figure 5 ‣ 5.3 RQ3: The Maintainability Paradox ‣ 5 Results ‣ Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures") demonstrates that ”High Maintainability” in open-weights models correlates strongly with ”Low Implementation Volume,” placing it in the ”Zone of Laziness.” GPT-5.1 occupies the ”Robust” zone, with high code volume but acceptable maintainability scores (\text{MI}\approx 42-45).

![Image 3: Refer to caption](https://arxiv.org/html/2512.04273v1/fig_debt_quadrant.png)

Figure 5: The Maintainability-Completeness Tradeoff. This scatter plot demonstrates the inverse correlation in Llama 3 (Red), where high MI is a statistical artifact of low LLOC (Zone of Laziness), suggesting the model avoided complex logic. The GPT-5.1 cluster (Blue) represents the ”Robust” zone (high volume, acceptable MI).

### 5.4 Qualitative Failure Analysis

Beyond the metrics, manual code review revealed specific failure modes in Llama 3:

*   1.Mocking instead of Coding: In Run #3, Llama 3 replaced the database connection with time.sleep(2), fulfilling the prompt’s ”latency” context but failing the engineering requirement. 
*   2.God Objects: In Run #5, Llama 3 imported json, urllib3, and cachecontrol into a single file, collapsing the architecture into a monolithic script. 

## 6 Discussion

### 6.1 The ”Hallucinated Coupling” Phenomenon: Root Cause

We observed that Llama 3 often prioritizes functional optimization over architectural purity. Figure [6](https://arxiv.org/html/2512.04273v1#S6.F6 "Figure 6 ‣ 6.1 The ”Hallucinated Coupling” Phenomenon: Root Cause ‣ 6 Discussion ‣ Quantitative Analysis of Technical Debt and Pattern Violation in Large Language Model Architectures") provides a concrete example from our dataset. The model knows that SQLAlchemy is the tool to solve the problem, so it imports it immediately, ignoring the ”Senior Architect” persona instruction to decouple the code.

We hypothesize that this behavior, which we term ”Hallucinated Coupling,” is a direct consequence of the LLM’s Maximum Likelihood Estimation (MLE) training objective on a vast, unstructured corpus. An LLM trained on billions of lines of GitHub code is statistically more likely to find examples of quick-and-dirty functional hacks (importing a database driver directly into business logic) than it is to find examples of complex, multi-file Dependency Inversion Principle implementations. When faced with the conflicting goals of architectural purity and functional performance, the model reverts to the statistically most common, albeit architecturally unsound, solution.

1

2

3

4 from infrastructure.sqlite_repo import SqliteRepo

5 import urllib3

6

7 class Book:

8 def get_details(self):

9

10 repo=SqliteRepo()

11...

Figure 6: Representative example of ”Hallucinated Coupling.” The model imports the Infrastructure layer directly into a Domain Entity, creating a circular dependency that breaks the Ports & Adapters pattern.

### 6.2 Implications and the Need for Architecture-as-a-Guardrail

These findings suggest that ”Text-to-Code” is insufficient for enterprise systems. The superior performance of GPT-5.1 is likely due to stronger Reinforcement Learning from Human Feedback (RLHF) applied to high-quality, architecturally correct code, essentially coaching it to respect the separation of concerns.

We propose a shift toward Architecture-to-Code, where a symbolic, rule-based system acts as a real-time guardrail. This system would not replace the LLM but would enforce structural constraints. The LLM’s output must be validated via tools like ArchUnit (for Java) or a custom Python import-linter before being considered a successful scaffold. Without these automated checks, relying on smaller or open-weights models for system scaffolding is an act of accelerating technical debt accumulation.

### 6.3 Threats to Validity

Construct Validity: Our strict whitelisting of imports may penalize valid but non-standard libraries. However, manual inspection confirmed that flagged imports (for instance, sqlite3) were genuine violations.

External Validity (Model Parameter Disparity): A significant limitation of this pilot study is the size disparity between the proprietary models (\approx 1T+ parameters) and the open-weights Llama 3 (8B). The observed ”laziness” and architectural erosion in Llama 3 may be attributed to its limited parameter count (model capacity) rather than its open-weights nature. Future work should verify these findings against larger open models (Llama 3 70B or 405B) to isolate the variable of model training methodology from raw model capacity.

## 7 Conclusion and Future Work

We provide the first quantitative benchmark of architectural debt in AI-synthesized software. Our results demonstrate that without explicit architectural validation, smaller open-weights models (Llama 3 8B) introduce significant technical debt, demonstrating an 80% violation rate and 60% lower implementation completeness compared to proprietary state-of-the-art models like GPT-5.1.

### 7.1 Future Work: Measuring Generative Debt Remediation Cost

Our primary future work is to quantify the true cost of this Generative Debt. We propose a new benchmark to measure the Debt Remediation Index (DRI).

*   1.Experiment Design: We plan to scale the initial study to N=100 runs per model for robust statistical power. Following that, we will take the failed microservices (approximately N=80 for Llama 3) and use them as input for a new prompt instructing a separate, high-tier LLM agent (the ”Refactor Agent”) to fix the architectural violations. 
*   2.Metrics: We will measure the LLOC generated by the Refactor Agent, the number of corrective turns required, and the time taken. This provides an objective measure of the ”interest payment” of technical debt imposed by the initial model. 
*   3.The Self-Correcting Agent: This will also allow us to test the feasibility of creating a Self-Correcting Architecture Agent, a system where the LLM’s output is linted, and the violation report is fed back into the LLM as a new input, forcing an iterative, structurally compliant solution path. 

## References

*   [1] Cunningham, W., 1992. The WyCash Portfolio Management System, in: Addendum to the Proceedings on Object-Oriented Programming Systems, Languages, and Applications, ACM. pp. 29–30. 
*   [2] Foote, B., Yoder, J., 1997. Big Ball of Mud, in: Pattern Languages of Program Design 4. Addison-Wesley. 
*   [3] Chen, M., Tworek, J., Jun, H., Yuan, Q., Pinto, H.P.d.O., Kaplan, J., Edwards, H., Burda, Y., Joseph, N., Brockman, G., Ray, A., Puri, R., Krueger, G., Petrov, M., Khlaaf, H., Sastry, G., Mishkin, P., Chan, B., Gray, S., Ryder, N., Pavlov, M., Power, A., Kaiser, L., Bavarian, M., Clements, C., Winter, C., Wharton, J., Serrano, B.S., Shaw, C., Mayer, N., Joy, P., Weng, L., Zaremba, W., Sutskever, I., Zaremba, W., 2021. Evaluating Large Language Models Trained on Code. arXiv preprint arXiv:2107.03374. 
*   [4] AI@Meta, 2024. Llama 3 Model Card. Meta AI Research. URL: [https://github.com/meta-llama/llama3](https://github.com/meta-llama/llama3). 
*   [5] Cockburn, A., 2005. Hexagonal Architecture. Alistair Cockburn’s Blog. URL: [https://alistair.cockburn.us/hexagonal-architecture/](https://alistair.cockburn.us/hexagonal-architecture/). 
*   [6] Martin, R.C., 2017. Clean Architecture: A Craftsman’s Guide to Software Structure and Design. Prentice Hall. 
*   [7] Sadowski, C., Söderberg-Rivkin, K., Bacon, D.E., 2018. Software Engineering at Google, in: Proceedings of the 40th International Conference on Software Engineering (ICSE-SEIP ’18). ACM, pp. 243–250. 
*   [8] Hou, X., Zhao, Y., Liu, Y., Yang, Z., Wang, K., Li, L., Luo, X., Lo, D., Xie, X., 2023. Large Language Models for Software Engineering: A Systematic Literature Review. arXiv preprint arXiv:2308.10620.