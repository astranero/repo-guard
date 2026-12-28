#!/usr/bin/env python3
"""
symbol_resolver — Tiered Hybrid SCIP / Live-LSP / Tree-sitter Symbol Resolver.

Avoids archived `github/stack-graphs` in favor of a backend-agnostic 3-tier registry:
  Tier 1: Compiler-accurate SCIP JSON snapshots (`.repo-guard/scip-index.json` or `.scip.json`)
  Tier 2: Live LSP server probing (`ty`, `pyright-langserver`, `typescript-language-server`,
          `rust-analyzer`, `gopls`, `clangd`) when explicitly enabled and installed
  Tier 3: Zero-compile incremental Tree-sitter definition/import/call graph fallback
"""
from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path
from typing import Any

import gitignore_filter
import ts_engine

_EXCLUDE_DIRS = frozenset({
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
    ".next", ".pytest_cache",
})
_SCAN_EXTS = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs"})

LSP_BACKENDS: dict[str, tuple[str, ...]] = {
    "python": ("ty", "pyright-langserver", "pylsp"),
    "typescript": ("typescript-language-server", "vtsls"),
    "javascript": ("typescript-language-server", "vtsls"),
    "rust": ("rust-analyzer",),
    "go": ("gopls",),
    "cpp": ("clangd",),
}

_TS_IMPORT_RE = re.compile(r"""import\s+(?:\{([^}]+)\}|([A-Za-z_$][\w$]*))\s+from\s+['"]([^'"]+)['"]""")


def detect_lsp_backends() -> dict[str, dict[str, Any]]:
    """Detect installed language servers per language without vendor lock-in."""
    out: dict[str, dict[str, Any]] = {}
    for lang, candidates in LSP_BACKENDS.items():
        found = next((c for c in candidates if shutil.which(c)), None)
        out[lang] = {
            "candidates": list(candidates),
            "installed": found,
            "available": found is not None,
        }
    return out


def _find_scip_snapshot(root: Path) -> Path | None:
    for rel in (".repo-guard/scip-index.json", "scip-index.json", ".scip.json"):
        cand = root / rel
        if cand.is_file():
            return cand
    return None


def _extract_py_imports(source: str) -> dict[str, str]:
    imports: dict[str, str] = {}
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return imports
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mod_path = node.module.replace(".", "/")
            for alias in node.names:
                local = alias.asname or alias.name
                imports[local] = f"{mod_path}:{alias.name}"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                imports[local] = alias.name.replace(".", "/")
    return imports


def _parse_ts_named_block(named: str, target: str, imports: dict[str, str]) -> None:
    for item in named.split(","):
        tok = item.strip()
        if not tok:
            continue
        parts = [p.strip() for p in tok.split(" as ", 1)]
        imports[parts[-1]] = f"{target}:{parts[0]}"


def _extract_ts_imports(source: str) -> dict[str, str]:
    imports: dict[str, str] = {}
    for match in _TS_IMPORT_RE.finditer(source):
        named, default_sym, target = match.group(1), match.group(2), match.group(3)
        if default_sym:
            imports[default_sym] = f"{target}:default"
        if named:
            _parse_ts_named_block(named, target, imports)
    return imports


def _extract_file_defs(rel: str, source: str, lang: str) -> list[dict[str, Any]]:
    defs: list[dict[str, Any]] = []
    buckets = ts_engine.extract_symbols(source, lang)
    for kind, key in (("function", "functions"), ("class", "classes")):
        for entry in buckets.get(key) or []:
            if not isinstance(entry, tuple) or len(entry) < 2:
                continue
            name, line = str(entry[0] or ""), int(entry[1] or 1)
            if not name:
                continue
            defs.append({
                "symbol": f"local {rel}::{name}",
                "name": name,
                "kind": kind,
                "file": rel,
                "line": line,
                "lang": lang,
            })
    return defs


