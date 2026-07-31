# Open Question: Are Our Thresholds Justified?

**Status:** open. Not answerable by engineering; needs data.
**Raised:** 2026-07-31, from the finding that every accuracy claim in this
project is measured *except* the numbers the accuracy is measured against.

---

## 1. The problem

ai-repo fails builds when code crosses a numeric limit. Twenty-five such numeric limits are shipped as defaults
(counted from `config.DEFAULTS`; the table below lists the load-bearing ones):

| Rule | Limit | Provenance |
|---|---|---|
| Cyclomatic complexity | 12 | McCabe (1976) proposed 10; 12 is a common industry relaxation |
| Function length | 60 lines | convention; no primary source |
| Nesting depth | 5 | convention |
| Parameter count | 6 | convention (Clean Code says 3, widely ignored) |
| Clone similarity (Jaccard) | 0.80 | convention from clone-detection literature |
| Clone minimum size | 4 lines / 12 tokens | chosen to suppress trivial matches |
| Docstring coverage | 0.50 | arbitrary |
| Type-hint coverage | 0.50 | arbitrary |
| Test-to-source ratio | 0.15 | arbitrary |
| Assertion density | 1.0 per test | arbitrary |
| Line coverage | 80% | industry folklore |
| Maintainability Index | ≥ 10 | Visual Studio / radon normalised band |
| Technical Debt Ratio | ≤ 10% | SQALE convention |
| Remediation cost | 60/30/10 min by severity | SonarQube-style estimate |
| Development cost | 30 min per line | SQALE convention |
| Fan-out (coupling) | 12 | convention |
| File size | 600 lines | chosen for LLM context budgets |

**None of these was derived from data about this tool's own behaviour.** They
are inherited conventions, and several are frank guesses.

The maintainability benchmark (§4 of `validation/README.md`) reports precision
1.00 and recall 1.00 over 36 labelled cases. That measures **conformance**: does
the implementation flag what its own rule says it should? It says nothing about
whether the rule is worth having.

Put sharply: we have proven the ruler is consistent, not that it measures
anything.

---

## 2. Why this matters more than it usually does

Three reasons this is not the routine "all thresholds are arbitrary" caveat.

**2.1 The thresholds are load-bearing.** They gate CI. A false positive at a
badly-chosen limit costs a developer's attention every build; research on alert
fatigue is unambiguous that tools which cry wolf get ignored, at which point the
true positives are lost too. A tool that is 95% right and 100% ignored has zero
value.

**2.2 The population may have shifted underneath the conventions.** Prior
research already collected in this repository
(`Deep_Research_Report — code maintainability index cyclomatic complexity...`)
reports that LLM-assisted code is *locally simpler and more repetitive*, with an
eight-fold rise in duplicated adjacent blocks by 2024 and a decline in
refactoring. If true, complexity thresholds calibrated on human-written code are
measuring the wrong axis for the code this tool primarily targets: AI output
would pass a cyclomatic gate while degrading structurally.

That finding is the strongest argument that this question is live rather than
academic — and it is itself unverified by us.

**2.3 One threshold is already known to be wrong in kind.** The scoring
denominator (defects per file) made the score depend on how source was split
across files, not on its quality. That was not a badly-*tuned* number; it was a
badly-*chosen* quantity. Nothing rules out the same error class in the list
above, and conformance testing cannot detect it — the rule matched its
definition perfectly the entire time.

---

## 3. What is actually known

**Established.** McCabe's complexity correlates with defect density in multiple
replications. That correlation is the basis of every complexity gate in
industry.

**Not established, and often assumed.**

- That the correlation is *causal* — that reducing complexity below a limit
  reduces defects, rather than both tracking a latent "this module is hard"
  factor. Size confounds nearly every such study: complexity correlates with
  LOC, LOC correlates with defects, and the independent contribution of
  complexity is contested.
- That there is a *knee* in the curve at 10, or 12, or anywhere. A threshold
  presumes a discontinuity. If risk rises smoothly, any cut point is a policy
  choice dressed as a measurement.
- That thresholds transfer across languages. Our limits apply identically to
  Python, Go, C and Swift. A 60-line C function and a 60-line Python function
  are not comparable units of anything.
- That they transfer across *provenance*. See §2.2.

**Our own position.** We have adopted the conventions and measured our
conformance to them. We have not tested any of the above.

---

## 4. Research questions

**RQ1 — Discrimination.** Do our thresholds separate code that later required
corrective change from code that did not? For each rule, what is the effect size
at the shipped limit?

**RQ2 — Cut-point shape.** Is there a knee, or is risk monotone and smooth? If
smooth, a threshold is a policy decision and should be documented as one rather
than presented as a finding.

**RQ3 — Transfer across languages.** Does the optimal cut point differ by
language enough to matter? Our single global default assumes it does not.

**RQ4 — Transfer across provenance.** Do thresholds calibrated on
human-authored code retain discrimination on LLM-authored code? §2.2 predicts
they do not, and predicts the *direction*: AI code passes complexity gates while
accumulating duplication.

**RQ5 — Cost asymmetry.** What is the real ratio between the cost of a false
positive (attention, erosion of trust) and a false negative (a defect shipped)?
Thresholds should be set from that ratio, and we have never estimated it.

**RQ6 — Marginal value.** Which of the 25 limits carry signal at all? A rule
with no discriminative power should be deleted, not tuned. Deleting rules is the
cheapest possible improvement to a tool's signal-to-noise.

