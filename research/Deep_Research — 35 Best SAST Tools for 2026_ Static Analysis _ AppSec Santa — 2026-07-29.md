---
title: "35 Best SAST Tools for 2026: Static Analysis | AppSec Santa"
type: source
created: "2026-07-29T17:10:28.182833"
source: "https://appsecsanta.com/sast-tools"
word_count: 5772
tags: [research-source, web]
anchor_id: "dbe83f09a"
---
**SAST tools are static application security testing scanners that analyze source code, bytecode, or compiled binaries for security vulnerabilities before the application runs.** They catch SQL injection, cross-site scripting, hardcoded secrets, and insecure deserialization during development, when a fix costs a fraction of what it does in production.

Over a decade in application security, I sat on both sides of the SAST deal — the vendor demo and the buyer’s shortlist. The pitch is always “we find more, with fewer false positives.”

What actually decides the purchase is narrower: does the scanner understand your stack, does it fit your pipeline, and does your team trust the findings enough to fix them?

This page tracks every actively maintained SAST tool across two license tiers — [free open-source](https://appsecsanta.com/sast-tools/open-source-sast-tools) and commercial — and goes deep on twelve picks. SAST is one layer of [application security](https://appsecsanta.com/application-security) ; pair it with [DAST](https://appsecsanta.com/dast-tools) and [SCA](https://appsecsanta.com/sca-tools) for full coverage.

My five headline picks, by buyer profile: **[Semgrep CE](https://appsecsanta.com/semgrep)**(best free scanner), **[Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast)**(best developer experience), **[Checkmarx One](https://appsecsanta.com/checkmarx)**(best enterprise platform), **[Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast)**(best for binary and legacy), and **[CodeQL](https://appsecsanta.com/github-codeql)**(best for GitHub-native teams). No vendor paid to appear here.

Do you actually need one? If your team ships code that touches user input, money, PII, or auth, yes — the only question is whether you start with a free scanner today or a compliance-grade platform next quarter.

A free scanner like [Semgrep CE](https://appsecsanta.com/semgrep) installs in minutes, while [PCI DSS, SOC 2, and HIPAA](https://appsecsanta.com/sast-tools/enterprise-sast-tools) audits expect documented code-level vulnerability management.

## The 35 best SAST tools (2026)

Here is how all 35 active SAST tools compare at a glance, grouped by license — free and open-source, freemium, and commercial. Two older tools (Bearer, Reshift) have been acquired or discontinued and are listed separately.

| Tool | License | Languages | Standout |
| --- | --- | --- | --- |
| Free / Open Source (14) |
| [Bandit](https://appsecsanta.com/bandit) | Free (OSS) | Python | Python-specific security checks |
| [Betterleaks](https://appsecsanta.com/betterleaks) | Free (OSS) | Secrets (multi-language) | Gitleaks successor with live secret validation via CEL |
| [Brakeman](https://appsecsanta.com/brakeman) | Free (OSS) | Ruby on Rails | Deep Rails framework awareness |
| [DeepAudit](https://appsecsanta.com/deepaudit) | Free (OSS) | Multi-language via LLM analysis | Multi-agent audit with Docker sandbox PoC verification |
| [detect-secrets](https://appsecsanta.com/detect-secrets) | Free (OSS) | Secrets (multi-language) | Yelp's baseline approach prevents new secrets while grandfathering existing |
| [GitHub CodeQL](https://appsecsanta.com/github-codeql) | Free for public repos | Java, Py, JS/TS, C#, Go, C/C++, Ruby, Swift, Kotlin, Rust | Semantic code queries; free for public GitHub repos |
| [Gitleaks](https://appsecsanta.com/gitleaks) | Free (OSS) | Secrets (multi-language) | Popular git-history secret scanner with SARIF + JUnit reporting |
| [gosec](https://appsecsanta.com/gosec) | Free (OSS) | Go | Go security checker with AI-powered fix suggestions |
| [Graudit](https://appsecsanta.com/graudit) | Free (OSS) | PHP, Python, Perl, C, ASP, JSP | Lightweight grep-based auditing with custom signatures |
| [Horusec](https://appsecsanta.com/horusec)UNMAINTAINED | Free (OSS) | 18+ langs incl. Java, Go, Py, K8s | No release since June 2022; commits ended August 2023 |
| [Infer](https://appsecsanta.com/infer) | Free (OSS) | Java, C, C++, Obj-C, Erlang, Hack | Meta's inter-procedural analyzer for null derefs and memory leaks |
| [Kingfisher](https://appsecsanta.com/kingfisher) | Free (OSS) | Secrets (16 langs via Tree-sitter) | MongoDB's Rust scanner with live validation, Access Map blast-radius, and direct revocation |
| [nodejsscan](https://appsecsanta.com/nodejsscan) | Free (OSS) | Node.js, JavaScript | Node.js scanner with web UI and fix guidance |
| [OpenGrep](https://appsecsanta.com/opengrep) | Free (OSS) | 30+ langs incl. Py, Java, Go, TS, Rust | Community Semgrep fork restoring taint analysis + Windows support |
| [PHPStan](https://appsecsanta.com/phpstan) | Free (OSS) | PHP | PHP static analysis with 10 progressive strictness levels |
| [PMD](https://appsecsanta.com/pmd) | Free (OSS) | Java, JS, Apex, Kotlin, Swift, Scala | 400+ rules; includes CPD for duplicate detection |
| [Psalm](https://appsecsanta.com/psalm) | Free (OSS) | PHP | Vimeo's PHP type checker with built-in taint analysis |
| [Semgrep](https://appsecsanta.com/semgrep) | Free CE + Comm. | C#, Go, Java, JS, Py, Ruby, Scala, TS | Custom rules + secrets + SCA; strong dev-first workflow |
| [SonarLint](https://appsecsanta.com/sonarlint) | Free (OSS) | 20+ langs in IDE | Real-time IDE analysis for VS Code, IntelliJ, Eclipse, Visual Studio |
| [SpotBugs](https://appsecsanta.com/spotbugs) | Free (OSS) | Java, Kotlin, Groovy, Scala | FindBugs successor; Find Security Bugs plugin (144 vuln types) |
| [Trufflehog](https://appsecsanta.com/trufflehog) | Free (OSS) | Secrets (multi-language) | Scans and verifies 800+ secret types across Git, S3, Slack, wikis |
|  |
| Commercial (20) |
| [Aikido Security](https://appsecsanta.com/aikido) | Commercial (free tier) | JS/TS, Python, Go, Ruby, PHP, Java | All-in-one platform; SAST bundled with SCA, DAST, IaC, and secrets; AutoTriage noise reduction |
| [Checkmarx One](https://appsecsanta.com/checkmarx) | Commercial | 35+ incl. Java, JS, Python, Swift, Go | Unified SAST + SCA + supply chain platform |
| [Codacy](https://appsecsanta.com/codacy) | Commercial | 40+ incl. Python, Java, JS, Go, Rust | 40+ langs with AI code protection; free for open-source |
| [Contrast Scan](https://appsecsanta.com/contrast-security#contrast-scan-sast) | Commercial | Java, JS, .NET, Py, Go, PHP, Kotlin | Runtime-informed testing (ADR); Application Detection & Response |
| [Corgea](https://appsecsanta.com/corgea) | Commercial | 20+ langs | AI-native SAST with auto-fix (BLAST engine); YC-backed |
| [Coverity (Black Duck)](https://appsecsanta.com/coverity)Leader | Commercial | 22+ incl. C/C++, Java, C#, Go, Kotlin | Deep C/C++ analysis; now under Black Duck (ex-Synopsys) |
| [DeepSource](https://appsecsanta.com/deepsource) | Commercial | Python, Java, Go, JS/TS, Rust, Ruby, PHP | AI-powered SAST with Autofix AI; free tier for open-source |
| [Endor Labs](https://appsecsanta.com/endor-labs) | Commercial | Multi-language (AI-native) | AI-native SAST inside a reachability-first SCA platform |
| [GitLab SAST](https://appsecsanta.com/gitlab-sast) | Commercial | Java, JS/TS, Py, Go, C#, C/C++, Ruby | Built into GitLab CI; Advanced SAST (cross-file taint) in Ultimate |
| [HCL AppScan (SAST)](https://appsecsanta.com/hcl-appscan) | Commercial | 34 langs incl. Dart, Vue.js, React | AppScan 360° 2.0 (2025) with AI-assisted testing |
| [Kiuwan](https://appsecsanta.com/kiuwan) | Commercial | 30+ incl. COBOL, Scala, Kotlin | Quality + security combined; owned by Idera |
| [Klocwork](https://appsecsanta.com/klocwork) | Commercial | C, C++, C#, Java, JS, Py, Kotlin | Advanced C/C++ & embedded analysis |
| [Mend SAST](https://appsecsanta.com/mend#mend-sast)NEW | Commercial | 25+ langs | Agentic SAST with AI-powered fixes |
| [OpenText Fortify SCA](https://appsecsanta.com/fortify-static-code-analyzer) | Commercial | 44+ incl. COBOL, ABAP, Fortran | Widest legacy language support (ex-Micro Focus) |
| [Parasoft](https://appsecsanta.com/parasoft) | Commercial | C/C++, Java, .NET | Compliance-first: DO-178C, ISO 26262, MISRA, IEC 62304 |
| [PT Application Inspector](https://appsecsanta.com/pt-application-inspector) | Commercial | Java, C#, PHP, JS/TS, Py, Go, C/C++, Kotlin, Swift | SAST+DAST+IAST+SCA with automatic exploit verification |
| [Qodana (JetBrains)](https://appsecsanta.com/qodana) | Commercial | Java, Kotlin, PHP, Py, JS/TS, C#, Go, C/C++ | JetBrains IDE inspections brought to CI/CD pipelines |
| [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast) | Commercial | JS, Java, .NET, Py, Go, Swift, PHP | AI-powered, dev-first with real-time IDE feedback |
| [SonarQube](https://appsecsanta.com/sonarqube) | Commercial | 35+ incl. COBOL, Apex, PL/I, RPG | Massive community; CI/CD quality gates |
| [Veracode Static Analysis](https://appsecsanta.com/veracode#veracode-static-analysis-sast) | Commercial | Java, .NET, C/C++, JS, Py, COBOL, RPG | Binary analysis, no source code needed; 100+ languages supported |
| [ZeroPath](https://appsecsanta.com/zeropath)NEW | Commercial | Multi-language (AI-based) | AI-native SAST; finds business logic flaws + auto-fixes; RSAC 2026 Innovation Sandbox Top 10 |
| Discontinued / Acquired (2) |
| [Bearer](https://appsecsanta.com/cycode)ACQUIRED | Was Open Source | JS/TS, Ruby, Java, PHP, Go, Py | Data-first SAST with privacy scanning; acquired by Cycode |
| [Reshift](https://appsecsanta.com/reshift)DEFUNCT | Was Open Source | Node.js | Company defunct; website no longer active |

Below the table I go deep on twelve picks that cover the main jobs — free CI scanning, developer-first workflows, enterprise compliance, legacy languages, and the AI-native newcomers. They are listed alphabetically, not by rank.

### 1. [Checkmarx One](https://appsecsanta.com/checkmarx) — Best for enterprise compliance and ASPM correlation

![Image 1: Checkmarx One SAST results screen listing detected vulnerabilities with severity, query name, source file, and status columns for triage.](https://appsecsanta.com/images/tools/checkmarx/sast-results.webp)

Checkmarx One SAST results grouped by severity and vulnerability query.

Checkmarx One folds SAST, SCA, IaC, and DAST into one platform with **cross-file taint analysis across 35+ languages** and compliance dashboards mapped to PCI DSS, SOC 2, and HIPAA. It is built for security teams managing many repositories under audit, not solo developers. Findings correlate across scanners, so you triage one risk instead of four separate alerts.

Pricing is quote-only, and the platform takes real setup effort before it earns its keep.

*   **License:** Commercial
*   **Languages:** 35+ including Java, JavaScript, Python, Swift, Go
*   **Engine:** Cross-file taint analysis with ASPM correlation
*   **Deployment:** SaaS or self-managed

### 2. [Codacy](https://appsecsanta.com/codacy) — Best for multi-language PR gating

![Image 2: Codacy security and risk management findings list showing each issue's severity, description, affected file, and detection date in a sortable table.](https://appsecsanta.com/images/tools/codacy/security-findings-list.webp)

Codacy's security and risk-management view listing findings by severity and file.

Codacy runs security and code-quality checks on **every pull request across 40+ languages**, posting findings as inline annotations developers see in review. It is free for open-source and layers AI code protection on top of established analyzers. The appeal is one gate for both quality and security rather than two separate tools.

Its taint analysis is shallower than dedicated enterprise engines, so deep cross-file data flow is not its strength.

*   **License:** Commercial (free for open-source)
*   **Languages:** 40+ including Python, Java, JavaScript, Go, Rust
*   **Engine:** Aggregated analyzers plus AI code protection
*   **Deployment:** SaaS or self-hosted

### 3. [CodeQL (GitHub)](https://appsecsanta.com/github-codeql) — Best for GitHub-native semantic analysis

![Image 3: GitHub code scanning alert from CodeQL showing a cross-site scripting vulnerability with the tainted data flow path highlighted across the source code.](https://appsecsanta.com/images/tools/github-codeql/codeql-xss-detection.webp)

A CodeQL code-scanning alert tracing an XSS data-flow path in GitHub.

CodeQL compiles your code into a queryable database so you can **trace tainted data across functions and files**, catching multi-step vulnerabilities pattern matchers miss. It runs as a native GitHub Actions workflow and is free for public repositories. For teams already on GitHub, setup is close to zero.

Writing custom QL queries has a real learning curve, and private repos require paid GitHub Advanced Security.

*   **License:** Free for public repos / GitHub Advanced Security for private
*   **Languages:** Java, Python, JS/TS, C#, Go, C/C++, Ruby, Swift, Kotlin, Rust
*   **Engine:** Semantic query engine (code compiled to a database)
*   **Deployment:** GitHub Actions or CLI

### 4. [Corgea](https://appsecsanta.com/corgea) — Best for AI-native auto-fix

![Image 4: Corgea auto-fix diff view showing the vulnerable code on one side and the AI-generated patched code on the other, with removed and added lines highlighted.](https://appsecsanta.com/images/tools/corgea/autofix-diff-view.webp)

Corgea's auto-fix diff — vulnerable code beside the AI-generated patch.

Corgea is an AI-native scanner whose **BLAST engine writes the fix, not just the finding**, generating patch diffs across 20+ languages. The YC-backed product targets teams drowning in findings nobody has time to remediate. It leans on model reasoning to flag business-logic issues rule scanners struggle with.

It is a newer, smaller vendor, and AI-driven detection is harder to audit than explicit rules.

*   **License:** Commercial
*   **Languages:** 20+
*   **Engine:** AI/LLM detection with automated fix generation
*   **Deployment:** SaaS

### 5. [Coverity (Black Duck)](https://appsecsanta.com/coverity) — Best for safety-critical C and C++

![Image 5: Black Duck Polaris dashboard showing Coverity static analysis results with issue counts by severity, project breakdown, and trend charts.](https://appsecsanta.com/images/tools/coverity/polaris-dashboard.webp)

Coverity findings in the Black Duck Polaris dashboard, grouped by severity and project.

Coverity does **deep inter-procedural analysis for C/C++, Java, C#, and 22+ languages**, with the memory-safety and concurrency depth automotive, aerospace, and embedded teams need. It maps to MISRA, AUTOSAR, and ISO 26262. It moved from Synopsys to the independent Black Duck in 2024.

Deep scans run from tens of minutes to hours, and pricing is enterprise quote-only.

*   **License:** Commercial
*   **Languages:** 22+ including C/C++, Java, C#, Go, Kotlin
*   **Engine:** Inter-procedural data-flow analysis
*   **Deployment:** Self-hosted or Polaris SaaS

### 6. [Endor Labs](https://appsecsanta.com/endor-labs) — Best for cutting noise with reachability

![Image 6: Endor Labs projects dashboard listing scanned repositories with finding counts, reachability indicators, and risk scores per project.](https://appsecsanta.com/images/tools/endor-labs/projects-dashboard.webp)

Endor Labs' projects dashboard with per-repository findings and reachability context.

Endor Labs runs AI-native SAST inside a reachability-first platform that **filters findings down to the code paths actually reached at runtime**. That context strips out the false-positive volume that buries most scanners. Its core strength is dependency reachability, with SAST as a newer complement.

SAST is younger here than its dependency engine, and its canonical home on this site is [SCA](https://appsecsanta.com/sca-tools) .

*   **License:** Commercial
*   **Languages:** Multi-language (AI-native)
*   **Engine:** AI-native detection with reachability analysis
*   **Deployment:** SaaS

### 7. [GitLab SAST](https://appsecsanta.com/gitlab-sast) — Best for GitLab-native pipelines

![Image 7: GitLab vulnerability report showing SAST findings counted by severity with a filterable table of each detected issue, status, and report type.](https://appsecsanta.com/images/tools/gitlab-sast/vulnerability-report.webp)

GitLab's vulnerability report aggregating SAST findings by severity.

GitLab SAST ships inside GitLab CI on **every tier with no external scanner to wire up**, covering Java, JavaScript, Python, Go, C#, and more via bundled analyzers. Advanced SAST adds cross-file taint tracking on the Ultimate tier. If your pipeline already lives in GitLab, this is the lowest-friction option.

Cross-file taint analysis is gated behind Ultimate, and it only makes sense if you are already on GitLab.

*   **License:** Included with GitLab (Advanced SAST requires Ultimate)
*   **Languages:** Java, JS/TS, Python, Go, C#, C/C++, Ruby
*   **Engine:** Bundled analyzers plus Advanced SAST (cross-file taint)
*   **Deployment:** GitLab CI (SaaS or self-managed)

### 8. [OpenText Fortify](https://appsecsanta.com/fortify-static-code-analyzer) — Best for legacy languages and regulated enterprises

![Image 8: OpenText Fortify Audit Workbench showing a list of static analysis findings with severity, category, and the source code pane highlighting the flagged line.](https://appsecsanta.com/images/tools/fortify-static-code-analyzer/audit-workbench-findings.webp)

Fortify Audit Workbench triaging findings against the source code pane.

Fortify covers **44+ languages including COBOL, ABAP, and Fortran**, the widest legacy support of any scanner, with inter-procedural taint analysis and mature compliance reporting. It is the default in finance, defense, and government codebases. It moved from Micro Focus to OpenText in 2023.

The UX feels dated, deep scans are slow, and licensing is enterprise quote-only.

*   **License:** Commercial
*   **Languages:** 44+ including COBOL, ABAP, Fortran
*   **Engine:** Inter-procedural taint analysis
*   **Deployment:** Self-hosted or Fortify on Demand SaaS

### 9. [Semgrep](https://appsecsanta.com/semgrep) — Best free, developer-first scanner

![Image 9: Semgrep findings view listing detected issues with rule name, severity, file path, and matched code snippet for each finding.](https://appsecsanta.com/images/tools/semgrep/findings.webp)

Semgrep's findings view with rule name, severity, and the matched code per issue.

Semgrep CE is free, covers 30+ languages, and lets you **write custom rules in a syntax that mirrors the code itself**, so security engineers skip the query-DSL learning curve. It scans an average project in seconds, which makes it practical as a pre-commit hook. Semgrep Pro adds cross-file taint analysis and AI-assisted triage.

The free Community Edition does intra-file taint only — cross-file data flow needs the paid Pro tier.

*   **License:** Free CE plus Commercial
*   **Languages:** 30+ including C#, Go, Java, JS, Python, Ruby, Scala, TS
*   **Engine:** Pattern matching plus taint analysis (Pro)
*   **Deployment:** CLI/CI self-hosted or SaaS

### 10. [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast) — Best developer experience

![Image 10: Snyk Code analysis showing a detected SQL injection finding with the vulnerable data flow and an AI-suggested fix in the side panel.](https://appsecsanta.com/images/tools/snyk/code-analysis.webp)

Snyk Code flagging an injection finding with its data flow and suggested fix.

Snyk Code’s DeepCode AI engine delivers **real-time findings inside the IDE with one-click fix suggestions**, trained on millions of open-source commits to keep noise down. It covers JavaScript, Java, .NET, Python, Go, Swift, and PHP, and posts PR annotations in the review flow. Developer adoption is its clearest advantage.

It is commercial, and the free tier caps how many tests you can run each month.

*   **License:** Commercial (limited free tier)
*   **Languages:** JavaScript, Java, .NET, Python, Go, Swift, PHP
*   **Engine:** DeepCode AI plus data-flow analysis
*   **Deployment:** SaaS with IDE plugins

### 11. [SonarQube](https://appsecsanta.com/sonarqube) — Best for code quality and security in one gate

![Image 11: SonarQube issues page showing a detected vulnerability with the affected code, issue severity, rule description, and remediation guidance panel.](https://appsecsanta.com/images/tools/sonarqube/issues-page.webp)

SonarQube's issues view pairing a finding with its code and remediation guidance.

SonarQube grew from a code-quality platform into SAST, covering **35+ languages with CI/CD quality gates** that block merges on new security hotspots. Community Build is free across 25 languages; commercial editions add taint analysis plus branch and pull-request scanning. Its huge install base means most teams already know the dashboard.

Deep taint analysis and PR/branch analysis are reserved for the paid editions.

*   **License:** Free CE (LGPL) plus Commercial
*   **Languages:** 35+ including COBOL, Apex, PL/I, RPG
*   **Engine:** Rule engine plus taint analysis (commercial editions)
*   **Deployment:** Self-hosted or SonarQube Cloud

### 12. [Veracode Static Analysis](https://appsecsanta.com/veracode#veracode-static-analysis-sast) — Best for binary analysis and compliance at scale

![Image 12: Veracode static analysis results table listing flaws by severity and CWE category with affected module and remediation status columns.](https://appsecsanta.com/images/tools/veracode/sast-result.webp)

Veracode static analysis results grouped by severity and CWE category.

Veracode scans **compiled bytecode with no source code required**, spanning 100+ languages and frameworks including COBOL and RPG — useful for auditing third-party code. Its Pipeline Scan publishes a 90-second median for CI/CD, and the platform centralizes policy across hundreds of teams. Compliance reporting is a core strength.

It is SaaS-only with an upload-and-scan model, and pricing is enterprise quote-only.

*   **License:** Commercial
*   **Languages:** 100+ languages and frameworks including COBOL, RPG
*   **Engine:** Whole-program binary/bytecode static analysis
*   **Deployment:** SaaS

## Best SAST tools by language

The single most important filter is whether a scanner understands your stack — a generic multi-language tool misses the Spring or Rails idioms that decide whether a pattern is actually exploitable. Here is the best free and commercial pick per language.

| Language | Best Free SAST Tool | Best Commercial SAST Tool | Why |
| --- | --- | --- | --- |
| Java | [SpotBugs](https://appsecsanta.com/spotbugs) + [PMD](https://appsecsanta.com/pmd) | [Checkmarx](https://appsecsanta.com/checkmarx), [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) | SpotBugs' Find Security Bugs plugin covers 144 vulnerability types for Java/Kotlin. PMD adds 400+ code quality rules. Checkmarx and Fortify offer deep cross-file taint analysis for enterprise Java apps. |
| Python | [Bandit](https://appsecsanta.com/bandit) | [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast), [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast) | Bandit is purpose-built for Python with 47 security checks including Django and Flask patterns. Snyk Code adds AI-powered fix suggestions with real-time IDE feedback. |
| JavaScript / TypeScript | [Semgrep CE](https://appsecsanta.com/semgrep), [nodejsscan](https://appsecsanta.com/nodejsscan) | [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast), [Checkmarx](https://appsecsanta.com/checkmarx) | Semgrep CE handles JS/TS with custom rules. nodejsscan is Node.js-specific with Express and Koa framework awareness. Snyk Code and Checkmarx cover React, Angular, and Vue patterns. |
| Go | [gosec](https://appsecsanta.com/gosec) | [Coverity](https://appsecsanta.com/coverity), [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast) | gosec is the standard Go security linter — lightweight, fast, integrates with golangci-lint. Coverity adds deep inter-procedural analysis for larger Go codebases. |
| Ruby on Rails | [Brakeman](https://appsecsanta.com/brakeman) | [Checkmarx](https://appsecsanta.com/checkmarx) | Brakeman is the gold standard for Rails security — it understands routing, ActiveRecord, and ERB templates deeply. Hard to beat even with commercial tools for Rails-specific scanning. |
| C / C++ | [Infer](https://appsecsanta.com/infer), [Semgrep CE](https://appsecsanta.com/semgrep) | [Coverity](https://appsecsanta.com/coverity), [Klocwork](https://appsecsanta.com/klocwork), [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) | C/C++ is where commercial SAST tools justify their cost. Coverity and Klocwork have the deepest memory safety, concurrency, and buffer overflow analysis. Infer (Meta) is the strongest free option for null pointer and memory leak detection. |
| C# / .NET | [Semgrep CE](https://appsecsanta.com/semgrep), [SonarQube CE](https://appsecsanta.com/sonarqube) | [Checkmarx](https://appsecsanta.com/checkmarx), [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast) | Semgrep CE added C# support with framework-aware rules. SonarQube CE covers .NET with quality gates. Checkmarx and Veracode offer deep ASP.NET and Entity Framework analysis. |
| Multi-language | [Semgrep CE](https://appsecsanta.com/semgrep), [CodeQL](https://appsecsanta.com/github-codeql) | [Checkmarx](https://appsecsanta.com/checkmarx) (35+), [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast) (100+ with frameworks), [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) (44+) | For polyglot codebases, Semgrep CE (30+ languages) and CodeQL (12 with deep semantic analysis) are the best free options. Veracode leads in commercial breadth with 100+ languages and frameworks combined. |
| Legacy (COBOL, RPG, ABAP) | — | [Fortify](https://appsecsanta.com/fortify-static-code-analyzer), [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast), [Kiuwan](https://appsecsanta.com/kiuwan) | No free SAST tools cover COBOL, ABAP, or RPG. Fortify (44+ languages) has the widest legacy support. Veracode scans compiled bytecode without requiring source code access. |

If you run one primary language, start with the dedicated free tool — [Brakeman](https://appsecsanta.com/brakeman) for Rails or [Bandit](https://appsecsanta.com/bandit) for Python beat generic scanners on framework coverage. For polyglot teams, [Semgrep CE](https://appsecsanta.com/semgrep) (30+ languages) or [CodeQL](https://appsecsanta.com/github-codeql) on GitHub is the practical base, with language-specific tools layered on where depth matters.

Each major language has a dedicated shortlist: [Python](https://appsecsanta.com/sast-tools/sast-tools-for-python) , [JavaScript/TypeScript](https://appsecsanta.com/sast-tools/sast-tools-for-javascript) , [Java](https://appsecsanta.com/sast-tools/sast-tools-for-java) , [Go](https://appsecsanta.com/sast-tools/sast-tools-for-go) , [C#/.NET](https://appsecsanta.com/sast-tools/sast-tools-for-csharp) , and [PHP](https://appsecsanta.com/sast-tools/sast-tools-for-php) .

## What Are the Major SAST Market Changes?

The SAST market consolidated hard over the last few years, and who owns your scanner matters when you are signing a multi-year contract.

*   **Synopsys → Black Duck (2024).** Synopsys sold its software-integrity business — including [Coverity](https://appsecsanta.com/coverity) — to private equity; it now operates as the independent Black Duck Software.
*   **Micro Focus Fortify → OpenText (2023).**[OpenText Fortify](https://appsecsanta.com/fortify-static-code-analyzer) changed hands when OpenText absorbed Micro Focus, putting the widest legacy-language scanner under new ownership.
*   **IBM AppScan → HCL.**[HCL AppScan](https://appsecsanta.com/hcl-appscan) spun out of IBM and now ships as AppScan 360°, with AI-assisted testing added in its 2025 release.
*   **Bearer → Cycode (2024).** The open-source Bearer scanner was acquired by [Cycode](https://appsecsanta.com/cycode) and folded into its ASPM platform; the standalone project is no longer maintained.
*   **Checkmarx → Hellman & Friedman.** A private-equity majority stake reset [Checkmarx](https://appsecsanta.com/checkmarx) as a platform play rather than a point SAST tool.

The second shift is the AI-native wave. A new tier of scanners — [Corgea](https://appsecsanta.com/corgea) , [ZeroPath](https://appsecsanta.com/zeropath) , [Mend SAST](https://appsecsanta.com/mend) , and [Endor Labs](https://appsecsanta.com/endor-labs) — uses model reasoning as the detection engine, not just a triage layer, and several now write the fix as a patch.

That matters because AI also writes a growing share of the code being scanned, and it does not write secure code by default. NYU’s 2021 study found roughly 40% of Copilot suggestions vulnerable on security-sensitive prompts ([Pearce et al.](https://arxiv.org/abs/2108.09293) ), and Stanford’s 2023 study found developers using AI assistants shipped less secure code ([Perry et al.](https://arxiv.org/abs/2211.03622) ).

## How I evaluate SAST tools

I compare SAST tools on publicly verifiable signals — vendor documentation, [OWASP Benchmark v1.2](https://owasp.org/www-project-benchmark/) scores, vendor-published false-positive and scan-time numbers, GitHub release history, and customer case studies. No vendor pays to appear, and I do not publish per-tool numeric scores.

I do not run my own fixed-corpus false-positive benchmark. Those numbers are published by vendors and the OWASP Benchmark project, and I cite them directly when I reference a specific figure.

The rubric below is the lens I apply — what I weigh and why. Detection quality carries the most weight because false positives kill adoption faster than anything else.

| Criterion | Weight | Max Score | What I Look At |
| --- | --- | --- | --- |
| Detection quality (taint depth) | 30% | 30 pts | Documented engine architecture (intra-file vs. cross-file vs. inter-procedural); second-order injection coverage; OWASP Benchmark v1.2 results where published |
| False positive rate | 25% | 25 pts | Vendor-published FP benchmarks (Cycode, Veracode), OWASP Benchmark v1.2 scores, and customer-reported noise levels in support forums |
| Language and framework coverage | 20% | 20 pts | Language count from vendor docs; framework-specific rule depth (Rails, Spring, Django, React); legacy language support |
| CI/CD speed | 10% | 10 pts | Vendor-published scan times and customer case studies; incremental scan support; pipeline integration complexity |
| Developer experience | 10% | 10 pts | IDE integration; fix suggestion quality; PR annotation support; onboarding time for a new project |
| Compliance and audit trails | 5% | 5 pts | SARIF export; suppression history logging; PCI DSS / SOC 2 / HIPAA / MISRA report templates |

Three patterns hold across the 35 tools I track.

**False-positive rates span an order of magnitude.**[Cycode](https://appsecsanta.com/cycode) reports 2.1% on the OWASP Benchmark, while pattern-only scanners without custom rules land at 20–40% on framework-heavy code. Re-test on your own stack — a scanner at 5% on Spring Boot can hit 25% on Django, so [tuning rules](https://appsecsanta.com/sast-tools/reducing-sast-false-positives) matters more than the headline number.

**Scan-time spread is even wider.** Lightweight scanners finish a 100K-LOC project in seconds; deep commercial engines like [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) and [Coverity](https://appsecsanta.com/coverity) run minutes to hours. PR-blocking gates need sub-five-minute scans, or developers disable them.

**Cross-file taint tracking is the commercial moat.** Only a handful — [Semgrep Pro](https://appsecsanta.com/semgrep) , [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast) , [CodeQL](https://appsecsanta.com/github-codeql) , [Checkmarx](https://appsecsanta.com/checkmarx) , [Coverity](https://appsecsanta.com/coverity) , [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) , [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast) , and [Infer](https://appsecsanta.com/infer) — trace tainted data across files. If your threat model includes second-order injection where source and sink live in different files, intra-procedural scanners are not enough.

## What do SAST tools cost?

SAST pricing splits into three tiers, and the jump between them is where most budgets get decided.

Free open-source scanners — [Semgrep CE](https://appsecsanta.com/semgrep) , [Bandit](https://appsecsanta.com/bandit) , [SonarQube CE](https://appsecsanta.com/sonarqube) , and [CodeQL](https://appsecsanta.com/github-codeql) for public repos — cost nothing in license. The trade is setup and tuning time instead of a price tag.

Freemium tools add a paid tier once you pass a usage cap or need team features. The free tier is real but bounded.

Commercial platforms are almost always quote-only — [Checkmarx](https://appsecsanta.com/checkmarx) , [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast) , [Coverity](https://appsecsanta.com/coverity) , and [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) publish no public price because the number is negotiated per deal.

What drives that quote? Mostly four factors:

*   **Scale** — how many developers or applications you cover
*   **Languages** — legacy COBOL, ABAP, and RPG support costs more
*   **Compliance** — audit trails and PCI DSS / SOC 2 / HIPAA reporting add to the price
*   **Analysis depth** — cross-file taint and deep scans cost more than pattern matching

A team under 50 developers rarely needs to pay for SAST at all. A regulated enterprise past 500K lines is paying for the compliance dashboards and support as much as the scanning itself.

I do not publish specific prices for tools whose vendors keep them behind a sales call.

## The bottom line

Match your situation to one row. If you span two, lean toward the harder constraint — compliance always beats convenience.

| Your situation | Pick | Why |
| --- | --- | --- |
| Startup, <50 devs | [Semgrep CE](https://appsecsanta.com/semgrep) + [CodeQL](https://appsecsanta.com/github-codeql) | Free and multi-language, GitHub Actions in 10 minutes; CodeQL adds free semantic analysis on public repos |
| Enterprise with legacy code | [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) or [Checkmarx One](https://appsecsanta.com/checkmarx) | 44+ / 35+ languages, COBOL/ABAP/Fortran coverage, ASPM correlation |
| Already on GitHub | [CodeQL](https://appsecsanta.com/github-codeql) | Free for public repos, native Actions, 12 languages with semantic analysis. [Snyk vs GHAS](https://appsecsanta.com/sast-tools/snyk-vs-github-advanced-security) if private |
| Developer buy-in is the bottleneck | [Snyk Code](https://appsecsanta.com/snyk#snyk-code-sast) | Real-time IDE feedback, AI fix suggestions, PR annotations inside the review flow |
| Compliance audit (PCI DSS / SOC 2 / HIPAA) | [Checkmarx One](https://appsecsanta.com/checkmarx) or [Fortify](https://appsecsanta.com/fortify-static-code-analyzer) | OOTB compliance report templates; PCI DSS 4.0 §6.2.4 and §6.3.2 require this kind of mapping |
| Safety-critical C / C++ (auto, aero, embedded) | [Coverity](https://appsecsanta.com/coverity) or [Klocwork](https://appsecsanta.com/klocwork) | Deep inter-procedural analysis; MISRA, AUTOSAR C++14, ISO 26262, DISA STIG mapping |
| Python-only stack | [Bandit](https://appsecsanta.com/bandit) + [Semgrep CE](https://appsecsanta.com/semgrep) | 47 built-in checks for Django/Flask, plus cross-framework custom rules |
| Ruby on Rails monolith | [Brakeman](https://appsecsanta.com/brakeman) | Only deep Rails-aware free SAST; no commercial competitor for Rails-specific patterns |
| Need binary analysis (no source) | [Veracode](https://appsecsanta.com/veracode#veracode-static-analysis-sast) | Scans compiled bytecode across 100+ languages and frameworks without source access |

A few rules of thumb from the buyer’s seat:

*   **Under 50 developers on mainstream languages?** A free stack of [Semgrep CE](https://appsecsanta.com/semgrep) and [SonarQube CE](https://appsecsanta.com/sonarqube) covers most codebases at zero license cost — add [CodeQL](https://appsecsanta.com/github-codeql) on GitHub, or a language-specific scanner like [Bandit](https://appsecsanta.com/bandit) for Python depth. The [open-source SAST guide](https://appsecsanta.com/sast-tools/open-source-sast-tools) ranks these in depth.
*   **Regulated, legacy, or 100K+ LOC?** The commercial tier earns its price on cross-file taint, compliance dashboards, and COBOL/ABAP coverage. The [enterprise SAST guide](https://appsecsanta.com/sast-tools/enterprise-sast-tools) covers that shortlist.
*   **Drowning in false positives?** That is a tuning problem before it is a tool problem — see [reducing SAST false positives](https://appsecsanta.com/sast-tools/reducing-sast-false-positives) .

Whatever you pick, SAST is one layer. It finds code-level flaws but misses runtime and configuration issues ([DAST](https://appsecsanta.com/dast-tools) ) and vulnerable dependencies ([SCA](https://appsecsanta.com/sca-tools) ) — see how the three compare in [SAST vs DAST vs IAST](https://appsecsanta.com/application-security/sast-vs-dast-vs-iast) and [SAST vs SCA](https://appsecsanta.com/application-security/sast-vs-sca) . New to the category? Start with [what is SAST](https://appsecsanta.com/sast-tools/what-is-sast) .

* * *

## Frequently Asked Questions

What is SAST (Static Application Security Testing)?
SAST is a white-box testing method that analyzes source code, bytecode, or binary code without executing the application. It finds security vulnerabilities like SQL injection, XSS, and buffer overflows early in the development lifecycle, before code reaches production. SAST tools parse code into an abstract syntax tree and apply rule engines, data flow analysis, and semantic checks to detect flaws.

What is the difference between SAST and DAST?
SAST scans source code without running the application (white-box), while DAST tests the running application from the outside (black-box). SAST catches code-level issues like injection flaws and hardcoded secrets earlier in development. DAST finds runtime and configuration problems like authentication bypass or missing security headers. Most teams use both together for comprehensive coverage.

Which SAST tool is best for enterprise codebases?
For large enterprise codebases, Checkmarx One, Veracode, OpenText Fortify, Black Duck Coverity, HCL AppScan, and Snyk Code are the six mature platforms I recommend evaluating. Checkmarx One and SonarQube each support 35+ languages, while Fortify covers 44+ languages including legacy stacks like COBOL, ABAP, and Fortran. Veracode scans compiled bytecode across 100+ languages and frameworks, which is useful when you need to audit third-party code without source access. All six offer cross-file taint analysis, compliance dashboards mapped to PCI DSS, SOC 2, and HIPAA, and centralized policy management for multi-team deployments.

How do I reduce false positives in SAST?
Pick a tool that understands your language and framework well. Write custom rules for your codebase — Semgrep CE and CodeQL both support this. Tune severity thresholds, suppress known false positives with inline annotations, use baseline management to separate old findings from new ones, and cross-validate findings with IAST or DAST when possible. Cycode reports a 2.1% false positive rate on OWASP benchmarks using this approach.

Can SAST tools be integrated into CI/CD pipelines?
Yes. Most SAST tools integrate via CLI, GitHub Actions, GitLab CI, Jenkins plugins, or Azure DevOps extensions. A typical setup runs lightweight scans (Semgrep CE, Bandit) as pre-commit hooks, full analysis on pull requests, and enforces quality gates that block merges on critical findings. Tools like SonarQube and Checkmarx have built-in quality gate features.

What is the best SAST tool in 2026?
It depends on your budget and stack. For enterprises, Checkmarx One and Veracode offer the broadest language coverage (35+ and 100+ respectively) along with compliance reporting. For developer-friendly options, Snyk Code offers real-time IDE feedback with AI-powered fix suggestions. For free tools, Semgrep CE is the most versatile with custom rules. For cross-file taint analysis, Semgrep Code adds deeper capabilities. SonarQube Community Edition suits teams already using it for code quality.

Which SAST tool supports the most programming languages?
Veracode supports 100+ languages including legacy stacks like COBOL, Visual Basic 6, and RPG. Checkmarx One and SonarQube each support 35+ languages. HCL AppScan covers 34, and OpenText Fortify supports 44+ including COBOL, ABAP, and Fortran. For free tools, Semgrep CE covers 30+ languages and Qodana (JetBrains) covers 60+ via its IDE inspections.

How long does a SAST scan take?
Scan time varies widely by tool and codebase size. Lightweight scanners like Bandit and Semgrep CE finish in seconds to minutes even on large codebases. Veracode Pipeline Scan returns results with a median scan time of 90 seconds. Full deep-analysis scans with tools like Checkmarx or Fortify can take 15 minutes to several hours depending on codebase complexity. Incremental scanning — analyzing only changed files — cuts scan times by 80–90% for CI/CD workflows.

Is SAST enough for application security?
No. SAST catches code-level vulnerabilities but misses runtime issues, configuration problems, and vulnerable third-party dependencies. A complete application security program pairs SAST with DAST (runtime testing), SCA (dependency scanning), and ideally IAST (instrumented testing). Many enterprises use unified platforms like Checkmarx One, Snyk, or Veracode that bundle these capabilities together.

What is the best free SAST tool in 2026?
Semgrep CE is the most versatile free SAST tool in 2026 — it covers 30+ languages, supports custom rules, and integrates natively into GitHub Actions and GitLab CI. For Python-specific scanning, Bandit is the gold standard. For Ruby on Rails, Brakeman has no real competition. SonarQube Community Build now covers 25 languages and adds code quality metrics alongside security findings. For GitHub-native teams, CodeQL is free for public repositories and delivers deep semantic analysis across 12 languages.

Which SAST tools are open source?
The most widely used open-source SAST tools are Semgrep CE, Bandit (Python), Brakeman (Ruby on Rails), gosec (Go), CodeQL (free for public repos), SpotBugs (Java), PMD (Java/JS/Apex), Infer (Java/C/C++), PHPStan (PHP), Psalm (PHP), OpenGrep (multi-language), and nodejsscan (Node.js). For a full comparison with language coverage tables and CI/CD setup guides, see my open-source SAST tools guide.

What are the best SAST tools for Python?
Bandit is the top free option for Python — it runs 47 security checks including Django and Flask patterns and finishes in seconds even on large codebases. Semgrep CE adds cross-framework custom rules and covers Python alongside other languages in the same pipeline. For commercial tools, Snyk Code provides real-time IDE feedback with AI-powered fix suggestions, and Veracode covers Python with binary analysis support.

Can SAST replace DAST?
No. SAST and DAST test fundamentally different attack surfaces. SAST analyzes source code without running the application and finds code-level flaws — injection vulnerabilities, insecure crypto, hardcoded secrets — at the exact file and line where they exist. DAST tests the running application from the outside and catches runtime issues, authentication flaws, server misconfigurations, and exposure of sensitive endpoints that SAST cannot see. Most teams need both: SAST for early-stage code review and DAST for pre-release application testing.

How accurate are SAST tools?
SAST accuracy varies significantly by tool and language. On the OWASP Benchmark, commercial tools with deep data flow analysis score higher than lightweight pattern matchers. Cycode publishes a 2.1% false positive rate on OWASP benchmarks. Snyk Code’s DeepCode AI is trained on millions of real-world commits to reduce noise. The biggest accuracy drivers are: how well the tool understands your framework, whether it performs cross-file taint analysis, and whether you have written custom rules for your internal code patterns. Expect 20–40% false positive rates out of the box with default rules on unfamiliar codebases, dropping significantly after tuning.

* * *

* * *

## Explore Other Categories

SAST covers one aspect of [application security tools](https://appsecsanta.com/application-security-tools). Browse other categories below.