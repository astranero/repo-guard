---
title: "WebInject: Prompt Injection Attack to Web Agents"
type: source
created: "2026-07-29T08:45:07.061437"
source: "https://arxiv.org/abs/2505.11717v4"
word_count: 182
tags: [research-source, academic]
anchor_id: "db7f1ba86"
bibtex: "@misc{XilongWang2025,
  title = {WebInject: Prompt Injection Attack to Web Agents},
  author = {Xilong Wang, John Bloch, Zedian Shao, Yuepeng Hu, Shuyan Zhou, Neil Zhenqiang Gong},
  year = {2025},
  doi = {arxiv:2505.11717v4},
  url = {https://arxiv.org/abs/2505.11717v4},
}"
---
# WebInject: Prompt Injection Attack to Web Agents

**Authors:** Xilong Wang, John Bloch, Zedian Shao, Yuepeng Hu, Shuyan Zhou, Neil Zhenqiang Gong (2025)

## Abstract

Multi-modal large language model (MLLM)-based web agents interact with webpage environments by generating actions based on screenshots of the webpages. In this work, we propose WebInject, a prompt injection attack that manipulates the webpage environment to induce a web agent to perform an attacker-specified action. Our attack adds a perturbation to the raw pixel values of the rendered webpage. After these perturbed pixels are mapped into a screenshot, the perturbation induces the web agent to perform the attacker-specified action. We formulate the task of finding the perturbation as an optimization problem. A key challenge in solving this problem is that the mapping between raw pixel values and screenshot is non-differentiable, making it difficult to backpropagate gradients to the perturbation. To overcome this, we train a neural network to approximate the mapping and apply projected gradient descent to solve the reformulated optimization problem. Extensive evaluation on multiple datasets shows that WebInject is highly effective and significantly outperforms baselines.