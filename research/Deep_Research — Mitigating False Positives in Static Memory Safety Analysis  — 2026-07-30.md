---
title: "Mitigating False Positives in Static Memory Safety Analysis of Rust Programs via Reinforcement Learning (EASE 2026 - Research Papers) - EASE 2026"
type: source
created: "2026-07-30T15:20:05.266146"
source: "https://conf.researchr.org/details/ease-2026/ease-2026-research-papers/50/Mitigating-False-Positives-in-Static-Memory-Safety-Analysis-of-Rust-Programs-via-Rein"
word_count: 444
tags: [research-source, web]
anchor_id: "de1ad2774"
---
Who

Track

When

Abstract

Static analysis tools are essential for ensuring memory safety in Rust programs, particularly as Rust gains adoption in safety-critical domains. However, existing tools such as Rudra and MirChecker suffer from high false positive rates, which diminish developer trust, increase manual review effort, and may obscure genuine vulnerabilities. This paper presents a novel reinforcement learning (RL)-based approach for automatically classifying and suppressing spurious warnings in static memory safety analysis for Rust. For that, we design an RL agent that learns a warning suppression policy by extracting contextual features from Rust’s Mid-level Intermediate Representation (MIR) and optimizing its decisions through interaction with static analysis outputs. To improve decision quality, we integrate dynamic validation via cargo-fuzz as an auxiliary feedback mechanism, allowing the agent to selectively validate suspicious warnings through targeted fuzz testing. Our evaluation shows that the proposed approach significantly outperforms state-of-the-art LLM-based baselines, achieving 65.2% accuracy and an F1 score of 0.659, an improvement of 17.1% over the best LLM baseline. With a recall of 74.6%, our method successfully identifies nearly three-quarters of true bugs while substantially reducing false positives, improving precision from 25.6% in raw Rudra output to 59.0%. Incorporating dynamic fuzzing further boosts performance, yielding additional improvements of 10.7 percentage points in accuracy and 8.6 percentage points in F1 score over the RL-only variant. Overall, our work demonstrates that combining reinforcement learning with hybrid static–dynamic analysis can substantially reduce false positives and improve the practical usability of memory safety verification tools for Rust.

Link to Preprint

Session Program

15:30 - 17:00 Security 1[Short Papers and Emerging Results](https://conf.researchr.org/track/ease-2026/ease-2026-short-papers-and-emerging-results) / [Research Papers](https://conf.researchr.org/track/ease-2026/ease-2026-research-papers) / [AI Models / Data](https://conf.researchr.org/track/ease-2026/ease-2026-ai-models---data) / [Reproducibility and Negative Results](https://conf.researchr.org/track/ease-2026/ease-2026-reproducibility-and-negative-results) at [JMS 743](https://conf.researchr.org/room/ease-2026/ease-2026-venue-jms-743)

Chair(s): [Giuseppe Scanniello](https://conf.researchr.org/profile/ease-2026/giuseppescanniello) University of Salerno

15:30

**15m**

Talk[A Systematic Methodology for Ground Truth Dataset Construction: Annotating Security in Code Logs](https://conf.researchr.org/details/ease-2026/ease-2026-research-papers/50/Mitigating-False-Positives-in-Static-Memory-Safety-Analysis-of-Rust-Programs-via-Rein#)
AI Models / Data

[Abanti Chakraborty Shruti](https://conf.researchr.org/profile/ease-2026/abantichakrabortyshruti) University of North Carolina at Charlotte, [Rrezarta Krasniqi](https://conf.researchr.org/profile/ease-2026/rrezartakrasniqi) University of North Carolina at Charlotte
15:45

**15m**

Paper[On the Informativeness of Security Commit Messages: A Large-scale Replication Study](https://conf.researchr.org/details/ease-2026/ease-2026-research-papers/50/Mitigating-False-Positives-in-Static-Memory-Safety-Analysis-of-Rust-Programs-via-Rein#)
Reproducibility and Negative Results

[Syful Islam](https://conf.researchr.org/profile/ease-2026/syfulislam1) LTCI, Télécom Paris, Institut Polytechnique de Paris,Palaiseau, [Stefano Zacchiroli](https://conf.researchr.org/profile/ease-2026/stefanozacchiroli) LTCI, Télécom Paris, Institut Polytechnique de Paris, Palaiseau, France

[Pre-print](https://arxiv.org/abs/2604.20461)
16:00

**15m**

Talk**[Mitigating False Positives in Static Memory Safety Analysis of Rust Programs via Reinforcement Learning](https://conf.researchr.org/details/ease-2026/ease-2026-research-papers/50/Mitigating-False-Positives-in-Static-Memory-Safety-Analysis-of-Rust-Programs-via-Rein#)**
Research Papers

[Akilesh P](https://conf.researchr.org/profile/ease-2026/akileshp) Indian Institute of Technology Tirupati, [Leuson Da Silva](https://conf.researchr.org/profile/ease-2026/leusonsilva) Polytechnique Montreal, [Foutse Khomh](https://conf.researchr.org/profile/ease-2026/foutsekhomh) Polytechnique Montréal, [Sridhar Chimalakonda](https://conf.researchr.org/profile/ease-2026/sridharchimalakonda) Indian Institute of Technology Tirupati

[Pre-print](https://arxiv.org/abs/2605.04000)
16:15

**10m**

Talk[Comparing Smart Contract Paradigms: A Preliminary Study of Security and Developer Experience](https://conf.researchr.org/details/ease-2026/ease-2026-research-papers/50/Mitigating-False-Positives-in-Static-Memory-Safety-Analysis-of-Rust-Programs-via-Rein#)
Short Papers and Emerging Results

[Matteo Vaccargiu](https://conf.researchr.org/profile/ease-2026/matteovaccargiu) University of Hohenheim, [Andrea Pinna](https://conf.researchr.org/profile/ease-2026/andreapinna) University of Cagliari, [Maria Ilaria Lunesu](https://conf.researchr.org/profile/ease-2026/mariailarialunesu) Università degli studi di Cagliari, [Giuseppe Destefanis](https://conf.researchr.org/profile/ease-2026/giuseppedestefanis) University College London (UCL)

[Pre-print](https://arxiv.org/abs/2604.26727)