#!/usr/bin/env python3
"""
test_integrity — Deterministic AI Test-Integrity & Changed-Code Verification analyzer.

Catches "illusion of verification" anti-patterns frequently introduced by AI coding agents:
- Tautological assertions (`assert True`, `assert 1 == 1`, `assert x == x`, `expect(true).toBe(true)`)
- Assertion-free tests (non-skipped test functions performing zero assertions or exception checks)
- Changed production modules lacking corresponding test references in the workspace.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path, PurePosixPath
from typing import Any

import gitignore_filter

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build",
    ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache",
}
_TEST_DIRS = frozenset({"test", "tests", "__tests__", "spec", "specs"})
_TEST_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs"}
_CODE_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs"}
_VERIFY_PREFIXES = ("assert", "check_", "verify_", "expect_", "validate_", "_assert", "_check", "_verify")
_VERIFY_EXACT = frozenset({"raises", "warns", "fail", "xfail", "approx", "expect"})
_SKIP_DECS = frozenset({"skip", "skipIf", "skipUnless", "xfail"})
_JS_TEST_RE = re.compile(r"\b(?:it|test)\s*\(\s*(['\"`])([^'\"`]{1,80})\1\s*,\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*\{")
_JS_TAUTOLOGY_RE = re.compile(r"\bexpect\s*\(\s*(true|false|\d+|'[^']*'|" + '"[^"]*"' + r")\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*\1\s*\)")
_JS_ASSERT_RE = re.compile(r"\b(?:expect|assert|should|toThrow|rejects|resolves)\b")
_GO_TEST_RE = re.compile(r"\bfunc\s+(Test[A-Za-z0-9_]+|Fuzz[A-Za-z0-9_]+)\s*\([^)]*\)\s*\{")
_GO_ASSERT_RE = re.compile(r"(?:\b(?:t|tb|f)\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\b|\b(?:assert|require)\.[A-Z]\w*\s*\(|\bcmp\.Diff\s*\(|\breflect\.DeepEqual\s*\()")
_GO_TAUTOLOGY_RE = re.compile(r"(?:\b(?:assert|require)\.True\s*\([^,]+,\s*true\s*\)|\b(?:assert|require)\.Equal\s*\([^,]+,\s*(true|false|\d+|\"[^\"]*\")\s*,\s*\1\s*\))")
_RS_TEST_RE = re.compile(r"((?:#\[(?:[\w:]+::)?test(?:\([^\]]*\))?\]\s*)(?:#\[[^\]]+\]\s*)*)(?:async\s+)?fn\s+([A-Za-z_]\w*)\s*\([^)]*\)[^{]*\{")
_RS_ASSERT_RE = re.compile(r"(?:\b(?:debug_)?assert(?:_eq|_ne)?!\s*\(|\bpanic!\s*\(|\bmatches!\s*\()")
_RS_TAUTOLOGY_RE = re.compile(r"(?:\bassert!\s*\(\s*true\s*\)|\bassert_eq!\s*\(\s*(true|false|\d+|\"[^\"]*\")\s*,\s*\1\s*\))")


def is_test_path(rel: str) -> bool:
    """Return True when `rel` points to a test file across Python or JS/TS conventions."""
    parts = PurePosixPath(rel.replace("\\", "/")).parts
    if not parts:
        return False
    name = parts[-1].lower()
    in_dir = any(p.lower() in _TEST_DIRS for p in parts[:-1])
    if name in ("conftest.py", "__init__.py", "setup.py"):
        return False
    return (
        name.startswith("test_")
        or name.endswith(("_test.py", "_test.go", ".test.ts", ".test.tsx", ".test.js", ".test.jsx", ".spec.ts", ".spec.tsx", ".spec.js", ".spec.jsx"))
        or (in_dir and name.endswith((".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs")) and "helper" not in name and "fixture" not in name)
    )


def _attr_name(node: ast.AST | None) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _is_skipped_test(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for dec in fn.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if _attr_name(target) in _SKIP_DECS:
            return True
    return False


def _is_tautology_expr(expr: ast.AST) -> bool:
    """Return True when `expr` is trivially always True (`True`, `1 == 1`, `x == x`)."""
    if isinstance(expr, ast.Constant) and expr.value is True:
        return True
    if not isinstance(expr, ast.Compare) or len(expr.ops) != 1 or len(expr.comparators) != 1:
        return False
    if not isinstance(expr.ops[0], (ast.Eq, ast.Is)):
        return False
    left, right = expr.left, expr.comparators[0]
    if isinstance(left, ast.Constant) and isinstance(right, ast.Constant):
        return left.value == right.value and type(left.value) is type(right.value)
    if isinstance(left, ast.Name) and isinstance(right, ast.Name):
        return left.id == right.id
    return False


def _is_verify_call(call: ast.Call) -> bool:
    name = _attr_name(call.func)
    if not name:
        return False
    low = name.lower()
    return name in _VERIFY_EXACT or low.startswith(_VERIFY_PREFIXES)


def _strip_docstring(stmts: list[ast.stmt]) -> list[ast.stmt]:
    if stmts and isinstance(stmts[0], ast.Expr) and isinstance(stmts[0].value, ast.Constant) and isinstance(stmts[0].value.value, str):
        return stmts[1:]
    return stmts


def _is_tautology_unittest_call(call: ast.Call) -> bool:
    name = _attr_name(call.func)
    if name == "assertTrue" and call.args and isinstance(call.args[0], ast.Constant) and call.args[0].value is True:
        return True
    if name in ("assertEqual", "assertIs") and len(call.args) >= 2:
        a, b = call.args[0], call.args[1]
        if isinstance(a, ast.Constant) and isinstance(b, ast.Constant):
            return a.value == b.value and type(a.value) is type(b.value)
        if isinstance(a, ast.Name) and isinstance(b, ast.Name):
            return a.id == b.id
    return False


def _make_finding(
    rule_id: str, severity: str, message: str, rel: str, line: int, remediation: str,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "category": "testing",
        "rule_id": rule_id,
        "cwe": "CWE-570",
        "message": message,
        "file": rel,
        "line": line,
        "confidence": 0.90,
        "remediation": remediation,
    }


def _inspect_py_test_fn(
    fn: ast.FunctionDef | ast.AsyncFunctionDef, rel: str,
) -> tuple[int, list[dict[str, Any]], bool]:
    """Return `(assertion_count, findings, is_assertion_free)` for one Python test function."""
    body = _strip_docstring(list(fn.body))
    if not body or _is_skipped_test(fn):
        return 0, [], False

    verify_count = 0
    findings: list[dict[str, Any]] = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            verify_count += 1
            if _is_tautology_expr(node.test):
                findings.append(_make_finding(
                    "repo-guard/testing/tautological-assert", "medium",
                    f"Tautological assertion in test '{fn.name}' — always passes without checking behavior",
                    rel, node.lineno,
                    "Assert concrete behavioral outputs or state changes instead of trivially true expressions.",
                ))
        elif isinstance(node, ast.Call) and _is_verify_call(node):
            verify_count += 1
            if _is_tautology_unittest_call(node):
                findings.append(_make_finding(
                    "repo-guard/testing/tautological-assert", "medium",
                    f"Tautological unittest assertion in '{fn.name}' — compares identical constant/symbol",
                    rel, node.lineno,
                    "Replace tautological assertion with a check against the computed result.",
                ))

    is_empty = verify_count == 0 and len(body) >= 2
    if is_empty:
        findings.append(_make_finding(
            "repo-guard/testing/assertion-free-test", "low",
            f"Test '{fn.name}' contains no assertions or exception checks — verifies only that it does not crash",
            rel, fn.lineno,
            "Add explicit assertions or `pytest.raises`/`assertRaises` checks validating expected behavior.",
        ))
    return verify_count, findings, is_empty


def _analyze_py_test_file(source: str, rel: str) -> dict[str, Any]:
    """Analyze one Python test file and return counts + findings."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {"tests": 0, "assertions": 0, "assertion_free": 0, "tautologies": 0, "findings": []}

    tests = assertions = assertion_free = tautologies = 0
    findings: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith("test_"):
            continue
        tests += 1
        cnt, fn_hits, is_free = _inspect_py_test_fn(node, rel)
        assertions += cnt
        assertion_free += int(is_free)
        tautologies += sum(1 for h in fn_hits if h["rule_id"].endswith("tautological-assert"))
        findings.extend(fn_hits)
    return {
        "tests": tests, "assertions": assertions,
        "assertion_free": assertion_free, "tautologies": tautologies, "findings": findings,
    }


