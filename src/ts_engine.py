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
    '.py': 'python', '.pyi': 'python',
    '.js': 'javascript', '.jsx': 'javascript', '.mjs': 'javascript', '.cjs': 'javascript',
    '.ts': 'typescript', '.tsx': 'tsx',
    '.rs': 'rust',
    '.go': 'go',
    '.java': 'java',
    '.c': 'c', '.h': 'c',
    '.cpp': 'cpp', '.cc': 'cpp', '.cxx': 'cpp', '.hpp': 'cpp', '.hh': 'cpp',
    '.rb': 'ruby',
    '.php': 'php',
    '.cs': 'csharp',
    '.kt': 'kotlin', '.kts': 'kotlin',
    '.swift': 'swift',
    '.scala': 'scala',
    '.lua': 'lua',
    '.sh': 'bash', '.bash': 'bash',
    '.pl': 'perl', '.pm': 'perl',
    '.r': 'r',
}

FUNC_TYPES = {
    'function_definition', 'function_declaration', 'function_item',
    'method_declaration', 'method_definition', 'function',
    'constructor_declaration', 'method', 'singleton_method',
}
# Function *expressions* — `const f = () => {}`, `const f = function () {}`.
# These dominate modern JS/TS, so ignoring them left `extract_functions` blind to
# most of a typical module. They count ONLY when a name can be recovered from the
# enclosing binding: an anonymous inline callback (`xs.map(x => x * 2)`) is not a
# declared function and counting it would flood naming and metric reports.
EXPR_FUNC_TYPES = {'arrow_function', 'function_expression'}

# Parent node types that give a function expression its name.
_NAMING_PARENTS = {
    'variable_declarator', 'pair', 'public_field_definition',
    'field_definition', 'assignment_expression', 'property_signature',
}

CLASS_TYPES = {
    'class_definition', 'class_declaration', 'class_specifier', 'class',
    'struct_item', 'struct_type', 'struct_specifier',
    'interface_declaration', 'trait_item', 'enum_declaration', 'enum_item',
    'type_declaration', 'object_declaration',
}
# Node types whose subtrees we do NOT descend into when resolving a name
# (prevents grabbing identifiers from the function body / parameters).
_BODY_TYPES = {
    'block', 'body', 'compound_statement', 'function_body', 'class_body',
    'declaration_list', 'parameters', 'parameter_list', 'formal_parameters',
    'field_declaration_list',
}


