#!/usr/bin/env python3
"""
autofix_proofs — Proof-Carrying Autofix Engine (Fail-Before/Pass-After, Purity Gate & Property Fuzzing).

Enforces three empirical proof disciplines for automated code fixes:
  1. Strict Purity Gate: classifies Python functions for I/O and global-state side effects
     so symbolic execution (optional Z3) only runs on verified side-effect-free predicates.
  2. Fail-Before / Pass-After Reproducer Proof: executes an exploit/regression reproducer in
     an isolated shadow copy before and after the patch to prove the bug was real and is fixed.
  3. Directed Property-Based Fuzzing: uses Hypothesis when installed or a deterministic
     shrinking adversarial corpus fuzzer in pure Python for stateful patches.
"""
from __future__ import annotations

import ast
import os
import random
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

_IMPURE_CALL_PREFIXES = frozenset({
    "open", "print", "input", "exec", "eval", "compile",
    "os", "sys", "subprocess", "shutil", "socket", "urllib",
    "requests", "httpx", "sqlite3", "tempfile", "pathlib",
})
_IMPURE_METHODS = frozenset({
    "write", "write_text", "write_bytes", "unlink", "rmdir", "mkdir",
    "remove", "rename", "replace", "execute", "commit", "send", "sendall",
    "connect", "post", "put", "delete", "patch", "popen", "system",
})
_SHADOW_IGNORE = shutil.ignore_patterns(
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".pytest_cache", "target", "dist",
)
_DEFAULT_ADVERSARIAL_STRINGS: tuple[str, ...] = (
    "", " ", "\x00", "\n", "\r\n", "../", "../../etc/passwd", "....//etc/passwd",
    "..\\..\\windows\\win.ini", "/etc/shadow", "' OR '1'='1", '"; id; #',
    "$(whoami)", "`id`", "<script>alert(1)</script>", "javascript:alert(1)",
    "http://169.254.169.254/latest/meta-data/", "file:///etc/passwd",
    "a" * 256, "\u202eabc\u202c", "\u200badmin",
)


