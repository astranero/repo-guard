#!/usr/bin/env python3
"""
contract_catalog_diff — Git-base materialization and breaking-change governance for cataloged APIs.

Materializes base (and optional head) Backstage catalog trees and transitive external `$ref` /
Protobuf `import` files via list-form `git archive` + safe `tarfile` extraction, diffs OpenAPI
and Protobuf contracts on real paths via `oasdiff`/`buf` (strict when a catalog exists, with
degraded built-in fallback), detects removed APIs and renamed `$text` definitions, and enforces
MAJOR version bump + `agent-os.dev/adr` annotation governance.
"""
from __future__ import annotations

import concurrent.futures
import fnmatch
import io
import os
import posixpath
import re
import tarfile
import tempfile
import threading
from collections import deque
from pathlib import Path, PurePosixPath
from typing import Any, Callable

import contract_guard as _cg
import contract_perf as _cp

_RULE = "repo-guard/contracts/"
_CATALOG_NAMES = frozenset({"catalog-info.yaml", "catalog-info.yml"})
_SEMVER_MAJOR_RE = re.compile(r"^\s*v?(\d+)(?:\.\d+){0,2}")
_PROTO_PKG_VER_RE = re.compile(r"^\s*package\s+[A-Za-z0-9_.]*\.v(\d+)\s*;", re.M)
_PROTO_IMPORT_RE = re.compile(r'^\s*import\s+(?:public\s+|weak\s+)?["\']([^"\']+)["\']\s*;', re.M)
_PROTO_COMMENT_RE = re.compile(r"//[^\n]*|/\*[\s\S]*?\*/")


def _as_dict(raw: Any) -> dict[str, Any]: return raw if isinstance(raw, dict) else {}
def _str_list(raw: Any) -> list[str]:
    if isinstance(raw, str): return [raw.strip()] if raw.strip() else []
    return [str(x).strip() for x in raw if str(x or "").strip()] if isinstance(raw, list) else []


def make_contract_finding(rule: str, severity: str, rel: str, entity: str, message: str, remediation: str) -> dict[str, Any]:
    """Build a structured contract finding dict using the repo-guard contracts rule namespace."""
    return {
        "severity": severity, "category": "contracts", "rule_id": _RULE + rule, "cwe": "CWE-710",
        "message": message, "file": rel, "line": 1, "entity": entity, "confidence": 0.95,
        "remediation": remediation,
    }


def _empty_catalog(root_path: Path) -> dict[str, Any]:
    return {
        "root": str(root_path), "has_catalog": False, "catalog_files": [], "providers": {}, "consumers": {}, "findings": [], "passed": True,
        "entities": {"domains": [], "systems": [], "components": [], "apis": [], "locations": []},
        "summary": {"catalog_files": 0, "domains": 0, "systems": 0, "components": 0, "apis": 0, "locations": 0, "errors": 0, "warnings": 0},
    }


_validate_git_ref = _cp.validate_git_ref
_resolve_git_root = _cp.resolve_git_root
_git_ls_tree = _cp.git_ls_tree_names


