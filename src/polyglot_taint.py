#!/usr/bin/env python3
"""polyglot_taint — File-incremental Stack-Graph & bounded fixed-point cross-file taint engine."""
from __future__ import annotations

import ast, hashlib, json, re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import gitignore_filter, ts_engine

ALL_TAINT_KINDS: frozenset[str] = frozenset({"sqli", "cmdi", "xss", "ssrf", "path", "eval", "unsafe"})
SOURCE_MARKER = -1

_EXCL = {".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache"}
_SCAN_EXTS, _TS_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs"}, (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
_SINK_META: dict[str, tuple[str, str, str, str]] = {
    "sqli": ("CWE-89", "A05:2025 Injection", "SQL injection", "Use parameterized queries or bound parameters instead of interpolating untrusted input."),
    "cmdi": ("CWE-78", "A05:2025 Injection", "OS command injection", "Pass fixed argument arrays without a shell and validate untrusted inputs."),
    "xss": ("CWE-79", "A05:2025 Injection", "HTML/template injection (XSS)", "Use auto-escaping templates (`html/template`) or context-appropriate HTML escaping."),
    "ssrf": ("CWE-918", "A01:2025 Broken Access Control", "Server-Side Request Forgery (SSRF)", "Validate outbound URL schemes and hosts against an explicit allowlist."),
    "path": ("CWE-22", "A01:2025 Broken Access Control", "Path traversal", "Canonicalize paths against a fixed root and verify containment."),
    "eval": ("CWE-95", "A05:2025 Injection", "Dynamic code evaluation", "Never pass untrusted data to dynamic code evaluators."),
    "unsafe": ("CWE-242", "A05:2025 Injection", "Untrusted data crossing unsafe/FFI boundary", "Validate invariants and bounds before entering `unsafe` blocks."),
}
_SAN_STRIPS: dict[str, frozenset[str]] = {
    "shlex.quote": frozenset({"cmdi"}), "html.escape": frozenset({"xss"}), "markupsafe.escape": frozenset({"xss"}), "bleach.clean": frozenset({"xss"}), "escape": frozenset({"xss"}),
    "DOMPurify.sanitize": frozenset({"xss"}), "escapeHtml": frozenset({"xss"}), "html.EscapeString": frozenset({"xss"}), "html_escape::encode_text": frozenset({"xss"}),
    "urllib.parse.quote": frozenset({"xss", "ssrf"}), "urllib.parse.quote_plus": frozenset({"xss", "ssrf"}), "encodeURIComponent": frozenset({"xss", "ssrf"}), "url.QueryEscape": frozenset({"xss", "ssrf"}),
    "os.path.basename": frozenset({"path"}), "basename": frozenset({"path"}), "path.basename": frozenset({"path"}), "filepath.Base": frozenset({"path"}),
    **{k: ALL_TAINT_KINDS for k in ("int", "float", "bool", "len", "abs", "round", "UUID", "Number", "parseInt", "parseFloat", "strconv.Atoi", "strconv.ParseInt", "strconv.ParseFloat")},
}
_PY_SRCS = frozenset({"request.args", "request.form", "request.json", "request.data", "request.values", "request.headers", "request.cookies", "request.get_json", "request.query_params", "request.path_params", "request.GET", "request.POST", "request.body", "request.FILES", "request.META", "request.COOKIES", "sys.argv", "input"})
_PY_ROUTES, _PY_FAPI_IN = frozenset({"route", "api_route", "get", "post", "put", "delete", "patch", "api_view"}), frozenset({"Query", "Path", "Body", "Header", "Cookie", "Form"})
_PY_SAFE_P, _PY_SAFE_ORM = frozenset({"self", "cls", "request", "req", "response", "res", "db", "session", "conn", "cursor", "background_tasks", "current_user", "user"}), frozenset({"filter", "exclude", "get", "create", "update", "annotate", "values", "select", "where", "bindparams", "Q"})
_PY_SQL_M, _PY_XSS_M, _PY_SUBPROC = frozenset({"execute", "executemany", "executescript", "raw", "RawSQL", "text"}), frozenset({"mark_safe", "Markup", "render_template_string", "HTMLResponse", "HttpResponse"}), frozenset({"subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output", "subprocess.check_call"})
_PY_SINK_MAP = {"os.system": "cmdi", "os.popen": "cmdi", "eval": "eval", "exec": "eval", **{k: "ssrf" for k in ("requests.get", "requests.post", "requests.put", "requests.delete", "requests.request", "httpx.get", "httpx.post", "urllib.request.urlopen", "urlopen")}, **{k: "path" for k in ("open", "Path", "pathlib.Path", "os.remove", "os.unlink", "shutil.rmtree")}}
_JS_AUTH, _JS_ZOD, _JS_VALID = frozenset({"getServerSession", "auth", "currentUser", "verifySession", "requireAuth", "getSession", "requireSession", "checkAuth"}), frozenset({"parse", "safeParse", "parseAsync", "safeParseAsync"}), frozenset({"parse", "safeParse", "parseAsync", "safeParseAsync", "validate"})
_JS_MUTATE = frozenset({"create", "update", "delete", "upsert", "insert", "query", "execute", "executeRaw", "queryRaw", "executeRawUnsafe", "queryRawUnsafe", "writeFile", "writeFileSync", "unlink", "unlinkSync"})
_JS_SINK_MAP = {"exec": "cmdi", "execSync": "cmdi", "spawnSync": "cmdi", "child_process.exec": "cmdi", "child_process.execSync": "cmdi", "fetch": "ssrf", "fs.readFile": "path", "fs.readFileSync": "path", "fs.writeFile": "path", "fs.unlink": "path", "eval": "eval"}
_GO_SINK_MAP = {"exec.Command": "cmdi", "exec.CommandContext": "cmdi", "filepath.Join": "path", "os.ReadFile": "path", "os.Open": "path", "http.Get": "ssrf", "http.Post": "ssrf", "http.NewRequest": "ssrf"}
_TS_SRCS = {**dict.fromkeys(("typescript", "javascript"), ("req.json", "req.query", "req.body", "req.params", "req.headers", "request.json", "request.nextUrl.searchParams", "searchParams", "formData.get", "process.argv")), "go": ("URL.Query", "FormValue", "PostFormValue", "PathValue", "Header.Get", ".Query(", ".DefaultQuery(", ".Param(", ".Params(", ".QueryParam(", ".PostForm(", ".GetHeader(", ".ShouldBindJSON(", ".BindJSON(")}
_RUST_EXT, _RUST_ROUTES, _DYN_CALLS = ("Query", "Path", "Json", "Form", "HttpRequest"), frozenset({"get", "post", "put", "delete", "patch"}), frozenset({"getattr", "setattr", "__import__", "importlib.import_module", "pickle.loads", "pickle.load", "Reflect.apply", "eval", "Function"})
_KNOWN_STD = frozenset({"print", "str", "list", "dict", "set", "tuple", "range", "enumerate", "zip", "len", "isinstance", "type", "repr", "format", "sorted", "min", "max", "sum", "any", "all", "next", "iter", "super", "join", "strip", "split", "replace", "lower", "upper", "append", "extend", "items", "keys", "values", "get", "pop", "clone", "as_str", "as_ptr", "to_string", "into", "unwrap", "expect", "output", "status", "spawn", "bind"}) | _JS_AUTH | _JS_MUTATE | _PY_SAFE_ORM
_KNOWN_ROOTS = frozenset({"fmt", "strings", "strconv", "http", "json", "os", "time", "log", "context", "console", "Math", "Object", "Array", "JSON", "Promise", "Response", "NextResponse", "std", "sqlx"})
_STR_TS, _CHAIN_LEAVES = frozenset({"string", "string_literal", "interpreted_string_literal", "raw_string_literal"}), frozenset({"identifier", "property_identifier", "field_identifier", "type_identifier", "shorthand_property_identifier_pattern", "this", "self", "scoped_identifier"})
_CONST_TS, _ASSIGN_TS = _STR_TS | frozenset({"number", "int_literal", "float_literal", "true", "false"}), frozenset({"variable_declarator", "let_declaration", "short_var_declaration", "assignment_statement", "assignment_expression"})
_SKIP_TS, _SERVER_SEGS, _ENTRY_SKIP = frozenset({"function_declaration", "function_item", "method_declaration", "arrow_function", "function_expression"}), frozenset({"server", "dal", "secrets", "prisma"}), frozenset({"req", "request", "res", "response", "w", "r", "c", "db"})

