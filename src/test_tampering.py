#!/usr/bin/env python3
"""
test_tampering — Diff-aware test-tampering gate.

Compares test files between a git base ref and the working tree (or a head ref) and flags
changes that make a suite pass without proving behavior:
- deleted test functions / deleted test files (HIGH, unless the test moved to another file)
- newly added skips: `@skip`/`@xfail`/`pytest.skip()`/`self.skipTest()`/`it.skip`/`xit`/`t.Skip`/`#[ignore]` (HIGH)
- net-removed assertions in a test (Python) or test file (JS/TS, Go, Rust) (MEDIUM)
"""
from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

from test_integrity import is_test_path

_RULE = "repo-guard/testing/"
_SKIP_DECORATORS = frozenset({"skip", "skipif", "skipunless", "xfail"})
_VERIFY_PREFIXES = ("assert", "check_", "verify_", "expect_", "validate_")
_VERIFY_EXACT = frozenset({"raises", "warns", "fail", "approx", "expect"})
_JS_CASE_RE = re.compile(r"\b(x?)(it|test)(?:\.(skip|todo|only))?\s*\(\s*(['\"`])(.{1,160}?)\4")
_CASE_RE = {
    "go": re.compile(r"\bfunc\s+(Test\w+|Fuzz\w+)\s*\("),
    "rs": re.compile(r"#\[(?:[\w:]+::)?test\]\s*(?:#\[[^\]]+\]\s*)*(?:async\s+)?fn\s+(\w+)"),
}
_SKIP_MARK_RE = {
    "js": re.compile(r"\b(?:xit|xtest|xdescribe)\s*\(|\b(?:it|test|describe)\.(?:skip|todo)\s*\("),
    "go": re.compile(r"\b(?:t|b|f)\.(?:Skip|Skipf|SkipNow)\s*\("),
    "rs": re.compile(r"#\[ignore"),
}
_ASSERT_RE = {
    "js": re.compile(r"\b(?:expect|assert)\s*[.(]"),
    "go": re.compile(r"\b(?:t|tb|f)\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\b|\b(?:assert|require)\.[A-Z]\w*\s*\("),
    "rs": re.compile(r"\b(?:debug_)?assert(?:_eq|_ne)?!\s*\(|\bmatches!\s*\("),
}
_LANG_BY_EXT = {
    ".py": "py", ".ts": "js", ".tsx": "js", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
    ".go": "go", ".rs": "rs",
}


def _git(root: Path, args: list[str]) -> str:
    res = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=60, check=False)
    if res.returncode != 0:
        detail = res.stderr.strip()[:300] or res.stdout.strip()[:300]
        raise ValueError(f"git {args[0]} failed for {' '.join(args[1:4])}: {detail}")
    return res.stdout


def _validate_ref(root: Path, ref: str) -> None:
    if not ref or ref.startswith("-") or any(c.isspace() for c in ref):
        raise ValueError(f"Invalid git ref: {ref!r}")
    res = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        cwd=root, capture_output=True, text=True, timeout=30, check=False,
    )
    if res.returncode != 0:
        raise ValueError(f"Unknown git ref {ref!r}")


def _resolve_git_scope(root: Path) -> tuple[Path, list[str]]:
    """Return `(git_toplevel, pathspec_args)` so subdirectory invocations resolve paths accurately."""
    git_root = Path(_git(root, ["rev-parse", "--show-toplevel"]).strip()).resolve()
    if root != git_root and root.is_relative_to(git_root):
        return git_root, [root.relative_to(git_root).as_posix()]
    return git_root, []


def _call_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    if isinstance(target, ast.Attribute):
        return target.attr
    return target.id if isinstance(target, ast.Name) else ""


def _is_imperative_skip(node: ast.AST) -> bool:
    if isinstance(node, ast.Raise) and node.exc is not None:
        return _call_name(node.exc) == "SkipTest"
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    owner = node.func.value
    is_pytest = isinstance(owner, ast.Name) and owner.id == "pytest"
    return node.func.attr == "skipTest" or (is_pytest and node.func.attr in ("skip", "xfail"))


