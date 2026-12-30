#!/usr/bin/env python3
"""
cli_scaffolding — Pure-Python scaffolding, migration, and repo-readiness commands.

Implements `init`, `ci`, `sync`, `health`, `new`, and `migrate` cross-platform
with zero Bash dependency so `uv tool install repo-guard` / `pip install repo-guard`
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
from typing import Any, Sequence

import context_scaffold
import gitignore_filter
import state_paths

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


# Pass GitHub refs via `env:` instead of inline `${{ ... }}` in `run:` to
# prevent shell command injection (CWE-78) via crafted branch names.
_CI_WORKFLOW_TEMPLATE = (
    "name: AI Quality Check\n\n"
    "on:\n  pull_request:\n    branches: [main, master, dev]\n\n"
    "permissions:\n  contents: read\n\n"
    "jobs:\n  quality:\n    runs-on: ubuntu-latest\n    timeout-minutes: 10\n"
    "    permissions:\n      contents: read\n      pull-requests: write\n"
    "    steps:\n"
    "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
    "        with:\n          fetch-depth: 0\n          persist-credentials: false\n\n"
    "      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0\n"
    "        with:\n          python-version: '3.12'\n\n"
    "      - name: Install repo-guard\n        run: |\n"
    "          pip install --quiet uv\n          uv tool install repo-guard\n"
    '          echo "$HOME/.local/bin" >> "$GITHUB_PATH"\n\n'
    "      # Optional SAST pass (LGPL-2.1 Opengrep): https://github.com/opengrep/opengrep/releases\n"
    "      - name: Install opengrep (optional)\n        env:\n          GH_TOKEN: ${{ github.token }}\n"
    "        run: |\n"
    '          gh release download -R opengrep/opengrep -p "opengrep_manylinux_x86" -D "$HOME/.local/bin"\n'
    '          chmod +x "$HOME/.local/bin/opengrep_manylinux_x86"\n'
    '          mv "$HOME/.local/bin/opengrep_manylinux_x86" "$HOME/.local/bin/opengrep"\n'
    "        continue-on-error: true\n\n"
    "      - name: Check changed files only\n        env:\n          BASE_REF: ${{ github.base_ref }}\n"
    '          THRESHOLD: "__THRESHOLD__"\n        run: |\n          set -o pipefail\n'
    '          repo-guard check . \\\n            --diff "origin/$BASE_REF...HEAD" \\\n'
    '            --threshold "$THRESHOLD" \\\n            2>&1 | tee check_output.txt\n\n'
    "      - name: Comment on the pull request\n        if: always() && github.event.pull_request.head.repo.full_name == github.repository\n"
    "        uses: actions/github-script@3a2844b7e9c422d3c10d287c895573f7108da1b3 # v9.0.0\n"
    "        with:\n          script: |\n            const fs = require('fs');\n"
    "            if (!fs.existsSync('check_output.txt')) return;\n"
    "            const output = fs.readFileSync('check_output.txt', 'utf8');\n"
    "            await github.rest.issues.createComment({\n"
    "              issue_number: context.issue.number, owner: context.repo.owner, repo: context.repo.repo,\n"
    "              body: '## repo-guard\\n\\n```\\n' + output.slice(0, 60000) + '\\n```',\n"
    "            });\n"
)


def render_ci_workflow(threshold: str) -> str:
    """Render the SHA-pinned, least-privilege GitHub Actions PR workflow YAML."""
    return _CI_WORKFLOW_TEMPLATE.replace("__THRESHOLD__", str(threshold))


def _print_context_summary(res: dict[str, Any]) -> None:
    """Print created and preserved agent context files."""
    for rel in res["created"]:
        print(f"  ✓ Created {rel}")
    for rel in res["skipped"]:
        print(f"  • Preserved existing {rel} (pass --force to overwrite)")


def _is_agent_os_compiled_agents(target: Path) -> bool:
    """Return True when `AGENTS.md` in an Agent OS governance repo is compiler-generated."""
    if not state_paths.is_agent_os_governance_dir(target):
        return False
    agents = target / "AGENTS.md"
    if not agents.is_file():
        return False
    try:
        text = agents.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return "<!-- Generated from .ai/" in text or "<!-- agent-os:start -->" in text


def cmd_init(args: Sequence[str]) -> int:
    """Generate a concise, command-backed `AGENTS.md` (no `.ai/` hub) for an existing project."""
    parser = argparse.ArgumentParser(
        prog="repo-guard init",
        description="Generate a concise, manifest-derived AGENTS.md and optional CLAUDE.md symlink.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--force", action="store_true", help="Overwrite existing AGENTS.md / CLAUDE.md")
    parser.add_argument("--no-claude-symlink", action="store_true", help="Skip creating CLAUDE.md -> AGENTS.md symlink")
    parser.add_argument("--with-agents-dir", action="store_true", help="Create opt-in .agents/rules and .agents/skills skeleton")
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    raw = parsed.dir_path or parsed.path or "."
    target = _validate_dir(raw)
    if target is None:
        return 1

    print(f"Initializing agent context in {raw}")
    protected_agents = _is_agent_os_compiled_agents(target)
    res = context_scaffold.generate_agent_context(
        target,
        force=bool(parsed.force) and not protected_agents,
        claude_symlink=not bool(parsed.no_claude_symlink),
        with_agents_dir=bool(parsed.with_agents_dir),
    )
    if protected_agents:
        res["skipped"] = [rel for rel in res["skipped"] if rel != "AGENTS.md"]
        print("  • Protected Agent OS compiled AGENTS.md (regenerate with `agent-os compile`)")
    _print_context_summary(res)
    if state_paths.has_legacy_boilerplate(target):
        print("  ℹ Legacy .ai/ boilerplate detected — run `repo-guard migrate --remove-boilerplate` to clean up.")
    print(f"\n  ✓ Done. Inspect: {target / 'AGENTS.md'}")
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
    """Validate AGENTS.md <-> CLAUDE.md alignment, optional .cursorrules, and legacy .ai/ drift."""
    parser = argparse.ArgumentParser(
        prog="repo-guard sync",
        description="Validate AGENTS.md and CLAUDE.md alignment (and check .cursorrules if present).",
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

    print(f"Validating agent context files in {raw}")
    issues = 0
    for name in ("AGENTS.md", "CLAUDE.md"):
        if (target / name).is_file():
            print(f"  ✓ {name} found")
        else:
            print(f"  ⚠ {name} missing")
            issues += 1

    issues += _check_claude_alignment(target / "AGENTS.md", target / "CLAUDE.md")
    if (target / ".cursorrules").is_file():
        print("  ℹ Legacy .cursorrules present (Cursor now reads AGENTS.md / .cursor/rules/*.mdc)")
    legacy_bp = state_paths.has_legacy_boilerplate(target)
    if legacy_bp:
        print(f"  ⚠ Dead .ai/ boilerplate detected ({len(legacy_bp)} file(s)) — run `repo-guard migrate --remove-boilerplate`")
        issues += 1
    print()
    if issues == 0:
        print("  ✓ All agent context files aligned and valid.")
    else:
        print(f"  {issues} issue(s) found. Run `repo-guard init` or `repo-guard migrate` to resolve.")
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


def _print_health_env_markers(target: Path) -> None:
    """Print native agent directories, lifecycle hooks, state dir, and legacy `.ai/` status."""
    native = [p for p in (".agents", ".claude", ".cursor/rules") if (target / p).is_dir()]
    if native:
        print(f"  ✓ Native agent dirs: {', '.join(native)}")
    hooks = [
        p for p in (".agents/hooks.json", ".claude/settings.json", ".cursor/hooks.json", ".codex/hooks.json")
        if (target / p).is_file()
    ]
    if hooks:
        print(f"  ✓ Agent hooks: {', '.join(hooks)}")
    if (target / ".ai" / "policies" / "role-permissions.yaml").is_file():
        print("  ✓ Agent OS governance (.ai/policies/role-permissions.yaml)")
    if state_paths.state_path(target).is_dir():
        print("  ✓ .repo-guard/ state directory present")
    legacy_bp = state_paths.has_legacy_boilerplate(target)
    if legacy_bp:
        print(f"  ⚠ Legacy .ai/ boilerplate ({len(legacy_bp)} file(s)) — run `repo-guard migrate --remove-boilerplate`")


def _print_health_context_section(target: Path) -> None:
    """Print agent context utility, symlink, native dirs, hooks, and `.repo-guard/` state status."""
    doc = context_scaffold.find_primary_context_doc(target)
    if doc is None:
        print("  ⚠ No AGENTS.md / CLAUDE.md / GEMINI.md found (run `repo-guard init`)")
    else:
        ev = context_scaffold.evaluate_context_doc(doc.read_text(encoding="utf-8", errors="replace"))
        if not ev["issues"]:
            print(f"  ✓ {doc.name} ({ev['line_count']} lines, verify command present, 0 TODO stubs)")
        else:
            print(f"  ⚠ {doc.name} ({ev['line_count']} lines): {'; '.join(ev['issues'])}")

    claude = target / "CLAUDE.md"
    if claude.is_symlink() and claude.readlink().name == "AGENTS.md":
        print("  ✓ CLAUDE.md -> AGENTS.md symlink")
    elif claude.is_file():
        print("  ⚠ CLAUDE.md is a regular file (recommend symlink -> AGENTS.md)")
    _print_health_env_markers(target)


def cmd_health(args: Sequence[str]) -> int:
    """Inspect agent context utility, hooks, state, and quick Code Health score."""
    parser = argparse.ArgumentParser(
        prog="repo-guard health",
        description="Inspect agent context utility, hooks, and quick Code Health score.",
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
    _print_health_context_section(target)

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


def _print_migrate_preserved(res: dict[str, Any], remove_boilerplate: bool) -> None:
    """Print boilerplate, preserved Agent OS/custom files, and `.ai/` removal status."""
    rm_verb = "Would remove boilerplate" if res["dry_run"] else "Removed boilerplate"
    for rel in res["removed_boilerplate"]:
        print(f"  ✓ {rm_verb}: {rel}")
    if res["boilerplate_detected"] and not remove_boilerplate:
        print(f"  ℹ {len(res['boilerplate_detected'])} untouched boilerplate file(s) left in .ai/ (pass --remove-boilerplate to prune)")
    if res.get("agent_os_governance"):
        print(f"  ✓ Preserved Agent OS governance tree (.ai/, {int(res.get('agent_os_files_preserved', 0))} files)")
    for rel in res["custom_files_kept"]:
        print(f"  • Preserved custom file: {rel}")
    if res["ai_dir_removed"]:
        print("  ✓ Removed empty .ai/ directory.")


def _render_migrate_report(res: dict[str, Any], remove_boilerplate: bool) -> None:
    """Print human-readable summary for `repo-guard migrate`."""
    mode = " (dry-run)" if res["dry_run"] else ""
    print(f"repo-guard migrate{mode} — {res['root']}")
    if not res["ai_dir_present"]:
        print("  ✓ No legacy .ai/ directory found — nothing to migrate.")
        return
    move_verb = "Would move" if res["dry_run"] else "Moved"
    for item in res["migrated"]:
        print(f"  ✓ {move_verb}: {item['from']} -> {item['to']}")
    for item in res["skipped_existing"]:
        print(f"  • Skipped (destination exists): {item['from']} -> {item['to']}")
    _print_migrate_preserved(res, remove_boilerplate)


def cmd_migrate(args: Sequence[str]) -> int:
    """Migrate legacy `.ai/` machine state into `.repo-guard/` and optionally prune boilerplate."""
    parser = argparse.ArgumentParser(
        prog="repo-guard migrate",
        description="Migrate legacy .ai/ state files into .repo-guard/ and optionally remove untouched boilerplate.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--remove-boilerplate", action="store_true", help="Delete untouched repo-guard .ai/ boilerplate files")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON summary")
    parsed, exit_code = _parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    raw = parsed.dir_path or parsed.path or "."
    target = _validate_dir(raw)
    if target is None:
        return 1

    res = state_paths.migrate_legacy_state(
        target,
        remove_boilerplate=bool(parsed.remove_boilerplate),
        dry_run=bool(parsed.dry_run),
    )
    if parsed.as_json:
        print(json.dumps(res, indent=2))
        return 0
    _render_migrate_report(res, bool(parsed.remove_boilerplate))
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
            cwd=target.parent, capture_output=True, timeout=60, check=False,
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
        subprocess.run(["npm", "init", "-y"], cwd=target, capture_output=True, timeout=60, check=False)
        print("  ✓ TypeScript project (npm init)")
    else:
        (target / "package.json").write_text("{}\n", encoding="utf-8")
        print("  ✓ TypeScript project (manual)")
    (target / "src" / "index.ts").write_text(f"// {name} — entry point\n\nexport {{}};\n", encoding="utf-8")


def _scaffold_rust(target: Path, name: str) -> None:
    """Scaffold a starter Rust project."""
    if shutil.which("cargo"):
        subprocess.run(["cargo", "init", str(target)], capture_output=True, timeout=60, check=False)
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
        subprocess.run(["go", "mod", "init", name], cwd=target, capture_output=True, timeout=60, check=False)
        print("  ✓ Go project (go mod init)")
        return
    (target / "go.mod").write_text(f"module {name}\n\ngo 1.23\n", encoding="utf-8")
    (target / "src" / "main.go").write_text("package main\n\nfunc main() {}\n", encoding="utf-8")
    print("  ✓ Go project (manual)")


def cmd_new(args: Sequence[str]) -> int:
    """Create a new project scaffold with command-backed `AGENTS.md` and `CLAUDE.md` symlink."""
    parser = argparse.ArgumentParser(
        prog="repo-guard new",
        description="Create a new project with native layout and command-backed AGENTS.md.",
    )
    parser.add_argument("name", help="Project directory name")
    parser.add_argument("--lang", choices=["py", "ts", "rs", "go"], default="ts")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Parent directory")
    parser.add_argument("--no-claude-symlink", action="store_true", help="Skip CLAUDE.md -> AGENTS.md symlink")
    parser.add_argument("--with-agents-dir", action="store_true", help="Create opt-in .agents/ rules & skills skeleton")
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
        f"# {parsed.name}\n\n## Agent Context\n\n"
        "See `AGENTS.md` for test, verification, and guardrail commands.\n",
        encoding="utf-8",
    )
    (target / ".gitignore").write_text(_GITIGNORE_TEMPLATE, encoding="utf-8")
    res = context_scaffold.generate_agent_context(
        target,
        claude_symlink=not bool(parsed.no_claude_symlink),
        with_agents_dir=bool(parsed.with_agents_dir),
    )
    _print_context_summary(res)
    print(f"\n  ✓ Created {parsed.name}")
    return 0