@dataclass
class FunctionTaintSummary:
    """Bottom-up intraprocedural taint summary for a single function or method."""
    symbol_id: str; file: str; line: int; lang: str; params: tuple[str, ...]
    param_to_return: dict[int, set[str]] = field(default_factory=dict); param_to_attr: dict[int, list[str]] = field(default_factory=dict)
    param_to_sink: list[tuple[int, str, int, str]] = field(default_factory=list); source_to_return: list[tuple[str, int]] = field(default_factory=list)
    sanitizers: dict[str, set[str]] = field(default_factory=dict); calls: list[tuple[str, list[set[int]], int]] = field(default_factory=list)
    unresolved_calls: list[tuple[str, int]] = field(default_factory=list); meta: dict[str, Any] = field(default_factory=dict, repr=False)

@dataclass
class FileStackGraph:
    """Per-file content-hashable stack-graph unit for incremental cross-file analysis."""
    file: str; exports: dict[str, str]; imports: dict[str, tuple[str, str]]; summaries: list[FunctionTaintSummary]
    boundary_warnings: list[dict[str, Any]]; content_hash: str = ""; lang: str = ""; meta: dict[str, Any] = field(default_factory=dict, repr=False)

def _mk_meta(cls: str = "", exp: bool = False, asyn: bool = False, entry: bool = False) -> dict[str, Any]: return {"ck": [], "cs": [], "assigns": {}, "orig": {}, "dsinks": [], "asinks": [], "deps": {}, "vcls": {}, "cls": cls, "exp": exp, "asyn": asyn, "entry": entry, "auth": False, "val": False, "mut": False}
def _mk_st(s: FunctionTaintSummary, imps: dict[str, tuple[str, str]], rimps: list[str] | None = None) -> dict[str, Any]: return {"s": s, "k": {}, "p": {}, "src": {}, "cln": set(), "imps": imps, "rimps": rimps or [], "cmdv": set(), "vc": {}}
def _mk_graph(hdr: tuple[str, str, str], exps: dict[str, str], imps: dict[str, tuple[str, str]], sums: list[FunctionTaintSummary], meta: dict[str, Any] | None = None) -> FileStackGraph:
    rel, lang, src = hdr; warns = [{"file": rel, "line": ln, "kind": "dynamic_dispatch", "symbol": c, "detail": f"Dynamic {lang} call `{c}`."} for s in sums for c, ln in s.unresolved_calls]
    return FileStackGraph(rel, exps, imps, sums, warns, hashlib.sha256(src.encode()).hexdigest()[:16], lang, meta or {"bases": {}, "dirs": (), "direct": []})
def _sec_finding(rule: str, cwe: str, owasp: str, msg: str, trace: list[dict[str, Any]], rem: str) -> dict[str, Any]: return {"severity": "high", "category": "security", "rule_id": rule, "cwe": cwe, "owasp": owasp, "file": trace[0]["file"], "line": trace[0]["line"], "confidence": 0.90, "message": msg, "remediation": rem, "taint_trace": trace}

# ── Manifest Loaders & Path Resolvers ─────────────────────────────────────────
def _load_ts_cfg(root: Path, cfg: dict[str, Any]) -> None:
    if (fp := next((root / n for n in ("tsconfig.json", "jsconfig.json") if (root / n).is_file()), None)) is None: return
    txt = re.sub(r",\s*([}\]])", r"\1", re.sub(r"(?<!:)//[^\n]*", "", re.sub(r"/\*[\s\S]*?\*/", "", fp.read_text(encoding="utf-8", errors="replace"))))
    try: comp = json.loads(txt).get("compilerOptions", {})
    except ValueError: return
    cfg["ts_base"], cfg["ts_paths"] = str(comp.get("baseUrl", ".")).strip("./") or ".", {k: list(v) for k, v in comp.get("paths", {}).items() if isinstance(v, list)}
def _load_go_mods(root: Path, cfg: dict[str, Any]) -> None:
    for gm in (p for p in root.rglob("go.mod") if not (set(p.relative_to(root).parts) & _EXCL)):
        if mp := next((ln.strip().split()[1] for ln in gm.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip().startswith("module ")), ""): cfg["go_mods"][mp] = "" if (rd := gm.parent.relative_to(root).as_posix()) == "." else rd
def _load_repo_cfg(root: Path, files: list[Path]) -> dict[str, Any]:
    cfg: dict[str, Any] = {"root": root, "known": {f.relative_to(root).as_posix() for f in files}, "ts_base": ".", "ts_paths": {}, "go_mods": {}, "rs_crates": {}}
    _load_ts_cfg(root, cfg); _load_go_mods(root, cfg)
    for cm in (p for p in root.rglob("Cargo.toml") if not (set(p.relative_to(root).parts) & _EXCL)):
        rd = cm.parent.relative_to(root).as_posix(); cfg["rs_crates"]["" if rd == "." else rd] = "src" if rd == "." else f"{rd}/src"
    return cfg
def _probe_ts(cand: str, known: set[str]) -> str: n = Path(cand).as_posix().lstrip("./"); return next((p for p in (n, *(f"{n}{e}" for e in _TS_EXTS), *(f"{n}/index{e}" for e in _TS_EXTS[:4])) if p in known), "")
def _match_ts_pat(spec: str, pat: str, targets: list[str], bpre: str, known: set[str]) -> str:
    if "*" not in pat: return next((h for t in targets if (h := _probe_ts(bpre + t, known))), "") if spec == pat else ""
    pre, suf = pat.split("*", 1)
    if not (spec.startswith(pre) and spec.endswith(suf)): return ""
    mid = spec[len(pre) : len(spec) - len(suf) if suf else None]; return next((h for t in targets if (h := _probe_ts(bpre + t.replace("*", mid), known))), "")
def _resolve_ts(spec: str, cur: str, cfg: dict[str, Any]) -> str:
    bpre = "" if cfg["ts_base"] == "." else f"{cfg['ts_base']}/"
    if hit := next((h for p, ts in cfg["ts_paths"].items() if (h := _match_ts_pat(spec, p, ts, bpre, cfg["known"]))), ""): return hit
    if not spec.startswith("."): return _probe_ts(bpre + spec, cfg["known"]) if bpre else ""
    parts: list[str] = []
    for seg in (Path(cur).parent / spec).as_posix().split("/"): parts = parts[:-1] if seg == ".." else (parts + [seg] if seg and seg != "." else parts)
    return _probe_ts("/".join(parts), cfg["known"])
def _resolve_py(mod: str, lvl: int, cur: str, known: set[str]) -> str:
    cp = list(Path(cur).parent.parts); rp = (cp[: max(0, len(cp) - (lvl - 1))] if lvl > 0 else []) + [p for p in mod.split(".") if p]; return next((c for c in (f"{'/'.join(rp)}.py", f"{'/'.join(rp)}/__init__.py") if c in known), "") if rp else ""
def _rust_base(head: str, cur: str, cfg: dict[str, Any]) -> tuple[list[str], int]: cd, par, sr = Path(cur).parent.as_posix(), Path(cur).parent.parent.as_posix(), next((v for k, v in cfg["rs_crates"].items() if cur.startswith(k)), "src"); return {"crate": ([sr] if sr else [], 1), "super": ([] if par == "." else [par], 1), "self": ([] if cd == "." else [cd], 1)}.get(head, ([] if cd == "." else [cd], 0))
def _resolve_rust(mpath: str, cur: str, cfg: dict[str, Any]) -> str:
    if not (segs := [s for s in mpath.split("::") if s]): return ""
    base, skip = _rust_base(segs[0], cur, cfg); rest = segs[skip:]; return next((c for cut in range(len(rest), 0, -1) for c in (f"{'/'.join(base + rest[:cut])}.rs", f"{'/'.join(base + rest[:cut])}/mod.rs") if c in cfg["known"]), "")
def _san_imp(imp: tuple[str, str]) -> frozenset[str]: return hit if (hit := _SAN_STRIPS.get(f"{imp[0]}.{imp[1]}")) is not None else ((frozenset({"cmdi"}) if "shlex" in imp[0] else (frozenset({"xss", "ssrf"}) if "urllib" in imp[0] else frozenset())) if imp[1] == "quote" else frozenset())
_NON_SAN_PARSE_RECVS = frozenset({"json", "date", "url", "qs", "querystring", "cookie", "yaml", "toml", "ini", "csv", "path", "semver", "xml", "html", "domparser"})
def _is_js_schema_validator(cn: str, sh: str) -> bool:
    if sh not in _JS_ZOD:
        return False
    recv = cn.rsplit(".", 1)[0].split(".")[-1].lower() if "." in cn else ""
    if not recv or recv in _NON_SAN_PARSE_RECVS:
        return False
    return sh in ("safeParse", "safeParseAsync") or recv.endswith(("schema", "validator")) or recv == "z"
