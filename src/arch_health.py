#!/usr/bin/env python3
"""arch_health — Architecture Quality & Anti-Lasagna Clean-Code analysis (repo-guard v4.0)."""
from __future__ import annotations

import ast, math, re
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any
import dep_graph, git_forensics, gitignore_filter, ts_engine

_PY_EXTS, _JS_EXTS = frozenset({".py"}), frozenset({".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"})
_CODE_EXTS = _PY_EXTS | _JS_EXTS
_EXCLUDE_DIRS = dep_graph.EXCLUDE_DIRS | {".pytest_cache", ".mypy_cache"}
_TEST_DIRS = frozenset({"test", "tests", "__tests__", "spec", "specs"})
_ABSTRACT_BASES, _BROAD_EXCS = frozenset({"ABC", "Protocol", "ABCMeta"}), frozenset({"Exception", "BaseException"})
_COMPLEX_NODES = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda, ast.IfExp)
_SKIP_DECS = frozenset({"property", "abstractmethod", "overload", "setter", "getter", "deleter"})
_TS_CLASS_NODES = frozenset({"class_declaration", "abstract_class_declaration", "class"})
_TS_ABS_NODES = frozenset({"interface_declaration", "abstract_class_declaration", "type_alias_declaration"})
_TS_CONC_NODES = frozenset({"class_declaration", "function_declaration"})
_SEV_RISK = {"critical": 15.0, "high": 10.0, "medium": 4.0, "low": 1.0, "info": 0.0}
_SCORE_W = {"critical": 15.0, "high": 10.0, "medium": 5.0, "low": 2.0, "info": 0.0}
_ERR_VAR_RE = re.compile(r"(?:^|_)(?:err|error|exc|fail|failure|reason)(?:$|_)", re.IGNORECASE)
_JS_CLASS_RE = re.compile(r"\b(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)[^{]*\{")
_JS_METHOD_RE = re.compile(r"(?:^|\n)\s*(?:(?:public|private|protected|async|static|get|set)\s+)*([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{")
_JS_THIS_RE = re.compile(r"\bthis\.([A-Za-z_#$][\w$]*)")
_JS_ABS_RE = re.compile(r"\b(?:interface|type)\s+[A-Za-z_$][\w$]*|\babstract\s+class\s+[A-Za-z_$][\w$]*")
_JS_CONC_RE = re.compile(r"(?<!abstract\s)\bclass\s+[A-Za-z_$][\w$]*|\bfunction\s+[A-Za-z_$][\w$]*")

_RULE_REMEDIATION = {
    "repo-guard/arch/god-class": "Decompose this God-Class along its disconnected method/attribute components into cohesive classes (target LCOM4=1, <15 methods, <300 lines).",
    "repo-guard/arch/lcom4": "Extract disconnected method/attribute clusters into cohesive collaborator classes so each class has a single responsibility (LCOM4<=2).",
    "repo-guard/arch/hub-module": "Split this central hub into cohesive sub-modules behind narrow public interfaces so callers depend only on what they use.",
    "repo-guard/arch/sdp-violation": "Invert the dependency with a stable Protocol/ABC interface or dependency injection so this stable module does not import a volatile leaf.",
    "repo-guard/arch/private-import": "Promote the required helper to a public API (no leading underscore) or call the target module's public facade instead of private internals.",
    "repo-guard/arch/hidden-coupling": "Make the implicit contract explicit via a shared schema/types module, or co-locate tightly coupled logic to prevent out-of-sync changes.",
    "repo-guard/arch/shallow-wrappers": "Inline trivial pass-through wrappers or consolidate behavior into deeper modules that encapsulate real domain logic behind a narrow API.",
    "repo-guard/arch/error-idiom-drift": "Standardize error handling in this module on one idiom—prefer raising typed exceptions over mixing `raise` with `(None, err)` or broad-except `None` sentinels.",
    "silent-swallow": "Replace broad `except: pass` blocks with specific exception types and either log/handle the failure explicitly or re-raise.",
    "cross-idiom": "Converge modules across the repository onto one consistent error-handling convention (typed exceptions or structured result objects) instead of mixing `raise` and `(val, err)` tuples.",
}

def _norm(p: str) -> str: return str(p or "").replace("\\", "/").lstrip("./")
def _is_dunder(name: str) -> bool: return len(name) >= 4 and name.startswith("__") and name.endswith("__")
def _attr_name(node: ast.AST | None) -> str: return node.id if isinstance(node, ast.Name) else (node.attr if isinstance(node, ast.Attribute) else "")

def _is_test(rel: str) -> bool:
    parts = PurePosixPath(_norm(rel)).parts
    name = parts[-1].lower() if parts else ""
    return any(p.lower() in _TEST_DIRS for p in parts[:-1]) or name == "conftest.py" or name.startswith("test_") or any(t in name for t in ("_test.", ".test.", ".spec."))

def _finding(sev: str, rule_id: str, msg: str, file: str, line: int = 0, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"severity": sev, "category": "architecture_violation", "rule_id": rule_id, "message": msg, "file": file, "line": line, "confidence": 0.88, "remediation": _RULE_REMEDIATION.get(rule_id, ""), **(extra or {})}

