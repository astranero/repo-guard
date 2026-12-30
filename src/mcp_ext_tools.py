#!/usr/bin/env python3
"""
mcp_ext_tools — Extended Phase 3 & Phase 4 MCP Tool Definitions & Handlers.

Keeps `agent_mcp_tools.py` well under the 600-line ceiling while exposing
`rg_jit_context` (ARISE AST def-use slices + commit-gated RepoMem) and
future fleet-contract MCP tools cleanly through the standard MCP registry.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

import contract_perf as _cp

_SENSITIVE_DIR_NAMES = frozenset({
    ".ssh", ".aws", ".gnupg", ".kube", ".docker", ".npmrc", ".pypirc", ".netrc", ".git-credentials",
})


def is_sensitive_host_path(resolved: Path) -> bool:
    """Return True if `resolved` points at or inside sensitive host credential locations."""
    parts = set(resolved.parts)
    if parts & _SENSITIVE_DIR_NAMES:
        return True
    posix = resolved.as_posix()
    if len(posix) >= 2 and posix[1] == ":":
        posix = posix[2:]
    normalized = posix.removeprefix("/private") if posix.startswith("/private/etc/") else posix
    return (
        normalized.startswith(("/etc/shadow", "/etc/master.passwd", "/etc/passwd", "/Library/Keychains"))
        or "/Library/Keychains" in posix
        or "/.config/gh" in posix
        or "/.config/gcloud" in posix
    )


def _allowed_mcp_roots(default_root: Path) -> list[Path]:
    """Return workspace root plus any explicit operator-configured `REPO_GUARD_ALLOW_ROOTS`."""
    roots = [default_root.resolve()]
    extra = os.environ.get("REPO_GUARD_ALLOW_ROOTS", "").strip()
    if extra:
        for item in extra.split(os.pathsep):
            if item.strip():
                roots.append(Path(item.strip()).expanduser().resolve())
    return roots


def resolve_safe_workspace_path(raw_path: Any, default_root: Path) -> Path:
    """Resolve `raw_path` strictly inside `default_root` (or allowed roots), blocking host credential paths."""
    base = default_root.resolve()
    if not raw_path:
        resolved = base
    else:
        raw_str = str(raw_path)
        if _cp.is_unc_or_drive_relative(raw_str):
            raise PermissionError(f"Unsafe network or drive-relative path is forbidden: {raw_path}")
        cand = Path(raw_str).expanduser()
        resolved = cand.resolve() if cand.is_absolute() else (base / cand).resolve()
    if is_sensitive_host_path(resolved):
        raise PermissionError(f"Access to sensitive host credential path is forbidden: {raw_path}")
    if not any(resolved.is_relative_to(r) for r in _allowed_mcp_roots(default_root)):
        raise PermissionError(f"Path outside workspace root is forbidden: {raw_path}")
    return resolved


def resolve_safe_output_path(raw_out: Any, target: Path, workspace_root: Path | None = None) -> str | None:
    """Resolve an optional MCP output path strictly inside the verified workspace/target root."""
    if not raw_out:
        return None
    raw_str = str(raw_out)
    if _cp.is_unc_or_drive_relative(raw_str):
        raise PermissionError(f"Unsafe network or drive-relative output path is forbidden: {raw_out}")
    root_anchor = workspace_root.resolve() if workspace_root is not None else target.resolve()
    cand = Path(raw_str).expanduser()
    resolved = cand.resolve() if cand.is_absolute() else (target.resolve() / cand).resolve()
    if is_sensitive_host_path(resolved):
        raise PermissionError(f"Output path targeting sensitive host location is forbidden: {raw_out}")
    allowed = [root_anchor]
    if target.resolve().is_relative_to(root_anchor):
        allowed.append(target.resolve())
    if not any(resolved.is_relative_to(b) for b in allowed):
        raise PermissionError(f"Output path outside workspace root is forbidden: {raw_out}")
    return str(resolved)


def _resolve_root(raw_path: Any, default_root: Path) -> Path:
    return resolve_safe_workspace_path(raw_path, default_root)


def _mcp_jit_context(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Return ARISE AST def-use slice and commit-gated RepoMem memory for `rg_jit_context`."""
    import jit_context

    root = _resolve_root(args.get("path"), default_root)
    rel_file = str(args.get("file") or "")
    line = int(args.get("line") or 1)
    query = str(args.get("query") or rel_file)
    sl = jit_context.extract_def_use_slice(
        root, rel_file, line, target_var=str(args.get("var") or ""),
    ) if rel_file else {"ok": False, "error": "No file specified"}
    mem = jit_context.query_repomem(root, query, top_k=int(args.get("top_k") or 5))
    return {"slice": sl, "repomem": mem}


def _safe_contract_file(root: Path, raw_path: Any) -> Path:
    raw_str = str(raw_path)
    if _cp.is_unc_or_drive_relative(raw_str):
        raise PermissionError(f"Unsafe network or drive-relative contract path is forbidden: {raw_path}")
    cand = Path(raw_str).expanduser()
    resolved = cand.resolve() if cand.is_absolute() else (root / cand).resolve()
    if not resolved.is_relative_to(root):
        raise PermissionError(f"Contract path outside workspace root is forbidden: {raw_path}")
    return resolved


