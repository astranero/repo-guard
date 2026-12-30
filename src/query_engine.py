#!/usr/bin/env python3
"""query_engine — Salsa-inspired incremental query engine, SQLite WAL/LMDB store & resident daemon."""
from __future__ import annotations

import argparse, ast as _ast, collections, dataclasses, enum, hashlib, hmac, http.server
import json, logging, os, secrets, socket, socketserver, sqlite3, sys, tempfile, threading, time
from pathlib import Path
from typing import Any, Callable

_LOGGER = logging.getLogger(__name__)

_SCHEMA_VERSION, _MAX_BODY_BYTES = "v4", 4 * 1024 * 1024
_AUTH_HDR_PRIMARY, _AUTH_HDR_BEARER = "X-Repo-Guard-Token", "Authorization"
_HIGH_DIRS = frozenset("node_modules vendor site-packages dist-packages .venv venv third_party stdlib".split())
_HIGH_FILES = frozenset("uv.lock poetry.lock pdm.lock package-lock.json yarn.lock pnpm-lock.yaml cargo.lock go.sum gemfile.lock composer.lock pipfile.lock flake.lock bun.lock bun.lockb".split())
_MEDIUM_FILES = frozenset("pyproject.toml setup.cfg setup.py requirements.txt package.json tsconfig.json jsconfig.json go.mod cargo.toml gemfile composer.json pom.xml build.gradle build.gradle.kts makefile cmakelists.txt dockerfile .mcp.json .gitignore .gitattributes .cursorrules agents.md claude.md gemini.md .editorconfig ruff.toml mypy.ini pytest.ini vitest.config.ts vite.config.ts".split())
_MEDIUM_PREFIXES = (".repo-guard/", ".agents/", ".ai/", ".github/workflows/", ".claude/", ".cursor/", ".codex/")


class Durability(enum.IntEnum):
    """Input volatility tier governing O(1) revision short-circuiting."""
    LOW, MEDIUM, HIGH = 0, 1, 2
def _norm_key(path: str) -> str:
    norm = path.replace("\\", "/")
    while norm.startswith("./"): norm = norm[2:]
    return norm or path
def classify_path_durability(rel_path: str) -> Durability:
    """Classify a workspace-relative path into LOW, MEDIUM, or HIGH durability."""
    norm = _norm_key(rel_path).lower()
    parts = [p for p in norm.split("/") if p]
    name = parts[-1] if parts else ""
    if any(p in _HIGH_DIRS for p in parts[:-1]) or name in _HIGH_FILES or name.endswith(".lock"):
        return Durability.HIGH
    if name in _MEDIUM_FILES or name.endswith(".dockerfile") or any(norm.startswith(p) for p in _MEDIUM_PREFIXES):
        return Durability.MEDIUM
    return Durability.LOW

def _sha256(text: str) -> str: return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
def _stable_value_hash(value: Any) -> str:
    try:
        return _sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=repr))
    except TypeError:
        return _sha256(repr(value))

class Interner:
    """Thread-safe bidirectional string <-> 32-bit integer interner."""
    def __init__(self) -> None: self._lock, self._str_to_id, self._id_to_str = threading.RLock(), {}, [""]
    def intern(self, value: str) -> int:
        """Return a stable positive 32-bit integer ID for `value`."""
        with self._lock:
            if value in self._str_to_id:
                return self._str_to_id[value]
            new_id = len(self._id_to_str)
            if new_id >= 0xFFFFFFFF:
                raise OverflowError("Interner exceeded 32-bit ID capacity")
            self._str_to_id[value] = new_id
            self._id_to_str.append(value)
            return new_id
    def resolve(self, item_id: int) -> str:
        """Resolve an interned integer ID back to its original string."""
        with self._lock:
            if item_id <= 0 or item_id >= len(self._id_to_str):
                raise KeyError(f"Unknown interned ID: {item_id}")
            return self._id_to_str[item_id]
    def __len__(self) -> int:
        with self._lock: return len(self._id_to_str) - 1

@dataclasses.dataclass
class QueryMemo:
    """Memoized Salsa query metadata and cached output value."""
    verified_at: int
    changed_at: int
    value_hash: str
    deps: tuple[str, ...]
    durability: int
    value: Any
def _default_db_path() -> Path:
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    base = Path(override).expanduser().resolve() if override else (Path.home() / ".cache" / "repo-guard")
    for cand in (base, Path(tempfile.gettempdir()) / f"repo-guard-{getattr(os, 'getuid', lambda: 'u')()}"):
        try:
            cand.mkdir(parents=True, exist_ok=True, mode=0o700)
            return cand / f"query-engine-{_SCHEMA_VERSION}.sqlite"
        except OSError as exc:
            _LOGGER.debug("Cache dir candidate %s unusable: %s", cand, exc)
    return Path(tempfile.gettempdir()) / f"query-engine-{_SCHEMA_VERSION}.sqlite"