def extract_tar_safely(tar_bytes: bytes, dest: Path) -> None:
    """Extract regular files from `git archive` tar bytes while blocking path traversal and links."""
    dest_resolved = dest.resolve()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            if _cp.is_unsafe_relative_ref(member.name, allow_parent=False):
                raise ValueError(f"Unsafe git archive member path: {member.name!r}")
            rel = PurePosixPath(member.name.replace("\\", "/"))
            if not rel.parts:
                raise ValueError(f"Unsafe git archive member path: {member.name!r}")
            target = (dest_resolved / Path(*rel.parts)).resolve()
            if target == dest_resolved or not target.is_relative_to(dest_resolved):
                raise ValueError(f"Git archive member escapes temp directory: {member.name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            extracted = tf.extractfile(member)
            if extracted is not None:
                target.write_bytes(extracted.read())


def _materialize_paths(git_root: Path, ref: str, paths: list[str], dest: Path, cache: set[str]) -> None:
    _cp.materialize_git_paths(git_root, ref, paths, dest, cache, extract_tar_safely)

def _norm_repo_rel(base_dir: str, rel_ref: str) -> str | None:
    if _cp.is_unsafe_relative_ref(rel_ref, allow_parent=True):
        return None
    norm_ref = rel_ref.replace("\\", "/")
    joined = posixpath.normpath(posixpath.join(base_dir, norm_ref)) if base_dir else posixpath.normpath(norm_ref)
    return None if (not joined or joined in (".", "..") or joined.startswith(("/", "../"))) else joined

def _glob_tracked(cat_dir: str, target: str, scope_prefix: str, tracked: set[str]) -> list[str]:
    if _cp.is_unsafe_relative_ref(target, allow_parent=False) or not (pattern := _norm_repo_rel(cat_dir, target)):
        return []
    return sorted(p for p in tracked if p.startswith(scope_prefix) and fnmatch.fnmatch(p, pattern))


def _resolve_location_tracked(cat_rel: str, raw: str, scope_prefix: str, tracked: set[str]) -> list[str]:
    if raw.startswith(("http://", "https://", "url:")) or not (target := raw.removeprefix("file:").strip()):
        return []
    cat_dir = posixpath.dirname(cat_rel)
    if any(ch in target for ch in ("*", "?", "[")):
        return _glob_tracked(cat_dir, target, scope_prefix, tracked)
    cand = _norm_repo_rel(cat_dir, target)
    return [cand] if cand and cand.startswith(scope_prefix) and cand in tracked else []


def _api_text_target(cat_rel: str, spec: dict[str, Any], tracked: set[str]) -> str | None:
    defn = spec.get("definition")
    if not isinstance(defn, dict) or "$text" not in defn:
        return None
    text_ref = str(defn.get("$text") or "").strip()
    spec_rel = _norm_repo_rel(posixpath.dirname(cat_rel), text_ref) if text_ref else None
    return spec_rel if spec_rel and spec_rel in tracked else None


def _scan_catalog_doc(cat_rel: str, doc: dict[str, Any], scope_prefix: str, tracked: set[str]) -> tuple[list[str], str | None]:
    kind, spec = str(doc.get("kind") or "").strip(), _as_dict(doc.get("spec"))
    if kind == "Location":
        locs = [m for raw in (_str_list(spec.get("target")) + _str_list(spec.get("targets"))) for m in _resolve_location_tracked(cat_rel, raw, scope_prefix, tracked)]
        return locs, None
    if kind == "API":
        return [], _api_text_target(cat_rel, spec, tracked)
    return [], None


def _extract_yaml_refs(cur_rel: str, fp: Path, tracked: set[str]) -> list[str]:
    try:
        doc = _cg.load_openapi_spec(fp)
    except (OSError, ValueError):
        return []
    raw_refs: list[str] = []
    _cp.collect_yaml_file_refs(doc, raw_refs)
    base_dir = posixpath.dirname(cur_rel)
    return [c for r in raw_refs if (c := _norm_repo_rel(base_dir, r)) and c in tracked]


def _resolve_proto_import(cur_dir: str, imp: str, tracked: set[str]) -> str | None:
    while True:
        cand = _norm_repo_rel(cur_dir, imp)
        if cand and cand in tracked:
            return cand
        if not cur_dir:
            return None
        cur_dir = posixpath.dirname(cur_dir)


def _extract_contract_refs(cur_rel: str, fp: Path, tracked: set[str]) -> list[str]:
    suffix = fp.suffix.lower()
    if suffix in (".yaml", ".yml", ".json"):
        return _extract_yaml_refs(cur_rel, fp, tracked)
    if suffix != ".proto":
        return []
    cleaned = _PROTO_COMMENT_RE.sub("", fp.read_text(encoding="utf-8", errors="replace"))
    cur_dir = posixpath.dirname(cur_rel)
    return [m for imp in _PROTO_IMPORT_RE.findall(cleaned) if (m := _resolve_proto_import(cur_dir, imp, tracked))]


def _materialize_transitive_refs(
    git_root: Path, ref: str, seeds: list[str], tracked: set[str], dest: Path, cache: set[str],
) -> None:
    queue: deque[str] = deque(seeds)
    scanned: set[str] = set()
    while queue and len(scanned) < 200:
        cur = queue.popleft()
        if cur in scanned:
            continue
        scanned.add(cur)
        fp = dest / cur
        if not fp.is_file():
            continue
        refs = [r for r in _extract_contract_refs(cur, fp, tracked) if r not in scanned]
        missing = [r for r in refs if not (dest / r).is_file()]
        if missing:
            _materialize_paths(git_root, ref, missing, dest, cache)
        queue.extend(refs)


def _archive_target_for_spec(cat_rel: str, spec_rel: str) -> str:
    cat_dir, spec_dir = posixpath.dirname(cat_rel), posixpath.dirname(spec_rel)
    if cat_dir and (spec_rel == cat_dir or spec_rel.startswith(cat_dir + "/")):
        return cat_dir
    return spec_dir or spec_rel


def _drain_unseen(queue: deque[str], seen: set[str]) -> list[str]:
    batch: list[str] = []
    while queue:
        item = queue.popleft()
        if item not in seen:
            seen.add(item)
            batch.append(item)
    return batch


def _load_catalog_docs_lenient(fp: Path, yaml_mod: Any) -> list[dict[str, Any]]:
    if yaml_mod is None or not fp.is_file():
        return []
    try:
        raw_docs = _cp.fast_yaml_load_all(fp.read_text(encoding="utf-8"), yaml_mod)
    except (OSError, getattr(yaml_mod, "YAMLError", ValueError), ValueError):
        return []
    return [doc for doc in raw_docs if isinstance(doc, dict)]


def _scan_materialized_catalog(
    dest: Path, cat_rel: str, scope_prefix: str, tracked: set[str], yaml_mod: Any,
) -> dict[str, list[Any]]:
    locs: list[str] = []
    specs: list[tuple[str, str]] = []
    for doc in _load_catalog_docs_lenient(dest / cat_rel, yaml_mod):
        doc_locs, spec_rel = _scan_catalog_doc(cat_rel, doc, scope_prefix, tracked)
        locs.extend(doc_locs)
        if spec_rel:
            specs.append((cat_rel, spec_rel))
    return {"locs": locs, "specs": specs}


def _collect_catalog_specs(
    mat: dict[str, Any], scope_prefix: str, seeds: list[str],
) -> list[tuple[str, str]]:
    yaml_mod, seen_cats, api_specs = _cg.import_yaml_module(), set(), []
    queue: deque[str] = deque(seeds)
    while batch := _drain_unseen(queue, seen_cats):
        _materialize_paths(mat["git_root"], mat["ref"], batch, mat["dest"], mat["cache"])
        for cat_rel in batch:
            found = _scan_materialized_catalog(mat["dest"], cat_rel, scope_prefix, mat["tracked"], yaml_mod)
            queue.extend(loc for loc in found["locs"] if loc not in seen_cats)
            api_specs.extend(found["specs"])
    return api_specs


def _materialize_catalog_at_ref(
    git_root: Path, scope_rel: str, ref: str, dest: Path, discover_fn: Callable[[Path], dict[str, Any]],
) -> tuple[dict[str, Any], set[str], set[str]]:
    tracked = _git_ls_tree(git_root, ref)
    scope_prefix = f"{scope_rel}/" if scope_rel else ""
    seeds = sorted(
        p for p in tracked
        if p.startswith(scope_prefix) and PurePosixPath(p).name in _CATALOG_NAMES and not _cp.is_ai_template_path(p)
    )
    cache: set[str] = set()
    if not seeds:
        return _empty_catalog(_scope_dir(dest, scope_rel)), tracked, cache
    mat = {"git_root": git_root, "ref": ref, "tracked": tracked, "dest": dest, "cache": cache}
    api_specs = _collect_catalog_specs(mat, scope_prefix, seeds)
    if api_specs:
        _materialize_paths(git_root, ref, [_archive_target_for_spec(c, s) for c, s in api_specs], dest, cache)
        _materialize_transitive_refs(git_root, ref, [s for _, s in api_specs], tracked, dest, cache)
    return discover_fn(_scope_dir(dest, scope_rel)), tracked, cache


def _contract_kind(api: dict[str, Any], def_path: str) -> str:
    api_type, p = str(api.get("type") or "").lower(), PurePosixPath(def_path)
    suffix = p.suffix.lower()
    if api_type in ("asyncapi", "events", "event") or (not api_type and "asyncapi" in p.name.lower()):
        return "asyncapi"
    if api_type in ("openapi", "rest", "http") or (not api_type and suffix in (".yaml", ".yml", ".json")):
        return "openapi"
    return "proto" if (api_type in ("grpc", "proto", "protobuf") or suffix == ".proto") else "other"


def _major_version(raw: Any) -> int:
    m = _SEMVER_MAJOR_RE.match(str(raw or ""))
    return int(m.group(1)) if m else -1
def _proto_version_label(text: str) -> tuple[str, int]:
    m = _PROTO_PKG_VER_RE.search(text)
    return (f"v{m.group(1)}", int(m.group(1))) if m else ("", -1)
def _base_api_record(api: dict[str, Any], status: str = "skipped") -> dict[str, Any]:
    return {"name": api["name"], "ref": api["ref"], "type": api.get("type") or "", "catalog_file": api["catalog_file"], "definition_path": api.get("definition_path"), "providers": list(api.get("providers") or []), "consumers": list(api.get("consumers") or []), "status": status, "engine": "none", "degraded": False, "tool_error": "", "old_version": "", "new_version": "", "major_bumped": False, "adr": "", "waived": False, "breaking_changes": [], "expired_sunsets": [], "passed": True}


def _diff_contract_pair(kind: str, old_file: Path, new_file: Path, bridge_policy: Any) -> dict[str, Any]:
    if kind == "openapi":
        old_spec, new_spec = _cg.load_openapi_spec(old_file), _cg.load_openapi_spec(new_file)
        old_v, new_v = str(_as_dict(old_spec.get("info")).get("version") or ""), str(_as_dict(new_spec.get("info")).get("version") or "")
        diff = _cg.diff_openapi_specs(old_spec, new_spec, bridge_policy=bridge_policy, old_path=old_file, new_path=new_file)
        old_m, new_m = _major_version(old_v), _major_version(new_v)
        return {"tool": "oasdiff", "diff": diff, "old_version": old_v, "new_version": new_v, "major_bumped": old_m >= 0 and new_m > old_m}
    if kind == "asyncapi":
        import asyncapi_guard as _ag
        old_spec, new_spec = _ag.load_asyncapi_spec(old_file), _ag.load_asyncapi_spec(new_file)
        old_v, new_v = str(_as_dict(old_spec.get("info")).get("version") or ""), str(_as_dict(new_spec.get("info")).get("version") or "")
        diff = _ag.diff_asyncapi_specs(old_spec, new_spec, bridge_policy=bridge_policy, old_path=old_file, new_path=new_file)
        old_m, new_m = _major_version(old_v), _major_version(new_v)
        return {"tool": str(diff.get("tool") or "asyncapi"), "diff": diff, "old_version": old_v, "new_version": new_v, "major_bumped": old_m >= 0 and new_m > old_m}
    old_txt, new_txt = old_file.read_text(encoding="utf-8"), new_file.read_text(encoding="utf-8")
    diff = _cg.diff_proto_schemas(old_txt, new_txt, bridge_policy=bridge_policy, old_path=old_file, new_path=new_file)
    old_v, old_m = _proto_version_label(old_txt)
    new_v, new_m = _proto_version_label(new_txt)
    return {"tool": "buf", "diff": diff, "old_version": old_v, "new_version": new_v, "major_bumped": old_m >= 0 and new_m > old_m}


def _missing_gov_req(api: dict[str, Any], info: dict[str, Any], adr: str, adr_valid: bool) -> str:
    missing: list[str] = []
    if not info["major_bumped"]:
        missing.append(f"MAJOR info.version bump ({info['old_version'] or '?'} -> {info['new_version'] or '?'})")
    if not adr:
        missing.append(f"'agent-os.dev/adr' annotation on API '{api['name']}'")
    elif not adr_valid:
        missing.append(f"existing ADR file for 'agent-os.dev/adr' ({adr!r})")
    return " and ".join(missing)


def _breaking_findings(api: dict[str, Any], info: dict[str, Any], adr: str, rel: str, adr_valid: bool = True) -> list[dict[str, Any]]:
    diff, consumers, req_note = info["diff"], list(api.get("consumers") or ()), _missing_gov_req(api, info, adr, adr_valid)
    remed = "Make the change backwards-compatible (expand -> migrate -> remove), or bump MAJOR version and add `agent-os.dev/adr` pointing to an existing ADR file."
    out: list[dict[str, Any]] = []
    for brk in list(diff.get("breaking_changes") or ()):
        f = make_contract_finding("breaking-change", "high", rel, api["name"], f"Breaking change on API `{api['name']}` without {req_note}: {brk.get('detail') or brk.get('kind')}", remed)
        f.update({"api": api["name"], "api_ref": api["ref"], "consumers": consumers, "kind": str(brk.get("kind") or ""), "engine": str(brk.get("engine") or diff.get("engine") or ""), "old_version": info["old_version"], "new_version": info["new_version"], "major_bumped": info["major_bumped"], "adr": adr})
        out.append(f)
    return out


def _degraded_finding(api: dict[str, Any], info: dict[str, Any], rel: str, allow_degraded: bool) -> dict[str, Any]:
    f = make_contract_finding("strict-tool-unavailable", "medium" if allow_degraded else "high", rel, api["name"], f"Required contract diff tool `{info['tool']}` did not run for API `{api['name']}` (degraded to built-in fallback).", f"Install `{info['tool']}` on PATH or fix spec parse errors so catalog contract diffs run in strict mode.")
    f.update({"api": api["name"], "tool": info["tool"], "degraded": True, "tool_error": str(info["diff"].get("tool_error") or "")})
    return f


def _governed_finding(api: dict[str, Any], info: dict[str, Any], adr: str, rel: str, count: int) -> dict[str, Any]:
    f = make_contract_finding("breaking-change-governed", "info", rel, api["name"], f"API `{api['name']}` has {count} breaking change(s) governed by MAJOR bump ({info['old_version']} -> {info['new_version']}) and ADR `{adr}`.", "Coordinate consumer migration according to the referenced ADR.")
    f.update({"api": api["name"], "consumers": list(api.get("consumers") or []), "adr": adr, "old_version": info["old_version"], "new_version": info["new_version"]})
    return f


def _governance_findings(
    api: dict[str, Any], info: dict[str, Any], adr: str, allow_degraded: bool, *, scope_root: Path | None = None,
) -> tuple[str, bool, list[dict[str, Any]]]:
    diff = info["diff"]
    degraded, breaks = bool(diff.get("degraded")), list(diff.get("breaking_changes") or ())
    rel = str(api.get("definition_path") or api.get("catalog_file") or "")
    findings = [_degraded_finding(api, info, rel, allow_degraded)] if degraded else []
    strict_fail = degraded and not allow_degraded
    if not breaks:
        return ("degraded" if strict_fail else "compatible"), False, findings
    if info["major_bumped"] and _cp.resolve_adr_file(adr, scope_root):
        findings.append(_governed_finding(api, info, adr, rel, len(breaks)))
        return ("degraded" if strict_fail else "breaking_governed"), True, findings
    findings.extend(_breaking_findings(api, info, adr, rel, adr_valid=_cp.resolve_adr_file(adr, scope_root)))
    return "breaking", False, findings


def _write_inline_spec(api: dict[str, Any], kind: str, tmp_dir: Path) -> Path:
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "_", api["ref"])
    fname = "schema.proto" if kind == "proto" else ("asyncapi.yaml" if kind == "asyncapi" else "openapi.yaml")
    target = tmp_dir / "__rg_inline__" / safe_id / fname
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(str(api.get("definition_inline") or ""), encoding="utf-8")
    return target


