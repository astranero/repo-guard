---
title: "Caging the Agents: A Zero Trust Security Architecture for Autonomous AI in Healthcare"
type: source
created: "2026-07-29T08:45:07.062991"
source: "https://arxiv.org/abs/2603.17419v1"
word_count: 253
tags: [research-source, academic]
anchor_id: "deeb1d499"
bibtex: "@misc{SaikatMaiti2026,
  title = {Caging the Agents: A Zero Trust Security Architecture for Autonomous AI in Healthcare},
  author = {Saikat Maiti},
  year = {2026},
  doi = {arxiv:2603.17419v1},
  url = {https://arxiv.org/abs/2603.17419v1},
}"
---
# Caging the Agents: A Zero Trust Security Architecture for Autonomous AI in Healthcare

**Authors:** Saikat Maiti (2026)

## Abstract

Autonomous AI agents powered by large language models are being deployed in production with capabilities including shell execution, file system access, database queries, and multi-party communication. Recent red teaming research demonstrates that these agents exhibit critical vulnerabilities in realistic settings: unauthorized compliance with non-owner instructions, sensitive information disclosure, identity spoofing, cross-agent propagation of unsafe practices, and indirect prompt injection through external resources [7]. In healthcare environments processing Protected Health Information, every such vulnerability becomes a potential HIPAA violation. This paper presents a security architecture deployed for nine autonomous AI agents in production at a healthcare technology company. We develop a six-domain threat model for agentic AI in healthcare covering credential exposure, execution capability abuse, network egress exfiltration, prompt integrity failures, database access risks, and fleet configuration drift. We implement four-layer defense in depth: (1) kernel level workload isolation using gVisor on Kubernetes, (2) credential proxy sidecars preventing agent containers from accessing raw secrets, (3) network egress policies restricting each agent to allowlisted destinations, and (4) a prompt integrity framework with structured metadata envelopes and untrusted content labeling. We report results from 90 days of deployment including four HIGH severity findings discovered and remediated by an automated security audit agent, progressive fleet hardening across three VM image generations, and defense coverage mapped to all eleven attack patterns from recent literature. All configurations, audit tooling, and the prompt integrity framework are released as open source.