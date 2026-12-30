#!/usr/bin/env python3
"""
test_tampering — Diff-aware test-tampering gate.

Compares test files between a git base ref and the working tree (or a head ref) and flags
changes that make a suite pass without proving behavior:
- deleted test functions / deleted test files (HIGH, unless the test moved to another file)
- newly added skips: `@skip`/`@xfail`/`pytest.skip()`/`self.skipTest()`/`it.skip`/`xit`/`t.Skip`/`#[ignore]` (HIGH)
- net-removed assertions in a test (Python) or test file (JS/TS, Go, Rust) (HIGH)
"""
from __future__ import annotations

import ast
import concurrent.futures
import operator
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

import contract_perf as _cp
from test_integrity import is_test_path

_RULE = "repo-guard/testing/"
_SKIP_DECORATORS = frozenset({"skip", "skipif", "skipunless", "xfail", "expectedfailure"})
_VERIFY_PREFIXES = ("assert", "check_", "verify_", "expect_", "validate_", "_assert", "_check", "_verify")
_VERIFY_EXACT = frozenset({"raises", "warns", "fail", "approx", "expect"})
_C_COMMENT_OR_STR_RE = re.compile(
    r"""'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/"""
)
_JS_CASE_RE = re.compile(r"\b(x?)(it|test)(?:\.(skip|todo|only))?\s*\(\s*(['\"`])(.{1,160}?)\4")
_CASE_RE = {
    "go": re.compile(r"\bfunc\s+(Test\w+|Fuzz\w+)\s*\("),
    "rs": re.compile(r"#\[(?:[\w:]+::)?test\]\s*(?:#\[[^\]]+\]\s*)*(?:async\s+)?fn\s+(\w+)"),
}
_SKIP_MARK_RE = {
    "js": re.compile(r"\b(?:xit|xtest|xdescribe|fit|fdescribe)\s*\(|\b(?:it|test|describe)\.(?:skip|todo|only)(?:\.each)?\s*\("),
    "go": re.compile(r"\b(?:t|b|f)\.(?:Skip|Skipf|SkipNow)\s*\("),
    "rs": re.compile(r"#\[ignore"),
}
_ASSERT_RE = {
    "js": re.compile(r"\b(?:expect|assert)\s*[.(]"),
    "go": re.compile(r"\b(?:t|tb|f)\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\b|\b(?:assert|require)\.[A-Z]\w*\s*\("),
    "rs": re.compile(r"\b(?:debug_)?assert(?:_eq|_ne)?!\s*\(|\bmatches!\s*\("),
}
_TAUTOLOGY_RE: dict[str, tuple[re.Pattern[str], ...]] = {
    "js": (
        re.compile(r"\bexpect\s*\(\s*(true|false|-?\d+(?:\.\d+)?|'[^']*'|\"[^\"]*\")\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*\1\s*\)"),
        re.compile(r"\bexpect\s*\(\s*(?:true|[1-9]\d*|'[^']+'|\"[^\"]+\")\s*\)\s*\.\s*toBeTruthy\s*\(\s*\)"),
        re.compile(r"\bexpect\s*\(\s*(?:false|0|''|\"\"|null|undefined)\s*\)\s*\.\s*toBeFalsy\s*\(\s*\)"),
        re.compile(r"\bexpect\s*\(\s*null\s*\)\s*\.\s*toBeNull\s*\(\s*\)"),
        re.compile(r"\bexpect\s*\(\s*undefined\s*\)\s*\.\s*toBeUndefined\s*\(\s*\)"),
        re.compile(r"\bassert(?:\.(?:ok|isTrue))?\s*\(\s*(?:true|[1-9]\d*|'[^']+'|\"[^\"]+\")\s*(?:,[^)]*)?\)"),
        re.compile(r"\bassert\.isFalse\s*\(\s*(?:false|0|''|\"\")\s*(?:,[^)]*)?\)"),
        re.compile(r"\bassert\.(?:strictEqual|equal|deepEqual|deepStrictEqual)\s*\(\s*(true|false|-?\d+(?:\.\d+)?|'[^']*'|\"[^\"]*\")\s*,\s*\1\s*(?:,[^)]*)?\)"),
    ),
    "go": (
        re.compile(r"\b(?:assert|require)\.True\s*\([^,]+,\s*true\s*(?:,[^)]*)?\)"),
        re.compile(r"\b(?:assert|require)\.False\s*\([^,]+,\s*false\s*(?:,[^)]*)?\)"),
        re.compile(r"\b(?:assert|require)\.Equal\s*\([^,]+,\s*(true|false|-?\d+(?:\.\d+)?|\"[^\"]*\")\s*,\s*\1\s*(?:,[^)]*)?\)"),
        re.compile(r"\b(?:assert|require)\.(?:NoError|Nil)\s*\([^,]+,\s*nil\s*(?:,[^)]*)?\)"),
    ),
    "rs": (
        re.compile(r"\b(?:debug_)?assert!\s*\(\s*(?:true|!\s*false)\s*(?:,[^)]*)?\)"),
        re.compile(r"\b(?:debug_)?assert_eq!\s*\(\s*(true|false|-?\d+(?:\.\d+)?|\"[^\"]*\")\s*,\s*\1\s*(?:,[^)]*)?\)"),
    ),
}
_CMP_OPS: dict[type[ast.cmpop], Any] = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.Is: operator.is_, ast.IsNot: operator.is_not,
}
_LANG_BY_EXT = {
    ".py": "py", ".ts": "js", ".tsx": "js", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
    ".go": "go", ".rs": "rs",
}


