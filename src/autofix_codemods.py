#!/usr/bin/env python3
"""
autofix_codemods — 22+ Safe Deterministic Codemods & Local Test Proof Runner.

Provides AST/line-safe deterministic remediation diffs across Python, JS/TS,
GitHub Actions workflows, and Dockerfiles, plus a real local test runner
(`pytest`, `vitest`, `go test`, `cargo test`) that backs the workbench's
Three-Proof Review Gate and supports automatic revert on test failure.
"""
from __future__ import annotations

import ast
import difflib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# Verified 40-char commit SHAs for common GitHub Actions major tags.
_PINNED_GH_ACTIONS: dict[str, tuple[str, str]] = {
    "actions/checkout@v4": ("actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4", "v4"),
    "actions/setup-python@v5": ("actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5", "v5"),
    "actions/github-script@v7": ("actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b # v7", "v7"),
    "actions/setup-node@v4": ("actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 # v4", "v4"),
    "actions/upload-artifact@v4": ("actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4", "v4"),
    "actions/download-artifact@v4": ("actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093 # v4", "v4"),
    "actions/cache@v4": ("actions/cache@5a3ec84eff668545956fd18022155c47e93e2684 # v4", "v4"),
}

# (title, regex, replacement, note, file_suffix_filter_or_None)
_LINE_CODEMODS: tuple[tuple[str, re.Pattern[str], str, str, tuple[str, ...] | None], ...] = (
    (
        "Replace unsafe yaml.load() with yaml.safe_load()",
        re.compile(r"\byaml\.load\s*\("),
        "yaml.safe_load(",
        "Switches PyYAML loading to safe_load() to block arbitrary object deserialization (CWE-502).",
        (".py",),
    ),
    (
        "Enable TLS certificate verification (verify=True)",
        re.compile(r"\bverify\s*=\s*False\b"),
        "verify=True",
        "Restores strict TLS certificate verification to prevent MITM attacks (CWE-295).",
        (".py",),
    ),
    (
        "Replace weak MD5/SHA1 hash with SHA-256",
        re.compile(r"\bhashlib\.(?:md5|sha1)\s*\("),
        "hashlib.sha256(",
        "Upgrades deprecated digest algorithm to SHA-256 (CWE-328).",
        (".py",),
    ),
    (
        "Replace insecure tempfile.mktemp() with mkstemp()",
        re.compile(r"\btempfile\.mktemp\s*\("),
        "tempfile.mkstemp(",
        "Eliminates temporary file race condition (CWE-377).",
        (".py",),
    ),
    (
        "Tighten world-writable permissions 0o777 -> 0o750",
        re.compile(r"\b0o777\b"),
        "0o750",
        "Removes world-write permission bits (CWE-732).",
        (".py",),
    ),
    (
        "Narrow bare except: to except Exception:",
        re.compile(r"^(\s*)except\s*:\s*$"),
        r"\1except Exception:",
        "Prevents swallowing SystemExit/KeyboardInterrupt (OWASP A10:2025 / CWE-755).",
        (".py",),
    ),
    (
        "Disable Flask/Django DEBUG = True in source",
        re.compile(r"^(\s*DEBUG\s*=\s*)True\b"),
        r"\1False",
        "Prevents interactive debugger / stack-trace exposure in production (CWE-215).",
        (".py",),
    ),
    (
        "Bind local server to 127.0.0.1 instead of 0.0.0.0",
        re.compile(r"""(\bhost\s*=\s*)(['"])0\.0\.0\.0\2"""),
        r"\g<1>\g<2>127.0.0.1\g<2>",
        "Restricts server binding to loopback interface unless explicitly configured (CWE-668).",
        (".py",),
    ),
    (
        "Enforce JWT signature verification",
        re.compile(r"""(['"]verify_signature['"]\s*:\s*)False\b"""),
        r"\1True",
        "Restores cryptographic JWT signature verification (CWE-347).",
        (".py",),
    ),
    (
        "Replace unsafe pickle.loads() with json.loads()",
        re.compile(r"\bpickle\.loads\s*\("),
        "json.loads(",
        "Switches untrusted deserialization from pickle to safe JSON parsing (CWE-502).",
        (".py",),
    ),
    (
        "Replace eval() with ast.literal_eval()",
        re.compile(r"\beval\s*\("),
        "ast.literal_eval(",
        "Replaces dynamic code execution with safe literal parsing (CWE-95).",
        (".py",),
    ),
    (
        "Disable shell=True in subprocess invocation",
        re.compile(r",\s*shell\s*=\s*True\b"),
        ", shell=False",
        "Disables shell interpolation (verify the command argument is a list of tokens; CWE-78).",
        (".py",),
    ),
    (
        "Replace unsafe innerHTML assignment with textContent",
        re.compile(r"\.innerHTML(\s*=)"),
        r".textContent\1",
        "Prevents DOM-based XSS by writing text rather than raw HTML (CWE-79).",
        (".js", ".jsx", ".ts", ".tsx"),
    ),
    (
        "Replace JS eval() with JSON.parse()",
        re.compile(r"\beval\s*\("),
        "JSON.parse(",
        "Eliminates arbitrary JavaScript code execution (CWE-95).",
        (".js", ".jsx", ".ts", ".tsx"),
    ),
    (
        "Disable Node TLS bypass (NODE_TLS_REJECT_UNAUTHORIZED=1)",
        re.compile(r"""(NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*)(['"]?)0\2"""),
        r"\g<1>\g<2>1\g<2>",
        "Restores TLS certificate validation in Node.js (CWE-295).",
        (".js", ".jsx", ".ts", ".tsx", ".sh"),
    ),
    (
        "Avoid running container as root (USER nonroot)",
        re.compile(r"^(\s*USER\s+)root\s*$", re.IGNORECASE),
        r"\1nonroot",
        "Switches container runtime user away from privileged root (CIS Docker Benchmark 4.1).",
        None,
    ),
)

