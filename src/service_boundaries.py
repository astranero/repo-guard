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
import gitignore_filter

_PY_EXTS = frozenset({".py"})
_SOURCE_EXTS = frozenset({".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"})
_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options"})
_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build",
    ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache", ".repo-guard",
}
_DB_ENV_RE = re.compile(
    r"^(?:[A-Z0-9_]+_)?(?:DATABASE_URL|DB_URL|DATABASE_URI|DB_URI|DATABASE_DSN|DB_DSN|"
    r"POSTGRES(?:QL)?_URL|PG_URL|MYSQL_URL|MONGO(?:DB)?_URL|MONGO(?:DB)?_URI|"
    r"REDIS_URL|REDIS_URI|SQLITE_URL|SQLITE_PATH)$"
)
_JS_COMMENT_OR_STR_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/')
_JS_IMPORT_PATS = (
    re.compile(r"""\b(?:import|export)\s+(?:type\s+)?[^'";\n]*?\bfrom\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\bimport\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\b(?:require|import)\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
)
_JS_ENV_PATS = (
    re.compile(r"""\b(?:process|Bun|import\.meta)\.env\.([A-Z][A-Z0-9_]*)\b"""),
    re.compile(r"""\b(?:process|Bun|import\.meta)\.env\s*\[\s*['"]([A-Z][A-Z0-9_]*)['"]\s*\]"""),
    re.compile(r"""\bDeno\.env\.get\s*\(\s*['"]([A-Z][A-Z0-9_]*)['"]\s*\)"""),
)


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
    if isinstance(raw, str):
        return [part.strip() for part in raw.split(",") if part.strip()]
    return []


def _norm_posix(base_dir: str, rel: str) -> str:
    return posixpath.normpath(posixpath.join(base_dir, rel) if (base_dir and rel.startswith(".")) else rel).lstrip("/")


def _service_from_component(root: Path, comp: dict[str, Any]) -> tuple[_ServiceInfo, list[str]]:
    cat_file = str(comp.get("catalog_file", ""))
    cat_dir, name = posixpath.dirname(cat_file), str(comp.get("name", ""))
    if not cat_dir and name and (root / "services" / name).is_dir():
        cat_dir = f"services/{name}"
    ann = _as_dict(comp.get("annotations"))
    clients = [_norm_posix(cat_dir, raw_c) for raw_c in _annotation_values(ann, "agent-os.dev/client")]
    return _ServiceInfo(
        name=name, dir_rel=cat_dir, catalog_file=cat_file, annotations=ann,
        provides_apis=tuple(comp.get("provides_apis") or ()), consumes_apis=tuple(comp.get("consumes_apis") or ()),
    ), clients


def _collect_services(root: Path, catalog: dict[str, Any]) -> tuple[list[_ServiceInfo], set[str]]:
    services: list[_ServiceInfo] = []
    client_paths: set[str] = set()
    entities = _as_dict(catalog.get("entities"))
    for comp in entities.get("components") or ():
        info, clients = _service_from_component(root, comp)
        services.append(info)
        client_paths.update(clients)
    for api in entities.get("apis") or ():
        cat_dir = posixpath.dirname(str(api.get("catalog_file", "")))
        client_paths.update(_norm_posix(cat_dir, c) for c in _annotation_values(_as_dict(api.get("annotations")), "agent-os.dev/client"))
    return services, {p for p in client_paths if p and p != "."}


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
    for alias in node.names:
        if alias.name == "*":
            if base:
                out.append((node.lineno, base, mod or base))
        else:
            target = f"{base}/{alias.name}" if base else alias.name
            out.append((node.lineno, target, f"{'.' * node.level}{mod}.{alias.name}".lstrip(".")))
    return out


def _py_const_str(node: ast.AST | None) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _is_environ_ref(val: ast.AST) -> bool:
    return (isinstance(val, ast.Name) and val.id == "environ") or (isinstance(val, ast.Attribute) and val.attr == "environ")


def _py_env_from_call(node: ast.Call) -> str:
    arg0 = _py_const_str(node.args[0]) if node.args else ""
    fn = node.func
    if not arg0:
        return ""
    if (isinstance(fn, ast.Name) and fn.id == "getenv") or (isinstance(fn, ast.Attribute) and fn.attr == "getenv"):
        return arg0
    return arg0 if (isinstance(fn, ast.Attribute) and fn.attr == "get" and _is_environ_ref(fn.value)) else ""


def _py_call_import(node: ast.Call) -> str:
    return _py_const_str(node.args[0]) if (isinstance(node.func, ast.Attribute) and node.func.attr == "import_module" and node.args) else ""


def _scan_py_node(
    rel_posix: str, node: ast.AST,
    imports: list[tuple[int, str, str]], envs: list[tuple[int, str]],
) -> None:
    if isinstance(node, ast.Import):
        imports.extend((node.lineno, a.name.replace(".", "/"), a.name) for a in node.names)
        return
    if isinstance(node, ast.ImportFrom):
        imports.extend(_resolve_py_import_from(rel_posix, node))
        return
    if isinstance(node, ast.Call):
        if env := _py_env_from_call(node):
            envs.append((node.lineno, env))
        if mod := _py_call_import(node):
            imports.append((node.lineno, mod.replace(".", "/"), mod))
        return
    if isinstance(node, ast.Subscript) and _is_environ_ref(node.value):
        if env := _py_const_str(node.slice):
            envs.append((node.lineno, env))


def _scan_python_file(rel_posix: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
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
    return imports, envs


def _is_client_allowed(target_posix: str, client_paths: set[str]) -> bool:
    return any(target_posix == c or target_posix.startswith(c + "/") for c in client_paths)


def _match_other_service(target_posix: str, owner: _ServiceInfo, services: list[_ServiceInfo]) -> _ServiceInfo | None:
    for other in services:
        if other.name != owner.name and other.dir_rel and (target_posix == other.dir_rel or target_posix.startswith(other.dir_rel + "/")):
            return other
    return None


def _check_file_imports(
    svc: _ServiceInfo, rel_posix: str, imports: list[tuple[int, str, str]],
    services: list[_ServiceInfo], client_paths: set[str],
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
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
        f.update({"line": line, "service": svc.name, "target_service": other.name, "import_target": raw})
        hits.append(f)
    return hits


def _build_base_url_env_map(catalog: dict[str, Any], services: list[_ServiceInfo]) -> dict[str, tuple[str, set[str]]]:
    env_map: dict[str, tuple[str, set[str]]] = {}
    for svc in services:
        for var in _annotation_values(svc.annotations, "agent-os.dev/base-url-env"):
            env_map[var] = (svc.name, set(svc.provides_apis))
    for api in _as_dict(catalog.get("entities")).get("apis") or ():
        provs = list(api.get("providers") or ())
        owner = provs[0] if provs else str(api.get("name", ""))
        for var in _annotation_values(_as_dict(api.get("annotations")), "agent-os.dev/base-url-env"):
            env_map[var] = (owner, {str(api.get("ref", ""))})
    return env_map


def _check_shared_db_annotations(services: list[_ServiceInfo]) -> list[dict[str, Any]]:
    owners: dict[str, list[_ServiceInfo]] = {}
    for svc in services:
        for res in _annotation_values(svc.annotations, "agent-os.dev/owns-data"):
            owners.setdefault(res.lower(), []).append(svc)
    hits: list[dict[str, Any]] = []
    for res, svcs in sorted(owners.items()):
        uniq = {s.name: s for s in svcs}
        if len(uniq) < 2:
            continue
        names = sorted(uniq)
        f = _ccd.make_contract_finding(
            "shared-database-ownership", "high", uniq[names[1]].catalog_file, names[1],
            f"Shared database ownership: services {', '.join(f'`{n}`' for n in names)} declare `agent-os.dev/owns-data: {res}`.",
            "Give each service an isolated data store and share data only through versioned APIs or events.",
        )
        f.update({"resource": res, "services": names})
        hits.append(f)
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
        f.update({"line": line, "env_var": var, "services": names})
        hits.append(f)
    return hits


def _check_undeclared_envs(
    svc: _ServiceInfo, rel_posix: str, envs: list[tuple[int, str]],
    base_url_envs: dict[str, tuple[str, set[str]]],
) -> list[dict[str, Any]]:
    consumed, hits, seen = set(svc.consumes_apis), [], set()
    for line, var in envs:
        owner_info = base_url_envs.get(var)
        if owner_info is None or (line, var) in seen:
            continue
        owner_name, required_apis = owner_info
        if owner_name == svc.name or (required_apis and consumed & required_apis):
            continue
        seen.add((line, var))
        f = _ccd.make_contract_finding(
            "undeclared-base-url-env", "high", rel_posix, svc.name,
            f"Service `{svc.name}` reads base-URL env var `{var}` owned by `{owner_name}` without declaring it in `consumesApis`.",
            f"Declare the target API in `{svc.name}`'s `consumesApis` in `{svc.catalog_file}`.",
        )
        f.update({"line": line, "service": svc.name, "target_service": owner_name, "env_var": var, "expected_apis": sorted(required_apis)})
        hits.append(f)
    return hits


def _walk_json_pointer(doc: Any, pointer: str) -> Any:
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.lstrip("/").split("/") if p]
    cur = doc
    for key in parts:
        if isinstance(cur, dict):
            cur = cur.get(key)
        elif isinstance(cur, list) and key.isdigit():
            idx = int(key)
            cur = cur[idx] if idx < len(cur) else None
        else:
            return {}
        if cur is None:
            return {}
    return cur


def _is_within_spec_boundary(cand: Path, base_dir: Path) -> bool:
    resolved = base_dir.resolve()
    ancestors = (resolved, *resolved.parents)[:8]
    anchor = next(
        (p for p in ancestors if p.name.startswith(("rg-cat-base-", "rg-cat-head-")) or (p / ".git").exists()),
        resolved.parent if resolved.name in ("contracts", "openapi", "specs", "api") else resolved,
    )
    return cand.is_relative_to(anchor)


def _load_external_openapi(file_part: str, frag: str, base_dir: Path | None, seen: frozenset[str]) -> tuple[Any, dict[str, Any], Path | None]:
    if base_dir is None:
        return {}, {}, None
    cand = (base_dir / file_part).resolve()
    if not _is_within_spec_boundary(cand, base_dir) or not cand.is_file():
        return {}, {}, base_dir
    try:
        ext = _cg.load_openapi_spec(cand)
    except (OSError, ValueError):
        return {}, {}, base_dir
    return _resolve_openapi_ref(_walk_json_pointer(ext, frag) if frag else ext, ext, cand.parent, seen)


def _resolve_openapi_ref(node: Any, doc: dict[str, Any], base_dir: Path | None, seen: frozenset[str] = frozenset()) -> tuple[Any, dict[str, Any], Path | None]:
    if not isinstance(node, dict) or "$ref" not in node or len(seen) >= 10:
        return node, doc, base_dir
    ref = str(node.get("$ref", "")).strip()
    if not ref or ref in seen or ref.startswith(("http://", "https://")):
        return {}, doc, base_dir
    file_part, _, frag = ref.partition("#")
    if not file_part:
        return _resolve_openapi_ref(_walk_json_pointer(doc, frag), doc, base_dir, seen | {ref})
    return _load_external_openapi(file_part, frag, base_dir, seen | {ref})


def _collect_openapi_subschemas(res: dict[str, Any], rdoc: dict[str, Any], rdir: Path | None, seen: frozenset[str]) -> tuple[set[str], set[str]]:
    all_p, req_p = set(), set()
    if isinstance(res.get("items"), dict):
        ip, ir = _collect_openapi_props(res["items"], rdoc, rdir, seen | {"items"})
        all_p.update(ip)
        req_p.update(ir)
    for kw in ("allOf", "oneOf", "anyOf"):
        for idx, sub in enumerate(res.get(kw) or ()):
            sp, sr = _collect_openapi_props(sub, rdoc, rdir, seen | {f"{kw}:{idx}"})
            all_p.update(sp)
            if kw == "allOf":
                req_p.update(sr)
    return all_p, req_p


def _collect_openapi_props(schema: Any, doc: dict[str, Any], base_dir: Path | None, seen: frozenset[str] = frozenset()) -> tuple[set[str], set[str]]:
    res, rdoc, rdir = _resolve_openapi_ref(schema, doc, base_dir, seen)
    if not isinstance(res, dict) or len(seen) >= 10:
        return set(), set()
    all_props: set[str] = set()
    req_props = {str(r) for r in (res.get("required") or []) if str(r or "").strip()}
    for k, sub in _as_dict(res.get("properties")).items():
        all_props.add(str(k))
        sp, sr = _collect_openapi_props(sub, rdoc, rdir, seen | {f"p:{k}"})
        all_props.update(sp)
        req_props.update(sr)
    sub_all, sub_req = _collect_openapi_subschemas(res, rdoc, rdir, seen)
    return all_props | sub_all, req_props | sub_req


def _op_response_props(op: dict[str, Any], doc: dict[str, Any], base_dir: Path | None) -> tuple[set[str], set[str]]:
    all_p, req_p = set(), set()
    for raw_resp in _as_dict(op.get("responses")).values():
        resp, rdoc, rdir = _resolve_openapi_ref(raw_resp, doc, base_dir)
        for media in _as_dict(_as_dict(resp).get("content")).values():
            if isinstance(media, dict) and media.get("schema"):
                ap, rp = _collect_openapi_props(media["schema"], rdoc, rdir)
                all_p.update(ap)
                req_p.update(rp)
    return all_p, req_p


def _removed_optional_fields(old_file: Path, new_file: Path) -> list[tuple[str, str, str]]:
    try:
        old_spec, new_spec = _cg.load_openapi_spec(old_file), _cg.load_openapi_spec(new_file)
    except (OSError, ValueError):
        return []
    old_paths, new_paths = _as_dict(old_spec.get("paths")), _as_dict(new_spec.get("paths"))
    removed: list[tuple[str, str, str]] = []
    for pkey, old_item in old_paths.items():
        new_item = new_paths.get(pkey)
        if not isinstance(old_item, dict) or not isinstance(new_item, dict):
            continue
        for method, old_op in old_item.items():
            mlow, new_op = method.lower(), new_item.get(method) or new_item.get(method.lower())
            if mlow not in _HTTP_METHODS or not isinstance(old_op, dict) or not isinstance(new_op, dict):
                continue
            old_all, old_req = _op_response_props(old_op, old_spec, old_file.parent)
            new_all, _ = _op_response_props(new_op, new_spec, new_file.parent)
            removed.extend((pkey, mlow, fld) for fld in sorted((old_all - old_req) - new_all))
    return removed


def _py_call_field_access(node: ast.Call, targets: set[str]) -> tuple[int, str] | None:
    fn = node.func
    if isinstance(fn, ast.Attribute) and fn.attr in ("get", "pop") and node.args:
        key = _py_const_str(node.args[0])
        return (node.lineno, key) if key in targets else None
    if isinstance(fn, ast.Name) and fn.id == "getattr" and len(node.args) >= 2:
        key = _py_const_str(node.args[1])
        return (node.lineno, key) if key in targets else None
    return None


def _py_field_access_line(node: ast.AST, targets: set[str]) -> tuple[int, str] | None:
    if isinstance(node, ast.Attribute) and node.attr in targets:
        return node.lineno, node.attr
    if isinstance(node, ast.Subscript):
        key = _py_const_str(node.slice)
        return (node.lineno, key) if key in targets else None
    return _py_call_field_access(node, targets) if isinstance(node, ast.Call) else None


def _find_field_accesses(rel_posix: str, text: str, targets: set[str]) -> list[tuple[int, str]]:
    if not targets:
        return []
    hits: set[tuple[int, str]] = set()
    if PurePosixPath(rel_posix).suffix.lower() in _PY_EXTS:
        try:
            tree = ast.parse(text, filename=rel_posix)
        except SyntaxError:
            return []
        for node in ast.walk(tree):
            if hit := _py_field_access_line(node, targets):
                hits.add(hit)
        return sorted(hits)
    cleaned = _strip_js_comments(text)
    alt = "|".join(re.escape(t) for t in sorted(targets, key=len, reverse=True))
    patterns = (
        re.compile(rf"(?<!\.)(?:\?\.|\.)({alt})\b"),
        re.compile(rf"\[\s*['\"]({alt})['\"]\s*\]"),
        re.compile(rf"\.get\s*\(\s*['\"]({alt})['\"]"),
        re.compile(rf"\{{[^{{}};]*\b({alt})\b[^{{}};]*\}}\s*="),
    )
    for pat in patterns:
        hits.update((_line_at(cleaned, m.start()), m.group(1)) for m in pat.finditer(cleaned))
    return sorted(hits)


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
            for rel_posix, text in svc_files.get(cname, ()):
                for line, fld in _find_field_accesses(rel_posix, text, targets):
                    pkey, method = by_field[fld]
                    f = _ccd.make_contract_finding(
                        "consumer-optional-field-removed", "high", rel_posix, cname,
                        f"Consumer `{cname}` accesses optional response property `{fld}` removed from API `{api['name']}` (`{method.upper()} {pkey}`).",
                        f"Restore optional property `{fld}` on `{api['name']}` or migrate `{cname}` before removal.",
                    )
                    f.update({"line": line, "api": api["name"], "api_ref": api["ref"], "consumer": cname, "field": fld, "path": pkey, "method": method})
                    hits.append(f)
    return hits


def _scan_service_sources(root: Path, services: list[_ServiceInfo]) -> tuple[dict[str, list[tuple[str, str]]], int]:
    svc_files: dict[str, list[tuple[str, str]]] = {}
    total_files = 0
    for svc in services:
        svc_root = (root / svc.dir_rel) if svc.dir_rel else None
        if svc_root is None or not svc_root.is_dir():
            continue
        loaded: list[tuple[str, str]] = []
        for fp in gitignore_filter.walk_files(svc_root, extensions=_SOURCE_EXTS, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True):
            try:
                loaded.append((fp.resolve().relative_to(root).as_posix(), fp.read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
        svc_files[svc.name] = loaded
        total_files += len(loaded)
    return svc_files, total_files


def _scan_one_service(
    svc: _ServiceInfo, files: list[tuple[str, str]],
    ctx: dict[str, Any], db_env_reads: dict[str, dict[str, tuple[str, int]]],
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for rel_posix, text in files:
        scanner = _scan_python_file if PurePosixPath(rel_posix).suffix.lower() in _PY_EXTS else _scan_js_file
        imports, envs = scanner(rel_posix, text)
        hits.extend(_check_file_imports(svc, rel_posix, imports, ctx["services"], ctx["client_paths"]))
        hits.extend(_check_undeclared_envs(svc, rel_posix, envs, ctx["base_url_envs"]))
        for line, var in envs:
            if _DB_ENV_RE.match(var):
                db_env_reads.setdefault(var, {}).setdefault(svc.name, (rel_posix, line))
    return hits


def _summarize_boundaries(has_catalog: bool, services_count: int, files_count: int, findings: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {
        "cross_service_imports": sum(1 for f in findings if f["rule_id"].endswith("/cross-service-import")),
        "shared_database_ownership": sum(1 for f in findings if f["rule_id"].endswith("/shared-database-ownership")),
        "undeclared_base_url_env": sum(1 for f in findings if f["rule_id"].endswith("/undeclared-base-url-env")),
        "consumer_optional_field_removed": sum(1 for f in findings if f["rule_id"].endswith("/consumer-optional-field-removed")),
        "total_findings": len(findings),
        "high_findings": sum(1 for f in findings if f["severity"] in ("critical", "high")),
    }
    return {
        "has_catalog": has_catalog, "services_scanned": services_count, "files_scanned": files_count,
        "summary": counts, "findings": findings, "passed": counts["high_findings"] == 0,
    }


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
    findings: list[dict[str, Any]] = _check_shared_db_annotations(services)
    db_env_reads: dict[str, dict[str, tuple[str, int]]] = {}
    for svc in services:
        findings.extend(_scan_one_service(svc, svc_files.get(svc.name, ()), ctx, db_env_reads))
    findings.extend(_check_shared_db_envs(db_env_reads))
    if openapi_diffs:
        findings.extend(_check_consumer_optional_fields(openapi_diffs, svc_files))
    return _summarize_boundaries(True, len(services), total_files, findings)
