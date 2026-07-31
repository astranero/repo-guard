---
title: "[QA.ST.5] Evaluate runtime security with dynamic application security testing - DevOps Guidance"
type: source
created: "2026-07-29T17:10:36.635725"
source: "https://docs.aws.amazon.com/wellarchitected/latest/devops-guidance/qa.st.5-evaluate-runtime-security-with-dynamic-application-security-testing.html"
word_count: 362
tags: [research-source, web]
anchor_id: "de43a83a9"
---
[QA.ST.5] Evaluate runtime security with dynamic application security testing - DevOps Guidance
View a markdown version of this page
[QA.ST.5] Evaluate runtime security with dynamic application security testing - DevOps Guidance
Documentation
AWS Well-Architected
AWS Well-Architected
[QA.ST.5] Evaluate runtime security with dynamic application security testing
Category:
FOUNDATIONAL
While other forms of security testing identifies potential vulnerabilities in code
        that hasn't been run, dynamic application security testing (DAST) detects vulnerabilities in
        a running application. DAST works by simulating real-world attacks to identify potential
        security flaws while the application is running, enabling uncovering vulnerabilities that
        may not be detectable through static testing. By proactively uncovering security weaknesses
        during runtime, DAST reduces the likelihood of vulnerabilities being exploited in production
        environments.
Begin by choosing a DAST tool that offers broad vulnerability coverage, including
        recognition of threats listed in the
OWASP Top 10
. When selecting a tool, verify that it can integrate seamlessly with
        your existing toolsets, authentication mechanisms, and protocols used by your systems. With
        DAST, false positive rates are generally lower than other forms of security testing since it
        actively exploits known vulnerabilities. Still, pay attention to false positive rates and
        the tool's ability to provide actionable insights. False positives can erode developer trust
        in security testing while detracting from genuine threats and consuming unnecessary
        resources.
Related information:
Security
                in every stage of the CI/CD pipeline: DAST
Building
                end-to-end AWS DevSecOps CI/CD pipeline with open source
                SCA, SAST and DAST tools
Javascript is disabled or is unavailable in your browser.
To use the Amazon Web Services Documentation, Javascript must be enabled. Please refer to your browser's Help pages for instructions.
Document Conventions
[QA.ST.4] Enhance source code security with static application security testing
[QA.ST.6] Validate third-party components using software composition analysis
Did this page help you? - Yes
Thanks for letting us know we're doing a good job!
If you've got a moment, please tell us what we did right so we can do more of it.
Did this page help you? - No
Thanks for letting us know this page needs work. We're sorry we let you down.
If you've got a moment, please tell us how we can make the documentation better.