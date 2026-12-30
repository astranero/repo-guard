#!/usr/bin/env python3
"""mcp_proxy_cli — Live Inline MCP Security Proxy (`repo-guard mcp-proxy`).

Wraps any upstream MCP stdio server command with `McpProvenanceProxy`:
  - Verifies live `tools/list` SHA-256 pins against `.repo-guard/mcp-lock.json`
  - Resets verified tools immediately on `notifications/tools/list_changed`
  - Blocks poisoned tool schemas, undisclosed tools, and tainted-to-privileged calls
  - Synchronizes untrusted-input taint labels into the shared Session IFC SQLite DB
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import json
import os
import select
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import mcp_trust

SECURITY_DENY_CODE = -32003
DEFAULT_IFC_DB = Path(tempfile.gettempdir()) / f"agent-os-airlock-{getattr(os, 'getuid', lambda: 'user')()}" / "ifc-state.sqlite"
_IFC_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT NOT NULL,
    workspace_hash TEXT NOT NULL,
    has_private_data INTEGER NOT NULL DEFAULT 0,
    has_untrusted_input INTEGER NOT NULL DEFAULT 0,
    has_external_egress INTEGER NOT NULL DEFAULT 0,
    private_sources TEXT NOT NULL DEFAULT '[]',
    untrusted_sources TEXT NOT NULL DEFAULT '[]',
    egress_events TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (session_id, workspace_hash)
);
CREATE TABLE IF NOT EXISTS workspace_provenance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_hash TEXT NOT NULL,
    taint_kind TEXT NOT NULL,
    source TEXT NOT NULL,
    content_sha256 TEXT NOT NULL DEFAULT '',
    recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ws_prov ON workspace_provenance (workspace_hash, taint_kind);
CREATE TABLE IF NOT EXISTS declassifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    workspace_hash TEXT NOT NULL,
    reason TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    tool_scope TEXT NOT NULL DEFAULT ''
);
"""
_WS_TAINT_TTL_HOURS = 24


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ws_taint_cutoff() -> str:
    hrs = max(1, int(os.environ.get("AGENT_OS_IFC_WS_TTL_HOURS", str(_WS_TAINT_TTL_HOURS)) or _WS_TAINT_TTL_HOURS))
    dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hrs)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _workspace_hash(root: Path) -> str:
    return hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]


def _open_ifc_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True, mode=stat.S_IRWXU)
    if os.name == "posix":
        with contextlib.suppress(OSError):
            db_path.parent.chmod(stat.S_IRWXU)
    conn = sqlite3.connect(str(db_path), timeout=5.0, isolation_level=None)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript(_IFC_SCHEMA_SQL)
        return conn
    except Exception:
        conn.close()
        raise


def _sync_ifc_from_db(
    db_path: Path | None, session_id: str, root: Path, proxy: mcp_trust.McpProvenanceProxy,
) -> None:
    """Two-way IFC readback: import cross-server session/workspace untrusted taint into `proxy`."""
    if db_path is None or not session_id or not db_path.is_file():
        return
    ws_hash, cutoff = _workspace_hash(root), _ws_taint_cutoff()
    try:
        with contextlib.closing(_open_ifc_db(db_path)) as conn:
            s_row = conn.execute(
                "SELECT has_untrusted_input, untrusted_sources FROM sessions WHERE session_id = ? AND workspace_hash = ?",
                (session_id, ws_hash),
            ).fetchone()
            if s_row and s_row[0]:
                for src in json.loads(s_row[1] or "[]") or ["shared_ifc_session"]:
                    proxy._mark_session_tainted(str(src))
            ws_rows = conn.execute(
                "SELECT DISTINCT source FROM workspace_provenance "
                "WHERE workspace_hash = ? AND taint_kind = 'untrusted' AND recorded_at >= ?",
                (ws_hash, cutoff),
            ).fetchall()
            for r in ws_rows:
                proxy._mark_session_tainted(str(r[0]))
    except (OSError, sqlite3.Error, ValueError):
        return


