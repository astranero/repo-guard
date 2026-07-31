---
title: "Repository-Level Code Completion Through Iterative Retrieval and Generation · Machine Learning for Big Code and Naturalness"
type: source
created: "2026-07-29T15:14:12.910869"
source: "https://ml4code.github.io/publications/zhang2023repocoder/"
word_count: 261
tags: [research-source, web]
anchor_id: "dc3808ae9"
---
##### Fengji Zhang, Bei Chen, Yue Zhang, Jin Liu, Daoguang Zan, Yi Mao, Jian-Guang Lou, Weizhu Chen. 2023

[[ArXiV](https://arxiv.org/abs/2303.12570)] [[Code](https://github.com/microsoft/CodeT/tree/main/RepoCoder)] [![Image 1](https://ml4code.github.io/public/media/google-scholar.png)](http://scholar.google.com/scholar?q=RepoCoder:%20Repository-Level%20Code%20Completion%20Through%20Iterative%20Retrieval%20and%20Generation)[![Image 2](https://ml4code.github.io/public/media/semscholar.png)](https://www.semanticscholar.org/search?q=RepoCoder:%20Repository-Level%20Code%20Completion%20Through%20Iterative%20Retrieval%20and%20Generation)

[completion](https://ml4code.github.io/tags.html#completion)[Transformer](https://ml4code.github.io/tags.html#Transformer)[retrieval](https://ml4code.github.io/tags.html#retrieval)

The task of repository-level code completion is to continue writing the unfinished code based on a broader context of the repository. While for automated code completion tools, it is difficult to utilize the useful information scattered in different files. We propose RepoCoder, a simple, generic, and effective framework to address the challenge. It streamlines the repository-level code completion process by incorporating a similarity-based retriever and a pre-trained code language model, which allows for the effective utilization of repository-level information for code completion and grants the ability to generate code at various levels of granularity. Furthermore, RepoCoder utilizes a novel iterative retrieval-generation paradigm that bridges the gap between retrieval context and the intended completion target. We also propose a new benchmark RepoEval, which consists of the latest and high-quality real-world repositories covering line, API invocation, and function body completion scenarios. We test the performance of RepoCoder by using various combinations of code retrievers and generators. Experimental results indicate that RepoCoder significantly improves the zero-shot code completion baseline by over 10% in all settings and consistently outperforms the vanilla retrieval-augmented code completion approach. Furthermore, we validate the effectiveness of RepoCoder through comprehensive analysis, providing valuable insights for future research.

###### Similar Work

*   [ReACC: A Retrieval-Augmented Code Completion Framework](https://ml4code.github.io/publications/lu2022reacc)
*   [Toward Less Hidden Cost of Code Completion with Acceptance and Ranking Models](https://ml4code.github.io/publications/li2021toward)
*   [Time-Efficient Code Completion Model for the R Programming Language](https://ml4code.github.io/publications/popov2021time)
*   [Code Completion with Statistical Language Models](https://ml4code.github.io/publications/raychev2014code)