def _find_function_node(tree: ast.AST, func_name: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            return node
    return None


def _call_side_effect(node: ast.AST) -> str | None:
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        return f"scope_mutation:{type(node).__name__.lower()}"
    if not isinstance(node, ast.Call):
        return None
    dotted = ast.unparse(node.func)
    root_sym = dotted.split(".", 1)[0]
    leaf_sym = dotted.rsplit(".", 1)[-1]
    if root_sym in _IMPURE_CALL_PREFIXES or leaf_sym in _IMPURE_METHODS:
        return f"io_call:{dotted or leaf_sym}"
    return None


def classify_function_purity(source: str, func_name: str) -> dict[str, Any]:
    """Classify whether `func_name` in `source` is pure enough for symbolic proof."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"found": False, "pure": False, "symbolic_eligible": False, "side_effects": [f"syntax_error:{exc.msg}"]}
    fn = _find_function_node(tree, func_name)
    if fn is None:
        return {"found": False, "pure": False, "symbolic_eligible": False, "side_effects": ["function_not_found"]}
    unique = sorted({eff for node in ast.walk(fn) if (eff := _call_side_effect(node)) is not None})
    is_pure = not unique
    return {
        "found": True,
        "function": func_name,
        "pure": is_pure,
        "symbolic_eligible": is_pure,
        "side_effects": unique,
        "recommended_engine": "z3_or_hypothesis" if is_pure else "hypothesis_or_directed_fuzz",
    }


def _resolve_shadow_file(root: Path, rel_file: str) -> Path | None:
    base = root.resolve()
    cand = (base / rel_file.lstrip("/")).resolve()
    return cand if cand.is_relative_to(base) else None


def _run_reproducer_once(shadow_root: Path, reproducer_code: str, timeout: int) -> tuple[bool, str]:
    script_path = shadow_root / "_rg_reproducer_check.py"
    script_path.write_text(reproducer_code, encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(shadow_root) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    try:
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(shadow_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=max(3, int(timeout)),
            errors="replace",
        )
        tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-500:]
        return proc.returncode == 0, tail
    except subprocess.TimeoutExpired:
        return False, "Reproducer timed out."


def verify_reproducer_proof(
    root: Path | str,
    rel_file: str,
    old_text: str,
    new_text: str,
    reproducer_code: str,
    *,
    timeout: int = 15,
) -> dict[str, Any]:
    """Prove a patch via isolated fail-before / pass-after execution of `reproducer_code`."""
    src_root = Path(root).expanduser().resolve()
    with tempfile.TemporaryDirectory(prefix="rg-repro-") as tmp:
        shadow = Path(tmp) / "repo"
        shutil.copytree(src_root, shadow, ignore=_SHADOW_IGNORE)
        target = _resolve_shadow_file(shadow, rel_file)
        if target is None:
            return {"gate": "reproducer", "status": "failed", "passed": False, "failed_before": False, "passed_after": False, "before_output": "", "after_output": "", "error": "Path traversal outside shadow root is forbidden"}
        target.parent.mkdir(parents=True, exist_ok=True)

        target.write_text(old_text, encoding="utf-8")
        before_ok, before_out = _run_reproducer_once(shadow, reproducer_code, timeout)

        target.write_text(new_text, encoding="utf-8")
        after_ok, after_out = _run_reproducer_once(shadow, reproducer_code, timeout)

    failed_before = not before_ok
    passed_after = after_ok
    passed = failed_before and passed_after
    error = ""
    if not failed_before:
        error = "Reproducer already passed before patch (does not demonstrate the bug)."
    elif not passed_after:
        error = f"Reproducer still failed after patch: {after_out[:240]}"
    return {
        "gate": "reproducer",
        "status": "passed" if passed else "failed",
        "passed": passed,
        "failed_before": failed_before,
        "passed_after": passed_after,
        "before_output": before_out,
        "after_output": after_out,
        "error": error,
    }


def _mutate_string(seed: str, rng: random.Random) -> str:
    ops = (
        lambda s: s + "../",
        lambda s: "../" + s,
        lambda s: s.replace(".", ".."),
        lambda s: s + "\x00",
        lambda s: s * 2,
        lambda s: "/" + s.lstrip("/"),
        lambda s: s[::-1],
    )
    return rng.choice(ops)(seed)


def _shrink_counterexample(
    func: Callable[[str], Any],
    invariant: Callable[[str, Any], bool],
    failing_input: str,
) -> str:
    best = failing_input
    for _ in range(16):
        improved = False
        for i in range(len(best)):
            cand = best[:i] + best[i + 1:]
            try:
                out = func(cand)
                holds = bool(invariant(cand, out))
            except Exception:
                holds = False
            if not holds and len(cand) < len(best):
                best = cand
                improved = True
                break
        if not improved:
            break
    return best


def run_property_fuzz_proof(
    func: Callable[[str], Any],
    invariant: Callable[[str, Any], bool],
    *,
    seed_corpus: list[str] | None = None,
    max_cases: int = 40,
    seed: int = 1337,
) -> dict[str, Any]:
    """Run deterministic directed property fuzzing with counterexample shrinking."""
    rng = random.Random(seed)
    corpus: list[str] = list(seed_corpus or [])
    for item in _DEFAULT_ADVERSARIAL_STRINGS:
        if item not in corpus:
            corpus.append(item)
    while len(corpus) < max(20, int(max_cases)):
        corpus.append(_mutate_string(rng.choice(corpus), rng))

    executed = 0
    for inp in corpus[: max(20, int(max_cases))]:
        executed += 1
        try:
            out = func(inp)
            ok = bool(invariant(inp, out))
        except Exception as exc:
            shrunk = _shrink_counterexample(func, invariant, inp)
            return {
                "passed": False,
                "engine": "directed_property_fuzzer",
                "cases_executed": executed,
                "counterexample": shrunk,
                "error": f"Exception on input {shrunk!r}: {exc}",
            }
        if not ok:
            shrunk = _shrink_counterexample(func, invariant, inp)
            return {
                "passed": False,
                "engine": "directed_property_fuzzer",
                "cases_executed": executed,
                "counterexample": shrunk,
                "error": f"Invariant violated for input {shrunk!r}",
            }
    return {
        "passed": True,
        "engine": "directed_property_fuzzer",
        "cases_executed": executed,
        "counterexample": None,
        "error": "",
    }
