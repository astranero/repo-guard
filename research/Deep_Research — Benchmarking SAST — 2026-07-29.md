---
title: "Benchmarking SAST"
type: source
created: "2026-07-29T17:10:38.459352"
source: "https://www.hkolla.dev/blog/benchmarking-sast"
word_count: 616
tags: [research-source, web]
anchor_id: "db64f8ef9"
---
[Skip to content](https://www.hkolla.dev/blog/benchmarking-sast#main-content)[Harish Kolla.](https://www.hkolla.dev/)
*   [About](https://www.hkolla.dev/about)
*   [Projects](https://www.hkolla.dev/projects)
*   [Disclosures](https://www.hkolla.dev/disclosures)
*   [Blog](https://www.hkolla.dev/blog)
*   [Contact](https://www.hkolla.dev/contact)
*   [Résumé](https://www.hkolla.dev/Resume_Harish_Kolla.pdf)

Loading...

[Harish Kolla.](https://www.hkolla.dev/)
Security Research Engineer working across application security, AI security, and adversarial systems.

[](mailto:hkolla03@gmail.com)[](https://github.com/Har1sh-k)[](https://linkedin.com/in/hkolla/)[](https://pypi.org/user/hkolla/)[](https://harishkolla.substack.com/)

© 2026 Harish Kolla

// no vulnerabilities were shipped in the making of this site

[All posts](https://www.hkolla.dev/blog)

![Image 1: Benchmarking SAST](https://www.hkolla.dev/_next/image?url=%2Fimages%2Fblog%2Fbenchmarking-sast%2Fcover.png&w=3840&q=75)

SAST AppSec Benchmarking

# Benchmarking SAST

Choosing the right static analyzer — comparing SAST tools using precision, recall, and F1 metrics on realistic codebases.

2025-10-02 3 min read|[GitHub](https://github.com/Har1sh-k/sast-bench)

Static Application Security Testing (SAST) is a powerful approach for catching vulnerabilities early in the development lifecycle. By analyzing source code without execution, SAST tools can prevent defects before production deployment. However, without objective benchmarking frameworks, organizations struggle to select the most suitable solution.

## [Why Benchmarking SAST Tools Matters](https://www.hkolla.dev/blog/benchmarking-sast#why-benchmarking-sast-tools-matters)

Relying on vendor claims or informal testing creates risk. Many organizations lack resources for comprehensive evaluations, instead conducting superficial scans of random open-source projects. This unreliable approach can misrepresent tool capabilities.

Effective benchmarking provides:

*   **Objective scoring** using tool-agnostic metrics (precision, recall, F1) that remain consistent across versions
*   **Clear signal-to-noise quantification** showing real vulnerability detection versus false positives
*   **Standardized testing conditions** enabling fair tool comparison
*   **Continuous improvement incentives** for tool developers

## [Existing Synthetic Benchmarks](https://www.hkolla.dev/blog/benchmarking-sast#existing-synthetic-benchmarks)

**OWASP Benchmark (Java-only):** A free, open-source suite designed to test detection accuracy. Its narrow scope means results can be irrelevant to non-Java stacks.

**SARD / Juliet (NIST):** Extensive C/C++ test sets mapped to CWEs. Paired "good()/bad()" patterns may artificially inflate accuracy scores without reflecting real application complexity.

**OpenSSF CVE Benchmark (JS/TS):** Uses 200+ authentic JavaScript/TypeScript CVEs, testing tools against vulnerable and patched versions. Stronger realism than synthetic suites, but limited to JS/TS coverage.

## [Core Evaluation Metrics](https://www.hkolla.dev/blog/benchmarking-sast#core-evaluation-metrics)

### [1. Accuracy (Signal-to-Noise Ratio)](https://www.hkolla.dev/blog/benchmarking-sast#1-accuracy-signal-to-noise-ratio)

Precision measures legitimate findings versus total alerts. Excessive false positives overwhelm developers and encourage tool abandonment. Noise is the number-one factor that deters developers from using SAST products.

### [2. Completeness](https://www.hkolla.dev/blog/benchmarking-sast#2-completeness)

Recall represents detected vulnerabilities versus all actual issues. Perfect completeness is impossible — some bugs inevitably slip through. The challenge involves balancing detection rate against false positive volume.

### [3. Additional Qualitative Factors](https://www.hkolla.dev/blog/benchmarking-sast#3-additional-qualitative-factors)

*   **Coverage & depth:** Language/framework support quality and modern framework handling
*   **Rule quality:** Well-crafted defaults with easy customization
*   **Maintenance velocity:** Active development and rigorous community-driven improvements
*   **Integration:** Seamless CI/CD, IDE, and pull request workflow incorporation

## [Benchmark Limitations](https://www.hkolla.dev/blog/benchmarking-sast#benchmark-limitations)

**Language fragmentation:** No single suite covers multiple languages. OWASP Benchmark addresses Java exclusively; intentionally vulnerable applications (WebGoat, NodeGoat, Juice Shop) target specific frameworks.

**Realism gap:** Synthetic test cases feature linear data flows rarely matching production complexity. Real vulnerabilities span modules, use complex library chains, or depend on framework configurations absent from benchmarks.

**Overfitting risk:** Once benchmarks become standards, vendors optimize specifically for those tests, producing impressive scores disconnected from real-world performance.

**Multiple tool trade-offs:** Running parallel SAST engines theoretically improves coverage, but multiplies false positives, duplicates, and configuration overhead, creating unsustainable triage burdens in continuous pipelines.

## [Future Direction: AI-Powered Benchmarking](https://www.hkolla.dev/blog/benchmarking-sast#future-direction-ai-powered-benchmarking)

I'm exploring a benchmarking framework that leverages automation and AI to run multiple SAST tools and aggregate their performance into a single score. A standardized "SAST scorecard" could simplify tool selection without requiring extensive manual evaluation.

* * *

### [References](https://www.hkolla.dev/blog/benchmarking-sast#references)

1.   OWASP Foundation. _OWASP Benchmark Project_
2.   van Schaik, Bas. "Introducing the OpenSSF CVE Benchmark." _OpenSSF Blog_, 2020
3.   NIST Software Quality Group (SAMATE). _Software Assurance Reference Dataset (SARD)_
4.   Gigleux, Alexandre. "Enhancing SAST Detection: Sonar's Scoring on the Top 3 Java SAST Benchmarks." _Sonar Blog_, 2023
5.   Biton, Asaf, and Shani Gal. "3 parameters to measure SAST testing." _Snyk Blog_, 2021

[Previous SecLint: An Agentic Code Vulnerability Scanner](https://www.hkolla.dev/blog/seclint-agentic-code-vulnerability-scanner)[Next Stop Telling Your AI Agent What Not to Do](https://www.hkolla.dev/blog/stop-telling-your-ai-agent-what-not-to-do)