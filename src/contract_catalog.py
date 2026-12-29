#!/usr/bin/env python3
"""
contract_catalog — Backstage `catalog-info.yaml` discovery and contract integrity checks.

Discovers `Domain`, `System`, `Component`, `API`, and `Location` entities across a
repository, resolves `$text` contract definition links safely inside the workspace root,
and flags structural integrity errors (provided-but-unspecified APIs, consumed-but-missing
APIs, duplicate entity names, broken/escaping `$text` or `Location` references).
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import tarfile
import tempfile
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from typing import Any

import contract_guard as _cg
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


def _import_yaml() -> Any:
    """Return PyYAML, else the API-compatible PyYAML-ft (`yaml_ft`) fork, else None."""
    for mod_name in ("yaml", "yaml_ft"):
        try:
            return __import__(mod_name)
        except ImportError:
            continue
    return None


def _json_safe(value: Any) -> Any:
    """Recursively convert YAML-native dates and non-string keys into JSON-safe values."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value.isoformat() if isinstance(value, (date, datetime)) else value


def _finding(rule: str, severity: str, rel: str, entity: str, message: str, remediation: str) -> dict[str, Any]:
    return {
        "severity": severity, "category": "contracts", "rule_id": _RULE + rule, "cwe": "CWE-710",
        "message": message, "file": rel, "line": 1, "entity": entity, "confidence": 0.95,
        "remediation": remediation,
    }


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
    return [p.resolve() for p in found if p.name in _CATALOG_NAMES]


def has_catalog(root: Path | str) -> bool:
    """Return True if the workspace contains at least one `catalog-info.yaml`/`.yml` file."""
    return bool(_walk_catalog_files(Path(root).expanduser().resolve()))


def _load_yaml_docs(ctx: _ScanCtx, path: Path, rel: str) -> list[dict[str, Any]]:
    yaml_mod = _import_yaml()
    if yaml_mod is None:
        raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse catalog file: {rel}")
    try:
        loaded = list(yaml_mod.safe_load_all(path.read_text(encoding="utf-8")))
    except (OSError, getattr(yaml_mod, "YAMLError", ValueError), ValueError) as exc:
        ctx.findings.append(_finding("catalog-parse-error", "high", rel, "", f"Failed to parse catalog YAML `{rel}`: {exc}",
                                     "Fix YAML syntax errors in catalog-info.yaml."))
        return []
    docs: list[dict[str, Any]] = []
    for item in loaded:
        if item is None:
            continue
        if isinstance(item, dict):
            docs.append(_json_safe(item))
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
        if os.path.isabs(target) or ".." in Path(target).parts:
            ctx.findings.append(_finding("location-target-outside-root", "high", rel, name, f"Location `{name}` glob target `{target}` escapes repository root.", "Keep Location targets relative inside the repository root."))
            return
        ctx.queue.extend(m.resolve() for m in sorted(cat_dir.glob(target)) if m.resolve().is_relative_to(ctx.root) and m.is_file())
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
    ctx = _ScanCtx(root=root_path, queue=deque(_walk_catalog_files(root_path)))
    visited: set[Path] = set()
    loaded_rels: list[str] = []

    while ctx.queue:
        cat_file = ctx.queue.popleft()
        if cat_file in visited or not cat_file.is_relative_to(root_path):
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


_SEMVER_MAJOR_RE = re.compile(r"^\s*v?(\d+)(?:\.\d+){0,2}")
_PROTO_PKG_VER_RE = re.compile(r"^\s*package\s+[A-Za-z0-9_.]*\.v(\d+)\s*;", re.M)


def _validate_git_ref(git_root: Path, ref: str) -> None:
    if not ref or ref.startswith("-") or any(c.isspace() for c in ref):
        raise ValueError(f"Invalid git ref: {ref!r}")
    res = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=git_root, capture_output=True, text=True, timeout=30, check=False)
    if res.returncode != 0:
        raise ValueError(f"Unknown git ref {ref!r}")


def _resolve_git_root(root: Path) -> Path:
    res = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=root, capture_output=True, text=True, timeout=30, check=False)
    if res.returncode != 0 or not res.stdout.strip():
        raise ValueError(f"Directory is not inside a git repository: {root}")
    return Path(res.stdout.strip()).resolve()


