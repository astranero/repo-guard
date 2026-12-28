#!/usr/bin/env python3
"""
datalog_ir — Zero-Compile Neuro-Symbolic Datalog IR (Souffle-compatible + in-process solver).

Extracts typed AST/Tree-sitter relational facts without compiling target repositories,
evaluates 30 Horn-clause rules covering aliasing, inter-procedural taint, kind-scoped
sanitizers, and missing-authorization (IDOR) mutations, and delegates to native `souffle`
automatically when installed on PATH (falling back to an in-process fixed-point solver).
"""
from __future__ import annotations

import ast
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import gitignore_filter
import ts_engine

_EXCLUDE_DIRS = frozenset({".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache"})
_SCAN_EXTS = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs"})
_ALL_KINDS = ("sqli", "cmdi", "xss", "ssrf", "path", "eval", "deser", "xxe")
_SINK_META: dict[str, tuple[str, str, str]] = {
    "sqli": ("CWE-89", "SQL injection via aliased/inter-procedural taint", "Use parameterized queries."),
    "cmdi": ("CWE-78", "OS command injection via tainted dataflow", "Use argv list with shell=False or shlex.quote()."),
    "xss": ("CWE-79", "Cross-site scripting via untrusted template/HTML sink", "Escape output with html.escape() or DOMPurify."),
    "ssrf": ("CWE-918", "Server-Side Request Forgery via tainted URL", "Allowlist outbound hosts and schemes."),
    "path": ("CWE-22", "Path traversal via tainted filesystem path", "Resolve against a fixed root and validate containment."),
    "eval": ("CWE-95", "Dynamic code evaluation on tainted input", "Replace eval/exec with ast.literal_eval or dispatch maps."),
    "deser": ("CWE-502", "Unsafe deserialization of untrusted input", "Use yaml.safe_load() or json.loads()."),
    "xxe": ("CWE-611", "XML external entity injection via unsafe parser", "Use defusedxml or disable DTD/entity resolution."),
}
_PY_SOURCES = frozenset({"request.args", "request.form", "request.json", "request.data", "request.values", "request.headers", "request.cookies", "request.get_json", "request.query_params", "request.path_params", "request.GET", "request.POST", "request.body", "sys.argv", "input"})
_PY_SINKS: dict[str, str] = {"os.system": "cmdi", "os.popen": "cmdi", "subprocess.run": "cmdi", "subprocess.Popen": "cmdi", "subprocess.call": "cmdi", "eval": "eval", "exec": "eval", "requests.get": "ssrf", "requests.post": "ssrf", "httpx.get": "ssrf", "urllib.request.urlopen": "ssrf", "open": "path", "pickle.loads": "deser", "yaml.load": "deser", "yaml.unsafe_load": "deser", "xml.etree.ElementTree.fromstring": "xxe"}
_PY_SQL_METHODS, _PY_XSS_METHODS = frozenset({"execute", "executemany", "executescript", "raw"}), frozenset({"render_template_string", "mark_safe", "Markup"})
_PY_SANITIZERS: dict[str, tuple[str, ...]] = {"shlex.quote": ("cmdi",), "html.escape": ("xss",), "markupsafe.escape": ("xss",), "bleach.clean": ("xss",), "os.path.basename": ("path",), "urllib.parse.quote": ("xss", "ssrf"), "int": _ALL_KINDS, "float": _ALL_KINDS, "bool": _ALL_KINDS, "UUID": _ALL_KINDS}
_ROUTE_DECORATORS = frozenset({"route", "api_route", "get", "post", "put", "delete", "patch"})
_AUTH_NAMES = frozenset({"require_auth", "login_required", "check_auth", "verify_auth", "authorize", "check_permission", "require_permission", "verify_token", "verify_jwt", "get_current_user", "getServerSession", "requireSession", "require_role"})
_MUTATION_METHODS = frozenset({"delete", "update", "insert", "remove", "unlink", "rmtree", "write_text", "write_bytes", "execute", "commit", "save", "drop"})

