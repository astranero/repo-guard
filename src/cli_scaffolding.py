#!/usr/bin/env python3
"""
cli_scaffolding — Pure-Python scaffolding and repo-readiness commands.

Implements `init`, `ci`, `sync`, `health`, and `new` cross-platform with zero
Bash dependency so `uv tool install repo-guard` / `pip install repo-guard`
delivers 100% of commands out of the box.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Sequence

import gitignore_filter

_LANG_SPECS: dict[str, dict[str, str]] = {
    "py": {
        "display": "Python",
        "ext": "py",
        "entry": "src/ or top-level package",
        "naming": (
            "`snake_case` for modules/functions/variables. "
            "`PascalCase` for classes. `UPPER_SNAKE_CASE` for constants."
        ),
    },
    "ts": {
        "display": "TypeScript",
        "ext": "ts",
        "entry": "src/index.ts or src/app.ts",
        "naming": (
            "`camelCase` for functions/variables. `PascalCase` for types/components/classes. "
            "`kebab-case` for filenames. `UPPER_SNAKE_CASE` for constants."
        ),
    },
    "rs": {
        "display": "Rust",
        "ext": "rs",
        "entry": "src/main.rs or src/lib.rs",
        "naming": (
            "`snake_case` for functions/variables/modules. "
            "`PascalCase` for types/traits/enums. `UPPER_SNAKE_CASE` for constants."
        ),
    },
    "go": {
        "display": "Go",
        "ext": "go",
        "entry": "main.go or cmd/",
        "naming": (
            "`camelCase` for unexported, `PascalCase` for exported. "
            "`UPPER_SNAKE_CASE` for constants. Avoid underscores."
        ),
    },
}

_NUMERIC_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")
_PROJECT_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")
_CONVENTION_STYLE_RE = re.compile(r"snake_case|PascalCase|camelCase")

_GITIGNORE_TEMPLATE = (
    ".DS_Store\n*.log\n.env\n.env.local\ndist/\nbuild/\n"
    "__pycache__/\n*.pyc\ntarget/\nnode_modules/\n"
)


def parse_args(
    parser: argparse.ArgumentParser,
    args: Sequence[str],
) -> tuple[argparse.Namespace | None, int | None]:
    """Parse CLI args returning `(namespace, None)` or `(None, exit_code)`."""
    parsed: argparse.Namespace | None = None
    exit_code: int | None = None
    try:
        parsed = parser.parse_args(list(args))
    except SystemExit as exc:
        exit_code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 2)
    return parsed, exit_code


_parse_args = parse_args


def _validate_dir(raw_path: str) -> Path | None:
    """Return existing directory Path or print an error to stderr and return None."""
    target = Path(raw_path)
    if not target.is_dir():
        sys.stderr.write(f"ERROR: {raw_path} not found\n")
        return None
    return target


def _has_ext_within_depth(root: Path, exts: set[str], max_depth: int = 2) -> bool:
    """Return True if any file within `max_depth` directories has an extension in `exts`."""
    root_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        depth = len(current.parts) - root_depth
        dirnames[:] = [
            d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "target")
        ]
        if any(Path(name).suffix in exts for name in filenames):
            return True
        if depth >= max_depth:
            dirnames[:] = []
    return False


def detect_lang(root: Path) -> str:
    """Detect primary project language from manifest files or shallow source extensions."""
    checks = (
        ("ts", ("package.json", "tsconfig.json", "deno.json"), {".ts", ".tsx", ".js"}),
        ("py", ("pyproject.toml", "setup.py", "Pipfile"), {".py"}),
        ("rs", ("Cargo.toml",), {".rs"}),
        ("go", ("go.mod",), {".go"}),
        ("cpp", ("CMakeLists.txt", "Makefile"), {".cpp", ".c", ".h"}),
    )
    for lang, manifests, exts in checks:
        if any((root / m).is_file() for m in manifests) or _has_ext_within_depth(root, exts):
            return lang
    return "unknown"


def _ai_hub_files(project_name: str, spec: dict[str, str]) -> dict[str, str]:
    """Return relative `.ai/` file paths and template contents for a project."""
    display, ext, entry, naming = spec["display"], spec["ext"], spec["entry"], spec["naming"]
    return {
        "INDEX.md": (
            f"# AI Index — {project_name}\n\nLLM agents: read this first.\n\n"
            f"## Project\n- **Language:** {display} (.{ext})\n- **Entry:** {entry}\n"
            "- **Structure:** Feature-sliced (domain-based, not layer-separated)\n"
            "- **Max file size:** <500 lines (optimal for RAG chunking)\n\n"
            f"## Conventions\n- **Naming:** {naming}\n"
            "- **Imports:** relative within domain, absolute across domains\n"
            "- **Testing:** tests mirror src/ structure\n"
            "- **Errors:** typed errors, early return, no nested ifs\n\n"
            "## AI entry points (read in order)\n"
            "1. `.ai/INDEX.md` <- this file\n2. `.ai/rules/conventions.md` <- coding conventions\n"
            "3. `.ai/context/project.md` <- project context\n"
            "4. `.ai/memory/session-log.md` <- prior decisions\n"
        ),
        "rules/conventions.md": (
            f"# Coding Conventions ({display})\n\n## Naming\n{naming}\n\n"
            "## File structure\n"
            "- One primary export per file (TS) / one public item per module (Rust/Python/Go)\n"
            "- Co-locate types with usage (not separate `types/` dir)\n"
            "- Max 500 lines per file; prefer <200 for RAG chunking\n"
            "- Group imports: stdlib -> 3rd party -> internal -> relative\n\n"
            "## Error handling\n"
            "- Use typed/custom errors, not bare strings or generic Error\n"
            "- Document thrown errors in docstrings\n"
            "- Prefer early return over nested ifs\n\n"
            "## Testing\n"
            f"- Test files mirror source: tests/src/feature/test_file.{ext} -> src/feature/file.{ext}\n"
            "- Minimize mocks — prefer real integrations where feasible\n\n"
            "## Git\n"
            "- Conventional commits: feat:, fix:, chore:, docs:, refactor:\n"
            "- One logical change per commit\n"
        ),
        "context/project.md": (
            "# Project Context\n\n## What\nTODO: describe the project\n\n"
            f"## Stack\n- Language: {display}\n"
            "- TODO: add key dependencies, framework, database\n"
            "- TODO: add build/test commands\n\n"
            "## Architecture decisions\nSee .ai/memory/session-log.md for ADRs.\n\n"
            "## Environment\nSee .env.example for required variables.\n"
        ),
        "memory/session-log.md": (
            "# Session Log\n\nTrack decisions across AI sessions. Append after each session.\n\n"
            "## Format\n\n### YYYY-MM-DD — Title\n\n"
            "**Decision:** what was decided\n**Rationale:** why\n"
            "**Files:** paths\n**Next:** what remains\n"
        ),
        "agents/coder.md": (
            "# Agent: Coder\n\n## Instructions\n"
            "1. Read .ai/INDEX.md first\n2. Follow .ai/rules/conventions.md\n"
            "3. Check .ai/context/ before writing\n"
            "4. Update .ai/memory/session-log.md after session\n"
        ),
    }


def generate_ai_hub(target: Path, lang: str) -> int:
    """Create the `.ai/` context hub files under `target` and return file count."""
    spec = _LANG_SPECS.get(lang, _LANG_SPECS["ts"])
    ai_dir = target / ".ai"
    for sub in ("agents", "context", "rules", "memory"):
        (ai_dir / sub).mkdir(parents=True, exist_ok=True)

    project_name = target.resolve().name
    for rel, content in _ai_hub_files(project_name, spec).items():
        (ai_dir / rel).write_text(content, encoding="utf-8")

    file_count = sum(1 for p in ai_dir.rglob("*") if p.is_file())
    print(f"  ✓ .ai/ context hub ({file_count} files)")
    return file_count


def render_ci_workflow(threshold: str) -> str:
    """Render the safe, packaged GitHub Actions pull-request workflow YAML."""
    # Pass GitHub refs via `env:` instead of inline `${{ ... }}` in `run:` to
    # prevent shell command injection (CWE-78) via crafted branch names.
    return (
        "name: AI Quality Check\n\n"
        "on:\n"
        "  pull_request:\n"
        "    branches: [main, master, dev]\n\n"
        "jobs:\n"
        "  quality:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          # --diff needs both sides of the comparison in the local clone.\n"
        "          fetch-depth: 0\n\n"
        "      - uses: actions/setup-python@v5\n"
        "        with:\n"
        "          python-version: '3.12'\n\n"
        "      - name: Install repo-guard\n"
        "        run: pip install repo-guard\n\n"
        "      # Optional SAST pass: raises security recall without breaking CI if absent.\n"
        "      - name: Install semgrep\n"
        "        run: pipx install semgrep\n"
        "        continue-on-error: true\n\n"
        "      - name: Check changed files only\n"
        "        env:\n"
        "          BASE_REF: ${{ github.base_ref }}\n"
        f'          THRESHOLD: "{threshold}"\n'
        "        run: |\n"
        "          set -o pipefail\n"
        "          repo-guard check . \\\n"
        '            --diff "origin/$BASE_REF...HEAD" \\\n'
        '            --threshold "$THRESHOLD" \\\n'
        "            2>&1 | tee check_output.txt\n\n"
        "      - name: Comment on the pull request\n"
        "        if: always()\n"
        "        uses: actions/github-script@v7\n"
        "        with:\n"
        "          script: |\n"
        "            const fs = require('fs');\n"
        "            if (!fs.existsSync('check_output.txt')) return;\n"
        "            const output = fs.readFileSync('check_output.txt', 'utf8');\n"
        "            await github.rest.issues.createComment({\n"
        "              issue_number: context.issue.number,\n"
        "              owner: context.repo.owner,\n"
        "              repo: context.repo.repo,\n"
        "              body: '## repo-guard\\n\\n```\\n' + output.slice(0, 60000) + '\\n```',\n"
        "            });\n"
    )


def cmd_init(args: Sequence[str]) -> int:
    """Add a `.ai/` context hub to an existing project."""
    parser = argparse.ArgumentParser(
        prog="repo-guard init",
        description="Add a .ai/ context hub to an existing project.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    raw = parsed.dir_path or parsed.path or "."
    target = _validate_dir(raw)
    if target is None:
        return 1

    lang = detect_lang(target)
    if lang == "unknown":
        print("Could not detect language. Defaulting to TypeScript.")
        lang = "ts"

    print(f"Adding .ai/ context hub to {raw} (detected: {lang})")
    generate_ai_hub(target, lang)
    print(f"\n  ✓ Done. Run: cat {target / '.ai' / 'INDEX.md'}")
    return 0


def cmd_ci(args: Sequence[str]) -> int:
    """Generate a safe GitHub Actions PR quality gate workflow."""
    parser = argparse.ArgumentParser(
        prog="repo-guard ci",
        description="Generate .github/workflows/slop-check.yml for PR quality gating.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument(
        "--threshold", "-t", default="70",
        help="Minimum passing quality/drift score (default: 70)",
    )
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    raw = parsed.dir_path or parsed.path or "."
    target = _validate_dir(raw)
    if target is None:
        return 1
    if not _NUMERIC_RE.match(str(parsed.threshold)):
        sys.stderr.write(f"ERROR: --threshold must be a number, got '{parsed.threshold}'\n")
        return 2

    wf_dir = target / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    wf_file = wf_dir / "slop-check.yml"
    wf_file.write_text(render_ci_workflow(str(parsed.threshold)), encoding="utf-8")

    print(f"✓ Generated GitHub Actions workflow at {wf_file}")
    print(
        f"  PRs will now be automatically checked with repo-guard against "
        f"threshold {parsed.threshold}."
    )
    return 0


def _count_convention_mentions(filepath: Path) -> int:
    """Count lines mentioning naming conventions in a markdown rule file."""
    try:
        lines = filepath.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0
    return sum(1 for line in lines if _CONVENTION_STYLE_RE.search(line))


def _check_claude_alignment(agents: Path, claude: Path) -> int:
    """Verify symlink and convention-count alignment between AGENTS.md and CLAUDE.md."""
    issues = 0
    if not (agents.is_file() and claude.is_file()):
        return issues

    link_target = os.readlink(claude) if claude.is_symlink() else ""
    if link_target == "AGENTS.md":
        print("  ✓ CLAUDE.md -> AGENTS.md symlink")
    else:
        print("  ⚠ CLAUDE.md is not symlinked to AGENTS.md (run: ln -sf AGENTS.md CLAUDE.md)")
        issues += 1

    agents_count = _count_convention_mentions(agents)
    claude_count = _count_convention_mentions(claude)
    if agents_count != claude_count:
        print(
            f"  ⚠ Convention counts differ: AGENTS.md ({agents_count}) "
            f"vs CLAUDE.md ({claude_count})"
        )
        issues += 1
    return issues


def cmd_sync(args: Sequence[str]) -> int:
    """Validate AGENTS.md, CLAUDE.md, and .cursorrules alignment."""
    parser = argparse.ArgumentParser(
        prog="repo-guard sync",
        description="Validate AGENTS.md, CLAUDE.md, and .cursorrules alignment.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    raw = parsed.dir_path or parsed.path or "."
    target = _validate_dir(raw)
    if target is None:
        return 1

    print(f"Validating convention files in {raw}")
    issues = 0
    for name in ("AGENTS.md", "CLAUDE.md", ".cursorrules"):
        if (target / name).is_file():
            print(f"  ✓ {name} found")
        else:
            print(f"  ⚠ {name} missing")
            issues += 1

    issues += _check_claude_alignment(target / "AGENTS.md", target / "CLAUDE.md")
    print()
    if issues == 0:
        print("  ✓ All convention files aligned and valid.")
    else:
        print(f"  {issues} issue(s) found. Run repo-guard taste to regenerate.")
    return 0


def _quick_quality_summary(target: Path, no_security: bool) -> str:
    """Run slop_detector JSON check and return a one-line Code Health summary."""
    env = os.environ.copy()
    src_dir = str(Path(__file__).resolve().parent)
    env["PYTHONPATH"] = src_dir + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "slop_detector", str(target), "--json"]
    if no_security:
        cmd.append("--no-security")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)
        data = json.loads(proc.stdout)
        score = data.get("score", "N/A")
        count = len(data.get("findings", []))
        return f"  Code Health: {score}/100 (Findings: {count})"
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return "  Code Health: N/A"


def cmd_health(args: Sequence[str]) -> int:
    """Inspect project AI-readiness hub, rule files, and quick Code Health score."""
    parser = argparse.ArgumentParser(
        prog="repo-guard health",
        description="Inspect project AI readiness and quick Code Health score.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--no-security", action="store_true", help="Skip Semgrep SAST pass")
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    raw = parsed.dir_path or parsed.path or "."
    target = _validate_dir(raw)
    if target is None:
        return 1

    print(f"AI Health Report — {target.resolve().name}")
    print("=" * 60)
    ai_dir = target / ".ai"
    if ai_dir.is_dir():
        print("  ✓ .ai/ context hub present")
        if (ai_dir / "INDEX.md").is_file():
            print("    - .ai/INDEX.md found")
        if (ai_dir / "taste.md").is_file():
            print("    - .ai/taste.md (taste profile) found")
    else:
        print("  ⚠ .ai/ context hub missing (run repo-guard init)")

    for rule_file in ("AGENTS.md", "CLAUDE.md", ".cursorrules"):
        mark = "✓" if (target / rule_file).is_file() else "⚠"
        status = "present" if mark == "✓" else "missing"
        print(f"  {mark} {rule_file} {status}")

    tracked = gitignore_filter.walk_files(
        target.resolve(),
        exclude_dirs={".git", "node_modules", "target", "__pycache__", ".venv", "venv"},
        respect_gitignore=True,
    )
    print(f"  Files tracked: {len(tracked)}")
    print("\nRunning quick quality check...")
    print(_quick_quality_summary(target, parsed.no_security))
    print("=" * 60)
    return 0


def _scaffold_language_files(target: Path, name: str, lang: str) -> None:
    """Create starter project files for `lang`, using native tooling when present."""
    if lang == "py":
        _scaffold_python(target, name)
    elif lang == "ts":
        _scaffold_typescript(target, name)
    elif lang == "rs":
        _scaffold_rust(target, name)
    elif lang == "go":
        _scaffold_go(target, name)


def _scaffold_python(target: Path, name: str) -> None:
    """Scaffold a starter Python project using `uv` or manual layout."""
    if shutil.which("uv"):
        subprocess.run(
            ["uv", "init", name, "--app", "--python", "3.12"],
            cwd=target.parent, capture_output=True, check=False,
        )
        (target / "src").mkdir(parents=True, exist_ok=True)
        (target / "tests").mkdir(parents=True, exist_ok=True)
        print("  ✓ Python project (uv init)")
        return
    (target / "src").mkdir(parents=True, exist_ok=True)
    (target / "tests").mkdir(parents=True, exist_ok=True)
    (target / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "0.1.0"\nrequires-python = ">=3.12"\n',
        encoding="utf-8",
    )
    (target / "src" / "__init__.py").write_text(f"# {name}\n", encoding="utf-8")
    (target / "src" / "main.py").write_text(
        f'"""{name} — entry point."""\n\n\ndef main() -> None:\n    """Run application."""\n    ...\n',
        encoding="utf-8",
    )
    print("  ✓ Python project (manual)")


def _scaffold_typescript(target: Path, name: str) -> None:
    """Scaffold a starter TypeScript project."""
    (target / "src").mkdir(parents=True, exist_ok=True)
    (target / "tests").mkdir(parents=True, exist_ok=True)
    if shutil.which("npm"):
        subprocess.run(["npm", "init", "-y"], cwd=target, capture_output=True, check=False)
        print("  ✓ TypeScript project (npm init)")
    else:
        (target / "package.json").write_text("{}\n", encoding="utf-8")
        print("  ✓ TypeScript project (manual)")
    (target / "src" / "index.ts").write_text(f"// {name} — entry point\n\nexport {{}};\n", encoding="utf-8")


def _scaffold_rust(target: Path, name: str) -> None:
    """Scaffold a starter Rust project."""
    if shutil.which("cargo"):
        subprocess.run(["cargo", "init", str(target)], capture_output=True, check=False)
        print("  ✓ Rust project (cargo init)")
        return
    (target / "src").mkdir(parents=True, exist_ok=True)
    (target / "Cargo.toml").write_text(
        f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n',
        encoding="utf-8",
    )
    (target / "src" / "main.rs").write_text('fn main() {\n    println!("Hello, world!");\n}\n', encoding="utf-8")
    print("  ✓ Rust project (manual)")


def _scaffold_go(target: Path, name: str) -> None:
    """Scaffold a starter Go project."""
    (target / "src").mkdir(parents=True, exist_ok=True)
    if shutil.which("go"):
        subprocess.run(["go", "mod", "init", name], cwd=target, capture_output=True, check=False)
        print("  ✓ Go project (go mod init)")
        return
    (target / "go.mod").write_text(f"module {name}\n\ngo 1.23\n", encoding="utf-8")
    (target / "src" / "main.go").write_text("package main\n\nfunc main() {}\n", encoding="utf-8")
    print("  ✓ Go project (manual)")


def cmd_new(args: Sequence[str]) -> int:
    """Create a new project scaffold with `.ai/` context hub."""
    parser = argparse.ArgumentParser(
        prog="repo-guard new",
        description="Create a new project with native layout and .ai/ context hub.",
    )
    parser.add_argument("name", help="Project directory name")
    parser.add_argument("--lang", choices=["py", "ts", "rs", "go"], default="ts")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Parent directory")
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    if not _PROJECT_NAME_RE.match(parsed.name):
        sys.stderr.write("ERROR: invalid name (use [a-zA-Z0-9._-])\n")
        return 1

    parent = Path(parsed.dir_path) if parsed.dir_path else Path.cwd()
    target = parent / parsed.name
    if target.exists():
        sys.stderr.write(f"ERROR: {target} exists\n")
        return 1

    print(f"Creating {parsed.name} ({parsed.lang})")
    _scaffold_language_files(target, parsed.name, parsed.lang)
    (target / "README.md").write_text(
        f"# {parsed.name}\n\n> TODO: description\n\n## AI context\n\n"
        "Start at `.ai/INDEX.md`.\n",
        encoding="utf-8",
    )
    (target / ".gitignore").write_text(_GITIGNORE_TEMPLATE, encoding="utf-8")
    generate_ai_hub(target, parsed.lang)
    print(f"\n  ✓ Created {parsed.name}")
    return 0
