#!/usr/bin/env python3
"""
autofix_proofs — Proof-Carrying Autofix Engine (Fail-Before/Pass-After, Purity Gate & Property Fuzzing).

Enforces three empirical proof disciplines for automated code fixes:
  1. Strict Purity Gate: blocks I/O, dynamic imports (`__import__`/`importlib`), reflection
     (`getattr`/`setattr`/`delattr`/`globals`/`locals`/`vars`), FFI (`ctypes`), local imports,
     and attribute/subscript state mutations so symbolic execution runs ONLY on pure predicates.
  2. Fail-Before / Pass-After Reproducer Proof: executes an exploit/regression reproducer in
     separate isolated shadow copies before and after the patch.
  3. Directed Property-Based Fuzzing: deterministic shrinking adversarial corpus fuzzer.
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
    "open", "print", "input", "exec", "eval", "compile", "__import__",
    "getattr", "setattr", "delattr", "globals", "locals", "vars", "breakpoint",
    "os", "sys", "subprocess", "shutil", "socket", "urllib", "ctypes", "importlib",
    "requests", "httpx", "sqlite3", "tempfile", "pathlib", "Path", "logging",
})
_IMPURE_METHODS = frozenset({
    "open", "write", "write_text", "write_bytes", "unlink", "rmdir", "mkdir",
    "remove", "rename", "replace", "execute", "commit", "send", "sendall",
    "connect", "post", "put", "delete", "patch", "popen", "system", "run",
    "touch", "chmod", "chown", "symlink_to", "update", "clear", "pop", "setdefault",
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


def _target_mutates_external(targets: list[ast.AST]) -> bool:
    return any(isinstance(t, (ast.Attribute, ast.Subscript)) for t in targets)


_SAFE_REPRODUCER_ENV_KEYS: tuple[str, ...] = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "SYSTEMROOT", "WINDIR")
_ALLOWED_REPRODUCER_STDLIB = frozenset({
    "abc", "bisect", "calendar", "collections", "copy", "dataclasses",
    "datetime", "decimal", "difflib", "enum", "fractions", "functools",
    "hashlib", "heapq", "hmac", "html", "ipaddress", "itertools", "json",
    "math", "numbers", "operator", "pprint", "re", "statistics", "string",
    "textwrap", "typing", "unicodedata", "unittest", "uuid",
})
_STDLIB_AND_BUILTIN_MODULES = frozenset(sys.stdlib_module_names) | frozenset(sys.builtin_module_names)
_FORBIDDEN_THIRD_PARTY_MODULES = frozenset({
    "requests", "httpx", "aiohttp", "urllib3", "cffi", "dill", "cloudpickle",
    "paramiko", "pexpect", "psutil", "yaml", "fabric",
})
_LOCAL_SKIP_DIRS = frozenset({
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__",
    ".pytest_cache", "target", "dist", "build",
})
_ISOLATED_REPRODUCER_BOOT = (
    "import runpy, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "runpy.run_path(sys.argv[2], run_name='__main__')\n"
)


def _non_call_side_effect(node: ast.AST) -> str | None:
    if isinstance(node, (ast.Global, ast.Nonlocal, ast.Import, ast.ImportFrom)):
        return f"scope_or_import:{type(node).__name__.lower()}"
    if isinstance(node, ast.Assign) and _target_mutates_external(node.targets):
        return "external_mutation:assign"
    if isinstance(node, (ast.AugAssign, ast.AnnAssign)) and isinstance(node.target, (ast.Attribute, ast.Subscript)):
        return "external_mutation:aug_or_ann_assign"
    if isinstance(node, ast.Delete) and _target_mutates_external(node.targets):
        return "external_mutation:delete"
    return None


def _ref_side_effect(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
        if node.id in _IMPURE_CALL_PREFIXES or (node.id.startswith("__") and node.id.endswith("__")):
            return f"impure_reference:{node.id}"
    if isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
        return f"dunder_attr:{node.attr}"
    return None


def _call_side_effect(node: ast.AST) -> str | None:
    if hit := (_non_call_side_effect(node) or _ref_side_effect(node)):
        return hit
    if not isinstance(node, ast.Call):
        return None
    if isinstance(node.func, ast.Subscript):
        return "dynamic_subscript_call"
    dotted = ast.unparse(node.func)
    root_sym, leaf_sym = dotted.split(".", 1)[0], dotted.rsplit(".", 1)[-1]
    return f"io_or_reflection:{dotted or leaf_sym}" if (root_sym in _IMPURE_CALL_PREFIXES or leaf_sym in _IMPURE_METHODS) else None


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


def _check_reproducer_module(
    mod_name: str,
    allowed_local_modules: frozenset[str] | None,
) -> str | None:
    parts = [p for p in (mod_name or "").split(".") if p]
    if not parts:
        return None
    root = parts[0]
    if any(p.startswith("_") for p in parts):
        return f"forbidden_import:{root}"
    if root in _STDLIB_AND_BUILTIN_MODULES:
        return None if root in _ALLOWED_REPRODUCER_STDLIB else f"forbidden_import:{root}"
    if allowed_local_modules is not None:
        return None if root in allowed_local_modules else f"forbidden_import:{root}"
    if root in _FORBIDDEN_THIRD_PARTY_MODULES:
        return f"forbidden_import:{root}"
    return None


def _reproducer_import_violations(
    node: ast.AST,
    allowed_local_modules: frozenset[str] | None,
) -> list[str]:
    if isinstance(node, ast.Import):
        return [
            hit for alias in node.names
            if (hit := _check_reproducer_module(alias.name, allowed_local_modules)) is not None
        ]
    if isinstance(node, ast.ImportFrom):
        if node.level > 0:
            return ["forbidden_import:relative"]
        hit = _check_reproducer_module(node.module or "", allowed_local_modules)
        return [hit] if hit is not None else []
    return []


def _reproducer_call_violation(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Subscript):
        return "dynamic_subscript_call"
    dotted = ast.unparse(node.func)
    root_sym, leaf_sym = dotted.split(".", 1)[0], dotted.rsplit(".", 1)[-1]
    if root_sym in _IMPURE_CALL_PREFIXES or leaf_sym in _IMPURE_METHODS:
        return f"impure_call:{dotted or leaf_sym}"
    return None


def _reproducer_node_violations(
    node: ast.AST,
    allowed_local_modules: frozenset[str] | None,
) -> list[str]:
    if imps := _reproducer_import_violations(node, allowed_local_modules):
        return imps
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
        if node.id in _IMPURE_CALL_PREFIXES or (node.id.startswith("__") and node.id.endswith("__")):
            return [f"impure_reference:{node.id}"]
    if isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
        return [f"dunder_attr:{node.attr}"]
    if isinstance(node, ast.Call):
        hit = _reproducer_call_violation(node)
        return [hit] if hit is not None else []
    return []


def _dir_local_modules(base: Path) -> set[str]:
    if not base.is_dir():
        return set()
    found: set[str] = set()
    for entry in base.iterdir():
        name = entry.name
        if name.startswith((".", "_")) or name in _LOCAL_SKIP_DIRS:
            continue
        if entry.is_file() and entry.suffix == ".py":
            found.add(entry.stem)
        elif entry.is_dir() and ((entry / "__init__.py").is_file() or any(entry.glob("*.py"))):
            found.add(name)
    return found


def _rel_file_module(rel_file: str) -> str:
    parts = [p for p in Path(rel_file).parts if p not in (".", "")] if rel_file else []
    if len(parts) > 1 and parts[0] == "src":
        parts = parts[1:]
    if not parts:
        return ""
    top = Path(parts[0]).stem if len(parts) == 1 and parts[0].endswith(".py") else parts[0]
    return "" if top.startswith((".", "_")) else top


def _discover_local_modules(src_root: Path, rel_file: str = "") -> frozenset[str]:
    """Collect top-level `.py` module stems and package dirs inside `src_root` and `src_root/src`."""
    found = _dir_local_modules(src_root) | _dir_local_modules(src_root / "src")
    if rel_mod := _rel_file_module(rel_file):
        found.add(rel_mod)
    return frozenset(found)


def check_reproducer_purity(
    reproducer_code: str,
    *,
    allowed_local_modules: frozenset[str] | None = None,
) -> dict[str, Any]:
    """Statically verify that `reproducer_code` contains no impure I/O, RCE, or dunder escapes."""
    try:
        tree = ast.parse(reproducer_code)
    except SyntaxError as exc:
        return {"safe": False, "violations": [f"syntax_error:{exc.msg}"]}
    violations = sorted({
        v for n in ast.walk(tree) for v in _reproducer_node_violations(n, allowed_local_modules)
    })
    return {"safe": not violations, "violations": violations}


def _resolve_shadow_file(root: Path, rel_file: str) -> Path | None:
    if "\x00" in rel_file or not rel_file.strip():
        return None
    base = root.resolve()
    raw_p = Path(rel_file)
    if raw_p.is_absolute():
        return None
    cand = (base / raw_p).resolve()
    return cand if cand.is_relative_to(base) and cand != base else None


def _run_reproducer_once(src_root: Path, rel_file: str, file_text: str, reproducer_code: str, timeout: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="rg-repro-") as tmp:
        shadow = Path(tmp) / "repo"
        shutil.copytree(src_root, shadow, ignore=_SHADOW_IGNORE, symlinks=True)
        target = _resolve_shadow_file(shadow, rel_file)
        if target is None:
            return {"ok": False, "output": "Path traversal outside shadow root is forbidden"}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(file_text, encoding="utf-8")
        script_path = shadow / "_rg_reproducer_check.py"
        script_path.write_text(reproducer_code, encoding="utf-8")
        env = {k: os.environ[k] for k in _SAFE_REPRODUCER_ENV_KEYS if k in os.environ}
        env["HOME"] = str(tmp)
        env["TMPDIR"] = str(tmp)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONSAFEPATH"] = "1"
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _ISOLATED_REPRODUCER_BOOT, str(shadow), str(script_path)],
                cwd=str(shadow), env=env, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, timeout=max(3, min(int(timeout), 60)), errors="replace",
            )
            tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-500:]
            return {"ok": proc.returncode == 0, "output": tail}
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "Reproducer timed out."}


def verify_reproducer_proof(
    root: Path | str,
    rel_file: str,
    old_text: str,
    new_text: str,
    reproducer_code: str,
    *,
    timeout: int = 15,
) -> dict[str, Any]:
    """Prove a patch via isolated fail-before / pass-after execution in fresh shadow copies."""
    src_root = Path(root).expanduser().resolve()
    if _resolve_shadow_file(src_root, rel_file) is None:
        return {"gate": "reproducer", "status": "failed", "passed": False, "failed_before": False, "passed_after": False, "before_output": "", "after_output": "", "error": "Path traversal outside shadow root is forbidden"}
    purity = check_reproducer_purity(
        reproducer_code,
        allowed_local_modules=_discover_local_modules(src_root, rel_file),
    )
    if not purity["safe"]:
        return {
            "gate": "reproducer", "status": "failed", "passed": False,
            "failed_before": False, "passed_after": False,
            "before_output": "", "after_output": "",
            "error": f"Reproducer rejected by static purity gate: {', '.join(purity['violations'][:5])}",
        }
    before = _run_reproducer_once(src_root, rel_file, old_text, reproducer_code, timeout)
    after = _run_reproducer_once(src_root, rel_file, new_text, reproducer_code, timeout)

    failed_before, passed_after = not before["ok"], bool(after["ok"])
    passed = failed_before and passed_after
    error = ""
    if not failed_before:
        error = "Reproducer already passed before patch (does not demonstrate the bug)."
    elif not passed_after:
        error = f"Reproducer still failed after patch: {after['output'][:240]}"
    return {
        "gate": "reproducer",
        "status": "passed" if passed else "failed",
        "passed": passed,
        "failed_before": failed_before,
        "passed_after": passed_after,
        "before_output": before["output"],
        "after_output": after["output"],
        "error": error,
    }


def _mutate_string(seed: str, rng: random.Random) -> str:
    ops = (
        lambda s: s + "../", lambda s: "../" + s, lambda s: s.replace(".", ".."),
        lambda s: s + "\x00", lambda s: s * 2, lambda s: "/" + s.lstrip("/"), lambda s: s[::-1],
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
                holds = bool(invariant(cand, func(cand)))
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
            ok = bool(invariant(inp, func(inp)))
        except Exception as exc:
            shrunk = _shrink_counterexample(func, invariant, inp)
            return {"passed": False, "engine": "directed_property_fuzzer", "cases_executed": executed, "counterexample": shrunk, "error": f"Exception on input {shrunk!r}: {exc}"}
        if not ok:
            shrunk = _shrink_counterexample(func, invariant, inp)
            return {"passed": False, "engine": "directed_property_fuzzer", "cases_executed": executed, "counterexample": shrunk, "error": f"Invariant violated for input {shrunk!r}"}
    return {"passed": True, "engine": "directed_property_fuzzer", "cases_executed": executed, "counterexample": None, "error": ""}