SOUFFLE_RULES_DL = """// repo-guard Neuro-Symbolic Souffle Datalog IR (30 Horn-clause rules)
.decl func_def(fn:symbol, file:symbol, line:number, lang:symbol, is_route:number)
.decl param_var(fn:symbol, idx:number, var:symbol)
.decl assign_flow(fn:symbol, dst:symbol, src:symbol, line:number)
.decl alias_edge(fn:symbol, lhs:symbol, rhs:symbol, line:number)
.decl field_flow(fn:symbol, dst:symbol, base:symbol, line:number)
.decl taint_source(fn:symbol, var:symbol, kind:symbol, line:number)
.decl sanitizer_call(fn:symbol, var:symbol, kind:symbol, line:number)
.decl auth_check(fn:symbol, kind:symbol, line:number)
.decl state_mutation(fn:symbol, target:symbol, line:number)
.decl call_edge(caller:symbol, callee:symbol, arg_idx:number, arg_var:symbol, line:number)
.decl call_result(caller:symbol, callee:symbol, dst_var:symbol, line:number)
.decl return_var(fn:symbol, var:symbol, line:number)
.decl sink_call(fn:symbol, var:symbol, kind:symbol, cwe:symbol, line:number)
.decl dead_guard(fn:symbol, line:number)
.decl short_name(short:symbol, fn:symbol)

.input func_def
.input param_var
.input assign_flow
.input alias_edge
.input field_flow
.input taint_source
.input sanitizer_call
.input auth_check
.input state_mutation
.input call_edge
.input call_result
.input return_var
.input sink_call
.input dead_guard
.input short_name

.decl may_alias(fn:symbol, a:symbol, b:symbol)
.decl sanitized(fn:symbol, var:symbol, kind:symbol)
.decl taint_flow(fn:symbol, var:symbol, kind:symbol)
.decl fn_returns_taint(fn:symbol, kind:symbol)
.decl fn_has_auth(fn:symbol)
.decl vuln_taint(fn:symbol, var:symbol, kind:symbol, cwe:symbol, line:number)
.decl route_missing_auth(fn:symbol, target:symbol, line:number)

// Rules 1-6: Forward alias closure & directional copy/field propagation
may_alias(f, a, b) :- alias_edge(f, a, b, _).
may_alias(f, a, c) :- may_alias(f, a, b), may_alias(f, b, c).
sanitized(f, dst, k) :- sanitizer_call(f, dst, k, _).

// Rules 7-12: Sanitizer propagation across clean copies & type casts
sanitized(f, dst, k) :- assign_flow(f, dst, src, _), sanitized(f, src, k), !taint_source(f, dst, k, _).
sanitized(f, v, "sqli") :- sanitized(f, v, "all").
sanitized(f, v, "cmdi") :- sanitized(f, v, "all").
sanitized(f, v, "xss") :- sanitized(f, v, "all").
sanitized(f, v, "ssrf") :- sanitized(f, v, "all").
sanitized(f, v, "path") :- sanitized(f, v, "all").

// Rules 13-20: Intra- and inter-procedural taint propagation across kinds
taint_flow(f, v, k) :- taint_source(f, v, k, _), !sanitized(f, v, k).
taint_flow(f, dst, k) :- assign_flow(f, dst, src, _), taint_flow(f, src, k), !sanitized(f, dst, k).
taint_flow(f, a, k) :- may_alias(f, a, b), taint_flow(f, b, k), !sanitized(f, a, k).
taint_flow(f, dst, k) :- field_flow(f, dst, base, _), taint_flow(f, base, k), !sanitized(f, dst, k).
taint_flow(callee, pvar, k) :- call_edge(caller, cname, idx, avar, _), short_name(cname, callee), taint_flow(caller, avar, k), param_var(callee, idx, pvar), !sanitized(callee, pvar, k).
fn_returns_taint(f, k) :- return_var(f, v, _), taint_flow(f, v, k).
taint_flow(caller, dst, k) :- call_result(caller, cname, dst, _), short_name(cname, callee), fn_returns_taint(callee, k), !sanitized(caller, dst, k).
taint_flow(caller, dst, k) :- call_result(caller, cname, dst, _), short_name(cname, callee), call_edge(caller, cname, idx, avar, _), taint_flow(caller, avar, k), param_var(callee, idx, pvar), return_var(callee, pvar, _), !sanitized(caller, dst, k).

// Rules 21-25: Authorization dominance (excluding dead-code guards) & transitive auth helpers
fn_has_auth(f) :- auth_check(f, _, line), !dead_guard(f, line).
fn_has_auth(caller) :- call_edge(caller, cname, _, _, line), !dead_guard(caller, line), short_name(cname, callee), fn_has_auth(callee).
fn_has_auth(caller) :- call_result(caller, cname, _, line), !dead_guard(caller, line), short_name(cname, callee), fn_has_auth(callee).
route_missing_auth(f, target, line) :- func_def(f, _, _, _, 1), state_mutation(f, target, line), !fn_has_auth(f), !dead_guard(f, line).
vuln_taint(f, v, k, cwe, line) :- sink_call(f, v, k, cwe, line), taint_flow(f, v, k), !sanitized(f, v, k), !dead_guard(f, line).

// Rules 24-30: High-precision kind-specific vulnerability projections
.decl vuln_sqli(fn:symbol, var:symbol, line:number)
.decl vuln_cmdi(fn:symbol, var:symbol, line:number)
.decl vuln_xss(fn:symbol, var:symbol, line:number)
.decl vuln_ssrf(fn:symbol, var:symbol, line:number)
.decl vuln_path(fn:symbol, var:symbol, line:number)
.decl vuln_eval(fn:symbol, var:symbol, line:number)
.decl vuln_deser(fn:symbol, var:symbol, line:number)
.decl vuln_xxe(fn:symbol, var:symbol, line:number)
vuln_sqli(f, v, l) :- vuln_taint(f, v, "sqli", _, l).
vuln_cmdi(f, v, l) :- vuln_taint(f, v, "cmdi", _, l).
vuln_xss(f, v, l) :- vuln_taint(f, v, "xss", _, l).
vuln_ssrf(f, v, l) :- vuln_taint(f, v, "ssrf", _, l).
vuln_path(f, v, l) :- vuln_taint(f, v, "path", _, l).
vuln_eval(f, v, l) :- vuln_taint(f, v, "eval", _, l).
vuln_deser(f, v, l) :- vuln_taint(f, v, "deser", _, l).
vuln_xxe(f, v, l) :- vuln_taint(f, v, "xxe", _, l).

.output vuln_taint
.output route_missing_auth
"""

