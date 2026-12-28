#!/usr/bin/env python3
"""
mcp_ext_tools — Extended Phase 3 & Phase 4 MCP Tool Definitions & Handlers.

Keeps `agent_mcp_tools.py` well under the 600-line ceiling while exposing
`rg_jit_context` (ARISE AST def-use slices + commit-gated RepoMem) and
future fleet-contract MCP tools cleanly through the standard MCP registry.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable


def _resolve_root(raw_path: Any, default_root: Path) -> Path:
    if not raw_path:
        return default_root.resolve()
    cand = Path(str(raw_path)).expanduser()
    return cand.resolve() if cand.is_absolute() else (default_root / cand).resolve()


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
]

EXT_MCP_HANDLERS: dict[str, Callable[[dict[str, Any], Path], dict[str, Any]]] = {
    "rg_jit_context": _mcp_jit_context,
}
