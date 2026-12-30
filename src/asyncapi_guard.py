#!/usr/bin/env python3
"""
asyncapi_guard — Bridge-first AsyncAPI 3.0 breaking-change diff engine.

Prefers optional external `@asyncapi/cli` (`asyncapi diff`) or `api-smart-diff`
via `bridge_registry` (strict list-form subprocess, no `shell=True`), with a
zero-dependency built-in AsyncAPI 3.0 fallback using `contract_guard.import_yaml_module`
(works under both PyYAML and `yaml_ft`).
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

import bridge_registry
import contract_guard as _cg
import contract_perf as _cp

_RefCtx = tuple[dict[str, Any], Path | None]
_NON_BREAKING_TYPES = frozenset({"non-breaking", "non_breaking", "unclassified", "info", "annotation"})
_MAX_DEPTH = 12


def _as_dict(raw: Any) -> dict[str, Any]:
    return raw if isinstance(raw, dict) else {}


def _brk(kind: str, path: str, method: str, detail: str, engine: str = "builtin") -> dict[str, Any]:
    return {"kind": kind, "path": path, "method": method, "detail": detail, "engine": engine}


def _parse_asyncapi_raw(raw: str, path: Path) -> dict[str, Any]:
    if path.suffix.lower() in (".yaml", ".yml"):
        yaml_mod = _cg.import_yaml_module()
        if yaml_mod is None:
            raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse YAML AsyncAPI file: {path.name}")
        try:
            loaded = _cp.fast_yaml_load(raw, yaml_mod)
        except getattr(yaml_mod, "YAMLError", ValueError) as exc:
            raise ValueError(f"Invalid YAML in AsyncAPI file {path.name}: {exc}") from exc
    else:
        loaded = json.loads(raw)
    return _cg.json_safe(loaded) if isinstance(loaded, dict) else {}


def load_asyncapi_spec(path: Path) -> dict[str, Any]:
    """Load an AsyncAPI 3.x YAML or JSON file into JSON-safe dicts via PyYAML or `yaml_ft`."""
    if path.suffix.lower() in (".yaml", ".yml") and _cg.import_yaml_module() is None:
        raise ValueError(f"PyYAML (or PyYAML-ft) is required to parse YAML AsyncAPI file: {path.name}")
    return _cp.load_spec_cached(path, "asyncapi", _parse_asyncapi_raw)


_pointer_lookup = _cp.walk_json_pointer


def _resolve_external_ref(
    file_part: str, frag: str, base_dir: Path | None, seen: frozenset[str],
) -> tuple[Any, _RefCtx]:
    if base_dir is None:
        return {}, ({}, None)
    cand = _cp.safe_resolve_under(base_dir, file_part, allow_parent=True)
    if cand is None or not cand.is_file():
        return {}, ({}, base_dir)
    ext_doc: dict[str, Any] | None = None
    try:
        ext_doc = load_asyncapi_spec(cand)
    except (OSError, ValueError):
        ext_doc = None
    if ext_doc is None:
        return {}, ({}, base_dir)
    target = _pointer_lookup(ext_doc, frag) if frag else ext_doc
    return _resolve_ref(target, (ext_doc, cand.parent), seen)


def _resolve_ref(node: Any, ctx: _RefCtx, seen: frozenset[str] = frozenset()) -> tuple[Any, _RefCtx]:
    """Resolve local `#/...` and safe relative external `$ref` objects with cycle protection."""
    if not isinstance(node, dict) or "$ref" not in node or len(seen) >= _MAX_DEPTH:
        return node, ctx
    ref = str(node.get("$ref") or "").strip()
    if not ref or ref in seen or ref.startswith(("http://", "https://")):
        return {}, ctx
    file_part, _, frag = ref.partition("#")
    if not file_part:
        return _resolve_ref(_pointer_lookup(ctx[0], frag), ctx, seen | {ref})
    return _resolve_external_ref(file_part, frag, ctx[1], seen | {ref})


def _unwrap_payload(payload: Any, ctx: _RefCtx) -> tuple[dict[str, Any], _RefCtx]:
    resolved, rctx = _resolve_ref(payload, ctx)
    if isinstance(resolved, dict) and isinstance(resolved.get("schema"), dict) and "properties" not in resolved:
        inner, ictx = _resolve_ref(resolved["schema"], rctx)
        return _as_dict(inner), ictx
    return _as_dict(resolved), rctx


def _norm_types(schema: dict[str, Any]) -> tuple[str, ...]:
    raw = schema.get("type")
    if isinstance(raw, str) and raw.strip():
        return (raw.strip().lower(),)
    if isinstance(raw, list):
        return tuple(sorted({str(t).strip().lower() for t in raw if str(t or "").strip()}))
    if isinstance(schema.get("properties"), dict):
        return ("object",)
    if isinstance(schema.get("items"), dict):
        return ("array",)
    return ()


def _merge_field_types(target: dict[str, tuple[str, ...]], source: dict[str, tuple[str, ...]]) -> None:
    for k, v in source.items():
        if v or k not in target:
            target[k] = v


def _collect_schema_children(
    resolved: dict[str, Any], rctx: _RefCtx, prefix: str, seen: frozenset[str],
    fields: dict[str, tuple[str, ...]], required: set[str],
) -> None:
    for fname, fschema in _as_dict(resolved.get("properties")).items():
        fpath = f"{prefix}.{fname}" if prefix else str(fname)
        pf, pr = _collect_schema_fields(fschema, rctx, fpath, seen | {f"p:{fpath}"})
        fields.setdefault(fpath, ())
        _merge_field_types(fields, pf)
        required.update(pr)
    if isinstance(resolved.get("items"), dict):
        ipath = f"{prefix}[]" if prefix else "$[]"
        af, ar = _collect_schema_fields(resolved["items"], rctx, ipath, seen | {f"i:{ipath}"})
        _merge_field_types(fields, af)
        required.update(ar)
    for idx, sub in enumerate(resolved.get("allOf") or ()):
        sf, sr = _collect_schema_fields(sub, rctx, prefix, seen | {f"allOf:{prefix}:{idx}"})
        _merge_field_types(fields, sf)
        required.update(sr)
    for kw in ("oneOf", "anyOf"):
        for idx, sub in enumerate(resolved.get(kw) or ()):
            bpath = f"{prefix}|{kw}[{idx}]" if prefix else f"{kw}[{idx}]"
            sf, sr = _collect_schema_fields(sub, rctx, bpath, seen | {f"{kw}:{bpath}"})
            fields.setdefault(bpath, ("union_branch",))
            _merge_field_types(fields, sf)
            required.update(sr)


def _collect_schema_fields(
    schema: Any, ctx: _RefCtx, prefix: str = "", seen: frozenset[str] = frozenset(),
) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    """Return `(dotted_field -> type_tuple, required_fields)` resolving `$ref`, `allOf`, `items`."""
    resolved, rctx = _resolve_ref(schema, ctx, seen)
    if not isinstance(resolved, dict) or len(seen) >= _MAX_DEPTH:
        return {}, set()
    fields: dict[str, tuple[str, ...]] = {}
    own_types = _norm_types(resolved)
    if own_types or prefix:
        fields[prefix or "$"] = own_types
    required = {f"{prefix}.{r}" if prefix else str(r) for r in (resolved.get("required") or []) if str(r or "").strip()}
    _collect_schema_children(resolved, rctx, prefix, seen, fields, required)
    return fields, required


def _union_branch_key(fld: str) -> str:
    for kw in ("oneOf[", "anyOf["):
        pos = fld.find(kw)
        if pos >= 0:
            end = fld.find("]", pos)
            if end > pos:
                return fld[: end + 1]
    return ""


def _diff_required_fields(
    msg_path: str, old_fields: dict[str, tuple[str, ...]], new_fields: dict[str, tuple[str, ...]],
    old_req: set[str], new_req: set[str],
) -> list[dict[str, Any]]:
    breaks: list[dict[str, Any]] = []
    for fld in sorted(old_req):
        removed = fld in old_fields and fld not in new_fields
        if removed or fld not in new_req:
            verb = "Removed required payload field" if (removed or fld not in new_fields) else "No longer required payload field"
            breaks.append(_brk("removed_required_field", f"{msg_path}/payload/{fld}", "message", f"{verb} `{fld}` on `{msg_path}`."))
    for fld in sorted(new_req - old_req):
        bkey = _union_branch_key(fld)
        if not bkey or bkey in old_fields:
            breaks.append(_brk("added_required_field", f"{msg_path}/payload/{fld}", "message", f"Added required payload field `{fld}` on `{msg_path}`."))
    return breaks


def _diff_payload(msg_path: str, old_p: Any, new_p: Any, old_ctx: _RefCtx, new_ctx: _RefCtx) -> list[dict[str, Any]]:
    old_fields, old_req = _collect_schema_fields(*_unwrap_payload(old_p, old_ctx))
    new_fields, new_req = _collect_schema_fields(*_unwrap_payload(new_p, new_ctx))
    breaks = _diff_required_fields(msg_path, old_fields, new_fields, old_req, new_req)
    for fld in sorted(set(old_fields) & set(new_fields)):
        ot, nt = old_fields[fld], new_fields[fld]
        if ot and nt and ot != nt:
            breaks.append(_brk("incompatible_field_type", f"{msg_path}/payload/{fld}", "message", f"Incompatible payload field `{fld}` type change on `{msg_path}`: `{','.join(ot)}` -> `{','.join(nt)}`."))
    return breaks


def _diff_message_map(prefix: str, old_msgs: dict[str, Any], new_msgs: dict[str, Any], old_ctx: _RefCtx, new_ctx: _RefCtx) -> list[dict[str, Any]]:
    breaks: list[dict[str, Any]] = []
    for mkey, raw_old in sorted(old_msgs.items()):
        mpath = f"{prefix}/{mkey}"
        if mkey not in new_msgs:
            breaks.append(_brk("removed_message", mpath, "message", f"Removed message `{mkey}` at `{prefix}`."))
            continue
        old_msg, om_ctx = _resolve_ref(raw_old, old_ctx)
        new_msg, nm_ctx = _resolve_ref(new_msgs[mkey], new_ctx)
        if not isinstance(new_msg, dict) or not new_msg:
            if isinstance(old_msg, dict) and old_msg:
                breaks.append(_brk("removed_message", mpath, "message", f"Message `{mkey}` at `{prefix}` no longer resolves."))
            continue
        if isinstance(old_msg, dict):
            breaks.extend(_diff_payload(mpath, old_msg.get("payload"), new_msg.get("payload"), om_ctx, nm_ctx))
    return breaks


def _diff_channels(old_ctx: _RefCtx, new_ctx: _RefCtx) -> list[dict[str, Any]]:
    old_chs, new_chs = _as_dict(old_ctx[0].get("channels")), _as_dict(new_ctx[0].get("channels"))
    if not old_chs:
        old_cm = _as_dict(_as_dict(old_ctx[0].get("components")).get("messages"))
        new_cm = _as_dict(_as_dict(new_ctx[0].get("components")).get("messages"))
        return _diff_message_map("components/messages", old_cm, new_cm, old_ctx, new_ctx)
    breaks: list[dict[str, Any]] = []
    for ch_name, raw_old in sorted(old_chs.items()):
        if ch_name not in new_chs:
            breaks.append(_brk("removed_channel", f"channels/{ch_name}", "channel", f"Removed channel `{ch_name}`."))
            continue
        old_ch, och_ctx = _resolve_ref(raw_old, old_ctx)
        new_ch, nch_ctx = _resolve_ref(new_chs[ch_name], new_ctx)
        old_d, new_d = _as_dict(old_ch), _as_dict(new_ch)
        if old_d and not new_d:
            breaks.append(_brk("removed_channel", f"channels/{ch_name}", "channel", f"Channel `{ch_name}` no longer resolves."))
            continue
        oa, na = str(old_d.get("address") or ""), str(new_d.get("address") or "")
        if oa and oa != na:
            breaks.append(_brk("channel_address_changed", f"channels/{ch_name}", "channel", f"Channel `{ch_name}` address changed `{oa}` -> `{na or '<removed>'}`."))
        breaks.extend(_diff_message_map(f"channels/{ch_name}/messages", _as_dict(old_d.get("messages")), _as_dict(new_d.get("messages")), och_ctx, nch_ctx))
    return breaks


def _op_message_refs(op: dict[str, Any]) -> set[str]:
    return {str(m["$ref"]) for m in (op.get("messages") or []) if isinstance(m, dict) and m.get("$ref")}


def _diff_op_messages(op_name: str, method: str, od: dict[str, Any], nd: dict[str, Any]) -> list[dict[str, Any]]:
    old_refs = _op_message_refs(od)
    if not old_refs:
        return []
    new_refs = _op_message_refs(nd)
    return [
        _brk("removed_message", f"operations/{op_name}/messages", method, f"Removed message ref `{mref}` from operation `{op_name}`.")
        for mref in sorted(old_refs - new_refs)
    ]


def _diff_one_operation(op_name: str, od: dict[str, Any], nd: dict[str, Any]) -> list[dict[str, Any]]:
    if od and not nd:
        return [_brk("removed_operation", f"operations/{op_name}", "operation", f"Operation `{op_name}` no longer resolves.")]
    breaks: list[dict[str, Any]] = []
    oa, na = str(od.get("action", "")).lower(), str(nd.get("action", "")).lower()
    method = oa if oa else "operation"
    if oa and oa != na:
        breaks.append(_brk("operation_action_changed", f"operations/{op_name}", oa, f"Operation `{op_name}` action changed `{oa}` -> `{na or '<removed>'}`."))
    oc, nc = str(_as_dict(od.get("channel")).get("$ref", "")), str(_as_dict(nd.get("channel")).get("$ref", ""))
    if oc and oc != nc:
        breaks.append(_brk("operation_channel_changed", f"operations/{op_name}", method, f"Operation `{op_name}` channel ref changed `{oc}` -> `{nc or '<removed>'}`."))
    breaks.extend(_diff_op_messages(op_name, method, od, nd))
    return breaks


def _diff_operations(old_ctx: _RefCtx, new_ctx: _RefCtx) -> list[dict[str, Any]]:
    old_ops, new_ops = _as_dict(old_ctx[0].get("operations")), _as_dict(new_ctx[0].get("operations"))
    breaks: list[dict[str, Any]] = []
    for op_name, raw_old in sorted(old_ops.items()):
        if op_name not in new_ops:
            breaks.append(_brk("removed_operation", f"operations/{op_name}", "operation", f"Removed operation `{op_name}`."))
            continue
        od = _as_dict(_resolve_ref(raw_old, old_ctx)[0])
        nd = _as_dict(_resolve_ref(new_ops[op_name], new_ctx)[0])
        breaks.extend(_diff_one_operation(op_name, od, nd))
    return breaks


def _extract_bridge_path(item: dict[str, Any]) -> str:
    raw = item.get("path") or item.get("pointer")
    if raw:
        return str(raw).lstrip("/") or "*"
    decl = item.get("beforeDeclarationPaths")
    if isinstance(decl, list) and decl and isinstance(decl[0], list):
        return "/".join(str(p) for p in decl[0]) or "*"
    return "*"


def _loads_bridge_json(stdout: str) -> Any:
    text = (stdout or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        pass
    decoder, offset = json.JSONDecoder(), 0
    for ln in text.splitlines(keepends=True):
        stripped = ln.lstrip()
        if stripped.startswith(("{", "[")):
            try:
                return decoder.raw_decode(text, offset + len(ln) - len(stripped))[0]
            except ValueError:
                pass
        offset += len(ln)
    return None


def _extract_bridge_items(stdout: str) -> list[Any] | None:
    parsed = _loads_bridge_json(stdout)
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        if isinstance(parsed.get("changes"), list):
            return parsed["changes"]
        if isinstance(parsed.get("diffs"), list):
            return parsed["diffs"]
        return [] if not parsed else None
    return None


def _is_non_breaking_item(item: dict[str, Any]) -> bool:
    brk = item.get("breaking")
    if brk is False:
        return True
    raw_cls = item.get("type") or item.get("classification") or (brk if isinstance(brk, str) else "") or "breaking"
    return str(raw_cls).strip().lower() in _NON_BREAKING_TYPES


def _parse_bridge_changes(tool: str, stdout: str) -> list[dict[str, Any]] | None:
    items = _extract_bridge_items(stdout)
    if items is None:
        return None
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict) or _is_non_breaking_item(item):
            continue
        path, action = _extract_bridge_path(item), str(item.get("action") or "breaking")
        detail = str(item.get("description") or item.get("message") or f"{tool} breaking {action} at `{path}`")
        out.append(_brk(f"{tool}_{action}", path, "asyncapi", detail, engine=tool))
    return out


def _exec_bridge_pair(
    tool: str, args_builder: Any, specs: tuple[dict[str, Any], dict[str, Any]],
    paths: tuple[Path | None, Path | None], timeout: int,
) -> bridge_registry.CliRunOutcome:
    old_path, new_path = paths
    if old_path and new_path and old_path.is_file() and new_path.is_file():
        return bridge_registry.run_cli_tool(tool, args_builder(old_path, new_path), timeout=timeout)
    with tempfile.TemporaryDirectory(prefix=f"rg-{tool}-") as tmp:
        old_p, new_p = Path(tmp) / "old.json", Path(tmp) / "new.json"
        old_p.write_text(json.dumps(specs[0]), encoding="utf-8")
        new_p.write_text(json.dumps(specs[1]), encoding="utf-8")
        return bridge_registry.run_cli_tool(tool, args_builder(old_p, new_p), timeout=timeout)


def _run_one_bridge(
    tool: str, builder: Any, specs: tuple[dict[str, Any], dict[str, Any]],
    paths: tuple[Path | None, Path | None], policy: bridge_registry.BridgePolicy,
) -> tuple[bridge_registry.BridgeResult | None, str]:
    if not bridge_registry.should_run_bridge(policy, tool):
        return None, ""
    run = _exec_bridge_pair(tool, builder, specs, paths, bridge_registry.bridge_timeout(policy, tool, 25))
    if not run.available:
        return None, ""
    parsed = [] if (run.returncode == 0 and not (run.stdout or "").strip()) else _parse_bridge_changes(tool, run.stdout)
    if run.error or parsed is None or (run.returncode != 0 and not parsed):
        return None, f"{tool}: {(run.error or run.stderr or f'exit {run.returncode}').strip()[:300]}"
    return bridge_registry.BridgeResult(tool=tool, domain="contracts", available=True, used=True, mode="oss", findings=parsed, elapsed_ms=run.elapsed_ms), ""


def _try_external_bridges(
    old_spec: dict[str, Any], new_spec: dict[str, Any], policy: bridge_registry.BridgePolicy,
    old_path: Path | None, new_path: Path | None,
) -> tuple[bridge_registry.BridgeResult | None, list[str]]:
    candidates = (
        ("asyncapi", lambda a, b: ["diff", str(a), str(b), "--format=json", "--type=breaking"]),
        ("api-smart-diff", lambda a, b: [str(a), str(b), "--format", "json"]),
    )
    errors: list[str] = []
    for tool, builder in candidates:
        res, err = _run_one_bridge(tool, builder, (old_spec, new_spec), (old_path, new_path), policy)
        if res is not None:
            return res, errors
        if err:
            errors.append(err)
    return None, errors


def diff_asyncapi_specs(
    old_spec: dict[str, Any], new_spec: dict[str, Any], *,
    bridge_policy: bridge_registry.BridgePolicy | None = None,
    old_path: Path | None = None, new_path: Path | None = None,
) -> dict[str, Any]:
    """Compare two AsyncAPI 3.0 specs via `@asyncapi/cli` / `api-smart-diff`, else built-in fallback."""
    policy = bridge_policy if bridge_policy is not None else bridge_registry.BridgePolicy()
    ext_res, errors = _try_external_bridges(old_spec, new_spec, policy, old_path, new_path)
    if ext_res is not None:
        return {
            "passed": len(ext_res.findings) == 0, "engine": ext_res.tool, "tool": ext_res.tool,
            "bridge_available": True, "bridge_used": True, "degraded": False,
            "tool_error": "", "breaking_changes": ext_res.findings,
        }
    old_ctx: _RefCtx = (old_spec, old_path.parent if old_path else None)
    new_ctx: _RefCtx = (new_spec, new_path.parent if new_path else None)
    breaks = _diff_channels(old_ctx, new_ctx) + _diff_operations(old_ctx, new_ctx)
    bridge_avail = bool(errors or shutil.which("asyncapi") or shutil.which("api-smart-diff"))
    return {
        "passed": len(breaks) == 0, "engine": "builtin", "tool": "asyncapi",
        "bridge_available": bridge_avail, "bridge_used": False,
        "degraded": True,
        "tool_error": "; ".join(errors), "breaking_changes": breaks,
    }
