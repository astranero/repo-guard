---
title: "Establishing Workload Identity for Zero Trust CI/CD: From Secrets to SPIFFE-Based Authentication"
type: source
created: "2026-07-29T08:49:29.021225"
source: "https://arxiv.org/abs/2504.14760v1"
word_count: 165
tags: [research-source, academic]
anchor_id: "dc9aa7000"
bibtex: "@misc{SuryaTejaAvir2025,
  title = {Establishing Workload Identity for Zero Trust CI/CD: From Secrets to SPIFFE-Based Authentication},
  author = {Surya Teja Avirneni},
  year = {2025},
  doi = {arxiv:2504.14760v1},
  url = {https://arxiv.org/abs/2504.14760v1},
}"
---
# Establishing Workload Identity for Zero Trust CI/CD: From Secrets to SPIFFE-Based Authentication

**Authors:** Surya Teja Avirneni (2025)

## Abstract

CI/CD systems have become privileged automation agents in modern infrastructure, but their identity is still based on secrets or temporary credentials passed between systems. In enterprise environments, these platforms are centralized and shared across teams, often with broad cloud permissions and limited isolation. These conditions introduce risk, especially in the era of supply chain attacks, where implicit trust and static credentials leave systems exposed. This paper describes the shift from static credentials to OpenID Connect (OIDC) federation, and introduces SPIFFE (Secure Production Identity Framework for Everyone) as a runtime-issued, platform-neutral identity model for non-human actors. SPIFFE decouples identity from infrastructure, enabling strong, portable authentication across job runners and deployed workloads. We show how SPIFFE identities support policy alignment, workload attestation, and mutual authentication. The paper concludes by outlining next steps in enabling policy-based access, forming the basis of a broader Zero Trust architecture for CI/CD.