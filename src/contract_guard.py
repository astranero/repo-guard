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

_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options"})
_PROTO_PKG_RE = re.compile(r"^\s*package\s+([A-Za-z0-9_.]+)\s*;", re.M)
_PROTO_MSG_HDR_RE = re.compile(r"\bmessage\s+([A-Za-z_]\w*)\s*\{")
_PROTO_LINE_COMMENT_RE = re.compile(r"//[^\n]*")
_PROTO_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_PROTO_FIELD_RE = re.compile(
    r"^(?:repeated\s+|optional\s+|required\s+)?(map\s*<[^>]+>|[A-Za-z0-9_.]+)\s+([A-Za-z_]\w*)\s*=\s*(\d+)(?:\s*\[[^\]]*\])?$"
)
_PROTO_RPC_RE = re.compile(r"\brpc\s+([A-Za-z_]\w*)\s*\(\s*(?:stream\s+)?([A-Za-z0-9_.]+)\s*\)\s*returns\s*\(\s*(?:stream\s+)?([A-Za-z0-9_.]+)\s*\)")
_IF_CHANGE_RE = re.compile(r"LINT\.IfChange(?:\(([^)]*)\))?")
_THEN_CHANGE_RE = re.compile(r"LINT\.ThenChange\(([^)]+)\)")


def _import_yaml_module() -> Any:
    """Return PyYAML, else the API-compatible PyYAML-ft (`yaml_ft`) fork, else None."""
    try:
        import yaml
        return yaml
    except ImportError:
        pass
    try:
        import yaml_ft
        return yaml_ft
    except ImportError:
        return None