RULE_COUNT = sum(1 for ln in SOUFFLE_RULES_DL.splitlines() if ":-" in ln)


@dataclass
class DatalogFactBase:
    """Relational EDB fact tables extracted from source files without compilation."""
    func_def: list[tuple[str, str, int, str, int]] = field(default_factory=list)
    param_var: list[tuple[str, int, str]] = field(default_factory=list)
    assign_flow: list[tuple[str, str, str, int]] = field(default_factory=list)
    alias_edge: list[tuple[str, str, str, int]] = field(default_factory=list)
    field_flow: list[tuple[str, str, str, int]] = field(default_factory=list)
    taint_source: list[tuple[str, str, str, int]] = field(default_factory=list)
    sanitizer_call: list[tuple[str, str, str, int]] = field(default_factory=list)
    auth_check: list[tuple[str, str, int]] = field(default_factory=list)
    state_mutation: list[tuple[str, str, int]] = field(default_factory=list)
    call_edge: list[tuple[str, str, int, str, int]] = field(default_factory=list)
    call_result: list[tuple[str, str, str, int]] = field(default_factory=list)
    return_var: list[tuple[str, str, int]] = field(default_factory=list)
    sink_call: list[tuple[str, str, str, str, int]] = field(default_factory=list)
    dead_guard: list[tuple[str, int]] = field(default_factory=list)
    func_meta: dict[str, tuple[str, int, str]] = field(default_factory=dict)
    short_name_map: dict[str, list[str]] = field(default_factory=dict)

def _dotted(node: ast.AST) -> str:
    return ast.unparse(node) if isinstance(node, (ast.Attribute, ast.Name)) else ""
def _expr_names(node: ast.AST) -> list[str]:
    return [n.id for n in ast.walk(node) if isinstance(n, ast.Name)]