def _read(filepath: Path) -> str | None:
    try:
        return filepath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

def _parse_py(source: str | None) -> ast.Module | None:
    try:
        return ast.parse(source) if source else None
    except SyntaxError:
        return None

def _walk_non_test(root: Path, exts: frozenset[str], files: list[Path] | None = None) -> list[tuple[Path, str]]:
    found = files if files is not None else gitignore_filter.walk_files(root, extensions=set(exts), exclude_dirs=set(_EXCLUDE_DIRS), respect_gitignore=True)
    return [(f, rel) for f in found if not _is_test(rel := _norm(f.relative_to(root).as_posix()))]

# ─── 1. LCOM4 Class Cohesion & God-Class Detection ──────────────────────────

def _uf_find(parent: dict[str, str], item: str) -> str:
    while parent[item] != item:
        parent[item] = parent[parent[item]]
        item = parent[item]
    return item

def _make_cohesion_record(rel: str, name: str, line: int, lines: int, refs: dict[str, tuple[set[str], set[str]]]) -> dict[str, Any]:
    parent, owners = {m: m for m in refs}, {}
    for method, (attrs, calls) in refs.items():
        for dst in calls:
            if dst in parent:
                parent[_uf_find(parent, method)] = _uf_find(parent, dst)
        for attr in attrs:
            parent[_uf_find(parent, method)] = _uf_find(parent, owners.setdefault(attr, method))
    groups: dict[str, list[str]] = defaultdict(list)
    for m in sorted(parent):
        groups[_uf_find(parent, m)].append(m)
    comps = sorted(groups.values(), key=lambda g: (-len(g), g[0]))
    lcom4 = len(comps)
    return {"file": rel, "class": name, "line": line, "lines": lines, "methods": len(refs), "lcom4": lcom4, "is_god_class": len(refs) >= 15 and lines >= 300 and lcom4 >= 2, "components": comps}

def _py_method_refs(func: ast.FunctionDef | ast.AsyncFunctionDef, mnames: set[str]) -> tuple[set[str], set[str]]:
    if any(_attr_name(d) == "staticmethod" for d in func.decorator_list):
        return set(), set()
    args = func.args.posonlyargs + func.args.args
    recv = args[0].arg if args else "self"
    attrs, calls, stack = set(), set(), list(func.body)
    while stack:
        node = stack.pop()
        if isinstance(node, ast.ClassDef):
            continue
        stack.extend(ast.iter_child_nodes(node))
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == recv:
            (calls if node.attr in mnames else attrs).add(node.attr)
    return attrs, calls

def _py_class_record(node: ast.ClassDef, rel: str) -> dict[str, Any] | None:
    if any(_attr_name(b) in {"TestCase", "IsolatedAsyncioTestCase"} for b in node.bases):
        return None
    m_nodes = [s for s in node.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and not _is_dunder(s.name)]
    names = {m.name for m in m_nodes}
    refs: dict[str, tuple[set[str], set[str]]] = {n: (set(), set()) for n in names}
    for m in m_nodes:
        a, c = _py_method_refs(m, names)
        refs[m.name] = (refs[m.name][0] | a, refs[m.name][1] | c)
    return _make_cohesion_record(rel, node.name, node.lineno, (node.end_lineno or node.lineno) - node.lineno + 1, refs)

def _ts_method_refs(mnode: Any, raw: bytes, mnames: set[str]) -> tuple[set[str], set[str]]:
    attrs, calls, stack = set(), set(), list(mnode.named_children)
    while stack:
        node = stack.pop()
        if node.type in _TS_CLASS_NODES:
            continue
        stack.extend(node.named_children)
        if node.type != "member_expression":
            continue
        obj, prop = node.child_by_field_name("object"), node.child_by_field_name("property")
        if obj is not None and obj.type == "this" and prop is not None:
            pname = ts_engine._decode(prop, raw)
            (calls if pname in mnames else attrs).add(pname)
    return attrs, calls

def _slice_brace(text: str, open_idx: int) -> tuple[str, int]:
    depth = 0
    for pos in range(open_idx, len(text)):
        depth += (text[pos] == "{") - (text[pos] == "}")
        if depth <= 0:
            return text[open_idx + 1:pos], pos + 1
    return text[open_idx + 1:], len(text)

