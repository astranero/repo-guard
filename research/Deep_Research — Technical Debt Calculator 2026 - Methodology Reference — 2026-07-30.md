---
title: "Technical Debt Calculator 2026 - Methodology Reference"
type: source
created: "2026-07-30T09:22:02.177691"
source: "https://technicaldebtcalculator.com/enterprise"
word_count: 1111
tags: [research-source, web]
anchor_id: "dfb86eb47"
---
[Home](https://technicaldebtcalculator.com/)/Section VIII, Enterprise
Section VIII, Enterprise

## Portfolio level debt strategy.

You do not have one codebase. You have 50, or 200. This page covers how to measure, compare, and prioritise debt across an enterprise portfolio, with the governance models and KPIs that make portfolio strategy work in practice.

Section II

## The four step framework.

From scattered systems to a coherent portfolio view in four steps.

I

### Inventory all systems

Every production system catalogued with criticality (1 to 5), age, team owner, technology stack, business function. Spreadsheets fail above 100 systems. Catalogue tooling becomes essential.

II

### Apply consistent measurement

One primary framework (TDR is typical) plus the eight dimension assessment for breadth. Run on a fixed schedule. Make scoring uniform across teams or aggregation breaks.

III

### Weight by business criticality

A 50% TDR on the revenue path matters more than 50% TDR on a marketing site. Weight by criticality times revenue impact. Unweighted aggregation is misleading.

IV

### Aggregate to portfolio view

Roll up by business unit, technology stack, team, or cost centre. Different aggregations for different audiences. Executives see business unit. Architects see technology stack.

Section III

## The portfolio matrix.

Two dimensions: business criticality and debt level. Four quadrants, four actions. Add your systems to see the prioritised list.

High criticality, high debt

### Urgent investment

Allocate dedicated programme, 12 to 18 month horizon

High criticality, low debt

### Protect and maintain

Continue minimal allocation, monitor for drift

Low criticality, high debt

### Consider retirement

Sunset, migrate users, retire before remediating

Low criticality, low debt

### Maintain minimum

Routine hygiene only, do not over invest

Portfolio prioritisation

Add each system, score criticality and debt level. The matrix recommends an action.

Crit

Debt

| System | Criticality | Debt | Recommended action |  |
| --- | --- | --- | --- | --- |
| Order processing | 5 | 2 | Protect and maintain Critical and healthy. The asset working as designed. Continue minimal allocation, monitor for drift. |  |
| Customer portal | 4 | 4 | Urgent investment High criticality plus high debt is the most expensive quadrant. Allocate dedicated resources, target 12 to 18 month remediation horizon. |  |
| Auth service | 5 | 1 | Protect and maintain Critical and healthy. The asset working as designed. Continue minimal allocation, monitor for drift. |  |
| Legacy reporting | 2 | 5 | Consider retirement Low business criticality with high debt. Retire, sunset, or migrate users before investing in remediation. |  |
| Internal admin tool | 2 | 4 | Consider retirement Low business criticality with high debt. Retire, sunset, or migrate users before investing in remediation. |  |
| Marketing site | 1 | 3 | Maintain minimum Low criticality, low debt. Routine hygiene only. Do not over invest. |  |

Section IV

## Enterprise reference, the Intel framework.

Intel published their portfolio modernisation framework in 2023. The case study is widely cited because the outcomes are publicly documented.

665

Applications eliminated

Retired, consolidated, or migrated to standard platforms

30%

Reduction in enterprise landscape

Portfolio simplification across the modernisation programme

4 pillars

Standards, roadmaps, target architecture, governance

The framework structure Intel published

Reading

The retirement count matters as much as the modernisation count. Many enterprise debt programmes assume every system must be modernised. Intel demonstrated that retiring or consolidating one in three systems was a faster path to portfolio health than refactoring all of them.

Section V

## Enterprise KPIs.

Six metrics that tell you whether portfolio level debt strategy is working.

| KPI | Cadence | Purpose |
| --- | --- | --- |
| Portfolio TDR trend | Quarterly | Headline metric for executive review |
| Systems above debt ceiling | Monthly | Identifies systems needing intervention |
| Budget allocated to debt reduction | Quarterly | Tracks investment as % of engineering budget |
| Mean dependency age, critical systems | Monthly | Leading indicator for security debt |
| DORA metrics, aggregated | Monthly | Cross team velocity and reliability tracking |
| Systems retired or migrated | Quarterly | Portfolio simplification progress |

Section VI

## Governance model.

Portfolio strategy without governance becomes documentation theatre. Three governance habits make portfolio debt management work in practice.

I

### Quarterly portfolio review

Executive sponsor present, every team owner presents 5 minutes, dependencies surfaced, budget allocated for next quarter. The cadence matters more than the format.

II

### Standing debt budget allocation

Engineering budget has a debt line, separate from feature work, separate from infrastructure. Typically 15 to 25% of total engineering budget. Visible and protected.

III

### Cross team prioritisation criteria

Published, written down, agreed at executive level. Criteria include: revenue impact, regulatory deadline, security exposure, capacity unlock. Removes politics from prioritisation conversations.

Section VII

## Common questions.

01 How do enterprises measure debt across hundreds of systems?+
Three steps. First, inventory: every production system catalogued with criticality, age, team owner, and tech stack. Second, consistent measurement: pick one framework (TDR plus assessment scorecard is the typical combination) and apply uniformly. Third, weighting: criticality multiplied by debt level produces a priority score. Aggregate by portfolio, business unit, or technology stack for executive reporting.

02 Should we use one framework across all systems?+
Pick one primary framework for cross-system comparison and one supplementary framework for context. TDR is the typical primary because it produces a single comparable percentage. The eight dimension assessment is the typical supplementary because it surfaces architectural and process debt that TDR misses. Allowing each team to pick their own framework defeats portfolio aggregation.

03 How does Intel run portfolio debt management?+
Intel published their framework in 2023. They eliminated 665 applications, reducing the enterprise landscape by 30%. The approach: standards (every system must meet a baseline), roadmaps (every system has a 3 year plan), target architecture (a published reference for new builds and modernisations), and quarterly portfolio review with executive attendance. The retirement count is as important as the modernisation count.

04 What is portfolio level TDR?+
The weighted average TDR across all systems, weighted by business criticality or revenue impact. A simple unweighted average is misleading: a 50% TDR on the order processing system matters more than a 5% TDR on the marketing site. Weighted aggregation reflects the actual cost the enterprise carries.

05 How do we govern debt across teams?+
Quarterly portfolio review with executive sponsors. Each team owner presents: current state, trajectory, planned interventions, blockers. Cross team dependencies surfaced and prioritised. Budget allocation discussed and committed for next quarter. The governance cadence matters more than the format. Skipping a quarter is the typical failure mode.

Related reading