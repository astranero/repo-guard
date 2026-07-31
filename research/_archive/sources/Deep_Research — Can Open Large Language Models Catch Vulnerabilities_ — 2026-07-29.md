---
title: "Can Open Large Language Models Catch Vulnerabilities?"
type: source
created: "2026-07-29T08:49:29.020897"
source: "https://openalex.org/W4406779522"
word_count: 307
tags: [research-source, academic]
anchor_id: "daffc6c27"
bibtex: "@misc{2025,
  title = {Can Open Large Language Models Catch Vulnerabilities?},
  author = {, , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , },
  year = {2025},
  journal = {arXiv (Cornell University)},
  doi = {10.4230/oasics.icpec.2025.4},
  url = {https://openalex.org/W4406779522},
}"
---
# Can Open Large Language Models Catch Vulnerabilities?

**Authors:** , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , , ,  (2025)
**Citations:** 513
**Venue:** arXiv (Cornell University)

## Abstract

As Large Language Models (LLMs) become increasingly integrated into secure software development workflows, a critical question remains unanswered: can these models not only detect insecure code but also reliably classify vulnerabilities according to standardized taxonomies? In this work, we conduct a systematic evaluation of three state-of-the-art LLMs - Llama3, Codestral, and Deepseek R1 - using a carefully filtered subset of the Big-Vul dataset annotated with eight representative Common Weakness Enumeration categories. Adopting a closed-world classification setup, we assess each model’s performance in both identifying the presence of vulnerabilities and mapping them to the correct CWE label. Our findings reveal a sharp contrast between high detection rates and markedly poor classification accuracy, with frequent overgeneralization and misclassification. Moreover, we analyze model-specific biases and common failure modes, shedding light on the limitations of current LLMs in performing fine-grained security reasoning.These insights are especially relevant in educational contexts, where LLMs are being adopted as learning aids despite their limitations. A nuanced understanding of their behaviour is essential to prevent the propagation of misconceptions among students. Our results expose key challenges that must be addressed before LLMs can be reliably deployed in security-sensitive environments.