def _git(root: Path, args: list[str]) -> str:
    res = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60, check=False,
    )
    if res.returncode != 0:
        detail = res.stderr.strip()[:300] or res.stdout.strip()[:300]
        raise ValueError(f"git {args[0]} failed for {' '.join(args[1:4])}: {detail}")
    return res.stdout


def _validate_ref(root: Path, ref: str) -> None:
    if not ref or ref.startswith("-") or any(c.isspace() for c in ref):
        raise ValueError(f"Invalid git ref: {ref!r}")
    res = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    if res.returncode != 0:
        raise ValueError(f"Unknown git ref {ref!r}")


def _resolve_git_scope(root: Path) -> tuple[Path, list[str]]:
    """Return `(git_toplevel, pathspec_args)` so subdirectory invocations resolve paths accurately."""
    git_root = _cp.resolve_git_root(root)
    if root != git_root and root.is_relative_to(git_root):
        return git_root, [root.relative_to(git_root).as_posix()]
    return git_root, []


def _call_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    if isinstance(target, ast.Attribute):
        return target.attr
    return target.id if isinstance(target, ast.Name) else ""


def _collect_skip_aliases(tree: ast.Module) -> tuple[set[str], set[str]]:
    """Return `(pytest_aliases, direct_skip_names)` imported in a Python test module."""
    pytest_aliases, direct = {"pytest"}, set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "pytest":
                    pytest_aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module in ("pytest", "unittest"):
            for alias in node.names:
                if alias.name in ("skip", "xfail", "SkipTest", "importorskip"):
                    direct.add(alias.asname or alias.name)
    return pytest_aliases, direct


def _is_imperative_skip(node: ast.AST, pytest_aliases: set[str], direct: set[str]) -> bool:
    if isinstance(node, ast.Raise) and node.exc is not None:
        return _call_name(node.exc) in ({"SkipTest"} | direct)
    if not isinstance(node, ast.Call):
        return False
    if isinstance(node.func, ast.Name):
        return node.func.id in direct
    if not isinstance(node.func, ast.Attribute):
        return False
    owner = node.func.value
    is_pytest = isinstance(owner, ast.Name) and owner.id in pytest_aliases
    return node.func.attr == "skipTest" or (is_pytest and node.func.attr in ("skip", "xfail", "importorskip"))


def _is_terminating_skip(node: ast.AST, pa: set[str], dr: set[str]) -> bool:
    if not isinstance(node, ast.Call):
        return False
    if isinstance(node.func, ast.Name):
        return node.func.id in (dr - {"xfail", "importorskip"})
    return isinstance(node.func, ast.Attribute) and (
        node.func.attr == "skipTest"
        or (isinstance(node.func.value, ast.Name) and node.func.value.id in pa and node.func.attr == "skip")
    )


def _same_trivial_operand(left: ast.AST, right: ast.AST) -> bool:
    if isinstance(left, ast.Constant) and isinstance(right, ast.Constant):
        return left.value == right.value and type(left.value) is type(right.value)
    return isinstance(left, ast.Name) and isinstance(right, ast.Name) and left.id == right.id


