#!/usr/bin/env python3
"""
contract_guard — Cross-Repo API Contract, Schema Lockstep & Impact Verification Engine.

Detects cross-repo breaking changes locally with zero mandatory SaaS/network dependencies:
  1. OpenAPI 3.x structural breaking-change & `x-sunset` expiration checks (optional `oasdiff`)
  2. Protobuf/gRPC breaking-change checks (optional `buf breaking`)
  3. Tricorder-style `LINT.IfChange` / `LINT.ThenChange(file)` tandem-edit verification
  4. Cross-repo SCIP symbol snapshot removal impact diffing
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import bridge_registry
import contract_perf as _cp

_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options"})
_PROTO_PKG_RE = re.compile(r"^\s*package\s+([A-Za-z0-9_.]+)\s*;", re.M)
_PROTO_MSG_HDR_RE = re.compile(r"\bmessage\s+([A-Za-z_]\w*)\s*\{")
_PROTO_LINE_COMMENT_RE = re.compile(r"//[^\n]*")
_PROTO_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_PROTO_FIELD_RE = re.compile(r"^(repeated|optional|required)?\s*(map\s*<[^>]+>|[A-Za-z0-9_.]+)\s+([A-Za-z_]\w*)\s*=\s*(\d+)(?:\s*\[[^\]]*\])?$")
_PROTO_ONEOF_RE = re.compile(r"\boneof\s+([A-Za-z_]\w*)\s*\{")
_PROTO_RPC_RE = re.compile(r"\brpc\s+([A-Za-z_]\w*)\s*\(\s*(stream\s+)?([A-Za-z0-9_.]+)\s*\)\s*returns\s*\(\s*(stream\s+)?([A-Za-z0-9_.]+)\s*\)")
_IF_CHANGE_RE = re.compile(r"LINT\.IfChange(?:\(([^)]*)\))?")
_THEN_CHANGE_RE = re.compile(r"LINT\.ThenChange\(([^)]+)\)")


def import_yaml_module() -> Any:
    """Return PyYAML, else the API-compatible PyYAML-ft (`yaml_ft`) fork, else None."""
    for mod_name in ("yaml", "yaml_ft"):
        try: return __import__(mod_name)
        except ImportError: continue
    return None
def json_safe(value: Any) -> Any:
    """Recursively convert YAML-native dates and non-string keys into JSON-safe values."""
    if isinstance(value, dict): return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, list): return [json_safe(v) for v in value]
    return value.isoformat() if isinstance(value, (date, datetime)) else value


def _load_yaml_text(raw: str, path: Path) -> Any:
    yaml_mod = import_yaml_module()
    if yaml_mod is None:
        raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse YAML OpenAPI file: {path.name}")
    try:
        return _cp.fast_yaml_load(raw, yaml_mod)
    except yaml_mod.YAMLError as exc:
        raise ValueError(f"Invalid YAML in OpenAPI file {path.name}: {exc}") from exc


def _parse_openapi_raw(raw: str, path: Path) -> dict[str, Any]:
    loaded = _load_yaml_text(raw, path) if path.suffix.lower() in (".yaml", ".yml") else json.loads(raw)
    return json_safe(loaded) if isinstance(loaded, dict) else {}


def load_openapi_spec(path: Path) -> dict[str, Any]:
    """Load an OpenAPI 3.x specification from JSON or YAML (`.yaml`/`.yml`) as JSON-safe data."""
    if path.suffix.lower() in (".yaml", ".yml") and import_yaml_module() is None:
        raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse YAML OpenAPI file: {path.name}")
    return _cp.load_spec_cached(path, "openapi", _parse_openapi_raw)


_RefCtx = tuple[dict[str, Any], Path | None]
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_SINGLETON_KINDS = frozenset({"removed_path", "removed_method", "request_body_became_required"})


_pointer_lookup = _cp.walk_json_pointer
resolve_ref_anchor = _cp.resolve_ref_anchor


def _load_external_ref(file_part: str, frag: str, base_dir: Path | None) -> tuple[Any, dict[str, Any], Path | None]:
    if base_dir is None:
        return {}, {}, None
    cand = _cp.safe_resolve_under(base_dir, file_part, allow_parent=True)
    if cand is None or not cand.is_file():
        return {}, {}, base_dir
    try:
        ext_doc = load_openapi_spec(cand)
    except (OSError, ValueError):
        return {}, {}, base_dir
    return (_pointer_lookup(ext_doc, frag) if frag else ext_doc), ext_doc, cand.parent


def _resolve_ref(node: Any, ctx: _RefCtx, seen: frozenset[str] = frozenset()) -> tuple[Any, _RefCtx]:
    """Resolve local `#/...` and safe relative external `$ref` objects with cycle protection."""
    if not isinstance(node, dict) or "$ref" not in node or len(seen) >= 12:
        return node, ctx
    ref = str(node.get("$ref") or "").strip()
    if not ref or ref in seen or ref.startswith(("http://", "https://")):
        return {}, ctx
    file_part, _, frag = ref.partition("#")
    if not file_part:
        return _resolve_ref(_pointer_lookup(ctx[0], frag), ctx, seen | {ref})
    target, ext_doc, ext_dir = _load_external_ref(file_part, frag, ctx[1])
    return _resolve_ref(target, (ext_doc, ext_dir), seen | {ref})


def _norm_openapi_types(schema: dict[str, Any]) -> tuple[str, ...]:
    raw = schema.get("type")
    out = {raw.strip().lower()} if (isinstance(raw, str) and raw.strip()) else ({str(t).strip().lower() for t in raw if str(t or "").strip()} if isinstance(raw, list) else set())
    if schema.get("nullable") is True and out:
        out.add("null")
    return tuple(sorted(out))


def _merge_type_map(dst: dict[str, tuple[str, ...]], src: dict[str, tuple[str, ...]]) -> None:
    for k, v in src.items():
        if v or k not in dst:
            dst[k] = v


def _collect_schema_props(resolved: dict[str, Any], rctx: _RefCtx, prefix: str, seen: frozenset[str], fields: dict[str, tuple[str, ...]], req: set[str]) -> None:
    props = resolved.get("properties")
    if isinstance(props, dict):
        for k, sub in props.items():
            fp = f"{prefix}.{k}" if prefix else str(k)
            pf, pr = _schema_field_types(sub, rctx, fp, seen | {f"p:{fp}"})
            fields.setdefault(fp, ()); _merge_type_map(fields, pf); req.update(pr)


def _collect_schema_composites(resolved: dict[str, Any], rctx: _RefCtx, prefix: str, seen: frozenset[str], fields: dict[str, tuple[str, ...]], req: set[str]) -> None:
    if isinstance(resolved.get("items"), dict):
        ip, ir = _schema_field_types(resolved["items"], rctx, prefix, seen | {f"i:{prefix}"})
        _merge_type_map(fields, ip); req.update(ir)
    for kw in ("allOf", "oneOf", "anyOf"):
        subs = resolved.get(kw)
        if not isinstance(subs, list):
            continue
        for idx, sub in enumerate(subs):
            sp, sr = _schema_field_types(sub, rctx, prefix, seen | {f"{kw}:{prefix}:{idx}"})
            _merge_type_map(fields, sp)
            if kw == "allOf":
                req.update(sr)


def _schema_field_types(schema: Any, ctx: _RefCtx, prefix: str = "", seen: frozenset[str] = frozenset()) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    resolved, rctx = _resolve_ref(schema, ctx, seen)
    if not isinstance(resolved, dict) or len(seen) >= 12:
        return {}, set()
    fields: dict[str, tuple[str, ...]] = {prefix: _norm_openapi_types(resolved)} if prefix else {}
    req = {f"{prefix}.{r}" if prefix else str(r) for r in (resolved.get("required") or []) if r}
    _collect_schema_props(resolved, rctx, prefix, seen, fields, req)
    _collect_schema_composites(resolved, rctx, prefix, seen, fields, req)
    return fields, req


def _req_params(op: dict[str, Any], ctx: _RefCtx, path_params: list[Any]) -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for raw_p in [*path_params, *(op.get("parameters") or [])]:
        p, _ = _resolve_ref(raw_p, ctx)
        if isinstance(p, dict) and p.get("required") and p.get("name"):
            out.add((str(p.get("in") or "query"), str(p["name"])))
    return out


def _resp_schemas_by_status(op: dict[str, Any], ctx: _RefCtx) -> dict[str, dict[str, tuple[str, ...]]]:
    by_status: dict[str, dict[str, tuple[str, ...]]] = {}
    for st, raw_resp in (op.get("responses") or {}).items():
        resp, rctx = _resolve_ref(raw_resp, ctx)
        if not isinstance(resp, dict):
            continue
        bucket = by_status.setdefault(str(st), {})
        for media in (resp.get("content") or {}).values():
            if isinstance(media, dict) and media.get("schema"):
                _merge_type_map(bucket, _schema_field_types(media["schema"], rctx)[0])
    return by_status


def _req_body_info(op: dict[str, Any], ctx: _RefCtx) -> tuple[bool, dict[str, tuple[dict[str, tuple[str, ...]], set[str]]]]:
    rb, rctx = _resolve_ref(op.get("requestBody"), ctx)
    if not isinstance(rb, dict):
        return False, {}
    return bool(rb.get("required")), {
        str(mt): _schema_field_types(m.get("schema"), rctx) for mt, m in (rb.get("content") or {}).items() if isinstance(m, dict)
    }


def _diff_request_body(
    path_key: str, method: str,
    old_rb: tuple[bool, dict[str, tuple[dict[str, tuple[str, ...]], set[str]]]],
    new_rb: tuple[bool, dict[str, tuple[dict[str, tuple[str, ...]], set[str]]]],
) -> list[dict[str, Any]]:
    breaks = [{"kind": "request_body_became_required", "path": path_key, "method": method, "detail": "Request body became required."}] if (not old_rb[0] and new_rb[0]) else []
    breaks.extend({"kind": "removed_request_media_type", "path": path_key, "method": method, "detail": f"Removed request body media type `{mt}`."} for mt in sorted(set(old_rb[1]) - set(new_rb[1])))
    for mt in sorted(set(old_rb[1]) & set(new_rb[1])):
        (of, oreq), (nf, nreq) = old_rb[1][mt], new_rb[1][mt]
        breaks.extend({"kind": "added_required_request_field", "path": path_key, "method": method, "detail": f"Added required request body field `{fld}` ({mt})."} for fld in sorted(nreq - oreq))
        for fld in sorted(set(of) & set(nf)):
            if of[fld] and nf[fld] and not set(of[fld]).issubset(set(nf[fld])):
                breaks.append({"kind": "narrowed_request_field_type", "path": path_key, "method": method, "detail": f"Narrowed request field `{fld}` type ({mt}): `{','.join(of[fld])}` -> `{','.join(nf[fld])}`."})
    return breaks


def _diff_openapi_operation(
    path_key: str, method: str,
    old_bundle: tuple[dict[str, Any], _RefCtx, list[Any]],
    new_bundle: tuple[dict[str, Any], _RefCtx, list[Any]],
) -> list[dict[str, Any]]:
    old_op, old_ctx, old_pp = old_bundle
    new_op, new_ctx, new_pp = new_bundle
    breaks = [{"kind": "added_required_param", "path": path_key, "method": method, "detail": f"Added required {loc} parameter `{pname}`."} for loc, pname in sorted(_req_params(new_op, new_ctx, new_pp) - _req_params(old_op, old_ctx, old_pp))]
    old_resps, new_resps = _resp_schemas_by_status(old_op, old_ctx), _resp_schemas_by_status(new_op, new_ctx)
    for st in sorted(set(old_resps) & set(new_resps)):
        of, nf = old_resps[st], new_resps[st]
        for fld in sorted(set(of) - set(nf)):
            breaks.append({"kind": "removed_response_field", "path": path_key, "method": method, "detail": f"Removed response property `{fld}` (status {st})."})
        for fld in sorted(set(of) & set(nf)):
            if of[fld] and nf[fld] and of[fld] != nf[fld]:
                breaks.append({"kind": "incompatible_response_field_type", "path": path_key, "method": method, "detail": f"Incompatible response property `{fld}` type (status {st}): `{','.join(of[fld])}` -> `{','.join(nf[fld])}`."})
    breaks.extend(_diff_request_body(path_key, method, _req_body_info(old_op, old_ctx), _req_body_info(new_op, new_ctx)))
    return breaks


def check_sunset_expiry(new_paths: dict[str, Any], today_iso: str) -> list[dict[str, Any]]:
    expired: list[dict[str, Any]] = []
    for path_key, item in new_paths.items():
        if not isinstance(item, dict):
            continue
        for method, op in item.items():
            if method.lower() not in _HTTP_METHODS or not isinstance(op, dict):
                continue
            sunset = str(op.get("x-sunset") or "").strip()
            if sunset and sunset[:10] < today_iso[:10]:
                expired.append({"path": path_key, "method": method.lower(), "x_sunset": sunset, "today": today_iso})
    return expired


def _diff_openapi_path(
    path_key: str, old_item: Any, new_item: Any, old_ctx: _RefCtx, new_ctx: _RefCtx,
) -> list[dict[str, Any]]:
    old_map, old_rctx = _resolve_ref(old_item, old_ctx)
    new_raw, new_rctx = _resolve_ref(new_item, new_ctx)
    if not isinstance(old_map, dict):
        return []
    new_map = new_raw if isinstance(new_raw, dict) else {}
    old_pp, new_pp, breaks = list(old_map.get("parameters") or []), list(new_map.get("parameters") or []), []
    for method, old_op in old_map.items():
        m_low = method.lower()
        if m_low not in _HTTP_METHODS or not isinstance(old_op, dict):
            continue
        new_op = new_map.get(method) or new_map.get(m_low)
        if not isinstance(new_op, dict):
            breaks.append({"kind": "removed_method", "path": path_key, "method": m_low, "detail": f"Removed `{m_low.upper()} {path_key}`."})
        else:
            breaks.extend(_diff_openapi_operation(path_key, m_low, (old_op, old_rctx, old_pp), (new_op, new_rctx, new_pp)))
    return breaks


_OASDIFF_CANONICAL_KIND = {
    raw_id: canon
    for canon, raw_ids in (
        ("removed_path", ("endpoint-path-removed", "api-path-removed", "api-path-removed-without-deprecation", "api-path-removed-before-sunset")),
        ("removed_method", ("endpoint-method-removed", "api-removed-without-deprecation", "api-removed-before-sunset")),
        ("added_required_param", ("request-parameter-became-required", "request-header-property-became-required", "new-required-request-header-property", "new-required-request-parameter", "new-required-request-default-parameter-to-existing-path")),
        ("request_body_became_required", ("request-body-became-required", "request-body-added-required")),
        ("added_required_request_field", ("request-property-became-required", "new-required-request-property", "new-required-request-property-with-default")),
        ("removed_request_media_type", ("request-media-type-removed", "request-body-media-type-removed")),
        ("removed_response_field", ("response-property-removed", "response-required-property-removed", "response-required-property-removed-before-sunset")),
    )
    for raw_id in raw_ids
}


def _parse_oasdiff_items(stdout: str) -> list[dict[str, Any]]:
    try:
        items = json.loads(stdout or "[]")
    except ValueError:
        return []
    if not isinstance(items, list):
        return []
    return [
        {"kind": str(it.get("id") or "oasdiff_breaking"), "path": str(it.get("path") or "*"), "method": str(it.get("operation") or "*").lower(), "detail": str(it.get("text") or "Breaking OpenAPI change detected by oasdiff."), "engine": "oasdiff"}
        for it in items if isinstance(it, dict)
    ]


def _exec_oasdiff(
    old_spec: dict[str, Any], new_spec: dict[str, Any], timeout: int, old_path: Path | None, new_path: Path | None,
) -> bridge_registry.CliRunOutcome:
    if old_path and new_path and old_path.is_file() and new_path.is_file():
        return bridge_registry.run_cli_tool("oasdiff", ["breaking", str(old_path), str(new_path), "--format", "json"], timeout=timeout)
    with tempfile.TemporaryDirectory(prefix="rg-oasdiff-") as tmp:
        old_p, new_p = Path(tmp) / "old.json", Path(tmp) / "new.json"
        old_p.write_text(json.dumps(old_spec), encoding="utf-8"); new_p.write_text(json.dumps(new_spec), encoding="utf-8")
        return bridge_registry.run_cli_tool("oasdiff", ["breaking", str(old_p), str(new_p), "--format", "json"], timeout=timeout)


def _run_oasdiff_breaking(
    old_spec: dict[str, Any], new_spec: dict[str, Any], policy: bridge_registry.BridgePolicy | None = None,
    *, old_path: Path | None = None, new_path: Path | None = None,
) -> bridge_registry.BridgeResult:
    """Invoke optional `oasdiff breaking` on real paths (or temp JSON) via `bridge_registry`."""
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy()
    if not bridge_registry.should_run_bridge(eff_policy, "oasdiff"):
        return bridge_registry.BridgeResult(tool="oasdiff", domain="contracts", available=bool(shutil.which("oasdiff")), mode="skipped")
    run = _exec_oasdiff(old_spec, new_spec, bridge_registry.bridge_timeout(eff_policy, "oasdiff", fallback=15), old_path, new_path)
    if not run.available or run.error:
        return bridge_registry.BridgeResult(tool="oasdiff", domain="contracts", available=run.available, mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error)
    if run.returncode != 0 and not (run.stdout or "").strip().startswith("["):
        err = (run.stderr or f"oasdiff exited with code {run.returncode}").strip()[:300]
        return bridge_registry.BridgeResult(tool="oasdiff", domain="contracts", available=True, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=err)
    return bridge_registry.BridgeResult(tool="oasdiff", domain="contracts", available=True, used=True, mode="oss", findings=_parse_oasdiff_items(run.stdout), elapsed_ms=run.elapsed_ms)


def _item_sig(item: dict[str, Any], kind: str) -> tuple[str, str, str, str]:
    return (str(item.get("path") or "*"), str(item.get("method") or "*").lower(), kind, str(item.get("detail") or ""))


def _is_covered_by_external(sig: tuple[str, str, str, str], ext_covered: dict[tuple[str, str, str], set[str]]) -> bool:
    tokens = ext_covered.get(sig[:3])
    if tokens is None:
        return False
    return sig[2] in _SINGLETON_KINDS or bool(tokens & set(_BACKTICK_RE.findall(sig[3])))


def _merge_openapi_breaks(
    external: list[dict[str, Any]], builtin: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Union `oasdiff` (primary) and built-in OpenAPI breaking changes without dropping distinct findings."""
    merged: list[dict[str, Any]] = []
    seen_exact: set[tuple[str, str, str, str]] = set()
    ext_covered: dict[tuple[str, str, str], set[str]] = {}
    for item in external:
        raw_kind = str(item.get("kind") or "")
        canon = _OASDIFF_CANONICAL_KIND.get(raw_kind, raw_kind)
        sig = _item_sig(item, canon)
        ext_covered.setdefault(sig[:3], set()).update(_BACKTICK_RE.findall(sig[3]))
        if sig not in seen_exact:
            seen_exact.add(sig)
            merged.append({**item, "kind": canon, **({"oasdiff_id": raw_kind} if canon != raw_kind else {})})
    for item in builtin:
        sig = _item_sig(item, str(item.get("kind") or ""))
        if not _is_covered_by_external(sig, ext_covered) and sig not in seen_exact:
            seen_exact.add(sig)
            merged.append({**item, "engine": "builtin"})
    return merged


