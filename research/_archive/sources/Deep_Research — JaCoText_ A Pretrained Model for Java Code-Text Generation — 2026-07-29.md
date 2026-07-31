---
title: "JaCoText: A Pretrained Model for Java Code-Text Generation"
type: source
created: "2026-07-29T08:41:50.611011"
source: "https://arxiv.org/abs/2303.12869v1"
word_count: 193
tags: [research-source, academic]
anchor_id: "dea27cbc9"
bibtex: "@misc{JessicaLpezE2023,
  title = {JaCoText: A Pretrained Model for Java Code-Text Generation},
  author = {Jessica López Espejel, Mahaman Sanoussi Yahaya Alassan, Walid Dahhane, El Hassane Ettifouri},
  year = {2023},
  doi = {arxiv:2303.12869v1},
  url = {https://arxiv.org/abs/2303.12869v1},
}"
---
# JaCoText: A Pretrained Model for Java Code-Text Generation

**Authors:** Jessica López Espejel, Mahaman Sanoussi Yahaya Alassan, Walid Dahhane, El Hassane Ettifouri (2023)

## Abstract

Pretrained transformer-based models have shown high performance in natural language generation task. However, a new wave of interest has surged: automatic programming language generation. This task consists of translating natural language instructions to a programming code. Despite the fact that well-known pretrained models on language generation have achieved good performance in learning programming languages, effort is still needed in automatic code generation. In this paper, we introduce JaCoText, a model based on Transformers neural network. It aims to generate java source code from natural language text. JaCoText leverages advantages of both natural language and code generation models. More specifically, we study some findings from the state of the art and use them to (1) initialize our model from powerful pretrained models, (2) explore additional pretraining on our java dataset, (3) carry out experiments combining the unimodal and bimodal data in the training, and (4) scale the input and output length during the fine-tuning of the model. Conducted experiments on CONCODE dataset show that JaCoText achieves new state-of-the-art results.