#!/usr/bin/env python3
"""
dep_graph — intra-project import graph, cycle detection, and layer rules.

Implements SPEC §2.3. This is the highest-value architecture check: research
shows AI models (especially smaller ones) introduce circular Domain↔Infrastructure
dependencies at high rates, and cycles are the single clearest signal that a
codebase has become hard to reason about — you can no longer understand one module
without understanding the other.

Only *intra-project* edges are graphed; third-party imports are ignored (they
cannot form cycles with your code). Cycles are reported as strongly-connected
components via Tarjan's algorithm (iterative — no recursion limit risk).
"""
import re
import sys
from pathlib import Path, PurePosixPath

import gitignore_filter

# Authoritative stdlib list (3.10+). An import whose root is stdlib can never be
# an intra-project edge — without this guard a project file named `types.py` or
# `parser.py` shadows the stdlib module and fabricates cycles.
_STDLIB = set(getattr(sys, "stdlib_module_names", ()))

SOURCE_ROOT_NAMES = {"src", "lib", "app"}
DOTTED_EXTS = {".py"}
PATHY_EXTS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}
EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
}

_PY_IMPORT = re.compile(
    r"^\s*(?:from\s+(?P<from>[.\w]+)\s+import\s+(?P<names>[\w*,\s()]+)"
    r"|import\s+(?P<import>[.\w]+(?:\s*,\s*[.\w]+)*))",
    re.MULTILINE,
)
_JS_IMPORT = re.compile(r"""(?:from|require\()\s*['"](?P<path>[^'"]+)['"]""")


def _is_type_checking_test(test) -> bool:
    """Return True if an `if` test checks `TYPE_CHECKING`."""
    import ast
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    if isinstance(test, ast.Attribute):
        return test.attr == "TYPE_CHECKING"
    return False


def _yield_stmt_imports(node):
    """Yield dotted import tokens from one `ast.Import` or `ast.ImportFrom` statement."""
    import ast
    if isinstance(node, ast.Import):
        for alias in node.names:
            yield alias.name
    elif isinstance(node, ast.ImportFrom):
        base = ("." * (node.level or 0)) + (node.module or "")
        yield base
        sep = "" if base.endswith(".") else "."
        for alias in node.names:
            if alias.name != "*":
                yield f"{base}{sep}{alias.name}"


def _yield_regex_imports(src: str):
    """Fallback regex Python import extraction when AST parsing fails."""
    for match in _PY_IMPORT.finditer(src):
        if match.group("from"):
            yield match.group("from").strip()
        elif match.group("import"):
            for token in match.group("import").split(","):
                yield token.strip()


def _py_import_tokens(src: str):
    """Module-level Python import targets via AST, excluding `TYPE_CHECKING` and lazy imports."""
    import ast
    try:
        tree = ast.parse(src)
    except SyntaxError:
        yield from _yield_regex_imports(src)
        return

    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield from _yield_stmt_imports(node)
        elif isinstance(node, ast.If) and not _is_type_checking_test(node.test):
            for sub in node.body + node.orelse:
                yield from _yield_stmt_imports(sub)


def _iter_source_files(root: Path):
    yield from gitignore_filter.walk_files(
        root,
        extensions=DOTTED_EXTS | PATHY_EXTS,
        exclude_dirs=EXCLUDE_DIRS,
        respect_gitignore=True,
    )


def _py_module_keys(rel: Path):
    """Dotted module names a Python file can legitimately be imported as.

    `src/pkg/mod.py` → {'src.pkg.mod', 'pkg.mod'} — the path from the project
    root, plus the path from a conventional source root (`src/`, `lib/`, `app/`).

    Deliberately does NOT emit every suffix (e.g. bare `mod`). Doing so lets a
    project file shadow a stdlib/third-party module of the same name — that bug
    fabricated a 15-module "cycle" in click, where `from types import ...`
    (stdlib) was resolved to the project's own `types.py`.
    """
    parts = list(rel.with_suffix('').parts)
    if parts and parts[-1] == '__init__':
        parts.pop()
    if not parts:
        return set()
    keys = {'.'.join(parts)}
    if parts[0] in SOURCE_ROOT_NAMES and len(parts) > 1:
        keys.add('.'.join(parts[1:]))
    return keys


