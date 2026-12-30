#!/usr/bin/env python3
"""
structure-detector — audit a repo against best practices for AI/LLM agents.

Grounded in 2026 research on AI-agent repo structure:
- AGENTS.md (or CLAUDE.md / GEMINI.md) is the standardized machine-readable
  context layer. Keep it UNDER ~150 lines, free of unfilled TODO stubs, and
  backed by real executable verify/test commands.
- CLAUDE.md should be a symlink to the canonical AGENTS.md when both exist.
- Oversized source files are hard for agents to hold in context.

Deterministic, no deps. Emits findings + a 0-100 structure score.
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import context_scaffold
import gitignore_filter

AGENTS_MAX_LINES = 150      # research: token-budget ceiling for context files
BIG_FILE_LINES = 600        # a single file an agent must hold in context
_ASSERT_RE = re.compile(r"\bassert\b|\.assert[A-Z]\w*|\bexpect\(")
_TEST_FUNC_RE = re.compile(r"\bdef test_|\bit\(|\btest\(")

CODE_EXTS = {'.py', '.ts', '.tsx', '.js', '.jsx', '.rs', '.go', '.java',
             '.c', '.h', '.cpp', '.rb', '.php', '.cs', '.kt', '.swift'}
EXCLUDE_DIRS = {'.git', '__pycache__', '.venv', 'venv', 'node_modules', 'dist',
                'build', 'target', '.mypy_cache', '.pytest_cache', 'vendor'}


@dataclass
class StructureFinding:
    severity: str   # high | medium | low | info
    category: str   # "structure"
    message: str
    file: str = ""
    confidence: float = 0.9

    def to_dict(self) -> dict:
        return {"severity": self.severity, "category": self.category,
                "message": self.message, "file": self.file, "line": 0,
                "confidence": self.confidence}


def _check_claude_symlink(root: Path) -> list:
    """Verify `CLAUDE.md` symlinks to `AGENTS.md` when both exist."""
    claude = root / "CLAUDE.md"
    if (root / "AGENTS.md").is_file() and claude.exists() and not claude.is_symlink():
        return [StructureFinding(
            "low", "structure",
            "CLAUDE.md is a regular file — symlink it to AGENTS.md so there's one canonical source",
            "CLAUDE.md",
        )]
    if claude.is_symlink() and claude.readlink().name != "AGENTS.md":
        return [StructureFinding(
            "low", "structure",
            f"CLAUDE.md symlinks to '{claude.readlink()}', expected AGENTS.md",
            "CLAUDE.md",
        )]
    return []


def _check_context_files(root: Path, agents_max: int) -> list:
    """Check AGENTS.md/CLAUDE.md/GEMINI.md utility, CLAUDE.md symlink, and README."""
    findings = []
    doc = context_scaffold.find_primary_context_doc(root)
    if doc is None:
        findings.append(StructureFinding(
            "low", "structure",
            "No AGENTS.md — add a concise, command-backed context file for AI agents (`repo-guard init`)",
            "AGENTS.md",
        ))
    else:
        ev = context_scaffold.evaluate_context_doc(
            doc.read_text(encoding="utf-8", errors="replace"), max_lines=agents_max,
        )
        if ev["too_long"]:
            findings.append(StructureFinding(
                "low", "structure",
                f"{doc.name} is {ev['line_count']} lines (> {agents_max}) — trim to protect agent prefill/token budget",
                doc.name,
            ))
        if ev["todo_count"]:
            findings.append(StructureFinding(
                "low", "structure",
                f"{doc.name} contains {ev['todo_count']} unfilled TODO/TBD placeholder stub(s) — replace with real project details",
                doc.name,
            ))
        if not ev["has_verify_command"]:
            findings.append(StructureFinding(
                "low", "structure",
                f"{doc.name} has no runnable verify/test command — add concrete test/check commands",
                doc.name,
            ))
        if ev.get("mechanical_prose_count", 0) >= 2:
            findings.append(StructureFinding(
                "low", "structure",
                f"{doc.name} contains {ev['mechanical_prose_count']} mechanical style/lint prose rule(s) — "
                "push them into linters or `repo-guard rule add` and delete redundant prose",
                doc.name,
            ))

    findings.extend(_check_claude_symlink(root))
    if not any((root / name).exists() for name in ("README.md", "README.rst", "README")):
        findings.append(StructureFinding(
            "low", "structure", "No README — agents and humans lack an entry point", "README.md",
        ))
    return findings


def _fast_line_count(filepath: Path, big_file: int) -> int:
    """Count lines quickly via raw bytes, skipping files whose byte size cannot exceed `big_file`."""
    try:
        st = filepath.stat()
    except OSError:
        return 0
    if st.st_size <= big_file:
        return 0
    try:
        raw = filepath.read_bytes()
    except OSError:
        return 0
    if not raw:
        return 0
    return raw.count(b"\n") + (0 if raw.endswith(b"\n") else 1)


def _scan_large_and_test_files(root: Path, big_file: int) -> tuple[list, list, list]:
    """Walk code files, flag oversized files, and return `(large_findings, src_files, test_files)`."""
    findings, src_files, test_files = [], [], []
    resolved_root = root.resolve()
    candidates = gitignore_filter.walk_files(
        resolved_root, extensions=CODE_EXTS, exclude_dirs=EXCLUDE_DIRS, respect_gitignore=True,
    )
    for filepath in candidates:
        name = filepath.name.lower()
        (test_files if ("test" in name or "spec" in name) else src_files).append(filepath)
        line_count = _fast_line_count(filepath, big_file)
        if line_count > big_file:
            findings.append(StructureFinding(
                "low", "structure",
                f"Large file ({line_count} lines > {big_file}) — consider splitting for agent context",
                filepath.relative_to(resolved_root).as_posix(),
            ))
    return findings, src_files, test_files


def _analyze_structure_with_count(root: Path, cfg: dict | None = None) -> tuple[list, int]:
    root = Path(root)
    scfg = (cfg or {}).get("structure", {})
    agents_max = scfg.get("agents_max_lines", AGENTS_MAX_LINES)
    big_file = scfg.get("big_file_lines", BIG_FILE_LINES)

    findings = _check_context_files(root, agents_max)
    large_findings, src_files, test_files = _scan_large_and_test_files(root, big_file)
    findings.extend(large_findings)
    findings.extend(_testing_findings(src_files, test_files, cfg))
    return findings, len(src_files) + len(test_files)


def analyze_structure(root: Path, cfg: dict = None) -> list:
    """Audit repository structure, AI context files, god-files, and test health."""
    findings, _ = _analyze_structure_with_count(root, cfg)
    return findings


def _testing_findings(src_files: list, test_files: list, cfg: dict = None) -> list:
    """Deterministic test-health signals (no test execution): presence, ratio,
    and assertion density. Answers 'is this project actually tested, and are the
    tests substantive?' without the cost/risk of running the suite."""
    out = []
    tcfg = (cfg or {}).get("testing", {})
    min_ratio = tcfg.get("min_test_ratio", 0.15)
    min_density = tcfg.get("min_assertion_density", 1.0)
    n_src = len(src_files)
    if n_src == 0:
        return out

    if not test_files:
        out.append(StructureFinding(
            "high", "testing", f"No test files found for {n_src} source files — project is untested"))
        return out

    ratio = len(test_files) / n_src
    if ratio < min_ratio:
        out.append(StructureFinding(
            "medium", "testing",
            f"Low test-to-source ratio: {len(test_files)} test vs {n_src} source files ({ratio:.0%})"))

    # Assertion density — guards against coverage-theater tests that execute code
    # but assert nothing.
    asserts = test_funcs = 0
    for f in test_files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        asserts += len(_ASSERT_RE.findall(text))
        test_funcs += len(_TEST_FUNC_RE.findall(text))
    if test_funcs > 0:
        density = asserts / test_funcs
        if density < min_density:
            out.append(StructureFinding(
                "medium", "testing",
                f"Weak tests: {asserts} assertions across {test_funcs} test functions "
                f"({density:.1f}/test) — tests may execute without verifying"))
    return out


