#!/usr/bin/env python3
"""
lsp_server — Unified Zero-Dependency Stdio LSP 3.17 Server for repo-guard.

Enforces five strict protocol invariants:
  1. Strict Buffer Ownership via `IncrementalEngine` overlays (`didOpen`/`didChange`/`didClose`)
  2. UTF-16 / UTF-8 Position Encoding Negotiation with surrogate-pair safe clamping
  3. Incremental Sync (`TextDocumentSyncKind = 2`) & monotonic version validation
  4. Dual Pull (`textDocument/diagnostic`) & Push (`textDocument/publishDiagnostics`) diagnostics
  5. Markdown Hover (CWE/OWASP/remediation) & deterministic QuickFix `WorkspaceEdit` CodeActions
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import difflib
import hashlib
import json
import sys
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any, BinaryIO, Callable

from query_engine import IncrementalEngine
from sarif_reporter import get_tool_version

MAX_CONTENT_LENGTH = 32 * 1024 * 1024
TEXT_DOCUMENT_SYNC_INCREMENTAL = 2
_SEVERITY_TO_LSP: dict[str, int] = {"critical": 1, "high": 1, "medium": 2, "low": 3, "info": 4}


class LspFramingError(ValueError):
    """Raised when an incoming LSP JSON-RPC frame violates header or size limits."""


def _log(message: str) -> None:
    sys.stderr.write(f"[repo-guard-lsp] {message}\n")
    sys.stderr.flush()


def _read_exact(stream: BinaryIO, length: int) -> bytes:
    chunks: list[bytes] = []
    remaining = length
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            raise LspFramingError(f"Unexpected EOF reading LSP body ({remaining} bytes left)")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _read_headers(stream: BinaryIO) -> dict[str, str] | None:
    headers: dict[str, str] = {}
    while True:
        raw = stream.readline(8192)
        if not raw:
            if not headers:
                return None
            raise LspFramingError("Unexpected EOF inside LSP headers")
        if raw in (b"\r\n", b"\n"):
            return headers
        if b":" not in raw:
            raise LspFramingError(f"Malformed LSP header line: {raw!r}")
        name, val = raw.decode("ascii", errors="replace").split(":", 1)
        headers[name.strip().lower()] = val.strip()


def read_lsp_message(stream: BinaryIO) -> dict[str, Any] | None:
    """Read one `Content-Length`-framed JSON-RPC 2.0 message with a 32 MiB ceiling."""
    headers = _read_headers(stream)
    if headers is None:
        return None
    raw_len = headers.get("content-length")
    if raw_len is None:
        raise LspFramingError("Missing Content-Length header")
    try:
        length = int(raw_len)
    except ValueError as exc:
        raise LspFramingError(f"Invalid Content-Length header: {raw_len!r}") from exc
    if length < 0 or length > MAX_CONTENT_LENGTH:
        raise LspFramingError(f"Content-Length {length} exceeds allowed bounds [0, {MAX_CONTENT_LENGTH}]")
    body = _read_exact(stream, length)
    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LspFramingError(f"Invalid JSON-RPC payload: {exc}") from exc
    if not isinstance(parsed, dict):
        raise LspFramingError("JSON-RPC message must be a JSON object")
    return parsed


def write_lsp_message(stream: BinaryIO, payload: dict[str, Any]) -> None:
    """Write one `Content-Length`-framed JSON-RPC 2.0 message to `stream`."""
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    stream.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii"))
    stream.write(body)
    stream.flush()


def utf16_col_to_char_idx(line: str, col: int) -> int:
    """Convert a UTF-16 code-unit column into a clamped Python str index."""
    if col <= 0:
        return 0
    units = 0
    for idx, ch in enumerate(line):
        width = 2 if ord(ch) > 0xFFFF else 1
        if units >= col or units + width > col:
            return idx
        units += width
    return len(line)


def char_idx_to_utf16_col(line: str, idx: int) -> int:
    """Convert a Python str character index into a UTF-16 code-unit column."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in line[:max(0, min(int(idx), len(line)))])


def utf8_col_to_char_idx(line: str, col: int) -> int:
    """Convert a UTF-8 byte-offset column into a clamped Python str index."""
    if col <= 0:
        return 0
    byte_pos = 0
    for idx, ch in enumerate(line):
        width = len(ch.encode("utf-8"))
        if byte_pos >= col or byte_pos + width > col:
            return idx
        byte_pos += width
    return len(line)