def _build_indexes(files: list[Path], rels: dict[Path, str]) -> tuple[dict, dict]:
    """Index Python dotted modules and JS/TS POSIX stems to canonical POSIX keys."""
    dotted_index: dict[str, str] = {}
    path_index: dict[str, str] = {}
    for filepath in files:
        rel_posix = rels[filepath]
        rel = PurePosixPath(rel_posix)
        if filepath.suffix in DOTTED_EXTS:
            for key in _py_module_keys(rel):
                dotted_index.setdefault(key, rel_posix)
        else:
            stem = rel.with_suffix('')
            path_index.setdefault(stem.as_posix(), rel_posix)
            if stem.name == 'index':                    # ./dir → ./dir/index.ts
                path_index.setdefault(stem.parent.as_posix(), rel_posix)
    return dotted_index, path_index


def _collect_py_edges(src: str, me: str, me_path: PurePosixPath, dotted_index: dict) -> set[str]:
    """Resolve intra-project Python import edges for a single module."""
    targets: set[str] = set()
    for token in _py_import_tokens(src):
        if not token:
            continue
        target = _resolve_dotted(token, me_path, dotted_index)
        if target and target != me:
            targets.add(target)
    return targets


def _collect_js_edges(src: str, me: str, me_path: PurePosixPath, path_index: dict) -> set[str]:
    """Resolve intra-project relative JS/TS import edges for a single module."""
    targets: set[str] = set()
    for match in _JS_IMPORT.finditer(src):
        spec = match.group("path")
        if not spec.startswith("."):
            continue
        target = _resolve_relative(spec, me_path, path_index)
        if target and target != me:
            targets.add(target)
    return targets


def _collect_file_edges(
    filepath: Path,
    me: str,
    dotted_index: dict,
    path_index: dict,
) -> set[str]:
    """Resolve all intra-project import targets for a single file."""
    try:
        src = filepath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    me_path = PurePosixPath(me)
    if filepath.suffix in DOTTED_EXTS:
        return _collect_py_edges(src, me, me_path, dotted_index)
    return _collect_js_edges(src, me, me_path, path_index)


def build_graph(root: Path) -> tuple:
    """Return (edges, files) where edges maps POSIX rel_path -> set(POSIX rel_path).

    Only intra-project imports become edges.
    """
    root = Path(root)
    files = list(_iter_source_files(root))
    # Use POSIX separators consistently so Windows paths match JS/TS specifiers
    # and config layer rules.
    rels = {f: f.relative_to(root).as_posix() for f in files}
    dotted_index, path_index = _build_indexes(files, rels)
    edges = {
        rels[f]: _collect_file_edges(f, rels[f], dotted_index, path_index)
        for f in files
    }
    return edges, [rels[f] for f in files]


def _resolve_dotted(token: str, me: Path, index: dict):
    """Resolve a Python import token to a project-relative file, or None."""
    if token.startswith('.'):
        # Relative import: walk up from the importing file's package.
        ups = len(token) - len(token.lstrip('.'))
        base = me.parent
        for _ in range(ups - 1):
            base = base.parent
        tail = token.lstrip('.')
        cand = '.'.join(list(base.parts) + (tail.split('.') if tail else []))
        # try progressively shorter suffixes so 'src.' prefixes still match
        parts = cand.split('.')
        for i in range(len(parts)):
            hit = index.get('.'.join(parts[i:]))
            if hit:
                return hit
        return None
    # Absolute import. A stdlib root can never be an intra-project edge.
    parts = token.split('.')
    if parts[0] in _STDLIB:
        return None
    # Try the full dotted name, then drop trailing attribute names
    # (`from pkg.mod import thing` where thing is a symbol, not a module).
    for cut in range(len(parts), 0, -1):
        hit = index.get('.'.join(parts[:cut]))
        if hit:
            return hit
    return None


def _resolve_relative(spec: str, me: Path, index: dict):
    """Resolve a JS/TS relative specifier to a project-relative POSIX path, or None."""
    parent_posix = me.parent.as_posix()
    spec_posix = spec.replace('\\', '/')
    target = f"{parent_posix}/{spec_posix}" if parent_posix not in ('', '.') else spec_posix
    # normalize ./ and ../ segments
    stack: list = []
    for part in target.split('/'):
        if part in ('', '.'):
            continue
        if part == '..':
            if stack:
                stack.pop()
            continue
        stack.append(part)
    norm = '/'.join(stack)
    for cand in (norm, re.sub(r'\.(m|c)?[jt]sx?$', '', norm)):
        hit = index.get(cand)
        if hit:
            return hit
    return None


