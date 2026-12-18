#!/usr/bin/env python3
"""
taint_engine — 2-Pass Compositional Cross-File Taint Analysis & Boundary Honesty Ledger.

Traces untrusted data across module/function boundaries in pure Python (zero CodeQL
DB build required) across Python and JS/TS repositories:
  Pass 1 (Per-file summaries):
    - Identifies taint sources (HTTP request params/body/headers, FastAPI/Flask/Express
      route handler parameters, CLI `sys.argv`, `input()`, `os.environ`).
    - Builds per-function summaries: `returns_source`, `param_to_return`, `param_to_sink`
      (CWE-89 SQLi, CWE-78 CMDi, CWE-918 SSRF, CWE-22 Path Traversal, CWE-95 Eval/Exec,
      CWE-79 XSS), honoring explicit framework sanitizers (`shlex.quote`, `html.escape`,
      `int()`, `float()`, `urllib.parse.quote`, parameterized SQL).
    - Records explicit **Boundary Honesty** warnings wherever dynamic constructs
      (`getattr`, `importlib`, `__import__`, raw ORM `.extra()`/`.raw()`, `pickle`,
      JS `Proxy`/`Reflect`) prevent complete static proof.
  Pass 2 (Bounded Inter-Procedural Stitching, depth <= 6):
    - Resolves imported module/symbol calls across files (`from service import f`,
      `service.f(x)`, JS/TS `import { f } from './service'`) and emits multi-hop taint
      findings with exact trace hops (`routes.py:12 -> service.py:8 -> db.py:15`).
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import gitignore_filter

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
}

_MAX_CALL_DEPTH = 6

# Sources: attribute/call prefixes indicating untrusted external input.
_PY_SOURCE_ATTRS = frozenset({
    "request.args", "request.form", "request.json", "request.data",
    "request.values", "request.headers", "request.cookies", "request.get_json",
    "request.query_params", "request.path_params", "request.GET", "request.POST",
    "request.body", "sys.argv", "os.environ", "os.getenv", "flask.request",
})
_PY_SOURCE_CALLS = frozenset({"input", "os.getenv"})
_PY_ROUTE_DECORATORS = frozenset({
    "route", "get", "post", "put", "delete", "patch", "api_view",
})
_PY_SAFE_PARAM_NAMES = frozenset({
    "self", "cls", "request", "req", "db", "session", "conn", "cursor",
    "response", "res", "background_tasks", "current_user", "user",
})

# Sanitizers that neutralize taint propagation cleanly.
_PY_SANITIZERS = frozenset({
    "int", "float", "bool", "len", "abs", "round",
    "shlex.quote", "quote", "html.escape", "escape",
    "markupsafe.escape", "urllib.parse.quote", "urllib.parse.quote_plus",
    "bleach.clean", "re.escape", "os.path.basename", "basename",
})

# Sinks mapped to (cwe, owasp, title, remediation).
_PY_SINK_META: dict[str, tuple[str, str, str, str]] = {
    "sql": (
        "CWE-89", "A05:2025 Injection", "Cross-file SQL injection",
        "Use parameterized queries (`cursor.execute('... WHERE id = ?', (val,))`) instead of interpolating untrusted input.",
    ),
    "cmd": (
        "CWE-78", "A05:2025 Injection", "Cross-file OS command injection",
        "Pass an explicit argument list with `shell=False` and avoid interpolating untrusted input into shell commands.",
    ),
    "ssrf": (
        "CWE-918", "A01:2025 Broken Access Control", "Cross-file Server-Side Request Forgery (SSRF)",
        "Validate URL scheme/host against an explicit allowlist before issuing outbound requests.",
    ),
    "path": (
        "CWE-22", "A01:2025 Broken Access Control", "Cross-file path traversal",
        "Resolve paths against a fixed root and assert `target.resolve().is_relative_to(base_dir)`.",
    ),
    "eval": (
        "CWE-95", "A05:2025 Injection", "Cross-file code/eval injection",
        "Never pass untrusted data to `eval()` or `exec()`; use `ast.literal_eval()` or structured parsers.",
    ),
    "xss": (
        "CWE-79", "A05:2025 Injection", "Cross-file DOM/HTML injection (XSS)",
        "Escape HTML output or assign `textContent` instead of `innerHTML`/`dangerouslySetInnerHTML`.",
    ),
}

_PY_SQL_METHODS = frozenset({"execute", "executemany", "executescript", "raw"})
_PY_CMD_CALLS = frozenset({
    "os.system", "os.popen", "subprocess.run", "subprocess.Popen",
    "subprocess.call", "subprocess.check_output", "subprocess.check_call",
})
_PY_SSRF_CALLS = frozenset({
    "requests.get", "requests.post", "requests.put", "requests.delete",
    "requests.request", "httpx.get", "httpx.post", "httpx.request",
    "urllib.request.urlopen", "urlopen", "aiohttp.ClientSession.get",
})
_PY_PATH_CALLS = frozenset({"open", "Path", "pathlib.Path", "os.remove", "os.unlink", "shutil.rmtree"})
_PY_EVAL_CALLS = frozenset({"eval", "exec"})


@dataclass
class CallSite:
    """One function call recorded inside a function body."""

    callee: str  # raw call name (`foo` or `mod.foo`)
    line: int
    arg_taint_labels: dict[int, str] = field(default_factory=dict)  # arg_idx -> source desc
    arg_param_deps: dict[int, set[int]] = field(default_factory=dict)  # arg_idx -> caller param indices


@dataclass
class FuncSummary:
    """Pass-1 intraprocedural taint summary for a single function."""

    qual_key: str  # `rel_path::func_name`
    file: str
    module: str
    name: str
    line: int
    params: list[str]
    is_route_entry: bool = False
    returns_source: str | None = None
    param_to_return: set[int] = field(default_factory=set)
    param_to_sink: dict[int, tuple[str, int]] = field(default_factory=dict)  # param_idx -> (sink_kind, line)
    direct_source_sinks: list[tuple[str, str, int]] = field(default_factory=list)  # (src_desc, sink_kind, line)
    calls: list[CallSite] = field(default_factory=list)


def _attr_chain(node: ast.AST) -> str:
    """Return dotted attribute/name string for simple AST call targets."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _attr_chain(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def _is_dynamic_sql_arg(arg: ast.AST) -> bool:
    """Return True if SQL query argument is dynamically built (f-string, +, %, .format, or var)."""
    if isinstance(arg, ast.Constant):
        return False
    return isinstance(arg, (ast.JoinedStr, ast.BinOp, ast.Call, ast.Name, ast.Subscript))


