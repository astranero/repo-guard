#!/usr/bin/env python3
"""3-Tier Hybrid Transitive Call-Graph Reachability & Wheel Native-Binary Auditor (v4.0).
Strictly static (zero untrusted code execution; stdlib + `sbom_parsers` + `gitignore_filter`).
"""
from __future__ import annotations
import ast, dis, hashlib, json, re, shutil, struct, subprocess, tomllib, types, urllib.parse, zipfile
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
import gitignore_filter, sbom_parsers

TIER_1_LOCKFILE, TIER_2_DIRECT = "Tier 1: Lockfile Present", "Tier 2: Direct Import"
TIER_3_TRANSITIVE, TIER_3_DYNAMIC = "Tier 3: Transitive Symbol-Verified", "Tier 3-Dynamic: Ambiguous Reflection/Eval"
TIER_4_NATIVE = "Tier 4: Vendored Native Binary"
REACHABILITY_TIERS = (TIER_1_LOCKFILE, TIER_2_DIRECT, TIER_3_TRANSITIVE, TIER_3_DYNAMIC, TIER_4_NATIVE)
_BLOCKED_VEX_TIERS = frozenset({TIER_3_TRANSITIVE, TIER_3_DYNAMIC, TIER_4_NATIVE})
_EXCLUDE_DIRS = frozenset({".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor"})
_TEST_DIRS = frozenset({"tests", "test", "__tests__", "spec", "specs", "benchmark", "bench"})
_JS_EXTS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})
_PY_IMPORT_TO_DIST = {
    "pil": "pillow", "yaml": "pyyaml", "cv2": "opencv-python", "bs4": "beautifulsoup4",
    "sklearn": "scikit-learn", "jwt": "pyjwt", "crypto": "pycryptodome",
    "dotenv": "python-dotenv", "dateutil": "python-dateutil", "attr": "attrs",
    "pkg_resources": "setuptools", "gi": "pygobject", "magic": "python-magic",
    "serial": "pyserial", "usb": "pyusb", "wx": "wxpython", "jose": "python-jose",
    "multipart": "python-multipart", "dns": "dnspython", "docx": "python-docx",
    "fitz": "pymupdf", "lxml": "lxml", "psycopg2": "psycopg2-binary",
    "google": "google-api-python-client", "ruamel": "ruamel-yaml",
}
_PY_DIST_TO_IMPORT = {d: {k for k, v in _PY_IMPORT_TO_DIST.items() if v == d} for d in set(_PY_IMPORT_TO_DIST.values())}
_DYNAMIC_PY_CALLS = frozenset({"getattr", "eval", "exec", "__import__", "import_module"})
_JS_DEF_RE = re.compile(r"(?:import\s+([A-Za-z_$]\w*)\s+from\s+|(?:const|let|var)\s+([A-Za-z_$]\w*)\s*=\s*require\(\s*)['\"]([^./'\"][^'\"]*)['\"]")
_JS_NAMED_RE = re.compile(r"(?:import\s+\{([^}]+)\}\s+from\s+|(?:const|let|var)\s+\{([^}]+)\}\s*=\s*require\(\s*)['\"]([^./'\"][^'\"]*)['\"]")
_JS_DYN_RE = re.compile(r"(?:\beval\s*\(|\bFunction\s*\(|\brequire\s*\(\s*[A-Za-z_$])")
_JS_FN_RE = re.compile(r"(?:export\s+function\s+|exports\.|function\s+)([A-Za-z_$]\w*)")
_PNPM_ENTRY_RE = re.compile(r"^  ['\"]?/?(@?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?)[@/]([0-9][^\s:'\"(]+)")
_MAX_ZIP_MEMBERS, _MAX_SOURCE_BYTES, _MAX_BINARY_BYTES = 2000, 2 * 1024 * 1024, 32 * 1024 * 1024
_MAX_ELF_SECTIONS, _MAX_ELF_PHDRS, _MAX_DYN_ENTRIES = 4096, 256, 4096
CURATED_NATIVE_VULNS: dict[str, dict[str, Any]] = {k: {"cve": c, "severity": s, "summary": d} for k, (c, s, d) in {
    "libfreetype": ("CVE-2025-27363", "high", "FreeType GX subglyph OOB write"), "libxml2": ("CVE-2025-24928", "high", "libxml2 stack buffer overflow"),
    "libssl": ("CVE-2024-5535", "high", "OpenSSL ALPN buffer overread"), "libcrypto": ("CVE-2024-5535", "high", "OpenSSL libcrypto advisory"),
    "libpng": ("CVE-2019-7317", "medium", "libpng png_image_free UAF"), "libwebp": ("CVE-2023-4863", "critical", "libwebp Huffman heap overflow (KEV)"),
    "libexpat": ("CVE-2024-45491", "high", "libexpat dtdCopy integer overflow"), "libz": ("CVE-2022-37434", "critical", "zlib inflate extra-field overflow"),
    "libtiff": ("CVE-2023-6228", "medium", "libtiff codec heap overflow"), "libjpeg": ("CVE-2023-2804", "medium", "libjpeg-turbo lossless overread"),
}.items()}
_SUMMARY_MEM_CACHE: dict[tuple[str, str], "PkgCallSummary"] = {}
_INVALID_BIN: dict[str, Any] = {"valid": False, "format": "unknown", "endian": None, "bits": 0, "soname": None, "needed": []}

@dataclass
class PkgCallSummary:
    """Content-cached static call summary for a single resolved package."""
    purl: str; sha256: str; package: str
    exports: dict[str, set[str]] = field(default_factory=dict)
    dynamic_hits: list[dict[str, Any]] = field(default_factory=list)
    source_kind: str = "missing"
    def to_cache_dict(self) -> dict[str, Any]:
        """Serialize summary into a JSON-safe cache payload."""
        return {"purl": self.purl, "sha256": self.sha256, "package": self.package, "exports": {k: sorted(v) for k, v in self.exports.items()}, "dynamic_hits": list(self.dynamic_hits), "source_kind": self.source_kind}
    @classmethod
    def from_cache_dict(cls, p: dict[str, Any]) -> "PkgCallSummary":
        """Reconstruct a `PkgCallSummary` from a cached JSON dictionary."""
        return cls(str(p.get("purl", "")), str(p.get("sha256", "")), str(p.get("package", "")), {str(k): set(v) for k, v in p.get("exports", {}).items()}, list(p.get("dynamic_hits", ())), str(p.get("source_kind", "missing")))

