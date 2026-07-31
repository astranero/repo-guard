---
title: "GitHub - pszemraj/codedupes: Detect duplicate & unused Python code via AST hashing, Jaccard similarity, and semantic embeddings (ModernBERT, C2LLM, EmbeddingGemma). CLI + Python API w hybrid synthesis · GitHub"
type: source
created: "2026-07-30T06:29:57.923627"
source: "https://github.com/pszemraj/codedupes"
word_count: 433
tags: [research-source, web]
anchor_id: "dcec117d5"
---
GitHub - pszemraj/codedupes: Detect duplicate & unused Python code via AST hashing, Jaccard similarity, and semantic embeddings (ModernBERT, C2LLM, EmbeddingGemma). CLI + Python API w hybrid synthesis · GitHub
Skip to content
You signed in with another tab or window.
Reload
to refresh your session.
You signed out in another tab or window.
Reload
to refresh your session.
You switched accounts on another tab or window.
Reload
to refresh your session.
Dismiss alert
pszemraj
/
codedupes
Public
Notifications
You must be signed in to change notification settings
Fork
0
Star
0
main
Branches
Tags
Go to file
Code
Open more actions menu
Folders and files
Name
Name
Last commit message
Last commit date
Latest commit
History
26 Commits
26 Commits
docs
docs
scripts
scripts
src/
codedupes
src/
codedupes
test_fixtures
test_fixtures
tests
tests
.gitignore
.gitignore
LICENSE
LICENSE
README.md
README.md
pyproject.toml
pyproject.toml
View all files
Repository files navigation
codedupes
codedupes
detects duplicate and potentially unused Python code with:
Traditional AST/token matching (exact + Jaccard near-duplicate)
Semantic matching with model-profile embeddings (default
gte-modernbert-base
)
Heuristic unused-code detection
Install
pip install
"
codedupes @ git+https://github.com/pszemraj/codedupes.git
"
Optional GPU extras:
pip install
"
codedupes[gpu] @ git+https://github.com/pszemraj/codedupes.git
"
Requires Python 3.11+. Details are in
docs/install.md
Quick Start
codedupes check ./src
codedupes search ./src
"
normalize request payload
"
codedupes info
codedupes check
defaults to a hybrid-first report:
one combined duplicate list (
Hybrid Duplicates
)
likely dead code (
potentially_unused
)
Use
--show-all
to include raw traditional + raw semantic duplicate lists.
Documentation
Primary docs live under
docs/
:
docs/index.md
: documentation map and ownership
docs/cli.md
: commands, flags, and defaults
docs/model-profiles.md
: semantic model aliases, profile defaults, and task behavior
docs/analysis-defaults.md
: analysis-behavior defaults and heuristics
docs/output.md
: JSON schemas and exit codes
docs/usage.md
: practical workflows and tuning examples
docs/python-api.md
: programmatic API usage
docs/hybrid-tuning.md
: hybrid gate tuning workflow
Notes and limits
Call graph and unused detection are heuristic and conservative by default.
Semantic model-profile defaults and task behavior are defined in
docs/model-profiles.md
.
Analysis defaults (semantic candidate scope, tiny-traditional filtering, hybrid gates) are defined in
docs/analysis-defaults.md
.
Semantic analysis may download model weights on first use.
Extraction skips common artifact/cache directories by default (
__pycache__
,
.venv
, etc).
About
Detect duplicate & unused Python code via AST hashing, Jaccard similarity, and semantic embeddings (ModernBERT, C2LLM, EmbeddingGemma). CLI + Python API w hybrid synthesis
deepwiki.com/pszemraj/codedupes
Topics
ast
code-quality
dead-code
duplicate-detection
embeddings
linting
modernbert
python-code-analysis
semantic-similarity
sentence-transformers
static-analysis
Resources
Readme
Apache-2.0 license
Activity
Stars
0
stars
Watchers
0
watching
Forks
0
forks
Report repository
Releases
Packages
Contributors
Languages
You can’t perform that action at this time.