def _slice_brace_block(text: str, open_idx: int) -> str:
    depth = 0
    for pos in range(open_idx, min(len(text), open_idx + 4000)):
        depth += (text[pos] == "{") - (text[pos] == "}")
        if depth <= 0:
            return text[open_idx + 1:pos]
    return text[open_idx + 1:open_idx + 4000]


def _analyze_js_test_file(source: str, rel: str) -> dict[str, Any]:
    """Analyze one JS/TS test file for tautological `expect()` and assertion-free tests."""
    tests = assertions = assertion_free = tautologies = 0
    findings: list[dict[str, Any]] = []
    for match in _JS_TEST_RE.finditer(source):
        tests += 1
        name = match.group(2)
        line = source.count("\n", 0, match.start()) + 1
        body = _slice_brace_block(source, match.end() - 1)
        hits = len(_JS_ASSERT_RE.findall(body))
        assertions += hits
        if _JS_TAUTOLOGY_RE.search(body):
            tautologies += 1
            findings.append(_make_finding(
                "repo-guard/testing/tautological-assert", "medium",
                f"Tautological expect() in test '{name}' — compares identical literal values",
                rel, line,
                "Assert real rendered state or returned values instead of literal-to-literal equality.",
            ))
        elif hits == 0 and len([ln for ln in body.splitlines() if ln.strip()]) >= 2:
            assertion_free += 1
            findings.append(_make_finding(
                "repo-guard/testing/assertion-free-test", "low",
                f"Test '{name}' contains no expect()/assert checks",
                rel, line,
                "Add explicit `expect(...)` assertions validating behavioral outcomes.",
            ))
    return {
        "tests": tests, "assertions": assertions,
        "assertion_free": assertion_free, "tautologies": tautologies, "findings": findings,
    }


