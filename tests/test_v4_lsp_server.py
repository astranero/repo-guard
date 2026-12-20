#!/usr/bin/env python3
"""Comprehensive tests for repo-guard v4.0: unified Stdio LSP 3.17 Server."""
from __future__ import annotations

import io
import pathlib
import sys
from typing import Any

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from lsp_server import (  # noqa: E402
    MAX_CONTENT_LENGTH,
    LspFramingError,
    LspServer,
    apply_content_changes,
    char_idx_to_utf16_col,
    char_idx_to_utf8_col,
    path_to_uri,
    read_lsp_message,
    utf16_col_to_char_idx,
    utf8_col_to_char_idx,
    write_lsp_message,
)


def _rpc(method: str, params: dict[str, Any], req_id: int | None = None) -> dict[str, Any]:
    msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method, "params": params}
    if req_id is not None:
        msg["id"] = req_id
    return msg


# ─── 1. LSP UTF-16 / UTF-8 Encoding & Surrogate-Pair Incremental Edits ──────


def test_utf16_and_utf8_position_encoding_and_clamping():
    line = "aé中😀b"
    # Python indices: 0:'a', 1:'é', 2:'中', 3:'😀', 4:'b', 5:end
    # UTF-16 units:   0      1      2      3..4    5      6
    assert char_idx_to_utf16_col(line, 0) == 0
    assert char_idx_to_utf16_col(line, 3) == 3
    assert char_idx_to_utf16_col(line, 4) == 5
    assert char_idx_to_utf16_col(line, 5) == 6
    assert char_idx_to_utf16_col(line, 999) == 6
    assert char_idx_to_utf16_col(line, -5) == 0

    assert utf16_col_to_char_idx(line, -10) == 0
    assert utf16_col_to_char_idx(line, 3) == 3   # start of '😀'
    assert utf16_col_to_char_idx(line, 4) == 3   # mid-surrogate safely clamps to '😀' start!
    assert utf16_col_to_char_idx(line, 5) == 4   # 'b'
    assert utf16_col_to_char_idx(line, 6) == 5   # end
    assert utf16_col_to_char_idx(line, 500) == 5

    # UTF-8 byte offsets: 'a'(1) + 'é'(2) + '中'(3) + '😀'(4) + 'b'(1) = 11 bytes
    assert char_idx_to_utf8_col(line, 4) == 10
    assert utf8_col_to_char_idx(line, 10) == 4
    assert utf8_col_to_char_idx(line, 8) == 3    # mid-4-byte emoji clamps safely to idx 3


def test_lsp_encoding_negotiation_emoji_incremental_edits_and_monotonic_versions(tmp_path: pathlib.Path):
    srv_default = LspServer(tmp_path)
    init_def = srv_default.handle_message(_rpc("initialize", {"rootUri": path_to_uri(tmp_path), "capabilities": {}}, req_id=1))
    assert init_def is not None
    caps = init_def["result"]["capabilities"]
    assert caps["positionEncoding"] == "utf-16" and caps["textDocumentSync"]["change"] == 2

    srv_utf8 = LspServer(tmp_path)
    init_u8 = srv_utf8.handle_message(_rpc(
        "initialize", {"capabilities": {"general": {"positionEncodings": ["utf-8", "utf-16"]}}}, req_id=1,
    ))
    assert init_u8["result"]["capabilities"]["positionEncoding"] == "utf-8"

    # Open a document with a surrogate-pair emoji on line 0 and edit right after it using UTF-16 cols.
    doc_path = tmp_path / "emoji.py"
    doc_path.write_text('label = "disk_old"\n', encoding="utf-8")
    uri = path_to_uri(doc_path)
    srv_default.handle_message(_rpc(
        "textDocument/didOpen",
        {"textDocument": {"uri": uri, "languageId": "python", "version": 1, "text": 'msg = "😀" + val\n'}},
    ))
    open_notes = srv_default.drain_notifications()
    assert open_notes[-1]["method"] == "textDocument/publishDiagnostics" and open_notes[-1]["params"]["version"] == 1

    # Replace "val" (UTF-16 cols 13..16) with "eval(x)" in a non-contiguous version jump 1 -> 5!
    srv_default.handle_message(_rpc("textDocument/didChange", {
        "textDocument": {"uri": uri, "version": 5},
        "contentChanges": [
            {"range": {"start": {"line": 0, "character": 13}, "end": {"line": 0, "character": 16}}, "text": "eval(x)"},
            {"range": {"start": {"line": 0, "character": 20}, "end": {"line": 0, "character": 20}}, "text": "  # edit"},
        ],
    }))
    assert srv_default._documents[uri].text == 'msg = "😀" + eval(x)  # edit\n'
    assert srv_default._documents[uri].version == 5
    change_notes = srv_default.drain_notifications()
    assert change_notes[-1]["params"]["version"] == 5
    assert any("eval" in d["message"] for d in change_notes[-1]["params"]["diagnostics"])

    # Stale or equal version must be ignored without clobbering buffer!
    srv_default.handle_message(_rpc("textDocument/didChange", {"textDocument": {"uri": uri, "version": 5}, "contentChanges": [{"text": "stale\n"}]}))
    srv_default.handle_message(_rpc("textDocument/didChange", {"textDocument": {"uri": uri, "version": 3}, "contentChanges": [{"text": "regressed\n"}]}))
    assert srv_default._documents[uri].text == 'msg = "😀" + eval(x)  # edit\n'

    # Writing clean code to disk must NOT clobber open buffer ownership!
    doc_path.write_text("clean = 1\n", encoding="utf-8")
    pull_open = srv_default.handle_message(_rpc("textDocument/diagnostic", {"textDocument": {"uri": uri}}, req_id=2))
    assert any("eval" in d["message"] for d in pull_open["result"]["items"])

    # Full-document replacement when `range` is omitted + non-contiguous jump 5 -> 12.
    srv_default.handle_message(_rpc("textDocument/didChange", {"textDocument": {"uri": uri, "version": 12}, "contentChanges": [{"text": "ok = 1\n"}]}))
    assert srv_default._documents[uri].text == "ok = 1\n" and srv_default._documents[uri].version == 12

    # didClose clears overlay and publishes empty diagnostics.
    srv_default.handle_message(_rpc("textDocument/didClose", {"textDocument": {"uri": uri}}))
    assert not srv_default.engine.has_buffer_overlay("emoji.py")
    assert srv_default.drain_notifications()[-1]["params"]["diagnostics"] == []


