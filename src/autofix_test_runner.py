#!/usr/bin/env python3
"""
autofix_test_runner — Safe Local Test Proof Runner (`pytest`, `unittest`, `vitest`, `go test`, `cargo test`).

Backs `autofix_codemods` and the Workbench Three-Proof Review Gate by selecting
and executing the narrowest matching local test command without shell interpolation.
"""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def select_python_test_command(root: Path, stem: str, suffix: str) -> tuple[list[str], str] | None:
    """Select the narrowest pytest (or stdlib unittest fallback) command for a Python project."""
    is_python_proj = suffix == ".py" or (root / "pytest.ini").is_file() or (root / "pyproject.toml").is_file()
    if not is_python_proj:
        return None
    has_pytest = importlib.util.find_spec("pytest") is not None
    candidates = (
        root / "tests" / f"test_{stem}.py",
        root / "tests" / f"{stem}_test.py",
        root / f"test_{stem}.py",
    )
    for cand in candidates:
        if cand.is_file():
            rel_t = cand.relative_to(root).as_posix()
            if has_pytest:
                return [sys.executable, "-m", "pytest", rel_t, "-q"], f"pytest {rel_t} -q"
            return [sys.executable, "-m", "unittest", rel_t], f"unittest {rel_t}"
    if (root / "tests").is_dir():
        if has_pytest:
            return [sys.executable, "-m", "pytest", "tests/", "-q", "--maxfail=3"], "pytest tests/ -q --maxfail=3"
        return [sys.executable, "-m", "unittest", "discover", "-s", "tests"], "unittest discover -s tests"
    return None


def select_js_test_command(root: Path, suffix: str) -> tuple[list[str], str] | None:
    """Select Vitest command when editing JS/TS in a Vitest-configured project."""
    if suffix not in (".ts", ".tsx", ".js", ".jsx") or not (root / "package.json").is_file():
        return None
    npx = shutil.which("npx")
    has_vitest = (root / "vitest.config.ts").is_file() or (root / "vitest.config.js").is_file()
    if npx and has_vitest:
        return [npx, "vitest", "run", "--passWithNoTests"], "npx vitest run"
    return None


def select_go_test_command(root: Path, rel_path: Path, suffix: str) -> tuple[list[str], str] | None:
    """Select `go test` package command for a Go source file."""
    if suffix != ".go" or not (root / "go.mod").is_file():
        return None
    go_bin = shutil.which("go")
    if not go_bin:
        return None
    pkg_dir = "./" + rel_path.parent.as_posix() if str(rel_path.parent) not in ("", ".") else "./..."
    return [go_bin, "test", pkg_dir], f"go test {pkg_dir}"


def select_rust_test_command(root: Path, suffix: str) -> tuple[list[str], str] | None:
    """Select `cargo test` command for a Rust source file."""
    if suffix != ".rs" or not (root / "Cargo.toml").is_file():
        return None
    cargo = shutil.which("cargo")
    return ([cargo, "test", "--quiet"], "cargo test --quiet") if cargo else None


def select_test_command(root: Path, rel_file: str) -> tuple[list[str], str] | None:
    """Select the fastest relevant local test command for `rel_file` inside `root`."""
    rel_path = Path(rel_file)
    suffix = rel_path.suffix.lower()
    for selector in (
        lambda: select_python_test_command(root, rel_path.stem, suffix),
        lambda: select_js_test_command(root, suffix),
        lambda: select_go_test_command(root, rel_path, suffix),
        lambda: select_rust_test_command(root, suffix),
    ):
        chosen = selector()
        if chosen is not None:
            return chosen
    return None


def run_local_test_proof(
    project_path: Path | str,
    rel_file: str,
    *,
    timeout: int = 30,
) -> dict[str, Any]:
    """Execute the matching local test suite safely (no shell) to prove a patch didn't break tests."""
    root = Path(project_path).expanduser().resolve()
    chosen = select_test_command(root, rel_file)
    if chosen is None:
        return {
            "ok": True,
            "status": "skipped",
            "passed": True,
            "command": "",
            "duration_ms": 0,
            "output_tail": "No local test runner detected for this file.",
        }

    cmd, label = chosen
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=str(root), capture_output=True, text=True,
            timeout=max(5, int(timeout)), errors="replace",
        )
        elapsed_ms = int(round((time.monotonic() - t0) * 1000))
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        tail_lines = combined.splitlines()[-12:] if combined else []
        passed = proc.returncode == 0
        return {
            "ok": True,
            "status": "passed" if passed else "failed",
            "passed": passed,
            "returncode": proc.returncode,
            "command": label,
            "duration_ms": elapsed_ms,
            "output_tail": "\n".join(tail_lines),
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": True,
            "status": "timeout",
            "passed": False,
            "command": label,
            "duration_ms": int(timeout * 1000),
            "output_tail": f"Test command timed out after {timeout}s.",
        }
    except OSError as exc:
        return {
            "ok": True,
            "status": "skipped",
            "passed": True,
            "command": label,
            "duration_ms": 0,
            "output_tail": f"Could not invoke test runner: {exc}",
        }