def _san_strips(cn: str, lang: str, imps: dict[str, tuple[str, str]]) -> frozenset[str]:
    if cn in _SAN_STRIPS: return _SAN_STRIPS[cn]
    sh = cn.split(".")[-1].split("::")[-1]
    if lang in ("typescript", "javascript") and _is_js_schema_validator(cn, sh): return ALL_TAINT_KINDS
    return _san_imp(imps[cn]) if cn in imps else (_SAN_STRIPS[sh] if lang == "python" and sh in ("escape", "basename") else frozenset())

# ── Shared Taint State Helpers ────────────────────────────────────────────────
def _lookup_parent(parts: list[str], st: dict[str, Any]) -> tuple[str | None, set[int], set[str]]:
    for cut in range(len(parts) - 1, 0, -1):
        pre = ".".join(parts[:cut])
        if pre in st["cln"]: return None, set(), set()
        if pre in st["k"] or pre in st["p"]: return st["src"].get(pre), set(st["p"].get(pre, ())), set(st["k"].get(pre, ()))
    return None, set(), set()
def _lookup_path(path: str, st: dict[str, Any], sp: frozenset[str] = frozenset()) -> tuple[str | None, set[int], set[str]]:
    if not path or path in st["cln"]: return None, set(), set()
    if path in st["k"] or path in st["p"]: return st["src"].get(path), set(st["p"].get(path, ())), set(st["k"].get(path, ()))
    if sp and any(path == p or path.startswith(p + ".") for p in sp): return path, {SOURCE_MARKER}, set(ALL_TAINT_KINDS)
    parts = path.split("."); return _lookup_parent(parts, st) if len(parts) > 1 and parts[0] not in ("self", "cls", "this") else (None, set(), set())
def _bind_path(path: str, res: tuple[str | None, set[int], set[str]], st: dict[str, Any]) -> None:
    if not path: return
    if not res[2]:
        for b in ("k", "p", "src"): st[b].pop(path, None)
        st["cln"].add(path); return
    st["cln"].discard(path); st["k"][path], st["p"][path] = set(res[2]), set(res[1])
    if res[0]: st["src"][path] = res[0]
    if "." in path:
        for p in (x for x in res[1] if x >= 0 and path not in st["s"].param_to_attr.get(x, ())): st["s"].param_to_attr.setdefault(p, []).append(path)
def _apply_san(cn: str, res: tuple[str | None, set[int], set[str]], strips: frozenset[str], st: dict[str, Any]) -> tuple[str | None, set[int], set[str]]: st["s"].sanitizers[cn], rem = set(strips), res[2] - strips; return (res[0] if rem else None), (res[1] if rem else set()), rem
def _rec_sink(res: tuple[str | None, set[int], set[str]], sk: str, loc: tuple[int, str], st: dict[str, Any]) -> None:
    if sk not in res[2]: return
    if res[0]: st["s"].meta["dsinks"].append((res[0], sk, loc[0], loc[1], set(res[2])))
    st["s"].param_to_sink.extend((p, sk, loc[0], loc[1]) for p in res[1] if p >= 0)
def _rec_ret(res: tuple[str | None, set[int], set[str]], ln: int, st: dict[str, Any]) -> None:
    if res[0]: st["s"].source_to_return.append((res[0], ln))
    for p in (x for x in res[1] if x >= 0 and res[2]): st["s"].param_to_return.setdefault(p, set()).update(res[2])
def _add_call(cn: str, evals: list[tuple[str | None, set[int], set[str]]], ln: int, st: dict[str, Any], avar: str = "") -> int:
    s, ci = st["s"], len(st["s"].calls); s.calls.append((cn, [e[1] for e in evals], ln)); s.meta["ck"].append([e[2] for e in evals]); s.meta["cs"].append({i: e[0] for i, e in enumerate(evals) if e[0]})
    if avar: s.meta["assigns"][ci], st["vc"][avar] = avar, (cn, ln)
    return ci

# ── Python AST Analyzer ───────────────────────────────────────────────────────
def _py_chain(n: ast.AST | None) -> str: return n.id if isinstance(n, ast.Name) else (f"{b}.{n.attr}" if isinstance(n, ast.Attribute) and (b := _py_chain(n.value)) else (n.attr if isinstance(n, ast.Attribute) else ""))
def _py_eval_call(n: ast.Call, st: dict[str, Any]) -> tuple[bool, tuple[str | None, set[int], set[str]]]:
    cn = _py_chain(n.func)
    if strips := _san_strips(cn, "python", st["imps"]): return True, _apply_san(cn, _py_eval(n.args[0], st) if n.args else (None, set(), set()), strips, st)
    return (True, (cn, {SOURCE_MARKER}, set(ALL_TAINT_KINDS))) if any(cn == s or cn.startswith(s + ".") for s in _PY_SRCS) else (False, (None, set(), set()))
def _py_eval(n: ast.AST | None, st: dict[str, Any]) -> tuple[str | None, set[int], set[str]]:
    if n is None or isinstance(n, ast.Constant): return None, set(), set()
    if isinstance(n, (ast.Name, ast.Attribute)): return _lookup_path(_py_chain(n), st, _PY_SRCS)
    if isinstance(n, ast.Call):
        ok, hit = _py_eval_call(n, st)
        if ok: return hit
    src, pdeps, kinds = None, set(), set()
    for ch in ast.iter_child_nodes(n): cs, cp, ck = _py_eval(ch, st); src, pdeps, kinds = (src or cs), (pdeps | cp), (kinds | ck)
    return src, pdeps, kinds
def _py_dyn_sql(arg: ast.AST) -> bool:
    if isinstance(arg, ast.Constant): return False
    return (bool(arg.args) and not isinstance(arg.args[0], ast.Constant)) if isinstance(arg, ast.Call) and _py_chain(arg.func).split(".")[-1] == "text" else isinstance(arg, (ast.JoinedStr, ast.BinOp, ast.Call, ast.Name, ast.Subscript, ast.Attribute))
def _py_sink_extra(cn: str, sh: str, call: ast.Call) -> tuple[str | None, list[ast.AST]]:
    if cn in _PY_SUBPROC and any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in call.keywords): return "cmdi", call.args[:1]
    if sh in _PY_XSS_M or (sh == "format_html" and call.args and not isinstance(call.args[0], ast.Constant)): return "xss", call.args[:1]
    return (_PY_SINK_MAP[cn], call.args[:1]) if cn in _PY_SINK_MAP else (None, [])
def _py_sink(call: ast.Call) -> tuple[str | None, list[ast.AST]]:
    cn = _py_chain(call.func); sh = cn.split(".")[-1]
    if sh in _PY_SAFE_ORM: return None, []
    if sh in _PY_SQL_M: return ("sqli", [call.args[0]]) if (call.args and _py_dyn_sql(call.args[0])) else (None, [])
    return ("sqli", list(call.args) + [k.value for k in call.keywords]) if sh == "extra" else _py_sink_extra(cn, sh, call)
def _py_rec_sink(sargs: list[ast.AST], sk: str, loc: tuple[int, str], st: dict[str, Any]) -> None:
    for sa in sargs:
        _rec_sink(_py_eval(sa, st), sk, loc, st)
        st["s"].meta["asinks"].extend((ap, sk, loc[0], loc[1]) for x in ast.walk(sa) if isinstance(x, ast.Attribute) and (ap := _py_chain(x)).startswith("self.") and ap not in st["cln"] and ap not in st["k"])
def _py_rec_call(call: ast.Call, st: dict[str, Any], avar: str = "") -> None:
    cn, ln = _py_chain(call.func), getattr(call, "lineno", 1)
    if cn in _DYN_CALLS: st["s"].unresolved_calls.append((cn, ln))
    sk, sargs = _py_sink(call)
    if sk: _py_rec_sink(sargs, sk, (ln, cn), st); return
    if not cn or _san_strips(cn, "python", st["imps"]) or cn.split(".")[-1] in _PY_SAFE_ORM: return
    if avar and cn[:1].isupper(): st["s"].meta["vcls"][avar] = cn.split(".")[-1]
    ci = _add_call(cn, [_py_eval(a, st) for a in call.args], ln, st, avar)
    for i, a in enumerate(call.args):
        if isinstance(a, ast.Name) and a.id in st["vc"]: st["s"].meta["orig"][(ci, i)] = st["vc"][a.id]
def _py_walk_assign(stmt: ast.Assign | ast.AnnAssign, st: dict[str, Any]) -> None:
    tgts = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]; res, top_a = _py_eval(stmt.value, st), (_py_chain(tgts[0]) if tgts else "")
    for n in (x for x in ast.walk(stmt.value) if isinstance(x, ast.Call)): _py_rec_call(n, st, top_a if n is stmt.value else "")
    for t in tgts: _bind_path(_py_chain(t), res, st)