def _js_regex_cohesion(source: str, rel: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for match in _JS_CLASS_RE.finditer(source):
        body, end_pos = _slice_brace(source, match.end() - 1)
        m_bodies, pos = {}, 0
        while (mm := _JS_METHOD_RE.search(body, pos)) is not None:
            m_text, pos = _slice_brace(body, mm.end() - 1)
            if mm.group(1) != "constructor":
                m_bodies[mm.group(1)] = m_text
        names = set(m_bodies)
        refs = {n: ({r for r in _JS_THIS_RE.findall(b) if r not in names}, {r for r in _JS_THIS_RE.findall(b) if r in names}) for n, b in m_bodies.items()}
        records.append(_make_cohesion_record(rel, match.group(1), source.count("\n", 0, match.start()) + 1, source.count("\n", match.start(), end_pos) + 1, refs))
    return records

def _ts_class_record(node: Any, raw: bytes, rel: str) -> dict[str, Any]:
    body = node.child_by_field_name("body")
    children = body.named_children if body is not None else ()
    valid = [(name, ch) for ch in children if ch.type == "method_definition" and (name := ts_engine._name_of(ch, raw) or "") and name != "constructor"]
    names = {name for name, _ in valid}
    refs: dict[str, tuple[set[str], set[str]]] = {n: (set(), set()) for n in names}
    for mname, mnode in valid:
        a, c = _ts_method_refs(mnode, raw, names)
        refs[mname] = (refs[mname][0] | a, refs[mname][1] | c)
    return _make_cohesion_record(rel, ts_engine._name_of(node, raw) or "<anonymous>", node.start_point[0] + 1, node.end_point[0] - node.start_point[0] + 1, refs)

def _js_cohesion(source: str, suffix: str, rel: str) -> list[dict[str, Any]]:
    tree, raw = ts_engine._parse_bytes(source, ts_engine.language_for_ext(suffix) or "javascript")
    if tree is None:
        return _js_regex_cohesion(source, rel)
    records, stack = [], [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type in _TS_CLASS_NODES:
            records.append(_ts_class_record(node, raw, rel))
        stack.extend(node.named_children)
    return records

def _file_cohesion_records(filepath: Path, rel: str) -> list[dict[str, Any]]:
    source = _read(filepath)
    if not source:
        return []
    suffix = filepath.suffix.lower()
    if suffix in _PY_EXTS:
        tree = _parse_py(source)
        return [r for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and (r := _py_class_record(n, rel))] if tree else []
    return _js_cohesion(source, suffix, rel) if suffix in _JS_EXTS else []

def _cohesion_findings(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for r in records:
        if r["is_god_class"]:
            findings.append(_finding("high", "repo-guard/arch/god-class", f"God-Class '{r['class']}' ({r['methods']} methods, {r['lines']} lines, LCOM4={r['lcom4']}) — split into {r['lcom4']} classes", r["file"], r["line"], {"lcom4": r["lcom4"], "methods": r["methods"], "lines": r["lines"]}))
        elif r["lcom4"] >= 3 and r["methods"] >= 6:
            findings.append(_finding("medium", "repo-guard/arch/lcom4", f"Low-cohesion class '{r['class']}' has LCOM4={r['lcom4']} across {r['methods']} methods — split responsibilities", r["file"], r["line"], {"lcom4": r["lcom4"], "methods": r["methods"]}))
    return findings

def analyze_class_cohesion(root: Path | str, *, files: list[Path] | None = None) -> dict[str, Any]:
    """Compute per-class LCOM4 cohesion and God-Class findings across Python and JS/TS files."""
    records = [rec for fp, rel in _walk_non_test(Path(root), _CODE_EXTS, files) for rec in _file_cohesion_records(fp, rel)]
    lcoms = [r["lcom4"] for r in records if r["methods"] > 0]
    findings = _cohesion_findings(records)
    return {"classes": records, "findings": findings, "summary": {"classes_analyzed": len(records), "low_cohesion_classes": sum(1 for f in findings if f["rule_id"] == "repo-guard/arch/lcom4"), "god_classes": sum(1 for r in records if r["is_god_class"]), "avg_lcom4": round(sum(lcoms) / len(lcoms), 2) if lcoms else 0.0}}

# ─── 2. Robert Martin Dependency Metrics & SDP Violations ───────────────────

def _is_py_abstract_class(node: ast.ClassDef) -> bool:
    if any(_attr_name(b) in _ABSTRACT_BASES for b in node.bases):
        return True
    if any(kw.arg == "metaclass" and _attr_name(kw.value) == "ABCMeta" for kw in node.keywords):
        return True
    return any(any(_attr_name(d) == "abstractmethod" for d in s.decorator_list) for s in node.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)))

def _py_abstractness(source: str) -> tuple[int, int]:
    tree = _parse_py(source)
    if tree is None:
        return 0, 0
    abs_n, tot_n, ta_cls = 0, 0, getattr(ast, "TypeAlias", None)
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            tot_n, abs_n = tot_n + 1, abs_n + int(_is_py_abstract_class(node))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            tot_n += 1
        elif (ta_cls and isinstance(node, ta_cls)) or (isinstance(node, ast.AnnAssign) and _attr_name(node.annotation) == "TypeAlias"):
            tot_n, abs_n = tot_n + 1, abs_n + 1
    return abs_n, tot_n

def _js_abstractness(source: str, lang: str) -> tuple[int, int]:
    tree, _ = ts_engine._parse_bytes(source, lang)
    if tree is None:
        abs_n = len(_JS_ABS_RE.findall(source))
        return abs_n, abs_n + len(_JS_CONC_RE.findall(source))
    nodes = [ch.named_children[0] if ch.type == "export_statement" and ch.named_children else ch for ch in tree.root_node.named_children]
    abs_n = sum(1 for n in nodes if n.type in _TS_ABS_NODES)
    return abs_n, abs_n + sum(1 for n in nodes if n.type in _TS_CONC_NODES)

def _module_entry(root: Path, mod: str, ca: int, ce: int) -> dict[str, Any]:
    instab = (ce / (ca + ce)) if (ca + ce) > 0 else 0.0
    fp = root / mod
    src, sfx = _read(fp), fp.suffix.lower()
    abs_n, tot_n = (0, 0) if not src else (_py_abstractness(src) if sfx in _PY_EXTS else (_js_abstractness(src, ts_engine.language_for_ext(sfx) or "javascript") if sfx in _JS_EXTS else (0, 0)))
    abstr = (abs_n / tot_n) if tot_n > 0 else 0.0
    zone = "zone_of_pain" if (ca + ce) > 0 and (abstr + instab) < 0.3 else ("zone_of_uselessness" if (ca + ce) > 0 and (abstr + instab) > 1.7 else "main_sequence")
    return {"ca": ca, "ce": ce, "instability": round(instab, 3), "abstractness": round(abstr, 3), "distance": round(abs(abstr + instab - 1.0), 3), "zone": zone}

def _module_findings(modules: dict[str, dict[str, Any]], out_map: dict[str, set[str]]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for mod, m in modules.items():
        if m["ca"] >= 10 and m["ce"] >= 8:
            findings.append(_finding("high", "repo-guard/arch/hub-module", f"High-blast-radius hub '{mod}' (Ca={m['ca']}, Ce={m['ce']}) — split central bottleneck", mod, 0, {"ca": m["ca"], "ce": m["ce"]}))
        if m["ca"] < 4 or m["instability"] > 0.25 + 1e-9:
            continue
        for dst_m in sorted(out_map[mod]):
            dst = modules[dst_m]
            if dst["instability"] >= 0.80 - 1e-9 and dst["ce"] >= 3:
                findings.append(_finding("medium", "repo-guard/arch/sdp-violation", f"SDP violation: stable module '{mod}' (Ca={m['ca']}, I={m['instability']:.2f}) depends on volatile leaf '{dst_m}' (I={dst['instability']:.2f}, Ce={dst['ce']})", mod, 0, {"target": dst_m, "src_instability": m["instability"], "dst_instability": dst["instability"]}))
    return findings

def compute_module_metrics(root: Path | str, *, edges: dict[str, set[str]] | None = None) -> dict[str, Any]:
    """Compute Ca, Ce, Instability I, Abstractness A, Distance D, SDP & Hub findings."""
    root_path = Path(root)
    raw_edges = edges if edges is not None else dep_graph.build_graph(root_path)[0]
    internal = sorted(m for m in raw_edges if not _is_test(m))
    internal_set = set(internal)
    out_map = {m: (raw_edges.get(m, set()) & internal_set) - {m} for m in internal}
    in_counts: dict[str, int] = defaultdict(int)
    for dsts in out_map.values():
        for dst_m in dsts:
            in_counts[dst_m] += 1
    modules = {m: _module_entry(root_path, m, in_counts[m], len(out_map[m])) for m in internal}
    findings = _module_findings(modules, out_map)
    counts: dict[str, int] = defaultdict(int)
    for hit in findings:
        counts[hit["rule_id"]] += 1
    avg_dist = round(sum(m["distance"] for m in modules.values()) / len(modules), 3) if modules else 0.0
    return {"modules": modules, "findings": findings, "summary": {"modules_analyzed": len(modules), "sdp_violations": counts["repo-guard/arch/sdp-violation"], "hub_modules": counts["repo-guard/arch/hub-module"], "avg_distance": avg_dist}}

# ─── 3. Boundary Encapsulation & Unsupervised Community Detection ───────────

def _is_priv(name: str) -> bool:
    return name.startswith("_") and name != "_" and not _is_dunder(name)

def _is_cross_private(alias_name: str, target: str | None, rel: str) -> bool:
    if not target or target == rel or _is_test(target):
        return False
    t_path = PurePosixPath(target)
    return _is_priv(alias_name) or (any(_is_priv(p) for p in t_path.with_suffix("").parts) and t_path.parent != PurePosixPath(rel).parent)

def _module_all_exports(tree: ast.Module) -> set[str]:
    exports: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            if isinstance(node.value, (ast.List, ast.Tuple, ast.Set)):
                exports.update(e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str))
    return exports

def _import_from_hits(node: ast.ImportFrom, rel: str, dotted_index: dict[str, str], reexports: set[str]) -> list[tuple[str, str, int]]:
    me_path = PurePosixPath(rel)
    base = ("." * (node.level or 0)) + (node.module or "")
    base_target = dep_graph._resolve_dotted(base, me_path, dotted_index) if base else None
    sep = "" if base.endswith(".") else "."
    hits: list[tuple[str, str, int]] = []
    for alias in node.names:
        if alias.name == "*" or alias.name in reexports:
            continue
        target = base_target or dep_graph._resolve_dotted(f"{base}{sep}{alias.name}", me_path, dotted_index)
        if _is_cross_private(alias.name, target, rel) and target:
            hits.append((target, alias.name, node.lineno))
    return hits

def _group_private_imports(tree: ast.Module, rel: str, dotted_index: dict[str, str]) -> dict[str, tuple[int, list[str]]]:
    reexports = _module_all_exports(tree)
    grouped: dict[str, tuple[int, list[str]]] = {}
    for node in (n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)):
        for target, sym, lineno in _import_from_hits(node, rel, dotted_index, reexports):
            _, syms = grouped.setdefault(target, (lineno, []))
            if sym not in syms:
                syms.append(sym)
    return grouped