# ─── 2. LSP Pull Diagnostics, Hover & QuickFix WorkspaceEdit ─────────────────


def test_lsp_pull_unchanged_hover_and_quickfix_workspace_edit(tmp_path: pathlib.Path):
    target = tmp_path / "loader.py"
    target.write_text("import yaml\n", encoding="utf-8")  # disk differs from unsaved open buffer!
    uri = path_to_uri(target)

    srv = LspServer(tmp_path)
    srv.handle_message(_rpc("initialize", {"rootUri": path_to_uri(tmp_path)}, req_id=1))
    unsaved_src = "import yaml\n\ndef parse_cfg(raw: str) -> object:\n    \"\"\"Load YAML config.\"\"\"\n    return yaml.load(raw)\n"
    srv.handle_message(_rpc("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "python", "version": 1, "text": unsaved_src}}))
    srv.drain_notifications()

    # 1. Pull diagnostics returns `full` with deterministic `resultId`.
    pull1 = srv.handle_message(_rpc("textDocument/diagnostic", {"textDocument": {"uri": uri}}, req_id=2))["result"]
    assert pull1["kind"] == "full"
    rid = pull1["resultId"]
    yaml_diags = [d for d in pull1["items"] if "yaml.load" in d["message"]]
    assert len(yaml_diags) >= 1
    diag_line = yaml_diags[0]["range"]["start"]["line"]
    assert diag_line == 4

    # 2. Repeat pull with matching `previousResultId` returns `unchanged`!
    pull2 = srv.handle_message(_rpc("textDocument/diagnostic", {"textDocument": {"uri": uri}, "previousResultId": rid}, req_id=3))["result"]
    assert pull2 == {"kind": "unchanged", "resultId": rid}

    # 3. Hover on flagged line returns Markdown with CWE, OWASP & Remediation.
    hover = srv.handle_message(_rpc("textDocument/hover", {"textDocument": {"uri": uri}, "position": {"line": diag_line, "character": 12}}, req_id=4))["result"]
    assert hover is not None and hover["contents"]["kind"] == "markdown"
    md = hover["contents"]["value"]
    assert "CWE-502" in md and ("OWASP" in md or "A08:2025" in md) and "Remediation" in md

    # Hover on clean line returns None.
    assert srv.handle_message(_rpc("textDocument/hover", {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 0}}, req_id=5))["result"] is None

    # 4. QuickFix CodeAction returns safe WorkspaceEdit targeting the unsaved buffer!
    actions = srv.handle_message(_rpc("textDocument/codeAction", {
        "textDocument": {"uri": uri},
        "range": {"start": {"line": diag_line, "character": 0}, "end": {"line": diag_line, "character": 25}},
        "context": {"diagnostics": yaml_diags, "only": ["quickfix"]},
    }, req_id=6))["result"]
    assert len(actions) >= 1
    fix = actions[0]
    assert fix["kind"] == "quickfix" and "safe_load" in fix["title"]
    edits = fix["edit"]["changes"][uri]
    assert len(edits) >= 1

    # Apply the WorkspaceEdit edits back to `unsaved_src` and verify exact remediation!
    patched = apply_content_changes(
        unsaved_src, [{"range": e["range"], "text": e["newText"]} for e in reversed(edits)], encoding=srv.position_encoding,
    )
    assert "yaml.safe_load(raw)" in patched and "yaml.load(" not in patched
    # Verify real disk file was never mutated by previewing codemod on open buffer.
    assert target.read_text(encoding="utf-8") == "import yaml\n"


# ─── 3. LSP Framing & 32 MiB Ceiling Rejection ───────────────────────────────


def test_lsp_framing_roundtrip_and_32mb_content_length_rejection(tmp_path: pathlib.Path):
    # Hard 32 MiB ceiling rejection before reading body.
    oversized = f"Content-Length: {MAX_CONTENT_LENGTH + 1}\r\n\r\n{{}}".encode("ascii")
    with pytest.raises(LspFramingError, match="exceeds allowed bounds"):
        read_lsp_message(io.BytesIO(oversized))

    with pytest.raises(LspFramingError):
        read_lsp_message(io.BytesIO(b"Content-Length: -1\r\n\r\n"))

    with pytest.raises(LspFramingError):
        read_lsp_message(io.BytesIO(b"X-Other: 1\r\n\r\n"))

    # Full stdio lifecycle round-trip through binary streams.
    in_buf = io.BytesIO()
    out_buf = io.BytesIO()
    write_lsp_message(in_buf, _rpc("initialize", {"rootUri": path_to_uri(tmp_path)}, req_id=1))
    write_lsp_message(in_buf, _rpc("initialized", {}))
    write_lsp_message(in_buf, _rpc("shutdown", {}, req_id=2))
    write_lsp_message(in_buf, _rpc("exit", {}))
    in_buf.seek(0)

    exit_code = LspServer(tmp_path).serve_stdio(in_buf, out_buf)
    assert exit_code == 0

    out_buf.seek(0)
    resp1 = read_lsp_message(out_buf)
    resp2 = read_lsp_message(out_buf)
    assert resp1 is not None and resp1["id"] == 1 and "capabilities" in resp1["result"]
    assert resp2 is not None and resp2["id"] == 2 and resp2["result"] is None
    assert read_lsp_message(out_buf) is None


def test_lsp_utf8_incremental_edit_error_codes_and_unclean_exit(tmp_path: pathlib.Path):
    srv = LspServer(tmp_path)
    srv.handle_message(_rpc(
        "initialize",
        {"rootUri": path_to_uri(tmp_path), "capabilities": {"general": {"positionEncodings": ["utf-8"]}}},
        req_id=1,
    ))
    assert srv.position_encoding == "utf-8"

    # Unknown method returns standard JSON-RPC -32601 error.
    err_resp = srv.handle_message(_rpc("custom/nonexistent", {}, req_id=99))
    assert err_resp is not None and err_resp["error"]["code"] == -32601

    # UTF-8 byte-offset edit right after a 4-byte emoji ('😀' = 4 UTF-8 bytes).
    uri = path_to_uri(tmp_path / "u8.py")
    srv.handle_message(_rpc(
        "textDocument/didOpen",
        {"textDocument": {"uri": uri, "languageId": "python", "version": 1, "text": 's = "😀" + a\n'}},
    ))
    # Bytes: s(0) (1)=(2) (3)"(4)😀(5..9)"(9) (10)+(11) (12)a(13..14)
    srv.handle_message(_rpc("textDocument/didChange", {
        "textDocument": {"uri": uri, "version": 2},
        "contentChanges": [{"range": {"start": {"line": 0, "character": 13}, "end": {"line": 0, "character": 14}}, "text": "b"}],
    }))
    assert srv._documents[uri].text == 's = "😀" + b\n'

    # Filter codeAction with `only: ["refactor"]` must return empty list.
    no_actions = srv.handle_message(_rpc("textDocument/codeAction", {
        "textDocument": {"uri": uri},
        "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 10}},
        "context": {"diagnostics": [], "only": ["refactor"]},
    }, req_id=3))["result"]
    assert no_actions == []

    # Exit without prior shutdown must return exit code 1 per LSP 3.17.
    in_buf = io.BytesIO()
    out_buf = io.BytesIO()
    write_lsp_message(in_buf, _rpc("exit", {}))
    in_buf.seek(0)
    assert LspServer(tmp_path).serve_stdio(in_buf, out_buf) == 1