def _py_walk_ret(stmt: ast.Return | ast.Expr, st: dict[str, Any]) -> None:
    if (val := stmt.value.value if isinstance(stmt.value, ast.Yield) else stmt.value) is None: return
    for n in (x for x in ast.walk(val) if isinstance(x, ast.Call)): _py_rec_call(n, st)
    if isinstance(stmt, ast.Return) or isinstance(stmt.value, ast.Yield): _rec_ret(_py_eval(val, st), getattr(stmt, "lineno", 1), st)
def _py_merge_bind(target: ast.AST, res: tuple[str | None, set[int], set[str]], st: dict[str, Any]) -> None:
    path = _py_chain(target)
    if not path or not res[2]: return
    prev = _lookup_path(path, st)
    _bind_path(path, (prev[0] or res[0], prev[1] | res[1], prev[2] | res[2]), st)
def _py_bind_compound(stmt: ast.AST, st: dict[str, Any]) -> None:
    if isinstance(stmt, (ast.For, ast.AsyncFor)):
        _bind_path(_py_chain(stmt.target), _py_eval(stmt.iter, st), st)
    elif isinstance(stmt, (ast.With, ast.AsyncWith)):
        for item in stmt.items:
            if item.optional_vars is not None: _bind_path(_py_chain(item.optional_vars), _py_eval(item.context_expr, st), st)
def _py_walk(stmt: ast.AST, st: dict[str, Any]) -> None:
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): return
    if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None: _py_walk_assign(stmt, st); return
    if isinstance(stmt, ast.AugAssign):
        for n in (x for x in ast.walk(stmt.value) if isinstance(x, ast.Call)): _py_rec_call(n, st)
        _py_merge_bind(stmt.target, _py_eval(stmt.value, st), st); return
    if isinstance(stmt, (ast.Return, ast.Expr)): _py_walk_ret(stmt, st); return
    _py_bind_compound(stmt, st)
    for ch in (n for n in ast.iter_child_nodes(stmt) if isinstance(n, ast.stmt)): _py_walk(ch, st)
def _py_dep(dflt: ast.AST | None, ann: ast.AST | None) -> tuple[str, bool]:
    cands = ([dflt] if dflt else []) + (list(ast.walk(ann.slice)) if isinstance(ann, ast.Subscript) and _py_chain(ann.value).split(".")[-1] == "Annotated" else [])
    for c in (n for n in cands if isinstance(n, ast.Call)):
        sh = _py_chain(c.func).split(".")[-1]
        if sh == "Depends" and c.args: return _py_chain(c.args[0]), False
        if sh in _PY_FAPI_IN: return "", True
    return "", False
def _py_sum_fn(fn: ast.FunctionDef | ast.AsyncFunctionDef, rel: str, cls: str, imps: dict[str, tuple[str, str]]) -> FunctionTaintSummary:
    is_rt = any(_py_chain(d.func if isinstance(d, ast.Call) else d).split(".")[-1].lower() in _PY_ROUTES for d in fn.decorator_list)
    s = FunctionTaintSummary(f"{rel}::{f'{cls}.{fn.name}' if cls else fn.name}", rel, fn.lineno, "python", tuple(a.arg for a in fn.args.args), meta=_mk_meta(cls, not fn.name.startswith("_"), isinstance(fn, ast.AsyncFunctionDef), is_rt))
    st, dflts = _mk_st(s, imps), [None] * (len(fn.args.args) - len(fn.args.defaults)) + list(fn.args.defaults)
    for idx, (an, df) in enumerate(zip(fn.args.args, dflts)):
        if an.arg in ("self", "cls"): continue
        dep, f_in = _py_dep(df, an.annotation); st["p"][an.arg], st["k"][an.arg] = {idx}, set(ALL_TAINT_KINDS)
        if dep: s.meta["deps"][idx] = dep
        elif f_in or (is_rt and an.arg not in _PY_SAFE_P): st["src"][an.arg] = f"route param '{an.arg}'"; st["p"][an.arg].add(SOURCE_MARKER)
    for b in fn.body: _py_walk(b, st)
    return s
def _py_imps(tree: ast.Module, rel: str, known: set[str]) -> dict[str, tuple[str, str]]:
    imps: dict[str, tuple[str, str]] = {}
    for n in tree.body:
        if isinstance(n, ast.Import):
            for a in n.names: imps[a.asname or a.name.split(".")[0]] = (_resolve_py(a.name, 0, rel, known) or a.name, "")
        elif isinstance(n, ast.ImportFrom):
            r = _resolve_py(n.module or "", n.level, rel, known) or (n.module or "")
            for a in n.names: imps[a.asname or a.name] = (r, a.name)
    return imps
def _analyze_py(source: str, rel: str, cfg: dict[str, Any]) -> FileStackGraph | None:
    try: tree = ast.parse(source)
    except SyntaxError: return None
    imps, exps, bases, sums = _py_imps(tree, rel, cfg["known"]), {}, {}, []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)): s = _py_sum_fn(n, rel, "", imps); sums.append(s); exps[n.name] = s.symbol_id
        elif isinstance(n, ast.ClassDef):
            bases[n.name], exps[n.name] = [_py_chain(b).split(".")[-1] for b in n.bases if _py_chain(b)], f"{rel}::{n.name}"
            for m in (x for x in n.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))): s = _py_sum_fn(m, rel, n.name, imps); sums.append(s); exps[f"{n.name}.{m.name}"] = s.symbol_id
    return _mk_graph((rel, "python", source), exps, imps, sums, {"bases": bases, "dirs": (), "direct": []})

# ── Tree-sitter AST Analyzers (TS/JS + Next.js, Go, Rust — ZERO regex!) ───────
def _tt(n: Any, raw: bytes) -> str: return raw[n.start_byte : n.end_byte].decode("utf-8", "replace")
def _nodes(root: Any, types: set[str]) -> list[Any]:
    out, stk = [], [root]
    while stk:
        c = stk.pop(); stk.extend(c.named_children)
        if c.type in types: out.append(c)
    return out
def _tchain(n: Any, raw: bytes) -> str:
    if n.type in _CHAIN_LEAVES: return _tt(n, raw)
    if n.type in ("member_expression", "selector_expression", "field_expression") and len(n.named_children) >= 2:
        l, r = _tchain(n.named_children[0], raw), _tt(n.named_children[1], raw); return f"{l}.{r}" if l else r
    return ""
def _targs(call: Any) -> list[Any]:
    an = call.child_by_field_name("arguments") or next((c for c in call.named_children if c.type in ("arguments", "argument_list")), None)
    return list(an.named_children) if an is not None else []
def _ts_eval_san(n: Any, raw: bytes, st: dict[str, Any], lang: str) -> tuple[bool, tuple[str | None, set[int], set[str]]]:
    fn = n.child_by_field_name("function") or (n.named_children[0] if n.named_children else None); cn = _tchain(fn, raw) if fn else ""
    if strips := _san_strips(cn, lang, st["imps"]):
        args = _targs(n); return True, _apply_san(cn, _ts_eval(args[0], raw, st, lang) if args else (None, set(), set()), strips, st)
    if any(tok in f"{cn}(" for tok in _TS_SRCS.get(lang, ())): return True, (cn[:48], {SOURCE_MARKER}, set(ALL_TAINT_KINDS))
    return False, (None, set(), set())
def _ts_eval(n: Any, raw: bytes, st: dict[str, Any], lang: str) -> tuple[str | None, set[int], set[str]]:
    if n is None or n.type in _CONST_TS: return None, set(), set()
    if ch := _tchain(n, raw):
        if (hit := _lookup_path(ch, st))[2]: return hit
        if any(tok in ch for tok in _TS_SRCS.get(lang, ())): return ch[:48], {SOURCE_MARKER}, set(ALL_TAINT_KINDS)
    if n.type == "call_expression":
        ok, hit = _ts_eval_san(n, raw, st, lang)
        if ok: return hit
    src, pdeps, kinds = None, set(), set()
    for c in n.named_children: cs, cp, ck = _ts_eval(c, raw, st, lang); src, pdeps, kinds = (src or cs), (pdeps | cp), (kinds | ck)
    return src, pdeps, kinds
def _ts_sink_js(call: Any, cn: str, sh: str, _raw: bytes, _st: dict[str, Any]) -> tuple[str | None, list[Any]]:
    args = _targs(call)
    return ("sqli", args[:1]) if sh in ("query", "execute", "$queryRawUnsafe", "$executeRawUnsafe", "raw") and args and args[0].type not in _STR_TS else ((_JS_SINK_MAP.get(cn) or ("ssrf" if cn.startswith("axios.") else _JS_SINK_MAP.get(sh))), args[:1])