def _scan_file_private_imports(filepath: Path, rel: str, dotted_index: dict[str, str]) -> list[dict[str, Any]]:
    tree = _parse_py(_read(filepath)) if filepath.suffix.lower() in _PY_EXTS else None
    if not tree:
        return []
    findings: list[dict[str, Any]] = []
    for target, (lineno, syms) in sorted(_group_private_imports(tree, rel, dotted_index).items()):
        sym_label = f"'{syms[0]}'" if len(syms) == 1 else f"{len(syms)} private symbols ({', '.join(syms[:4])}{'...' if len(syms) > 4 else ''})"
        findings.append(_finding("medium", "repo-guard/arch/private-import", f"Private cross-boundary import: '{rel}' imports {sym_label} from '{target}' — expose a public API", rel, lineno, {"symbol": syms[0], "symbols": syms, "target": target}))
    return findings

def _lpa_step(order: list[str], adj: dict[str, dict[str, float]], labels: dict[str, str]) -> bool:
    changed = False
    for node in order:
        nbrs = adj.get(node)
        if not nbrs:
            continue
        weights: dict[str, float] = defaultdict(float)
        for nb, weight in nbrs.items():
            weights[labels[nb]] += weight
        best_w = max(weights.values())
        best = [lbl for lbl, w in weights.items() if abs(w - best_w) <= 1e-12]
        chosen = labels[node] if labels[node] in best else min(best)
        if chosen != labels[node]:
            labels[node], changed = chosen, True
    return changed

