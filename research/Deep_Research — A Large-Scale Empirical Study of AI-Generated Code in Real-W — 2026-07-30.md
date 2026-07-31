---
title: "A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"
type: source
created: "2026-07-30T09:21:10.725838"
source: "https://arxiv.org/html/2603.27130v2"
word_count: 9999
tags: [research-source, web]
anchor_id: "d8f4ab4b2"
---
, Dongfang Zhao Indiana University Bloomington[zhaodo@iu.edu](https://arxiv.org/html/2603.27130v2/mailto:zhaodo@iu.edu), Haixu Tang Indiana University Bloomington[hatang@iu.edu](https://arxiv.org/html/2603.27130v2/mailto:hatang@iu.edu), Xiaofeng Wang Nanyang Technological University[xiaofeng.wang@ntu.edu.sg](https://arxiv.org/html/2603.27130v2/mailto:xiaofeng.wang@ntu.edu.sg) and Hang Zhang Indiana University Bloomington[hz64@iu.edu](https://arxiv.org/html/2603.27130v2/mailto:hz64@iu.edu)

###### Abstract.

Large language models (LLMs) are increasingly used in software development, generating code that ranges from short snippets to substantial project components. As AI-generated code becomes more common in real-world repositories, it is important to understand how it differs from human-written code and how AI assistance may influence development practices. However, existing studies have largely relied on small-scale or controlled settings, leaving a limited understanding of AI-generated code in the wild.

In this work, we present a large-scale empirical study of AI-generated code collected from real-world repositories. We examine both code-level properties, including complexity, structural characteristics, and defect-related indicators, and commit-level characteristics, such as commit size, activity patterns, and post-commit evolution. To support this study, we develop a detection pipeline that combines heuristic filtering with LLM-based classification to identify AI-generated code and construct a large-scale dataset for analysis.

Our study provides a comprehensive view of the characteristics of AI-generated code in practice and highlights how AI-assisted development differs from conventional human-driven development. These findings contribute to a better understanding of the real-world impact of AI-assisted programming and offer an empirical basis for future research on AI-generated software.

## 1. Introduction

Recent advances in artificial intelligence, particularly large language models (LLMs), are profoundly reshaping modern software engineering practices. Systems such as OpenAI Codex, GPT-series models, and Claude, along with IDE-integrated assistants like GitHub Copilot and Cursor, have enabled developers to offload a wide spectrum of programming tasks to AI. These tools are now routinely used not only for generating small code snippets or completing functions, but increasingly for synthesizing entire files, modules, and even full-fledged projects. As a result, AI-assisted programming is transitioning from an experimental capability to a mainstream development paradigm, fundamentally altering how software is written and maintained.

This paradigm shift raises critical questions about the characteristics and implications of AI-generated code in real-world software systems. While early studies have examined LLM-generated code in controlled environments—typically focusing on small, self-contained programming tasks or benchmark datasets—such settings fail to capture the complexity and dynamics of real-world development. In practice, AI-generated code is often intertwined with human-written code, iteratively refined, and deployed within large, evolving codebases. Understanding the properties of such code therefore requires moving beyond lab-based evaluations toward comprehensive empirical studies in real-world repositories.

A key aspect of this understanding lies in analyzing code-level characteristics of AI-generated code. These include traditional software quality and complexity metrics, such as cyclomatic complexity, control-flow and data-flow complexity, loop nesting depth, and language-specific constructs (e.g., object-oriented metrics for Java or pointer-related complexity in C/C++). Additionally, defect-related indicators, such as bugs per KLOC, are essential for assessing reliability and maintainability. Comparing these metrics between AI-generated and human-written code can provide insights into whether AI assistance leads to simpler, more complex, or potentially more error-prone implementations.

Beyond code-level properties, it is equally important to investigate commit-level characteristics associated with AI-generated code. Modern software development is inherently collaborative and version-controlled, making commits a natural unit of analysis. Questions arise as to whether AI-assisted development changes developer behavior and workflow dynamics: Do AI-generated commits modify larger portions of code? Do they accelerate development by increasing commit frequency or reducing development time? How stable are such commits—do they require more frequent subsequent fixes, revisions, or reverts? Addressing these questions is crucial for understanding the broader impact of AI on software engineering processes.

Despite the growing interest in AI-assisted programming, there remains a significant research gap. Existing work primarily focuses on limited sets of code-level metrics and evaluates LLM-generated outputs in controlled, small-scale settings. To the best of our knowledge, no prior study has conducted a comprehensive, large-scale empirical analysis that jointly examines both code-level and commit-level characteristics of AI-generated code in real-world repositories. This gap limits our ability to draw reliable conclusions about the practical implications of adopting AI in software development.

In this paper, we aim to bridge this gap by conducting a comprehensive empirical study of AI-generated code in real-world projects. A central challenge in this endeavor is identifying and collecting AI-generated code from large-scale repositories, where such information is not explicitly labeled. To address this, we develop multi-stage rule-based message filter and LLM-assisted classifier for Github commit messages to construct a large dataset of AI-generated code instances. Based on this dataset, we perform, to the best of our knowledge, the most extensive measurement study to date, covering a wide range of code-level and commit-level metrics.

Our analysis yields a set of actionable insights into the current state of AI-assisted software development. These insights shed light on how AI-generated code differs from human-written code in terms of complexity, quality, and evolution, as well as how it influences development practices at the commit level. Such findings have important implications for researchers, practitioners, and tool designers seeking to better understand and improve the integration of AI into software engineering workflows.

In summary, this paper makes the following contributions:

\bullet We build and release a large-scale (by far largest to our knowledge) dataset of AI-generated code extracted from real-world repositories, enabling various analytical study.

\bullet Based on the dataset, we perform comprehensive measurement study of both code-level and commit-level characteristics, covering an extensive set of metrics, comparing AI-generated and human-written code.

\bullet We distill multiple insights from our measurement findings regarding AI-assisted programming in practice and discuss potential implications for skateholders including programmars and AI vendors.

## 2. Related Works

Existing research on LLM-generated code can be broadly grouped into three lines: controlled prompt-based evaluation of generated outputs, empirical studies of real-world AI-assisted development, and detection or measurement of LLM-generated code in the wild.

Most prior work evaluates LLM-generated code in prompt-based or benchmark-style settings, where researchers design programming tasks, ask LLMs to generate code, and then analyze the resulting outputs. For example, (Molison et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib14 "Is llm-generated code more maintainable & reliable than human-written code?")) studied differences in maintainability and reliability between LLM-generated and human-written code, while (Li et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib20 "Performance analysis of ai-generated code: a case study of copilot, copilot chat, codellama, and deepseek-coder models")) examined performance and efficiency, and (Spiess et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib29 "Calibration and correctness of language models for code")) focused on call calibration and correctness of LLM-generated code. (Xu et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib15 "Code-transformed: the influence of large language models on code")) compared code style differences between human-written and LLM-generated code and further tracked style trends in GitHub open-source projects. Other studies investigated code-level features such as line counts, cyclomatic complexity, nesting depth, and class counts (Rahman et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib17 "Automatic detection of llm-generated code: a comparative case study of contemporary models across function and class granularities")), while (Guo et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib18 "Code fingerprints: disentangled attribution of llm-generated code")) examined lexical properties such as lexical density, however these features were often used mainly for classification or detection purposes, rather than for a systematic characterization of how LLM-generated code differs from human-written code across multiple structural dimensions.

