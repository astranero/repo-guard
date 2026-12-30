#!/usr/bin/env python3
"""
boundary_scanners — Language-specific import, env-var, and response-field scanners for `service_boundaries`.

Supports Python (AST), JS/TS (regex + Tree-sitter destructuring), and Go/Rust/Java/C#
(regex) with generic-field receiver qualification to suppress R4 false positives.
"""
from __future__ import annotations

import ast
import posixpath
import re
from pathlib import Path, PurePosixPath
from typing import Any

import ts_engine

PY_EXTS = frozenset({".py"})
JS_EXTS = frozenset({".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"})
SOURCE_EXTS = frozenset({".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".rs", ".java", ".cs"})
GENERIC_FIELD_NAMES = frozenset({"id", "name", "status", "type", "data", "value", "error", "message", "code"})

_API_RECEIVER_RE = re.compile(
    r"(?:resp|res\b|reply|body|payload|json|dto|client|api|sdk|svc|service|http|fetch|result|record|entity|account|acct|user|order|profile|props)",
    re.I,
)
_JS_COMMENT_OR_STR_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/')
_JS_FROM_SPEC = r"(?:\*(?:\s+as\s+\w+)?|\{[^{};]*\}|\w+(?:\s*,\s*(?:\*\s+as\s+\w+|\{[^{};]*\}))?)"
_JS_IMPORT_PATS = (
    re.compile(rf"""\b(?:import|export)\s+(?:type\s+)?{_JS_FROM_SPEC}\s+from\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\bimport\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\b(?:require|import)\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
)
_JS_ENV_PATS = (
    re.compile(r"""\b(?:process|Bun|import\.meta)\.env\??\.([A-Z][A-Z0-9_]*)\b"""),
    re.compile(r"""\b(?:process|Bun|import\.meta)\.env(?:\?\.)?\s*\[\s*['"]([A-Z][A-Z0-9_]*)['"]\s*\]"""),
    re.compile(r"""\bDeno\.env\.get\s*\(\s*['"]([A-Z][A-Z0-9_]*)['"]\s*\)"""),
)
_JS_ENV_DESTRUCT_RE = re.compile(r"""\{([^{};]*)\}\s*(?::[^=;]+)?=\s*(?:process|Bun|import\.meta)\.env\b""")
_JS_DESTRUCT_KEY_RE = re.compile(r"""^\s*([A-Z][A-Z0-9_]*)(?:\s*(?:[:=]|$))""")
_POLYGLOT_ENV_RE = re.compile(
    r"""(?:os\.(?:Getenv|LookupEnv)|(?:std::)?env::var|System\.getenv|Environment\.GetEnvironmentVariable)\s*\(\s*["']([A-Z][A-Z0-9_]*)["']\s*\)"""
)
_POLYGLOT_IMP_RE = re.compile(
    r"""(?:^\s*(?:import|using)\s+["']?([A-Za-z0-9_./-]+)["']?|\buse\s+(?:crate::)?([A-Za-z0-9_:]+))""", re.M,
)


def strip_js_comments(text: str) -> str:
    """Strip C-style `//` and `/* ... */` comments while preserving string literals and line numbers."""
    return _JS_COMMENT_OR_STR_RE.sub(lambda m: m.group(0) if m.group(0)[0] in ('"', "'", "`") else ("\n" * m.group(0).count("\n")), text)


def line_at(text: str, pos: int) -> int:
    """Return 1-based line number for character offset `pos` in `text`."""
    return text.count("\n", 0, pos) + 1


def _py_import_base(rel_posix: str, node: ast.ImportFrom) -> str | None:
    mod_parts = node.module.split(".") if node.module else []
    if node.level <= 0:
        return "/".join(mod_parts)
    cur = PurePosixPath(rel_posix).parent
    for _ in range(node.level - 1):
        if cur == cur.parent:
            return None
        cur = cur.parent
    return "/".join([p for p in cur.parts if p not in (".", "")] + mod_parts)


def _resolve_py_import_from(rel_posix: str, node: ast.ImportFrom) -> list[tuple[int, str, str]]:
    base = _py_import_base(rel_posix, node)
    if base is None:
        return []
    mod = node.module or ""
    out: list[tuple[int, str, str]] = []
    for a in node.names:
        if a.name == "*" and base:
            out.append((node.lineno, base, mod or base))
        elif a.name != "*":
            out.append((node.lineno, f"{base}/{a.name}" if base else a.name, f"{'.' * node.level}{mod}.{a.name}".lstrip(".")))
    return out


def _py_const_str(node: ast.AST | None) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _py_kw_str(node: ast.Call, name: str) -> str:
    return next((_py_const_str(kw.value) for kw in node.keywords if kw.arg == name), "")


def _is_environ_ref(val: ast.AST) -> bool:
    return (isinstance(val, ast.Name) and val.id == "environ") or (isinstance(val, ast.Attribute) and val.attr == "environ")


def _py_env_from_call(node: ast.Call) -> str:
    arg0 = _py_const_str(node.args[0]) if node.args else _py_kw_str(node, "key")
    fn = node.func
    if not arg0:
        return ""
    if (isinstance(fn, ast.Name) and fn.id == "getenv") or (isinstance(fn, ast.Attribute) and fn.attr == "getenv"):
        return arg0
    return arg0 if (isinstance(fn, ast.Attribute) and fn.attr in ("get", "pop", "setdefault") and _is_environ_ref(fn.value)) else ""


def _resolve_rel_import_module(mod: str, node: ast.Call) -> str:
    pkg = _py_const_str(node.args[1]) if len(node.args) > 1 else _py_kw_str(node, "package")
    if not pkg:
        return ""
    dots, parts = len(mod) - len(mod.lstrip(".")), pkg.split(".")
    base = parts[: max(0, len(parts) - (dots - 1))]
    return ".".join([*base, mod.lstrip(".")]) if base else ""


def _py_call_import(node: ast.Call) -> str:
    fn = node.func
    fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
    is_imp_mod = fn_name == "import_module"
    if not (is_imp_mod or (isinstance(fn, ast.Name) and fn_name == "__import__")):
        return ""
    mod = _py_const_str(node.args[0]) if node.args else _py_kw_str(node, "name")
    return _resolve_rel_import_module(mod, node) if (is_imp_mod and mod.startswith(".")) else mod


def _scan_py_node(rel_posix: str, node: ast.AST, imports: list[tuple[int, str, str]], envs: list[tuple[int, str]]) -> None:
    if isinstance(node, ast.Import):
        imports.extend((node.lineno, a.name.replace(".", "/"), a.name) for a in node.names)
    elif isinstance(node, ast.ImportFrom):
        imports.extend(_resolve_py_import_from(rel_posix, node))
    elif isinstance(node, ast.Call):
        if env := _py_env_from_call(node):
            envs.append((node.lineno, env))
        if mod := _py_call_import(node):
            imports.append((node.lineno, mod.replace(".", "/"), mod))
    elif isinstance(node, ast.Subscript) and _is_environ_ref(node.value) and (env := _py_const_str(node.slice)):
        envs.append((node.lineno, env))


def scan_python_file(rel_posix: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    """Extract `(imports, env_reads)` from a Python module via AST."""
    try:
        tree = ast.parse(text, filename=rel_posix)
    except SyntaxError:
        return [], []
    imports: list[tuple[int, str, str]] = []
    envs: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        _scan_py_node(rel_posix, node, imports, envs)
    return imports, envs


def _resolve_js_spec(rel_posix: str, spec: str) -> str:
    cleaned = spec.strip()
    if cleaned.startswith("."):
        return posixpath.normpath(posixpath.join(posixpath.dirname(rel_posix), cleaned))
    for prefix in ("@/", "~/"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
    return posixpath.normpath(cleaned).lstrip("/")


def scan_js_file(rel_posix: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    """Extract `(imports, env_reads)` from a JS/TS source file."""
    cleaned = strip_js_comments(text)
    imports: list[tuple[int, str, str]] = []
    seen_imp: set[tuple[int, str]] = set()
    for pat in _JS_IMPORT_PATS:
        for m in pat.finditer(cleaned):
            ln, spec = line_at(cleaned, m.start()), m.group(1)
            if (ln, spec) not in seen_imp:
                seen_imp.add((ln, spec))
                imports.append((ln, _resolve_js_spec(rel_posix, spec), spec))
    envs = [(line_at(cleaned, m.start()), m.group(1)) for pat in _JS_ENV_PATS for m in pat.finditer(cleaned)]
    for m in _JS_ENV_DESTRUCT_RE.finditer(cleaned):
        ln = line_at(cleaned, m.start())
        for part in m.group(1).split(","):
            if km := _JS_DESTRUCT_KEY_RE.match(part):
                envs.append((ln, km.group(1)))
    return imports, envs


def scan_polyglot_file(rel_posix: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    """Extract `(imports, env_reads)` from Go, Rust, Java, and C# source files."""
    _ = rel_posix
    cleaned = strip_js_comments(text)
    imports: list[tuple[int, str, str]] = []
    for m in _POLYGLOT_IMP_RE.finditer(cleaned):
        raw = m.group(1) or m.group(2) or ""
        norm = raw.replace("::", "/").replace(".", "/").strip("/")
        if norm:
            imports.append((line_at(cleaned, m.start()), norm, raw))
    envs = [(line_at(cleaned, m.start()), m.group(1)) for m in _POLYGLOT_ENV_RE.finditer(cleaned)]
    return imports, envs


def is_qualified_receiver(expr_text: str) -> bool:
    """Return True if `expr_text` looks like an API/response/client/entity receiver context."""
    return bool(expr_text and _API_RECEIVER_RE.search(expr_text))


def _py_recv_allowed(field: str, recv_node: ast.AST) -> bool:
    if field not in GENERIC_FIELD_NAMES:
        return True
    try:
        return is_qualified_receiver(ast.unparse(recv_node))
    except Exception:
        return False


def _py_call_field_access(node: ast.Call, targets: set[str]) -> tuple[int, str] | None:
    fn = node.func
    if isinstance(fn, ast.Attribute) and fn.attr in ("get", "pop") and node.args and (k := _py_const_str(node.args[0])) in targets:
        return (node.lineno, k) if _py_recv_allowed(k, fn.value) else None
    if isinstance(fn, ast.Name) and fn.id == "getattr" and len(node.args) >= 2 and (k := _py_const_str(node.args[1])) in targets:
        return (node.lineno, k) if _py_recv_allowed(k, node.args[0]) else None
    return None


def _py_field_access_line(node: ast.AST, targets: set[str]) -> tuple[int, str] | None:
    if isinstance(node, ast.Attribute) and node.attr in targets and _py_recv_allowed(node.attr, node.value):
        return node.lineno, node.attr
    if isinstance(node, ast.Subscript) and (key := _py_const_str(node.slice)) in targets and _py_recv_allowed(key, node.value):
        return node.lineno, key
    return _py_call_field_access(node, targets) if isinstance(node, ast.Call) else None


def _js_destruct_allowed(node: Any, name: str, raw: bytes) -> bool:
    if name not in GENERIC_FIELD_NAMES:
        return True
    cur = node.parent
    while cur is not None and cur.type not in ("variable_declarator", "required_parameter", "optional_parameter", "assignment_expression"):
        cur = cur.parent
    return cur is not None and is_qualified_receiver(ts_engine.decode_node(cur, raw))


def _js_destruct_field_hits(rel_posix: str, text: str, targets: set[str]) -> set[tuple[int, str]]:
    tree, raw = ts_engine.parse_bytes(text, ts_engine.language_for_ext(PurePosixPath(rel_posix).suffix.lower()) or "typescript")
    if tree is None:
        return set()
    hits, stack = set(), [tree.root_node]
    while stack:
        n = stack.pop()
        if n.type == "ERROR":
            continue
        key = n if n.type == "shorthand_property_identifier_pattern" else (n.child_by_field_name("key") if n.type == "pair_pattern" else None)
        if key is not None and (name := ts_engine.decode_node(key, raw).strip("'\"")) in targets and _js_destruct_allowed(n, name, raw):
            hits.add((key.start_point[0] + 1, name))
        stack.extend(n.children)
    return hits


def find_field_accesses(rel_posix: str, text: str, targets: set[str]) -> list[tuple[int, str]]:
    """Find consumer accesses to removed OpenAPI response properties in `targets`."""
    if not targets:
        return []
    ext = PurePosixPath(rel_posix).suffix.lower()
    if ext in PY_EXTS:
        try:
            tree = ast.parse(text, filename=rel_posix)
        except SyntaxError:
            return []
        return sorted({hit for node in ast.walk(tree) if (hit := _py_field_access_line(node, targets))})
    cleaned, hits = strip_js_comments(text), set()
    alt, na, rcv = "|".join(re.escape(t) for t in sorted(targets, key=len, reverse=True)), r"(?![A-Za-z0-9_$])", r"([A-Za-z_$][\w$]*(?:\([^)]*\))?)"
    for pat in (re.compile(rf"{rcv}(?:\?\.|\.)({alt}){na}"), re.compile(rf"{rcv}\[\s*['\"]({alt})['\"]\s*\]"), re.compile(rf"{rcv}\.get\s*\(\s*['\"]({alt})['\"]")):
        for m in pat.finditer(cleaned):
            if m.group(2) not in GENERIC_FIELD_NAMES or is_qualified_receiver(m.group(1)):
                hits.add((line_at(cleaned, m.start()), m.group(2)))
    if ext in JS_EXTS:
        hits.update(_js_destruct_field_hits(rel_posix, text, targets))
    return sorted(hits)


def scanner_for_path(rel_posix: str) -> Any:
    """Return the `(imports, envs)` scanner callable for `rel_posix`'s file extension."""
    ext = PurePosixPath(rel_posix).suffix.lower()
    return scan_python_file if ext in PY_EXTS else (scan_js_file if ext in JS_EXTS else scan_polyglot_file)


def resolve_component_dir(root: Path, cat_file: str, name: str, ann: dict[str, Any], values_fn: Any) -> str:
    """Resolve a component's source directory, supporting root-level and non-`services/` layouts."""
    if cat_dir := posixpath.dirname(cat_file):
        return cat_dir
    for raw_src in values_fn(ann, "agent-os.dev/source-dir"):
        clean = posixpath.normpath(raw_src.replace("\\", "/")).lstrip("/")
        if clean and not clean.startswith("..") and (root / clean).is_dir():
            return clean
    if name:
        for cand in (f"services/{name}", f"apps/{name}", f"packages/{name}", f"pkg/{name}", f"cmd/{name}", name):
            if (root / cand).is_dir():
                return cand
    return "."
