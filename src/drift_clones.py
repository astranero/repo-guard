#!/usr/bin/env python3
"""
drift_clones — Clone grouping, dead-private-code scanning, and cached dependency graph
engines backing `drift_detector`.
"""
from __future__ import annotations

import argparse
import ast as _ast
import re
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Callable

import dep_graph
import gitignore_filter
import ts_engine
from slop_models import get_changed_files

PRIVATE_DEF_RE = re.compile(r"\bdef\s+_(?!_)")
DEAD_CODE_EXCLUDE = {
    ".git", "__pycache__", ".venv", "venv", "node_modules", "build", "dist", ".tox",
}
DISCOVER_EXCLUDE = {
    ".git", "__pycache__", ".venv", "venv", ".tox", "node_modules", "site-packages",
}
_SEV_ICONS = {"high": "🔴", "medium": "🟡"}


def push_child_nodes(node: _ast.AST, stack: list[_ast.AST]) -> None:
    """Append child AST nodes directly from `node.__dict__` without `iter_fields` overhead."""
    ast_cls = _ast.AST
    append = stack.append
    for val in node.__dict__.values():
        if isinstance(val, ast_cls):
            append(val)
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, ast_cls):
                    append(item)


def record_tree_uses(tree: _ast.AST, used: set[str]) -> None:
    """Collect all referenced identifier, attribute, and imported names in `tree`."""
    name_cls = _ast.Name
    attr_cls = _ast.Attribute
    imp_cls = _ast.ImportFrom
    add = used.add
    stack: list[_ast.AST] = [tree]
    pop = stack.pop
    append = stack.append
    while stack:
        node = pop()
        ntype = type(node)
        if ntype is name_cls:
            add(node.id)
            continue
        if ntype is attr_cls:
            add(node.attr)
            append(node.value)
            continue
        if ntype is imp_cls:
            used.update(alias.name for alias in node.names)
            continue
        push_child_nodes(node, stack)


def collect_private_defs(
    tree: _ast.Module,
    rel: str,
    defined: dict[str, tuple[str, int]],
) -> bool:
    """Record module-level private function definitions in `defined`; return True if any found."""
    found = False
    for node in tree.body:
        if (
            isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef))
            and node.name.startswith("_")
            and not node.name.startswith("__")
        ):
            defined.setdefault(node.name, (rel, node.lineno))
            found = True
    return found


def scan_py_defs_and_uses(
    filepath: Path,
    root: Path,
    defined: dict[str, tuple[str, int]],
    used: set[str],
) -> None:
    """Parse one Python file and record module-level private defs and referenced names."""
    try:
        tree = _ast.parse(filepath.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError):
        return
    rel = filepath.relative_to(root).as_posix()
    if "test" not in rel.lower() and "spec" not in rel.lower():
        collect_private_defs(tree, rel, defined)
    record_tree_uses(tree, used)


def _compile_names_pattern(names: set[str]) -> re.Pattern[str]:
    """Build a word-boundary alternation regex matching any identifier in `names`."""
    return re.compile(r"\b(?:" + "|".join(re.escape(n) for n in names) + r")\b")


def _collect_repo_private_defs(
    root: Path,
    py_files: list[Path],
    read_source: Callable[[Path], str | None],
    parse_py_ast: Callable[[Path], _ast.Module | None],
    ast_cache: dict[Path, _ast.Module | None],
) -> tuple[dict[str, tuple[str, int]], list[Path]]:
    """Gather module-level private Python defs using cached sources and ASTs."""
    defined: dict[str, tuple[str, int]] = {}
    def_files: list[Path] = []
    for filepath in py_files:
        rel = filepath.relative_to(root).as_posix()
        if "test" in rel.lower() or "spec" in rel.lower():
            continue
        if filepath not in ast_cache:
            src = read_source(filepath)
            if src is None or (src.isascii() and not PRIVATE_DEF_RE.search(src)):
                continue
        tree = parse_py_ast(filepath)
        if tree is not None and collect_private_defs(tree, rel, defined):
            def_files.append(filepath)
    return defined, def_files


