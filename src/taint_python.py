#!/usr/bin/env python3
"""taint_python — Python Pass-1 intraprocedural taint summarizer & boundary detector."""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any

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
PY_SINK_META: dict[str, tuple[str, str, str, str]] = {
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


def is_dynamic_sql_arg(arg: ast.AST) -> bool:
    """Return True if SQL query argument is dynamically built (f-string, +, %, .format, or var)."""
    if isinstance(arg, ast.Constant):
        return False
    return isinstance(arg, (ast.JoinedStr, ast.BinOp, ast.Call, ast.Name, ast.Subscript))


def has_shell_true(call: ast.Call) -> bool:
    """Return True if `call` passes `shell=True`."""
    for kw in call.keywords:
        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
            return True
    return False


def _is_source_attr_chain(chain: str) -> bool:
    """Return True if a dotted attribute chain matches a known Python taint source."""
    return any(chain == p or chain.startswith(p + ".") for p in _PY_SOURCE_ATTRS)


def _call_expr_taint(node: ast.Call) -> tuple[bool, str | None]:
    """Check if a Call expression is a sanitizer or direct taint source; return `(handled, label)`."""
    cname = _attr_chain(node.func)
    short = cname.split(".")[-1] if cname else ""
    if cname in _PY_SANITIZERS or short in _PY_SANITIZERS:
        return True, None
    if cname in _PY_SOURCE_CALLS or any(cname.startswith(p) for p in _PY_SOURCE_ATTRS):
        return True, cname or "untrusted_input"
    return False, None


def _subscript_expr_taint(
    node: ast.Subscript,
    tainted_vars: dict[str, str],
    param_deps: dict[str, set[int]],
) -> tuple[str | None, set[int]]:
    """Compute taint info for a Python subscript expression."""
    chain = _attr_chain(node.value)
    if _is_source_attr_chain(chain):
        return chain, set()
    s1, p1 = expr_taint_info(node.value, tainted_vars, param_deps)
    s2, p2 = expr_taint_info(node.slice, tainted_vars, param_deps)
    return s1 or s2, p1 | p2


def _aggregate_child_taint(
    node: ast.AST,
    tainted_vars: dict[str, str],
    param_deps: dict[str, set[int]],
) -> tuple[str | None, set[int]]:
    """Aggregate taint labels and parameter dependencies across child AST nodes."""
    src: str | None = None
    deps: set[int] = set()
    for child in ast.iter_child_nodes(node):
        c_src, c_deps = expr_taint_info(child, tainted_vars, param_deps)
        if c_src and not src:
            src = c_src
        deps |= c_deps
    return src, deps


def expr_taint_info(
    node: ast.AST | None,
    tainted_vars: dict[str, str],
    param_deps: dict[str, set[int]],
) -> tuple[str | None, set[int]]:
    """Return `(direct_source_label_or_None, set_of_caller_param_indices)` for an expression."""
    if node is None or isinstance(node, ast.Constant):
        return None, set()
    if isinstance(node, ast.Name):
        return tainted_vars.get(node.id), set(param_deps.get(node.id, ()))
    if isinstance(node, ast.Call):
        handled, label = _call_expr_taint(node)
        if handled:
            return label, set()
    if isinstance(node, ast.Attribute):
        chain = _attr_chain(node)
        if _is_source_attr_chain(chain):
            return chain, set()
        return expr_taint_info(node.value, tainted_vars, param_deps)
    if isinstance(node, ast.Subscript):
        return _subscript_expr_taint(node, tainted_vars, param_deps)
    return _aggregate_child_taint(node, tainted_vars, param_deps)


_DIRECT_PY_SINKS: tuple[tuple[str, frozenset[str]], ...] = (
    ("eval", _PY_EVAL_CALLS),
    ("ssrf", _PY_SSRF_CALLS),
    ("path", _PY_PATH_CALLS),
)


def _classify_py_sink(call: ast.Call) -> tuple[str | None, list[ast.AST]]:
    """Classify a Python Call AST node into `(sink_kind, sensitive_arg_nodes)`."""
    if not call.args:
        return None, []
    cname = _attr_chain(call.func)
    short = cname.split(".")[-1] if cname else ""
    first_arg = [call.args[0]]

    if short in _PY_SQL_METHODS and is_dynamic_sql_arg(call.args[0]):
        return "sql", first_arg
    if cname in ("os.system", "os.popen") or (cname in _PY_CMD_CALLS and has_shell_true(call)):
        return "cmd", first_arg
    for kind, sink_names in _DIRECT_PY_SINKS:
        if cname in sink_names:
            return kind, first_arg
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


@dataclass
class _PyFuncWalkState:
    """Mutable intraprocedural taint state while summarizing one Python function."""

    summary: FuncSummary
    tainted_vars: dict[str, str] = field(default_factory=dict)
    param_deps: dict[str, set[int]] = field(default_factory=dict)


def _record_py_sink_call(
    call: ast.Call, sink_kind: str, sink_args: list[ast.AST], state: _PyFuncWalkState,
) -> None:
    """Record direct-source and param-to-sink taint hits for a classified sink call."""
    for sarg in sink_args:
        src_lbl, pdeps = expr_taint_info(sarg, state.tainted_vars, state.param_deps)
        if src_lbl:
            state.summary.direct_source_sinks.append((src_lbl, sink_kind, call.lineno))
        for pidx in pdeps:
            state.summary.param_to_sink.setdefault(pidx, (sink_kind, call.lineno))


def _record_py_call(call: ast.Call, state: _PyFuncWalkState) -> None:
    """Record a sink hit or inter-procedural call site for one Python `ast.Call`."""
    sink_kind, sink_args = _classify_py_sink(call)
    if sink_kind:
        _record_py_sink_call(call, sink_kind, sink_args, state)
        return
    cname = _attr_chain(call.func)
    if not cname or cname in _PY_SANITIZERS:
        return
    site = CallSite(callee=cname, line=call.lineno)
    for a_idx, arg in enumerate(call.args):
        src_lbl, pdeps = expr_taint_info(arg, state.tainted_vars, state.param_deps)
        if src_lbl:
            site.arg_taint_labels[a_idx] = src_lbl
        if pdeps:
            site.arg_param_deps[a_idx] = pdeps
    if site.arg_taint_labels or site.arg_param_deps:
        state.summary.calls.append(site)


def _record_expr_calls(expr: ast.AST, state: _PyFuncWalkState) -> None:
    """Walk an expression subtree and record every nested `ast.Call`."""
    for node in ast.walk(expr):
        if isinstance(node, ast.Call):
            _record_py_call(node, state)


def _bind_py_name_taint(
    name: str,
    src_lbl: str | None,
    pdeps: set[int],
    state: _PyFuncWalkState,
    *,
    clear_missing: bool,
) -> None:
    """Update local taint and parameter-dependency maps for an assigned variable name."""
    if src_lbl:
        state.tainted_vars[name] = src_lbl
    elif clear_missing:
        state.tainted_vars.pop(name, None)
    if pdeps:
        state.param_deps[name] = set(pdeps)
    elif clear_missing:
        state.param_deps.pop(name, None)


def _handle_py_assign(stmt: ast.Assign, state: _PyFuncWalkState) -> None:
    """Propagate taint through a standard Python assignment statement."""
    src_lbl, pdeps = expr_taint_info(stmt.value, state.tainted_vars, state.param_deps)
    _record_expr_calls(stmt.value, state)
    for tgt in stmt.targets:
        if isinstance(tgt, ast.Name):
            _bind_py_name_taint(tgt.id, src_lbl, pdeps, state, clear_missing=True)


def _handle_py_ann_assign(stmt: ast.AnnAssign, state: _PyFuncWalkState) -> None:
    """Propagate taint through an annotated Python assignment statement."""
    if not (isinstance(stmt.target, ast.Name) and stmt.value is not None):
        return
    src_lbl, pdeps = expr_taint_info(stmt.value, state.tainted_vars, state.param_deps)
    _record_expr_calls(stmt.value, state)
    _bind_py_name_taint(stmt.target.id, src_lbl, pdeps, state, clear_missing=False)


def _handle_py_return(stmt: ast.Return, state: _PyFuncWalkState) -> None:
    """Record calls and return-value taint propagation for a Python `return` statement."""
    if stmt.value is None:
        return
    _record_expr_calls(stmt.value, state)
    src_lbl, pdeps = expr_taint_info(stmt.value, state.tainted_vars, state.param_deps)
    if src_lbl and not state.summary.returns_source:
        state.summary.returns_source = src_lbl
    state.summary.param_to_return |= pdeps


def _walk_py_stmt(stmt: ast.AST, state: _PyFuncWalkState) -> None:
    """Recursively summarize taint flow through one Python statement AST node."""
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return  # nested defs are summarized separately
    if isinstance(stmt, ast.Assign):
        _handle_py_assign(stmt, state)
        return
    if isinstance(stmt, ast.AnnAssign):
        _handle_py_ann_assign(stmt, state)
        return
    if isinstance(stmt, ast.Return):
        _handle_py_return(stmt, state)
        return
    if isinstance(stmt, ast.Expr):
        _record_expr_calls(stmt.value, state)
        return
    for child in ast.iter_child_nodes(stmt):
        if isinstance(child, ast.stmt):
            _walk_py_stmt(child, state)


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
    state = _PyFuncWalkState(summary=summary)
    for idx, pname in enumerate(params):
        if pname in ("self", "cls"):
            continue
        state.param_deps[pname] = {idx}
        if is_route and pname not in _PY_SAFE_PARAM_NAMES:
            state.tainted_vars[pname] = f"route param '{pname}'"

    for top_stmt in func.body:
        _walk_py_stmt(top_stmt, state)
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


def summarize_py_source(
    source: str, rel: str, mod_stem: str,
) -> tuple[list[FuncSummary], dict[str, tuple[str, str]], list[dict[str, Any]]] | None:
    """Parse and summarize one Python file; return None on syntax errors."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    py_imps = _extract_py_imports(tree)
    py_bounds = _collect_py_boundaries(tree, rel)
    py_sums = [
        _summarize_py_function(node, rel, mod_stem)
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    return py_sums, py_imps, py_bounds


__all__ = [
    "CallSite",
    "FuncSummary",
    "PY_SINK_META",
    "expr_taint_info",
    "has_shell_true",
    "is_dynamic_sql_arg",
    "summarize_py_source",
]
