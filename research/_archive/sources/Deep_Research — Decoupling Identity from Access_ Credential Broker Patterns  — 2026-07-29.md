---
title: "Decoupling Identity from Access: Credential Broker Patterns for Secure CI/CD"
type: source
created: "2026-07-29T08:49:29.021365"
source: "https://arxiv.org/abs/2504.14761v1"
word_count: 111
tags: [research-source, academic]
anchor_id: "de6d0c58c"
bibtex: "@misc{SuryaTejaAvir2025,
  title = {Decoupling Identity from Access: Credential Broker Patterns for Secure CI/CD},
  author = {Surya Teja Avirneni},
  year = {2025},
  doi = {arxiv:2504.14761v1},
  url = {https://arxiv.org/abs/2504.14761v1},
}"
---
# Decoupling Identity from Access: Credential Broker Patterns for Secure CI/CD

**Authors:** Surya Teja Avirneni (2025)

## Abstract

Credential brokers offer a way to separate identity from access in CI/CD systems. This paper shows how verifiable identities issued at runtime, such as those from SPIFFE, can be used with brokers to enable short-lived, policy-driven credentials for pipelines and workloads. We walk through practical design patterns, including brokers that issue tokens just in time, apply access policies, and operate across trust domains. These ideas help reduce static permissions, improve auditability, and support Zero Trust goals in deployment workflows. This is the second paper in a three-part series on secure CI/CD identity architecture.