def diff_openapi_specs(
    old_spec: dict[str, Any], new_spec: dict[str, Any], *,
    now_iso: str = "", bridge_policy: bridge_registry.BridgePolicy | None = None,
    old_path: Path | None = None, new_path: Path | None = None,
) -> dict[str, Any]:
    """Compare two OpenAPI 3.x specs for breaking changes and expired `x-sunset` endpoints."""
    today = now_iso or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    old_paths = old_spec.get("paths") if isinstance(old_spec.get("paths"), dict) else {}
    new_paths = new_spec.get("paths") if isinstance(new_spec.get("paths"), dict) else {}
    old_ctx: _RefCtx = (old_spec, old_path.parent if old_path else None)
    new_ctx: _RefCtx = (new_spec, new_path.parent if new_path else None)
    builtin_breaks: list[dict[str, Any]] = []
    for path_key, old_item in old_paths.items():
        if path_key not in new_paths:
            builtin_breaks.append({"kind": "removed_path", "path": path_key, "method": "*", "detail": f"Removed endpoint `{path_key}`."})
        else:
            builtin_breaks.extend(_diff_openapi_path(path_key, old_item, new_paths.get(path_key), old_ctx, new_ctx))
    oas_res = _run_oasdiff_breaking(old_spec, new_spec, policy=bridge_policy, old_path=old_path, new_path=new_path)
    breaks = _merge_openapi_breaks(oas_res.findings, builtin_breaks)
    return {
        "passed": len(breaks) == 0, "oasdiff_available": oas_res.available, "oasdiff_used": oas_res.used,
        "engine": "oasdiff" if oas_res.used else "builtin", "degraded": not oas_res.used, "tool_error": oas_res.error,
        "breaking_changes": breaks, "expired_sunsets": check_sunset_expiry(new_paths, today),
    }


