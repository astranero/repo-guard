#!/usr/bin/env python3
"""
context_scaffold — Manifest-derived `AGENTS.md` generation & deterministic context utility checks.

Generates concise, command-and-boundary-first `AGENTS.md` files (with optional
`CLAUDE.md -> AGENTS.md` symlink and opt-in `.agents/` progressive disclosure)
without creating ignored `.ai/` prose hubs.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import config as _config

CONTEXT_DOC_NAMES: tuple[str, ...] = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")

_TODO_STUB_RE = re.compile(r"(?:\bTODO\s*:|\bTBD\b|\bFIXME\s*:|<your[-_\s])", re.IGNORECASE)
_VERIFY_CMD_RE = re.compile(
    r"(?:\b(?:pytest|vitest|jest|playwright|mypy|ruff|eslint|biome|phpunit|rspec)\b"
    r"|\bpython3?\s+-m\s+(?:unittest|pytest)\b"
    r"|\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:test|lint|build|check|typecheck|verify)\b"
    r"|\b(?:uv|poetry)\s+run\s+\S+"
    r"|\bcargo\s+(?:test|clippy|check|build)\b"
    r"|\bgo\s+(?:test|vet|build)\b"
    r"|\bmake\s+(?:test|check|lint|verify|build)\b"
    r"|\b(?:gradle|gradlew|mvn)\s+(?:test|check|verify|build)\b"
    r"|\bdotnet\s+(?:test|build)\b"
    r"|(?:\./|\bbash\s+|\bsh\s+)[A-Za-z0-9_./-]*(?:verify|test|check)[A-Za-z0-9_.-]*\.sh\b"
    r"|\bagent[-_]os\s+verify\b"
    r"|\b(?:repo-guard|ai-repo)\s+(?:check|quality|drift|value-stream|arch|reflect)\b)",
    re.IGNORECASE,
)
_MAKE_TARGET_RE = re.compile(r"^(test|check|lint|verify|build)\s*:(?!=)", re.MULTILINE)
_TOOL_BACKED_RE = re.compile(
    r"\b(?:eslint|ruff|prettier|biome|black|flake8|mypy|pyright|tsc|tsconfig|"
    r"clippy|golangci-lint|repo-guard|pre-commit|editorconfig)\b",
    re.IGNORECASE,
)
_MECHANICAL_PROSE_RE = re.compile(
    r"(?:"
    r"\b(?:never|don'?t|do\s+not|avoid|ban|forbid|no)\b[^.\n]{0,40}"
    r"(?:console\.log|debugger|print\(|unused\s+imports?|trailing\s+(?:whitespace|spaces|commas)|"
    r"@ts-ignore|@ts-nocheck|eslint-disable|`var`|\bvar\s+declarations?|semicolons?)"
    r"|\b(?:always|must)\b[^.\n]{0,40}"
    r"(?:indent\s+with\s+\d+\s+spaces|use\s+(?:single|double)\s+quotes|"
    r"sort\s+imports|add\s+trailing\s+commas|end\s+lines?\s+with\s+semicolons?|"
    r"format\s+with\s+\d+\s+spaces|keep\s+lines?\s+(?:under|below|<=)\s*\d+)"
    r")",
    re.IGNORECASE,
)
_LAYOUT_ROLES: tuple[tuple[str, str], ...] = (
    ("src", "Core source modules"),
    ("app", "Application source"),
    ("lib", "Shared library code"),
    ("pkg", "Exported packages"),
    ("cmd", "CLI / binary entrypoints"),
    ("frontend", "Frontend web application"),
    ("backend", "Backend API / services"),
    ("packages", "Monorepo workspace packages"),
    ("tests", "Automated test suite"),
    ("scripts", "Automation & helper scripts"),
    ("docs", "Project documentation"),
)
_NPM_SCRIPT_ORDER: tuple[str, ...] = ("test", "lint", "typecheck", "check", "verify", "build")


def find_primary_context_doc(root: Path) -> Path | None:
    """Return the first existing context file among AGENTS.md, CLAUDE.md, and GEMINI.md."""
    for name in CONTEXT_DOC_NAMES:
        cand = root / name
        if cand.is_file():
            return cand
    return None


def find_mechanical_prose_rules(text: str) -> list[tuple[int, str]]:
    """Find prose rules in AGENTS.md that duplicate mechanical linter/formatter checks."""
    hits: list[tuple[int, str]] = []
    in_fence = False
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped or stripped.startswith("#"):
            continue
        if _TOOL_BACKED_RE.search(stripped):
            continue
        if _MECHANICAL_PROSE_RE.search(stripped):
            hits.append((lineno, stripped[:120]))
    return hits


def evaluate_context_doc(text: str, *, max_lines: int = 150) -> dict[str, Any]:
    """Deterministically evaluate conciseness, placeholder stubs, verify commands, and prose bloat."""
    lines = text.splitlines()
    line_count = len(lines)
    todo_count = sum(1 for ln in lines if _TODO_STUB_RE.search(ln))
    has_verify = bool(_VERIFY_CMD_RE.search(text))
    too_long = line_count > max_lines
    mechanical_hits = find_mechanical_prose_rules(text)
    mechanical_count = len(mechanical_hits)
    issues: list[str] = []
    if too_long:
        issues.append(f"{line_count} lines (> {max_lines}) — trim to protect agent prefill/token budget")
    if todo_count:
        issues.append(f"contains {todo_count} unfilled TODO/TBD placeholder stub(s)")
    if not has_verify:
        issues.append("missing runnable verify/test command (e.g., pytest, unittest, npm test, repo-guard check)")
    if mechanical_count >= 2:
        issues.append(
            f"contains {mechanical_count} mechanical style/lint prose rule(s) — "
            "push them into linters or `repo-guard rule add` and delete redundant prose"
        )
    return {
        "line_count": line_count,
        "too_long": too_long,
        "todo_count": todo_count,
        "has_verify_command": has_verify,
        "mechanical_prose_count": mechanical_count,
        "mechanical_prose_lines": [ln for ln, _ in mechanical_hits],
        "issues": issues,
    }


def _read_structured_file(path: Path, parser: Callable[[str], Any]) -> dict[str, Any]:
    """Read and parse a TOML/JSON mapping file safely, returning `{}` on error."""
    if not path.is_file():
        return {}
    try:
        data = parser(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _has_python_project(root: Path, pyproj: dict[str, Any]) -> bool:
    """Return True if `root` contains Python manifests or top-level/src `.py` files."""
    if pyproj or any((root / m).is_file() for m in ("setup.py", "requirements.txt", "Pipfile")):
        return True
    src_dir = root / "src"
    return any(root.glob("*.py")) or (src_dir.is_dir() and any(src_dir.glob("*.py")))


def _pick_python_test_cmd(root: Path, tool_cfg: dict[str, Any], opt_deps: str, prefix: str) -> str:
    """Choose the best Python test runner command for `root`."""
    if "pytest" in tool_cfg or "pytest" in opt_deps:
        return f"{prefix}pytest"
    if (root / "tests").is_dir():
        env_prefix = "PYTHONPATH=src " if (root / "src").is_dir() else ""
        return f"{env_prefix}python3 -m unittest discover -s tests"
    return f"{prefix}python3 -m unittest discover"


def _detect_python_commands(root: Path, stack: list[str], cmds: list[str]) -> None:
    """Inspect Python manifests and test layout to derive runnable commands."""
    pyproj = _read_structured_file(root / "pyproject.toml", tomllib.loads)
    if not _has_python_project(root, pyproj):
        return
    stack.append("Python")
    tool_cfg = pyproj.get("tool") if isinstance(pyproj.get("tool"), dict) else {}
    proj_cfg = pyproj.get("project") if isinstance(pyproj.get("project"), dict) else {}
    opt_deps = str(proj_cfg.get("optional-dependencies") or "").lower()
    prefix = "uv run " if (root / "uv.lock").is_file() else ""
    cmds.append(_pick_python_test_cmd(root, tool_cfg, opt_deps, prefix))
    for tool_name, cmd_tail in (("ruff", "ruff check ."), ("mypy", "mypy .")):
        if tool_name in tool_cfg:
            cmds.append(f"{prefix}{cmd_tail}")


def _detect_node_pm(root: Path) -> str:
    """Detect JS/TS package manager from lockfile markers."""
    for lockfile, pm in (
        ("pnpm-lock.yaml", "pnpm"),
        ("yarn.lock", "yarn"),
        ("bun.lock", "bun"),
        ("bun.lockb", "bun"),
    ):
        if (root / lockfile).is_file():
            return pm
    return "npm"


def _detect_node_commands(root: Path, stack: list[str], cmds: list[str]) -> None:
    """Inspect `package.json` scripts and lockfiles to derive JS/TS commands."""
    pkg = _read_structured_file(root / "package.json", json.loads)
    if not pkg:
        return
    stack.append("TypeScript" if (root / "tsconfig.json").is_file() else "JavaScript/Node")
    pm = _detect_node_pm(root)
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    for key in _NPM_SCRIPT_ORDER:
        val = str(scripts.get(key) or "")
        if val and "no test specified" not in val.lower():
            cmds.append(f"{pm} test" if key == "test" else f"{pm} run {key}")


def _detect_other_commands(root: Path, stack: list[str], cmds: list[str]) -> None:
    """Detect Rust, Go, Makefile, and verify.sh commands."""
    if (root / "Cargo.toml").is_file():
        stack.append("Rust")
        cmds.extend(["cargo test", "cargo clippy --all-targets"])
    if (root / "go.mod").is_file():
        stack.append("Go")
        cmds.extend(["go test ./...", "go vet ./..."])
    for rel in ("verify.sh", "scripts/verify.sh"):
        if (root / rel).is_file():
            cmds.append(f"./{rel}")
    makefile = root / "Makefile"
    if makefile.is_file():
        text = makefile.read_text(encoding="utf-8", errors="replace")
        for target in _MAKE_TARGET_RE.findall(text)[:3]:
            cmds.append(f"make {target}")


def detect_project_profile(root: Path) -> dict[str, Any]:
    """Detect stack, verify commands, repository layout, and declared layers."""
    root_path = Path(root).resolve()
    stack: list[str] = []
    cmds: list[str] = []
    _detect_python_commands(root_path, stack, cmds)
    _detect_node_commands(root_path, stack, cmds)
    _detect_other_commands(root_path, stack, cmds)

    dedup_cmds = list(dict.fromkeys(cmds))
    dedup_cmds.append("repo-guard check . --no-sca")
    layout = [
        (f"{dirname}/", role)
        for dirname, role in _LAYOUT_ROLES
        if (root_path / dirname).is_dir()
    ][:8]
    cfg = _config.load(root_path)
    layers = list(((cfg.get("architecture") or {}).get("layers") or []))
    return {
        "name": root_path.name,
        "stack": stack or ["General"],
        "commands": dedup_cmds[:8],
        "layout": layout,
        "layers": layers,
    }


def render_agents_md(root: Path) -> str:
    """Render a concise, command-and-boundary-first `AGENTS.md` (<150 lines, 0 TODO stubs)."""
    profile = detect_project_profile(root)
    lines = [
        f"# AGENTS.md — {profile['name']}",
        "",
        f"- **Stack:** {', '.join(profile['stack'])}",
        "- **State & Config:** `.repo-guard/` (created lazily when needed; reads legacy `.ai/` fallback)",
        "",
        "## Verify & Test Commands",
        "",
        "Run after edits before finishing:",
        "",
        "```bash",
        *profile["commands"],
        "```",
    ]
    if profile["layout"]:
        lines.extend(["", "## Repository Layout", ""])
        lines.extend(f"- `{folder}` — {role}" for folder, role in profile["layout"])
    if profile["layers"]:
        lines.extend(["", "## Architecture Boundaries", ""])
        for spec in profile["layers"]:
            allowed = ", ".join(spec.get("may_depend_on") or ()) or "none"
            lines.append(f"- `{spec.get('name', '?')}` (`{spec.get('path', '?')}`) may depend on: {allowed}")
    lines.extend([
        "",
        "## Engineering Guardrails",
        "",
        "- Keep functions `<= 60` lines (cyclomatic `<= 12`, cognitive `<= 15`) and modules `<= 600` lines.",
        "- Keep classes cohesive (`LCOM4 == 1`); avoid cross-module private imports and bare `except: pass`.",
        "- Use parameterized SQL, list-form `subprocess` calls (no `shell=True`), and zero hardcoded secrets.",
        "- Every test must assert real behavior (no assertion-free or tautological assertions).",
        "",
    ])
    return "\n".join(lines)


def _write_optional_agents_dir(
    target: Path, profile: dict[str, Any], force: bool,
) -> tuple[list[str], list[str]]:
    """Create opt-in native `.agents/rules/` and `.agents/skills/` progressive disclosure files."""
    created: list[str] = []
    skipped: list[str] = []
    cmd_block = "\n".join(profile["commands"])
    files = {
        ".agents/rules/project-rules.md": (
            f"# Project Rules — {profile['name']}\n\n"
            "- Run the verify commands in `AGENTS.md` after every code change.\n"
            "- Keep changes small, cohesive, and covered by behavioral tests.\n"
        ),
        ".agents/skills/verify/SKILL.md": (
            "---\n"
            "name: verify\n"
            f"description: Run tests and repo-guard verification gates for {profile['name']}.\n"
            "---\n\n"
            f"# Verify {profile['name']}\n\n"
            "```bash\n"
            f"{cmd_block}\n"
            "```\n"
        ),
    }
    for rel, content in files.items():
        dest = target / rel
        if dest.exists() and not force:
            skipped.append(rel)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        created.append(rel)
    return created, skipped


def _ensure_claude_symlink(target: Path, force: bool) -> str:
    """Create `CLAUDE.md -> AGENTS.md` symlink without clobbering an existing custom CLAUDE.md.

    Returns `'created'`, `'preserved'`, or `'skipped'`.
    """
    claude = target / "CLAUDE.md"
    if claude.is_symlink():
        if claude.readlink().name == "AGENTS.md":
            return "preserved"
        if not force:
            return "skipped"
        claude.unlink()
    elif claude.exists():
        if not force:
            return "skipped"
        claude.unlink()
    try:
        claude.symlink_to("AGENTS.md")
        return "created"
    except OSError:
        return "skipped"


def generate_agent_context(
    target: Path,
    *,
    force: bool = False,
    claude_symlink: bool = True,
    with_agents_dir: bool = False,
) -> dict[str, Any]:
    """Generate command-backed `AGENTS.md`, optional `CLAUDE.md` symlink, and opt-in `.agents/`."""
    target_path = Path(target)
    created: list[str] = []
    skipped: list[str] = []

    agents = target_path / "AGENTS.md"
    if agents.exists() and not force:
        skipped.append("AGENTS.md")
    else:
        agents.write_text(render_agents_md(target_path), encoding="utf-8")
        created.append("AGENTS.md")

    claude_linked = False
    if claude_symlink:
        status = _ensure_claude_symlink(target_path, force)
        claude_linked = status in ("created", "preserved")
        if status == "created":
            created.append("CLAUDE.md -> AGENTS.md")
        elif status == "skipped":
            skipped.append("CLAUDE.md")

    if with_agents_dir:
        c_dir, s_dir = _write_optional_agents_dir(target_path, detect_project_profile(target_path), force)
        created.extend(c_dir)
        skipped.extend(s_dir)

    return {
        "agents_path": str(agents),
        "claude_symlinked": claude_linked,
        "created": created,
        "skipped": skipped,
    }


def _jit_layer_hints(root: Path, rel: str, cfg: dict[str, Any] | None) -> list[str]:
    """Check single-file architectural layer boundaries and emit 1-line warnings."""
    layers = ((cfg or {}).get("architecture") or {}).get("layers") or []
    if not layers:
        return []
    import dep_graph

    return [
        f"JIT layer boundary: {src} ({src_layer}) must not import {dst} ({dst_layer})"
        for src, dst, src_layer, dst_layer in dep_graph.file_layer_violations(root, rel, layers)
    ][:3]


def _jit_coupling_cache_path(root: Path) -> Path:
    """Return per-repo JIT coupling cache file path outside the repository tree."""
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    base = Path(override).expanduser().resolve() if override else (Path.home() / ".cache" / "repo-guard")
    digest = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:12]
    try:
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        return base / f"jit-coupling-{digest}.json"
    except OSError:
        fb = Path(tempfile.gettempdir()) / "repo-guard-jit-cache"
        fb.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fb / f"jit-coupling-{digest}.json"


def _git_head_token(root: Path) -> str:
    """Return short HEAD SHA for cache invalidation, or empty string outside git."""
    if not (root / ".git").exists():
        return ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=1.5,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except (subprocess.SubprocessError, OSError):
        return ""


def _tally_git_cochanges(raw_log: str) -> tuple[Counter[str], Counter[tuple[str, str]]]:
    """Tally per-file and pair commit counts from `--pretty=format:__RG_C__ --name-only`."""
    file_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()
    for block in raw_log.split("__RG_C__"):
        files = sorted({ln.strip().replace("\\", "/") for ln in block.splitlines() if ln.strip()})
        for fpath in files:
            file_counts[fpath] += 1
        if 2 <= len(files) <= 20:
            for idx, first in enumerate(files):
                for second in files[idx + 1:]:
                    pair_counts[(first, second)] += 1
    return file_counts, pair_counts


def _build_partner_index(
    file_counts: Counter[str], pair_counts: Counter[tuple[str, str]],
) -> dict[str, list[dict[str, Any]]]:
    """Build top-3 partner lookup for pairs with >=3 shared commits and >=60% coupling."""
    partners: dict[str, list[dict[str, Any]]] = {}
    for (first, second), shared in pair_counts.items():
        if shared < 3:
            continue
        ratio = shared / max(1, min(file_counts[first], file_counts[second]))
        if ratio < 0.60:
            continue
        pct = round(ratio * 100.0, 1)
        partners.setdefault(first, []).append({"partner": second, "pct": pct, "shared": shared})
        partners.setdefault(second, []).append({"partner": first, "pct": pct, "shared": shared})
    for key in partners:
        partners[key].sort(key=lambda item: (-item["pct"], -item["shared"], item["partner"]))
        partners[key] = partners[key][:3]
    return partners


def _compute_jit_coupling_map(root: Path) -> dict[str, list[dict[str, Any]]]:
    """Compute high-signal co-change partners (>=60% coupling, >=3 shared commits)."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "-n120", "--name-only", "--pretty=format:__RG_C__", "--no-renames"],
            capture_output=True, text=True, timeout=2.0, errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return {}
    if proc.returncode != 0 or not proc.stdout.strip():
        return {}
    file_counts, pair_counts = _tally_git_cochanges(proc.stdout)
    return _build_partner_index(file_counts, pair_counts)


