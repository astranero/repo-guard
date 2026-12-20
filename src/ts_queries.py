#!/usr/bin/env python3
"""
ts_queries — Pure Tree-sitter CST node inspection, clone signatures, and complexity queries.

Provides node-level structural analysis (identifier resolution, body normalization,
clone signatures/fingerprints, Halstead token counts, McCabe cyclomatic complexity,
and nesting depth) without holding parser state.
"""
from __future__ import annotations

import hashlib as _hashlib
import re as _re
from typing import Any

EXPR_FUNC_TYPES = frozenset({"arrow_function", "function_expression"})

_NAMING_PARENTS = frozenset({
    "variable_declarator", "pair", "public_field_definition",
    "field_definition", "assignment_expression", "property_signature",
})
_BODY_TYPES = frozenset({
    "block", "body", "compound_statement", "function_body", "class_body",
    "declaration_list", "parameters", "parameter_list", "formal_parameters",
    "field_declaration_list",
})
_DECL_IDENTS = frozenset({
    "identifier", "field_identifier", "qualified_identifier",
    "operator_name", "destructor_name",
})
_DECL_CHILD_IDENTS = frozenset({
    "identifier", "field_identifier", "qualified_identifier",
})
_FALLBACK_IDENT_TYPES = frozenset({
    "identifier", "field_identifier", "type_identifier",
    "name", "constant", "simple_identifier",
})

_COMMENT_RE = _re.compile(r"(?:#|//)[^\n]*|/\*[\s\S]*?\*/")

SIGNATURE_BODY_TYPES = frozenset({
    "block", "compound_statement", "statement_block", "function_body", "body", "suite",
})
FINGERPRINT_BODY_TYPES = frozenset({
    "block", "compound_statement", "statement_block", "function_body", "body",
})

# Nodes that add a branch -> +1 cyclomatic complexity (McCabe).
DECISION_TYPES = frozenset({
    "if_statement", "if_expression", "elif_clause", "elsif", "else_if_clause",
    "for_statement", "for_in_statement", "for_expression", "enhanced_for_statement",
    "while_statement", "while_expression", "do_statement",
    "case", "when", "when_entry", "switch_case", "match_arm", "case_statement",
    "catch_clause", "except_clause", "rescue_clause",
    "conditional_expression", "ternary_expression",
    "boolean_operator", "&&", "||", "for_in_clause", "if_clause",
})
BLOCK_TYPES = frozenset({
    "block", "compound_statement", "statement_block", "function_body", "suite",
})
_PARAM_CONTAINER = frozenset({"parameters", "parameter_list", "formal_parameters", "argument_list"})
_PARAM_TYPES = frozenset({
    "identifier", "typed_parameter", "typed_default_parameter", "default_parameter",
    "parameter", "required_parameter", "optional_parameter", "simple_parameter",
    "self_parameter", "variadic_parameter", "shorthand_property_identifier_pattern",
    "parameter_declaration",
})


def decode_node(node: Any, source: bytes) -> str:
    """Decode the byte span of a Tree-sitter node as UTF-8."""
    return source[node.start_byte:node.end_byte].decode("utf-8", "replace")


def _declarator_name(node: Any, source: bytes) -> str | None:
    """Descend C/C++ nested declarator chains to recover the function identifier."""
    decl = node.child_by_field_name("declarator")
    while decl is not None:
        if decl.type in _DECL_IDENTS:
            return decode_node(decl, source)
        nxt = decl.child_by_field_name("declarator")
        if nxt is None:
            nxt = next(
                (c for c in decl.children if c.type.endswith("declarator") or c.type in _DECL_CHILD_IDENTS),
                None,
            )
        decl = nxt
    return None


def _expr_binding_name(node: Any, source: bytes) -> str | None:
    """Borrow the binding name for named JS/TS function expressions."""
    parent = node.parent
    if parent is None or parent.type not in _NAMING_PARENTS:
        return None
    for field in ("name", "key", "left", "property"):
        bound = parent.child_by_field_name(field)
        if bound is not None:
            return decode_node(bound, source)
    return None


def _fallback_ident_name(node: Any, source: bytes) -> str | None:
    """Shallow BFS for the first identifier child outside body/parameter subtrees."""
    stack = list(node.children)
    while stack:
        child = stack.pop(0)
        ctype = child.type
        if ctype in _BODY_TYPES:
            continue
        if ctype in _FALLBACK_IDENT_TYPES:
            return decode_node(child, source)
        if child.child_count:
            stack.extend(child.children)
    return None


def name_of(node: Any, source: bytes) -> str | None:
    """Resolve the declared name of a function/class node."""
    named = node.child_by_field_name("name")
    if named is not None:
        return decode_node(named, source)
    decl_name = _declarator_name(node, source)
    if decl_name is not None:
        return decl_name
    if node.type in EXPR_FUNC_TYPES:
        return _expr_binding_name(node, source)
    return _fallback_ident_name(node, source)


def normalize_body(text: str) -> str:
    """Normalize a code block for clone comparison: strip comments and collapse whitespace."""
    if "#" in text or "//" in text or "/*" in text:
        text = _COMMENT_RE.sub("", text)
    return " ".join(text.split())