def _scan_defining_files_uses(
    def_files: list[Path],
    ast_cache: dict[Path, _ast.Module | None],
    used: set[str],
    remaining: set[str],
) -> set[Path]:
    """Check defining files first since most private helpers are referenced locally."""
    checked: set[Path] = set()
    for filepath in def_files:
        if not remaining:
            break
        checked.add(filepath)
        tree = ast_cache.get(filepath)
        if tree is not None:
            record_tree_uses(tree, used)
            remaining -= used
    return checked


def _scan_cross_file_uses(
    py_files: list[Path],
    checked: set[Path],
    used: set[str],
    remaining: set[str],
    readers: tuple[Callable[[Path], str | None], Callable[[Path], _ast.Module | None]],
) -> None:
    """Scan remaining `.py` files with a fast regex prefilter before AST traversal."""
    read_source, parse_py_ast = readers
    pattern = _compile_names_pattern(remaining)
    for filepath in py_files:
        if not remaining:
            break
        if filepath in checked:
            continue
        src = read_source(filepath)
        if src is None or (src.isascii() and not pattern.search(src)):
            continue
        tree = parse_py_ast(filepath)
        if tree is None:
            continue
        record_tree_uses(tree, used)
        before = len(remaining)
        remaining -= used
        if remaining and len(remaining) != before:
            pattern = _compile_names_pattern(remaining)


def find_dead_private_defs(
    root: Path,
    analyzed: list[str],
    read_source: Callable[[Path], str | None],
    parse_py_ast: Callable[[Path], _ast.Module | None],
    ast_cache: dict[Path, _ast.Module | None],
) -> list[tuple[str, str, int]]:
    """Return sorted `(name, rel_path, line)` for unreferenced private Python helpers."""
    py_files = gitignore_filter.walk_files(
        root,
        extensions={".py"},
        exclude_dirs=DEAD_CODE_EXCLUDE,
        respect_gitignore=True,
    )
    defined, def_files = _collect_repo_private_defs(root, py_files, read_source, parse_py_ast, ast_cache)
    scope = set(analyzed) if analyzed else None
    remaining = {
        name for name, (rel, _line) in defined.items()
        if not (scope and rel not in scope)
    }
    if not remaining:
        return []
    used: set[str] = set()
    checked = _scan_defining_files_uses(def_files, ast_cache, used, remaining)
    if remaining:
        _scan_cross_file_uses(py_files, checked, used, remaining, (read_source, parse_py_ast))
    return [
        (name, rel, line)
        for name, (rel, line) in sorted(defined.items())
        if name not in used and not (scope and rel not in scope)
    ]


def _py_tokens_cached(
    filepath: Path,
    read_source: Callable[[Path], str | None],
    parse_py_ast: Callable[[Path], _ast.Module | None],
) -> list[str]:
    """Extract module-level Python import tokens using the cached AST."""
    tree = parse_py_ast(filepath)
    if tree is None:
        src = read_source(filepath)
        return list(dep_graph._yield_regex_imports(src)) if src else []
    tokens: list[str] = []
    for node in tree.body:
        if isinstance(node, (_ast.Import, _ast.ImportFrom)):
            tokens.extend(dep_graph._yield_stmt_imports(node))
        elif isinstance(node, _ast.If) and not dep_graph._is_type_checking_test(node.test):
            for sub in node.body + node.orelse:
                tokens.extend(dep_graph._yield_stmt_imports(sub))
    return tokens


def _collect_cached_edges(
    filepath: Path,
    me: str,
    indexes: tuple[dict[str, str], dict[str, str]],
    readers: tuple[Callable[[Path], str | None], Callable[[Path], _ast.Module | None]],
) -> set[str]:
    """Resolve intra-project import edges for one file using cached sources and ASTs."""
    dotted_index, path_index = indexes
    read_source, parse_py_ast = readers
    me_path = PurePosixPath(me)
    if filepath.suffix in dep_graph.DOTTED_EXTS:
        targets: set[str] = set()
        for token in _py_tokens_cached(filepath, read_source, parse_py_ast):
            if not token:
                continue
            target = dep_graph._resolve_dotted(token, me_path, dotted_index)
            if target and target != me:
                targets.add(target)
        return targets
    src = read_source(filepath)
    if not src:
        return set()
    return dep_graph._collect_js_edges(src, me, me_path, path_index)