def _modularity_q(adj: dict[str, dict[str, float]], groups: dict[str, list[str]]) -> float:
    deg = {u: sum(nbrs.values()) for u, nbrs in adj.items()}
    two_m = sum(deg.values())
    if two_m <= 0.0:
        return 0.0
    q_val = sum((sum(w for u in ms for v, w in adj.get(u, {}).items() if v in set(ms)) / two_m) - (sum(deg.get(u, 0.0) for u in ms) / two_m) ** 2 for ms in groups.values())
    return round(max(-0.5, min(1.0, q_val)), 4)

def _cluster_communities(internal: list[str], adj: dict[str, dict[str, float]]) -> tuple[list[dict[str, Any]], float]:
    labels, order = {n: n for n in internal}, sorted(internal, key=lambda n: (len(adj.get(n, ())), n))
    for _ in range(25):
        if not _lpa_step(order, adj, labels):
            break
    grouped: dict[str, list[str]] = defaultdict(list)
    for mod, lbl in labels.items():
        grouped[lbl].append(mod)
    clusters = [{"id": i, "modules": sorted(ms), "size": len(ms)} for i, ms in enumerate(sorted(grouped.values(), key=lambda g: (-len(g), min(g))), 1)]
    return clusters, _modularity_q(adj, grouped)

def _build_boundary_graph(internal: list[str], raw_edges: dict[str, set[str]], forensics: dict[str, Any] | None) -> tuple[dict[str, dict[str, float]], int, int]:
    internal_set, adj, cross_dir, intra_dir = set(internal), {m: {} for m in internal}, 0, 0
    for src_m in internal:
        src_dir = PurePosixPath(src_m).parent.as_posix()
        for dst_m in (raw_edges.get(src_m, set()) & internal_set) - {src_m}:
            same = PurePosixPath(dst_m).parent.as_posix() == src_dir
            intra_dir, cross_dir = intra_dir + int(same), cross_dir + int(not same)
            adj[src_m][dst_m], adj[dst_m][src_m] = adj[src_m].get(dst_m, 0.0) + 1.0, adj[dst_m].get(src_m, 0.0) + 1.0
    for pair in (forensics or {}).get("change_coupling") or []:
        fa, fb = _norm(pair.get("file_a", "")), _norm(pair.get("file_b", ""))
        if fa in internal_set and fb in internal_set and fa != fb and pair.get("shared_commits", 0) >= 4:
            weight = max(0.1, float(pair.get("coupling_pct", 0.0)) / 100.0)
            adj[fa][fb], adj[fb][fa] = adj[fa].get(fb, 0.0) + weight, adj[fb].get(fa, 0.0) + weight
    return adj, cross_dir, intra_dir

