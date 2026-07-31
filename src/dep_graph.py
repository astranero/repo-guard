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
from pathlib import Path

# Authoritative stdlib list (3.10+). An import whose root is stdlib can never be
# an intra-project edge — without this guard a project file named `types.py` or
# `parser.py` shadows the stdlib module and fabricates cycles.
_STDLIB = set(getattr(sys, "stdlib_module_names", ()))

# Conventional source roots: a file under one of these is importable by the path
# *relative to that root*, not by its bare filename.
SOURCE_ROOT_NAMES = {'src', 'lib', 'app'}

# Extensions we resolve imports for, grouped by resolution strategy.
DOTTED_EXTS = {'.py'}                                   # module.sub.name
PATHY_EXTS = {'.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx'}  # './rel/path'

EXCLUDE_DIRS = {'.git', '__pycache__', '.venv', 'venv', 'env', 'node_modules',
                'dist', 'build', '.eggs', 'site-packages', '.tox', 'target', 'vendor'}

# Python: `import a.b`, `from a.b import c, d`, `from . import x`, `from .mod import y`
# `names` is captured because `from pkg import mod` imports a *module*, so the
# real edge target may be `pkg.mod` rather than `pkg`.
_PY_IMPORT = re.compile(
    r'^\s*(?:from\s+(?P<from>[.\w]+)\s+import\s+(?P<names>[\w*,\s()]+)'
    r'|import\s+(?P<import>[.\w]+(?:\s*,\s*[.\w]+)*))',
    re.MULTILINE)
# JS/TS: `import ... from './x'`, `require('./x')`, `export ... from './x'`
_JS_IMPORT = re.compile(
    r"""(?:from|require\()\s*['"](?P<path>[^'"]+)['"]""")


def _py_import_tokens(src: str):
    """Module-level Python import targets, via AST.

    Deliberately EXCLUDES:
      - imports under `if TYPE_CHECKING:` — these exist specifically to break
        runtime cycles, so counting them fabricates cycles (this produced a false
        11-module "cycle" in click via `globals.py` ⇄ `core.py`);
      - imports nested inside functions/methods — also a deliberate
        cycle-breaking / lazy-loading technique.

    Yields dotted tokens; `from pkg import mod` yields both `pkg` and `pkg.mod`
    because the imported name may itself be a module.
    Falls back to a regex scan when the file does not parse.
    """
    import ast
    try:
        tree = ast.parse(src)
    except SyntaxError:
        for m in _PY_IMPORT.finditer(src):
            if m.group('from'):
                yield m.group('from').strip()
            elif m.group('import'):
                for t in m.group('import').split(','):
                    yield t.strip()
        return

    def is_type_checking(test) -> bool:
        if isinstance(test, ast.Name):
            return test.id == 'TYPE_CHECKING'
        if isinstance(test, ast.Attribute):
            return test.attr == 'TYPE_CHECKING'
        return False

    for node in tree.body:                     # module level only
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            base = ('.' * (node.level or 0)) + (node.module or '')
            yield base
            for a in node.names:
                if a.name != '*':
                    sep = '' if base.endswith('.') else '.'
                    yield f"{base}{sep}{a.name}"
        elif isinstance(node, ast.If) and not is_type_checking(node.test):
            # e.g. `if sys.version_info >= (3, 11): import tomllib`
            for sub in node.body + node.orelse:
                if isinstance(sub, ast.Import):
                    for a in sub.names:
                        yield a.name
                elif isinstance(sub, ast.ImportFrom):
                    base = ('.' * (sub.level or 0)) + (sub.module or '')
                    yield base
                    for a in sub.names:
                        if a.name != '*':
                            sep = '' if base.endswith('.') else '.'
                            yield f"{base}{sep}{a.name}"


def _iter_source_files(root: Path):
    for f in root.rglob("*"):
        if f.suffix in (DOTTED_EXTS | PATHY_EXTS) and not any(
                p in EXCLUDE_DIRS for p in f.parts):
            yield f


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


def build_graph(root: Path) -> tuple:
    """Return (edges, files) where edges maps rel_path -> set(rel_path).

    Only intra-project imports become edges.
    """
    root = Path(root)
    files = [f for f in _iter_source_files(root)]
    rels = {f: str(f.relative_to(root)) for f in files}

    # Index: dotted module key -> rel path (Python), and normalized path -> rel.
    dotted_index: dict = {}
    path_index: dict = {}
    for f in files:
        rel = Path(rels[f])
        if f.suffix in DOTTED_EXTS:
            for key in _py_module_keys(rel):
                dotted_index.setdefault(key, rels[f])
        else:
            stem = rel.with_suffix('')
            path_index.setdefault(str(stem), rels[f])
            if stem.name == 'index':                    # ./dir → ./dir/index.ts
                path_index.setdefault(str(stem.parent), rels[f])

    edges: dict = {rels[f]: set() for f in files}
    for f in files:
        try:
            src = f.read_text(errors='replace')
        except OSError:
            continue
        me = rels[f]
        if f.suffix in DOTTED_EXTS:
            for token in _py_import_tokens(src):
                if not token:
                    continue
                target = _resolve_dotted(token, Path(me), dotted_index)
                if target and target != me:
                    edges[me].add(target)
        else:
            for m in _JS_IMPORT.finditer(src):
                spec = m.group('path')
                if not spec.startswith('.'):
                    continue                            # bare specifier = package
                target = _resolve_relative(spec, Path(me), path_index)
                if target and target != me:
                    edges[me].add(target)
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
    """Resolve a JS/TS relative specifier to a project-relative file, or None."""
    target = (me.parent / spec).as_posix()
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


def find_cycles(edges: dict) -> list:
    """Strongly-connected components with >1 node, or self-loops (Tarjan, iterative)."""
    index_of: dict = {}
    low: dict = {}
    on_stack: dict = {}
    stack: list = []
    result: list = []
    counter = [0]

    for start in edges:
        if start in index_of:
            continue
        work = [(start, iter(sorted(edges.get(start, ()))))]
        index_of[start] = low[start] = counter[0]
        counter[0] += 1
        stack.append(start)
        on_stack[start] = True

        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in edges:
                    continue
                if child not in index_of:
                    index_of[child] = low[child] = counter[0]
                    counter[0] += 1
                    stack.append(child)
                    on_stack[child] = True
                    work.append((child, iter(sorted(edges.get(child, ())))))
                    advanced = True
                    break
                if on_stack.get(child):
                    low[node] = min(low[node], index_of[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index_of[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack[w] = False
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1 or node in edges.get(node, ()):
                    result.append(sorted(comp))
    return result


def layer_violations(edges: dict, layers: list) -> list:
    """Check config-declared layer rules.

    `layers` is a list of {name, path, may_depend_on: [names]}. A file belongs to
    the layer whose `path` its relative path contains. An edge from layer A to
    layer B is a violation unless B is in A's `may_depend_on` (same-layer edges
    are always allowed). Returns (src, dst, src_layer, dst_layer) tuples.
    """
    if not layers:
        return []

    def layer_of(rel: str):
        best = None
        for spec in layers:
            p = spec.get('path')
            if p and p in rel:
                # longest path wins (most specific)
                if best is None or len(p) > len(best.get('path', '')):
                    best = spec
        return best

    out = []
    for src, dsts in edges.items():
        ls = layer_of(src)
        if not ls:
            continue
        allowed = set(ls.get('may_depend_on') or [])
        for dst in sorted(dsts):
            ld = layer_of(dst)
            if not ld or ld['name'] == ls['name']:
                continue
            if ld['name'] not in allowed:
                out.append((src, dst, ls['name'], ld['name']))
    return out
