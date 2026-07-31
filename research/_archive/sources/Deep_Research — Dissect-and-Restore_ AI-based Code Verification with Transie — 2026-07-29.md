---
title: "Dissect-and-Restore: AI-based Code Verification with Transient Refactoring"
type: source
created: "2026-07-29T08:43:42.987593"
source: "https://www.semanticscholar.org/paper/ee137504bfbdb1084a81fc4e403eca0edbad1f32"
word_count: 255
tags: [research-source, academic]
anchor_id: "df65d1b8c"
bibtex: "@misc{ChangjieWang2025,
  title = {Dissect-and-Restore: AI-based Code Verification with Transient Refactoring},
  author = {Changjie Wang, Mariano Scazzariello, Anoud Alshnakat, R. Guanciale, Dejan Kostic, Marco Chiesa},
  year = {2025},
  journal = {arXiv.org},
  doi = {10.48550/arXiv.2510.25406},
  url = {https://www.semanticscholar.org/paper/ee137504bfbdb1084a81fc4e403eca0edbad1f32},
}"
---
# Dissect-and-Restore: AI-based Code Verification with Transient Refactoring

**Authors:** Changjie Wang, Mariano Scazzariello, Anoud Alshnakat, R. Guanciale, Dejan Kostic, Marco Chiesa (2025)
**Citations:** 2
**Venue:** arXiv.org

## Abstract

Formal verification is increasingly recognized as a critical foundation for building reliable software systems. However, the need for specialized expertise to write precise specifications, navigate complex proof obligations, and learn annotations often makes verification an order of magnitude more expensive than implementation. While modern AI systems can recognize patterns in mathematical proofs and interpret natural language, effectively integrating them into the formal verification process remains an open challenge. We present Prometheus, a novel AI-assisted system that facilitates automated code verification with current AI capabilities in conjunction with modular software engineering principles (e.g., modular refactoring). Our approach begins by decomposing complex program logic, such as nested loops, into smaller, verifiable components. Once verified, these components are recomposed to construct a proof of the original program. This decomposition-recomposition workflow is non-trivial. Prometheus addresses this by guiding the proof search through structured decomposition of complex lemmas into smaller, verifiable sub-lemmas. When automated tools are insufficient, users can provide lightweight natural language guidance to steer the proof process effectively. Our evaluation demonstrates that transiently applying modular restructuring to the code substantially improves the AI's effectiveness in verifying individual components. This approach successfully verifies 86% of tasks in our curated dataset, compared to 68% for the baseline. Gains are more pronounced with increasing specification complexity, improving from 30% to 69%, and when integrating proof outlines for complex programs, from 25% to 87%.