---

## 5. Study designs

### 5.1 Retrospective defect-linkage study (primary, answers RQ1–RQ4)

The standard design in defect-prediction research.

**Data.** N ≥ 30 OSS repositories with ≥ 3 years of history, a linked issue
tracker, and a convention that ties fixes to issues.

**Procedure.**
1. Check out each repository at time *T*.
2. Run ai-repo, recording every metric value per function and per file — the
   raw numbers, not the pass/fail verdict.
3. Using history after *T*, label each unit by whether it was later touched by
   a bug-fix commit (SZZ algorithm, or a conservative keyword-plus-issue-link
   heuristic).
4. For each metric, plot defect probability against metric value. Fit a model
   controlling for size and churn — the two dominant confounders.
5. Report effect size at our shipped cut point, and where (if anywhere) the
   curve bends.

**Strengths.** Real defects, real code, large N, directly answers RQ1 and RQ2.
Stratifying the corpus by language answers RQ3.

**Weaknesses.** Correlational. "Touched by a bug-fix commit" is a proxy for
"was defective" and a biased one: heavily-used code gets more fixes because it
gets more attention. Must control for churn or the study measures popularity.

### 5.2 Provenance-stratified replication (answers RQ4)

Repeat 5.1 over two corpora — pre-2022 code and code with strong evidence of AI
authorship (Copilot-era commits, disclosed AI-assisted repositories). Compare
the fitted curves.

**This is the highest-value study**, because it is the one whose result would
most change what the tool does, and because a plausible prior answer already
exists in our research corpus (§2.2) waiting to be confirmed or refuted.

**Weakness.** Provenance labelling is unreliable. Disclosure is rare and
self-selected; detection is an open problem. Expect this to be the binding
constraint on the study rather than the analysis.

### 5.3 Developer-judgement study (answers RQ5, partially RQ6)

Sample flagged and unflagged functions; ask experienced developers, blind to the
tool's verdict, whether each needs work. Compare against the tool.

**Strengths.** Directly measures the false-positive cost that RQ5 needs, and
catches rules that are technically correct but not *actionable* — the
byteorder trait-impl case, where 21 true findings reflected one design decision
nobody would change.

**Weaknesses.** Small N, expensive, inter-rater agreement on "needs work" is
historically poor. Best used to *interpret* 5.1, not to replace it.

### 5.4 Ablation on our own corpus (cheap, partially answers RQ6)

For each rule, disable it and measure the change in findings across the 14
repositories already tested. A rule contributing almost nothing beyond what
other rules already flag is a candidate for deletion.

**Strengths.** Runnable this week with existing infrastructure.
**Weaknesses.** Measures redundancy, not validity. A rule can be unique and
still worthless.

---

## 6. Threats to validity

| Threat | Effect | Mitigation |
|---|---|---|
| Size confound | complexity ↔ LOC ↔ defects; the independent effect may vanish | control for LOC and churn; report partial effects |
| Survivorship | mature OSS has already refactored its worst code | include abandoned and young projects |
| Proxy validity | "bug-fix commit" ≠ "was defective" | sensitivity analysis across labelling heuristics |
| Provenance labelling | AI-authorship is largely unobservable | treat RQ4 as exploratory; report label confidence |
| Multiple comparisons | 25 thresholds × several models invites spurious knees | pre-register cut points; correct for family-wise error |
| Our own bugs | a metric mis-computed by ai-repo would corrupt every result | validate metric extraction against radon/pylint first — the differential harness already exists |

The last row matters and is easy to overlook. This project has already found
that its own complexity calculation under-counted comprehension branches. Any
threshold study must begin by re-validating the measurement instrument, or it
will confidently calibrate a broken ruler.

---

## 7. Feasible first step

Full 5.1 is a months-long project. A scoped version is not:

**Pilot: 5 repositories, 1 metric, 1 language.** Cyclomatic complexity, Python,
five projects already in the corpus (requests, flask, click, and two others with
good issue linkage). Label by bug-fix touch, control for LOC, plot defect
probability against complexity.

**Decision criteria, set in advance:**

- If the curve shows a clear knee near 12 → the shipped default is vindicated;
  document the evidence and stop.
- If the knee is elsewhere → move the default and record why.
- If the curve is smooth → **stop calling it a finding.** Reclassify every
  threshold in the docs as a policy default, ship a `--strict`/`--lenient`
  preset instead of one blessed number, and say plainly that the tool measures
  a continuum and the cut point is the user's to choose.
- If complexity shows no effect once size is controlled → consider deleting the
  rule.

The third outcome is the most likely, and would be the most useful thing this
project could learn about itself. It costs one honest sentence in the
documentation and removes a claim we cannot support.

---

## 8. What we should do in the meantime

Independent of any study, and available now:

1. **Relabel the thresholds in the documentation** as inherited conventions,
   not measured findings. This costs nothing and is simply accurate.
2. **Report metric VALUES alongside verdicts** so a user can judge the
   distribution for themselves rather than inheriting our cut point.
3. **Ship presets** (`--strict`, `--default`, `--lenient`) to make explicit that
   the number is a choice.
4. **Run the ablation (5.4)** — a week's work, and it may let us delete rules,
   which improves signal-to-noise more reliably than tuning them.

Item 1 is the honest minimum. Everything else in this project's documentation
distinguishes measured from assumed; the thresholds are the remaining place
where that distinction is not drawn.
