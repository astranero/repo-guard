#!/usr/bin/env python3
"""
contract_perf — Fast C-accelerated YAML, batch Git I/O, and lossless contract/boundary caches.

Accelerates Backstage catalog contract diffing, `$ref` resolution, static service-boundary
scanning, and diff-aware test-tampering checks without adding dependencies or relaxing any
strict-mode, security, or accuracy invariants.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path
from typing import Any, Callable

import bridge_registry

_ORIG_RUN_CLI_TOOL = bridge_registry.run_cli_tool
_SPEC_CACHE_MAX = 512
_SPEC_CACHE_LOCK = threading.Lock()
_SPEC_CACHE: OrderedDict[tuple[str, bytes], dict[str, Any]] = OrderedDict()
_SCHEMA_VER = "v1"
_MAX_CACHE_ROWS = 40_000


def is_cache_enabled() -> bool:
    """Return False when `REPO_GUARD_NO_CACHE` is set to a truthy value."""
    return os.environ.get("REPO_GUARD_NO_CACHE", "").strip().lower() not in ("1", "true", "yes", "on")


def _cache_dir() -> Path:
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    base = Path(override).expanduser().resolve() if override else (Path.home() / ".cache" / "repo-guard")
    try:
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        return base
    except OSError:
        uid = getattr(os, "getuid", lambda: "user")()
        fb = Path(tempfile.gettempdir()) / f"repo-guard-{uid}"
        fb.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fb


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


def clear_caches() -> None:
    """Clear in-process parsed spec caches (used in tests)."""
    with _SPEC_CACHE_LOCK:
        _SPEC_CACHE.clear()


def git_cat_file_batch(git_root: Path, specs: list[str]) -> dict[str, bytes]:
    """Read multiple `<ref>:<path>` git blobs in ONE `git cat-file --batch` subprocess."""
    if not specs:
        return {}
    stdin_bytes = ("\n".join(specs) + "\n").encode("utf-8", errors="surrogateescape")
    proc = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=git_root, input=stdin_bytes, capture_output=True, timeout=60, check=False,
    )
    if proc.returncode != 0:
        return {}
    buf, pos, total = proc.stdout, 0, len(proc.stdout)
    out: dict[str, bytes] = {}
    for spec in specs:
        nl = buf.find(b"\n", pos)
        if nl == -1:
            break
        header = buf[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        parts = header.split()
        if len(parts) >= 2 and parts[-1] == "missing":
            continue
        if len(parts) < 3 or not parts[2].isdigit():
            break
        size = int(parts[2])
        raw = buf[pos : pos + size]
        pos = min(total, pos + size + 1)
        if parts[1] == "blob":
            out[spec] = raw
    return out


def _collect_yaml_file_refs(node: Any, out: list[str]) -> None:
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            fpart = ref.partition("#")[0].strip()
            if fpart and not fpart.startswith(("http://", "https://")):
                out.append(fpart)
        for v in node.values():
            _collect_yaml_file_refs(v, out)
    elif isinstance(node, list):
        for item in node:
            _collect_yaml_file_refs(item, out)


def _extract_disk_refs(fp: Path, kind: str, anchor: Path) -> list[Path]:
    if kind in ("openapi", "asyncapi") or fp.suffix.lower() in (".yaml", ".yml", ".json"):
        import contract_guard as _cg
        try:
            doc = _cg.load_openapi_spec(fp)
        except (OSError, ValueError):
            return []
        raw_refs: list[str] = []
        _collect_yaml_file_refs(doc, raw_refs)
        out: list[Path] = []
        for r in raw_refs:
            cand = (fp.parent / r).resolve()
            if cand.is_relative_to(anchor) and cand.is_file():
                out.append(cand)
        return out
    if kind == "proto" or fp.suffix.lower() == ".proto":
        try:
            txt = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
        cleaned = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", txt)
        out = []
        for imp in re.findall(r'^\s*import\s+(?:public\s+|weak\s+)?["\']([^"\']+)["\']\s*;', cleaned, re.M):
            cur = fp.parent.resolve()
            while cur.is_relative_to(anchor):
                cand = (cur / imp).resolve()
                if cand.is_relative_to(anchor) and cand.is_file():
                    out.append(cand)
                    break
                if cur == anchor or cur.parent == cur:
                    break
                cur = cur.parent
        return out
    return []


def compute_contract_closure_hash(root_file: Path, kind: str, anchor: Path) -> tuple[str, list[Path]]:
    """Compute SHA-256 over `root_file` and all transitive local `$ref`/`.proto` imports."""
    resolved_root = root_file.resolve()
    resolved_anchor = anchor.resolve()
    queue: deque[Path] = deque([resolved_root])
    seen: set[Path] = set()
    ordered: list[Path] = []
    while queue and len(seen) < 200:
        cur = queue.popleft()
        if cur in seen or not cur.is_file():
            continue
        seen.add(cur)
        ordered.append(cur)
        for dep in _extract_disk_refs(cur, kind, resolved_anchor):
            if dep not in seen:
                queue.append(dep)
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
    return h.hexdigest(), ordered


def _tool_is_real_and_unmocked(tool_name: str) -> tuple[bool, str]:
    if not is_cache_enabled() or bridge_registry.run_cli_tool is not _ORIG_RUN_CLI_TOOL:
        return False, ""
    exe = shutil.which(tool_name)
    if not exe:
        return False, ""
    try:
        resolved = Path(exe).resolve()
        st = resolved.stat()
    except OSError:
        return False, ""
    return True, f"{resolved}:{st.st_mtime_ns}:{st.st_size}"


def _open_kv_db(filename: str, *, check_same_thread: bool = True) -> sqlite3.Connection | None:
    if not is_cache_enabled():
        return None
    try:
        db = _cache_dir() / filename
        conn = sqlite3.connect(str(db), timeout=2.0, check_same_thread=check_same_thread)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=2000")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL, ts INTEGER NOT NULL)"
        )
        return conn
    except (sqlite3.Error, OSError):
        return None


def _refresh_cached_sunsets(kind: str, new_file: Path, cached: dict[str, Any]) -> None:
    if kind != "openapi":
        return
    try:
        if b"x-sunset" not in new_file.read_bytes():
            cached["diff"]["expired_sunsets"] = []
            return
    except OSError:
        return
    from datetime import datetime, timezone
    import contract_guard as _cg
    spec = _cg.load_openapi_spec(new_file)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    paths = spec.get("paths") if isinstance(spec.get("paths"), dict) else {}
    cached["diff"]["expired_sunsets"] = _cg._check_sunset_expiry(paths, today)


def _flush_and_close_kv(conn: sqlite3.Connection | None, pending: list[tuple[str, str, int]]) -> None:
    if conn is None:
        return
    try:
        if pending:
            with conn:
                conn.executemany("INSERT OR REPLACE INTO kv (k, v, ts) VALUES (?, ?, ?)", pending)
            pending.clear()
            cnt = conn.execute("SELECT COUNT(*) FROM kv").fetchone()
            if cnt and cnt[0] > _MAX_CACHE_ROWS:
                excess = int(cnt[0]) - _MAX_CACHE_ROWS + 2000
                with conn:
                    conn.execute("DELETE FROM kv WHERE k IN (SELECT k FROM kv ORDER BY ts ASC LIMIT ?)", (excess,))
        conn.close()
    except (sqlite3.Error, OSError):
        pass


class ToolDiffCache:
    """Per-run batch SQLite cache + once-per-run tool resolution for `run_catalog_diff`."""

    def __init__(self) -> None:
        self._conn = _open_kv_db(f"contract-tools-{_SCHEMA_VER}.sqlite", check_same_thread=False)
        self._lock = threading.Lock()
        self._pending: list[tuple[str, str, int]] = []
        self._tool_sigs: dict[str, tuple[bool, str]] = {}
        self._which_cache: dict[str, str | None] = {}

    def which(self, tool_name: str) -> str | None:
        with self._lock:
            if tool_name not in self._which_cache:
                self._which_cache[tool_name] = shutil.which(tool_name)
            return self._which_cache[tool_name]

    def tool_key(self, tool_name: str, old_hash: str, new_hash: str) -> str | None:
        with self._lock:
            sig = self._tool_sigs.get(tool_name)
            if sig is None:
                sig = _tool_is_real_and_unmocked(tool_name)
                self._tool_sigs[tool_name] = sig
        ok, exe_sig = sig
        return hashlib.sha256(f"{_SCHEMA_VER}|{tool_name}|{exe_sig}|{old_hash}|{new_hash}".encode("utf-8")).hexdigest() if ok else None

    def get(self, key: str | None) -> dict[str, Any] | None:
        if not key or self._conn is None:
            return None
        with self._lock:
            try:
                row = self._conn.execute("SELECT v FROM kv WHERE k = ?", (key,)).fetchone()
                return json.loads(row[0]) if row else None
            except (sqlite3.Error, json.JSONDecodeError, OSError):
                return None

    def put(self, key: str | None, payload: dict[str, Any]) -> None:
        if not key or self._conn is None:
            return
        try:
            encoded = json.dumps(payload, separators=(",", ":"))
        except (TypeError, ValueError):
            return
        with self._lock:
            self._pending.append((key, encoded, int(time.time())))

    def close(self) -> None:
        _flush_and_close_kv(self._conn, self._pending)
        self._conn = None

    def __enter__(self) -> ToolDiffCache:
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()


def _unchanged_asyncapi_fast(
    new_file: Path, policy_mode: str, tool_cache: ToolDiffCache | None = None,
) -> dict[str, Any] | None:
    if policy_mode == "builtin" or bridge_registry.run_cli_tool is not _ORIG_RUN_CLI_TOOL:
        return None
    which_fn = tool_cache.which if tool_cache is not None else shutil.which
    if which_fn("asyncapi") or which_fn("api-smart-diff"):
        return None
    import asyncapi_guard as _ag
    spec = _ag.load_asyncapi_spec(new_file)
    info = spec.get("info") if isinstance(spec.get("info"), dict) else {}
    ver = str(info.get("version") or "")
    return {
        "tool": "asyncapi",
        "diff": {"passed": True, "engine": "builtin", "degraded": False, "tool_error": "", "breaking_changes": [], "tool": "asyncapi"},
        "old_version": ver, "new_version": ver, "major_bumped": False,
    }


def _diff_fn_unmocked(kind: str) -> bool:
    if kind == "openapi":
        import contract_guard as _cg
        return getattr(_cg.diff_openapi_specs, "__module__", "") == "contract_guard"
    if kind == "proto":
        import contract_guard as _cg
        return getattr(_cg.diff_proto_schemas, "__module__", "") == "contract_guard"
    return True


def cached_diff_contract_pair(
    kind: str,
    old_file: Path,
    new_file: Path,
    anchors: tuple[Path, Path],
    bridge_policy: Any,
    diff_fn: Callable[[str, Path, Path, Any], dict[str, Any]],
    *,
    tool_cache: ToolDiffCache | None = None,
    precomputed_new_hash: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Run `diff_fn` with closure-hash SQLite caching and identical-closure fast path."""
    if old_file == new_file and precomputed_new_hash is not None:
        old_hash = new_hash = precomputed_new_hash
    else:
        old_hash, _ = compute_contract_closure_hash(old_file, kind, anchors[0])
        new_hash = old_hash if old_file == new_file else (
            precomputed_new_hash if precomputed_new_hash is not None else compute_contract_closure_hash(new_file, kind, anchors[1])[0]
        )
    closure_changed = old_hash != new_hash
    policy_mode = getattr(bridge_policy, "mode", "auto") if bridge_policy is not None else "auto"
    tool_name = "oasdiff" if kind == "openapi" else ("buf" if kind == "proto" else "")
    unmocked = _diff_fn_unmocked(kind)
    get_key = tool_cache.tool_key if tool_cache is not None else (lambda *_a: None)
    get_val = tool_cache.get if tool_cache is not None else (lambda *_a: None)
    put_val = tool_cache.put if tool_cache is not None else (lambda *_a: None)
    cache_key = get_key(tool_name, old_hash, new_hash) if (tool_name and policy_mode != "builtin" and unmocked) else None
    if cache_key and isinstance(cached := get_val(cache_key), dict) and cached.get("diff", {}).get("engine") == tool_name:
        _refresh_cached_sunsets(kind, new_file, cached)
        return cached, closure_changed
    if not closure_changed and kind == "asyncapi" and unmocked:
        if fast := _unchanged_asyncapi_fast(new_file, policy_mode, tool_cache):
            return fast, False
    info = diff_fn(kind, old_file, new_file, bridge_policy)
    if cache_key and not info["diff"].get("degraded") and info["diff"].get("engine") == tool_name:
        put_val(cache_key, info)
    return info, closure_changed


