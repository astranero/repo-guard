---
title: "“Static Code Analysis with a Local LLM: Building a Lightweight Agentic SAST System”"
type: source
created: "2026-07-29T17:10:29.274323"
source: "https://medium.com/@shashvik/static-code-analysis-with-a-local-llm-building-a-lightweight-agentic-sast-system-bf0ab1e36daa"
word_count: 761
tags: [research-source, web]
anchor_id: "d1eb7b028"
---
Security

LLM

AI

Sast

Agents

[![Image 1: Shashank N](https://miro.medium.com/v2/da:true/resize:fill:32:32/0*aeSsXeMj1wjH8mP7)](https://medium.com/@shashvik?source=post_page---byline--bf0ab1e36daa---------------------------------------)

4 min read

Jun 26, 2025

## 🚀 I Built a Local LLM Agent That Finds Secrets in Your Code

## 💡 TL;DR

I built a **multi-agent system** using the **Google ADK** that performs **Static Application Security Testing (SAST)** on code using **small, local LLMs** like LLaMA 3.2 via **Ollama**. The tool can:

*   Recursively scan folders of source code
*   Detect hardcoded secrets (API keys, AWS keys, DB passwords, etc.)
*   Spot insecure code patterns (eval, os.system, pickle.loads, etc.)
*   Summarize vulnerabilities into a neat report

It works completely offline and doesn’t require OpenAI, Anthropic, or any cloud API. And yes, it found all the bugs in a deliberately vulnerable Flask app I wrote to test it.

## 🔬 Why Build This?

Security folks know that getting devs to run static analysis tools is like asking them to floss twice a day. It’s just not happening. Even when they do run a scanner, it’s either too noisy, too slow, or too complex to set up.

So what if we could build an **LLM-powered security agent** that:

*   Runs locally (no API keys or cloud dependency) enhancing privacy and keeps all data local
*   Feels intelligent — like a human code reviewer
*   Can be extended using simple Python functions

That’s where **Google’s Agent Development Kit (ADK)** comes in. It lets you build agent workflows with tools, sub-agents, and memory — all orchestrated by a small LLM running _on your own machine_.

## 📃 Project Layout

.

├── security_agent_parallel/ 

├── security_agent_single/ 

└── vulnerable_code/ 

## 🤖 How It Works

## 1. 📦 File Fetcher Agent

This agent reads all the `.py`, `.js`, `.yaml`, etc. files in a directory. It skips binaries and large files.

## 2. 🔐 Secrets Detector Agent

Looks for patterns that match API keys, passwords, AWS credentials, etc. Think of it like Gitleaks, but powered by an LLM.

## 3. 💀 Insecure Code Analyzer

Scans for usage of dangerous functions like:

*   `eval()`
*   `os.system()`
*   `pickle.loads()`
*   XSS-prone template rendering
*   etc

## 4. ✍️ Merger Agent

This guy takes the results from all the analyzers and builds a clean, readable security report.

## 5. 📈 Orchestrator Agent

The root agent handles user requests and coordinates all the above agents.

## 🔧 Under the Hood: Parallel Agent Architecture

root_agent = Agent(

 model=LiteLlm(model="ollama_chat/llama3.2"),

 sub_agents=[

 SequentialAgent(

 sub_agents=[file_fetcher,

 ParallelAgent(sub_agents=[secrets_agent, insecure_code_agent]),

 merger_agent]

 )

 ]

)
Thanks to ADK’s declarative agent design, each agent stays focused on one task — which makes the pipeline modular, readable, and composable.

## 💪 Why Local LLMs?

*   📈 No tokens, no cloud cost
*   🔒 Privacy — you can scan proprietary code without leaking data
*   🛠️ Customizable and hackable

I used **Ollama** to run LLaMA 3.2 locally, which gives great reasoning for these tasks while keeping the footprint light.

## 💥 The Target: A Vulnerable Flask App

To test the tool, I created a small Flask app that contains nearly every classic bug:

*   Hardcoded AWS and API keys
*   Reflected XSS with `render_template_string()`
*   Remote Command Execution via `os.system()`
*   Unsafe deserialization using `pickle.loads()`
*   Path traversal vulnerabilities

Yes, it’s a mess. But the agent caught every single one. And explained why each is dangerous.

## 🚀 How to Try It

ollama run llama3.2# Launch the agent

adk run --app security_agent_parallel# Or try the single-agent version

adk run --app security_agent_single

## 🚧 Future Ideas

*   Add remediation suggestions
*   Integrate with pre-commit hooks
*   Build support for more languages
*   Add CVE database lookups for known vulnerable patterns

## 🌟 Final Thoughts

Building this was surprisingly smooth — thanks to ADK’s simple API and the power of even small LLMs like LLaMA 3.2.

## Get Shashank N’s stories in your inbox

Join Medium for free to get updates from this writer.

Remember me for faster sign in

This is just the beginning. With a little imagination, you could build:

*   SOC agents
*   Code review assistants
*   Threat modeling copilots

All running _locally_.

## 👉 Want the Code?

[GitHub Repo](https://github.com/shashvik/LLM_Agentic_security_ADK)

Let me know what you’d want to see next. And if you try it out, send me the weirdest bug it finds.

Happy hacking! 🧙‍♂️

Press enter or click to view image in full size

![Image 2](https://miro.medium.com/v2/resize:fit:700/1*LrfoC7P2OpdivSCFfmmcvg.png)

Press enter or click to view image in full size

![Image 3](https://miro.medium.com/v2/resize:fit:1000/1*NyjcwsAlpQMZ1oAi1q2Maw.png)

Press enter or click to view image in full size

![Image 4](https://miro.medium.com/v2/resize:fit:1000/1*nt0l38F-MQAA7C5e1p0G3A.png)

Press enter or click to view image in full size

![Image 5](https://miro.medium.com/v2/resize:fit:1000/1*xCY3gKORCY-mQnNtsBjOQQ.png)

Press enter or click to view image in full size

![Image 6](https://miro.medium.com/v2/resize:fit:1000/1*0sL-__9CBUR3-as4U3LqXQ.png)