def _ts_sink_go(call: Any, cn: str, sh: str, _raw: bytes, st: dict[str, Any]) -> tuple[str | None, list[Any]]:
    args = _targs(call)
    if sh in ("Query", "QueryRow", "Exec", "QueryContext", "ExecContext") and args:
        sa = args[1] if sh.endswith("Context") and len(args) > 1 else args[0]; return ("sqli", [sa]) if sa.type not in _STR_TS else (None, [])
    return ("xss", args) if sh in ("Execute", "Parse") and "text/template" in st["rimps"] and "html/template" not in st["rimps"] else (_GO_SINK_MAP.get(cn), (args[:2] if cn.startswith("http.") else args))
def _ts_sink_rs(call: Any, cn: str, sh: str, raw: bytes, st: dict[str, Any]) -> tuple[str | None, list[Any]]:
    args = _targs(call)
    if ("Command::new" in _tt(call, raw) or cn.split(".")[0] in st["cmdv"]) and sh in ("new", "arg", "args"): return "cmdi", args
    return ("sqli", args[:1]) if sh in ("query", "execute") and args and args[0].type not in _STR_TS else (("path", args[:1]) if any(k in cn for k in ("fs::read", "fs::write", "fs::remove", "File::open")) else (None, []))
_TS_SINK_FN = {"typescript": _ts_sink_js, "javascript": _ts_sink_js, "go": _ts_sink_go, "rust": _ts_sink_rs}
def _ts_js_flags(cn: str, sh: str, ln: int, st: dict[str, Any]) -> None:
    m = st["s"].meta; m["auth"], m["val"], m["mut"] = m["auth"] or sh in _JS_AUTH, m["val"] or sh in _JS_VALID, m["mut"] or sh in _JS_MUTATE
    if cn in _DYN_CALLS: st["s"].unresolved_calls.append((cn, ln))
def _ts_rec_call(call: Any, raw: bytes, st: dict[str, Any], lang: str, avar: str = "") -> None:
    fn = call.child_by_field_name("function") or (call.named_children[0] if call.named_children else None); cn = _tchain(fn, raw) if fn else ""
    sh, ln = cn.split(".")[-1].split("::")[-1], call.start_point[0] + 1
    if lang in ("typescript", "javascript"): _ts_js_flags(cn, sh, ln, st)
    sk, sargs = _TS_SINK_FN[lang](call, cn, sh, raw, st)
    if sk:
        for sa in sargs: _rec_sink(_ts_eval(sa, raw, st, lang), sk, (ln, cn or sk), st)
        return
    if cn and not _san_strips(cn, lang, st["imps"]): _add_call(cn, [_ts_eval(a, raw, st, lang) for a in _targs(call)], ln, st, avar)
def _ts_bind(lhs: Any, rhs: Any, raw: bytes, st: dict[str, Any], lang: str) -> None:
    res = _ts_eval(rhs, raw, st, lang)
    if lang in ("typescript", "javascript") and _tchain(lhs, raw).endswith(".innerHTML"): _rec_sink(res, "xss", (lhs.start_point[0] + 1, "innerHTML"), st)
    tgts = [_tchain(lhs, raw)] if lhs.type in ("identifier", "member_expression", "selector_expression", "field_expression") else [_tt(c, raw) for c in lhs.named_children if c.type in ("identifier", "shorthand_property_identifier_pattern")]
    for t in tgts:
        _bind_path(t, res, st)
        if lang == "rust" and "Command::new" in _tt(rhs, raw): st["cmdv"].add(t)
    for c in _nodes(rhs, {"call_expression"}): _ts_rec_call(c, raw, st, lang, tgts[0] if c is rhs and len(tgts) == 1 else "")
def _ts_try_assign(n: Any, raw: bytes, st: dict[str, Any], lang: str) -> bool:
    lh, rh = (n.child_by_field_name("name") or n.child_by_field_name("pattern") or n.child_by_field_name("left")), (n.child_by_field_name("value") or n.child_by_field_name("right"))
    if lh is None or rh is None: return False
    _ts_bind(lh, rh, raw, st, lang); return True
def _ts_walk(n: Any, raw: bytes, st: dict[str, Any], lang: str) -> None:
    if n.type in _SKIP_TS or (n.type in _ASSIGN_TS and _ts_try_assign(n, raw, st, lang)): return
    if n.type == "unsafe_block" and lang == "rust": _rec_sink(_ts_eval(n, raw, st, lang), "unsafe", (n.start_point[0] + 1, "unsafe_block"), st)
    elif n.type == "return_statement" and n.named_children: _rec_ret(_ts_eval(n.named_children[0], raw, st, lang), n.start_point[0] + 1, st)
    elif n.type == "call_expression": _ts_rec_call(n, raw, st, lang)
    for ch in n.named_children: _ts_walk(ch, raw, st, lang)
def _ts_rs_param(ch: Any, raw: bytes) -> tuple[str, bool]:
    pat, typ = ch.child_by_field_name("pattern"), ch.child_by_field_name("type")
    pn = _tt(pat.named_children[-1], raw) if pat and pat.type == "tuple_struct_pattern" and len(pat.named_children) >= 2 else (_tt(pat, raw) if pat else _tt(ch, raw).split(":")[0].strip())
    return pn, any(e in _tt(typ or ch, raw) for e in _RUST_EXT)
def _ts_params(fn: Any, raw: bytes, lang: str) -> tuple[list[str], set[int]]:
    if (cont := fn.child_by_field_name("parameters")) is None: return [], set()
    ps, si = [], set()
    for ch in (c for c in cont.named_children if c.type != "self_parameter"):
        if lang == "go": ps.extend(_tt(i, raw) for i in ch.named_children if i.type == "identifier")
        elif lang == "rust":
            pn, is_s = _ts_rs_param(ch, raw); ps.append(pn)
            if is_s: si.add(len(ps) - 1)
        else: ps.append(_tt(ch.child_by_field_name("pattern") or (ch.named_children[0] if ch.named_children else ch), raw).split(":")[0].strip())
    return ps, si
def _ts_sum_fn(fn: Any, name: str, raw: bytes, meta: tuple[str, str, dict[str, tuple[str, str]], list[str]], flg: tuple[bool, bool, bool]) -> FunctionTaintSummary:
    rel, lang, imps, rimps = meta; ps, si = _ts_params(fn, raw, lang)
    s = FunctionTaintSummary(f"{rel}::{name}", rel, fn.start_point[0] + 1, lang, tuple(ps), meta=_mk_meta("", *flg)); st = _mk_st(s, imps, rimps)
    for i, pn in enumerate(ps):
        if not pn: continue
        st["p"][pn], st["k"][pn] = {i}, set(ALL_TAINT_KINDS)
        if i in si or (flg[2] and pn not in _ENTRY_SKIP): st["src"][pn] = f"entry param '{pn}'"; st["p"][pn].add(SOURCE_MARKER)
    if (body := fn.child_by_field_name("body")) is not None:
        for ch in body.named_children: _ts_walk(ch, raw, st, lang)
    return s
def _ts_imp(n: Any, raw: bytes, res: str, imps: dict[str, tuple[str, str]]) -> None:
    for x in _nodes(n, {"import_specifier"}):
        if ids := [c for c in x.named_children if c.type == "identifier"]: imps[_tt(ids[-1], raw)] = (res, _tt(ids[0], raw))
    for x in (z for z in _nodes(n, {"namespace_import"}) if z.named_children): imps[_tt(x.named_children[0], raw)] = (res, "")
    for x in _nodes(n, {"import_clause"}):
        for c in (z for z in x.named_children if z.type == "identifier"): imps[_tt(c, raw)] = (res, "default")
def _ts_reexp(n: Any, raw: bytes, res: str, exps: dict[str, str]) -> None:
    if not (specs := _nodes(n, {"export_specifier"})): exps[f"*:{res}"] = f"reexport_star:{res}"
    for x in specs:
        if ids := [c for c in x.named_children if c.type == "identifier"]: exps[_tt(ids[-1], raw)] = f"reexport:{res}:{_tt(ids[0], raw)}"