def _json_safe(value: Any) -> Any:
    """Recursively convert YAML-native dates and non-string keys into JSON-safe values."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _load_yaml_text(raw: str, path: Path) -> Any:
    yaml_mod = _import_yaml_module()
    if yaml_mod is None:
        raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse YAML OpenAPI file: {path.name}")
    try:
        return yaml_mod.safe_load(raw)
    except yaml_mod.YAMLError as exc:
        raise ValueError(f"Invalid YAML in OpenAPI file {path.name}: {exc}") from exc


def load_openapi_spec(path: Path) -> dict[str, Any]:
    """Load an OpenAPI 3.x specification from JSON or YAML (`.yaml`/`.yml`) as JSON-safe data."""
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yaml", ".yml"):
        loaded = _load_yaml_text(raw, path)
    else:
        loaded = json.loads(raw)
    return _json_safe(loaded) if isinstance(loaded, dict) else {}


def _pointer_lookup(doc: Any, pointer: str) -> Any:
    """Resolve an RFC 6901 JSON Pointer (`a/b/c`) inside `doc`, returning `{}` if absent."""
    cur = doc
    for raw in pointer.lstrip("/").split("/"):
        if raw:
            key = raw.replace("~1", "/").replace("~0", "~")
            if not isinstance(cur, dict) or key not in cur:
                return {}
            cur = cur[key]
    return cur


def _load_external_ref(file_part: str, frag: str, base_dir: Path | None) -> tuple[Any, dict[str, Any], Path | None]:
    if base_dir is None:
        return {}, {}, None
    resolved = base_dir.resolve()
    anchor = resolved.parent if resolved.name in ("contracts", "openapi", "specs", "api") else resolved
    cand = (base_dir / file_part).resolve()
    if not cand.is_relative_to(anchor) or not cand.is_file():
        return {}, {}, base_dir
    try:
        ext_doc = load_openapi_spec(cand)
    except (OSError, ValueError):
        return {}, {}, base_dir
    return (_pointer_lookup(ext_doc, frag) if frag else ext_doc), ext_doc, cand.parent


def _resolve_ref(
    node: Any, ctx: tuple[dict[str, Any], Path | None], seen: frozenset[str] = frozenset(),
) -> tuple[Any, tuple[dict[str, Any], Path | None]]:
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


def _schema_fields(
    schema: Any, ctx: tuple[dict[str, Any], Path | None], seen: frozenset[str] = frozenset(),
) -> tuple[set[str], set[str]]:
    """Return `(property_names, required_property_names)` after `$ref` and `allOf` resolution."""
    resolved, rctx = _resolve_ref(schema, ctx, seen)
    if not isinstance(resolved, dict):
        return set(), set()
    props = {str(k) for k in resolved["properties"]} if isinstance(resolved.get("properties"), dict) else set()
    req = {str(k) for k in resolved["required"] if k} if isinstance(resolved.get("required"), list) else set()
    for idx, sub in enumerate(resolved.get("allOf") or ()) if len(seen) < 12 and isinstance(resolved.get("allOf"), list) else ():
        sp, sr = _schema_fields(sub, rctx, seen | {f"allOf:{idx}"})
        props.update(sp)
        req.update(sr)
    return props, req


def _req_params(op: dict[str, Any], ctx: tuple[dict[str, Any], Path | None], path_params: list[Any]) -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for raw_p in [*path_params, *(op.get("parameters") or [])]:
        p, _ = _resolve_ref(raw_p, ctx)
        if isinstance(p, dict) and p.get("required") and p.get("name"):
            out.add((str(p.get("in") or "query"), str(p["name"])))
    return out


def _resp_props(op: dict[str, Any], ctx: tuple[dict[str, Any], Path | None]) -> set[str]:
    props: set[str] = set()
    for raw_resp in (op.get("responses") or {}).values():
        resp, rctx = _resolve_ref(raw_resp, ctx)
        if isinstance(resp, dict):
            for media in (resp.get("content") or {}).values():
                if isinstance(media, dict) and media.get("schema"):
                    props.update(_schema_fields(media["schema"], rctx)[0])
    return props


def _req_body_info(op: dict[str, Any], ctx: tuple[dict[str, Any], Path | None]) -> tuple[bool, dict[str, set[str]]]:
    rb, rctx = _resolve_ref(op.get("requestBody"), ctx)
    if not isinstance(rb, dict):
        return False, {}
    return bool(rb.get("required")), {
        str(mt): _schema_fields(m.get("schema"), rctx)[1] for mt, m in (rb.get("content") or {}).items() if isinstance(m, dict)
    }


def _diff_request_body(
    path_key: str, method: str, old_rb: tuple[bool, dict[str, set[str]]], new_rb: tuple[bool, dict[str, set[str]]],
) -> list[dict[str, Any]]:
    breaks = [{"kind": "request_body_became_required", "path": path_key, "method": method, "detail": "Request body became required."}] if (not old_rb[0] and new_rb[0]) else []
    breaks.extend({"kind": "removed_request_media_type", "path": path_key, "method": method, "detail": f"Removed request body media type `{mt}`."} for mt in sorted(set(old_rb[1]) - set(new_rb[1])))
    for mt in sorted(set(old_rb[1]) & set(new_rb[1])):
        breaks.extend({"kind": "added_required_request_field", "path": path_key, "method": method, "detail": f"Added required request body field `{fld}` ({mt})."} for fld in sorted(new_rb[1][mt] - old_rb[1][mt]))
    return breaks


def _diff_openapi_operation(
    path_key: str, method: str,
    old_bundle: tuple[dict[str, Any], tuple[dict[str, Any], Path | None], list[Any]],
    new_bundle: tuple[dict[str, Any], tuple[dict[str, Any], Path | None], list[Any]],
) -> list[dict[str, Any]]:
    old_op, old_ctx, old_pp = old_bundle
    new_op, new_ctx, new_pp = new_bundle
    breaks = [{"kind": "added_required_param", "path": path_key, "method": method, "detail": f"Added required {loc} parameter `{pname}`."} for loc, pname in sorted(_req_params(new_op, new_ctx, new_pp) - _req_params(old_op, old_ctx, old_pp))]
    breaks.extend({"kind": "removed_response_field", "path": path_key, "method": method, "detail": f"Removed response property `{f}`."} for f in sorted(_resp_props(old_op, old_ctx) - _resp_props(new_op, new_ctx)))
    breaks.extend(_diff_request_body(path_key, method, _req_body_info(old_op, old_ctx), _req_body_info(new_op, new_ctx)))
    return breaks


def _check_sunset_expiry(new_paths: dict[str, Any], today_iso: str) -> list[dict[str, Any]]:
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
    path_key: str, old_item: Any, new_item: Any,
    old_ctx: tuple[dict[str, Any], Path | None], new_ctx: tuple[dict[str, Any], Path | None],
) -> list[dict[str, Any]]:
    old_map, old_rctx = _resolve_ref(old_item, old_ctx)
    new_raw, new_rctx = _resolve_ref(new_item, new_ctx)
    if not isinstance(old_map, dict):
        return []
    new_map = new_raw if isinstance(new_raw, dict) else {}
    old_pp, new_pp = list(old_map.get("parameters") or []), list(new_map.get("parameters") or [])
    breaks: list[dict[str, Any]] = []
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
    "endpoint-path-removed": "removed_path",
    "api-path-removed": "removed_path",
    "api-path-removed-without-deprecation": "removed_path",
    "endpoint-method-removed": "removed_method",
    "api-removed-without-deprecation": "removed_method",
    "request-parameter-became-required": "added_required_param",
    "new-required-request-header-property": "added_required_param",
    "new-required-request-parameter": "added_required_param",
    "request-body-became-required": "request_body_became_required",
    "request-property-became-required": "added_required_request_field",
    "new-required-request-property": "added_required_request_field",
    "request-media-type-removed": "removed_request_media_type",
    "response-property-removed": "removed_response_field",
    "response-required-property-removed": "removed_response_field",
}


def _parse_oasdiff_items(stdout: str) -> list[dict[str, Any]]:
    """Parse JSON breaking-change list emitted by `oasdiff breaking --format json`."""
    try:
        items = json.loads(stdout or "[]")
    except ValueError:
        return []
    if not isinstance(items, list):
        return []
    return [
        {
            "kind": str(it.get("id") or "oasdiff_breaking"),
            "path": str(it.get("path") or "*"),
            "method": str(it.get("operation") or "*").lower(),
            "detail": str(it.get("text") or "Breaking OpenAPI change detected by oasdiff."),
            "engine": "oasdiff",
        }
        for it in items if isinstance(it, dict)
    ]


def _exec_oasdiff(
    old_spec: dict[str, Any], new_spec: dict[str, Any], timeout: int,
    old_path: Path | None, new_path: Path | None,
) -> bridge_registry.CliRunOutcome:
    if old_path and new_path and old_path.is_file() and new_path.is_file():
        return bridge_registry.run_cli_tool("oasdiff", ["breaking", str(old_path), str(new_path), "--format", "json"], timeout=timeout)
    with tempfile.TemporaryDirectory(prefix="rg-oasdiff-") as tmp:
        old_p, new_p = Path(tmp) / "old.json", Path(tmp) / "new.json"
        old_p.write_text(json.dumps(old_spec), encoding="utf-8")
        new_p.write_text(json.dumps(new_spec), encoding="utf-8")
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


def _merge_openapi_breaks(
    external: list[dict[str, Any]], builtin: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Union `oasdiff` (primary) and built-in OpenAPI breaking changes without dropping unique findings."""
    merged: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    for item in external:
        raw_kind = str(item.get("kind") or "")
        canon = _OASDIFF_CANONICAL_KIND.get(raw_kind, raw_kind)
        norm_item = {**item, "kind": canon, **({"oasdiff_id": raw_kind} if canon != raw_kind else {})}
        key = (str(item.get("path") or "*"), str(item.get("method") or "*").lower(), canon)
        if key not in seen_keys:
            seen_keys.add(key)
            merged.append(norm_item)
    for item in builtin:
        tagged = {**item, "engine": "builtin"}
        key = (str(tagged.get("path") or "*"), str(tagged.get("method") or "*").lower(), str(tagged.get("kind") or ""))
        if key not in seen_keys:
            seen_keys.add(key)
            merged.append(tagged)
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
    old_ctx = (old_spec, old_path.parent if old_path else None)
    new_ctx = (new_spec, new_path.parent if new_path else None)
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
        "breaking_changes": breaks, "expired_sunsets": _check_sunset_expiry(new_paths, today),
    }