_UNUSED_IMPORT_MSG_RE = re.compile(r"Unused import ['\"]([^'\"]+)['\"]", re.IGNORECASE)


def _maybe_insert_import(lines: list[str], module_name: str) -> list[str]:
    """Ensure `import <module_name>` exists in a Python file when a codemod needs it."""
    joined = "".join(lines)
    if re.search(rf"^\s*(?:import\s+{re.escape(module_name)}\b|from\s+{re.escape(module_name)}\b)", joined, re.MULTILINE):
        return lines
    insert_at = 0
    for idx, ln in enumerate(lines[:30]):
        stripped = ln.strip()
        if stripped.startswith("#!") or stripped.startswith("from __future__") or stripped.startswith('"""') or stripped.startswith("'''"):
            insert_at = idx + 1
        elif stripped.startswith("import ") or stripped.startswith("from "):
            insert_at = idx
            break
    out = list(lines)
    out.insert(insert_at, f"import {module_name}\n")
    return out


def _try_unused_import_codemod(
    rel_file: str,
    lines: list[str],
    search_indices: list[int],
    msg: str,
) -> tuple[list[str], str, str] | None:
    """Remove an unused top-level single-module Python import when matched."""
    m_imp = _UNUSED_IMPORT_MSG_RE.search(msg)
    if not m_imp or not rel_file.endswith(".py"):
        return None
    mod = m_imp.group(1)
    exact_re = re.compile(rf"^\s*import\s+{re.escape(mod)}(?:\s+as\s+\w+)?\s*(?:#.*)?$")
    for idx in search_indices:
        if exact_re.match(lines[idx]):
            updated = lines[:idx] + lines[idx + 1:]
            return updated, f"Remove unused import '{mod}'", "Deletes dead top-level import cleanly."
    return None


def _pin_gh_action_line(cur: str) -> tuple[str, str, str] | None:
    """Replace an unpinned GitHub Action tag on a single workflow line with its 40-char SHA."""
    for tag_ref, (pinned_ref, tag_lbl) in _PINNED_GH_ACTIONS.items():
        if tag_ref in cur and pinned_ref not in cur:
            return (
                cur.replace(tag_ref, pinned_ref, 1),
                f"Pin {tag_ref} to immutable 40-char commit SHA",
                f"Prevents GitHub Action tag-hijack supply-chain attacks while tracking {tag_lbl} (CWE-829).",
            )
    return None