def _tarjan_pop_component(node: str, stack: list, on_stack: dict) -> list:
    """Pop one strongly-connected component rooted at `node` off Tarjan's stack."""
    comp = []
    while True:
        member = stack.pop()
        on_stack[member] = False
        comp.append(member)
        if member == node:
            return comp


def _tarjan_step_children(
    node: str,
    children,
    edges: dict,
    state: dict,
) -> bool:
    """Advance one unvisited child for `node`, returning True if DFS descended."""
    for child in children:
        if child not in edges:
            continue
        if child not in state["index"]:
            idx = state["counter"]
            state["counter"] = idx + 1
            state["index"][child] = state["low"][child] = idx
            state["stack"].append(child)
            state["on_stack"][child] = True
            state["work"].append((child, iter(sorted(edges.get(child, ())))))
            return True
        if state["on_stack"].get(child):
            state["low"][node] = min(state["low"][node], state["index"][child])
    return False


def _tarjan_dfs_from(start: str, edges: dict, state: dict, result: list) -> None:
    """Run iterative Tarjan DFS starting at `start` and append any cycles to `result`."""
    idx = state["counter"]
    state["counter"] = idx + 1
    state["index"][start] = state["low"][start] = idx
    state["stack"].append(start)
    state["on_stack"][start] = True
    state["work"].append((start, iter(sorted(edges.get(start, ())))))

    while state["work"]:
        node, children = state["work"][-1]
        if _tarjan_step_children(node, children, edges, state):
            continue
        state["work"].pop()
        if state["work"]:
            parent = state["work"][-1][0]
            state["low"][parent] = min(state["low"][parent], state["low"][node])
        if state["low"][node] == state["index"][node]:
            comp = _tarjan_pop_component(node, state["stack"], state["on_stack"])
            if len(comp) > 1 or node in edges.get(node, ()):
                result.append(sorted(comp))


def find_cycles(edges: dict) -> list:
    """Strongly-connected components with >1 node, or self-loops (Tarjan, iterative)."""
    state = {"index": {}, "low": {}, "on_stack": {}, "stack": [], "work": [], "counter": 0}
    result: list = []
    for start in edges:
        if start not in state["index"]:
            _tarjan_dfs_from(start, edges, state, result)
    return result


def _layer_of(rel: str, layers: list):
    """Return the most-specific layer spec whose path matches `rel`."""
    rel_posix = rel.replace('\\', '/')
    best = None
    best_len = -1
    for spec in layers:
        raw_path = spec.get('path')
        if not raw_path:
            continue
        layer_path = raw_path.replace('\\', '/')
        if layer_path in rel_posix and len(layer_path) > best_len:
            best = spec
            best_len = len(layer_path)
    return best


def file_layer_violations(root: Path, rel: str, layers: list) -> list:
    """Fast single-file layer-boundary check reading only `root / rel`."""
    if not layers:
        return []
    root = Path(root)
    norm_rel = rel.replace("\\", "/")
    target = root / norm_rel
    if not target.is_file() or target.suffix not in (DOTTED_EXTS | PATHY_EXTS):
        return []
    files = list(_iter_source_files(root))
    rels = {f: f.relative_to(root).as_posix() for f in files}
    dotted_index, path_index = _build_indexes(files, rels)
    edges = {norm_rel: _collect_file_edges(target, norm_rel, dotted_index, path_index)}
    return layer_violations(edges, layers)


def layer_violations(edges: dict, layers: list) -> list:
    """Check config-declared layer rules.

    `layers` is a list of {name, path, may_depend_on: [names]}. A file belongs to
    the layer whose `path` its relative path contains. An edge from layer A to
    layer B is a violation unless B is in A's `may_depend_on` (same-layer edges
    are always allowed). Returns (src, dst, src_layer, dst_layer) tuples.
    """
    if not layers:
        return []

    out = []
    for src, dsts in edges.items():
        ls = _layer_of(src, layers)
        if not ls:
            continue
        allowed = set(ls.get('may_depend_on') or [])
        for dst in sorted(dsts):
            ld = _layer_of(dst, layers)
            if not ld or ld['name'] == ls['name']:
                continue
            if ld['name'] not in allowed:
                out.append((src, dst, ls['name'], ld['name']))
    return out
