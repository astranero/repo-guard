#!/usr/bin/env python3
"""
ts_engine — tree-sitter multi-language structural core.

Provides real AST-based symbol extraction (functions, methods, classes) across
35+ languages via tree-sitter-language-pack. Detectors (drift, slop, taste) use
this instead of regex line-matching for non-Python languages.

Degrades gracefully: if tree-sitter-language-pack is unavailable, HAS_TS is
False and callers fall back to their regex paths. Nothing here raises on import.
"""
from __future__ import annotations

from functools import lru_cache
import logging
import threading
from typing import Any

import ts_queries
from ts_queries import (
    EXPR_FUNC_TYPES,
    decode_node,
    jaccard,
    name_of,
)

_LOGGER = logging.getLogger(__name__)

try:
    from tree_sitter_language_pack import get_parser as _get_parser
    HAS_TS = True
except Exception:  # pragma: no cover - environment without wheels
    HAS_TS = False

# Backwards-compatible internal aliases preserved for callers across detectors.
_decode = decode_node
_name_of = name_of

# ─── Extension -> tree-sitter language name ──────────────────────────────────
EXT_LANG = {
    ".py": "python", ".pyi": "python",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "tsx",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
    ".c": "c", ".h": "c",
    ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp",
    ".rb": "ruby",
    ".php": "php",
    ".cs": "csharp",
    ".kt": "kotlin", ".kts": "kotlin",
    ".swift": "swift",
    ".scala": "scala",
    ".lua": "lua",
    ".sh": "bash", ".bash": "bash",
    ".pl": "perl", ".pm": "perl",
    ".r": "r",
}

FUNC_TYPES = frozenset({
    "function_definition", "function_declaration", "function_item",
    "method_declaration", "method_definition", "function",
    "constructor_declaration", "method", "singleton_method",
})

CLASS_TYPES = frozenset({
    "class_definition", "class_declaration", "class_specifier", "class",
    "struct_item", "struct_type", "struct_specifier",
    "interface_declaration", "trait_item", "enum_declaration", "enum_item",
    "type_declaration", "object_declaration",
})
_SYMBOL_TYPES = FUNC_TYPES | CLASS_TYPES | EXPR_FUNC_TYPES

CANONICAL_FUNC_STYLE = {
    "python": "snake_case", "rust": "snake_case", "c": "snake_case", "ruby": "snake_case",
    "javascript": "camelCase", "typescript": "camelCase", "tsx": "camelCase",
    "java": "camelCase", "csharp": "PascalCase", "kotlin": "camelCase",
    "swift": "camelCase", "scala": "camelCase",
    "go": "mixedCaps",
}
STYLE_ALLOWED = {
    "snake_case": {"snake_case", "lower"},
    "camelCase": {"camelCase", "PascalCase", "lower"},
    "PascalCase": {"PascalCase", "camelCase", "lower"},
    "mixedCaps": {"camelCase", "PascalCase", "lower"},
}

__all__ = [
    "CANONICAL_FUNC_STYLE",
    "CLASS_TYPES",
    "EXPR_FUNC_TYPES",
    "EXT_LANG",
    "FUNC_TYPES",
    "HAS_TS",
    "STYLE_ALLOWED",
    "_decode",
    "_is_function_node",
    "_name_of",
    "_parse_bytes",
    "_parser",
    "allowed_styles",
    "can_parse",
    "canonical_style",
    "count_tokens",
    "decode_node",
    "extract_function_fingerprints",
    "extract_functions",
    "extract_symbols",
    "function_metrics",
    "function_signatures",
    "get_parser",
    "is_function_node",
    "jaccard",
    "language_for_ext",
    "name_of",
    "parse_bytes",
    "style_of",
    "supported_languages",
]


def language_for_ext(ext: str) -> str | None:
    """Return the tree-sitter language name for a file extension, or None."""
    return EXT_LANG.get(ext.lower())


def canonical_style(lang: str) -> str | None:
    """Canonical function-naming style for a language, or None if unknown."""
    return CANONICAL_FUNC_STYLE.get(lang)


def allowed_styles(lang: str) -> set[str] | None:
    """Set of acceptable observed styles for a language's functions, or None."""
    canon = CANONICAL_FUNC_STYLE.get(lang)
    return STYLE_ALLOWED.get(canon) if canon else None


