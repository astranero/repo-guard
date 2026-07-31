---
title: "A Survey of LLM-based Automated Program Repair: Taxonomies, Design Paradigms, and Applications"
type: source
created: "2026-07-30T06:30:29.676987"
source: "https://arxiv.org/html/2506.23749v1"
word_count: 20569
tags: [research-source, web]
anchor_id: "de9137cf6"
---
A Survey of LLM-based Automated Program Repair: Taxonomies, Design Paradigms, and Applications
A Survey of LLM-based Automated Program Repair: Taxonomies, Design Paradigms, and Applications
Boyang Yang
Jisuan Institute of Technology, Beijing JudaoYouda Network Technology Co. Ltd.
China
yby@ieee.org
,
Zijian Cai
Yanshan University
China
zijiancai6@gmail.com
,
Fengling Liu
China University of Mining and Technology
China
liufengling@gmail.com
,
Bach Le
School of Computing and Information Systems, University of Melbourne
Australia
bach.le@unimelb.edu.au
,
Lingming Zhang
Department of Computer Science, University of Illinois Urbana-Champaign
USA
lingming@illinois.edu
,
Tegawendé F. Bissyandé
SnT, University of Luxembourg
Luxembourg
tegawende.bissyande@uni.lu
,
Yang Liu
School of Computer Science and Engineering, Nanyang Technological University
Singapore
yangliu@ntu.edu.sg
and
Haoye Tian
*
School of Computing and Information Systems, University of Melbourne
Australia
tianhaoyemail@gmail.com
Abstract.
Large language models (LLMs) are reshaping automated program repair (APR). We categorize the recent 63 LLM-based APR systems published from January 2022 to June 2025 into four paradigms, and show how retrieval- or analysis-augmented contexts strengthen any of them. This taxonomy clarifies key trade-offs: fine-tuning delivers strong task alignment at high training cost; prompting enables rapid deployment but is limited by prompt design and context windows; procedural pipelines offer reproducible control with moderate overhead; agentic frameworks tackle multi-hunk or cross-file bugs at the price of increased latency and complexity. Persistent challenges include verifying semantic correctness beyond test suites, repairing repository-scale defects, and lowering the costs of LLMs. We outline research directions that combine lightweight human feedback, repository-aware retrieval, code analysis, and cost-aware planning to advance reliable and efficient LLM-based APR.
*
Corresponding author.
†
†
copyright:
none
1.
Introduction
Figure 1
.
Taxonomies of LLM-based APR
LLM-based APR has become a promising research direction in software engineering
(Zhang et al
.
,
2024a
; Huang et al
.
,
2024a
; Zhang et al
.
,
2023b
; Fan et al
.
,
2023b
)
. Recent code-focused LLMs, such as OpenAI’s Codex
(Chen et al
.
,
2021
)
, CodeLlama
(Roziere et al
.
,
2023
)
, and DeepSeek-Coder
(Guo et al
.
,
2024
; Zhu et al
.
,
2024
)
, have demonstrated capabilities to understand and generate code, enabling them to fix bugs in programs with minimal human input. Early studies have shown that LLM-based APR techniques outperform traditional repair methods on repair benchmarks, achieving state-of-the-art program repair success rates
(Sobania et al
.
,
2023
; Prenner et al
.
,
2022
; Xia and Zhang,
2024
; Yang et al
.
,
2024c
; Jiang et al
.
,
2023a
)
. These breakthroughs have drawn intense interest from both researchers and practitioners, transforming what was once a niche topic into a vibrant field
(Le Goues et al
.
,
2025
; Zubair et al
.
,
2024
)
. Indeed, new LLM-driven repair approaches are appearing at a remarkable pace, reflecting a broad optimism that this paradigm can significantly improve automated debugging and maintenance in practice
(Liu et al
.
,
2024a
; Li et al
.
,
2024a
,
2025
)
.
Surveys conducted before the LLM era provided a taxonomy of classical APR techniques but naturally did not include approaches based on LLMs
(Le Goues et al
.
,
2019
)
. More recent surveys diverge in scope: Huang
et al.
categorize repair into search, constraint, template, and learning while relegating LLMs to future work
(Huang et al
.
,
2023b
)
; Winter
et al.
focus on developer perceptions rather than technical structure
(Winter et al
.
,
2022
)
; Zhang
et al.
adopt a localization-generation-ranking-validation pipeline view
(Zhang et al
.
,
2023a
)
; Haque
et al.
review tuning strategies but not full workflows
(Haque et al
.
,
2025a
)
. Several niche perspectives have emerged: He
et al.
analyze the LLM-as-judge role for patch assessment rather than generation
(He et al
.
,
2025
)
; Zhou
et al.
take a security-centric vulnerability taxonomy survey but exclude general program repair systems and newly agentic systems
(Zhou et al
.
,
2024a
)
; Dikici
et al.
group forty-one tools under template, machine-learning, and deep-learning labels, implicitly folding GPT-style repair into a broad deep-learning bin
(Dikici and Bilgin,
2025
)
; Anand
et al.
survey LLM-based APR but cover only a small set of papers and propose no dedicated taxonomy
(Anand et al
.
,
2024
)
. Overall, these surveys do not provide a unified view that encompasses prompt-driven, retrieval-augmented, procedural, and fully agentic repair workflows, nor do they address evaluation issues such as data leakage, weak oracles, or inconsistent success criteria. Without such a synthesis, practitioners cannot easily compare the strengths of competing strategies or identify shared research gaps.
To address this need, we present a comprehensive survey that maps the design space across the four paradigms (fine-tuning, prompting, procedural pipelines, and agentic frameworks, as shown in Figure
1
), incorporates cross-cutting Retrieval Augmented Generation (RAG) and Analysis Augmented Generation (AAG) enhancements, and highlights challenges in methodology and evaluation (surveyed papers: Jan 2022 - June 2025). As Figure
1
shows, parameters versus control flow define four distinct paradigms; the subsequent sections unpack their trade-offs. Notably, we treat certain techniques as cross-cutting enhancements rather than separate categories in this taxonomy. In particular, Retrieval-Augmented Generation (RAG) refers to augmenting the LLM’s input with external knowledge (such as relevant code snippets, documentation, or historical fixes)
(Lewis et al
.
,
2021
; Mansur et al
.
,
2024
; Yang et al
.
,
2025a
)
. Analysis-Augmented Generation (AAG) involves incorporating program static or dynamic analysis results (such as error traces or data-flow facts) into the prompt or constraining the model’s output
(Dolcetti et al
.
,
2025
; Xiao et al
.
,
2025
; Li et al
.
,
2024a
; Jain et al
.
,
2023b
)
. Figure
2
juxtaposes the four paradigms in parallel columns and overlays Retrieval- and Analysis-Augmented contexts across the top bar, making explicit both the sequential flow within each paradigm and the cross-cutting enhancements that any paradigm can adopt.
Table 1.
Landscape of LLM-based APR by sub-paradigm. Columns specify the
Training
objective, whether generation is
Single
or
Multiple
, who
Control
the next step of the workflow, and the
Representative Systems
(scope: Jan 2022 to June 2025).
Sub-paradigm
Training
Generation
Control
Representative Systems
Fine-Tuning
Full FT
fine-tuning
single
scripted by human
Huang
et al.
(2023), Jiang
et al.
(2023), VulMaster (2023), RepairCAT (2024)
PEFT
fine-tuning
single
scripted by human
RepairLLaMA (2023), MORepair (2024), Luo
et al.
(2024), Li
et al.
(2024), Ruiz
et al.
(2025)
Knowledge Distilling
fine-tuning
single
scripted by human
KNOD (2023), DistiLRR (2024), NARRepair (2024)
RLFT
fine-tuning
single
scripted by human
RePair (2024), SecRepair (2024), SWE-RL (2025), AdaPatcher (2025), Smart-LLaMA-DPO (2025)
Context-enriched FT
fine-tuning
single
scripted by human
TraceFixer (2023), InferFix (2023), PyTy (2024), NTR (2024)
Prompting
Zero-shot
none
single
scripted by human
AlphaRepair (2022), Prenner
et al.
(2022), Fan
et al.
(2023), Tian
et al.
(2023)
Few-shot
none
single
scripted by human
Xia
et al.
(2023), Gao
et al.
(2023), Ahmed
et al.
(2023), CEDAR (2023)
+ RAG
none
single
scripted by human
T-RAP (2024), RLCE (2024), DSrepair (2025)
+ AAG
none
single
scripted by human
Appatch (2024), D4C (2024), TracePrompt (2025)
Procedural
Test-in-the-Loop
none
multiple
scripted by human
ChatRepair (2024), ThinkRepair (2024), REx (2024), ContrastRepair (2024)
Human-in-the-Loop
none
multiple
scripted by human
CREF (2024), HULA (2024), DRCodePilot (2024)
+ RAG
none
multiple
scripted by human
Agentless (2024), RAGFix (2024), KGCompass (2025)
+ AAG
none
multiple
scripted by human
Repilot (2023), FormHe (2025), PredicateFix (2025), LLM4CVE (2025)
Agentic
Tool-Augmented Agents
none
multiple
decided by LLM
SWE-Agent (2024), AutoCodeRover (2024), RepairAgent (2024), LANTERN (2025), VulDebugger (2025), SWE-Agent M (2025), OpenHands (2025)
LLM-as-Judges
none
multiple
decided by LLM
VulSifter (2024), LLM4PatchCorrect (2024), Execution-free Critic (2025), PatchDiff (2025)
Self-Controlled System
none
multiple
decided by LLM
MAGIS (2024), SWE-Search (2024), Learn-by-Interact (2025)
Figure 2
.
Overview of LLM-based program repair techniques
Table 2
.
Annual distribution of LLM-based APR applications by paradigm
Year
Fine-Tuning
Prompting
Procedural
Agentic
Total
2022
0
2
0
0
2
2023
7
6
1
0
14
2024
10
4
9
7
30
2025 (Jan - June)
4
2
4
7
17
Total
21
14
14
14
63
Our survey distills several insights into the trade-offs among the four LLM-based APR paradigms.
Fine-tuning
aligns a model tightly with the repair task, producing highly accurate fixes for defects similar to those in its training data; however, it demands large bug-fix corpora and considerable GPU time.
Prompting
requires no additional training and supports rapid deployment, yet its effectiveness hinges on careful prompt engineering and is bounded by the model’s fixed knowledge and context window. Both paradigms can be strengthened with retrieval-augmented or analysis-augmented prompts that inject external knowledge or program-analysis feedback, thereby improving semantic correctness and reducing invalid patches.
Procedural pipelines
embed one or more LLM calls in deterministic multi-step workflows, offering reproducible control at moderate runtime cost.
Agentic frameworks
delegate planning and tool invocation to the LLM itself, enabling multi-hunk and cross-file repair at the price of increased engineering complexity, latency, and resource consumption. This community shift from single-turn generation to iterative, tool-assisted workflows reflects a drive to boost success rates on complex defects. Nonetheless, three challenges remain: verifying semantic correctness beyond limited test suites, repairing bugs that span multiple modules or exceed context limits, and mitigating the substantial computational cost of large-model pipelines. Addressing these issues is crucial for making LLM-based APR reliable and efficient in continuous integration settings.
Our contributions.
(i)
We present the first unified taxonomy that covers four repair paradigms and two augmentation layers for LLM-based APR.
(ii)
We review 63 recent state-of-the-art APR systems published between Jan 2022 and June 2025, summarizing their design trade-offs, common trends, and open questions.
(iii)
We maintain a living bibliography at
https://github.com/GLEAM-Lab/ProgramRepair
.
2.
Fine-Tuning Approaches
Fine-tuning adapts a pre-trained LLM for APR by updating its weights using bug-fix data. Research in this area now revolves around five distinct strategies. Fully supervised fine-tuning updates every parameter of the backbone and achieves strong accuracy across diverse benchmarks
(Jiang et al
.
,
2023a
; Zhou et al
.
,
2024b
; Jiang and Wu,
2024
)
. Parameter-efficient fine-tuning freezes most of the backbone and learns small adapter modules, which lowers memory cost while keeping competitive repair performance
(Silva et al
.
,
2023
; Yang et al
.
,
2025b
; Luo et al
.
,
2024
; Li et al
.
,
2024c
; Ruiz et al
.
,
2025
)
. Reinforcement learning fine-tuning trains the model with execution or security rewards so that it optimizes for functional correctness instead of log likelihood
(Zhao et al
.
,
2024a
; Islam et al
.
,
2024
; Wei et al
.
,
2025
; Dai et al
.
,
2025
; Yu et al
.
,
2025a
)
. Knowledge distillation transfers bug-fixing skill from a large teacher or rule set to a smaller student, cutting inference latency without much accuracy loss
(Jiang et al
.
,
2023b
; Wong et al
.
,
2024
; Yang et al
.
,
2024d
)
. Context-enriched fine-tuning adds static-analysis results, execution traces, or retrieved patches to the input so the model can reason beyond the local snippet
(Bouzenia et al
.
,
2023
; Jin et al
.
,
2023
; Chow et al
.
,
2024
; Huang et al
.
,
2024b
)
.
2.1.
Full Fine-Tuning
With the emergence of code-target language models based on transformers
(Vaswani et al
.
,
2017
)
such as GPT-2
(Radford et al
.
,
2019
)
, CodeT5
(Wang et al
.
,
2021
)
, and CodeLlama
(Roziere et al
.
,
2023
)
, researchers have pursued full-model supervised fine-tuning on program repair scenarios. Recent work explores several variants of this strategy. Large-scale benchmark adaptation fine-tunes multiple backbone LLMs across standard datasets to quantify the effects of size and data
(Jiang et al
.
,
2023a
)
. Security-specific pipelines inject vulnerability patterns and CWE knowledge during full tuning to target secure patching
(Zhou et al
.
,
2024b
)
. Domain-focused fine-tuning demonstrates that even 1B-parameter LLMs can learn high-yield repair heuristics when specialized data are available
(Jiang and Wu,
2024
)
. These efforts illustrate the breadth of full-parameter supervised fine-tuning for APR.
Huang
et al.
conducted an empirical study on fine-tuning LLMs (including CodeBERT
(Feng et al
.
,
2020
)
, GraphCodeBERT
(Guo et al
.
,
2021
)
, PLBART
(Ahmad et al
.
,
2021
)
, CodeT5
(Wang et al
.
,
2021
)
, and UniXcoder
(Guo et al
.
,
2022
)
) for program repair tasks
(Huang et al
.
,
2023a
)
. Experimental results show that LLMs in the fine-tuning paradigm can significantly outperform previous state-of-the-art APR tools on both single-hunk and multi-hunk bugs within Defects4J
(Just et al
.
,
2014
)
. However, they reveal that LLMs usually fail to generate correct patches due to the input/output length limit of LLMs. On the other hand, the generated candidate patches are significantly limited, as hardware resources often fail to meet the high computational demands of LLMs for massive candidate patches.
Jiang
et al.
conducted a large-scale study that fully fine-tunes ten pre-trained code language models across four APR benchmarks to quantify the effect of supervised adaptation on repair performance
(Jiang et al
.
,
2023a
)
. Fine-tuning raised fix rates by up to an order of magnitude and showed a clear positive correlation between model size and patch success. The work also revealed heavy GPU demand and frequent overfitting to the suspected bug location, highlighting concerns about efficiency and generalization.
VulMaster
fully fine-tunes a CodeT5
(Wang et al
.
,
2021
)
backbone on a security-focused corpus that blends complete vulnerable functions, abstract-syntax-tree structure, and CWE knowledge, then enlists ChatGPT at inference time to supply any missing contextual hints
(Zhou et al
.
,
2024b
)
. On 1,754 real C/C++ projects with 5800 vulnerable functions, it doubles end-to-end effectiveness: exact-match rises from 10.2% to 20.0%, BLEU from 21.3% to 29.3%, and CodeBLEU from 32.5% to 40.9%. Strengths are its multi-source inputs and multi-LLM collaboration, but training demands
∼
similar-to
\sim
∼
30 GB of GPU memory, and its gains taper on ultra-long files despite the enlarged context window.
RepairCAT
is a fully fine-tuned 1B-parameter StarCoder
(Li et al
.
,
2023
; Lozhkov et al
.
,
2024
)
, trained on faults generated by AI code synthesizers to learn characteristic correction patterns
(Jiang and Wu,
2024
)
. Targeted training addresses a significant portion of such failures at a modest computational cost, demonstrating that small open models can benefit from full-model supervision in a specialized domain. Limited capacity and a narrow data distribution, however, curtail its effectiveness in addressing complex or conventional software defects.
Collectively, these methods demonstrate that full-parameter supervised fine-tuning can achieve state-of-the-art repair accuracy while markedly reducing reliance on elaborate prompt engineering. Yet, practical challenges persist: high computational cost and, as large-scale benchmark studies indicate, a risk of catastrophic forgetting, dependence on the quality of auxiliary data, and susceptibility to overfitting when training data or evaluation suites are narrow. Tackling these issues remains essential for deploying large-scale, fine-tuned repair models in continuous integration environments.
2.2.
Parameter-Efficient Fine-Tuning
Parameter-efficient fine-tuning (PEFT) alleviates the memory and compute burden of adapting LLMs for program repair by updating only a compact set of task-specific parameters. Current PEFT strategies for repair fall into three families: (i)
structural adapters
, including adapter layers
(Houlsby et al
.
,
2019
)
, prefix vectors
(Lester et al
.
,
2021
)
, and low-rank matrices such as LoRA
(Hu et al
.
,
2021
)
; (ii)
quantization-aware adapters
typified by QLoRA, which merges 4-bit quantization with LoRA
(Dettmers et al
.
,
2023
)
; and (iii)
noise-regularized tuning
exemplified by NEFTune, which injects calibrated embedding noise
(Jain et al
.
,
2023a
)
. These designs shrink trainable parameters by up to three orders of magnitude, enable single-GPU training, and keep the frozen backbone reusable for other tasks. Efficiency-oriented variants demonstrate promising effectiveness in program and vulnerability repair, broadening PEFT’s applicability to larger models and consumer-grade hardware
(Silva et al
.
,
2023
; Yang et al
.
,
2025b
; Luo et al
.
,
2024
)
. Nevertheless, attaining strong repair accuracy still requires judicious adapter placement, appropriate rank selection, and high-quality bug-fix data, because limited adapter capacity can miss semantic links that span multiple files
(Li et al
.
,
2024c
; Ruiz et al
.
,
2025
)
.
RepairLLaMA
augments a frozen CodeLlama-7B with rank-8 LoRA matrices (0.06% of parameters) and fine-tunes them on 4,000 curated bug-fix pairs
(Silva et al
.
,
2023
)
. Training on a single GPU fixes 144 Defects4J-V2
(Just et al
.
,
2014
)
bugs, 109 HumanEval-Java tasks
(Jiang et al
.
,
2023a
)
, and 20 GitBug-Java issues
(Silva et al
.
,
2024
)
, outperforming larger frozen models. Limited adapter capacity and reliance on static fault localization reduce accuracy for multi-hunk or cross-file defects.
MORepair
applies QLoRA-style 4-bit quantization and rank-32 LoRA adapters, augmented with NEFTune noise, to multiple CodeLlama and other LLMs’ backbones while jointly optimizing
patch correctness
and
repair rationale
(Yang et al
.
,
2025b
)
. This configuration fixes the most bugs compared to standard fine-tuning on EvalRepair-Java and EvalRepair-C++, and in-depth case studies indicate the accuracy of both fixed code and generated rationale. However, performance still depends on rationale-annotated data, where the quality of rationale may influence the effectiveness of MORepair.
Luo
et al.
apply LoRA adapters in a federated setting where each organization trains locally on proprietary code and a server aggregates updates, then evaluates on EvalRepair-Java
(Luo et al
.
,
2024
)
. The protocol preserves privacy and matches centralized training within two percentage points while exchanging only megabytes of adapter weights per round. Convergence slows under highly heterogeneous client data, and a secure aggregation infrastructure is required.
Li
et al.
benchmark LoRA, prefix-tuning, adapters, and (IA)
3
(Liu et al
.
,
2022
)
on the APR-INSTRUCTION corpus with CodeT5+ and StarCoder backbones
(Li et al
.
,
2024c
)
. The strongest adapter (IA)
3
resolves 58% more bugs than earlier LLM baselines while keeping memory usage low, but its gains plateau once adapter size or data volume exceeds moderate thresholds, so careful hyper-parameter tuning remains essential.
Ruiz
et al.
lightly apply LoRA to DeepSeek-Coder-Instruct
(Guo et al
.
,
2024
)
and CodeLlama-Instruct
(Roziere et al
.
,
2023
)
, then adopt an iterative generate-test-refine loop capped at ten patches per bug
(Ruiz et al
.
,
2025
)
. With only 1000 training examples and two refinement rounds, this strategy boosts plausible fixes by 78% on HumanEval-Java. It narrows much of the gap to GPT-4, although the extra iterations add runtime overhead and yield diminishing returns on simpler bugs or very large datasets.
Overall, existing evidence suggests that PEFT can recover a substantial share of the repair accuracy reported for full fine-tuning in many settings, while using only a fraction of the computational and storage costs required for full fine-tuning. Effective practice requires balancing adapter capacity with data diversity, enriching supervision signals (for example, federated or rationale-aware training), and pairing lightweight models with search or analysis feedback to address multi-file and semantic defects.
2.3.
Knowledge Distilling
Knowledge distillation transfers bug-fixing skills from a high-capacity teacher or knowledge source to a smaller student, allowing inference costs to drop without compromising accuracy. Recent studies have applied classical teacher-student distillation (including soft-target and rationale distillation)
(Wong et al
.
,
2024
)
, dataset distillation
(Yang et al
.
,
2024d
)
, and rule-guided distillation
(Jiang et al
.
,
2023b
)
to APR, yielding strong empirical gains. These techniques either compress large teachers or replace them with structured knowledge, inject structural hints, restrict generation using structured rules, or enforce domain constraints while keeping the student lightweight. The following paragraphs review three representative methods that illustrate the breadth of distillation for program repair.
KNOD
distills formal syntax and semantic rules into a student decoder by aligning its token probabilities with a rule-derived teacher distribution
(Jiang et al
.
,
2023b
)
. The method repaired 72 Defects4J v1.2 bugs, 25 QuixBugs, and 50 Defects4J v2.0 bugs, establishing new benchmark records. By restricting token choices to grammar-compliant options, KNOD greatly improves compile success and patch validity. Rule coverage is limited to statically checkable properties and offers less help for logical faults that do not violate syntax or types.
DistiLRR
applies teacher-student distillation in which GPT-3.5 or GPT-4 produces bug fixes and natural-language rationales that supervise a CodeLlama-7B student
(Wong et al
.
,
2024
)
. The distilled student nearly doubled the pass@1 success rate on low-resource languages such as Perl and Golang and matched the teacher on high-resource languages. Its main strength is the use of rich rationales, which give the student detailed guidance and boost repair in under-represented domains. The approach depends on high-quality synthetic rationales and yields smaller gains when the student already has ample native training data.
NARRepair
is a non-autoregressive APR model that first distills a CodeT5-large
(Wang et al
.
,
2021
)
teacher to build a cleaner student training set, then generates patches in parallel using action guidance and AST dependencies
(Yang et al
.
,
2024d
)
. It repairs 69, 45, and 23 bugs on Defects4J
(Just et al
.
,
2014
)
v1.2, v2.0, and QuixBugs
(Lin et al
.
,
2017
)
while delivering 5.4-18.6 times faster inference than autoregressive baselines. The combination of dataset distillation and two-stage decoding bridges the usual quality gap of non-autoregressive generation without sacrificing speed. However, all evaluations are Java-only, so cross-language generality is unverified.
Distillation thus offers a practical route to simplify repair models while retaining high accuracy, and, in non-autoregressive settings, can markedly shorten decoding time. Classical teacher-student, dataset distillation, and rule-guided strategies each mitigate specific weaknesses of direct fine-tuning. Together, they show that transferring behavior, structural priors, or domain rules can deliver large gains without the runtime cost of very large models. Future work could blend these signals, including rationales and dataset curation, and extend distillation to reasoning traces, allowing lightweight students to tackle complex multi-file defects.
2.4.
Reinforcement Learning Fine-Tuning
Recently, policy-gradient algorithms have been widely used in LLM-based research, including PPO
(Schulman et al
.
,
2017
)
, DAPO
(Yu et al
.
,
2025b
)
, and Group Relative Policy Optimization GRPO
(Shao et al
.
,
2024
)
. In this section, we also include preference-based tuning, such as DPO
(Rafailov et al
.
,
2023
)
, which is not strictly an RL algorithm. Recent RL-based systems include RePair
(Zhao et al
.
,
2024a
)
, SecRepair
(Islam et al
.
,
2024
)
, and SWE-RL
(Wei et al
.
,
2025
)
. A preference-based alternative, AdaPatcher
(Dai et al
.
,
2025
)
and Smart-LLaMA-DPO
(Yu et al
.
,
2025a
)
, adopt Direct Preference Optimization (DPO) to refine their patch policy. In program-repair settings, the reward most often combines execution signals, such as compile-and-test success, with static cues like vulnerability removal or diff similarity to reduce sparsity
(Shojaee et al
.
,
2023
; Ye et al
.
,
2025
)
. Some recent works adopt a two-stage pipeline that performs supervised fine-tuning to obtain a stable repair model and then applies RLFT for further alignment
(Dai et al
.
,
2025
)
. Compared with purely supervised fine-tuning, RLFT can push the model beyond the training distribution and align it directly with functional correctness; however, it incurs heavy computation because each gradient update may require running tests, rewards are often sparse, and poorly shaped rewards can lead to over-fitting weak test oracles
(Dou et al
.
,
2024
; Liu et al
.
,
2023
; Ye et al
.
,
2025
)
.
RePair
starts from a fully supervised StarCoder-15B model and adds an iterative RL loop miming human debugging
(Zhao et al
.
,
2024a
)
. A smaller critic model, trained to distinguish good from bad patches based on compile and test outcomes, supplies rewards to the actor via PPO. The actor may propose several successive fixes for one bug, receiving intermediate feedback at each step. This process enhances repair success on competitive-programming bugs to a level comparable to that of much larger proprietary LLMs. The trade-off is higher latency and the need to guard against infinite repair loops on hard-to-fix defects.
SecRepair
targets vulnerability repair. It slices the code around each flaw, then fine-tunes a CodeGen2
(Nijkamp et al
.
,
2023
)
actor with PPO where the reward combines unit-test outcomes, semantic-similarity checks, and a security bonus that favors patches eliminating unsafe patterns
(Islam et al
.
,
2024
)
. Trained on their built 36k-example InstructVul dataset and evaluated on zero- and N-day bugs from 6 open-source IoT operating systems, SecRepair fixes 58% of vulnerable functions and generates concise commit messages that describe the flaw, outperforming a supervised baseline by up to 22 percentage points F1 while adding only 9% runtime overhead. Strengths include security-aware rewards and explicit vulnerability descriptions; limitations are reliance on known flaw locations and increased token usage for descriptive comments.
SWE-RL
fine-tunes a 70B-parameter Llama 3 backbone using policy-gradient RL on a large corpus of real software-evolution traces (GitHub issues, pull requests, and their ground-truth patches)
(Wei et al
.
,
2025
)
. Its reward is a patch-level diff-similarity score, which eliminates costly execution while still offering fine-grained textual feedback. Training on authentic pull-request edits enables the model to capture developer reasoning, achieving a 41.0% solve rate on SWE-bench Verified
(Jimenez et al
.
,
2024
)
, state-of-the-art among open-source LLMs under 100B, and transferring positively to five out-of-domain reasoning benchmarks. The approach scales to genuine project history at low cost, although its rule-based reward may undervalue semantically correct but stylistically different patches.
AdaPatcher
adopts a strict two‑stage pipeline: it first performs supervised fine‑tuning on CodeLlama‑Instruct‑7B to train a Bug Locator that pinpoints faulty lines, then applies reinforcement learning, in the form of Direct Preference Optimization (DPO)
(Rafailov et al
.
,
2023
)
, to a Program Modifier that refines the patch policy using preference pairs derived from unit‑test outcomes and a “fewer‑changes” reward, achieving 62% consistency and 67.57% accuracy on their newly released ACPR benchmark, a clear lead over purely supervised or prompt‑based baselines
(Dai et al
.
,
2025
)
. Its strength lies in marrying location‑aware supervised fine-tuning with preference‑based RLFT: the first stage supplies reliable edit anchors, and the second stage’s lightweight reward (diff similarity + compile‑and‑test bonus) lets the model learn to generate minimal yet correct edits without the high runtime of full Monte‑Carlo execution.
Smart-LLaMA-DPO
targets smart-contract vulnerability detection and explanation through a three-stage post-training pipeline on a LLaMA-3.1-8B backbone
(Yu et al
.
,
2025a
)
.
First, a continual pre-training (CPT) phase feeds millions of curated Solidity contracts to solidify domain knowledge. Second, supervised fine-tuning (SFT) optimizes a dual-objective loss that balances detection logits and explanation likelihoods on a hand-verified dataset covering four major vulnerability types and seven machine-unauditable (MU) categories. Finally, the model undergoes Direct Preference Optimization (DPO)
(Rafailov et al
.
,
2023
)
, a lightweight, reward-free RL method that updates policy logits to favor expert-preferred explanations over suboptimal ones, using paired outputs crafted by security specialists. On the same evaluation suite, Smart-LLaMA-DPO raises F1 by 7.5%-11.1% and accuracy by up to 10.5% over the previous SOTA DMT
(Qian et al
.
,
2023
)
, and beats iAudit
(Ma et al
.
,
2024
)
on seven MU vulnerability classes by +26% F1 and +18% accuracy, while human judges mark 81%, 84%, and 95% of its explanations as correct, thorough, and clear, respectively. However, its current scope is limited to Solidity and single-file contracts, and scaling the preference dataset remains an open challenge.
Existing RLFT studies confirm that execution- and security-based rewards can steer language models toward semantically correct patches, yet several obstacles remain. Many current methods still depend, to varying extents, on dynamic test execution, which can significantly increase training costs when no proxy reward is available. Promising directions include hybrid reward functions that combine static cues with selective dynamic tests to reduce runtime, curriculum schedules to alleviate sparsity, and hierarchical planner-critic architectures that break down repair into tractable sub-goals. Resolving these challenges will be essential before RL-enhanced repair models can be reliably integrated into continuous integration pipelines.
2.5.
Context-Enriched Fine-Tuning
Context-enriched fine-tuning augments the input with auxiliary signals such as static-analysis reports, runtime traces, inter-procedural dependency graphs, and historical patches so the model can reason beyond the local snippet
(Bouzenia et al
.
,
2023
; Jin et al
.
,
2023
; Chow et al
.
,
2024
; Huang et al
.
,
2024b
)
. Approaches along this line inject compiler diagnostics, execution stack traces, or retrieved historical patches into the encoder input, guiding the model toward the root cause and constraining its edits
(Jin et al
.
,
2023
)
. The main challenge is scalability: computing static or dynamic context for every training instance is costly, and long sequences may exceed LLMs’ context limits
(Tian et al
.
,
2023
)
. Additionally, noisy or irrelevant signals can confuse the model, so effective selection and encoding of context remain open problems
(Parasaram et al
.
,
2024
; Holloway et al
.
,
2024
)
.
TraceFixer
demonstrates the value of dynamic feedback by feeding a pre-trained CodeT5 model with partial execution traces that capture the concrete program state where behavior diverges from expectations
(Bouzenia et al
.
,
2023
)
. The trace tokens are placed in a dedicated channel during fine-tuning, allowing the decoder to align state anomalies with the edits needed to repair them. This design repairs
13
−
20
%
13
percent
20
13-20\%
13 - 20 %
more bugs than a code-only baseline and excels on defects whose symptoms manifest only at runtime.
InferFix
couples Meta’s Infer static analyzer with retrieval-augmented fine-tuning
(Jin et al
.
,
2023
)
. For every alert, it retrieves analogous historical patches from a large corpus, concatenates the alert description, the buggy code, and the retrieved examples, and fine-tunes a 1.3B parameter transformer to emit a patch that clears the analyzer warning. The additional context leads to 59 unique repairs that baseline LLMs miss and reduces false positives by filtering candidates that still trigger
Infer
.
PyTy
targets gradual-typing errors in Python by injecting the exact
mypy
diagnostic and nearby type annotations into the input sequence before fine-tuning a CodeT5 backbone
(Chow et al
.
,
2024
)
. Cross-language pretraining on Java supplies a rich inductive bias, and the explicit type-error signal steers the model toward minimal, type-consistent edits. On their built PyTyDefects benchmark, the approach corrects 54.4% of real type errors and doubles the success rate of GPT-4 prompted without diagnostics.
NTR
(Neural Template Repair) formalizes template-based repair as a conditional text-to-text task where the selected template identifier is injected as a control token
(Huang et al
.
,
2024b
)
. A lightweight classifier first ranks candidate templates, then a billion-parameter decoder is fine-tuned to translate the buggy code and template hint into a concrete patch. An
OtherTemplate
token lets the model learn fixes beyond the known catalogs. NTR with StarCoder repairs 128 bugs on Defects4J-v2 and 129 on HumanEval-Java, surpassing the best prior work while remaining template-aware.
Overall, these recent studies confirm that richer semantic, dynamic, historical, and inter-procedural dependency graph contexts can materially improve LLM-based repair. Yet the cost of gathering and encoding such information remains significant, and ever-longer inputs challenge current context windows. Future work will need more selective retrieval, adaptive compression, and context-aware parameter-efficient fine-tuning strategies to retain the benefits of additional signals without compromising scalability or robustness.
2.6.
Discussion and Outlook
Research on fine-tuning for APR reveals that full supervised adaptation yields the strongest patch accuracy, as it embeds rich code knowledge. However, this benefit comes at a high GPU cost and the potential erosion of broader coding abilities. Parameter-efficient tuning recovers much of that accuracy by updating small adapter modules and low-rank matrices. Still, its effectiveness hinges on sensible adapter design and diverse, well-curated training data. Reinforcement learning introduces execution rewards that guide models toward functional correctness, yet sparse signals and repeated test runs extend training time. Supplying static analysis, execution traces, or retrieved historical patches broadens the LLM’s perspective. It helps resolve multi-file or semantic defects, though collecting and encoding such context is expensive and can exceed current input limits. The most promising direction is to combine these strengths: coupling lightweight adapters with selective retrieval of high-value context, applying reinforcement learning only when tests provide clear feedback, and adopting staged curricula with locate-edit-verify workflows to shorten feedback loops. Privacy-preserving federated or continual updates can keep models current without exposing proprietary code. Advances across model architecture, training signals, and deployment practices will be needed before fine-tuned repair systems can deliver reliable, low-latency fixes in everyday continuous integration environments.
3.
Prompting Approaches
Prompt-based APR treats the LLM as a frozen component that returns a complete patch after a single query, while every step of retrieval, example curation, or validation runs outside the model. Four practical prompt styles emerge, distinguished by the amount and source of extra context they add. Zero-shot prompting supplies only the buggy code and a brief fix instruction, counting on the LLM’s prior knowledge to generate a patch
(Xia and Zhang,
2022
; Prenner et al
.
,
2022
; Tian et al
.
,
2023
)
. Few-shot prompting precedes the defect with a handful of similar bug-fix pairs, enabling the model to imitate their edit pattern
(Xia et al
.
,
2023
; Gao et al
.
,
2023
; Ahmed and Devanbu,
2023
; Nashid et al
.
,
2023
)
. Retrieval-augmented prompting attaches code fragments, templates, or knowledge-graph facts fetched from external resources, grounding the patch in concrete project or domain information
(Chen et al
.
,
2024
; Liu et al
.
,
2024b
; Ouyang et al
.
,
2025
)
. Analysis-augmented prompting injects diagnostics derived from static or dynamic analysis, such as failing-test logs or semantics-aware slices, to guide the model toward the root cause
(Xu et al
.
,
2024
; Nong et al
.
,
2024
; Haque et al
.
,
2025b
)
. These approaches share the same single-turn interaction but trade off preparation effort, token budget, and repair accuracy in different ways.
3.1.
Zero-shot Prompting
Zero-shot prompting keeps a pre-trained model frozen and asks it to generate a patch in a single turn by providing only the buggy code and a terse instruction such as “
fix the bug
”. Because the approach omits fine-tuning, retrieval, and multi-turn dialogue, deployment is rapid and incurs no additional training cost. AlphaRepair
(Xia and Zhang,
2022
)
was the first study to demonstrate that LLMs can outperform state-of-the-art APR techniques with zero-shot. Empirical studies such as Prenner
et al.
(Prenner et al
.
,
2022
)
and Fan
et al.
(Fan et al
.
,
2023a
)
on Codex and Tian
et al.
(Tian et al
.
,
2023
)
on ChatGPT, show that careful wording plus a sufficiently large model can already match or sometimes surpass several traditional repair pipelines. At the same time, they expose strong prompt sensitivity, but their robustness beyond single-hunk functions remains unclear.
AlphaRepair
was the first LLM-based APR approach that performs repair in a zero-shot setting by exploiting the masked-language-modeling capability of CodeBERT without any task-specific fine-tuning
(Xia and Zhang,
2022
)
. AlphaRepair masks the tokens of the buggy lines and leverages CodeBERT to infill the correct code, thereby predicting the fixed codes directly instead of learning edit scripts. On Defects4J-v1.2/2.0, AlphaRepair repairs up to 3.3 times more bugs than the best baselines, and it also outperforms other neural and heuristic tools on QuixBugs, demonstrating that a frozen pre-trained LLM can surpass state-of-the-art APR techniques without further training.
Fan
et al.
conducted a large-scale evaluation of
zero-shot
Codex on competitive-programming tasks and then studied how APR can salvage its failures
(Fan et al
.
,
2023a
)
. Their prompt contained only the LeetCode problem description and the target function’s signature; no exemplar fixes were provided. By generating 50 solutions per task, Codex solved 46 of the 113 tasks in their new
LMDefects
benchmark, while subsequent APR passes (TBar, Recoder, Codex-edit) raised the total by a further 9 tasks, showing that LLM with naive zero-shot prompting already covers a substantial fraction of real bugs and that lightweight repair can extend this reach.
Prenner
et al.
evaluated Codex (12B)
(Chen et al
.
,
2021
)
on all 40 QuixBugs
(Lin et al
.
,
2017
)
bugs in Python and Java
(Prenner et al
.
,
2022
)
. They tried five one-shot prompt variants that differed only in the static text preceding the buggy function. With temperature 0 and
max_tokens
=1024, Codex generated ten candidates per bug; a patch was accepted if QuixBugs’ reference tests all passed. The best prompt repaired 23 Python and 14 Java bugs, outperforming three specialized neural APR systems despite Codex never having seen any examples. The study also showed that adding a simple “### bug is here” hint sometimes hurts accuracy, illustrating how small prompt edits can swing outcomes.
Tian
et al.
explored ChatGPT (GPT-3.5) as a programming assistant across code generation, summarization, and program repair
(Tian et al
.
,
2023
)
. For repair, they built a benchmark of 1,783 incorrect student assignments covering five classic problems. A single-shot prompt that contained only the buggy function (or that function plus its textual assignment description) asked ChatGPT for a “corrected version”. Without any retries or analysis feedback, ChatGPT fixed 84% of the tasks at TOP-5 and averaged 60% correct among its five completions, rivaling the Refactory
(Hu et al
.
,
2019
)
semantic repair tool. Notably, providing the verbose assignment description reduced accuracy, confirming that concise prompts better focus the model’s attention.
In summary, single-turn zero-shot prompting already addresses a non-trivial portion of real bugs, ranging from small algorithmic errors to student-level assignments, and continued model scaling continues to raise this ceiling. Nevertheless, the approach remains prompt-sensitive and fragile, and its reliability with larger, multi-hunk patches or when extra but imprecise context is supplied remains uncertain.
3.2.
Few-shot Prompting
Few-shot prompting keeps the language model frozen and places a small set of bug-fix exemplars before the target defect so that the model can infer an edit pattern in a single decoding pass. Compared with zero-shot requests, these demonstrations often stabilize generation and improve accuracy. However, they must fit within the context window. As shown by work on basic few-shot
(Xia et al
.
,
2023
)
, similarity-based selection
(Gao et al
.
,
2023
)
, explanation-rich exemplars
(Ahmed and Devanbu,
2023
)
, and retrieval-driven prompting such as CEDAR
(Nashid et al
.
,
2023
)
, their composition requires careful curation.
Xia
et al.
performed the first large-scale study that applies nine modern LLMs to APR without fine-tuning
(Xia et al
.
,
2023
)
. They evaluated three prompt settings—complete function generation, code infilling with prefix and suffix, and single-line edits, over 1,094 bugs drawn from Defects4J 1.2/2.0 (Java)
(Just et al
.
,
2014
)
, QuixBugs (Java & Python)
(Lin et al
.
,
2017
)
, and ManyBugs (C)
(Le Goues et al
.
,
2015
)
. For few-shot generation, they prefixed two exemplar bug-fix pairs ahead of the target defect and requested up to 200 samples per bug. Under this setting, Codex repaired sixty-three single-function Java bugs on
Defects4J
, significantly better than the previous best APR tool. The study further reveals a clear scaling trend (larger models fix more bugs), highlights the value of including suffix context during infilling, and demonstrates that simple entropy scores enable frozen LLMs to rank patches effectively. These findings suggest that even a minimal number of few-shot prompts, when paired with sufficient sampling, can rival specialized learning-based systems. That prompt design should balance exemplar relevance, context length, and sample budget.
Gao
et al.
designed more than two hundred Codex prompts for Java repair
(Gao et al
.
,
2023
)
. Each prompt began with exactly four bug-fix pairs that were retrieved by lexical similarity and copied verbatim, in the same order, followed by the new buggy snippet and the instruction “produce a fixed version”. Under this setting, exact-match accuracy more than doubled relative to random exemplars and tripled relative to zero-shot. The authors concluded that prompts should prioritize highly similar examples, keep their order stable, and stop adding demonstrations once the prompt nears the context limit; otherwise, gains vanish when no close fixes exist.
Ahmed
et al.
prefixed eight bug-fix demonstrations, each followed by its original commit message that briefly explained the change
(Ahmed and Devanbu,
2023
)
. After these exemplars, they placed the buggy JavaScript function and asked the frozen
code-davinci-002
model to return a corrected version. They sampled fifty completions and selected the patch that appeared most often. The commit messages provided lightweight reasoning traces that helped the model generalize, and majority voting raised repair accuracy by roughly ten percentage points. This approach increases token usage and assumes that informative commit logs are available.
CEDAR
automatically retrieves exemplar pairs from a large corpus using embedding or token-frequency similarity and inserts them into the prompt without any model fine-tuning
(Nashid et al
.
,
2023
)
. On Java and Python repair tasks, four retrieved demonstrations yielded about 76.55% exact-match accuracy, significantly higher than task-specific baselines and competitive with fully fine-tuned models, showing that systematic retrieval can rival manual curation while keeping the model frozen.
These studies confirm that well-chosen exemplars, whether similarity-ranked, retrieval-selected, or explanation-enriched, can guide frozen LLMs to competitive one-step repairs. Open challenges include finding suitable examples for projects without a history, compressing prompts when defects span multiple lines, and controlling costs when majority-voting or other multi-sample strategies increase token usage.
3.3.
Retrieval-Augmented Generation Enhanced Prompting
Retrieval-augmented generation (RAG) enriches a single-turn repair prompt with external artifacts fetched on demand. By retrieving repository structure information
(Chen et al
.
,
2024
)
, security-fix templates
(Liu et al
.
,
2024b
)
, or domain-specific API knowledge encoded in a graph
(Ouyang et al
.
,
2025
)
, a frozen language model can ground its patch in concrete evidence instead of relying solely on parametric memory. Compared with plain zero- or few-shot prompts, RAG improves factual grounding and supplies missing context while deployment remains as light as a one-shot generation.
RLCE
targets repository‑level bugs that span multiple files. A static parser builds a lightweight project map and then retrieves only those out‑of‑file definitions and usages that interact with the faulty code; the selected fragments are appended to the prompt that asks GPT‑3.5 or GPT‑4 to “produce the fixed version”
(Chen et al
.
,
2024
)
. This single‑shot context expansion raises GPT‑3.5’s top-1 fix rate on their built 124‑bug RepoBugs suite from 22.6% to 56.0% and lifts GPT‑4 from 41.1% to 75.8%, more than doubling accuracy without extra inference rounds or model updates.
T-RAP
focuses on vulnerability repair. It first abstracts historical security fixes into edit-script templates
(Liu et al
.
,
2024b
)
, in a way similar to traditional repair techniques such as HDRepair
(Le et al
.
,
2016
)
. Given a new bug, the system retrieves the most relevant template and its concrete instance from a patch corpus, appends both to the buggy code, and asks a frozen code LLM (demonstrated with CodeT5 and GPT family models) to instantiate the fix in one pass. Experimental results show that T-RAP repairs 56.8% more vulnerabilities than the previous state-of-the-art VulRepair
(Fu et al
.
,
2022
)
under identical evaluation settings. The unique ingredient is template guidance: retrieval supplies a high-level edit pattern that narrows the search space, enabling the LLM to generate correct patches for complex security flaws without any iterative feedback.
DSrepair
retrieves structured API knowledge from a purpose‑built Data‑Science Knowledge Graph and injects the retrieved triples plus the localized buggy snippet into a single repair prompt for GPT‑3.5, GPT‑4, and two open-source code LLMs, DeepSeek-Coder
(Guo et al
.
,
2024
)
and Codestral
(AI,
2024
)
, without any fine‑tuning
(Ouyang et al
.
,
2025
)
. On the DS‑1000 benchmark
(Lai et al
.
,
2023
)
, it fixes 44.4%, 14.2%, 20.6%, and 32.1% more data‑science bugs than the best prior baseline while cutting prompt tokens by up to 34%, showing that knowledge‑graph evidence can outperform unstructured text retrieval in one‑shot repair.
These studies illustrate the versatility of RAG: knowledge-graph retrieval boosts domain-specific API fixes, repository-aware retrieval unlocks cross-file repair, and template-guided retrieval accelerates security patching, all while preserving the simplicity of a one-shot prompt and avoiding procedural or agentic orchestration.
3.4.
Analysis-Augmented Generation Enhanced Prompting
Analysis-augmented generation (AAG) feeds a frozen language model with artifacts from program analysis, such as compiler diagnostics, fault localization scores, data flow constraints, failing test logs, or execution traces. These artifacts typically appear in three forms: failing-test evidence that exposes runtime failures, semantics-aware slices that prune unrelated code, and concise execution traces that embed dynamic behavior. Recent systems illustrate each form in turn: D4C
(Xu et al
.
,
2024
)
injects failing-test evidence, Appatch
(Nong et al
.
,
2024
)
applies semantics-aware slices, and TracePrompt
(Haque et al
.
,
2025b
)
contributes concise execution traces. Each patch is grounded in concrete evidence and is generated in a single pass. Compared to plain zero-shot prompts, AAG consistently improves repair accuracy and keeps edits focused on fault-relevant code, while ensuring that extra context remains within the model window.
D4C
aligns the prompt with decoder-only models’ next-token objective and lets GPT-4 complete the whole function while embedding the failing test case and its output
(Xu et al
.
,
2024
)
. Without any fault-localization hints, D4C fixes 180 of 437 single-function bugs in Defects4J, 10% more than the previous state of the art that assumed perfect localization, with only ten samples per bug. The approach relies on dynamic evidence, so its gains diminish when tests give little diagnostic detail.
Appatch
applies semantics-aware scoping and adaptive exemplar prompting to vulnerability repair
(Nong et al
.
,
2024
)
. It slices the program to include only code relevant to the vulnerability, mines an exemplar database, and selects examples on the fly to guide patch generation. In evaluations on 306 real vulnerabilities, it raised F1 from 44.9% to 57.2% across four LLMs, outpacing baseline prompting by up to 98.9% and surpassing state-of-the-art static approaches by as much as 65.4%. Appatch also fixed seven of eleven zero-day vulnerabilities that none of the baselines could handle. Strengths include reduced context, tailored exemplars, and ensemble validation across models; limitations are the need for a known vulnerability location and extra token overhead from exemplar insertion.
TracePrompt
augments the buggy code and failing test with a structured execution trace produced by PySnooper
(Rachum et al
.
,
2019
)
, then issues one repair request to GPT-4
(Haque et al
.
,
2025b
)
. Across Refactory
(Hu et al
.
,
2019
)
, RunBugRun
(Prenner and Robbes,
2023
)
, and HumanEval-Java
(Jiang et al
.
,
2023a
)
, trace-based prompts improve GPT-4’s correct-program accuracy by up to 6% over error-only prompts. However, the benefit vanishes for GPT-3.5 and for traces that exceed 200 lines, showing that runtime context helps powerful models only when it is concise.
These studies reveal three complementary AAG strategies: semantics-aware slices narrow the search space, failing-test evidence enables direct debugging without prior localization, and compact execution traces inject runtime semantics. All approaches preserve the simplicity of one-shot prompting and avoid the need for parameter fine-tuning. However, each must balance the need for extra context against the limited tokens and potential prompt bias. Future work should explore adaptive artifact selection and summarization to keep this balance in large-scale settings.
3.5.
Discussion and Outlook
Prompt-based repair has evolved from succinct zero-shot instructions to prompts enriched with exemplar fixes, retrieved project fragments, and static or dynamic analysis outputs. Larger frozen language models consistently repair more bugs without requiring parameter updates, and they become even more effective when supplied with focused auxiliary information, such as highly similar bug-fix pairs, carefully selected repository or API snippets, or compact failing-test logs and execution traces. Conversely, verbose or loosely related context can distract the model and harm accuracy, underscoring the need to balance relevance against prompt length. Most current pipelines still rely on manual wording or heuristic retrieval, but evidence from CEDAR
(Nashid et al
.
,
2023
)
shows that automatic exemplar selection and prompt compression are already practical. Continued research on adaptive artifact gathering, scalable summarization, and systematic evaluation will be essential for making prompt-centric repair a dependable component of continuous-integration workflows and developer tooling.
4.
Procedural Approaches
Procedural approaches treat APR as a fixed pipeline where the language model runs only at scripted checkpoints and never alters its weights or the surrounding logic. Every choice about search scope, context retrieval, validation order, and iteration budget is hard-coded, which yields reproducible outcomes and predictable cost. Within this umbrella, four recurring subclasses can be identified. Test-in-the-loop pipelines alternate generation with unit tests and take each failure as an oracle
(Xia and Zhang,
2024
; Yin et al
.
,
2024
; Tang et al
.
,
2024
; Kong et al
.
,
2024
)
. Human-in-the-loop pipelines thread developer insight into the loop through hints, plans, or reviews that shape the next prompt
(Yang et al
.
,
2024c
; Takerngsaksiri et al
.
,
2024
; Zhao et al
.
,
2024b
)
. Retrieval-augmented pipelines, or RAG-in-the-loop, insert concise evidence fetched by static rules between calls
(Xia et al
.
,
2024
; Mansur et al
.
,
2024
; Yang et al
.
,
2025a
)
. Analysis-augmented pipelines, or AAG-in-the-loop, invoke compilers, debuggers, or security analyzers to feed diagnostics or traces that steer regeneration toward the root cause
(Brancas et al
.
,
2025
; Xiao et al
.
,
2025
; Fakih et al
.
,
2025
; Wei et al
.
,
2023
)
. These subclasses differ mainly in the source of the feedback they inject and in the auxiliary tools that collect it. At the same time, they all rely on scripted control to keep the repair deterministic.
4.1.
Test-in-the-Loop Pipelines
Test-in-the-loop pipelines keep an LLM frozen and alternate patch generation with automatic test execution. Lightweight conversational loops, exemplified by ChatRepair
(Xia and Zhang,
2024
)
, feed failing assertions back to the LLM and regenerate patches in the loop. Reasoning-enhanced variants such as ThinkRepair
(Yin et al
.
,
2024
)
cache a chain of thought and partial passes. Bandit-guided search, represented by REx
(Tang et al
.
,
2024
)
, allocates queries based on test rewards, whereas contrast-aware schemes like ContrastRepair
(Kong et al
.
,
2024
)
pair failing and passing tests to isolate the faulty logic. Because every step and data flow is predetermined by the script rather than the model, these pipelines differ from fully agentic frameworks while still turning the test suite into an iterative oracle that steers the LLM toward a correct fix.
ChatRepair
prompts GPT-3.5 or GPT-4 to propose a patch, executes the full test suite, then feeds the exact failing assertion messages plus the buggy lines back to the model for up to five regeneration rounds
(Xia and Zhang,
2024
)
. Its conversational prompts are lightweight and cost-efficient, letting ChatGPT fix 162/337 Defects4J bugs at roughly $0.42 per bug while requiring no auxiliary analysis. Strengths include minimal engineering effort and strong empirical performance on real Java defects. Weaknesses include prompt sensitivity and limited scalability to multi-hunk or cross-file bugs, as failure messages alone may not pinpoint the root cause. All loop conditions, timeouts, and data exchanges are hard-wired; the LLM only supplies patch text and never alters the surrounding script.
ThinkRepair
first asks a frozen ChatGPT to write an explicit chain-of-thought that diagnoses the bug, stores any partially correct patches that pass some tests, then iteratively re-prompts the model with those traces plus the remaining failing tests
(Yin et al
.
,
2024
)
. This two-phase Collect-Fix loop converts the test suite into a knowledge source, reusing previous reasoning to accelerate convergence. The explicit reasoning and knowledge pool significantly enhance repair success, lifting it to 98 fixed bugs on Defects4J, surpassing prior conversational methods without requiring additional tooling. Its drawback is longer prompts and higher token consumption, which may stress context limits on very large projects.
REx
(Refine-Explore-Exploit) frames iterative program repair as a Thompson-sampled multi-armed bandit
(Tang et al
.
,
2024
)
. It views every partial patch as an arm whose reward is the proportion of tests currently passing. Starting from a pool of seed fixes, the algorithm samples from each arm’s Beta posterior, chooses the most promising candidate, and prompts GPT-4 with its remaining failing tests. This adaptive explore-exploit policy reduces LLM calls by roughly 2- to 5-fold on challenging benchmarks compared to breadth-first, greedy, or fixed-width schedules. On the Nonlinear Loop Invariant dataset, REx solves 73.7 percent of tasks within 300 GPT-4 queries, surpassing the best specialized solver’s 60.5 percent record. Performance still depends on a well-calibrated Beta prior; if the prior is off, the search can miss rare but vital repair paths.
ContrastRepair
augments conversation-based APR by supplying ChatGPT with a contrastive pair of nearly identical test cases (one failing and one passing) to focus the model on the specific code change that triggers the bug
(Kong et al
.
,
2024
)
. It repairs 143 of 337 bugs on Defects4J
(Just et al
.
,
2014
)
, and it also achieves the best results on QuixBugs
(Lin et al
.
,
2017
)
and HumanEval-Java
(Jiang et al
.
,
2023a
)
. The authors demonstrate that selecting the passing test with the smallest Damerau-Levenshtein distance
(Damerau,
1964
; Levenshtein et al
.
,
1966
)
from the failing test yields richer feedback and reduces the number of conversation rounds required for a correct patch. However, this method relies on the presence of at least one closely matching passing test and extra retrieval time, so its benefit diminishes when no closely matching passing case exists, when generating one by mutation exceeds the time budget, or when the synthetic passing test hides the real fault.
These representatives illustrate two consistent patterns. First, richer feedback yields higher fix rates: moving from raw assertion messages to contrastive test pairs, chain-of-thought traces, or adaptive candidate selection progressively boosts success without altering model weights. Second, feedback granularity trades off against resource usage. Lightweight conversations scale to hundreds of bugs at minimal cost, whereas trace-driven, contrast-driven, or search-intensive loops achieve greater accuracy at the expense of longer prompts, more LLM calls, and added engineering complexity. A promising future direction is an adaptive tiered pipeline that escalates from inexpensive cues to detailed analysis only when simpler signals fail, balancing efficiency with effectiveness across diverse defect types.
4.2.
Human-in-the-Loop Pipelines
Earlier non-LLM studies have underscored the necessity of a human in the loop for APR
(Geethal et al
.
,
2023
; Sobania et al
.
,
2023
)
. Human-in-the-loop pipelines embed frozen LLMs in a structured workflow that alternates between the LLMs’ inference and human insight. Recent work spans interactive tutoring for novice programmers
(Yang et al
.
,
2024c
)
, planner-and-coder collaborations on industrial issues
(Takerngsaksiri et al
.
,
2024
)
, and reviewer-driven patch refinement
(Zhao et al
.
,
2024b
)
. For each human-in-the-loop approach, progress occurs when the LLM revises its patch after receiving new human feedback, such as tutor hints, input labels, design rationales, or reviewer advice.
CREF
partners a programming tutor with a frozen GPT-4 in an interactive repair dialogue
(Yang et al
.
,
2024c
)
. Each cycle shows the model the buggy function, failing tests, and the tutor’s natural-language hint. The tutor then reviews the candidate’s patch, supplying a fresh hint or approval that becomes part of the next prompt. Because new human guidance is injected at every turn, the dialogue converges quickly and lifts top-5 correctness to 76.6% on the 1,239-bug
TutorCode
(TutorCode,
2024
)
benchmark, 17-25% above no-tutor baselines.
HULA
is a human-in-the-loop LLM agent framework, where an AI Planner and an AI Coding Agent work with a human engineer to localize files, draft a coding plan, and generate code patches for each issue
(Takerngsaksiri et al
.
,
2024
)
. Experimental results on SWE-bench, the planner reached 86% file-recall and the coder attained 45% LLM-based code-similarity, while in an online study with 663 real Jira issues 82% of plans were approved and 56 pull requests were merged. The authors find that detailed issue descriptions and interactive human feedback are critical, since practitioner agreement rises when engineers enrich descriptions and review agent output. Nevertheless, HULA still struggles to guarantee functional correctness beyond unit tests and requires substantial context preparation.
DRCodePilot
embeds frozen GPT-4 in a dialogue-style loop that repeatedly injects developer design rationales and reviewer-style feedback
(Zhao et al
.
,
2024b
)
. Each cycle starts with DRMiner
(Zhao et al
.
,
2024c
)
-extracted solution information, letting GPT-4 locate the buggy segment and draft a patch; a tuned CodeT5P
(Wang et al
.
,
2023
)
then supplies a reference patch, while an identifier recommender offers renaming hints. GPT-4 reflects on this mixed human feedback, producing a refined fix. On a new 938-issue Flink and Solr benchmark, it yields 109 and 18 exact-match patches, respectively, 4.7x and 3.6x more than GPT-4 zero-shot, with CodeBLEU gains of 5.4% and 3.9%.
These studies illustrate complementary avenues for leveraging human insight into procedural repair loops, ranging from issue-tracker rationales to iterative tutor coaching, developer-supplied documents and hints, reviewer comments, and expert Socratic questioning. Across these settings, human feedback injected between LLM generations transforms a frozen model into an effective repair partner, while minimizing computational cost and workflow complexity.
4.3.
RAG-in-the-Loop Pipelines
RAG-in-the-Loop pipelines keep the LLM frozen and insert a deterministic retrieval stage between successive generations so that each new prompt is enriched with fresh, highly targeted evidence. The control flow is scripted by the designer rather than chosen by the model, placing these methods squarely in the procedural paradigm. Within this paradigm, hierarchical repository pruning exemplified by Agentless
(Xia et al
.
,
2024
)
, forum-augmented iteration as used in RAGFix
(Mansur et al
.
,
2024
)
, and knowledge-graph expansion adopted in KGCompass
(Yang et al
.
,
2025a
)
all show that precise retrieval can raise repair accuracy while containing token cost.
Agentless
follows a three-phase loop that first asks GPT-4o to rank suspicious files, then shows only their signatures so the model can pick concrete edit lines, and finally reveals full code for patch generation, followed by test validation
(Xia et al
.
,
2024
)
. The hierarchical retrieval supplies exactly the required context at each stage and avoids exposing the entire repository up front. On SWE-bench Lite, the initial pipeline with GPT-4o repaired 32.0% of issues at about $0.70 per bug, outperforming many tool-driven autonomous agents with much less tokens. More recently, Agentless has been adopted by various leading companies (including OpenAI, Meta, and DeepSeek) and inspired the design of various other recent software agents. While promising, the repository traversal can be inefficient or imprecise on very large projects, and the fixed three rounds may under-explore complex defects, suggesting adaptive depth or early-exit heuristics.
RAGFix
targets Python errors by mining a six-million-post Stack Overflow vector knowledge graph: after an initial failure, it extracts the stack trace, retrieves the most relevant discussions, summarizes them, and prepends the advice to a follow-up GPT-3.5 or Llama-3 prompt
(Mansur et al
.
,
2024
)
. The system iterates once or twice, each cycle combining feature extraction, retrieval, and regeneration, which markedly raises pass@1 accuracy on the HumanEvalFix
(Muennighoff et al
.
,
2023
)
benchmark, especially for small 8b-parameter models that lack strong built-in API knowledge. Leveraging real developer discussions provides rich, domain-specific hints without any parameter updates. Effectiveness depends on high-quality forum matches; therefore, projects that rely on proprietary APIs may require an in-house corpus or hybrid retrieval sources.
KGCompass
converts a repository and its issue tracker into a heterogeneous knowledge graph, then, before each regeneration, expands from the buggy node to fetch the twenty most relevant code blocks along dependency edges
(Yang et al
.
,
2025a
)
. These snippets and the current failing assertions are concatenated into the next GPT-4 prompt, providing high-signal structural context. The method fixes 46.0% of SWE-bench Lite issues while achieving 51.3% function-level localization accuracy at roughly $0.20 per bug. On the SWE-bench Lite leaderboard, KGCompass achieves the best Claude 3.5 Sonnet score at 46.0% resolved and the best DeepSeek-V3 score at 36.7% resolved. Constructing and updating the knowledge graph incurs pre-processing overhead and can miss dynamic links, such as reflection. Incremental graph maintenance and lightweight dynamic traces are promising extensions.
These studies confirm that designer-defined retrieval, hierarchical pruning, forum mining, search-tree feedback, or graph expansion delivers concise, high-signal context that steers a frozen model toward correct edits while keeping low costs. Remaining challenges include pre-processing overhead, coverage of dynamic behavior, and balancing retrieval granularity against token economy; addressing these issues will further narrow the gap between procedural RAG pipelines and fully autonomous repair agents.
4.4.
AAG-in-the-Loop Pipelines
Analysis-augmented generation (AAG) pipelines interleave an automated program analysis pass with LLM repair steps. Evidence can stem from logical inconsistency sets exploited by FormHe
(Brancas et al
.
,
2025
)
, from semantics-based token pruning in Repilot
(Wei et al
.
,
2023
)
, or static and hybrid security analyzers such as CodeQL
(De Moor et al
.
,
2007
)
adopted by PredicateFix
(Xiao et al
.
,
2025
)
and the exploit validators embedded in LLM4CVE
(Fakih et al
.
,
2025
)
. These signals guide regeneration without relying solely on unit tests.
Repilot
leverages a frozen LLM with a semantics-based Completion Engine—concretely, the incremental parser and code-completion API of
Eclipse JDT Language Server
(Foundation,
2023
; Foundation and Wei,
2023
)
, which inspects the partial AST, enumerates type-, scope-, and import-consistent continuations, prunes invalid tokens, and actively completes rare identifiers during autoregressive decoding
(Wei et al
.
,
2023
)
. The workflow iterates token by token: the LLM supplies a probability list for the next token, the engine eliminates options statically infeasible, and occasionally inserts a full identifier when only one continuation type-checks, after which generation resumes. Evaluated on single-hunk Java bugs from
Defects4J
1.2/2.0, Repilot fixes 66 and 50 bugs, respectively—27 % and 47 % more than prior state-of-the-art APR tools—and sustains a 66 % compilation rate at 30 samples per bug. Because static analysis is consulted for every partial program, Repilot delivers markedly higher validity and unique fixes but incurs roughly 7 % overhead for CodeT5-large
(Wang et al
.
,
2021
)
and negligible overhead for InCoder-6.7B
(Fried et al
.
,
2022
)
. The authors argue that such fine-grained pruning is orthogonal to model choice and can be generalized to other generation tasks. However, scalability to multi-file projects and languages beyond Java remains an open question.
FormHe
combines an ASP solver with a fine-tuned LLM for student assignments
(Brancas et al
.
,
2025
)
. The solver first computes Minimal Strongly Inconsistent Correction Subsets and other hints, identifying the rules that violate the reference specification. These hints form a compact prompt for the LLM, which rewrites only the suspicious rules. If the repaired program still produces extra or missing answer sets, the solver extracts new MSICSs
(Kullmann,
2009
)
and the loop repeats. In classroom data, the tool pinpointed faulty lines in
94
%
percent
94
94\%
94 %
of submissions and produced fully correct repairs for
58
%
percent
58
58\%
58 %
of the incorrect cases.
PredicateFix
targets security alerts raised by CodeQL
(De Moor et al
.
,
2007
)
and GoInsight. Their analyzer inspects the rule predicates behind an alert, derives a bridging predicate that links the defect to missing sanitization, and then retrieves key examples that satisfy that predicate
(Xiao et al
.
,
2025
)
. These examples, along with the original alert, are incorporated into a retrieval-augmented prompt, guiding GPT-4 or other models to generate a patch. After each proposal, the analyzer reruns; unresolved alerts trigger another round while already-fixed code is frozen. Across 6,027 CVE-based alerts, the pipeline raised the number of correct repairs by
27.1
%
percent
27.1
27.1\%
27.1 %
-
72.5
%
percent
72.5
72.5\%
72.5 %
relative to plain RAG baselines.
LLM4CVE
presents an iterative vulnerability-repair loop for real-world C and C++ functions
(Fakih et al
.
,
2025
)
. The pipeline first asks an LLM for a candidate fix, then applies a combination of static heuristics, compilation checks, and custom proof-of-concept exploits to judge whether the vulnerability is eliminated. Failure feedback, including compiler errors and exploit traces, is summarized and fed back into the next prompt. Using Llama-3-70B
(Grattafiori et al
.
,
2024
)
, three feedback rounds improved ground-truth similarity by
20
%
percent
20
20\%
20 %
and earned a human quality score of
8.51
/
10
8.51
10
8.51/10
8.51 / 10
.
Continuous analyzer feedback filters hallucinations, improves localization, and reduces overfitting to weak oracles. This benefit comes at the cost of longer running times and larger prompts, especially when many alerts remain. Future work should further cut overhead by reusing partial analysis results.
4.5.
Discussion and Outlook
Procedural workflows provide predictable cost and reproducible behavior because the script predetermines every retrieval step, test execution, and human intervention. Results from ChatRepair, ThinkRepair, Agentless, and KGCompass indicate that repair accuracy rises as the feedback given to a frozen model becomes more precise; structured traces, knowledge-graph context, and reviewer comments offer clearer guidance than raw assertion text. Future work can improve efficiency by prioritizing feedback according to its information value, so that prompts contain only the most helpful facts, and by allowing the loop to increase its analytical depth only when simpler cues are insufficient. Integrating firm control of scripted pipelines with small autonomous routines for complex faults may extend coverage without incurring additional costs. These advances will support the reliable adoption of LLM-based repair in continuous integration practices.
5.
Agentic Approaches
Agentic frameworks delegate the choice of each repair step to the language model, rather than prescribing a fixed sequence in code. The key distinction is straightforward: when handwritten logic selects the next action, the approach is procedural, whereas a model-driven choice makes it agentic. Within this category, autonomy rises along three tiers. Tool-augmented agents place one model at the center and let LLMs call repository utilities, build or test commands, and even perform graphical actions, while the outer loop stays static
(Yang et al
.
,
2024a
,
b
; Wang et al
.
,
2024
; Bouzenia et al
.
,
2024
; Zhang et al
.
,
2024b
; Luo et al
.
,
2025
; Liu et al
.
,
2025
)
. LLM-as-judges detach generation from evaluation by adding a critic LLM that scores or ranks patches, guiding an external search without executing code
(He et al
.
,
2025
; Zhou et al
.
,
2024c
; Li et al
.
,
2024b
; Yadavally et al
.
,
2025
)
. Self-controlled systems hand one or more LLMs full authority over planning, delegation, and termination, enabling them to tackle function-level or multi-file bugs at the cost of heavier coordination
(Tao et al
.
,
2024
; Antoniades et al
.
,
2024
; Örwall,
2024
; Su et al
.
,
2025
)
. The remainder of this section examines these three paradigms in depth.
5.1.
Tool-Augmented Agents
Tool-augmented agents place a frozen LLM at the center of a fixed perceive-think-act loop and expose a curated toolbox to that loop. The skeleton which “observe the state, reason, select a tool, apply it, repeat” is handwritten and never reordered at run time; the LLMs are limited to deciding which provided tool to call or whether to stop. Systems that follow this pattern include SWE-Agent
(Yang et al
.
,
2024a
)
, SWE-Agent M
(Yang et al
.
,
2024b
)
, OpenHands
(Wang et al
.
,
2024
)
, RepairAgent
(Bouzenia et al
.
,
2024
)
, AutoCodeRover
(Zhang et al
.
,
2024b
)
, LANTERN
(Luo et al
.
,
2025
)
, and VulDebugger
(Liu et al
.
,
2025
)
, all of which improve over one-shot prompting by letting LLMs choose among grep, compilation, testing, translation, or debugging actions while the outer control flow stays static.
SWE-Agent
(Yang et al
.
,
2024a
)
uses GPT-4 Turbo in a ReAct
(Yao et al
.
,
2023
)
loop that interleaves
git_grep
, targeted file edits, and unit-test runs to drive repair without any predefined call order. In large-scale experiments on SWE-bench
(Jimenez et al
.
,
2024
)
it fixed 12.47% of 2294 real issues, outperforming prior scripted methods while requiring no fine-tuning. The agent’s chief advantage is adaptability, as the model can dynamically choose the tool that seems most informative at each stage. Its drawback is cost: every reasoning step consumes new tokens and runtime, so the repair process is computationally expensive. Moreover, SWE-Agent cannot invent brand-new actions at run time; it can only select from the predefined toolkit registered by the authors.
SWE-Agent M
extends SWE-Agent by adding a
build_and_screenshot
tool that compiles the project, launches a headless browser, captures the rendered UI, and feeds the image to GPT-4V for inspection
(Yang et al
.
,
2024b
)
. On their built SWE-bench Multimodal benchmark, it increases the fix rate by 2.3 percentage points over the original agent while maintaining the same reasoning loop, indicating that lightweight visual cues can help resolve issues rooted in front-end behavior without redesigning the core architecture.
OpenHands
broadens the action set by wrapping compiler options, package-manager queries, and build-system toggles as callable web APIs and guides GPT-4 through an explicit step-by-step plan
(Wang et al
.
,
2024
)
. On HumanEval-Java
(Jiang et al
.
,
2023a
)
, it cut the average iterations to reach a passing solution by about thirty percent relative to a comparable agent that lacked these extra tools. The wider tool menu and structured planning yield higher coverage and faster convergence on a diverse range of bugs. However, integrating and orchestrating many external actions adds engineering overhead, and the system still depends on the model’s judgment to apply each tool correctly.
AutoCodeRover
views each failing test as a sub-goal
(Zhang et al
.
,
2024b
)
. It navigates the abstract syntax tree to focus the LLM on suspicious functions, applies spectrum-based fault localization when tests exist, and retests immediately after every patch. The agent repaired about 19% of SWE-bench Lite issues at a mean cost of $0.43 per bug. Structured context retrieval enhances search precision and minimizes tokens. Effectiveness drops when tests are weak or the project lacks a clear modular structure.
RepairAgent
wraps an LLM inside a finite-state controller that exposes tools for reading files, running tests, compiling code, and editing sources
(Bouzenia et al
.
,
2024
)
. The model chooses actions, observes outputs, and loops until tests pass or progress stalls, reaching 164 fixes on the Defects4J v1.2/2.0 benchmark. Tool freedom lets the agent mimic a developer and achieve state-of-the-art accuracy on this suite. Long exploratory sessions consume many tokens, and careful guardrails are required to avoid infinite loops.
LANTERN
tackles low-resource languages by translating buggy code into a language where the LLM is stronger, repairing it there, and translating the patch back
(Luo et al
.
,
2025
)
. A decision module picks the intermediate language, and iterative testing guides further rounds of translation and refinement. On the xCodeEval
(Khan et al
.
,
2024
)
benchmark, it raised Rust fix rates by over 22% and improved other under-represented languages as well. Cross-language transfer leverages the strengths of LLMs beyond the source language. Accurate round-trip translation is challenging, and the multi-stage process introduces latency and the risk of semantic drift.
VulDebugger
embodies a “debug like a human” philosophy for security repair
(Liu et al
.
,
2025
)
. Starting from a proof-of-concept crash, the agent launches the program under a debugger, compares the
actual
runtime state with
expected
crash-free constraints, and iteratively edits code until the constraints hold. Across 50 real-world C/C++ projects, VulDebugger fixed 60% of vulnerabilities, more than doubling prior state-of-the-art security agents. Dynamic state inspection pinpoints root causes that static retrieval misses, but the heavy reliance on platform-specific debuggers complicates deployment and slows throughput.
In summary, tool-augmented agents demonstrate that granting an LLM selective tool access significantly enhances fix rates compared to procedural scripts. However, every additional reasoning step and external call still follows the same static loop. Future work should consider caching tool outputs, incorporating lightweight heuristics, or adaptively adjusting the reasoning budget to maintain flexibility while reducing the efficiency gap with purely scripted pipelines.
5.2.
LLM-as-Judges
LLMs can serve not only as code generators but also as judges that evaluate candidate patches. This discriminative role, highlighted by He
et al.
(He et al
.
,
2025
)
, positions them as scalable proxies for human reviewers when assessing whether a change fixes a defect or eliminates a vulnerability. Concrete judge modules now appear in 4 emerging lines of work: differential patch testing for benchmark validation
(Wang et al
.
,
2025
)
, automatic patch correctness assessment
(Zhou et al
.
,
2024c
)
, security-fix isolation
(Li et al
.
,
2024b
)
, and reference-based execution-free critique
(Yadavally et al
.
,
2025
)
. Each line integrates an LLM critic into an APR pipeline to filter, rank, or label patches.
LLM4PatchCorrect
uses in-context learning with an LLM for code to judge whether a candidate patch is correct by jointly processing bug descriptions, failing tests, execution traces, test coverage, and previously labeled patches
(Zhou et al
.
,
2024c
)
. Using StarCoder as the backbone and evaluated on public automatic patch correctness assessment (APCA) datasets (Defects4J
(Just et al
.
,
2014
)
and BEARS
(Madeiral et al
.
,
2019
)
), it achieved 84.4% accuracy and an 86.5% F1 score without requiring any labels from the target repair tool. In this way, LLM4PatchCorrect can reduce the manual labeling effort when building a model to automatically assess the correctness of generated patches of new APR tools. Both the training and test bugs originate from a limited set of projects, so the tool may not generalize well to other software.
VulSifter
identifies the lines in a security-related commit that remove a vulnerability while ignoring cosmetic edits
(Li et al
.
,
2024b
)
. It feeds the full diff and vulnerability description into an LLM, then applies handcrafted heuristics to discard incidental changes before accepting the patch. After scanning 5.3 million commits from 127 thousand projects, the workflow isolates 11,632 verified security fixes, and models trained on this purified data generalize better than those trained on raw commits. The LLM-rule hybrid yields high precision, but because it makes decisions after the commit, VulSifter cannot issue real-time alerts during an active repair loop.
Execution-Free Critic
supplies instant feedback by comparing a candidate patch with a known ground-truth fix without running code or tests
(Yadavally et al
.
,
2025
)
. The critic LLM inspects each modified region, reasons about type safety and semantics, and predicts whether the edited program will compile and behave as the reference solution. On a repository-level benchmark, it matched actual test outcomes in 84.8% of cases and achieved a token-level judgment F1 of 0.916, surpassing static metrics and prior heuristics by up to 72%. Its first advantage is speed: removing build and test execution slashes evaluation latency in multi-step repair loops. Second, token-level commentary highlights exactly which parts of the candidate diverge from the oracle, giving search algorithms fine-grained guidance. The method, however, presupposes access to a correct patch, so it mainly fits evaluation or teacher-student training scenarios rather than real-world debugging. Performance also drops when large, cross-file patches overflow the model context, exposing the usual length limits of transformer critics.
PatchDiff
(Wang et al
.
,
2025
)
pioneers call-trace-guided differential patch testing: it identifies functions touched by a candidate patch, prunes surrounding context, and prompts GPT-4o-mini to generate unit tests that pass under the oracle patch but fail under the candidate, thereby acting as an automated referee. Evaluated on the 500-task SWE-bench Verified benchmark and three leading agents (CodeStory
(CodeStoryAI contributors,
2025
)
, LearnByInteract
(Su et al
.
,
2025
)
, and OpenHands
(Wang et al
.
,
2024
)
), running all developer tests already invalidates 7.8% of “plausible” patches. In contrast, PatchDiff’s tests expose behavioral divergence in another 29.6%, and manual inspection confirms 28.6% of those as incorrect, inflating leaderboard scores by approximately 6.4 percentage points. The study reveals that most false positives originate from weak test suites and subtle “similar-yet-divergent” implementations, indicating that LLM-driven differential testing can rapidly identify semantic errors without requiring the full execution of the regression suite.
5.3.
Self-Controlled System
Self-controlled systems remove the handwritten skeleton altogether. One or more LLMs generate or revise the global plan at run time, spawn new sub-tasks when needed, and decide when to terminate, so the model, not the script, controls the entire outer loop. Representative examples are MAGIS
(Tao et al
.
,
2024
)
, which distributes work to four specialized roles; SWE-Search
(Antoniades et al
.
,
2024
; Örwall,
2024
)
, which couples LLMs with Monte Carlo tree search to debate and apply patches; and Learn-by-Interact
(Su et al
.
,
2025
)
, which lets a single model explore an environment, refine its strategy, and distill the trajectory into reusable instructions. With full control, these agents can tackle multi-file or cross-module defects but incur higher coordination costs and safety risks.
MAGIS
models a software team with four role-specific agents: a Manager plans high-level steps, a Repository Custodian pinpoints relevant files, Developer agents propose edits, and a QA agent validates patches
(Tao et al
.
,
2024
)
. The agents communicate through shared memory, iteratively refine the plan, and trigger new sub-tasks until all tests pass or a time limit expires. On SWE-bench Lite, it fixed 16.67% of real GitHub issues, an eight-fold gain over a single-agent GPT-4 baseline. Division of labor provides MAGIS with a strong repository coverage and internal quality checks. The price is heavy coordination overhead and modest absolute success, leaving many hard bugs unresolved.
SWE-Search
combines Monte Carlo Tree Search with a multi-agent control loop in which GPT-4o iteratively searches the repository, plans edits, and debates candidate patches before applying a fix
(Antoniades et al
.
,
2024
; Örwall,
2024
)
. On SWE-bench Lite, the system raises the solve rate to 31% with GPT-4o and delivers a 23% relative gain across five LLMs, while the Claude 3.5 Sonnet achieves 39% fixes at 2.7 issues per dollar. However, the search depth scales with inference-time computation and has been noted as “probably pretty expensive,” pointing to future work on cost-aware depth control and quicker repository traversal.
Learn-by-Interact
is a self-controlled agentic framework that lets an LLM explore a new software or web environment, plan its action sequence, execute those actions, and then retrospectively distill the trajectory into reusable instructions—so the model, not a script, decides every step of the outer loop, satisfying the 5.3 criterion for full autonomy
(Su et al
.
,
2025
)
. They fine-tune a Codestral-22B backbone on the synthesized trajectories and also demonstrate a training-free variant in which Claude-3.5 Sonnet retrieves the distilled instructions at run time to guide its decisions. On SWE-bench and other benchmarks, Learn-by-Interact improves in-context learning accuracy by up to 12.2% and supervised fine-tuning performance by 19.5% over best baselines. However, it relies on detailed and accurate environmental documentation; when documentation is sparse or rapidly changing, the data-synthesis phase can yield low-quality trajectories and incur substantial computational overhead.
Self-controlled agents, therefore, deliver the highest flexibility and already outperform simpler agents on public benchmarks. Three lessons emerge. First, explicit role separation or self-generated sub-goals narrows the search space without sacrificing autonomy. Second, stable feedback signals such as full test suites or critical debates prevent blind exploration. Third, careful cost management remains crucial because token budgets, tool latency, and coordination overhead can offset accuracy gains. Continued progress on adaptive stopping rules, incremental context caching, and lightweight self-reflection is essential before these fully autonomous agents can meet the throughput and reliability demands of continuous integration.
5.4.
Discussion and Outlook
Future research in agentic repair should emphasize cost-aware planning that caches intermediate results, prunes unproductive branches, and calls judgment modules only when their expected benefit justifies the extra computational resources, thereby reducing latency. Robust context management is also essential: agents must retain only the most relevant code fragments, tests, and analysis artifacts so that large repositories remain within the model’s context window without losing critical detail. Reliability will improve when lightweight static checks and policy guards intercept infinite loops or unsafe edits before they reach version control, satisfying continuous integration requirements. Finally, a tiered workflow that applies inexpensive heuristics to straightforward defects and escalates more complex cases to a fully autonomous agent can strike a balance between efficiency and autonomy. Sustained attention to these directions can elevate current prototypes into dependable tools for everyday software engineering practice.
Table 3
.
Detailed Information of LLM-based APR Systems
Sub-Paradigm
System
Training Dataset
Representative Result
Assumption
Base Model
Benchmark
Metric
Result
Fine-Tuning
Full Fine-Tuning
Huang (2023)
Recoder dataset
CodeT5
Defects4J v1.2/2.0
pass@5
82/107
Perfect Fault Localization
Jiang (2023)
Recoder dataset
Incoder 7B
Defects4J v1.2/2.0
pass@10
31/138
Perfect Fault Localization
VulMaster
CVEFixes, Big-Vul
CodeT5
CVEFixes
full match
20%
train/test split, requires CVE type
RepairCAT
APPS
StarCoder-1B
APR Competition 2024
pass@1000
14%
Fine-Tuning
PEFT
RepairLlama
Megadiff
CodeLlama 7B
HumanEval-Java
pass@10
67.28%
Perfect Fault Localization
MORepair
TutorLLMCode
CodeLlama 13B
HumanEval-Java
pass@10
77.90%
Luo (2024)
TutorCode
CodeLlama 13B
HumanEval-Java
pass@10
76.88%
Li (2024)
APR Instruction
DeepSeek-Coder 7B
HumanEval-Java
pass@10
68.10%
Perfect Fault Localization
Ruiz (2025)
Recoder dataset
DeepSeek-Coder 7B
HumanEval-Java
pass@10
78.53%
Perfect Fault Localization
Fine-Tuning
Knowledge Distilling
KNOD
GitHub
/
Defects4J v1.2/2.0
pass@1000
122/837
Perfect Fault Localization
DistiLRR
MBXP
CodeLlama-7B
HumanEval-Perl
pass@1
42.10%
train/test split
NARRepair
selfAPR
CodeT5
Defects4J v1.2/2.0
pass@1
110/127
Perfect Fault Localization
Fine-Tuning
RLFT
RePair
CodeNet4Repair
StarCoder-16B
CodeNet4Repair
pass@5
65.66%
train/test split
SecRepair
InstructVul
CodeGen2-7B
InstructVul
F1
82
train/test split
SWE-RL
Seed RL
Llama3 70B
SWE-bench Verified
pass@1
41.00%
with Agentless pipeline
AdaPatcher
ACPR
CodeLlama-7B
ACPR
pass@1
67.57%
train/test split
Smart-LLaMA-DPO
built trainset
Llama3.1 8B
test split
F1
83.4
train/test split
Fine-Tuning
Context-Enriched
TraceFixer
CodeNet
CodeT5-small
CodeNet
pass@10
87%
InferFix
InferredBugs
CodeX 12B
InferredBugs
pass@1
76.80%
train/test split
PyTy
PyTyDefects
CodeT5
PyTyDefects
full match
54.40%
train/test split
NTR
TRANSFER
CodeLlama-70B
HumanEval-Java
pass@100
83.44%
Perfect Fault Localization
Prompting
Zero-Shot
AlphaRepair
CodeBERT
Defects4J v1.2/2.0
top@k (5h)
74/473
Perfect Fault Localization
Prenner (2022)
CodeX-175B
Quixbugs
pass@1
37/80
Perfect Fault Localization
Fan (2023)
CodeX-175B
LMDefects
pass@5
46/113
Tian (2023)
GPT-3.5 Turbo
LeetCode
pass@5
105/120
Prompting
Few-Shot
Xia (2023)
CodeX 12B
Defects4J v1.2
pass@600
99/255
Perfect Fault Localization
Gao (2023)
CodeX-175B
B2F small
full match
32.25%
Ahmed (2023)
CodeX-175B
MODIT
pass@30
31.80%
CEDAR
CodeX-175B
ATLAS
full match
76.55%
Prompting
+ RAG
T-RAP
CodeT5
Big-Fixes
pass@10
25.80%
Perfect Fault Localization
RLCE
GPT-4
RepoBugs
pass@1
81.45%
Dsrepair
DeepSeek-Coder V2
DS-1000
pass@1
29.18%
Prompting
+ AAG
D4C
GPT-4
Defects4J v1.2/2.0
pass@10
180/437
single-function bugs
Appatch
Claude-3.5 Sonnet
Zero-Day
F1
36.46
TracePrompt
GPT-4
HumanEval-Java
accuracy
71.30%
Procedural
Test-in-the-Loop
ChatRepair
GPT-3.5
Defects4J v1.2/2.0
pass@500
162/337
single-function bugs
ThinkRepair
GPT-3.5
Defects4J v1.2/2.0
pass@25
98/255
single-function bugs
Rex
GPT-4
LoopInv
pass@300
73.70%
ContrastRepair
GPT-3.5
HumanEval-Java
pass@40
84.05%
Procedural
Human-in-the-Loop
CREF
GPT-4
TutorCode
avg@5
76.60%
requires tutor guidance
HULA
GPT-4
SWE-bench Verified
pass@1
31%
requires human feedback
DRCodePilot
CodeT5+
Flink
full match
15.27%
requires design-rationale logs
Procedural
RAG-in-the-Loop
Agentless
GPT-4o
SWE-bench Lite
pass@1
32%
RAGFix
Llama3 70B
HumanEvalFix
pass@1
78%
KGCompass
Claude-3.5 Sonnet
SWE-bench Lite
pass@1
46%
Procedural
AAG-in-the-Loop
Repilot
Incoder 7B
Defects4J v1.2/2.0
pass@5000
116/273
single-hunk bugs
FormHe
Gemma 2B
Student Submissions
pass@1
94.20%
PredicateFix
Claude-3.5 Sonnet
CVE-2020-13946
pass@1
81/117
LLM4CVE
Llama3 70B
CVEFixes
CodeBLEU
+20%
Agentic
Tool-Augmented
SWE-Agent
GPT-4 Turbo
SWE-bench Lite
pass@1
18.00%
SWE-Agent M
GPT-4o
SWE-bench Multimodal
pass@1
12.20%
OpenHands
Claude-3.5 Sonnet
SWE-bench Lite
pass@1
26%
AutoCodeRover
GPT-4
SWE-bench Lite
pass@1
19.00%
RepairAgent
GPT-3.5
Defects4J v1.2/2.0
pass@1
164/835
LANTERN
DeepSeek-V3
Rust subset of xCodeEval
pass@10
87.67%
VulDebugger
GPT-4
50 of ExtractFix and ARVO
pass@1
60%
Agentic
LLM-as-Judges
VulSifter
GPT-4
CleanVul
F1
82%
LLM4PatchCorrect
StarCoder-7B
Defects4J v1.2/2.0
AUC
76.9
Execution-free Critic
Claude-3 Opus
SWE-bench
F1
91.60%
PatchDiff
GPT-4o-mini
SWE-bench-Verified
accuracy
28.60%
Agentic
Self-Controlled System
MAGIS
GPT-4
SWE-bench Lite
pass@1
16.67%
SWE-Search
Claude 3.5 Sonnet
SWE-bench Lite
pass@1
39.00%
Learn-by-Interact
Claude-3.5 Sonnet
SWE-bench
pass@1
60.00%
6.
Open Challenges
Despite rapid progress, LLM-based APR still faces several open problems that cover the four paradigms.
Training and deployment cost.
Fine-tuning large checkpoints needs many GPUs, long wall-clock hours, and sizable energy budgets. Even token-efficient adapters must still process millions of tokens. During inference, procedural and especially agentic workflows frequently call the LLM, invoke external tools, and rerun tests. Each round consumes thousands of tokens; running the loop locally demands high-memory GPUs, while sending it to a commercial LLM incurs substantial token charges. These long, costly sessions often exceed the few-minute latency and budget limits typical of continuous-integration pipelines, which makes real-world deployment challenging.
Evaluation reliability.
Benchmarks often overlap with pre-training data, which causes
data leakage
and inflated scores. Weak oracles let a patch pass if any test succeeds, and underspecified test suites can miss semantic faults. This leads to
patch overfitting
: the model produces a plausible patch that passes every available test but still contains hidden errors. Stricter suites, extra hidden tests, and leakage-excluded datasets frequently reveal large accuracy drops. Some studies attempt to compensate by having experts manually judge patch correctness; however, manual review introduces reviewer bias and does not scale due to the cost of human verification.
Workflow robustness.
The repair process is highly sensitive to multiple factors. Minor changes in prompt wording, sampling temperature, or random seeds can change the generated patch and may turn a successful repair into a failure. In agentic workflows, this randomness accumulates across steps, so two runs of the same system can follow different tool sequences and yield different results. Language models may also produce invalid commands, ignore provided rules, or loop too long, which makes the total running time unpredictable. These issues make it hard to guarantee repeatable outcomes or keep running costs within fixed limits in real-world pipelines.
Retrieval and context management.
Most RAG pipelines still rely on embedding-based similarity search, which often misses some of the key files or functions and gives no recall guarantee. Even when relevant snippets are found, the added context can push the prompt beyond the LLM’s context limitation, limiting the effectiveness of RAG. Recent adaptive-memory systems, A-MEM, store each interaction as a structured note, maintain a link graph, and supply only a compact top-
k
𝑘
k
italic_k
context, thereby improving recall while staying within the token budget
(Xu et al
.
,
2025
)
. AAG pipelines generate diagnostics and traces directly from program analysis; however, current LLMs treat this structured data as plain text and fail to exploit its logical structure in a meaningful way.
Security and trust.
LLM-generated patches often change more code than needed: they may pass the available tests yet hide latent bugs, break style guides, or slow the program. Calls to commercial APIs can leak proprietary code, and agents that bypass static checks may leave vulnerabilities unfixed. In addition, LLMs usually provide a natural-language rationale for each patch; if this explanation is incomplete or inconsistent with the actual code change, it can mislead reviewers and hinder debugging. A central open problem is how to verify both the patch and its rationale quickly and accurately, ideally before deployment, using lightweight static analysis, selective dynamic checks, and automated rollback when risks are detected.
7.
Conclusion
LLM-based APR has progressed from early prototypes to a diverse ecosystem that includes fine-tuned models, prompt-centric methods, scripted pipelines, and autonomous agents. Each paradigm balances accuracy, cost, and engineering effort in a distinct manner, and no single approach prevails across all repair scenarios. Future gains are more likely to come from disciplined evaluation, smarter context selection, deeper integration with existing developer workflows, and stronger safeguards that keep patches correct, secure, and maintainable.
Comprehensive Overview.
Table
3
consolidates 63 representative LLM-based APR systems, aligning each with its paradigm, training corpus, base model, benchmark, and headline result. This overview enables readers to see how design choices impact repair performance easily and sets the stage for the forward-looking discussion that follows.
LLM-based APR: A Turning Point.
Program repair has moved beyond single-shot prompts that fix simple bugs. Modern agentic systems can scan real repositories, interpret failing tests, and submit production-ready patches. These systems already significantly surpass traditional techniques on established benchmarks. They also open the door to repairing cross-file, multilingual, and security-critical defects that prior methods rarely addressed.
LLM-based APR: A Path Forward.
Turning promising prototypes into dependable development infrastructure will require several advances. Benchmarks must be free of data leakage and patch over-fitting; training pipelines must respect practical resource limits; and retrieval engines must reliably surface the most relevant context. Agentic planners need to reason efficiently and stay within predictable time and money costs. Meeting these challenges will elevate LLM-based APR from an emerging research topic to a routine part of modern software engineering.
References
(1)
Ahmad et al
.
(2021)
Wasi Ahmad, Saikat Chakraborty, Baishakhi Ray, and Kai-Wei Chang. 2021.
Unified Pre-training for Program Understanding and Generation. In
Proceedings of the 2021 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies
. 2655–2668.
Ahmed and Devanbu (2023)
Toufique Ahmed and Premkumar Devanbu. 2023.
Majority Rule: better patching via Self-Consistency.
arXiv preprint arXiv:2306.00108
(2023).
AI (2024)
Mistral AI. 2024.
CodeStral: A State-of-the-Art Code Generation Model.
https://mistral.ai/news/codestral/
.
Accessed: 2025-05-19.
Anand et al
.
(2024)
Avinash Anand, Akshit Gupta, Nishchay Yadav, and Shaurya Bajaj. 2024.
A Comprehensive Survey of AI-Driven Advancements and Techniques in Automated Program Repair and Code Generation.
arXiv preprint arXiv:2411.07586
(2024).
Antoniades et al
.
(2024)
Antonis Antoniades, Albert Örwall, Kexun Zhang, Yuxi Xie, Anirudh Goyal, and William Wang. 2024.
SWE-Search: Enhancing Software Agents with Monte Carlo Tree Search and Iterative Refinement.
arXiv preprint arXiv:2410.20285
(2024).
Bouzenia et al
.
(2024)
Islem Bouzenia, Premkumar Devanbu, and Michael Pradel. 2024.
Repairagent: An autonomous, llm-based agent for program repair.
arXiv preprint arXiv:2403.17134
(2024).
Bouzenia et al
.
(2023)
Islem Bouzenia, Yangruibo Ding, Kexin Pei, Baishakhi Ray, and Michael Pradel. 2023.
TraceFixer: Execution trace-driven program repair.
arXiv preprint arXiv:2304.12743
(2023).
Brancas et al
.
(2025)
Ricardo Brancas, Vasco Manquinho, and Ruben Martins. 2025.
Combining Logic and Large Language Models for Assisted Debugging and Repair of ASP Programs. In
2025 IEEE Conference on Software Testing, Verification and Validation (ICST)
. IEEE, 646–657.
Chen et al
.
(2021)
Mark Chen, Jerry Tworek, Heewoo Jun, Qiming Yuan, Henrique Ponde de Oliveira Pinto, Jared Kaplan, Harri Edwards, Yuri Burda, Nicholas Joseph, Greg Brockman, Alex Ray, Raul Puri, Gretchen Krueger, Michael Petrov, Heidy Khlaaf, Girish Sastry, Pamela Mishkin, Brooke Chan, Scott Gray, Nick Ryder, Mikhail Pavlov, Alethea Power, Lukasz Kaiser, Mohammad Bavarian, Clemens Winter, Philippe Tillet, Felipe Petroski Such, Dave Cummings, Matthias Plappert, Fotios Chantzis,
Elizabeth Barnes, Ariel Herbert-Voss, William Hebgen Guss, Alex Nichol, Alex Paino, Nikolas Tezak, Jie Tang, Igor Babuschkin, Suchir Balaji, Shantanu Jain, William Saunders, Christopher Hesse, Andrew N. Carr, Jan Leike, Josh Achiam, Vedant Misra, Evan Morikawa, Alec Radford, Matthew Knight, Miles Brundage, Mira Murati, Katie Mayer, Peter Welinder, Bob McGrew, Dario Amodei, Sam McCandlish, Ilya Sutskever, and Wojciech Zaremba. 2021.
Evaluating Large Language Models Trained on Code.
arXiv:2107.03374 [cs.LG]
https://arxiv.org/abs/2107.03374
Chen et al
.
(2024)
Yuxiao Chen, Jingzheng Wu, Xiang Ling, Changjiang Li, Zhiqing Rui, Tianyue Luo, and Yanjun Wu. 2024.
When large language models confront repository-level automatic program repair: How well they done?. In
Proceedings of the 2024 IEEE/ACM 46th International Conference on Software Engineering: Companion Proceedings
. 459–471.
Chow et al
.
(2024)
Yiu Wai Chow, Luca Di Grazia, and Michael Pradel. 2024.
Pyty: Repairing static type errors in python. In
Proceedings of the IEEE/ACM 46th International Conference on Software Engineering
. 1–13.
CodeStoryAI contributors (2025)
CodeStoryAI contributors. 2025.
aide: The Open-Source AI-Native IDE.
https://github.com/codestoryai/aide
.
GitHub repository, archived 25 Feb 2025.
Dai et al
.
(2025)
Zhenlong Dai, Bingrui Chen, Zhuoluo Zhao, Xiu Tang, Sai Wu, Chang Yao, Zhipeng Gao, and Jingyuan Chen. 2025.
Less is More: Adaptive Program Repair with Bug Localization and Preference Learning. In
Proceedings of the AAAI Conference on Artificial Intelligence
, Vol. 39. 128–136.
Damerau (1964)
Fred J Damerau. 1964.
A technique for computer detection and correction of spelling errors.
Commun. ACM
7, 3 (1964), 171–176.
De Moor et al
.
(2007)
Oege De Moor, Damien Sereni, Mathieu Verbaere, Elnar Hajiyev, Pavel Avgustinov, Torbjörn Ekman, Neil Ongkingco, and Julian Tibble. 2007.
. ql: Object-oriented queries made easy.
In
International Summer School on Generative and Transformational Techniques in Software Engineering
. Springer, 78–133.
Dettmers et al
.
(2023)
Tim Dettmers, Artidoro Pagnoni, Ari Holtzman, and Luke Zettlemoyer. 2023.
Qlora: Efficient finetuning of quantized llms.
Advances in neural information processing systems
36 (2023), 10088–10115.
Dikici and Bilgin (2025)
Sena Dikici and Turgay Tugay Bilgin. 2025.
Advancements in automated program repair: a comprehensive review.
Knowledge and Information Systems
(2025), 1–47.
Dolcetti et al
.
(2025)
Greta Dolcetti, Vincenzo Arceri, Eleonora Iotti, Sergio Maffeis, Agostino Cortesi, and Enea Zaffanella. 2025.
Helping LLMs Improve Code Generation Using Feedback from Testing and Static Analysis.
arXiv:2412.14841 [cs.SE]
https://arxiv.org/abs/2412.14841
Dou et al
.
(2024)
Shihan Dou, Yan Liu, Haoxiang Jia, Enyu Zhou, Limao Xiong, Junjie Shan, Caishuang Huang, Xiao Wang, Xiaoran Fan, Zhiheng Xi, et al
.
2024.
StepCoder: Improving Code Generation with Reinforcement Learning from Compiler Feedback. In
62nd Annual Meeting of the Association for Computational Linguistics, ACL 2024
. Association for Computational Linguistics (ACL), 4571–4585.
Fakih et al
.
(2025)
Mohamad Fakih, Rahul Dharmaji, Halima Bouzidi, Gustavo Quiros Araya, Oluwatosin Ogundare, and Mohammad Abdullah Al Faruque. 2025.
LLM4CVE: Enabling Iterative Automated Vulnerability Repair with Large Language Models.
arXiv preprint arXiv:2501.03446
(2025).
Fan et al
.
(2023b)
Angela Fan, Beliz Gokkaya, Mark Harman, Mitya Lyubarskiy, Shubho Sengupta, Shin Yoo, and Jie M Zhang. 2023b.
Large language models for software engineering: Survey and open problems. In
2023 IEEE/ACM International Conference on Software Engineering: Future of Software Engineering (ICSE-FoSE)
. IEEE, 31–53.
Fan et al
.
(2023a)
Zhiyu Fan, Xiang Gao, Martin Mirchev, Abhik Roychoudhury, and Shin Hwei Tan. 2023a.
Automated repair of programs from large language models. In
2023 IEEE/ACM 45th International Conference on Software Engineering (ICSE)
. IEEE, 1469–1481.
Feng et al
.
(2020)
Zhangyin Feng, Daya Guo, Duyu Tang, Nan Duan, Xiaocheng Feng, Ming Gong, Linjun Shou, Bing Qin, Ting Liu, Daxin Jiang, et al
.
2020.
CodeBERT: A Pre-Trained Model for Programming and Natural Languages. In
Findings of the Association for Computational Linguistics: EMNLP 2020
. 1536–1547.
Foundation (2023)
Eclipse Foundation. 2023.
Eclipse JDT LS.
https://projects.eclipse.org/projects/eclipse.jdt.ls
.
Accessed 12 June 2025.
Foundation and Wei (2023)
Eclipse Foundation and Yuxiang Wei. 2023.
UniverseFly/eclipse.jdt.ls: Modified Eclipse JDT LS 1.0.3.
https://doi.org/10.5281/zenodo.8278193
.
doi:
10.5281/zenodo.8278193
Fried et al
.
(2022)
Daniel Fried, Armen Aghajanyan, Jessy Lin, Sida Wang, Eric Wallace, Freda Shi, Ruiqi Zhong, Scott Yih, Luke Zettlemoyer, and Mike Lewis. 2022.
InCoder: A Generative Model for Code Infilling and Synthesis. In
The Eleventh International Conference on Learning Representations
.
Fu et al
.
(2022)
Michael Fu, Chakkrit Tantithamthavorn, Trung Le, Van Nguyen, and Dinh Phung. 2022.
VulRepair: a T5-based automated software vulnerability repair. In
Proceedings of the 30th ACM joint european software engineering conference and symposium on the foundations of software engineering
. 935–947.
Gao et al
.
(2023)
Shuzheng Gao, Xin-Cheng Wen, Cuiyun Gao, Wenxuan Wang, Hongyu Zhang, and Michael R Lyu. 2023.
What makes good in-context demonstrations for code intelligence tasks with llms?. In
2023 38th IEEE/ACM International Conference on Automated Software Engineering (ASE)
. IEEE, 761–773.
Geethal et al
.
(2023)
Charaka Geethal, Marcel Böhme, and Van-Thuan Pham. 2023.
Human-in-the-Loop Automatic Program Repair.
IEEE Transactions on Software Engineering
49, 10 (2023), 4526–4549.
Grattafiori et al
.
(2024)
Aaron Grattafiori, Abhimanyu Dubey, Abhinav Jauhri, Abhinav Pandey, Abhishek Kadian, Ahmad Al-Dahle, Aiesha Letman, Akhil Mathur, Alan Schelten, Alex Vaughan, et al
.
2024.
The llama 3 herd of models.
arXiv preprint arXiv:2407.21783
(2024).
Guo et al
.
(2022)
Daya Guo, Shuai Lu, Nan Duan, Yanlin Wang, Ming Zhou, and Jian Yin. 2022.
UniXcoder: Unified Cross-Modal Pre-training for Code Representation. In
Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)
. 7212–7225.
Guo et al
.
(2021)
Daya Guo, Shuo Ren, Shuai Lu, Zhangyin Feng, Duyu Tang, Shujie Liu, Long Zhou, Nan Duan, Alexey Svyatkovskiy, Shengyu Fu, Michele Tufano, Shao Kun Deng, Colin Clement, Dawn Drain, Neel Sundaresan, Jian Yin, Daxin Jiang, and Ming Zhou. 2021.
GraphCodeBERT: Pre-training Code Representations with Data Flow.
http://arxiv.org/abs/2009.08366
arXiv:2009.08366 [cs].
Guo et al
.
(2024)
Daya Guo, Qihao Zhu, Dejian Yang, Zhenda Xie, Kai Dong, Wentao Zhang, Guanting Chen, Xiao Bi, Yu Wu, YK Li, et al
.
2024.
DeepSeek-Coder: When the Large Language Model Meets Programming–The Rise of Code Intelligence.
arXiv preprint arXiv:2401.14196
(2024).
Haque et al
.
(2025b)
Mirazul Haque, Petr Babkin, Farima Farmahinifarahani, and Manuela Veloso. 2025b.
Towards Effectively Leveraging Execution Traces for Program Repair with Code LLMs. In
Proceedings of the 4th International Workshop on Knowledge-Augmented Methods for Natural Language Processing
. 160–179.
Haque et al
.
(2025a)
Md Zahidul Haque, Saima Afrin, and Antonio Mastropaolo. 2025a.
A Systematic Literature Review of Parameter-Efficient Fine-Tuning for Large Code Models.
arXiv preprint arXiv:2504.21569
(2025).
He et al
.
(2025)
Junda He, Jieke Shi, Terry Yue Zhuo, Christoph Treude, Jiamou Sun, Zhenchang Xing, Xiaoning Du, and David Lo. 2025.
From code to courtroom: Llms as the new software judges.
arXiv preprint arXiv:2503.02246
(2025).
Holloway et al
.
(2024)
Tyler Holloway, Ethan R Elenberg, and AI Permanence. 2024.
On the Role of Context Granularity in LLM-Driven Program Repair.
(2024).
Houlsby et al
.
(2019)
Neil Houlsby, Andrei Giurgiu, Stanislaw Jastrzebski, Bruna Morrone, Quentin De Laroussilhe, Andrea Gesmundo, Mona Attariyan, and Sylvain Gelly. 2019.
Parameter-efficient transfer learning for NLP. In
International conference on machine learning
. PMLR, 2790–2799.
Hu et al
.
(2021)
Edward J. Hu, Yelong Shen, Phillip Wallis, Zeyuan Allen-Zhu, Yuanzhi Li, Shean Wang, Lu Wang, and Weizhu Chen. 2021.
LoRA: Low-Rank Adaptation of Large Language Models.
arXiv:2106.09685 [cs.CL]
https://arxiv.org/abs/2106.09685
Hu et al
.
(2019)
Yang Hu, Umair Z Ahmed, Sergey Mechtaev, Ben Leong, and Abhik Roychoudhury. 2019.
Re-factoring based program repair applied to programming assignments. In
2019 34th IEEE/ACM International Conference on Automated Software Engineering (ASE)
. IEEE, 388–398.
Huang et al
.
(2023a)
Kai Huang, Xiangxin Meng, Jian Zhang, Yang Liu, Wenjie Wang, Shuhao Li, and Yuqing Zhang. 2023a.
An empirical study on fine-tuning large language models of code for automated program repair. In
2023 38th IEEE/ACM International Conference on Automated Software Engineering (ASE)
. IEEE, 1162–1174.
Huang et al
.
(2023b)
Kai Huang, Zhengzi Xu, Su Yang, Hongyu Sun, Xuejun Li, Zheng Yan, and Yuqing Zhang. 2023b.
A survey on automated program repair techniques.
arXiv preprint arXiv:2303.18184
(2023).
Huang et al
.
(2024a)
Kai Huang, Zhengzi Xu, Su Yang, Hongyu Sun, Xuejun Li, Zheng Yan, and Yuqing Zhang. 2024a.
Evolving paradigms in automated program repair: Taxonomy, challenges, and opportunities.
Comput. Surveys
57, 2 (2024), 1–43.
Huang et al
.
(2024b)
Kai Huang, Jian Zhang, Xiangxin Meng, and Yang Liu. 2024b.
Template-guided program repair in the era of large language models. In
Proceedings of the 47th International Conference on Software Engineering, ICSE
. 367–379.
Islam et al
.
(2024)
Nafis Tanveer Islam, Joseph Khoury, Andrew Seong, Mohammad Bahrami Karkevandi, Gonzalo De La Torre Parra, Elias Bou-Harb, and Peyman Najafirad. 2024.
Llm-powered code vulnerability repair with reinforcement learning and semantic reward.
arXiv preprint arXiv:2401.03374
(2024).
Jain et al
.
(2023a)
Neel Jain, Ping-yeh Chiang, Yuxin Wen, John Kirchenbauer, Hong-Min Chu, Gowthami Somepalli, Brian R Bartoldson, Bhavya Kailkhura, Avi Schwarzschild, Aniruddha Saha, et al
.
2023a.
Neftune: Noisy embeddings improve instruction finetuning.
arXiv preprint arXiv:2310.05914
(2023).
Jain et al
.
(2023b)
Naman Jain, Shubham Gandhi, Atharv Sonwane, Aditya Kanade, Nagarajan Natarajan, Suresh Parthasarathy, Sriram Rajamani, and Rahul Sharma. 2023b.
Staticfixer: From static analysis to static repair.
arXiv preprint arXiv:2307.12465
(2023).
Jiang et al
.
(2023a)
Nan Jiang, Kevin Liu, Thibaud Lutellier, and Lin Tan. 2023a.
Impact of code language models on automated program repair. In
2023 IEEE/ACM 45th International Conference on Software Engineering (ICSE)
. IEEE, 1430–1442.
Jiang et al
.
(2023b)
Nan Jiang, Thibaud Lutellier, Yiling Lou, Lin Tan, Dan Goldwasser, and Xiangyu Zhang. 2023b.
Knod: Domain knowledge distilled tree decoder for automated program repair. In
2023 IEEE/ACM 45th International Conference on Software Engineering (ICSE)
. IEEE, 1251–1263.
Jiang and Wu (2024)
Nan Jiang and Yi Wu. 2024.
RepairCAT: Applying Large Language Model to Fix Bugs in AI-Generated Programs. In
Proceedings of the 5th ACM/IEEE International Workshop on Automated Program Repair
. 58–60.
Jimenez et al
.
(2024)
Carlos E Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, and Karthik R Narasimhan. 2024.
SWE-bench: Can Language Models Resolve Real-world Github Issues?. In
The Twelfth International Conference on Learning Representations
.
Jin et al
.
(2023)
Matthew Jin, Syed Shahriar, Michele Tufano, Xin Shi, Shuai Lu, Neel Sundaresan, and Alexey Svyatkovskiy. 2023.
Inferfix: End-to-end program repair with llms. In
Proceedings of the 31st ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering
. 1646–1656.
Just et al
.
(2014)
René Just, Darioush Jalali, and Michael D Ernst. 2014.
Defects4J: A database of existing faults to enable controlled testing studies for Java programs. In
Proceedings of the 2014 international symposium on software testing and analysis
. 437–440.
Khan et al
.
(2024)
Mohammad Abdullah Matin Khan, M Saiful Bari, Do Long, Weishi Wang, Md Rizwan Parvez, and Shafiq Joty. 2024.
Xcodeeval: An execution-based large scale multilingual multitask benchmark for code understanding, generation, translation and retrieval. In
Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)
. 6766–6805.
Kong et al
.
(2024)
Jiaolong Kong, Mingfei Cheng, Xiaofei Xie, Shangqing Liu, Xiaoning Du, and Qi Guo. 2024.
Contrastrepair: Enhancing conversation-based automated program repair via contrastive test case pairs.
arXiv preprint arXiv:2403.01971
(2024).
Kullmann (2009)
Oliver Kullmann. 2009.
Theory and applications of satisfiability testing.
SAT
(2009), 97.
Lai et al
.
(2023)
Yuhang Lai, Chengxi Li, Yiming Wang, Tianyi Zhang, Ruiqi Zhong, Luke Zettlemoyer, Wen-tau Yih, Daniel Fried, Sida Wang, and Tao Yu. 2023.
DS-1000: A natural and reliable benchmark for data science code generation. In
International Conference on Machine Learning
. PMLR, 18319–18345.
Le et al
.
(2016)
Xuan Bach D. Le, David Lo, and Claire Le Goues. 2016.
History Driven Program Repair. In
2016 IEEE 23rd International Conference on Software Analysis, Evolution, and Reengineering (SANER)
, Vol. 1. 213–224.
doi:
10.1109/SANER.2016.76
Le Goues et al
.
(2015)
Claire Le Goues, Neal Holtschulte, Edward K Smith, Yuriy Brun, Premkumar Devanbu, Stephanie Forrest, and Westley Weimer. 2015.
The ManyBugs and IntroClass benchmarks for automated repair of C programs.
IEEE Transactions on Software Engineering
41, 12 (2015), 1236–1256.
Le Goues et al
.
(2019)
Claire Le Goues, Michael Pradel, and Abhik Roychoudhury. 2019.
Automated program repair.
Commun. ACM
62, 12 (Nov. 2019), 56–65.
doi:
10.1145/3318162
Le Goues et al
.
(2025)
Claire Le Goues, Michael Pradel, Abhik Roychoudhury, and Shin Hwei Tan. 2025.
Automated Programming and Program Repair (Dagstuhl Seminar 24431).
Dagstuhl Reports
14, 10 (2025), 39–57.
Lester et al
.
(2021)
Brian Lester, Rami Al-Rfou, and Noah Constant. 2021.
The Power of Scale for Parameter-Efficient Prompt Tuning. In
Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing
. 3045–3059.
Levenshtein et al
.
(1966)
Vladimir I Levenshtein et al
.
1966.
Binary codes capable of correcting deletions, insertions, and reversals. In
Soviet physics doklady
, Vol. 10. Soviet Union, 707–710.
Lewis et al
.
(2021)
Patrick Lewis, Ethan Perez, Aleksandra Piktus, Fabio Petroni, Vladimir Karpukhin, Naman Goyal, Heinrich Küttler, Mike Lewis, Wen tau Yih, Tim Rocktäschel, Sebastian Riedel, and Douwe Kiela. 2021.
Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.
arXiv:2005.11401 [cs.CL]
https://arxiv.org/abs/2005.11401
Li et al
.
(2024a)
Fengjie Li, Jiajun Jiang, Jiajun Sun, and Hongyu Zhang. 2024a.
Hybrid automated program repair by combining large language models and program analysis.
ACM Transactions on Software Engineering and Methodology
(2024).
Li et al
.
(2025)
Fengjie Li, Jiajun Jiang, Jiajun Sun, and Hongyu Zhang. 2025.
Evaluating the Generalizability of LLMs in Automated Program Repair.
arXiv:2503.09217 [cs.SE]
https://arxiv.org/abs/2503.09217
Li et al
.
(2024c)
Guochang Li, Chen Zhi, Jialiang Chen, Junxiao Han, and Shuiguang Deng. 2024c.
Exploring parameter-efficient fine-tuning of large language model on automated program repair. In
Proceedings of the 39th IEEE/ACM International Conference on Automated Software Engineering
. 719–731.
Li et al
.
(2023)
Raymond Li, Loubna Ben Allal, Yangtian Zi, Niklas Muennighoff, Denis Kocetkov, Chenghao Mou, Marc Marone, Christopher Akiki, Jia Li, Jenny Chim, et al
.
2023.
Starcoder: may the source be with you!
arXiv preprint arXiv:2305.06161
(2023).
Li et al
.
(2024b)
Yikun Li, Ting Zhang, Ratnadira Widyasari, Yan Naing Tun, Huu Hung Nguyen, Tan Bui, Ivana Clairine Irsan, Yiran Cheng, Xiang Lan, Han Wei Ang, et al
.
2024b.
CleanVul: Automatic Function-Level Vulnerability Detection in Code Commits Using LLM Heuristics.
arXiv preprint arXiv:2411.17274
(2024).
Lin et al
.
(2017)
Derrick Lin, James Koppel, Angela Chen, and Armando Solar-Lezama. 2017.
QuixBugs: A multi-lingual program repair benchmark set based on the Quixey Challenge. In
Proceedings Companion of the 2017 ACM SIGPLAN international conference on systems, programming, languages, and applications: software for humanity
. 55–56.
Liu et al
.
(2022)
Haokun Liu, Derek Tam, Mohammed Muqeeth, Jay Mohta, Tenghao Huang, Mohit Bansal, and Colin A Raffel. 2022.
Few-shot parameter-efficient fine-tuning is better and cheaper than in-context learning.
Advances in Neural Information Processing Systems
35 (2022), 1950–1965.
Liu et al
.
(2023)
Jiate Liu, Yiqin Zhu, Kaiwen Xiao, Qiang Fu, Xiao Han, Wei Yang, and Deheng Ye. 2023.
Rltf: Reinforcement learning from unit test feedback.
arXiv preprint arXiv:2307.04349
(2023).
Liu et al
.
(2024b)
Pei Liu, Bo Lin, Yihao Qin, Cheng Weng, and Liqian Chen. 2024b.
T-RAP: A Template-guided Retrieval-Augmented Vulnerability Patch Generation Approach. In
Proceedings of the 15th Asia-Pacific Symposium on Internetware
. 105–114.
Liu et al
.
(2024a)
Yizhou Liu, Pengfei Gao, Xinchen Wang, Jie Liu, Yexuan Shi, Zhao Zhang, and Chao Peng. 2024a.
Marscode agent: Ai-native automated bug fixing.
arXiv preprint arXiv:2409.00899
(2024).
Liu et al
.
(2025)
Zhengyao Liu, Yunlong Ma, Jingxuan Xu, Junchen Ai, Xiang Gao, Hailong Sun, and Abhik Roychoudhury. 2025.
Agent That Debugs: Dynamic State-Guided Vulnerability Repair.
arXiv preprint arXiv:2504.07634
(2025).
Lozhkov et al
.
(2024)
Anton Lozhkov, Raymond Li, Loubna Ben Allal, Federico Cassano, Joel Lamy-Poirier, Nouamane Tazi, Ao Tang, Dmytro Pykhtar, Jiawei Liu, Yuxiang Wei, et al
.
2024.
Starcoder 2 and the stack v2: The next generation.
arXiv preprint arXiv:2402.19173
(2024).
Luo et al
.
(2024)
Wenqiang Luo, Jacky Keung, Boyang Yang, He Ye, Claire Le Goues, Tegawende F Bissyande, Haoye Tian, and Xuan Bach D Le. 2024.
When Fine-Tuning LLMs Meets Data Privacy: An Empirical Study of Federated Learning in LLM-Based Program Repair.
ACM Transactions on Software Engineering and Methodology
(2024).
Luo et al
.
(2025)
Wenqiang Luo, Jacky Wai Keung, Boyang Yang, Jacques Klein, Tegawende F Bissyande, Haoye Tian, and Bach Le. 2025.
Unlocking LLM Repair Capabilities in Low-Resource Programming Languages Through Cross-Language Translation and Multi-Agent Refinement.
arXiv preprint arXiv:2503.22512
(2025).
Ma et al
.
(2024)
Wei Ma, Daoyuan Wu, Yuqiang Sun, Tianwen Wang, Shangqing Liu, Jian Zhang, Yue Xue, and Yang Liu. 2024.
Combining Fine-tuning and LLM-based Agents for Intuitive Smart Contract Auditing with Justifications. In
2025 IEEE/ACM 47th International Conference on Software Engineering (ICSE)
. IEEE Computer Society, 330–342.
Madeiral et al
.
(2019)
Fernanda Madeiral, Simon Urli, Marcelo Maia, and Martin Monperrus. 2019.
Bears: An extensible java bug benchmark for automatic program repair studies. In
2019 IEEE 26th international conference on software analysis, evolution and reengineering (SANER)
. IEEE, 468–478.
Mansur et al
.
(2024)
Elijah Mansur, Johnson Chen, Muhammad Anas Raza, and Mohammad Wardat. 2024.
RAGFix: Enhancing LLM Code Repair Using RAG and Stack Overflow Posts. In
2024 IEEE International Conference on Big Data (BigData)
. IEEE, 7491–7496.
Muennighoff et al
.
(2023)
Niklas Muennighoff, Qian Liu, Armel Zebaze, Qinkai Zheng, Binyuan Hui, Terry Yue Zhuo, Swayam Singh, Xiangru Tang, Leandro Von Werra, and Shayne Longpre. 2023.
Octopack: Instruction tuning code large language models. In
NeurIPS 2023 Workshop on Instruction Tuning and Instruction Following
.
Nashid et al
.
(2023)
Noor Nashid, Mifta Sintaha, and Ali Mesbah. 2023.
Retrieval-based prompt selection for code-related few-shot learning. In
2023 IEEE/ACM 45th International Conference on Software Engineering (ICSE)
. IEEE, 2450–2462.
Nijkamp et al
.
(2023)
Erik Nijkamp, Hiroaki Hayashi, Caiming Xiong, Silvio Savarese, and Yingbo Zhou. 2023.
Codegen2: Lessons for training llms on programming and natural languages.
arXiv preprint arXiv:2305.02309
(2023).
Nong et al
.
(2024)
Yu Nong, Haoran Yang, Long Cheng, Hongxin Hu, and Haipeng Cai. 2024.
Automated software vulnerability patching using large language models.
arXiv preprint arXiv:2408.13597
(2024).
Örwall (2024)
Albert Örwall. 2024.
Moatless Tools.
https://github.com/aorwall/moatless-tools
.
Ouyang et al
.
(2025)
Shuyin Ouyang, Jie Zhang, Zeyu Sun, and Albert Merono Penuela. 2025.
Knowledge-Enhanced Program Repair for Data Science Code. In
2025 IEEE/ACM 47th International Conference on Software Engineering (ICSE)
. IEEE Computer Society, 782–782.
Parasaram et al
.
(2024)
Nikhil Parasaram, Huijie Yan, Boyu Yang, Zineb Flahy, Abriele Qudsi, Damian Ziaber, Earl Barr, and Sergey Mechtaev. 2024.
The fact selection problem in LLM-based program repair.
arXiv preprint arXiv:2404.05520
(2024).
Prenner et al
.
(2022)
Julian Aron Prenner, Hlib Babii, and Romain Robbes. 2022.
Can OpenAI’s codex fix bugs? an evaluation on QuixBugs. In
Proceedings of the Third International Workshop on Automated Program Repair
. 69–75.
Prenner and Robbes (2023)
Julian Aron Prenner and Romain Robbes. 2023.
RunBugRun–An Executable Dataset for Automated Program Repair.
arXiv preprint arXiv:2304.01102
(2023).
Qian et al
.
(2023)
Peng Qian, Zhenguang Liu, Yifang Yin, and Qinming He. 2023.
Cross-modality mutual learning for enhancing smart contract vulnerability detection on bytecode. In
Proceedings of the ACM Web Conference 2023
. 2220–2229.
Rachum et al
.
(2019)
Ram Rachum, Alex Hall, Iori Yanokura, et al
.
2019.
PySnooper-Never use print for debugging again.
Radford et al
.
(2019)
Alec Radford, Jeffrey Wu, Rewon Child, David Luan, Dario Amodei, Ilya Sutskever, et al
.
2019.
Language models are unsupervised multitask learners.
OpenAI blog
1, 8 (2019), 9.
Rafailov et al
.
(2023)
Rafael Rafailov, Archit Sharma, Eric Mitchell, Christopher D Manning, Stefano Ermon, and Chelsea Finn. 2023.
Direct preference optimization: Your language model is secretly a reward model.
Advances in Neural Information Processing Systems
36 (2023), 53728–53741.
Roziere et al
.
(2023)
Baptiste Roziere, Jonas Gehring, Fabian Gloeckle, Sten Sootla, Itai Gat, Xiaoqing Ellen Tan, Yossi Adi, Jingyu Liu, Romain Sauvestre, Tal Remez, et al
.
2023.
Code llama: Open foundation models for code.
arXiv preprint arXiv:2308.12950
(2023).
Ruiz et al
.
(2025)
Fernando Vallecillos Ruiz, Max Hort, and Leon Moonen. 2025.
The Art of Repair: Optimizing Iterative Program Repair with Instruction-Tuned Models.
arXiv preprint arXiv:2505.02931
(2025).
Schulman et al
.
(2017)
John Schulman, Filip Wolski, Prafulla Dhariwal, Alec Radford, and Oleg Klimov. 2017.
Proximal policy optimization algorithms.
arXiv preprint arXiv:1707.06347
(2017).
Shao et al
.
(2024)
Zhihong Shao, Peiyi Wang, Qihao Zhu, Runxin Xu, Junxiao Song, Xiao Bi, Haowei Zhang, Mingchuan Zhang, YK Li, Y Wu, et al
.
2024.
Deepseekmath: Pushing the limits of mathematical reasoning in open language models.
arXiv preprint arXiv:2402.03300
(2024).
Shojaee et al
.
(2023)
Parshin Shojaee, Aneesh Jain, Sindhu Tipirneni, and Chandan K Reddy. 2023.
Execution-based Code Generation using Deep Reinforcement Learning.
Transactions on Machine Learning Research
(2023).
Silva et al
.
(2023)
André Silva, Sen Fang, and Martin Monperrus. 2023.
Repairllama: Efficient representations and fine-tuned adapters for program repair.
arXiv preprint arXiv:2312.15698
(2023).
Silva et al
.
(2024)
André Silva, Nuno Saavedra, and Martin Monperrus. 2024.
Gitbug-java: A reproducible benchmark of recent java bugs. In
Proceedings of the 21st International Conference on Mining Software Repositories
. 118–122.
Sobania et al
.
(2023)
Dominik Sobania, Martin Briesch, Carol Hanna, and Justyna Petke. 2023.
An analysis of the automatic bug fixing performance of chatgpt. In
2023 IEEE/ACM International Workshop on Automated Program Repair (APR)
. IEEE, 23–30.
Su et al
.
(2025)
Hongjin Su, Ruoxi Sun, Jinsung Yoon, Pengcheng Yin, Tao Yu, and Sercan Ö Arık. 2025.
Learn-by-interact: A Data-Centric Framework for Self-Adaptive Agents in Realistic Environments.
arXiv preprint arXiv:2501.10893
(2025).
Takerngsaksiri et al
.
(2024)
Wannita Takerngsaksiri, Jirat Pasuksmit, Patanamon Thongtanunam, Chakkrit Tantithamthavorn, Ruixiong Zhang, Fan Jiang, Jing Li, Evan Cook, Kun Chen, and Ming Wu. 2024.
Human-In-the-Loop Software Development Agents.
arXiv preprint arXiv:2411.12924
(2024).
Tang et al
.
(2024)
Hao Tang, Keya Hu, Jin Zhou, Si Cheng Zhong, Wei-Long Zheng, Xujie Si, and Kevin Ellis. 2024.
Code repair with llms gives an exploration-exploitation tradeoff.
Advances in Neural Information Processing Systems
37 (2024), 117954–117996.
Tao et al
.
(2024)
Wei Tao, Yucheng Zhou, Yanlin Wang, Wenqiang Zhang, Hongyu Zhang, and Yu Cheng. 2024.
Magis: Llm-based multi-agent framework for github issue resolution.
Advances in Neural Information Processing Systems
37 (2024), 51963–51993.
Tian et al
.
(2023)
Haoye Tian, Weiqi Lu, Tsz On Li, Xunzhu Tang, Shing-Chi Cheung, Jacques Klein, and Tegawendé F Bissyandé. 2023.
Is ChatGPT the ultimate programming assistant–how far is it?
arXiv preprint arXiv:2304.11938
(2023).
TutorCode (2024)
TutorCode. 2024.
TutorCode API Documentation
.
https://tutorcode.org/docs/
Vaswani et al
.
(2017)
Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N Gomez, Łukasz Kaiser, and Illia Polosukhin. 2017.
Attention is all you need.
Advances in neural information processing systems
30 (2017).
Wang et al
.
(2024)
Xingyao Wang, Boxuan Li, Yufan Song, Frank F Xu, Xiangru Tang, Mingchen Zhuge, Jiayi Pan, Yueqi Song, Bowen Li, Jaskirat Singh, et al
.
2024.
Openhands: An open platform for ai software developers as generalist agents. In
The Thirteenth International Conference on Learning Representations
.
Wang et al
.
(2023)
Yue Wang, Hung Le, Akhilesh Deepak Gotmare, Nghi DQ Bui, Junnan Li, and Steven CH Hoi. 2023.
Codet5+: Open code large language models for code understanding and generation.
arXiv preprint arXiv:2305.07922
(2023).
Wang et al
.
(2025)
You Wang, Michael Pradel, and Zhongxin Liu. 2025.
Are” Solved Issues” in SWE-bench Really Solved Correctly? An Empirical Study.
arXiv preprint arXiv:2503.15223
(2025).
Wang et al
.
(2021)
Yue Wang, Weishi Wang, Shafiq Joty, and Steven CH Hoi. 2021.
Codet5: Identifier-aware unified pre-trained encoder-decoder models for code understanding and generation.
arXiv preprint arXiv:2109.00859
(2021).
Wei et al
.
(2025)
Yuxiang Wei, Olivier Duchenne, Jade Copet, Quentin Carbonneaux, Lingming Zhang, Daniel Fried, Gabriel Synnaeve, Rishabh Singh, and Sida I Wang. 2025.
Swe-rl: Advancing llm reasoning via reinforcement learning on open software evolution.
arXiv preprint arXiv:2502.18449
(2025).
Wei et al
.
(2023)
Yuxiang Wei, Chunqiu Steven Xia, and Lingming Zhang. 2023.
Copiloting the copilots: Fusing large language models with completion engines for automated program repair. In
Proceedings of the 31st ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering
. 172–184.
Winter et al
.
(2022)
Emily Winter, Vesna Nowack, David Bowes, Steve Counsell, Tracy Hall, Sæmundur Haraldsson, and John Woodward. 2022.
Let’s talk with developers, not about developers: A review of automatic program repair research.
IEEE Transactions on Software Engineering
49, 1 (2022), 419–436.
Wong et al
.
(2024)
Kyle Wong, Alfonso Amayuelas, Liangming Pan, and William Yang Wang. 2024.
DistiLRR: Transferring Code Repair for Low-Resource Programming Languages.
arXiv e-prints
(2024), arXiv–2406.
Xia et al
.
(2024)
Chunqiu Steven Xia, Yinlin Deng, Soren Dunn, and Lingming Zhang. 2024.
Agentless: Demystifying llm-based software engineering agents.
arXiv preprint arXiv:2407.01489
(2024).
Xia et al
.
(2023)
Chunqiu Steven Xia, Yuxiang Wei, and Lingming Zhang. 2023.
Automated program repair in the era of large pre-trained language models. In
2023 IEEE/ACM 45th International Conference on Software Engineering (ICSE)
. IEEE, 1482–1494.
Xia and Zhang (2022)
Chunqiu Steven Xia and Lingming Zhang. 2022.
Less training, more repairing please: revisiting automated program repair via zero-shot learning. In
Proceedings of the 30th ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering
. 959–971.
Xia and Zhang (2024)
Chunqiu Steven Xia and Lingming Zhang. 2024.
Automated program repair via conversation: Fixing 162 out of 337 bugs for $0.42 each using ChatGPT. In
Proceedings of the 33rd ACM SIGSOFT International Symposium on Software Testing and Analysis
. 819–831.
Xiao et al
.
(2025)
Yuan-An Xiao, Weixuan Wang, Dong Liu, Junwei Zhou, Shengyu Cheng, and Yingfei Xiong. 2025.
PredicateFix: Repairing Static Analysis Alerts with Bridging Predicates.
arXiv:2503.12205 [cs.SE]
https://arxiv.org/abs/2503.12205
Xu et al
.
(2024)
Junjielong Xu, Ying Fu, Shin Hwei Tan, and Pinjia He. 2024.
Aligning the Objective of LLM-based Program Repair.
arXiv preprint arXiv:2404.08877
(2024).
Xu et al
.
(2025)
Wujiang Xu, Kai Mei, Hang Gao, Juntao Tan, Zujie Liang, and Yongfeng Zhang. 2025.
A-mem: Agentic memory for llm agents.
arXiv preprint arXiv:2502.12110
(2025).
Yadavally et al
.
(2025)
Aashish Yadavally, Hoan Nguyen, Laurent Callot, and Gauthier Guinet. 2025.
Large Language Model Critics for Execution-Free Evaluation of Code Changes.
arXiv preprint arXiv:2501.16655
(2025).
Yang et al
.
(2024c)
Boyang Yang, Haoye Tian, Weiguo Pian, Haoran Yu, Haitao Wang, Jacques Klein, Tegawendé F Bissyandé, and Shunfu Jin. 2024c.
Cref: An llm-based conversational software repair framework for programming tutors. In
Proceedings of the 33rd ACM SIGSOFT International Symposium on Software Testing and Analysis
. 882–894.
Yang et al
.
(2025a)
Boyang Yang, Haoye Tian, Jiadong Ren, Shunfu Jin, Yang Liu, Feng Liu, and Bach Le. 2025a.
Enhancing Repository-Level Software Repair via Repository-Aware Knowledge Graphs.
arXiv preprint arXiv:2503.21710
(2025).
Yang et al
.
(2025b)
Boyang Yang, Haoye Tian, Jiadong Ren, Hongyu Zhang, Jacques Klein, Tegawende Bissyande, Claire Le Goues, and Shunfu Jin. 2025b.
MORepair: Teaching LLMs to Repair Code via Multi-Objective Fine-Tuning.
ACM Transactions on Software Engineering and Methodology
(2025).
Yang et al
.
(2024a)
John Yang, Carlos Jimenez, Alexander Wettig, Kilian Lieret, Shunyu Yao, Karthik Narasimhan, and Ofir Press. 2024a.
Swe-agent: Agent-computer interfaces enable automated software engineering.
Advances in Neural Information Processing Systems
37 (2024), 50528–50652.
Yang et al
.
(2024b)
John Yang, Carlos E Jimenez, Alex L Zhang, Kilian Lieret, Joyce Yang, Xindi Wu, Ori Press, Niklas Muennighoff, Gabriel Synnaeve, Karthik R Narasimhan, et al
.
2024b.
SWE-bench Multimodal: Do AI Systems Generalize to Visual Software Domains?
arXiv preprint arXiv:2410.03859
(2024).
Yang et al
.
(2024d)
Zhenyu Yang, Zhen Yang, and Zhongxing Yu. 2024d.
Narrepair: Non-autoregressive code generation model for automatic program repair.
arXiv preprint arXiv:2406.16526
(2024).
Yao et al
.
(2023)
Shunyu Yao, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, and Yuan Cao. 2023.
React: Synergizing reasoning and acting in language models. In
International Conference on Learning Representations (ICLR)
.
Ye et al
.
(2025)
Yufan Ye, Ting Zhang, Wenbin Jiang, and Hua Huang. 2025.
Process-Supervised Reinforcement Learning for Code Generation.
arXiv preprint arXiv:2502.01715
(2025).
Yin et al
.
(2024)
Xin Yin, Chao Ni, Shaohua Wang, Zhenhao Li, Limin Zeng, and Xiaohu Yang. 2024.
Thinkrepair: Self-directed automated program repair. In
Proceedings of the 33rd ACM SIGSOFT International Symposium on Software Testing and Analysis
. 1274–1286.
Yu et al
.
(2025a)
Lei Yu, Zhirong Huang, Hang Yuan, Shiqi Cheng, Li Yang, Fengjun Zhang, Chenjie Shen, Jiajia Ma, Jingyuan Zhang, Junyi Lu, and Chun Zuo. 2025a.
Smart-LLaMA-DPO: Reinforced Large Language Model for Explainable Smart Contract Vulnerability Detection.
Proceedings of the ACM on Software Engineering
2, ISSTA, Article ISSTA009 (July 2025), ISSTA009:1–ISSTA009:24 pages.
doi:
10.1145/3728878
36th ACM SIGSOFT International Symposium on Software Testing and Analysis (ISSTA ’25).
Yu et al
.
(2025b)
Qiying Yu, Zheng Zhang, Ruofei Zhu, Yufeng Yuan, Xiaochen Zuo, Yu Yue, Weinan Dai, Tiantian Fan, Gaohong Liu, Lingjun Liu, et al
.
2025b.
Dapo: An open-source llm reinforcement learning system at scale.
arXiv preprint arXiv:2503.14476
(2025).
Zhang et al
.
(2023a)
Quanjun Zhang, Chunrong Fang, Yuxiang Ma, Weisong Sun, and Zhenyu Chen. 2023a.
A survey of learning-based automated program repair.
ACM Transactions on Software Engineering and Methodology
33, 2 (2023), 1–69.
Zhang et al
.
(2024a)
Quanjun Zhang, Chunrong Fang, Yang Xie, YuXiang Ma, Weisong Sun, Yun Yang, and Zhenyu Chen. 2024a.
A systematic literature review on large language models for automated program repair.
arXiv preprint arXiv:2405.01466
(2024).
Zhang et al
.
(2023b)
Quanjun Zhang, Tongke Zhang, Juan Zhai, Chunrong Fang, Bowen Yu, Weisong Sun, and Zhenyu Chen. 2023b.
A critical review of large language model on software engineering: An example from chatgpt and automated program repair.
arXiv preprint arXiv:2310.08879
(2023).
Zhang et al
.
(2024b)
Yuntong Zhang, Haifeng Ruan, Zhiyu Fan, and Abhik Roychoudhury. 2024b.
Autocoderover: Autonomous program improvement. In
Proceedings of the 33rd ACM SIGSOFT International Symposium on Software Testing and Analysis
. 1592–1604.
Zhao et al
.
(2024b)
Jiuang Zhao, Donghao Yang, Li Zhang, Xiaoli Lian, and Zitian Yang. 2024b.
Enhancing LLM-Based Automated Program Repair with Design Rationales.
arXiv e-prints
(2024), arXiv–2408.
Zhao et al
.
(2024c)
Jiuang Zhao, Zitian Yang, Li Zhang, Xiaoli Lian, and Donghao Yang. 2024c.
A Novel Approach for Automated Design Information Mining from Issue Logs.
arXiv preprint arXiv:2405.19623
(2024).
Zhao et al
.
(2024a)
Yuze Zhao, Zhenya Huang, Yixiao Ma, Rui Li, Kai Zhang, Hao Jiang, Qi Liu, Linbo Zhu, and Yu Su. 2024a.
Repair: Automated program repair with process-based feedback.
arXiv preprint arXiv:2408.11296
(2024).
Zhou et al
.
(2024a)
Xin Zhou, Sicong Cao, Xiaobing Sun, and David Lo. 2024a.
Large language model for vulnerability detection and repair: Literature review and the road ahead.
ACM Transactions on Software Engineering and Methodology
(2024).
Zhou et al
.
(2024b)
Xin Zhou, Kisub Kim, Bowen Xu, DongGyun Han, and David Lo. 2024b.
Out of sight, out of mind: Better automatic vulnerability repair by broadening input ranges and sources. In
Proceedings of the IEEE/ACM 46th International Conference on Software Engineering
. 1–13.
Zhou et al
.
(2024c)
Xin Zhou, Bowen Xu, Kisub Kim, DongGyun Han, Hung Huu Nguyen, Thanh Le-Cong, Junda He, Bach Le, and David Lo. 2024c.
Leveraging large language model for automatic patch correctness assessment.
IEEE Transactions on Software Engineering
(2024).
Zhu et al
.
(2024)
Qihao Zhu, Daya Guo, Zhihong Shao, Dejian Yang, Peiyi Wang, Runxin Xu, Y Wu, Yukun Li, Huazuo Gao, Shirong Ma, et al
.
2024.
Deepseek-coder-v2: Breaking the barrier of closed-source models in code intelligence.
arXiv preprint arXiv:2406.11931
(2024).
Zubair et al
.
(2024)
Fida Zubair, Maryam Al-Hitmi, and Cagatay Catal. 2024.
The use of large language models for program repair.
Computer Standards & Interfaces
(2024), 103951.