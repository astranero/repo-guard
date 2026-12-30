#!/usr/bin/env python3
"""
jit_context — ARISE Intra-Procedural AST Def-Use Slicer & Commit-Gated RepoMem SQLite Memory.

Cuts agent token burn by serving statement-level backward/forward def-use slices instead of
entire files, paired with lightweight SQLite episodic commit memory strictly gated at >=50
commits (preventing sparse-history localization regression).
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import math
import re
import sqlite3
import subprocess
import time
from collections import Counter
from pathlib import Path
from typing import Any

MIN_COMMITS_FOR_REPOMEM = 50
_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_STOP_TOKENS = frozenset({"the", "and", "for", "with", "from", "that", "this", "into", "add", "update"})


def _safe_inside(root: Path, rel_file: str) -> Path:
    base = root.resolve()
    cand = (base / rel_file.lstrip("/")).resolve()
    if not cand.is_relative_to(base):
        raise PermissionError("Path traversal outside repository root is forbidden")
    return cand


def _estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def _stmt_defs_uses(stmt: ast.AST) -> tuple[set[str], set[str]]:
    defs: set[str] = set()
    uses: set[str] = set()
    for node in ast.walk(stmt):
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store):
                defs.add(node.id)
            else:
                uses.add(node.id)
        elif isinstance(node, ast.arg):
            defs.add(node.arg)
    return defs, uses


def _find_enclosing_py_fn(tree: ast.AST, target_line: int) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    best: ast.FunctionDef | ast.AsyncFunctionDef | None = None
    best_span = 10**9
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        start = int(getattr(node, "lineno", 0))
        end = int(getattr(node, "end_lineno", start))
        if start <= target_line <= end and (end - start) < best_span:
            best, best_span = node, end - start
    return best


def _find_target_stmt_idx(
    stmt_info: list[tuple[int, int, set[str], set[str]]], target_line: int,
) -> tuple[int, set[int], set[str]]:
    for idx, (lo, hi, defs, uses) in enumerate(stmt_info):
        if lo <= target_line <= hi:
            return idx, set(range(lo, hi + 1)), defs | uses
    return len(stmt_info) - 1, {target_line}, set()


def _import_lines_for_vars(tree: ast.Module, needed_vars: set[str]) -> set[int]:
    out: set[int] = set()
    for node in tree.body:
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        aliases = {a.asname or a.name.split(".")[0] for a in node.names}
        if aliases & needed_vars:
            lo = int(getattr(node, "lineno", 0))
            out.update(range(lo, int(getattr(node, "end_lineno", lo)) + 1))
    return out


_COMPOUND_STMTS = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)


def _header_defs_uses(stmt: ast.AST) -> tuple[set[str], set[str]]:
    defs, uses = set(), set()
    for field in ("test", "iter", "target", "items"):
        sub = getattr(stmt, field, None)
        if isinstance(sub, ast.AST):
            d, u = _stmt_defs_uses(sub)
            defs |= d
            uses |= u
        elif isinstance(sub, list):
            for item in sub:
                if isinstance(item, ast.AST):
                    d, u = _stmt_defs_uses(item)
                    defs |= d
                    uses |= u
    return defs, uses


def _flatten_compound(stmt: ast.stmt, lo: int) -> list[tuple[int, int, set[str], set[str]]]:
    hd, hu = _header_defs_uses(stmt)
    out: list[tuple[int, int, set[str], set[str]]] = [(lo, lo, hd, hu)]
    for attr in ("body", "orelse", "finalbody"):
        if sub_body := getattr(stmt, attr, None):
            out.extend(_flatten_stmts(sub_body))
    for handler in getattr(stmt, "handlers", ()) or ():
        hlo = int(getattr(handler, "lineno", lo))
        hdefs = {handler.name} if getattr(handler, "name", None) else set()
        out.append((hlo, hlo, hdefs, set()))
        out.extend(_flatten_stmts(handler.body))
    return out


def _flatten_stmts(body: list[ast.stmt]) -> list[tuple[int, int, set[str], set[str]]]:
    out: list[tuple[int, int, set[str], set[str]]] = []
    for s in body:
        lo = int(getattr(s, "lineno", 0))
        hi = int(getattr(s, "end_lineno", lo))
        if isinstance(s, _COMPOUND_STMTS):
            out.extend(_flatten_compound(s, lo))
        else:
            out.append((lo, hi, *_stmt_defs_uses(s)))
    return out


def _collect_py_slice_lines(
    tree: ast.Module, fn: ast.FunctionDef | ast.AsyncFunctionDef, target_line: int, target_var: str,
) -> set[int]:
    stmt_info = _flatten_stmts(fn.body)
    target_idx, kept_lines, needed_vars = _find_target_stmt_idx(stmt_info, target_line)
    kept_lines.add(int(fn.lineno))
    if target_var:
        needed_vars.add(target_var)
    for lo, hi, defs, uses in reversed(stmt_info[: max(0, target_idx)]):
        if defs & needed_vars:
            kept_lines.update(range(lo, hi + 1))
            needed_vars |= uses
    if 0 <= target_idx < len(stmt_info):
        target_defs = stmt_info[target_idx][2]
        for lo, hi, _defs, uses in stmt_info[target_idx + 1:]:
            if target_defs and (uses & target_defs):
                kept_lines.update(range(lo, hi + 1))
    return kept_lines | _import_lines_for_vars(tree, needed_vars)


def _fallback_window_lines(lines: list[str], target_line: int, radius: int = 8) -> set[int]:
    lo = max(1, target_line - radius)
    hi = min(len(lines), target_line + radius)
    return set(range(lo, hi + 1))


def extract_def_use_slice(
    root: Path | str,
    rel_file: str,
    target_line: int,
    *,
    target_var: str = "",
) -> dict[str, Any]:
    """Extract an ARISE statement-level AST def-use slice for `rel_file:target_line`."""
    root_path = Path(root).expanduser().resolve()
    target = _safe_inside(root_path, rel_file)
    if not target.is_file():
        return {"ok": False, "error": f"File not found: {rel_file}", "slice_code": ""}

    source = target.read_text(encoding="utf-8", errors="replace")
    lines = source.splitlines()
    kept_lines: set[int] = set()
    method = "window_fallback"
    enclosing_fn = ""

    if target.suffix.lower() == ".py":
        try:
            tree = ast.parse(source)
        except SyntaxError:
            tree = None
        if tree is not None:
            fn = _find_enclosing_py_fn(tree, target_line)
            if fn is not None:
                enclosing_fn = fn.name
                kept_lines = _collect_py_slice_lines(tree, fn, target_line, target_var)
                method = "ast_def_use"

    if not kept_lines:
        kept_lines = _fallback_window_lines(lines, target_line)

    sorted_lns = sorted(ln for ln in kept_lines if 1 <= ln <= len(lines))
    slice_code = "\n".join(f"{ln:4d} | {lines[ln - 1]}" for ln in sorted_lns)
    full_tok = _estimate_tokens(source)
    slice_tok = _estimate_tokens(slice_code)
    reduction = round(max(0.0, (1.0 - slice_tok / max(1, full_tok)) * 100.0), 1)
    return {
        "ok": True,
        "file": target.relative_to(root_path).as_posix(),
        "target_line": target_line,
        "enclosing_function": enclosing_fn,
        "method": method,
        "slice_lines": sorted_lns,
        "slice_code": slice_code,
        "full_file_lines": len(lines),
        "full_file_tokens_est": full_tok,
        "slice_tokens_est": slice_tok,
        "token_reduction_pct": reduction,
    }


def _git_commit_count(root: Path) -> int:
    try:
        proc = subprocess.run(
            ["git", "rev-list", "--count", "HEAD"],
            cwd=str(root), capture_output=True, text=True, timeout=5, check=False,
        )
        return int(proc.stdout.strip()) if proc.returncode == 0 else 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def _git_head_sha(root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root), capture_output=True, text=True, timeout=5, check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _parse_git_episodes(root: Path, max_commits: int = 300) -> list[tuple[str, str, list[str]]]:
    try:
        proc = subprocess.run(
            ["git", "log", f"-n{max_commits}", "--name-only", "--pretty=format:COMMIT:%H%x1f%s"],
            cwd=str(root), capture_output=True, text=True, timeout=15, errors="replace", check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    episodes: list[tuple[str, str, list[str]]] = []
    cur_sha, cur_msg, cur_files = "", "", []
    for raw in proc.stdout.splitlines():
        line = raw.strip()
        if line.startswith("COMMIT:"):
            if cur_sha:
                episodes.append((cur_sha, cur_msg, cur_files))
            parts = line[7:].split("\x1f", 1)
            cur_sha = parts[0]
            cur_msg = parts[1] if len(parts) > 1 else ""
            cur_files = []
        elif line and cur_sha:
            cur_files.append(line)
    if cur_sha:
        episodes.append((cur_sha, cur_msg, cur_files))
    return episodes


def _repomem_db_path(root: Path) -> Path:
    import security_feeds
    repo_hash = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return security_feeds.cache_root() / "repomem" / f"{repo_hash}.sqlite"


def _open_repomem_sqlite(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn
    except Exception:
        conn.close()
        raise


def _ensure_repomem_db(root: Path, head_sha: str, max_commits: int = 300) -> Path:
    db_path = _repomem_db_path(root)
    with contextlib.closing(_open_repomem_sqlite(db_path)) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS episodes (sha TEXT, msg TEXT, file TEXT)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ep_file ON episodes(file)")
        row = conn.execute("SELECT v FROM meta WHERE k = ?", ("head_sha",)).fetchone()
        if row and row[0] == head_sha:
            return db_path
        episodes = _parse_git_episodes(root, max_commits=max_commits)
        conn.execute("DELETE FROM episodes")
        rows = [(sha, msg, f) for sha, msg, files in episodes for f in files]
        conn.executemany("INSERT INTO episodes (sha, msg, file) VALUES (?, ?, ?)", rows)
        conn.execute("INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)", ("head_sha", head_sha))
        conn.commit()
    return db_path


def _tokenize_query(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text) if t.lower() not in _STOP_TOKENS}


def query_repomem(
    root: Path | str,
    query: str,
    *,
    top_k: int = 5,
    min_commits: int = MIN_COMMITS_FOR_REPOMEM,
) -> dict[str, Any]:
    """Query RepoMem SQLite commit memory, hard-gated at `min_commits >= 50`."""
    t0 = time.monotonic()
    root_path = Path(root).expanduser().resolve()
    commit_count = _git_commit_count(root_path)
    if commit_count < min_commits:
        return {
            "enabled": False,
            "gated_disabled": True,
            "commit_count": commit_count,
            "min_commits": min_commits,
            "reason": f"Sparse commit history ({commit_count} < {min_commits}); RepoMem auto-disabled.",
            "matches": [],
            "lookup_ms": round((time.monotonic() - t0) * 1000.0, 2),
        }

    head_sha = _git_head_sha(root_path)
    db_path = _ensure_repomem_db(root_path, head_sha)
    q_tokens = _tokenize_query(query)
    scores: Counter[str] = Counter()
    recent_msgs: dict[str, list[str]] = {}
    with contextlib.closing(_open_repomem_sqlite(db_path)) as conn:
        for msg, fpath in conn.execute("SELECT msg, file FROM episodes"):
            tokens = _tokenize_query(f"{msg} {fpath}")
            overlap = len(q_tokens & tokens)
            if overlap > 0:
                scores[fpath] += overlap
                lst = recent_msgs.setdefault(fpath, [])
                if len(lst) < 3 and msg not in lst:
                    lst.append(msg)

    matches = [
        {"file": fpath, "score": sc, "recent_commits": recent_msgs.get(fpath, [])}
        for fpath, sc in scores.most_common(max(1, int(top_k)))
    ]
    return {
        "enabled": True,
        "gated_disabled": False,
        "commit_count": commit_count,
        "min_commits": min_commits,
        "matches": matches,
        "lookup_ms": round((time.monotonic() - t0) * 1000.0, 2),
    }
