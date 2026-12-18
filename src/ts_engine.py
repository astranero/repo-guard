#!/usr/bin/env python3
"""
ts_engine — tree-sitter multi-language structural core.

Provides real AST-based symbol extraction (functions, methods, classes) across
35+ languages via tree-sitter-language-pack. Detectors (drift, slop, taste) use
this instead of regex line-matching for non-Python languages.

Degrades gracefully: if tree-sitter-language-pack is unavailable, HAS_TS is
False and callers fall back to their regex paths. Nothing here raises on import.
"""
from functools import lru_cache

try:
    from tree_sitter_language_pack import get_parser as _get_parser
    HAS_TS = True
except Exception:  # pragma: no cover - environment without wheels
    HAS_TS = False


# ─── Extension → tree-sitter language name ───────────────────────────────────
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

FUNC_TYPES = {
    "function_definition", "function_declaration", "function_item",
    "method_declaration", "method_definition", "function",
    "constructor_declaration", "method", "singleton_method",
}
EXPR_FUNC_TYPES = {"arrow_function", "function_expression"}

_NAMING_PARENTS = {
    "variable_declarator", "pair", "public_field_definition",
    "field_definition", "assignment_expression", "property_signature",
}

CLASS_TYPES = {
    "class_definition", "class_declaration", "class_specifier", "class",
    "struct_item", "struct_type", "struct_specifier",
    "interface_declaration", "trait_item", "enum_declaration", "enum_item",
    "type_declaration", "object_declaration",
}
_BODY_TYPES = {
    "block", "body", "compound_statement", "function_body", "class_body",
    "declaration_list", "parameters", "parameter_list", "formal_parameters",
    "field_declaration_list",
}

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


def language_for_ext(ext: str):
    """Return the tree-sitter language name for a file extension, or None."""
    return EXT_LANG.get(ext.lower())


def canonical_style(lang: str):
    """Canonical function-naming style for a language, or None if unknown."""
    return CANONICAL_FUNC_STYLE.get(lang)


def allowed_styles(lang: str):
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
        return 'other'
    core = name.strip('_')
    if not core:
        return 'other'
    if core[0].isupper():
        return 'PascalCase'
    has_underscore = '_' in core
    has_upper = any(c.isupper() for c in core)
    if has_underscore and not has_upper:
        return 'snake_case'
    if has_upper and not has_underscore:
        return 'camelCase'
    if not has_underscore and not has_upper:
        return 'lower'
    return 'other'  # mixed snake+camel — unusual


def _is_function_node(node, source: bytes) -> bool:
    """Is this node a function DECLARATION worth measuring?

    Plain declarations always count. Function expressions count only when a
    binding gives them a name — `const f = () => {}` is a declared function,
    `xs.map(x => x * 2)` is not, and treating every inline callback as one would
    flood clone detection and complexity reports with noise.
    """
    # `is_named` excludes anonymous TOKENS. FUNC_TYPES contains 'function' for
    # the grammars whose function node is literally named that, but in JS/TS the
    # `function` KEYWORD is also a node of type 'function' — so every keyword was
    # being counted as a 1-line, complexity-1 function called '?'.
    if not node.is_named:
        return False
    if node.type in FUNC_TYPES:
        return True
    return node.type in EXPR_FUNC_TYPES and _name_of(node, source) is not None


@lru_cache(maxsize=None)
def _parser(lang: str):
    return _get_parser(lang)


def _decode(node, source: bytes) -> str:
    """Decode the byte span of a Tree-sitter node as UTF-8."""
    return source[node.start_byte:node.end_byte].decode("utf-8", "replace")


def _declarator_name(node, source: bytes):
    """Descend C/C++ nested declarator chains to recover the function identifier."""
    decl_idents = (
        "identifier", "field_identifier", "qualified_identifier",
        "operator_name", "destructor_name",
    )
    decl = node.child_by_field_name("declarator")
    while decl is not None:
        if decl.type in decl_idents:
            return _decode(decl, source)
        nxt = decl.child_by_field_name("declarator")
        if nxt is None:
            nxt = next(
                (c for c in decl.children if c.type.endswith("declarator") or c.type in decl_idents[:3]),
                None,
            )
        decl = nxt
    return None