def _is_route_fn(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return any(_dotted(dec.func if isinstance(dec, ast.Call) else dec).split(".")[-1] in _ROUTE_DECORATORS for dec in node.decorator_list)
def _expr_is_py_source(node: ast.AST) -> bool:
    return any(
        (isinstance(sub, ast.Attribute) and _dotted(sub) in _PY_SOURCES)
        or (isinstance(sub, ast.Call) and _dotted(sub.func) in _PY_SOURCES)
        or (isinstance(sub, ast.Name) and sub.id == "input")
        for sub in ast.walk(node)
    )
def _py_sanitizer_kinds(node: ast.AST) -> tuple[str, ...]:
    if not isinstance(node, ast.Call):
        return ()
    name = _dotted(node.func)
    return _PY_SANITIZERS.get(name) or _PY_SANITIZERS.get(name.split(".")[-1], ())
def _is_dynamic_sql(arg: ast.AST) -> bool:
    return isinstance(arg, (ast.JoinedStr, ast.BinOp, ast.Name)) or (
        isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == "format"
    )


def _record_py_call(fn_id: str, call: ast.Call, facts: DatalogFactBase, dst_var: str = "") -> None:
    dotted = _dotted(call.func)
    leaf = dotted.split(".")[-1]
    line = int(getattr(call, "lineno", 0))
    if leaf in _AUTH_NAMES or dotted in _AUTH_NAMES:
        facts.auth_check.append((fn_id, leaf, line))
    if leaf in _MUTATION_METHODS:
        facts.state_mutation.append((fn_id, dotted or leaf, line))
    if dst_var and dotted:
        facts.call_result.append((fn_id, leaf, dst_var, line))
    for idx, arg in enumerate(call.args):
        for v in _expr_names(arg):
            facts.call_edge.append((fn_id, leaf, idx, v, line))
    _record_py_sink(fn_id, call, dotted, leaf, line, facts)


def _has_shell_true_kw(call: ast.Call) -> bool:
    return any(kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True for kw in call.keywords)

def _unwrap_await(node: ast.AST) -> ast.AST:
    return node.value if isinstance(node, ast.Await) else node

def _sink_arg_exprs(call: ast.Call) -> list[ast.AST]:
    return [*call.args[:1], *(kw.value for kw in call.keywords if kw.arg in ("args", "cmd", "command", "sql", "query", "url", "file", "path"))]

def _add_sink_vars(facts: DatalogFactBase, fn_id: str, arg: ast.AST, kind: str, line: int) -> None:
    cwe = _SINK_META[kind][0]
    if _expr_is_py_source(arg):
        syn = f"__inline_src_{line}"
        facts.taint_source.append((fn_id, syn, kind, line))
        facts.sink_call.append((fn_id, syn, kind, cwe, line))
    facts.sink_call.extend((fn_id, var, kind, cwe, line) for var in _expr_names(arg))

def _record_py_sink(fn_id: str, call: ast.Call, dotted: str, leaf: str, line: int, facts: DatalogFactBase) -> None:
    exprs = _sink_arg_exprs(call)
    if not exprs:
        return
    if dotted in _PY_SINKS:
        if not (dotted.startswith("subprocess.") and not _has_shell_true_kw(call)):
            for ex in exprs:
                _add_sink_vars(facts, fn_id, ex, _PY_SINKS[dotted], line)
    elif leaf in _PY_SQL_METHODS and _is_dynamic_sql(exprs[0]):
        _add_sink_vars(facts, fn_id, exprs[0], "sqli", line)
    elif leaf in _PY_XSS_METHODS:
        _add_sink_vars(facts, fn_id, exprs[0], "xss", line)


def _record_py_assign_rhs(fn_id: str, dst: str, value: ast.AST, line: int, facts: DatalogFactBase) -> None:
    val = _unwrap_await(value)
    if isinstance(val, ast.Name):
        facts.assign_flow.append((fn_id, dst, val.id, line))
        facts.alias_edge.append((fn_id, dst, val.id, line))
        return
    if isinstance(val, ast.Attribute) and isinstance(val.value, ast.Name):
        facts.field_flow.append((fn_id, dst, val.value.id, line))
        return
    skip_root = ""
    if isinstance(val, ast.Call):
        _record_py_call(fn_id, val, facts, dst_var=dst)
        skip_root = _dotted(val.func).split(".", 1)[0]
    for var in _expr_names(val):
        if var != skip_root:
            facts.assign_flow.append((fn_id, dst, var, line))


def _record_py_assign(fn_id: str, target: ast.AST, value: ast.AST, line: int, facts: DatalogFactBase) -> None:
    if not isinstance(target, ast.Name):
        return
    dst, val = target.id, _unwrap_await(value)
    san_kinds = _py_sanitizer_kinds(val)
    if san_kinds:
        facts.sanitizer_call.extend((fn_id, dst, kind, line) for kind in san_kinds)
        if set(san_kinds) >= set(_ALL_KINDS):
            return
    if _expr_is_py_source(val):
        facts.taint_source.extend((fn_id, dst, kind, line) for kind in _ALL_KINDS)
        return
    _record_py_assign_rhs(fn_id, dst, val, line, facts)


def _is_const_false_test(test: ast.AST) -> bool:
    return (isinstance(test, ast.Constant) and test.value in (False, 0, None, "")) or (
        isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) and isinstance(test.operand, ast.Constant) and test.operand.value is True
    )

def _record_dead_guards(fn_id: str, fn_node: ast.AST, facts: DatalogFactBase) -> None:
    for node in ast.walk(fn_node):
        if isinstance(node, ast.If) and _is_const_false_test(node.test):
            facts.dead_guard.extend((fn_id, int(ln)) for stmt in node.body for sub in ast.walk(stmt) if (ln := getattr(sub, "lineno", 0)))