def clear_summary_cache() -> None:
    """Clear the in-memory content-addressed `PkgCallSummary` cache."""
    _SUMMARY_MEM_CACHE.clear()

def can_auto_emit_vex_not_affected(result: dict[str, Any]) -> bool:
    """Return True ONLY when the conservative 4-verdict classifier proves `unreachable`."""
    import reachability_verdicts

    return bool(reachability_verdicts.classify_verdict(result)["auto_vex_not_affected"])

def _norm_pkg(name: str) -> str:
    c = name.strip().lower()
    return c if "/" in c else re.sub(r"[-_.]+", "-", c)
def _import_to_pkg_key(mod_name: str) -> str:
    top = mod_name.split(".")[0].strip().lower()
    return _norm_pkg(_PY_IMPORT_TO_DIST.get(top, top))
def _purl_to_pkg_key(purl: str) -> str:
    body = purl.split(":", 1)[-1].split("/", 1)[-1]
    return _norm_pkg(urllib.parse.unquote(body[:body.rfind("@")] if body.rfind("@") > 0 else body))
def _is_test_path(rel_posix: str) -> bool:
    p = Path(rel_posix.lower())
    return bool(set(p.parts) & _TEST_DIRS) or p.name.startswith("test_") or any(t in p.name for t in ("_test.", ".spec.", ".test."))

def _load_poetry_edges(root: Path, edges: dict[str, set[str]]) -> None:
    if not (lock := root / "poetry.lock").is_file(): return
    try: pkgs = tomllib.loads(lock.read_text(encoding="utf-8", errors="replace")).get("package", ())
    except (OSError, tomllib.TOMLDecodeError, ValueError): return
    for pkg in (p for p in pkgs if isinstance(p, dict) and p.get("name") and isinstance(p.get("dependencies"), dict)):
        edges.setdefault(_norm_pkg(str(pkg["name"])), set()).update(_norm_pkg(k) for k in pkg["dependencies"] if k != "python")
def _load_pnpm_edges(root: Path, edges: dict[str, set[str]]) -> None:
    if not (lock := root / "pnpm-lock.yaml").is_file(): return
    cur, in_deps = "", False
    for line in lock.read_text(encoding="utf-8", errors="replace").splitlines():
        if match := _PNPM_ENTRY_RE.match(line):
            cur, in_deps = _norm_pkg(match.group(1)), False; edges.setdefault(cur, set())
        elif cur and line.startswith("    dependencies:"): in_deps = True
        elif in_deps and line.startswith("      ") and ":" in line: edges[cur].add(_norm_pkg(line.strip().split(":", 1)[0].strip("'\"")))
        elif in_deps: in_deps = False

def build_dependency_dag(root: Path) -> tuple[dict[str, set[str]], dict[str, dict[str, Any]]]:
    """Build directed package DAG (`pkg_a -> {pkg_b}`) and component metadata from lockfiles."""
    edges, meta = {}, {}
    for comp in sbom_parsers.parse_all_ecosystems(root).get("components", ()):
        key = _norm_pkg(comp.name); edges.setdefault(key, set())
        sha = next((h["content"] for h in comp.hashes if h.get("alg") == "SHA-256"), "")
        meta.setdefault(key, {"name": comp.name, "version": comp.version, "ecosystem": comp.ecosystem, "purl": comp.purl, "sha256": sha, "direct": comp.direct})
        edges[key].update(d for d in (_purl_to_pkg_key(dp) for dp in comp.dependencies) if d and d != key)
    _load_poetry_edges(root, edges); _load_pnpm_edges(root, edges)
    return edges, meta

def _dotted_chain(node: ast.AST) -> tuple[str | None, list[str]]:
    attrs, cur = [], node
    while isinstance(cur, ast.Attribute): attrs.append(cur.attr); cur = cur.value
    return (cur.id, attrs[::-1]) if isinstance(cur, ast.Name) else (None, [])
def _add_import_node(node: ast.Import, aliases: dict[str, tuple[str, str]], pkgs: set[str]) -> None:
    for al in node.names:
        pkg = _import_to_pkg_key(al.name); pkgs.add(pkg)
        aliases[al.asname or al.name.split(".")[0]] = (pkg, ".".join(al.name.split(".")[1:]) if al.asname else "")
def _add_import_from_node(node: ast.ImportFrom, own_pkg: str, aliases: dict[str, tuple[str, str]], pkgs: set[str]) -> None:
    pkg = own_pkg if (node.level > 0 and own_pkg) else (_import_to_pkg_key(node.module) if node.module else "")
    if not pkg: return
    if node.level == 0: pkgs.add(pkg)
    for al in (a for a in node.names if a.name != "*"): aliases[al.asname or al.name] = (pkg, al.name)
def _collect_py_import_aliases(tree: ast.AST, own_pkg: str = "") -> tuple[dict[str, tuple[str, str]], set[str]]:
    aliases, pkgs = {}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import): _add_import_node(node, aliases, pkgs)
        elif isinstance(node, ast.ImportFrom): _add_import_from_node(node, own_pkg, aliases, pkgs)
    return aliases, pkgs
def _resolve_call_target(call: ast.Call, aliases: dict[str, tuple[str, str]], var_types: dict[str, tuple[str, str]]) -> tuple[str, list[str]] | None:
    root_name, attrs = _dotted_chain(call.func)
    binding = (aliases.get(root_name) or var_types.get(root_name)) if root_name else None
    parts = [p for p in (binding[1], *attrs) if p] if binding else []
    return (binding[0], ([parts[0]] if len(parts) == 1 else [".".join(parts), parts[-1]])) if (binding and parts) else None
def _record_prod_ast_node(node: ast.AST, rel: str, aliases: dict[str, tuple[str, str]], var_types: dict[str, tuple[str, str]], prod_calls: dict[tuple[str, str], list[str]]) -> None:
    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
        if (res := _resolve_call_target(node.value, aliases, var_types)) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            var_types[node.targets[0].id] = (res[0], res[1][0])
    elif isinstance(node, ast.Call) and (res := _resolve_call_target(node, aliases, var_types)):
        for sym in res[1]: prod_calls.setdefault((res[0], sym), []).append(f"{rel}:{node.lineno}")
def _scan_py_file(rel: str, text: str, prod_calls: dict[tuple[str, str], list[str]]) -> set[str]:
    try: tree = ast.parse(text)
    except SyntaxError: return set()
    aliases, pkgs = _collect_py_import_aliases(tree)
    var_types: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree): _record_prod_ast_node(node, rel, aliases, var_types, prod_calls)
    return pkgs