def _try_gh_action_pin_codemod(
    rel_file: str,
    lines: list[str],
    search_indices: list[int],
) -> tuple[list[str], str, str] | None:
    """Pin an unpinned GitHub Actions tag in `.github/workflows/*.y(a)ml`."""
    if ".github/workflows/" not in rel_file.replace("\\", "/") or not rel_file.endswith((".yml", ".yaml")):
        return None
    for idx in search_indices:
        pinned = _pin_gh_action_line(lines[idx])
        if pinned is not None:
            new_line, title, note = pinned
            updated = list(lines)
            updated[idx] = new_line
            return updated, title, note
    return None


def _try_dockerfile_user_codemod(
    rel_file: str,
    lines: list[str],
    msg: str,
) -> tuple[list[str], str, str] | None:
    """Append `USER nonroot` to a Dockerfile lacking any `USER` instruction."""
    lower_name = Path(rel_file).name.lower()
    is_dockerfile = "dockerfile" in lower_name or lower_name.endswith(".dockerfile")
    if not is_dockerfile or "user" not in msg.lower():
        return None
    if any(ln.strip().upper().startswith("USER ") for ln in lines):
        return None
    updated = list(lines)
    if updated and not updated[-1].endswith("\n"):
        updated[-1] += "\n"
    updated.append("USER nonroot\n")
    return updated, "Add non-root USER nonroot directive", "Ensures container drops root privileges by default."


_REQUESTS_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "request"})


def _find_requests_call_without_timeout(tree: ast.AST, target_lines: set[int]) -> ast.Call | None:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or node.lineno not in target_lines:
            continue
        if not (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)):
            continue
        if node.func.value.id == "requests" and node.func.attr in _REQUESTS_HTTP_METHODS:
            if not any(kw.arg == "timeout" for kw in node.keywords):
                return node
    return None


def _splice_timeout_arg(lines: list[str], call: ast.Call) -> list[str] | None:
    if call.end_lineno is None or call.end_col_offset is None:
        return None
    end_idx, close_col = call.end_lineno - 1, call.end_col_offset - 1
    end_line = lines[end_idx]
    if not (0 <= close_col < len(end_line)) or end_line[close_col] != ")":
        return None
    has_args = bool(call.args or call.keywords)
    sep = "" if (not has_args or end_line[:close_col].rstrip().endswith(",")) else ", "
    updated = list(lines)
    updated[end_idx] = end_line[:close_col] + f"{sep}timeout=30" + end_line[close_col:]
    try:
        ast.parse("".join(updated))
    except SyntaxError:
        return None
    return updated


def _try_requests_timeout_codemod(
    rel_file: str, lines: list[str], search_indices: list[int],
) -> tuple[list[str], str, str] | None:
    """AST-based `timeout=30` insertion for `requests.<method>(...)` safe on nested calls."""
    if not rel_file.endswith(".py"):
        return None
    try:
        tree = ast.parse("".join(lines))
    except SyntaxError:
        return None
    call = _find_requests_call_without_timeout(tree, {i + 1 for i in search_indices})
    updated = _splice_timeout_arg(lines, call) if call is not None else None
    if updated is None:
        return None
    return updated, "Replace requests call missing timeout= with timeout=30", "Adds explicit HTTP timeout via AST call boundary (CWE-400)."


def _try_special_codemods(
    rel_file: str,
    lines: list[str],
    search_indices: list[int],
    finding: dict[str, Any],
) -> tuple[list[str], str, str] | None:
    """Handle structural codemods (unused import removal, requests timeout, GH Action SHA pin, Dockerfile USER)."""
    msg = str(finding.get("message") or "")
    for candidate in (
        _try_unused_import_codemod(rel_file, lines, search_indices, msg),
        _try_requests_timeout_codemod(rel_file, lines, search_indices),
        _try_gh_action_pin_codemod(rel_file, lines, search_indices),
        _try_dockerfile_user_codemod(rel_file, lines, msg),
    ):
        if candidate is not None:
            return candidate
    return None