def _nextjs_client(root: Any, raw: bytes, rel: str, rspecs: list[str]) -> list[dict[str, Any]]:
    out, seen = [], set()
    for m in _nodes(root, {"member_expression"}):
        ch = _tchain(m, raw)
        if ch.startswith("process.env.") and (k := ch[12:]) and not k.startswith("NEXT_PUBLIC_") and k != "NODE_ENV" and (k, ln := m.start_point[0] + 1) not in seen:
            seen.add((k, ln)); out.append(_sec_finding("repo-guard/taint/nextjs-client-secret-leak", "CWE-200", "A01:2025 Broken Access Control", f"Next.js `'use client'` bundle accesses server secret `process.env.{k}`.", [{"file": rel, "line": ln, "symbol": ch, "role": "boundary"}], "Move secret reads to a server-only module or prefix public config with `NEXT_PUBLIC_`."))
    return out + [_sec_finding("repo-guard/taint/nextjs-client-server-import", "CWE-200", "A01:2025 Broken Access Control", f"Next.js `'use client'` bundle imports server/DAL module `{sp}`.", [{"file": rel, "line": 1, "symbol": sp, "role": "boundary"}], "Keep server/DAL imports inside Server Components or `'use server'` actions.") for sp in rspecs if set(sp.lower().split("/")) & _SERVER_SEGS]
def _ts_top_fns(n: Any, raw: bytes) -> tuple[bool, list[tuple[str, Any]]]:
    exp, inn = n.type == "export_statement", (n.named_children[0] if n.type == "export_statement" and n.named_children else n)
    if inn.type == "function_declaration" and (nm := inn.child_by_field_name("name")): return exp, [(_tt(nm, raw), inn)]
    return (exp, [(_tt(lh, raw), rh) for d in _nodes(inn, {"variable_declarator"}) if (lh := d.child_by_field_name("name")) and (rh := d.child_by_field_name("value")) and rh.type in ("arrow_function", "function_expression")]) if inn.type == "lexical_declaration" else (exp, [])
def _ts_scan_headers(root: Any, raw: bytes, rel: str, cfg: dict[str, Any]) -> tuple[dict[str, tuple[str, str]], dict[str, str], list[str], list[str]]:
    imps, exps, rspecs, dirs = {}, {}, [], []
    for n in root.named_children:
        if n.type == "expression_statement" and n.named_children and n.named_children[0].type == "string":
            if (dv := _tt(n.named_children[0], raw).strip().strip("\"'`")) in ("use server", "use client"): dirs.append(dv)
        elif (sn := n.child_by_field_name("source")) is not None:
            sp = _tt(sn, raw).strip().strip("\"'`"); res = _resolve_ts(sp, rel, cfg) or sp
            if n.type == "import_statement": _ts_imp(n, raw, res, imps); rspecs.append(sp)
            elif n.type == "export_statement": _ts_reexp(n, raw, res, exps)
    return imps, exps, rspecs, dirs
def _ts_collect_fns(root: Any, raw: bytes, meta: tuple[str, str, dict[str, tuple[str, str]], list[str]], dirs: list[str], exps: dict[str, str]) -> list[FunctionTaintSummary]:
    is_srv, is_rt, sums = "use server" in dirs, Path(meta[0]).stem == "route", []
    for n in root.named_children:
        exp, fns = _ts_top_fns(n, raw)
        for fn, fn_n in fns:
            asyn = any(c.type == "async" for c in fn_n.children); s = _ts_sum_fn(fn_n, fn, raw, meta, (exp, asyn, (is_srv and exp and asyn) or (is_rt and fn in ("GET", "POST", "PUT", "PATCH", "DELETE")))); sums.append(s)
            if exp: exps[fn] = s.symbol_id
    return sums
def _analyze_ts(source: str, rel: str, lang: str, cfg: dict[str, Any]) -> FileStackGraph | None:
    tree, raw = ts_engine._parse_bytes(source, "tsx" if rel.endswith(".tsx") else lang)
    if tree is None: return None
    imps, exps, rspecs, dirs = _ts_scan_headers(tree.root_node, raw, rel, cfg); sums = _ts_collect_fns(tree.root_node, raw, (rel, lang, imps, rspecs), dirs, exps)
    return _mk_graph((rel, lang, source), exps, imps, sums, {"bases": {}, "dirs": tuple(dirs), "direct": _nextjs_client(tree.root_node, raw, rel, rspecs) if "use client" in dirs else []})
def _analyze_go(source: str, rel: str, cfg: dict[str, Any]) -> FileStackGraph | None:
    tree, raw = ts_engine._parse_bytes(source, "go")
    if tree is None: return None
    imps, rimps, sums, exps = {}, [], [], {}
    for sp in _nodes(tree.root_node, {"import_spec"}):
        if (pn := sp.child_by_field_name("path")) is None: continue
        ip = _tt(pn, raw).strip().strip("\"'`"); rimps.append(ip); al = _tt(an, raw) if (an := sp.child_by_field_name("name")) else ip.split("/")[-1]
        imps[al] = (next((f"godir:{(md + '/' + ip[len(mp):].lstrip('/')).strip('/')}" for mp, md in cfg["go_mods"].items() if ip == mp or ip.startswith(mp + "/")), ip), "")
    for fn_n in _nodes(tree.root_node, {"function_declaration", "method_declaration"}):
        if (nn := fn_n.child_by_field_name("name")) is not None: fn = _tt(nn, raw); s = _ts_sum_fn(fn_n, fn, raw, (rel, "go", imps, rimps), (fn[:1].isupper(), False, False)); sums.append(s); exps[fn] = s.symbol_id
    return _mk_graph((rel, "go", source), exps, imps, sums)
def _rust_use_grp(txt: str, rel: str, cfg: dict[str, Any], imps: dict[str, tuple[str, str]]) -> None:
    bp, body = txt.split("{", 1)[0].rstrip(":"), txt.split("{", 1)[1].split("}", 1)[0]; tgt = _resolve_rust(bp, rel, cfg) or bp
    for tok in (p.strip() for p in body.split(",") if p.strip()): o, a = [x.strip() for x in tok.split(" as ", 1)] if " as " in tok else (tok, tok); imps[a] = (tgt, o)
def _rust_use(txt: str, rel: str, cfg: dict[str, Any], imps: dict[str, tuple[str, str]]) -> None:
    if "{" in txt and "}" in txt: _rust_use_grp(txt, rel, cfg, imps); return
    o, a = [x.strip() for x in txt.split(" as ", 1)] if " as " in txt else (txt, txt.split("::")[-1])
    imps[a] = (dm, "") if (dm := _resolve_rust(o, rel, cfg)) else (_resolve_rust(p := "::".join(o.split("::")[:-1]), rel, cfg) or p, o.split("::")[-1])
def _rust_imps(root: Any, raw: bytes, rel: str, cfg: dict[str, Any]) -> dict[str, tuple[str, str]]:
    imps: dict[str, tuple[str, str]] = {}
    for n in root.named_children:
        if n.type == "mod_item" and (nn := n.child_by_field_name("name")) and (t := _resolve_rust(_tt(nn, raw), rel, cfg)): imps[_tt(nn, raw)] = (t, "")
        elif n.type == "use_declaration" and n.named_children: _rust_use(_tt(n.named_children[0], raw), rel, cfg, imps)
    return imps
def _analyze_rust(source: str, rel: str, cfg: dict[str, Any]) -> FileStackGraph | None:
    tree, raw = ts_engine._parse_bytes(source, "rust")
    if tree is None: return None
    imps, sums, exps = _rust_imps(tree.root_node, raw, rel, cfg), [], {}
    for fn_n in _nodes(tree.root_node, {"function_item"}):
        if (nn := fn_n.child_by_field_name("name")) is None: continue
        fn, prev = _tt(nn, raw), fn_n.prev_named_sibling; rk = prev is not None and prev.type == "attribute_item" and any(_tt(prev, raw).startswith(f"#[{r}(") for r in _RUST_ROUTES)
        s = _ts_sum_fn(fn_n, fn, raw, (rel, "rust", imps, []), (True, False, rk)); sums.append(s); exps[fn] = s.symbol_id
    return _mk_graph((rel, "rust", source), exps, imps, sums)

def build_file_stack_graph(path: Path, root: Path, cfg: dict[str, Any] | None = None) -> FileStackGraph | None:
    """Build a single content-hashable `FileStackGraph` for file-incremental analysis caching."""
    rel = path.relative_to(root).as_posix()
    try: src = path.read_text(encoding="utf-8", errors="replace")
    except OSError: return None
    acfg, ext = cfg or {"root": root, "known": {rel}, "ts_base": ".", "ts_paths": {}, "go_mods": {}, "rs_crates": {}}, path.suffix.lower()
    if ext == ".py": return _analyze_py(src, rel, acfg)
    return _analyze_ts(src, rel, "typescript" if ext in (".ts", ".tsx") else "javascript", acfg) if ext in _TS_EXTS else (_analyze_go(src, rel, acfg) if ext == ".go" else (_analyze_rust(src, rel, acfg) if ext == ".rs" else None))