def _record_ifc_untrusted(db_path: Path | None, session_id: str, root: Path, sources: list[str]) -> None:
    """Persist untrusted-input taint leg + workspace provenance into the shared Session IFC SQLite DB."""
    if db_path is None or not session_id:
        return
    ws_hash, now = _workspace_hash(root), _utc_now()
    with contextlib.closing(_open_ifc_db(db_path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT untrusted_sources FROM sessions WHERE session_id = ? AND workspace_hash = ?", (session_id, ws_hash),
            ).fetchone()
            existing = json.loads(row[0]) if row and row[0] else []
            merged = sorted(set(existing) | set(sources))
            if row is None:
                conn.execute(
                    "INSERT INTO sessions (session_id, workspace_hash, has_untrusted_input, untrusted_sources, updated_at) "
                    "VALUES (?, ?, 1, ?, ?)",
                    (session_id, ws_hash, json.dumps(merged), now),
                )
            else:
                conn.execute(
                    "UPDATE sessions SET has_untrusted_input = 1, untrusted_sources = ?, updated_at = ? "
                    "WHERE session_id = ? AND workspace_hash = ?",
                    (json.dumps(merged), now, session_id, ws_hash),
                )
            for src in sources:
                src_s = str(src)[:160]
                conn.execute(
                    "DELETE FROM workspace_provenance WHERE workspace_hash = ? AND taint_kind = 'untrusted' AND source = ?",
                    (ws_hash, src_s),
                )
                conn.execute(
                    "INSERT INTO workspace_provenance (workspace_hash, taint_kind, source, content_sha256, recorded_at) "
                    "VALUES (?, 'untrusted', ?, '', ?)",
                    (ws_hash, src_s, now),
                )
            conn.execute("COMMIT")
        except Exception:
            if conn.in_transaction:
                with contextlib.suppress(sqlite3.Error):
                    conn.execute("ROLLBACK")
            raise


def _jsonrpc_deny(req_id: Any, reason: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": SECURITY_DENY_CODE, "message": reason}}


def _emit_stdout(obj: dict[str, Any]) -> None:
    try:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        return


class _ByteLineReader:
    """Non-buffering POSIX-select-safe line reader for subprocess stdout pipes."""

    def __init__(self, pipe: Any) -> None:
        self._pipe = pipe
        self._buf = bytearray()
        self.eof = False

    def pop_buffered_line(self) -> str | None:
        nl = self._buf.find(b"\n")
        if nl == -1:
            return None
        line = bytes(self._buf[: nl + 1])
        del self._buf[: nl + 1]
        return line.decode("utf-8", errors="replace")

    def drain_available_lines(self) -> list[str]:
        """Non-blocking read of all currently queued complete lines from the pipe."""
        lines: list[str] = []
        while (line := self.pop_buffered_line()) is not None:
            lines.append(line)
        if os.name != "posix" or self.eof:
            return lines
        while True:
            ready, _, _ = select.select([self._pipe], [], [], 0.0)
            if not ready:
                break
            chunk = os.read(self._pipe.fileno(), 4096)
            if not chunk:
                self.eof = True
                break
            self._buf.extend(chunk)
            while (line := self.pop_buffered_line()) is not None:
                lines.append(line)
        return lines

    def _read_chunk(self, deadline: float) -> bytes | None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        if os.name == "posix":
            ready, _, _ = select.select([self._pipe], [], [], remaining)
            if not ready:
                return None
        return os.read(self._pipe.fileno(), 4096)

    def _flush_eof_buf(self) -> str | None:
        self.eof = True
        if not self._buf:
            return None
        rest = bytes(self._buf)
        self._buf.clear()
        return rest.decode("utf-8", errors="replace")

    def readline(self, deadline: float) -> str | None:
        while True:
            if (line := self.pop_buffered_line()) is not None:
                return line
            if self.eof:
                return None
            chunk = self._read_chunk(deadline)
            if chunk is None:
                return None
            if not chunk:
                return self._flush_eof_buf()
            self._buf.extend(chunk)


@dataclass(frozen=True)
class ProxyConfig:
    """Runtime options for one inline stdio MCP proxy session."""

    root: Path
    server_id: str
    strict_pinning: bool = True
    ifc_db: Path | None = None
    session_id: str = ""
    timeout: float = 15.0


def _parse_json_dict(raw: str) -> dict[str, Any] | None:
    line = raw.strip()
    if not line:
        return None
    try:
        msg = json.loads(line)
    except json.JSONDecodeError:
        return None
    return msg if isinstance(msg, dict) else None


def _dispatch_server_msg(
    msg: dict[str, Any],
    proxy: mcp_trust.McpProvenanceProxy,
    cfg: ProxyConfig,
) -> None:
    decision = proxy.handle_server_message(msg)
    if decision["tainted"]:
        _record_ifc_untrusted(cfg.ifc_db, cfg.session_id, cfg.root, proxy.taint_sources)
    if decision["allowed"] and decision["message"] is not None:
        _emit_stdout(decision["message"])
    elif msg.get("id") is not None:
        _emit_stdout(_jsonrpc_deny(msg.get("id"), decision["blocked_reason"]))


def _drain_until_response(
    reader: _ByteLineReader,
    proxy: mcp_trust.McpProvenanceProxy,
    expected_id: Any,
    cfg: ProxyConfig,
) -> None:
    """Read upstream stdout notifications/responses until `expected_id` arrives."""
    deadline = time.monotonic() + cfg.timeout
    while True:
        raw = reader.readline(deadline)
        if raw is None:
            _emit_stdout(_jsonrpc_deny(expected_id, "Upstream MCP server timed out or closed stdout"))
            return
        msg = _parse_json_dict(raw)
        if msg is None:
            continue
        _dispatch_server_msg(msg, proxy, cfg)
        if msg.get("id") == expected_id:
            return


def _drain_unsolicited_server_messages(
    reader: _ByteLineReader, proxy: mcp_trust.McpProvenanceProxy, cfg: ProxyConfig,
) -> None:
    """Process any queued upstream notifications (e.g. `notifications/tools/list_changed`) immediately."""
    for raw in reader.drain_available_lines():
        msg = _parse_json_dict(raw)
        if msg is not None:
            _dispatch_server_msg(msg, proxy, cfg)


def _forward_client_message(
    msg: dict[str, Any],
    proc: subprocess.Popen[bytes],
    reader: _ByteLineReader,
    proxy: mcp_trust.McpProvenanceProxy,
    cfg: ProxyConfig,
) -> None:
    _drain_unsolicited_server_messages(reader, proxy, cfg)
    _sync_ifc_from_db(cfg.ifc_db, cfg.session_id, cfg.root, proxy)
    decision = proxy.handle_client_request(msg)
    req_id = msg.get("id")
    if not decision["allowed"] or decision["message"] is None:
        if req_id is not None:
            _emit_stdout(_jsonrpc_deny(req_id, decision["blocked_reason"]))
        return
    if proc.stdin is None:
        return
    try:
        proc.stdin.write((json.dumps(decision["message"]) + "\n").encode("utf-8"))
        proc.stdin.flush()
    except BrokenPipeError:
        if req_id is not None:
            _emit_stdout(_jsonrpc_deny(req_id, "Upstream MCP server closed stdin"))
        return
    if req_id is not None:
        _drain_until_response(reader, proxy, req_id, cfg)


def _drain_client_chunk(
    stdin_fd: int, client_reader: _ByteLineReader, proc: subprocess.Popen[bytes],
    reader: _ByteLineReader, proxy: mcp_trust.McpProvenanceProxy, cfg: ProxyConfig,
) -> bool:
    """Read one chunk from client stdin and dispatch complete lines; return False on EOF."""
    chunk = os.read(stdin_fd, 4096)
    if not chunk:
        return False
    client_reader._buf.extend(chunk)
    while (raw := client_reader.pop_buffered_line()) is not None:
        if (msg := _parse_json_dict(raw)) is not None:
            _forward_client_message(msg, proc, reader, proxy, cfg)
    return True


def _pump_non_posix(
    proc: subprocess.Popen[bytes], reader: _ByteLineReader, proxy: mcp_trust.McpProvenanceProxy, cfg: ProxyConfig,
) -> None:
    while raw := sys.stdin.readline():
        if (msg := _parse_json_dict(raw)) is not None:
            _forward_client_message(msg, proc, reader, proxy, cfg)


def _pump_bidirectional(
    proc: subprocess.Popen[bytes], reader: _ByteLineReader, proxy: mcp_trust.McpProvenanceProxy, cfg: ProxyConfig,
) -> None:
    """Multiplex client stdin and unsolicited upstream stdout notifications concurrently."""
    if os.name != "posix" or proc.stdout is None:
        _pump_non_posix(proc, reader, proxy, cfg)
        return
    client_reader = _ByteLineReader(sys.stdin.buffer)
    stdin_fd, stdout_fd = sys.stdin.fileno(), proc.stdout.fileno()
    while True:
        watch = [stdin_fd] if reader.eof else [stdin_fd, stdout_fd]
        ready, _, _ = select.select(watch, [], [], 0.25)
        if stdout_fd in ready:
            _drain_unsolicited_server_messages(reader, proxy, cfg)
        if stdin_fd in ready and not _drain_client_chunk(stdin_fd, client_reader, proc, reader, proxy, cfg):
            break
        if proc.poll() is not None and (reader.eof or not ready):
            _drain_unsolicited_server_messages(reader, proxy, cfg)
            break


def run_mcp_proxy(upstream_cmd: list[str], cfg: ProxyConfig) -> int:
    """Run the inline stdio MCP security proxy wrapping `upstream_cmd`."""
    if not upstream_cmd:
        sys.stderr.write("Error: missing upstream MCP server command after `--`\n")
        return 2
    proxy = mcp_trust.McpProvenanceProxy(cfg.root, cfg.server_id, strict_pinning=cfg.strict_pinning)
    proc = subprocess.Popen(
        upstream_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr, bufsize=0,
    )
    reader = _ByteLineReader(proc.stdout)
    try:
        _pump_bidirectional(proc, reader, proxy, cfg)
    finally:
        for stream in (proc.stdin, proc.stdout):
            if stream is not None:
                with contextlib.suppress(OSError):
                    stream.close()
        proc.terminate()
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=1.0)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="repo-guard mcp-proxy", description="Inline MCP JSON-RPC 2.0 security proxy.")
    p.add_argument("--server-id", required=True, help="Logical server ID matching `.repo-guard/mcp-lock.json`")
    p.add_argument("--root", type=Path, default=Path("."), help="Workspace root containing MCP lockfile")
    p.add_argument("--ifc-db", type=Path, default=None, help="Optional shared Session IFC SQLite DB path")
    p.add_argument("--session-id", default="", help="Session ID for shared IFC taint tracking")
    p.add_argument("--allow-unpinned", action="store_true", help="Allow servers without lockfile pins (still blocks poisoning/taint)")
    p.add_argument("--timeout", type=float, default=15.0, help="Per-request upstream timeout in seconds")
    p.add_argument("upstream", nargs=argparse.REMAINDER, help="Upstream MCP server command after `--`")
    return p


def cmd_mcp_proxy(argv: list[str] | None = None) -> int:
    """CLI handler for `repo-guard mcp-proxy`."""
    args = _build_parser().parse_args(argv)
    cmd = list(args.upstream or [])
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    ifc_env = os.environ.get("AGENT_OS_IFC_DB", "").strip()
    sess_env = os.environ.get("AGENT_OS_AIRLOCK_SESSION", "").strip()
    session_id = args.session_id or sess_env
    ifc_db = args.ifc_db or (Path(ifc_env) if ifc_env else (DEFAULT_IFC_DB if session_id else None))
    return run_mcp_proxy(
        cmd,
        ProxyConfig(
            root=args.root.resolve(),
            server_id=args.server_id,
            strict_pinning=not args.allow_unpinned,
            ifc_db=ifc_db,
            session_id=session_id,
            timeout=args.timeout,
        ),
    )


if __name__ == "__main__":
    raise SystemExit(cmd_mcp_proxy())