def _strip_nested_braces(body: str) -> str:
    """Return top-level statements of a Protobuf message body with nested `{...}` blocks removed."""
    out: list[str] = []
    depth = 0
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def _iter_proto_messages(cleaned: str) -> list[tuple[str, str]]:
    """Extract `(message_name, full_brace_body)` using balanced-brace scanning."""
    out: list[tuple[str, str]] = []
    for m in _PROTO_MSG_HDR_RE.finditer(cleaned):
        depth, start, end = 1, m.end(), m.end()
        while end < len(cleaned) and depth > 0:
            ch = cleaned[end]
            depth += (ch == "{") - (ch == "}")
            end += 1
        out.append((m.group(1), cleaned[start : max(start, end - 1)]))
    return out


def _parse_proto(text: str) -> dict[str, Any]:
    cleaned = _PROTO_LINE_COMMENT_RE.sub("", _PROTO_BLOCK_COMMENT_RE.sub("", text))
    pkg_m = _PROTO_PKG_RE.search(cleaned)
    messages: dict[str, dict[int, tuple[str, str]]] = {}
    for mname, raw_body in _iter_proto_messages(cleaned):
        fields: dict[int, tuple[str, str]] = {}
        for stmt in _strip_nested_braces(raw_body).split(";"):
            fm = _PROTO_FIELD_RE.match(" ".join(stmt.split()))
            if fm:
                fields[int(fm.group(3))] = (re.sub(r"\s+", "", fm.group(1)), fm.group(2))
        messages[mname] = fields
    rpcs = {m.group(1): (m.group(2), m.group(3)) for m in _PROTO_RPC_RE.finditer(cleaned)}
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