def _strip_nested_braces(body: str) -> str:
    out, depth = [], 0
    for ch in body:
        if ch == "{": depth += 1
        elif ch == "}": depth = max(0, depth - 1)
        elif depth == 0: out.append(ch)
    return "".join(out)


def _iter_proto_messages(cleaned: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for m in _PROTO_MSG_HDR_RE.finditer(cleaned):
        depth, start, end = 1, m.end(), m.end()
        while end < len(cleaned) and depth > 0:
            depth += (cleaned[end] == "{") - (cleaned[end] == "}")
            end += 1
        out.append((m.group(1), cleaned[start : max(start, end - 1)]))
    return out


def _extract_proto_oneofs(body: str) -> tuple[str, list[tuple[str, str]]]:
    """Pull `oneof <name> { ... }` bodies out before stripping nested `message`/`enum` blocks."""
    oneofs: list[tuple[str, str]] = []
    out, pos = [], 0
    for m in _PROTO_ONEOF_RE.finditer(body):
        if m.start() < pos:
            continue
        depth, end = 1, m.end()
        while end < len(body) and depth > 0:
            depth += (body[end] == "{") - (body[end] == "}")
            end += 1
        out.append(body[pos : m.start()])
        oneofs.append((m.group(1), body[m.end() : max(m.end(), end - 1)]))
        pos = end
    out.append(body[pos:])
    return "".join(out), oneofs


def _parse_proto_fields(stmts_text: str, fields: dict[int, tuple[str, str]], oneof_tag: str = "") -> None:
    for stmt in stmts_text.split(";"):
        fm = _PROTO_FIELD_RE.match(" ".join(stmt.split()))
        if fm:
            qual = f"{oneof_tag} {fm.group(1) or ''}".strip()
            ftype = re.sub(r"\s+", "", fm.group(2))
            fields[int(fm.group(4))] = (f"{qual} {ftype}".strip(), fm.group(3))


def _parse_proto(text: str) -> dict[str, Any]:
    cleaned = _PROTO_LINE_COMMENT_RE.sub("", _PROTO_BLOCK_COMMENT_RE.sub("", text))
    pkg_m = _PROTO_PKG_RE.search(cleaned)
    messages: dict[str, dict[int, tuple[str, str]]] = {}
    for mname, raw_body in _iter_proto_messages(cleaned):
        fields: dict[int, tuple[str, str]] = {}
        without_oneofs, oneofs = _extract_proto_oneofs(raw_body)
        _parse_proto_fields(_strip_nested_braces(without_oneofs), fields)
        for oname, obody in oneofs:
            _parse_proto_fields(_strip_nested_braces(obody), fields, f"oneof:{oname}")
        messages[mname] = fields
    rpcs = {
        m.group(1): (f"{(m.group(2) or '').strip()} {m.group(3)}".strip(), f"{(m.group(4) or '').strip()} {m.group(5)}".strip())
        for m in _PROTO_RPC_RE.finditer(cleaned)
    }
    return {"package": pkg_m.group(1) if pkg_m else "", "messages": messages, "rpcs": rpcs}


def _diff_proto_messages(old_msgs: dict[str, dict[int, tuple[str, str]]], new_msgs: dict[str, dict[int, tuple[str, str]]]) -> list[dict[str, Any]]:
    breaks: list[dict[str, Any]] = []
    for mname, old_fields in old_msgs.items():
        if mname not in new_msgs:
            breaks.append({"kind": "removed_message", "symbol": mname, "detail": f"Removed protobuf message `{mname}`."})
            continue
        new_fields = new_msgs[mname]
        for num, (ftype, fname) in old_fields.items():
            if num not in new_fields:
                breaks.append({"kind": "removed_field", "symbol": f"{mname}.{fname}", "detail": f"Removed field #{num} `{fname}`."})
            elif new_fields[num][0] != ftype:
                breaks.append({"kind": "field_type_changed", "symbol": f"{mname}.{fname}", "detail": f"Field #{num} type changed `{ftype}` -> `{new_fields[num][0]}`."})
    return breaks


def _parse_buf_ndjson(stdout: str) -> tuple[list[dict[str, Any]], list[str]]:
    out, compile_errs = [], []
    for raw in (stdout or "").splitlines():
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(ev, dict) or not ev.get("message"):
            continue
        ev_type = str(ev.get("type") or "buf_breaking")
        if ev_type.upper() == "COMPILE":
            compile_errs.append(str(ev["message"]))
        else:
            out.append({"kind": ev_type, "symbol": str(ev.get("path") or "schema.proto"), "detail": str(ev["message"]), "engine": "buf"})
    return out, compile_errs


def _find_buf_root(path: Path) -> Path:
    cur = path.resolve() if path.is_dir() else path.resolve().parent
    for _ in range(8):
        if (cur / "buf.yaml").is_file() or (cur / "buf.yml").is_file():
            return cur
        if (cur / ".git").exists() or cur.parent == cur:
            break
        cur = cur.parent
    return path if path.is_dir() else path.parent


def _exec_buf(
    old_text: str, new_text: str, timeout: int, old_path: Path | None, new_path: Path | None,
) -> bridge_registry.CliRunOutcome:
    same_dir = bool(old_path and new_path and old_path.is_file() and new_path.is_file() and old_path.parent.resolve() == new_path.parent.resolve())
    if old_path and new_path and old_path.exists() and new_path.exists() and not same_dir:
        old_d, new_d = _find_buf_root(old_path), _find_buf_root(new_path)
        return bridge_registry.run_cli_tool("buf", ["breaking", str(new_d), "--against", str(old_d), "--error-format", "json"], timeout=timeout)
    with tempfile.TemporaryDirectory(prefix="rg-buf-") as tmp:
        old_d, new_d = Path(tmp) / "old", Path(tmp) / "new"
        old_d.mkdir(); new_d.mkdir()
        fname = new_path.name if (new_path and new_path.suffix == ".proto") else "schema.proto"
        (old_d / fname).write_text(old_text, encoding="utf-8")
        (new_d / fname).write_text(new_text, encoding="utf-8")
        return bridge_registry.run_cli_tool("buf", ["breaking", str(new_d), "--against", str(old_d), "--error-format", "json"], timeout=timeout)


def _run_buf_breaking(
    old_text: str, new_text: str, policy: bridge_registry.BridgePolicy | None = None,
    *, old_path: Path | None = None, new_path: Path | None = None,
) -> bridge_registry.BridgeResult:
    """Invoke optional `buf breaking` on real proto dirs (or temp dir) via `bridge_registry`."""
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy()
    if not bridge_registry.should_run_bridge(eff_policy, "buf"):
        return bridge_registry.BridgeResult(tool="buf", domain="contracts", available=bool(shutil.which("buf")), mode="skipped")
    run = _exec_buf(old_text, new_text, bridge_registry.bridge_timeout(eff_policy, "buf", fallback=15), old_path, new_path)
    if not run.available or run.error:
        return bridge_registry.BridgeResult(tool="buf", domain="contracts", available=run.available, mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error)
    out, compile_errs = _parse_buf_ndjson(run.stdout)
    if (compile_errs or run.returncode not in (0, 100)) and not out:
        err = ("; ".join(compile_errs) or run.stderr or f"buf exited with code {run.returncode}").strip()[:300]
        return bridge_registry.BridgeResult(tool="buf", domain="contracts", available=True, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=err)
    return bridge_registry.BridgeResult(tool="buf", domain="contracts", available=True, used=True, mode="oss", findings=out, elapsed_ms=run.elapsed_ms)


def _merge_proto_breaks(
    external: list[dict[str, Any]], builtin: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Union `buf` (primary) and built-in Protobuf breaking changes without dropping unique findings."""
    merged: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for item in [*external, *({**it, "engine": "builtin"} for it in builtin)]:
        key = (str(item.get("kind") or ""), str(item.get("symbol") or ""), str(item.get("detail") or ""))
        if key not in seen:
            seen.add(key)
            merged.append(item)
    return merged


def diff_proto_schemas(
    old_text: str, new_text: str, *,
    bridge_policy: bridge_registry.BridgePolicy | None = None,
    old_path: Path | None = None, new_path: Path | None = None,
) -> dict[str, Any]:
    """Compare two Protobuf/gRPC `.proto` definitions for wire-breaking schema changes."""
    old_p, new_p = _parse_proto(old_text), _parse_proto(new_text)
    builtin_breaks: list[dict[str, Any]] = []
    if old_p["package"] and new_p["package"] and old_p["package"] != new_p["package"]:
        builtin_breaks.append({"kind": "package_changed", "symbol": old_p["package"], "detail": f"Package changed `{old_p['package']}` -> `{new_p['package']}`."})
    builtin_breaks.extend(_diff_proto_messages(old_p["messages"], new_p["messages"]))
    for rname, sig in old_p["rpcs"].items():
        if rname not in new_p["rpcs"]:
            builtin_breaks.append({"kind": "removed_rpc", "symbol": rname, "detail": f"Removed RPC `{rname}`."})
        elif new_p["rpcs"][rname] != sig:
            builtin_breaks.append({"kind": "rpc_signature_changed", "symbol": rname, "detail": f"Changed RPC `{rname}` signature."})
    buf_res = _run_buf_breaking(old_text, new_text, policy=bridge_policy, old_path=old_path, new_path=new_path)
    breaks = _merge_proto_breaks(buf_res.findings, builtin_breaks)
    return {
        "passed": len(breaks) == 0, "buf_available": buf_res.available, "buf_used": buf_res.used,
        "engine": "buf" if buf_res.used else "builtin", "degraded": not buf_res.used,
        "tool_error": buf_res.error, "breaking_changes": breaks,
    }


def _extract_then_targets(source: str) -> list[str]:
    if not _IF_CHANGE_RE.search(source):
        return []
    return [c for m in _THEN_CHANGE_RE.finditer(source) for raw in m.group(1).split(",") if (c := _strip_dot_slash(raw.strip().strip("'\"").split(":", 1)[0]).lstrip("/"))]


def _strip_dot_slash(raw: str) -> str:
    s = raw.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


def check_if_this_then_that(root: Path | str, changed_files: list[str]) -> dict[str, Any]:
    """Verify Tricorder `LINT.IfChange` / `LINT.ThenChange(target)` tandem-edit contracts."""
    root_path, changed_set, violations = Path(root).expanduser().resolve(), {_strip_dot_slash(f) for f in changed_files}, []
    for rel in sorted(changed_set):
        if _cp.is_unsafe_relative_ref(rel, allow_parent=False):
            continue
        cand = (root_path / rel).resolve()
        if not cand.is_relative_to(root_path) or not cand.is_file():
            continue
        text = cand.read_text(encoding="utf-8", errors="replace")
        violations.extend(
            {"kind": "missing_tandem_edit", "source_file": rel, "expected_partner": t, "detail": f"`{rel}` has LINT.ThenChange({t}) but `{t}` was not modified in the same diff."}
            for t in _extract_then_targets(text) if t not in changed_set
        )
    return {"passed": len(violations) == 0, "violations": violations, "files_checked": len(changed_set)}


def _valid_scip_defs(scip: dict[str, Any]) -> list[dict[str, Any]]:
    raw = scip.get("definitions")
    return [d for d in raw if isinstance(d, dict) and d.get("name")] if isinstance(raw, list) else []


def diff_scip_snapshots(old_scip: dict[str, Any], new_scip: dict[str, Any]) -> dict[str, Any]:
    """Detect removed public symbols between two SCIP JSON snapshots across repos."""
    old_defs = _valid_scip_defs(old_scip)
    new_keys = {(str(d.get("file") or ""), str(d["name"])) for d in _valid_scip_defs(new_scip)}
    removed = [
        {"file": str(d.get("file") or ""), "name": str(d["name"]), "kind": str(d.get("kind") or "symbol")}
        for d in old_defs if not str(d["name"]).startswith("_") and (str(d.get("file") or ""), str(d["name"])) not in new_keys
    ]
    return {"passed": len(removed) == 0, "removed_symbols": removed, "total_old_symbols": len(old_defs)}