def validate_git_ref(git_root: Path, ref: str) -> None:
    """Validate that `ref` is a safe, existing git commit reference."""
    if not ref or ref.startswith("-") or any(c.isspace() for c in ref):
        raise ValueError(f"Invalid git ref: {ref!r}")
    res = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        cwd=git_root, capture_output=True, text=True, timeout=30, check=False,
    )
    if res.returncode != 0:
        raise ValueError(f"Unknown git ref {ref!r}")


def resolve_git_root(root: Path) -> Path:
    """Resolve the git top-level directory containing `root` (fast `.git` dir walk with git fallback)."""
    resolved = root.resolve()
    if not (os.environ.get("GIT_DIR") or os.environ.get("GIT_WORK_TREE")):
        for cur in (resolved, *resolved.parents):
            dot_git = cur / ".git"
            if dot_git.is_dir():
                return cur
            if dot_git.is_file():
                break
    res = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=resolved, capture_output=True, text=True, timeout=30, check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise ValueError(f"Directory is not inside a git repository: {root}")
    return Path(res.stdout.strip()).resolve()


def git_preflight_parallel(
    git_root: Path, base: str | None, head: str | None,
) -> tuple[set[str], set[str]]:
    """Validate git refs and fetch `(base_tracked, changed_paths)` concurrently."""
    import concurrent.futures

    for ref in (base, head):
        if ref is not None and (not ref or ref.startswith("-") or any(c.isspace() for c in ref)):
            raise ValueError(f"Invalid git ref: {ref!r}")
    tasks: dict[str, Any] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        if base is not None:
            tasks["v_base"] = pool.submit(validate_git_ref, git_root, base)
            tasks["tracked"] = pool.submit(git_ls_tree_names, git_root, base)
            if head is None:
                tasks["diff"] = pool.submit(
                    subprocess.run, ["git", "diff", "--name-only", "-z", base],
                    cwd=git_root, capture_output=True, timeout=60, check=False,
                )
                tasks["untracked"] = pool.submit(
                    subprocess.run, ["git", "ls-files", "--others", "--exclude-standard", "-z"],
                    cwd=git_root, capture_output=True, timeout=60, check=False,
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
                proc = tasks[key].result()
                if proc.returncode == 0:
                    changed.update(p for p in proc.stdout.decode("utf-8", errors="surrogateescape").split("\0") if p)
    return base_tracked, changed


def git_ls_tree_names(git_root: Path, ref: str) -> set[str]:
    """Return tracked POSIX path set at git `ref`."""
    proc = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "-z", ref], cwd=git_root, capture_output=True, timeout=60, check=False,
    )
    if proc.returncode != 0:
        raise ValueError(f"git ls-tree failed for {ref}: {proc.stderr.decode('utf-8', errors='replace').strip()[:300]}")
    return {p for p in proc.stdout.decode("utf-8", errors="surrogateescape").split("\0") if p}


