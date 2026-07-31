---
title: "Advancing Code Coverage: Incorporating Program Analysis with Large Language Models"
type: source
created: "2026-07-29T08:48:04.900422"
source: "https://openalex.org/W4394671353"
word_count: 235
tags: [research-source, academic]
anchor_id: "d5493319a"
bibtex: "@misc{2024,
  title = {Advancing Code Coverage: Incorporating Program Analysis with Large Language Models},
  author = {, , , , },
  year = {2024},
  journal = {arXiv (Cornell University)},
  doi = {10.48550/arxiv.2404.04966},
  url = {https://openalex.org/W4394671353},
}"
---
# Advancing Code Coverage: Incorporating Program Analysis with Large Language Models

**Authors:** , , , ,  (2024)
**Citations:** 7
**Venue:** arXiv (Cornell University)

## Abstract

Automatic test generation plays a critical role in software quality assurance. While the recent advances in Search-Based Software Testing (SBST) and Large Language Models (LLMs) have shown promise in generating useful tests, these techniques still struggle to cover certain branches. Reaching these hard-to-cover branches usually requires constructing complex objects and resolving intricate inter-procedural dependencies in branch conditions, which poses significant challenges for existing test generation techniques. In this work, we propose TELPA, a novel technique aimed at addressing these challenges. Its key insight lies in extracting real usage scenarios of the target method under test to learn how to construct complex objects and extracting methods entailing inter-procedural dependencies with hard-to-cover branches to learn the semantics of branch constraints. To enhance efficiency and effectiveness, TELPA identifies a set of ineffective tests as counter-examples for LLMs and employs a feedback-based process to iteratively refine these counter-examples. Then, TELPA integrates program analysis results and counter-examples into the prompt, guiding LLMs to gain deeper understandings of the semantics of the target method and generate diverse tests that can reach the hard-to-cover branches. Our experimental results on 27 open-source Python projects demonstrate that TELPA significantly outperforms the state-of-the-art SBST and LLM-based techniques, achieving an average improvement of 31.39% and 22.22% in terms of branch coverage.