def _analyze_brace_tests(
    source: str, rel: str, spec: tuple[re.Pattern[str], re.Pattern[str], re.Pattern[str], str, int],
) -> dict[str, Any]:
    """Shared analyzer for brace-delimited Go and Rust test functions."""
    fn_re, assert_re, taut_re, hint, name_grp = spec
    tests = assertions = assertion_free = tautologies = 0
    findings: list[dict[str, Any]] = []
    for match in fn_re.finditer(source):
        tests += 1
        name = match.group(name_grp)
        line = source.count("\n", 0, match.start()) + 1
        attrs = match.group(1) if name_grp == 2 else ""
        body = _slice_brace_block(source, match.end() - 1)
        hits = len(assert_re.findall(body)) + (1 if "should_panic" in attrs else 0)
        assertions += hits
        if taut_re.search(body):
            tautologies += 1
            findings.append(_make_finding(
                "repo-guard/testing/tautological-assert", "medium",
                f"Tautological assertion in test '{name}' — compares identical literal values",
                rel, line, hint,
            ))
        elif hits == 0 and len([ln for ln in body.splitlines() if ln.strip()]) >= 2:
            assertion_free += 1
            findings.append(_make_finding(
                "repo-guard/testing/assertion-free-test", "low",
                f"Test '{name}' contains no assertion checks",
                rel, line, hint,
            ))
    return {"tests": tests, "assertions": assertions, "assertion_free": assertion_free, "tautologies": tautologies, "findings": findings}