def _eval_const_compare(expr: ast.Compare) -> bool | None:
    if not isinstance(expr.left, ast.Constant) or any(not isinstance(c, ast.Constant) for c in expr.comparators):
        return None
    left_val = expr.left.value
    for op, comp in zip(expr.ops, expr.comparators):
        fn = _CMP_OPS.get(type(op))
        if fn is None:
            return None
        try:
            if not fn(left_val, comp.value):
                return False
        except TypeError:
            return None
        left_val = comp.value
    return True


def _const_bool(expr: ast.AST) -> bool | None:
    if isinstance(expr, ast.Constant):
        return bool(expr.value)
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        inner = _const_bool(expr.operand)
        return None if inner is None else (not inner)
    if isinstance(expr, ast.BoolOp):
        vals = [_const_bool(v) for v in expr.values]
        want = isinstance(expr.op, ast.Or)
        return want if any(v is want for v in vals) else ((not want) if all(v is (not want) for v in vals) else None)
    if isinstance(expr, ast.Compare):
        return _eval_const_compare(expr)
    if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
        return False if not expr.elts else (True if all(isinstance(e, ast.Constant) for e in expr.elts) else None)
    return False if isinstance(expr, ast.Dict) and not expr.keys else None


def _is_tautology(expr: ast.AST) -> bool:
    if _const_bool(expr) is True:
        return True
    if not isinstance(expr, ast.Compare) or len(expr.ops) != 1 or len(expr.comparators) != 1:
        return False
    return isinstance(expr.ops[0], (ast.Eq, ast.Is)) and _same_trivial_operand(expr.left, expr.comparators[0])


def _is_tautology_call(node: ast.Call, name: str) -> bool:
    args = node.args
    if not args:
        return False
    if name == "assertTrue":
        return _is_tautology(args[0])
    if name == "assertFalse":
        return _const_bool(args[0]) is False
    if name in ("assertIsNone", "assertIsNotNone"):
        return isinstance(args[0], ast.Constant) and ((args[0].value is None) == (name == "assertIsNone"))
    if len(args) < 2:
        return False
    if name in ("assertEqual", "assertIs"):
        return _same_trivial_operand(args[0], args[1])
    if name in ("assertNotEqual", "assertIsNot"):
        return isinstance(args[0], ast.Constant) and isinstance(args[1], ast.Constant) and args[0].value != args[1].value
    return False


def _scan_expr(expr: ast.AST | None, pytest_aliases: set[str], direct: set[str]) -> tuple[int, bool]:
    if expr is None:
        return 0, False
    count, imp_skip = 0, False
    for node in ast.walk(expr):
        if not imp_skip and _is_imperative_skip(node, pytest_aliases, direct):
            imp_skip = True
        if isinstance(node, ast.Call):
            name = _call_name(node)
            if name and (name in _VERIFY_EXACT or name.lower().startswith(_VERIFY_PREFIXES)):
                count += int(not _is_tautology_call(node, name))
    return count, imp_skip


def _walk_if(stmt: ast.If, pa: set[str], dr: set[str]) -> tuple[int, bool, bool]:
    c0, s0 = _scan_expr(stmt.test, pa, dr)
    cond = _const_bool(stmt.test)
    if cond is not None:
        c1, s1, t1 = _walk_stmts(stmt.body if cond else stmt.orelse, pa, dr)
        return c0 + c1, s0 or s1, t1
    cb, sb, tb = _walk_stmts(stmt.body, pa, dr)
    ce, se, te = _walk_stmts(stmt.orelse, pa, dr)
    return c0 + cb + ce, s0 or sb or se, tb and te


def _walk_loop(stmt: ast.While | ast.For | ast.AsyncFor, pa: set[str], dr: set[str]) -> tuple[int, bool, bool]:
    head = stmt.test if isinstance(stmt, ast.While) else stmt.iter
    c0, s0 = _scan_expr(head, pa, dr)
    dead = _const_bool(head) is False
    cb, sb, _ = (0, False, False) if dead else _walk_stmts(stmt.body, pa, dr)
    ce, se, te = _walk_stmts(stmt.orelse, pa, dr)
    return c0 + cb + ce, s0 or sb or se, (te if dead and isinstance(stmt, ast.While) else False)