def _walk_own_stmts(body: list[ast.stmt], fn_id: str, facts: DatalogFactBase) -> None:
    """Walk statements belonging directly to `fn_id`, skipping nested classes/functions."""
    for stmt in body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        _visit_py_stmt(fn_id, stmt, facts)
        for attr in ("body", "orelse", "finalbody"):
            sub = getattr(stmt, attr, None)
            if isinstance(sub, list):
                _walk_own_stmts(sub, fn_id, facts)
        for handler in getattr(stmt, "handlers", ()) or ():
            _walk_own_stmts(handler.body, fn_id, facts)


def _index_py_scope(body: list[ast.stmt], rel: str, prefix: tuple[str, ...], in_class: bool, facts: DatalogFactBase) -> None:
    for node in body:
        if isinstance(node, ast.ClassDef):
            _index_py_scope(node.body, rel, (*prefix, node.name), True, facts)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qname = ".".join((*prefix, node.name))
            fn_id = f"{rel}::{qname}"
            facts.func_def.append((fn_id, rel, int(node.lineno), "python", int(_is_route_fn(node))))
            facts.func_meta[fn_id] = (rel, int(node.lineno), "python")
            facts.short_name_map.setdefault(node.name, []).append(fn_id)
            if prefix:
                facts.short_name_map.setdefault(qname, []).append(fn_id)
            args = list(node.args.args)
            if in_class and args and args[0].arg in ("self", "cls"):
                args = args[1:]
            facts.param_var.extend((fn_id, idx, arg.arg) for idx, arg in enumerate(args))
            _record_dead_guards(fn_id, node, facts)
            _walk_own_stmts(node.body, fn_id, facts)
            _index_py_scope(node.body, rel, (*prefix, node.name), False, facts)


def _extract_python_facts(rel: str, source: str, facts: DatalogFactBase) -> None:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return
    _index_py_scope(tree.body, rel, (), False, facts)

def _visit_py_stmt(fn_id: str, stmt: ast.AST, facts: DatalogFactBase) -> None:
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        _record_py_assign(fn_id, stmt.targets[0], stmt.value, int(stmt.lineno), facts)
    elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign)) and stmt.value is not None:
        _record_py_assign(fn_id, stmt.target, stmt.value, int(stmt.lineno), facts)
    elif isinstance(stmt, ast.Return) and stmt.value is not None:
        val = _unwrap_await(stmt.value)
        facts.return_var.extend((fn_id, v, int(stmt.lineno)) for v in _expr_names(val))
        if isinstance(val, ast.Call):
            _record_py_call(fn_id, val, facts)
    elif isinstance(stmt, ast.Expr) and isinstance(val := _unwrap_await(stmt.value), ast.Call):
        _record_py_call(fn_id, val, facts)


_TS_ASSIGN_RE = re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(.+?);?$")
_TS_SRC_RE = re.compile(r"\b(?:req|request)\.(?:query|body|params|headers)\b|process\.argv")
_TS_CALL_RE = re.compile(r"\b([A-Za-z_$][\w$.]*)\s*\(([^)]*)\)")
_TS_SINKS = {"execSync": "cmdi", "exec": "cmdi", "child_process.exec": "cmdi", "eval": "eval", "fetch": "ssrf"}


def _extract_ts_facts(rel: str, source: str, lang: str, facts: DatalogFactBase) -> None:
    tree, raw = ts_engine.parse_bytes(source, lang)
    if tree is None:
        return
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.named_children))
        if not ts_engine.is_function_node(node, raw):
            continue
        name = ts_engine.name_of(node, raw) or "anonymous"
        fn_id = f"{rel}::{name}"
        line = node.start_point[0] + 1
        facts.func_def.append((fn_id, rel, line, lang, 0))
        facts.func_meta[fn_id] = (rel, line, lang)
        facts.short_name_map.setdefault(name, []).append(fn_id)
        _extract_ts_fn_lines(fn_id, ts_engine.decode_node(node, raw), line, facts)


_IDENT_RE = re.compile(r"^[A-Za-z_$][\w$]*$")


def _extract_ts_params(fn_id: str, header: str, facts: DatalogFactBase) -> None:
    pm = re.search(r"\(([^)]*)\)", header)
    if not pm:
        return
    for idx, raw_p in enumerate(pm.group(1).split(",")):
        pname = raw_p.strip().split(":")[0].split("=")[0].strip()
        if pname and _IDENT_RE.match(pname):
            facts.param_var.append((fn_id, idx, pname))