def _resolve_api_file(api: dict[str, Any], kind: str, scope_root: Path, inline_tmp: Path) -> Path | None:
    if api.get("definition_path"):
        cand = (scope_root / str(api["definition_path"])).resolve()
        return cand if cand.is_file() else None
    return _write_inline_spec(api, kind, inline_tmp) if api.get("definition_inline") else None


def _materialize_one_base_spec(git_rel: str, ctx: dict[str, Any], seed_rels: list[str] | None = None) -> Path | None:
    if git_rel not in ctx["base_tracked"]:
        return None
    initial = [_archive_target_for_spec(git_rel, git_rel)]
    if seed_rels:
        initial.extend(r for r in seed_rels if r != git_rel and r in ctx["base_tracked"])
    with ctx["mat_lock"]:
        _materialize_paths(ctx["git_root"], ctx["base"], initial, ctx["base_dir"], ctx["base_cache"])
        _materialize_transitive_refs(ctx["git_root"], ctx["base"], [git_rel], ctx["base_tracked"], ctx["base_dir"], ctx["base_cache"])
    cand = ctx["base_dir"] / git_rel
    return cand if cand.is_file() else None


def _resolve_base_file(api: dict[str, Any], base_api: dict[str, Any] | None, kind: str, ctx: dict[str, Any], new_file: Path) -> tuple[Path | None, Path, str | None]:
    if ctx.get("fast_unchanged_cats") and base_api is not None and api.get("definition_path") and base_api.get("definition_path") == api.get("definition_path"):
        unchanged, new_hash, dep_rels = _cp.inspect_worktree_api_closure(
            new_file, kind, ctx["git_root"], ctx["changed_paths"], base_tracked=ctx["base_tracked"],
        )
        if unchanged:
            return new_file, ctx["git_root"], new_hash or None
        git_rel = posixpath.join(ctx["scope_rel"], str(base_api["definition_path"])) if ctx["scope_rel"] else str(base_api["definition_path"])
        return _materialize_one_base_spec(git_rel, ctx, dep_rels), ctx["base_dir"], new_hash or None
    if base_api is not None:
        return _resolve_api_file(base_api, kind, ctx["base_scope_root"], ctx["base_dir"]), ctx["base_dir"], None
    if not api.get("definition_path"):
        return None, ctx["base_dir"], None
    git_rel = posixpath.join(ctx["scope_rel"], str(api["definition_path"])) if ctx["scope_rel"] else str(api["definition_path"])
    return _materialize_one_base_spec(git_rel, ctx), ctx["base_dir"], None