def _open_sqlite(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=5.0, check_same_thread=False)
    try:
        for stmt in (
            "PRAGMA busy_timeout=5000", "PRAGMA journal_mode=WAL", "PRAGMA synchronous=NORMAL", "PRAGMA mmap_size=67108864",
            "CREATE TABLE IF NOT EXISTS files (file_id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, mtime_ns INTEGER NOT NULL, content_hash TEXT NOT NULL, durability INTEGER NOT NULL)",
            "CREATE TABLE IF NOT EXISTS query_memo (qkey TEXT PRIMARY KEY, verified_at INTEGER NOT NULL, changed_at INTEGER NOT NULL, value_hash TEXT NOT NULL, deps_json TEXT NOT NULL, durability INTEGER NOT NULL)",
            "CREATE TABLE IF NOT EXISTS blobs (bkey TEXT PRIMARY KEY, payload BLOB NOT NULL)",
        ):
            conn.execute(stmt)
        conn.commit()
        return conn
    except Exception:
        conn.close()
        raise

class HybridStore:
    """SQLite WAL metadata store with single-writer lock and optional LMDB blob tier."""
    def __init__(self, db_path: Path | str | None = None, *, use_lmdb: bool = True) -> None:
        self.db_path = Path(db_path).resolve() if db_path is not None else _default_db_path()
        self._conn, self._lmdb, self._write_lock, self._closed = _open_sqlite(self.db_path), None, threading.Lock(), False
        if use_lmdb:
            try:
                import lmdb  # type: ignore[import-not-found]
                lmdb_dir = self.db_path.with_suffix(".lmdb")
                lmdb_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
                self._lmdb = lmdb.open(str(lmdb_dir), map_size=64 * 1024 * 1024, max_dbs=1)
            except Exception as exc:
                _LOGGER.debug("LMDB blob tier unavailable; falling back to SQLite: %s", exc)
                self._lmdb = None
    @property
    def uses_lmdb(self) -> bool: return self._lmdb is not None
    def _exec_write(self, sql: str, params: tuple[Any, ...]) -> None:
        with self._write_lock:
            if self._closed:
                raise RuntimeError("HybridStore is closed")
            with self._conn:
                self._conn.execute(sql, params)
    def _query_one(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        with self._write_lock:
            return self._conn.execute(sql, params).fetchone()
    def upsert_file(self, file_id: int, path: str, mtime_ns: int, content_hash: str, durability: int) -> None:
        """Persist a file metadata record in SQLite WAL."""
        self._exec_write("INSERT INTO files (file_id, path, mtime_ns, content_hash, durability) VALUES (?, ?, ?, ?, ?) ON CONFLICT(path) DO UPDATE SET mtime_ns=excluded.mtime_ns, content_hash=excluded.content_hash, durability=excluded.durability", (int(file_id), path, int(mtime_ns), content_hash, int(durability)))
    def get_file(self, path: str) -> dict[str, Any] | None:
        """Read persisted file metadata for `path`, or return None."""
        r = self._query_one("SELECT file_id, path, mtime_ns, content_hash, durability FROM files WHERE path = ?", (path,))
        return None if r is None else {"file_id": int(r[0]), "path": str(r[1]), "mtime_ns": int(r[2]), "content_hash": str(r[3]), "durability": int(r[4])}
    def save_memo(self, qkey: str, memo: QueryMemo) -> None:
        """Persist `QueryMemo` metadata (revisions, hash, deps, durability)."""
        self._exec_write("INSERT OR REPLACE INTO query_memo (qkey, verified_at, changed_at, value_hash, deps_json, durability) VALUES (?, ?, ?, ?, ?, ?)", (qkey, int(memo.verified_at), int(memo.changed_at), memo.value_hash, json.dumps(list(memo.deps), separators=(",", ":")), int(memo.durability)))
    def load_memo(self, qkey: str) -> QueryMemo | None:
        """Load persisted `QueryMemo` metadata for `qkey`."""
        r = self._query_one("SELECT verified_at, changed_at, value_hash, deps_json, durability FROM query_memo WHERE qkey = ?", (qkey,))
        return None if r is None else QueryMemo(int(r[0]), int(r[1]), str(r[2]), tuple(str(d) for d in json.loads(r[3])), int(r[4]), None)
    def put_blob(self, bkey: str, payload: bytes) -> None:
        """Store raw binary blob in LMDB if available, else SQLite `blobs` table."""
        if self._lmdb is not None:
            with self._write_lock, self._lmdb.begin(write=True) as txn:
                txn.put(bkey.encode("utf-8"), payload)
        else:
            self._exec_write("INSERT OR REPLACE INTO blobs (bkey, payload) VALUES (?, ?)", (bkey, sqlite3.Binary(payload)))
    def get_blob(self, bkey: str) -> bytes | None:
        """Retrieve raw binary blob from LMDB or SQLite `blobs` table."""
        if self._lmdb is not None:
            with self._lmdb.begin(write=False) as txn:
                raw = txn.get(bkey.encode("utf-8"))
                return bytes(raw) if raw is not None else None
        r = self._query_one("SELECT payload FROM blobs WHERE bkey = ?", (bkey,))
        return bytes(r[0]) if r is not None else None
    def checkpoint(self, idle: bool = False) -> tuple[int, int, int]:
        """Run a SQLite WAL checkpoint (`PASSIVE` normally, `TRUNCATE` on idle)."""
        r = self._query_one("PRAGMA wal_checkpoint(TRUNCATE)" if idle else "PRAGMA wal_checkpoint(PASSIVE)")
        return (int(r[0]), int(r[1]), int(r[2])) if r else (0, 0, 0)
    def journal_mode(self) -> str:
        """Return active SQLite journal mode string (e.g. `wal`)."""
        r = self._query_one("PRAGMA journal_mode")
        return str(r[0]).lower() if r else ""
    def close(self) -> None:
        """Run idle WAL checkpoint and close SQLite/LMDB handles."""
        with self._write_lock:
            if self._closed:
                return
            self._closed = True
            try:
                self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error as exc:
                _LOGGER.debug("WAL checkpoint skipped during close: %s", exc)
            if self._lmdb is not None:
                self._lmdb.close()
                self._lmdb = None
            self._conn.close()
    def __enter__(self) -> HybridStore: return self
    def __exit__(self, *_exc: Any) -> None: self.close()


_InputEntry = collections.namedtuple("_InputEntry", "value value_hash changed_at durability")
_OverlayEntry = collections.namedtuple("_OverlayEntry", "text version value_hash changed_at")


class QueryContext:
    """Dependency-tracking context passed to `IncrementalEngine.query` functions."""
    def __init__(self, engine: IncrementalEngine, default_durability: Durability) -> None:
        self._engine, self._default_durability, self._deps, self._seen = engine, default_durability, [], set()
        self._min_dur: Durability | None = None
    def _record(self, dep_tag: str, dur: Durability) -> None:
        if dep_tag not in self._seen:
            self._seen.add(dep_tag)
            self._deps.append(dep_tag)
        self._min_dur = dur if (self._min_dur is None or dur < self._min_dur) else self._min_dur
    def read_input(self, key: str, default: str | None = None) -> str | None:
        """Read an input (open buffer overlay overrides disk) and track dependency."""
        val, dur = self._engine._read_input_with_meta(key, default)
        self._record(f"input:{_norm_key(key)}", dur)
        return val
    def call_query(self, qkey: str, compute_fn: Callable[[QueryContext], Any] | None = None, *, default_durability: Durability = Durability.LOW) -> Any:
        """Invoke a nested query and register it as a transitive dependency."""
        val, dur = self._engine._eval_query(qkey, compute_fn, default_durability=default_durability)
        self._record(f"query:{qkey}", dur)
        return val
    @property
    def deps(self) -> tuple[str, ...]: return tuple(self._deps)
    @property
    def effective_durability(self) -> Durability: return self._default_durability if self._min_dur is None else self._min_dur


def _parse_cst_for_lang(source: str, lang: str | None) -> Any:
    if lang == "python":
        try:
            import libcst as cst
            return cst.parse_module(source)
        except (ImportError, SyntaxError, ValueError) as exc:
            _LOGGER.debug("libcst fallback to stdlib ast: %s", exc)
        except Exception as exc:
            _LOGGER.debug("libcst parse fallback: %s", exc)
        try:
            return _ast.parse(source)
        except SyntaxError:
            return None
    if lang:
        import ts_engine
        return ts_engine._parse_bytes(source, lang)[0] if ts_engine.can_parse(lang) else None
    return None
def _finalize_findings(findings: list[Any], source: str, rel_key: str, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    import ai_guard, config as _config, security_rules
    return [security_rules.enrich_finding(item) for item in ([f.to_dict() for f in _config.filter_disabled(cfg, findings)] + ai_guard.scan_unicode_threats(source, rel_key))]
def _run_python_fast_checks(rel_key: str, source: str, cfg: dict[str, Any], tree: Any) -> list[dict[str, Any]]:
    import secret_engine, security_rules, slop_models, slop_python
    findings: list[Any] = []
    rel_path = Path(rel_key)
    is_test = "test" in rel_path.name.lower() or "tests" in rel_path.parts[:-1]
    if tree is not None and type(tree).__module__.startswith("libcst"):
        slop_python.MetadataWrapper(tree, unsafe_skip_copy=True).visit(slop_python.PythonSlopVisitor(rel_path, rel_key, is_test, findings, {}))
    if not is_test:
        findings.extend(security_rules.scan_python_security_ast(source, rel_key))
        findings.extend(security_rules.scan_provider_secrets(source, rel_key, existing_lines={f.line for f in findings if f.category == "security"}))
        findings.extend(secret_engine.scan_bpe_and_encoded_secrets(source, rel_key, existing_lines={f.line for f in findings if f.category == "security"}))
    for fn in (lambda: slop_models.check_function_metrics(source, "python", rel_key, findings, cfg), lambda: slop_python.python_hygiene_checks(source, rel_key, findings, cfg), lambda: slop_models.check_formatting_consistency(source, rel_key, findings), lambda: slop_python.check_naming_quality(source, rel_key, findings), lambda: slop_python.check_dead_code(source, rel_key, findings)):
        fn()
    return _finalize_findings(findings, source, rel_key, cfg)
def _run_universal_fast_checks(root: Path, rel_key: str, source: str, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    import slop_models, slop_universal, ts_engine
    lines = source.splitlines()
    if not lines:
        return []
    det, lang = slop_universal.UniversalSlopDetector(root), ts_engine.language_for_ext(Path(rel_key).suffix)
    det.cfg = cfg
    det._check_line_heuristics(lines, rel_key)
    det._check_bare_catch(lines, rel_key)
    if "test" not in rel_key.lower() and "spec" not in rel_key.lower():
        det._check_universal_security(source, lines, lang, rel_key)
    slop_models.check_formatting_consistency(source, rel_key, det.findings)
    if "test" not in rel_key.lower() and lang:
        det._check_universal_ast(source, lang, rel_key)
    return _finalize_findings(det.findings, source, rel_key, cfg)

class IncrementalEngine:
    """Salsa-inspired incremental query database with durability tiers and early cutoff."""
    def __init__(self, store: HybridStore | None = None, *, max_heavy_entries: int = 128) -> None:
        self._lock, self._revisions, self.interner = threading.RLock(), [1, 1, 1], Interner()
        self._inputs, self._overlays, self._overlay_cleared_at = {}, {}, {}
        self._memos, self._query_fns = {}, {}
        self._heavy_cache: collections.OrderedDict[tuple[str, str, str], Any] = collections.OrderedDict()
        self._struct_diag_cache: collections.OrderedDict[tuple[str, str, str, str], list[dict[str, Any]]] = collections.OrderedDict()
        self.max_heavy_entries, self.store, self._active = max(1, int(max_heavy_entries)), store, threading.local()
        self._hits = self._early_cutoffs = self._recomputes = 0
    def _advance_revision(self, durability: Durability) -> int:
        next_rev = self._revisions[0] + 1
        for tier in range(int(durability) + 1):
            self._revisions[tier] = next_rev
        return next_rev
    def set_input(self, key: str, value: str, durability: Durability = Durability.LOW) -> bool:
        """Set an input value; advances revisions only when content digest changes."""
        nkey, digest = _norm_key(key), _sha256(value)
        with self._lock:
            prev = self._inputs.get(nkey)
            if prev is not None and prev.value_hash == digest and prev.durability == durability:
                return False
            self._inputs[nkey] = _InputEntry(value, digest, self._advance_revision(durability), durability)
            file_id = self.interner.intern(nkey)
        if self.store is not None:
            self.store.upsert_file(file_id, nkey, time.time_ns(), digest, int(durability))
        return True
    def set_buffer_overlay(self, path: str, text: str, version: int) -> None:
        """Mount or update an open-editor buffer overlay (invalidating matching durability tiers)."""
        nkey, digest = _norm_key(path), _sha256(text)
        with self._lock:
            prev, prev_in = self._overlays.get(nkey), self._inputs.get(nkey)
            dur = max(classify_path_durability(nkey), prev_in.durability if prev_in is not None else Durability.LOW)
            rev = prev.changed_at if (prev is not None and prev.value_hash == digest) else self._advance_revision(dur)
            self._overlays[nkey] = _OverlayEntry(text, int(version), digest, rev)
            self.interner.intern(nkey)
    def clear_buffer_overlay(self, path: str) -> None:
        """Unmount an open-editor buffer overlay so reads fall back to disk inputs."""
        nkey = _norm_key(path)
        with self._lock:
            if self._overlays.pop(nkey, None) is not None:
                prev_in = self._inputs.get(nkey)
                dur = max(classify_path_durability(nkey), prev_in.durability if prev_in is not None else Durability.LOW)
                self._overlay_cleared_at[nkey] = self._advance_revision(dur)
    def has_buffer_overlay(self, path: str) -> bool:
        """Return True if an open buffer overlay currently owns `path`."""
        with self._lock:
            return _norm_key(path) in self._overlays
    def _read_input_with_meta(self, key: str, default: str | None) -> tuple[str | None, Durability]:
        nkey = _norm_key(key)
        with self._lock:
            if nkey in self._overlays:
                return self._overlays[nkey].text, Durability.LOW
            entry = self._inputs.get(nkey)
            return (entry.value, entry.durability) if entry is not None else (default, classify_path_durability(nkey))
    def _dep_dirty(self, dep: str, verified_at: int) -> bool:
        if dep.startswith("input:"):
            nkey = dep[6:]
            if nkey in self._overlays: return self._overlays[nkey].changed_at > verified_at
            entry = self._inputs.get(nkey)
            return max(entry.changed_at if entry is not None else 0, self._overlay_cleared_at.get(nkey, 0)) > verified_at
        if dep.startswith("query:"):
            sub_key = dep[6:]
            if sub_key in self._query_fns: self._eval_query(sub_key, self._query_fns[sub_key], default_durability=Durability.LOW)
            sub = self._memos.get(sub_key)
            return sub is None or sub.changed_at > verified_at
        return False
    def _deps_clean(self, memo: QueryMemo) -> bool: return not any(self._dep_dirty(d, memo.verified_at) for d in memo.deps)
    def _recompute_query(self, qkey: str, fn: Callable[[QueryContext], Any], prev: QueryMemo | None, cur_rev: int, default_dur: Durability) -> QueryMemo:
        stack: list[str] = getattr(self._active, "stack", [])
        self._active.stack = stack
        if qkey in stack:
            raise RuntimeError(f"Cyclic query detected: {' -> '.join([*stack, qkey])}")
        stack.append(qkey)
        try:
            ctx = QueryContext(self, default_dur)
            value = fn(ctx)
        finally:
            stack.pop()
        val_hash = _stable_value_hash(value)
        unchanged = prev is not None and prev.value_hash == val_hash
        self._early_cutoffs, self._recomputes = self._early_cutoffs + int(unchanged), self._recomputes + 1
        memo = QueryMemo(cur_rev, prev.changed_at if unchanged else cur_rev, val_hash, ctx.deps, int(ctx.effective_durability), value)
        self._memos[qkey] = memo
        if self.store is not None:
            self.store.save_memo(qkey, memo)
        return memo
    def _eval_query(self, qkey: str, compute_fn: Callable[[QueryContext], Any] | None, *, default_durability: Durability) -> tuple[Any, Durability]:
        with self._lock:
            fn = compute_fn or self._query_fns.get(qkey)
            if fn is None:
                raise KeyError(f"No compute function registered for query '{qkey}'")
            self._query_fns[qkey], cur_rev, memo = fn, self._revisions[0], self._memos.get(qkey)
            if memo is not None and (memo.verified_at >= self._revisions[memo.durability] or self._deps_clean(memo)):
                memo.verified_at, self._hits = cur_rev, self._hits + 1
                if self.store is not None:
                    self.store.save_memo(qkey, memo)
                return memo.value, Durability(memo.durability)
            new_memo = self._recompute_query(qkey, fn, memo, cur_rev, default_durability)
            return new_memo.value, Durability(new_memo.durability)
    def query(self, qkey: str, compute_fn: Callable[[QueryContext], Any], *, default_durability: Durability = Durability.LOW) -> Any:
        """Evaluate a memoized query with durability short-circuiting and early cutoff."""
        return self._eval_query(qkey, compute_fn, default_durability=default_durability)[0]
    def _parse_and_cache(self, ckey: tuple[str, str, str], source: str, resolved_lang: str | None) -> Any:
        tree = _parse_cst_for_lang(source, resolved_lang)
        with self._lock:
            self._heavy_cache[ckey] = tree
            while len(self._heavy_cache) > self.max_heavy_entries:
                self._heavy_cache.popitem(last=False)
        return tree
    def get_or_parse_cst(self, path: str, lang: str | None = None, text: str | None = None) -> Any:
        """Parse and cache heavy CST/AST trees inside a bounded LRU cache."""
        import ts_engine
        nkey, resolved_lang = _norm_key(path), lang or ts_engine.language_for_ext(Path(path).suffix)
        source = text if text is not None else self._read_input_with_meta(nkey, None)[0]
        if source is None:
            source = Path(path).read_text(encoding="utf-8", errors="replace") if Path(path).is_file() else None
        if source is None:
            return None
        ckey = (nkey, resolved_lang or "", _sha256(source))
        with self._lock:
            if ckey in self._heavy_cache:
                self._heavy_cache.move_to_end(ckey)
                return self._heavy_cache[ckey]
        return self._parse_and_cache(ckey, source, resolved_lang)
    def _sync_workspace_config(self, root: Path) -> dict[str, Any]:
        import config as _config
        import state_paths
        cfg_file = state_paths.resolve_read_path(root, "config.json")
        cfg_key = f"{root.resolve().as_posix()}::.repo-guard/config.json"
        self.set_input(cfg_key, cfg_file.read_text(encoding="utf-8", errors="replace") if cfg_file.is_file() else "{}", durability=Durability.MEDIUM)
        def _parse_cfg(ctx: QueryContext) -> dict[str, Any]:
            try:
                user = json.loads(ctx.read_input(cfg_key) or "{}")
            except json.JSONDecodeError:
                user = {}
            return _config._deep_merge(_config.DEFAULTS, user if isinstance(user, dict) else {})
        return self.query(f"cfg:{root.resolve().as_posix()}", _parse_cfg, default_durability=Durability.MEDIUM)
    def _analyze_python_cached(self, rel_key: str, source: str, cfg: dict[str, Any], feed_dig: str) -> list[dict[str, Any]]:
        import fast_core
        sfp = fast_core.python_structural_fingerprint(source)
        skey = (rel_key, sfp, _stable_value_hash(cfg), feed_dig) if sfp else None
        if skey:
            with self._lock:
                if skey in self._struct_diag_cache:
                    self._struct_diag_cache.move_to_end(skey)
                    return list(self._struct_diag_cache[skey])
        res = _run_python_fast_checks(rel_key, source, cfg, self.get_or_parse_cst(rel_key, "python", source))
        if skey:
            with self._lock:
                self._struct_diag_cache[skey] = list(res)
                while len(self._struct_diag_cache) > self.max_heavy_entries:
                    self._struct_diag_cache.popitem(last=False)
        return res
    def analyze_file_fast(self, root: Path, rel_path: str, text: str | None = None) -> list[dict[str, Any]]:
        """Run fast Phase-1 intra-file diagnostics cached via `IncrementalEngine` (<15ms)."""
        import security_feeds
        root_res, rel_key = Path(root).resolve(), _norm_key(rel_path)
        if text is not None:
            self.set_input(rel_key, text, durability=classify_path_durability(rel_key))
        elif not self.has_buffer_overlay(rel_key):
            df = root_res / rel_key
            self.set_input(rel_key, df.read_text(encoding="utf-8", errors="replace") if df.is_file() else "", durability=classify_path_durability(rel_key))
        self._sync_workspace_config(root_res)
        feeds_key = "__repo_guard_feeds_digest__"
        self.set_input(feeds_key, security_feeds.feeds_digest(), durability=Durability.MEDIUM)
        cfg_qkey = f"cfg:{root_res.as_posix()}"
        def _compute(ctx: QueryContext) -> list[dict[str, Any]]:
            feed_dig = ctx.read_input(feeds_key) or ""
            source, cfg = ctx.read_input(rel_key) or "", ctx.call_query(cfg_qkey, default_durability=Durability.MEDIUM)
            if not source.strip():
                return []
            return self._analyze_python_cached(rel_key, source, cfg, feed_dig) if rel_key.endswith(".py") else _run_universal_fast_checks(root_res, rel_key, source, cfg)
        return list(self.query(f"diag:{root_res.as_posix()}:{rel_key}", _compute))
    def stats(self) -> dict[str, Any]:
        """Return cache hits, early cutoffs, recomputes, revisions, and query counts."""
        with self._lock:
            return {"hits": self._hits, "early_cutoffs": self._early_cutoffs, "recomputes": self._recomputes, "revisions": list(self._revisions), "cached_queries": len(self._memos), "heavy_cache_entries": len(self._heavy_cache)}

def _resolve_ws_and_rel(payload: dict[str, Any], default_root: Path) -> tuple[Path, str]:
    inp = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else payload
    raw_ws = payload.get("workspace") or payload.get("root")
    root = Path(str(raw_ws)).resolve() if raw_ws else default_root
    raw_file = str(inp.get("file_path") or inp.get("file") or inp.get("path") or inp.get("target_file") or "")
    if not raw_file:
        return root, ""
    target = Path(raw_file)
    if not target.is_absolute():
        return root, _norm_key(raw_file)
    resolved = target.resolve()
    try:
        rel = resolved.relative_to(root).as_posix()
    except ValueError:
        root, rel = resolved.parent, resolved.name
    return root, rel

class _DaemonHTTPHandler(http.server.BaseHTTPRequestHandler):
    def address_string(self) -> str: return self.client_address[0] if isinstance(self.client_address, tuple) else "unix"
    def log_message(self, format: str, *args: Any) -> None: _ = (format, args)
    def _send_json(self, code: int, body: dict[str, Any]) -> None:
        raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self) -> None:  # noqa: N802
        daemon: ResidentDaemon = getattr(self.server, "daemon_ref")
        self._send_json(*daemon._handle_health()) if self.path.split("?", 1)[0] == "/health" else self._send_json(404, {"ok": False, "error": "Not found"})
    def do_POST(self) -> None:  # noqa: N802
        daemon: ResidentDaemon = getattr(self.server, "daemon_ref")
        if not daemon._check_auth(self.headers):
            return self._send_json(401, {"ok": False, "error": "Unauthorized"})
        length = int(self.headers.get("Content-Length") or "0")
        if length < 0 or length > _MAX_BODY_BYTES:
            return self._send_json(413, {"ok": False, "error": "Payload too large"})
        try:
            payload = json.loads((self.rfile.read(length) if length else b"{}").decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._send_json(400, {"ok": False, "error": "Invalid JSON body"})
        if not isinstance(payload, dict):
            return self._send_json(400, {"ok": False, "error": "JSON object required"})
        self._send_json(*daemon._dispatch_post(self.path.split("?", 1)[0], payload))

if hasattr(socketserver, "UnixStreamServer"):
    class _ThreadingUnixHTTPServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
        daemon_threads = True
else:
    _ThreadingUnixHTTPServer = None  # type: ignore[assignment,misc]

class ResidentDaemon:
    """Localhost HTTP + optional Unix-socket daemon holding warm per-workspace engines."""
    def __init__(self, workspace: Path | str = ".", *, host: str = "127.0.0.1", port: int = 0, unix_socket: Path | str | None = None, session_auth: str | None = None) -> None:
        self.default_workspace, self.host, self.port = Path(workspace).resolve(), host, int(port)
        self.unix_socket, self.session_auth = (Path(unix_socket).resolve() if unix_socket else None), (session_auth or secrets.token_hex(24))
        self._lock, self._engines, self._started_at = threading.RLock(), {}, time.monotonic()
        self._http_server: http.server.ThreadingHTTPServer | None = None
        self._unix_server: Any = None
    def engine_for(self, workspace: Path | str) -> IncrementalEngine:
        """Return (or lazily create) the warm `IncrementalEngine` for `workspace`."""
        with self._lock:
            return self._engines.setdefault(str(Path(workspace).resolve()), IncrementalEngine())
    def _check_auth(self, headers: Any) -> bool:
        direct, bearer = str(headers.get(_AUTH_HDR_PRIMARY) or "").strip(), str(headers.get(_AUTH_HDR_BEARER) or "").strip()
        provided = direct or (bearer[7:].strip() if bearer.lower().startswith("bearer ") else "")
        return bool(provided) and hmac.compare_digest(provided, self.session_auth)
    def _handle_health(self) -> tuple[int, dict[str, Any]]:
        with self._lock:
            ws_stats = {k: v.stats() for k, v in self._engines.items()}
        return 200, {"ok": True, "pid": os.getpid(), "workspaces": len(ws_stats), "uptime_s": round(time.monotonic() - self._started_at, 3), "stats": ws_stats}
    def _handle_pre_tool(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        import agent_runtime
        t0, (root, _) = time.perf_counter(), _resolve_ws_and_rel(payload, self.default_workspace)
        rc, err, out = agent_runtime.evaluate_pre_tool(payload, root, self.engine_for(root)._sync_workspace_config(root))
        return 200, {"ok": True, "exit_code": rc, "stderr": err, "result": out, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    def _handle_post_tool(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        import agent_runtime
        t0, (root, rel) = time.perf_counter(), _resolve_ws_and_rel(payload, self.default_workspace)
        if not rel:
            return 200, {"ok": True, "exit_code": 0, "stderr": "", "result": {"decision": "allow", "findings": []}}
        findings = self.engine_for(root).analyze_file_fast(root, rel, text=payload.get("text") if isinstance(payload.get("text"), str) else None)
        blockers = [f for f in findings if f.get("severity") in ("critical", "high") and f.get("category") in ("security", "ai_guard", "ai_appsec", "malware", "iac", "supply_chain")]
        rc, err = (2, agent_runtime._format_post_tool_blockers(rel, blockers)) if blockers else (0, "")
        out = {"decision": "block", "findings": blockers} if blockers else {"decision": "allow", "findings": findings[:25]}
        return 200, {"ok": True, "exit_code": rc, "stderr": err, "result": out, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    def _handle_analyze_file(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        t0, (root, rel) = time.perf_counter(), _resolve_ws_and_rel(payload, self.default_workspace)
        if not rel:
            return 400, {"ok": False, "error": "Missing 'file' or 'file_path'"}
        eng, opt = self.engine_for(root), payload.get("text") if isinstance(payload.get("text"), str) else None
        return 200, {"ok": True, "file": rel, "findings": eng.analyze_file_fast(root, rel, text=opt), "stats": eng.stats(), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    def _dispatch_post(self, route: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        handler = {"/hook/pre-tool": self._handle_pre_tool, "/hook/post-tool": self._handle_post_tool, "/analyze-file": self._handle_analyze_file}.get(route)
        return handler(payload) if handler is not None else (404, {"ok": False, "error": f"Unknown route: {route}"})
    def start(self, *, background: bool = True) -> tuple[str, int]:
        """Start the localhost HTTP server (and optional Unix socket listener)."""
        self._http_server = http.server.ThreadingHTTPServer((self.host, self.port), _DaemonHTTPHandler)
        setattr(self._http_server, "daemon_ref", self)
        self.port = int(self._http_server.server_address[1])
        if self.unix_socket is not None and _ThreadingUnixHTTPServer is not None and hasattr(socket, "AF_UNIX"):
            self.unix_socket.parent.mkdir(parents=True, exist_ok=True)
            self.unix_socket.unlink(missing_ok=True)
            self._unix_server = _ThreadingUnixHTTPServer(str(self.unix_socket), _DaemonHTTPHandler)
            setattr(self._unix_server, "daemon_ref", self)
            os.chmod(self.unix_socket, 0o600)
            threading.Thread(target=self._unix_server.serve_forever, daemon=True).start()
        if background:
            threading.Thread(target=self._http_server.serve_forever, daemon=True).start()
            return self.host, self.port
        try: self._http_server.serve_forever()
        finally: self.stop()
        return self.host, self.port
    def stop(self) -> None:
        """Stop HTTP/Unix servers, unlink Unix socket, and close workspace stores."""
        had_unix = self._unix_server is not None
        for srv in (self._http_server, self._unix_server):
            if srv is not None:
                srv.shutdown()
                srv.server_close()
        self._http_server = self._unix_server = None
        if had_unix and self.unix_socket is not None:
            self.unix_socket.unlink(missing_ok=True)
        with self._lock:
            for eng in self._engines.values():
                if eng.store is not None: eng.store.close()
            self._engines.clear()
    def __enter__(self) -> ResidentDaemon: self.start(background=True); return self
    def __exit__(self, *_exc: Any) -> None: self.stop()

def cmd_daemon(argv: list[str]) -> int:
    """CLI handler for `repo-guard daemon [workspace] [--port N] [--socket PATH]`."""
    p = argparse.ArgumentParser(prog="repo-guard daemon")
    for flag, kw in (("workspace", {"nargs": "?", "default": "."}), ("--port", {"type": int, "default": 18770}), ("--socket", {"dest": "unix_socket", "default": None}), ("--state-file", {"dest": "state_file", "default": None})):
        p.add_argument(flag, **kw)
    args = p.parse_args(argv)
    daemon = ResidentDaemon(args.workspace, port=args.port, unix_socket=args.unix_socket)
    daemon.engine_for(args.workspace)
    host, port = daemon.start(background=True)
    if args.state_file:
        sf = Path(args.state_file).expanduser().resolve()
        sf.parent.mkdir(parents=True, exist_ok=True)
        sf.write_text(json.dumps({"pid": os.getpid(), "host": host, "port": port, "socket": str(daemon.unix_socket) if daemon.unix_socket else None, "auth": daemon.session_auth}, indent=2) + "\n", encoding="utf-8")
        os.chmod(sf, 0o600)
    sys.stderr.write(f"repo-guard resident daemon listening on http://{host}:{port}\n")
    try:
        while True: time.sleep(1.0)
    except KeyboardInterrupt: daemon.stop()
    return 0