def _record_ts_call(fn_id: str, cname: str, args_str: str, ln_no: int, facts: DatalogFactBase) -> None:
    leaf = cname.split(".")[-1]
    if leaf in _AUTH_NAMES:
        facts.auth_check.append((fn_id, leaf, ln_no))
    sink_kind = _TS_SINKS.get(cname) or _TS_SINKS.get(leaf)
    for idx, arg in enumerate(a.strip() for a in args_str.split(",") if a.strip()):
        if not _IDENT_RE.match(arg):
            continue
        facts.call_edge.append((fn_id, leaf, idx, arg, ln_no))
        if sink_kind:
            facts.sink_call.append((fn_id, arg, sink_kind, _SINK_META[sink_kind][0], ln_no))


def _record_ts_line(fn_id: str, stripped: str, ln_no: int, facts: DatalogFactBase) -> None:
    am = _TS_ASSIGN_RE.match(stripped)
    if am:
        dst, rhs = am.group(1), am.group(2).strip()
        if _TS_SRC_RE.search(rhs):
            facts.taint_source.extend((fn_id, dst, kind, ln_no) for kind in _ALL_KINDS)
        elif _IDENT_RE.match(rhs):
            facts.assign_flow.append((fn_id, dst, rhs, ln_no))
            facts.alias_edge.append((fn_id, dst, rhs, ln_no))
        else:
            for cm in _TS_CALL_RE.finditer(rhs):
                leaf = cm.group(1).split(".")[-1]
                facts.call_result.append((fn_id, leaf, dst, ln_no))
                _record_ts_call(fn_id, cm.group(1), cm.group(2), ln_no, facts)
        return
    for cm in _TS_CALL_RE.finditer(stripped):
        _record_ts_call(fn_id, cm.group(1), cm.group(2), ln_no, facts)


def _extract_ts_fn_lines(fn_id: str, body: str, base_line: int, facts: DatalogFactBase) -> None:
    lines = body.splitlines()
    if lines:
        _extract_ts_params(fn_id, lines[0], facts)
    for off, raw_ln in enumerate(lines[1:], start=1):
        _record_ts_line(fn_id, raw_ln.strip(), base_line + off, facts)


def extract_datalog_facts(root: Path | str) -> DatalogFactBase:
    """Extract relational EDB facts from all supported files under `root` without compiling."""
    root_path = Path(root).resolve()
    facts = DatalogFactBase()
    for path in gitignore_filter.walk_files(root_path, extensions=set(_SCAN_EXTS), exclude_dirs=set(_EXCLUDE_DIRS)):
        rel = path.relative_to(root_path).as_posix()
        lang = ts_engine.language_for_ext(path.suffix) or ""
        source = path.read_text(encoding="utf-8", errors="replace")
        if lang == "python":
            _extract_python_facts(rel, source, facts)
        elif lang:
            _extract_ts_facts(rel, source, lang, facts)
    return facts


def _write_tsv(path: Path, rows: list[tuple[Any, ...]]) -> None:
    lines = ["\t".join(str(cell) for cell in row) for row in rows]
    path.write_text(("\n".join(lines) + "\n") if lines else "", encoding="utf-8")