def _run_explicit_contract_diffs(args: dict[str, Any], root: Path, out: dict[str, Any]) -> None:
    import json

    import contract_guard as cg

    if args.get("old_openapi") and args.get("new_openapi"):
        old_p, new_p = _safe_contract_file(root, args["old_openapi"]), _safe_contract_file(root, args["new_openapi"])
        out["openapi"] = cg.diff_openapi_specs(cg.load_openapi_spec(old_p), cg.load_openapi_spec(new_p), old_path=old_p, new_path=new_p)
    if args.get("old_asyncapi") and args.get("new_asyncapi"):
        import asyncapi_guard as ag
        old_p, new_p = _safe_contract_file(root, args["old_asyncapi"]), _safe_contract_file(root, args["new_asyncapi"])
        out["asyncapi"] = ag.diff_asyncapi_specs(ag.load_asyncapi_spec(old_p), ag.load_asyncapi_spec(new_p), old_path=old_p, new_path=new_p)
    if args.get("old_proto") and args.get("new_proto"):
        old_p, new_p = _safe_contract_file(root, args["old_proto"]), _safe_contract_file(root, args["new_proto"])
        out["proto"] = cg.diff_proto_schemas(old_p.read_text(encoding="utf-8"), new_p.read_text(encoding="utf-8"), old_path=old_p, new_path=new_p)
    if args.get("old_scip") and args.get("new_scip"):
        out["scip"] = cg.diff_scip_snapshots(
            json.loads(_safe_contract_file(root, args["old_scip"]).read_text(encoding="utf-8")),
            json.loads(_safe_contract_file(root, args["new_scip"]).read_text(encoding="utf-8")),
        )


def _opt_str(raw: Any) -> str | None:
    if raw is None:
        return None
    cleaned = str(raw).strip()
    return cleaned or None


def _mcp_contract_impact(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Run cross-repo contract, catalog diff & IfThisThenThat tandem-edit impact check for `rg_contract_impact`."""
    import contract_catalog as cc
    import contract_guard as cg

    root = _resolve_root(args.get("path"), default_root)
    changed = [str(f) for f in (args.get("changed_files") or [])]
    out: dict[str, Any] = {"if_this_then_that": cg.check_if_this_then_that(root, changed)}
    _run_explicit_contract_diffs(args, root, out)
    base_ref, head_ref = _opt_str(args.get("base")), _opt_str(args.get("head"))
    if args.get("catalog") or (base_ref and len(out) == 1):
        out["catalog"] = cc.check_catalog_contracts(
            root, base=base_ref, head=head_ref, allow_degraded=bool(args.get("allow_degraded")),
        )
    out["passed"] = all(bool(v.get("passed", True)) for v in out.values() if isinstance(v, dict))
    return out


EXT_MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "rg_jit_context",
        "description": (
            "Extract a minimal ARISE statement-level AST def-use slice for a file/line "
            "plus commit-gated RepoMem (>=50 commits) localization hits to cut token burn."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "file": {"type": "string", "description": "Relative source file path."},
                "line": {"type": "integer", "description": "1-based target line number."},
                "var": {"type": "string", "description": "Optional target variable name."},
                "query": {"type": "string", "description": "Optional localization query for RepoMem."},
                "top_k": {"type": "integer", "description": "Max RepoMem file matches (default 5)."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_contract_impact",
        "description": (
            "Verify cross-repo API & schema contracts: Backstage catalog-info.yaml discovery & git-base "
            "breaking-change governance (oasdiff/buf), OpenAPI + x-sunset, Protobuf, SCIP, and LINT.IfChange/ThenChange."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "catalog": {"type": "boolean", "description": "Discover catalog-info.yaml contracts and validate integrity."},
                "base": {"type": "string", "description": "Git base ref to diff catalog contracts against (e.g. main, HEAD~1)."},
                "head": {"type": "string", "description": "Optional git head ref (defaults to working tree)."},
                "allow_degraded": {"type": "boolean", "description": "Downgrade missing oasdiff/buf from HIGH to MEDIUM warning."},
                "changed_files": {"type": "array", "items": {"type": "string"}},
                "old_openapi": {"type": "string"},
                "new_openapi": {"type": "string"},
                "old_asyncapi": {"type": "string"},
                "new_asyncapi": {"type": "string"},
                "old_proto": {"type": "string"},
                "new_proto": {"type": "string"},
                "old_scip": {"type": "string"},
                "new_scip": {"type": "string"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_datalog_scan",
        "description": (
            "Run zero-compile neuro-symbolic Datalog IR analysis (30 Horn-clause rules for "
            "aliasing, inter-procedural taint, and missing-auth mutations) on a workspace."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "use_souffle": {"type": "string", "enum": ["auto", "python"], "default": "auto"},
            },
            "required": ["path"],
        },
    },
]


def _mcp_datalog_scan(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Run zero-compile neuro-symbolic Datalog IR analysis for `rg_datalog_scan`."""
    import datalog_ir
    root = _resolve_root(args.get("path"), default_root)
    mode = str(args.get("use_souffle") or "auto")
    return datalog_ir.analyze_datalog_ir(root, use_souffle=mode)


EXT_MCP_HANDLERS: dict[str, Callable[[dict[str, Any], Path], dict[str, Any]]] = {
    "rg_jit_context": _mcp_jit_context,
    "rg_contract_impact": _mcp_contract_impact,
    "rg_datalog_scan": _mcp_datalog_scan,
}