def build_cached_dep_graph(
    root: Path,
    read_source: Callable[[Path], str | None],
    parse_py_ast: Callable[[Path], _ast.Module | None],
    orig_build_graph: Any,
) -> dict[str, set[str]]:
    """Build intra-project dependency edges reusing cached sources and Python ASTs."""
    if dep_graph.build_graph is not orig_build_graph:
        edges, _files = dep_graph.build_graph(root)
        return edges
    files = list(dep_graph._iter_source_files(root))
    rels = {f: f.relative_to(root).as_posix() for f in files}
    indexes = dep_graph._build_indexes(files, rels)
    readers = (read_source, parse_py_ast)
    return {
        rels[f]: _collect_cached_edges(f, rels[f], indexes, readers)
        for f in files
    }


def distinct_sites(group: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return distinct `(file, line)` occurrences in deterministic order."""
    seen: dict[tuple[str, int], dict[str, Any]] = {}
    for fn in group:
        seen.setdefault((fn["file"], fn["line"]), fn)
    return [seen[k] for k in sorted(seen)]


def _detect_exact_and_renamed(
    functions: list[dict[str, Any]],
) -> tuple[list[tuple[str, list[dict[str, Any]]]], set[tuple[str, int]]]:
    """Detect Type-1 identical and Type-2 renamed clones; return `(groups, flagged_sites)`."""
    groups: list[tuple[str, list[dict[str, Any]]]] = []
    flagged: set[tuple[str, int]] = set()
    by_raw: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    by_struct: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for fn in functions:
        by_raw[fn["raw"]].append(fn)
        by_struct[fn["struct"]].append(fn)

    for group in by_raw.values():
        sites = distinct_sites(group)
        if len(sites) >= 2:
            groups.append(("identical", sites))
            flagged.update((s["file"], s["line"]) for s in sites)

    for group in by_struct.values():
        sites = distinct_sites(group)
        if len(sites) >= 2 and len({s["raw"] for s in sites}) >= 2:
            groups.append(("renamed", sites))
            flagged.update((s["file"], s["line"]) for s in sites)
    return groups, flagged


def _scan_similarity_bucket(
    group: list[dict[str, Any]],
    flagged: set[tuple[str, int]],
    threshold: float,
    budget: list[int],
    pairs: list[tuple[dict[str, Any], dict[str, Any], float]],
) -> None:
    """Pairwise Jaccard similarity check inside one size-bucketed function group."""
    for i, left in enumerate(group):
        left_key = (left["file"], left["line"])
        if left_key in flagged:
            continue
        for right in group[i + 1:]:
            if budget[0] <= 0:
                return
            budget[0] -= 1
            right_key = (right["file"], right["line"])
            if right_key in flagged:
                continue
            sim = ts_engine.jaccard(left["shingles"], right["shingles"])
            if sim >= threshold:
                pairs.append((left, right, sim))
                flagged.add(left_key)
                flagged.add(right_key)
                break


def find_clone_groups(
    functions: list[dict[str, Any]],
    similarity: float = 0.80,
) -> tuple[list[tuple[str, list[dict[str, Any]]]], list[tuple[dict[str, Any], dict[str, Any], float]]]:
    """Detect Type-1 identical, Type-2 renamed, and Type-3 near-similar function clones."""
    if len(functions) < 2:
        return [], []
    exact_groups, flagged = _detect_exact_and_renamed(functions)
    buckets: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
    for fn in functions:
        if (fn["file"], fn["line"]) not in flagged:
            buckets[round(fn["length"] / 5)].append(fn)
    pairs: list[tuple[dict[str, Any], dict[str, Any], float]] = []
    budget = [20000]
    for group in buckets.values():
        _scan_similarity_bucket(group, flagged, similarity, budget, pairs)
    return exact_groups, pairs


def format_clone_message(sites: list[dict[str, Any]], kind: str) -> tuple[str, str]:
    """Return `(severity, message)` for a Type-1 identical or Type-2 renamed clone group."""
    first = sites[0]
    others = ", ".join(f"{s['file']}:{s['line']}" for s in sites[1:][:4])
    n = len(sites)
    if kind == "identical":
        names = sorted({s["name"] for s in sites})
        shown = ", ".join(f"'{x}'" for x in names[:4])
        if len(names) > 4:
            shown += f", +{len(names) - 4} more"
        subject = (
            f"{n} functions share an identical body ({first['length']} lines): {shown}"
            if len(names) > 1
            else f"Duplicated function '{first['name']}' ({first['length']} lines) — {n} identical copies"
        )
        return ("medium" if n > 2 else "low"), f"{subject}; at {others}"
    return (
        "low",
        f"Function '{first['name']}' is structurally identical to {n - 1} other(s) "
        f"(renamed copy) — refactor to share; see {others}",
    )


def build_drift_parser() -> argparse.ArgumentParser:
    """Create the argument parser supporting flags before or after positional path."""
    parser = argparse.ArgumentParser(
        description="Detect structural code drift — fragmentation, architecture, clones"
    )
    parser.add_argument("path", nargs="?", default=None, help="Project root or single file (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--threshold", "-t", type=float, default=70.0, help="Minimum score (default: 70)")
    parser.add_argument("--diff", "-d", default=None, help="Git diff range to analyze")
    parser.add_argument("--files", "-f", nargs="+", default=None, help="Specific files to analyze")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--reflect", action="store_true", help="Condensed output for AI loops")
    return parser


def discover_drift_files(
    args: argparse.Namespace,
    root: Path,
    single_file: Path | None,
    analyzable_exts: set[str],
    *,
    quiet: bool = False,
) -> tuple[list[Path], bool]:
    """Return `(files, explicit_files)` for drift analysis."""
    if args.diff:
        files = get_changed_files(root, args.diff)
        if not files:
            if quiet:
                return [], False
            print(f"Error: no changed files in diff '{args.diff}'", file=sys.stderr)
            sys.exit(1)
        return files, False
    if args.files:
        return [root / f for f in args.files], True
    if single_file is not None:
        return [single_file], True
    files = gitignore_filter.walk_files(
        root, extensions=analyzable_exts, exclude_dirs=DISCOVER_EXCLUDE, respect_gitignore=True,
    )
    return files, False


def print_drift_text(report: Any, threshold: float) -> None:
    """Print human-readable terminal drift report."""
    print(f"\n{'=' * 60}")
    print(f"  CODE HEALTH — {report.project_name}")
    print(f"{'=' * 60}")
    print(f"  Health: {report.score:.1f}/100  (threshold: {threshold})")
    print(f"  Files: {len(report.files_analyzed)}")
    print(f"  Findings: {report.metadata.get('total_findings', 0)}")
    skipped = report.metadata.get("skipped", {})
    if skipped.get("total"):
        bits = ", ".join(f"{k}: {v}" for k, v in skipped.get("by_reason", {}).items())
        print(f"  Skipped:  {skipped['total']} file(s) — {bits}")
    for key, label in (("high_severity", "High"), ("medium_severity", "Medium"), ("low_severity", "Low")):
        if report.metadata.get(key, 0) > 0:
            print(f"    ⚠ {label}: {report.metadata[key]}")
    print(f"{'=' * 60}")

    if report.findings:
        print("\nFindings:\n")
        for finding in sorted(report.findings, key=lambda x: -x.confidence):
            icon = _SEV_ICONS.get(finding.severity, "🟢")
            loc = f"{finding.file}:{finding.line}" if finding.line else finding.file
            print(f"  {icon} [{finding.category}] {finding.message}")
            print(f"     → {loc}")
    else:
        print("\n  No drift detected. Clean structure!\n")

    passed = report.score >= threshold
    op = ">=" if passed else "<"
    print(f"\n  {'✅ PASS' if passed else '❌ FAIL'} (score {report.score:.1f} {op} {threshold})\n")