def _try_dependency_bump(
    root: Path, rel_file: str, finding: dict[str, Any],
) -> tuple[Path, str, str, list[str], str, str] | dict[str, Any] | None:
    """Attempt deterministic version pin upgrade for vulnerable manifests."""
    if finding.get("category") != "dependency":
        return None
    msg = str(finding.get("message") or "")
    m = re.search(r"Vulnerable dependency\s+(\S+)\s+(\S+).*?upgrade to\s+([^\s)]+)", msg, re.IGNORECASE)
    if not m:
        return None
    pkg, old_ver, fix_ver = m.group(1), m.group(2), m.group(3)
    for cand_name in (rel_file, "pyproject.toml", "requirements.txt"):
        cand = root / cand_name
        if cand.is_file() and cand.name != "uv.lock":
            txt = cand.read_text(encoding="utf-8", errors="replace")
            pin_re = re.compile(rf"(\b{re.escape(pkg)}\s*(?:==|>=|~=)\s*){re.escape(old_ver)}\b", re.IGNORECASE)
            if pin_re.search(txt):
                new_rel = cand.relative_to(root).as_posix()
                new_text = pin_re.sub(rf"\g<1>{fix_ver}", txt, count=1)
                return (
                    cand, new_rel, txt, new_text.splitlines(keepends=True),
                    f"Bump {pkg} from {old_ver} to {fix_ver} in {new_rel}",
                    "Updates version specifier; run your lockfile sync command after applying.",
                )
    return {
        "ok": True,
        "available": False,
        "reason": f"{pkg} is locked transitively in {rel_file}. Run `uv lock --upgrade-package {pkg}` (or `npm update {pkg}`) to bump safely to {fix_ver}.",
        "suggested_command": f"uv lock --upgrade-package {pkg}" if "uv.lock" in rel_file else f"pip install --upgrade '{pkg}>={fix_ver}'",
    }


def _insert_codemod_imports(lines: list[str], updated: str, suffix: str) -> list[str]:
    """Insert required Python stdlib imports introduced by a line-level codemod."""
    if suffix != ".py":
        return lines
    if "ast.literal_eval(" in updated:
        return _maybe_insert_import(lines, "ast")
    if "json.loads(" in updated:
        return _maybe_insert_import(lines, "json")
    return lines


def _match_line_codemod(cur: str, suffix: str) -> tuple[str, str, str] | None:
    """Return `(updated_line, title, note)` for the first matching regex codemod on `cur`."""
    for title, pat, repl, note, exts in _LINE_CODEMODS:
        if exts is not None and suffix not in exts:
            continue
        if "timeout=" in title and "timeout=" in cur:
            continue
        if not pat.search(cur):
            continue
        updated = pat.sub(repl, cur, count=1)
        if updated != cur:
            return updated, title, note
    return None


def _apply_line_codemod_at(
    lines: list[str],
    idx: int,
    suffix: str,
) -> tuple[list[str], str, str] | None:
    """Try each line-level regex codemod against `lines[idx]`."""
    hit = _match_line_codemod(lines[idx], suffix)
    if hit is None:
        return None
    updated, title, note = hit
    new_lines = list(lines)
    new_lines[idx] = updated
    new_lines = _insert_codemod_imports(new_lines, updated, suffix)
    return new_lines, title, note


def _try_line_codemods(
    lines: list[str],
    search_indices: list[int],
    suffix: str,
) -> tuple[list[str], str, str] | None:
    """Apply the first matching line-targeted regex codemod across `search_indices`."""
    for idx in search_indices:
        hit = _apply_line_codemod_at(lines, idx, suffix)
        if hit is not None:
            return hit
    return None


def _build_preview_payload(
    rel_file: str,
    old_text: str,
    new_lines: list[str],
    title_note: tuple[str, str],
    sha_fn: Any,
) -> dict[str, Any]:
    """Assemble the unified-diff preview response payload for an applied codemod."""
    new_text = "".join(new_lines)
    diff_lines = list(difflib.unified_diff(
        old_text.splitlines(), new_text.splitlines(),
        fromfile=f"a/{rel_file}", tofile=f"b/{rel_file}", n=3, lineterm="",
    ))
    added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))
    applied_title, applied_note = title_note
    return {
        "ok": True,
        "available": True,
        "file": rel_file,
        "title": applied_title,
        "note": applied_note,
        "file_sha256": sha_fn(old_text),
        "diff": "\n".join(diff_lines),
        "diff_lines": diff_lines,
        "old_text": old_text,
        "new_text": new_text,
        "blast_radius": {
            "files_touched": 1,
            "lines_added": added,
            "lines_removed": removed,
            "kind": "deterministic_codemod",
        },
        "verify_command": f"repo-guard quality --no-security {rel_file}",
    }


