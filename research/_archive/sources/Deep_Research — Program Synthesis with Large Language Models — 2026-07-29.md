---
title: "Program Synthesis with Large Language Models"
type: source
created: "2026-07-29T08:42:00.247689"
source: "https://arxiv.org/abs/2108.07732"
word_count: 356
tags: [research-source, web]
anchor_id: "d6fcc1e19"
---
Authors:[Jacob Austin](https://arxiv.org/search/cs?searchtype=author&query=Austin,+J), [Augustus Odena](https://arxiv.org/search/cs?searchtype=author&query=Odena,+A), [Maxwell Nye](https://arxiv.org/search/cs?searchtype=author&query=Nye,+M), [Maarten Bosma](https://arxiv.org/search/cs?searchtype=author&query=Bosma,+M), [Henryk Michalewski](https://arxiv.org/search/cs?searchtype=author&query=Michalewski,+H), [David Dohan](https://arxiv.org/search/cs?searchtype=author&query=Dohan,+D), [Ellen Jiang](https://arxiv.org/search/cs?searchtype=author&query=Jiang,+E), [Carrie Cai](https://arxiv.org/search/cs?searchtype=author&query=Cai,+C), [Michael Terry](https://arxiv.org/search/cs?searchtype=author&query=Terry,+M), [Quoc Le](https://arxiv.org/search/cs?searchtype=author&query=Le,+Q), [Charles Sutton](https://arxiv.org/search/cs?searchtype=author&query=Sutton,+C)

[View PDF](https://arxiv.org/pdf/2108.07732)

> Abstract:This paper explores the limits of the current generation of large language models for program synthesis in general purpose programming languages. We evaluate a collection of such models (with between 244M and 137B parameters) on two new benchmarks, MBPP and MathQA-Python, in both the few-shot and fine-tuning regimes. Our benchmarks are designed to measure the ability of these models to synthesize short Python programs from natural language descriptions. The Mostly Basic Programming Problems (MBPP) dataset contains 974 programming tasks, designed to be solvable by entry-level programmers. The MathQA-Python dataset, a Python version of the MathQA benchmark, contains 23914 problems that evaluate the ability of the models to synthesize code from more complex text. On both datasets, we find that synthesis performance scales log-linearly with model size. Our largest models, even without finetuning on a code dataset, can synthesize solutions to 59.6 percent of the problems from MBPP using few-shot learning with a well-designed prompt. Fine-tuning on a held-out portion of the dataset improves performance by about 10 percentage points across most model sizes. On the MathQA-Python dataset, the largest fine-tuned model achieves 83.8 percent accuracy. Going further, we study the model's ability to engage in dialog about code, incorporating human feedback to improve its solutions. We find that natural language feedback from a human halves the error rate compared to the model's initial prediction. Additionally, we conduct an error analysis to shed light on where these models fall short and what types of programs are most difficult to generate. Finally, we explore the semantic grounding of these models by fine-tuning them to predict the results of program execution. We find that even our best models are generally unable to predict the output of a program given a specific input.

Comments:Jacob and Augustus contributed equally
Subjects:Programming Languages (cs.PL); Machine Learning (cs.LG)
Cite as:[arXiv:2108.07732](https://arxiv.org/abs/2108.07732) [cs.PL]
(or [arXiv:2108.07732v1](https://arxiv.org/abs/2108.07732v1) [cs.PL] for this version)
[https://doi.org/10.48550/arXiv.2108.07732](https://doi.org/10.48550/arXiv.2108.07732)

arXiv-issued DOI via DataCite

## Submission history

From: Augustus Odena [[view email](https://arxiv.org/show-email/b76704b8/2108.07732)] 

**[v1]** Mon, 16 Aug 2021 03:57:30 UTC (2,247 KB)