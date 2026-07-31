---
title: "AutoCodeBench: Large Language Models are Automatic Code Benchmark Generators"
type: source
created: "2026-07-29T15:20:14.227345"
source: "https://autocodebench.github.io/"
word_count: 494
tags: [research-source, web]
anchor_id: "dd5983cf8"
---
More Projects

[ArtifactsBench](https://artifactsbenchmark.github.io/)[DRIVE-RLVR](https://github.com/Tencent-Hunyuan/DRIVE-RLVR)

# AutoCodeBench: Large Language Models are Automatic Code Benchmark Generators

[Jason Chou](https://autocodebench.github.io/)*,[Ao Liu](https://autocodebench.github.io/)*,[Yuchi Deng](https://autocodebench.github.io/),[Zhiying Zeng](https://autocodebench.github.io/),[Tao Zhang](https://autocodebench.github.io/),[Haotian Zhu](https://autocodebench.github.io/),[Jianwei Cai](https://autocodebench.github.io/),

[Yue Mao](https://autocodebench.github.io/),[Chenchen Zhang](https://autocodebench.github.io/),[Lingyun Tan](https://autocodebench.github.io/),[Ziyan Xu](https://autocodebench.github.io/),[Bohui Zhai](https://autocodebench.github.io/),[Hengyi Liu](https://autocodebench.github.io/),[Speed Zhu](https://autocodebench.github.io/),

[Wiggin Zhou](https://autocodebench.github.io/)†[Fengzong Lian](https://autocodebench.github.io/)†

 jasonchou9877@gmail.com; {nickaliu,wigginzhou,faxonlian}@tencent.com

**Hunyuan Team, Tencent**

*Equal Contributions†Corresponding Authors

[Paper](https://arxiv.org/abs/2508.09101)[Code](https://github.com/Tencent-Hunyuan/AutoCodeBenchmark)[Data](https://huggingface.co/datasets/tencent/AutoCodeBenchmark)[Sandbox](https://hub.docker.com/r/hunyuansandbox/multi-language-sandbox)[Leaderboard](https://autocodebench.github.io/leaderboard.html)

## 📰 News

**2026.02.17** 🔧 - We have updated the v2 version of AutoCodeBench and fixed several bugs, which led to performance improvements across all models. The dataset is available in [autocodebench-v2-260217.jsonl](https://huggingface.co/datasets/tencent/AutoCodeBenchmark/blob/main/autocodebench-v2-260217.jsonl). 

**2025.12.04** 🚀 - We released **AutoCodeBench-V2**, built on the original dataset and iteratively refined through top proprietary models and a sandbox to produce 1,000 higher-quality problems! The **leaderboard and evaluation tutorial** are available in [AutoCodeBench-V2](https://github.com/Tencent-Hunyuan/AutoCodeBenchmark/tree/main/AutoCodeBench-V2)! 

**2025.12.04** 📚 - We released **AutoCodeInstruct**, a large-scale multilingual dataset equipped with golden answers distilled from DeepSeek-V3-0324, and filtered using Qwen2.5-Coder-7B/32B-Instruct to create two versions suitable for RL and SFT training! The dataset is available at [autocodeinstruct_v3answer_qwen32b.jsonl](https://huggingface.co/datasets/tencent/AutoCodeBenchmark/blob/main/autocodeinstruct_v3answer_qwen32b.jsonl) and [autocodeinstruct_v3answer_qwen7b.jsonl](https://huggingface.co/datasets/tencent/AutoCodeBenchmark/blob/main/autocodeinstruct_v3answer_qwen7b.jsonl). Experimental details can be found in the [paper](https://openreview.net/pdf?id=fN0MED2Idq). 

**2025.08.15** 🎉 - We released AutoCodeGen, AutoCodeBench series, and Multi-lingual Sandbox! 

**2025.08.13** 📄 - We published our [arXiv paper](https://arxiv.org/abs/2411.02906)! 

## Introduction

**AutoCodeGen**. We propose an automated workflow based on LLM-Sandbox interaction, where LLMs generate test inputs and obtain test outputs through the sandbox to create high-quality code generation datasets.

**AutoCodeBench**. We introduce AutoCodeBench, a large-scale code generation benchmark with 3,920 problems, evenly distributed across 20 programming languages. It features high difficulty, practicality, and diversity, and is designed to measure the absolute multilingual performance of models.

**AutoCodeBench-Lite**. Based on the evaluation results of over 30 open-source and closed-source models on AutoCodeBench, we select 1,586 problems that were successfully solved by at least two models. This subset, AutoCodeBench-Lite, is used to measure performance differences between models.

**AutoCodeBench-Complete**. We select 1,000 problems from AutoCodeBench-Lite and use 3-shot prompting to construct AutoCodeBench-Complete, a completion-style code generation benchmark designed to assess the performance of base models.

**MultiLanguageSandbox**. A robust, secure, and high-performance multi-language code execution sandbox service that provides comprehensive support for compilation and execution across more than 30 programming languages.

## AutoCodeGen

![Image 1: HumanEval Overfitting](https://autocodebench.github.io/images/autocodegen.png)

The core innovation of AutoCodeGen lies in having LLMs generate test inputs, execute them in a sandbox to obtain test outputs, and generate programming problems in reverse. This approach is more efficient, scalable, and ensures better test case coverage compared to existing methods like KodCode and CodeI/O.

## AutoCodeBench

![Image 2: HumanEval Overfitting](https://autocodebench.github.io/images/autocodebench_intro.png)

![Image 3: HumanEval Overfitting](https://autocodebench.github.io/images/autocodebench_statistic.png)

![Image 4: HumanEval Overfitting](https://autocodebench.github.io/images/autocodebench_distribution.png)

## Experimental Results

![Image 5: HumanEval Overfitting](https://autocodebench.github.io/images/exp_acb.png)

![Image 6: HumanEval Overfitting](https://autocodebench.github.io/images/exp_acb-lite.png)

![Image 7: HumanEval Overfitting](https://autocodebench.github.io/images/exp_acb-comp.png)

## Further Analysis

![Image 8: HumanEval Overfitting](https://autocodebench.github.io/images/popu_vs_longtail.png)

The performance difference between various models is small for popular languages, but large for low-resource languages.

![Image 9: HumanEval Overfitting](https://autocodebench.github.io/images/multi_logic.png)

The performance of LLMs declines when faced with multi-logic programming problems.

![Image 10: HumanEval Overfitting](https://autocodebench.github.io/images/scaling.png)

LLMs exhibit parameter and test-time sampling scaling law on AutoCodeBench.

![Image 11: HumanEval Overfitting](https://autocodebench.github.io/images/refine.png)

The feedback provided by our multilingual sandbox can guide the model to refine its code.

The source code from this website is borrowed from [LiveCodeBench](https://github.com/LiveCodeBench/livecodebench.github.io)!