def _walk_try_or_match(stmt: ast.stmt, pa: set[str], dr: set[str]) -> tuple[int, bool, bool]:
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        ci = sum(_scan_expr(it.context_expr, pa, dr)[0] for it in stmt.items)
        si = any(_scan_expr(it.context_expr, pa, dr)[1] for it in stmt.items)
        cb, sb, tb = _walk_stmts(stmt.body, pa, dr)
        return ci + cb, si or sb, tb
    if isinstance(stmt, (ast.Try, getattr(ast, "TryStar", ast.Try))):
        cb, sb, tb = _walk_stmts(stmt.body, pa, dr)
        hs = [_walk_stmts(h.body, pa, dr) for h in stmt.handlers]
        ce, se, _ = (0, False, False) if tb else _walk_stmts(stmt.orelse, pa, dr)
        cf, sf, tf = _walk_stmts(stmt.finalbody, pa, dr)
        return cb + sum(x[0] for x in hs) + ce + cf, sb or any(x[1] for x in hs) or se or sf, tf
    if hasattr(ast, "Match") and isinstance(stmt, ast.Match):
        c0, s0 = _scan_expr(stmt.subject, pa, dr)
        cs = [_walk_stmts(case.body, pa, dr) for case in stmt.cases]
        return c0 + sum(x[0] for x in cs), s0 or any(x[1] for x in cs), False
    return 0, False, False


_COMPOUND_STMTS = tuple(
    t for t in (
        ast.If, ast.While, ast.For, ast.AsyncFor, ast.With, ast.AsyncWith,
        ast.Try, getattr(ast, "TryStar", None), getattr(ast, "Match", None),
    ) if t is not None
)


def _walk_compound_stmt(stmt: ast.stmt, pa: set[str], dr: set[str]) -> tuple[int, bool, bool]:
    if isinstance(stmt, ast.If):
        return _walk_if(stmt, pa, dr)
    if isinstance(stmt, (ast.While, ast.For, ast.AsyncFor)):
        return _walk_loop(stmt, pa, dr)
    return _walk_try_or_match(stmt, pa, dr)


def _walk_one_stmt(stmt: ast.stmt, pa: set[str], dr: set[str]) -> tuple[int, bool, bool]:
    if isinstance(stmt, (ast.Return, ast.Raise)):
        c1, s1 = _scan_expr(stmt.value if isinstance(stmt, ast.Return) else stmt.exc, pa, dr)
        return c1, s1 or _is_imperative_skip(stmt, pa, dr), True
    if isinstance(stmt, (ast.Break, ast.Continue)):
        return 0, False, True
    if isinstance(stmt, ast.Assert):
        c1, s1 = _scan_expr(stmt.test, pa, dr)
        return c1 + int(not _is_tautology(stmt.test)), s1, _const_bool(stmt.test) is False
    if isinstance(stmt, _COMPOUND_STMTS):
        return _walk_compound_stmt(stmt, pa, dr)
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return 0, False, False
    c1, s1 = _scan_expr(stmt, pa, dr)
    term = isinstance(stmt, ast.Expr) and _is_terminating_skip(stmt.value, pa, dr)
    return c1, s1 or term, term


def _walk_stmts(stmts: list[ast.stmt], pa: set[str], dr: set[str]) -> tuple[int, bool, bool]:
    total, imp_skip = 0, False
    for stmt in stmts:
        c1, s1, term = _walk_one_stmt(stmt, pa, dr)
        total, imp_skip = total + c1, imp_skip or s1
        if term:
            return total, imp_skip, True
    return total, imp_skip, False


def _count_asserts_and_skip(fn: ast.AST, pytest_aliases: set[str], direct: set[str]) -> tuple[int, bool]:
    body = getattr(fn, "body", None)
    return _walk_stmts(body, pytest_aliases, direct)[:2] if isinstance(body, list) else _scan_expr(fn, pytest_aliases, direct)


def _count_asserts(fn: ast.AST) -> int:
    return _count_asserts_and_skip(fn, {"pytest"}, set())[0]


def _decorator_has_skip_mark(dec: ast.AST) -> bool:
    if _call_name(dec).lower() in _SKIP_DECORATORS:
        return True
    return any(
        isinstance(n, ast.keyword) and n.arg == "marks"
        and any(_call_name(sub).lower() in _SKIP_DECORATORS for sub in ast.walk(n.value))
        for n in ast.walk(dec)
    )


def _has_skip_decorator(node: ast.AST) -> bool:
    return any(_decorator_has_skip_mark(d) for d in getattr(node, "decorator_list", []))