def _has_shell_true(call: ast.Call) -> bool:
    """Return True if `call` passes `shell=True`."""
    for kw in call.keywords:
        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
            return True
    return False


def _expr_taint_info(
    node: ast.AST | None,
    tainted_vars: dict[str, str],
    param_deps: dict[str, set[int]],
) -> tuple[str | None, set[int]]:
    """Return `(direct_source_label_or_None, set_of_caller_param_indices)` for an expression."""
    if node is None:
        return None, set()
    if isinstance(node, ast.Constant):
        return None, set()
    if isinstance(node, ast.Name):
        return tainted_vars.get(node.id), set(param_deps.get(node.id, ()))

    # Sanitizer call clears taint completely
    if isinstance(node, ast.Call):
        cname = _attr_chain(node.func)
        short = cname.split(".")[-1] if cname else ""
        if cname in _PY_SANITIZERS or short in _PY_SANITIZERS:
            return None, set()
        if cname in _PY_SOURCE_CALLS or any(cname.startswith(p) for p in _PY_SOURCE_ATTRS):
            return cname or "untrusted_input", set()

    if isinstance(node, ast.Attribute):
        chain = _attr_chain(node)
        if any(chain == p or chain.startswith(p + ".") for p in _PY_SOURCE_ATTRS):
            return chain, set()
        return _expr_taint_info(node.value, tainted_vars, param_deps)

    if isinstance(node, ast.Subscript):
        chain = _attr_chain(node.value)
        if any(chain == p or chain.startswith(p + ".") for p in _PY_SOURCE_ATTRS):
            return chain, set()
        s1, p1 = _expr_taint_info(node.value, tainted_vars, param_deps)
        s2, p2 = _expr_taint_info(node.slice, tainted_vars, param_deps)
        return s1 or s2, p1 | p2

    # Aggregate over child expressions (JoinedStr, BinOp, Call args, containers, etc.)
    src: str | None = None
    deps: set[int] = set()
    for child in ast.iter_child_nodes(node):
        c_src, c_deps = _expr_taint_info(child, tainted_vars, param_deps)
        if c_src and not src:
            src = c_src
        deps |= c_deps
    return src, deps