def score(findings: list, num_files: int = 0) -> float:
    """0-100 structure readiness.

    Repo-level findings (missing/weak AGENTS.md or README) deduct flatly — there is
    exactly one of each. Per-file findings (god-files) are normalized by file
    count, so a large repo with a few oversized files is not punished the same as
    a tiny repo where most files are oversized.
    """
    pts = {"high": 25, "medium": 10, "low": 4, "info": 1}
    repo_level, per_file = [], []
    for f in findings:
        (per_file if "Large file" in f.message else repo_level).append(f)
    deduction = sum(pts.get(f.severity, 4) for f in repo_level)
    if per_file:
        share = len(per_file) / max(1, num_files or len(per_file))
        deduction += min(20.0, share * 40.0)  # capped: god-files never dominate
    return max(0.0, 100.0 - deduction)


def run_json_report(argv: list[str] | tuple[str, ...]) -> dict:
    """Thread-safe in-process JSON report runner (avoids subprocess fork and double walk)."""
    parser = argparse.ArgumentParser(description="Audit repo structure for AI-agent readiness")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    try:
        args = parser.parse_args(list(argv))
    except SystemExit:
        return {}
    root = Path(args.path).resolve()
    if not root.is_dir():
        return {}
    import config as _config
    cfg = _config.load(root)
    raw_findings, n_files = _analyze_structure_with_count(root, cfg)
    findings = _config.filter_disabled(cfg, raw_findings)
    s = score(findings, n_files)
    return {
        "project_name": root.name, "score": round(s, 1),
        "findings": [f.to_dict() for f in findings],
        "metadata": {"total_findings": len(findings), "files": n_files, "advisory": True},
    }


def main():
    parser = argparse.ArgumentParser(description="Audit repo structure for AI-agent readiness")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(args.path).resolve()
    if not root.is_dir():
        sys.stderr.write(f"Error: not a directory: {args.path}\n")
        sys.exit(2)
    import config as _config
    cfg = _config.load(root)
    raw_findings, n_files = _analyze_structure_with_count(root, cfg)
    findings = _config.filter_disabled(cfg, raw_findings)
    s = score(findings, n_files)
    if args.json:
        print(json.dumps({
            "project_name": root.name, "score": round(s, 1),
            "findings": [f.to_dict() for f in findings],
            "metadata": {"total_findings": len(findings), "files": n_files,
                         "advisory": True},
        }, indent=2))
    else:
        print(f"Structure readiness: {s:.0f}/100 ({len(findings)} findings)")
        for f in findings:
            print(f"  [{f.severity}] {f.file}: {f.message}")
    sys.exit(1 if s < 70 else 0)


if __name__ == "__main__":
    main()