def char_idx_to_utf8_col(line: str, idx: int) -> int:
    """Convert a Python str character index into a UTF-8 byte-offset column."""
    return len(line[:max(0, min(int(idx), len(line)))].encode("utf-8"))


def _col_to_char_idx(line: str, col: int, encoding: str) -> int:
    return utf8_col_to_char_idx(line, col) if encoding == "utf-8" else utf16_col_to_char_idx(line, col)


def _char_idx_to_col(line: str, idx: int, encoding: str) -> int:
    return char_idx_to_utf8_col(line, idx) if encoding == "utf-8" else char_idx_to_utf16_col(line, idx)


def _position_to_offset(text: str, line: int, col: int, encoding: str) -> int:
    if line < 0:
        return 0
    lines = text.splitlines(keepends=True)
    if line >= len(lines):
        return len(text)
    return sum(len(p) for p in lines[:line]) + _col_to_char_idx(lines[line].rstrip("\r\n"), col, encoding)


def apply_content_changes(text: str, changes: list[dict[str, Any]], encoding: str = "utf-16") -> str:
    """Apply batched LSP `contentChanges` sequentially (incremental or full-doc)."""
    current = text
    for change in changes:
        new_text, rng = str(change.get("text", "")), change.get("range")
        if not isinstance(rng, dict):
            current = new_text
            continue
        start, end = rng.get("start", {}), rng.get("end", {})
        s_off = _position_to_offset(current, int(start.get("line", 0)), int(start.get("character", 0)), encoding)
        e_off = _position_to_offset(current, int(end.get("line", 0)), int(end.get("character", 0)), encoding)
        current = current[:s_off] + new_text + current[max(s_off, e_off):]
    return current


def uri_to_path(uri: str) -> Path:
    """Convert a `file://` URI (or raw filesystem path) into a resolved `Path`."""
    if not uri.startswith("file://"):
        return Path(uri).resolve()
    raw_path = urllib.parse.unquote(urllib.parse.urlparse(uri).path)
    if len(raw_path) >= 3 and raw_path[0] == "/" and raw_path[2] == ":":
        raw_path = raw_path[1:]
    return Path(raw_path).resolve()


def path_to_uri(path: Path) -> str:
    """Convert a local `Path` to a canonical `file://` URI."""
    return path.resolve().as_uri()


def _line_end_position(old_lines: list[str], end_idx: int, encoding: str) -> dict[str, int]:
    if end_idx < len(old_lines):
        return {"line": end_idx, "character": 0}
    if old_lines and not old_lines[-1].endswith(("\n", "\r")):
        last = old_lines[-1]
        return {"line": len(old_lines) - 1, "character": _char_idx_to_col(last, len(last), encoding)}
    return {"line": len(old_lines), "character": 0}


def _build_text_edits(old_text: str, new_text: str, encoding: str) -> list[dict[str, Any]]:
    old_lines, new_lines = old_text.splitlines(keepends=True), new_text.splitlines(keepends=True)
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    return [
        {"range": {"start": {"line": i1, "character": 0}, "end": _line_end_position(old_lines, i2, encoding)}, "newText": "".join(new_lines[j1:j2])}
        for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != "equal"
    ]


def _fstr(mapping: dict[str, Any], key: str, default: str = "") -> str:
    val = mapping.get(key)
    return str(val) if val else default


def _diagnostic_code(finding: dict[str, Any]) -> str:
    for key in ("rule_id", "cwe", "category"):
        if finding.get(key):
            return str(finding[key])
    return "repo-guard"


def _finding_to_lsp_diagnostic(finding: dict[str, Any], lines: list[str], encoding: str) -> dict[str, Any]:
    raw_line = int(finding.get("line", 1) or 1)
    line_idx = min(max(0, raw_line - 1), max(0, len(lines) - 1)) if lines else 0
    line_text = lines[line_idx] if lines else ""
    start_char = len(line_text) - len(line_text.lstrip()) if line_text.strip() else 0
    sev_name = _fstr(finding, "severity", "medium").lower()
    meta = {k: _fstr(finding, k) for k in ("category", "cwe", "owasp", "remediation", "rule_id", "file")}
    meta.update({"line": raw_line, "severity": sev_name})
    return {
        "range": {
            "start": {"line": line_idx, "character": _char_idx_to_col(line_text, start_char, encoding)},
            "end": {"line": line_idx, "character": _char_idx_to_col(line_text, len(line_text), encoding)},
        },
        "severity": _SEVERITY_TO_LSP.get(sev_name, 2), "code": _diagnostic_code(finding),
        "source": "repo-guard", "message": _fstr(finding, "message"), "data": meta,
    }