def _classify_py_sink(call: ast.Call) -> tuple[str | None, list[ast.AST]]:
    """Classify a Python Call AST node into `(sink_kind, sensitive_arg_nodes)`."""
    cname = _attr_chain(call.func)
    short = cname.split(".")[-1] if cname else ""

    if cname in _PY_EVAL_CALLS and call.args:
        return "eval", [call.args[0]]

    if short in _PY_SQL_METHODS and call.args and _is_dynamic_sql_arg(call.args[0]):
        # Parameterized queries with constant SQL string already filtered by `_is_dynamic_sql_arg`
        return "sql", [call.args[0]]

    if cname in ("os.system", "os.popen") and call.args:
        return "cmd", [call.args[0]]
    if cname in _PY_CMD_CALLS and call.args and _has_shell_true(call):
        return "cmd", [call.args[0]]

    if cname in _PY_SSRF_CALLS and call.args:
        return "ssrf", [call.args[0]]

    if cname in _PY_PATH_CALLS and call.args:
        return "path", [call.args[0]]

    return None, []


def _is_route_decorated(func: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Return True if function carries a Flask/FastAPI/Django HTTP route decorator."""
    for dec in func.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        name = _attr_chain(target).split(".")[-1].lower()
        if name in _PY_ROUTE_DECORATORS:
            return True
    return False


def _collect_py_boundaries(tree: ast.AST, rel_path: str) -> list[dict[str, Any]]:
    """Detect dynamic constructs in Python AST that bound static taint guarantees."""
    warnings: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        cname = _attr_chain(node.func)
        short = cname.split(".")[-1] if cname else ""
        line = getattr(node, "lineno", 1)
        kind = ""
        detail = ""
        if cname in ("getattr", "setattr", "__import__", "importlib.import_module"):
            kind = "dynamic_dispatch"
            detail = f"Dynamic reflection/import via `{cname}()` limits static call-graph resolution."
        elif short in ("extra", "raw") and isinstance(node.func, ast.Attribute):
            kind = "orm_raw_boundary"
            detail = f"Dynamic ORM boundary `.{short}()` may bypass standard query-builder analysis."
        elif cname in ("pickle.loads", "pickle.load", "marshal.loads", "dill.loads"):
            kind = "deserialization_boundary"
            detail = f"Cross-process deserialization via `{cname}()` breaks static provenance tracking."
        if kind and (kind, line) not in seen:
            seen.add((kind, line))
            warnings.append({
                "file": rel_path, "line": line, "kind": kind, "symbol": cname or short, "detail": detail,
            })
    return warnings


def _summarize_py_function(
    func: ast.FunctionDef | ast.AsyncFunctionDef,
    rel_path: str,
    mod_name: str,
) -> FuncSummary:
    """Compute Pass-1 intraprocedural taint summary for a single Python function."""
    params = [a.arg for a in func.args.args]
    is_route = _is_route_decorated(func)
    summary = FuncSummary(
        qual_key=f"{rel_path}::{func.name}",
        file=rel_path,
        module=mod_name,
        name=func.name,
        line=func.lineno,
        params=params,
        is_route_entry=is_route,
    )

    tainted_vars: dict[str, str] = {}
    param_deps: dict[str, set[int]] = {}
    for idx, pname in enumerate(params):
        if pname in ("self", "cls"):
            continue
        param_deps[pname] = {idx}
        if is_route and pname not in _PY_SAFE_PARAM_NAMES:
            tainted_vars[pname] = f"route param '{pname}'"

    def _record_call(call: ast.Call) -> None:
        sink_kind, sink_args = _classify_py_sink(call)
        if sink_kind:
            for sarg in sink_args:
                src_lbl, pdeps = _expr_taint_info(sarg, tainted_vars, param_deps)
                if src_lbl:
                    summary.direct_source_sinks.append((src_lbl, sink_kind, call.lineno))
                for pidx in pdeps:
                    summary.param_to_sink.setdefault(pidx, (sink_kind, call.lineno))
            return

        cname = _attr_chain(call.func)
        if not cname or cname in _PY_SANITIZERS:
            return
        site = CallSite(callee=cname, line=call.lineno)
        for a_idx, arg in enumerate(call.args):
            src_lbl, pdeps = _expr_taint_info(arg, tainted_vars, param_deps)
            if src_lbl:
                site.arg_taint_labels[a_idx] = src_lbl
            if pdeps:
                site.arg_param_deps[a_idx] = pdeps
        if site.arg_taint_labels or site.arg_param_deps:
            summary.calls.append(site)

    def _walk_stmt(stmt: ast.AST) -> None:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return  # nested defs are summarized separately
        if isinstance(stmt, ast.Assign):
            src_lbl, pdeps = _expr_taint_info(stmt.value, tainted_vars, param_deps)
            for node in ast.walk(stmt.value):
                if isinstance(node, ast.Call):
                    _record_call(node)
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name):
                    if src_lbl:
                        tainted_vars[tgt.id] = src_lbl
                    else:
                        tainted_vars.pop(tgt.id, None)
                    if pdeps:
                        param_deps[tgt.id] = set(pdeps)
                    else:
                        param_deps.pop(tgt.id, None)
            return
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value:
            src_lbl, pdeps = _expr_taint_info(stmt.value, tainted_vars, param_deps)
            for node in ast.walk(stmt.value):
                if isinstance(node, ast.Call):
                    _record_call(node)
            if src_lbl:
                tainted_vars[stmt.target.id] = src_lbl
            if pdeps:
                param_deps[stmt.target.id] = set(pdeps)
            return
        if isinstance(stmt, ast.Return) and stmt.value is not None:
            for node in ast.walk(stmt.value):
                if isinstance(node, ast.Call):
                    _record_call(node)
            src_lbl, pdeps = _expr_taint_info(stmt.value, tainted_vars, param_deps)
            if src_lbl and not summary.returns_source:
                summary.returns_source = src_lbl
            summary.param_to_return |= pdeps
            return
        if isinstance(stmt, ast.Expr):
            for node in ast.walk(stmt.value):
                if isinstance(node, ast.Call):
                    _record_call(node)
            return
        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                _walk_stmt(child)

    for top_stmt in func.body:
        _walk_stmt(top_stmt)

    return summary


def _extract_py_imports(tree: ast.AST) -> dict[str, tuple[str, str]]:
    """Return `{local_alias: (module_stem, symbol_or_empty)}` for imports in a Python file."""
    imports: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                imports[local] = (alias.name.split(".")[-1], "")
        elif isinstance(node, ast.ImportFrom) and node.module:
            mod_stem = node.module.split(".")[-1]
            for alias in node.names:
                local = alias.asname or alias.name
                imports[local] = (mod_stem, alias.name)
    return imports


# ── Lightweight JS/TS Pass-1 Summarizer (ES imports + function/sink extraction) ──
_JS_IMPORT_NAMED_RE = re.compile(
    r"""import\s*\{([^}]+)\}\s*from\s*['"]([^'"]+)['"]"""
)
_JS_IMPORT_NS_RE = re.compile(
    r"""import\s+(?:\*\s+as\s+)?([A-Za-z_$][\w$]*)\s+from\s*['"]([^'"]+)['"]"""
)
_JS_FUNC_RE = re.compile(
    r"""(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)\s*\{"""
)
_JS_ARROW_RE = re.compile(
    r"""(?:export\s+)?const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>\s*\{"""
)
_JS_BOUNDARY_RE = re.compile(r"\b(Reflect\.apply|new\s+Proxy|eval|new\s+Function)\b")
_JS_SOURCES_RE = re.compile(r"\b(req\.(?:query|body|params|headers)|location\.(?:search|hash)|process\.argv)\b")


def _summarize_js_file(
    source: str, rel_path: str, mod_stem: str,
) -> tuple[list[FuncSummary], dict[str, tuple[str, str]], list[dict[str, Any]]]:
    """Summarize JS/TS functions, relative imports, sinks, and dynamic boundaries."""
    imports: dict[str, tuple[str, str]] = {}
    for m in _JS_IMPORT_NAMED_RE.finditer(source):
        target_mod = Path(m.group(2)).stem
        for part in m.group(1).split(","):
            tok = part.strip()
            if not tok:
                continue
            if " as " in tok:
                orig, alias = [s.strip() for s in tok.split(" as ", 1)]
                imports[alias] = (target_mod, orig)
            else:
                imports[tok] = (target_mod, tok)
    for m in _JS_IMPORT_NS_RE.finditer(source):
        imports[m.group(1)] = (Path(m.group(2)).stem, "")

    boundaries: list[dict[str, Any]] = []
    for idx, line in enumerate(source.splitlines(), 1):
        bm = _JS_BOUNDARY_RE.search(line)
        if bm:
            boundaries.append({
                "file": rel_path, "line": idx, "kind": "dynamic_dispatch",
                "symbol": bm.group(1),
                "detail": f"JS dynamic construct `{bm.group(1)}` bounds static call-graph guarantees.",
            })

    summaries: list[FuncSummary] = []
    lines = source.splitlines()
    for regex in (_JS_FUNC_RE, _JS_ARROW_RE):
        for m in regex.finditer(source):
            fname = m.group(1)
            raw_params = [p.strip().split(":")[0].split("=")[0].strip() for p in m.group(2).split(",") if p.strip()]
            start_line = source[:m.start()].count("\n") + 1
            # Grab bounded function body slice (up to 60 lines or balanced braces)
            body_lines = lines[start_line - 1 : min(len(lines), start_line + 60)]
            body = "\n".join(body_lines)
            summary = FuncSummary(
                qual_key=f"{rel_path}::{fname}",
                file=rel_path,
                module=mod_stem,
                name=fname,
                line=start_line,
                params=raw_params,
            )
            # Check param -> sink patterns in JS/TS body (tracking local variable aliases)
            for p_idx, pname in enumerate(raw_params):
                if not pname or len(pname) < 2:
                    continue
                tracked = [pname]
                for l_off, bl in enumerate(body_lines):
                    lineno = start_line + l_off
                    pat_any = "|".join(re.escape(t) for t in tracked)
                    am = re.search(rf"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*[^;]*\b(?:{pat_any})\b", bl)
                    if am and am.group(1) not in tracked:
                        tracked.append(am.group(1))
                        pat_any = "|".join(re.escape(t) for t in tracked)
                    if re.search(rf"\b(?:exec|execSync|spawnSync)\s*\([^)]*\b(?:{pat_any})\b", bl):
                        summary.param_to_sink.setdefault(p_idx, ("cmd", lineno))
                    elif re.search(rf"\.(?:query|execute)\s*\([^)]*(?:\+|`[^`]*\$\{{)[^)]*\b(?:{pat_any})\b", bl):
                        summary.param_to_sink.setdefault(p_idx, ("sql", lineno))
                    elif re.search(rf"\.innerHTML\s*=\s*[^;]*\b(?:{pat_any})\b", bl):
                        summary.param_to_sink.setdefault(p_idx, ("xss", lineno))
                    elif re.search(rf"\bfetch\s*\([^)]*\b(?:{pat_any})\b", bl):
                        summary.param_to_sink.setdefault(p_idx, ("ssrf", lineno))
                    elif re.search(rf"\bfs\.readFile(?:Sync)?\s*\([^)]*\b(?:{pat_any})\b", bl):
                        summary.param_to_sink.setdefault(p_idx, ("path", lineno))
            # Check calls passing tainted sources (`req.query...`) to imported helpers
            tainted_js_vars: dict[str, str] = {}
            for l_off, bl in enumerate(body_lines):
                lineno = start_line + l_off
                sm = _JS_SOURCES_RE.search(bl)
                if sm:
                    vm = re.search(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=", bl)
                    if vm:
                        tainted_js_vars[vm.group(1)] = sm.group(1)
                for imp_name in imports:
                    cm = re.search(rf"\b{re.escape(imp_name)}(?:\.([A-Za-z_$][\w$]*))?\s*\(([^)]*)\)", bl)
                    if not cm:
                        continue
                    callee = f"{imp_name}.{cm.group(1)}" if cm.group(1) else imp_name
                    raw_args = [a.strip() for a in cm.group(2).split(",") if a.strip()]
                    site = CallSite(callee=callee, line=lineno)
                    for a_idx, arg_txt in enumerate(raw_args):
                        if _JS_SOURCES_RE.search(arg_txt):
                            site.arg_taint_labels[a_idx] = _JS_SOURCES_RE.search(arg_txt).group(1)  # type: ignore[union-attr]
                        else:
                            for tv, tlbl in tainted_js_vars.items():
                                if re.search(rf"\b{re.escape(tv)}\b", arg_txt):
                                    site.arg_taint_labels[a_idx] = tlbl
                                    break
                        for p_idx, pname in enumerate(raw_params):
                            if pname and re.search(rf"\b{re.escape(pname)}\b", arg_txt):
                                site.arg_param_deps.setdefault(a_idx, set()).add(p_idx)
                    if site.arg_taint_labels or site.arg_param_deps:
                        summary.calls.append(site)
            summaries.append(summary)
    return summaries, imports, boundaries


def _resolve_callee(
    caller: FuncSummary,
    callee_name: str,
    file_imports: dict[str, dict[str, tuple[str, str]]],
    by_module_and_name: dict[tuple[str, str], FuncSummary],
    by_name: dict[str, list[FuncSummary]],
) -> FuncSummary | None:
    """Resolve `callee_name` called inside `caller.file` to a target `FuncSummary`."""
    imps = file_imports.get(caller.file, {})
    if "." in callee_name:
        head, tail = callee_name.split(".", 1)
        if head in imps:
            mod_stem, _ = imps[head]
            target = by_module_and_name.get((mod_stem, tail))
            if target:
                return target
        return by_module_and_name.get((head, tail))

    if callee_name in imps:
        mod_stem, orig_sym = imps[callee_name]
        target = by_module_and_name.get((mod_stem, orig_sym or callee_name))
        if target:
            return target

    # Same-file call first, then unambiguous cross-file symbol
    same = by_module_and_name.get((caller.module, callee_name))
    if same and same.qual_key != caller.qual_key:
        return same
    cands = [c for c in by_name.get(callee_name, []) if c.qual_key != caller.qual_key]
    return cands[0] if len(cands) == 1 else None


def analyze_cross_file_taint(root: Path | str) -> dict[str, Any]:
    """Run 2-pass compositional cross-file taint analysis + Boundary Honesty audit."""
    tpath = Path(root).expanduser().resolve()
    files = gitignore_filter.walk_files(
        tpath,
        extensions={".py", ".js", ".jsx", ".ts", ".tsx"},
        exclude_dirs=_EXCLUDE_DIRS,
        respect_gitignore=True,
    )

    summaries: list[FuncSummary] = []
    file_imports: dict[str, dict[str, tuple[str, str]]] = {}
    boundaries: list[dict[str, Any]] = []
    files_scanned = 0

    for fp in files:
        rel = fp.relative_to(tpath).as_posix()
        lower = rel.lower()
        if "test" in lower or "spec" in lower or "benchmark" in lower:
            continue
        try:
            source = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files_scanned += 1
        mod_stem = fp.stem

        if fp.suffix == ".py":
            try:
                tree = ast.parse(source)
            except SyntaxError:
                continue
            file_imports[rel] = _extract_py_imports(tree)
            boundaries.extend(_collect_py_boundaries(tree, rel))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    summaries.append(_summarize_py_function(node, rel, mod_stem))
        else:
            js_sums, js_imps, js_bounds = _summarize_js_file(source, rel, mod_stem)
            file_imports[rel] = js_imps
            summaries.extend(js_sums)
            boundaries.extend(js_bounds)

    # Index summaries for Pass-2 inter-procedural stitching
    by_mod_name: dict[tuple[str, str], FuncSummary] = {}
    by_name: dict[str, list[FuncSummary]] = {}
    for s in summaries:
        by_mod_name[(s.module, s.name)] = s
        by_name.setdefault(s.name, []).append(s)

    # Pass 2: Iterative propagation of `param_to_sink` across call edges (up to depth 6)
    # Also retain the call trace chain for each `(qual_key, param_idx)` -> `(sink_kind, hops)`
    sink_chains: dict[tuple[str, int], tuple[str, list[str]]] = {}
    for s in summaries:
        for pidx, (skind, sline) in s.param_to_sink.items():
            sink_chains[(s.qual_key, pidx)] = (skind, [f"{s.file}:{sline} ({s.name})"])

    for _depth in range(_MAX_CALL_DEPTH):
        changed = False
        for caller in summaries:
            for site in caller.calls:
                callee = _resolve_callee(caller, site.callee, file_imports, by_mod_name, by_name)
                if not callee:
                    continue
                for arg_idx, caller_pidxs in site.arg_param_deps.items():
                    callee_sink = sink_chains.get((callee.qual_key, arg_idx))
                    if not callee_sink:
                        continue
                    skind, callee_hops = callee_sink
                    if len(callee_hops) >= _MAX_CALL_DEPTH:
                        continue
                    for cpidx in caller_pidxs:
                        key = (caller.qual_key, cpidx)
                        if key not in sink_chains:
                            hop = f"{caller.file}:{site.line} ({caller.name})"
                            sink_chains[key] = (skind, [hop, *callee_hops])
                            changed = True
        if not changed:
            break

    # Emit cross-file findings where an entry source flows across >= 2 files to a sink
    findings: list[dict[str, Any]] = []
    emitted: set[tuple[str, int, str]] = set()
    for caller in summaries:
        for site in caller.calls:
            callee = _resolve_callee(caller, site.callee, file_imports, by_mod_name, by_name)
            if not callee:
                continue
            for arg_idx, src_label in site.arg_taint_labels.items():
                callee_sink = sink_chains.get((callee.qual_key, arg_idx))
                if not callee_sink:
                    continue
                skind, callee_hops = callee_sink
                full_hops = [f"{caller.file}:{site.line} ({caller.name})", *callee_hops]
                distinct_files = {h.split(":", 1)[0] for h in full_hops}
                if len(distinct_files) < 2:
                    continue  # intra-file already handled by security_rules
                dedup = (caller.file, site.line, skind)
                if dedup in emitted:
                    continue
                emitted.add(dedup)
                cwe, owasp, title, fix = _PY_SINK_META[skind]
                trace_str = " -> ".join(full_hops)
                findings.append({
                    "severity": "high",
                    "category": "security",
                    "rule_id": f"repo-guard/taint/cross-file-{skind}",
                    "cwe": cwe,
                    "owasp": owasp,
                    "file": caller.file,
                    "line": site.line,
                    "confidence": 0.88,
                    "message": (
                        f"{title}: untrusted {src_label} flows across {len(distinct_files)} files "
                        f"({trace_str})"
                    ),
                    "remediation": f"{fix} Trace: {trace_str}",
                    "_from": "taint",
                })

    boundary_files = len({b["file"] for b in boundaries})
    coverage_pct = round(
        ((files_scanned - boundary_files) / files_scanned * 100.0) if files_scanned else 100.0,
        1,
    )
    by_kind: dict[str, int] = {}
    for b in boundaries:
        by_kind[b["kind"]] = by_kind.get(b["kind"], 0) + 1

    return {
        "files_scanned": files_scanned,
        "functions_summarized": len(summaries),
        "cross_file_findings": findings,
        "boundary_honesty": {
            "static_coverage_pct": coverage_pct,
            "files_with_boundaries": boundary_files,
            "total_warnings": len(boundaries),
            "by_kind": by_kind,
            "warnings": boundaries[:40],
        },
    }