def leaf_types(node: Any) -> list[str]:
    """Return ordered leaf node types under `node` with identifier names abstracted away."""
    leaves: list[str] = []
    append = leaves.append
    cursor = node.walk()
    goto_first = cursor.goto_first_child
    goto_next = cursor.goto_next_sibling
    goto_parent = cursor.goto_parent
    depth = 0
    while True:
        while goto_first():
            depth += 1
        nt = cursor.node.type
        if nt and not nt.isspace():
            append(nt)
        while depth > 0 and not goto_next():
            goto_parent()
            depth -= 1
        if depth == 0:
            break
    return leaves


def find_body(node: Any, body_types: frozenset[str] = SIGNATURE_BODY_TYPES) -> Any:
    """Locate the body child of a function node by field name or fallback type."""
    body = node.child_by_field_name("body")
    if body is not None:
        return body
    return next((ch for ch in node.children if ch.type in body_types), None)


def build_signature(node: Any, raw: bytes, min_lines: int, min_tokens: int) -> dict[str, Any] | None:
    """Build a clone-detection signature dict for one function node, or return None."""
    body = find_body(node)
    if body is None:
        return None
    line_count = body.end_point[0] - body.start_point[0] + 1
    if line_count < min_lines:
        return None
    leaves = leaf_types(body)
    if len(leaves) < min_tokens:
        return None
    text = decode_node(body, raw)
    raw_hash = _hashlib.sha256(normalize_body(text).encode()).hexdigest()[:16]
    struct_hash = _hashlib.sha256(" ".join(leaves).encode()).hexdigest()[:16]
    shingles = (
        frozenset(zip(leaves, leaves[1:], leaves[2:], leaves[3:], leaves[4:]))
        or frozenset((t,) for t in leaves)
    )
    return {
        "name": name_of(node, raw) or "?",
        "line": node.start_point[0] + 1,
        "length": line_count,
        "raw": raw_hash,
        "struct": struct_hash,
        "shingles": shingles,
    }


def count_tokens_in_tree(tree: Any, raw: bytes) -> tuple[int, int]:
    """Return `(total_tokens, distinct_tokens)` over AST leaves for Halstead-lite metrics."""
    total = 0
    distinct: set[tuple[str, bytes]] = set()
    add_distinct = distinct.add
    stack = [tree.root_node]
    pop = stack.pop
    extend = stack.extend
    while stack:
        n = pop()
        if n.child_count:
            extend(n.children)
            continue
        nt = n.type
        if not nt or nt.isspace() or nt == "comment":
            continue
        total += 1
        add_distinct((nt, raw[n.start_byte:n.end_byte][:40]))
    return (total, len(distinct))


def jaccard(a: frozenset[Any] | set[Any], b: frozenset[Any] | set[Any]) -> float:
    """Compute Jaccard similarity of two shingle sets."""
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def build_fingerprint(node: Any, raw: bytes, min_lines: int) -> tuple[str, int, str, int] | None:
    """Build `(name, line, fp, line_count)` for one function node, or return None."""
    body = find_body(node, FINGERPRINT_BODY_TYPES)
    if body is None:
        return None
    line_count = body.end_point[0] - body.start_point[0] + 1
    if line_count < min_lines:
        return None
    norm = normalize_body(decode_node(body, raw))
    if len(norm) < 40:
        return None
    fp = _hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
    return (name_of(node, raw) or "?", node.start_point[0] + 1, fp, line_count)


def _tally_params(container: Any) -> int:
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


def _find_param_container(fn_node: Any) -> Any:
    """Locate parameter list directly or nested inside a C/C++ declarator chain."""
    queue = [fn_node]
    while queue:
        node = queue.pop(0)
        for ch in node.children:
            ctype = ch.type
            if ctype in _PARAM_CONTAINER:
                return ch
            if ctype.endswith("declarator"):
                queue.append(ch)
    return fn_node.child_by_field_name("parameters")


def count_params(fn_node: Any) -> int:
    """Return number of declared parameters for a function node across grammars."""
    container = _find_param_container(fn_node)
    return _tally_params(container) if container is not None else 0


def complexity_and_depth(body_node: Any) -> tuple[int, int]:
    """Compute cyclomatic complexity (`1 + decision nodes`) and max block-nesting depth."""
    complexity = 1
    max_depth = 0
    decision_types = DECISION_TYPES
    block_types = BLOCK_TYPES
    stack = [(body_node, 0)]
    pop = stack.pop
    append = stack.append
    while stack:
        node, depth = pop()
        ntype = node.type
        if ntype in decision_types:
            complexity += 1
        child_depth = depth
        if ntype in block_types:
            child_depth = depth + 1
            if child_depth > max_depth:
                max_depth = child_depth
        if node.child_count:
            for ch in node.children:
                append((ch, child_depth))
    return complexity, max_depth


def single_function_metrics(node: Any, raw: bytes) -> dict[str, Any]:
    """Compute `{name, line, length, params, complexity, depth}` for one function node."""
    body = find_body(node, BLOCK_TYPES)
    complexity, depth = complexity_and_depth(body) if body is not None else (1, 0)
    return {
        "name": name_of(node, raw) or "?",
        "line": node.start_point[0] + 1,
        "length": node.end_point[0] - node.start_point[0] + 1,
        "params": count_params(node),
        "complexity": complexity,
        "depth": depth,
    }
