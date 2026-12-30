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
    "abc", "bisect", "collections", "copy", "datetime", "decimal", "difflib",
    "fractions", "functools", "hashlib", "heapq", "hmac", "html", "ipaddress",
    "itertools", "json", "math", "numbers", "pprint", "re", "statistics",
    "textwrap", "unicodedata",
})
_FORBIDDEN_REPRODUCER_ATTRS = frozenset({
    "os", "sys", "io", "builtins", "bltns", "codecs", "inspect", "types",
    "loader", "mock", "subprocess", "shutil", "socket", "ctypes", "importlib",
    "runpy", "pty", "fcntl", "signal", "gc", "pathlib", "tempfile", "urllib",
    "http", "posix", "nt", "FileIO", "BufferedReader", "BufferedWriter",
    "TextIOWrapper", "posix_spawn", "posix_spawnp", "spawnv", "spawnvp",
    "spawnve", "spawnl", "spawnlp", "execv", "execve", "execl", "execlp",
    "fork", "popen", "system", "open", "unlink", "remove", "rmdir", "rename",
    "replace", "chmod", "chown", "mkdir", "makedirs", "symlink", "link",
    "kill", "killpg", "eval", "exec", "compile", "getattr", "setattr",
    "delattr", "globals", "locals", "vars", "attrgetter", "methodcaller",
    "itemgetter", "Formatter", "get_field", "get_value", "get_type_hints",
    "format_map",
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


def _is_forbidden_ident(name: str) -> bool:
    return name.startswith("_") or name in _FORBIDDEN_REPRODUCER_ATTRS or name in _IMPURE_METHODS


def _check_non_stdlib_module(root: str, allowed_local_modules: frozenset[str] | None) -> str | None:
    if allowed_local_modules is not None:
        return None if root in allowed_local_modules else f"forbidden_import:{root}"
    return f"forbidden_import:{root}" if root in _FORBIDDEN_THIRD_PARTY_MODULES else None


def _check_reproducer_module(
    mod_name: str,
    allowed_local_modules: frozenset[str] | None,
) -> str | None:
    parts = [p for p in (mod_name or "").split(".") if p]
    if not parts:
        return None
    if any(_is_forbidden_ident(p) for p in parts):
        return f"forbidden_import:{mod_name}"
    root = parts[0]
    if root in _STDLIB_AND_BUILTIN_MODULES:
        return None if (len(parts) == 1 and root in _ALLOWED_REPRODUCER_STDLIB) else f"forbidden_import:{mod_name}"
    return _check_non_stdlib_module(root, allowed_local_modules)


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
        hits: list[str] = []
        if (hit := _check_reproducer_module(node.module or "", allowed_local_modules)) is not None:
            hits.append(hit)
        for alias in node.names:
            if alias.name == "*" or _is_forbidden_ident(alias.name):
                hits.append(f"forbidden_import_name:{alias.name}")
        return hits
    return []


def _reproducer_call_violation(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Subscript):
        return "dynamic_subscript_call"
    dotted = ast.unparse(node.func)
    for seg in (s.split("(", 1)[0] for s in dotted.split(".") if s):
        if _is_forbidden_ident(seg) or seg in _IMPURE_CALL_PREFIXES:
            return f"impure_call:{dotted or seg}"
    return None


def _reproducer_ref_violation(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and ".__" in node.value:
        return "forbidden_dunder_string"
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
        if node.id in _IMPURE_CALL_PREFIXES or node.id in _FORBIDDEN_REPRODUCER_ATTRS or node.id.startswith("__"):
            return f"impure_reference:{node.id}"
    if isinstance(node, ast.Attribute) and _is_forbidden_ident(node.attr):
        return f"forbidden_attr:{node.attr}"
    return None


def _reproducer_node_violations(
    node: ast.AST,
    allowed_local_modules: frozenset[str] | None,
) -> list[str]:
    if imps := _reproducer_import_violations(node, allowed_local_modules):
        return imps
    if ref := _reproducer_ref_violation(node):
        return [ref]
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


def _expand_path_variants(raw_paths: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    for raw in raw_paths:
        for cand in (raw, str(Path(raw).resolve())):
            if cand not in out:
                out.append(cand)
    return out


def _ancestor_literals(paths: list[str]) -> list[str]:
    ancs: list[str] = []
    for raw in paths:
        for parent in Path(raw).parents:
            pstr = str(parent)
            if pstr != "/" and pstr not in ancs:
                ancs.append(pstr)
    return ancs


def _repro_seatbelt_profile(tmp_dir: Path) -> str:
    home = Path.home().resolve()
    raw_denies = (
        str(home),
        *(str(home / rel) for rel in (".ssh", ".aws", ".gnupg", ".kube", ".docker", ".netrc", ".npmrc", ".pypirc", ".git-credentials", ".config/gh", "Library/Keychains")),
        "/etc/passwd", "/etc/hosts", "/etc/shadow", "/Library/Keychains",
    )
    allow_reads = _expand_path_variants((
        str(tmp_dir), str(Path(sys.executable).parent), str(Path(sys.executable).resolve().parent),
        sys.prefix, sys.base_prefix, sys.exec_prefix, str(home / ".local" / "share" / "uv"),
    ))
    esc = lambda p: str(p).replace("\\", "\\\\").replace('"', '\\"')
    lines = ["(version 1)", "(allow default)", "(deny network*)"]
    lines.extend(f'(deny file-read* (subpath "{esc(p)}"))' for p in _expand_path_variants(raw_denies))
    lines.extend(f'(allow file-read-metadata (literal "{esc(a)}"))' for a in _ancestor_literals(allow_reads))
    lines.extend(f'(allow file-read* (subpath "{esc(p)}"))' for p in allow_reads)
    lines.append("(deny file-write*)")
    lines.extend(f'(allow file-write* (subpath "{esc(w)}"))' for w in _expand_path_variants((str(tmp_dir),)))
    lines.extend(f'(allow file-write* (literal "{d}"))' for d in ("/dev/null", "/dev/stdout", "/dev/stderr"))
    return "\n".join(lines) + "\n"


def _wrap_reproducer_cmd(base_cmd: list[str], tmp_dir: Path, shadow: Path) -> tuple[list[str], Path | None]:
    if sys.platform == "darwin" and (sb_exe := shutil.which("sandbox-exec")):
        prof = tmp_dir / "_rg_repro.sb"
        prof.write_text(_repro_seatbelt_profile(tmp_dir), encoding="utf-8")
        return [sb_exe, "-f", str(prof), *base_cmd], prof
    if sys.platform.startswith("linux") and (bw := shutil.which("bwrap")):
        probe = subprocess.run([bw, "--ro-bind", "/", "/", "--tmpfs", "/tmp", "--unshare-net", "--", "/bin/true"], capture_output=True, timeout=3, check=False)
        if probe.returncode == 0:
            td, sh = str(tmp_dir.resolve()), str(shadow.resolve())
            cmd = [bw, "--ro-bind", "/", "/", "--tmpfs", "/tmp", "--bind", td, td, "--dev", "/dev", "--proc", "/proc", "--chdir", sh]
            if Path("/run").exists():
                cmd.extend(["--tmpfs", "/run"])
            return [*cmd, "--unshare-net", "--", *base_cmd], None
    return base_cmd, None


def _run_reproducer_once(src_root: Path, rel_file: str, file_text: str, reproducer_code: str, timeout: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="rg-repro-") as tmp:
        tmp_path = Path(tmp)
        shadow = tmp_path / "repo"
        shutil.copytree(src_root, shadow, ignore=_SHADOW_IGNORE, symlinks=True)
        target = _resolve_shadow_file(shadow, rel_file)
        if target is None:
            return {"ok": False, "output": "Path traversal outside shadow root is forbidden"}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(file_text, encoding="utf-8")
        script_path = shadow / "_rg_reproducer_check.py"
        script_path.write_text(reproducer_code, encoding="utf-8")
        env = {k: os.environ[k] for k in _SAFE_REPRODUCER_ENV_KEYS if k in os.environ}
        env["HOME"] = str(tmp_path)
        env["TMPDIR"] = str(tmp_path)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONSAFEPATH"] = "1"
        base_cmd = [sys.executable, "-I", "-c", _ISOLATED_REPRODUCER_BOOT, str(shadow), str(script_path)]
        run_cmd, prof = _wrap_reproducer_cmd(base_cmd, tmp_path, shadow)
        try:
            proc = subprocess.run(
                run_cmd, cwd=str(shadow), env=env, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, timeout=max(3, min(int(timeout), 60)), errors="replace",
            )
            tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-500:]
            return {"ok": proc.returncode == 0, "output": tail}
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "Reproducer timed out."}
        finally:
            if prof is not None:
                prof.unlink(missing_ok=True)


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