# ── Cross-File Resolution, Bounded Fixed-Point Solver & Entrypoint ────────────
def _barrel(tgt: str, sym: str, gs: dict[str, FileStackGraph], seen: set[tuple[str, str]], d: int = 0) -> str:
    if d > 5 or (tgt, sym) in seen or tgt not in gs: return ""
    seen.add((tgt, sym)); ex = gs[tgt].exports
    if hit := ex.get(sym): return _barrel(hit.split(":", 2)[1], hit.split(":", 2)[2], gs, seen, d + 1) if hit.startswith("reexport:") else hit
    return next((x for k, v in ex.items() if k.startswith("*:") and v.startswith("reexport_star:") and (x := _barrel(v.split(":", 1)[1], sym, gs, seen, d + 1))), "")
def _find_meth(cls: str, meth: str, ctx: dict[str, Any]) -> FunctionTaintSummary | None:
    meths = ctx.setdefault("meths", {(s.meta["cls"], s.symbol_id.rsplit(".", 1)[-1]): s for s in ctx["by"].values() if s.meta["cls"] and "." in s.symbol_id})
    if (hit := meths.get((cls, meth))) is not None: return hit
    bases = ctx.setdefault("bases", {k: v for g in ctx["gs"].values() for k, v in g.meta["bases"].items()})
    if cls not in bases: return None
    seen, q = {cls}, list(bases.get(cls, ()))
    while q:
        if not (c := q.pop(0)) or c in seen: continue
        seen.add(c)
        if (hit := meths.get((c, meth))) is not None: return hit
        q.extend(bases.get(c, ()))
    return None
def _resolve_go_dir(gdir: str, sym: str, ctx: dict[str, Any]) -> FunctionTaintSummary | None:
    return next((ctx["by"][gg.exports[sym]] for gf, gg in ctx["gs"].items() if gg.lang == "go" and Path(gf).parent.as_posix().lstrip(".") == gdir and sym in gg.exports and gg.exports[sym] in ctx["by"]), None)
def _resolve_qual(caller: FunctionTaintSummary, head: str, tail: str, ctx: dict[str, Any]) -> FunctionTaintSummary | None:
    if head in (g := ctx["gs"][caller.file]).imports:
        tf = g.imports[head][0]
        if tf.startswith("godir:"): return _resolve_go_dir(tf[6:], tail, ctx)
        if tf in ctx["gs"] and (sid := _barrel(tf, tail, ctx["gs"], set())) in ctx["by"]: return ctx["by"][sid]
    return _find_meth(caller.meta["vcls"][head], tail, ctx) if head in caller.meta["vcls"] else ctx["by"].get(f"{caller.file}::{head}.{tail}")
def _resolve_callee(caller: FunctionTaintSummary, ref: str, ctx: dict[str, Any]) -> FunctionTaintSummary | None:
    if "::" in ref or "." in ref: h, t = ref.split("::" if "::" in ref else ".", 1); return _resolve_qual(caller, h, t, ctx)
    g = ctx["gs"][caller.file]
    if ref in g.imports and (tf := g.imports[ref][0]) in ctx["gs"]:
        orig = g.imports[ref][1] or ref; return ctx["by"][sid] if (sid := _barrel(tf, orig, ctx["gs"], set())) in ctx["by"] else _find_meth(orig, "__init__", ctx)
    if (hit := ctx["by"].get(f"{caller.file}::{ref}") or _find_meth(ref, "__init__", ctx)) is not None: return hit
    return _resolve_go_dir(Path(caller.file).parent.as_posix().lstrip("."), ref, ctx) if g.lang == "go" else None
def _is_ext(ref: str, caller: FunctionTaintSummary, gs: dict[str, FileStackGraph]) -> bool:
    sh, hd = ref.split(".")[-1].split("::")[-1], ref.split(".")[0].split("::")[0]
    if sh in _KNOWN_STD or hd in _KNOWN_ROOTS or ("." in ref and hd in caller.params): return True
    imp = gs[caller.file].imports.get(hd); return bool(imp and imp[0] not in gs and not imp[0].startswith("godir:") and not any(s in imp[0] for s in ("/", ".")))
def _off(c: FunctionTaintSummary) -> int: return 1 if c.lang == "python" and c.params[:1] in (("self",), ("cls",)) else 0
def _step_deps(caller: FunctionTaintSummary, ctx: dict[str, Any]) -> bool:
    chg = False
    for pidx, dref in caller.meta["deps"].items():
        if (dep := _resolve_callee(caller, dref, ctx)) and dep.source_to_return and (caller.symbol_id, pidx) not in ctx["ps"]:
            lbl, ln = dep.source_to_return[0]; chg = True; ctx["ps"][(caller.symbol_id, pidx)] = [{"file": dep.file, "line": ln, "symbol": dep.symbol_id, "role": "source"}, {"file": caller.file, "line": caller.line, "symbol": f"{caller.symbol_id} (Depends)", "role": "depends"}]
            if pidx in caller.param_to_return and not caller.source_to_return: caller.source_to_return.append((lbl, ln))
    return chg
def _count_call(caller: FunctionTaintSummary, ref: str, ln: int, callee: FunctionTaintSummary | None, ctx: dict[str, Any]) -> None:
    if (ck := (caller.symbol_id, ln, ref)) in ctx["cnt"]: return
    ctx["cnt"].add(ck)
    if callee is not None: ctx["res"] += 1
    elif not _is_ext(ref, caller, ctx["gs"]):
        ctx["unres"] += 1
        if (ref, ln) not in caller.unresolved_calls: caller.unresolved_calls.append((ref, ln))
def _apply_orig(caller: FunctionTaintSummary, idx: int, ctx: dict[str, Any]) -> None:
    for ai, pset in enumerate(caller.calls[idx][1]):
        if (o := caller.meta["orig"].get((idx, ai))) and (oc := _resolve_callee(caller, o[0], ctx)):
            stripped = set().union(*oc.sanitizers.values()) if oc.sanitizers else set()
            if oc.source_to_return:
                pset.add(SOURCE_MARKER)
                caller.meta["cs"][idx].setdefault(ai, f"{oc.symbol_id} return")
                caller.meta["ck"][idx][ai].update(ALL_TAINT_KINDS - stripped)
            if oc.param_to_return:
                caller.meta["ck"][idx][ai] &= set().union(*oc.param_to_return.values())
            elif stripped and not oc.source_to_return:
                caller.meta["ck"][idx][ai] -= stripped
def _prop_sinks(caller: FunctionTaintSummary, idx: int, callee: FunctionTaintSummary, ctx: dict[str, Any]) -> bool:
    off, hop, chg = _off(callee), {"file": caller.file, "line": caller.calls[idx][2], "symbol": caller.symbol_id, "role": "propagator"}, False
    for ai, pset in enumerate(caller.calls[idx][1]):
        for sk, tr, det in (e for e in ctx["ch"].get((callee.symbol_id, ai + off), []) if e[0] in caller.meta["ck"][idx][ai] and len(e[1]) < ctx["mh"]):
            for cp in (p for p in pset if p >= 0):
                bkt = ctx["ch"].setdefault((caller.symbol_id, cp), [])
                if not any(e[0] == sk and e[1][-1] == tr[-1] for e in bkt): bkt.append((sk, [hop, *tr], det)); chg = True
    return chg
def _step_call(caller: FunctionTaintSummary, idx: int, ctx: dict[str, Any]) -> bool:
    ref, _, ln = caller.calls[idx]; _apply_orig(caller, idx, ctx); callee = _resolve_callee(caller, ref, ctx); _count_call(caller, ref, ln, callee, ctx)
    if callee is None: return False
    caller.meta["mut"], caller.meta["auth"] = caller.meta["mut"] or callee.meta["mut"], caller.meta["auth"] or callee.meta["auth"]; return _prop_sinks(caller, idx, callee, ctx)
def _tfind(sk: str, tr: list[dict[str, Any]], det: str, slbl: str) -> dict[str, Any]:
    cwe, owasp, title, fix = _SINK_META[sk]
    pre = "cross-file-" if len({h["file"] for h in tr}) >= 2 else ""
    chain = " -> ".join(f"{h['file']}:{h['line']} ({h['symbol']})" for h in tr)
    return _sec_finding(f"repo-guard/taint/{pre}{sk}", cwe, owasp, f"{title}: untrusted {slbl} reaches `{det}` ({chain})", tr, fix)
def _push_find(key: tuple[str, int, str], finding: dict[str, Any], seen: set[tuple[str, int, str]], out: list[dict[str, Any]]) -> None:
    if key not in seen: seen.add(key); out.append(finding)
