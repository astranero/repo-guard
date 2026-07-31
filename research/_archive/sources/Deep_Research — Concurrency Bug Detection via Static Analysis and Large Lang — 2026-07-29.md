---
title: "Concurrency Bug Detection via Static Analysis and Large Language Models"
type: source
created: "2026-07-29T15:16:05.039206"
source: "https://www.mdpi.com/1999-5903/17/12/578"
word_count: 12834
tags: [research-source, web]
anchor_id: "dd2439deb"
---
## 1. Introduction

Driven by the rapid evolution of multi-core processors and distributed systems, concurrent programming has become ubiquitous in modern software development. Developers employ synchronization mechanisms, such as threads, locks, and condition variables to achieve task parallelism. However, the inherent non-determinism in thread scheduling renders software prone to various concurrency bugs, including data races, deadlocks, and atomicity violations[[1](https://www.mdpi.com/1999-5903/17/12/578#B1-futureinternet-17-00578)], which pose serious threats to the stability and security of software systems.

Traditional methods for detecting concurrency bugs are primarily divided into static analysis and dynamic analysis. Dynamic analysis is inherently limited by task execution path coverage. Static analysis, which identifies potential issues without program execution, offers broad coverage but remains challenged by three key issues. First, comprehensive analysis must rely heavily on expert-driven, manually designed rules and complex intermediate representations, limiting their extensibility to multi-language or multi-platform scenarios. Second, the practical applicability of static analysis is constrained by the strict dependency on code compilability and limited customizability. Third, static analysis is further hampered by a high false-positive rate resulting from overly conservative judgments.

Recently, Large Language Models (LLMs) have achieved impressive performance in code tasks, including bug detection[[2](https://www.mdpi.com/1999-5903/17/12/578#B2-futureinternet-17-00578)], code generation[[3](https://www.mdpi.com/1999-5903/17/12/578#B3-futureinternet-17-00578)], code completion[[4](https://www.mdpi.com/1999-5903/17/12/578#B4-futureinternet-17-00578)] and code translation[[5](https://www.mdpi.com/1999-5903/17/12/578#B5-futureinternet-17-00578)]. However, LLM-based concurrency bug detection still faces a semantic gap that hinders high-precision results. LLMs struggle with precise localization because models often treat concurrent programs as plain text, failing to capture essential concurrency semantics (synchronization structures and inter-thread timing). Such a semantic deficiency makes LLMs highly susceptible to hallucination. Consequently, the existing literature reveals a critical research gap centered on the inherent limitations of current methodologies. Traditional static analysis offers structural rigor but is hampered by its reliance on manual rules and strict code compilability, while Large Language Models, despite their semantic flexibility, lack the necessary structural awareness and formal verification required for reliable concurrent program analysis. The core unmet challenge is the robust synthesis of these two approaches to achieve both scalability and verifiable efficacy in the detection of complex concurrency bugs.

To overcome the aforementioned challenges, this paper introduces ConSynergy, a novel collaborative framework that synergistically integrates the precision of static analysis with the reasoning capabilities of LLMs. ConSynergy systematically addresses the semantic gap and reliability concerns through a four-stage pipeline: (1) shared resource identification, (2) concurrency-aware program slicing, (3) cross-thread data flow analysis, and (4) Satisfiability Modulo Theories (SMT)-based formal verification.

The detailed workflow begins with concurrency-aware program slicing (Phases 1 & 2). This technique first identifies key concurrency semantic anchors, such as thread creation points and synchronization primitives (e.g., locks, mutexes), using a few-shot prompting method. ConSynergy then compresses lengthy code sequences into minimal, interactive core fragments. These fragments precisely retain the complete concurrency semantics necessary for analysis, effectively alleviating semantic sparsity and focusing the LLM’s attention. Following the slicing, concurrency-aware data flow analysis (Phase 3) is introduced to explicitly model inter-thread interactions. To constrain the LLM’s reasoning and enhance its modeling capabilities, Chain-of-Thought (CoT) prompting is employed. The prompting strategy guides the LLM to meticulously extract concurrent data streams and trace state changes across different threads. Finally, this analysis is complemented by an SMT solver (Phase 4), which formally verifies the sensitive paths and constraints identified during the data flow analysis. The multi-stage verification mechanism acts as a critical filter, formally validating the LLM’s findings to significantly mitigate its hallucination problem and reduce false positives.

To summarize, the core contributions of this paper are threefold:

*   A novel LLM-based iterative repair mechanism is introduced, eliminating the dependency on code compilability and thereby enabling effective analysis of incomplete programs during the software development lifecycle.

*   The framework incorporates an LLM-based strategy for automated concurrency defect rule generation, addressing the limitation of manual expert involvement and significantly enhancing the method’s universality and transferability across different synchronization models.

*   A comprehensive task decomposition and multi-stage verification framework (slicing, annotation, SMT verification) is developed, transforming the exponential path-search problem inherent in traditional static analysis into an efficient constraint-solving problem. This approach significantly reduces computational complexity while maintaining accuracy.

This paper presents a rigorous evaluation of ConSynergy on three representative datasets: DataRaceBench[[6](https://www.mdpi.com/1999-5903/17/12/578#B6-futureinternet-17-00578)], the concurrency subset of Juliet[[7](https://www.mdpi.com/1999-5903/17/12/578#B7-futureinternet-17-00578)], and DeepRace[[8](https://www.mdpi.com/1999-5903/17/12/578#B8-futureinternet-17-00578)]. The experimental results underscore the efficacy of our approach in modeling concurrency semantics and its capability for cross-thread context awareness, achieving substantial improvements over state-of-the-art (SOTA) tools. Furthermore, experiments on real-world open-source concurrency bugs confirm its practical utility and cross-language applicability.

The remainder of this paper is organized as follows. Following [Section 1](https://www.mdpi.com/1999-5903/17/12/578#sec1-futureinternet-17-00578), [Section 2](https://www.mdpi.com/1999-5903/17/12/578#sec2-futureinternet-17-00578) surveys the background literature and establishes the research context. [Section 3](https://www.mdpi.com/1999-5903/17/12/578#sec3-futureinternet-17-00578) then details the architecture and mechanisms of the ConSynergy framework. [Section 4](https://www.mdpi.com/1999-5903/17/12/578#sec4-futureinternet-17-00578) presents the setup, results, and comprehensive analysis. [Section 5](https://www.mdpi.com/1999-5903/17/12/578#sec5-futureinternet-17-00578) explores the implications and limitations of our findings, and finally, [Section 6](https://www.mdpi.com/1999-5903/17/12/578#sec6-futureinternet-17-00578) summarizes the key contributions and outlines directions for future work.

## 2. Related Work

Detecting bugs in concurrent programs remains a critical and complex area within program analysis. Researchers have continually proposed diverse methodologies aimed at improving the discovery of concurrency bugs across various dimensions.

### 2.1. Static Analysis and Dynamic Analysis for Concurrency Bug Detection

Static and dynamic analysis represent the traditional dichotomy for concurrency bug detection. Static analysis methods, such as RacerX[[9](https://www.mdpi.com/1999-5903/17/12/578#B9-futureinternet-17-00578)], identify bugs such as data races and deadlocks by constructing program representations (e.g., Control Flow Graphs (CFG) and lock set analysis) without program execution. More rigorous approaches employ formal methods, primarily model checking, for the verification of concurrent programs[[10](https://www.mdpi.com/1999-5903/17/12/578#B10-futureinternet-17-00578),[11](https://www.mdpi.com/1999-5903/17/12/578#B11-futureinternet-17-00578),[12](https://www.mdpi.com/1999-5903/17/12/578#B12-futureinternet-17-00578),[13](https://www.mdpi.com/1999-5903/17/12/578#B13-futureinternet-17-00578)]. While these static analysis techniques offer superior path coverage, they suffer from a high false-positive rate and the state-space explosion problem due to the inherent complexity of concurrency semantics.

In contrast, dynamic analysis observes and analyzes actual execution paths using techniques such as runtime instrumentation and trace recording. Tools such as ThreadSanitizer[[14](https://www.mdpi.com/1999-5903/17/12/578#B14-futureinternet-17-00578)] and Helgrind[[15](https://www.mdpi.com/1999-5903/17/12/578#B15-futureinternet-17-00578)] accurately locate bugs exposed during operation, resulting in a low false-alarm rate. However, dynamic analysis is inherently limited by task execution path coverage, making it difficult to fully uncover deep-seated concurrency bugs. To address this path coverage insufficiency, recent work has explored advanced techniques. For instance, Zhao et al.[[16](https://www.mdpi.com/1999-5903/17/12/578#B16-futureinternet-17-00578)] proposed a concurrency fuzzing framework (TSAFL) that effectively improves the exploration of thread interleaved spaces through combined inter-thread coverage measurement, periodic scheduling, and multi-objective optimization. Furthermore, machine learning methods have been integrated into dynamic analysis. Suvam Mukherjee et al.[[17](https://www.mdpi.com/1999-5903/17/12/578#B17-futureinternet-17-00578)] introduced a Q-Learning (QL) framework, a learning-based controlled concurrent testing method that adaptively explores scheduling paths through policy learning. These learning-based approaches demonstrate greater potential than fixed heuristics for managing complex concurrent behaviors and improving analysis efficiency. While traditional dynamic analysis relies on execution, its efficiency is often enhanced by optimization techniques. Specifically, a systematic review on nature-inspired metaheuristic methods[[18](https://www.mdpi.com/1999-5903/17/12/578#B18-futureinternet-17-00578)] shows their widespread use in optimizing dynamic analysis workflows, particularly for tasks such as efficient test case generation, test set prioritization, and improving structural coverage.

### 2.2. Deep Learning-Based Bug Detection

General deep learning (DL) methods have made significant advances in security bug detection. Researchers represent source code as token sequences, Abstract Syntax Tree (AST) paths, or program graphs, enabling pattern learning via Convolutional Neural Networks (CNN), Graph Neural Networks (GNN), and attention mechanisms. Tools such as SySeVR[[19](https://www.mdpi.com/1999-5903/17/12/578#B19-futureinternet-17-00578)], Devign[[20](https://www.mdpi.com/1999-5903/17/12/578#B20-futureinternet-17-00578)], and LineVul[[21](https://www.mdpi.com/1999-5903/17/12/578#B21-futureinternet-17-00578)] show strong performance in common security tasks (e.g., buffer overflows). However, these data-driven approaches typically rely heavily on large-scale, high-quality labeled data and focus primarily on frequent memory bugs. They provide limited support for concurrency bugs, which are both sparse and involve complex semantic dependencies, and often lack interpretability with respect to their root causes.

Efforts to apply DL specifically to concurrency problems, such as data race detection, remain scarce. Zhang Yang et al.[[22](https://www.mdpi.com/1999-5903/17/12/578#B22-futureinternet-17-00578)] combined a CNN-LSTM network with training samples generated by static analysis tools, but this approach inherits a prohibitive overhead due to its dependency on manually annotated static analysis data. Similarly, DeepRace[[8](https://www.mdpi.com/1999-5903/17/12/578#B8-futureinternet-17-00578)], proposed by Tehrani Jamsaz et al., utilizes a CNN to directly model source code. However, its simple structure lacks the capacity to model inter-thread interaction semantics, which results in insufficient interpretability. Overall, existing DL-based methods for concurrency bug detection are constrained by reliance on specific sample construction, limited semantic modeling capability, and poor scalability.

To enhance the semantic modeling of concurrent program, researchers have integrated program analysis techniques. VulDeePecker[[23](https://www.mdpi.com/1999-5903/17/12/578#B23-futureinternet-17-00578)] and SySeVR[[19](https://www.mdpi.com/1999-5903/17/12/578#B19-futureinternet-17-00578)] used static program slicing to extract bug-related feature fragments for neural network classification. While these methods improve semantic focus, they still rely on explicit syntactic patterns and consequently limit generalization. More recently, NS-Slicer[[24](https://www.mdpi.com/1999-5903/17/12/578#B24-futureinternet-17-00578)] combined static program slicing with a pre-trained language model to perform semantic slicing on incomplete code, improving defect localization. Furthermore, DeepDFA[[25](https://www.mdpi.com/1999-5903/17/12/578#B25-futureinternet-17-00578)] demonstrated the benefit of integrating traditional data flow analysis with LLMs to simulate data flow computation via subtask decomposition. This trend confirms that using program slicing and data flow analysis to structure semantic input is an effective strategy for enhancing bug detection performance and interpretability. Beyond mere feature extraction, the integration of optimization algorithms is a critical development in deep learning-based defect prediction. For instance, a two-tier deep and machine learning approach optimized by the Adaptive Multi-Population Firefly Algorithm (AMPFA)[[26](https://www.mdpi.com/1999-5903/17/12/578#B26-futureinternet-17-00578)] demonstrates how metaheuristic techniques can intelligently tune model parameters, achieving significant improvements in prediction accuracy. This trend underscores the importance of algorithmic rigor in enhancing the performance of semantic learning models.

### 2.3. LLM-Based Bug Detection

Bug detection based on LLMs, including models such as CodeBERT[[27](https://www.mdpi.com/1999-5903/17/12/578#B27-futureinternet-17-00578)], CodeLlama[[28](https://www.mdpi.com/1999-5903/17/12/578#B28-futureinternet-17-00578)], and GPT[[29](https://www.mdpi.com/1999-5903/17/12/578#B29-futureinternet-17-00578)], has garnered significant attention. LLMs leverage pre-trained code data to synthesize and reason about code syntax and semantics, thus demonstrating strong performance in complex tasks. Research has applied them to detection and repair, such as VulBERTa[[30](https://www.mdpi.com/1999-5903/17/12/578#B30-futureinternet-17-00578)], which builds classifiers based on learned code representations, and studies incorporating CoT prompting to significantly enhance bug identification in real-world scenarios[[31](https://www.mdpi.com/1999-5903/17/12/578#B31-futureinternet-17-00578)].

However, LLMs exhibit critical deficiencies when handling complex program structures. Due to their inherent blindness to the underlying control flow, LLMs perform poorly in scenarios involving cross-function calls and multi-threaded interaction. This weakness is particularly pronounced in concurrent programming, where accurately grasping synchronization mechanisms and data dependency relationships remains challenging. For instance, the LLM-based data race detection method proposed by Chen et al.[[32](https://www.mdpi.com/1999-5903/17/12/578#B32-futureinternet-17-00578)], while validating feasibility, proves inferior to specialized static analysis tools in fine-grained variable tracking and defect localization.

To mitigate the aforementioned shortcomings, recent research has focused on integrating static analysis and LLMs by leveraging structured semantic information such as program slicing, dependency paths, and symbolic execution trajectories to augment the contextual input provided to LLMs. The primary aim of this strategy is to improve the models’ perception of program behavior and reasoning accuracy. While methods utilizing program slicing or control flow pruning reduce contextual redundancy, and others convert data flow paths into natural language to guide interpretable reasoning, the field remains in an exploratory phase regarding robust multi-threaded semantic modeling and the explanation of causal chains for concurrency bugs.

Current research combining static analysis and LLMs is primarily categorized into two directions:

*   LLM Assisting Static Analysis (SA-Augmentation): Here, the LLM is used to enhance the accuracy and practicality of traditional tools, often by filtering false positives or automating manual steps. Examples include Li et al.[[33](https://www.mdpi.com/1999-5903/17/12/578#B33-futureinternet-17-00578)], who use LLM to interactively filter false positives, and Wang et al.[[34](https://www.mdpi.com/1999-5903/17/12/578#B34-futureinternet-17-00578)], who achieve a compilation-free, customizable analysis process. ABSINT-AI[[35](https://www.mdpi.com/1999-5903/17/12/578#B35-futureinternet-17-00578)] further demonstrated reduced false positives through abstract interpretation enhanced by LLMs.

*   Static Analysis Assisting LLM (LLM-Augmentation): This approach uses structural information (e.g., rules or path details) extracted by static analysis to improve the LLM’s understanding and reasoning. DeepVulGuard[[36](https://www.mdpi.com/1999-5903/17/12/578#B36-futureinternet-17-00578)] serves as a key example. It leverages path information from static analysis within an Integrated Development Environment (IDE) environment to assist LLMs. Specifically, it aids in bug localization and the generation of remediation suggestions, showcasing the practical value of this collaboration.

ConSynergy distinguishes itself by adopting the LLM-Augmentation paradigm, but critically extends the approach by providing a concurrency-specific task decomposition strategy that integrates program slicing, CoT reasoning, and formal SMT verification, explicitly targeting the unique challenges of concurrency semantics that prior methods have failed to address systematically.

## 3. Methodology

This paper proposes ConSynergy, a novel concurrency bug detection framework that synergistically integrates static analysis with LLM reasoning capabilities. The framework systematically addresses the semantic complexity and non-determinism inherent in concurrent code through a meticulously structured four-stage pipeline, designed to guide LLM comprehension and ensure verification rigor. The complete architecture is illustrated in [Figure 1](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f001).

**Figure 1.** The workflow of ConSynergy.

(1)
Source and Sink Identification:

This foundational step defines the analytical boundaries for the downstream data flow analysis. This paper formally establishes shared resource accesses as the Source of potential data flows and non-atomic operations (which may lead to data races or deadlocks) as the Sink.

(2)
Concurrency-Aware Program Slicing: This paper introduces an iterative slicing technique that leverages traditional static analysis coupled with LLM-driven refinement for enhanced precision. The technique constructs minimal program slices that filter out irrelevant contextual noise while preserving complete concurrency semantic integrity, ensuring the LLM focuses only on critical code segments.

(3)
Concurrency Data Flow Analysis: This paper proposes an LLM-based, concurrency-aware approach to explicitly model inter-thread interactions. Within a defined concurrency context, prompts are systematically constructed to guide the LLM, utilizing Chain-of-Thought (CoT) reasoning, to accurately generate inter-thread data flow sets and suspicious paths.

(4)
SMT-based Formal Verification: To guarantee the reliability of detection, this phase employs a collaborative verification framework integrating the LLM with formal methods. The suspicious paths identified during data flow analysis are automatically converted into SMT constraint expressions within Python scripts. The constraints are then efficiently solved using the Z3 SMT solver to formally determine the existence of a concurrency bug in the source code.

### 3.1. Source and Sink Identification

Accurately identifying shared variables, synchronization primitives, and thread entry points constitutes a prerequisite for both data flow analysis and effective concurrency bug detection. We formally define this essential task as Source and Sink Identification, which establishes the analytical boundaries for the subsequent stages. Listing 1 presents a simplified example illustrating the identification of a shared resource (Source) and its access point (Sink).

**Listing 1.** Example of shared resource identification.
![Image 1: Futureinternet 17 00578 i001](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-i001.png)

While the LLMDFA[[37](https://www.mdpi.com/1999-5903/17/12/578#B37-futureinternet-17-00578)] framework focused on sequential data flow analysis, ConSynergy extends this extraction logic to a concurrent context. Our extractor is specifically configured via few-shot prompting to recognize and categorize the following critical concurrency elements:

*   Access to Shared Variables (the Source): Identifying potential shared memory locations by analyzing variable read and write operations across different thread contexts.

*   Non-Atomic Operations (the Sink): Identifying critical sections where non-atomic modifications to shared resources can cause data races or deadlocks.

*   Synchronization Primitives: Recognizing common operations such as explicit lock/unlock statements and inter-thread coordination mechanisms (e.g.,

wait()
/

notify()
). 
*   Thread Creation Points: Extracting code structures (e.g.,

new Thread()
and

Thread.start()
) that define thread creation and entry functions. 

To enhance the LLM’s generalization capability and mitigate initial false positives, this study utilizes a few-shot prompting template that includes example programs with corresponding AST information. This study clearly labels the Source (shared data trigger) and the Sink (concurrent access point) derived directly from the AST nodes.

The process of refining the LLM-based extractor, $\alpha_{e x t r a c t}$, employs an iterative self-correction loop to achieve high precision and recall. This iterative refinement procedure is detailed as follows:

(a)

Initial Extraction: Given a concurrent program P and a context descriptor D, the process begins by generating an initial extractor, $\alpha_{e x t r a c t}^{\left(0\right)}$. This extractor leverages example specification assembly code $\mathcal{E}_{s p e c}$ (provided in the prompt) to identify concurrent interaction points from P:

$$
\alpha_{e x t r a c t}^{\left(0\right)} sim p \left(\alpha \left|\right. P , D ,\mathcal{E}_{s p e c}\right)
$$

(1)

where $\alpha$ represents the extracted concurrent interaction points, and $p \left(\alpha \left|\right. P , D ,\mathcal{E}_{s p e c}\right)$ represents the conditional probability distribution of extracting the interaction points given the program, context, and specification examples.

(b)

Iterative Refinement: The extraction algorithm is progressively refined over t iterations. In each subsequent iteration i, the extractor leverages its own output from the preceding round, $O^{\left(i-1\right)}$, as an implicit feedback mechanism to enhance extraction accuracy:

$$
\alpha_{e x t r a c t}^{\left(i\right)} = p \left(\alpha \left|\right. P , D ,\mathcal{E}_{s p e c},O^{\left(i-1\right)}\right) , 1 \leq i \leq t
$$

(2)

This self-correction loop guides the LLM to focus and correct its initial semantic recognition mistakes.

(c)

Verification and Convergence: The framework continuously validates the extraction results against the expected specification $\mathcal{E}_{s p e c}$ to assess the accuracy of the identified points:

$$
V \left(\alpha_{e x t r a c t}^{\left(i\right)},\mathcal{E}_{s p e c}\right) = \delta^{\left(i\right)} , 0 \leq i \leq t
$$

(3)

A convergence check $\delta^{\left(i\right)}$ is used to determine if the iteration i has reached the convergence state t. A value of $\delta^{\left(t\right)} = 1$ signifies that the extractor has achieved the desired precision and recall in identifying concurrent interaction points.

(d)

Final Extractor Generation: After convergence is achieved, the final extractor, $\alpha_{e x t r a c t}^{\left(t\right)}$, is used to precisely identify all concurrent interaction points $T_{i n t e r a c t i o n}$ from the concurrent program slice S:

$$
T_{i n t e r a c t i o n} = \alpha_{e x t r a c t}^{\left(t\right)} \left(S\right)
$$

(4)

The set $T_{i n t e r a c t i o n}$ provides the foundational structure—comprising shared variable access, synchronization primitives, and thread context—necessary for the downstream data flow analysis and concurrency modeling. Furthermore, an example of the few-shot prompt used to initialize this extractor is shown in [Figure A1](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f0A1).

### 3.2. Concurrency Program Slicing

To address the issue of semantic sparsity via contextual redundancy reduction, this study proposes a Concurrency-Aware Program Slicing Algorithm (Algorithm 1). The technique identifies and extracts a minimal set of statements semantically critical to concurrent behavior, thereby preserving program structural integrity while reducing contextual noise for LLM processing. A statement is classified as concurrency-critical if it satisfies any of the following criteria:

*   It invokes concurrency-related APIs (e.g., thread creation, mutex operations, condition variables, or atomic operations).

*   It declares or references variables with concurrency semantics (e.g.,

pthread_mutex_t
,

std::atomic
). 
*   It exhibits control or data dependencies (including inter-thread dependencies) with other concurrency-critical statements.

The primary goal of the algorithm is to construct a slice set $P_{final}$ that captures the complete concurrency and dependency constraints for downstream data flow analysis and LLM inference. The algorithm utilizes Clang’s AST interface for the initial extraction of function calls, variable declarations, and concurrency-related control structures. Crucially, it incorporates an iterative LLM-based repair mechanism to handle uncompilable code, a major limitation of traditional static slicers.

To achieve robust slicing and mitigate compilation errors in concurrent programs, this study employs an LLM-based iterative repair mechanism (Lines 16 in Algorithm 1). This mechanism acts as a compiler front-end, integrating semantic analysis of the concurrency slice with error repair strategies. The process guides the LLM to autonomously correct syntax and structure errors based on the compiler’s error message, E, ensuring that the core concurrency logic is preserved. This iterative correction process is formally described by:

$$
C^{\left(i\right)} = L L M_{\theta} \left(C^{\left(i-1\right)},E^{\left(i-1\right)},S_{s p e c}\right) , 1 \leq i \leq t
$$

(5)

where $C^{\left(i\right)}$ represents the corrected code after the i-th iteration, $E^{\left(i-1\right)}$ is the compilation error message from the previous iteration, and $S_{s p e c}$ denotes the concurrency-specific semantic constraints provided as part of the prompt to guide the LLM in generating accurate corrections. The prompt template used in this stage to elicit the repair behavior is shown in [Figure A2](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f0A2).

**Algorithm 1.**LLM-based Concurrency Program Slicing Algorithm
**Require:**
Source code $P_{s r c}$, maximum iterations $t_{max}$

**Ensure:**
Sliced program $P_{final}$

1:
Initialize concurrency element set $C \leftarrow \left{\right. types , functions , variables \left.\right}$

2:
Current slice $S \leftarrow \emptyset$

3:
Iteration counter $t \leftarrow 0$

4:
**while**$t < t_{max}$**do**

5:
Try to parse $P_{s r c}$ to obtain AST

6:
**if**parsing successful**then**

7:
**for** each node n in AST **do**

8:
**if**n is a concurrency type declaration or concurrency function call **then**

9:
$S \leftarrow S \cup \left{\right. n \left.\right}$

10:
**else if**n uses concurrency variables **then**

11:
$S \leftarrow S \cup \left{\right. n \left.\right}$

12:
**end if**

13:
**end for**

14:
**break** {Exit loop after successful parsing}

15:
**else**

16:
Use LLM to fix $P_{s r c}$ based on error message E

17:
$t \leftarrow t + 1$

18:
**end if**

19:
**end while**

20:
Extract control structure boundaries $B \leftarrow getBoundaryNodes \left(\right. S \left.\right)$

21:
$P_{final} \leftarrow generateFinalSlice \left(\right. S \cup B \left.\right)$

22:23:
**return**$P_{final}$

### 3.3. Concurrency-Aware Data Flow Analysis

Traditional data flow analysis is fundamentally limited in concurrent programming. While intra-procedural analysis tracks data flow within a single thread, and inter-procedural analysis extends the analysis across procedure calls, neither can accurately model the non-deterministic data interactions and state propagation across threads. This limitation stems from the intrinsic difficulty of reasoning about the uncertain control flow introduced by concurrency primitives and thread scheduling.

To overcome this limitation, an LLM-based, thread-aware data flow modeling method is proposed, which explicitly incorporates thread context to support precise concurrency bug detection. Inter-thread data flow ($D F_{inter}$) is formally defined as the propagation of a shared variable x defined at program location $ℓ_{i}$ within thread $t_{i}$ to a usage location $ℓ_{j}$ in a different thread $t_{j}$. This is formalized as $x @ \left(\right. ℓ_{i} , t_{i} \left.\right) \rightarrow x @ \left(\right. ℓ_{j} , t_{j} \left.\right)$, where $t_{i} \neq t_{j}$. The complete set of inter-thread data flows in a program is represented by:

$$
D F_{inter} = \left(\right. x , ℓ_{i} , t_{i} \left.\right) \rightarrow \left(\right. x , ℓ_{j} , t_{j} \left.\right) \mid t_{i} \neq t_{j}
$$

(6)

This study employs the LLM with CoT prompting to model the conditional probability of the existence of an inter-thread data flow. This approach leverages the LLM’s reasoning capabilities to simulate thread interleaving and data propagation, outputting a reasoning result r:

$$
r sim p_{\theta} \left(\cdot \left|\right.D_{2},E^{inter},x@\left(ℓ_{i},t_{i}\right),x@\left(ℓ_{j},t_{j}\right),P\right)
$$

(7)

where $D_{2}$ is the specific context descriptor guiding the cross-thread data flow analysis, $E^{inter}$ provides few-shot examples illustrating valid and invalid data flow paths, and P is the concurrent program slice being analyzed. The output r is the structured reasoning result that determines the existence of a data flow path between the specified access points. The prompt template used to elicit CoT reasoning in this phase is shown in [Figure A3](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f0A3).

To support bug detection involving complex array accesses (a frequent source of data races), this study extends our thread-aware data flow model by incorporating symbolic index representation. This enables the downstream SMT verification phase to check for index overlap. A write operation by thread $t_{i}$ to the array a at program location $ℓ_{i}$, where $w_{i}$ is the symbolic index expression, is modeled as a write event $e_{i}^{w r i t e}$:

$$
e_{i}^{w r i t e} = a \left[w_{i}\right] @ \left(ℓ_{i},t_{i}\right)
$$

(8)

Similarly, a read operation by thread $t_{j}$ at $ℓ_{j}$ with symbolic index $r_{j}$ is modeled as a read event $e_{j}^{r e a d}$:

$$
e_{j}^{r e a d} = a \left[r_{j}\right] @ \left(ℓ_{j},t_{j}\right)
$$

(9)

Given the set of all threads T, the array data flow set, $D F_{array}$, captures potential inter-thread read-write or write-write dependencies:

$$
D F_{array} = a \left[\right. w_{i} \left]\right. @ \left(\right. ℓ_{i} , t_{i} \left.\right) \rightarrow a \left[\right. r_{j} \left]\right. @ \left(\right. ℓ_{j} , t_{j} \left.\right) \mid t_{i} , t_{j} \in T , i \neq j
$$

(10)

This set identifies pairs of accesses to the array a across different threads. The crucial distinction here is that $w_{i}$ and $r_{j}$ are retained as symbolic expressions, which subsequently serve as constraints for the formal verification step (Phase 4).

As illustrated in Listing 2 (adapted from [[38](https://www.mdpi.com/1999-5903/17/12/578#B38-futureinternet-17-00578)]), multiple threads concurrently access the global array

array
. In the function

thread_func
, a thread $t_{i}$ writes to index $w_{i} = i mod 6 + 6 i$ and reads from index $r_{i} = 2 i$. Since i is determined by the thread argument, i can range from 0 to 9 across the threads. Due to the absence of synchronization, a potential data race exists when the index written by one thread ($w_{i}$) overlaps with the index read or written by another thread ($r_{j}$ or $w_{j}$). For instance, a data race occurs if $w_{2} = 14$ (from $i = 2$) and $r_{7} = 14$ (from $i = 7$) are accessed simultaneously. This example demonstrates the necessity of retaining symbolic indices for formal constraint solving in the final verification phase.

**Listing 2.** Example of potential data race involving array element access.
![Image 2: Futureinternet 17 00578 i002](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-i002.png)

### 3.4. SMT-Based Formal Verification

Following the construction of thread-aware data flow models, a set of inter-thread data flows is obtained, each potentially corresponding to a feasible concurrent execution path. However, the mere existence of such data flows is insufficient to confirm the presence of concurrency bugs. A true bug arises only when these paths are both feasible under the program’s scheduling and synchronization constraints and violate expected semantic guarantees, such as through data races or unsynchronized shared access.

This study introduces an SMT solver to formally verify the path feasibility and, critically, to control the LLM’s hallucination rate by converting the soft probabilistic predictions into a hard, decidable verification problem. Given a inter-thread data flow path $x @ \left(\right. ℓ_{1} , t_{1} \left.\right) \rightarrow x @ \left(\right. ℓ_{2} , t_{2} \left.\right)$, the SMT verification determines whether an inter-thread schedule exists that allows the definition of x at $ℓ_{1}$ in $t_{1}$ to propagate to $ℓ_{2}$ in $t_{2}$ for reading or use, without being overwritten or masked by another access. Studies [[39](https://www.mdpi.com/1999-5903/17/12/578#B39-futureinternet-17-00578),[40](https://www.mdpi.com/1999-5903/17/12/578#B40-futureinternet-17-00578)] have demonstrated the capability of LLMs to automatically generate high-quality SMT formulas. This capability is leveraged to systematically construct complex constraints and uncover deep logical errors.

The following three primary types of SMT constraints are constructed:

*   Happens-Before ($\mathbf{\mathit{HB}}$) Constraints: Logical timing variables are introduced for program events. For a write event $e_{1} = write \left(\right. x \left.\right) @ \left(\right. ℓ_{1} , t_{1} \left.\right)$ and a read event $e_{2} = read \left(\right. x \left.\right) @ \left(\right. ℓ_{2} , t_{2} \left.\right)$, variables $T \left(\right. e_{1} \left.\right)$ and $T \left(\right. e_{2} \left.\right)$ are defined as elements of $\mathbb{N}$, representing their execution order. The data flow constraint requires temporal ordering: $T \left(\right. e_{1} \left.\right) < T \left(\right. e_{2} \left.\right)$. Crucially, if the two events are deemed concurrent (a potential data race), the constraints must satisfy: $\neg H B \left(e_{1},e_{2}\right) \land \neg H B \left(e_{2},e_{1}\right)$, meaning neither event precedes the other in the partial order.

*   Synchronization Constraints: If explicit synchronization primitives (such as locks, unlocks, or barriers) are present, corresponding constraints are established to model mutual exclusion and ordering. For example, if a critical section is protected by lock L, any event attempting to acquire L in thread $t_{2}$ must be temporally sequenced after the release of L in thread $t_{1}$, ensuring $T \left(\right. unlock_{t_{1}} \left.\right) < T \left(\right. lock_{t_{2}} \left.\right)$.

*   Data Race Condition Modeling: A data race is modeled as a logical predicate requiring unsequenced, unsynchronized accesses to the same memory location where at least one access is a write. For array accesses, this involves checking for index overlap across distinct threads. Let $w_{i} , w_{j}$ be write indices and $r_{i} , r_{j}$ be read indices for threads $t_{i}$ and $t_{j}$. The array conflict conditions are formalized as:

    *   Write-Write conflict: $\left(w_{i}=w_{j}\right) \land \left(t_{i}\neqt_{j}\right)$

    *   Write-Read conflict: $\left(w_{i}=r_{j}\right) \land \left(t_{i}\neqt_{j}\right)$

    *   Read-Write conflict: $\left(r_{i}=w_{j}\right) \land \left(t_{i}\neqt_{j}\right)$

If any of these index conflicts are satisfied, and the Happens-Before relation is absent (i.e., $\neg H B \left(\right. e_{i} , e_{j} \left.\right) \land \neg H B \left(\right. e_{j} , e_{i} \left.\right)$), a data race exists.

For the specific array access example generated by the data flow analysis in Phase 3 (Listing 2), the scheduling order and array index conditions are encoded as an SMT satisfiability problem. The verification process involves two key SMT constraints: (1) $\left(w_{i}=w_{j}\right) \lor \left(w_{i}=r_{j}\right) \lor \left(r_{i}=w_{j}\right)$, and (2) Thread nondeterministic scheduling constraint: $\neg H B \left(e_{i},e_{j}\right) \land \neg H B \left(e_{j},e_{i}\right)$. Listing 3 presents the Z3 Python script generated to verify the feasibility of data flow paths.

For a concurrent program that accesses arrays, let the scheduling time for each thread event $e_{k}$ be a variable $T_{k}$. The following SMT constraints are established: (1) Array index conflict constraint:$\left(w_{i}=w_{j}\right) \lor \left(w_{i}=r_{j}\right) \lor \left(r_{i}=w_{j}\right)$. (2) Thread nondeterministic scheduling constraints:$\neg H B \left(e_{i},e_{j}\right) \land \neg H B \left(e_{j},e_{i}\right)$.

**Listing 3.** Z3 solver script for concurrent path feasibility verification.
![Image 3: Futureinternet 17 00578 i003](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-i003.png)

The prompt template guiding the LLM to automatically synthesize the Z3 Python (version 4.15.0.0) script is detailed in [Figure A4](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f0A4). The dual-task structure of the prompt (Synthesis Task and Fixing Task) is designed to maximize the reliability of the generated SMT script by encouraging self-correction and enhancing robustness, thereby mitigating potential LLM hallucinations that could lead to erroneous constraints. If the Z3 script execution fails, the LLM is provided with the error message and tasked with refining the constraint logic.

## 4. Experiments and Results Analysis

### 4.1. Experimental Setup

The ConSynergy framework was evaluated against widely-used concurrency bug benchmarks, including DataRaceBench[[6](https://www.mdpi.com/1999-5903/17/12/578#B6-futureinternet-17-00578)], a subset of concurrent bugs from Juliet[[7](https://www.mdpi.com/1999-5903/17/12/578#B7-futureinternet-17-00578)], and the DeepRace dataset[[8](https://www.mdpi.com/1999-5903/17/12/578#B8-futureinternet-17-00578)]. DataRaceBench provides both C and Fortran language data. The C language subset is used for the experiments, which comprises a total of 204 records. The DeepRace dataset comprises three distinct subsets (pthread, OpenMP Private, and OpenMP Critical), collectively ensuring a balanced ratio of positive and negative samples.

The bug detection task is formally modeled as a binary classification task. Performance quantification relies on standard metrics derived from ground truth annotations [[41](https://www.mdpi.com/1999-5903/17/12/578#B41-futureinternet-17-00578)]: True Positives (TP), False Positives (FP), True Negatives (TN), and False Negatives (FN). Overall performance is evaluated using Accuracy (Acc), Precision (P), Recall (R), and the F 1 score (F 1).

The experimental environment utilized a server running Anolis OS 8.6, configured with dual Intel® Xeon® Max 9468 CPUs (96 logical cores), 512 GB of RAM, and a single NVIDIA A800 80 GB GPU. The experiments are structured to investigate the following research questions (RQs):

*   RQ1: Evaluation of LLM Variability: Assessing the detection performance of ConSynergy across different foundational LLMs on the target datasets.

*   RQ2: Comparison with SOTA Baselines: Comparative analysis of ConSynergy’s effectiveness against contemporary static and dynamic concurrency bug detection tools.

*   RQ3: Ablation Study: Investigating the contribution of the three core architectural components: (a) Concurrency-Aware Program Slicing, (b) Chain-of-Thought (CoT) Data Flow Modeling, and (c) SMT-based Formal Verification.

*   RQ4: Real-World Application and Tool Comparison: Evaluating ConSynergy’s capability in detecting bugs within complex, real-world projects compared to established static analysis tools.

### 4.2. RQ1: Performance in Concurrency Bug Detection

To address RQ1, the multi-stage performance of ConSynergy is evaluated across concurrent subsets of the DataRaceBench and the Juliet Test Suite, employing three distinct SOTA LLMs (GPT-4o, Claude 3.5 Sonnet, and Gemini 2.5 Pro). Performance metrics (P, R, $F 1$) are quantified at four key stages of the pipeline: extraction and slicing, data flow analysis, SMT constraint generation, and final detection. The results are summarized in [Table 1](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t001).

**Table 1.** Performance Comparison of ConSynergy with Different LLMs on Concurrency Bug Datasets.

The initial Extraction and Slicing phase achieved perfect scores (P, R, F 1 = 1.0) across all LLMs and datasets. This confirms the efficacy of the LLM-assisted, iterative correction mechanism (Phase 2) in accurately identifying concurrency-critical statements and ensuring the syntactic and semantic integrity of the minimal program slice for downstream analysis.

The initial decline in performance is observed at the Data Flow Analysis stage (Phase 3). On the DataRaceBench dataset, Gemini 2.5 Pro achieved the highest F 1 score ($0.963$), demonstrating high effectiveness in modeling inter-thread data propagation. The high precision scores across all models (e.g., $1.000$ for GPT-4o and Claude 3.5 Sonnet on Juliet) indicate that the CoT prompting effectively mitigates false positives by meticulously reasoning about data dependencies.

Performance degradation is most noticeable in the downstream SMT Constraint Generation stage (Phase 4), which is directly dependent on the accuracy of the preceding data flow phase. The significant decline in F 1 score (e.g., GPT-4o on DataRaceBench dropped from $0.936$ to $0.883$) suggests that errors in identifying subtle inter-thread data flows lead to the synthesis of inaccurate or incomplete Z3 constraints. This confirms the cascading dependency of the pipeline, where LLM hallucination during data flow modeling directly impacts the formal correctness required for verification.

In the final Detection phase, the combined error accumulation results in the final metric values. Overall, GPT-4o demonstrates the most robust performance across all phases and datasets, achieving an F 1 score of $0.814$ on Juliet and $0.824$ on DataRaceBench. While Claude 3.5 Sonnet exhibits high initial precision in some stages, its lower recall in the final detection stage (e.g., $0.722$ on DataRaceBench) suggests that it failed to identify a larger number of True Positive paths compared to GPT-4o.

In summary, these results validate the overall effectiveness of the LLM-guided pipeline. They also underscore a critical finding: accuracy in multi-stage concurrency detection exhibits strong inter-phase dependency. Robust performance requires maintaining high accuracy in both the probabilistic modeling (Phase 3) and the formal constraint synthesis (Phase 4), as errors accumulate and reduce the final verification precision.

### 4.3. RQ2: Compared with Baselines

To benchmark the performance of ConSynergy, several representative concurrency bug detection methods were selected, including pre-trained models requiring fine-tuning (CodeBERT[[27](https://www.mdpi.com/1999-5903/17/12/578#B27-futureinternet-17-00578)], GraphCodeBERT[[42](https://www.mdpi.com/1999-5903/17/12/578#B42-futureinternet-17-00578)], and CodeT5[[43](https://www.mdpi.com/1999-5903/17/12/578#B43-futureinternet-17-00578)]), and two GNN-based approaches (Devign[[20](https://www.mdpi.com/1999-5903/17/12/578#B20-futureinternet-17-00578)] and ReGVD[[44](https://www.mdpi.com/1999-5903/17/12/578#B44-futureinternet-17-00578)]). Additionally, a Zero-Shot LLM baseline was included, where GPT-4o was directly prompted for bug analysis. The dataset was randomly partitioned into training, validation, and test sets at a 7:1.5:1.5 ratio for all trainable models. All comparative experiments were conducted on the same test set. In the DeepRace dataset, DP denotes the pthread subset, while DO1 and DO2 represent the first and second OpenMP subsets, respectively. Experimental parameters for the fine-tuned models were set consistently with prior work [[45](https://www.mdpi.com/1999-5903/17/12/578#B45-futureinternet-17-00578)]. The experimental results are shown in [Table 2](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t002).

**Table 2.** Comparative experimental results with baseline models.

The proposed ConSynergy method significantly outperforms all baseline approaches in terms of both average Precision ($0.800$) and average F 1 score ($0.824$) across the four test datasets. This superior performance confirms that the constrained, multi-stage LLM approach effectively balances sensitivity (Recall) and specificity (Precision) in concurrency bug detection.

Fine-tuned pre-trained models (CodeBERT, GraphCodeBERT, CodeT5) exhibit generally high average Recall (0.877 for CodeT5), a result characteristic of a predictive bias toward the positive (vulnerable) class. This conservative strategy minimizes False Negatives but simultaneously generates an excessive number of False Positives, ultimately compromising the F 1 score (CodeT5 average F 1 : $0.753$).

Graph learning methods (Devign, ReGVD) demonstrate a more balanced performance profile than the fine-tuned LLMs, yet their overall efficacy (ReGVD average F 1: $0.743$) remains inferior to ConSynergy. This limitation stems from their inherent reliance on the completeness and fidelity of upstream static analysis tools used for graph construction, which often struggle to capture the complex, context-sensitive inter-thread dependencies essential for accurate concurrency modeling.

The Zero-Shot baseline yielded a remarkably high average Recall (0.983), confirming the LLM’s inherent capability to identify potential bug patterns. However, its low average Precision (0.507), driven by an excessive False Positive rate, highlights the risk of unconstrained LLM misclassification. Without the formalized structural and semantic constraints provided by our slicing and SMT verification pipeline, the model tends to over-generalize, resulting in poor practical utility.

A critical practical advantage of ConSynergy is its significantly reduced computational overhead ([Table 3](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t003)). Methods requiring fine-tuning (CodeBERT, GraphCodeBERT, CodeT5) incur substantial training overhead, with CodeT5 requiring over 42 min due to its extensive parameter size. Similarly, the hybrid architecture of ReGVD results in a lengthy training duration (33 min 35 s total).

**Table 3.** Time overhead comparison of various methods.

In contrast, ConSynergy requires zero training time, relying exclusively on LLM inference coupled with efficient static analysis. The total inference overhead for ConSynergy is only 15 s, representing an approximately 168-fold reduction compared to the most computationally expensive baseline (CodeT5). This superior efficiency underscores the practicality of integrating ConSynergy into rapid, large-scale concurrent code analysis workflows.

### 4.4. RQ3: Ablation Study

To rigorously ascertain the contribution of each core component to ConSynergy’s overall efficacy, three critical ablation experiments were conducted. These variants specifically isolate the impact of the framework’s unique hybrid elements:

*   LLM Slicing: Replacing our static analysis-assisted program slicing with direct, unconstrained slice generation by the LLM.

*   No Chain-of-Thought: Eliminating the structured, step-by-step reasoning prompt during the data flow analysis phase.

*   LLM Verification: Substituting the SMT-based formal verification of path feasibility with direct LLM judgment.

[Figure 2](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f002) illustrates the performance impact of these ablations, using GPT-4o across the three subsets of the DeepRace dataset (DP, DO1, and DO2).

**Figure 2.** Ablation experiment results on three subsets of the DeepRace dataset using GPT-4o.

The complete ConSynergy framework exhibits optimal performance, achieving an average Precision ($0.815$), Recall ($0.828$), and $F 1$ score ($0.813$) across the test subsets. This superior balance confirms the merit of our hybrid design.

The most severe degradation in performance was observed in the LLM Slicing configuration (average F 1 score: $0.684$). This sharp decline underscores a fundamental limitation of LLM-only approaches: LLMs struggle to precisely identify and preserve the minimal, yet necessary, program slice required for accurate concurrency analysis. Relying solely on LLM output for slicing leads to the unintentional omission of crucial control flow and data dependency statements pertaining to shared variables, resulting in the loss of critical context irrecoverable in downstream phases.

Replacing the SMT solver with Direct LLM Verification also resulted in a significant performance drop (average F 1 score: $0.704$). While marginally better than the LLM Slicing variant, this result strongly indicates that LLMs, even when provided with accurately generated data flow paths, lack the formal rigor required for sound verification. Formal constraint satisfaction via SMT is indispensable for guaranteeing the feasibility of the interleaving path, a function that simple LLM probabilistic reasoning cannot reliably perform. The elimination of the structured reasoning prompt, No Chain-of-Thought, resulted in a smaller, yet measurable, performance reduction. This confirms that the explicit CoT guidance enhances the LLM’s internal consistency and improves the fidelity of cross-thread data stream modeling. While CoT is less critical than the slicing or verification mechanisms, its absence diminishes the model’s ability to accurately identify subtle data dependencies, thereby propagating minor errors downstream.

### 4.5. RQ4: Concurrency Bug Detection in Real Software

Performance was evaluated against real-world Common Vulnerabilities and Exposures (CVEs). The experimental scope was significantly expanded beyond the initial ConVul dataset [[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] to include 16 documented concurrency bugs, incorporating high-profile bugs from 2023 and 2024 in the Linux Kernel.

ConSynergy was benchmarked against four distinct baselines representing different technical paradigms: two industry-standard static analysis tools (Facebook’s Infer[[47](https://www.mdpi.com/1999-5903/17/12/578#B47-futureinternet-17-00578)] and MathWorks’ Polyspace[[48](https://www.mdpi.com/1999-5903/17/12/578#B48-futureinternet-17-00578)]) and two SOTA LLM-based agents (GitHub Copilot[[49](https://www.mdpi.com/1999-5903/17/12/578#B49-futureinternet-17-00578)] and the LangGraph-based ai-code-inspector[[50](https://www.mdpi.com/1999-5903/17/12/578#B50-futureinternet-17-00578)]).

The evaluation results, summarized in [Table 4](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t004), demonstrate a significant advantage in detection effectiveness for ConSynergy. Our method successfully identified 14 out of 16 bugs (87.5% detection rate), substantially surpassing both traditional static tools and LLM-based agents.

**Table 4.** Detection results on real-world vulnerabilities: Comparison with Static Tools and LLM Agents.

In the comparison between LLM-based approaches, GitHub Copilot demonstrated respectable performance, correctly identifying 12 out of 16 bugs, outperforming the autonomous ai-code-inspector agent (8 detected). While the agentic workflow employs iterative critique loops intended to improve reasoning, our experiments suggest that in the specific domain of concurrency, this complexity often leads to “over-reasoning” or hallucinated safety guarantees, resulting in a lower detection rate compared to the direct inference of Copilot. Nevertheless, both pure LLM methods struggled with deep causal chains in the Linux kernel (e.g., CVE-2024-44903) compared to ConSynergy’s neuro-symbolic verification.

Regarding analysis time, traditional static analysis tools proved to be the most computationally efficient. Infer showed the lowest overhead (<1 s), followed by Polyspace (averaging ≈ 11 s). However, this speed came at the cost of accuracy and stability: Infer suffered from a high False Negative rate, while Polyspace frequently failed to complete analysis due to environment dependency issues (marked as “failed”).

Among the LLM-based baselines, ConSynergy proved to be the most efficient, with an average analysis time of 21 s. In contrast, GitHub Copilot incurred a significantly higher latency (averaging ≈ 60 s) due to unconstrained token generation. The ai-code-inspector agent was the most computationally expensive (≈92 s), primarily due to the latency inherent in local model inference (via Ollama) required to execute its iterative generation and reflection workflow. ConSynergy thus represents an optimal trade-off: it provides the detection depth of formal verification while remaining nearly 3× faster than Copilot and 4× faster than autonomous agents.

The handling of recent complex bugs highlights ConSynergy’s adaptability. For instance, in CVE-2024-42111, the race condition involved a subtle use-after-free protected by a complex lock hierarchy. While static tools timed out due to state-space explosion and GitHub Copilot missed the lock release timing, ConSynergy’s sliced SMT constraints correctly identified the feasibility of the race. However, limitations remain: the False Negative in CVE-2017-6346 persists because the static slicing component lacks support for specific C language constructs used in this driver, pointing to future work in enhancing the parser’s language compatibility.

To verify broad applicability, 200 C programs were tested from the SV-COMP ConcurrencySafety benchmark, as shown in [Table 5](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t005). This allowed comparison not only with Infer and Polyspace but also with direct, unconstrained LLM baselines (GPT, Claude, Gemini).

**Table 5.** Performance comparison on SV-COMP ConcurrencySafety benchmark.

On the SV-COMP suite, ConSynergy achieved the highest overall performance metrics (Accuracy $0.865$, F 1 score $0.867$).

Static Analysis Comparison: Infer exhibited a substantial False Negative count (FN = 18), as seen in cases like gcd-2.c and per-thread-array-join-counter-race-4.c, where its lightweight nature fails to capture subtle, implicit inter-thread data races. Polyspace, conversely, was characterized by a high False Positive rate (FP = 34), notably in per-thread-array-join-counter.c and thread-local-value-cond.c. In these examples, Polyspace incorrectly flags protected resources, demonstrating a failure to fully resolve the complex semantics of condition variables and mutex release conditions.

LLM Comparison: The unconstrained LLM baselines (GPT, Claude, Gemini) achieved high Recall (average ≈ 0.85) but were severely penalized by high False Positives (average ≈ 55), confirming the illusion problem previously discussed. ConSynergy effectively addresses this trade-off: by employing formal SMT verification, it reduces the False Positive count dramatically (FP = 15) while maintaining high Recall (0.880), thus achieving a superior balance in practical concurrency bug detection.

To further verify the cross-language adaptability of the proposed method and enhance the coverage of test cases, testing was also performed on a Go language concurrent program. The tool presented here can easily support other languages with minimal customization. Currently, Infer and Polyspace do not support Go. This study selected non-blocking samples from GoBench[[57](https://www.mdpi.com/1999-5903/17/12/578#B57-futureinternet-17-00578)] for testing, divided into two subsets: GOREAL and GOKER. The results are shown in [Table 6](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t006). Since GoBench does not include TN samples, only TP, FP, and FN were used to measure the tool’s performance. The experimental results on GoBench demonstrate that the tool’s performance is comparable to that in C/C++, indicating its capability to detect concurrency bugs in cross-language environments.

**Table 6.** Experimental results on GoBench dataset.

## 5. Discussion and Limitations

The ConSynergy framework represents a significant step forward in neuro-symbolic concurrency bug detection. However, our experimental analysis revealed inherent limitations in the linear pipeline approach, particularly regarding chain dependence, error propagation, and practical scalability. To address these challenges, this section first introduces our enhanced architecture designs, specifically ConSynergy+ and slicing based on Retrieval-Augmented Generation (RAG), followed by a rigorous quantitative analysis of the framework’s robustness and scalability limits.

### 5.1. Enhanced Architecture: ConSynergy+ and Multi-Agent Negotiation

To mitigate the “Chain Dependence” inherent in a linear pipeline, we designed an enhanced architecture, ConSynergy+. As illustrated in [Figure 3](https://www.mdpi.com/1999-5903/17/12/578#fig_body_display_futureinternet-17-00578-f003), this design introduces Multi-Agent Negotiation and an SMT-based Feedback Loop to enable self-correction.

**Figure 3.** The architecture of ConSynergy+. While our main experimental results are based on the linear pipeline, this enhanced design incorporates Multi-Agent Negotiation and SMT Feedback Loops to address chain dependence. A preliminary evaluation of this enhanced design is presented in [Section 5.1](https://www.mdpi.com/1999-5903/17/12/578#sec5dot1-futureinternet-17-00578).

Preliminary Evaluation (Case Study): To validate these enhancements, we conducted a targeted case study on 12 samples from SV-COMP ConcurrencySafety benchmark that were incorrectly classified (False Negatives) by the baseline pipeline. We simulated the enhanced workflow by (1) feeding SMT

UNSAT
cores back to the LLM for re-reasoning, and (2) employing a secondary Critic Agent to validate data flow graphs using execution traces. As shown in [Table 7](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t007), the enhanced mechanisms successfully recovered 9 out of the 12 (75%) previously missed bugs. This demonstrates that converting the linear pipeline into a closed-loop system significantly mitigates error propagation.

**Table 7.** Effectiveness of ConSynergy+ mechanisms on 15 hard failure cases.

### 5.2. Addressing Slicing Limitations via RAG-Based Rule Injection

A critical failure mode identified in the baseline is “Missing Slicing,” particularly when programs employ ad-hoc synchronization (e.g., using global boolean flags instead of standard condition variables). Static slicers often fail to recognize the implicit cross-thread control dependencies created by these flags. To address this, a Retrieval-Augmented Generation (RAG) approach was explored.

A Synchronization Knowledge Base was constructed to map code patterns to their semantic constraints. When potential custom synchronization is detected, relevant rules are retrieved and injected into the slicing prompt. In a feasibility experiment on sample

SV-COMP/queue.c
, the program uses

enqueue_flag
and

dequeue_flag
to coordinate producer (

t1
) and consumer (

t2
) threads. The baseline slicer correctly extracted the mutex operations in

t2
but failed to capture the logic in

t1
that sets

dequeue_flag = TRUE
. Consequently, the consumer’s critical section appeared unreachable in the slice.

However, with the injected rule “Global flags checked inside critical sections function as synchronization signals; their writers in other threads must be included”), the RAG-augmented slicer successfully identified the dependency between

t1
and

t2
, preserving the complete producer-consumer logic ([Table 8](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t008)). These results confirm that RAG is effective not only for standard APIs but also for capturing subtle, non-standard synchronization semantics.

**Table 8.** Comparison of Baseline vs. RAG-Augmented Slicing on Sample

SV-COMP/queue.c
.

### 5.3. Quantitative Analysis of Limitations: Chain Dependence and Error Propagation

Despite the promise of enhanced designs, the baseline linear pipeline exhibits quantifiable risks of error propagation. We traced the decision flow across both synthetic benchmarks (DataRaceBench) and industrial projects (SQLite) to quantify this “Recall Decay”. On synthetic benchmarks using GPT-4o, we observed a significant performance decline as data moved through the pipeline stages. Specifically, the F 1-score dropped from 0.971 in the data flow phase to 0.786 in the final detection results. This trajectory indicates that approximately 19% of the valid semantic information extracted in the early stages is eventually lost due to the cumulative strictness of the verification chain. Similarly, evaluation on the SQLite codebase revealed that 8.5% of the suspicious paths identified by the LLM were ultimately rejected by the SMT solver as unsatisfiable. Qualitative analysis reveals that this decay stems from the intrinsic rigidity of formal logic. While the SMT stage effectively filters false positives to improve precision, it inevitably rejects valid bugs if the upstream LLM produces imprecise constraints or if the static slice omits subtle macro definitions (e.g., SQLite’s

SQLITE_MUTEX_STATIC
). Without the feedback loop proposed in ConSynergy+, these near-misses result in irrecoverable false negatives.

### 5.4. Scalability and Resource Profiling

To evaluate practical scalability beyond synthetic benchmarks, ConSynergy was profiled on SQLite (Version 3.45). A Component-based Analysis strategy was adopted, focusing on the system’s most complex concurrency modules:

btree.c
(11,587 LOC) and

pager.c
(7834 LOC). These modules feature deeply nested synchronization logic and extensive macro usage, serving as a comprehensive stress test for the proposed AST slicer compared to the baseline benchmarks (typically 100–300 LOC).

#### 5.4.1. Time and Memory Profiling

[Table 9](https://www.mdpi.com/1999-5903/17/12/578#table_body_display_futureinternet-17-00578-t009) presents the resource consumption. The baseline metrics are contrasted against the SQLite core modules to demonstrate performance scaling.

**Table 9.** Resource Profiling: Benchmarks vs. SQLite Core Modules (Avg. per Slice).

The profiling results demonstrate high efficiency. The increase in slicing time (from 3.2 s to 14.2 s) reflects the computational overhead of parsing significantly larger translation units and resolving SQLite’s complex macro system. Notably, the memory footprint exhibits excellent scalability: while the source code size increases by approximately 50×, the peak memory usage only increases by ∼3× (reaching 320 MB). This low memory footprint implies that ConSynergy is suitable for high-concurrency deployment, allowing multiple analysis instances to run in parallel even on resource-constrained CI/CD runners.

Crucially, the context reduction capability of the slicer is highlighted here. Although the source files are massive, the final slice sent to the LLM only grows moderately (averaging ∼450–600 lines of valid context). This effective filtering ensures that LLM inference time remains manageable (21.5 s), scaling with the complexity of the bug rather than the raw size of the file.

Beyond resource consumption, the generation stability was evaluated. Empirical analysis indicates that approximately 12% of the initial SMT scripts generated by the LLM contain minor syntax errors, such as incorrect Z3 API usage. The fixing task mechanism effectively mitigates this by feeding the interpreter error back to the LLM. This self-correction process incurs a marginal cost, typically involving one additional LLM inference call per failed generation, but successfully recovers script executability in over 90% of cases.

#### 5.4.2. Project-Level Scalability Strategy

A critical concern regarding industrial application is the scalability to 100K+ LOC codebases. ConSynergy addresses this through Translation Unit (TU) Parallelism. Since the analysis operates on independent TUs (or modules), the computational cost grows linearly ($O \left(\right. N \left.\right)$) with the number of modules rather than exponentially with the total project size. For a 100K+ LOC codebase, independent modules can be analyzed in parallel across distributed workers. Given the low memory footprint (∼320 MB per module), a standard 32 GB server could theoretically process nearly 100 modules concurrently, making industrial-scale analysis highly feasible.

### 5.5. Future Work

Building on the findings of this study, future research will transcend the limitations of textual slicing by integrating graph-based representations with hybrid neuro-symbolic reasoning. Specifically, static analysis platforms such as Joern[[58](https://www.mdpi.com/1999-5903/17/12/578#B58-futureinternet-17-00578)] or CodeQL[[59](https://www.mdpi.com/1999-5903/17/12/578#B59-futureinternet-17-00578)] will be utilized to construct Code Property Graphs (CPG), extending them with explicit concurrency semantics such as virtual edges representing thread creation, lock dependencies, and shared memory access. This enriched graph structure is intended to serve as a structured context for In-Context Learning, enabling the Large Language Model to reason about concurrency bugs based on topological dependencies and control flow reachability rather than relying solely on linear code fragments.

Furthermore, to compensate for the inherent uncertainty of purely static reasoning, executive trace-based evidence will be integrated into the verification loop. Lightweight dynamic instrumentation will be employed to generate runtime execution profiles, which act as ground-truth anchors to validate the feasibility of thread interleavings inferred by the model. This dynamic evidence will be cross-referenced with the synthesized SMT constraints and graph traversal queries to form a multi-modal triangulation mechanism. By comparing the probabilistic reasoning of the LLM, the logical satisfiability from the SMT solver, and the factual execution paths from dynamic traces, this approach aims to rigorously filter false positives caused by dead code or unreachable concurrency states. Ultimately, by leveraging these graph-enhanced contexts and hybrid verification layers, the framework is expected to evolve into a fully autonomous debugging agent, automating the negotiation loop between semantic reasoning and verification to achieve robust, self-correcting detection.

## 6. Conclusions

This paper presents ConSynergy, a novel framework for detecting concurrency bugs that integrates the reasoning capabilities of LLMs with the structural precision of static analysis. By combining concurrency-aware static slicing, CoT data flow analysis, and SMT-based formal verification, the hybrid pipeline effectively addresses the limitations inherent in traditional static analysis, such as rule rigidity, and purely LLM-based approaches, notably hallucination and the lack of verifiability.

Extensive evaluations across academic datasets, including DataRaceBench, DeepRace, and Juliet, as well as real-world projects like ConVul and SV-COMP, confirm the superior performance of the framework. ConSynergy achieves an F 1 score of 0.867 on the SV-COMP benchmark, demonstrating a robust balance between detection accuracy and the suppression of false positives compared to unconstrained LLM baselines. Crucially, in a comparative study involving complex Linux Kernel bugs, ConSynergy outperforms SOTA generative agents, such as GitHub Copilot and ai-code-inspector, in both accuracy and efficiency. This result validates the necessity of a static neuro-symbolic paradigm over dynamic code interpretation for handling non-deterministic concurrency bugs.

Furthermore, the practical scalability of the framework is corroborated through resource profiling on the SQLite codebase. The results indicate that the component-based slicing strategy maintains a manageable memory footprint even when analyzing industrial-scale modules, with the computational cost scaling linearly regarding project size. Finally, a rigorous analysis of error propagation paves the way for the next-generation architecture, ConSynergy+. By identifying the recall decay characteristic of linear pipelines, this study outlines a clear roadmap for future research, which includes integrating multi-agent negotiation, SMT-based feedback loops, and RAG-augmented slicing to achieve fully autonomous and self-correcting concurrency analysis.

## Author Contributions

Conceptualization, Z.F. and G.L.; methodology, Z.F.; software, Z.F., Y.C. and K.Z.; validation, Y.C. and X.L.; formal analysis, Z.F.; investigation, Z.F.; resources, G.L.; data curation, Y.C.; writing—original draft preparation, Z.F.; writing—review and editing, K.Z., X.L. and G.L.; visualization, Z.F.; supervision, G.L.; project administration, G.L.; funding acquisition, G.L. All authors have read and agreed to the published version of the manuscript.

## Funding

This research was funded by National Natural Science Foundation of China (No. 92582104).

## Data Availability Statement

The data that support the findings of this study are openly available in the corresponding repository at: [https://github.com/czffzc/ConSynergy.git](https://github.com/czffzc/ConSynergy.git) (accessed on 11 December 2025).

## Conflicts of Interest

The authors declare no conflicts of interest.

## Appendix A. Prompt Templates

**Figure A1.** Source and sink identification prompt template.

**Figure A1.** Source and sink identification prompt template.

[![Image 4: Futureinternet 17 00578 g0a1](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A1.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A1.png)

**Figure A2.** LLM-assisted slicing hint prompt template.

**Figure A2.** LLM-assisted slicing hint prompt template.

[![Image 5: Futureinternet 17 00578 g0a2](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A2.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A2.png)

**Figure A3.** Data flow analysis prompt template.

**Figure A3.** Data flow analysis prompt template.

[![Image 6: Futureinternet 17 00578 g0a3](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A3.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A3.png)

**Figure A4.** Concurrent path conflict verification prompt template.

**Figure A4.** Concurrent path conflict verification prompt template.

[![Image 7: Futureinternet 17 00578 g0a4](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A4.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g0A4.png)

## References

1.   Hong, S.; Kim, M. A survey of race bug detection techniques for multithreaded programmes. Softw. Test.**2015**, 25, 191–217. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=A+survey+of+race+bug+detection+techniques+for+multithreaded+programmes&author=Hong,+S.&author=Kim,+M.&publication_year=2015&journal=Softw.+Test.&volume=25&pages=191%E2%80%93217&doi=10.1002/stvr.1564)] [[CrossRef](https://doi.org/10.1002/stvr.1564)]
2.   Li, H.; Hao, Y.; Zhai, Y.; Qian, Z. Enhancing Static Analysis for Practical Bug Detection: An LLM-Integrated Approach. Proc. ACM Program. Lang.**2024**, 8, 474–499. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Enhancing+Static+Analysis+for+Practical+Bug+Detection:+An+LLM-Integrated+Approach&author=Li,+H.&author=Hao,+Y.&author=Zhai,+Y.&author=Qian,+Z.&publication_year=2024&journal=Proc.+ACM+Program.+Lang.&volume=8&pages=474%E2%80%93499&doi=10.1145/3649828)] [[CrossRef](https://doi.org/10.1145/3649828)]
3.   Jiang, X.; Dong, Y.; Tao, Y.; Liu, H.; Jin, Z.; Li, G. ROCODE: Integrating Backtracking Mechanism and Program Analysis in Large Language Models for Code Generation. In Proceedings of the IEEE/ACM 47th International Conference on Software Engineering, Ottawa, ON, Canada, 27 April–3 May 2025; pp. 334–346. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=ROCODE:+Integrating+Backtracking+Mechanism+and+Program+Analysis+in+Large+Language+Models+for+Code+Generation&conference=Proceedings+of+the+IEEE/ACM+47th+International+Conference+on+Software+Engineering&author=Jiang,+X.&author=Dong,+Y.&author=Tao,+Y.&author=Liu,+H.&author=Jin,+Z.&author=Li,+G.&publication_year=2025&pages=334%E2%80%93346)]
4.   Wang, C.; Huang, K.; Zhang, J.; Feng, Y.; Zhang, L.; Liu, Y.; Peng, X. LLMs Meet Library Evolution: Evaluating Deprecated API Usage in LLM-Based Code Completion. In Proceedings of the IEEE/ACM 47th International Conference on Software Engineering, Ottawa, ON, Canada, 27 April–3 May 2025; pp. 885–897. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=LLMs+Meet+Library+Evolution:+Evaluating+Deprecated+API+Usage+in+LLM-Based+Code+Completion&conference=Proceedings+of+the+IEEE/ACM+47th+International+Conference+on+Software+Engineering&author=Wang,+C.&author=Huang,+K.&author=Zhang,+J.&author=Feng,+Y.&author=Zhang,+L.&author=Liu,+Y.&author=Peng,+X.&publication_year=2025&pages=885%E2%80%93897)]
5.   Zhang, H.; David, C.; Wang, M.; Paulsen, B.; Kroening, D. Scalable, Validated Code Translation of Entire Projects using Large Language Models. Proc. ACM Program. Lang.**2025**, 9, 1616–1641. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Scalable,+Validated+Code+Translation+of+Entire+Projects+using+Large+Language+Models&author=Zhang,+H.&author=David,+C.&author=Wang,+M.&author=Paulsen,+B.&author=Kroening,+D.&publication_year=2025&journal=Proc.+ACM+Program.+Lang.&volume=9&pages=1616%E2%80%931641&doi=10.1145/3729315)] [[CrossRef](https://doi.org/10.1145/3729315)]
6.   Liao, C.; Lin, P.H.; Asplund, J.; Schordan, M.; Karlin, I. DataRaceBench: A Benchmark Suite for Systematic Evaluation of Data Race Detection Tools. In Proceedings of the SC17: International Conference for High Performance Computing, Networking, Storage and Analysis, Denver, CO, USA, 12–17 November 2017; pp. 1–14. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=DataRaceBench:+A+Benchmark+Suite+for+Systematic+Evaluation+of+Data+Race+Detection+Tools&conference=Proceedings+of+the+SC17:+International+Conference+for+High+Performance+Computing,+Networking,+Storage+and+Analysis&author=Liao,+C.&author=Lin,+P.H.&author=Asplund,+J.&author=Schordan,+M.&author=Karlin,+I.&publication_year=2017&pages=1%E2%80%9314)]
7.   Boland, T.; Black, P.E. Juliet 1.1 C/C++ and Java Test Suite. Computer**2012**, 45, 88–90. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Juliet+1.1+C/C+++and+Java+Test+Suite&author=Boland,+T.&author=Black,+P.E.&publication_year=2012&journal=Computer&volume=45&pages=88%E2%80%9390&doi=10.1109/MC.2012.345)] [[CrossRef](https://doi.org/10.1109/MC.2012.345)]
8.   TehraniJamsaz, A.; Khaleel, M.; Akbari, R.; Jannesari, A. DeepRace: A learning-based data race detector. In Proceedings of the 2021 IEEE International Conference on Software Testing, Verification and Validation Workshops (ICSTW), Virtual, 12–16 April 2021; pp. 226–233. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=DeepRace:+A+learning-based+data+race+detector&conference=Proceedings+of+the+2021+IEEE+International+Conference+on+Software+Testing,+Verification+and+Validation+Workshops+(ICSTW)&author=TehraniJamsaz,+A.&author=Khaleel,+M.&author=Akbari,+R.&author=Jannesari,+A.&publication_year=2021&pages=226%E2%80%93233&doi=10.1109/ICSTW52544.2021.00046)] [[CrossRef](https://doi.org/10.1109/ICSTW52544.2021.00046)]
9.   Engler, D.R.; Ashcraft, K. RacerX: Effective, static detection of race conditions and deadlocks. In Proceedings of the Symposium on Operating Systems Principles, New York, NY, USA, 19–22 October 2003. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=RacerX:+Effective,+static+detection+of+race+conditions+and+deadlocks&conference=Proceedings+of+the+Symposium+on+Operating+Systems+Principles&author=Engler,+D.R.&author=Ashcraft,+K.&publication_year=2003)]
10.   Liu, G. Petri Nets: Theoretical Models and Analysis Methods for Concurrent Systems; Springer Nature: Berlin/Heidelberg, Germany, 2022. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Petri+Nets:+Theoretical+Models+and+Analysis+Methods+for+Concurrent+Systems&author=Liu,+G.&publication_year=2022)]
11.   Zhang, K.; Liu, G. Automatically Transform Rust Source to Petri Nets for Checking Deadlocks. arXiv**2022**, arXiv:2212.02754. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Automatically+Transform+Rust+Source+to+Petri+Nets+for+Checking+Deadlocks&author=Zhang,+K.&author=Liu,+G.&publication_year=2022&journal=arXiv&doi=10.48550/arXiv.2212.02754)] [[CrossRef](https://doi.org/10.48550/arXiv.2212.02754)]
12.   La Torre, S.; Madhusudan, P.; Parlato, G. Model-checking parameterized concurrent programs using linear interfaces. In Proceedings of the International Conference on Computer Aided Verification, Edinburgh, UK, 15–19 July 2020; pp. 629–644. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Model-checking+parameterized+concurrent+programs+using+linear+interfaces&conference=Proceedings+of+the+International+Conference+on+Computer+Aided+Verification&author=La+Torre,+S.&author=Madhusudan,+P.&author=Parlato,+G.&publication_year=2020&pages=629%E2%80%93644)]
13.   Cohen, E.; Dahlweid, M.; Hillebrand, M.A.; Leinenbach, D.; Moskal, M.; Santen, T.; Schulte, W.; Tobies, S. VCC: A Practical System for Verifying Concurrent C. In Proceedings of the International Conference on Theorem Proving in Higher Order Logics, Munich, Germany, 17–20 August 2009. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=VCC:+A+Practical+System+for+Verifying+Concurrent+C&conference=Proceedings+of+the+International+Conference+on+Theorem+Proving+in+Higher+Order+Logics&author=Cohen,+E.&author=Dahlweid,+M.&author=Hillebrand,+M.A.&author=Leinenbach,+D.&author=Moskal,+M.&author=Santen,+T.&author=Schulte,+W.&author=Tobies,+S.&publication_year=2009)]
14.   Serebryany, K.; Iskhodzhanov, T. ThreadSanitizer: Data race detection in practice. In Proceedings of the Workshop on Binary Instrumentation and Applications (WBIA ’09), New York, NY, USA, 12 December 2009. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=ThreadSanitizer:+Data+race+detection+in+practice&conference=Proceedings+of+the+Workshop+on+Binary+Instrumentation+and+Applications+(WBIA+%E2%80%9909)&author=Serebryany,+K.&author=Iskhodzhanov,+T.&publication_year=2009)]
15.   Valgrind-Project. Helgrind: A Data-Race Detector. 2007. Available online: [https://www.cs.cmu.edu/afs/cs.cmu.edu/project/cmt-40/Nice/RuleRefinement/bin/valgrind-3.2.0/docs/html/hg-manual.html](https://www.cs.cmu.edu/afs/cs.cmu.edu/project/cmt-40/Nice/RuleRefinement/bin/valgrind-3.2.0/docs/html/hg-manual.html) (accessed on 7 June 2025).
16.   Zhao, J.; Fu, Y.; Wu, Y.; Dong, J.; Hong, R. Thread-sensitive fuzzing for concurrency bug detection. Comput. Secur.**2024**, 148, 104171. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Thread-sensitive+fuzzing+for+concurrency+bug+detection&author=Zhao,+J.&author=Fu,+Y.&author=Wu,+Y.&author=Dong,+J.&author=Hong,+R.&publication_year=2024&journal=Comput.+Secur.&volume=148&pages=104171&doi=10.1016/j.cose.2024.104171)] [[CrossRef](https://doi.org/10.1016/j.cose.2024.104171)]
17.   Mukherjee, S.; Deligiannis, P.; Biswas, A.; Lal, A. Learning-based controlled concurrency testing. Proc. ACM Program. Lang.**2020**, 4, 1–31. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Learning-based+controlled+concurrency+testing&author=Mukherjee,+S.&author=Deligiannis,+P.&author=Biswas,+A.&author=Lal,+A.&publication_year=2020&journal=Proc.+ACM+Program.+Lang.&volume=4&pages=1%E2%80%9331&doi=10.1145/3428298)] [[CrossRef](https://doi.org/10.1145/3428298)]
18.   Khoshniat, N.; Jamarani, A.; Ahmadzadeh, A.; Kashani, M.H.; Mahdipour, E. Nature-inspired metaheuristic methods in software testing. Soft Comput.**2023**, 28, 1503–1544. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Nature-inspired+metaheuristic+methods+in+software+testing&author=Khoshniat,+N.&author=Jamarani,+A.&author=Ahmadzadeh,+A.&author=Kashani,+M.H.&author=Mahdipour,+E.&publication_year=2023&journal=Soft+Comput.&volume=28&pages=1503%E2%80%931544&doi=10.1007/s00500-023-08382-8)] [[CrossRef](https://doi.org/10.1007/s00500-023-08382-8)]
19.   Li, Z.; Zou, D.; Xu, S.; Jin, H.; Zhu, Y.; Chen, Z.; Wang, S.; Wang, J. SySeVR: A Framework for Using Deep Learning to Detect Software Vulnerabilities. IEEE Trans. Dependable Secur. Comput.**2018**, 19, 2244–2258. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=SySeVR:+A+Framework+for+Using+Deep+Learning+to+Detect+Software+Vulnerabilities&author=Li,+Z.&author=Zou,+D.&author=Xu,+S.&author=Jin,+H.&author=Zhu,+Y.&author=Chen,+Z.&author=Wang,+S.&author=Wang,+J.&publication_year=2018&journal=IEEE+Trans.+Dependable+Secur.+Comput.&volume=19&pages=2244%E2%80%932258&doi=10.1109/TDSC.2021.3051525)] [[CrossRef](https://doi.org/10.1109/TDSC.2021.3051525)]
20.   Zhou, Y.; Liu, S.; Siow, J.; Du, X.; Liu, Y. Devign: Effective vulnerability identification by learning comprehensive program semantics via graph neural networks. In Proceedings of the Advances in Neural Information Processing Systems 32: Annual Conference on Neural Information Processing Systems 2019, NeurIPS 2019, Vancouver, BC, Canada, 8–14 December 2019; pp. 10197–10207. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Devign:+Effective+vulnerability+identification+by+learning+comprehensive+program+semantics+via+graph+neural+networks&conference=Proceedings+of+the+Advances+in+Neural+Information+Processing+Systems+32:+Annual+Conference+on+Neural+Information+Processing+Systems+2019,+NeurIPS+2019&author=Zhou,+Y.&author=Liu,+S.&author=Siow,+J.&author=Du,+X.&author=Liu,+Y.&publication_year=2019&pages=10197%E2%80%9310207)]
21.   Fu, M.; Tantithamthavorn, C.K. LineVul: A Transformer-based Line-Level Vulnerability Prediction. In Proceedings of the 2022 IEEE/ACM 19th International Conference on Mining Software Repositories (MSR), Pittsburgh, PA, USA, 23–24 May 2022; pp. 608–620. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=LineVul:+A+Transformer-based+Line-Level+Vulnerability+Prediction&conference=Proceedings+of+the+2022+IEEE/ACM+19th+International+Conference+on+Mining+Software+Repositories+(MSR)&author=Fu,+M.&author=Tantithamthavorn,+C.K.&publication_year=2022&pages=608%E2%80%93620)]
22.   Zhang, Y.; Qiao, L.; Dong, C.; Gao, H. Data Race Detection Method Based on Deep Learning. J. Comput. Res. Dev.**2022**, 59, 1914–1928. (In Chinese) [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Data+Race+Detection+Method+Based+on+Deep+Learning&author=Zhang,+Y.&author=Qiao,+L.&author=Dong,+C.&author=Gao,+H.&publication_year=2022&journal=J.+Comput.+Res.+Dev.&volume=59&pages=1914%E2%80%931928)]
23.   Li, Z.; Zou, D.; Xu, S.; Ou, X.; Jin, H.; Wang, S.; Deng, Z.; Zhong, Y. VulDeePecker: A Deep Learning-Based System for Vulnerability Detection. In Proceedings of the Network and Distributed System Security Symposium (NDSS), San Diego, CA, USA, 18–21 February 2018; pp. 1–15. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=VulDeePecker:+A+Deep+Learning-Based+System+for+Vulnerability+Detection&conference=Proceedings+of+the+Network+and+Distributed+System+Security+Symposium+(NDSS)&author=Li,+Z.&author=Zou,+D.&author=Xu,+S.&author=Ou,+X.&author=Jin,+H.&author=Wang,+S.&author=Deng,+Z.&author=Zhong,+Y.&publication_year=2018&pages=1%E2%80%9315&doi=10.14722/ndss.2018.23158)] [[CrossRef](https://doi.org/10.14722/ndss.2018.23158)]
24.   Yadavally, A.; Li, Y.; Wang, S.; Nguyen, T.N. A Learning-Based Approach to Static Program Slicing. Proc. ACM Program. Lang.**2024**, 8, 83–109. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=A+Learning-Based+Approach+to+Static+Program+Slicing&author=Yadavally,+A.&author=Li,+Y.&author=Wang,+S.&author=Nguyen,+T.N.&publication_year=2024&journal=Proc.+ACM+Program.+Lang.&volume=8&pages=83%E2%80%93109&doi=10.1145/3649814)] [[CrossRef](https://doi.org/10.1145/3649814)]
25.   Steenhoek, B.; Le, W.; Gao, H. Dataflow Analysis-Inspired Deep Learning for Efficient Vulnerability Detection. In Proceedings of the 2024 IEEE/ACM 46th International Conference on Software Engineering (ICSE), Lisbon, Portugal, 14–20 April 2022; pp. 177–189. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Dataflow+Analysis-Inspired+Deep+Learning+for+Efficient+Vulnerability+Detection&conference=Proceedings+of+the+2024+IEEE/ACM+46th+International+Conference+on+Software+Engineering+(ICSE)&author=Steenhoek,+B.&author=Le,+W.&author=Gao,+H.&publication_year=2022&pages=177%E2%80%93189)]
26.   Villoth, J.P.; Zivkovic, M.; Zivkovic, T.; Abdel-salam, M.; Hammad, M.; Jovanovic, L.; Simic, V.; Bacanin, N. Two-tier deep and machine learning approach optimized by adaptive multi-population firefly algorithm for software defects prediction. Neurocomputing**2025**, 630, 129695. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Two-tier+deep+and+machine+learning+approach+optimized+by+adaptive+multi-population+firefly+algorithm+for+software+defects+prediction&author=Villoth,+J.P.&author=Zivkovic,+M.&author=Zivkovic,+T.&author=Abdel-salam,+M.&author=Hammad,+M.&author=Jovanovic,+L.&author=Simic,+V.&author=Bacanin,+N.&publication_year=2025&journal=Neurocomputing&volume=630&pages=129695&doi=10.1016/j.neucom.2025.129695)] [[CrossRef](https://doi.org/10.1016/j.neucom.2025.129695)]
27.   Feng, Z.; Guo, D.; Tang, D.; Duan, N.; Feng, X.; Gong, M.; Shou, L.; Qin, B.; Liu, T.; Jiang, D.; et al. CodeBERT: A Pre-Trained Model for Programming and Natural Languages. arXiv**2020**, arXiv:2002.08155. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=CodeBERT:+A+Pre-Trained+Model+for+Programming+and+Natural+Languages&author=Feng,+Z.&author=Guo,+D.&author=Tang,+D.&author=Duan,+N.&author=Feng,+X.&author=Gong,+M.&author=Shou,+L.&author=Qin,+B.&author=Liu,+T.&author=Jiang,+D.&author=et+al.&publication_year=2020&journal=arXiv)]
28.   Rozière, B.; Gehring, J.; Gloeckle, F.; Sootla, S.; Gat, I.; Tan, X.; Adi, Y.; Liu, J.; Remez, T.; Rapin, J.; et al. Code Llama: Open Foundation Models for Code. arXiv**2023**, arXiv:2308.12950. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Code+Llama:+Open+Foundation+Models+for+Code&author=Rozi%C3%A8re,+B.&author=Gehring,+J.&author=Gloeckle,+F.&author=Sootla,+S.&author=Gat,+I.&author=Tan,+X.&author=Adi,+Y.&author=Liu,+J.&author=Remez,+T.&author=Rapin,+J.&author=et+al.&publication_year=2023&journal=arXiv)]
29.   Hurst, O.A.; Lerer, A.; Goucher, A.P.; Perelman, A.; Ramesh, A.; Clark, A.; Ostrow, A.; Welihinda, A.; Hayes, A.; Radford, A.; et al. GPT-4o System Card. arXiv**2024**, arXiv:2410.21276. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=GPT-4o+System+Card&author=Hurst,+O.A.&author=Lerer,+A.&author=Goucher,+A.P.&author=Perelman,+A.&author=Ramesh,+A.&author=Clark,+A.&author=Ostrow,+A.&author=Welihinda,+A.&author=Hayes,+A.&author=Radford,+A.&author=et+al.&publication_year=2024&journal=arXiv&doi=10.48550/arXiv.2410.21276)] [[CrossRef](https://doi.org/10.48550/arXiv.2410.21276)]
30.   Hanif, H.; Maffeis, S. VulBERTa: Simplified Source Code Pre-Training for Vulnerability Detection. In Proceedings of the 2022 International Joint Conference on Neural Networks (IJCNN), Padova, Italy, 18–23 July 2022; pp. 1–8. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=VulBERTa:+Simplified+Source+Code+Pre-Training+for+Vulnerability+Detection&conference=Proceedings+of+the+2022+International+Joint+Conference+on+Neural+Networks+(IJCNN)&author=Hanif,+H.&author=Maffeis,+S.&publication_year=2022&pages=1%E2%80%938)]
31.   Ceka, I.; Qiao, F.; Dey, A.; Valechia, A.; Kaiser, G.E.; Ray, B. Can LLM Prompting Serve as a Proxy for Static Analysis in Vulnerability Detection. arXiv**2024**, arXiv:2412.12039. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Can+LLM+Prompting+Serve+as+a+Proxy+for+Static+Analysis+in+Vulnerability+Detection&author=Ceka,+I.&author=Qiao,+F.&author=Dey,+A.&author=Valechia,+A.&author=Kaiser,+G.E.&author=Ray,+B.&publication_year=2024&journal=arXiv&doi=10.48550/arXiv.2412.12039)] [[CrossRef](https://doi.org/10.48550/arXiv.2412.12039)]
32.   Chen, L.; Ding, X.; Emani, M.K.; Vanderbruggen, T.; Lin, P.H.; Liao, C. Data Race Detection Using Large Language Models. In Proceedings of the SC ’23 Workshops of the International Conference on High Performance Computing, Network, Storage, and Analysis, Denver, CO, USA, 12–17 December 2023. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Data+Race+Detection+Using+Large+Language+Models&conference=Proceedings+of+the+SC+%E2%80%9923+Workshops+of+the+International+Conference+on+High+Performance+Computing,+Network,+Storage,+and+Analysis&author=Chen,+L.&author=Ding,+X.&author=Emani,+M.K.&author=Vanderbruggen,+T.&author=Lin,+P.H.&author=Liao,+C.&publication_year=2023)]
33.   Li, H.; Hao, Y.; Qian, Z. Assisting Static Analysis with Large Language Models: A ChatGPT Experiment. In Proceedings of the 31st ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering, San Francisco, CA, USA, 3–9 December 2023. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Assisting+Static+Analysis+with+Large+Language+Models:+A+ChatGPT+Experiment&conference=Proceedings+of+the+31st+ACM+Joint+European+Software+Engineering+Conference+and+Symposium+on+the+Foundations+of+Software+Engineering&author=Li,+H.&author=Hao,+Y.&author=Qian,+Z.&publication_year=2023)]
34.   Wang, C.; Gao, Y.; Zhang, W.; Liu, X.; Shi, Q.; Zhang, X. LLMSA: A Compositional Neuro-Symbolic Approach to Compilation-free and Customizable Static Analysis. arXiv**2024**, arXiv:2412.14399. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=LLMSA:+A+Compositional+Neuro-Symbolic+Approach+to+Compilation-free+and+Customizable+Static+Analysis&author=Wang,+C.&author=Gao,+Y.&author=Zhang,+W.&author=Liu,+X.&author=Shi,+Q.&author=Zhang,+X.&publication_year=2024&journal=arXiv)]
35.   Gumilar, K.E.; Wardhana, M.P.; Akbar, M.I.A.; Putra, A.S.; Banjarnahor, D.P.; Mulyana, R.S.; Fatati, I.; Yu, Z.Y.; Hsu, Y.C.; Dachlan, E.G.; et al. Artificial intelligence-large language models (AI-LLMs) for reliable and accurate cardiotocography (CTG) interpretation in obstetric practice. Comput. Struct. Biotechnol. J.**2024**, 27, 1140–1147. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Artificial+intelligence-large+language+models+(AI-LLMs)+for+reliable+and+accurate+cardiotocography+(CTG)+interpretation+in+obstetric+practice&author=Gumilar,+K.E.&author=Wardhana,+M.P.&author=Akbar,+M.I.A.&author=Putra,+A.S.&author=Banjarnahor,+D.P.&author=Mulyana,+R.S.&author=Fatati,+I.&author=Yu,+Z.Y.&author=Hsu,+Y.C.&author=Dachlan,+E.G.&author=et+al.&publication_year=2024&journal=Comput.+Struct.+Biotechnol.+J.&volume=27&pages=1140%E2%80%931147&doi=10.1016/j.csbj.2025.03.026)] [[CrossRef](https://doi.org/10.1016/j.csbj.2025.03.026)]
36.   Steenhoek, B.; Sivaraman, K.; Gonzalez, R.S.; Mohylevskyy, Y.; Moghaddam, R.Z.; Le, W. Closing the Gap: A User Study on the Real-World Usefulness of AI-Powered Vulnerability Detection & Repair in the IDE. In Proceedings of the IEEE/ACM 47th International Conference on Software Engineering, Ottawa, ON, Canada, 26 April–6 May 2025; pp. 2650–2662. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Closing+the+Gap:+A+User+Study+on+the+Real-World+Usefulness+of+AI-Powered+Vulnerability+Detection+%2526+Repair+in+the+IDE&conference=Proceedings+of+the+IEEE/ACM+47th+International+Conference+on+Software+Engineering&author=Steenhoek,+B.&author=Sivaraman,+K.&author=Gonzalez,+R.S.&author=Mohylevskyy,+Y.&author=Moghaddam,+R.Z.&author=Le,+W.&publication_year=2025&pages=2650%E2%80%932662)]
37.   Wang, C.; Zhang, W.; Su, Z.; Xu, X.; Xie, X.; Zhang, X. LLMDFA: Analyzing dataflow in code with large language models. In Proceedings of the 38th International Conference on Neural Information Processing Systems (NIPS ’24), Red Hook, NY, USA, 10–15 December 2024. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=LLMDFA:+Analyzing+dataflow+in+code+with+large+language+models&conference=Proceedings+of+the+38th+International+Conference+on+Neural+Information+Processing+Systems+(NIPS+%E2%80%9924)&author=Wang,+C.&author=Zhang,+W.&author=Su,+Z.&author=Xu,+X.&author=Xie,+X.&author=Zhang,+X.&publication_year=2024)]
38.   Shim, J.; Mahmud, Q.I.; Jannesari, A. Data Race Satisfiability on Array Elements. In Proceedings of the International Workshop on OpenMP, Charlotte, NC, USA, 1–3 October 2025; pp. 114–132. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Data+Race+Satisfiability+on+Array+Elements&conference=Proceedings+of+the+International+Workshop+on+OpenMP&author=Shim,+J.&author=Mahmud,+Q.I.&author=Jannesari,+A.&publication_year=2025&pages=114%E2%80%93132)]
39.   Li, Y.; Meng, R.; Duck, G.J. Large Language Model Powered Symbolic Execution. Proc. ACM Program. Lang.**2025**, 9, 3148–3176. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Large+Language+Model+Powered+Symbolic+Execution&author=Li,+Y.&author=Meng,+R.&author=Duck,+G.J.&publication_year=2025&journal=Proc.+ACM+Program.+Lang.&volume=9&pages=3148%E2%80%933176&doi=10.1145/3763163)] [[CrossRef](https://doi.org/10.1145/3763163)]
40.   Wang, W.; Liu, K.; Chen, A.R.; Li, G.; Jin, Z.; Huang, G.; Ma, L. Python Symbolic Execution with LLM-powered Code Generation. arXiv**2024**, arXiv:2409.09271. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Python+Symbolic+Execution+with+LLM-powered+Code+Generation&author=Wang,+W.&author=Liu,+K.&author=Chen,+A.R.&author=Li,+G.&author=Jin,+Z.&author=Huang,+G.&author=Ma,+L.&publication_year=2024&journal=arXiv&doi=10.48550/arXiv.2409.09271)] [[CrossRef](https://doi.org/10.48550/arXiv.2409.09271)]
41.   Wang, H.; Ye, G.; Tang, Z.; Tan, S.H.; Huang, S.; Fang, D.; Feng, Y.; Bian, L.; Wang, Z. Combining Graph-Based Learning with Automated Data Collection for Code Vulnerability Detection. IEEE Trans. Inf. Forensics Secur.**2021**, 16, 1943–1958. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Combining+Graph-Based+Learning+with+Automated+Data+Collection+for+Code+Vulnerability+Detection&author=Wang,+H.&author=Ye,+G.&author=Tang,+Z.&author=Tan,+S.H.&author=Huang,+S.&author=Fang,+D.&author=Feng,+Y.&author=Bian,+L.&author=Wang,+Z.&publication_year=2021&journal=IEEE+Trans.+Inf.+Forensics+Secur.&volume=16&pages=1943%E2%80%931958&doi=10.1109/TIFS.2020.3044773)] [[CrossRef](https://doi.org/10.1109/TIFS.2020.3044773)]
42.   Guo, D.; Ren, S.; Lu, S.; Feng, Z.; Tang, D.; Liu, S.; Zhou, L.; Duan, N.; Yin, J.; Jiang, D.; et al. GraphCodeBERT: Pre-training Code Representations with Data Flow. In Proceedings of the International Conference on Learning Representations (ICLR 2021), Virtual, 3–7 May 2021. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=GraphCodeBERT:+Pre-training+Code+Representations+with+Data+Flow&conference=Proceedings+of+the+International+Conference+on+Learning+Representations+(ICLR+2021)&author=Guo,+D.&author=Ren,+S.&author=Lu,+S.&author=Feng,+Z.&author=Tang,+D.&author=Liu,+S.&author=Zhou,+L.&author=Duan,+N.&author=Yin,+J.&author=Jiang,+D.&author=et+al.&publication_year=2021)]
43.   Wang, Y.; Wang, W.; Joty, S.R.; Hoi, S.C.H. CodeT5: Identifier-aware Unified Pre-trained Encoder-Decoder Models for Code Understanding and Generation. In Proceedings of the EMNLP. Association for Computational Linguistics, Virtual, 7–11 November 2021; pp. 8696–8708. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=CodeT5:+Identifier-aware+Unified+Pre-trained+Encoder-Decoder+Models+for+Code+Understanding+and+Generation&conference=Proceedings+of+the+EMNLP.+Association+for+Computational+Linguistics&author=Wang,+Y.&author=Wang,+W.&author=Joty,+S.R.&author=Hoi,+S.C.H.&publication_year=2021&pages=8696%E2%80%938708)]
44.   Nguyen, V.A.; Nguyen, D.Q.; Nguyen, V.; Le, T.; Tran, Q.H.; Phung, D. ReGVD: Revisiting graph neural networks for vulnerability detection. In Proceedings of the ACM/IEEE 44th International Conference on Software Engineering: Companion Proceedings (ICSE ’22), New York, NY, USA, 22–27 May 2022; pp. 178–182. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=ReGVD:+Revisiting+graph+neural+networks+for+vulnerability+detection&conference=Proceedings+of+the+ACM/IEEE+44th+International+Conference+on+Software+Engineering:+Companion+Proceedings+(ICSE+%E2%80%9922)&author=Nguyen,+V.A.&author=Nguyen,+D.Q.&author=Nguyen,+V.&author=Le,+T.&author=Tran,+Q.H.&author=Phung,+D.&publication_year=2022&pages=178%E2%80%93182&doi=10.1145/3510454.3516865)] [[CrossRef](https://doi.org/10.1145/3510454.3516865)]
45.   Jiang, X.; Wu, L.; Sun, S.; Li, J.; Xue, J.; Wang, Y.; Wu, T.; Liu, M. Investigating Large Language Models for Code Vulnerability Detection: An Experimental Study. arXiv**2024**, arXiv:2412.18260. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Investigating+Large+Language+Models+for+Code+Vulnerability+Detection:+An+Experimental+Study&author=Jiang,+X.&author=Wu,+L.&author=Sun,+S.&author=Li,+J.&author=Xue,+J.&author=Wang,+Y.&author=Wu,+T.&author=Liu,+M.&publication_year=2024&journal=arXiv&doi=10.48550/arXiv.2412.18260)] [[CrossRef](https://doi.org/10.48550/arXiv.2412.18260)]
46.   Cai, Y.; Zhu, B.; Meng, R.; Yun, H.; He, L.; Su, P.; Liang, B. Detecting concurrency memory corruption vulnerabilities. In Proceedings of the 2019 27th ACM Joint Meeting on European Software Engineering Conference and Symposium on the Foundations of Software Engineering (ESEC/FSE 2019), New York, NY, USA, 26–30 August 2019; pp. 706–717. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Detecting+concurrency+memory+corruption+vulnerabilities&conference=Proceedings+of+the+2019+27th+ACM+Joint+Meeting+on+European+Software+Engineering+Conference+and+Symposium+on+the+Foundations+of+Software+Engineering+(ESEC/FSE+2019)&author=Cai,+Y.&author=Zhu,+B.&author=Meng,+R.&author=Yun,+H.&author=He,+L.&author=Su,+P.&author=Liang,+B.&publication_year=2019&pages=706%E2%80%93717&doi=10.1145/3338906.3338927)] [[CrossRef](https://doi.org/10.1145/3338906.3338927)]
47.   Meta Platforms, Inc. Infer Static Analyzer. [EB/OL]. 2025. Available online: [https://fbinfer.com/](https://fbinfer.com/) (accessed on 4 July 2025).
48.   MathWorks. Polyspace Static Analysis Tool. In Polyspace Products Provide Static Analysis and Code Verification for C, C++, and Ada Code; The MathWorks, Inc.: Natick, MA, USA, 2025. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Polyspace+Static+Analysis+Tool&author=MathWorks&publication_year=2025)]
49.   GitHub; OpenAI; Microsoft. GitHub Copilot: Your AI Pair Programmer. AI-Powered Code Completion and Chat Assistant with Agent Mode. 2021. Available online: [https://github.com/features/copilot](https://github.com/features/copilot) (accessed on 1 December 2025).
50.   Nehru. AI Code Inspector. Automated Code Debug Tool with LangGraph and Ollama. 2025. Available online: [https://github.com/nehru/ai-code-inspector](https://github.com/nehru/ai-code-inspector) (accessed on 1 December 2025).
51.   NVD. CVE-2023-31083. 2023. Available online: [https://nvd.nist.gov/vuln/detail/CVE-2023-31083](https://nvd.nist.gov/vuln/detail/CVE-2023-31083) (accessed on 1 December 2025).
52.   NVD. CVE-2024-42111. 2024. Available online: [https://nvd.nist.gov/vuln/detail/CVE-2024-42111](https://nvd.nist.gov/vuln/detail/CVE-2024-42111) (accessed on 1 December 2025).
53.   NVD. CVE-2024-44941. 2024. Available online: [https://nvd.nist.gov/vuln/detail/CVE-2024-44941](https://nvd.nist.gov/vuln/detail/CVE-2024-44941) (accessed on 1 December 2025).
54.   NVD. CVE-2024-49903. 2024. Available online: [https://nvd.nist.gov/vuln/detail/CVE-2024-49903](https://nvd.nist.gov/vuln/detail/CVE-2024-49903) (accessed on 1 December 2025).
55.   NVD. CVE-2024-50125. 2024. Available online: [https://nvd.nist.gov/vuln/detail/CVE-2024-50125](https://nvd.nist.gov/vuln/detail/CVE-2024-50125) (accessed on 1 December 2025).
56.   NVD. CVE-2024-57900. 2024. Available online: [https://nvd.nist.gov/vuln/detail/CVE-2024-57900](https://nvd.nist.gov/vuln/detail/CVE-2024-57900) (accessed on 1 December 2025).
57.   Yuan, T.; Li, G.; Lu, J.; Liu, C.; Li, L.; Xue, J. GoBench: A benchmark suite of real-world go concurrency bugs. In Proceedings of the 2021 IEEE/ACM International Symposium on Code Generation and Optimization (CGO ’21), Virtual, 27 February–3 March 2021; pp. 187–199. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=GoBench:+A+benchmark+suite+of+real-world+go+concurrency+bugs&conference=Proceedings+of+the+2021+IEEE/ACM+International+Symposium+on+Code+Generation+and+Optimization+(CGO+%E2%80%9921)&author=Yuan,+T.&author=Li,+G.&author=Lu,+J.&author=Liu,+C.&author=Li,+L.&author=Xue,+J.&publication_year=2021&pages=187%E2%80%93199&doi=10.1109/CGO51591.2021.9370317)] [[CrossRef](https://doi.org/10.1109/CGO51591.2021.9370317)]
58.   Yamaguchi, F.; Golde, N.; Arp, D.; Rieck, K. Modeling and Discovering Vulnerabilities with Code Property Graphs. In Proceedings of the 2014 IEEE Symposium on Security and Privacy, San Jose, CA, USA, 18–21 May 2014; pp. 590–604. [[Google Scholar](https://scholar.google.com/scholar_lookup?title=Modeling+and+Discovering+Vulnerabilities+with+Code+Property+Graphs&conference=Proceedings+of+the+2014+IEEE+Symposium+on+Security+and+Privacy&author=Yamaguchi,+F.&author=Golde,+N.&author=Arp,+D.&author=Rieck,+K.&publication_year=2014&pages=590%E2%80%93604)]
59.   GitHub. CodeQL Documentation. Available online: [https://codeql.github.com/docs/](https://codeql.github.com/docs/) (accessed on 1 December 2025).

**Figure 1.** The workflow of ConSynergy.

[![Image 8: Futureinternet 17 00578 g001](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g001.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g001.png)

**Figure 2.** Ablation experiment results on three subsets of the DeepRace dataset using GPT-4o.

[![Image 9: Futureinternet 17 00578 g002](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g002.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g002.png)

**Figure 3.** The architecture of ConSynergy+. While our main experimental results are based on the linear pipeline, this enhanced design incorporates Multi-Agent Negotiation and SMT Feedback Loops to address chain dependence. A preliminary evaluation of this enhanced design is presented in [Section 5.1](https://www.mdpi.com/1999-5903/17/12/578#sec5dot1-futureinternet-17-00578).

[![Image 10: Futureinternet 17 00578 g003](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g003.png)](https://www.mdpi.com/futureinternet/futureinternet-17-00578/article_deploy/html/images/futureinternet-17-00578-g003.png)

**Table 1.** Performance Comparison of ConSynergy with Different LLMs on Concurrency Bug Datasets.

| Dataset | Phase | GPT-4o | Claude-3.5-Sonnet | Gemini-2.5-Pro |
| --- | --- | --- | --- | --- |
| P | R | F 1 | P | R | F 1 | P | R | F 1 |
| Juliet | Extract & Slice | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Data Flow | 1.000 | 0.935 | 0.919 | 1.000 | 0.941 | 0.970 | 0.980 | 0.924 | 0.948 |
| SMT | 0.886 | 0.903 | 0.857 | 0.944 | 0.808 | 0.829 | 0.949 | 0.735 | 0.829 |
| Detect | 0.798 | 0.832 | 0.814 | 0.874 | 0.739 | 0.776 | 0.873 | 0.852 | 0.716 |
| DataRaceBench | Extract & Slice | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Data Flow | 0.929 | 0.944 | 0.971 | 0.947 | 0.947 | 0.947 | 0.944 | 0.982 | 0.895 |
| SMT | 0.878 | 0.889 | 0.857 | 0.882 | 0.883 | 0.857 | 0.857 | 0.940 | 0.851 |
| Detect | 0.844 | 0.804 | 0.786 | 0.882 | 0.722 | 0.816 | 0.766 | 0.835 | 0.801 |

**Table 2.** Comparative experimental results with baseline models.

| Model | Dataset | TP/TN/FP/FN | Acc | P | R | F 1 |
| --- | --- | --- | --- | --- | --- | --- |
| CodeBERT | DB | 15/7/9/0 | 0.710 | 0.625 | **1.000** | 0.769 |
|  | DP | 0/635/0/630 | 0.502 | 0.000 | 0.000 | 0.000 |
|  | DO1 | 390/342/97/37 | **0.845** | 0.801 | 0.913 | 0.853 |
|  | DO2 | 67/136/16/64 | 0.717 | 0.807 | 0.511 | 0.626 |
|  | Average | – | 0.694 | 0.558 | 0.606 | 0.562 |
| GraphCodeBERT | DB | 0/16/0/15 | 0.516 | 0.000 | 0.000 | 0.000 |
|  | DP | 630/0/635/0 | 0.498 | 0.498 | **1.000** | 0.665 |
|  | DO1 | 427/0/439/0 | 0.493 | 0.493 | **1.000** | 0.660 |
|  | DO2 | 131/0/152/0 | 0.463 | 0.463 | **1.000** | 0.633 |
|  | Average | – | 0.493 | 0.363 | 0.750 | 0.490 |
| CodeT5 | DB | 15/7/9/0 | 0.710 | 0.625 | **1.000** | 0.769 |
|  | DP | 505/122/513/125 | 0.496 | 0.496 | 0.802 | 0.613 |
|  | DO1 | 406/324/115/21 | 0.843 | 0.779 | 0.951 | **0.857** |
|  | DO2 | 99/126/26/32 | 0.795 | 0.792 | 0.756 | 0.773 |
|  | Average | – | 0.711 | 0.673 | 0.877 | 0.753 |
| Devign | DB | 13/6/10/2 | 0.613 | 0.565 | 0.867 | 0.684 |
|  | DP | 563/78/557/67 | 0.507 | 0.503 | 0.894 | 0.643 |
|  | DO1 | 365/358/81/62 | 0.835 | 0.818 | 0.855 | 0.836 |
|  | DO2 | 99/117/35/32 | 0.763 | 0.739 | 0.756 | 0.747 |
|  | Average | – | 0.679 | 0.656 | 0.843 | 0.728 |
| ReGVD | DB | 15/10/6/0 | 0.806 | 0.714 | **1.000** | 0.833 |
|  | DP | 440/197/438/190 | 0.504 | 0.501 | 0.698 | 0.584 |
|  | DO1 | 348/353/86/79 | 0.809 | 0.802 | 0.815 | 0.808 |
|  | DO2 | 99/117/35/32 | 0.763 | 0.739 | 0.756 | 0.747 |
|  | Average | – | 0.721 | 0.689 | 0.817 | 0.743 |
| Zero-Shot | DB | 101/22/79/1 | 0.606 | 0.561 | 0.990 | 0.716 |
|  | DP | 661/7/628/19 | 0.508 | 0.513 | **0.972** | 0.671 |
|  | DO1 | 416/12/425/7 | 0.498 | 0.495 | **0.983** | 0.658 |
|  | DO2 | 129/1/151/2 | 0.459 | 0.461 | **0.985** | 0.628 |
|  | Average | – | 0.518 | 0.507 | **0.983** | 0.668 |
| **Our Work** | DB | 15/11/5/0 | **0.839** | **0.750** | **1.000** | **0.857** |
|  | DP | 550/375/260/80 | **0.731** | **0.697** | 0.873 | **0.764** |
|  | DO1 | 304/415/24/123 | 0.830 | **0.927** | 0.712 | 0.805 |
|  | DO2 | 118/130/22/13 | **0.876** | **0.843** | 0.901 | **0.871** |
|  | Average | – | **0.819** | **0.800** | 0.871 | **0.824** |

**Table 3.** Time overhead comparison of various methods.

| Method | Training Time | Inference Time | Total Time |
| --- | --- | --- | --- |
| CodeBERT | 22 min 18 s | 5 s | 22 min 23 s |
| GraphCodeBERT | 22 min 27 s | 5 s | 22 min 32 s |
| CodeT5 | 41 min 56 s | 6 s | 42 min 02 s |
| Devign | 11 min 19 s | 1 s | 11 min 20 s |
| ReGVD | 33 min 32 s | 3 s | 33 min 35 s |
| **Our Work** | N/A | 15 s | **15 s** |

**Table 4.** Detection results on real-world vulnerabilities: Comparison with Static Tools and LLM Agents.

| CVE ID | Component | Infer | Polyspace | Copilot | AI-Code-Inspector | Ours | Our Time (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CVE-2009-3547[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | FN | FN | ✓ | ✓ | ✓ | 13 |
| CVE-2011-2183[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | FN | failed | ✓ | ✓ | ✓ | 18 |
| CVE-2013-1792[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | ✓ | failed | ✓ | FN | FN | 16 |
| CVE-2015-7550[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | ✓ | FN | ✓ | ✓ | ✓ | 21 |
| CVE-2016-1972[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Firefox | FN | ✓ | ✓ | FN | ✓ | 15 |
| CVE-2016-1973[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Firefox | ✓ | failed | ✓ | FN | ✓ | 15 |
| CVE-2016-7911[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | FN | ✓ | FN | ✓ | ✓ | 12 |
| CVE-2016-9806[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | ✓ | ✓ | ✓ | ✓ | ✓ | 16 |
| CVE-2017-6346[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | ✓ | failed | ✓ | FN | FN | 25 |
| CVE-2017-15265[[46](https://www.mdpi.com/1999-5903/17/12/578#B46-futureinternet-17-00578)] | Linux kernel | FN | failed | FN | FN | ✓ | 15 |
| CVE-2023-31083 [[51](https://www.mdpi.com/1999-5903/17/12/578#B51-futureinternet-17-00578)] | Linux kernel | failed | failed | ✓ | ✓ | ✓ | 28 |
| CVE-2024-42111 [[52](https://www.mdpi.com/1999-5903/17/12/578#B52-futureinternet-17-00578)] | Linux kernel | failed | failed | FN | ✓ | ✓ | 34 |
| CVE-2024-44941 [[53](https://www.mdpi.com/1999-5903/17/12/578#B53-futureinternet-17-00578)] | Linux kernel | failed | failed | ✓ | ✓ | ✓ | 22 |
| CVE-2024-49903 [[54](https://www.mdpi.com/1999-5903/17/12/578#B54-futureinternet-17-00578)] | Linux kernel | failed | failed | FN | FN | ✓ | 31 |
| CVE-2024-50125 [[55](https://www.mdpi.com/1999-5903/17/12/578#B55-futureinternet-17-00578)] | Linux kernel | failed | failed | ✓ | FN | ✓ | 29 |
| CVE-2024-57900 [[56](https://www.mdpi.com/1999-5903/17/12/578#B56-futureinternet-17-00578)] | Linux kernel | failed | failed | ✓ | FN | ✓ | 26 |

Note: ✓ = Detected; FN = False Negative (Missed); failed = Tool crash/internal error. Copilot and ai-code-inspector were tested using deepseek-r1:latest via Ollama. Time overhead comparison (avg): Infer < 1 s, Polyspace ≈ 11 s, Ours ≈ 21 s, Copilot ≈ 60 s, ai-code-inspector ≈ 92 s.

**Table 5.** Performance comparison on SV-COMP ConcurrencySafety benchmark.

| Method | TP | TN | FP | FN | N/A | Acc | P | R | F 1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Infer | 79 | 61 | 34 | 18 | 8 | 0.729 | 0.699 | 0.814 | 0.752 |
| Polyspace | 57 | 56 | 34 | 10 | 43 | 0.720 | 0.626 | 0.851 | 0.722 |
| GPT-4o | 83 | 37 | 63 | 17 | 0 | 0.600 | 0.568 | 0.830 | 0.675 |
| Claude-3.5-Sonnet | 87 | 51 | 49 | 13 | 0 | 0.690 | 0.640 | 0.870 | 0.737 |
| Gemini-2.5-Pro | 85 | 48 | 52 | 15 | 0 | 0.665 | 0.620 | 0.850 | 0.717 |
| **Our Work** | **88** | **85** | **15** | **12** | **0** | **0.865** | **0.854** | **0.880** | **0.867** |

**Table 6.** Experimental results on GoBench dataset.

| Category | TP | FP | FN | P | R | F 1 |
| --- | --- | --- | --- | --- | --- | --- |
| GOREAL | 16 | 4 | 4 | 0.800 | 0.800 | 0.800 |
| GOKER | 17 | 1 | 3 | 0.944 | 0.850 | 0.895 |
| Total | 33 | 5 | 7 | 0.868 | 0.825 | 0.846 |

**Table 7.** Effectiveness of ConSynergy+ mechanisms on 15 hard failure cases.

| Failure Type | Count | Mechanism Applied | Successfully Resolved |
| --- | --- | --- | --- |
| Missing Dependency | 5 | Multi-Agent Negotiation | 4 (80%) |
| Imprecise Constraint | 7 | SMT Feedback Loop | 5 (71%) |
| Total | 12 | Combined | 9 (75%) |

**Table 8.** Comparison of Baseline vs. RAG-Augmented Slicing on Sample

SV-COMP/queue.c
.

| Feature | Baseline Slicing | RAG-Augmented Slicing |
| --- | --- | --- |
| Context | Standard instructions | Standard + Ad-hoc Sync Rule |
| Output | Missed writer of dequeue_flag | Included t1’s flag update logic |
| Outcome | Repair Failed (Unreachable Path) | Repair Success |

**Table 9.** Resource Profiling: Benchmarks vs. SQLite Core Modules (Avg. per Slice).

| Metric | Standard Benchmarks | SQLite Modules | Primary Bottleneck |
| --- | --- | --- | --- |
| Source Scale | ∼200 LOC | ∼10,000 LOC | - |
| Slicing Time | 3.2 s | 14.2 s | Macro Expansion & Repair |
| Peak Memory | ∼105 MB | ∼320 MB | AST Parsing (Clang) |
| LLM Inference | 9.1 s | 21.5 s | CoT Generation |

**Disclaimer/Publisher’s Note:** The statements, opinions and data contained in all publications are solely those of the individual author(s) and contributor(s) and not of MDPI and/or the editor(s). MDPI and/or the editor(s) disclaim responsibility for any injury to people or property resulting from any ideas, methods, instructions or products referred to in the content.

© 2025 by the authors. Licensee MDPI, Basel, Switzerland. This article is an open access article distributed under the terms and conditions of the Creative Commons Attribution (CC BY) license ([https://creativecommons.org/licenses/by/4.0/](https://creativecommons.org/licenses/by/4.0/)).