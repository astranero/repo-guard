#!/usr/bin/env python3
"""
service_boundaries — Static service-boundary enforcement for Backstage-cataloged repos.

Enforces four architectural boundaries across Python (AST) and JS/TS source files:
  1. Cross-service internal imports (excluding declared `agent-os.dev/client` paths)
  2. Shared database ownership (duplicate `agent-os.dev/owns-data` or shared DB-URL env vars)
  3. Undeclared base-URL env var reads (referencing another service's `agent-os.dev/base-url-env`)
  4. Consumer usage of removed optional OpenAPI response fields (closes the `oasdiff` blind spot)
"""
from __future__ import annotations

import ast
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import contract_catalog as _cc
import contract_catalog_diff as _ccd
import contract_guard as _cg
import contract_perf as _cp
import gitignore_filter

_PY_EXTS = frozenset({".py"})
_SOURCE_EXTS = frozenset({".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"})
_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options"})
_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build",
    ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache", ".repo-guard",
}
_DB_ENV_RE = re.compile(
    r"^(?:[A-Z0-9_]+_)?(?:(?:DATABASE|DB)_(?:URL|URI|DSN|CONNECTION_STRING)|"
    r"(?:POSTGRES(?:QL)?|PG|MYSQL|MONGO(?:DB)?|REDIS)_(?:URL|URI|DSN)|SQLITE_(?:URL|PATH))$"
)
_JS_COMMENT_OR_STR_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/')
_JS_FROM_SPEC = r"(?:\*(?:\s+as\s+\w+)?|\{[^};]*\}|\w+(?:\s*,\s*(?:\*\s+as\s+\w+|\{[^};]*\}))?)"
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
_JS_ENV_DESTRUCT_RE = re.compile(r"""\{([^};]*)\}\s*(?::[^=;]+)?=\s*(?:process|Bun|import\.meta)\.env\b""")
_JS_DESTRUCT_KEY_RE = re.compile(r"""^\s*([A-Z][A-Z0-9_]*)(?:\s*(?:[:=]|$))""")
_JS_DECL_DESTRUCT_RE = re.compile(r"""(?:(?:const|let|var)\s+|\(\s*)\{([^{};]*)\}\s*(?::[^{}=;]+)?(?:=|\b(?:of|in)\b)""")
_JS_PARENS_HDR_RE = re.compile(r"""\(([^();]*)\)\s*(?::[^{};=]+)?(?:=>|\{)""")
_JS_BRACE_RE = re.compile(r"""\{([^{};]*)\}""")
_JS_IDENT_RE = re.compile(r"""[A-Za-z_$][A-Za-z0-9_$]*""")


@dataclass(frozen=True)
class _ServiceInfo:
    """Resolved service metadata for boundary scanning."""

    name: str
    dir_rel: str
    catalog_file: str
    annotations: dict[str, Any]
    provides_apis: tuple[str, ...]
    consumes_apis: tuple[str, ...]


def _as_dict(raw: Any) -> dict[str, Any]:
    return raw if isinstance(raw, dict) else {}


def _annotation_values(annotations: dict[str, Any], key: str) -> list[str]:
    raw = annotations.get(key)
    if isinstance(raw, list):
        return [str(v).strip() for v in raw if str(v or "").strip()]
    return [part.strip() for part in raw.split(",") if part.strip()] if isinstance(raw, str) else []


def _resolve_client_path(base_dir: str, raw: str) -> str:
    rel = raw.strip().replace("\\", "/")
    if not rel or not base_dir:
        return ""
    clean = posixpath.normpath(rel).lstrip("/")
    norm = posixpath.normpath(posixpath.join(base_dir, rel)) if rel.startswith(".") else (clean if clean.startswith(base_dir + "/") else posixpath.normpath(posixpath.join(base_dir, clean)))
    return norm if norm.startswith(base_dir + "/") else ""


def _service_from_component(root: Path, comp: dict[str, Any]) -> tuple[_ServiceInfo, list[str]]:
    cat_file, name = str(comp.get("catalog_file", "")), str(comp.get("name", ""))
    cat_dir = posixpath.dirname(cat_file) or (f"services/{name}" if name and (root / "services" / name).is_dir() else "")
    ann = _as_dict(comp.get("annotations"))
    clients = [p for raw_c in _annotation_values(ann, "agent-os.dev/client") if (p := _resolve_client_path(cat_dir, raw_c))]
    return _ServiceInfo(name, cat_dir, cat_file, ann, tuple(comp.get("provides_apis") or ()), tuple(comp.get("consumes_apis") or ())), clients


