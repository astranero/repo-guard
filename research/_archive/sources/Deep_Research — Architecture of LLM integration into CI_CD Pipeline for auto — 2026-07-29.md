---
title: "Architecture of LLM integration into CI/CD Pipeline for automated code review: latency analysis and embedding patterns"
type: source
created: "2026-07-29T08:49:29.020417"
source: "https://doi.org/10.36871/26189976.2026.06.015"
word_count: 162
tags: [research-source, academic]
anchor_id: "d83152e1f"
bibtex: "@misc{AlexanderOlego2026,
  title = {Architecture of LLM integration into CI/CD Pipeline for automated code review: latency analysis and embedding patterns},
  author = {Alexander Olegovich Anurov, Gennady Gennadievich Bulgakov, Ivan Nikolaevich Petrov, Sergey Aleksandrovich Yarushev},
  year = {2026},
  journal = {SOFT MEASUREMENTS AND COMPUTING},
  doi = {10.36871/26189976.2026.06.015},
  url = {https://doi.org/10.36871/26189976.2026.06.015},
}"
---
# Architecture of LLM integration into CI/CD Pipeline for automated code review: latency analysis and embedding patterns

**Authors:** Alexander Olegovich Anurov, Gennady Gennadievich Bulgakov, Ivan Nikolaevich Petrov, Sergey Aleksandrovich Yarushev (2026)
**Citations:** 0
**Venue:** SOFT MEASUREMENTS AND COMPUTING

## Abstract

The paper addresses architectural approaches to embedding large language models (LLMs) into continuous integration and delivery (CI/CD) pipelines for automated code review. Integration points (local tooling, pipeline stages, post-processing), roles of LLMs, and deployment models are examined: blocking (inline), asynchronous, hybrid with confidence gating, and local inference. Engineering patterns are systematized, including diff-based analysis, rule-augmented pipelines, confidence-driven gating, multi-stage review, and feedback loops. Limitations are analyzed: output non-determinism, hallucinations in code review, risks of source-code leakage via external APIs, pay-per-token cost, and vendor lock-in. Prospective uses of LLMs for detecting semantically dead code and a concept of an autonomous CI agent with dynamic verification in an isolated environment are discussed. The synthesis highlights trade-offs among control strictness, pipeline latency, and operational cost.