def _record_inst_taint(caller: FunctionTaintSummary, idx: int, callee: FunctionTaintSummary, inst: dict[tuple[str, str], Any]) -> None:
    ref, pdeps, ln = caller.calls[idx]
    if not (vn := caller.meta["assigns"].get(idx, ref.split(".")[0] if "." in ref else "")): return
    off = _off(callee)
    for ai, pset in ((i, p) for i, p in enumerate(pdeps) if SOURCE_MARKER in p):
        for ap in callee.param_to_attr.get(ai + off, []): inst[(vn, ap)] = (caller.meta["cs"][idx].get(ai, "untrusted input"), set(caller.meta["ck"][idx][ai]), {"file": caller.file, "line": ln, "symbol": caller.symbol_id, "role": "source"}, {"file": callee.file, "line": callee.line, "symbol": f"{callee.symbol_id} ({ap})", "role": "attribute"})
def _emit_inst(caller: FunctionTaintSummary, ctx: dict[str, Any], seen: set[tuple[str, int, str]], out: list[dict[str, Any]]) -> None:
    inst: dict[tuple[str, str], Any] = {}
    for idx, (ref, _, _) in enumerate(caller.calls):
        if (c := _resolve_callee(caller, ref, ctx)) is None: continue
        _record_inst_taint(caller, idx, c, inst)
        if "." in ref:
            for ap, sk, sln, det in c.meta["asinks"]:
                if (h := inst.get((ref.split(".")[0], ap))) and sk in h[1]: _push_find((caller.file, sln, sk), _tfind(sk, [h[2], h[3], {"file": c.file, "line": sln, "symbol": c.symbol_id, "role": "sink"}], det, h[0]), seen, out)
def _emit_arg_hits(caller: FunctionTaintSummary, c: FunctionTaintSummary, idx: int, ctx: dict[str, Any], seen: set[tuple[str, int, str]], out: list[dict[str, Any]]) -> None:
    off, ln = _off(c), caller.calls[idx][2]
    for ai, _ in ((i, p) for i, p in enumerate(caller.calls[idx][1]) if SOURCE_MARKER in p):
        for sk, ct, det in (e for e in ctx["ch"].get((c.symbol_id, ai + off), []) if e[0] in caller.meta["ck"][idx][ai]): _push_find((caller.file, ct[-1]["line"], sk), _tfind(sk, [{"file": caller.file, "line": ln, "symbol": caller.symbol_id, "role": "source"}, *ct], det, caller.meta["cs"][idx].get(ai, "untrusted input")), seen, out)
def _emit_caller(caller: FunctionTaintSummary, ctx: dict[str, Any], seen: set[tuple[str, int, str]], out: list[dict[str, Any]]) -> None:
    for slbl, sk, ln, det, _ in caller.meta["dsinks"]: _push_find((caller.file, ln, sk), _tfind(sk, [{"file": caller.file, "line": ln, "symbol": caller.symbol_id, "role": "sink"}], det, slbl), seen, out)
    for p in (i for i in range(len(caller.params)) if (caller.symbol_id, i) in ctx["ps"]):
        dt = ctx["ps"][(caller.symbol_id, p)]
        for sk, ct, det in ctx["ch"].get((caller.symbol_id, p), []): _push_find((dt[0]["file"], ct[-1]["line"], sk), _tfind(sk, [*dt, *ct], det, "FastAPI Depends() value"), seen, out)
    for idx, (ref, _, _) in enumerate(caller.calls):
        if (c := _resolve_callee(caller, ref, ctx)) is not None: _emit_arg_hits(caller, c, idx, ctx, seen, out)
    _emit_inst(caller, ctx, seen, out)
def _nextjs_actions(gs: dict[str, FileStackGraph]) -> list[dict[str, Any]]:
    out = []
    for g in (x for x in gs.values() if "use server" in x.meta["dirs"]):
        for s in (f for f in g.summaries if f.meta["exp"] and f.meta["asyn"] and f.meta["mut"]):
            tr = [{"file": s.file, "line": s.line, "symbol": s.symbol_id, "role": "boundary"}]
            if not s.meta["auth"]: out.append(_sec_finding("repo-guard/taint/nextjs-unauth-server-action", "CWE-306", "A01:2025 Broken Access Control", f"Next.js `'use server'` action `{s.symbol_id}` mutates state without auth/session verification.", tr, "Verify session (`auth()`, `getServerSession()`, `requireAuth()`) and validate input with Zod."))
            elif s.params and not s.meta["val"]: out.append(_sec_finding("repo-guard/taint/nextjs-unvalidated-server-action", "CWE-20", "A05:2025 Injection", f"Next.js `'use server'` action `{s.symbol_id}` mutates state without schema validation (`zod`/`.parse`/`.safeParse`).", tr, "Validate Server Action arguments via Zod `.parse()` or `.safeParse()`."))
    return out
def _boundary(gs: dict[str, FileStackGraph], sums: list[FunctionTaintSummary], ctx: dict[str, Any]) -> dict[str, Any]:
    warns = [w for g in gs.values() for w in g.boundary_warnings]; sw = {(w["file"], w["line"], w["symbol"]) for w in warns}
    for s in sums:
        for cal, ln in ((c, l) for c, l in s.unresolved_calls if (s.file, l, c) not in sw): sw.add((s.file, ln, cal)); warns.append({"file": s.file, "line": ln, "kind": "unresolved_call", "symbol": cal, "detail": f"Unresolved call `{cal}` in `{s.symbol_id}`."})
    tot, bk = ctx["res"] + ctx["unres"], {}; pct = round((ctx["res"] / tot) * 100.0, 1) if tot else 100.0
    for w in warns: bk[w["kind"]] = bk.get(w["kind"], 0) + 1
    return {"resolved_calls_count": ctx["res"], "unresolved_calls_count": ctx["unres"], "total_calls_count": tot, "call_resolution_pct": pct, "total_warnings": len(warns), "by_kind": bk, "warnings": warns[:50]}
def _is_test(rel: str) -> bool: ps = Path(rel).parts; n = ps[-1].lower(); return bool(set(ps[:-1]) & {"tests", "__tests__"}) or n.startswith("test_") or n.endswith(("_test.go", "_test.py", ".test.ts", ".test.tsx", ".test.js", ".spec.ts", ".spec.tsx", ".spec.js"))
def _solve(sums: list[FunctionTaintSummary], ctx: dict[str, Any], max_iters: int) -> list[dict[str, Any]]:
    for s in sums:
        for pidx, sk, sln, det in s.param_to_sink: ctx["ch"].setdefault((s.symbol_id, pidx), []).append((sk, [{"file": s.file, "line": sln, "symbol": s.symbol_id, "role": "sink"}], det))
    for _ in range(max_iters):
        if not any([_step_deps(s, ctx) or any([_step_call(s, i, ctx) for i in range(len(s.calls))]) for s in sums]): break
    findings, seen = [f for g in ctx["gs"].values() for f in g.meta["direct"]] + _nextjs_actions(ctx["gs"]), set()
    for s in sums: _emit_caller(s, ctx, seen, findings)
    return findings

def _build_ctx(gs: dict[str, FileStackGraph], sums: list[FunctionTaintSummary], max_hops: int) -> dict[str, Any]:
    return {
        "gs": gs, "by": {s.symbol_id: s for s in sums}, "ch": {}, "ps": {}, "cnt": set(), "res": 0, "unres": 0, "mh": max_hops,
        "bases": {k: v for g in gs.values() for k, v in g.meta["bases"].items()},
        "meths": {(s.meta["cls"], s.symbol_id.rsplit(".", 1)[-1]): s for s in sums if s.meta["cls"] and "." in s.symbol_id},
    }

def analyze_polyglot_taint(root: Path | str, *, max_hops: int = 6, max_iters: int = 3) -> dict[str, Any]:
    """Run file-incremental Stack-Graph & bounded cross-file taint analysis across Python, TS/JS, Go, and Rust."""
    tp = Path(root).expanduser().resolve()
    files = [fp for fp in gitignore_filter.walk_files(tp, extensions=_SCAN_EXTS, exclude_dirs=_EXCL, respect_gitignore=True) if not _is_test(fp.relative_to(tp).as_posix())]
    cfg = _load_repo_cfg(tp, files); gs = {g.file: g for fp in files if (g := build_file_stack_graph(fp, tp, cfg)) is not None}; sums = [s for g in gs.values() for s in g.summaries]
    ctx = _build_ctx(gs, sums, max_hops)
    findings = _solve(sums, ctx, max_iters); bh = _boundary(gs, sums, ctx)
    return {"findings": findings, "files_scanned": len(gs), "functions_summarized": len(sums), "cross_file_count": sum(1 for f in findings if len({h["file"] for h in f.get("taint_trace", [])}) >= 2), "unresolved_calls_count": ctx["unres"], "call_resolution_pct": bh["call_resolution_pct"], "boundary_honesty": bh}