def materialize_git_paths(
    git_root: Path, ref: str, paths: list[str], dest: Path, cache: set[str], extract_fn: Callable[[bytes, Path], None],
) -> None:
    """Materialize repo-relative files or directories at git `ref` via list-form `git archive`."""
    todo = sorted({p for p in paths if p and p not in cache})
    for idx in range(0, len(todo), 150):
        batch = todo[idx : idx + 150]
        proc = subprocess.run(
            ["git", "archive", "--format=tar", ref, "--", *batch], cwd=git_root, capture_output=True, timeout=60, check=False,
        )
        if proc.returncode != 0:
            raise ValueError(f"git archive failed for {ref}:{batch[0]}: {proc.stderr.decode('utf-8', errors='replace').strip()[:300]}")
        extract_fn(proc.stdout, dest)
        cache.update(batch)


def catalogs_unchanged_vs_base(
    head_cat: dict[str, Any], scope_rel: str, base_tracked: set[str], changed_paths: set[str], catalog_names: frozenset[str],
) -> bool:
    """Return True iff every catalog-info file in `scope_rel` is identical between `base` and worktree."""
    scope_prefix = f"{scope_rel}/" if scope_rel else ""
    base_cats = {p for p in base_tracked if p.startswith(scope_prefix) and Path(p).name in catalog_names}
    head_cats = {f"{scope_prefix}{rel}" if scope_prefix else rel for rel in head_cat.get("catalog_files") or ()}
    return base_cats == head_cats and not any(p in changed_paths for p in head_cats)