def style_of(name: str) -> str:
    """Classify an identifier as snake_case / camelCase / PascalCase / lower / other.

    'lower' = a single all-lowercase word with no separator (main, run, rpad).
    It is structurally ambiguous — valid in every convention — so it is a neutral
    style, never a violation. Only names that carry a foreign *structure* (an
    underscore in a camelCase language, or internal caps in a snake_case one) are
    convention violations. Leading/trailing underscores (dunder/private) ignored.
    """
    if not name:
        return "other"
    core = name.strip("_")
    if not core:
        return "other"
    if core[0].isupper():
        return "PascalCase"
    has_underscore = "_" in core
    has_upper = core != core.lower()
    if has_underscore and not has_upper:
        return "snake_case"
    if has_upper and not has_underscore:
        return "camelCase"
    if not has_underscore and not has_upper:
        return "lower"
    return "other"


def is_function_node(node: Any, source: bytes) -> bool:
    """Return True if `node` is a declared or bound function worth measuring."""
    if not node.is_named:
        return False
    ntype = node.type
    if ntype in FUNC_TYPES:
        return True
    return ntype in EXPR_FUNC_TYPES and name_of(node, source) is not None


_is_function_node = is_function_node

_LOCAL_PARSERS = threading.local()


def get_parser(lang: str) -> Any:
    """Return a thread-local Tree-sitter parser instance for `lang`."""
    parsers = getattr(_LOCAL_PARSERS, "by_lang", None)
    if parsers is None:
        parsers = {}
        _LOCAL_PARSERS.by_lang = parsers
    parser = parsers.get(lang)
    if parser is None:
        parser = _get_parser(lang)
        parsers[lang] = parser
    return parser


_parser = get_parser