def _diagnostics_result_id(items: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(items, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def _format_hover_item(diag: dict[str, Any]) -> str:
    meta = diag.get("data", {})
    rule = _fstr(meta, "rule_id") or _fstr(diag, "code", "repo-guard")
    parts = [f"### `{rule}` ({_fstr(meta, 'severity', 'medium').upper()})", "", _fstr(diag, "message")]
    badges = [meta[k] for k in ("cwe", "owasp") if meta.get(k)]
    if badges:
        parts.extend(["", "**Standard:** " + " · ".join(f"`{b}`" for b in badges)])
    rem = _fstr(meta, "remediation").strip()
    if rem:
        parts.extend(["", f"**Remediation:** {rem}"])
    return "\n".join(parts)


def _ranges_overlap(req_range: dict[str, Any], diag_range: dict[str, Any]) -> bool:
    r_s, d_s = int(req_range.get("start", {}).get("line", 0)), int(diag_range.get("start", {}).get("line", 0))
    r_e, d_e = int(req_range.get("end", {}).get("line", r_s)), int(diag_range.get("end", {}).get("line", d_s))
    return not (d_e < r_s or d_s > r_e)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def _preview_codemod_on_buffer(
    root: Path, abs_path: Path, rel_path: str, live_text: str, finding: dict[str, Any],
) -> dict[str, Any]:
    import autofix_codemods

    if abs_path.is_file():
        try:
            if abs_path.read_text(encoding="utf-8", errors="replace") == live_text:
                return autofix_codemods.compute_codemod_preview(root, abs_path, rel_path, finding, _sha256_text)
        except OSError:
            pass
    with tempfile.TemporaryDirectory(prefix="rg-lsp-") as tmp_dir:
        staged = Path(tmp_dir) / (abs_path.name or Path(rel_path).name or "buffer.py")
        staged.write_text(live_text, encoding="utf-8")
        return autofix_codemods.compute_codemod_preview(root, staged, rel_path, finding, _sha256_text)


@dataclasses.dataclass
class OpenDocument:
    """Server-owned state for one open LSP text document."""

    uri: str
    abs_path: Path
    rel_path: str
    language_id: str
    version: int
    text: str
    diagnostics: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    result_id: str = ""


class LspServer:
    """In-memory and stdio LSP 3.17 server backed by `IncrementalEngine`."""

    def __init__(
        self, root: Path | str = ".", *, engine: IncrementalEngine | None = None,
        emit_fn: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.root, self.engine, self.position_encoding = Path(root).resolve(), engine or IncrementalEngine(), "utf-16"
        self._documents: dict[str, OpenDocument] = {}
        self._emit_fn, self._notifications = emit_fn, []
        self._shutdown_requested = self._exited = False

    def drain_notifications(self) -> list[dict[str, Any]]:
        """Return and clear buffered server-to-client notifications."""
        out = list(self._notifications)
        self._notifications.clear()
        return out

    def _emit_notification(self, method: str, params: dict[str, Any]) -> None:
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        self._notifications.append(msg)
        if self._emit_fn is not None:
            self._emit_fn(msg)

    def _rel_path_for_uri(self, uri: str) -> tuple[Path, str]:
        abs_path = uri_to_path(uri)
        try:
            rel = abs_path.relative_to(self.root).as_posix()
        except ValueError:
            rel = abs_path.as_posix()
        return abs_path, rel

    def _compute_diagnostics(self, uri: str) -> tuple[list[dict[str, Any]], str, int | None]:
        doc = self._documents.get(uri)
        if doc is not None:
            findings = self.engine.analyze_file_fast(self.root, doc.rel_path)
            items = [_finding_to_lsp_diagnostic(f, doc.text.splitlines(), self.position_encoding) for f in findings]
            doc.diagnostics, doc.result_id = items, _diagnostics_result_id(items)
            return items, doc.result_id, doc.version
        abs_path, rel = self._rel_path_for_uri(uri)
        disk_text = abs_path.read_text(encoding="utf-8", errors="replace") if abs_path.is_file() else ""
        findings = self.engine.analyze_file_fast(self.root, rel, text=disk_text)
        items = [_finding_to_lsp_diagnostic(f, disk_text.splitlines(), self.position_encoding) for f in findings]
        return items, _diagnostics_result_id(items), None

    def _publish_diagnostics(self, uri: str) -> None:
        items, _, version = self._compute_diagnostics(uri)
        params: dict[str, Any] = {"uri": uri, "diagnostics": items}
        if version is not None:
            params["version"] = version
        self._emit_notification("textDocument/publishDiagnostics", params)

    def _handle_initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        root_uri = params.get("rootUri")
        if isinstance(root_uri, str) and root_uri:
            self.root = uri_to_path(root_uri)
        elif isinstance(params.get("rootPath"), str) and params["rootPath"]:
            self.root = Path(params["rootPath"]).resolve()
        encodings = params.get("capabilities", {}).get("general", {}).get("positionEncodings", [])
        self.position_encoding = "utf-8" if isinstance(encodings, list) and "utf-8" in encodings else "utf-16"
        return {
            "capabilities": {
                "positionEncoding": self.position_encoding,
                "textDocumentSync": {"openClose": True, "change": TEXT_DOCUMENT_SYNC_INCREMENTAL, "save": {"includeText": False}},
                "diagnosticProvider": {"identifier": "repo-guard", "interFileDependencies": False, "workspaceDiagnostics": False},
                "hoverProvider": True,
                "codeActionProvider": {"codeActionKinds": ["quickfix"]},
            },
            "serverInfo": {"name": "repo-guard-lsp", "version": get_tool_version()},
        }

    def _handle_did_open(self, params: dict[str, Any]) -> None:
        td = params.get("textDocument", {})
        uri = str(td.get("uri", ""))
        if not uri:
            return
        abs_path, rel = self._rel_path_for_uri(uri)
        text, version = str(td.get("text", "")), int(td.get("version", 0))
        self._documents[uri] = OpenDocument(uri, abs_path, rel, str(td.get("languageId", "")), version, text)
        self.engine.set_buffer_overlay(rel, text, version)
        self._publish_diagnostics(uri)

    def _handle_did_change(self, params: dict[str, Any]) -> None:
        td = params.get("textDocument", {})
        uri = str(td.get("uri", ""))
        doc = self._documents.get(uri)
        if doc is None:
            return
        new_ver = td.get("version")
        if not isinstance(new_ver, int) or new_ver <= doc.version:
            _log(f"Ignoring stale didChange for {uri}: version {new_ver} <= {doc.version}")
            return
        doc.text = apply_content_changes(doc.text, params.get("contentChanges", []), encoding=self.position_encoding)
        doc.version = new_ver
        self.engine.set_buffer_overlay(doc.rel_path, doc.text, new_ver)
        self._publish_diagnostics(uri)

    def _handle_did_close(self, params: dict[str, Any]) -> None:
        uri = str(params.get("textDocument", {}).get("uri", ""))
        doc = self._documents.pop(uri, None)
        if doc is not None:
            self.engine.clear_buffer_overlay(doc.rel_path)
        if uri:
            self._emit_notification("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": []})

    def _handle_did_save(self, params: dict[str, Any]) -> None:
        uri = str(params.get("textDocument", {}).get("uri", ""))
        if uri in self._documents:
            self._publish_diagnostics(uri)

    def _handle_diagnostic_pull(self, params: dict[str, Any]) -> dict[str, Any]:
        uri, prev_id = str(params.get("textDocument", {}).get("uri", "")), params.get("previousResultId")
        items, res_id, _ = self._compute_diagnostics(uri)
        if isinstance(prev_id, str) and prev_id == res_id:
            return {"kind": "unchanged", "resultId": res_id}
        return {"kind": "full", "resultId": res_id, "items": items}

    def _cached_or_compute_diags(self, uri: str) -> list[dict[str, Any]]:
        doc = self._documents.get(uri)
        return doc.diagnostics if (doc is not None and doc.result_id) else self._compute_diagnostics(uri)[0]

    def _handle_hover(self, params: dict[str, Any]) -> dict[str, Any] | None:
        uri = str(params.get("textDocument", {}).get("uri", ""))
        target_line = int(params.get("position", {}).get("line", -1))
        if not uri or target_line < 0:
            return None
        hits = [d for d in self._cached_or_compute_diags(uri) if int(d["range"]["start"]["line"]) <= target_line <= int(d["range"]["end"]["line"])]
        if not hits:
            return None
        md = "\n\n---\n\n".join(_format_hover_item(d) for d in hits)
        return {"contents": {"kind": "markdown", "value": md}, "range": hits[0]["range"]}

    def _live_doc_state(self, uri: str) -> tuple[Path, str, str]:
        doc = self._documents.get(uri)
        if doc is not None:
            return doc.abs_path, doc.rel_path, doc.text
        abs_path, rel = self._rel_path_for_uri(uri)
        return abs_path, rel, abs_path.read_text(encoding="utf-8", errors="replace") if abs_path.is_file() else ""

    def _handle_code_action(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        only = params.get("context", {}).get("only")
        if isinstance(only, list) and only and not any(str(k).startswith("quickfix") for k in only):
            return []
        uri, req_range = str(params.get("textDocument", {}).get("uri", "")), params.get("range", {})
        abs_path, rel, live_text = self._live_doc_state(uri)
        candidates = [d for d in self._cached_or_compute_diags(uri) if _ranges_overlap(req_range, d["range"])]
        return self._build_quickfix_actions(uri, abs_path, rel, live_text, candidates)

    def _build_quickfix_actions(
        self, uri: str, abs_path: Path, rel: str, live_text: str, candidates: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        actions: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        for diag in candidates:
            meta = diag.get("data", {})
            finding = {
                "message": _fstr(diag, "message"), "category": _fstr(meta, "category"),
                "line": int(meta.get("line") or (int(diag["range"]["start"]["line"]) + 1)), "file": rel,
            }
            preview = _preview_codemod_on_buffer(self.root, abs_path, rel, live_text, finding)
            if not preview.get("available"):
                continue
            target_file = _fstr(preview, "file", rel)
            dedup = (_fstr(preview, "title"), target_file)
            if dedup in seen:
                continue
            seen.add(dedup)
            target_uri = uri if target_file == rel else path_to_uri(self.root / target_file)
            edits = _build_text_edits(_fstr(preview, "old_text"), _fstr(preview, "new_text"), self.position_encoding)
            if edits:
                actions.append({"title": dedup[0], "kind": "quickfix", "diagnostics": [diag], "isPreferred": True, "edit": {"changes": {target_uri: edits}}})
        return actions

    def _dispatch_request(self, method: str, params: dict[str, Any]) -> tuple[bool, Any]:
        if method == "shutdown":
            self._shutdown_requested = True
            return True, None
        routes: dict[str, Callable[[dict[str, Any]], Any]] = {
            "initialize": self._handle_initialize, "textDocument/diagnostic": self._handle_diagnostic_pull,
            "textDocument/hover": self._handle_hover, "textDocument/codeAction": self._handle_code_action,
        }
        handler = routes.get(method)
        return (True, handler(params)) if handler is not None else (False, None)

    def _dispatch_notification(self, method: str, params: dict[str, Any]) -> None:
        if method == "exit":
            self._exited = True
            return
        routes: dict[str, Callable[[dict[str, Any]], None]] = {
            "textDocument/didOpen": self._handle_did_open, "textDocument/didChange": self._handle_did_change,
            "textDocument/didClose": self._handle_did_close, "textDocument/didSave": self._handle_did_save,
        }
        handler = routes.get(method)
        if handler is not None:
            handler(params)

    def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Process one JSON-RPC 2.0 request or notification in memory."""
        method, params = str(msg.get("method", "")), msg.get("params") if isinstance(msg.get("params"), dict) else {}
        if "id" not in msg or msg.get("id") is None:
            self._dispatch_notification(method, params)
            return None
        req_id = msg["id"]
        try:
            found, result = self._dispatch_request(method, params)
        except Exception as exc:
            _log(f"Unhandled error in {method}: {exc}")
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": str(exc)}}
        if not found:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def serve_stdio(self, in_stream: BinaryIO, out_stream: BinaryIO) -> int:
        """Run the framed JSON-RPC 2.0 stdio loop until `exit` or EOF."""
        self._emit_fn = lambda note: write_lsp_message(out_stream, note)
        while not self._exited:
            try:
                msg = read_lsp_message(in_stream)
            except LspFramingError as exc:
                _log(f"Framing error: {exc}")
                return 1
            if msg is None:
                break
            with contextlib.redirect_stdout(sys.stderr):
                resp = self.handle_message(msg)
            if resp is not None:
                write_lsp_message(out_stream, resp)
        return 0 if self._shutdown_requested else 1


def cmd_lsp(argv: list[str]) -> int:
    """CLI entrypoint for `repo-guard lsp [workspace] [--stdio]`."""
    parser = argparse.ArgumentParser(prog="repo-guard lsp")
    parser.add_argument("workspace", nargs="?", default=".", help="Workspace root directory")
    parser.add_argument("--stdio", action="store_true", help="Communicate over stdio (default)")
    args = parser.parse_args(argv)
    return LspServer(Path(args.workspace).resolve()).serve_stdio(sys.stdin.buffer, sys.stdout.buffer)
