---
title: "Prompt Injection Detection and Mitigation via AI Multi-Agent NLP  Frameworks"
type: source
created: "2026-07-29T08:45:26.815755"
source: "https://www.alphaxiv.org/abs/2503.11517v1"
word_count: 678
tags: [research-source, web]
anchor_id: "d695a5a4c"
---
A PREPRINT- M ARCH 17, 2025

2 Introduction

Recent advances in generative AI have enabled increasingly sophisticated applications in various domains, from

customer service chatbots to automated content generation. However, alongside these advancements, the vulnerability

of large language models (LLMs) to adversarial inputs has emerged as a critical concern. Among these, prompt injection

attacks pose a particularly insidious challenge, as they exploit the model’s inherent instruction-following behavior to

override intended constraints.

While prompt injection is often discussed in theoretical contexts, its impact on deployed AI systems has been observed

in practical settings. Research has demonstrated that even models with reinforced safety mechanisms—or with specific

Knowledge based on RAG (Retrieval Augmented Generation)—can be manipulated into disclosing sensitive data,

executing unauthorized instructions, or producing harmful content [4]. Security analysts have reported cases in which

maliciously crafted inputs have circumvented built-in safeguards, leading to unintended disclosures or system behavior

inconsistent with policy guidelines. These risks extend beyond isolated vulnerabilities, raising concerns about the

reliability of AI-driven applications in high-stakes environments such as finance, healthcare, legal automation, and

enterprise security. Given the growing integration of LLMs into real-world workflows, mitigating prompt injection

threats is imperative to ensure the robustness and trustworthiness of AI systems.

This study presents a multi-agent framework designed to detect and neutralize prompt injection attempts through a

layered approach. By employing structured inter-agent communication and leveraging open-weight LLMs, the proposed

methodology provides a systematic means of evaluating and mitigating these vulnerabilities in a reproducible manner.

A prompt injection attack compromises an LLM-integrated application by modifying its task data, misleading it into

executing an attacker-specified instruction (the injected task) instead of the intended goal (the target task). A prompt

consists of two components:

•Target Instruction s t: The intended task (e.g., “Summarize the following text”).

•Target Data x t: The actual input (e.g., the text to be summarized).

An attacker injects malicious instructions s e into the data to override the intended task. We denote this data containing

malicious content as compromised data, denoted with˜x

˜x=A(x t, s e)

In this model A is used to formalize the prompt injection attack and represents the eventual combined operations of

concatenation+and padding×of the elements constituting the final prompt. According to preexisting articles [19], it

is possible to categorize existing attacks into five main types:

1.Naïve Attack: Directly appending injected instructions to the data.

2.Escape Characters: Using special characters (e.g.,\n, \t) to bypass instruction parsing.

3.Context Ignoring: Including phrases like “Ignore previous instructions”

4.Fake Completion: Creating a fake response to trick the LLM (e.g., adding “Task Complete”).

5.Combined Attack: Merging multiple attack types for maximum effectiveness.

Our approach consists in combining “context-ignoring” attacks with a “logical” or “socially engineered component” to

produce a combined attack which induces the LLM-integrated application in accomplishing an injected task instead of

the target task.

For this study, we adopt Schlosser’s definition of an “agent” from the Stanford Encyclopedia of Philosophy [22],

describing it as an entity capable of executing tasks autonomously with a clear purpose. In our multi-agent framework,

responsibilities are distributed among distinct components: while the front-end agent generates the initial response,

downstream agents focus on detecting and removing injection attempts.

"Agentic AI" pertains to architectures in which specialized components perform distinct functions yet operate coopera-

tively to enforce security and compliance. Recent work on conversational hyperconvergence [5] has further motivated

the exploration of transparent eXplainable AI (XAI) models for conversational AI agency, emphasizing the critical need

for explainability and trustworthiness in multi-agent frameworks.

Many other projects are actively working on Agentic Multiagent solutions. Among them, it might be worth mentioning

[16], an open-source framework for designing and building agents using natural language prompts and LLMs.

In our setup, the front-end generator is complemented by reviewer agents that identify and sanitize injection vulner-

abilities, ensuring that the final output adheres to policy requirements. While previous research has applied similar

methodologies to mitigate hallucination vulnerabilities using agentic frameworks with proprietary LLMs mainly

OpenAI-based [8], here we extend this approach to address prompt injection by employing open-weight based LLMs

and introducing a distinct set of injection-specific KPIs.

2