def can_parse(lang: str | None) -> bool:
    """Return True when Tree-sitter is installed and has a parser for `lang`."""
    if not HAS_TS or not lang:
        return False
    try:
        _parser(lang)
        return True
    except (KeyError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
        _LOGGER.debug("Tree-sitter grammar unavailable for %s: %s", lang, exc)
        return False


@lru_cache(maxsize=256)
def _parse_source_cached(lang: str, source: str | bytes) -> tuple[Any, bytes]:
    """Parse `source` once per `(lang, source)` and cache immutable `(tree, raw_bytes)`."""
    raw = source.encode("utf-8") if isinstance(source, str) else source
    return _parser(lang).parse(raw), raw


def _parse_bytes(source: Any, lang: str) -> tuple[Any, bytes]:
    """Parse `source` into `(tree, raw_bytes)` or return `(None, b'')`."""
    if not HAS_TS or not lang or source is None:
        return None, b""
    try:
        key_src = source if isinstance(source, (str, bytes)) else bytes(source)
        parsed = _parse_source_cached(lang, key_src)
    except (KeyError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
        _LOGGER.debug("Tree-sitter parse skipped for %s: %s", lang, exc)
        return None, b""
    return parsed if parsed is not None else (None, b"")


parse_bytes = _parse_bytes


@lru_cache(maxsize=256)
def _function_nodes_cached(lang: str, source: str | bytes) -> tuple[Any, bytes, tuple[Any, ...]]:
    """Return cached `(tree, raw_bytes, tuple_of_function_nodes)` for `(lang, source)`."""
    tree, raw = _parse_source_cached(lang, source)
    return tree, raw, tuple(_collect_function_nodes(tree.root_node, raw))


def _function_nodes_for(source: Any, lang: str) -> tuple[bytes, tuple[Any, ...]]:
    """Return `(raw_bytes, function_nodes)` or `(b'', ())` when parsing is unavailable."""
    if not HAS_TS or not lang:
        return b"", ()
    key_src = source if isinstance(source, (str, bytes)) else bytes(source)
    result: tuple[bytes, tuple[Any, ...]] = (b"", ())
    try:
        _tree, raw, nodes = _function_nodes_cached(lang, key_src)
        result = (raw, nodes)
    except (KeyError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
        _LOGGER.debug("Tree-sitter function extraction skipped for %s: %s", lang, exc)
    return result


def _symbol_bucket(node: Any, raw: bytes) -> str | None:
    """Classify a CST node into `'functions'`, `'classes'`, or `None`."""
    if not node.is_named:
        return None
    ntype = node.type
    if ntype in FUNC_TYPES:
        return "functions"
    if ntype in CLASS_TYPES:
        return "classes"
    if ntype in EXPR_FUNC_TYPES and name_of(node, raw) is not None:
        return "functions"
    return None


def _collect_function_nodes(root: Any, raw: bytes) -> list[Any]:
    """Walk named CST nodes once and return declared or bound function nodes."""
    found: list[Any] = []
    append = found.append
    stack = [root]
    pop = stack.pop
    extend = stack.extend
    func_types = FUNC_TYPES
    expr_types = EXPR_FUNC_TYPES
    resolve_name = name_of
    while stack:
        node = pop()
        ntype = node.type
        if ntype in func_types or (ntype in expr_types and resolve_name(node, raw) is not None):
            append(node)
        if node.named_child_count:
            extend(node.named_children)
    return found


def _record_symbol(node: Any, raw: bytes, seen: set[tuple[str, str, int]], result: dict[str, list[Any]]) -> None:
    """Record one matched function/class CST node into `result` if unseen."""
    bucket = _symbol_bucket(node, raw)
    if not bucket:
        return
    name = name_of(node, raw)
    key = (bucket, name or "", node.start_point[0] + 1)
    if name and key not in seen:
        seen.add(key)
        result[bucket].append((name, key[2], style_of(name)))


def extract_symbols(source: Any, lang: str) -> dict[str, list[Any]]:
    """Parse `source` and return declared functions and classes."""
    result: dict[str, list[Any]] = {"functions": [], "classes": []}
    tree, raw = _parse_bytes(source, lang)
    if tree is None:
        return result

    seen: set[tuple[str, str, int]] = set()
    stack = [tree.root_node]
    pop = stack.pop
    extend = stack.extend
    symbol_types = _SYMBOL_TYPES
    record = _record_symbol
    while stack:
        node = pop()
        if node.type in symbol_types:
            record(node, raw, seen, result)
        if node.named_child_count:
            extend(node.named_children)
    return result


def extract_functions(source: Any, lang: str) -> list[tuple[str, int, str]]:
    """Return list of `(name, line, style)` for functions and methods only."""
    raw, nodes = _function_nodes_for(source, lang)
    if not nodes:
        return []
    out: list[tuple[str, int, str]] = []
    seen: set[tuple[str, int]] = set()
    resolve_name = name_of
    style_fn = style_of
    for node in nodes:
        name = resolve_name(node, raw)
        key = (name or "", node.start_point[0] + 1)
        if name and key not in seen:
            seen.add(key)
            out.append((name, key[1], style_fn(name)))
    return out


def function_signatures(source: Any, lang: str, min_lines: int = 4, min_tokens: int = 12) -> list[dict[str, Any]]:
    """Rich per-function signatures for multi-tier clone detection."""
    raw, nodes = _function_nodes_for(source, lang)
    if not nodes:
        return []
    out: list[dict[str, Any]] = []
    for node in nodes:
        sig = ts_queries.build_signature(node, raw, min_lines, min_tokens)
        if sig is not None:
            out.append(sig)
    return out


def count_tokens(source: Any, lang: str) -> tuple[int, int]:
    """Return `(total_tokens, distinct_tokens)` over AST leaves — Halstead-lite inputs."""
    tree, raw = _parse_bytes(source, lang)
    if tree is None:
        return (0, 0)
    return ts_queries.count_tokens_in_tree(tree, raw)


def extract_function_fingerprints(source: Any, lang: str, min_lines: int = 4) -> list[tuple[str, int, str, int]]:
    """Return `(name, line, fingerprint, line_count)` for each non-trivial function body."""
    raw, nodes = _function_nodes_for(source, lang)
    if not nodes:
        return []
    out: list[tuple[str, int, str, int]] = []
    for node in nodes:
        fp = ts_queries.build_fingerprint(node, raw, min_lines)
        if fp is not None:
            out.append(fp)
    return out


def supported_languages() -> set[str]:
    """Return distinct tree-sitter language names this engine maps extensions to."""
    return set(EXT_LANG.values())


def function_metrics(source: Any, lang: str) -> list[dict[str, Any]]:
    """Return per-function metrics dicts `{name, line, length, params, complexity, depth}`."""
    raw, nodes = _function_nodes_for(source, lang)
    if not nodes:
        return []
    return [ts_queries.single_function_metrics(node, raw) for node in nodes]