Security is another major focus in prompt-based evaluations of LLM-generated code. Early work conducted exploratory assessments of the security of ChatGPT-generated code (Khoury et al., [2023](https://arxiv.org/html/2603.27130v2#bib.bib6 "How secure is code generated by chatgpt?")). Subsequent studies expanded the evaluation to multiple models and further examined how model parameters and prompting strategies affect the security of generated code (Black et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib7 "Balancing security and correctness in code generation: an empirical study on commercial large language models")). To enable more systematic assessment, (Siddiq et al., [2024](https://arxiv.org/html/2603.27130v2#bib.bib8 "SALLM: security assessment of generated code")) proposed a unified framework integrating code generation and security analysis, while (Mohsin et al., [2024](https://arxiv.org/html/2603.27130v2#bib.bib9 "Can we trust large language models generated code? a framework for in-context learning, security patterns, and code evaluations across diverse llms")) provided a more detailed study of the impact of prompt engineering on code security. (Sajadi et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib5 "How safe are ai-generated patches? a large-scale study on security risks in llm and agentic automated program repair on swe-bench")) studied LLM-based security patching, which also sheds light on the security implications of LLM-generated code. In addition, (Wang et al., [2024](https://arxiv.org/html/2603.27130v2#bib.bib10 "Is your ai-generated code really safe? evaluating large language models on secure code generation with codeseceval")) and (Yu et al., [2024](https://arxiv.org/html/2603.27130v2#bib.bib11 "CoderEval: A Benchmark of Pragmatic Code Generation with Generative Pretrained Models")) developed datasets and benchmarks for more systematic evaluation of the quality and security of LLM-generated code. Some work has further explored mitigation strategies, such as prompt engineering for safer code generation (Schaad et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib23 "You still have to study on the security of llm generated code")) and model fine-tuning to improve the security of generated code (He and Vechev, [2023](https://arxiv.org/html/2603.27130v2#bib.bib22 "Large language models for code: security hardening and adversarial testing")). Relatedly, several studies have investigated the use of LLMs themselves for vulnerability and bug discovery in code (Lin and Mohaisen, [2025](https://arxiv.org/html/2603.27130v2#bib.bib24 "From large to mammoth: A comparative evaluation of large language models in vulnerability detection"); Chen et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib27 "LineBreaker: finding token-inconsistency bugs with large language models")). Overall, these studies provide important foundations for understanding the security of LLM-generated code, but they still predominantly evaluate model outputs under controlled settings.

Beyond controlled prompting, a growing body of work has begun to examine LLM-generated code in real-world open-source development. (Pearce et al., [2022](https://arxiv.org/html/2603.27130v2#bib.bib31 "Asleep at the keyboard? assessing the security of github copilot’s code contributions")) and (Fu et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib3 "Security weaknesses of copilot-generated code in github projects: an empirical study")) studied GitHub Copilot-generated code in real GitHub repositories, focusing on security issues and the ability of LLMs to repair vulnerabilities. (Xiao et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib2 "Self-admitted genai usage in open-source software")) analyzed self-admitted LLM usage in GitHub repositories, examining how generative AI is used in practice and surveying developers about usage policies. Using the AIDev dataset (Li et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib19 "The rise of ai teammates in software engineering (se) 3.0: how autonomous coding agents are reshaping software engineering")) of LLM-agent pull requests, (Siddiq et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib12 "Security in the age of ai teammates: an empirical study of agentic pull requests on github")) investigated security-related issues, review interactions, and ecosystem characteristics, while (Hasan et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib13 "The quiet contributions: insights into ai-generated silent pull requests")) examined cyclomatic complexity and code quality in the same setting. Other studies focused on specific aspects of AI-generated code in repositories, such as code smells in GitHub Copilot-generated code (Zhang et al., [2024](https://arxiv.org/html/2603.27130v2#bib.bib21 "Copilot-in-the-loop: fixing code smells in copilot-generated python code using copilot")) and adoption patterns reflected in modified lines and touched files at both commit and file levels for AI-agent-generated code (Robbes et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib16 "Agentic much? adoption of coding agents on github")). These studies move beyond synthetic prompting scenarios and provide valuable evidence about how LLMs are actually used in practice.

Another related line of work studies the detection and measurement of LLM-generated code in the wild. (Daniotti et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib26 "Who is using ai to code? global diffusion and impact of generative ai")) measured the usage of LLMs for coding by training a classifier for LLM-generated code, while (Suh et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib25 "An empirical study on automatically detecting ai-generated source code: how far are we?")), (Orel et al., [2025](https://arxiv.org/html/2603.27130v2#bib.bib28 "CoDet-m4: detecting machine-generated code in multi-lingual, multi-generator and multi-domain settings")), and (Bisztray et al., [2026](https://arxiv.org/html/2603.27130v2#bib.bib30 "I know which llm wrote your code last summer: llm generated code stylometry for authorship attribution")) also explored methods for detecting LLM-generated code. These studies are closely related because they help identify AI-generated code in large-scale repositories, but their main goal is detection or usage estimation rather than a systematic comparison of the characteristics of real-world LLM-generated code and human-written code.

Despite this growing body of work, an important gap remains. Prompt-based studies mainly evaluate generated outputs on designed tasks, which do not fully reflect how LLMs are used in real software development. Real-world repository studies, in contrast, usually focus on isolated aspects such as security issues, code smells, review interactions, or adoption patterns. As a result, there is still limited understanding of how real-world LLM-generated code systematically differs from human-written code, not only in code-level characteristics but also in development activity patterns.

Our work addresses this gap by conducting a systematic comparative study of real-world LLM-generated code and human-written code in open-source repositories. Rather than relying on crafted prompts or benchmark tasks, we analyze code that has actually been produced and integrated into real GitHub projects. Moreover, instead of focusing on a single aspect such as security, code smell, or adoption, we jointly examine both code-level characteristics and development-level characteristics, providing a broader empirical view of how LLM assistance affects real-world software development.

## 3. Measurement Pipeline

In this section we describe our measurement pipeline, from real-world dataset collection to the various metrics we consider and the methodology to measure them. The process of our pipeline is described in Figure[1](https://arxiv.org/html/2603.27130v2#S3.F1 "Figure 1 ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories").

![Image 1: Refer to caption](https://arxiv.org/html/2603.27130v2/x1.png)

Figure 1. Measurement Pipeline.

### 3.1. Dataset Collection and Alignment

As we target real-world code repositories, the first challenge is how to collect AI-generated code within them. To that end, we got inspiration from recent work(Schreiber and Tippe, [2025](https://arxiv.org/html/2603.27130v2#bib.bib1 "Security vulnerabilities in ai-generated code: a large-scale analysis of public github repositories")) that demonstrates the feasibility of identifying AI-generated code from GitHub by searching for explicit hints in code comments (e.g., “generated by ChatGPT”). However, such approaches suffer from several limitations. First, keyword search often introduces substantial noises due to substring matching (e.g., matching “use” in unrelated words), leading to false positives. Second, attribution comments are frequently ambiguous, as mentions of LLMs may refer to non-code tasks (e.g., documentation or data generation). Third, prior filtering strategies remain relatively coarse-grained and cannot reliably distinguish true AI-generated code from incidental references. To address these challenges, we design a refined data collection pipeline that improves both the precision and reliability:

Phase 1. Initial Data Collection. Following prior work(Schreiber and Tippe, [2025](https://arxiv.org/html/2603.27130v2#bib.bib1 "Security vulnerabilities in ai-generated code: a large-scale analysis of public github repositories")), we leverage the GitHub REST API to retrieve code files containing explicit mentions of popular LLM tools. We extend the scope to include recent models (e.g., Claude, Gemini, DeepSeek) and repositories up to 2025. After filtering for comments containing tool mentions, we obtain an initial dataset of 31,726 commits and 44,616 unique code files.

Phase 2. Multi-Stage Filtering. To improve data quality, we develop a multi-stage filtering pipeline:

(1) Keyword normalization. We eliminate false matches caused by substring-based search by ensuring that matched prefixes (e.g., “use”, “by”) appear as standalone words in comments. This step reduces noise introduced by the GitHub search mechanism.

(2) Semantic attribution filtering. We identify explicit attribution patterns (e.g., “generated by”, “written by”, “enhanced by”) and analyze their surrounding context to ensure that the LLM is used for _code generation_. Mentions referring to non-code artifacts (e.g., text, media, or data generation) are excluded.

(3) Usage-based exclusion. We remove cases where LLMs are mentioned only as tools for auxiliary tasks (e.g., API calls, analysis, or communication), rather than directly contributing to code generation.

After rule-based filtering, we obtain 4,882 commits and 8,141 files. Manual validation on randomly sampled data shows high precision (TP=88/100, TN=95/100), indicating the effectiveness of our rules.

Phase 3. LLM-assisted Classification. For samples that cannot be confidently classified by rules, we further employ an LLM-based classifier (ChatGPT 5-mini) to infer whether code is AI-generated. This step yields an additional 7,867 commits (10,713 files). Remaining uncertain cases are manually labeled, resulting in 686 additional positive samples. A secondary validation confirms the reliability of LLM-based classification (TP=85/100, TN=93/100).

Final Dataset. After deduplication using repository, file path, and commit hash, our final dataset contains 12,749 commits and 19,816 code files with confirmed AI involvement. To our knowledge, this is the largest dataset of real-world AI-generated code by far, which we will make public. Fig.[2(a)](https://arxiv.org/html/2603.27130v2#S3.F2.sf1 "In Figure 2 ‣ 3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") and Fig.[2(b)](https://arxiv.org/html/2603.27130v2#S3.F2.sf2 "In Figure 2 ‣ 3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") illustrate its distribution across LLM models/tools and programming languages, respectively. Consistent with prior observations(Schreiber and Tippe, [2025](https://arxiv.org/html/2603.27130v2#bib.bib1 "Security vulnerabilities in ai-generated code: a large-scale analysis of public github repositories")), general-purpose models (e.g., ChatGPT) dominate real-world usage, while code spans a diverse set of languages with Python and JavaScript being the most prevalent.

(a) Distribution of AI-generated code by tools

(b) Distribution of AI-generated code by languages

Figure 2. Distribution of AI-generated code records by tools and programming languages.

Human Code Alignment. To enable fair comparison between AI-generated and human-written code, we construct a matched human code dataset. Direct comparison without control may introduce confounding factors, such as repository-specific coding practices, project complexity, or code scale differences. For example, variations in defect density or complexity metrics may stem from repository characteristics rather than the effect of AI assistance.

To mitigate such biases, we adopt an _alignment strategy_: for each AI-generated file, we randomly select two human-written files from the _same repository_ and _same programming language_, with similar size (within 20% lines of code when possible). This design controls for repository-level and language-level factors, ensuring that observed differences more accurately reflect the impact of AI assistance rather than external confounders.

After these preprocessing, our final dataset contains 36,467 matched human written code files and 19,816 AI-generated files, enabling robust comparative analysis under controlled conditions.

### 3.2. Study Code-Level Characteristics

We aim at comprehensively understanding the differences between AI-generated and human-written code in real-world settings, to that end, we measaure an extensive and diverse set of _code-level characteristics_, surpassing prior works and providing a holistic comparison.

Metric Taxonomy. Specifically, our scope includes the following categories of metrics:

(1) Code Size and Basic Statistics. Basic properties such as lines of code (LOC), number of files, and token-level statistics, providing a baseline understanding of code scale and granularity.

(2) Structural Complexity. We analyze fine-grained structural components extracted from abstract syntax trees (ASTs), including functions, parameters, classes, statements, conditionals, loops, and recursion. We further derive complexity-related metrics such as cyclomatic complexity, nesting depth, and decision counts.

(3) Code Style and Duplication. Stylistic properties such as code duplication, reflecting maintainability and reuse patterns.

(4) Object-Oriented Design Metrics. For object-oriented languages (e.g., Java, C++, Python), we measure classical OOP metrics (e.g., class-level complexity and coupling) to understand design quality.

(5) Program Graphs. We analyze program characteristics from their control-flow, data-flow, and call graphs, capturing higher-level properties regarding both syntax and semantic.

(6) Code Defects and Security. We measure security-related properties such as vulnerability patterns and counts of potential defects, gaining insights of comparative code quality.

Metric Normalization. As the absolute volume of AI-generated and human-written code is different in our dataset (§[3.1](https://arxiv.org/html/2603.27130v2#S3.SS1 "3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")), direct metric comparison by raw counts is misleading. To address this, we normalize each metric using an appropriate _measurement unit_. For example, defect-related metrics are normalized by lines of code (e.g., bugs per KLOC), while structural metrics are measured at the function or file level (e.g., average number of loops per function).

Statistical Significance Testing. To draw meaningful and reliable conclusions in code characteristic differences betwene AI and human, we perform statistical hypothesis testing to determine whether observed AI/human differences are statistically significant.

Implementation. We employ various tools to compute the aforementioned metrics (e.g., cloc for basic statistics, CK and Understand for OOP metrics, CodeQL for security analysis, etc.). More details can be found in Table[1](https://arxiv.org/html/2603.27130v2#S3.T1 "Table 1 ‣ 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), which summarizes all measured metrics, along with their analysis tools and normalization scopes.

Table 1. Summary of code-level metrics, analysis tools, and measurement scopes.

### 3.3. Study Commit-Level Patterns

Beyond code-level characteristics (§[3.2](https://arxiv.org/html/2603.27130v2#S3.SS2 "3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")), it is equally important to understand how AI-generated code is _produced, integrated, and evolved_ within real-world development workflows. Commit-level analysis provides a natural lens to study such dynamics, as commits capture both developer activity and project evolution. By examining commit histories associated with AI-generated code, we aim to uncover how developers collaborate with AI tools in practice and how AI-assisted code influences development processes and outcomes.

Research Questions. We specifically aim at answering the following research questions during our commit-level study, which collectively characterize the _real-world usage patterns and lifecycle dynamics_ of AI-assisted code.

*   •
RQ1: Temporal patterns. Do AI-assisted commits exhibit different temporal characteristics (e.g., working hours, release proximity) compared to human-written code?

*   •
RQ2: Change characteristics. Do AI-generated commits involve different magnitudes or types of changes (e.g., number of modified files, lines of code, churn)?

*   •
RQ3: Post-commit evolution. Are AI-generated commits more likely to be revised, reverted, or modified after submission?

*   •
RQ4: Collaboration and workflow. How does AI-assisted code affect developer collaboration patterns, such as handoffs and multi-author contributions?

*   •
RQ5: Stability and maintenance. Does AI-generated code require more frequent fixes or exhibit different stabilization patterns compared to human-written code?

Methodology. To answer these questions, we extract commit-level information from real-world repositories corresponding to both AI-generated and human-written code. Specifically, information is collected from the following dimensions:

*   •
Temporal Characteristics (for RQ1). Commit timestamps, including time of day, day of week, and distance to the nearest release.

*   •
Change Characteristics (for RQ2). The scale and scope of code changes, including the number of modified files, lines, and overall churn.

*   •
Post-Commit Evolution (for RQ3, RQ4, and RQ5). The frequency of post-commit modification and revert within fixed time windows (e.g., 7, 30, and 90 days), the number of subsequent edits, participating authors, and time to first modification.

*   •
Workflow and Maintenance Patterns (for RQ4, and RQ5). These include _fix likelihood_, determined by whether subsequent commits contain fix-related keywords (e.g., “fix”, “revert”), _stabilization time_, measured as the time until the last modification of a file, and _handoff latency_, defined as the time until another developer modifies the code. We consider related issues in the interval of 90 days after the commit.

Statistical Hypothesis Testing. Similar to §[3.2](https://arxiv.org/html/2603.27130v2#S3.SS2 "3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), we ensure that our comparative conclusions are statistically significant. Specifically, beyond hypothesis testing between AI-generated code and human written code, we also implemented the pairwise comparisons, that compare each AI-generated with one of the human written code in the same repository. we use Chi-squared tests(Pearson, [1900](https://arxiv.org/html/2603.27130v2#bib.bib41 "X. on the criterion that a given system of deviations from the probable in the case of a correlated system of variables is such that it can be reasonably supposed to have arisen from random sampling")) for categorical variables and Mann-Whitney U tests(Mann and Whitney, [1947](https://arxiv.org/html/2603.27130v2#bib.bib42 "On a Test of Whether one of Two Random Variables is Stochastically Larger than the Other")) for numerical variables in group-level analysis, and McNemar’s tests(McNemar, [1947](https://arxiv.org/html/2603.27130v2#bib.bib43 "Note on the sampling error of the difference between correlated proportions or percentages")) and Wilcoxon signed-rank tests(Wilcoxon, [1945](https://arxiv.org/html/2603.27130v2#bib.bib44 "Individual comparisons by ranking methods")) for paired comparisons.

Implementation. To collect the aforemntioned information and answer our research questions, we mainly use the git toolset with various corresponding commands (e.g., git diff for change characteristics and git log for some temporal metadata, etc.).

## 4. Code-Level Measurement Results

We present our measurement results and distilled findings regarding code-level metrics in this section, as outlined previously in §[3.2](https://arxiv.org/html/2603.27130v2#S3.SS2 "3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories").

### 4.1. Basic Code Statistics

Table[2](https://arxiv.org/html/2603.27130v2#S4.T2 "Table 2 ‣ 4.1. Basic Code Statistics ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") summarizes file-level basic statistics. Overall, AI-generated code exhibits consistently larger size across all LOC types. At the function level, token-based analysis (Table[3](https://arxiv.org/html/2603.27130v2#S4.T3 "Table 3 ‣ 4.1. Basic Code Statistics ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")) reveals that AI-generated code uses more (unique) tokens, significantly more operators (Cohen’s d=0.489), operands, keywords, and identifiers. Furthermore, Table[4](https://arxiv.org/html/2603.27130v2#S4.T4 "Table 4 ‣ Function-Level Structure. ‣ 4.2. Structural Complexity ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") shows that AI code also involves more per-function syntax constructs in general (except the switch-case constructs). These results suggest that rather than merely being larger, AI-generated code appears _systematically more verbose_ across structural and non-structural elements, while the nearly identical comment ratio (Table[2](https://arxiv.org/html/2603.27130v2#S4.T2 "Table 2 ‣ 4.1. Basic Code Statistics ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")) suggests that verbosity is not driven by documentation but by expanded code bodies.

Insight 1: Verbosity vs. Compression. AI-generated code is consistently more verbose across files and functions, not due to additional comments but due to expanded structural and token-level representations. In contrast, human-written code achieves similar functionality with more compact representations.

Table 2. Basic code statistics per file.

Another notable pattern is the contrast between _content ratio_ and _lexical density_(Table[3](https://arxiv.org/html/2603.27130v2#S4.T3 "Table 3 ‣ 4.1. Basic Code Statistics ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")). AI-generated code shows higher content ratio but lower lexical density, suggesting that it expresses more logic through repeated or explicit constructs rather than compact abstractions.

Insight 2: Explicitness over Compactness. AI-generated code favors explicit and expanded representations of logic (higher content ratio), while human-written code tends to compress semantics into denser expressions (higher lexical density).

Table 3. Code Token Statistics Distribution per Function

### 4.2. Structural Complexity

We next examine structural and control-flow complexity at both function and file levels.

#### Function-Level Structure.

Table[4](https://arxiv.org/html/2603.27130v2#S4.T4 "Table 4 ‣ Function-Level Structure. ‣ 4.2. Structural Complexity ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") shows that AI-generated functions contain more statements (+2.61), conditions, loops, and slightly more parameters. However, effect sizes are generally small (d<0.2), suggesting consistent but moderate differences.

Insight 3: Expanded Local Structure. AI-generated functions tend to expand logic within functions by introducing more statements and control structures, leading to more explicit but not drastically more complex implementations.

Table 4. Code structure components statistics per Function

#### Control-Flow Complexity.

Table[5](https://arxiv.org/html/2603.27130v2#S4.T5 "Table 5 ‣ Control-Flow Complexity. ‣ 4.2. Structural Complexity ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") shows that classical complexity metrics (cyclomatic complexity, decision points) are only slightly higher in AI-generated code, with very small effect sizes. However, a more meaningful difference emerges in _nesting behavior_. AI-generated code has higher overall and loop nesting depth, whereas human-written code exhibits slightly higher condition nesting and boolean complexity.

Insight 4: Layered vs. Compressed Complexity. AI-generated code tends to build complexity through deeper structural nesting (especially loops), whereas human-written code concentrates complexity within conditional logic and boolean expressions.

Table 5. Control Flow Metrics per Function

#### Halstead Complexity.

Table[6](https://arxiv.org/html/2603.27130v2#S4.T6 "Table 6 ‣ Halstead Complexity. ‣ 4.2. Structural Complexity ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") reveals an interesting distributional pattern. AI-generated code has higher median vocabulary and length, indicating that typical AI functions are larger and more diverse. In contrast, human-written code shows significantly higher variance, with much larger maximum values.

Insight 5: Heavy-Tailed Human Complexity. AI-generated code is consistently moderate in size and complexity, whereas human-written code exhibits a heavy-tailed distribution with a small number of extremely large and complex functions.

Table 6. Halstead Metrics per Function

#### File-Level Structure.

Table[7](https://arxiv.org/html/2603.27130v2#S4.T7 "Table 7 ‣ File-Level Structure. ‣ 4.2. Structural Complexity ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") shows that human-written code contains substantially more functions per file (11.67 vs. 6.62), and these functions are also larger. In contrast, AI-generated code has slightly more methods and comparable class-level structure, suggesting a shift toward method-based organization.

Insight 6: Function-Oriented vs. Method-Oriented Design. Human-written code tends to organize logic into more and larger standalone functions, while AI-generated code favors method-based structuring within classes, indicating different decomposition strategies.

Additionally, recursive patterns are slightly less frequent in AI-generated code, suggesting a preference for iterative or explicitly expanded logic.

Insight 7: Reduced Use of Recursion. AI-generated code is less likely to use recursion, favoring iterative and explicitly expanded control flow.

Table 7. Code structure components statistics per File

### 4.3. Code Style

Code style reflects how developers organize, format, and reuse code. We examine two complementary aspects: _duplication patterns_ and _formatting structure_.

#### Code Duplication

Table[8](https://arxiv.org/html/2603.27130v2#S4.T8 "Table 8 ‣ Code Duplication ‣ 4.3. Code Style ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") summarizes duplication metrics. Overall, human-written code exhibits substantially higher duplication ratios than AI-generated code across all major measures (e.g., duplicated lines: 25.89% vs. 18.69%, duplicated intervals: 39.14% vs. 29.23%). This difference is primarily driven by _cross-file duplication_, where human-written code shows significantly higher reuse (24.52% vs. 17.20%). In contrast, within-file duplication remains low and similar across both groups.

Insight 8: Cross-File Reuse vs. One-Off Generation. Human-written code contains substantially more cross-file duplication, reflecting systematic reuse (e.g., shared utilities and templates), whereas AI-generated code is more often produced independently for each task, resulting in lower cross-file duplication.

Interestingly, AI-generated code exhibits a slightly higher number of clone instances per file (0.679 vs. 0.534), suggesting a different duplication pattern.

Insight 9: Fragmented vs. Structured Duplication. AI-generated code tends to produce more localized and fragmented duplication patterns, while human-written code exhibits fewer but larger and more structured duplicated regions.

Table 8. Code Duplication Results

#### Formatting and Structural Style

Beyond duplication, formatting-related metrics reveal additional stylistic differences. As shown in Table[2](https://arxiv.org/html/2603.27130v2#S4.T2 "Table 2 ‣ 4.1. Basic Code Statistics ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), AI-generated code has a higher blank-line ratio (15.15% vs. 13.46%), while comment ratios are nearly identical.

Insight 10: Spacing-Oriented Formatting. AI-generated code uses slightly more blank lines, suggesting a tendency toward more spaced or segmented formatting, while human-written code is comparatively denser in layout.

The similar comment ratios (18.01% vs. 17.96%) indicate that AI-generated code does not rely more heavily on comments despite being larger in size.

Insight 11: Verbosity Without Additional Documentation. The increased size of AI-generated code is not driven by additional comments, but by expanded code structures, reinforcing the observation that AI favors explicit implementation over compact abstraction.

### 4.4. Object-Oriented Design Metrics

We analyze object-oriented design characteristics using standard CK-style metrics as listed in Table[9](https://arxiv.org/html/2603.27130v2#S4.T9 "Table 9 ‣ Cross-language differences in object-oriented design ‣ 4.4. Object-Oriented Design Metrics ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). Results are reported per class across C++, Java, and Python.

#### Language-dependent differences

A key observation is that differences between AI-generated and human-written code are _strongly language-dependent_. AI-generated object-oriented design is not uniformly simpler or more complex, but instead reflects different trade-offs across languages. The gap is largest in C++, minimal in Java, and moderate in Python, highlighting the importance of language-specific context when evaluating AI-generated code.

Insight 12: Language Sensitivity of OOP Differences. Differences in object-oriented design between AI-generated and human-written code vary significantly across languages, indicating that AI behavior is shaped by language-specific paradigms rather than a single consistent pattern.

#### Cross-language differences in object-oriented design

The object-oriented design differences between AI-generated and human-written code vary substantially across languages. In C++, human-written classes are much more complex and interconnected: WMC and CBO are both more than twice as large, and DIT is also notably higher, indicating deeper inheritance hierarchies and stronger inter-class dependencies. By contrast, Java shows near parity across almost all metrics. WMC, DIT, and RFC are nearly identical between the two groups, with only a slight reduction in CBO for AI-generated code, suggesting that AI-generated Java code largely follows established object-oriented design conventions. Python falls between these two cases: AI-generated classes exhibit slightly lower internal complexity (WMC, CBO) but slightly higher RFC, indicating somewhat simpler internal structures while preserving, or slightly expanding, externally reachable behavior.

Insight 13: Object-Oriented Differences Are Language-Dependent. The gap between AI-generated and human-written object-oriented design is not uniform across languages. It is most pronounced in C++, minimal in Java, and moderate in Python, suggesting that AI aligns more closely with mature and standardized design conventions, but diverges more in languages where deeper structural design and coupling patterns are common.

Table 9. OOP Metrics per Class

### 4.5. Graph-Level Structural Analysis

We analyze program structure using graph-based representations, including control-flow graphs (CFG), data-flow graphs (DFG), and call graphs. These graphs capture how execution, data dependencies, and inter-procedural interactions are organized beyond surface-level syntax.

#### Overall observations

Across CFG and DFG metrics (Table[10](https://arxiv.org/html/2603.27130v2#S4.T10 "Table 10 ‣ Control-flow vs. data-flow consistency ‣ 4.5. Graph-Level Structural Analysis ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") and Table[11](https://arxiv.org/html/2603.27130v2#S4.T11 "Table 11 ‣ Control-flow vs. data-flow consistency ‣ 4.5. Graph-Level Structural Analysis ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")), AI-generated code consistently exhibits slightly larger graphs (more nodes and edges) but lower density and centralization. These differences are statistically significant but small in magnitude.

Insight 14: Expanded but Less Centralized Graphs. AI-generated code tends to produce larger but less densely connected control-flow and data-flow graphs, suggesting a more distributed and stepwise representation of logic rather than tightly optimized structures.

This pattern aligns with earlier findings: AI-generated code expands logic into more explicit intermediate steps, resulting in additional nodes and edges while reducing structural concentration (e.g., lower PageRank and density).

#### Control-flow vs. data-flow consistency

The same structural trend appears in both CFG and DFG: AI-generated code has slightly higher node/edge counts and diameter, but lower density and centrality.

Insight 15: Consistent Expansion Across Abstraction Levels. The structural differences between AI and human code are consistent across both control-flow and data-flow representations, indicating that AI’s tendency toward explicit expansion is a general property rather than a metric-specific artifact.

Table 10. Control Flow Graph per Function

Table 11. Data Flow Graph per Function

#### Call graph structure

At the inter-procedural level (Table[12](https://arxiv.org/html/2603.27130v2#S4.T12 "Table 12 ‣ Interpretation ‣ 4.5. Graph-Level Structural Analysis ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")), the overall size of call graphs (nodes and edges) is comparable between AI and human code. However, AI-generated code shows lower density but greater depth and diameter.

Insight 16: Deeper but Not Broader Call Structures. AI-generated code does not introduce more functions or calls overall, but organizes them into deeper and more hierarchical call structures, suggesting a tendency toward layered decomposition rather than flat interaction patterns.

In contrast, human-written code shows slightly higher density and centrality, indicating more concentrated call interactions.

#### Interpretation

Taken together, these results reveal a consistent structural pattern: AI-generated code is not fundamentally more complex in terms of connectivity or centrality, but is more _expanded and layered_. Human-written code, in contrast, tends to concentrate logic into fewer, more interconnected structures.

Insight 17: Layered vs. Concentrated Structure. AI-generated code builds program structure through layered and distributed graph organization, while human-written code tends to concentrate complexity into more tightly connected regions.

Table 12. Call Graph per File

### 4.6. Code Security and Defects

We analyze security and defect characteristics using static analysis (CodeQL) and manual inspection of sensitive information leakage. Metrics are normalized per k-lines to ensure fair comparison.

#### Overall security and defect density

As shown in Table[13](https://arxiv.org/html/2603.27130v2#S4.T13 "Table 13 ‣ Overall security and defect density ‣ 4.6. Code Security and Defects ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), AI-generated code triggers slightly more total alerts than human-written code (12.81 vs. 11.58 per KLOC),which mainly driven by warnings and recommendations, whereas error rates are nearly identical between the two groups. From the risk perspective, AI-generated code contains fewer critical alerts, but noticeably more high-risk (0.934 vs. 0.464) and medium-risk alerts (0.282 vs. 0.182).

Insight 18: Higher Density of Security-Relevant Issues. AI-generated code does not show more critical or correctness-related failures overall, but it contains substantially more high- and medium-risk alerts. This suggests a denser concentration of security-relevant issues, even if the most severe category does not increase.

Table 13. CodeQL Alerts per k-Lines

#### Vulnerability composition

Table[14](https://arxiv.org/html/2603.27130v2#S4.T14 "Table 14 ‣ Vulnerability composition ‣ 4.6. Code Security and Defects ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") shows that both groups share the same dominant CWE categories (CWE-563, CWE-561, CWE-396), suggesting similar primary sources of issues. Differences emerge in secondary categories: AI-generated code shows relatively more input validation (CWE-20), resource consumption (CWE-400), and logging-related issues (CWE-117), while human-written code shows more concurrency, resource lifecycle, and logical condition issues (e.g., CWE-208, CWE-772, CWE-570).

Insight 19: Shifted Vulnerability Composition. AI-generated and human-written code share similar dominant defect types, but differ in secondary distributions, suggesting that AI shifts the composition of common issues rather than introducing entirely new vulnerability patterns.

Table 14. CodeQL high frequency CWEs

#### Language-dependent security patterns

Table[15](https://arxiv.org/html/2603.27130v2#S4.T15 "Table 15 ‣ Language-dependent security patterns ‣ 4.6. Code Security and Defects ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") reveals strong language-specific effects. AI-generated code shows higher alert density in C, C++, C#, and especially JavaScript (13.98 vs. 6.25), while human-written code is higher in Java, Python, Ruby, and TypeScript. The difference is particularly pronounced for high-risk alerts: JavaScript shows a large increase in AI-generated code (4.02 vs. 1.14), whereas TypeScript shows the opposite trend (0.078 vs. 0.794).

Insight 20: Language-Dependent Security Impact. The security impact of AI-generated code varies substantially across languages. In particular, JavaScript shows a clear increase in high-risk vulnerabilities, while TypeScript exhibits the opposite pattern, highlighting ecosystem-specific effects.

Table 15. CodeQL Alerts Language Distribution per k-lines

#### Sensitive information leakage

Table[16](https://arxiv.org/html/2603.27130v2#S4.T16 "Table 16 ‣ Sensitive information leakage ‣ 4.6. Code Security and Defects ‣ 4. Code-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") shows comparable overall leakage levels but different distributions. Human-written code contains more password-related leaks, while AI-generated code shows higher rates of API keys, tokens, and private keys.

Insight 21: Different Secret Leakage Patterns. Human-written code is more prone to password-like leakage, whereas AI-generated code more frequently exposes token- and key-based credentials, suggesting different leakage mechanisms and mitigation needs.

Table 16. Private Message in codes per 10k lines

## 5. Commit-Level Measurement Results

Table 17. Results of Github Commit analysis

Table[17](https://arxiv.org/html/2603.27130v2#S5.T17 "Table 17 ‣ 5. Commit-Level Measurement Results ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories") summarizes commit-level comparisons between AI-associated and human-written code, and we report both pooled group-level and matched pair-wise results. The _p-value_ compares all AI-associated samples with all human-control samples as two overall groups, while the _q-value_ is derived from matched pair-wise comparisons between each AI-associated sample and its matched human-control commit; _q-value 1_ and _q-value 2_ denote the first and second matched controls, respectively. Throughout this paper, values below _0.05_ are considered statistically significant. Therefore, significance in both _p_ and _q_ indicates a robust difference; significance only in _p_ indicates a group-level difference that weakens after matching; significance only in _q_ indicates a difference that is clearer after matching; and significance in neither indicates no reliable difference. Results are organized by the research questions introduced in §[3.3](https://arxiv.org/html/2603.27130v2#S3.SS3 "3.3. Study Commit-Level Patterns ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories").

#### RQ1: Temporal patterns.

Commits contains AI-associated contents are slightly more likely to occur during non-working hours (0.372 vs. 0.358), while weekend activity shows no consistent difference under paired comparisons. In addition, commits with AI-associated codes are less likely to occur within 30 days before a release (0.622 vs. 0.694).

Insight 22: Flexible but Risk-Aware Usage. Commits with AI-assisted codes are more likely to occur outside regular working hours, but are less frequent near release deadlines, suggesting that developers use AI flexibly while avoiding it in stability-critical stages.

#### RQ2: Change characteristics.

AI-associated commits are substantially smaller in scope. They involve fewer files and significantly lower line churn per commit compared to human-written code.

Insight 23: Localized and Fine-Grained Edits. AI-assisted coding is primarily used for small, localized modifications rather than large-scale, multi-file changes, indicating a role as a fine-grained development aid.

#### RQ3 & RQ5: Post-commit evolution and maintenance.

Differences are limited in the short term (7 days), but become pronounced over longer horizons. AI-generated code is more likely to be revisited within 30 and 90 days, with higher touch frequency, more participating authors, and greater accumulated churn. It also shows slightly higher likelihood of follow-up fixing commits and significantly longer stabilization time. However, most median values remain zero, indicating that these effects are driven by a subset of commits with repeated follow-up activity.

Insight 24: Delayed but Concentrated Maintenance. AI-generated code does not exhibit substantially higher immediate instability, but it incurs more follow-up modifications and longer stabilization over time, suggesting increased downstream adjustment costs concentrated in a subset of cases.

#### RQ4: Collaboration and workflow.

AI-associated commits involve longer handoff latency (28.28 vs. 11.23 days) and more follow-up contributors over time, indicating a different collaboration pattern. At the same time, merge commits appear more frequently in AI-associated changes.

Insight 25: Slower Handoffs and Distributed Follow-Up. AI-assisted code tends to remain longer with the original author before being handed off, but eventually involves more distributed follow-up activity, suggesting a shift toward delayed but broader collaboration.

## 6. Discussion

Threats to Validity. We discuss some potential threats to validity of our work as follows:

\bullet _Construct validity_ is challenged by the difficulty of identifying AI-generated code in the wild, as AI involvement is rarely explicitly labeled and there is no large-scale real-world dataset. We mitigate this using a multi-stage filtering pipeline as described in §[3.1](https://arxiv.org/html/2603.27130v2#S3.SS1 "3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), though false positive and negatives can still occur regardlessly, our filtering achieves high accuracy in sampled verification and ensures high-fidelity statistical study.

\bullet _Internal validity_ may be affected by repository-level confounders. We reduce this risk by aligning AI and human samples (§[3.1](https://arxiv.org/html/2603.27130v2#S3.SS1 "3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories")) within the same repository, language, and similar code size, though residual differences may remain.

\bullet _Measurement validity_ depends on the accuracy and coverage of analysis tools. While we employ well-established tools and normalized metrics, tool limitations and language-specific behaviors may introduce noise. Therefore, we emphasize consistent cross-metric trends rather than conclusions from any single metric.

\bullet _Statistical conclusion validity_ is influenced by the large sample size, which can make small effects statistically significant. We interpret results using both statistical significance and effect size, and complement group-level analysis with paired comparisons where applicable.

\bullet _External validity_ is limited to public GitHub repositories with explicit AI-related signals, and is dominated by certain tools and languages (e.g., ChatGPT, Python, JavaScript). While this may limit generalization, it reflects real-world open-source usage and provides an in-vivo perspective on AI-assisted development.

Scope and Interpretation of the Results. Unlike prior work that evaluates LLM-generated code under controlled prompts, we study the _observable outcome of real-world AI-assisted programming_: code that has been selected, edited, and integrated into real repositories. Our goal is therefore not to characterize all possible model outputs—which are inherently prompt-dependent—but to understand the typical properties of _AI-involved code in practice_.

Under this scope, a consistent pattern emerges: AI-involved code tends to be more explicit, more verbose, and more layered. It is generally larger, uses more structural constructs, and exhibits deeper nesting, while AI-associated commits are smaller, more localized, and more likely to incur follow-up modification over time. These findings reflect the combined effect of model behavior and human integration, rather than raw model outputs alone.

Implications for Developers and AI Vendors. Our results suggest that AI assistance reshapes development effort rather than simply reducing it. While AI-generated code is effective for localized edits and rapid drafting, it is associated with increased follow-up modification and longer stabilization over time. Developers should therefore anticipate a _shift of effort from initial coding to downstream validation and maintenance_, and allocate review and testing effort accordingly beyond the immediate post-commit window.

More importantly, our findings indicate that AI-generated code tends to be more explicit, less compact, and more layered. This suggests that the primary risk is not correctness failure, but _structural inefficiency_—including unnecessary verbosity, reduced reuse, and fragmented logic. Developers may benefit from treating AI outputs as _drafts to be consolidated_, focusing on abstraction, deduplication, and structural simplification after generation.

For AI tool vendors, these results highlight a gap between generation quality and long-term code quality. Current systems optimize for immediate correctness and completion, but less for maintainability. Our findings suggest that future tools should better support _post-generation refinement_, such as encouraging reuse across files, reducing unnecessary expansion, and warning about overly deep or fragmented structures. In addition, the strong language-dependent differences observed in our study indicate that AI assistants should adopt more language-aware optimization strategies rather than relying on uniform generation behavior.

## Conclusion

In this paper, we presented a large-scale empirical study of AI-generated code in real-world repositories. Unlike prior work based on controlled prompts, we analyze code that has been selected, edited, and integrated into real projects, and compare it with matched human-written code. Our results show that AI-generated code is generally more verbose, more explicit, and more structurally layered, while human-written code is more compact and relies more on reuse. At the process level, AI-associated commits are smaller and more localized, yet incur more follow-up modification and longer-term maintenance. These findings suggest that AI assistance does not simply change who writes code, but reshapes how code is expressed and evolved. It acts as a local productivity aid while shifting effort toward downstream refinement. By releasing our measurement pipeline, we provide a foundation for future studies to track the evolving impact of AI on software engineering in practice.

## References

*   M. Aniche (2026)CK Note: Accessed: 2026-03-26 External Links: [Link](https://github.com/mauricioaniche/ck)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.6.5.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   T. Bisztray, B. Cherif, R. A. Dubniczky, N. Gruschka, B. Borsos, M. A. Ferrag, A. Kovacs, V. Mavroeidis, and N. Tihanyi (2026)I know which llm wrote your code last summer: llm generated code stylometry for authorship attribution. In Proceedings of the 18th ACM Workshop on Artificial Intelligence and Security, AISec ’25, New York, NY, USA,  pp.28–39. External Links: ISBN 9798400718953, [Link](https://doi.org/10.1145/3733799.3762964), [Document](https://dx.doi.org/10.1145/3733799.3762964)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p5.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   G. S. Black, B. P. Rimal, and V. M. Vaidyan (2025)Balancing security and correctness in code generation: an empirical study on commercial large language models. IEEE Transactions on Emerging Topics in Computational Intelligence 9 (1),  pp.419–430. External Links: [Document](https://dx.doi.org/10.1109/TETCI.2024.3446695)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   H. Chen, Y. Zhang, X. Han, T. Mao, H. Rong, Y. Zhang, X. Wang, L. Xing, X. Chen, and H. Zhang (2025)LineBreaker: finding token-inconsistency bugs with large language models. In 2025 40th IEEE/ACM International Conference on Automated Software Engineering (ASE), Vol. ,  pp.893–905. External Links: [Document](https://dx.doi.org/10.1109/ASE63991.2025.00079)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   P. contributors (2026)Pygments Note: Accessed: 2026-03-26 External Links: [Link](https://pygments.org/)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.2.1.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   A. Danial (2026)Cloc: v2.08 External Links: [Document](https://dx.doi.org/10.5281/zenodo.5760077), [Link](https://doi.org/10.5281/zenodo.5760077)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.2.1.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   S. Daniotti, J. Wachs, X. Feng, and F. Neffke (2026)Who is using ai to code? global diffusion and impact of generative ai. Science 391 (6787),  pp.831–835. External Links: [Document](https://dx.doi.org/10.1126/science.adz9311), [Link](https://www.science.org/doi/abs/10.1126/science.adz9311)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p5.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   Y. Fu, P. Liang, A. Tahir, Z. Li, M. Shahin, J. Yu, and J. Chen (2025)Security weaknesses of copilot-generated code in github projects: an empirical study. ACM Trans. Softw. Eng. Methodol.34 (8). External Links: ISSN 1049-331X, [Link](https://doi.org/10.1145/3716848), [Document](https://dx.doi.org/10.1145/3716848)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   GitHub (2025)CodeQL External Links: [Link](https://github.com/github/codeql)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.8.7.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   J. Guo, Z. Yang, M. Sun, H. Wang, J. Lu, and Y. Zhang (2026)Code fingerprints: disentangled attribution of llm-generated code. External Links: 2603.04212, [Link](https://arxiv.org/abs/2603.04212)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p2.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   A. A. Hagberg, D. A. Schult, and P. J. Swart (2008)Exploring network structure, dynamics, and function using networkx. In Proceedings of the 7th Python in Science Conference,  pp.11–15. External Links: [Document](https://dx.doi.org/10.25080/TCWV9851)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.7.6.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   S. M. M. Hasan, M. F. Rabbi, and M. Zibran (2026)The quiet contributions: insights into ai-generated silent pull requests. Note: Mining Challenge track of the 23rd International Conference on Mining Software Repositories (MSR 2026)External Links: 2601.21102, [Link](https://arxiv.org/abs/2601.21102)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   J. He and M. Vechev (2023)Large language models for code: security hardening and adversarial testing. In Proceedings of the 2023 ACM SIGSAC Conference on Computer and Communications Security, CCS ’23, New York, NY, USA,  pp.1865–1879. External Links: ISBN 9798400700507, [Link](https://doi.org/10.1145/3576915.3623175), [Document](https://dx.doi.org/10.1145/3576915.3623175)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   joern.io (2026)Joern: the bug hunter’s workbench External Links: [Link](https://github.com/joernio/joern)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.7.6.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   jscpd contributors (2026)Jscpd Note: Accessed: 2026-03-26 External Links: [Link](https://github.com/kucherenko/jscpd)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.5.4.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   R. Khoury, A. R. Avila, J. Brunelle, and B. M. Camara (2023)How secure is code generated by chatgpt?. In 2023 IEEE International Conference on Systems, Man, and Cybernetics (SMC), Vol. ,  pp.2445–2451. External Links: [Document](https://dx.doi.org/10.1109/SMC53992.2023.10394237)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   H. Li, H. Zhang, and A. E. Hassan (2025)The rise of ai teammates in software engineering (se) 3.0: how autonomous coding agents are reshaping software engineering. External Links: 2507.15003, [Link](https://arxiv.org/abs/2507.15003)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   S. Li, Y. Cheng, J. Chen, J. Xuan, S. He, and W. Shang (2026)Performance analysis of ai-generated code: a case study of copilot, copilot chat, codellama, and deepseek-coder models. Empirical Softw. Engg.31 (3). External Links: ISSN 1382-3256, [Link](https://doi.org/10.1007/s10664-025-10776-1), [Document](https://dx.doi.org/10.1007/s10664-025-10776-1)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p2.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   J. Lin and D. Mohaisen (2025)From large to mammoth: A comparative evaluation of large language models in vulnerability detection. In 32nd Annual Network and Distributed System Security Symposium, NDSS 2025, San Diego, California, USA, February 24-28, 2025, External Links: [Link](https://www.ndss-symposium.org/ndss-paper/from-large-to-mammoth-a-comparative-evaluation-of-large-language-models-in-vulnerability-detection/)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   H. B. Mann and D. R. Whitney (1947)On a Test of Whether one of Two Random Variables is Stochastically Larger than the Other. The Annals of Mathematical Statistics 18 (1),  pp.50 – 60. External Links: [Document](https://dx.doi.org/10.1214/aoms/1177730491), [Link](https://doi.org/10.1214/aoms/1177730491)Cited by: [§3.3](https://arxiv.org/html/2603.27130v2#S3.SS3.p6.1 "3.3. Study Commit-Level Patterns ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   Q. McNemar (1947)Note on the sampling error of the difference between correlated proportions or percentages. Psychometrika 12 (2),  pp.153–157. External Links: [Document](https://dx.doi.org/10.1007/BF02295996)Cited by: [§3.3](https://arxiv.org/html/2603.27130v2#S3.SS3.p6.1 "3.3. Study Commit-Level Patterns ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   A. Mohsin, H. Janicke, A. Wood, I. H. Sarker, L. Maglaras, and N. Janjua (2024)Can we trust large language models generated code? a framework for in-context learning, security patterns, and code evaluations across diverse llms. External Links: 2406.12513, [Link](https://arxiv.org/abs/2406.12513)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   A. S. Molison, M. Moraes, G. Melo, F. Santos, and W. K. G. Assunção (2025)Is llm-generated code more maintainable & reliable than human-written code?. In 2025 ACM/IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM), Vol. ,  pp.151–162. External Links: [Document](https://dx.doi.org/10.1109/ESEM64174.2025.00036)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p2.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   D. Orel, D. Azizov, and P. Nakov (2025)CoDet-m4: detecting machine-generated code in multi-lingual, multi-generator and multi-domain settings. In Findings of the Association for Computational Linguistics: ACL 2025, W. Che, J. Nabende, E. Shutova, and M. T. Pilehvar (Eds.), Vienna, Austria,  pp.10570–10593. External Links: [Link](https://aclanthology.org/2025.findings-acl.550/), [Document](https://dx.doi.org/10.18653/v1/2025.findings-acl.550), ISBN 979-8-89176-256-5 Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p5.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   H. Pearce, B. Ahmad, B. Tan, B. Dolan-Gavitt, and R. Karri (2022)Asleep at the keyboard? assessing the security of github copilot’s code contributions. In 2022 IEEE Symposium on Security and Privacy (SP),  pp.754–768. Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   K. Pearson (1900)X. on the criterion that a given system of deviations from the probable in the case of a correlated system of variables is such that it can be reasonably supposed to have arisen from random sampling. The London, Edinburgh, and Dublin Philosophical Magazine and Journal of Science 50 (302),  pp.157–175. External Links: [Document](https://dx.doi.org/10.1080/14786440009463897), [Link](https://doi.org/10.1080/14786440009463897)Cited by: [§3.3](https://arxiv.org/html/2603.27130v2#S3.SS3.p6.1 "3.3. Study Commit-Level Patterns ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   M. Rahman, S. Khatoonabadi, A. Abdellatif, and E. Shihab (2025)Automatic detection of llm-generated code: a comparative case study of contemporary models across function and class granularities. External Links: 2409.01382, [Link](https://arxiv.org/abs/2409.01382)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p2.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   R. Robbes, T. Matricon, T. Degueule, A. Hora, and S. Zacchiroli (2026)Agentic much? adoption of coding agents on github. External Links: 2601.18341, [Link](https://arxiv.org/abs/2601.18341)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   A. Sajadi, K. Damevski, and P. Chatterjee (2025)How safe are ai-generated patches? a large-scale study on security risks in llm and agentic automated program repair on swe-bench. External Links: 2507.02976, [Link](https://arxiv.org/abs/2507.02976)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   A. Schaad, S. Götz, and D. Binder (2025)You still have to study on the security of llm generated code. In ICT Systems Security and Privacy Protection, L. Nemec Zlatolas, K. Rannenberg, T. Welzer, and J. Garcia-Alfaro (Eds.), Cham,  pp.111–124. External Links: ISBN 978-3-031-92886-4 Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   M. Schreiber and P. Tippe (2025)Security vulnerabilities in ai-generated code: a large-scale analysis of public github repositories. In Information and Communications Security,  pp.153–172. External Links: ISBN 9789819535378, ISSN 1611-3349, [Link](http://dx.doi.org/10.1007/978-981-95-3537-8_9), [Document](https://dx.doi.org/10.1007/978-981-95-3537-8%5F9)Cited by: [§3.1](https://arxiv.org/html/2603.27130v2#S3.SS1.p1.1 "3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), [§3.1](https://arxiv.org/html/2603.27130v2#S3.SS1.p2.1 "3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"), [§3.1](https://arxiv.org/html/2603.27130v2#S3.SS1.p9.1 "3.1. Dataset Collection and Alignment ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   SciTools (2026)Understand Note: Accessed: 2026-03-26 External Links: [Link](https://scitools.com/)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.6.5.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   M. L. Siddiq, J. C. da Silva Santos, S. Devareddy, and A. Muller (2024)SALLM: security assessment of generated code. In Proceedings of the 39th IEEE/ACM International Conference on Automated Software Engineering Workshops, ASEW ’24,  pp.54–65. External Links: [Link](http://dx.doi.org/10.1145/3691621.3694934), [Document](https://dx.doi.org/10.1145/3691621.3694934)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   M. L. Siddiq, X. Zhao, V. C. Lopes, B. Casey, and J. C. S. Santos (2026)Security in the age of ai teammates: an empirical study of agentic pull requests on github. External Links: 2601.00477, [Link](https://arxiv.org/abs/2601.00477)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   C. Spiess, D. Gros, K. S. Pai, M. Pradel, M. R. I. Rabin, A. Alipour, S. Jha, P. Devanbu, and T. Ahmed (2025)Calibration and correctness of language models for code. In Proceedings of the IEEE/ACM 47th International Conference on Software Engineering, ICSE ’25,  pp.540–552. External Links: ISBN 9798331505691, [Link](https://doi.org/10.1109/ICSE55347.2025.00040), [Document](https://dx.doi.org/10.1109/ICSE55347.2025.00040)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p2.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   H. Suh, M. Tafreshipour, J. Li, A. Bhattiprolu, and I. Ahmed (2025)An empirical study on automatically detecting ai-generated source code: how far are we?. In Proceedings of the IEEE/ACM 47th International Conference on Software Engineering, ICSE ’25,  pp.859–871. External Links: ISBN 9798331505691, [Link](https://doi.org/10.1109/ICSE55347.2025.00064), [Document](https://dx.doi.org/10.1109/ICSE55347.2025.00064)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p5.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   tree-sitter contributors (2025)Tree-sitter External Links: [Link](https://github.com/tree-sitter/tree-sitter)Cited by: [Table 1](https://arxiv.org/html/2603.27130v2#S3.T1.4.1.3.2.3 "In 3.2. Study Code-Level Characteristics ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   J. Wang, X. Luo, L. Cao, H. He, H. Huang, J. Xie, A. Jatowt, and Y. Cai (2024)Is your ai-generated code really safe? evaluating large language models on secure code generation with codeseceval. External Links: 2407.02395, [Link](https://arxiv.org/abs/2407.02395)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   F. Wilcoxon (1945)Individual comparisons by ranking methods. Biometrics Bulletin 1 (6),  pp.80–83. External Links: ISSN 00994987, [Link](http://www.jstor.org/stable/3001968)Cited by: [§3.3](https://arxiv.org/html/2603.27130v2#S3.SS3.p6.1 "3.3. Study Commit-Level Patterns ‣ 3. Measurement Pipeline ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   T. Xiao, Y. Fan, F. Calefato, C. Treude, R. G. Kula, H. Hata, and S. Baltes (2026)Self-admitted genai usage in open-source software. External Links: 2507.10422, [Link](https://arxiv.org/abs/2507.10422)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   Y. Xu, S. Huang, M. Geng, Y. Wan, X. Shi, and D. Chen (2026)Code-transformed: the influence of large language models on code. In Findings of the Association for Computational Linguistics: EACL 2026, V. Demberg, K. Inui, and L. Marquez (Eds.), Rabat, Morocco,  pp.5462–5490. External Links: [Link](https://aclanthology.org/2026.findings-eacl.290/), [Document](https://dx.doi.org/10.18653/v1/2026.findings-eacl.290), ISBN 979-8-89176-386-9 Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p2.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   H. Yu, B. Shen, D. Ran, J. Zhang, Q. Zhang, Y. Ma, G. Liang, Y. Li, Q. Wang, and T. Xie (2024) CoderEval: A Benchmark of Pragmatic Code Generation with Generative Pretrained Models . In 2024 IEEE/ACM 46th International Conference on Software Engineering (ICSE), Vol. , Los Alamitos, CA, USA,  pp.428–439. External Links: ISSN , [Document](https://dx.doi.org/10.1145/3597503.3623322), [Link](https://doi.ieeecomputersociety.org/10.1145/3597503.3623322)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p3.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories"). 
*   B. Zhang, P. Liang, Q. Feng, Y. Fu, and Z. Li (2024)Copilot-in-the-loop: fixing code smells in copilot-generated python code using copilot. In Proceedings of the 39th IEEE/ACM International Conference on Automated Software Engineering, ASE ’24, New York, NY, USA,  pp.2230–2234. External Links: ISBN 9798400712487, [Link](https://doi.org/10.1145/3691620.3695290), [Document](https://dx.doi.org/10.1145/3691620.3695290)Cited by: [§2](https://arxiv.org/html/2603.27130v2#S2.p4.1 "2. Related Works ‣ A Large-Scale Empirical Study of AI-Generated Code in Real-World Repositories").