def _load_jit_coupling_map(root: Path, *, ttl_seconds: float = 300.0) -> dict[str, list[dict[str, Any]]]:
    """Load cached co-change partner map keyed by `(root, HEAD)` with TTL."""
    head = _git_head_token(root)
    if not head:
        return {}
    cache_file = _jit_coupling_cache_path(root)
    cached = _read_structured_file(cache_file, json.loads)
    if cached.get("head") == head and (time.time() - float(cached.get("ts") or 0.0)) < ttl_seconds:
        mapping = cached.get("partners")
        if isinstance(mapping, dict):
            return mapping
    mapping = _compute_jit_coupling_map(root)
    try:
        cache_file.write_text(json.dumps({"head": head, "ts": time.time(), "partners": mapping}), encoding="utf-8")
    except OSError:
        pass
    return mapping


def _jit_coupling_hints(
    root: Path, rel: str, *, touched_files: set[str] | None = None,
) -> list[str]:
    """Return up to 2 concise coupling reminders for untouched co-change partners."""
    touched = {p.replace("\\", "/").lstrip("./") for p in (touched_files or ())}
    hints: list[str] = []
    for item in _load_jit_coupling_map(root).get(rel) or ():
        partner = str(item.get("partner") or "")
        if not partner or partner in touched or not (root / partner).is_file():
            continue
        pct = float(item.get("pct") or 0.0)
        hints.append(
            f"JIT context: {rel} frequently changes with {partner} ({pct:.0f}% coupling) — "
            f"verify whether {partner} needs updating"
        )
        if len(hints) >= 2:
            break
    return hints


def collect_jit_context_hints(
    target: Path,
    root: Path,
    cfg: dict[str, Any] | None = None,
    *,
    touched_files: set[str] | None = None,
) -> list[str]:
    """Collect fast (<50ms) layer-boundary and temporal-coupling JIT hints for one edited file."""
    if ((cfg or {}).get("ai_guard") or {}).get("jit_hints") is False:
        return []
    root_path = Path(root).resolve()
    try:
        rel = Path(target).resolve().relative_to(root_path).as_posix()
    except (ValueError, OSError):
        return []
    hints = _jit_layer_hints(root_path, rel, cfg)
    hints.extend(_jit_coupling_hints(root_path, rel, touched_files=touched_files))
    return hints[:4]