def inspect_worktree_api_closure(
    new_file: Path, kind: str, git_root: Path, changed_paths: set[str],
) -> tuple[bool, str, list[str]]:
    """Return `(unchanged_vs_base, closure_hash, repo_rel_files)` in a single pass."""
    digest, files = compute_contract_closure_hash(new_file, kind, git_root)
    rel_files = [fp.relative_to(git_root).as_posix() for fp in files if fp.is_relative_to(git_root)]
    if not changed_paths:
        return True, digest, rel_files
    return (not any(r in changed_paths for r in rel_files)), digest, rel_files


def scan_boundary_file_cached(
    cache: BoundaryScanCache | None,
    rel_posix: str,
    text: str,
    scanner: Callable[[str, str], tuple[list[tuple[int, str, str]], list[tuple[int, str]]]],
) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    """Read or compute `(imports, envs)` for one source file using content-addressed cache."""
    if cache is None:
        return scanner(rel_posix, text)
    ckey = cache.make_key(rel_posix, text)
    cached = cache.get(ckey)
    if cached is not None:
        return cached
    imports, envs = scanner(rel_posix, text)
    cache.put(ckey, imports, envs)
    return imports, envs


@functools.lru_cache(maxsize=1)
def boundary_engine_fp() -> str:
    """Fingerprint `service_boundaries.py` once per process for lossless cache invalidation."""
    src = Path(__file__).resolve().parent / "service_boundaries.py"
    h = hashlib.sha256(f"boundary-{_SCHEMA_VER}".encode("utf-8"))
    if src.is_file():
        try:
            h.update(src.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:16]


