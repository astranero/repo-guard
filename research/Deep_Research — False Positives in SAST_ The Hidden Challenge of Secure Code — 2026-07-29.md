---
title: "False Positives in SAST: The Hidden Challenge of Secure Code Review"
type: source
created: "2026-07-29T17:10:38.501199"
source: "https://saritamukkani.medium.com/false-positives-in-sast-the-hidden-challenge-of-secure-code-review-7d7517a67a83"
word_count: 772
tags: [research-source, web]
anchor_id: "ddb30e8e2"
---
[![Image 1: Saritamukkani](https://miro.medium.com/v2/da:true/resize:fill:32:32/0*q3ZgKFmp20jOKhHk)](https://saritamukkani.medium.com/?source=post_page---byline--7d7517a67a83---------------------------------------)

3 min read

Aug 21, 2025

Press enter or click to view image in full size

![Image 2](https://miro.medium.com/v2/resize:fit:700/0*HgKTxeRMUKpB8oZb)

## Introduction

If you’ve ever worked with **SAST (Static Application Security Testing)** tools like **Checkmarx, SonarQube, or Fortify**, you’ve probably faced this frustration:

You run a scan, the tool flags 500 “issues,” and after hours of triaging you realize… a huge chunk of them are **false positives**.

False positives are one of the biggest pain points in secure code review. They not only waste time but also frustrate developers, reduce trust in security tools, and sometimes cause real vulnerabilities to be ignored.

**In this blog, I’ll break down:**

*   What false positives mean in SAST
*   Why they happen
*   Real-world examples I’ve seen
*   How to reduce them
*   Best practices for developers & security teams

## What Are False Positives in SAST?

A **false positive** happens when a security tool reports a vulnerability that doesn’t actually exist.

**Example:**

A SAST tool flags **SQL Injection** in a line of code where the query is already properly parameterized.

The developer wastes time analyzing and dismissing it, when no actual risk exists.

Think of it like a **smoke alarm that keeps ringing even when there’s no fire**. Eventually, people stop trusting the alarm.

## Why Do False Positives Happen?

SAST tools rely on **static code analysis** — they scan code without executing it. Because of this, they sometimes lack the full context needed to judge if a vulnerability is real.

**Here are common reasons:**

**Lack of runtime context**

SAST doesn’t see how the code executes, only what’s written. Example: It flags input validation issues even if sanitization happens later in the flow.

**Framework complexity**

Modern apps use frameworks like **Spring, Django, React, Node.js** — SAST tools may not fully understand framework-specific functions or libraries.

**Custom sanitization functions**

If a developer wrote a custom “escapeSQL()” function, the tool might not recognize it and still mark queries as unsafe.

**Overly broad rules**

SAST tools sometimes use generic rules like “all dynamic queries = dangerous,” leading to unnecessary alerts.

## Real-World Example

While reviewing a **Java application** with **Checkmarx**, the tool flagged **50+ Cross-Site Scripting (XSS) issues**.

**When I dug deeper, I realized:**

*   All flagged variables were already being passed through a **centralized HTML encoding utility**.
*   No actual XSS risk existed.
*   It took almost **2 hours** to verify and close them as false positives.

This not only slowed down the review but also frustrated developers who felt security was adding “noise” instead of value.

## Why False Positives Are a Big Problem

⚠ **Wasted time** — Security and dev teams spend hours verifying issues that aren’t real.

 ⚠ **Developer frustration** — Too many false alarms, and developers start ignoring tool outputs.

 ⚠ **Reduced trust** — If 70% of findings are false, teams may also ignore the **real vulnerabilities**.

 ⚠ **Delayed releases** — Sorting false positives slows down CI/CD pipelines.

## Get Saritamukkani’s stories in your inbox

Join Medium for free to get updates from this writer.

Remember me for faster sign in

In short: too many false positives = **security fatigue**.

## How to Reduce False Positives

Here are strategies that worked for me:

**1️****Tune the SAST rules**

*   Customize rules to match your frameworks and libraries.
*   Disable overly generic checks.

**2️****Whitelist known sanitization functions**

*   Teach the tool about in-house security functions (e.g., escapeHTML(), sanitizeInput()).

**3️****Use hybrid analysis (SAST + DAST + IAST)**

*   Combine static analysis with **Dynamic Testing** and **Interactive Testing** for better accuracy.

**4️****Prioritize findings by severity & confidence**

*   Focus first on **high-severity, high-confidence** issues.

**5️****Continuous feedback loop**

*   Developers and security teams should regularly update tool configurations to reduce repeated false positives.

## Best Practices for Developers & Security Teams

💡 **For Developers:**

*   Don’t blindly ignore findings. Verify at least once before marking false.
*   Document custom sanitization functions for future reviewers.

💡 **For Security Teams:**

*   Educate devs on how to distinguish false positives from real issues.
*   Provide clear triage guidelines.
*   Track recurring false positives and adjust rules accordingly.

## Final Thoughts

False positives are an **unavoidable reality** of SAST, but they don’t have to cripple your security process. With the right balance of **tool tuning, contextual review, and collaboration between dev and security teams**, you can significantly reduce noise and focus on what really matters: fixing real vulnerabilities.

At the end of the day, a good SAST program isn’t about finding “everything” it’s about finding the **right things**.

What’s your worst experience with false positives in code review? Drop it in the comments — I’d love to hear your stories.