def _extract_js_aliases(text: str) -> tuple[dict[str, tuple[str, str]], set[str]]:
    aliases, pkgs = {}, set()
    for m in _JS_DEF_RE.finditer(text):
        pkg = _norm_pkg("/".join(m.group(3).split("/")[:2]) if m.group(3).startswith("@") else m.group(3).split("/")[0])
        pkgs.add(pkg); aliases[m.group(1) or m.group(2)] = (pkg, "")
    for m in _JS_NAMED_RE.finditer(text):
        pkg = _norm_pkg("/".join(m.group(3).split("/")[:2]) if m.group(3).startswith("@") else m.group(3).split("/")[0])
        pkgs.add(pkg)
        for item in (m.group(1) or m.group(2)).split(","):
            if parts := [p.strip() for p in re.split(r"\s+as\s+|:", item.strip()) if p.strip()]: aliases[parts[-1]] = (pkg, parts[0])
    return aliases, pkgs
def _scan_js_file(rel: str, text: str, prod_calls: dict[tuple[str, str], list[str]]) -> set[str]:
    aliases, pkgs = _extract_js_aliases(text)
    for lineno, line in enumerate(text.splitlines(), 1):
        for local, (pkg, sym) in aliases.items():
            if sym and re.search(rf"\b{re.escape(local)}\s*\(", line): prod_calls.setdefault((pkg, sym), []).append(f"{rel}:{lineno}")
            elif not sym:
                for cm in re.finditer(rf"\b{re.escape(local)}\.([A-Za-z_$]\w*)\s*\(", line): prod_calls.setdefault((pkg, cm.group(1)), []).append(f"{rel}:{lineno}")
    return pkgs

def collect_first_party_calls(root: Path) -> dict[str, Any]:
    """Collect production direct imports and call sites while strictly excluding test files."""
    files = gitignore_filter.walk_files(root, extensions={".py", *_JS_EXTS}, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True)
    prod_imports, test_imports, prod_calls, test_count = set(), set(), {}, 0
    for path in files:
        rel, scanner = path.relative_to(root).as_posix(), (_scan_py_file if path.suffix == ".py" else _scan_js_file)
        try: text = path.read_text(encoding="utf-8", errors="replace")
        except OSError: continue
        if _is_test_path(rel): test_count += 1; test_imports.update(scanner(rel, text, {}))
        else: prod_imports.update(scanner(rel, text, prod_calls))
    return {"prod_imports": prod_imports, "test_only_imports": test_imports - prod_imports, "prod_calls": prod_calls, "test_files_excluded": test_count, "source_files_seen": len(files)}

def _bfs_nodes(starts: set[str], adj: dict[str, set[str]]) -> set[str]:
    seen, queue = set(), deque(starts)
    while queue:
        if (cur := queue.popleft()) not in seen: seen.add(cur); queue.extend(adj.get(cur, ()))
    return seen
def extract_candidate_subgraph(dag: dict[str, set[str]], direct_imports: set[str], target_pkg: str) -> set[str]:
    """Return packages lying strictly on directed paths from `direct_imports` to `target_pkg`."""
    fwd = _bfs_nodes(direct_imports, dag)
    if target_pkg not in fwd: return set()
    rev: dict[str, set[str]] = {}
    for src, dsts in dag.items():
        for dst in dsts: rev.setdefault(dst, set()).add(src)
    return fwd & _bfs_nodes({target_pkg}, rev)

def _scan_code_ops(code: types.CodeType, symbols: set[str], dynamic: set[str]) -> None:
    for ins in dis.get_instructions(code):
        if ins.opname in {"LOAD_GLOBAL", "LOAD_ATTR", "LOAD_METHOD"} and isinstance(ins.argval, str):
            symbols.add(ins.argval)
            if ins.argval in _DYNAMIC_PY_CALLS or ins.argval == "import_module": dynamic.add(ins.argval)
def extract_bytecode_calls(source_or_code: str | types.CodeType) -> tuple[set[str], set[str]]:
    """Statically inspect Python bytecode via `dis` (ZERO execution) for symbols & dynamic ops."""
    try: code = compile(ast.parse(source_or_code), "<static>", "exec") if isinstance(source_or_code, str) else source_or_code
    except SyntaxError: return set(), set()
    symbols, dynamic, stack = set(), set(), [code]
    while stack:
        cur = stack.pop(); _scan_code_ops(cur, symbols, dynamic)
        stack.extend(c for c in cur.co_consts if isinstance(c, types.CodeType))
    return symbols, dynamic

def _detect_py_dynamic_call(call: ast.Call) -> str | None:
    root_name, attrs = _dotted_chain(call.func)
    if not root_name: return None
    full = ".".join([root_name, *attrs])
    if (not attrs and root_name in _DYNAMIC_PY_CALLS) or full in {"importlib.import_module", "builtins.eval", "builtins.exec", "builtins.getattr"}: return full
    return full if (attrs and attrs[-1] == "import_module") else None
def _record_py_call(sub: ast.Call, pkg_key: str, owners: list[str], aliases: dict[str, tuple[str, str]], summary: PkgCallSummary) -> None:
    if dyn := _detect_py_dynamic_call(sub): summary.dynamic_hits.append({"package": summary.package, "symbol": owners[0], "kind": dyn, "line": getattr(sub, "lineno", 0)})
    root_name, attrs = _dotted_chain(sub.func)
    if not root_name: return
    refs: set[str] = set()
    if root_name in aliases and (parts := [p for p in (aliases[root_name][1], *attrs) if p]):
        refs = {f"{aliases[root_name][0]}.{'.'.join(parts)}", f"{aliases[root_name][0]}.{parts[-1]}"}
    elif root_name == "self" and attrs: refs = {f"{pkg_key}.{attrs[0]}"}
    elif not attrs and root_name not in _DYNAMIC_PY_CALLS: refs = {f"{pkg_key}.{root_name}"}
    for sym in owners: summary.exports[sym].update(refs)
def _summarize_py_fn(fn_node: ast.AST, pkg_key: str, owners: list[str], aliases: dict[str, tuple[str, str]], summary: PkgCallSummary) -> None:
    for sym in owners: summary.exports.setdefault(sym, set())
    for sub in (n for n in ast.walk(fn_node) if isinstance(n, ast.Call)): _record_py_call(sub, pkg_key, owners, aliases, summary)