def export_souffle_program(facts: DatalogFactBase, out_dir: Path | str) -> dict[str, Any]:
    """Export the 30-rule Souffle `.dl` program and TSV `.facts` tables to `out_dir`."""
    dest = Path(out_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    prog = dest / "repo_guard_ir.dl"
    prog.write_text(SOUFFLE_RULES_DL, encoding="utf-8")
    tables = (
        "func_def", "param_var", "assign_flow", "alias_edge", "field_flow",
        "taint_source", "sanitizer_call", "auth_check", "state_mutation",
        "call_edge", "call_result", "return_var", "sink_call", "dead_guard",
    )
    counts: dict[str, int] = {}
    for name in tables:
        rows = getattr(facts, name)
        _write_tsv(dest / f"{name}.facts", rows)
        counts[name] = len(rows)
    sname_rows = [(short, fn_id) for short, fns in facts.short_name_map.items() for fn_id in fns]
    _write_tsv(dest / "short_name.facts", sname_rows)
    counts["short_name"] = len(sname_rows)
    return {"program_path": str(prog), "facts_dir": str(dest), "fact_counts": counts, "rule_count": RULE_COUNT}


def _resolve_callees(name: str, facts: DatalogFactBase) -> list[str]:
    return [name] if name in facts.func_meta else facts.short_name_map.get(name, [])

def _build_alias_pairs(facts: DatalogFactBase) -> set[tuple[str, str, str]]:
    aliases = {(f, d, s) for f, d, s, _ in facts.assign_flow} | {(f, d, b) for f, d, b, _ in facts.field_flow}
    aliases.update((f, a, b) for f, a, b, _ in facts.alias_edge)
    return aliases

def _step_sanitized(facts: DatalogFactBase, sanitized: set[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    return {(f, d, k) for f, d, s, _ in facts.assign_flow for k in _ALL_KINDS if (f, s, k) in sanitized and (f, d, k) not in sanitized}

def _step_auth(facts: DatalogFactBase, has_auth: set[str], dead: set[tuple[str, int]]) -> set[str]:
    return {
        caller for caller, callee, _, _, ln in facts.call_edge
        if (caller, ln) not in dead and any(cid in has_auth for cid in _resolve_callees(callee, facts))
    } - has_auth

def _init_fixpoint(facts: DatalogFactBase, dead: set[tuple[str, int]]) -> tuple[set[tuple[str, str, str]], set[tuple[str, str, str]], set[str]]:
    sanitized = {(f, v, k) for f, v, k, ln in facts.sanitizer_call if (f, ln) not in dead}
    taint = {(f, v, k) for f, v, k, ln in facts.taint_source if (f, ln) not in dead and (f, v, k) not in sanitized}
    has_auth = {f for f, _, ln in facts.auth_check if (f, ln) not in dead}
    return taint, sanitized, has_auth

def _propagate_fixpoint(facts: DatalogFactBase) -> tuple[set[tuple[str, str, str]], set[tuple[str, str, str]], set[str]]:
    dead = set(facts.dead_guard)
    taint, sanitized, has_auth = _init_fixpoint(facts, dead)
    aliases, param_map = _build_alias_pairs(facts), {(f, idx): v for f, idx, v in facts.param_var}
    for _ in range(10):
        new_san = _step_sanitized(facts, sanitized)
        sanitized |= new_san
        new_taint = _step_taint_relations(facts, taint, sanitized, aliases, param_map) - taint
        taint |= new_taint
        new_auth = _step_auth(facts, has_auth, dead)
        has_auth |= new_auth
        if not (new_san or new_taint or new_auth):
            break
    return taint, sanitized, has_auth


def _taint_from_calls(
    facts: DatalogFactBase, taint: set[tuple[str, str, str]], sanitized: set[tuple[str, str, str]],
    param_map: dict[tuple[str, int], str],
) -> set[tuple[str, str, str]]:
    added: set[tuple[str, str, str]] = set()
    for caller, callee_name, idx, avar, _ in facts.call_edge:
        kinds = [k for k in _ALL_KINDS if (caller, avar, k) in taint]
        if not kinds:
            continue
        for callee in _resolve_callees(callee_name, facts):
            pvar = param_map.get((callee, idx))
            if pvar:
                added.update((callee, pvar, k) for k in kinds if (callee, pvar, k) not in sanitized)
    return added


def _taint_from_returns(
    facts: DatalogFactBase, taint: set[tuple[str, str, str]], sanitized: set[tuple[str, str, str]],
) -> set[tuple[str, str, str]]:
    ret_taint = {(f, k) for f, v, _ in facts.return_var for k in _ALL_KINDS if (f, v, k) in taint}
    return {
        (caller, dst, k)
        for caller, callee_name, dst, _ in facts.call_result
        for callee in _resolve_callees(callee_name, facts)
        for k in _ALL_KINDS
        if (callee, k) in ret_taint and (caller, dst, k) not in sanitized
    }


def _step_taint_relations(
    facts: DatalogFactBase, taint: set[tuple[str, str, str]], sanitized: set[tuple[str, str, str]],
    aliases: set[tuple[str, str, str]], param_map: dict[tuple[str, int], str],
) -> set[tuple[str, str, str]]:
    via_alias = {(f, dst, k) for f, dst, src in aliases for k in _ALL_KINDS if (f, src, k) in taint and (f, dst, k) not in sanitized}
    return via_alias | _taint_from_calls(facts, taint, sanitized, param_map) | _taint_from_returns(facts, taint, sanitized)

def _mk_finding(rule: str, cwe: str, loc: tuple[str, int], msg: str, rem: str, engine: str = "datalog_ir") -> dict[str, Any]:
    return {"severity": "high", "category": "security", "rule_id": rule, "cwe": cwe, "file": loc[0], "line": loc[1], "message": msg, "remediation": rem, "engine": engine}

def _collect_taint_findings(facts: DatalogFactBase, taint: set[tuple[str, str, str]], sanitized: set[tuple[str, str, str]], dead: set[tuple[str, int]]) -> list[dict[str, Any]]:
    findings, seen = [], set()
    for fn_id, var, kind, cwe, line in facts.sink_call:
        if (fn_id, line) in dead or (fn_id, var, kind) not in taint or (fn_id, var, kind) in sanitized: continue
        rel = facts.func_meta.get(fn_id, (fn_id.split("::")[0], line, ""))[0]
        if (rel, line, cwe) in seen: continue
        seen.add((rel, line, cwe)); meta = _SINK_META[kind]
        findings.append(_mk_finding(f"repo-guard/datalog/{kind}", cwe, (rel, line), f"Datalog IR: {meta[1]} via `{var}` in `{fn_id.split('::')[-1]}`.", meta[2]))
    return findings

def _collect_auth_findings(facts: DatalogFactBase, has_auth: set[str], dead: set[tuple[str, int]]) -> list[dict[str, Any]]:
    route_fns, findings, seen = {fn_id for fn_id, _, _, _, is_r in facts.func_def if is_r == 1}, [], set()
    for fn_id, target, line in facts.state_mutation:
        if fn_id not in route_fns or fn_id in has_auth or (fn_id, line) in dead: continue
        rel = facts.func_meta.get(fn_id, (fn_id.split("::")[0], line, ""))[0]
        if (rel, line) in seen: continue
        seen.add((rel, line))
        findings.append(_mk_finding("repo-guard/datalog/missing-auth-mutation", "CWE-862", (rel, line), f"Datalog IR: Route `{fn_id.split('::')[-1]}` mutates state via `{target}` without an auth check.", "Enforce an authorization/session guard before mutating persistent state."))
    return findings

def _solve_python_fixpoint(facts: DatalogFactBase) -> list[dict[str, Any]]:
    taint, sanitized, has_auth = _propagate_fixpoint(facts); dead = set(facts.dead_guard)
    return _collect_taint_findings(facts, taint, sanitized, dead) + _collect_auth_findings(facts, has_auth, dead)

def _run_souffle_binary(souffle_bin: str, facts: DatalogFactBase) -> list[dict[str, Any]] | None:
    with tempfile.TemporaryDirectory(prefix="rg-souffle-") as tmp:
        fdir, odir = Path(tmp) / "facts", Path(tmp) / "out"; odir.mkdir()
        exp = export_souffle_program(facts, fdir)
        proc = subprocess.run([souffle_bin, "-F", str(fdir), "-D", str(odir), exp["program_path"]], capture_output=True, text=True, timeout=30, check=False)
        return _parse_souffle_outputs(odir, facts) if proc.returncode == 0 else None

def _parse_souffle_outputs(odir: Path, facts: DatalogFactBase) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if (vt := odir / "vuln_taint.csv").is_file():
        for ln in vt.read_text(encoding="utf-8").splitlines():
            p = ln.split("\t")
            if len(p) >= 5:
                rel, meta = facts.func_meta.get(p[0], (p[0].split("::")[0], int(p[4]), ""))[0], _SINK_META.get(p[2], (p[3], "Tainted sink", "Sanitize untrusted input."))
                findings.append(_mk_finding(f"repo-guard/datalog/{p[2]}", p[3], (rel, int(p[4])), f"Souffle IR: {meta[1]} via `{p[1]}` in `{p[0].split('::')[-1]}`.", meta[2], "souffle"))
    if (ma := odir / "route_missing_auth.csv").is_file():
        for ln in ma.read_text(encoding="utf-8").splitlines():
            p = ln.split("\t")
            if len(p) >= 3:
                rel = facts.func_meta.get(p[0], (p[0].split("::")[0], int(p[2]), ""))[0]
                findings.append(_mk_finding("repo-guard/datalog/missing-auth-mutation", "CWE-862", (rel, int(p[2])), f"Souffle IR: Route `{p[0].split('::')[-1]}` mutates state via `{p[1]}` without auth.", "Enforce an authorization/session guard before mutating persistent state.", "souffle"))
    return findings

def analyze_datalog_ir(root: Path | str, *, use_souffle: str = "auto") -> dict[str, Any]:
    """Run zero-compile Datalog IR analysis using native `souffle` when present or Python fixpoint."""
    facts = extract_datalog_facts(root)
    souffle_bin = shutil.which("souffle") if use_souffle != "python" else None
    findings = _run_souffle_binary(souffle_bin, facts) if souffle_bin else None
    solver = "souffle" if findings is not None else "python_fixpoint"
    if findings is None: findings = _solve_python_fixpoint(facts)
    return {
        "solver": solver, "souffle_available": bool(shutil.which("souffle")), "rule_count": RULE_COUNT,
        "functions_indexed": len(facts.func_def), "facts_extracted": len(facts.assign_flow) + len(facts.taint_source) + len(facts.sink_call) + len(facts.call_edge),
        "findings": findings,
    }