def _adr_annotation(api: dict[str, Any]) -> str:
    raw = _as_dict(api.get("annotations")).get("agent-os.dev/adr")
    return raw.strip() if isinstance(raw, str) else ""


def _build_api_diff_record(
    api: dict[str, Any], info: dict[str, Any], status: str, adr: str, waived: bool, findings: list[dict[str, Any]],
) -> dict[str, Any]:
    diff = info["diff"]
    return {
        **_base_api_record(api, status=status), "engine": str(diff.get("engine") or "builtin"),
        "degraded": bool(diff.get("degraded")), "tool_error": str(diff.get("tool_error") or ""),
        "old_version": info["old_version"], "new_version": info["new_version"], "major_bumped": info["major_bumped"],
        "adr": adr, "waived": waived, "breaking_changes": list(diff.get("breaking_changes") or []),
        "expired_sunsets": list(diff.get("expired_sunsets") or []),
        "passed": not any(f["severity"] in ("critical", "high") for f in findings),
    }


def _evaluate_one_api(api: dict[str, Any], ctx: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], tuple[dict[str, Any], Path, Path] | None]:
    kind = _contract_kind(api, str(api.get("definition_path") or ""))
    has_def = bool(api.get("definition_path") or api.get("definition_inline"))
    if kind == "other" or not has_def:
        return _base_api_record(api), [], None
    new_file = _resolve_api_file(api, kind, ctx["head_scope_root"], ctx["head_dir"])
    if new_file is None:
        return _base_api_record(api, status="added"), [], None
    old_file, old_anchor, new_hash = _resolve_base_file(api, ctx["base_by_ref"].get(api["ref"]), kind, ctx, new_file)
    if old_file is None:
        return _base_api_record(api, status="added"), [], None
    new_anchor = ctx["head_dir"] if ctx.get("head") else ctx["git_root"]
    pair_req = _cp.ContractPairRequest(kind, old_file, new_file, (old_anchor, new_anchor), ctx["bridge_policy"], new_hash)
    info, closure_changed = _cp.cached_diff_contract_pair(pair_req, _diff_contract_pair, tool_cache=ctx.get("tool_cache"))
    oa_pair = (api, old_file, new_file) if (kind == "openapi" and closure_changed) else None
    adr = _adr_annotation(api)
    status, waived, findings = _governance_findings(api, info, adr, ctx["allow_degraded"], scope_root=ctx["head_scope_root"])
    return _build_api_diff_record(api, info, status, adr, waived, findings), findings, oa_pair