def _parse_buf_ndjson(stdout: str) -> tuple[list[dict[str, Any]], bool]:
    """Parse `buf breaking --error-format json` NDJSON, filtering `COMPILE` diagnostics."""
    out: list[dict[str, Any]] = []
    had_compile_err = False
    for raw in (stdout or "").splitlines():
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(ev, dict) or not ev.get("message"):
            continue
        ev_type = str(ev.get("type") or "buf_breaking")
        if ev_type.upper() == "COMPILE":
            had_compile_err = True
        else:
            out.append({
                "kind": ev_type, "symbol": str(ev.get("path") or "schema.proto"),
                "detail": str(ev["message"]), "engine": "buf",
            })
    return out, had_compile_err


def _exec_buf(
    old_text: str, new_text: str, timeout: int, old_path: Path | None, new_path: Path | None,
) -> bridge_registry.CliRunOutcome:
    if old_path and new_path and old_path.exists() and new_path.exists():
        old_d = old_path if old_path.is_dir() else old_path.parent
        new_d = new_path if new_path.is_dir() else new_path.parent
        return bridge_registry.run_cli_tool("buf", ["breaking", str(new_d), "--against", str(old_d), "--error-format", "json"], timeout=timeout)
    with tempfile.TemporaryDirectory(prefix="rg-buf-") as tmp:
        old_d, new_d = Path(tmp) / "old", Path(tmp) / "new"
        old_d.mkdir()
        new_d.mkdir()
        (old_d / "schema.proto").write_text(old_text, encoding="utf-8")
        (new_d / "schema.proto").write_text(new_text, encoding="utf-8")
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
    out, had_compile_err = _parse_buf_ndjson(run.stdout)
    if (had_compile_err or run.returncode not in (0, 100)) and not out:
        err = (run.stderr or f"buf exited with code {run.returncode}").strip()[:300]
        return bridge_registry.BridgeResult(tool="buf", domain="contracts", available=True, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=err)
    return bridge_registry.BridgeResult(tool="buf", domain="contracts", available=True, used=True, mode="oss", findings=out, elapsed_ms=run.elapsed_ms)