def _record_py_reexport(node: ast.ImportFrom, pkg_key: str, summary: PkgCallSummary) -> None:
    tpkg = pkg_key if node.level > 0 else (_import_to_pkg_key(node.module) if node.module else "")
    if not tpkg: return
    for al in (a for a in node.names if a.name != "*"):
        if tpkg != pkg_key or al.asname:
            summary.exports.setdefault(al.asname or al.name, set()).add(f"{tpkg}.{al.name}")
def _summarize_py_stmt(node: ast.AST, pkg_key: str, aliases: dict[str, tuple[str, str]], summary: PkgCallSummary) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)): _summarize_py_fn(node, pkg_key, [node.name], aliases, summary)
    elif isinstance(node, ast.ClassDef):
        for m in (x for x in node.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))):
            _summarize_py_fn(m, pkg_key, [f"{node.name}.{m.name}", m.name], aliases, summary)
    elif isinstance(node, ast.ImportFrom): _record_py_reexport(node, pkg_key, summary)
    elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
        for tgt in (t for t in node.targets if isinstance(t, ast.Name)): summary.exports.setdefault(tgt.id, set()).add(f"{pkg_key}.{node.value.id}")
    else: _summarize_py_fn(node, pkg_key, ["<module>"], aliases, summary)
def _summarize_py_source(text: str, pkg_key: str, summary: PkgCallSummary) -> None:
    try: tree = ast.parse(text)
    except SyntaxError: return
    aliases, _ = _collect_py_import_aliases(tree, own_pkg=pkg_key)
    for node in tree.body: _summarize_py_stmt(node, pkg_key, aliases, summary)
def _summarize_js_source(text: str, pkg_key: str, summary: PkgCallSummary) -> None:
    if _JS_DYN_RE.search(text): summary.dynamic_hits.append({"package": summary.package, "symbol": "<module>", "kind": "js-dynamic", "line": 0})
    calls: dict[tuple[str, str], list[str]] = {}; _scan_js_file("<pkg>", text, calls)
    for fn_name in [m.group(1) for m in _JS_FN_RE.finditer(text)] or ["<module>"]: summary.exports.setdefault(fn_name, set()).update(f"{p}.{s}" for p, s in calls)

def _discover_site_packages(root: Path, extra: list[Path | str] | None) -> list[Path]:
    found = [Path(p) for p in (extra or ()) if Path(p).is_dir()]
    cands = [*list((root / ".venv").glob("lib/python*/site-packages")), *list((root / "venv").glob("lib/python*/site-packages")), root / ".venv" / "Lib" / "site-packages", root / "site-packages", root / "node_modules"]
    return found + [c for c in cands if c.is_dir() and c not in found]
def _read_zip_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, max_bytes: int) -> bytes:
    with zf.open(info, "r") as fh: return fh.read(max_bytes)
def _read_wheel_files(whl: Path, predicate: Callable[[str], bool], max_bytes: int) -> list[tuple[str, bytes]]:
    if not whl.is_file(): return []
    try:
        with zipfile.ZipFile(whl, "r") as zf:
            return [(i.filename, _read_zip_member(zf, i, max_bytes)) for i in zf.infolist()[:_MAX_ZIP_MEMBERS] if i.filename and not i.filename.startswith("/") and ".." not in Path(i.filename).parts and predicate(i.filename)]
    except (OSError, zipfile.BadZipFile): return []
def _read_node_pkg(pkg_key: str, base_dir: Path) -> tuple[list[tuple[str, bytes]], str]:
    target = base_dir / pkg_key
    files = sorted(p for p in target.rglob("*") if p.is_file() and p.suffix in _JS_EXTS)[:64] if target.is_dir() else []
    return ([(p.relative_to(target).as_posix(), p.read_bytes()[:_MAX_SOURCE_BYTES]) for p in files], "node_modules") if files else ([], "missing")
def _read_site_pkg(pkg_key: str, base_dir: Path) -> tuple[list[tuple[str, bytes]], str]:
    aliases = {pkg_key, pkg_key.replace("-", "_")} | _PY_DIST_TO_IMPORT.get(pkg_key, set())
    for entry in sorted(base_dir.iterdir()):
        stem = entry.stem.lower() if entry.is_file() else entry.name.lower()
        if stem not in aliases and _norm_pkg(stem) != pkg_key: continue
        if entry.is_file() and entry.suffix == ".py": return [(entry.name, entry.read_bytes()[:_MAX_SOURCE_BYTES])], "site-packages"
        if entry.is_dir(): return [(p.relative_to(base_dir).as_posix(), p.read_bytes()[:_MAX_SOURCE_BYTES]) for p in sorted(entry.rglob("*.py"))[:128]], "site-packages"
    return [], "missing"
def _find_pkg_source_files(pkg_key: str, search_dirs: list[Path], wheels: list[Path]) -> tuple[list[tuple[str, bytes]], str]:
    for sdir in search_dirs:
        if (found := (_read_node_pkg(pkg_key, sdir) if sdir.name == "node_modules" else _read_site_pkg(pkg_key, sdir)))[0]: return found
    for whl in wheels:
        if _norm_pkg(whl.name.split("-", 1)[0]) == pkg_key and (files := _read_wheel_files(whl, lambda n: n.endswith(".py"), _MAX_SOURCE_BYTES)): return files, "wheel"
    return [], "missing"
def _read_disk_cache(cache_dir: Path | str | None, purl: str, sha: str) -> tuple[Path | None, PkgCallSummary | None]:
    if not cache_dir: return None, None
    disk_file = Path(cache_dir) / f"{hashlib.sha256(f'{purl}|{sha}'.encode('utf-8')).hexdigest()}.json"
    try: return (disk_file, PkgCallSummary.from_cache_dict(json.loads(disk_file.read_text(encoding="utf-8")))) if disk_file.is_file() else (disk_file, None)
    except (OSError, ValueError): return disk_file, None
def _load_or_build_summary(pkg_key: str, meta: dict[str, Any], search_dirs: list[Path], wheels: list[Path], cache_ctx: dict[str, Any]) -> PkgCallSummary:
    files, kind = _find_pkg_source_files(pkg_key, search_dirs, wheels)
    purl = str(meta.get("purl", "") or f"pkg:pypi/{pkg_key}")
    sha = hashlib.sha256(b"".join(r.encode("utf-8") + b for r, b in files)).hexdigest() if files else str(meta.get("sha256", "") or "missing")
    ckey = (purl, sha)
    if ckey in _SUMMARY_MEM_CACHE: cache_ctx["hits"] += 1; return _SUMMARY_MEM_CACHE[ckey]
    disk_file, loaded = _read_disk_cache(cache_ctx.get("dir"), purl, sha)
    if loaded is not None: _SUMMARY_MEM_CACHE[ckey] = loaded; cache_ctx["hits"] += 1; return loaded
    cache_ctx["misses"] += 1
    summary = PkgCallSummary(purl, sha, str(meta.get("name", pkg_key)), source_kind=kind)
    for rel, raw in files: (_summarize_py_source if rel.endswith(".py") else _summarize_js_source)(raw.decode("utf-8", errors="replace"), pkg_key, summary)
    _SUMMARY_MEM_CACHE[ckey] = summary
    if disk_file is not None: disk_file.parent.mkdir(parents=True, exist_ok=True); disk_file.write_text(json.dumps(summary.to_cache_dict()), encoding="utf-8")
    return summary