class BoundaryScanCache:
    """Lossless content-addressed SQLite cache for per-file `(imports, envs)` extraction."""

    def __init__(self) -> None:
        self._conn = _open_kv_db(f"boundary-scan-{_SCHEMA_VER}.sqlite")
        self._pending: list[tuple[str, str, int]] = []
        self._fp = boundary_engine_fp()

    def make_key(self, rel_posix: str, text: str) -> str:
        digest = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
        return f"{self._fp}|{rel_posix}|{digest}"

    def get(self, key: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]] | None:
        if self._conn is None:
            return None
        try:
            row = self._conn.execute("SELECT v FROM kv WHERE k = ?", (key,)).fetchone()
            if row is None:
                return None
            data = json.loads(row[0])
            imports = [(int(r[0]), str(r[1]), str(r[2])) for r in data[0]]
            envs = [(int(r[0]), str(r[1])) for r in data[1]]
            return imports, envs
        except (sqlite3.Error, json.JSONDecodeError, ValueError, IndexError, TypeError):
            return None

    def put(self, key: str, imports: list[tuple[int, str, str]], envs: list[tuple[int, str]]) -> None:
        if self._conn is None:
            return
        try:
            payload = json.dumps([imports, envs], separators=(",", ":"))
            self._pending.append((key, payload, int(time.time())))
        except (TypeError, ValueError):
            pass

    def close(self) -> None:
        _flush_and_close_kv(self._conn, self._pending)
        self._conn = None

    def __enter__(self) -> BoundaryScanCache:
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()