def analyze_boundaries(root: Path | str, *, edges: dict[str, set[str]] | None = None, forensics: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check private cross-module imports and run community clustering & boundary leakage analysis."""
    root_path = Path(root)
    raw_edges = edges if edges is not None else dep_graph.build_graph(root_path)[0]
    non_test = _walk_non_test(root_path, _CODE_EXTS)
    dotted_index, _ = dep_graph._build_indexes([f for f, _ in non_test], dict(non_test))
    findings = [h for f, rel in non_test for h in _scan_file_private_imports(f, rel, dotted_index)]
    internal = sorted(m for m in raw_edges if not _is_test(m))
    adj, cross_dir, intra_dir = _build_boundary_graph(internal, raw_edges, forensics)
    clusters, mod_q = _cluster_communities(internal, adj)
    total = cross_dir + intra_dir
    return {"findings": findings, "communities": clusters, "modularity_q": mod_q, "boundary_leakage_ratio": round(cross_dir / total, 3) if total > 0 else 0.0, "cross_dir_edges": cross_dir, "intra_dir_edges": intra_dir}

# ─── 4. Cross-Referenced Hidden Logical Coupling ────────────────────────────

def _statically_linked(file_a: str, file_b: str, edges: dict[str, set[str]]) -> bool:
    out_a, out_b = edges.get(file_a, set()), edges.get(file_b, set())
    return (file_b in out_a) or (file_a in out_b) or any(file_b in edges.get(m, ()) for m in out_a) or any(file_a in edges.get(m, ()) for m in out_b)

def _hidden_pair_record(item: dict[str, Any], norm_edges: dict[str, set[str]]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    fa, fb = _norm(item.get("file_a", "")), _norm(item.get("file_b", ""))
    shared, pct = int(item.get("shared_commits", 0)), float(item.get("coupling_pct", 0.0))
    if not (fa and fb and fa != fb and shared >= 4 and pct >= 55.0):
        return None
    if PurePosixPath(fa).suffix.lower() not in _CODE_EXTS or PurePosixPath(fb).suffix.lower() not in _CODE_EXTS:
        return None
    if _is_test(fa) or _is_test(fb) or _statically_linked(fa, fb, norm_edges):
        return None
    diff_dirs = PurePosixPath(fa).parent != PurePosixPath(fb).parent
    pair = {"file_a": fa, "file_b": fb, "shared_commits": shared, "coupling_pct": pct, "different_directories": diff_dirs}
    return pair, _finding("medium" if diff_dirs else "low", "repo-guard/arch/hidden-coupling", f"Hidden logical coupling: '{fa}' and '{fb}' co-change {pct:.1f}% across {shared} commits with no static import link", fa, 0, {"paired_file": fb, "shared_commits": shared, "coupling_pct": pct})

def detect_hidden_coupling(root: Path | str, *, forensics: dict[str, Any] | None = None, edges: dict[str, set[str]] | None = None) -> dict[str, Any]:
    """Flag temporally coupled non-test modules lacking direct or 1-hop static import edges."""
    root_path = Path(root)
    forensics_rep = forensics if forensics is not None else git_forensics.analyze_git_forensics(root_path)
    raw_edges = edges if edges is not None else dep_graph.build_graph(root_path)[0]
    norm_edges = {_norm(k): {_norm(v) for v in vs} for k, vs in raw_edges.items()}
    hits = [h for item in (forensics_rep.get("change_coupling") or []) if (h := _hidden_pair_record(item, norm_edges))]
    return {"pairs": [h[0] for h in hits], "findings": [h[1] for h in hits]}

# ─── 5. Anti-Lasagna Depth, AST Error Idioms & Churn-Weighted Hotspots ──────

def _is_simple_call(expr: ast.AST | None) -> bool:
    target = expr.value if isinstance(expr, ast.Await) else expr
    return isinstance(target, ast.Call) and not any(isinstance(n, _COMPLEX_NODES) for n in ast.walk(target))

def _is_assign_ret(first: ast.stmt, second: ast.stmt) -> bool:
    if not (isinstance(first, ast.Assign) and len(first.targets) == 1 and isinstance(first.targets[0], ast.Name)):
        return False
    return isinstance(second, ast.Return) and isinstance(second.value, ast.Name) and second.value.id == first.targets[0].id and _is_simple_call(first.value)

def _is_shallow_wrapper(func: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    stmts = list(func.body)
    if stmts and isinstance(stmts[0], ast.Expr) and isinstance(stmts[0].value, ast.Constant) and isinstance(stmts[0].value.value, str):
        stmts = stmts[1:]
    if not stmts or len(stmts) > 2 or ((stmts[-1].end_lineno or stmts[-1].lineno) - stmts[0].lineno + 1) > 2:
        return False
    return (isinstance(stmts[0], (ast.Return, ast.Expr)) and _is_simple_call(stmts[0].value)) if len(stmts) == 1 else _is_assign_ret(stmts[0], stmts[1])

def _looks_like_err_expr(expr: ast.AST) -> bool:
    if isinstance(expr, ast.Constant):
        return isinstance(expr.value, str) and bool(expr.value.strip())
    if isinstance(expr, ast.Name):
        return bool(_ERR_VAR_RE.search(expr.id))
    return isinstance(expr, ast.Call) and ("error" in _attr_name(expr.func).lower() or _attr_name(expr.func) == "str")

def _is_error_tuple(value: ast.AST | None, in_except: bool) -> bool:
    if not isinstance(value, ast.Tuple) or len(value.elts) != 2:
        return False
    if in_except:
        return True
    left, right = value.elts
    nil_l = isinstance(left, ast.Constant) and left.value in (None, False)
    nil_r = isinstance(right, ast.Constant) and right.value in (None, False)
    return (nil_l != nil_r) and _looks_like_err_expr(right if nil_l else left)

def _classify_except_return(ret: ast.Return, is_broad: bool, stats: dict[str, Any]) -> None:
    if isinstance(ret.value, ast.Constant) and ret.value.value is None:
        stats["none_sentinels"], stats["broad_none_sentinels"] = stats["none_sentinels"] + 1, stats["broad_none_sentinels"] + int(is_broad)
        stats["first_line"] = stats["first_line"] or ret.lineno
    elif _is_error_tuple(ret.value, in_except=True):
        stats["tuple_sentinels"], stats["first_line"] = stats["tuple_sentinels"] + 1, stats["first_line"] or ret.lineno

def _record_except(node: ast.ExceptHandler, stats: dict[str, Any], seen: set[int]) -> None:
    is_broad = node.type is None or _attr_name(node.type) in _BROAD_EXCS
    only = node.body[0] if len(node.body) == 1 else None
    is_noop = isinstance(only, ast.Pass) or (isinstance(only, ast.Expr) and isinstance(only.value, ast.Constant) and only.value.value is Ellipsis)
    if is_broad and is_noop:
        stats["silent_swallows"], stats["first_line"] = stats["silent_swallows"] + 1, stats["first_line"] or node.lineno
    for sub in ast.walk(node):
        if isinstance(sub, ast.Return):
            seen.add(id(sub))
            _classify_except_return(sub, is_broad, stats)

def _is_system_exit(node: ast.Raise) -> bool:
    exc = node.exc
    return _attr_name(exc.func if isinstance(exc, ast.Call) else exc) == "SystemExit"

def _inspect_error_idioms(tree: ast.Module) -> dict[str, Any]:
    stats: dict[str, Any] = {"raises": 0, "tuple_sentinels": 0, "none_sentinels": 0, "broad_none_sentinels": 0, "silent_swallows": 0, "first_line": 0}
    seen: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and not _is_system_exit(node):
            stats["raises"] += 1
        elif isinstance(node, ast.ExceptHandler):
            _record_except(node, stats, seen)
    for node in ast.walk(tree):
        if isinstance(node, ast.Return) and id(node) not in seen and _is_error_tuple(node.value, False):
            stats["tuple_sentinels"], stats["first_line"] = stats["tuple_sentinels"] + 1, stats["first_line"] or node.lineno
    return stats

def _error_idiom_finding(rel: str, idioms: dict[str, Any]) -> dict[str, Any] | None:
    if idioms["silent_swallows"] >= 1:
        sev = "medium" if idioms["silent_swallows"] >= 2 else "low"
        return _finding(sev, "repo-guard/arch/error-idiom-drift", f"Silent error swallowing in '{rel}' ({idioms['silent_swallows']} broad `except: pass` handler(s)) — handle or re-raise", rel, idioms["first_line"], {**idioms, "remediation": _RULE_REMEDIATION["silent-swallow"]})
    mixed = (idioms["raises"] >= 1 and idioms["tuple_sentinels"] >= 1) or (idioms["raises"] >= 1 and idioms["broad_none_sentinels"] >= 1)
    if mixed:
        return _finding("medium", "repo-guard/arch/error-idiom-drift", f"Inconsistent error-handling idioms in '{rel}': mixes `raise` ({idioms['raises']}x) with sentinel returns ({idioms['tuple_sentinels'] + idioms['broad_none_sentinels']}x)", rel, idioms["first_line"], idioms)
    return None

def _shallow_module_check(tree: ast.Module, rel: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    counted = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not _is_dunder(n.name) and not any(_attr_name(d) in _SKIP_DECS for d in n.decorator_list)]
    wrappers = [f for f in counted if _is_shallow_wrapper(f)]
    if not counted or len(wrappers) < 5 or (len(wrappers) / len(counted)) <= 0.40:
        return None, None
    ratio = round(len(wrappers) / len(counted), 3)
    rec = {"file": rel, "shallow_wrappers": len(wrappers), "total_functions": len(counted), "ratio": ratio}
    return rec, _finding("medium", "repo-guard/arch/shallow-wrappers", f"Shallow-module lasagna in '{rel}': {len(wrappers)}/{len(counted)} functions ({ratio:.0%}) are pass-through wrappers", rel, wrappers[0].lineno, rec)

def _cross_module_idiom_hit(error_idioms: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    raise_only = [f for f, d in error_idioms.items() if d["silent_swallows"] == 0 and d["raises"] >= 1 and d["tuple_sentinels"] == 0]
    tuple_only = [(f, d["first_line"]) for f, d in error_idioms.items() if d["silent_swallows"] == 0 and d["tuple_sentinels"] >= 1 and d["raises"] == 0]
    if len(raise_only) < 2 or len(tuple_only) < 2:
        return None
    return _finding("low", "repo-guard/arch/error-idiom-drift", f"Cross-module error-idiom drift: {len(raise_only)} modules raise exceptions while {len(tuple_only)} return `(val, err)` tuples", tuple_only[0][0], tuple_only[0][1], {"remediation": _RULE_REMEDIATION["cross-idiom"]})

def _score_churn_hotspots(forensics: dict[str, Any], findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    commits_map, fallback_risk = {}, {}
    for entry in forensics.get("hotspots") or []:
        if (fp := _norm(entry.get("file", ""))):
            commits_map[fp] = int(entry.get("commits", 0))
            if float(entry.get("cx_points", 0.0)) > 0.0:
                fallback_risk[fp] = float(entry["cx_points"])
    risk_by_file: dict[str, float] = defaultdict(float)
    for item in findings:
        if (fp := _norm(item.get("file", ""))):
            risk_by_file[fp] += _SEV_RISK.get(str(item.get("severity") or "low").lower(), 1.0)
    for fp, pts in fallback_risk.items():
        risk_by_file.setdefault(fp, pts)
    scored = [{"file": fp, "commits": (c := commits_map.get(fp, 0)), "base_risk": round(br, 2), "churn_multiplier": round(m := 1.0 + math.log2(1.0 + c), 3), "hotspot_weighted_risk": round(br * m, 2)} for fp, br in risk_by_file.items() if br > 0.0]
    return sorted(scored, key=lambda r: (-r["hotspot_weighted_risk"], -r["commits"], r["file"]))

def analyze_clean_code_depth(root: Path | str, *, forensics: dict[str, Any] | None = None, findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Detect shallow-wrapper lasagna modules, AST error-idiom drift, and churn-weighted hotspots."""
    root_path = Path(root)
    forensics_rep = forensics if forensics is not None else git_forensics.analyze_git_forensics(root_path)
    shallow_modules, depth_findings, error_idioms = [], [], {}
    for fp, rel in _walk_non_test(root_path, _PY_EXTS):
        if (tree := _parse_py(_read(fp))) is None:
            continue
        s_rec, s_hit = _shallow_module_check(tree, rel)
        if s_rec and s_hit:
            shallow_modules.append(s_rec)
            depth_findings.append(s_hit)
        idioms = _inspect_error_idioms(tree)
        error_idioms[rel] = idioms
        if (err_hit := _error_idiom_finding(rel, idioms)) is not None:
            depth_findings.append(err_hit)
    if (cross_hit := _cross_module_idiom_hit(error_idioms)) is not None:
        depth_findings.append(cross_hit)
    return {"shallow_modules": shallow_modules, "error_idioms": error_idioms, "churn_weighted_hotspots": _score_churn_hotspots(forensics_rep, list(findings or []) + depth_findings), "findings": depth_findings}

# ─── 6. Unified Entrypoint & Architecture Health Score ──────────────────────

def _architecture_score(findings: list[dict[str, Any]], module_count: int) -> float:
    raw_pts = sum(_SCORE_W.get(str(f.get("severity") or "low").lower(), 2.0) for f in findings)
    return 100.0 if raw_pts <= 0.0 else round(max(0.0, min(100.0, 100.0 - 25.0 * math.log10(1.0 + raw_pts / max(1.0, module_count / 8.0)))), 1)

def analyze_architecture_health(root: Path | str, *, forensics: dict[str, Any] | None = None, findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run all architecture quality and anti-lasagna checks and return a unified report."""
    root_path = Path(root).resolve()
    edges, _ = dep_graph.build_graph(root_path)
    forensics_rep = forensics if forensics is not None else git_forensics.analyze_git_forensics(root_path, findings=findings)
    cohesion_res, mod_res = analyze_class_cohesion(root_path), compute_module_metrics(root_path, edges=edges)
    bound_res, hidden_res = analyze_boundaries(root_path, edges=edges, forensics=forensics_rep), detect_hidden_coupling(root_path, forensics=forensics_rep, edges=edges)
    arch_base = cohesion_res["findings"] + mod_res["findings"] + bound_res["findings"] + hidden_res["findings"]
    depth_res = analyze_clean_code_depth(root_path, forensics=forensics_rep, findings=list(findings or []) + arch_base)
    all_findings = arch_base + depth_res["findings"]
    score, hotspots = _architecture_score(all_findings, len(mod_res["modules"])), depth_res["churn_weighted_hotspots"]
    sev: dict[str, int] = defaultdict(int)
    for hit in all_findings:
        sev[str(hit.get("severity") or "low")] += 1
    comms = {"clusters": bound_res["communities"], "modularity_q": bound_res["modularity_q"], "boundary_leakage_ratio": bound_res["boundary_leakage_ratio"], "cross_dir_edges": bound_res["cross_dir_edges"], "intra_dir_edges": bound_res["intra_dir_edges"]}
    depth = {"shallow_modules": depth_res["shallow_modules"], "error_idioms": depth_res["error_idioms"], "churn_weighted_hotspots": hotspots}
    summary = {"architecture_health_score": score, "total_findings": len(all_findings), "high_findings": sev["high"], "medium_findings": sev["medium"], "low_findings": sev["low"], "modules_analyzed": len(mod_res["modules"]), "classes_analyzed": len(cohesion_res["classes"]), "communities_detected": len(bound_res["communities"]), "modularity_q": bound_res["modularity_q"], "boundary_leakage_ratio": bound_res["boundary_leakage_ratio"], "hidden_coupling_pairs": len(hidden_res["pairs"]), "shallow_modules": len(depth_res["shallow_modules"]), "top_churn_hotspot": hotspots[0] if hotspots else None}
    return {"architecture_health_score": score, "findings": all_findings, "module_metrics": mod_res["modules"], "cohesion": cohesion_res["classes"], "communities": comms, "hidden_coupling": hidden_res["pairs"], "clean_code_depth": depth, "summary": summary}