def _merge_proto_breaks(
    external: list[dict[str, Any]], builtin: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Union `buf` (primary) and built-in Protobuf breaking changes without dropping unique findings."""
    merged: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for item in external:
        key = (str(item.get("kind") or ""), str(item.get("symbol") or ""), str(item.get("detail") or ""))
        if key not in seen:
            seen.add(key)
            merged.append(item)
    for item in builtin:
        tagged = {**item, "engine": "builtin"}
        key = (str(tagged.get("kind") or ""), str(tagged.get("symbol") or ""), str(tagged.get("detail") or ""))
        if key not in seen:
            seen.add(key)
            merged.append(tagged)
    return merged


def diff_proto_schemas(
    old_text: str,
    new_text: str,
    *,
    bridge_policy: bridge_registry.BridgePolicy | None = None,
    old_path: Path | None = None,
    new_path: Path | None = None,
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
        "passed": len(breaks) == 0,
        "buf_available": buf_res.available,
        "buf_used": buf_res.used,
        "engine": "buf" if buf_res.used else "builtin",
        "degraded": not buf_res.used,
        "tool_error": buf_res.error,
        "breaking_changes": breaks,
    }


def _extract_then_targets(source: str) -> list[str]:
    targets: list[str] = []
    if not _IF_CHANGE_RE.search(source):
        return targets
    for m in _THEN_CHANGE_RE.finditer(source):
        for raw in m.group(1).split(","):
            cleaned = raw.strip().strip("'\"").split(":", 1)[0].lstrip("/")
            if cleaned:
                targets.append(cleaned)
    return targets


def _strip_dot_slash(raw: str) -> str:
    s = raw.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


def check_if_this_then_that(root: Path | str, changed_files: list[str]) -> dict[str, Any]:
    """Verify Tricorder `LINT.IfChange` / `LINT.ThenChange(target)` tandem-edit contracts."""
    root_path = Path(root).expanduser().resolve()
    changed_set = {_strip_dot_slash(f) for f in changed_files}
    violations: list[dict[str, Any]] = []
    for rel in sorted(changed_set):
        cand = (root_path / rel).resolve()
        if not cand.is_relative_to(root_path) or not cand.is_file():
            continue
        text = cand.read_text(encoding="utf-8", errors="replace")
        for target in _extract_then_targets(text):
            if target not in changed_set:
                violations.append({
                    "kind": "missing_tandem_edit",
                    "source_file": rel,
                    "expected_partner": target,
                    "detail": f"`{rel}` has LINT.ThenChange({target}) but `{target}` was not modified in the same diff.",
                })
    return {"passed": len(violations) == 0, "violations": violations, "files_checked": len(changed_set)}


def _valid_scip_defs(scip: dict[str, Any]) -> list[dict[str, Any]]:
    raw = scip.get("definitions")
    if not isinstance(raw, list):
        return []
    return [d for d in raw if isinstance(d, dict) and d.get("name")]


def diff_scip_snapshots(old_scip: dict[str, Any], new_scip: dict[str, Any]) -> dict[str, Any]:
    """Detect removed public symbols between two SCIP JSON snapshots across repos."""
    old_defs = _valid_scip_defs(old_scip)
    new_keys = {(str(d.get("file") or ""), str(d["name"])) for d in _valid_scip_defs(new_scip)}
    removed: list[dict[str, Any]] = []
    for d in old_defs:
        name = str(d["name"])
        rel = str(d.get("file") or "")
        if not name.startswith("_") and (rel, name) not in new_keys:
            removed.append({"file": rel, "name": name, "kind": str(d.get("kind") or "symbol")})
    return {"passed": len(removed) == 0, "removed_symbols": removed, "total_old_symbols": len(old_defs)}