def _expr_binding_name(node, source: bytes):
    """Borrow the binding name for named JS/TS function expressions."""
    parent = node.parent
    if parent is None or parent.type not in _NAMING_PARENTS:
        return None
    for field in ("name", "key", "left", "property"):
        bound = parent.child_by_field_name(field)
        if bound is not None:
            return _decode(bound, source)
    return None


def _fallback_ident_name(node, source: bytes):
    """Shallow BFS for the first identifier child outside body/parameter subtrees."""
    ident_types = (
        "identifier", "field_identifier", "type_identifier",
        "name", "constant", "simple_identifier",
    )
    stack = list(node.children)
    while stack:
        child = stack.pop(0)
        if child.type in _BODY_TYPES:
            continue
        if child.type in ident_types:
            return _decode(child, source)
        stack.extend(child.children)
    return None


def _name_of(node, source: bytes):
    """Resolve the declared name of a function/class node."""
    named = node.child_by_field_name("name")
    if named is not None:
        return _decode(named, source)
    decl_name = _declarator_name(node, source)
    if decl_name is not None:
        return decl_name
    if node.type in EXPR_FUNC_TYPES:
        return _expr_binding_name(node, source)
    return _fallback_ident_name(node, source)


def can_parse(lang: str | None) -> bool:
    """Return True when Tree-sitter is installed and has a parser for `lang`."""
    if not HAS_TS or not lang:
        return False
    try:
        _parser(lang)
        return True
    except Exception:
        return False


def _parse_bytes(source, lang: str):
    """Parse `source` into `(tree, raw_bytes)` or return `(None, b'')`."""
    if not HAS_TS or not lang:
        return None, b""
    raw = source.encode("utf-8") if isinstance(source, str) else source
    try:
        return _parser(lang).parse(raw), raw
    except Exception:
        return None, b""


def _symbol_bucket(node, raw: bytes):
    """Classify a CST node into `'functions'`, `'classes'`, or `None`."""
    if _is_function_node(node, raw):
        return "functions"
    if node.type in CLASS_TYPES and node.is_named:
        return "classes"
    return None


def extract_symbols(source, lang: str) -> dict:
    """Parse `source` and return declared functions and classes."""
    result = {"functions": [], "classes": []}
    tree, raw = _parse_bytes(source, lang)
    if tree is None:
        return result

    seen = set()
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        bucket = _symbol_bucket(node, raw)
        if bucket:
            name = _name_of(node, raw)
            key = (bucket, name, node.start_point[0] + 1)
            if name and key not in seen:
                seen.add(key)
                result[bucket].append((name, key[2], style_of(name)))
        stack.extend(node.children)
    return result


def extract_functions(source, lang: str):
    """Convenience: list of (name, line, style) for functions/methods only."""
    return extract_symbols(source, lang)['functions']


import hashlib as _hashlib
import re as _re

_COMMENT_RE = _re.compile(r'(#|//).*?$|/\*.*?\*/', _re.MULTILINE | _re.DOTALL)
_WS_RE = _re.compile(r'\s+')


def _normalize_body(text: str) -> str:
    """Normalize a code block for clone comparison: strip comments + whitespace.

    Catches Type-1 (identical) and whitespace/comment-only-different clones.
    (Type-2 renamed-identifier clones would need identifier abstraction — not
    done here, kept conservative to avoid false positives.)
    """
    text = _COMMENT_RE.sub('', text)
    return _WS_RE.sub(' ', text).strip()