def _removed_api_result(base_api: dict[str, Any], base: str) -> tuple[dict[str, Any], dict[str, Any]]:
    rel = str(base_api.get("definition_path") or base_api["catalog_file"])
    detail = f"API `{base_api['name']}` was removed from the catalog since {base}."
    rec = {
        **_base_api_record(base_api, status="removed"),
        "passed": False,
        "breaking_changes": [{"kind": "api_removed", "path": "*", "method": "*", "detail": detail, "engine": "catalog"}],
    }
    f = make_contract_finding("api-removed", "high", rel, base_api["name"], detail, "Restore the API or follow the expand -> migrate -> remove deprecation lifecycle before deleting it.")
    f.update({"api": base_api["name"], "api_ref": base_api["ref"], "consumers": list(base_api.get("consumers") or []), "kind": "api_removed", "engine": "catalog"})
    return rec, f


def _build_contract_summary(
    catalog: dict[str, Any], api_records: list[dict[str, Any]], findings: list[dict[str, Any]], integrity_errors: int,
) -> dict[str, int]:
    cs = catalog["summary"]
    return {
        "catalog_files": cs["catalog_files"], "domains": cs["domains"], "systems": cs["systems"],
        "components": cs["components"], "apis": cs["apis"], "apis_checked": len(api_records),
        "breaking_apis": sum(1 for a in api_records if a["status"] in ("breaking", "removed")),
        "governed_breaking_apis": sum(1 for a in api_records if a["status"] == "breaking_governed"),
        "degraded_apis": sum(1 for a in api_records if a.get("degraded")),
        "integrity_errors": integrity_errors,
        "high_findings": sum(1 for f in findings if f["severity"] in ("critical", "high")),
        "medium_findings": sum(1 for f in findings if f["severity"] == "medium"),
    }


