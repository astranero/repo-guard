#!/usr/bin/env python3
"""
contract_perf — Fast C-accelerated YAML, batch Git I/O, and lossless contract closure hashing.

Accelerates Backstage catalog contract diffing, `$ref`/`.proto` transitive closure hashing,
static service-boundary scanning, and diff-aware test-tampering checks without adding
dependencies or relaxing any strict-mode, security, or accuracy invariants.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import os
import re
import subprocess
import threading
from collections import OrderedDict, deque
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Callable

from contract_cache import (
    BoundaryScanCache,
    ContractPairRequest,
    ToolDiffCache,
    boundary_engine_fp,
    cached_diff_contract_pair,
    is_cache_enabled,
    scan_boundary_file_cached,
)

__all__ = [
    "BoundaryScanCache",
    "ContractPairRequest",
    "ToolDiffCache",
    "boundary_engine_fp",
    "cached_diff_contract_pair",
    "catalogs_unchanged_vs_base",
    "clear_caches",
    "collect_yaml_file_refs",
    "compute_contract_closure_details",
    "compute_contract_closure_hash",
    "fast_yaml_load",
    "fast_yaml_load_all",
    "git_cat_file_batch",
    "git_ls_tree_names",
    "git_preflight_parallel",
    "inspect_worktree_api_closure",
    "is_ai_template_path",
    "is_cache_enabled",
    "is_unc_or_drive_relative",
    "is_unsafe_relative_ref",
    "load_spec_cached",
    "materialize_git_paths",
    "resolve_adr_file",
    "resolve_git_root",
    "resolve_ref_anchor",
    "safe_resolve_under",
    "scan_boundary_file_cached",
    "validate_git_ref",
    "walk_json_pointer",
]

_SPEC_CACHE_MAX = 512
_SPEC_CACHE_LOCK = threading.Lock()
_SPEC_CACHE: OrderedDict[tuple[str, bytes], dict[str, Any]] = OrderedDict()
_CLOSURE_FILE_LIMIT = 200
_PROTO_SKIP_DIRS = frozenset({".git", "node_modules", ".venv", "__pycache__", "dist", "build"})
_BUF_CONFIG_NAMES = frozenset({"buf.yaml", "buf.yml", "buf.lock", "buf.work.yaml", "buf.work.yml"})
_PROTO_COMMENT_RE = re.compile(r"//[^\n]*|/\*[\s\S]*?\*/")
_PROTO_IMPORT_RE = re.compile(r'^\s*import\s+(?:public\s+|weak\s+)?["\']([^"\']+)["\']\s*;', re.M)
_CAT_FILE_SKIP_STATUS = frozenset({"missing", "ambiguous", "excluded"})


def fast_yaml_load(raw: str, yaml_mod: Any) -> Any:
    """Load one YAML document using C-accelerated `CSafeLoader` when available."""
    c_loader = getattr(yaml_mod, "CSafeLoader", None)
    if c_loader is not None:
        loader = c_loader(raw)
        try:
            return loader.get_single_data()
        finally:
            loader.dispose()
    return yaml_mod.safe_load(raw)


def fast_yaml_load_all(raw: str, yaml_mod: Any) -> list[Any]:
    """Load all YAML documents from a stream using `CSafeLoader` when available."""
    c_loader = getattr(yaml_mod, "CSafeLoader", None)
    if c_loader is not None:
        loader = c_loader(raw)
        try:
            docs: list[Any] = []
            while loader.check_data():
                docs.append(loader.get_data())
            return docs
        finally:
            loader.dispose()
    return list(yaml_mod.safe_load_all(raw))


def load_spec_cached(path: Path, kind: str, loader_fn: Callable[[str, Path], dict[str, Any]]) -> dict[str, Any]:
    """Cache parsed OpenAPI/AsyncAPI spec dicts keyed by `(kind, sha256(raw_bytes))`."""
    raw_bytes = path.read_bytes()
    key = (kind, hashlib.sha256(raw_bytes).digest())
    with _SPEC_CACHE_LOCK:
        if key in _SPEC_CACHE:
            _SPEC_CACHE.move_to_end(key)
            return _SPEC_CACHE[key]
    data = loader_fn(raw_bytes.decode("utf-8"), path)
    with _SPEC_CACHE_LOCK:
        _SPEC_CACHE[key] = data
        _SPEC_CACHE.move_to_end(key)
        while len(_SPEC_CACHE) > _SPEC_CACHE_MAX:
            _SPEC_CACHE.popitem(last=False)
    return data


def is_unc_or_drive_relative(raw: str) -> bool:
    """Return True for UNC, NUL-byte, backslash-root, or Windows drive-relative refs before `.resolve()`."""
    s = raw.strip()
    if not s or "\x00" in s or s.startswith(("\\", "//", "/\\")) or (os.name == "nt" and s.startswith("/")):
        return True
    win = PureWindowsPath(s)
    return bool(win.drive and (win.drive.startswith("\\\\") or not win.root))


def is_unsafe_relative_ref(raw: str, *, allow_parent: bool = False) -> bool:
    """Reject absolute, root-relative, UNC, drive, URI-scheme, NUL-byte, and optional `..` refs."""
    s = raw.strip()
    if not s or "\x00" in s or "://" in s or s.startswith(("/", "\\")) or os.path.isabs(s) or PureWindowsPath(s).drive:
        return True
    return (not allow_parent) and (".." in PurePosixPath(s.replace("\\", "/")).parts)


def safe_resolve_under(
    base_dir: Path, rel_ref: str, anchor: Path | None = None, *, allow_parent: bool = True,
) -> Path | None:
    """Resolve `base_dir / rel_ref` strictly under `anchor`, rejecting unsafe refs and `OSError`."""
    if is_unsafe_relative_ref(rel_ref, allow_parent=allow_parent):
        return None
    try:
        target_anchor = anchor if anchor is not None else resolve_ref_anchor(base_dir)
        cand = (base_dir / rel_ref).resolve()
    except OSError:
        return None
    return cand if cand.is_relative_to(target_anchor) else None


def resolve_ref_anchor(base_dir: Path) -> Path:
    """Return the enclosing repo/worktree/temp-extract root anchoring relative contract `$ref`s."""
    resolved = base_dir.resolve()
    for cur in (resolved, *resolved.parents)[:8]:
        if cur.name.startswith(("rg-cat-base-", "rg-cat-head-")) or (cur / ".git").exists():
            return cur
    return resolved.parent if resolved.name in ("contracts", "openapi", "asyncapi", "specs", "api") else resolved


def walk_json_pointer(doc: Any, pointer: str) -> Any:
    """Resolve an RFC 6901 JSON Pointer (`a/b/c`) inside `doc`, returning `{}` if absent."""
    cur = doc
    for raw in pointer.lstrip("/").split("/"):
        if not raw:
            continue
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        elif isinstance(cur, list) and key.isdigit() and int(key) < len(cur):
            cur = cur[int(key)]
        else:
            return {}
    return cur


def clear_caches() -> None:
    """Clear in-process parsed spec caches (used in tests)."""
    with _SPEC_CACHE_LOCK:
        _SPEC_CACHE.clear()


def _parse_cat_file_batch(specs: list[str], buf: bytes) -> dict[str, bytes]:
    pos, total, out = 0, len(buf), {}
    for spec in specs:
        nl = buf.find(b"\n", pos)
        if nl == -1:
            break
        parts = buf[pos:nl].decode("utf-8", errors="replace").split()
        pos = nl + 1
        if len(parts) >= 2 and parts[-1] in _CAT_FILE_SKIP_STATUS:
            continue
        if len(parts) < 3 or not parts[2].isdigit():
            break
        size = int(parts[2])
        raw = buf[pos : pos + size]
        pos = min(total, pos + size + 1)
        if parts[1] == "blob":
            out[spec] = raw
    return out


def git_cat_file_batch(git_root: Path, specs: list[str]) -> dict[str, bytes]:
    """Read multiple `<ref>:<path>` git blobs in ONE `git cat-file --batch` subprocess."""
    if not specs:
        return {}
    if any("\n" in s or "\r" in s or "\x00" in s for s in specs):
        raise ValueError("Invalid control character in git cat-file batch spec")
    stdin_bytes = ("\n".join(specs) + "\n").encode("utf-8", errors="surrogateescape")
    proc = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=git_root, input=stdin_bytes, capture_output=True, timeout=60, check=False,
    )
    return _parse_cat_file_batch(specs, proc.stdout) if proc.returncode == 0 else {}


def collect_yaml_file_refs(node: Any, out: list[str]) -> None:
    """Collect relative local file targets from JSON/YAML `$ref` strings."""
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            fpart = ref.partition("#")[0].strip()
            if fpart and not fpart.startswith(("http://", "https://")):
                out.append(fpart)
        for v in node.values():
            collect_yaml_file_refs(v, out)
    elif isinstance(node, list):
        for item in node:
            collect_yaml_file_refs(item, out)


def _extract_yaml_disk_refs(fp: Path, anchor: Path) -> tuple[list[Path], list[str]]:
    import contract_guard as _cg

    doc: dict[str, Any] | None = None
    try:
        doc = _cg.load_openapi_spec(fp)
    except (OSError, ValueError):
        doc = None
    if doc is None:
        return [], []
    raw_refs: list[str] = []
    collect_yaml_file_refs(doc, raw_refs)
    existing: list[Path] = []
    missing: list[str] = []
    for ref in raw_refs:
        cand = safe_resolve_under(fp.parent, ref, anchor, allow_parent=True)
        if cand is None:
            continue
        if cand.is_file():
            existing.append(cand)
        else:
            missing.append(cand.relative_to(anchor).as_posix())
    return existing, missing


def _resolve_proto_import_disk(fp: Path, imp: str, anchor: Path) -> tuple[Path | None, list[str]]:
    if is_unsafe_relative_ref(imp, allow_parent=True):
        return None, []
    cur = fp.parent.resolve()
    candidates: list[str] = []
    while cur.is_relative_to(anchor):
        cand = safe_resolve_under(cur, imp, anchor, allow_parent=True)
        if cand is not None:
            if cand.is_file():
                return cand, []
            candidates.append(cand.relative_to(anchor).as_posix())
        if cur == anchor or cur.parent == cur:
            break
        cur = cur.parent
    return None, candidates


def _extract_proto_disk_refs(fp: Path, anchor: Path) -> tuple[list[Path], list[str]]:
    txt: str | None = None
    try:
        txt = fp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        txt = None
    if txt is None:
        return [], []
    cleaned = _PROTO_COMMENT_RE.sub("", txt)
    existing: list[Path] = []
    missing: list[str] = []
    for imp in _PROTO_IMPORT_RE.findall(cleaned):
        hit, cands = _resolve_proto_import_disk(fp, imp, anchor)
        if hit is not None:
            existing.append(hit)
        else:
            missing.extend(cands)
    return existing, missing


def _extract_disk_refs(fp: Path, kind: str, anchor: Path) -> tuple[list[Path], list[str]]:
    suffix = fp.suffix.lower()
    if kind in ("openapi", "asyncapi") or suffix in (".yaml", ".yml", ".json"):
        return _extract_yaml_disk_refs(fp, anchor)
    if kind == "proto" or suffix == ".proto":
        return _extract_proto_disk_refs(fp, anchor)
    return [], []


def _is_proto_or_buf(entry: os.DirEntry[str], resolved: Path) -> bool:
    return entry.is_file(follow_symlinks=True) and (resolved.suffix.lower() == ".proto" or entry.name in _BUF_CONFIG_NAMES)


def _scan_proto_dir_once(cur: Path, anchor: Path, stack: list[Path], found: list[Path]) -> None:
    try:
        with os.scandir(cur) as it:
            entries = list(it)
    except OSError:
        return
    for entry in entries:
        if entry.name in _PROTO_SKIP_DIRS:
            continue
        resolved = Path(entry.path).resolve()
        if not resolved.is_relative_to(anchor):
            continue
        if entry.is_dir(follow_symlinks=True):
            stack.append(resolved)
        elif _is_proto_or_buf(entry, resolved):
            found.append(resolved)


def _seed_proto_dir_files(root_file: Path, anchor: Path) -> list[Path]:
    """Return all `.proto` and `buf` config files under `root_file.parent` (matching `buf breaking` dir scope)."""
    proto_dir = root_file.parent.resolve()
    if not proto_dir.is_dir() or not proto_dir.is_relative_to(anchor):
        return [root_file]
    found: list[Path] = [root_file]
    stack: list[Path] = [proto_dir]
    visited: set[Path] = set()
    while stack:
        cur = stack.pop()
        if cur in visited:
            continue
        visited.add(cur)
        _scan_proto_dir_once(cur, anchor, stack, found)
    return found


def compute_contract_closure_details(
    root_file: Path, kind: str, anchor: Path,
) -> tuple[str, list[Path], list[str], bool]:
    """Compute `(sha256, existing_files, missing_rels, truncated)` for a contract closure."""
    resolved_root = root_file.resolve()
    resolved_anchor = anchor.resolve()
    seeds = _seed_proto_dir_files(resolved_root, resolved_anchor) if kind == "proto" else [resolved_root]
    queue: deque[Path] = deque(seeds)
    seen: set[Path] = set()
    ordered: list[Path] = []
    missing_rels: set[str] = set()
    truncated = False
    while queue:
        if len(seen) >= _CLOSURE_FILE_LIMIT:
            truncated = True
            break
        cur = queue.popleft()
        if cur in seen or not cur.is_file():
            continue
        seen.add(cur)
        ordered.append(cur)
        deps, miss = _extract_disk_refs(cur, kind, resolved_anchor)
        missing_rels.update(miss)
        queue.extend(d for d in deps if d not in seen)
    h = hashlib.sha256()
    for fp in sorted(ordered):
        rel = fp.relative_to(resolved_anchor).as_posix() if fp.is_relative_to(resolved_anchor) else fp.name
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        try:
            h.update(fp.read_bytes())
        except OSError:
            h.update(b"<unreadable>")
        h.update(b"\x01")
    for rel in sorted(missing_rels):
        h.update(rel.encode("utf-8"))
        h.update(b"\x00<missing>\x01")
    return h.hexdigest(), ordered, sorted(missing_rels), truncated


def compute_contract_closure_hash(root_file: Path, kind: str, anchor: Path) -> tuple[str, list[Path]]:
    """Compute SHA-256 over `root_file` and all transitive local `$ref`/`.proto` imports."""
    digest, ordered, _, _ = compute_contract_closure_details(root_file, kind, anchor)
    return digest, ordered


def _check_ref_syntax(ref: str) -> None:
    if not ref or ref.startswith("-") or any(c.isspace() for c in ref):
        raise ValueError(f"Invalid git ref: {ref!r}")


def validate_git_ref(git_root: Path, ref: str) -> None:
    """Validate that `ref` is a safe, existing git commit reference."""
    _check_ref_syntax(ref)
    res = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        cwd=git_root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    if res.returncode != 0:
        raise ValueError(f"Unknown git ref {ref!r}")


def resolve_git_root(root: Path) -> Path:
    """Resolve the git top-level directory containing `root` (fast `.git/HEAD` walk with git fallback)."""
    resolved = root.resolve()
    has_git_env = bool(
        os.environ.get("GIT_DIR") or os.environ.get("GIT_WORK_TREE") or os.environ.get("GIT_CEILING_DIRECTORIES")
    )
    if not has_git_env and ".git" not in resolved.parts:
        for cur in (resolved, *resolved.parents):
            dot_git = cur / ".git"
            if dot_git.is_dir() and (dot_git / "HEAD").is_file():
                return cur
            if dot_git.is_file():
                break
    res = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=resolved, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise ValueError(f"Directory is not inside a git repository: {root}")
    return Path(res.stdout.strip()).resolve()


def _parse_nul_paths(proc: subprocess.CompletedProcess[bytes]) -> list[str]:
    if proc.returncode != 0:
        return []
    return [p for p in proc.stdout.decode("utf-8", errors="surrogateescape").split("\0") if p]


def _run_git_bytes(git_root: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=git_root, capture_output=True, timeout=60, check=False)


def git_preflight_parallel(
    git_root: Path, base: str | None, head: str | None,
) -> tuple[set[str], set[str]]:
    """Validate git refs and fetch `(base_tracked, changed_paths)` concurrently."""
    for ref in (base, head):
        if ref is not None:
            _check_ref_syntax(ref)
    tasks: dict[str, concurrent.futures.Future[Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        if base is not None:
            tasks["v_base"] = pool.submit(validate_git_ref, git_root, base)
            tasks["tracked"] = pool.submit(git_ls_tree_names, git_root, base)
            if head is None:
                tasks["diff"] = pool.submit(_run_git_bytes, git_root, ["diff", "--name-only", "-z", base, "--"])
                tasks["untracked"] = pool.submit(
                    _run_git_bytes, git_root, ["ls-files", "--others", "--exclude-standard", "-z"],
                )
        if head is not None:
            tasks["v_head"] = pool.submit(validate_git_ref, git_root, head)
        for key in ("v_base", "v_head"):
            if key in tasks:
                tasks[key].result()
        base_tracked = tasks["tracked"].result() if "tracked" in tasks else set()
        changed: set[str] = set()
        for key in ("diff", "untracked"):
            if key in tasks:
                changed.update(_parse_nul_paths(tasks[key].result()))
    return base_tracked, changed


def git_ls_tree_names(git_root: Path, ref: str) -> set[str]:
    """Return tracked POSIX path set at git `ref`."""
    proc = _run_git_bytes(git_root, ["ls-tree", "-r", "--name-only", "-z", ref])
    if proc.returncode != 0:
        raise ValueError(f"git ls-tree failed for {ref}: {proc.stderr.decode('utf-8', errors='replace').strip()[:300]}")
    return set(_parse_nul_paths(proc))


def materialize_git_paths(
    git_root: Path, ref: str, paths: list[str], dest: Path, cache: set[str], extract_fn: Callable[[bytes, Path], None],
) -> None:
    """Materialize repo-relative files or directories at git `ref` via list-form `git archive`."""
    todo = sorted({p for p in paths if p and p not in cache})
    for idx in range(0, len(todo), 150):
        batch = todo[idx : idx + 150]
        proc = _run_git_bytes(git_root, ["archive", "--format=tar", ref, "--", *batch])
        if proc.returncode != 0:
            raise ValueError(f"git archive failed for {ref}:{batch[0]}: {proc.stderr.decode('utf-8', errors='replace').strip()[:300]}")
        extract_fn(proc.stdout, dest)
        cache.update(batch)


_ADR_PLACEHOLDERS = frozenset({"todo", "tbd", "none", "n/a", "na", "wip", "pending", "fixme", "placeholder", "xxx"})
_ADR_ID_RE = re.compile(r"^(?:adr[-_ ]?)?0*(\d+)$", re.I)


def is_ai_template_path(raw: str | Path) -> bool:
    """Return True if `raw` resides inside an `.ai/templates/` directory."""
    parts = Path(raw).parts if isinstance(raw, Path) else PurePosixPath(str(raw).replace("\\", "/")).parts
    return any(parts[i] == ".ai" and parts[i + 1] == "templates" for i in range(len(parts) - 1))


def _match_adr_in_dir(adr_dir: Path, cleaned: str) -> bool:
    for name in (cleaned, f"{cleaned}.md"):
        cand = safe_resolve_under(adr_dir, name, allow_parent=False)
        if cand is not None and cand.is_file():
            return True
    m = _ADR_ID_RE.match(cleaned)
    if not m:
        return False
    pat = re.compile(rf"(?:^|[^0-9])0*{re.escape(m.group(1))}(?:[^0-9]|$)")
    return any(p.is_file() and pat.search(p.stem) for p in adr_dir.iterdir())


def resolve_adr_file(adr: str, scope_root: Path | None) -> bool:
    """Return True iff `adr` is non-placeholder and resolves to an existing ADR file when `scope_root` is given."""
    cleaned = (adr or "").strip()
    if not cleaned or cleaned.lower() in _ADR_PLACEHOLDERS or is_unsafe_relative_ref(cleaned, allow_parent=False):
        return False
    if scope_root is None:
        return True
    root = scope_root.resolve()
    direct = safe_resolve_under(root, cleaned, allow_parent=False)
    if direct is not None and direct.is_file():
        return True
    adr_dir = root / "docs" / "adr"
    return adr_dir.is_dir() and _match_adr_in_dir(adr_dir, cleaned)


def catalogs_unchanged_vs_base(
    head_cat: dict[str, Any], scope_rel: str, base_tracked: set[str], changed_paths: set[str], catalog_names: frozenset[str],
) -> bool:
    """Return True iff every catalog-info file in `scope_rel` is identical between `base` and worktree."""
    scope_prefix = f"{scope_rel}/" if scope_rel else ""
    base_cats = {
        p for p in base_tracked
        if p.startswith(scope_prefix) and Path(p).name in catalog_names and not is_ai_template_path(p)
    }
    head_cats = {f"{scope_prefix}{rel}" if scope_prefix else rel for rel in head_cat.get("catalog_files") or ()}
    return base_cats == head_cats and not any(p in changed_paths for p in head_cats)


def _proto_dir_touched(new_file: Path, git_root: Path, changed_paths: set[str]) -> bool:
    proto_dir = new_file.resolve().parent
    if not proto_dir.is_relative_to(git_root):
        return True
    rel_dir = proto_dir.relative_to(git_root).as_posix()
    prefix = "" if rel_dir == "." else f"{rel_dir}/"
    return any(p.startswith(prefix) for p in changed_paths)


def _is_closure_dirty(
    resolved_new: Path, kind: str, git_root: Path,
    rel_files: list[str], missing_rels: list[str], changed_paths: set[str],
) -> bool:
    if not changed_paths:
        return False
    if any(r in changed_paths for r in rel_files) or any(r in changed_paths for r in missing_rels):
        return True
    return kind == "proto" and _proto_dir_touched(resolved_new, git_root, changed_paths)


def inspect_worktree_api_closure(
    new_file: Path,
    kind: str,
    git_root: Path,
    changed_paths: set[str],
    base_tracked: set[str] | None = None,
) -> tuple[bool, str, list[str]]:
    """Return `(unchanged_vs_base, closure_hash, repo_rel_files)` in a single pass."""
    digest, files, missing_rels, truncated = compute_contract_closure_details(new_file, kind, git_root)
    rel_files = [fp.relative_to(git_root).as_posix() for fp in files if fp.is_relative_to(git_root)]
    if truncated:
        return False, "", rel_files
    resolved_new = new_file.resolve()
    new_rel = resolved_new.relative_to(git_root).as_posix() if resolved_new.is_relative_to(git_root) else ""
    if base_tracked is not None and (new_rel not in base_tracked or any(r not in base_tracked for r in rel_files)):
        return False, digest, rel_files
    dirty = _is_closure_dirty(resolved_new, kind, git_root, rel_files, missing_rels, changed_paths)
    return (not dirty), digest, rel_files
