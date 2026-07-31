---
title: "CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"
type: source
created: "2026-07-29T16:51:18.213440"
source: "https://arxiv.org/html/2401.01571v1"
word_count: 12806
tags: [research-source, web]
anchor_id: "dcbedd491"
---
Xiaoheng Xie, Gang Fan, Xiaojun Lin, Ang Zhou, Shijie Li, Xunjin Zheng, Yinan Liang, Yu Zhang, 

Na Yu, Haokun Li, Xinyu Chen, Yingzhuang Chen, Yi Zhen, Dejun Dong, Xianjin Fu, 

Jinzhou Su, Fuxiong Pan, Pengshuai Luo, Youzheng Feng, Ruoxiang Hu, Jing Fan, 

Jinguo Zhou, Xiao Xiao, Peng Di 
Ant Group, China

###### Abstract

In the domain of large-scale software development, the demands for dynamic and multifaceted static code analysis exceed the capabilities of traditional tools. To bridge this gap, we present CodeFuse-Query, a system that redefines static code analysis through the fusion of Domain Optimized System Design and Logic Oriented Computation Design.

CodeFuse-Query reimagines code analysis as a data computation task, support scanning over 10 billion lines of code daily and more than 300 different tasks. It optimizes resource utilization, prioritizes data reusability, applies incremental code extraction, and introduces tasks types specially for Code Change, underscoring its domain-optimized design. The system’s logic-oriented facet employs Datalog, utilizing a unique two-tiered schema, COREF, to convert source code into data facts. Through Gödel, a distinctive language, CodeFuse-Query enables formulation of complex tasks as logical expressions, harnessing Datalog’s declarative prowess.