def _diff_catalog_pair(
    head_catalog: dict[str, Any], base_catalog: dict[str, Any], ctx: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records, extra = [], []
    apis = list(head_catalog["entities"]["apis"])
    head_refs = {a["ref"] for a in apis}
    if len(apis) > 1:
        workers = min(len(apis), 8, max(2, os.cpu_count() or 2))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            evaluated = list(pool.map(lambda a: _evaluate_one_api(a, ctx), apis))
    else:
        evaluated = [_evaluate_one_api(a, ctx) for a in apis]
    for rec, api_findings, oa_pair in evaluated:
        records.append(rec)
        extra.extend(api_findings)
        if oa_pair is not None:
            ctx["openapi_pairs"].append(oa_pair)
    for base_api in base_catalog["entities"]["apis"]:
        if base_api["ref"] not in head_refs:
            rec, rem_f = _removed_api_result(base_api, ctx["base"])
            records.append(rec)
            extra.append(rem_f)
    return records, extra


def _run_boundaries(source_root: Path, head_cat: dict[str, Any], pairs: list[Any]) -> dict[str, Any]:
    import service_boundaries as _sb
    return _sb.analyze_service_boundaries(source_root, catalog=head_cat, openapi_diffs=pairs)


def _format_catalog_report(
    root_path: Path, head_catalog: dict[str, Any], api_records: list[dict[str, Any]],
    findings: list[dict[str, Any]], opts: dict[str, Any],
) -> dict[str, Any]:
    integrity_errors = sum(1 for f in head_catalog["findings"] if f["severity"] in ("critical", "high"))
    has_cat, bounds = bool(head_catalog["has_catalog"] or opts["base_has_cat"]), opts["boundaries"]
    summary = {**_build_contract_summary(head_catalog, api_records, findings, integrity_errors), "boundary_findings": len(bounds["findings"])}
    base, head = opts["base"], opts["head"]
    return {
        "root": str(root_path), "base": base or "", "head": head or ("WORKTREE" if base else ""),
        "has_catalog": has_cat, "strict_tools": bool(has_cat and base and not opts["allow_degraded"]),
        "degraded": summary["degraded_apis"] > 0, "catalog_files": head_catalog["catalog_files"],
        "summary": summary, "apis": api_records, "boundaries": bounds, "findings": findings,
        "passed": summary["high_findings"] == 0,
    }


def _scope_dir(base_dir: Path, scope_rel: str) -> Path:
    return base_dir / scope_rel if scope_rel else base_dir


def _head_service_dirs(head_cat: dict[str, Any], scope_rel: str, h_tracked: set[str]) -> list[str]:
    dirs: list[str] = []
    for c in head_cat["entities"]["components"]:
        cat_rel = posixpath.join(scope_rel, c["catalog_file"]) if scope_rel else c["catalog_file"]
        d = posixpath.dirname(cat_rel) or (posixpath.join(scope_rel, "services", c["name"]) if scope_rel else f"services/{c['name']}")
        if d and any(p.startswith(d + "/") for p in h_tracked):
            dirs.append(d)
    return dirs


def _load_head_catalog(git_root: Path, scope_rel: str, head: str | None, h_dir: Path, discover_fn: Callable[[Path], dict[str, Any]]) -> tuple[dict[str, Any], Path]:
    if head is None:
        return discover_fn(_scope_dir(git_root, scope_rel)), _scope_dir(git_root, scope_rel)
    head_cat, h_tracked, h_cache = _materialize_catalog_at_ref(git_root, scope_rel, head, h_dir, discover_fn)
    extra = _head_service_dirs(head_cat, scope_rel, h_tracked)
    adr_dir = posixpath.join(scope_rel, "docs/adr") if scope_rel else "docs/adr"
    if any(p.startswith(adr_dir + "/") for p in h_tracked):
        extra.append(adr_dir)
    extra.extend(r for a in head_cat["entities"]["apis"] if (v := _adr_annotation(a)) and (r := posixpath.join(scope_rel, v) if scope_rel else v) in h_tracked)
    if extra:
        _materialize_paths(git_root, head, extra, h_dir, h_cache)
    return head_cat, _scope_dir(h_dir, scope_rel)


def _run_git_diff(
    root_path: Path, discover_fn: Callable[[Path], dict[str, Any]], opts: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], bool]:
    git_root, base, head = _resolve_git_root(root_path), opts["base"], opts["head"]
    scope_rel = "" if root_path == git_root else root_path.relative_to(git_root).as_posix()
    with tempfile.TemporaryDirectory(prefix="rg-cat-base-") as b_tmp, tempfile.TemporaryDirectory(prefix="rg-cat-head-") as h_tmp:
        b_dir, h_dir = Path(b_tmp).resolve(), Path(h_tmp).resolve()
        if head is None:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                f_git = pool.submit(_cp.git_preflight_parallel, git_root, base, None)
                head_cat, head_scope = _load_head_catalog(git_root, scope_rel, None, h_dir, discover_fn)
                base_tracked, changed_paths = f_git.result()
        else:
            base_tracked, changed_paths = _cp.git_preflight_parallel(git_root, base, head)
            head_cat, head_scope = _load_head_catalog(git_root, scope_rel, head, h_dir, discover_fn)
        findings = list(head_cat["findings"])
        if base is None:
            opts["boundaries"] = _run_boundaries(head_scope, head_cat, [])
            return head_cat, [], findings + list(opts["boundaries"]["findings"]), False
        fast_unchanged = head is None and bool(head_cat["has_catalog"]) and _cp.catalogs_unchanged_vs_base(
            head_cat, scope_rel, base_tracked, changed_paths, _CATALOG_NAMES,
        )
        base_cat, base_tracked, base_cache = (head_cat, base_tracked, set()) if fast_unchanged else _materialize_catalog_at_ref(git_root, scope_rel, base, b_dir, discover_fn)
        base_has_cat = bool(base_cat["has_catalog"])
        if not (head_cat["has_catalog"] or base_has_cat):
            opts["boundaries"] = _run_boundaries(head_scope, head_cat, [])
            return head_cat, [], findings, False
        ctx = {
            "git_root": git_root, "scope_rel": scope_rel, "base": base, "head": head, "base_dir": b_dir, "head_dir": h_dir,
            "base_scope_root": _scope_dir(b_dir, scope_rel), "head_scope_root": head_scope,
            "base_by_ref": {a["ref"]: a for a in base_cat["entities"]["apis"]}, "base_tracked": base_tracked,
            "base_cache": base_cache, "openapi_pairs": [], "allow_degraded": opts["allow_degraded"],
            "bridge_policy": opts["bridge_policy"], "changed_paths": changed_paths,
            "fast_unchanged_cats": fast_unchanged, "mat_lock": threading.Lock(),
        }
        with _cp.ToolDiffCache() as tool_cache:
            ctx["tool_cache"] = tool_cache
            api_records, diff_findings = _diff_catalog_pair(head_cat, base_cat, ctx)
        opts["boundaries"] = _run_boundaries(head_scope, head_cat, ctx["openapi_pairs"])
        return head_cat, api_records, findings + diff_findings + list(opts["boundaries"]["findings"]), base_has_cat


def run_catalog_diff(
    root_path: Path, discover_fn: Callable[[Path], dict[str, Any]], *,
    base: str | None = None, head: str | None = None,
    allow_degraded: bool = False, bridge_policy: Any = None,
) -> dict[str, Any]:
    """Validate catalog integrity (at worktree or `head`) and optionally diff contracts against `base`."""
    root_path = Path(root_path).expanduser().resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(f"Catalog root directory does not exist: {root_path}")
    opts = {"base": base, "head": head, "allow_degraded": allow_degraded, "bridge_policy": bridge_policy, "base_has_cat": False}
    if base is None and head is None:
        head_cat = discover_fn(root_path)
        opts["boundaries"] = _run_boundaries(root_path, head_cat, [])
        return _format_catalog_report(root_path, head_cat, [], list(head_cat["findings"]) + list(opts["boundaries"]["findings"]), opts)
    head_cat, api_records, findings, base_has_cat = _run_git_diff(root_path, discover_fn, opts)
    opts["base_has_cat"] = base_has_cat
    return _format_catalog_report(root_path, head_cat, api_records, findings, opts)
