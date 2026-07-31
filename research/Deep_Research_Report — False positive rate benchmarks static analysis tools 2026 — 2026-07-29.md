---
title: "Deep Research: False positive rate benchmarks static analysis tools 2026"
type: deep-research
created: "2026-07-29T15:18:27.104092"
word_count: 473
tags: [deep-research, ai-repo]
stages: 6
sources: 7
---
# Deep Research: False positive rate benchmarks static analysis tools 2026

## Executive Overview
Enterprise DevSecOps pipelines suffer severe friction from static analysis tools flagging possibility over probability [d57d11db6]. NIST SAMATE evaluations against the OWASP Benchmark record false-positive rates hitting 78% on Java codebases [d57d11db6].

## Key Findings
Tool accuracy varies drastically. SonarQube records false-positive rates as low as 1% on the OWASP Benchmark, while a 2024 Tolly Report notes a Checkmarx configuration generating a 36% false-positive rate on separate benchmarks [d57d11db6]. Evaluation validity faces severe distortion from psychological factors: roughly 70% of software development activities involve at least one cognitive bias such as confirmation bias [ddffab08e]. Additionally, undisclosed vendor affiliations and internal relationships risk introducing biased suite design and preferential treatment [dd44805ca].

## Contradictions & Open Questions
SonarQube's 1% false-positive rate contrasts sharply with Checkmarx's 36% rate [d57d11db6], though measured on separate benchmarks. The degree to which vendor affiliations directly distort specific benchmark scores remains an open question requiring independent verification of contract awards [dd44805ca].

---

## Analyze empirical false positive rate benchmarks of leading static analysis secu

Enterprise DevSecOps practitioners face significant pipeline friction due to high false positive rates (FPR) in static application security testing (SAST) tools, which default to flagging possibility rather than probability [d57d11db6]. NIST's SAMATE research evaluated against the OWASP Benchmark records SAST false-positive rates reaching up to 78% on Java codebases [d57d11db6]. Individual tools show wide variance; SonarQube reported false-positive rates as low as 1% on the OWASP Benchmark, whereas a 2024 Tolly Report observed a Checkmarx configuration generating a 36% FPR on separate bench...

---

## Critically evaluate the methodology, corpus representativeness, and potential ve

Contemporary static analysis benchmarks face evaluation challenges stemming from psychological and structural distortions. Cognitive biases—natural heuristics like confirmation bias—frequently skew how test results are interpreted, mirroring findings where roughly 70% of software development activities involve at least one cognitive bias [ddffab08e]. Furthermore, internal vendor relationships and undisclosed affiliations risk introducing preferential treatment or biased suite design, signaled by irregular contract awards or communication patterns [dd44805ca]. Managing these risks relies on ...

## Sources
- [[projects/ai-repo/research/Deep_Research — Reducing False Positives in SAST and SCA Tools — 2026-07-29.md|Reducing False Positives in SAST and SCA Tools]] — https://safeguard.sh/resources/blog/reducing-false-positives-in-sast-sca-tools
- [[projects/ai-repo/research/Deep_Research — Static Application Security Testing _SAST_ — 2026-07-29.md|Static Application Security Testing (SAST)]] — https://www.advancingengineering.dev/posts/2026-01-sast/
- [[projects/ai-repo/research/Deep_Research — Static Code Analysis_ How to Find and Prioritize Real Securi — 2026-07-29.md|Static Code Analysis: How to Find and Prioritize Real Security Risks]] — https://www.wiz.io/academy/application-security/static-code-analysis
- [[projects/ai-repo/research/Deep_Research — Piping Fatigue Analysis — 2026-07-29.md|Piping Fatigue Analysis]] — https://kelmengineering.com/analytical-services/piping-fatigue-analysis
- [[projects/ai-repo/research/Deep_Research — An Empirical Study of Static Analysis Tools for Secure Code  — 2026-07-29.md|An Empirical Study of Static Analysis Tools for Secure Code Review]] — https://arxiv.org/abs/2407.12241
- [[projects/ai-repo/research/Deep_Research — How Cognitive Bias Affects Software Testing and What You Can — 2026-07-29.md|How Cognitive Bias Affects Software Testing and What Y...