def _git_path_exists(git_root: Path, ref: str, git_rel: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", f"{ref}:{git_rel}"], cwd=git_root, capture_output=True, timeout=30, check=False).returncode == 0


def _extract_tar_safely(tar_bytes: bytes, dest: Path) -> None:
    """Extract regular files from `git archive` tar bytes while blocking path traversal and links."""
    dest_resolved = dest.resolve()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            rel = PurePosixPath(member.name)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Unsafe git archive member path: {member.name!r}")
            target = (dest_resolved / Path(*rel.parts)).resolve()
            if not target.is_relative_to(dest_resolved):
                raise ValueError(f"Git archive member escapes temp directory: {member.name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            extracted = tf.extractfile(member)
            if extracted is not None:
                target.write_bytes(extracted.read())


def _materialize_dir(git_root: Path, ref: str, archive_dir: str, dest: Path, cache: set[str]) -> None:
    """Materialize `archive_dir` at git `ref` into `dest` via list-form `git archive` + `tarfile`."""
    if archive_dir in cache:
        return
    proc = subprocess.run(["git", "archive", "--format=tar", ref, "--", archive_dir], cwd=git_root, capture_output=True, timeout=60, check=False)
    if proc.returncode != 0:
        raise ValueError(f"git archive failed for {ref}:{archive_dir}: {proc.stderr.decode('utf-8', errors='replace').strip()[:300]}")
    _extract_tar_safely(proc.stdout, dest)
    cache.add(archive_dir)


def _archive_dir_for_api(api: dict[str, Any], root: Path, git_root: Path) -> tuple[str, str]:
    """Return `(git_rel_spec, git_rel_archive_dir)` so external `$ref`s and imports survive."""
    spec_abs, cat_abs = (root / str(api["definition_path"])).resolve(), (root / str(api["catalog_file"])).resolve()
    git_rel_spec = spec_abs.relative_to(git_root).as_posix()
    for parent in (cat_abs.parent, spec_abs.parent):
        if parent != git_root and parent.is_relative_to(git_root):
            return git_rel_spec, parent.relative_to(git_root).as_posix()
    return git_rel_spec, git_rel_spec


def _contract_kind(api: dict[str, Any], def_path: str) -> str:
    api_type, suffix = str(api.get("type") or "").lower(), PurePosixPath(def_path).suffix.lower()
    if api_type in ("openapi", "rest", "http") or (not api_type and suffix in (".yaml", ".yml", ".json")):
        return "openapi"
    return "proto" if (api_type in ("grpc", "proto", "protobuf") or suffix == ".proto") else "other"


def _major_version(raw: Any) -> int:
    m = _SEMVER_MAJOR_RE.match(str(raw or ""))
    return int(m.group(1)) if m else -1


def _proto_version_label(text: str) -> tuple[str, int]:
    m = _PROTO_PKG_VER_RE.search(text)
    return (f"v{m.group(1)}", int(m.group(1))) if m else ("", -1)


def _diff_contract_pair(kind: str, old_file: Path, new_file: Path, bridge_policy: Any) -> dict[str, Any]:
    """Run real-path OpenAPI or Protobuf diff and extract version strings + major-bump flag."""
    if kind == "openapi":
        old_spec, new_spec = _cg.load_openapi_spec(old_file), _cg.load_openapi_spec(new_file)
        old_v, new_v = str(_as_dict(old_spec.get("info")).get("version") or ""), str(_as_dict(new_spec.get("info")).get("version") or "")
        diff = _cg.diff_openapi_specs(old_spec, new_spec, bridge_policy=bridge_policy, old_path=old_file, new_path=new_file)
        old_m, new_m = _major_version(old_v), _major_version(new_v)
        return {"tool": "oasdiff", "diff": diff, "old_version": old_v, "new_version": new_v, "major_bumped": old_m >= 0 and new_m > old_m}
    old_txt, new_txt = old_file.read_text(encoding="utf-8"), new_file.read_text(encoding="utf-8")
    diff = _cg.diff_proto_schemas(old_txt, new_txt, bridge_policy=bridge_policy, old_path=old_file, new_path=new_file)
    old_v, old_m = _proto_version_label(old_txt)
    new_v, new_m = _proto_version_label(new_txt)
    return {"tool": "buf", "diff": diff, "old_version": old_v, "new_version": new_v, "major_bumped": old_m >= 0 and new_m > old_m}


def _breaking_findings(api: dict[str, Any], info: dict[str, Any], adr: str, rel: str) -> list[dict[str, Any]]:
    diff, consumers = info["diff"], list(api.get("consumers") or [])
    missing = ([] if info["major_bumped"] else [f"MAJOR info.version bump ({info['old_version'] or '?'} -> {info['new_version'] or '?'})"])
    if not adr:
        missing.append(f"'agent-os.dev/adr' annotation on API '{api['name']}'")
    req_note, out = " and ".join(missing), []
    for brk in list(diff.get("breaking_changes") or []):
        f = _finding("breaking-change", "high", rel, api["name"], f"Breaking change on API `{api['name']}` without {req_note}: {brk.get('detail') or brk.get('kind')}", "Make the change backwards-compatible (expand -> migrate -> remove), or bump MAJOR version and add `agent-os.dev/adr`.")
        f.update({"api": api["name"], "api_ref": api["ref"], "consumers": consumers, "kind": str(brk.get("kind") or ""), "engine": str(brk.get("engine") or diff.get("engine") or ""), "old_version": info["old_version"], "new_version": info["new_version"], "major_bumped": info["major_bumped"], "adr": adr})
        out.append(f)
    return out


def _degraded_finding(api: dict[str, Any], info: dict[str, Any], rel: str, allow_degraded: bool) -> dict[str, Any]:
    f = _finding("strict-tool-unavailable", "medium" if allow_degraded else "high", rel, api["name"], f"Required contract diff tool `{info['tool']}` did not run for API `{api['name']}` (degraded to built-in fallback).", f"Install `{info['tool']}` on PATH or fix spec parse errors so catalog contract diffs run in strict mode.")
    f.update({"api": api["name"], "tool": info["tool"], "degraded": True, "tool_error": str(info["diff"].get("tool_error") or "")})
    return f


def _governed_finding(api: dict[str, Any], info: dict[str, Any], adr: str, rel: str, count: int) -> dict[str, Any]:
    f = _finding("breaking-change-governed", "info", rel, api["name"], f"API `{api['name']}` has {count} breaking change(s) governed by MAJOR bump ({info['old_version']} -> {info['new_version']}) and ADR `{adr}`.", "Coordinate consumer migration according to the referenced ADR.")
    f.update({"api": api["name"], "consumers": list(api.get("consumers") or []), "adr": adr, "old_version": info["old_version"], "new_version": info["new_version"]})
    return f


def _governance_findings(api: dict[str, Any], info: dict[str, Any], adr: str, allow_degraded: bool) -> tuple[str, bool, list[dict[str, Any]]]:
    """Apply strict-tool and MAJOR+ADR governance rules to one API diff outcome."""
    degraded, breaks = bool(info["diff"].get("degraded")), list(info["diff"].get("breaking_changes") or [])
    rel, strict_fail = str(api.get("definition_path") or api.get("catalog_file") or ""), degraded and not allow_degraded
    findings = [_degraded_finding(api, info, rel, allow_degraded)] if degraded else []
    if breaks and info["major_bumped"] and adr:
        findings.append(_governed_finding(api, info, adr, rel, len(breaks)))
        return ("degraded" if strict_fail else "breaking_governed"), True, findings
    if breaks:
        findings.extend(_breaking_findings(api, info, adr, rel))
        return "breaking", False, findings
    return ("degraded" if strict_fail else "compatible"), False, findings


def _resolve_target_pair(api: dict[str, Any], diff_ctx: dict[str, Any]) -> tuple[Path, Path] | None:
    git_root, base_ref, head_ref = diff_ctx["git_root"], diff_ctx["base"], diff_ctx["head"]
    git_rel, arch_dir = _archive_dir_for_api(api, diff_ctx["root"], git_root)
    if not _git_path_exists(git_root, base_ref, git_rel):
        return None
    _materialize_dir(git_root, base_ref, arch_dir, diff_ctx["base_dir"], diff_ctx["base_cache"])
    old_file = diff_ctx["base_dir"] / git_rel
    if head_ref is None:
        return old_file, (diff_ctx["root"] / str(api["definition_path"])).resolve()
    if not _git_path_exists(git_root, head_ref, git_rel):
        return None
    _materialize_dir(git_root, head_ref, arch_dir, diff_ctx["head_dir"], diff_ctx["head_cache"])
    return old_file, diff_ctx["head_dir"] / git_rel


def _base_api_record(api: dict[str, Any], status: str = "skipped") -> dict[str, Any]:
    return {
        "name": api["name"], "ref": api["ref"], "type": api.get("type") or "",
        "catalog_file": api["catalog_file"], "definition_path": api.get("definition_path"),
        "providers": list(api.get("providers") or []), "consumers": list(api.get("consumers") or []),
        "status": status, "engine": "none", "degraded": False, "tool_error": "",
        "old_version": "", "new_version": "", "major_bumped": False, "adr": "",
        "waived": False, "breaking_changes": [], "expired_sunsets": [], "passed": True,
    }


def _evaluate_one_api(api: dict[str, Any], diff_ctx: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    def_path = api.get("definition_path")
    kind = _contract_kind(api, str(def_path)) if def_path else "other"
    if not def_path or kind == "other":
        return _base_api_record(api), []
    pair = _resolve_target_pair(api, diff_ctx)
    if pair is None:
        return _base_api_record(api, status="added"), []
    info = _diff_contract_pair(kind, pair[0], pair[1], diff_ctx["bridge_policy"])
    adr = str(_as_dict(api.get("annotations")).get("agent-os.dev/adr") or "").strip()
    status, waived, findings = _governance_findings(api, info, adr, diff_ctx["allow_degraded"])
    diff = info["diff"]
    rec = {
        **_base_api_record(api, status=status), "engine": str(diff.get("engine") or "builtin"),
        "degraded": bool(diff.get("degraded")), "tool_error": str(diff.get("tool_error") or ""),
        "old_version": info["old_version"], "new_version": info["new_version"], "major_bumped": info["major_bumped"],
        "adr": adr, "waived": waived, "breaking_changes": list(diff.get("breaking_changes") or []),
        "expired_sunsets": list(diff.get("expired_sunsets") or []),
        "passed": not any(f["severity"] in ("critical", "high") for f in findings),
    }
    return rec, findings


def _diff_catalog_apis(
    root_path: Path, catalog: dict[str, Any], base: str, head: str | None, allow_degraded: bool, bridge_policy: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    git_root = _resolve_git_root(root_path)
    _validate_git_ref(git_root, base)
    if head is not None:
        _validate_git_ref(git_root, head)
    if not catalog["has_catalog"]:
        return [], []
    records, extra_findings = [], []
    with tempfile.TemporaryDirectory(prefix="rg-cat-base-") as b_tmp, tempfile.TemporaryDirectory(prefix="rg-cat-head-") as h_tmp:
        diff_ctx = {
            "root": root_path, "git_root": git_root, "base": base, "head": head,
            "base_dir": Path(b_tmp), "head_dir": Path(h_tmp), "base_cache": set(), "head_cache": set(),
            "allow_degraded": allow_degraded, "bridge_policy": bridge_policy,
        }
        for api in catalog["entities"]["apis"]:
            rec, api_findings = _evaluate_one_api(api, diff_ctx)
            records.append(rec)
            extra_findings.extend(api_findings)
    return records, extra_findings


def _build_contract_summary(
    catalog: dict[str, Any], api_records: list[dict[str, Any]], findings: list[dict[str, Any]], integrity_errors: int,
) -> dict[str, int]:
    cs = catalog["summary"]
    return {
        "catalog_files": cs["catalog_files"], "domains": cs["domains"], "systems": cs["systems"],
        "components": cs["components"], "apis": cs["apis"], "apis_checked": len(api_records),
        "breaking_apis": sum(1 for a in api_records if a["status"] == "breaking"),
        "governed_breaking_apis": sum(1 for a in api_records if a["status"] == "breaking_governed"),
        "degraded_apis": sum(1 for a in api_records if a.get("degraded")),
        "integrity_errors": integrity_errors,
        "high_findings": sum(1 for f in findings if f["severity"] in ("critical", "high")),
        "medium_findings": sum(1 for f in findings if f["severity"] == "medium"),
    }


def check_catalog_contracts(
    root: Path | str, *, base: str | None = None, head: str | None = None,
    allow_degraded: bool = False, bridge_policy: Any = None,
) -> dict[str, Any]:
    """Discover catalog integrity and diff all cataloged contracts against git `base`."""
    root_path = Path(root).expanduser().resolve()
    catalog = discover_catalog(root_path)
    findings = list(catalog["findings"])
    integrity_errors = sum(1 for f in findings if f["severity"] in ("critical", "high"))
    api_records: list[dict[str, Any]] = []
    if base is not None:
        api_records, diff_findings = _diff_catalog_apis(root_path, catalog, base, head, allow_degraded, bridge_policy)
        findings.extend(diff_findings)
    summary = _build_contract_summary(catalog, api_records, findings, integrity_errors)
    return {
        "root": str(root_path), "base": base or "", "head": head or ("WORKTREE" if base else ""),
        "has_catalog": catalog["has_catalog"],
        "strict_tools": bool(catalog["has_catalog"] and base and not allow_degraded),
        "degraded": summary["degraded_apis"] > 0, "catalog_files": catalog["catalog_files"],
        "summary": summary, "apis": api_records, "findings": findings,
        "passed": summary["high_findings"] == 0,
    }
