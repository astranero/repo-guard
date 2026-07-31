---
title: "uv Series, Part 3: Managing Python CLI Tools the Modern Way - Siavash Outadi"
type: source
created: "2026-07-29T20:42:11.077907"
source: "https://siavash.outadi.com/2025/07/14/uv-series-part-3-managing-python-cli-tools-the-modern-way/"
word_count: 764
tags: [research-source, web]
anchor_id: "ddb4dafa2"
---
uv Series, Part 3: Managing Python CLI Tools the Modern Way - Siavash Outadi
Skip to content
Siavash Outadi
LinkedIn
|
uv Series, Part 3: Managing Python CLI Tools the Modern Way
siavash
/
July 14, 2025
Python
,
uv
Using tools
Managing Python CLI tools can be a headache: you want to try out a new formatter, run a linter for a one-off task, or keep your favorite utilities up to date—without polluting your global environment or fighting with conflicting dependencies. Traditionally, you might reach for pipx, but with uv, you get a unified, flexible way to run, install, and manage tools.
Let’s look at some common pain points and how uv solves them.
I want to run a CLI tool for a one-off task, without installing it globally
problem:
You need to quickly use a tool like
ruff
or
httpie
for a single task, but don’t want to install it permanently.
solution:
Use
uvx
(or
uv tool run
) to run the tool in a temporary, isolated environment.
uvx ruff
# or, equivalently:
uv tool run ruff

# Pass arguments as usual:
uvx pycowsay hello from uv
The command name and package name are different
problem:
The command you want to run doesn’t match the package name (for example, the
http
command comes from the
httpie
package).
solution:
Use the
--from
option to specify the package that provides the command.
uvx --from httpie http
I need to run a tool at a specific version, or with extras
problem:
You want to run a tool at a specific version, or with optional features (extras).
solution:
Use the
@
syntax for exact versions, or
--from
for version ranges and extras.
# Run ruff at a specific version
uvx ruff@0.3.0 check

# Specify a version range with --from
uvx --from 'ruff>0.2.0,<0.3.0' ruff check

# Run mypy with extras
uvx --from 'mypy[faster-cache,reports]' mypy --xml-report mypy_report
I want to run a tool from a custom source, such as a GitHub branch, tag, or commit
problem:
You want to test the latest commit, a specific branch, or a tag from a GitHub repository.
solution:
Use the
--from
option with a git URL.
# Run from a branch
uvx --from git+https://github.com/httpie/cli@master httpie

# Run from a specific tag or commit
uvx --from git+https://github.com/httpie/cli@3.2.4 httpie
uvx --from git+https://github.com/httpie/cli@2843b87 httpie
I want to include plugins or extra dependencies for a tool run
problem:
You want to use a tool with plugins or extras for a single run.
solution:
Use the
--with
option to add extra packages for that run.
uvx --with mkdocs-material mkdocs --help
I use a tool regularly and want it installed persistently
problem:
You want a tool to always be available in your PATH, not just for one-off runs.
solution:
Install the tool with
uv tool install
.
uv tool install ruff

# Install all executables from a package
uv tool install httpie

# Install a specific version or from a custom source
uv tool install 'httpie>0.1.0'
uv tool install git+https://github.com/httpie/cli

# Add plugins or extras at install time
uv tool install mkdocs --with mkdocs-material
I want to upgrade or remove installed tools
problem:
You want to keep your tools up to date or clean up ones you no longer need.
solution:
Use
uv tool upgrade
or
uv tool uninstall
.
# Upgrade a specific tool
uv tool upgrade ruff

# Upgrade all tools
uv tool upgrade --all

# Remove a tool
uv tool uninstall ruff
I need to use a specific Python version for a tool
problem:
You want to run or install a tool with a particular Python interpreter.
solution:
Use the
--python
option to specify the interpreter.
# Run ruff with Python 3.10
uvx --python 3.10 ruff

# Install ruff for Python 3.10
uv tool install --python 3.10 ruff

# Upgrade ruff for Python 3.10
uv tool upgrade --python 3.10 ruff
Conclusion
The
uv
toolchain brings a modern, streamlined approach to managing Python CLI tools. Whether you’re running a tool once, pinning specific versions, installing plugins, or setting up persistent utilities,
uv
handles it all with minimal friction and clear syntax. It removes the clutter of global installs, avoids dependency conflicts, and supports flexible configurations—making it easier than ever to experiment, maintain, and standardize your Python tooling. If you’ve wrestled with pipx or ad-hoc scripts in the past, it’s time to give
uv
a serious look.
Leave a Reply
Cancel reply
Your email address will not be published.
Required fields are marked
*
Comment
*
Name
*
Email
*
Website
Save my name, email, and website in this browser for the next time I comment.
Δ