def _build_rev_call_graph(summaries: dict[str, PkgCallSummary]) -> dict[tuple[str, str], set[tuple[str, str]]]:
    rev: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for pkg_key, summ in summaries.items():
        for caller_sym, callees in summ.exports.items():
            for ref in (r for r in callees if "." in r):
                cp, cs = ref.split(".", 1)
                rev.setdefault((cp, cs), set()).add((pkg_key, caller_sym))
                rev.setdefault((cp, cs.rsplit(".", 1)[-1]), set()).add((pkg_key, caller_sym))
    return rev
def _strip_target_prefix(sym: str, target_pkg: str) -> str:
    return sym.split(".", 1)[1] if ("." in sym and _norm_pkg(sym.split(".", 1)[0]) == target_pkg) else sym
def _backward_bfs_chains(target_pkg: str, vuln_syms: list[str], summaries: dict[str, PkgCallSummary], prod_calls: dict[tuple[str, str], list[str]], display_names: dict[str, str]) -> list[list[str]]:
    rev_graph, disp = _build_rev_call_graph(summaries), display_names.get(target_pkg, target_pkg)
    queue: deque[tuple[str, str, list[str]]] = deque((target_pkg, c := _strip_target_prefix(s, target_pkg), [f"{disp}.{c}"]) for s in vuln_syms)
    found, visited = [], set()
    while queue and len(found) < 20:
        cur_pkg, cur_sym, chain = queue.popleft()
        if (cur_pkg, cur_sym) in visited or len(chain) > 12: continue
        visited.add((cur_pkg, cur_sym))
        found.extend([site, *reversed(chain)] for site in prod_calls.get((cur_pkg, cur_sym), ()))
        for prev_pkg, prev_sym in sorted(rev_graph.get((cur_pkg, cur_sym), ())):
            if (prev_pkg, prev_sym) not in visited: queue.append((prev_pkg, prev_sym, [*chain, f"{display_names.get(prev_pkg, prev_pkg)}.{prev_sym}"]))
    return found

def _read_cstr(blob: bytes, offset: int) -> str:
    if not (0 <= offset < len(blob)): return ""
    end = blob.find(b"\x00", offset, min(len(blob), offset + 512))
    return (blob[offset:] if end == -1 else blob[offset:end]).decode("utf-8", errors="replace")
def _iter_elf_dyn(dyn_bytes: bytes, endian: str, is_64: bool) -> list[tuple[int, int]]:
    fmt, step = (f"{endian}qQ", 16) if is_64 else (f"{endian}iI", 8)
    pairs = []
    for off in range(0, min(len(dyn_bytes) - step + 1, _MAX_DYN_ENTRIES * step), step):
        tag, val = struct.unpack_from(fmt, dyn_bytes, off)
        if tag == 0: break
        pairs.append((tag, val))
    return pairs
def _extract_elf_dyn_entries(dyn_bytes: bytes, dynstr: bytes, endian: str, is_64: bool) -> tuple[str | None, list[str]]:
    soname, needed = None, []
    for tag, val in _iter_elf_dyn(dyn_bytes, endian, is_64):
        if tag == 1 and (name := _read_cstr(dynstr, val)): needed.append(name)
        elif tag == 14: soname = _read_cstr(dynstr, val) or soname
    return soname, needed
def _elf_dyn_from_sections(data: bytes, endian: str, is_64: bool, hdr: tuple[int, ...]) -> tuple[bytes, bytes]:
    shoff, shentsize, shnum = hdr[5], hdr[10], min(hdr[11], _MAX_ELF_SECTIONS)
    fmt, min_sz = (f"{endian}IIQQQQIIQQ", 64) if is_64 else (f"{endian}IIIIIIIIII", 40)
    if not (shoff and shentsize >= min_sz and shnum): return b"", b""
    secs = [struct.unpack_from(fmt, data, shoff + i * shentsize) for i in range(shnum) if shoff + i * shentsize + min_sz <= len(data)]
    for sec in secs:
        if sec[1] == 6 and 0 <= sec[6] < len(secs):
            st = secs[sec[6]]
            if sec[4] + sec[5] <= len(data) and st[4] + st[5] <= len(data): return data[sec[4]:sec[4] + sec[5]], data[st[4]:st[4] + st[5]]
    return b"", b""
def _unpack_phdrs(data: bytes, endian: str, is_64: bool, hdr: tuple[int, ...]) -> list[tuple[int, int, int, int]]:
    phoff, phentsize, phnum = hdr[4], hdr[8], min(hdr[9], _MAX_ELF_PHDRS)
    fmt, min_sz = (f"{endian}IIQQQQQQ", 56) if is_64 else (f"{endian}IIIIIIII", 32)
    if not (phoff and phentsize >= min_sz and phnum): return []
    raw = [struct.unpack_from(fmt, data, phoff + i * phentsize) for i in range(phnum) if phoff + i * phentsize + min_sz <= len(data)]
    return [(p[0], p[2], p[3], p[5]) if is_64 else (p[0], p[1], p[2], p[4]) for p in raw]
def _elf_dyn_from_phdrs(data: bytes, endian: str, is_64: bool, hdr: tuple[int, ...]) -> tuple[bytes, bytes]:
    rows = _unpack_phdrs(data, endian, is_64, hdr)
    dyn_bytes = next((data[po:po + pf] for pt, po, _, pf in rows if pt == 2 and po + pf <= len(data)), b"")
    if not dyn_bytes: return b"", b""
    tags = dict(_iter_elf_dyn(dyn_bytes, endian, is_64))
    if (str_va := tags.get(5, -1)) < 0: return dyn_bytes, b""
    str_off = next((po + (str_va - pv) for pt, po, pv, pf in rows if pt == 1 and pv <= str_va < pv + pf), str_va)
    return (dyn_bytes, data[str_off:min(len(data), str_off + tags.get(10, 65536))]) if 0 <= str_off <= len(data) else (dyn_bytes, b"")