# Canonical function-naming style per language (deterministic, not statistical).
# Sources: PEP 8 (py), Rust RFC 430, Effective Go, Airbnb/TS, Oracle Java.
# 'mixedCaps' (Go) accepts both PascalCase (exported) and camelCase (unexported).
# Only languages with a *single, unambiguous* community convention are listed.
# PHP and C++ are deliberately omitted — their ecosystems genuinely mix
# snake_case and camelCase for functions, so flagging either produces false
# positives (validated on DVWA / real PHP).
CANONICAL_FUNC_STYLE = {
    'python': 'snake_case', 'rust': 'snake_case', 'c': 'snake_case', 'ruby': 'snake_case',
    'javascript': 'camelCase', 'typescript': 'camelCase', 'tsx': 'camelCase',
    'java': 'camelCase', 'csharp': 'PascalCase', 'kotlin': 'camelCase',
    'swift': 'camelCase', 'scala': 'camelCase',
    'go': 'mixedCaps',
}
# 'lower' (a bare lowercase word) is acceptable under every convention.
# PascalCase is allowed in camelCase languages too: JS/TS/Java constructors and
# factory functions are conventionally PascalCase (validated on NodeGoat).
STYLE_ALLOWED = {
    'snake_case': {'snake_case', 'lower'},
    'camelCase': {'camelCase', 'PascalCase', 'lower'},
    'PascalCase': {'PascalCase', 'camelCase', 'lower'},
    'mixedCaps': {'camelCase', 'PascalCase', 'lower'},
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


def _name_of(node, source: bytes):
    """Resolve the declared name of a function/class node."""
    named = node.child_by_field_name('name')
    if named is not None:
        return source[named.start_byte:named.end_byte].decode('utf-8', 'replace')

    # C/C++ have no `name` field: the name sits under `declarator`, wrapped in
    # pointer/array declarators. Descend that explicitly, because the first
    # identifier-like child of the node itself is the RETURN TYPE — which is how
    # `sds *sdssplitargs(...)` came back as "sds", making 23 of sds.c's 45
    # functions report under the same wrong name.
    decl = node.child_by_field_name('declarator')
    while decl is not None:
        if decl.type in ('identifier', 'field_identifier', 'qualified_identifier',
                         'operator_name', 'destructor_name'):
            return source[decl.start_byte:decl.end_byte].decode('utf-8', 'replace')
        nxt = decl.child_by_field_name('declarator')
        if nxt is None:
            nxt = next((c for c in decl.children
                        if c.type.endswith('declarator')
                        or c.type in ('identifier', 'field_identifier',
                                      'qualified_identifier')), None)
        decl = nxt

    # A function expression has no name of its own — it borrows the name of the
    # binding it is assigned to (`const createInstance = (...) => {...}`).
    if node.type in EXPR_FUNC_TYPES:
        parent = node.parent
        if parent is None or parent.type not in _NAMING_PARENTS:
            return None          # anonymous inline callback — not a declaration
        for field in ('name', 'key', 'left', 'property'):
            bound = parent.child_by_field_name(field)
            if bound is not None:
                return source[bound.start_byte:bound.end_byte].decode('utf-8', 'replace')
        return None

    # Fallback: shallow search for the first identifier-like child, without
    # descending into the body/parameters (handles C/C++ nested declarators).
    stack = list(node.children)
    while stack:
        n = stack.pop(0)
        if n.type in _BODY_TYPES:
            continue
        if n.type in ('identifier', 'field_identifier', 'type_identifier',
                      'name', 'constant', 'simple_identifier'):
            return source[n.start_byte:n.end_byte].decode('utf-8', 'replace')
        stack.extend(n.children)
    return None


def extract_symbols(source, lang: str) -> dict:
    """Parse `source` and return declared functions and classes.

    Returns {'functions': [(name, line, style)], 'classes': [(name, line, style)]}.
    Empty result (never raises) when tree-sitter is unavailable, the language is
    unknown, or parsing fails.
    """
    result = {'functions': [], 'classes': []}
    if not HAS_TS or not lang:
        return result
    if isinstance(source, str):
        source = source.encode('utf-8')
    try:
        parser = _parser(lang)
        tree = parser.parse(source)
    except Exception:
        return result

    seen = set()  # dedupe by (kind, name, line)
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        ntype = node.type
        bucket = None
        if _is_function_node(node, source):
            bucket = 'functions'
        elif ntype in CLASS_TYPES and node.is_named:
            bucket = 'classes'
        if bucket:
            name = _name_of(node, source)
            if name:
                line = node.start_point[0] + 1
                key = (bucket, name, line)
                if key not in seen:
                    seen.add(key)
                    result[bucket].append((name, line, style_of(name)))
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


def function_signatures(source, lang: str, min_lines: int = 4, min_tokens: int = 12):
    """Rich per-function signatures for multi-tier clone detection.

    Each entry: {name, line, length, raw, struct, shingles}
      - raw    : hash of whitespace/comment-normalized body   (Type-1: identical)
      - struct : hash of the leaf-type sequence               (Type-2: renamed)
      - shingles: frozenset of 5-gram leaf-type windows        (Type-3: similar)
    """
    out = []
    if not HAS_TS or not lang:
        return out
    if isinstance(source, str):
        source = source.encode('utf-8')
    try:
        tree = _parser(lang).parse(source)
    except Exception:
        return out

    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function_node(node, source):
            body = node.child_by_field_name('body')
            if body is None:
                for ch in node.children:
                    if ch.type in ('block', 'compound_statement', 'statement_block',
                                   'function_body', 'body', 'suite'):
                        body = ch
                        break
            if body is not None:
                line_count = body.end_point[0] - body.start_point[0] + 1
                leaves = _leaf_types(body)
                if line_count >= min_lines and len(leaves) >= min_tokens:
                    text = source[body.start_byte:body.end_byte].decode('utf-8', 'replace')
                    raw = _hashlib.sha256(_normalize_body(text).encode()).hexdigest()[:16]
                    struct = _hashlib.sha256(' '.join(leaves).encode()).hexdigest()[:16]
                    k = 5
                    shingles = frozenset(
                        tuple(leaves[i:i + k]) for i in range(len(leaves) - k + 1)
                    ) or frozenset((t,) for t in leaves)
                    out.append({
                        'name': _name_of(node, source) or '?',
                        'line': node.start_point[0] + 1,
                        'length': line_count, 'raw': raw, 'struct': struct,
                        'shingles': shingles,
                    })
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


def extract_function_fingerprints(source, lang: str, min_lines: int = 4):
    """Yield (name, line, fingerprint, line_count) for each function body.

    Only functions whose body spans >= min_lines are fingerprinted, so trivial
    one-liners (getters, stubs) don't create clone noise.
    """
    out = []
    if not HAS_TS or not lang:
        return out
    if isinstance(source, str):
        source = source.encode('utf-8')
    try:
        parser = _parser(lang)
        tree = parser.parse(source)
    except Exception:
        return out

    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function_node(node, source):
            body = node.child_by_field_name('body')
            if body is None:
                for ch in node.children:
                    if ch.type in ('block', 'compound_statement', 'statement_block',
                                   'function_body', 'body'):
                        body = ch
                        break
            if body is not None:
                line_count = body.end_point[0] - body.start_point[0] + 1
                if line_count >= min_lines:
                    text = source[body.start_byte:body.end_byte].decode('utf-8', 'replace')
                    norm = _normalize_body(text)
                    if len(norm) >= 40:  # ignore tiny bodies
                        name = _name_of(node, source) or '?'
                        fp = _hashlib.sha256(norm.encode('utf-8')).hexdigest()[:16]
                        out.append((name, node.start_point[0] + 1, fp, line_count))
        stack.extend(node.children)
    return out


def supported_languages() -> set:
    """Distinct tree-sitter language names this engine maps extensions to."""
    return set(EXT_LANG.values())


# Nodes that add a branch → +1 cyclomatic complexity (McCabe).
_DECISION_TYPES = {
    'if_statement', 'if_expression', 'elif_clause', 'elsif', 'else_if_clause',
    'for_statement', 'for_in_statement', 'for_expression', 'enhanced_for_statement',
    'while_statement', 'while_expression', 'do_statement',
    'case', 'when', 'when_entry', 'switch_case', 'match_arm', 'case_statement',
    'catch_clause', 'except_clause', 'rescue_clause',
    'conditional_expression', 'ternary_expression',
    'boolean_operator',  # python `and`/`or`
    '&&', '||',          # js/go/java/rust short-circuit tokens
    # Comprehension clauses are real branches. Omitting them made us report
    # complexity 1 for `[x for x in xs if not any(p in ex for p in x)]`, where
    # radon (independent implementation) correctly reports 4 — a systematic
    # UNDER-count on a gated metric, found by differential testing.
    'for_in_clause', 'if_clause',
}
_BLOCK_TYPES = {
    'block', 'compound_statement', 'statement_block', 'function_body', 'suite',
}
_PARAM_CONTAINER = {'parameters', 'parameter_list', 'formal_parameters', 'argument_list'}
_PARAM_TYPES = {
    'identifier', 'typed_parameter', 'typed_default_parameter', 'default_parameter',
    'parameter', 'required_parameter', 'optional_parameter', 'simple_parameter',
    'self_parameter', 'variadic_parameter', 'shorthand_property_identifier_pattern',
    'parameter_declaration',        # C / C++
}


def _count_params(fn_node) -> int:
    """Number of declared parameters.

    In most grammars the parameter container is a direct child. C/C++ nest it
    inside `function_declarator` (`sds *f(int a, int b)` → declarator →
    parameter_list), so a direct-children-only scan returned 0 for EVERY C
    function — and the "too many parameters" check silently never fired for
    that language. The declarator chain is followed here for that reason.
    """
    def tally(container) -> int:
        params = [c for c in container.children
                  if c.type in _PARAM_TYPES or c.type.endswith('parameter')]
        # C spells "no parameters" as `f(void)`, which parses as one
        # parameter_declaration. It is a declaration of emptiness, not an argument.
        if len(params) == 1 and params[0].type == 'parameter_declaration':
            text = params[0].text
            if text is not None and text.strip() == b'void':
                return 0
        return len(params)

    queue = [fn_node]
    while queue:
        node = queue.pop(0)
        for ch in node.children:
            if ch.type in _PARAM_CONTAINER:
                return tally(ch)
            if ch.type.endswith('declarator'):
                queue.append(ch)

    named = fn_node.child_by_field_name('parameters')
    return tally(named) if named is not None else 0


def _complexity_and_depth(body_node):
    """Cyclomatic complexity (1 + decision nodes) and max block-nesting depth."""
    complexity = 1
    max_depth = 0
    # iterative DFS carrying current block depth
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


def function_metrics(source, lang: str):
    """Per-function metrics: list of dicts {name,line,length,params,complexity,depth}.

    Multi-language via tree-sitter. Empty (never raises) when unavailable.
    """
    out = []
    if not HAS_TS or not lang:
        return out
    if isinstance(source, str):
        source = source.encode('utf-8')
    try:
        tree = _parser(lang).parse(source)
    except Exception:
        return out
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if _is_function_node(node, source):
            name = _name_of(node, source) or '?'
            length = node.end_point[0] - node.start_point[0] + 1
            body = node.child_by_field_name('body')
            if body is None:
                for ch in node.children:
                    if ch.type in _BLOCK_TYPES:
                        body = ch
                        break
            complexity, depth = _complexity_and_depth(body) if body is not None else (1, 0)
            out.append({
                'name': name, 'line': node.start_point[0] + 1, 'length': length,
                'params': _count_params(node), 'complexity': complexity, 'depth': depth,
            })
        stack.extend(node.children)
    return out