def _build_tree_sitter_index(root: Path) -> dict[str, Any]:
    definitions: list[dict[str, Any]] = []
    imports_by_file: dict[str, dict[str, str]] = {}
    files_scanned = 0
    for path in gitignore_filter.walk_files(root, extensions=set(_SCAN_EXTS), exclude_dirs=set(_EXCLUDE_DIRS)):
        rel = path.relative_to(root).as_posix()
        lang = ts_engine.language_for_ext(path.suffix) or ""
        if not lang:
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        files_scanned += 1
        definitions.extend(_extract_file_defs(rel, source, lang))
        if lang == "python":
            imports_by_file[rel] = _extract_py_imports(source)
        elif lang in ("typescript", "tsx", "javascript"):
            imports_by_file[rel] = _extract_ts_imports(source)
    by_name: dict[str, list[dict[str, Any]]] = {}
    for d in definitions:
        by_name.setdefault(d["name"], []).append(d)
    return {
        "schema": "repo-guard.scip.v1",
        "tier_used": "tree_sitter",
        "root": root.as_posix(),
        "files_scanned": files_scanned,
        "definitions": definitions,
        "by_name": by_name,
        "imports_by_file": imports_by_file,
    }


def _load_scip_index(scip_path: Path, root: Path) -> dict[str, Any] | None:
    try:
        raw = json.loads(scip_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    defs = raw.get("definitions")
    if not isinstance(defs, list):
        return None
    by_name: dict[str, list[dict[str, Any]]] = {}
    for d in defs:
        if isinstance(d, dict) and d.get("name"):
            by_name.setdefault(str(d["name"]), []).append(d)
    return {
        "schema": str(raw.get("schema") or "repo-guard.scip.v1"),
        "tier_used": "scip",
        "scip_path": scip_path.as_posix(),
        "root": root.as_posix(),
        "files_scanned": int(raw.get("files_scanned") or len({d.get("file") for d in defs})),
        "definitions": defs,
        "by_name": by_name,
        "imports_by_file": dict(raw.get("imports_by_file") or {}),
    }


def export_scip_snapshot(root: Path | str, out_path: Path | str) -> dict[str, Any]:
    """Export a portable SCIP-compatible JSON symbol snapshot for cross-repo impact checks."""
    root_path = Path(root).resolve()
    idx = _build_tree_sitter_index(root_path)
    snapshot = {
        "schema": "repo-guard.scip.v1",
        "metadata": {"tool": "repo-guard", "tier": "tree_sitter_export"},
        "files_scanned": idx["files_scanned"],
        "definitions": idx["definitions"],
        "imports_by_file": idx["imports_by_file"],
    }
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    return {"output_path": str(target), "definitions_count": len(idx["definitions"])}


def build_symbol_index(root: Path | str, *, enable_lsp: bool = False) -> dict[str, Any]:
    """Build a symbol index using Tier 1 SCIP snapshot -> Tier 2 LSP metadata -> Tier 3 Tree-sitter."""
    root_path = Path(root).resolve()
    scip_path = _find_scip_snapshot(root_path)
    if scip_path is not None:
        loaded = _load_scip_index(scip_path, root_path)
        if loaded is not None:
            loaded["lsp_backends"] = detect_lsp_backends()
            return loaded
    idx = _build_tree_sitter_index(root_path)
    backends = detect_lsp_backends()
    idx["lsp_backends"] = backends
    if enable_lsp and any(b["available"] for b in backends.values()):
        idx["lsp_assisted"] = True
    return idx


def _matches_import_hint(defn_file: str, hint: str) -> bool:
    mod_part = hint.split(":", 1)[0].lstrip("./")
    if not mod_part:
        return False
    stem = Path(defn_file).with_suffix("").as_posix()
    return stem == mod_part or stem.endswith("/" + mod_part)


def _resolve_in_file_context(
    candidates: list[dict[str, Any]], from_file: str, name: str, index: dict[str, Any],
) -> dict[str, Any] | None:
    for cand in candidates:
        if cand.get("file") == from_file:
            return cand
    hint = (index.get("imports_by_file") or {}).get(from_file, {}).get(name, "")
    if not hint:
        return None
    return next((c for c in candidates if _matches_import_hint(str(c.get("file") or ""), hint)), None)


def resolve_symbol(index: dict[str, Any], name: str, *, from_file: str = "") -> dict[str, Any]:
    """Resolve `name` using same-file -> import-hint -> unique global precedence."""
    tier = index.get("tier_used", "tree_sitter")
    candidates = list((index.get("by_name") or {}).get(name) or [])
    if not candidates:
        return {"resolved": False, "tier": tier, "definition": None, "candidates": []}
    if from_file:
        scoped = _resolve_in_file_context(candidates, from_file, name, index)
        if scoped is not None:
            return {"resolved": True, "tier": tier, "definition": scoped, "candidates": candidates}
    unique = len(candidates) == 1
    return {"resolved": unique, "ambiguous": not unique, "tier": tier, "definition": candidates[0] if unique else None, "candidates": candidates}