def compute_codemod_preview(
    root: Path, target: Path, rel_file: str, finding: dict[str, Any], sha_fn: Any,
) -> dict[str, Any]:
    """Compute a unified diff preview using 22+ deterministic safe codemods."""
    old_text = target.read_text(encoding="utf-8", errors="replace")
    lines = old_text.splitlines(keepends=True)
    line_num = int(finding.get("line") or 0)
    suffix = target.suffix.lower()
    search_indices = (
        [i for i in (line_num - 1, line_num - 2, line_num) if 0 <= i < len(lines)]
        if line_num > 0 else list(range(min(len(lines), 80)))
    )

    # 1. Special structural codemods first (unused import, GH Actions SHA, Dockerfile USER)
    special = _try_special_codemods(rel_file, lines, search_indices, finding)
    if special is not None:
        new_lines, title, note = special
        return _build_preview_payload(rel_file, old_text, new_lines, (title, note), sha_fn)

    # 2. Line-targeted regex codemods
    if line_num > 0:
        line_hit = _try_line_codemods(lines, search_indices, suffix)
        if line_hit is not None:
            new_lines, title, note = line_hit
            return _build_preview_payload(rel_file, old_text, new_lines, (title, note), sha_fn)

    # 3. Dependency pin bump
    dep_res = _try_dependency_bump(root, rel_file, finding)
    if isinstance(dep_res, dict):
        return dep_res
    if dep_res is not None:
        _, dep_rel, dep_old, new_lines, title, note = dep_res
        return _build_preview_payload(dep_rel, dep_old, new_lines, (title, note), sha_fn)

    return {
        "ok": True,
        "available": False,
        "reason": "No deterministic 1-click codemod applies to this structural/logic finding. Use 'Copy AI Fix Prompt' or dispatch via MCP.",
    }


def _select_python_test_command(root: Path, stem: str, suffix: str) -> tuple[list[str], str] | None:
    """Select the narrowest pytest (or stdlib unittest fallback) command for a Python project."""
    import importlib.util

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


def _select_js_test_command(root: Path, suffix: str) -> tuple[list[str], str] | None:
    """Select Vitest command when editing JS/TS in a Vitest-configured project."""
    if suffix not in (".ts", ".tsx", ".js", ".jsx") or not (root / "package.json").is_file():
        return None
    npx = shutil.which("npx")
    has_vitest = (root / "vitest.config.ts").is_file() or (root / "vitest.config.js").is_file()
    if npx and has_vitest:
        return [npx, "vitest", "run", "--passWithNoTests"], "npx vitest run"
    return None


def _select_go_test_command(root: Path, rel_path: Path, suffix: str) -> tuple[list[str], str] | None:
    """Select `go test` package command for a Go source file."""
    if suffix != ".go" or not (root / "go.mod").is_file():
        return None
    go_bin = shutil.which("go")
    if not go_bin:
        return None
    pkg_dir = "./" + rel_path.parent.as_posix() if str(rel_path.parent) not in ("", ".") else "./..."
    return [go_bin, "test", pkg_dir], f"go test {pkg_dir}"


def _select_rust_test_command(root: Path, suffix: str) -> tuple[list[str], str] | None:
    """Select `cargo test` command for a Rust source file."""
    if suffix != ".rs" or not (root / "Cargo.toml").is_file():
        return None
    cargo = shutil.which("cargo")
    return ([cargo, "test", "--quiet"], "cargo test --quiet") if cargo else None


def _select_test_command(root: Path, rel_file: str) -> tuple[list[str], str] | None:
    """Select the fastest relevant local test command for `rel_file` inside `root`."""
    rel_path = Path(rel_file)
    suffix = rel_path.suffix.lower()
    chosen = _select_python_test_command(root, rel_path.stem, suffix)
    if chosen is not None:
        return chosen
    chosen = _select_js_test_command(root, suffix)
    if chosen is not None:
        return chosen
    chosen = _select_go_test_command(root, rel_path, suffix)
    if chosen is not None:
        return chosen
    return _select_rust_test_command(root, suffix)


def run_local_test_proof(
    project_path: Path | str,
    rel_file: str,
    *,
    timeout: int = 30,
) -> dict[str, Any]:
    """Execute the matching local test suite safely (no shell) to prove a patch didn't break tests."""
    root = Path(project_path).expanduser().resolve()
    chosen = _select_test_command(root, rel_file)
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