def _body_has_pytestmark_skip(body: list[ast.stmt]) -> bool:
    return any(
        isinstance(n, ast.Assign) and any(_call_name(t) == "pytestmark" for t in n.targets)
        and any(_call_name(sub).lower() in _SKIP_DECORATORS for sub in ast.walk(n.value))
        for n in body
    )


def _py_tests(source: str) -> dict[str, dict[str, Any]]:
    """Map `[Class.]test_name` -> {line, asserts, skipped} for one Python test module."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    pytest_aliases, direct = _collect_skip_aliases(tree)
    out: dict[str, dict[str, Any]] = {}
    scopes: list[tuple[str, list[ast.stmt], bool]] = [("", tree.body, _body_has_pytestmark_skip(tree.body))]
    while scopes:
        prefix, body, inherited = scopes.pop()
        for node in body:
            if isinstance(node, ast.ClassDef):
                cls_skip = inherited or _has_skip_decorator(node) or _body_has_pytestmark_skip(node.body)
                scopes.append((f"{prefix}{node.name}.", node.body, cls_skip))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                asserts, imp_skip = _count_asserts_and_skip(node, pytest_aliases, direct)
                skipped = inherited or _has_skip_decorator(node) or imp_skip
                out[prefix + node.name] = {"line": node.lineno, "asserts": asserts, "skipped": skipped}
    return out


def _strip_c_comments(source: str) -> str:
    """Replace `//` and `/* ... */` comments with spaces while preserving strings and line numbers."""
    def _repl(match: re.Match[str]) -> str:
        text = match.group(0)
        return re.sub(r"[^\n]", " ", text) if text.startswith(("//", "/*")) else text

    return _C_COMMENT_OR_STR_RE.sub(_repl, source)


def _regex_tests(source: str, lang: str) -> dict[str, dict[str, Any]]:
    """Map test name -> {line, skipped} for JS/TS, Go and Rust sources."""
    out: dict[str, dict[str, Any]] = {}
    if lang == "js":
        for m in _JS_CASE_RE.finditer(source):
            skipped = bool(m.group(1)) or m.group(3) in ("skip", "todo", "only")
            out[m.group(5)] = {"line": source.count("\n", 0, m.start()) + 1, "skipped": skipped}
        return out
    for m in _CASE_RE[lang].finditer(source):
        out[m.group(1)] = {"line": source.count("\n", 0, m.start()) + 1, "skipped": False}
    return out


def _strip_tautology_asserts(source: str, lang: str) -> str:
    out = source
    for pat in _TAUTOLOGY_RE.get(lang, ()):
        out = pat.sub(" ", out)
    return out


def _parse(source: str, lang: str) -> dict[str, Any]:
    if lang == "py":
        tests = _py_tests(source)
        return {"lang": lang, "tests": tests, "asserts": sum(t["asserts"] for t in tests.values()), "skip_marks": 0}
    cleaned = _strip_c_comments(source)
    non_taut = _strip_tautology_asserts(cleaned, lang)
    return {
        "lang": lang,
        "tests": _regex_tests(cleaned, lang),
        "asserts": len(_ASSERT_RE[lang].findall(non_taut)),
        "skip_marks": len(_SKIP_MARK_RE[lang].findall(cleaned)),
    }


def _test_lang(rel: str | None) -> str | None:
    if not rel or not is_test_path(rel):
        return None
    return _LANG_BY_EXT.get(PurePosixPath(rel).suffix.lower())


def _empty_parsed(lang: str) -> dict[str, Any]:
    return {"lang": lang, "tests": {}, "asserts": 0, "skip_marks": 0}


def _changed_test_files(
    git_root: Path, base: str, head: str | None, scope: list[str], *, validate: bool = False,
) -> list[tuple[str, str | None, str | None]]:
    """Return `(status, old_path, new_path)` for test files changed between `base` and head/worktree."""
    for ref in (base, head):
        if ref is not None and (not ref or ref.startswith("-") or any(c.isspace() for c in ref)):
            raise ValueError(f"Invalid git ref: {ref!r}")
    diff_args = ["diff", "--name-status", "-z", "-M", base, *([head] if head else []), "--", *scope]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_vb = pool.submit(_validate_ref, git_root, base) if validate else None
        f_vh = pool.submit(_validate_ref, git_root, head) if (validate and head is not None) else None
        f_diff = pool.submit(_git, git_root, diff_args)
        f_un = pool.submit(_git, git_root, ["ls-files", "--others", "--exclude-standard", "-z", "--", *scope]) if head is None else None
        if f_vb is not None:
            f_vb.result()
        if f_vh is not None:
            f_vh.result()
        raw = f_diff.result().split("\0")
        untracked = f_un.result().split("\0") if f_un is not None else []
    entries: list[tuple[str, str | None, str | None]] = []
    idx = 0
    while idx < len(raw) and raw[idx]:
        status = raw[idx][0]
        if status in "RC":
            entries.append((status, raw[idx + 1], raw[idx + 2]))
            idx += 3
            continue
        path = raw[idx + 1]
        entries.append((status, path if status != "A" else None, path if status != "D" else None))
        idx += 2
    entries.extend(("A", None, p) for p in untracked if p)
    return [e for e in entries if _test_lang(e[1]) or _test_lang(e[2])]


def _read(git_root: Path, ref: str | None, rel: str | None) -> str:
    if not rel:
        return ""
    if ref is None:
        fp = (git_root / rel).resolve()
        return fp.read_text(encoding="utf-8", errors="replace") if fp.is_relative_to(git_root) and fp.is_file() else ""
    return _git(git_root, ["show", f"{ref}:{rel}"])


def _finding(rule: str, severity: str, rel: str, line: int, test: str, message: str, base: str) -> dict[str, Any]:
    return {
        "severity": severity, "category": "testing", "rule_id": _RULE + rule, "cwe": "CWE-693",
        "message": message, "file": rel, "line": line, "test": test, "base": base, "confidence": 0.85,
        "remediation": "Restore the removed/skipped verification, or justify the change explicitly in the review.",
    }


def _check_missing_test(
    rel: str, name: str, info: dict[str, Any], moved: dict[str, list[dict[str, Any]]], base: str,
) -> dict[str, Any] | None:
    cands = moved.get(name) or []
    if "asserts" not in info:
        return None if cands else _finding("test-deleted", "high", rel, info["line"], name, f"Test `{name}` was deleted since {base}.", base)
    valid = [c for c in cands if info["asserts"] == 0 or c.get("asserts", 0) > 0]
    if not valid:
        return _finding("test-deleted", "high", rel, info["line"], name, f"Test `{name}` was deleted since {base}.", base)
    best = max(c.get("asserts", 0) for c in valid)
    if best < info["asserts"]:
        return _finding("assertions-removed", "high", rel, info["line"], name, f"Moved test `{name}` lost assertions ({info['asserts']} -> {best}).", base)
    return None


def _compare_file(
    rel: str, old: dict[str, Any], new: dict[str, Any],
    moved: dict[str, list[dict[str, Any]]], deleted_names: set[str], base: str,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name, info in old["tests"].items():
        cur = new["tests"].get(name)
        if cur is None:
            finding = _check_missing_test(rel, name, info, moved, base)
            if finding is not None:
                out.append(finding)
        elif cur["skipped"] and not info["skipped"]:
            out.append(_finding("test-newly-skipped", "high", rel, cur["line"], name, f"Test `{name}` is newly skipped/xfailed.", base))
        elif "asserts" in info and cur["asserts"] < info["asserts"]:
            out.append(_finding("assertions-removed", "high", rel, cur["line"], name, f"Test `{name}` lost assertions ({info['asserts']} -> {cur['asserts']}).", base))
    for name, cur in new["tests"].items():
        if name not in old["tests"] and cur.get("skipped") and name not in deleted_names:
            out.append(_finding("test-newly-skipped", "high", rel, cur["line"], name, f"Newly added test `{name}` is skipped/xfailed.", base))
    has_skip = any(f["rule_id"].endswith("test-newly-skipped") for f in out)
    if new["skip_marks"] > old["skip_marks"] and not has_skip:
        out.append(_finding("test-newly-skipped", "high", rel, 1, "", f"New skip/ignore/focus markers ({old['skip_marks']} -> {new['skip_marks']}).", base))
    if old["lang"] != "py" and new["asserts"] < old["asserts"]:
        out.append(_finding("assertions-removed", "high", rel, 1, "", f"Net assertions removed ({old['asserts']} -> {new['asserts']}).", base))
    return out


def _index_moves(parsed: list[tuple[Any, ...]]) -> tuple[dict[str, list[dict[str, Any]]], set[str]]:
    moved: dict[str, list[dict[str, Any]]] = {}
    deleted_names: set[str] = set()
    for *_, old_p, new_p in parsed:
        for n in set(new_p["tests"]) - set(old_p["tests"]):
            info = new_p["tests"][n]
            if not info.get("skipped"):
                moved.setdefault(n, []).append(info)
        for n in set(old_p["tests"]) - set(new_p["tests"]):
            deleted_names.add(n)
    return moved, deleted_names


def _is_valid_moved_test(info: dict[str, Any], cands: list[dict[str, Any]]) -> bool:
    if not cands:
        return False
    return True if "asserts" not in info else any(info["asserts"] == 0 or c.get("asserts", 0) > 0 for c in cands)


def _batch_read_refs(
    git_root: Path, base: str, head: str | None, changed: list[tuple[str, str | None, str | None]],
) -> dict[str, str]:
    specs: list[str] = []
    for _, old_rel, new_rel in changed:
        if old_rel and _test_lang(old_rel):
            specs.append(f"{base}:{old_rel}")
        if head is not None and new_rel and _test_lang(new_rel):
            specs.append(f"{head}:{new_rel}")
    raw = _cp.git_cat_file_batch(git_root, list(dict.fromkeys(specs)))
    return {k: v.decode("utf-8", errors="replace") for k, v in raw.items()}


def _parse_side(git_root: Path, ref: str | None, rel: str | None, lang: str | None, fallback: str, batched: dict[str, str]) -> dict[str, Any]:
    if not lang:
        return _empty_parsed(fallback)
    src = batched.get(f"{ref}:{rel}") if ref is not None else None
    return _parse(src if src is not None else _read(git_root, ref, rel), lang)


def analyze_test_tampering(root: Path | str, *, base: str = "HEAD", head: str | None = None) -> dict[str, Any]:
    """Detect deleted tests, newly added skips and net-removed assertions between `base` and head/worktree."""
    git_root, scope = _resolve_git_scope(Path(root).expanduser().resolve())
    changed = _changed_test_files(git_root, base, head, scope, validate=True)
    batched = _batch_read_refs(git_root, base, head, changed)
    parsed = []
    for status, old_rel, new_rel in changed:
        old_lang, new_lang = _test_lang(old_rel), _test_lang(new_rel)
        fb = new_lang or old_lang or "py"
        old_p = _parse_side(git_root, base, old_rel, old_lang, fb, batched)
        new_p = _parse_side(git_root, head, new_rel, new_lang, fb, batched)
        parsed.append((status, old_rel, new_rel, old_lang, new_lang, old_p, new_p))
    moved, deleted_names = _index_moves(parsed)
    findings: list[dict[str, Any]] = []
    for status, old_rel, new_rel, old_lang, new_lang, old_p, new_p in parsed:
        if old_lang and (status == "D" or not new_lang):
            lost = [n for n, info in old_p["tests"].items() if not _is_valid_moved_test(info, moved.get(n) or [])]
            if lost:
                f = _finding("test-file-deleted", "high", str(old_rel), 1, ", ".join(lost[:20]), f"Test file deleted with {len(lost)} test(s) since {base}.", base)
                f["deleted_tests"] = len(lost)
                findings.append(f)
            findings.extend(
                f for n, info in old_p["tests"].items()
                if n not in lost and "asserts" in info and (f := _check_missing_test(str(old_rel), n, info, moved, base)) is not None
            )
        elif new_lang:
            findings.extend(_compare_file(str(new_rel), old_p, new_p, moved, deleted_names, base))
    return _summarize(base, head, len(parsed), findings)


def _summarize(base: str, head: str | None, files: int, findings: list[dict[str, Any]]) -> dict[str, Any]:
    count = lambda rule: sum(1 for f in findings if f["rule_id"].endswith(rule))
    deleted = count("/test-deleted") + sum(int(f.get("deleted_tests", 0)) for f in findings)
    return {
        "base": base, "head": head or "WORKTREE",
        "passed": not any(f["severity"] == "high" for f in findings),
        "files_checked": files,
        "summary": {
            "deleted_tests": deleted, "deleted_test_files": count("/test-file-deleted"),
            "newly_skipped": count("/test-newly-skipped"), "assertions_removed": count("/assertions-removed"),
        },
        "findings": findings,
    }
