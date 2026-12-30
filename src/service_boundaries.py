#!/usr/bin/env python3
"""
service_boundaries — Static service-boundary enforcement for Backstage-cataloged repos.

Enforces four architectural boundaries across Python, JS/TS, Go, Rust, Java, and C# source files:
  1. Cross-service internal imports (excluding declared `agent-os.dev/client` paths)
  2. Shared database ownership (duplicate `agent-os.dev/owns-data` or shared DB-URL env vars)
  3. Undeclared base-URL env var reads (referencing another service's `agent-os.dev/base-url-env`)
  4. Consumer usage of removed optional OpenAPI response fields (closes the `oasdiff` blind spot)
"""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import boundary_scanners as _bs
import contract_catalog as _cc
import contract_catalog_diff as _ccd
import contract_guard as _cg
import contract_perf as _cp
import gitignore_filter

_PY_EXTS = _bs.PY_EXTS
_JS_EXTS = _bs.JS_EXTS
_SOURCE_EXTS = _bs.SOURCE_EXTS
_JS_IMPORT_PATS = _bs.JS_IMPORT_PATS
_JS_ENV_DESTRUCT_RE = _bs.JS_ENV_DESTRUCT_RE
_find_field_accesses = _bs.find_field_accesses
_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options"})
_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build",
    ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache", ".repo-guard",
}
_DB_ENV_RE = re.compile(
    r"^(?:[A-Z0-9_]+_)?(?:(?:DATABASE|DB)_(?:URL|URI|DSN|CONNECTION_STRING)|"
    r"(?:POSTGRES(?:QL)?|PG|MYSQL|MONGO(?:DB)?|REDIS)_(?:URL|URI|DSN)|SQLITE_(?:URL|PATH))$"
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
    return [part.strip() for part in raw.split(",") if part.strip()] if isinstance(raw, str) else []


def _resolve_client_path(base_dir: str, raw: str) -> str:
    rel = raw.strip().replace("\\", "/")
    if not rel or not base_dir or base_dir == ".":
        return ""
    clean = posixpath.normpath(rel).lstrip("/")
    norm = posixpath.normpath(posixpath.join(base_dir, rel)) if rel.startswith(".") else (clean if clean.startswith(base_dir + "/") else posixpath.normpath(posixpath.join(base_dir, clean)))
    return norm if norm.startswith(base_dir + "/") else ""


def _service_from_component(root: Path, comp: dict[str, Any]) -> tuple[_ServiceInfo, list[str]]:
    cat_file, name, ann = str(comp.get("catalog_file", "")), str(comp.get("name", "")), _as_dict(comp.get("annotations"))
    cat_dir = _bs.resolve_component_dir(root, cat_file, name, ann, _annotation_values)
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


def _strip_src_ext(path: str) -> str:
    return next((path[: -len(ext)] for ext in _SOURCE_EXTS if path.endswith(ext)), path)


def _is_client_allowed(target_posix: str, client_paths: set[str]) -> bool:
    t_stem = _strip_src_ext(target_posix)
    return any(
        target_posix == c or target_posix.startswith(c + "/") or t_stem == (cs := _strip_src_ext(c)) or t_stem.startswith(cs + "/")
        for c in client_paths
    )


def _match_other_service(target_posix: str, owner: _ServiceInfo, services: list[_ServiceInfo]) -> _ServiceInfo | None:
    return next((o for o in services if o.name != owner.name and o.dir_rel and o.dir_rel != "." and (target_posix == o.dir_rel or target_posix.startswith(o.dir_rel + "/"))), None)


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
    if base_dir is None:
        return {}, {}, None
    cand = _cp.safe_resolve_under(base_dir, file_part, allow_parent=True)
    if cand is None or not cand.is_file():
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


def _load_one_service_files(root: Path, svc: _ServiceInfo, sub_dirs: set[str]) -> list[tuple[str, str]]:
    svc_root = root if svc.dir_rel == "." else ((root / svc.dir_rel) if svc.dir_rel else None)
    if svc_root is None or not svc_root.is_dir():
        return []
    loaded: list[tuple[str, str]] = []
    for fp in gitignore_filter.walk_files(svc_root, extensions=_SOURCE_EXTS, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True):
        try:
            resolved = fp.resolve()
            if not resolved.is_relative_to(root):
                continue
            rel = resolved.relative_to(root).as_posix()
            if svc.dir_rel == "." and any(rel == d or rel.startswith(d + "/") for d in sub_dirs):
                continue
            loaded.append((rel, resolved.read_text(encoding="utf-8", errors="replace")))
        except (OSError, ValueError):
            continue
    return loaded


def _scan_service_sources(root: Path, services: list[_ServiceInfo]) -> tuple[dict[str, list[tuple[str, str]]], int]:
    svc_files, total_files = {}, 0
    sub_dirs = {s.dir_rel for s in services if s.dir_rel and s.dir_rel != "."}
    for svc in services:
        loaded = _load_one_service_files(root, svc, sub_dirs)
        svc_files[svc.name], total_files = loaded, total_files + len(loaded)
    return svc_files, total_files


def _scan_one_service(
    svc: _ServiceInfo, files: list[tuple[str, str]], ctx: dict[str, Any], db_env_reads: dict[str, dict[str, tuple[str, int]]],
    scan_cache: _cp.BoundaryScanCache | None = None,
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for rel_posix, text in files:
        imports, envs = _cp.scan_boundary_file_cached(scan_cache, rel_posix, text, _bs.scanner_for_path(rel_posix))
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