def _leaf_types(node):
    """Ordered list of leaf node types under `node` (identifier NAMES abstracted
    away — every identifier becomes 'identifier', so renamed code matches)."""
    leaves = []
    stack = [node]
    while stack:
        n = stack.pop()
        if not n.children:
            if n.type.strip():
                leaves.append(n.type)
        else:
            stack.extend(reversed(n.children))
    return leaves


_SIGNATURE_BODY_TYPES = (
    "block", "compound_statement", "statement_block", "function_body", "body", "suite",
)


def _find_body(node, body_types=_SIGNATURE_BODY_TYPES):
    """Locate the body child of a function node by field name or fallback type."""
    body = node.child_by_field_name("body")
    if body is not None:
        return body
    return next((ch for ch in node.children if ch.type in body_types), None)


def _build_signature(node, raw: bytes, min_lines: int, min_tokens: int):
    """Build a clone-detection signature dict for one function node, or return None."""
    body = _find_body(node)
    if body is None:
        return None
    line_count = body.end_point[0] - body.start_point[0] + 1
    leaves = _leaf_types(body)
    if line_count < min_lines or len(leaves) < min_tokens:
        return None
    text = _decode(body, raw)
    raw_hash = _hashlib.sha256(_normalize_body(text).encode()).hexdigest()[:16]
    struct_hash = _hashlib.sha256(" ".join(leaves).encode()).hexdigest()[:16]
    shingles = (
        frozenset(tuple(leaves[i:i + 5]) for i in range(len(leaves) - 4))
        or frozenset((t,) for t in leaves)
    )
    return {
        "name": _name_of(node, raw) or "?",
        "line": node.start_point[0] + 1,
        "length": line_count,
        "raw": raw_hash,
        "struct": struct_hash,
        "shingles": shingles,
    }


def function_signatures(source, lang: str, min_lines: int = 4, min_tokens: int = 12):
    """Rich per-function signatures for multi-tier clone detection."""
    tree, raw = _parse_bytes(source, lang)
    if tree is None:
        return []
    out = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function_node(node, raw):
            sig = _build_signature(node, raw, min_lines, min_tokens)
            if sig is not None:
                out.append(sig)
        stack.extend(node.children)
    return out


def count_tokens(source, lang: str):
    """(total_tokens, distinct_tokens) over AST leaves — Halstead-lite inputs.

    Leaves are the terminal nodes of the parse tree (operators, keywords,
    identifiers, literals). `distinct` keys on (node_type, text) so `foo` and
    `bar` count as different operands while both are `identifier` nodes.

    This approximates Halstead vocabulary/length without a per-language operator
    table; it is a proxy, not textbook Halstead. Returns (0, 0) when unavailable.
    """
    if not HAS_TS or not lang:
        return (0, 0)
    if isinstance(source, str):
        source = source.encode('utf-8')
    try:
        tree = _parser(lang).parse(source)
    except Exception:
        return (0, 0)
    total = 0
    distinct = set()
    stack = [tree.root_node]
    while stack:
        n = stack.pop()
        if n.children:
            stack.extend(n.children)
            continue
        if not n.type.strip() or n.type in ('comment',):
            continue
        total += 1
        distinct.add((n.type, source[n.start_byte:n.end_byte][:40]))
    return (total, len(distinct))


def jaccard(a, b) -> float:
    """Jaccard similarity of two shingle sets."""
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def _build_fingerprint(node, raw: bytes, min_lines: int):
    """Build `(name, line, fp, line_count)` for one function node, or return None."""
    body = _find_body(node, ("block", "compound_statement", "statement_block", "function_body", "body"))
    if body is None:
        return None
    line_count = body.end_point[0] - body.start_point[0] + 1
    if line_count < min_lines:
        return None
    norm = _normalize_body(_decode(body, raw))
    if len(norm) < 40:
        return None
    fp = _hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
    return (_name_of(node, raw) or "?", node.start_point[0] + 1, fp, line_count)