def _collect_services(root: Path, catalog: dict[str, Any]) -> tuple[list[_ServiceInfo], set[str]]:
    services, client_paths, entities = [], set(), _as_dict(catalog.get("entities"))
    for comp in entities.get("components") or ():
        info, clients = _service_from_component(root, comp)
        services.append(info)
        client_paths.update(clients)
    dirs_by_svc = {s.name: s.dir_rel for s in services if s.dir_rel}
    for api in entities.get("apis") or ():
        raw_clients = _annotation_values(_as_dict(api.get("annotations")), "agent-os.dev/client")
        for prov in api.get("providers") or ():
            if pdir := dirs_by_svc.get(str(prov), ""):
                client_paths.update(p for c in raw_clients if (p := _resolve_client_path(pdir, c)))
    return services, client_paths


def _strip_js_comments(text: str) -> str:
    return _JS_COMMENT_OR_STR_RE.sub(lambda m: m.group(0) if m.group(0)[0] in ('"', "'", "`") else ("\n" * m.group(0).count("\n")), text)


def _line_at(text: str, pos: int) -> int:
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


def _scan_python_file(rel_posix: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    try:
        tree = ast.parse(text, filename=rel_posix)
    except SyntaxError:
        return [], []
    imports, envs = [], []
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


def _scan_js_file(rel_posix: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    cleaned = _strip_js_comments(text)
    imports: list[tuple[int, str, str]] = []
    seen_imp: set[tuple[int, str]] = set()
    for pat in _JS_IMPORT_PATS:
        for m in pat.finditer(cleaned):
            ln, spec = _line_at(cleaned, m.start()), m.group(1)
            if (ln, spec) not in seen_imp:
                seen_imp.add((ln, spec))
                imports.append((ln, _resolve_js_spec(rel_posix, spec), spec))
    envs = [(_line_at(cleaned, m.start()), m.group(1)) for pat in _JS_ENV_PATS for m in pat.finditer(cleaned)]
    for m in _JS_ENV_DESTRUCT_RE.finditer(cleaned):
        ln = _line_at(cleaned, m.start())
        for part in m.group(1).split(","):
            if km := _JS_DESTRUCT_KEY_RE.match(part):
                envs.append((ln, km.group(1)))
    return imports, envs


def _strip_src_ext(path: str) -> str:
    return next((path[: -len(ext)] for ext in _SOURCE_EXTS if path.endswith(ext)), path)


def _is_client_allowed(target_posix: str, client_paths: set[str]) -> bool:
    t_stem = _strip_src_ext(target_posix)
    return any(
        target_posix == c or target_posix.startswith(c + "/") or t_stem == (cs := _strip_src_ext(c)) or t_stem.startswith(cs + "/")
        for c in client_paths
    )


def _match_other_service(target_posix: str, owner: _ServiceInfo, services: list[_ServiceInfo]) -> _ServiceInfo | None:
    return next((o for o in services if o.name != owner.name and o.dir_rel and (target_posix == o.dir_rel or target_posix.startswith(o.dir_rel + "/"))), None)


def _check_file_imports(
    svc: _ServiceInfo, rel_posix: str, imports: list[tuple[int, str, str]], services: list[_ServiceInfo], client_paths: set[str],
) -> list[dict[str, Any]]:
    hits, seen = [], set()
    for line, target, raw in imports:
        other = _match_other_service(target, svc, services)
        if other is None or _is_client_allowed(target, client_paths) or (line, other.name) in seen:
            continue
        seen.add((line, other.name))
        f = _ccd.make_contract_finding(
            "cross-service-import", "high", rel_posix, svc.name,
            f"Service `{svc.name}` imports internal module `{raw}` from service `{other.name}`.",
            f"Depend on `{other.name}` through its public API or declared `agent-os.dev/client` package.",
        )
        hits.append({**f, "line": line, "service": svc.name, "target_service": other.name, "import_target": raw})
    return hits


def _build_base_url_env_map(catalog: dict[str, Any], services: list[_ServiceInfo]) -> dict[str, tuple[set[str], set[str]]]:
    env_map: dict[str, tuple[set[str], set[str]]] = {}
    for svc in services:
        for var in _annotation_values(svc.annotations, "agent-os.dev/base-url-env"):
            owners, apis = env_map.setdefault(var, (set(), set()))
            owners.add(svc.name)
            apis.update(svc.provides_apis)
    for api in _as_dict(catalog.get("entities")).get("apis") or ():
        provs = set(api.get("providers") or ()) or {str(api.get("name", ""))}
        for var in _annotation_values(_as_dict(api.get("annotations")), "agent-os.dev/base-url-env"):
            owners, apis = env_map.setdefault(var, (set(), set()))
            owners.update(provs)
            if api.get("ref"):
                apis.add(str(api["ref"]))
    return env_map


def _check_shared_db_annotations(services: list[_ServiceInfo]) -> list[dict[str, Any]]:
    owners: dict[str, dict[str, _ServiceInfo]] = {}
    for svc in services:
        for res in _annotation_values(svc.annotations, "agent-os.dev/owns-data"):
            owners.setdefault(res.lower(), {})[svc.name] = svc
    hits: list[dict[str, Any]] = []
    for res, uniq in sorted(owners.items()):
        if len(uniq) < 2:
            continue
        names = sorted(uniq)
        f = _ccd.make_contract_finding(
            "shared-database-ownership", "high", uniq[names[1]].catalog_file, names[1],
            f"Shared database ownership: services {', '.join(f'`{n}`' for n in names)} declare `agent-os.dev/owns-data: {res}`.",
            "Give each service an isolated data store and share data only through versioned APIs or events.",
        )
        hits.append({**f, "resource": res, "services": names})
    return hits


def _check_shared_db_envs(db_env_reads: dict[str, dict[str, tuple[str, int]]]) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for var, by_svc in sorted(db_env_reads.items()):
        if len(by_svc) < 2:
            continue
        names = sorted(by_svc)
        rel, line = by_svc[names[1]]
        f = _ccd.make_contract_finding(
            "shared-database-ownership", "high", rel, names[1],
            f"Shared database env var `{var}` is read by multiple services: {', '.join(f'`{n}`' for n in names)}.",
            f"Assign each service its own database connection env var instead of sharing `{var}`.",
        )
        hits.append({**f, "line": line, "env_var": var, "services": names})
    return hits


def _check_undeclared_envs(
    svc: _ServiceInfo, rel_posix: str, envs: list[tuple[int, str]], base_url_envs: dict[str, tuple[set[str], set[str]]],
) -> list[dict[str, Any]]:
    consumed, hits, seen = set(svc.consumes_apis), [], set()
    for line, var in envs:
        owner_info = base_url_envs.get(var)
        if owner_info is None or (line, var) in seen:
            continue
        owner_names, required_apis = owner_info
        if svc.name in owner_names or (required_apis and consumed & required_apis):
            continue
        seen.add((line, var))
        owner_label = sorted(owner_names)[0] if owner_names else ""
        f = _ccd.make_contract_finding(
            "undeclared-base-url-env", "high", rel_posix, svc.name,
            f"Service `{svc.name}` reads base-URL env var `{var}` owned by `{owner_label}` without declaring it in `consumesApis`.",
            f"Declare the target API in `{svc.name}`'s `consumesApis` in `{svc.catalog_file}`.",
        )
        hits.append({**f, "line": line, "service": svc.name, "target_service": owner_label, "env_var": var, "expected_apis": sorted(required_apis)})
    return hits


def _load_external_openapi(file_part: str, frag: str, base_dir: Path | None, seen: frozenset[str]) -> tuple[Any, dict[str, Any], Path | None]:
    if base_dir is None or _cp.is_unsafe_relative_ref(file_part, allow_parent=True):
        return {}, {}, base_dir
    cand = (base_dir / file_part).resolve()
    if not cand.is_relative_to(_cp.resolve_ref_anchor(base_dir)) or not cand.is_file():
        return {}, {}, base_dir
    try:
        ext = _cg.load_openapi_spec(cand)
    except (OSError, ValueError):
        return {}, {}, base_dir
    return _resolve_openapi_ref(_cp.walk_json_pointer(ext, frag) if frag else ext, ext, cand.parent, seen)


def _resolve_openapi_ref(node: Any, doc: dict[str, Any], base_dir: Path | None, seen: frozenset[str] = frozenset()) -> tuple[Any, dict[str, Any], Path | None]:
    if not isinstance(node, dict) or "$ref" not in node or len(seen) >= 10:
        return node, doc, base_dir
    ref = str(node.get("$ref", "")).strip()
    if not ref or ref in seen or ref.startswith(("http://", "https://")):
        return {}, doc, base_dir
    file_part, _, frag = ref.partition("#")
    if not file_part:
        return _resolve_openapi_ref(_cp.walk_json_pointer(doc, frag), doc, base_dir, seen | {ref})
    return _load_external_openapi(file_part, frag, base_dir, seen | {ref})


def _merge_req_flags(target: dict[str, bool], source: dict[str, bool], *, keep_req: bool = True) -> None:
    for k, is_req in source.items():
        target[k] = target.get(k, False) or (is_req if keep_req else False)


def _collect_openapi_subschemas(
    res: dict[str, Any], rdoc: dict[str, Any], rdir: Path | None, prefix: str, seen: frozenset[str],
) -> tuple[dict[str, bool], set[str]]:
    fields, req_here = {}, set()
    if isinstance(res.get("items"), dict):
        ipath = f"{prefix}[]" if prefix else "$[]"
        _merge_req_flags(fields, _collect_openapi_props(res["items"], rdoc, rdir, ipath, seen | {f"i:{ipath}"})[0])
    for kw in ("allOf", "oneOf", "anyOf"):
        for idx, sub in enumerate(res.get(kw) or ()):
            sf, sr = _collect_openapi_props(sub, rdoc, rdir, prefix, seen | {f"{kw}:{prefix}:{idx}"})
            _merge_req_flags(fields, sf, keep_req=(kw == "allOf"))
            if kw == "allOf":
                req_here.update(sr)
    return fields, req_here


def _apply_req_set(fields: dict[str, bool], req_here: set[str]) -> None:
    for rpath in req_here:
        if rpath in fields:
            fields[rpath] = True


def _collect_openapi_props(
    schema: Any, doc: dict[str, Any], base_dir: Path | None, prefix: str = "", seen: frozenset[str] = frozenset(),
) -> tuple[dict[str, bool], set[str]]:
    res, rdoc, rdir = _resolve_openapi_ref(schema, doc, base_dir, seen)
    if not isinstance(res, dict) or len(seen) >= 10:
        return {}, set()
    req_here = {f"{prefix}.{r}" if prefix else str(r) for r in (res.get("required") or []) if str(r or "").strip()}
    fields: dict[str, bool] = {}
    for k, sub in _as_dict(res.get("properties")).items():
        fpath = f"{prefix}.{k}" if prefix else str(k)
        fields[fpath] = fields.get(fpath, False) or (fpath in req_here)
        _merge_req_flags(fields, _collect_openapi_props(sub, rdoc, rdir, fpath, seen | {f"p:{fpath}"})[0])
    sub_fields, sub_req = _collect_openapi_subschemas(res, rdoc, rdir, prefix, seen)
    req_here.update(sub_req)
    _merge_req_flags(fields, sub_fields)
    _apply_req_set(fields, req_here)
    return fields, req_here


def _op_response_map(op: dict[str, Any], doc: dict[str, Any], base_dir: Path | None) -> dict[tuple[str, str], dict[str, bool]]:
    out: dict[tuple[str, str], dict[str, bool]] = {}
    for status, raw_resp in _as_dict(op.get("responses")).items():
        resp, rdoc, rdir = _resolve_openapi_ref(raw_resp, doc, base_dir)
        for mtype, media in _as_dict(_as_dict(resp).get("content")).items():
            if isinstance(media, dict) and media.get("schema"):
                out[(str(status), str(mtype))] = _collect_openapi_props(media["schema"], rdoc, rdir)[0]
    return out


def _diff_op_optional_fields(
    pkey: str, mlow: str, old_resp: dict[tuple[str, str], dict[str, bool]], new_resp: dict[tuple[str, str], dict[str, bool]],
) -> list[tuple[str, str, str]]:
    removed = {
        fpath.rsplit(".", 1)[-1].removesuffix("[]")
        for key, old_f in old_resp.items() if (new_f := new_resp.get(key)) is not None
        for fpath, is_req in old_f.items() if not is_req and fpath not in new_f
    }
    return [(pkey, mlow, fld) for fld in sorted(removed)]


def _removed_optional_fields(old_file: Path, new_file: Path) -> list[tuple[str, str, str]]:
    try:
        old_spec, new_spec = _cg.load_openapi_spec(old_file), _cg.load_openapi_spec(new_file)
    except (OSError, ValueError):
        return []
    old_paths, new_paths, removed = _as_dict(old_spec.get("paths")), _as_dict(new_spec.get("paths")), []
    for pkey in sorted(p for p in old_paths if p in new_paths):
        old_item, oi_doc, oi_dir = _resolve_openapi_ref(old_paths[pkey], old_spec, old_file.parent)
        new_item, ni_doc, ni_dir = _resolve_openapi_ref(new_paths[pkey], new_spec, new_file.parent)
        if not isinstance(old_item, dict) or not isinstance(new_item, dict):
            continue
        for method in sorted(old_item):
            mlow, old_op, new_op = method.lower(), old_item[method], new_item.get(method) or new_item.get(method.lower())
            if mlow in _HTTP_METHODS and isinstance(old_op, dict) and isinstance(new_op, dict):
                removed.extend(_diff_op_optional_fields(pkey, mlow, _op_response_map(old_op, oi_doc, oi_dir), _op_response_map(new_op, ni_doc, ni_dir)))
    return removed


def _py_call_field_access(node: ast.Call, targets: set[str]) -> tuple[int, str] | None:
    fn = node.func
    if isinstance(fn, ast.Attribute) and fn.attr in ("get", "pop") and node.args and (k := _py_const_str(node.args[0])) in targets:
        return node.lineno, k
    if isinstance(fn, ast.Name) and fn.id == "getattr" and len(node.args) >= 2 and (k := _py_const_str(node.args[1])) in targets:
        return node.lineno, k
    return None


def _py_field_access_line(node: ast.AST, targets: set[str]) -> tuple[int, str] | None:
    if isinstance(node, ast.Attribute) and node.attr in targets:
        return node.lineno, node.attr
    if isinstance(node, ast.Subscript) and (key := _py_const_str(node.slice)) in targets:
        return node.lineno, key
    return _py_call_field_access(node, targets) if isinstance(node, ast.Call) else None


def _js_destruct_field_hits(cleaned: str, targets: set[str]) -> set[tuple[int, str]]:
    hits: set[tuple[int, str]] = set()
    bodies: list[tuple[int, str]] = [(m.start(1), m.group(1)) for m in _JS_DECL_DESTRUCT_RE.finditer(cleaned)]
    for pm in _JS_PARENS_HDR_RE.finditer(cleaned):
        if "{" in pm.group(1):
            bodies.extend((pm.start(1) + bm.start(1), bm.group(1)) for bm in _JS_BRACE_RE.finditer(pm.group(1)))
    for offset, body in bodies:
        for im in _JS_IDENT_RE.finditer(body):
            if im.group(0) in targets:
                hits.add((_line_at(cleaned, offset + im.start()), im.group(0)))
    return hits


def _find_field_accesses(rel_posix: str, text: str, targets: set[str]) -> list[tuple[int, str]]:
    if not targets:
        return []
    if PurePosixPath(rel_posix).suffix.lower() in _PY_EXTS:
        try:
            tree = ast.parse(text, filename=rel_posix)
        except SyntaxError:
            return []
        return sorted({hit for node in ast.walk(tree) if (hit := _py_field_access_line(node, targets))})
    cleaned, hits = _strip_js_comments(text), set()
    alt, na = "|".join(re.escape(t) for t in sorted(targets, key=len, reverse=True)), r"(?![A-Za-z0-9_$])"
    for pat in (re.compile(rf"(?<!\.)(?:\?\.|\.)({alt}){na}"), re.compile(rf"\[\s*['\"]({alt})['\"]\s*\]"), re.compile(rf"\.get\s*\(\s*['\"]({alt})['\"]")):
        hits.update((_line_at(cleaned, m.start()), m.group(1)) for m in pat.finditer(cleaned))
    hits.update(_js_destruct_field_hits(cleaned, targets))
    return sorted(hits)


def _scan_consumer_removed_fields(
    api: dict[str, Any], cname: str, files: list[tuple[str, str]], by_field: dict[str, tuple[str, str]], targets: set[str],
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for rel_posix, text in files:
        if not any(t in text for t in targets):
            continue
        for line, fld in _find_field_accesses(rel_posix, text, targets):
            pkey, method = by_field[fld]
            f = _ccd.make_contract_finding(
                "consumer-optional-field-removed", "high", rel_posix, cname,
                f"Consumer `{cname}` accesses optional response property `{fld}` removed from API `{api['name']}` (`{method.upper()} {pkey}`).",
                f"Restore optional property `{fld}` on `{api['name']}` or migrate `{cname}` before removal.",
            )
            hits.append({**f, "line": line, "api": api["name"], "api_ref": api["ref"], "consumer": cname, "field": fld, "path": pkey, "method": method})
    return hits

def _check_consumer_optional_fields(
    openapi_diffs: list[tuple[dict[str, Any], Path, Path]], svc_files: dict[str, list[tuple[str, str]]],
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for api, old_file, new_file in openapi_diffs:
        consumers = list(api.get("consumers") or ())
        rem_items = _removed_optional_fields(old_file, new_file) if consumers else []
        if not rem_items:
            continue
        by_field = {fld: (pkey, method) for pkey, method, fld in rem_items}
        targets = set(by_field)
        for cname in consumers:
            hits.extend(_scan_consumer_removed_fields(api, cname, svc_files.get(cname, ()), by_field, targets))
    return hits

def _scan_service_sources(root: Path, services: list[_ServiceInfo]) -> tuple[dict[str, list[tuple[str, str]]], int]:
    svc_files, total_files = {}, 0
    for svc in services:
        svc_root = (root / svc.dir_rel) if svc.dir_rel else None
        if svc_root is None or not svc_root.is_dir():
            continue
        loaded = []
        for fp in gitignore_filter.walk_files(svc_root, extensions=_SOURCE_EXTS, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True):
            try:
                resolved = fp.resolve()
                if not resolved.is_relative_to(root):
                    continue
                loaded.append((resolved.relative_to(root).as_posix(), resolved.read_text(encoding="utf-8", errors="replace")))
            except (OSError, ValueError):
                continue
        svc_files[svc.name], total_files = loaded, total_files + len(loaded)
    return svc_files, total_files

def _scan_one_service(
    svc: _ServiceInfo, files: list[tuple[str, str]], ctx: dict[str, Any], db_env_reads: dict[str, dict[str, tuple[str, int]]],
    scan_cache: _cp.BoundaryScanCache | None = None,
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for rel_posix, text in files:
        scanner = _scan_python_file if PurePosixPath(rel_posix).suffix.lower() in _PY_EXTS else _scan_js_file
        imports, envs = _cp.scan_boundary_file_cached(scan_cache, rel_posix, text, scanner)
        hits.extend(_check_file_imports(svc, rel_posix, imports, ctx["services"], ctx["client_paths"]))
        hits.extend(_check_undeclared_envs(svc, rel_posix, envs, ctx["base_url_envs"]))
        for line, var in envs:
            if _DB_ENV_RE.match(var):
                db_env_reads.setdefault(var, {}).setdefault(svc.name, (rel_posix, line))
    return hits

def _summarize_boundaries(has_catalog: bool, services_count: int, files_count: int, findings: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {k: sum(1 for f in findings if f["rule_id"].endswith(s)) for k, s in (
        ("cross_service_imports", "/cross-service-import"), ("shared_database_ownership", "/shared-database-ownership"),
        ("undeclared_base_url_env", "/undeclared-base-url-env"), ("consumer_optional_field_removed", "/consumer-optional-field-removed"),
    )}
    counts.update({"total_findings": len(findings), "high_findings": sum(1 for f in findings if f["severity"] in ("critical", "high"))})
    return {"has_catalog": has_catalog, "services_scanned": services_count, "files_scanned": files_count, "summary": counts, "findings": findings, "passed": counts["high_findings"] == 0}

def analyze_service_boundaries(
    root: Path | str, *, catalog: dict[str, Any] | None = None,
    openapi_diffs: list[tuple[dict[str, Any], Path, Path]] | None = None,
) -> dict[str, Any]:
    """Run all four static service-boundary checks across a cataloged repository."""
    root_path = Path(root).expanduser().resolve()
    cat = catalog if catalog is not None else _cc.discover_catalog(root_path)
    if not cat.get("has_catalog"):
        return _summarize_boundaries(False, 0, 0, [])
    services, client_paths = _collect_services(root_path, cat)
    svc_files, total_files = _scan_service_sources(root_path, services)
    ctx = {"services": services, "client_paths": client_paths, "base_url_envs": _build_base_url_env_map(cat, services)}
    findings, db_env_reads = _check_shared_db_annotations(services), {}
    with _cp.BoundaryScanCache() as scan_cache:
        for svc in services:
            findings.extend(_scan_one_service(svc, svc_files.get(svc.name, ()), ctx, db_env_reads, scan_cache))
    findings.extend(_check_shared_db_envs(db_env_reads))
    if openapi_diffs:
        findings.extend(_check_consumer_optional_fields(openapi_diffs, svc_files))
    return _summarize_boundaries(True, len(services), total_files, findings)