def _analyze_test_file_by_ext(ext: str, text: str, rel: str) -> dict[str, Any]:
    if ext == ".py":
        return _analyze_py_test_file(text, rel)
    if ext == ".go":
        return _analyze_brace_tests(text, rel, (_GO_TEST_RE, _GO_ASSERT_RE, _GO_TAUTOLOGY_RE, "Add `t.Errorf`/`t.Fatalf` or `assert.*`/`require.*` checks.", 1))
    if ext == ".rs":
        return _analyze_brace_tests(text, rel, (_RS_TEST_RE, _RS_ASSERT_RE, _RS_TAUTOLOGY_RE, "Add `assert!`/`assert_eq!`/`assert_ne!` or `#[should_panic]` checks.", 2))
    return _analyze_js_test_file(text, rel)


def _find_changed_untested_files(
    changed_files: list[str], test_corpus: str, test_names: set[str],
) -> list[str]:
    """Return changed production code files that have no test file or symbol reference."""
    untested: list[str] = []
    for raw in changed_files:
        rel = raw.replace("\\", "/").lstrip("./")
        p = PurePosixPath(rel)
        if p.suffix.lower() not in _CODE_EXTS or is_test_path(rel):
            continue
        stem = p.stem
        if stem in ("__init__", "main", "index", "types", "constants") or len(stem) < 3:
            continue
        has_match = any(stem in tn for tn in test_names) or (stem in test_corpus)
        if not has_match:
            untested.append(rel)
    return sorted(set(untested))[:12]


def _compute_integrity_score(
    tests: int, tautologies: int, assertion_free: int, untested_cnt: int,
) -> float:
    if tests == 0:
        return 0.0
    penalty = (tautologies * 15.0) + (assertion_free * 4.0) + (untested_cnt * 5.0)
    ratio_pen = ((tautologies * 3.0 + assertion_free) / max(1, tests)) * 40.0
    return round(max(0.0, min(100.0, 100.0 - min(60.0, penalty) - min(40.0, ratio_pen))), 1)


def analyze_test_integrity(
    root: Path | str,
    *,
    changed_files: list[str] | None = None,
) -> dict[str, Any]:
    """Analyze Python and JS/TS test suites for assertion integrity and changed-file coverage."""
    root_path = Path(root).resolve()
    all_files = gitignore_filter.walk_files(
        root_path, extensions=_TEST_EXTS, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True,
    )
    test_files = [
        (fp, rel)
        for fp in all_files
        if is_test_path(rel := fp.relative_to(root_path).as_posix())
    ]

    total_tests = total_asserts = total_free = total_taut = 0
    findings: list[dict[str, Any]] = []
    corpus_chunks: list[str] = []
    test_names: set[str] = set()
    for fp, rel in test_files:
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        test_names.add(fp.name.lower())
        if changed_files:
            corpus_chunks.append(text)
        res = _analyze_test_file_by_ext(fp.suffix.lower(), text, rel)
        total_tests += res["tests"]
        total_asserts += res["assertions"]
        total_free += res["assertion_free"]
        total_taut += res["tautologies"]
        findings.extend(res["findings"])

    untested = _find_changed_untested_files(
        list(changed_files or ()), "\n".join(corpus_chunks), test_names,
    )
    score = _compute_integrity_score(total_tests, total_taut, total_free, len(untested))
    avg_asserts = round(total_asserts / total_tests, 2) if total_tests else 0.0
    return {
        "test_files_analyzed": len(test_files),
        "tests_analyzed": total_tests,
        "assertion_free_count": total_free,
        "tautology_count": total_taut,
        "avg_assertions_per_test": avg_asserts,
        "changed_untested_files": untested,
        "score": score,
        "findings": findings,
    }