def _parse_macho_cmds(data: bytes, endian: str, pos: int, ncmds: int) -> tuple[str | None, list[str]]:
    by_cmd: dict[int, list[str]] = {0x0D: [], 0x0C: [], 0x18: [], 0x80000018: []}
    for _ in range(ncmds):
        if pos + 8 > len(data): break
        cmd, size = struct.unpack_from(f"{endian}II", data, pos)
        if size < 8 or pos + size > len(data): break
        if cmd in by_cmd and size >= 12: by_cmd[cmd].append(_read_cstr(data[pos:pos + size], struct.unpack_from(f"{endian}I", data, pos + 8)[0]))
        pos += size
    sonames = list(filter(None, by_cmd[0x0D]))
    needed = list(filter(None, by_cmd[0x0C] + by_cmd[0x18] + by_cmd[0x80000018]))
    return (sonames[-1] if sonames else None), needed
def _parse_macho_info(data: bytes) -> dict[str, Any]:
    magic = data[:4]
    if magic in (b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca") and len(data) >= 8:
        nfat = struct.unpack_from(">I" if magic == b"\xca\xfe\xba\xbe" else "<I", data, 4)[0]
        return {"valid": True, "format": "macho-fat", "endian": "big", "bits": 64, "soname": None, "needed": []} if 1 <= nfat <= 16 else dict(_INVALID_BIN)
    spec = {b"\xcf\xfa\xed\xfe": ("macho64", "<", 64, 32), b"\xfe\xed\xfa\xcf": ("macho64", ">", 64, 32), b"\xce\xfa\xed\xfe": ("macho32", "<", 32, 28), b"\xfe\xed\xfa\xce": ("macho32", ">", 32, 28)}.get(magic)
    if not spec or len(data) < spec[3]: return dict(_INVALID_BIN)
    soname, needed = _parse_macho_cmds(data, spec[1], spec[3], min(struct.unpack_from(f"{spec[1]}I", data, 16)[0], 512))
    return {"valid": True, "format": spec[0], "endian": "little" if spec[1] == "<" else "big", "bits": spec[2], "soname": soname, "needed": needed}
def _parse_elf_header(data: bytes) -> tuple[bool, str, tuple[int, ...]] | None:
    if len(data) < 52 or data[4] not in (1, 2) or data[5] not in (1, 2): return None
    is_64, endian = data[4] == 2, "<" if data[5] == 1 else ">"
    return (is_64, endian, struct.unpack_from(f"{endian}HHIQQQIHHHHHH" if is_64 else f"{endian}HHIIIIIHHHHHH", data, 16)) if (not is_64 or len(data) >= 64) else None

def parse_elf_dynamic_info(data: bytes) -> dict[str, Any]:
    """Parse ELF32/ELF64 (LE/BE) `DT_SONAME`/`DT_NEEDED` or recognize Mach-O `.dylib` headers."""
    if not isinstance(data, (bytes, bytearray)) or not (4 <= len(data) <= _MAX_BINARY_BYTES): return dict(_INVALID_BIN)
    if data[:4] != b"\x7fELF": return _parse_macho_info(bytes(data))
    if not (parsed_hdr := _parse_elf_header(bytes(data))): return dict(_INVALID_BIN)
    is_64, endian, hdr = parsed_hdr
    dyn_bytes, dynstr = _elf_dyn_from_sections(data, endian, is_64, hdr)
    if not dyn_bytes: dyn_bytes, dynstr = _elf_dyn_from_phdrs(data, endian, is_64, hdr)
    soname, needed = _extract_elf_dyn_entries(dyn_bytes, dynstr, endian, is_64) if dyn_bytes else (None, [])
    return {"valid": True, "format": "elf64" if is_64 else "elf32", "endian": "little" if endian == "<" else "big", "bits": 64 if is_64 else 32, "soname": soname, "needed": needed}

def _is_native_shared_lib(name: str) -> bool:
    low = Path(name).name.lower(); return low.endswith((".dylib", ".so")) or ".so." in low
def _wrapper_from_rel(rel: str, fallback: str) -> str:
    parts = Path(rel).parts
    prefix = parts[0].rsplit(".", 1)[0] if (parts and parts[0].endswith((".libs", ".dylibs"))) else ""
    return _norm_pkg(prefix or fallback)
def _match_native_cve(candidates: list[str], cve_map: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]] | None:
    for raw in candidates:
        base = Path(raw).name.lower()
        for lib_key, info in cve_map.items():
            if base == lib_key or base.startswith((f"{lib_key}.", f"{lib_key}-", f"{lib_key}_")): return lib_key, info
    return None
def _audit_native_blob(wrapper: str, rel: str, blob: bytes, cve_map: dict[str, dict[str, Any]], prod_imports: set[str] | None) -> dict[str, Any] | None:
    parsed = parse_elf_dynamic_info(blob)
    if not parsed["valid"]: return None
    matched = _match_native_cve([rel, *([parsed["soname"]] if parsed["soname"] else []), *parsed["needed"]], cve_map)
    if not matched: return None
    lib_key, info = matched
    imported = None if prod_imports is None else (wrapper in prod_imports)
    return {"wrapper_package": wrapper, "binary_path": rel, "library": lib_key, "cve": info.get("cve", ""), "severity": info.get("severity", "high"), "summary": info.get("summary", ""), "format": parsed["format"], "soname": parsed["soname"], "needed": parsed["needed"], "wrapper_imported": imported, "tier": TIER_4_NATIVE if imported is not False else TIER_1_LOCKFILE}
def _collect_site_native_blobs(sdirs: list[Path]) -> list[tuple[str, str, bytes]]:
    blobs = []
    for sdir in sdirs:
        for path in (p for p in sorted(sdir.rglob("*"))[:_MAX_ZIP_MEMBERS] if p.is_file() and _is_native_shared_lib(p.name)):
            rel = path.relative_to(sdir).as_posix()
            blobs.append((_wrapper_from_rel(rel, Path(rel).parts[0]), rel, path.read_bytes()[:_MAX_BINARY_BYTES]))
    return blobs
def _resolve_native_scope(root: Path | str | None, imported_packages: set[str] | None, site_packages: list[Path | str] | None) -> tuple[set[str] | None, list[Path]]:
    prod = {_norm_pkg(p) for p in imported_packages} if imported_packages is not None else None
    if root is None: return prod, [Path(p) for p in (site_packages or ()) if Path(p).is_dir()]
    rpath = Path(root).resolve()
    if prod is None: fc = collect_first_party_calls(rpath); prod = fc["prod_imports"] if fc["source_files_seen"] > 0 else None
    return prod, _discover_site_packages(rpath, site_packages)