def _count_asserts(fn: ast.AST) -> int:
    count = 0
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            count += 1
        elif isinstance(node, ast.Call):
            name = _call_name(node)
            count += int(bool(name) and (name in _VERIFY_EXACT or name.lower().startswith(_VERIFY_PREFIXES)))
    return count


def _has_skip_decorator(node: ast.AST) -> bool:
    return any(_call_name(d).lower() in _SKIP_DECORATORS for d in getattr(node, "decorator_list", []))


def _module_skipped(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(_call_name(t) == "pytestmark" for t in node.targets):
            if any(_call_name(n).lower() in _SKIP_DECORATORS for n in ast.walk(node.value)):
                return True
    return False


def _py_tests(source: str) -> dict[str, dict[str, Any]]:
    """Map `[Class.]test_name` -> {line, asserts, skipped} for one Python test module."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    out: dict[str, dict[str, Any]] = {}
    scopes: list[tuple[str, list[ast.stmt], bool]] = [("", tree.body, _module_skipped(tree))]
    while scopes:
        prefix, body, inherited = scopes.pop()
        for node in body:
            if isinstance(node, ast.ClassDef):
                scopes.append((f"{prefix}{node.name}.", node.body, inherited or _has_skip_decorator(node)))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                skipped = inherited or _has_skip_decorator(node) or any(_is_imperative_skip(n) for n in ast.walk(node))
                out[prefix + node.name] = {"line": node.lineno, "asserts": _count_asserts(node), "skipped": skipped}
    return out


def _regex_tests(source: str, lang: str) -> dict[str, dict[str, Any]]:
    """Map test name -> {line, skipped} for JS/TS, Go and Rust sources."""
    out: dict[str, dict[str, Any]] = {}
    if lang == "js":
        for m in _JS_CASE_RE.finditer(source):
            skipped = bool(m.group(1)) or m.group(3) in ("skip", "todo")
            out[m.group(5)] = {"line": source.count("\n", 0, m.start()) + 1, "skipped": skipped}
        return out
    for m in _CASE_RE[lang].finditer(source):
        out[m.group(1)] = {"line": source.count("\n", 0, m.start()) + 1, "skipped": False}
    return out


def _parse(source: str, lang: str) -> dict[str, Any]:
    if lang == "py":
        tests = _py_tests(source)
        return {"lang": lang, "tests": tests, "asserts": sum(t["asserts"] for t in tests.values()), "skip_marks": 0}
    return {
        "lang": lang,
        "tests": _regex_tests(source, lang),
        "asserts": len(_ASSERT_RE[lang].findall(source)),
        "skip_marks": len(_SKIP_MARK_RE[lang].findall(source)),
    }


def _test_lang(rel: str | None) -> str | None:
    if not rel or not is_test_path(rel):
        return None
    return _LANG_BY_EXT.get(PurePosixPath(rel).suffix.lower())


def _empty_parsed(lang: str) -> dict[str, Any]:
    return {"lang": lang, "tests": {}, "asserts": 0, "skip_marks": 0}


def _changed_test_files(
    git_root: Path, base: str, head: str | None, scope: list[str],
) -> list[tuple[str, str | None, str | None]]:
    """Return `(status, old_path, new_path)` for test files changed between `base` and head/worktree."""
    diff_args = ["diff", "--name-status", "-z", "-M", base, *([head] if head else []), "--", *scope]
    raw = _git(git_root, diff_args).split("\0")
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
    if head is None:
        untracked = _git(git_root, ["ls-files", "--others", "--exclude-standard", "-z", "--", *scope]).split("\0")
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


def _compare_file(rel: str, old: dict[str, Any], new: dict[str, Any], moved: set[str], base: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name, info in old["tests"].items():
        cur = new["tests"].get(name)
        if cur is None:
            if name.rsplit(".", 1)[-1] not in moved:
                out.append(_finding("test-deleted", "high", rel, info["line"], name, f"Test `{name}` was deleted since {base}.", base))
        elif cur["skipped"] and not info["skipped"]:
            out.append(_finding("test-newly-skipped", "high", rel, cur["line"], name, f"Test `{name}` is newly skipped/xfailed.", base))
        elif "asserts" in info and cur["asserts"] < info["asserts"]:
            out.append(_finding("assertions-removed", "medium", rel, cur["line"], name,
                                f"Test `{name}` lost assertions ({info['asserts']} -> {cur['asserts']}).", base))
    has_skip = any(f["rule_id"].endswith("test-newly-skipped") for f in out)
    if new["skip_marks"] > old["skip_marks"] and not has_skip:
        out.append(_finding("test-newly-skipped", "high", rel, 1, "", f"New skip/ignore markers ({old['skip_marks']} -> {new['skip_marks']}).", base))
    if old["lang"] != "py" and new["asserts"] < old["asserts"]:
        out.append(_finding("assertions-removed", "medium", rel, 1, "", f"Net assertions removed ({old['asserts']} -> {new['asserts']}).", base))
    return out


def analyze_test_tampering(root: Path | str, *, base: str = "HEAD", head: str | None = None) -> dict[str, Any]:
    """Detect deleted tests, newly added skips and net-removed assertions between `base` and head/worktree."""
    root_path = Path(root).expanduser().resolve()
    git_root, scope = _resolve_git_scope(root_path)
    _validate_ref(git_root, base)
    if head is not None:
        _validate_ref(git_root, head)
    parsed = []
    for status, old_rel, new_rel in _changed_test_files(git_root, base, head, scope):
        old_lang, new_lang = _test_lang(old_rel), _test_lang(new_rel)
        fallback_lang = new_lang or old_lang or "py"
        old_p = _parse(_read(git_root, base, old_rel), old_lang) if old_lang else _empty_parsed(fallback_lang)
        new_p = _parse(_read(git_root, head, new_rel), new_lang) if new_lang else _empty_parsed(fallback_lang)
        parsed.append((status, old_rel, new_rel, old_lang, new_lang, old_p, new_p))
    moved = {
        n.rsplit(".", 1)[-1]
        for *_, old_p, new_p in parsed
        for n in set(new_p["tests"]) - set(old_p["tests"])
        if not new_p["tests"][n].get("skipped")
    }
    findings: list[dict[str, Any]] = []
    for status, old_rel, new_rel, old_lang, new_lang, old_p, new_p in parsed:
        if old_lang and (status == "D" or not new_lang):
            lost = [n for n in old_p["tests"] if n.rsplit(".", 1)[-1] not in moved]
            if lost:
                findings.append(_finding("test-file-deleted", "high", str(old_rel), 1, ", ".join(lost[:20]),
                                         f"Test file deleted with {len(lost)} test(s) since {base}.", base))
                findings[-1]["deleted_tests"] = len(lost)
        elif old_lang and new_lang:
            findings.extend(_compare_file(str(new_rel), old_p, new_p, moved, base))
    return _summarize(base, head, len(parsed), findings)


def _summarize(base: str, head: str | None, files: int, findings: list[dict[str, Any]]) -> dict[str, Any]:
    def count(rule: str) -> int:
        return sum(1 for f in findings if f["rule_id"].endswith(rule))

    deleted = count("/test-deleted") + sum(int(f.get("deleted_tests", 0)) for f in findings)
    return {
        "base": base,
        "head": head or "WORKTREE",
        "passed": not any(f["severity"] == "high" for f in findings),
        "files_checked": files,
        "summary": {
            "deleted_tests": deleted,
            "deleted_test_files": count("/test-file-deleted"),
            "newly_skipped": count("/test-newly-skipped"),
            "assertions_removed": count("/assertions-removed"),
        },
        "findings": findings,
    }
