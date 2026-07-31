---
title: "Reproducible Automated Program Repair Is Hard -- Experiences With the Defects4J Dataset"
type: source
created: "2026-07-30T06:30:08.877345"
source: "https://arxiv.org/abs/2604.26674"
word_count: 347
tags: [research-source, web]
anchor_id: "dc186986b"
---
[View PDF](https://arxiv.org/pdf/2604.26674)[HTML (experimental)](https://arxiv.org/html/2604.26674v1)

> Abstract:In the research of automated program repair (APR), benchmark datasets consisting of known defects in combination with test suites that indicate the defects are of high importance. They allow for an evidence-based comparison of different APR approaches. In our own work on APR we found significant challenges when working with widely used defect datasets, which go beyond mere repeatability of defects via test cases. We summarize these identified challenges and related lessons learned to bring them to the attention of the APR community and quantify the potential impact of them. 
> 
> In particular, we investigate the widely used benchmark Defects4J, which has according to Google Scholar over 1,800 citations. It consists of 835 defects from 17 open-source Java projects; a hand-curated collection of defects, test suites that clearly indicate the defect, and human patches where any unrelated changes are removed. We find that, when executing the test suites with strict requirements for reproducibility in APR settings (beyond merely reproducing the defect via test cases), 180 (21.6 %) of the defects are not suitable for evaluation experiments. Further, we find that an additional 59 (7.1 %) defects have test suites that are obviously under-specified, as deleting a single statement from the code base makes all test cases pass, although the human-written patch does not only delete code. 
> 
> Our contributions are: a systematic collection of requirements for defect datasets for APR beyond traditional reproducibility of defects, a description of practical experiences and quantitative analysis of problems with the Defects4J dataset, as well as an implementation of an evaluation framework for APR tools for Java programs. This evaluation framework does stricter checking for indications of inadequate test suites, to avoid otherwise unnoticed problems in the test suite, such as flaky tests.

Comments:To be published in Proceedings of the 30th International Conference on Evaluation and Assessment in Software Engineering (EASE'26)
Subjects:Software Engineering (cs.SE)
Cite as:[arXiv:2604.26674](https://arxiv.org/abs/2604.26674) [cs.SE]
(or [arXiv:2604.26674v1](https://arxiv.org/abs/2604.26674v1) [cs.SE] for this version)
[https://doi.org/10.48550/arXiv.2604.26674](https://doi.org/10.48550/arXiv.2604.26674)

arXiv-issued DOI via DataCite

## Submission history

From: Adam Krafczyk [[view email](https://arxiv.org/show-email/3a53c2bf/2604.26674)] 

**[v1]** Wed, 29 Apr 2026 13:46:13 UTC (27 KB)