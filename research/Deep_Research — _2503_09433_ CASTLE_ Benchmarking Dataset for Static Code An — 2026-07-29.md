---
title: "[2503.09433] CASTLE: Benchmarking Dataset for Static Code Analyzers and LLMs towards CWE Detection"
type: source
created: "2026-07-29T17:10:43.389288"
source: "https://arxiv.org/abs/2503.09433"
word_count: 725
tags: [research-source, web]
anchor_id: "d604a4479"
---
[2503.09433] CASTLE: Benchmarking Dataset for Static Code Analyzers and LLMs towards CWE Detection
Skip to main content
Search arXiv
Press Enter to search ·
Advanced search
Computer Science > Cryptography and Security
arXiv:2503.09433
(cs)
[Submitted on 12 Mar 2025 (
v1
), last revised 31 Mar 2025 (this version, v2)]
Title:
CASTLE: Benchmarking Dataset for Static Code Analyzers and LLMs towards CWE Detection
Authors:
Richard A. Dubniczky
,
Krisztofer Zoltán Horvát
,
Tamás Bisztray
,
Mohamed Amine Ferrag
,
Lucas C. Cordeiro
,
Norbert Tihanyi
View a PDF of the paper titled CASTLE: Benchmarking Dataset for Static Code Analyzers and LLMs towards CWE Detection, by Richard A. Dubniczky and 5 other authors
View PDF
HTML (experimental)
Abstract:
Identifying vulnerabilities in source code is crucial, especially in critical software components. Existing methods such as static analysis, dynamic analysis, formal verification, and recently Large Language Models are widely used to detect security flaws. This paper introduces CASTLE (CWE Automated Security Testing and Low-Level Evaluation), a benchmarking framework for evaluating the vulnerability detection capabilities of different methods. We assess 13 static analysis tools, 10 LLMs, and 2 formal verification tools using a hand-crafted dataset of 250 micro-benchmark programs covering 25 common CWEs. We propose the CASTLE Score, a novel evaluation metric to ensure fair comparison. Our results reveal key differences: ESBMC (a formal verification tool) minimizes false positives but struggles with vulnerabilities beyond model checking, such as weak cryptography or SQL injection. Static analyzers suffer from high false positives, increasing manual validation efforts for developers. LLMs perform exceptionally well in the CASTLE dataset when identifying vulnerabilities in small code snippets. However, their accuracy declines, and hallucinations increase as the code size grows. These results suggest that LLMs could play a pivotal role in future security solutions, particularly within code completion frameworks, where they can provide real-time guidance to prevent vulnerabilities. The dataset is accessible at
this https URL
.
Subjects:
Cryptography and Security (cs.CR)
; Artificial Intelligence (cs.AI); Software Engineering (cs.SE)
Cite as:
arXiv:2503.09433
[cs.CR]
(or
arXiv:2503.09433v2
[cs.CR]
for this version)
https://doi.org/10.48550/arXiv.2503.09433
Focus to learn more
arXiv-issued DOI via DataCite
Submission history
From: Richard Dubniczky [
view email
]
[v1]
Wed, 12 Mar 2025 14:30:05 UTC (416 KB)
[v2]
Mon, 31 Mar 2025 16:07:10 UTC (1,196 KB)
Full-text links:
Access Paper:
View a PDF of the paper titled CASTLE: Benchmarking Dataset for Static Code Analyzers and LLMs towards CWE Detection, by Richard A. Dubniczky and 5 other authors
View PDF
HTML (experimental)
TeX Source
view license
Current browse context:
cs.CR
< prev
|
next >
new
|
recent
|
2025-03
Change to browse by:
cs
cs.AI
cs.SE
References & Citations
NASA ADS
Google Scholar
Semantic Scholar
export BibTeX citation
Loading...
BibTeX formatted citation
×
loading...
Data provided by:
Bookmark
Bibliographic Tools
Bibliographic and Citation Tools
Bibliographic Explorer Toggle
Bibliographic Explorer
(
What is the Explorer?
)
Connected Papers Toggle
Connected Papers
(
What is Connected Papers?
)
Litmaps Toggle
Litmaps
(
What is Litmaps?
)
scite.ai Toggle
scite Smart Citations
(
What are Smart Citations?
)
Code, Data, Media
Code, Data and Media Associated with this Article
alphaXiv Toggle
alphaXiv
(
What is alphaXiv?
)
Links to Code Toggle
CatalyzeX Code Finder for Papers
(
What is CatalyzeX?
)
DagsHub Toggle
DagsHub
(
What is DagsHub?
)
GotitPub Toggle
Gotit.pub
(
What is GotitPub?
)
Huggingface Toggle
Hugging Face
(
What is Huggingface?
)
ScienceCast Toggle
ScienceCast
(
What is ScienceCast?
)
Demos
Demos
Replicate Toggle
Replicate
(
What is Replicate?
)
Spaces Toggle
Hugging Face Spaces
(
What is Spaces?
)
Spaces Toggle
TXYZ.AI
(
What is TXYZ.AI?
)
Related Papers
Recommenders and Search Tools
Link to Influence Flower
Influence Flower
(
What are Influence Flowers?
)
Core recommender toggle
CORE Recommender
(
What is CORE?
)
Author
Venue
Institution
Topic
About arXivLabs
arXivLabs: experimental projects with community collaborators
arXivLabs is a framework that allows collaborators to develop and share new arXiv features directly on our website.
Both individuals and organizations that work with arXivLabs have embraced and accepted our values of openness, community, excellence, and user data privacy. arXiv is committed to these values and only works with partners that adhere to them.
Have an idea for a project that will add value for arXiv's community?
Learn more about arXivLabs
.
Which authors of this paper are endorsers?
|
Disable MathJax
(
What is MathJax?
)