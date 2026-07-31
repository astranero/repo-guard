---
title: "[Literature Review] AI-Generated Smells: An Analysis of Code and Architecture in LLM and Agent-Driven Development"
type: source
created: "2026-07-30T09:21:20.529116"
source: "https://www.themoonlight.io/en/review/ai-generated-smells-an-analysis-of-code-and-architecture-in-llm-and-agent-driven-development"
word_count: 1033
tags: [research-source, web]
anchor_id: "d4b7df015"
---
1.   Explore Literature
2.   Computer Science 
3.   [Literature Review] AI-Generated Smells: An Analysis of Code and Architecture in LLM and Agent-Driven Development

## [[Literature Review] AI-Generated Smells: An Analysis of Code and Architecture in LLM and Agent-Driven Development](https://www.themoonlight.io/file?url=https%3A%2F%2Farxiv.org%2Fpdf%2F2605.02741)

AI AI-generated code has a unique "machine signature" of technical debt. Understand and mitigate it before it impacts your projects.

This paper presents a systematic audit of technical debt in AI-generated software, moving beyond functional correctness to analyze code quality and maintainability in software produced by Large Language Models (LLMs) and multi-agent systems. The study challenges the prevailing paradigm that LLMs produce statistically more maintainable code, revealing that AI introduces a distinct "machine signature" of defects.

The research is guided by three core questions:

*   **RQ1:** To what extent do code-generating agents introduce code smells in standard coding tasks?
*   **RQ2:** What constitutes the taxonomy of code smells most frequently exhibited by code-generating agents?
*   **RQ3:** How does the complexity of the target architecture impact the prevalence of code smells in agent-generated code?

To address these questions, the authors conduct two experiments:

**Experiment I: Algorithmic Code Generation** This experiment evaluates the code quality of single LLM-generated solutions for isolated algorithmic tasks.

*   **Methodology:** Python solutions were generated for 90 problems sampled from the CodeContest dataset. Five diverse LLMs were used: Gemini 2.5 Pro, Llama 3.70b, deepseek-coder-v2.16b, Qwen-coder 30b, and Qwen-coder 480b. Solutions were generated under two prompting conditions:
    *   **Zero-Shot:** A minimal prompt providing only the problem description (Listing 1).
    *   **Few-Shot:** A structured prompt explicitly defining coding standards, best practices, and providing a boilerplate example (Listing 2).

*   **Code Smell Detection:** PyExamine, a static analysis tool, was employed to detect various code-level smells (e.g., Long Method, Feature Envy, Temporal Field). The tool's precision was validated, and Feature Envy (FE) and Potential Shotgun Surgery (PSS) metrics were excluded due to high false positive rates in this algorithmic context. Human-authored solutions served as a baseline.
*   **Findings (RQ1):**
    *   **Distinct "Fingerprints" of Technical Debt:** Human developers showed a propensity for state management smells (e.g., Temporal Field), while LLMs introduced procedural bloat (e.g., Long Method). The human baseline produced 4 instances of Temporal Field, which were entirely absent in LLM outputs. Conversely, Qwen-coder-480B generated 11 Long Methods in a zero-shot setting, compared to 1 in the human baseline.
    *   **Reasoning-Complexity Trade-off:** More capable LLMs (e.g., Qwen-480b, Gemini-2.5-pro) generated more Long Methods, even in non-functional solutions, due to attempts at comprehensive logic and extensive handling of edge cases. Smaller models often failed before generating sufficient code to trigger length-based smell thresholds.
    *   **Ineffectiveness of Few-Shot Prompting:** Structured few-shot prompting did not meaningfully improve code hygiene; the prevalence of Long Method smells remained stagnant or even increased (e.g., Qwen-coder-480B: 11 to 13; Gemini-2.5-pro: 5 to 8). This suggests models may interpret additional context as a signal for verbose solutions rather than better decomposition.

**Experiment II: Multi-Agent System Generation for Complex Architectures** This experiment evaluates the capacity of multi-agent systems to maintain architectural integrity in full-scale software projects.

*   **Methodology:** MetaGPT, a multi-agent framework utilizing Qwen-Coder 480B as the underlying LLM, was used to synthesize complete Python software repositories. Five distinct application scenarios (e.g., Game Development, Financial System, Enterprise Backend) were designed, each evolving through four stages of progressively increasing complexity, simulating software evolution. Prompts explicitly enforced Object-Oriented Programming (OOP) principles and modular file structures.
*   **Code Smell and Metric Collection:** PyExamine was again used, focusing on structural and architectural smells (e.g., Too Many Branches, High Response for a Class, Unstable Dependency, Scattered Functionality). Project size metrics, including Total Number of Files (ToF) and Total Lines of Code (TLoC), were also collected.
*   **Findings (RQ2 & RQ3):**
    *   **Shift in Code Smell Taxonomy (RQ2):** As tasks scaled from algorithms to complex systems, the defect profile shifted from procedural bloat (Long Method) to severe structural and architectural flaws. The most prevalent smells were Too Many Branches (TMB), High Response for a Class (RFC), Potential Improper API Usage (PAU), Scattered Functionality (SF), and Unstable Dependencies (UD).
    *   **"God Class" Syndrome:** TMB and RFC were highly prevalent, indicating that agents centralize complex logic into monolithic classes, leading to brittle and tightly coupled components.
    *   **Redundant Implementation:** Frequent Potential Improper API Usage (PAU) revealed a lack of local abstraction, with agents repeatedly rewriting invocation logic instead of encapsulating it.
    *   **"Modular Mirage":** The co-occurrence of Scattered Functionality (SF) and Unstable Dependencies (UD) demonstrated that agents achieve superficial structural modularity (file separation) but fail to create semantic cohesion, fragmenting related behaviors across the codebase.
    *   **Volume-Quality Inverse Law (RQ3):** Statistical analysis using Spearman’s Rank Correlation ($\rho$) and Kruskal-Wallis H-test showed that code volume is the strongest predictor of quality degradation. TLoC exhibited a near-perfect positive correlation with architectural smells ($\rho = 0.94 , p < 0.001$), a strong correlation with structural smells ($\rho = 0.59 , p = 0.007$), and a moderate correlation with code-level smells ($\rho = 0.53 , p = 0.017$). ToF also strongly correlated with architectural decay ($\rho = 0.72 , p < 0.001$).
    *   **Ineffectiveness of Prompt Specificity:** The specificity of requirements (Stage) had no statistically significant impact on any smell category ($p > 0.8$), implying that simply providing more detailed prompts does not mitigate architectural decay. The application domain (Scenario) did significantly impact architectural quality ($H = 9.86 , p = 0.043$).

**Conclusion:** The study concludes that AI agents function as proficient "junior developers" who follow instructions with syntactic precision but lack the "senior architect" foresight necessary for managing system-wide dependencies and maintaining a coherent architectural vision. The central challenge in LLM-based software engineering is reframed from code generation to architectural complexity management. Future progress depends on equipping agents with explicit architectural foresight.

**Threats to Validity:** Internal validity in Experiment I is limited by the absence of an iterative "validate and correct" execution loop. External validity is challenged by the stratified sample size in Experiment I and the exclusive focus on MetaGPT in Experiment II, noting the rapidly evolving landscape of agentic frameworks.

**Future Research Directions:** The authors propose developing architecturally-aware agents, researching automated refactoring and architectural self-healing, conducting longitudinal benchmarking of software evolution, and creating new metrics for semantic cohesion to address the "Modular Mirage."

Was this review helpful?