def audit_wheel_native_binaries(
    root: Path | str | None = None, *, wheel_paths: list[Path | str] | None = None,
    site_packages: list[Path | str] | None = None, imported_packages: set[str] | None = None,
    native_cve_map: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Audit `.libs/*.so*`/`.dylib` in `.venv` site-packages and `.whl` ZIPs for native CVEs."""
    cve_map = {**CURATED_NATIVE_VULNS, **(native_cve_map or {})}
    prod_imports, sdirs = _resolve_native_scope(root, imported_packages, site_packages)
    wblobs = [(_wrapper_from_rel(r, Path(w).name.split("-", 1)[0]), r, raw) for w in (wheel_paths or ()) for r, raw in _read_wheel_files(Path(w), _is_native_shared_lib, _MAX_BINARY_BYTES)]
    blobs = wblobs + _collect_site_native_blobs(sdirs)
    return {"scanned_binaries": len(blobs), "findings": [hit for w, r, b in blobs if (hit := _audit_native_blob(w, r, b, cve_map, prod_imports))]}

def _classify_vuln_tier(paths: list[list[str]], dynamic_blockers: list[dict[str, Any]], native_hits: list[dict[str, Any]], direct: bool, has_syms: bool) -> tuple[str, bool]:
    if native_hits: return TIER_4_NATIVE, True
    if paths: return TIER_3_TRANSITIVE, True
    if dynamic_blockers: return TIER_3_DYNAMIC, False
    return (TIER_2_DIRECT, not has_syms) if direct else (TIER_1_LOCKFILE, False)
def _collect_vuln_signals(target_pkg: str, candidates: set[str], summaries: dict[str, PkgCallSummary], native_findings: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    dyn = [h for c in sorted(candidates) for h in summaries[c].dynamic_hits]
    uninsp = [c for c in sorted(candidates) if c != target_pkg and summaries[c].source_kind == "missing"]
    return dyn, uninsp, [h for h in native_findings if h["tier"] == TIER_4_NATIVE and h["wrapper_package"] in (candidates | {target_pkg})]
_SUPPORTED_TRANSITIVE_ECOSYSTEMS = frozenset({"PyPI", "npm"})


def _is_ecosystem_supported(vuln: dict[str, Any], meta: dict[str, Any]) -> bool:
    eco = str(vuln.get("ecosystem") or meta.get("ecosystem") or "").strip()
    if not eco:
        purl = str(vuln.get("purl") or meta.get("purl") or "").strip().lower()
        if purl.startswith("pkg:"):
            eco_tok = purl[4:].split("/", 1)[0]
            return eco_tok in ("pypi", "npm")
        return True
    return eco in _SUPPORTED_TRANSITIVE_ECOSYSTEMS


def _target_source_uninspected(target_pkg: str, candidates: set[str], summaries: dict[str, PkgCallSummary]) -> bool:
    if target_pkg not in summaries or summaries[target_pkg].source_kind != "missing":
        return False
    prefix = f"{target_pkg}."
    return any(
        ref.startswith(prefix)
        for pkg, summ in summaries.items()
        if pkg != target_pkg
        for callees in summ.exports.values()
        for ref in callees
    )


def _dag_incomplete(target_pkg: str, candidates: set[str], prod_imports: set[str], dag: dict[str, set[str]]) -> bool:
    return (not candidates) and (target_pkg not in prod_imports) and bool(prod_imports) and (not any(dag.values()))


def _evaluate_vuln_target(vuln: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    raw_name = str(vuln.get("package", vuln.get("name", "")))
    target_pkg, vuln_syms = _norm_pkg(raw_name), [str(s) for s in vuln.get("symbols", vuln.get("vulnerable_symbols", ())) if s]
    prod_imports: set[str] = ctx["first_party"]["prod_imports"]
    candidates = extract_candidate_subgraph(ctx["dag"], prod_imports, target_pkg)
    summaries = {c: _load_or_build_summary(c, ctx["meta"].get(c, {}), ctx["sdirs"], ctx["wheels"], ctx["cache"]) for c in sorted(candidates)}
    disp = {**{c: str(ctx["meta"].get(c, {}).get("name", c)) for c in candidates}, target_pkg: raw_name or target_pkg}
    paths = _backward_bfs_chains(target_pkg, vuln_syms, summaries, ctx["first_party"]["prod_calls"], disp) if (candidates and vuln_syms) else []
    dyn, uninsp, nhits = _collect_vuln_signals(target_pkg, candidates, summaries, ctx["native"]["findings"])
    tier, reachable = _classify_vuln_tier(paths, dyn, nhits, target_pkg in prod_imports, bool(vuln_syms))
    import reachability_verdicts
    tmeta = ctx["meta"].get(target_pkg, {})
    entry = {
        "package": raw_name or target_pkg, "purl": str(vuln.get("purl", tmeta.get("purl", f"pkg:pypi/{target_pkg}"))),
        "id": str(vuln.get("id", "")), "tier": tier, "reachable": reachable, "has_symbols": bool(vuln_syms),
        "source_files_seen": int(ctx["first_party"].get("source_files_seen", 0)),
        "ecosystem_supported": _is_ecosystem_supported(vuln, tmeta),
        "dag_incomplete": _dag_incomplete(target_pkg, candidates, prod_imports, ctx["dag"]),
        "target_uninspected": _target_source_uninspected(target_pkg, candidates, summaries),
        "paths": paths[:10], "hop_chains": [" -> ".join(p) for p in paths[:10]],
        "candidate_packages": sorted(candidates), "dynamic_blockers": dyn[:10], "dynamic_blocker_count": len(dyn),
        "native_hits": nhits[:10], "uninspected_packages": uninsp, "test_roots_excluded": True,
    }
    vi = reachability_verdicts.classify_verdict(entry)
    entry.update({"verdict": vi["verdict"], "verdict_reason": vi["reason"], "auto_vex_not_affected": vi["auto_vex_not_affected"]})
    return entry

def analyze_transitive_reachability(
    root: Path | str, vulnerabilities: list[dict[str, Any]], *,
    site_packages: list[Path | str] | None = None, wheel_paths: list[Path | str] | None = None,
    cache_dir: Path | str | None = None, native_cve_map: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run Tier A lazy call-summary stitching + Tier B native binary auditing on `root`."""
    root_path = Path(root).resolve()
    dag, meta = build_dependency_dag(root_path)
    first_party = collect_first_party_calls(root_path)
    sdirs, wheels = _discover_site_packages(root_path, site_packages), [Path(w) for w in (wheel_paths or ())]
    native = audit_wheel_native_binaries(root_path, wheel_paths=wheels, site_packages=sdirs, imported_packages=first_party["prod_imports"], native_cve_map=native_cve_map)
    cache_ctx: dict[str, Any] = {"hits": 0, "misses": 0, "dir": cache_dir}
    ctx = {"dag": dag, "meta": meta, "first_party": first_party, "sdirs": sdirs, "wheels": wheels, "native": native, "cache": cache_ctx}
    return {"results": [_evaluate_vuln_target(v, ctx) for v in vulnerabilities], "dag_edges": {k: sorted(v) for k, v in sorted(dag.items())}, "prod_direct_imports": sorted(first_party["prod_imports"]), "test_only_imports": sorted(first_party["test_only_imports"]), "test_files_excluded": first_party["test_files_excluded"], "native_audit": native, "cache_stats": {"hits": cache_ctx["hits"], "misses": cache_ctx["misses"]}}

def _iter_json_stream(raw: str) -> list[dict[str, Any]]:
    dec, objs, idx, n = json.JSONDecoder(), [], 0, len(raw)
    while (idx := len(raw) - len(raw[idx:].lstrip())) < n:
        try: obj, idx = dec.raw_decode(raw, idx)
        except ValueError: break
        if isinstance(obj, dict): objs.append(obj)
    return objs
def _govuln_record(finding: dict[str, Any], osv_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    oid, trace = str(finding["osv"]), [t for t in finding.get("trace", ()) if isinstance(t, dict)]
    has_fn = any(t.get("function") for t in trace)
    tier = TIER_3_TRANSITIVE if has_fn else (TIER_2_DIRECT if any(t.get("package") for t in trace) else TIER_1_LOCKFILE)
    chain = [f"{t.get('package', t.get('module', ''))}.{t['function']}" if t.get("function") else str(t.get("package", t.get("module", ""))) for t in trace]
    meta = osv_map.get(oid, {})
    return {"id": oid, "aliases": list(meta.get("aliases", ())), "summary": str(meta.get("summary", "")), "fixed_version": str(finding.get("fixed_version", "")), "tier": tier, "reachable": has_fn, "call_stack": list(reversed(chain))}

def parse_govulncheck_ndjson(raw_output: str) -> list[dict[str, Any]]:
    """Parse `govulncheck -json` NDJSON streams into normalized reachability records."""
    osv_map, best, rank = {}, {}, {TIER_1_LOCKFILE: 1, TIER_2_DIRECT: 2, TIER_3_TRANSITIVE: 3}
    for obj in _iter_json_stream(raw_output):
        if isinstance(obj.get("osv"), dict) and obj["osv"].get("id"): osv_map[str(obj["osv"]["id"])] = obj["osv"]
        if isinstance(obj.get("finding"), dict) and obj["finding"].get("osv"):
            rec = _govuln_record(obj["finding"], osv_map)
            if rec["id"] not in best or rank[rec["tier"]] >= rank[best[rec["id"]]["tier"]]: best[rec["id"]] = rec
    return list(best.values())
def parse_cargo_audit_json(raw_output: str) -> list[dict[str, Any]]:
    """Parse `cargo audit --json`, preserving RustSec `RUSTSEC-*` advisories without CVE IDs."""
    try: data = json.loads(raw_output)
    except ValueError: return []
    findings = []
    for item in (x for x in data.get("vulnerabilities", {}).get("list", ()) if isinstance(x, dict)):
        adv, pkg = item.get("advisory", {}), item.get("package", {})
        aliases = [str(a) for a in adv.get("aliases", ())]
        cves = [a for a in aliases if a.upper().startswith("CVE-")]
        findings.append({"id": str(adv.get("id", "")), "aliases": aliases, "cves": cves, "has_cve": bool(cves), "package": str(pkg.get("name", adv.get("package", ""))), "version": str(pkg.get("version", "")), "title": str(adv.get("title", "")), "patched": list(item.get("versions", {}).get("patched", ())), "tier": TIER_1_LOCKFILE})
    return findings
def parse_osv_scanner_json(raw_output: str) -> list[dict[str, Any]]:
    """Parse `osv-scanner --format=json` results into normalized vulnerability records."""
    try: data = json.loads(raw_output)
    except ValueError: return []
    return [{"id": str(v.get("id", "")), "aliases": list(v.get("aliases", ())), "package": str(p.get("package", {}).get("name", "")), "version": str(p.get("package", {}).get("version", "")), "ecosystem": str(p.get("package", {}).get("ecosystem", "")), "tier": TIER_1_LOCKFILE} for res in data.get("results", ()) for p in res.get("packages", ()) for v in p.get("vulnerabilities", ())]

def _run_tool_bridge(tool: str, cmd: list[str], root: Path, timeout: int, parser: Callable[[str], list[dict[str, Any]]]) -> dict[str, Any]:
    if not (binary := shutil.which(tool)): return {"tool": tool, "available": False, "findings": []}
    try: proc = subprocess.run([binary, *cmd], cwd=str(root), shell=False, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc: return {"tool": tool, "available": True, "error": str(exc), "findings": []}
    return {"tool": tool, "available": True, "returncode": proc.returncode, "findings": parser(proc.stdout or "")}
def run_govulncheck_bridge(root: Path | str, *, timeout: int = 30) -> dict[str, Any]:
    """Run optional `govulncheck -json ./...` bridge when available on PATH."""
    return _run_tool_bridge("govulncheck", ["-json", "./..."], Path(root), timeout, parse_govulncheck_ndjson)
def run_cargo_audit_bridge(root: Path | str, *, timeout: int = 30) -> dict[str, Any]:
    """Run optional `cargo-audit audit --json` bridge when available on PATH."""
    return _run_tool_bridge("cargo-audit", ["audit", "--json"], Path(root), timeout, parse_cargo_audit_json)
def run_osv_scanner_bridge(root: Path | str, *, timeout: int = 30, offline: bool = False) -> dict[str, Any]:
    """Run optional `osv-scanner --format=json` bridge (with optional offline mode)."""
    return _run_tool_bridge("osv-scanner", ["--format=json", *(["--offline"] if offline else []), str(Path(root))], Path(root), timeout, parse_osv_scanner_json)