This paper provides empirical evidence of CodeFuse-Query’s transformative approach, demonstrating its robustness, scalability, and efficiency. We also highlight its real-world impact and diverse applications, emphasizing its potential to reshape the landscape of static code analysis in the context of large-scale software development.Furthermore, in the spirit of collaboration and advancing the field, our project is open-sourced and the repository is available for public access 1 1 1[https://github.com/codefuse-ai/CodeFuse-Query](https://github.com/codefuse-ai/CodeFuse-Query).

## 1 Introduction

In the realm of large-scale software development within large organizations, , there’s a burgeoning need for adaptable and scalable static code analysis systems [[23](https://arxiv.org/html/2401.01571v1/#bib.bib23)]. Traditional static analysis tools, such as Clang Static Analyzer (CSA) and PMD, have served well in checking programming rules and style issues[[1](https://arxiv.org/html/2401.01571v1/#bib.bib1), [7](https://arxiv.org/html/2401.01571v1/#bib.bib7)]. Their specific scope often limits both flexibility and scalability, making them less equipped to cater to the diverse and ever-changing demands of modern software development in such organizations.

In large organizations, the requirements for static code analysis can greatly diversify. Beyond the traditional use of finding bugs, needs may extend to multi-language code metric analysis for R&D efficiency, compliance algorithm monitoring for legal adherence, and extracting code features for constructing attack denominators during network attack and defense exercises. These distinct needs, when coupled with the computational resource constraints typical in large organizations, pose a significant challenge.

To address this, we have designed and built CodeFuse-Query within an organization that hosts over ten thousand developers. CodeFuse-Query pioneers a data-centric approach to traditional code analysis, transforming it into a data computation task. CodeFuse-Query already supports over three hundred unique static analysis tasks and is used in more than thirty different scenarios. Moreover, it supports nine different programming and configuration languages. Impressively, it manages a workload of approximately 300,000 2 2 2 All system metrics are scaled by a random factor ranging from 0.1 to 10, thus preserving generality without compromising confidentiality. tasks per day and scans over ten billion lines of code daily.

The success of CodeFuse-Query derives from two foundational design principles: Domain Optimized System Design and Logic Oriented Computation Design. Under the principle of Domain Optimized System Design, CodeFuse-Query tailors a solution precisely attuned to the requirements of large-scale static code analysis. The system introduces dedicated task types specifically designed for ”Code Change” analysis, acknowledging the constant, incremental evolution of codebases. Alongside, it incorporates a resource-aware scheduling approach, efficiently utilizing computational resources and prioritizing data reusability in response to the computationally intensive nature of static code analysis tasks. Furthermore, CodeFuse-Query aligns with the incremental nature of software development by implementing an incremental code extraction strategy. This strategy adeptly manages the minute, yet constant changes that occur in large, evolving codebases, ensuring accurate, up-to-date analysis without redundant computational expenditure. These domain-specific design choices render CodeFuse-Query a high-performance, easily extendable platform with a minimal learning curve.

In terms of Logic Oriented Computation Design, CodeFuse-Query introduces an innovative method in data computation, adopting Datalog as the principal computational model. Central to this approach is the implementation of a two-tiered schema, COREF, a two-tiered schema designed to transmute source code into data facts. Building on this foundation, we have devised a distinctive language, Gödel, employs the declarative power intrinsic to Datalog, providing a user-oriented interface for formulating complex code analysis tasks as logical expressions. The practical proficiency of CodeFuse-Query is empirically confirmed through its successful application to nine different programming and configuration languages.

CodeFuse-Query marks a paradigm shift in static analysis, meeting domain-specific requirements while accommodating large-scale software development dynamics. We argue that CodeFuse-Query, with its fresh approach to static code analysis, paves a promising path for managing the escalating complexity and diversity of large-scale software development. The paper’s primary contributions are:

1.   1.Innovative Computation Approach with CodeFuse-Query: The paper presents CodeFuse-Query, a system that transforms computation approach with its domain-optimized and logic-oriented design. Using Datalog, CodeFuse-Query transforms source code into data facts through a two-tiered schema, COREF, and a user-friendly language, Gödel, which simplifies complex tasks. 
2.   2.Empirical Evidence for CodeFuse-Query’s Design: Our design of CodeFuse-Query is supported by empirical evidence. We present tests and evaluations that provide insights into CodeFuse-Query’s robustness, scalability, and efficiency, validating its effectiveness in large-scale static analysis. 
3.   3.Real-world Impact and Applications of CodeFuse-Query:CodeFuse-Query has practical applications. The paper presents use cases, such as generating Business Intelligence (BI) from code data and analyzing training data for large language models (LLMs). It also highlights CodeFuse-Query’s integration across nine different programming and configuration languages. 

In the subsequent sections of this paper, we explore CodeFuse-Query’s design philosophy and architecture in depth, discussing our technical decisions, highlighting its strengths, addressing its limitations, and presenting a rigorous empirical performance assessment.

## 2 Background and Challenge

The practice of CodeFuse-Query, our dedicated static analysis system, grapples with a myriad of challenges in real-world scenarios and applications.

As a significant contributor in this field, we tackle all issues encompassed under static analysis. These tasks demonstrate considerable diversity in their nature and requirements. For instance, tasks can range from ad-hoc requests for a BI report summarizing the current status of all software repositories, to stringent code gate checks for program rules and standards, to comprehensive security vulnerability assessments across a program and its dependencies, to fully automated, incremental code change impact analyses that necessitate absolute precision. This wide-ranging nature of tasks, each with its unique domain, performance requirement, and automation level, leads us to our first challenge—Problem Complexity and Dynamism (Complexity Challenge).

Our second challenge, Diversity of Analysis Targets (Diversity Challenge), arises from the broad spectrum of products in our organization, each encompassing unique programs such as backend and frontend components, mobile clients, and mini apps. This diversity also pertains to the multitude of programming languages and corresponding frameworks in use, each often augmented with specific libraries to enhance development and code maintainability. We encounter various frontend and backend frameworks, coupled with diverse middleware solutions for tasks like messaging, caching, or database interaction. The core challenge is the development of an analysis platform capable of seamlessly handling this extensive heterogeneity, providing accurate insights irrespective of the language or framework utilized.

The third challenge, Scalability and Speed (Efficiency Challenge), emerges from the tremendous volume of pre-existing code and the fast-paced generation of new code. For example, within our organization, we have gathered billions of lines of code, with new additions exceeding 100k lines daily. As CodeFuse-Query is the platform tasked with analyzing a significant portion of this vast codebase, it is essential that our system and procedures are designed for efficient scalability. This includes the capacity not only to manage billions of lines of code but also to process and incorporate new code swiftly, thus ensuring our analysis stays updated with the latest developments.

The fourth challenge, Resource Constraints and Variability (Resource Challenge), arises from the high computational demands of static analysis due to path explosion. Deep analyses ideally require unlimited resources for accuracy, yet real-world constraints exist. Static analysis projects often compete with other high-value projects, emphasizing return on investment (ROI). In large organizations like ours, resources are centrally managed and shared among applications with diverse priorities, requiring a static analysis platform that performs consistently despite resource fluctuations. We offer various computation options, each with unique advantages and limitations, complicating resource selection. The challenge involves optimizing the use of these resources for the static analysis platform amidst resource constraints and variability.

Maintaining a static analysis platform like CodeFuse-Query is challenging as codebase complexity grows, emphasizing the need for Evolutionary Maintenance (Maintenance Challenge). The platform must be easily updatable, extendable, and debuggable, while accommodating changes in software paradigms, new languages, and evolving coding practices. Updating CodeFuse-Query for new language syntax, expanding its algorithms for new programming constructs, or rectifying bugs are all part of the challenge. Limited resources for internal platforms, prioritizing outward-facing products, compound this challenge, necessitating an ’easy to maintain’ design. Without careful management, technical debt can accumulate[[38](https://arxiv.org/html/2401.01571v1/#bib.bib38)], hampering platform evolution and maintenance. The Challenge therefore spans technical, operational, and strategic resource allocation aspects, all critical for managing a large-scale static code analysis platform efficiently.

## 3 Domain Optimized System Design

The overarching design goal of CodeFuse-Query is to establish a large-scale code analysis platform that is high-performance, highly reusable, easy to extend, and has a low learning curve. In the following sections, we will lay out our design principles in more detail, describe the features of CodeFuse-Query, and discuss our system architecture.

### 3.1 Design Principles

Principle of Domain-Integrated Design (PICD): This principle emphasizes incorporating domain-specific features into system design, especially when tackling the inherent Complexity and Diversity Challenge. Instead of a universal approach, PICD focuses on the unique characteristics and needs of code analysis tasks. Crucially, PICD recognizes the key role of Code Change in system analysis and partitions the code analysis process into two steps—Extraction and Query, balancing detail richness and storage efficiency. By following the PICD, we devise a system specialized for code analysis tasks, enhancing efficiency and effectiveness. This principle ensures the system is prepared to address code analysis complexities from the design phase.

Principle of Maximal Data Reusability (PMDR): Our system is meticulously engineered to optimize data reuse across the entire processing chain—from the initiation of user-created queries to the culmination of query results, encompassing all intermediate outputs, directly addressing the Efficiency Challenge. The Proxy layer reuses results through caching, the Data Sentinel employs data from the Facts DB to transform full extractions into incremental ones, and the Analysis Node accelerates repeated analyses of the same repository by utilizing in-memory data. Consequently, this approach significantly speeds up the analysis and data extraction processes for code changes.

Principle of Computation Optimization (PCO): Considering the computational demands of large-scale code analysis and the performance sensitivity of various code analysis tasks, our system addresses both the Complexity and Efficiency Challenges. The implementations feature strategies such as an extract-query design and the use of fixed-point computation to boost efficiency. Additionally, the framework is designed to reduce system overhead during query execution.

Principle of Resilience Through Redundancy (PRTR): Our system acknowledges failure as inherent in complex systems, particularly those dependent on multiple components and services, addressing the Maintenance Challenge. As opposed to treating failure as an anomaly, we consider it the norm, building a system that anticipates and handles potential failures, ensuring resilience and uninterrupted operation. The PRTR directs the development of proactive system failure strategies, such as internal retries in the executor, rescheduling tasks to stronger resources, and deploying redundancies to mitigate single points of failure.

Principle of Dynamic Resource Allocation (PDRA): Our system is architected to adeptly adjust to changing workloads, which could cause load imbalances across system components, directly addressing the Resource and Efficiency Challenges. PDRA emphasizes dynamic allocation of computational resources to high-load tasks, requiring efficient component decoupling and utilization of complex resource distributions. This principle includes separating extraction from querying, and decoupling read operations from write ones, ensuring optimal elasticity and resource usage, allowing the system to adapt to workload variations and maintain high performance. By employing the Principle of Dynamic Resource Allocation, our system can adjust to fluctuating workloads while ensuring efficient resource use, maintaining steady performance, and preventing resource wastage.

### 3.2 System Interface

CodeFuse-Query leverages the query language Gödel (Definition 3.2), empowering developers to articulate intricate code analysis needs. The query language includes operators like pattern matching, code structure, and code similarity, enabling precise information retrieval criteria specification.

Our system offers operations segmented into Extraction, Analysis, and Scanning functionalities. The extract() operation assembles the code data model, with the output known as the facts DB, formatted as COREF (Definition 3.1). The analysis() operation performs advanced code data analysis based on the user-input query (Section 3.2.1), the specified code file or repository URL, and its version identifier. For new projects, Analysis operations start with a full extraction to construct the facts DB. The scan() operations are designed to detect and extract code features and structures matching defined patterns, applicable to single code files or entire repositories.

While building the facts DB, CodeFuse-Query checks existing facts DB snapshots for a matching version. It incrementally constructs model parts by comparing file differences and code dependencies against a baseline snapshot. Each different version extraction creates a new snapshot. Different code repository versions can be extracted concurrently. Within the same repository for the same data version, only one extraction task will exist, ensured by database row-level locking.

#### 3.2.1 Terminology

We introduce a methodology that partitions static analysis into two separate processes: Extraction and Querying. The central concept of ”Extraction Result” is defined as the vital information extracted from the source code and subsequently transformed into a structured data model. To facilitate this, we have developed a new programming language, Gödel(Definition 3.2). This language, recognized for its simplicity and accessibility, allows developers, even those unfamiliar with static analysis, to quickly grasp its usage. Scripts written in Gödel, known as ”Queries”, equip users with a powerful tool for conducting comprehensive analysis of the modeled data.

Definition 3.1 (COREF) A comprehensive representation scheme for code data, employing a two-tiered data modeling approach. This methodology accurately captures the complex structure and semantics of code, facilitating effective analysis (Section 4.1).

Definition 3.2 (Gödel) A Domain-Specific Language (DSL) tailored for defining and executing code analysis. Gödel also serves as a foundational computational engine. Built on the principles of Datalog, it adheres to the same computational model as a typical Datalog program (Section 4.3).

#### 3.2.2 Analysis Task Structure

Our system integrates various task types for code analysis, each tailored to specific needs and contexts.

The Full Repository Analysis (FRA) is the first type, involving a thorough examination of the entire code repository as a single unit. When building the code database, we consider file interconnections. FRA forms the basis for all other tasks and is invaluable for large-scale repository analysis to extract metrics or perform ad hoc scans.

Code changes are integral to software development, impacting areas like security, risk management, and productivity. As such, our system accommodates this aspect with two task types dedicated to code change level analysis, enhancing system efficiency and meeting certain time constraints. The first is Incremental Full Repository Analysis (IFRA). We handle the incremental phase during the database creation, generating a corresponding database incrementally when a code change occurs. This approach enables faster, more efficient full database analysis. The second is Delta Code Analysis (DCA), which targets only the altered files instead of the whole repository. For example, when identifying functions impacted by a code change, DCA analyzes all functions in the modified files, while IFRA considers all functions in the repository.

![Image 1: Refer to caption](https://arxiv.org/html/2401.01571v1/x1.png)

Figure 1: The Architecture of CodeFuse-Query

### 3.3 System Architecture

CodeFuse-Query utilizes a service-oriented architecture, achieving clean decoupling among system components. Figure 1 shows that CodeFuse-Query is composed of four layers: the access layer, coordinator layer, worker layer, and storage layer.

The Access layer includes stateless proxies acting as user endpoints. These proxies operate concurrently to handle client requests, distribute them to the right processing units, and consolidate partial analysis results before returning them to clients. These proxies also cache metadata and analysis results. The metadata validates task legitimacy, such as verifying code file existence. Caching partial analysis results prevents redundant analyses, particularly beneficial in daily CI/CD gatekeeping tasks. This approach presents several advantages. Firstly, it enables early rejection of failed verification requests, reducing load on other system components. Secondly, it lessens overhead from repeated analysis and code modeling. Thirdly, it cuts down the number of routing hops for requests, decreasing request processing latency.

The Coordinator layer manages system status, maintains metadata, and oversees task processing. This layer houses three components, each with specific responsibilities:

1.   1.Analysis Coordinator: This component supervises Analysis node status, load balancing, task splitting and aggregation, and task execution status. It optimizes task distribution across nodes and monitors progress. Before task assignment, the scheduler scrutinizes the query, traces its execution plan to include dependent data, and checks for unchanged files. If no unchanged files are present, DCA, IFRA, and FRA results will align. Using this information, the scheduler decides based on the query’s unchanged file dependencies. For dependencies on unchanged files, the scheduler can transform an FRA task into an IFRA task, using analyzed data and preventing redundant processing. Simultaneously, the system estimates computational costs based on the programming language, code lines, and repository size. This estimation optimizes large-scale task resource allocation, enhancing performance. 
2.   2.Data Sentinel: This component manages all code facts DB metadata, such as versions, code repository addresses, and commit IDs. It schedules code modeling, code feature extraction, and manages task status. It also ensures balanced data distribution across clusters, especially for hot data, and synchronizes Extractor node work. Our system efficiently handles code changes. It performs a full COREF construction for new repositories, and incrementally updates the database for subsequent code modifications. This approach lightens extraction node loads, reduces extraction time, and minimizes disk I/O. 
3.   3.Cluster Monitor: This component monitors cluster status, tracking metrics like memory and CPU usage. It scales clusters dynamically during high workloads. Each component has multiple instances considered equal, and the Cluster Monitor consistently checks their status. Replicas take over failed components. These components are vital for task management, fault tolerance, load balancing, and scalability. 

Worker layer is responsible for executing the actual computational tasks. The worker nodes are stateless, meaning they retrieve read-only copies of the data to perform tasks and do not require any dependencies. This approach offers several benefits, such as being the ability to elastically scale any high-load nodes, typically those handling computationally intensive tasks. It also enables resource isolation to meet the varying QoS requirements of different tasks. We have two types of worker nodes: extractor nodes and analysis nodes. The implementation of both types of worker nodes is consistent, as they possess the capabilities for both modeling and analysis. This design allows for seamless transformation of extractor nodes into analysis nodes.

Storage layer in CodeFuse-Query is responsible for persisting system status, metadata, and code facts DB. The system utilizes the RDBMS to store the status and metadata of various components. Considering the storage format for our code facts db(SQLITE[[26](https://arxiv.org/html/2401.01571v1/#bib.bib26)]) and the large volume of data involved, we employ an object storage service. For efficient code data analysis in CodeFuse-Query, we place particular emphasis on real-time analysis. DataSentinel disperses hot data to worker nodes, reducing the need for frequent reads from the object storage service. Additionally, we deploy analysis and computation tasks directly on the nodes storing the data, employing a Data-Driven Computing approach as much as possible.

![Image 2: Refer to caption](https://arxiv.org/html/2401.01571v1/x2.png)

Figure 2: CodeFuse-Query worker layer, which executes queries on a distributed cluster of VMs

### 3.4 The CodeFuse-Query Runtime

The CodeFuse-Query Runtime component, shown in Figure 2, manages query execution, code modeling, and feature extraction. Applications sent to the Runtime are denoted as jobs, each subdivided into stages. A stage signifies a job fragment, like a reading stage for reading files or data exchanges, ending in data exchange or final result. Stages in CodeFuse-Query Runtime are block-oriented, with the next stage starting after the preceding stage concludes, allowing fault tolerance via stage replaying. The Runtime supports multiple concurrent jobs.

The Runtime uses a Driver for scheduling, query optimization, and data alignment. A Driver controls multiple Executors, each handling data scanning, manipulation, and result generation. Executors perform various operations such as Gödel script computation, source code modeling, feature extraction, and User-Defined Functions (UDFs). Executors, being multi-threaded, incorporate task scheduling and thread pooling, facilitating parallel execution of independent tasks. Tasks that need exclusive resources are queued.

The structured approach of the CodeFuse-Query Runtime shapes the system’s computational design for code analysis. Through its strategic stages and concurrent job handling, CodeFuse-Query enables efficient, fault-tolerant processing. The next section will detail these design elements, outlining the computational process that bolsters our large-scale code analysis system.

## 4 Logic-Oriented Computation Design

![Image 3: Refer to caption](https://arxiv.org/html/2401.01571v1/x3.png)

Figure 3: The Computation Design

The heart of CodeFuse-Query’s runtime engine is its logic-oriented computational design, which is crucial for efficiently analyzing vast volumes of source code. This section details the design elements for large-scale code analysis.

Figure[3](https://arxiv.org/html/2401.01571v1/#S4.F3 "Figure 3 ‣ 4 Logic-Oriented Computation Design ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") provides a comprehensive overview of the computational process, which begins with the interpretation of user queries into a Gödel program and the extraction of source code facts into a database. The runtime of our system then executes the program to produce the analysis results. The computational process comprises the following steps:

1.   1.Users write queries in Gödel. These queries are interpreted by the system and turned into a comprehensive Gödel program. This program includes the analysis algorithm library, user query-derived custom code, and the Tier-2 COREF model, also in Gödel. 
2.   2.After the program code is prepared, our system generates an execution plan from the Gödel program. This plan encapsulates the computational relationships among facts, leading to the final facts. We then apply optimization techniques to enhance the plan’s efficiency. Not all facts require reasoning, offering significant optimization potential. For instance, we can reduce a plan from 2832 computations to just 17. 
3.   3.After optimization, we compile the execution plan into an executable binary. By integrating the extracted facts from the source, we engage in a logical reasoning process to execute it, culminating in the production of results. 

Subsequent subsections delve deeper into the design of the underlying computational model, datalog, the two-tiered data modeling approach, and the DSL, Gödel, used to frame the computation.

### 4.1 Underlying Computation Model: Datalog

Gödel, a programming language for formulating the computation of CodeFuse-Query, is fundamentally built upon Datalog[[19](https://arxiv.org/html/2401.01571v1/#bib.bib19)], a declarative logic language[[25](https://arxiv.org/html/2401.01571v1/#bib.bib25)] that abstracts complex computations, permitting users to specify their requirements without fretting over execution minutiae. Datalog’s human-friendly syntax mirrors pseudo code, facilitating easy writing and maintenance. Moreover, its capabilities in handling complex queries, recursion, and logical reasoning make it suitable for static code analysis.

Consider an illustrative Datalog program that computes ancestor-descendant relationships of classes, using predicates parent and ancestorclass. The rules are defined as follows:

parent(a, b) :- class(a),
                extends(a, b),
                class(b).
ancestorclass(a, b) :- parent(a, b).
ancestorclass(a, c) :- parent(a, b),
                        ancestorclass(b, c).

Datalog’s computation model is a specialized relational algebra variant, enabling logical computations among facts and supporting recursive computation[[15](https://arxiv.org/html/2401.01571v1/#bib.bib15)], a requisite for many static code analysis tasks[[14](https://arxiv.org/html/2401.01571v1/#bib.bib14)].

Datalog’s computational prowess, harnessed by Gödel, is rooted in several key attributes. It leverages optimization algorithms to streamline execution, ensures program termination to prevent infinite loops, operates set-oriented computations for efficiency, and handles complex queries and recursive computations proficiently. In practice, we use Soufflé[[28](https://arxiv.org/html/2401.01571v1/#bib.bib28)] as the Datalog engine for Gödel. Other available engines include \mu Z[[27](https://arxiv.org/html/2401.01571v1/#bib.bib27)] and DDlog[[30](https://arxiv.org/html/2401.01571v1/#bib.bib30)]. While Datalog serves as the computational core of Gödel, our DSL extends it with higher-level features. Further details on the enhancements provided by Gödel will be explored in Section[4.3](https://arxiv.org/html/2401.01571v1/#S4.SS3 "4.3 Formulating the Computation in Gödel ‣ 4 Logic-Oriented Computation Design ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations").

### 4.2 Code Modeling and Extraction

Our system is underpinned by a data-centric approach, with the comprehensive schema, COREF, playing a critical role in the modeling of source code. COREF encapsulates both the syntactic structure and the semantic information intrinsic to the code.

COREF provides a suite of common code facts for analysis, including elements drawn from standard source code representations such as Abstract Syntax Trees (AST), Control Flow Graphs (CFG), Abstract Semantic Graphs (ASG), and Program Dependency Graphs (PDG). These elements deliver insights into syntax, control flow, semantics, and dependencies within the code, thereby establishing a robust foundation of standard code facts for users to analyze and query.

This proactive approach to data retention allows us to confront two major challenges in code analysis: the Complexity Challenge, and the Diversity Challenge. By extracting the necessary data on-demand, COREF supports a broad spectrum of analyses.Despite the vast array of information in the source code, storing all data in a database is not practical. However, our ”Two-Tiered Modeling” technique circumvents this issue, successfully storing all relevant code information at a reasonable cost.

#### 4.2.1 Two-tiered Data Modelling

Figure[3](https://arxiv.org/html/2401.01571v1/#S4.F3 "Figure 3 ‣ 4 Logic-Oriented Computation Design ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") depicts our data modeling process. The initial step is the extraction of source code facts, stored in a local database, represented by our Tier 1 model extraction, comprising roughly a hundred tables per programming language. An explicit E-R diagram for Java is available in the appendix[D](https://arxiv.org/html/2401.01571v1/#A4 "Appendix D Representative ER/Class diagram ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations").

The Tier 1 model is designed primarily to store facts in the most compact form, not for direct user querying. This focus on efficiency prevents duplicate information storage and enables recomputation of other necessary facts. Thus, the database is designed for efficient persistent storage. For example, facts for analyzing a typical Java repository with about 1M lines of code can be stored in just around 720MB in the database. For comparison, precomputing and expanding all the facts for a typical Java repository would take around four hours and 3.1GB of disk space. The Tier 2 model is where user interaction mainly occurs, providing facts ready for querying. Typical facts, like a class’s qualified name, are calculated by analyzing multiple tables from the Tier 1 facts. The synthesis of information occurs dynamically at execution time, with Tier 2 facts accessible as if precomputed. Essentially, Tier 2 facts are computed as needed, providing on-demand access to complex data relationships. In Datalog terms, our Tier 1 model is similar to the ”Extensional Database” or EDB[[35](https://arxiv.org/html/2401.01571v1/#bib.bib35)], containing ground facts available before computation. The Tier 2 schema, in Gödel, is the ”Intensional Database” or IDB, consisting of derived facts, emerging from the reasoning process applied to EDB facts.

In conclusion, our two-tiered approach, with user-specific queries, allows us to interconnect all data and encapsulate all static analysis tasks as Datalog computation tasks. This approach provides an efficient method for managing and analyzing source code information. Refer to Appendix[H](https://arxiv.org/html/2401.01571v1/#A8 "Appendix H Code Model Statistics ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") for an overview of our current data modeling status.

#### 4.2.2 Language-Specific Fact Extraction

For construct language facts, our primary strategy is language-specific fact extraction. We create unique extractors and apply a distinct COREF schema for each language. This approach deviates from Universal Abstract Syntax Trees (UASTs) and Intermediate Representations (IRs), which aim for a singular representation across all languages. However, our method retains the crucial language grammar details, which are vital for many applications. Constructing a parser in its native language ensures optimal compatibility and ease. This strategy facilitates a scalable, standardized engineering process that can be applied to multiple languages. Each language necessitates a unique extractor, contributing to significant engineering work. Appendix[H](https://arxiv.org/html/2401.01571v1/#A8 "Appendix H Code Model Statistics ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") details the node count for nine programming or configuration languages we have supported, illustrating our efforts.

For every language we deal with, we employ a strategy that designs our parsers to operate independently of the build process. Our extractors are engineered to function independently of any build processes, such as Maven for Java or Bazel for C++. This strategic choice, driven by the need to address the Maintenance Challenge, is based on the observation that build processes can be unreliable and brittle, and maintaining them can pose significant challenges, especially in large organizations. By distancing ourselves from these processes, we enhance system maintainability and ease debugging. This approach contrasts with tools like CodeQL[[13](https://arxiv.org/html/2401.01571v1/#bib.bib13)][[2](https://arxiv.org/html/2401.01571v1/#bib.bib2)], which depend on build systems to capture accurate source code and compilation information. To better illustrate our point, we draw a comparison with CodeQL in section[5.1](https://arxiv.org/html/2401.01571v1/#S5.SS1 "5.1 Comparison of CodeFuse-Query and CodeQL ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), outlining the differences in our strategies. However, it’s worth noting that this method might lead to the loss of some information, especially for languages in the C family that have a dedicated preprocessing stage. In such scenarios, we consider the use of fuzzy parsing techniques to bridge the information gap.

It’s important to highlight that while our modeling and extraction processes are language-specific, queries are not. This design allows us to query and analyze facts across different languages effortlessly, addressing the Diversity Challenge.

### 4.3 Formulating the Computation in Gödel

We have developed Gödel, a Domain-Specific Language (DSL), specifically tailored for articulating code analysis computations. Gödel’s primary design goals are twofold: 1) to provide a user-friendly interface enabling users to query and compute facts easily, addressing Complexity and Diversity Challenge) to implement an efficient and maintainable approach capable of handling the high volume and continue changing of tier-2 modeling. Ultimately, a Gödel program will be compiled into a Datalog program, which is then transformed into an execution plan and executable.

While this paper does not explore the comprehensive design and implementation details of Gödel, it underscores several key design choices that exemplify the vital role Gödel plays in large-scale code analysis.

#### 4.3.1 A SQL-like Interface Coupled with Rust-like Constructs

In Gödel’s design, we merge two distinctive strategies. The first caters to common use cases such as querying facts with light analysis and manipulation, for which we offer a SQL-like query interface to minimize the learning curve. We provide examples in Appendix[F](https://arxiv.org/html/2401.01571v1/#A6 "Appendix F Example Query Scripts ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), for further reference.

However, SQL is known to be challenging to maintain when the analysis method is highly complex (citation needed). For instance, we have queries that span over 700 lines of script code. In such scenarios, we shift the language to a Rust-like code that includes high-level features such as Structs, Functions, and Types, which are leveraged to write intricate algorithms. Intriguingly, in Gödel’s DSL design, these two methods, despite their differences, can coexist within one script. This hybrid approach accommodates a broad spectrum of tasks, from lightweight operations like querying a class name to intricate algorithms such as customized dataflow analysis, effectively addressing both the Complexity and Diversity Challenge as well as the Maintenance Challenge.

#### 4.3.2 Rich and High-level Program Features

Gödel provides a rich set of high-level features, enhancing the process of complex code analysis. Rather than just being a Datalog reiteration, it is a specialized language for code analysis and modeling, combining Datalog’s computational power with a more expressive and user-friendly interface.

Gödel excels in abstracting complex logic into understandable structures, simplifying the expression of intricate algorithms and addressing the increasing complexity challenge often encountered in traditional Datalog. Unlike traditional Datalog, which offers limited data types, Gödel has a robust type system that allows for complex data type definitions and enforces strict type checks, enhancing expressiveness and data integrity. Gödel’s modularity facilitates code reuse, readability, and maintenance by partitioning programs into distinct modules. This stands in contrast to the monolithic structure common in traditional Datalog programs. Additionally, Gödel includes control structures such as recursion, conditional statements, and looping constructs. These features, which can be transformed into corresponding Datalog semantics, expand Gödel’s versatility while preserving Datalog’s computational efficiency. Gödel also incorporates UDFs and foreign functions, making it a Turing-complete language and enhancing its adaptability and flexibility for specific computational tasks.

In practical applications, using Gödel can lead to a minimum of 50% reduction in source code lines compared to Soufflé, resulting in code that is not only more maintainable but also easier to comprehend.

#### 4.3.3 Utilizing Common Algorithms via Gödel Library

Gödel integrates a robust Common Algorithm Library, housing various predefined and user-defined modules. This code repository encourages reusability and enhances computational efficiency. The library contains frequently utilized static analysis algorithms like control flow analysis, escape analysis, dataflow analyses, and live variable analysis. Users can readily use these predefined algorithms, bypassing the need for reimplementation. The library also supports user-defined modules, facilitating customization per project needs. For instance, a user might create a custom taint analysis algorithm, package it as a module, and reuse it in multiple projects. The Gödel compiler is optimized for this modularity, effectively executing these libraries and ensuring efficient translation of high-level Gödel code into Datalog programs.

### 4.4 Optimizations and Opportunities

The resource-intensive nature of static code analysis necessitates strategic optimization to conserve CPU and memory utilization. Gödel, designed with a focus on efficiency, introduces dual-level optimization techniques: one intrinsic to the Gödel platform, and the other targeting the Datalog computation process. Both these strategies jointly address Efficiency Challenge, critical to large-scale code analysis. Gödel programs are convertible into execution plans, which distill complex computations into a streamlined process, providing a platform for optimization. Application of sophisticated optimization algorithms[[14](https://arxiv.org/html/2401.01571v1/#bib.bib14)] can drastically decrease the complexity of standard queries. As illustrated in Figure[3](https://arxiv.org/html/2401.01571v1/#S4.F3 "Figure 3 ‣ 4 Logic-Oriented Computation Design ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), the implementation of these algorithms can reduce an analysis from 2832 computation nodes to a mere 17, without compromising the results.

Beyond this program-level optimization, Gödel’s architecture also enables system-level enhancements. The system can cache ”hot” facts—data points that are frequently computed and accessed—thereby curbing the redundant computation of repetitive facts. Moreover, Gödel’s design allows for proactive computation, where the system can anticipate and calculate certain facts before a query is initiated, based on usage pattern analysis. This preemptive approach bolsters the system’s overall efficiency, ensuring it can adeptly handle large-scale code analysis tasks with optimized resource utilization.

## 5 Evaluation

In this section, we present a detailed evaluation of our system’s performance in executing code analysis tasks. We specifically measure the impact of code volume on computing efficiency by handling files with varying sizes, and we assess query execution by considering database size and query complexity as principal variables. This comprehensive evaluation is organized around three key aspects, each aimed at scrutinizing a critical component of system performance. These include comparative testing with CodeQL, the efficiency of our task design and scheduling strategies, and the design of our system for reusability.

The findings from these investigations will shed light on our system’s operational efficiency, scalability, and potential bottlenecks, providing a foundation for targeted enhancements.

### 5.1 Comparison of CodeFuse-Query and CodeQL

In tool-level, CodeFuse-Query’s approach aligns closely with the methodology employed by CodeQL[[2](https://arxiv.org/html/2401.01571v1/#bib.bib2)], the state-of-the-art. In this evaluation, our focus is on this tool-level comparison rather than a system-wide analysis.

The aim of this exercise is to evaluate and compare the efficiency and precision of CodeFuse-Query and CodeQL on metrics such as Success Rate, Data Transformation Time, Query Time, and Query Results. This evaluation also accentuates CodeFuse-Query’s unique independent-from-build methodology.

Our evaluation used a diverse dataset of 50 open-source repositories (Appendix [C](https://arxiv.org/html/2401.01571v1/#A3 "Appendix C Repositories URLs in Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")) chosen randomly from GitHub, covering Java and Python languages with distinct code transformation needs. CodeQL requires Java pre-compilation but not Python. Tests were conducted on a MacBook Air Apple M1, 16GB memory, and an 8-core CPU to ensure fair comparison. The process involved measuring data extraction time for both CodeFuse-Query and CodeQL, including Java’s compilation time. This was followed by running representative queries on the data and recording their execution time. System resource usage, such as CPU and memory, was also tracked for further efficiency analysis.

#### 5.1.1 Result Analysis and Conclusions

An analysis of 35 open-source Java repositories revealed a stark disparity in success rates between CodeFuse-Query and CodeQL. The non-compilation extraction methodology employed by CodeFuse-Query yielded a 100% success rate, a notable contrast to the 28.5% achieved by CodeQL in its auto-compile mode necessitated by its compile-time nature (Table [1](https://arxiv.org/html/2401.01571v1/#S5.T1 "Table 1 ‣ 5.1.1 Result Analysis and Conclusions ‣ 5.1 Comparison of CodeFuse-Query and CodeQL ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")). In the context of Python, where both tools employ non-compilation extraction, parity was observed with a 100% success rate.

Insightful revelations arise from Table [2](https://arxiv.org/html/2401.01571v1/#S5.T2 "Table 2 ‣ 5.1.1 Result Analysis and Conclusions ‣ 5.1 Comparison of CodeFuse-Query and CodeQL ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"). In the realm of Java extraction, CodeQL’s extraction time extended to 5.66 times that of CodeFuse-Query due to the mandatory compilation step. Although the resulting database size for CodeFuse-Query was 1.17 times larger, its memory footprint was 4.65 times that of CodeQL. In Python extraction, CodeQL’s time efficiency was superior, but it generated a database 2.62 times larger and consumed 1.46 times more memory than CodeFuse-Query.

A comparative analysis of query performance (Table[3](https://arxiv.org/html/2401.01571v1/#S5.T3 "Table 3 ‣ 5.1.1 Result Analysis and Conclusions ‣ 5.1 Comparison of CodeFuse-Query and CodeQL ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), detailed in Appendix[G](https://arxiv.org/html/2401.01571v1/#A7 "Appendix G Comparative Results of Querying Performance ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")) indicated that, for Java, the average query time for CodeFuse-Query was 1.4 times that of CodeQL, but CodeQL consumed 2.63 times more memory. For Python, CodeQL’s average query time and memory usage were 1.72 and 9.68 times that of CodeFuse-Query, respectively.

In conclusion, while CodeFuse-Query’s extraction and query capabilities align closely with those of CodeQL (Table [2](https://arxiv.org/html/2401.01571v1/#S5.T2 "Table 2 ‣ 5.1.1 Result Analysis and Conclusions ‣ 5.1 Comparison of CodeFuse-Query and CodeQL ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), [3](https://arxiv.org/html/2401.01571v1/#S5.T3 "Table 3 ‣ 5.1.1 Result Analysis and Conclusions ‣ 5.1 Comparison of CodeFuse-Query and CodeQL ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")), CodeFuse-Query’s build-independent design offers distinct advantages, particularly in terms of success rate. This is crucial considering our objective of analyzing a multitude of repositories and integrating with diverse systems.

Table 1: Comparison of Repository Analysis Success Rates

Table 2: Code Extraction Performance Comparison

Table 3: Comparative Results of Querying Performance

### 5.2 Evaluating the Efficiency Designs

Our evaluation aims to showcase the efficiency and adaptability of our system in managing extensive and varied modifications across large codebases, to assess the performance enhancements brought about by three specific mechanisms: DCA Task, IFRA Task, and Dedicated Long-run Queueing.

For the evaluation of IFRA and DCA Task mechanisms, we have designed a controlled, local experiment, which simulates the environment in which our system operates, allowing us to isolate specific variables and assess the performance of these two mechanisms in handling changes in the codebase.

On the other hand, to evaluate the Dedicated Long-run Queueing mechanism, we employ a different approach. We record tasks from the live system and replay them multiple times under various conditions. This approach allows us to observe the scheduling mechanism’s effectiveness in a real-world setting. By replaying the same tasks multiple times, we can assess the consistency of the system’s performance and its ability to optimize overall end-to-end time.

#### 5.2.1 The Efficacy of the IFRA, FRA task design

We conducted an experiment involving 10 large-scale applications. These applications spanned code sizes ranging from 100,000 to 2,000,000 lines of code (LOC). For each application, we selected a subset of 10 commits to evaluate the extraction performance of both the FRA task and the IFRA task. We then compared the maximum memory usage and time consumption for both methods. The experimental setup was a machine equipped with 16GB of memory and a Mac M2 Pro CPU. To eliminate language-specific variations, our focus was exclusively on applications written in Java.

Please refer to Table [5](https://arxiv.org/html/2401.01571v1/#S5.T5 "Table 5 ‣ 5.2.3 The Efficacy for handling High-Duration Tasks ‣ 5.2 Evaluating the Efficiency Designs ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") for a detailed comparison of the maximum memory usage and time consumption for both the FRA and the IFRA for each of the ten selected applications.

Our results indicate a trend of increasing extraction time for the IFRA extraction as the size of the codebase expands, suggesting potential scalability challenges. Despite this, the IFRA achieves a significant reduction in average extraction time of all 10 apps from 233.28s to 41.58s, which - at average 82.2% reduction compared with the baseline, while App10 reaches 88.1%, and approximately 60\% for applications with fewer than 20,000 LOC. These findings suggest that the IFRA is better suited to larger repositories, while its advantages may not be as pronounced in smaller repositories. This is the rationale behind our strategy to selectively enable the IFRA for certain repositories and not universally across all.

Moreover, the IFRA task demonstrates its advantages in memory-constrained environments. Our data shows an average 84.4% reduction in average memory usage across all applications compared to FRA’s extraction (baseline). This observation underscores the balance that the IFRA achieves between extraction time and memory efficiency, thus affirming its potential as a valuable alternative to FRA in scenarios with limited system resources.

#### 5.2.2 The Efficacy of the DCA task design

To assess the efficiency of the DCA task methodology, we conducted a comparative analysis with the FRA task implementation across the same set of 140 tasks by analysing the selecting 22 open-source repositories (refer to Table in Appendix [C](https://arxiv.org/html/2401.01571v1/#A3 "Appendix C Repositories URLs in Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") in the DCA task section). As depicted in Table[4](https://arxiv.org/html/2401.01571v1/#S5.T4 "Table 4 ‣ 5.2.3 The Efficacy for handling High-Duration Tasks ‣ 5.2 Evaluating the Efficiency Designs ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), the results were noteworthy: on average, a DCA task necessitated merely 3.67% of the analysis time compared to a FRA task, a figure that underscores the efficiency of the DCA task approach when processing code modifications.

Moreover, the integral role of our scheduler in this process merits attention. Upon determining that a task can be downsized to a DCA task, the scheduler not only conserves substantial system resources but also significantly enhances performance. This decision-making prowess of the scheduler further amplifies the value and efficacy of our system.

#### 5.2.3 The Efficacy for handling High-Duration Tasks

We conducted an experiment analyzing gateway interfaces in a dataset of 4,000 repositories to investigate the effect of task execution time on the overall workflow and to explore optimization strategies. This experiment used real tasks from a live system to ensure the results’ relevance and applicability.

In our workflow, we set a 3,600-second limit for each task’s execution time. Tasks exceeding this limit were termed ’High-Duration Tasks’ (HDTs). Initially, tasks dispatched to CodeFuse-Query without specific strategies resulted in a total execution time of 10,488 seconds for 4,000 tasks, including failed tasks and those that hit the time limit, primarily due to 11 HDTs within the set (see Table [6](https://arxiv.org/html/2401.01571v1/#S5.T6 "Table 6 ‣ 5.2.3 The Efficacy for handling High-Duration Tasks ‣ 5.2 Evaluating the Efficiency Designs ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") for details).

To optimize this, our Analysis Coordinator uses a strategy where HDTs are identified and directed to a separate queue processed by higher-capability machines. This strategic resource allocation notably reduced the total execution time to 4,006 seconds, an efficiency improvement of over 62%. Additionally, this strategy ensured a 100% success rate, demonstrating its effectiveness in managing HDTs.

This experiment underscores the value of strategic task scheduling in handling high computational requirements, providing a basis for further research in this field.

Table 4: Comparison of DCA vs. FRA Tasks on 140 tasks

App Lines of Code (LOC)Execution Time (s)Reduction Memory Used (MB)Reduction
Total Avg Change Base Incr.(Incr. vs Base)Base Incr.(Incr. vs Base)
App 1 109,646 196 54.0 22.1 59.0%9,985 903 90.9%
App 2 122,514 80 67.5 24.5 63.7%9,989 965 90.3%
App 3 125,709 763 62.5 22.5 64.0%10,120 1,056 89.5%
App 4 173,119 27 80.7 22.9 71.6%10,390 1,453 86.0%
App 5 259,204 625 86.0 28.8 66.4%10,564 1,692 83.9%
App 6 264,963 89 127.3 29.1 77.1%9,975 1,586 84.1%
App 7 428,473 75 202.3 35.1 82.6%10,935 1,647 84.9%
App 8 671,469 320 181.5 39.8 78.1%10,590 1,850 82.5%
App 9 944,614 298 300.6 52.0 82.7%12,342 2,702 78.1%
App 10 1,862,273 2,238 1170.5 139.0 88.1%14,296 3,202 77.6%
Avg.496,198 471 233.3 41.6 82.2%10,919 1,706 84.4%

Table 5: Comparison of time and memory usage for version code modeling across 10 applications.

Table 6: Comparison of Scheduling Strategies

### 5.3 Evaluating Reusability Designs

To evaluate our system’s re-usability, we observed our live system for a week as it performed various static code analysis tasks on cached facts DB. These tasks, ranging from security vulnerability to code smell detection, were driven by scripts from the live system, representing real-world usage and offering valuable insights into our data reuse mechanism. This real-time monitoring, as opposed to a simulated experimental setup, provided a practical perspective on the system’s versatility and the data reuse mechanism’s applicability.

#### 5.3.1 Analysis of Results

Table 7: Weekly Statistics of Code Extraction Tasks

(a) Weekly Distribution of Frequent Commits for Whole Version Tasks

(b) Daily Frequency of Queries Mapped to Most Frequent Commits

Table 8: Comparison of Weekly Commit Frequencies and Daily Query Mappings for Whole Version Tasks

Throughout a week of system operations, we collected task and query statistics which are detailed in Appendix [E](https://arxiv.org/html/2401.01571v1/#A5 "Appendix E Statistics of Distinct Queries for Whole Version Tasks Over One Week. ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")’s Table[7](https://arxiv.org/html/2401.01571v1/#S5.T7 "Table 7 ‣ 5.3.1 Analysis of Results ‣ 5.3 Evaluating Reusability Designs ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"). The data revealed that the reuse factor of our cached COREF facts DB averaged around 13. This suggests that each version of the data was repurposed approximately 13 times for different static code analysis tasks.

An interesting observation, however, was that the average reuse factor of query results was considerably lower, at around 1.4 (Table[8](https://arxiv.org/html/2401.01571v1/#S5.T8 "Table 8 ‣ 5.3.1 Analysis of Results ‣ 5.3 Evaluating Reusability Designs ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")). This discrepancy implies that even though the facts DB itself is highly reusable, the demands for the results of specific queries are generally more diverse. However, there were instances where certain query results were shared across multiple tasks, suggesting that there is potential for increased result sharing. One particular pattern we noted was that general, non-application-specific queries, such as the Cyclomatic Complexity metric, were more prone to sharing. This insight indicates that there might be value in bundling these commonly used queries into a ’common solution’ package. This strategy could streamline the code analysis process and further enhance the system’s efficiency.

The variety of code analysis tasks, demonstrated by data in Appendix [E](https://arxiv.org/html/2401.01571v1/#A5 "Appendix E Statistics of Distinct Queries for Whole Version Tasks Over One Week. ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations")’s Table[7](https://arxiv.org/html/2401.01571v1/#S5.T7 "Table 7 ‣ 5.3.1 Analysis of Results ‣ 5.3 Evaluating Reusability Designs ‣ 5 Evaluation ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations"), highlights the versatility of our transformed, cached facts DB. Moreover, the recurrent usage of similar queries by different users indicates a potential efficiency strategy: caching query results to avoid redundant computations. To further streamline the workflow, we might publish critical query results on a dedicated interface, thereby minimizing the need for users to execute common queries, enhancing productivity and making results readily accessible.

## 6 Exploring Applications and Use Cases within a Large-Scale Organization

In this section, we explore the practicality of our advanced, query-focused code analysis system, particularly for large corporations with diverse, complex user requirements.

To illustrate the system’s versatility, we note its extensive operational context. Over 30 teams use this system for more than 110 daily and over 300 annual use cases, as shown partially in table [10](https://arxiv.org/html/2401.01571v1/#A2.T10 "Table 10 ‣ Appendix B Query Script List ‣ CodeFuse-Query: A Data-Centric Static Code Analysis System for Large-Scale Organizations") in the appendix. The system’s resilience and flexibility are evident, handling over 110,000,000 tasks annually. We elucidate the system’s practicality further through four user narratives in the following sections. These narratives will provide insights into the system’s real-world applications, its benefits, and potential future uses.

### 6.1 Change Impact Analysis

In the realm of online services risk management, the ’shift-left’ change impact analysis (CIA)[[12](https://arxiv.org/html/2401.01571v1/#bib.bib12), [29](https://arxiv.org/html/2401.01571v1/#bib.bib29), [11](https://arxiv.org/html/2401.01571v1/#bib.bib11), [16](https://arxiv.org/html/2401.01571v1/#bib.bib16), [17](https://arxiv.org/html/2401.01571v1/#bib.bib17)] has gained importance. CIA scrutinizes code changes to detect potential impacts on services, guiding subsequent actions. The ’shift-left’ approach integrates CIA into the development cycle, facilitating immediate evaluations post-code submission. This necessitates rapid analysis, usually within ten minutes. Our system meets this requirement and integrates effortlessly with other systems. The term ”impact” in CIA is context-dependent. For instance, in a security context, an impact identifies potential vulnerabilities; in selective test execution, it influences the tests initiated. Our system caters to this diversity with Gödel that allows users to customize impact definitions. As an example, a user can define impacts as changes affecting specific database tables, enabling a tailored CIA experience. Incorporating CIA into the development process provides real-time insights for developers. This swift analysis supports informed decisions about code modifications, security patches, and system stability, enhancing the efficiency and effectiveness of the development process.

### 6.2 Data Preparation for training Large Language Models

Large Language Models (LLMs) are gaining popularity in software engineering[[39](https://arxiv.org/html/2401.01571v1/#bib.bib39), [40](https://arxiv.org/html/2401.01571v1/#bib.bib40)], with roles in code generation and analysis[[20](https://arxiv.org/html/2401.01571v1/#bib.bib20)]. The performance and security of these models significantly depend on the quality and diversity of their training data, often comprising billions of code lines. Handling such massive code data, especially with the explosion of coding languages and codebases, is challenging in LLM training. Our query-based system addresses this by efficiently processing and refining vast code data across multiple languages and frameworks. Our system’s robust architecture enables rapid analysis of large code volumes, identifying syntax errors and security vulnerabilities, thereby enhancing data quality. For example, it can swiftly process a multi-terabyte dataset of diverse languages, filter out problematic code, and perform necessary transformations. Besides, our system maintains the model’s security integrity by eliminating common vulnerabilities, like SQL injection flaws in a PHP codebase. It also ensures a balanced code data distribution across various languages and frameworks, counterbalancing any initial bias in the dataset. The scalability of our system makes it adaptable to increasing code data volumes, preparing it for the growing size and complexity of codebases. Hence, our system is not only suited to current LLM training demands but is also equipped for future developments in this field.

### 6.3 Metrics-Driven Approach to Enhance Software Engineering Productivity

We aim to shape a productivity-centric culture within software engineering, focusing on improving R&D productivity by providing developers with actionable insights from their code. These insights include metrics on code quality, volume, style, and error rates, serving as indicators for continuous improvement. Our approach operates at two levels: seasonal and daily. Seasonally, we compile metrics for all developers, encouraging competition and setting performance benchmarks. Daily, we provide data to guide developers towards improved productivity and superior code. A daily report might include an assessment of grammatical changes in the code, offering a refined alternative to traditional lines of code metrics. This report also emphasizes error rates and provides targeted improvement suggestions. Meanwhile, a seasonal report could rank developers based on these metrics, encouraging healthy competition and continuous self-improvement. Our system’s scalability, precision, and capability to handle vast volumes of code distinguish it. It is designed to deliver insights and facilitate improvements, irrespective of the codebase’s size or complexity. Integrating our system into their workflow allows organizations to foster continuous improvement, enhance developer productivity, and improve software product quality.

### 6.4 Ad-hoc Analysis for Large-Scale Codebase Examination

Our query-based code analysis system offers ad-hoc analyses for comprehensive exploration and evaluation of large codebases. This is crucial for granular, one-time examinations of all code repositories. A case in point is the Quality Assurance team managing Aspect-Oriented Programming (AOP) within the organization. Our system’s ad-hoc analysis identifies all set join point values and affected code segments, assisting in controlling join cuts and ensuring AOP quality. Similarly, for a Data Compliance team implementing new privacy regulations, our system conducts a holistic scan of all code repositories, identifying potential non-compliance instances. For architects and technical leads, the ad-hoc analysis aids in architectural exploration, identifying areas for improvement, examining code dependencies, and assessing architectural decision impacts. They can detect architectural drift and understand design modification implications. In large organizations, diverse teams may need insights into coding practices. For instance, a cybersecurity team might scrutinize outdated functions use, while a DevOps team might assess specific deployment methodologies. Our system facilitates extensive ad-hoc analyses within hours, with an option to export results for further examination. This empowers teams to make data-driven decisions, enhance architecture, and align with organizational best practices.

## 7 Related Work

Big Data Processing Frameworks: Big data processing frameworks are pivotal in analyzing large-scale codebases. MapReduce, a programming paradigm designed for processing large-scale data in a distributed environment[[22](https://arxiv.org/html/2401.01571v1/#bib.bib22)], has influenced numerous systems’ design. Hadoop, an open-source framework, facilitates distributed processing of large datasets across hardware clusters[[36](https://arxiv.org/html/2401.01571v1/#bib.bib36)]. It offers a scalable and fault-tolerant infrastructure for data storage and processing. Spark, another distributed data processing framework, is known for high-speed data analytics, employing an in-memory computing model for extensive data analysis[[37](https://arxiv.org/html/2401.01571v1/#bib.bib37)]. Higher-level infrastructures, like Hive[[34](https://arxiv.org/html/2401.01571v1/#bib.bib34)], leverage Hadoop and provide a high-level query language, HiveQL. Hive simplifies data analysis in Hadoop’s HDFS by enabling developers to write queries, which are converted into tasks in MapReduce or Spark for efficient evaluation. In our work, we treat code as a specific data form and have developed a DSL, Gödel, for querying large codebases. As a big data processing framework for static code analysis, our approach could gain from big data processing advancements. Future work could involve exploring efficiency enhancements by integrating big data processing algorithms into our technique

Static Code Analysis Tools: Static code analysis is a technique that analyzes source code and predicts program behavior without executing the program. To meet the diverse requirements of development, researchers and professionals in both academia and industry have developed various tools with distinct features. For example, Static Application Security Testing (SAST) tools such as Coverity [[6](https://arxiv.org/html/2401.01571v1/#bib.bib6)] and Klocwork [[9](https://arxiv.org/html/2401.01571v1/#bib.bib9)] are designed to identify security vulnerabilities in code, which are critical for maintaining software reliability and security. Most of the SAST tools are language-specific, like Clang [[1](https://arxiv.org/html/2401.01571v1/#bib.bib1)], Infer [[18](https://arxiv.org/html/2401.01571v1/#bib.bib18)], and Pinpoint [[33](https://arxiv.org/html/2401.01571v1/#bib.bib33)], which serve as static analyzers for the C family of languages.

In a broader context, tools like SonarQube[[5](https://arxiv.org/html/2401.01571v1/#bib.bib5)] and PMD[[7](https://arxiv.org/html/2401.01571v1/#bib.bib7)] offer comprehensive analysis, support multiple languages and provide extensive checks. Besides, there are tools that target specific features such as visualizing code dependencies (CodeScene [[4](https://arxiv.org/html/2401.01571v1/#bib.bib4)]), enforcing coding standards (StyleCop [[10](https://arxiv.org/html/2401.01571v1/#bib.bib10)]), or managing complex codebases (CodeRush [[3](https://arxiv.org/html/2401.01571v1/#bib.bib3)] and JArchitect [[8](https://arxiv.org/html/2401.01571v1/#bib.bib8)]). These specialized features cater to niche requirements in software development, proving invaluable in specific use cases.

Our work aligns with the emerging concept of a ”static analysis ecosystem,” which refers to the integration of static analysis within the extensive machinery of large-scale software development. Major technology organizations like Google, Microsoft, Facebook, and Amazon have put this concept into practice by developing their own static analysis tools, including Tricorder [[32](https://arxiv.org/html/2401.01571v1/#bib.bib32), [31](https://arxiv.org/html/2401.01571v1/#bib.bib31)], CloudBuild [[24](https://arxiv.org/html/2401.01571v1/#bib.bib24)], and Cloud SAST [[21](https://arxiv.org/html/2401.01571v1/#bib.bib21)]. These tools are designed to address the unique challenges presented by large-scale software development within their respective organizations. Insights derived from these systems have been instrumental in illuminating the challenges and opportunities associated with large-scale static analysis. Our research, like these pioneering works, contributes to this growing field of study by proposing a novel solution to enhance the static analysis ecosystem.

## 8 Conclusion

CodeFuse-Query revolutionizes large-scale static code analysis by leveraging a data computation approach. Drawing from Domain Optimized System Design and Logic Oriented Computation Design principles, it employs resource optimization, unique tasks, and Gödel for robust, scalable, and efficient analysis. CodeFuse-Query’s proven success in handling over ten billion lines of code daily underscores its transformative potential. We also open-source our computation implementation, fostering further research and innovation in this field.

## References

*   [1] Clang static analyzer. [https://clang-analyzer.llvm.org/](https://clang-analyzer.llvm.org/). 
*   [2] Codeql. [https://codeql.github.com/](https://codeql.github.com/). 
*   [3] Coderush: Visual studio productivity tool. [https://www.devexpress.com/products/coderush/](https://www.devexpress.com/products/coderush/). 
*   [4] Codescene code analysis tool. [https://codescene.com/](https://codescene.com/). 
*   [5] Continuous code quality. [https://www.sonarqube.org/](https://www.sonarqube.org/). 
*   [6] Coverity static analysis. [https://www.synopsys.com/software-integrity/static-analysis-tools-sast.html](https://www.synopsys.com/software-integrity/static-analysis-tools-sast.html). 
*   [7] An extensible cross-language static code analyzer. [https://pmd.github.io/](https://pmd.github.io/). 
*   [8] Jarchitect: Manage your technical debt. [http://www.jarchitect.com/](http://www.jarchitect.com/). 
*   [9] Klocwork static code analysis. [https://www.perforce.com/products/klocwork](https://www.perforce.com/products/klocwork). 
*   [10] Stylecop: C# coding style enforcement. [https://github.com/StyleCop/StyleCop](https://github.com/StyleCop/StyleCop). 
*   [11]Acharya, M., and Robinson, B.Practical change impact analysis based on static program slicing for industrial software systems. In Proceedings - International Conference on Software Engineering (New York, NY, USA, may 2011), ACM, pp.746–755. 
*   [12]Arnold, R.S.Software Change Impact Analysis. IEEE Computer Society Press, Washington, DC, USA, 1996. 
*   [13]Avgustinov, P., de Moor, O., Jones, M.P., and Schäfer, M.QL: Object-oriented Queries on Relational Data. In 30th European Conference on Object-Oriented Programming (ECOOP 2016) (Dagstuhl, Germany, 2016), S.Krishnamurthi and B.S. Lerner, Eds., vol.56 of Leibniz International Proceedings in Informatics (LIPIcs), Schloss Dagstuhl – Leibniz-Zentrum für Informatik, pp.2:1–2:25. 
*   [14]Bancilhon, F., Maier, D., Sagiv, Y., and Ullman, J.D.Magic sets and other strange ways to implement logic programs. Proceedings of the fifth ACM SIGACT-SIGMOD symposium on Principles of database systems (1986). 
*   [15]Bancilhon, F., and Ramakrishnan, R.An amateur’s introduction to recursive query processing strategies. SIGMOD Rec. 15, 2 (jun 1986), 16–52. 
*   [16]Cai, H., and Santelices, R.Diver: Precise dynamic impact analysis using dependence-based trace pruning. In ASE 2014 - Proceedings of the 29th ACM/IEEE International Conference on Automated Software Engineering (New York, NY, USA, sep 2014), vol.33, ACM, pp.343–348. 
*   [17]Cai, H., and Thain, D.DistIA: a cost-effective dynamic impact analysis for distributed programs. In Proceedings of the 31st IEEE/ACM International Conference on Automated Software Engineering (New York, NY, USA, aug 2016), ACM, pp.344–355. 
*   [18]Calcagno, C., Distefano, D., Dubreil, J., Gabi, D., Hooimeijer, P., Luca, M., O’Hearn, P., Papakonstantinou, I., Purbrick, J., and Rodriguez, D.Moving fast with software verification. In NASA Formal Methods (Cham, 2015), K.Havelund, G.Holzmann, and R.Joshi, Eds., Springer International Publishing, pp.3–11. 
*   [19]Ceri, S., Gottlob, G., and Tanca, L.What you always wanted to know about Datalog (and never dared to ask). IEEE, 1989. 
*   [20]Chen, B., Zan, D., Zhang, F., Lu, D., Wu, B., Guan, B., Wang, Y., and Lou, J.-G.Large language models meet nl2code: A survey. In ACL 2023 (June 2023). 
*   [21]Christakis, M., Cottenier, T., Filieri, A., Luo, L., Mansur, M.N., Pike, L., Rosner, N., Schäf, M., Sengupta, A., and Visser, W.Input splitting for cloud-based static application security testing platforms. In ESEC/FSE 2022 (2022). 
*   [22]Dean, J., and Ghemawat, S.Mapreduce: Simplified data processing on large clusters. In 6th Symposium on Operating System Design and Implementation (OSDI 2004), San Francisco, California, USA, December 6-8, 2004 (2004), E.A. Brewer and P.Chen, Eds., USENIX Association, pp.137–150. 
*   [23]Distefano, D., Fähndrich, M., Logozzo, F., and O’Hearn, P.W.Scaling static analyses at facebook. Commun. ACM 62, 8 (2019), 62–70. 
*   [24]Esfahani, H., Fietz, J., Ke, Q., Kolomiets, A., Lan, E., Mavrinac, E., Schulte, W., Sanches, N., and Kandula, S.Cloudbuild: Microsoft’s distributed and caching build service. In Proceedings of the 38th International Conference on Software Engineering Companion (New York, NY, USA, 2016), ICSE ’16, Association for Computing Machinery, p.11–20. 
*   [25]Genesereth, M.R., and Ginsberg, M.L.Logic programming. Commun. ACM 28, 9 (sep 1985), 933–941. 
*   [26]Hipp, R.D.SQLite, 2020. 
*   [27]Hoder, K., Hoder, K., Bjørner, N., and De Moura, L.\mu z- an efficient engine for fixed points with constraints. In Lecture Notes in Computer Science (including subseries Lecture Notes in Artificial Intelligence and Lecture Notes in Bioinformatics)—Lect. Notes Comput. Sci. (2011), vol.6806, pp.457–462. 23rd International Conference on Computer Aided Verification, CAV 2011 ; Conference date: 01-07-2011. 
*   [28]Jordan, H., Scholz, B., and Subotić, P.Soufflé: On synthesis of program analyzers. In Computer Aided Verification (Cham, 2016), S.Chaudhuri and A.Farzan, Eds., Springer International Publishing, pp.422–430. 
*   [29]Lehnert, S.A taxonomy for software change impact analysis. In Proceedings of the 12th International Workshop on Principles of Software Evolution and the 7th Annual ERCIM Workshop on Software Evolution (New York, NY, USA, 2011), IWPSE-EVOL ’11, Association for Computing Machinery, p.41–50. 
*   [30]Ryzhyk, L., and Budiu, M.Differential datalog. In 3rd International Workshop on the Resurgence of Datalog in Academia and Industry (2019). 
*   [31]Sadowski, C., Aftandilian, E., Eagle, A., Miller-Cushon, L., and Jaspan, C.Lessons from building static analysis tools at google. Communications of the ACM (CACM) 61 Issue 4 (2018), 58–66. 
*   [32]Sadowski, C., van Gogh, J., Jaspan, C., Soderberg, E., and Winter, C.Tricorder: Building a Program Analysis Ecosystem. 2015 IEEE/ACM 37th IEEE International Conference on Software Engineering (2015), 598–608. 
*   [33]Shi, Q., Xiao, X., Wu, R., Zhou, J., Fan, G., and Zhang, C.Pinpoint: fast and precise sparse value flow analysis for million lines of code. In Proceedings of the 39th ACM SIGPLAN Conference on Programming Language Design and Implementation, PLDI 2018, Philadelphia, PA, USA, June 18-22, 2018 (2018), J.S. Foster and D.Grossman, Eds., ACM, pp.693–706. 
*   [34]Thusoo, A., Sarma, J.S., Jain, N., Shao, Z., Chakka, P., Zhang, N., Antony, S., Liu, H., and Murthy, R.Hive - a petabyte scale data warehouse using hadoop. In 2010 IEEE 26th International Conference on Data Engineering (ICDE 2010) (2010), pp.996–1005. 
*   [35]Ullman, J.D.Principles of Database and Knowledge-Base Systems, Vol. 1. Computer Science Press, Inc., 1989. 
*   [36]White, T.Hadoop - The Definitive Guide: MapReduce for the Cloud. O’Reilly, 2009. 
*   [37]Zaharia, M., Chowdhury, M., Das, T., Dave, A., Ma, J., McCauly, M., Franklin, M.J., Shenker, S., and Stoica, I.Resilient distributed datasets: A fault-tolerant abstraction for in-memory cluster computing. In Proceedings of the 9th USENIX Symposium on Networked Systems Design and Implementation, NSDI 2012, San Jose, CA, USA, April 25-27, 2012 (2012), S.D. Gribble and D.Katabi, Eds., USENIX Association, pp.15–28. 
*   [38]Zazworka, N., Shaw, M.A., Shull, F., and Seaman, C.Investigating the impact of design debt on software quality. In Proceedings of the 2nd Workshop on Managing Technical Debt (New York, NY, USA, 2011), MTD ’11, Association for Computing Machinery, p.17–23. 
*   [39]Zhang, Z., Chen, C., Liu, B., Liao, C., Gong, Z., Yu, H., Li, J., and Wang, R.A survey on language models for code, 2023. 
*   [40]Zheng, Z., Ning, K., Wang, Y., Zhang, J., Zheng, D., Ye, M., and Chen, J.A survey of large language models for code: Evolution, benchmarking, and future trends, 2023. 

## Appendix A Representative Use Cases

Table 9: Representative Use Cases

| Team/Platform Focus | Specific Responsibilities | Code Analysis Capability and System Integration |
| --- | --- | --- |
| R&D Efficiency | Code Metrics Analysis | Supports multi-language code metric analysis. |
| R&D Efficiency | Application Architecture Governance | Provides architectural metric analysis results. |
| Legal Compliance | Compliance Algorithm Monitoring | Analyzes code to detect if the algorithm supports personalized switches. |
| Code Change QA | Intelligent Change Analysis and Release Risk Assessment | Analyzes changed code for interface coverage and impact analysis. |
| Information Flow Analysis | Intelligent Analysis of Single System Information Flow | Maps all parameter relationships, up to upstream and downstream interfaces, which can be used as a base for rule comparison. |
| Gray-Scale Releasing | Automatic Generation of Gray Rules for Business Systems | Analyzes service interface parameter consumption and traceability relationships, aiding in the improvement of gray change lines and overall coverage. |
| App Size Reduction | Reducing the Size of iOS and Android Apps | Analyzes iOS and Android code to identify unused code resources. |
| Mutation Testing | Mutant Parameter Analysis and Static Code Analysis. | Analyzes code to supplement test cases and check test case coverage. |
| Application Security | Online Application Risk Prevention | Analyzes code to detect dangerous functions in the link. |
| Change Risk Assessment Platform | Technical Risk Analysis | Provides metadata information for files including java, xml, properties, etc. |
| QA Data Center for Cloud | Gathering QA-related Data for Cloud Platform | Extracts data models from source code and configuration files. |
| Intelligent Change Analysis | Intelligent Hosting | Evaluates the complexity of change code to judge if the change can be hosted. |
| Intelligent Testing | Code Risk Identification | Provides the source code of the corresponding interface or implementation class function. |
| Information Security Analysis | Data Security Code Interface Scan | Triggers a full-site code interface scan, collecting and summarizing all interfaces (http, tr) and corresponding interface parameters in the code repository. |
| Mini-program Privacy Compliance | Privacy Risk Detection for Mini Programs | Analyzes code to detect incidents that violate privacy rules. |
| Architecture Assets and Governance | Architecture Assets Management and Governance | Identifies the middleware framework information used in applications in batch. |
| Change Impact Analysis | Code Change Impact Analysis | Analyzes changed code to perform code change content analysis and change impact analysis. |
| Network Attack and Defense Exercise | Risk Point Injection Attack | Extracts code features such as classes, methods, variables, etc., to aid in the construction of the attack denominator. |
| Manual Test Case Recommendation | Intelligent Recommendation of Test Cases for Manual Testing | Analyzes changed code to perform code change link analysis and service interface information query. |
| Internal Coding Standards | Internal guidelines established to ensure consistency, readability, and maintainability of code. | Analyzes code by implementing the coding standard checkers. |

## Appendix B Query Script List

Table 10: List of query scripts currently in use.

| Category | Script Name | Programming Languages |
| --- | --- | --- |
| Category 1: Code Measure | Q1 Code Comment Ratio Query | Java, Python, Js/Ts, Go |
| Q2 Code Cyclomatic Complexity Query | Java, Python, Js/Ts, Go |
| Q3 Code AST Query | Java, Python, Js/Ts, Go |
|  | Q4 Code Reusability with Jar Query | Java |
|  | Q5 Code Reusability with Http Api | Java |
|  | Q6 Code Reusability with Rpc Api Query | Java, Xml |
|  | Q7 Code Call Graph Query | Java |
|  | Q8 Auto-generated Code Query | Java, Python, Js/Ts, Go |
| Category 2: Architecture Smell | Q9 Halstead Vocabulary Query | Java |
| Q10 Fan-In/Fan-Out Query | Java |
| Q11 Mutual Recursive Call Query | Java |
|  | Q12 Depth of Inheritance Tree Query | Java |
|  | Q13 Number of Cyclic Hierarchies Query | Java |
|  | Q14 Find Duplicate Import Jar Query | Java |
|  | Q15 Lack of Cohesion of Methods Query | Java |
|  | Q16 Unused Import Query | Java |
|  | Q17 Overlapping Interfaces Query | Java |
|  | Q18 Overriding Methods Query | Java |
|  | Q19 Call Chain by Given Method | Java |
| Category 3: Risk Analysis Meta Info Model | Q20 Call Graph with Root Query | Java |
| Q21 Class Hierarchy Tree Query | Java |
| Q22 Xml Dal Setting Query | Java, Xml |
|  | Q23 Xml Pom Dependency Query | Xml |
|  | Q24 Xml Sofa Reference Query | Xml |
|  | Q25 Xml Sofa Consumer Query | Xml |
|  | Q26 Xml Common Drm Config Query | Xml |
|  | Q27 Xml Bean Query | Xml |
|  | Q28 Xml Log Setting Query | Xml |
|  | Q29 Properties Setting Query | Properties |
| Category 4: Change Risk Analysis Rule | Q30 Rpc Must Have Timeout Query | Java, Xml |
| Q31 Find Set Before Update Query | Java |
| Q32 Find Local Thread Pool Query | Java |
|  | Q33 Find Inherited Class with the Same Name Query | Java |
|  | Q34 Find Reference Assignment Query | Java, Xml |
|  | Q35 Find Authenticate User Info Query | Java |
|  | Q36 Find Cache Expiration Time Query | Java |
|  | Q37 Find Interface Field Assigned Query | Java, Xml |
|  | Q38 Find Jar Method Usage Query | Java |
| Category 5: Privacy Governance and Legal Compliance | Q39 Find Privacy Field In Interface Query | Java |
| Q40 Find Exported Privacy Message Info Query | Java |
| Q41 Find Depended Privacy Interface Query | Java |
|  | Q42 Find Recommendation Algorithm Setting Query | Java, Xml |
|  | Q43 Find Exported Privacy DB Info Query | Java, Xml |
|  | Q44 Find Privacy DB Fields Lineage Query | SQL |
|  | Q45 Find Privacy Data Lineage from Code to DB Field Query | Java, Xml, SQL |
| Category 6: Insurance Quality Testing | Q46 Find Adapter Setting Query | Java, Xml |
| Q47 Find Insurance CV Model Mapping Query | Java, Xml, Python |
| Q48 Find Configure Key Value Query | Java |
| Category 6: Security and AOP Governance | Q49 Find All Point Cut Values Query | Java |
| Q50 Find All Point Cut Value Influences Query | Java |
| Q51 Find Released Artifact Module Query | Java, Xml |
| Category 7: Mini Program Security and Risk Governance | Q52 Find Chair Framework Api Query | Js/Ts |
| Q53 Find Trade Bff Rpc Field Tracing Query | Js/Ts, Xml, Java |
| Q54 Find Loop Pop Up Confrim Query | Js/Ts |
|  | Q55 Find Loop Pop Up Onload Query | Js/Ts |
|  | Q56 Find Loop Pop Up Redirect Query | Js/Ts |
|  | Q57 Find Over Collection User Info Query | Js/Ts |
| Category 8: Android/IOS Package Size Governance | Q58 Find Unused Interface Query | Objective-C |
| Q59 Find Class Dependency Query | Objective-C |
| Q60 Find Resource Setting in Xml | Java, Xml |
|  | Q61 Find Function/Class Declaration | Swift |
|  | Q62 Find All statements and Ancestor Query | Objective-C |
|  | Q63 Find All Declaration and Ancestor Query | Objective-C, Swift |
| Category 9: Middleware Governance | Q64 Check Value Type Write Query | Go |
| Q65 Check Http Body Close Query | Go |
| Q66 Check Unused Function Query | Go |
|  | Q67 Check Error Setting Query | Go |
|  | Q68 Check Set User Agent Definition Query | Go |
|  | Q69 Check Set K8s User Structs Query | Go |
|  | Q70 Find Control/Webhook Watches Query | Go |
| Category 10: Data Preprocessing for LLM Traning | Q71 Valid Function Comment Pair Query | Go |
| Q72 Valid Function Comment Pair Query | Python |
| Q73 Valid Callable/Class Documentation Pair Query | Java |
|  | Q74 Valid Code Documentation Pair Query | Js/Ts |
|  | Q75 Filter Oversized Code Block Query | Js/Ts, Java, Python, Go |
|  | Q76 Filter Over Complicated Code Block Query | Js/Ts, Java, Python, Go |
|  | Q77 Filter Auto-generated Files Query | Js/Ts, Java, Python, Go |

## Appendix C Repositories URLs in Evaluation

No.Category Repository Name Repository URL
1 Python Poetry[https://github.com/python-poetry/poetry.git](https://github.com/python-poetry/poetry.git)
2 Python Pytest[https://github.com/pytest-dev/pytest.git](https://github.com/pytest-dev/pytest.git)
3 Python Faust[https://github.com/robinhood/faust.git](https://github.com/robinhood/faust.git)
4 Python Cirq[https://github.com/quantumlib/Cirq.git](https://github.com/quantumlib/Cirq.git)
5 Python Request-HTML[https://github.com/psf/requests-html.git](https://github.com/psf/requests-html.git)
6 Python Bokeh[https://github.com/bokeh/bokeh.git](https://github.com/bokeh/bokeh.git)
7 Python Molten[https://github.com/Bogdanp/molten.git](https://github.com/Bogdanp/molten.git)
8 Python TermGraph[https://github.com/mkaz/termgraph.git](https://github.com/mkaz/termgraph.git)
9 Python Black[https://github.com/psf/black.git](https://github.com/psf/black.git)
10 Python Bowler[https://github.com/facebookincubator/Bowler.git](https://github.com/facebookincubator/Bowler.git)
11 Python Transcrypt[https://github.com/TranscryptOrg/Transcrypt.git](https://github.com/TranscryptOrg/Transcrypt.git)
12 Python Langchain[https://github.com/langchain-ai/langchain.git](https://github.com/langchain-ai/langchain.git)
13 Python AutoGPT[https://github.com/Significant-Gravitas/AutoGPT.git](https://github.com/Significant-Gravitas/AutoGPT.git)
14 Python Flask[https://github.com/pallets/flask.git](https://github.com/pallets/flask.git)
15 Python Chartify[https://github.com/spotify/chartify.git](https://github.com/spotify/chartify.git)
16 Java (FRA)Zipkin[https://github.com/openzipkin/zipkin](https://github.com/openzipkin/zipkin)
17 Java (FRA)IoTDB[https://github.com/apache/iotdb](https://github.com/apache/iotdb)
18 Java (FRA)Dubbo[https://github.com/apache/dubbo](https://github.com/apache/dubbo)
19 Java (FRA)Kafka[https://github.com/apache/kafka.git](https://github.com/apache/kafka.git)
20 Java (FRA)Camel[https://github.com/apache/camel.git](https://github.com/apache/camel.git)
21 Java (FRA)SkyWalking[https://github.com/apache/skywalking.git](https://github.com/apache/skywalking.git)
22 Java (FRA)RocketMQ[https://github.com/apache/rocketmq.git](https://github.com/apache/rocketmq.git)
23 Java (FRA)Pulsar[https://github.com/apache/pulsar.git](https://github.com/apache/pulsar.git)
24 Java (FRA)HBase[https://github.com/apache/hbase.git](https://github.com/apache/hbase.git)
25 Java (FRA)Hive[https://github.com/apache/hive.git](https://github.com/apache/hive.git)
26 Java (FRA)Storm[https://github.com/apache/storm.git](https://github.com/apache/storm.git)
27 Java (FRA)Iceberg[https://github.com/apache/iceberg.git](https://github.com/apache/iceberg.git)
28 Java (FRA)Logging-log4j2[https://github.com/apache/logging-log4j2](https://github.com/apache/logging-log4j2)
29 Java (DCA)Hadoop[https://github.com/apache/hadoop](https://github.com/apache/hadoop)
30 Java (DCA)Druid[https://github.com/apache/druid](https://github.com/apache/druid)
31 Java (DCA)CAT[https://github.com/dianping/cat](https://github.com/dianping/cat)
32 Java (DCA)Deeplearning4j[https://github.com/deeplearning4j/deeplearning4j](https://github.com/deeplearning4j/deeplearning4j)
33 Java (DCA)Realm-Java[https://github.com/realm/realm-java](https://github.com/realm/realm-java)
34 Java (DCA)Material Components Android[https://github.com/material-components/material-components-android](https://github.com/material-components/material-components-android)
35 Java (DCA)DoKit[https://github.com/didi/DoKit](https://github.com/didi/DoKit)
36 Java (DCA)Jedis[https://github.com/redis/jedis](https://github.com/redis/jedis)
37 Java (DCA)Flink[https://github.com/apache/flink](https://github.com/apache/flink)
38 Java (DCA)Hystrix[https://github.com/Netflix/Hystrix](https://github.com/Netflix/Hystrix)
39 Java (DCA)Apollo[https://github.com/apolloconfig/apollo](https://github.com/apolloconfig/apollo)
40 Java (DCA)Tinker[https://github.com/Tencent/tinker](https://github.com/Tencent/tinker)
41 Java (DCA)PhotoView[https://github.com/Baseflow/PhotoView](https://github.com/Baseflow/PhotoView)
42 Java (DCA)Fastjson[https://github.com/alibaba/fastjson](https://github.com/alibaba/fastjson)
43 Java (DCA)Servo[https://github.com/Netflix/servo](https://github.com/Netflix/servo)
44 Java (DCA)Eureka[https://github.com/Netflix/eureka](https://github.com/Netflix/eureka)
45 Java (DCA)RxJava[https://github.com/ReactiveX/RxJava](https://github.com/ReactiveX/RxJava)
46 Java (DCA)Copybara[https://github.com/google/copybara](https://github.com/google/copybara)
47 Java (DCA)Guice[https://github.com/google/guice](https://github.com/google/guice)
48 Java (DCA)Gson[https://github.com/google/gson](https://github.com/google/gson)
49 Java (DCA)Guava[https://github.com/google/guava](https://github.com/google/guava)
50 Java (DCA)Redisson[https://github.com/redisson/redisson](https://github.com/redisson/redisson)

## Appendix D Representative ER/Class diagram

![Image 4: Refer to caption](https://arxiv.org/html/2401.01571v1/extracted/5327649/resources/java-er-diagram.jpeg)

Figure 4: COREF for Java ER Diagram

![Image 5: Refer to caption](https://arxiv.org/html/2401.01571v1/extracted/5327649/resources/java-class-diagram.jpeg)

Figure 5: COREF for Java Class Diagram

![Image 6: Refer to caption](https://arxiv.org/html/2401.01571v1/extracted/5327649/resources/python-class-diagram.jpeg)

Figure 6: COREF for Python Class Diagram

## Appendix E Statistics of Distinct Queries for Whole Version Tasks Over One Week.

Table 11: Statistics of Distinct Queries for Whole Version Tasks Over One Week.

(a) Most frequent queries for slice tasks

(b) Most frequent queries for whole version tasks

(c) Most frequent queries for slice tasks with the same code

(d) Most frequent queries for whole version tasks with the same code

Table 12: Top 10 most frequent queries per day for four scenarios.

## Appendix F Example Query Scripts

Listing 1: Query Example 1

1

2 use coref::java::*

3

4 fn default_java_db()->JavaDB{

5 return JavaDB::load("coref_java_src.db")

6}

7

8

9 fn unused_method(unused:string)->bool{

10 for(c in Callable(default_java_db()),method in Callable(default_java_db()),caller in method.getCaller()){

11 if(c!=caller&&unused=method.getSignature()){

12 return true

13}

14}

15}

16

17 fn main(){

18 output(unused_method())

19}

Listing 2: Query Example 2

1

2 use coref::javascript::*

3

4 fn default_db()->JavascriptDB{

5 return JavascriptDB::load("coref_javascript_src.db")

6}

7

8 fn getACallerFunction(function:FunctionLikeDeclaration,callerFunction:FunctionLikeDeclaration)->bool{

9 for(mayInvokeExpression in MayInvokeExpression(default_db())){

10 if(mayInvokeExpression in function.getACallSite()&&

11 callerFunction=mayInvokeExpression.getEnclosingFunction()){

12 return true

13}

14}

15}

16

17 fn getAnEffectedFunction(function:FunctionLikeDeclaration,effectedFunction:FunctionLikeDeclaration)->bool{

18 if(getACallerFunction(function,effectedFunction)){

19 return true

20}

21 for(callerFunction in FunctionLikeDeclaration(default_db())){

22 if(getACallerFunction(function,callerFunction)&&

23 getAnEffectedFunction(callerFunction,effectedFunction)){

24 return true

25}

26}

27}

28

29

30*Query the effected functions according to the changed lines.

31*

32*@param function the changed function id

33*@param signature the changed function signature

34*@param functionPath the changed function file path

35*@param startLine the changed function start line

36*@param endLine the changed function end line

37*@param effectedFunction the effected function id

38*@param effectedSignature the effected function signature

39*@param effectedFunctionPath the effected function file path

40*@param effectedStartLine the effected function start line

41*@param effectedEndLine the effected function end line

42*/

43 fn out(

44 function:FunctionLikeDeclaration,

45 signature:string,

46 functionPath:string,

47 startLine:int,

48 endLine:int,

49 effectedFunction:FunctionLikeDeclaration,

50 effectedSignature:string,

51 effectedFunctionPath:string,

52 effectedStartLine:int,

53 effectedEndLine:int

54)->bool{

55 if(getAnEffectedFunction(function,effectedFunction)){

56 let(symbol=function.getSymbol(),

57 effectedSymbol=effectedFunction.getSymbol(),

58 location=function.getLocation(),

59 effectedLocation=effectedFunction.getLocation()){

60 if(signature=symbol.getDescription()&&

61 effectedSignature=effectedSymbol.getDescription()&&

62 functionPath=location.getRelativePath()&&

63 startLine=location.getStartLineNumber()&&

64 endLine=location.getEndLineNumber()&&

65 effectedFunctionPath=effectedLocation.getRelativePath()&&

66 effectedStartLine=effectedLocation.getStartLineNumber()&&

67 effectedEndLine=effectedLocation.getEndLineNumber()){

68 return true

69}

70}

71}

72}

73

74 fn main(){

75 output(out())

76}

Listing 3: Query Example 3

1

2 use coref::xml::*

3

4 schema DependencyElement extends XmlElement{}

5

6 impl DependencyElement{

7@data_constraint

8 pub fn __all__ (db:XmlDB)->*DependencyElement{

9 for(e in XmlElement(db)){

10 if(e.getElementName()="dependency"){

11 yield DependencyElement{

12 id:e.id,

13 location_id:e.location_id,

14 parent_id:e.parent_id,

15 index_order:e.index_order

16}

17}

18}

19}

20}

21

22 schema GroupElement extends XmlElement{}

23

24 impl GroupElement{

25@data_constraint

26 pub fn __all__ (db:XmlDB)->*GroupElement{

27 for(e in XmlElement(db)){

28 if(e.getElementName()="groupId"){

29 yield GroupElement{

30 id:e.id,

31 location_id:e.location_id,

32 parent_id:e.parent_id,

33 index_order:e.index_order

34}

35}

36}

37}

38}

39

40 schema VersionElement extends XmlElement{}

41

42 impl VersionElement{

43@data_constraint

44 pub fn __all__ (db:XmlDB)->*VersionElement{

45 for(e in XmlElement(db)){

46 if(e.getElementName()="version"){

47 yield VersionElement{

48 id:e.id,

49 location_id:e.location_id,

50 parent_id:e.parent_id,

51 index_order:e.index_order

52}

53}

54}

55}

56}

57

58 schema ArtifactElement extends XmlElement{}

59

60 impl ArtifactElement{

61@data_constraint

62 pub fn __all__ (db:XmlDB)->*ArtifactElement{

63 for(e in XmlElement(db)){

64 if(e.getElementName()="artifactId"){

65 yield ArtifactElement{

66 id:e.id,

67 location_id:e.location_id,

68 parent_id:e.parent_id,

69 index_order:e.index_order

70}

71}

72}

73}

74}

75

76 schema PomFile extends XmlFile{}

77

78 impl PomFile{

79@data_constraint

80 pub fn __all__ (db:XmlDB)->*PomFile{

81 for(f in XmlFile(db)){

82 if(f.getFileName()="pom.xml"){

83 yield PomFile{

84 id:f.id,

85 file_name:f.file_name,

86 relative_path:f.relative_path

87}

88}

89}

90}

91}

92

93

94 fn out(fileName:string,m1:string,m2:string,m3:string)->bool{

95 let(db=XmlDB::load("coref_xml_src.db")){

96 for(f in PomFile(db),

97 e1 in GroupElement(db),

98 e2 in VersionElement(db),

99 e3 in ArtifactElement(db),

100 c1 in XmlCharacter(db),

101 c2 in XmlCharacter(db),

102 c3 in XmlCharacter(db),

103 p in DependencyElement(db)){

104 if(f.key_eq(p.getLocation().getFile())&&

105 fileName=f.getRelativePath()&&

106 p.key_eq(e1.getParent())&&

107 e1.key_eq(c1.getBelongedElement())&&

108 m1=c1.getText()&&

109 p.key_eq(e2.getParent())&&

110 e2.key_eq(c2.getBelongedElement())&&

111 m2=c2.getText()&&

112 p.key_eq(e3.getParent())&&

113 e3.key_eq(c3.getBelongedElement())&&

114 m3=c3.getText()){

115 return true

116}

117}

118}

119}

120

121 fn main(){

122 output(out())

123}

## Appendix G Comparative Results of Querying Performance

Table 13: Comparative Results of Querying Performance

## Appendix H Code Model Statistics

Table 14: Code Model Statistics