def extract_function_fingerprints(source, lang: str, min_lines: int = 4):
    """Return `(name, line, fingerprint, line_count)` for each non-trivial function body."""
    tree, raw = _parse_bytes(source, lang)
    if tree is None:
        return []
    out = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function_node(node, raw):
            fp = _build_fingerprint(node, raw, min_lines)
            if fp is not None:
                out.append(fp)
        stack.extend(node.children)
    return out


def supported_languages() -> set:
    """Distinct tree-sitter language names this engine maps extensions to."""
    return set(EXT_LANG.values())


# Nodes that add a branch → +1 cyclomatic complexity (McCabe).
_DECISION_TYPES = {
    "if_statement", "if_expression", "elif_clause", "elsif", "else_if_clause",
    "for_statement", "for_in_statement", "for_expression", "enhanced_for_statement",
    "while_statement", "while_expression", "do_statement",
    "case", "when", "when_entry", "switch_case", "match_arm", "case_statement",
    "catch_clause", "except_clause", "rescue_clause",
    "conditional_expression", "ternary_expression",
    "boolean_operator", "&&", "||", "for_in_clause", "if_clause",
}
_BLOCK_TYPES = {
    "block", "compound_statement", "statement_block", "function_body", "suite",
}
_PARAM_CONTAINER = {"parameters", "parameter_list", "formal_parameters", "argument_list"}
_PARAM_TYPES = {
    "identifier", "typed_parameter", "typed_default_parameter", "default_parameter",
    "parameter", "required_parameter", "optional_parameter", "simple_parameter",
    "self_parameter", "variadic_parameter", "shorthand_property_identifier_pattern",
    "parameter_declaration",
}


def _tally_params(container) -> int:
    """Count parameter children inside a parameter-list node, ignoring C `(void)`."""
    params = [
        ch for ch in container.children
        if ch.type in _PARAM_TYPES or ch.type.endswith("parameter")
    ]
    if len(params) == 1 and params[0].type == "parameter_declaration":
        text = params[0].text
        if text is not None and text.strip() == b"void":
            return 0
    return len(params)


def _find_param_container(fn_node):
    """Locate parameter list directly or nested inside a C/C++ declarator chain."""
    queue = [fn_node]
    while queue:
        node = queue.pop(0)
        for ch in node.children:
            if ch.type in _PARAM_CONTAINER:
                return ch
            if ch.type.endswith("declarator"):
                queue.append(ch)
    return fn_node.child_by_field_name("parameters")


def _count_params(fn_node) -> int:
    """Number of declared parameters for a function node across grammars."""
    container = _find_param_container(fn_node)
    return _tally_params(container) if container is not None else 0


def _complexity_and_depth(body_node):
    """Cyclomatic complexity (1 + decision nodes) and max block-nesting depth."""
    complexity = 1
    max_depth = 0
    stack = [(body_node, 0)]
    while stack:
        node, depth = stack.pop()
        if node.type in _DECISION_TYPES:
            complexity += 1
        child_depth = depth
        if node.type in _BLOCK_TYPES:
            child_depth = depth + 1
            max_depth = max(max_depth, child_depth)
        for ch in node.children:
            stack.append((ch, child_depth))
    return complexity, max_depth


def _single_function_metrics(node, raw: bytes) -> dict:
    """Compute `{name, line, length, params, complexity, depth}` for one function node."""
    body = _find_body(node, _BLOCK_TYPES)
    complexity, depth = _complexity_and_depth(body) if body is not None else (1, 0)
    return {
        "name": _name_of(node, raw) or "?",
        "line": node.start_point[0] + 1,
        "length": node.end_point[0] - node.start_point[0] + 1,
        "params": _count_params(node),
        "complexity": complexity,
        "depth": depth,
    }


def function_metrics(source, lang: str):
    """Per-function metrics: list of dicts {name,line,length,params,complexity,depth}."""
    tree, raw = _parse_bytes(source, lang)
    if tree is None:
        return []
    out = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function_node(node, raw):
            out.append(_single_function_metrics(node, raw))
        stack.extend(node.children)
    return out
