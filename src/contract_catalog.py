#!/usr/bin/env python3
"""
contract_catalog — Backstage `catalog-info.yaml` discovery and contract integrity checks.

Discovers `Domain`, `System`, `Component`, `API`, and `Location` entities across a
repository, resolves `$text` contract definition links safely inside the workspace root,
and flags structural integrity errors (provided-but-unspecified APIs, consumed-but-missing
APIs, duplicate entity names, broken/escaping `$text` or `Location` references).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import contract_catalog_diff as _ccd
import contract_guard as _cg
import contract_perf as _cp
import gitignore_filter

_RULE = "repo-guard/contracts/"
_CATALOG_NAMES = frozenset({"catalog-info.yaml", "catalog-info.yml"})
_KIND_BUCKET = {
    "Domain": "domains", "System": "systems", "Component": "components",
    "API": "apis", "Location": "locations",
}
_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build",
    ".eggs", "site-packages", ".tox", "target", "vendor", ".next", ".pytest_cache", ".repo-guard",
}


@dataclass
class _ScanCtx:
    """Mutable discovery state shared across catalog ingestion helpers."""

    root: Path
    entities: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {bucket: [] for bucket in _KIND_BUCKET.values()},
    )
    findings: list[dict[str, Any]] = field(default_factory=list)
    seen_keys: dict[tuple[str, str, str], str] = field(default_factory=dict)
    queue: deque[Path] = field(default_factory=deque)


_finding = _ccd.make_contract_finding


def _normalize_ref(raw: Any, default_ns: str = "default") -> str:
    """Normalize a Backstage entity ref (`accounts-http`, `api:default/accounts-http`) to `ns/name`."""
    text = str(raw or "").strip()
    if ":" in text:
        text = text.split(":", 1)[1]
    if "/" in text:
        ns, name = text.split("/", 1)
        return f"{ns.strip() or default_ns}/{name.strip()}"
    return f"{default_ns}/{text}"


def _as_dict(raw: Any) -> dict[str, Any]:
    return raw if isinstance(raw, dict) else {}


def _str_list(raw: Any) -> list[str]:
    if isinstance(raw, str):
        return [raw.strip()] if raw.strip() else []
    return [str(x).strip() for x in raw if str(x or "").strip()] if isinstance(raw, list) else []


def _walk_catalog_files(root: Path) -> list[Path]:
    found = gitignore_filter.walk_files(
        root, extensions={".yaml", ".yml"}, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True,
    )
    out: list[Path] = []
    for p in found:
        if p.name not in _CATALOG_NAMES:
            continue
        res = p.resolve()
        if res.is_relative_to(root) and not _cp.is_ai_template_path(res.relative_to(root)):
            out.append(res)
    return out


def has_catalog(root: Path | str) -> bool:
    """Return True if the workspace contains at least one `catalog-info.yaml`/`.yml` file."""
    return bool(_walk_catalog_files(Path(root).expanduser().resolve()))


def _load_yaml_docs(ctx: _ScanCtx, path: Path, rel: str) -> list[dict[str, Any]]:
    yaml_mod = _cg.import_yaml_module()
    if yaml_mod is None:
        raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse catalog file: {rel}")
    try:
        loaded = _cp.fast_yaml_load_all(path.read_text(encoding="utf-8"), yaml_mod)
    except (OSError, getattr(yaml_mod, "YAMLError", ValueError), ValueError) as exc:
        ctx.findings.append(_finding("catalog-parse-error", "high", rel, "", f"Failed to parse catalog YAML `{rel}`: {exc}",
                                     "Fix YAML syntax errors in catalog-info.yaml."))
        return []
    docs: list[dict[str, Any]] = []
    for item in loaded:
        if item is None:
            continue
        if isinstance(item, dict):
            docs.append(_cg.json_safe(item))
        else:
            ctx.findings.append(_finding("invalid-entity", "high", rel, "", f"Catalog document in `{rel}` must be a YAML mapping.",
                                         "Define Backstage entities as YAML mappings with `kind`, `metadata`, and `spec`."))
    return docs


def _resolve_one_location(ctx: _ScanCtx, cat_dir: Path, rel: str, name: str, raw: str) -> None:
    if raw.startswith(("http://", "https://", "url:")):
        return
    target = raw.removeprefix("file:").strip()
    if not target:
        return
    if any(ch in target for ch in ("*", "?", "[")):
        if _cp.is_unsafe_relative_ref(target, allow_parent=False):
            ctx.findings.append(_finding("location-target-outside-root", "high", rel, name, f"Location `{name}` glob target `{target}` escapes repository root.", "Keep Location targets relative inside the repository root."))
            return
        ctx.queue.extend(m.resolve() for m in sorted(cat_dir.glob(target)) if m.resolve().is_relative_to(ctx.root) and m.is_file())
        return
    if _cp.is_unsafe_relative_ref(target, allow_parent=True):
        ctx.findings.append(_finding("location-target-outside-root", "high", rel, name, f"Location `{name}` target `{target}` escapes repository root.", "Keep Location targets relative inside the repository root."))
        return
    cand = (cat_dir / target).resolve()
    if not cand.is_relative_to(ctx.root):
        ctx.findings.append(_finding("location-target-outside-root", "high", rel, name, f"Location `{name}` target `{target}` escapes repository root.", "Keep Location targets inside the repository root."))
    elif not cand.is_file():
        ctx.findings.append(_finding("location-target-missing", "high", rel, name, f"Location `{name}` target `{target}` does not exist.", "Create the referenced catalog file or remove the stale Location target."))
    else:
        ctx.queue.append(cand)


def _resolve_api_definition(
    ctx: _ScanCtx, cat_file: Path, rel: str, name: str, spec: dict[str, Any],
) -> dict[str, str | None]:
    empty: dict[str, str | None] = {"definition_ref": None, "definition_path": None, "definition_inline": None}
    defn = spec.get("definition")
    if isinstance(defn, dict) and "$text" in defn:
        text_ref = str(defn.get("$text") or "").strip()
        if not text_ref:
            ctx.findings.append(_finding("api-definition-missing", "high", rel, name, f"API `{name}` has an empty `$text` definition reference.", "Point `spec.definition.$text` to an existing contract spec file."))
            return empty
        if _cp.is_unsafe_relative_ref(text_ref, allow_parent=True):
            ctx.findings.append(_finding("api-definition-outside-root", "high", rel, name, f"API `{name}` `$text` reference `{text_ref}` escapes repository root.", "Keep contract definition files inside the repository root."))
            return {**empty, "definition_ref": text_ref}
        cand = (cat_file.parent / text_ref).resolve()
        if not cand.is_relative_to(ctx.root):
            ctx.findings.append(_finding("api-definition-outside-root", "high", rel, name, f"API `{name}` `$text` reference `{text_ref}` escapes repository root.", "Keep contract definition files inside the repository root."))
            return {**empty, "definition_ref": text_ref}
        if not cand.is_file():
            ctx.findings.append(_finding("api-definition-missing", "high", rel, name, f"API `{name}` `$text` definition `{text_ref}` does not exist.", "Create the contract specification file referenced by `$text`."))
            return {**empty, "definition_ref": text_ref}
        return {**empty, "definition_ref": text_ref, "definition_path": cand.relative_to(ctx.root).as_posix()}
    if isinstance(defn, str) and defn.strip():
        return {**empty, "definition_inline": defn}
    ctx.findings.append(_finding("api-definition-missing", "high", rel, name, f"API `{name}` has no `spec.definition` contract specification.", "Add `spec.definition.$text` pointing to an OpenAPI, Protobuf, or AsyncAPI file."))
    return empty


def _enrich_component(base: dict[str, Any], spec: dict[str, Any]) -> None:
    ns = base["namespace"]
    base.update({
        "type": str(spec.get("type") or ""), "lifecycle": str(spec.get("lifecycle") or ""),
        "provides_apis": [_normalize_ref(r, ns) for r in _str_list(spec.get("providesApis"))],
        "consumes_apis": [_normalize_ref(r, ns) for r in _str_list(spec.get("consumesApis"))],
    })


def _enrich_entity(ctx: _ScanCtx, base: dict[str, Any], spec: dict[str, Any], cat_file: Path) -> None:
    kind, rel = base["kind"], base["catalog_file"]
    if kind == "Location":
        targets = _str_list(spec.get("target")) + _str_list(spec.get("targets"))
        base["targets"] = targets
        for raw in targets:
            _resolve_one_location(ctx, cat_file.parent, rel, base["name"], raw)
    elif kind == "Component":
        _enrich_component(base, spec)
    elif kind == "API":
        def_info = _resolve_api_definition(ctx, cat_file, rel, base["name"], spec)
        base.update({
            "type": str(spec.get("type") or "").lower(), "lifecycle": str(spec.get("lifecycle") or ""),
            **def_info, "providers": [], "consumers": [],
        })
    elif kind == "System":
        base["domain"] = str(spec.get("domain") or "")


def _ingest_doc(ctx: _ScanCtx, cat_file: Path, rel: str, doc: dict[str, Any]) -> None:
    kind = str(doc.get("kind") or "").strip()
    meta, spec = _as_dict(doc.get("metadata")), _as_dict(doc.get("spec"))
    name = str(meta.get("name") or "").strip()
    if kind not in _KIND_BUCKET or not name:
        ctx.findings.append(_finding(
            "invalid-entity", "high", rel, name,
            f"Catalog entry in `{rel}` requires supported `kind` and non-empty `metadata.name` (got kind={kind!r}).",
            "Use kind Domain, System, Component, API, or Location with `metadata.name`.",
        ))
        return
    ns = str(meta.get("namespace") or "default").strip() or "default"
    base: dict[str, Any] = {
        "kind": kind, "name": name, "namespace": ns, "ref": f"{ns}/{name}",
        "catalog_file": rel, "annotations": _as_dict(meta.get("annotations")),
        "owner": str(spec.get("owner") or ""), "system": str(spec.get("system") or ""),
    }
    _enrich_entity(ctx, base, spec, cat_file)
    key = (kind, ns, name)
    if key in ctx.seen_keys:
        ctx.findings.append(_finding(
            "duplicate-entity-name", "high", rel, name,
            f"Duplicate {kind} `{base['ref']}` in `{rel}` (already defined in `{ctx.seen_keys[key]}`).",
            f"Give each {kind} entity a unique `metadata.name` within its namespace.",
        ))
        return
    ctx.seen_keys[key] = rel
    ctx.entities[_KIND_BUCKET[kind]].append(base)


def _check_component_apis(
    comp: dict[str, Any], apis_by_ref: dict[str, dict[str, Any]],
    providers: dict[str, list[str]], consumers: dict[str, list[str]],
) -> list[dict[str, Any]]:
    cname, rel = comp["name"], comp["catalog_file"]
    findings: list[dict[str, Any]] = []
    for api_ref in comp["provides_apis"]:
        providers.setdefault(api_ref, []).append(cname)
        api = apis_by_ref.get(api_ref)
        if api is None or (not api.get("definition_path") and not api.get("definition_inline")):
            findings.append(_finding("provided-api-unspecified", "high", rel, cname, f"Component `{cname}` provides API `{api_ref}` which has no valid `kind: API` specification.", f"Declare a `kind: API` entity for `{api_ref}` with a valid `spec.definition`."))
    for api_ref in comp["consumes_apis"]:
        consumers.setdefault(api_ref, []).append(cname)
        if api_ref not in apis_by_ref:
            findings.append(_finding("consumed-api-missing", "high", rel, cname, f"Component `{cname}` consumes API `{api_ref}` which is missing from the catalog.", f"Add the missing `kind: API` definition for `{api_ref}` or fix `consumesApis`."))
    return findings


def _check_relations(ctx: _ScanCtx) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    apis_by_ref = {a["ref"]: a for a in ctx.entities["apis"]}
    providers: dict[str, list[str]] = {}
    consumers: dict[str, list[str]] = {}
    for comp in ctx.entities["components"]:
        ctx.findings.extend(_check_component_apis(comp, apis_by_ref, providers, consumers))
    for api_ref, api in apis_by_ref.items():
        api["providers"] = sorted(set(providers.get(api_ref, [])))
        api["consumers"] = sorted(set(consumers.get(api_ref, [])))
    return (
        {k: sorted(set(v)) for k, v in sorted(providers.items())},
        {k: sorted(set(v)) for k, v in sorted(consumers.items())},
    )


def discover_catalog(root: Path | str) -> dict[str, Any]:
    """Discover all `catalog-info.yaml` entities under `root` and run catalog integrity checks."""
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(f"Catalog root directory does not exist: {root_path}")
    ctx = _ScanCtx(root=root_path, queue=deque(_walk_catalog_files(root_path)))
    visited: set[Path] = set()
    loaded_rels: list[str] = []

    while ctx.queue:
        cat_file = ctx.queue.popleft()
        if cat_file in visited or not cat_file.is_relative_to(root_path):
            continue
        if _cp.is_ai_template_path(cat_file.relative_to(root_path)):
            continue
        visited.add(cat_file)
        rel = cat_file.relative_to(root_path).as_posix()
        loaded_rels.append(rel)
        for doc in _load_yaml_docs(ctx, cat_file, rel):
            _ingest_doc(ctx, cat_file, rel, doc)

    providers, consumers = _check_relations(ctx)
    errors = sum(1 for f in ctx.findings if f["severity"] in ("critical", "high"))
    warnings = sum(1 for f in ctx.findings if f["severity"] == "medium")
    return {
        "root": str(root_path), "has_catalog": bool(loaded_rels), "catalog_files": sorted(loaded_rels),
        "entities": ctx.entities, "providers": providers, "consumers": consumers, "findings": ctx.findings,
        "summary": {
            "catalog_files": len(loaded_rels), "domains": len(ctx.entities["domains"]),
            "systems": len(ctx.entities["systems"]), "components": len(ctx.entities["components"]),
            "apis": len(ctx.entities["apis"]), "locations": len(ctx.entities["locations"]),
            "errors": errors, "warnings": warnings,
        },
        "passed": errors == 0,
    }


_extract_tar_safely = _ccd.extract_tar_safely


def check_catalog_contracts(
    root: Path | str, *, base: str | None = None, head: str | None = None,
    allow_degraded: bool = False, bridge_policy: Any = None,
) -> dict[str, Any]:
    """Discover catalog integrity (at worktree or `head`) and diff contracts against git `base`."""
    return _ccd.run_catalog_diff(
        Path(root).expanduser().resolve(),
        discover_catalog,
        base=base,
        head=head,
        allow_degraded=allow_degraded,
        bridge_policy=bridge_policy,
    )
