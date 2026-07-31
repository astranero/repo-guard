---
title: "Deep Research: AI-generated code security vulnerabilities CWE patterns detection LLM slop 2026"
type: deep-research
created: "2026-07-29T17:10:53.233920"
word_count: 475
tags: [deep-research, ai-repo]
stages: 6
sources: 20
---
# Deep Research: AI-generated code security vulnerabilities CWE patterns detection LLM slop 2026

## Executive Overview

Production codebases leveraging AI-generated snippets manifest distinct Common Weakness Enumeration distributions, with large-scale `CodeQL` analyses identifying 4,241 CWE instances across 77 vulnerability types [dbf37a9b8], while 45% of code samples from a broader pool of 100 large language models introduce OWASP Top 10 vulnerabilities [d4d9903f9]. Concurrently, traditional static and dynamic application security testing tools struggle to evaluate this output because legacy scanners rely on isolated pattern matching lacking semantic intent, generating overwhelming false positives when flooded with mass-produced AI code [d621dad34][d34d26363].

## Key Findings

SQL injection (`CWE-89`) and cryptographic weaknesses predominate production codebases utilizing AI snippets [dbf37a9b8]. Although 87.9% of AI-generated files lack identifiable CWE mappings [dbf37a9b8], legacy SAST engines fail because they cannot recognize the unique failure modes and non-deterministic logic embedded in AI output [d34d26363][d621dad34]. Furthermore, traditional DAST tools fail to keep pace with modern architectures and API-first designs where runtime behaviors evade standard checks.

## Contradictions & Open Questions

The source material presents a tension between the large proportion of AI-generated files lacking identifiable CWE mappings (87.9%) [dbf37a9b8] and the substantial rate of OWASP Top 10 vulnerabilities (45%) found across language models [d4d9903f9], leaving the exact baseline vulnerability density per file ambiguous. Readers must verify how effectively semantic-aware tooling resolves the false positive rates documented for legacy SAST engines [d621dad34][d34d26363].

---

## Analyze the prevalence of specific Common Weakness Enumeration (CWE) patterns—su

Production codebases utilizing AI-generated snippets exhibit distinct Common Weakness Enumeration (CWE) vulnerability distributions. Large-scale analyses using `CodeQL` across public GitHub repositories identify 4,241 CWE instances spanning 77 distinct vulnerability types [dbf37a9b8]. While 87.9% of AI-generated files lack identifiable CWE mappings [dbf37a9b8], evaluation of over 100 large language models shows that 45% of generated code samples introduce OWASP Top 10 vulnerabilities [d4d9903f9]. 

Specific injection flaws and cryptographic weaknesses predominate. SQL injection (`CWE-89`) a...

---

## Evaluate current static and dynamic application security testing (SAST/DAST) eff

Traditional static and dynamic application security testing tools struggle to evaluate 'LLM slop' code because legacy scanners rely on isolated pattern matching that lacks semantic intent [d621dad34]. When flooded with mass-produced AI code, traditional SAST engines produce overwhelming false positives [d34d26363][d621dad34], as they are not configured to recognize the unique failure modes and non-deterministic logic embedded in AI-generated output [d34d26363][d621dad34]. Similarly, traditional DAST tools fail to keep pace with modern architectures and API-first designs where runtime behavi...

## Sources
- [[projects/ai-repo/research/Deep_Research — Security Vulnerabilities in AI-Generated Code_ A Large-Scale — 2026-07-29.md|Security Vulnerabilities in AI-Generated Code: A Large-Scale Analysis of Public GitHub Repositories]] — https://arxiv.org/html/2510.26103v1
- [[projects/ai-repo/research/Deep_Research — Vulnerabilities in AI-Generated Code _ Precogs Vulnerability — 2026-07-29.md|Vulnerabilities in AI-Generated Code | Precogs Vulnerability Hub]] — https://www.precogs.ai/vulnerabilities/ai-code
- [[projects/ai-repo/research/Deep_Research — Security Vulnerabilities in_AI-Generated Code_ A Large-Scale — 2026-07-29.md|Security Vulnerabilities in AI-Generated Code: A Large-Scale Analysis of Public GitHub Repositories]] — https://link.springer.com/chapter/10.1007/978-981-95-3537-8_9
- [[pr...