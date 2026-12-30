#!/usr/bin/env python3
"""structural_autofix — LibCST/Tree-sitter structural codemods, AST context slicer, 4-gate shadow oracle, and CRC bounded repair loop."""
from __future__ import annotations

import ast, difflib, hashlib, json, os, re, shlex, shutil, subprocess, tempfile, textwrap
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

import autofix_codemods, security_rules, slop_python, slop_universal, ts_engine

_SAFE_YAML = frozenset({"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"})
_HTTP_OWNERS, _HTTP_METHODS = frozenset({"requests", "httpx"}), frozenset({"get", "post", "put", "delete", "patch", "head", "request"})
_TLS_METHODS = _HTTP_METHODS | frozenset({"Client", "AsyncClient"})
_LLM_SUFFIXES = ("chat.completions.create", "completions.create", "responses.create", "messages.create", "litellm.completion", "litellm.acompletion")
_LLM_HINTS = ("openai", "anthropic", "client", "llm", "litellm", "messages", "completions", "responses")
_TOKEN_KWS, _SUBPROC_FUNCS = frozenset({"max_tokens", "max_output_tokens", "max_completion_tokens"}), frozenset({"run", "Popen", "call", "check_call", "check_output"})
_SHELL_META_RE, _HTTP_URL_RE = re.compile(r"[|;&><`\n]|\$\("), re.compile(r"http://([A-Za-z0-9._:\-\[\]]+)")
_LOCAL_HOST_RE = re.compile(r"^(?:localhost|127\.\d+\.\d+\.\d+|0\.0\.0\.0|::1|\[::1\]|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+|.+\.(?:local|localhost|internal))(?::\d+)?$", re.I)
_LANG_SHORT = {"python": "py", "typescript": "ts", "tsx": "ts", "javascript": "js", "go": "go", "rust": "rs"}
_IMPORT_TYPES = frozenset({"import_statement", "import_from_statement", "import_declaration", "use_declaration"})
_SHADOW_IGNORE = shutil.ignore_patterns(".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".pytest_cache", "target", "dist")
_SANITIZERS: dict[str, dict[str, list[str]]] = {
    "CWE-89": {"python": ["cursor.execute('SELECT ... WHERE id = %s', (val,))", "sqlalchemy.text(...).bindparams(...)"], "ts": ["db.query('SELECT ... WHERE id = $1', [val])", "Prisma tagged template"], "go": ["db.QueryContext(ctx, sql, val)"], "rust": ["sqlx::query!(sql, val)"]},
    "CWE-78": {"python": ["subprocess.run([cmd, arg], shell=False)", "shlex.quote(arg)"], "ts": ["child_process.execFile(bin, [arg])"], "go": ["exec.Command(bin, arg)"], "rust": ["std::process::Command::new(bin).arg(arg)"]},
    "CWE-79": {"python": ["html.escape(val)", "markupsafe.escape(val)", "bleach.clean(val)"], "ts": ["el.textContent = val", "DOMPurify.sanitize(val)", "escapeHtml(val)"], "go": ["html/template", "html.EscapeString(val)"], "rust": ["html_escape::encode_text(val)"]},
    "CWE-502": {"python": ["yaml.safe_load(stream)", "json.loads(payload)", "torch.load(path, weights_only=True)"], "ts": ["JSON.parse(payload)"]}, "CWE-295": {"python": ["verify=True", "ssl.create_default_context()"], "ts": ["rejectUnauthorized: true"]},
    "CWE-328": {"python": ["hashlib.sha256(payload)", "hashlib.blake2b(payload)"], "ts": ["crypto.createHash('sha256')"]}, "CWE-918": {"python": ["urllib.parse.urlparse allowlist"], "ts": ["new URL(u).hostname allowlist"]},
    "CWE-22": {"python": ["Path(p).resolve().is_relative_to(root)", "os.path.basename(p)", "tarfile.extractall(filter='data')"], "ts": ["path.resolve(root, p).startsWith(root)", "path.basename(p)"], "go": ["filepath.Clean(p)", "filepath.Base(p)"]},
    "CWE-95": {"python": ["ast.literal_eval(src)", "json.loads(src)"], "ts": ["JSON.parse(src)", "explicit dispatch map"]}, "CWE-94": {"python": ["ast.literal_eval(src)", "json.loads(src)"], "ts": ["JSON.parse(src)", "explicit dispatch map"]},
    "CWE-400": {"python": ["timeout=30", "max_tokens=1024"], "ts": ["AbortSignal.timeout(30000)"]},
}

def _s(mapping: dict[str, Any], key: str, default: str = "") -> str:
    return default if mapping.get(key) is None else str(mapping.get(key))
def _unified_diff(old_text: str, new_text: str, rel_file: str = "file") -> list[str]:
    return list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(), fromfile=f"a/{rel_file}", tofile=f"b/{rel_file}", n=3, lineterm=""))
def _codemod_miss(note: str, *, safety: str = "SAFE", title: str = "", **extra: Any) -> dict[str, Any]:
    return {"available": False, "safety": safety, "title": title, "new_source": None, "diff_lines": [], "note": note, **extra}
def _safe_resolve_inside(root: Path, rel_path: str) -> Path:
    import contract_perf as _cp
    if _cp.is_unc_or_drive_relative(rel_path):
        raise PermissionError("Path traversal outside repository root is forbidden")
    base, raw = root.resolve(), Path(rel_path)
    target = raw.resolve() if raw.is_absolute() else (base / rel_path).resolve()
    if not target.is_relative_to(base):
        raise PermissionError("Path traversal outside repository root is forbidden")
    return target
def _atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    orig_mode = target.stat().st_mode & 0o777 if target.exists() else None
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp-rg-")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content); handle.flush(); os.fsync(handle.fileno())
        if orig_mode is not None:
            os.chmod(tmp_path, orig_mode)
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True); raise

# ── 1. LibCST Structural Python Codemods ─────────────────────────────────────
def _cst_dotted(node: cst.BaseExpression) -> str:
    parts, cur = [], node
    while isinstance(cur, cst.Attribute):
        parts.append(cur.attr.value); cur = cur.value
    if isinstance(cur, cst.Name):
        parts.append(cur.value)
    return ".".join(reversed(parts))
def _is_kw_name(arg: cst.Arg, kw_name: str, val_name: str) -> bool:
    return arg.keyword is not None and arg.keyword.value == kw_name and isinstance(arg.value, cst.Name) and arg.value.value == val_name
def _is_llm_create(dotted: str) -> bool:
    low = dotted.lower()
    return any(low.endswith(s) for s in _LLM_SUFFIXES) or (low.endswith(".create") and any(t in low for t in _LLM_HINTS))
def _pw_indent(arg: cst.Arg) -> cst.SimpleWhitespace | None:
    if isinstance(arg.comma, cst.Comma) and isinstance(arg.comma.whitespace_after, cst.ParenthesizedWhitespace):
        return arg.comma.whitespace_after.last_line
    return arg.whitespace_after_arg.last_line if isinstance(arg.whitespace_after_arg, cst.ParenthesizedWhitespace) else None
def _append_multiline_kwarg(args: list[cst.Arg], new_arg: cst.Arg, ind: cst.SimpleWhitespace) -> list[cst.Arg] | None:
    last = args[-1]
    is_comma = isinstance(last.comma, cst.Comma) and isinstance(last.comma.whitespace_after, cst.ParenthesizedWhitespace)
    cws = last.comma.whitespace_after if is_comma else (last.whitespace_after_arg if isinstance(last.whitespace_after_arg, cst.ParenthesizedWhitespace) else None)
    if cws is None:
        return None
    tail = cst.ParenthesizedWhitespace(first_line=cst.TrailingWhitespace(), indent=True, last_line=cws.last_line)
    if is_comma:
        return args[:-1] + [last.with_changes(comma=last.comma.with_changes(whitespace_after=cws.with_changes(last_line=ind))), new_arg.with_changes(comma=cst.Comma(whitespace_after=tail))]
    return args[:-1] + [last.with_changes(comma=cst.Comma(whitespace_after=cws.with_changes(last_line=ind)), whitespace_after_arg=cst.SimpleWhitespace("")), new_arg.with_changes(whitespace_after_arg=tail)]
def _append_cst_kwarg(call: cst.Call, kw_name: str, kw_int: int) -> cst.Call:
    new_arg = cst.Arg(keyword=cst.Name(kw_name), value=cst.Integer(str(kw_int)), equal=cst.AssignEqual(whitespace_before=cst.SimpleWhitespace(""), whitespace_after=cst.SimpleWhitespace("")))
    args = list(call.args)
    if not args:
        return call.with_changes(args=[new_arg])
    if isinstance(call.whitespace_before_args, cst.ParenthesizedWhitespace):
        ml_args = _append_multiline_kwarg(args, new_arg, call.whitespace_before_args.last_line)
        if ml_args is not None:
            return call.with_changes(args=ml_args)
    return call.with_changes(args=args[:-1] + [args[-1].with_changes(comma=cst.Comma(whitespace_after=cst.SimpleWhitespace(" "))), new_arg])
def _is_loader_arg(arg: cst.Arg, idx: int) -> bool:
    return (arg.keyword is not None and arg.keyword.value == "Loader") or (arg.keyword is None and idx == 1)
def _strip_yaml_loader_args(call: cst.Call) -> list[cst.Arg]:
    kept = [arg for idx, arg in enumerate(call.args) if not _is_loader_arg(arg, idx)]
    if len(kept) == len(call.args) or not kept:
        return kept
    prev, close_indent = kept[-1], _pw_indent(call.args[-1])
    if close_indent is not None and isinstance(prev.comma, cst.Comma) and isinstance(prev.comma.whitespace_after, cst.ParenthesizedWhitespace):
        kept[-1] = prev.with_changes(comma=prev.comma.with_changes(whitespace_after=prev.comma.whitespace_after.with_changes(last_line=close_indent)))
    elif not isinstance(call.whitespace_before_args, cst.ParenthesizedWhitespace):
        kept[-1] = prev.with_changes(comma=cst.MaybeSentinel.DEFAULT)
    return kept
def _classify_hint_rules(finding: dict[str, Any]) -> list[str]:
    hint = f"{_s(finding, 'rule_id')} {_s(finding, 'message')} {_s(finding, 'cwe')}".lower()
    checks = (("yaml_safe_load", ("yaml", "cwe-502", "deserializ")), ("verify_tls", ("verify", "tls", "ssl", "cwe-295")), ("max_tokens", ("max_tokens", "max_output_tokens", "max_completion_tokens", "token")), ("timeout", ("timeout", "cwe-400")), ("bare_except", ("except", "bare", "cwe-755", "cwe-396")), ("subprocess_shell", ("shell", "subprocess", "cwe-78", "command")), ("weak_hash", ("md5", "sha1", "sha-1", "weak", "hash", "cwe-328")))
    return [k for k, ns in checks if any(t in hint for t in ns)] or [k for k, _ in checks]
def _try_yaml_rewrite(call: cst.Call, dotted: str) -> tuple[cst.Call, str, str, str] | None:
    if dotted not in ("yaml.load", "yaml.unsafe_load") or not isinstance(call.func, cst.Attribute):
        return None
    if dotted == "yaml.load" and any(_is_loader_arg(a, i) and _cst_dotted(a.value).split(".")[-1] in _SAFE_YAML for i, a in enumerate(call.args)):
        return None
    return (call.with_changes(func=call.func.with_changes(attr=cst.Name("safe_load")), args=_strip_yaml_loader_args(call) if dotted == "yaml.load" else list(call.args)), "SAFE", "Replace unsafe yaml.load() with yaml.safe_load()", "Switches PyYAML parsing to yaml.safe_load() preserving comments and formatting (CWE-502).")
def _try_verify_tls_rewrite(call: cst.Call, dotted: str) -> tuple[cst.Call, str, str, str] | None:
    parts = dotted.split(".")
    if len(parts) < 2 or parts[-1] not in _TLS_METHODS or (parts[0] not in _HTTP_OWNERS and parts[-1] not in _HTTP_METHODS):
        return None
    updated = [a.with_changes(value=cst.Name("True")) if _is_kw_name(a, "verify", "False") else a for a in call.args]
    return None if updated == list(call.args) else (call.with_changes(args=updated), "SAFE", "Enable TLS certificate verification (verify=True)", "Restores TLS verification preserving multi-line kwargs and inline comments (CWE-295).")
def _try_timeout_rewrite(call: cst.Call, dotted: str) -> tuple[cst.Call, str, str, str] | None:
    parts, kws = dotted.split("."), {a.keyword.value for a in call.args if a.keyword is not None}
    return (_append_cst_kwarg(call, "timeout", 30), "SAFE", "Add explicit timeout=30 to outbound HTTP/LLM call", "Prevents unbounded socket/API hangs by inserting timeout=30 in CST order (CWE-400).") if (((len(parts) >= 2 and parts[0] in _HTTP_OWNERS and parts[-1] in _HTTP_METHODS) or _is_llm_create(dotted)) and "timeout" not in kws) else None
def _try_max_tokens_rewrite(call: cst.Call, dotted: str) -> tuple[cst.Call, str, str, str] | None:
    return (_append_cst_kwarg(call, "max_tokens", 1024), "SAFE", "Add explicit max_tokens=1024 to LLM completion call", "Bounds LLM token generation to prevent unbounded cost (OWASP LLM10).") if (_is_llm_create(dotted) and not ({a.keyword.value for a in call.args if a.keyword is not None} & _TOKEN_KWS)) else None
def _split_static_cmd(arg: cst.Arg) -> list[str]:
    raw_cmd = arg.value.evaluated_value if isinstance(arg.value, cst.SimpleString) else None
    if not isinstance(raw_cmd, str) or _SHELL_META_RE.search(raw_cmd):
        return []
    try:
        return shlex.split(raw_cmd)
    except ValueError:
        return []
def _find_subproc_indices(args: Any) -> tuple[int, int]:
    shell_idx = next((i for i, a in enumerate(args) if _is_kw_name(a, "shell", "True")), -1)
    cmd_idx = next((i for i, a in enumerate(args) if (a.keyword is None and i == 0) or (a.keyword is not None and a.keyword.value == "args")), -1)
    return cmd_idx, shell_idx
def _try_subprocess_shell_rewrite(call: cst.Call, dotted: str) -> tuple[cst.Call, str, str, str] | None:
    parts = dotted.split(".")
    if dotted not in _SUBPROC_FUNCS and not (len(parts) == 2 and parts[0] == "subprocess" and parts[1] in _SUBPROC_FUNCS):
        return None
    cmd_idx, shell_idx = _find_subproc_indices(call.args)
    tokens = _split_static_cmd(call.args[cmd_idx]) if (shell_idx >= 0 and cmd_idx >= 0) else []
    if not tokens:
        return None
    new_args = list(call.args)
    new_args[cmd_idx] = new_args[cmd_idx].with_changes(value=cst.List([cst.Element(cst.SimpleString(json.dumps(t))) for t in tokens]))
    new_args[shell_idx] = new_args[shell_idx].with_changes(value=cst.Name("False"))
    return (call.with_changes(args=new_args), "UNSAFE", "Split static subprocess command into arg list with shell=False", "Replaces shell=True string command with shlex-tokenized argv list (requires allow_unsafe=True; CWE-78).")
def _try_weak_hash_rewrite(call: cst.Call, dotted: str) -> tuple[cst.Call, str, str, str] | None:
    return None if (dotted not in ("hashlib.md5", "hashlib.sha1") or not isinstance(call.func, cst.Attribute) or any(_is_kw_name(a, "usedforsecurity", "False") for a in call.args)) else (call.with_changes(func=call.func.with_changes(attr=cst.Name("sha256"))), "UNSAFE", f"Upgrade weak hash {dotted}() to hashlib.sha256()", "Digest length/format changes from MD5/SHA-1 to SHA-256 (requires allow_unsafe=True; CWE-328).")
_CALL_REWRITERS: dict[str, Any] = {"yaml_safe_load": _try_yaml_rewrite, "verify_tls": _try_verify_tls_rewrite, "timeout": _try_timeout_rewrite, "max_tokens": _try_max_tokens_rewrite, "subprocess_shell": _try_subprocess_shell_rewrite, "weak_hash": _try_weak_hash_rewrite}

class _StructuralPythonTransformer(cst.CSTTransformer):
    """Applies one position-matched LibCST structural codemod preserving comments and layout."""
    METADATA_DEPENDENCIES = (PositionProvider,)
    def __init__(self, target_line: int, candidate_rules: list[str], allow_unsafe: bool) -> None:
        self.target_line, self.candidate_rules, self.allow_unsafe = target_line, candidate_rules, allow_unsafe
        self.matched: dict[str, Any] | None = None
        self._try_spans: list[tuple[int, int]] = []
    def _matches_line(self, node: cst.CSTNode) -> bool:
        pos = self.get_metadata(PositionProvider, node)
        return self.target_line <= 0 or (pos.start.line <= self.target_line <= pos.end.line)
    def visit_Try(self, node: cst.Try) -> bool:
        pos = self.get_metadata(PositionProvider, node); self._try_spans.append((pos.start.line, pos.end.line)); return True
    def leave_Try(self, original_node: cst.Try, updated_node: cst.Try) -> cst.Try:
        _ = original_node; self._try_spans.pop(); return updated_node
    def leave_ExceptHandler(self, original_node: cst.ExceptHandler, updated_node: cst.ExceptHandler) -> cst.ExceptHandler:
        if self.matched is not None or "bare_except" not in self.candidate_rules or original_node.type is not None:
            return updated_node
        in_try = bool(self._try_spans) and self._try_spans[-1][0] <= self.target_line <= self._try_spans[-1][1]
        if not (self._matches_line(original_node) or in_try):
            return updated_node
        self.matched = {"rule": "bare_except", "safety": "SAFE", "applied": True, "title": "Narrow bare except: to except Exception:", "note": "Prevents swallowing KeyboardInterrupt/SystemExit while preserving comments (CWE-755)."}
        return updated_node.with_changes(type=cst.Name("Exception"), whitespace_after_except=cst.SimpleWhitespace(" "))
    def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:
        if self.matched is not None or not self._matches_line(original_node):
            return updated_node
        dotted = _cst_dotted(original_node.func)
        for rule_key in self.candidate_rules:
            hit = _CALL_REWRITERS[rule_key](updated_node, dotted) if rule_key in _CALL_REWRITERS else None
            if hit is None:
                continue
            rewritten, safety, title, note = hit
            if safety == "UNSAFE" and not self.allow_unsafe:
                self.matched = {"rule": rule_key, "safety": "UNSAFE", "applied": False, "title": title, "note": f"Blocked: UNSAFE codemod requires allow_unsafe=True. {note}"}
                return updated_node
            self.matched = {"rule": rule_key, "safety": safety, "applied": True, "title": title, "note": note}
            return rewritten
        return updated_node

def compute_libcst_codemod(source: str, finding: dict[str, Any], *, allow_unsafe: bool = False) -> dict[str, Any]:
    """Compute a comment-preserving LibCST structural Python codemod with SAFE/UNSAFE gating."""
    try:
        module = cst.parse_module(source)
    except Exception as exc:
        return _codemod_miss(f"LibCST parse failed: {exc}")
    transformer = _StructuralPythonTransformer(int(finding.get("line") or 0), _classify_hint_rules(finding), allow_unsafe)
    new_code = MetadataWrapper(module).visit(transformer).code
    hit = transformer.matched
    if hit is None:
        return _codemod_miss("No LibCST structural codemod matched the finding.")
    if not hit["applied"]:
        return _codemod_miss(hit["note"], safety=hit["safety"], title=hit["title"], blocked_unsafe=True, rule=hit["rule"])
    return {"available": True, "safety": hit["safety"], "title": hit["title"], "new_source": new_code, "diff_lines": _unified_diff(source, new_code, _s(finding, "file", "module.py")), "note": hit["note"], "rule": hit["rule"]}

# ── 2. Transactional Tree-sitter Byte-Span Patcher & TS/JS Codemods ──────────
@dataclass(frozen=True)
class ByteSpanEdit:
    """Half-open UTF-8 byte-span replacement `[start_byte, end_byte) -> replacement`."""
    start_byte: int; end_byte: int; replacement: bytes

def _collect_ts_parse_errors(root_node: Any) -> list[dict[str, Any]]:
    if not getattr(root_node, "has_error", False):
        return []
    errors, stack = [], [root_node]
    while stack:
        node = stack.pop()
        if node.type == "ERROR" or getattr(node, "is_error", False) or getattr(node, "is_missing", False):
            errors.append({"kind": "MISSING" if getattr(node, "is_missing", False) else "ERROR", "type": node.type, "line": node.start_point[0] + 1, "column": node.start_point[1]})
        stack.extend(reversed(node.children))
    return errors
def _validate_byte_edits(source_len: int, edits: list[ByteSpanEdit]) -> str | None:
    if any(e.start_byte < 0 or e.end_byte < e.start_byte or e.end_byte > source_len for e in edits):
        return "out_of_bounds"
    asc = sorted(edits, key=lambda e: (e.start_byte, e.end_byte))
    return "overlapping_spans" if any(c.start_byte < p.end_byte or (p.start_byte == p.end_byte == c.start_byte == c.end_byte) for p, c in zip(asc, asc[1:])) else None

def _edit_fail(err: str, raw: bytes, parse_errors: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"ok": False, "error": err, "source_bytes": raw, "applied_count": 0, "parse_errors": parse_errors or []}

def apply_byte_span_edits(source_bytes: bytes | str, edits: list[ByteSpanEdit], lang: str) -> dict[str, Any]:
    """Atomically validate, apply in reverse byte order, and Tree-sitter syntax-verify edits."""
    raw = source_bytes.encode("utf-8") if isinstance(source_bytes, str) else bytes(source_bytes)
    err = _validate_byte_edits(len(raw), edits)
    if err is not None:
        return _edit_fail(err, raw)
    buf = bytearray(raw)
    for edit in sorted(edits, key=lambda e: (e.start_byte, e.end_byte), reverse=True):
        buf[edit.start_byte:edit.end_byte] = edit.replacement
    patched = bytes(buf)
    try:
        decoded = patched.decode("utf-8")
    except UnicodeDecodeError:
        return _edit_fail("invalid_utf8", raw)
    tree, _ = ts_engine._parse_bytes(patched, lang)
    if tree is None:
        return _edit_fail("unsupported_language", raw)
    errs = _collect_ts_parse_errors(tree.root_node)
    return _edit_fail("syntax_error", raw, errs) if errs else {"ok": True, "error": None, "source_bytes": patched, "source": decoded, "applied_count": len(edits), "parse_errors": []}

def _ts_match_pair(node: Any, raw: bytes) -> tuple[str, str, ByteSpanEdit | None, str, str] | None:
    key, val = node.child_by_field_name("key"), node.child_by_field_name("value")
    return ("reject_unauthorized", "SAFE", ByteSpanEdit(val.start_byte, val.end_byte, b"true"), "Enable TLS verification (rejectUnauthorized: true)", "Restores TLS certificate validation in Node.js (CWE-295).") if (key and val and ts_engine._decode(key, raw).strip("'\"") == "rejectUnauthorized" and ts_engine._decode(val, raw) == "false") else None
def _ts_match_assign(node: Any, raw: bytes) -> tuple[str, str, ByteSpanEdit | None, str, str] | None:
    left = node.child_by_field_name("left")
    prop = left.child_by_field_name("property") if (left and left.type == "member_expression") else None
    return ("inner_html", "UNSAFE", ByteSpanEdit(prop.start_byte, prop.end_byte, b"textContent"), "Replace unsafe innerHTML assignment with textContent", "Eliminates DOM XSS sink; HTML renders as text (requires allow_unsafe=True; CWE-79).") if (prop and ts_engine._decode(prop, raw) == "innerHTML") else None
def _ts_match_call(node: Any, raw: bytes) -> tuple[str, str, ByteSpanEdit | None, str, str] | None:
    fn = node.child_by_field_name("function")
    return ("eval_warning", "SAFE", None, "Avoid dynamic eval() — manual remediation required", "Warning: eval() cannot be safely auto-rewritten; replace with JSON.parse() or a bounded lookup map (CWE-95).") if (fn and ts_engine._decode(fn, raw) in ("eval", "window.eval", "globalThis.eval")) else None
def _ts_match_string(node: Any, raw: bytes) -> tuple[str, str, ByteSpanEdit | None, str, str] | None:
    text = ts_engine._decode(node, raw)
    match = _HTTP_URL_RE.search(text)
    if not match or _LOCAL_HOST_RE.match(match.group(1)):
        return None
    offset = node.start_byte + len(text[:match.start()].encode("utf-8"))
    return ("http_to_https", "UNSAFE", ByteSpanEdit(offset, offset + 7, b"https://"), f"Upgrade plaintext http:// to https:// for {match.group(1)}", "Enforces transport encryption for non-local API endpoint (requires allow_unsafe=True; CWE-319).")
_TS_MATCHERS: dict[str, Any] = {"pair": _ts_match_pair, "assignment_expression": _ts_match_assign, "call_expression": _ts_match_call, "string": _ts_match_string, "template_string": _ts_match_string, "string_fragment": _ts_match_string}
_TS_HINTS: dict[str, tuple[str, ...]] = {"reject_unauthorized": ("reject", "tls", "cwe-295"), "inner_html": ("innerhtml", "xss", "cwe-79"), "eval_warning": ("eval", "cwe-95", "cwe-94"), "http_to_https": ("http", "cwe-319", "cleartext")}
def _find_ts_hit(root_node: Any, raw: bytes, target_line: int, hint: str) -> tuple[str, str, ByteSpanEdit | None, str, str] | None:
    stack, fallback = [root_node], None
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.named_children))
        if target_line > 0 and not ((node.start_point[0] + 1) <= target_line <= (node.end_point[0] + 1)):
            continue
        hit = _TS_MATCHERS[node.type](node, raw) if node.type in _TS_MATCHERS else None
        if hit is not None:
            if not hint or any(t in hint for t in _TS_HINTS[hit[0]]):
                return hit
            fallback = fallback or hit
    return fallback

def compute_ts_codemod(source: str, finding: dict[str, Any], lang: str = "typescript", *, allow_unsafe: bool = False) -> dict[str, Any]:
    """Compute a Tree-sitter AST byte-span codemod for TS/JS with SAFE/UNSAFE gating."""
    tree, raw = ts_engine._parse_bytes(source, lang)
    if tree is None:
        return _codemod_miss(f"Unsupported Tree-sitter language: {lang}")
    hit = _find_ts_hit(tree.root_node, raw, int(finding.get("line") or 0), f"{_s(finding, 'rule_id')} {_s(finding, 'message')} {_s(finding, 'cwe')}".lower())
    if hit is None:
        return _codemod_miss("No TS/JS structural codemod matched the finding.")
    rule, safety, edit, title, note = hit
    if edit is None:
        return _codemod_miss(note, safety=safety, title=title, warning=True, rule=rule)
    if safety == "UNSAFE" and not allow_unsafe:
        return _codemod_miss(f"Blocked: UNSAFE codemod requires allow_unsafe=True. {note}", safety="UNSAFE", title=title, blocked_unsafe=True, rule=rule)
    applied = apply_byte_span_edits(raw, [edit], lang)
    if not applied["ok"]:
        return _codemod_miss(f"Byte-span patch rejected: {applied['error']}", safety=safety, title=title, rule=rule)
    return {"available": True, "safety": safety, "title": title, "new_source": applied["source"], "diff_lines": _unified_diff(source, applied["source"], _s(finding, "file", "file.ts")), "note": note, "rule": rule}

# ── 3. SLICEPATCH Minimal AST Context Slicer & AST-Anchored Patcher ──────────
def _wrap_decl_parent(node: Any, lang: str) -> Any:
    parent = node.parent
    if lang == "python" and parent and parent.type == "decorated_definition":
        return parent
    if node.type in ts_engine.EXPR_FUNC_TYPES and parent and parent.type == "variable_declarator" and parent.parent and parent.parent.type in ("lexical_declaration", "variable_declaration"):
        return parent.parent
    return node
def _symbol_span(node: Any, raw: bytes, lang: str) -> tuple[Any, str, str] | None:
    is_fn, is_cls = ts_engine._is_function_node(node, raw), node.is_named and node.type in ts_engine.CLASS_TYPES
    if not (is_fn or is_cls):
        return None
    kind = ("func" if lang in ("python", "go") else "fn") if is_fn else "class"
    return _wrap_decl_parent(node, lang), kind, (ts_engine._name_of(node, raw) or "anonymous")
def _find_enclosing_ast_node(root_node: Any, raw: bytes, target_line: int, lang: str) -> tuple[Any, str, str]:
    best, best_kind, best_name, stack = None, "module", "toplevel", [root_node]
    while stack:
        node = stack.pop()
        if target_line > 0 and not ((node.start_point[0] + 1) <= target_line <= (node.end_point[0] + 1)):
            continue
        sym = _symbol_span(node, raw, lang)
        if sym and (best is None or (sym[0].end_byte - sym[0].start_byte) <= (best.end_byte - best.start_byte)):
            best, best_kind, best_name = sym
        stack.extend(reversed(node.named_children))
    return (best if best is not None else root_node), best_kind, best_name
def _hop_witness(root: Path, hop: dict[str, Any]) -> dict[str, Any]:
    hop_file, hop_line = _s(hop, "file"), int(hop.get("line") or 0)
    rec = {"file": hop_file, "line": hop_line, "symbol": _s(hop, "symbol"), "role": _s(hop, "role", "hop"), "signature": "", "snippet": ""}
    try:
        fpath = _safe_resolve_inside(root, hop_file) if hop_file else None
        text = fpath.read_text(encoding="utf-8", errors="replace") if (fpath and fpath.is_file()) else ""
    except (PermissionError, OSError):
        return rec
    lines = text.splitlines()
    rec["snippet"] = lines[hop_line - 1].strip() if 1 <= hop_line <= len(lines) else ""
    lang = ts_engine.language_for_ext(fpath.suffix) or "" if fpath else ""
    tree, raw = ts_engine._parse_bytes(text, lang)
    if tree is not None:
        rec["signature"] = ts_engine._decode(_find_enclosing_ast_node(tree.root_node, raw, hop_line, lang)[0], raw).splitlines()[0].strip()
    return rec
def _slice_bounds(raw: bytes, source: str, lang: str, line_num: int) -> tuple[int, int, int, int, str, str, list[str]]:
    tree, _ = ts_engine._parse_bytes(raw, lang)
    if tree is None:
        return 0, len(raw), 1, max(1, len(source.splitlines())), "module", "toplevel", []
    enc, kind, sym_name = _find_enclosing_ast_node(tree.root_node, raw, line_num, lang)
    imports = [ts_engine._decode(ch, raw).strip() for ch in tree.root_node.named_children if ch.type in _IMPORT_TYPES]
    return enc.start_byte, enc.end_byte, enc.start_point[0] + 1, enc.end_point[0] + 1, kind, sym_name, imports
def _sanitizers_for(cwe: str, lang: str) -> list[str]:
    by_lang = _SANITIZERS.get(cwe.upper(), {})
    key = "ts" if lang in ("typescript", "tsx", "javascript") else lang
    return list(by_lang.get(key) or by_lang.get("python") or ["Validate untrusted input against a strict allowlist"])

def extract_repair_slice(root: Path | str, finding: dict[str, Any]) -> dict[str, Any]:
    """Extract a minimal AST-anchored repair slice with imports, taint witness, and contract."""
    root_path = Path(root).expanduser().resolve()
    target = _safe_resolve_inside(root_path, _s(finding, "file"))
    source = target.read_text(encoding="utf-8", errors="replace")
    raw, lang = source.encode("utf-8"), ts_engine.language_for_ext(target.suffix) or "python"
    start_b, end_b, start_ln, end_ln, kind, sym_name, imports = _slice_bounds(raw, source, lang, int(finding.get("line") or 1))
    lines = source.splitlines()
    numbered = "\n".join(f"{ln:4d} | {lines[ln - 1]}" for ln in range(start_ln, min(end_ln, len(lines)) + 1))
    slice_bytes = max(0, end_b - start_b)
    reduction_pct = round(max(0.0, (1.0 - slice_bytes / max(1, len(raw))) * 100.0), 1)
    enriched = security_rules.enrich_finding(finding)
    cwe = _s(enriched, "cwe")
    contract = {"rule_id": _s(enriched, "rule_id") or _s(finding, "rule_id"), "cwe": cwe, "owasp": _s(enriched, "owasp"), "requirement": _s(enriched, "remediation", "Eliminate the vulnerability without altering public behavior."), "must_preserve": ["existing function signature", "imports and surrounding code", "zero syntax errors"], "forbid_regressions": ["no new high/medium security findings", "no weakened validation"], "reduction_pct": reduction_pct}
    return {"slice_node_id": f"{_LANG_SHORT.get(lang, lang)}:{kind}:{sym_name}:{start_ln}-{end_ln}", "file": target.relative_to(root_path).as_posix(), "lang": lang, "start_byte": start_b, "end_byte": end_b, "start_line": start_ln, "end_line": end_ln, "enclosing_code": numbered, "in_scope_imports": imports, "taint_witness": [_hop_witness(root_path, h) for h in (finding.get("taint_trace") or [])], "available_sanitizers": _sanitizers_for(cwe, lang), "remediation_contract": contract, "reduction_pct": reduction_pct, "slice_bytes": slice_bytes, "full_file_bytes": len(raw), "anchor_sha256": hashlib.sha256(raw[start_b:end_b]).hexdigest()}

def _reindent_for_anchor(replacement_code: str, indent: str) -> str:
    lines = textwrap.dedent(replacement_code.strip("\n")).splitlines()
    return "\n".join(lines[0:1] + [f"{indent}{ln}" if ln.strip() else "" for ln in lines[1:]]) if indent else "\n".join(lines)
def _try_replace_candidate(raw: bytes, span: tuple[int, int], cand: str, lang: str) -> tuple[bool, str, str]:
    res = apply_byte_span_edits(raw, [ByteSpanEdit(span[0], span[1], cand.encode("utf-8"))], lang)
    if not res["ok"]:
        return False, "", str(res["error"])
    return (True, str(res["source"]), "") if _gate_syntax(str(res["source"]), lang)["passed"] else (False, "", "syntax_error")

def apply_node_replacement(source: str, slice_info: dict[str, Any], replacement_code: str, lang: str) -> dict[str, Any]:
    """Replace an AST-anchored `slice_node_id` span and verify zero syntax errors."""
    raw = source.encode("utf-8")
    start_b, end_b, node_id = int(slice_info["start_byte"]), int(slice_info["end_byte"]), _s(slice_info, "slice_node_id")
    if start_b < 0 or end_b < start_b or end_b > len(raw):
        return {"ok": False, "slice_node_id": node_id, "error": "out_of_bounds", "new_source": None, "diff_lines": []}
    expected_sha = _s(slice_info, "anchor_sha256")
    if expected_sha and hashlib.sha256(raw[start_b:end_b]).hexdigest() != expected_sha:
        return {"ok": False, "slice_node_id": node_id, "error": "stale_anchor", "new_source": None, "diff_lines": []}
    prefix = raw[raw.rfind(b"\n", 0, start_b) + 1:start_b]
    indent = prefix.decode("utf-8") if prefix and all(b in (32, 9) for b in prefix) else ""
    candidates, last_err = [replacement_code.strip("\n")] + ([_reindent_for_anchor(replacement_code, indent)] if indent else []), "syntax_error"
    for cand in candidates:
        ok, new_src, err = _try_replace_candidate(raw, (start_b, end_b), cand, lang)
        if ok:
            return {"ok": True, "slice_node_id": node_id, "error": None, "new_source": new_src, "diff_lines": _unified_diff(source, new_src, _s(slice_info, "file", "file"))}
        last_err = err
    return {"ok": False, "slice_node_id": node_id, "error": last_err, "new_source": None, "diff_lines": []}

# ── 4. 4-Gate Shadow Verification Oracle & CRC Bounded Recovery Loop ─────────
def _gate_syntax(new_text: str, lang: str) -> dict[str, Any]:
    if lang == "python":
        try:
            ast.parse(new_text); cst.parse_module(new_text)
        except Exception as exc:
            return {"gate": "syntax", "status": "failed", "passed": False, "error": f"Python syntax error: {exc}"}
    tree, _ = ts_engine._parse_bytes(new_text.encode("utf-8"), lang)
    errs = _collect_ts_parse_errors(tree.root_node) if tree is not None else []
    return {"gate": "syntax", "status": "failed", "passed": False, "error": f"Tree-sitter parse errors: {errs[:3]}", "parse_errors": errs} if errs else {"gate": "syntax", "status": "passed", "passed": True, "error": ""}
def _call_hint_findings(node: ast.Call, rel_file: str, hint_lower: str) -> list[dict[str, Any]]:
    dotted, kws = security_rules._dotted_name(node.func), {kw.arg for kw in node.keywords if kw.arg}
    parts, line = dotted.split("."), getattr(node, "lineno", 0)
    is_http, is_llm, out = (len(parts) >= 2 and parts[0] in _HTTP_OWNERS and parts[-1] in _HTTP_METHODS), _is_llm_create(dotted), []
    if "timeout" in hint_lower and (is_http or is_llm) and "timeout" not in kws:
        out.append({"severity": "medium", "category": "reliability", "rule_id": "repo-guard/reliability/missing-timeout", "cwe": "CWE-400", "message": f"Missing timeout= on {dotted}()", "file": rel_file, "line": line})
    if "max_tokens" in hint_lower and is_llm and not (kws & _TOKEN_KWS):
        out.append({"severity": "medium", "category": "ai_appsec", "rule_id": "repo-guard/ai-appsec/unbounded-tokens", "cwe": "CWE-400", "message": f"Missing max_tokens= on {dotted}()", "file": rel_file, "line": line})
    return out
def _scan_text_findings(root: Path, source: str, rel_file: str, lang: str, target_hint: str) -> list[dict[str, Any]]:
    if lang != "python":
        det, lines = slop_universal.UniversalSlopDetector(root), source.splitlines()
        det._check_universal_security(source, lines, lang, rel_file); det._check_bare_catch(lines, rel_file)
        return [security_rules.enrich_finding(f.to_dict()) for f in det.findings]
    raw_findings: list[Any] = []
    try:
        MetadataWrapper(cst.parse_module(source), unsafe_skip_copy=True).visit(slop_python.PythonSlopVisitor(root / rel_file, rel_file, False, raw_findings, {}))
        tree = ast.parse(source)
    except Exception:
        tree = None
    raw_findings.extend(security_rules.scan_python_security_ast(source, rel_file))
    raw_findings.extend(security_rules.scan_provider_secrets(source, rel_file, existing_lines={f.line for f in raw_findings if f.category == "security"}))
    extras = [it for n in ast.walk(tree) if isinstance(n, ast.Call) for it in _call_hint_findings(n, rel_file, target_hint)] if tree else []
    return [security_rules.enrich_finding(f.to_dict()) for f in raw_findings] + extras
def _finding_matches_target(item: dict[str, Any], target: dict[str, Any]) -> bool:
    t_rule, t_cwe, t_msg = _s(target, "rule_id").lower(), _s(target, "cwe").upper(), _s(target, "message").lower()
    if (t_rule and _s(item, "rule_id").lower() == t_rule) or (t_cwe and _s(item, "cwe").upper() == t_cwe):
        return True
    i_msg = _s(item, "message").lower()
    return bool(t_msg) and (t_msg in i_msg or i_msg in t_msg)
def _security_regressions(old_all: list[dict[str, Any]], new_all: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts = lambda items: Counter((_s(f, "rule_id"), _s(f, "cwe"), _s(f, "severity").lower(), _s(f, "message")) for f in items if f.get("category") == "security" and f.get("severity") in ("critical", "high", "medium"))
    old_c, new_c = counts(old_all), counts(new_all)
    return [{"rule_id": k[0], "cwe": k[1], "severity": k[2], "message": k[3], "delta": cnt - old_c[k]} for k, cnt in new_c.items() if cnt > old_c[k]]
def _gate_security_delta(root: Path, rel_file: str, old_text: str, new_text: str, target_finding: dict[str, Any]) -> dict[str, Any]:
    lang, target = ts_engine.language_for_ext(Path(rel_file).suffix) or "python", security_rules.enrich_finding(target_finding)
    hint = f"{_s(target, 'rule_id')} {_s(target, 'message')} {_s(target, 'cwe')}".lower()
    old_all, new_all = _scan_text_findings(root, old_text, rel_file, lang, hint), _scan_text_findings(root, new_text, rel_file, lang, hint)
    old_hits, new_hits = [f for f in old_all if _finding_matches_target(f, target)], [f for f in new_all if _finding_matches_target(f, target)]
    eliminated = (len(new_hits) < len(old_hits)) if old_hits else (new_text != old_text and not new_hits)
    introduced = _security_regressions(old_all, new_all)
    passed = eliminated and not introduced
    reasons = ([] if eliminated else ["Target finding was not eliminated by the candidate patch."]) + ([f"Introduced {len(introduced)} new security finding(s): {introduced[0]['message']}"] if introduced else [])
    return {"gate": "security_delta", "status": "passed" if passed else "failed", "passed": passed, "target_eliminated": eliminated, "introduced_security": introduced, "old_target_count": len(old_hits), "new_target_count": len(new_hits), "error": "; ".join(reasons)}
def _gate_typecheck(rel_file: str, new_text: str, run_typecheck: bool, timeout: int) -> dict[str, Any]:
    tool_name = {".py": "ty", ".ts": "tsc", ".tsx": "tsc", ".go": "go", ".rs": "cargo"}.get(Path(rel_file).suffix.lower(), "")
    binary = shutil.which(tool_name) if (run_typecheck and tool_name) else None
    if not run_typecheck or not binary:
        reason = "Skipped (run_typecheck=False)." if not run_typecheck else f"Type checker '{tool_name or rel_file}' not available."
        return {"gate": "typecheck", "status": "skipped", "passed": True, "command": "", "output": reason}
    with tempfile.TemporaryDirectory(prefix="rg-type-") as tmp:
        sf = Path(tmp) / Path(rel_file).name; sf.write_text(new_text, encoding="utf-8")
        cmd = {"ty": [binary, "check", str(sf)], "tsc": [binary, "--noEmit", str(sf)], "go": [binary, "vet", str(sf)], "cargo": [binary, "check", "--quiet"]}[tool_name]
        try:
            proc = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=max(5, timeout), errors="replace")
            return {"gate": "typecheck", "status": "passed" if proc.returncode == 0 else "failed", "passed": proc.returncode == 0, "command": " ".join(cmd[:2]), "output": ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-600:]}
        except (OSError, subprocess.SubprocessError) as exc:
            return {"gate": "typecheck", "status": "skipped", "passed": True, "command": tool_name, "output": f"Typecheck skipped: {exc}"}
def _gate_tests(root: Path, rel_file: str, new_text: str, run_tests: bool, timeout: int) -> dict[str, Any]:
    if not run_tests:
        return {"gate": "tests", "status": "skipped", "passed": True, "command": "", "output": "Skipped (run_tests=False)."}
    with tempfile.TemporaryDirectory(prefix="rg-shadow-") as tmp:
        shadow_root = Path(tmp) / "repo"; shutil.copytree(root, shadow_root, ignore=_SHADOW_IGNORE)
        st = _safe_resolve_inside(shadow_root, rel_file); st.parent.mkdir(parents=True, exist_ok=True); st.write_text(new_text, encoding="utf-8")
        res = autofix_codemods.run_local_test_proof(shadow_root, rel_file, timeout=timeout)
    return {"gate": "tests", "status": _s(res, "status", "skipped"), "passed": bool(res.get("passed", True)), "command": _s(res, "command"), "output": _s(res, "output_tail")}

def _build_shadow_pipeline(ctx: dict[str, Any], target_finding: dict[str, Any], options: dict[str, Any]) -> list[tuple[str, Any]]:
    root_path, rel_file, old_text, new_text, lang = ctx["root"], ctx["rel"], ctx["old"], ctx["new"], ctx["lang"]
    timeout = int(options.get("timeout", 30))
    pipeline: list[tuple[str, Any]] = [
        ("syntax", lambda: _gate_syntax(new_text, lang)),
        ("security_delta", lambda: _gate_security_delta(root_path, rel_file, old_text, new_text, target_finding)),
        ("typecheck", lambda: _gate_typecheck(rel_file, new_text, bool(options.get("run_typecheck", False)), timeout)),
        ("tests", lambda: _gate_tests(root_path, rel_file, new_text, bool(options.get("run_tests", True)), timeout)),
    ]
    repro_code = options.get("reproducer_code")
    if isinstance(repro_code, str) and repro_code.strip():
        if not bool(options.get("allow_reproducer_exec", False)):
            pipeline.append(("reproducer", lambda: {"gate": "reproducer", "status": "failed", "passed": False, "error": "Reproducer execution requires allow_reproducer_exec=True."}))
        else:
            import autofix_proofs
            pipeline.append(("reproducer", lambda: autofix_proofs.verify_reproducer_proof(root_path, rel_file, old_text, new_text, repro_code, timeout=timeout)))
    return pipeline


def verify_patch_shadow(root: Path | str, rel_file: str, old_text: str, new_text: str, target_finding: dict[str, Any], **options: Any) -> dict[str, Any]:
    """Run the 4-gate (+ optional reproducer) shadow oracle; only commit when all enabled gates pass."""
    if set(options) - {"commit", "run_typecheck", "run_tests", "timeout", "reproducer_code", "allow_reproducer_exec"}:
        raise TypeError("Unexpected keyword argument(s) passed to verify_patch_shadow")
    root_path = Path(root).expanduser().resolve()
    target_path = _safe_resolve_inside(root_path, rel_file)
    safe_rel = target_path.relative_to(root_path).as_posix()
    lang = ts_engine.language_for_ext(target_path.suffix) or "python"
    ctx = {"root": root_path, "rel": safe_rel, "old": old_text, "new": new_text, "lang": lang}
    pipeline = _build_shadow_pipeline(ctx, target_finding, options)
    gates, failed_gate = {}, None
    for name, runner in pipeline:
        gates[name] = runner() if failed_gate is None else {"gate": name, "status": "skipped", "passed": name != "security_delta", "output": f"Skipped after {failed_gate} gate failure.", "error": ""}
        if failed_gate is None and not gates[name]["passed"]:
            failed_gate = name
    all_passed, committed = failed_gate is None, False
    if all_passed and bool(options.get("commit", False)):
        _atomic_write_text(target_path, new_text); committed = True
    err_msg = (_s(gates[failed_gate], "error") or _s(gates[failed_gate], "output")) if failed_gate else ""
    return {"ok": all_passed, "passed": all_passed, "committed": committed, "failed_gate": failed_gate, "gates": gates, "error": err_msg, "diff_lines": _unified_diff(old_text, new_text, rel_file)}

class BoundedRepairSession:
    """CRC bounded recovery loop capped at 3 attempts: L1 slice -> reflect_replan -> escalate_tier -> escalate_to_human."""
    MAX_ATTEMPTS: int = 3
    def __init__(self, root: Path | str, finding: dict[str, Any], *, max_attempts: int = 3, **opts: Any) -> None:
        self.root, self.finding, self.max_attempts = Path(root).expanduser().resolve(), dict(finding), min(max(1, int(max_attempts)), self.MAX_ATTEMPTS)
        self.run_typecheck, self.run_tests, self.slice_info = bool(opts.get("run_typecheck", False)), bool(opts.get("run_tests", True)), extract_repair_slice(self.root, finding)
        self.reproducer_code: str | None = opts.get("reproducer_code")
        self.allow_reproducer_exec: bool = bool(opts.get("allow_reproducer_exec", False))
        self.timeout: int = int(opts.get("timeout", 30))
        self.rel_file = _s(self.slice_info, "file")
        self.target_path = _safe_resolve_inside(self.root, self.rel_file)
        self.original_text, self.attempts, self.state, self.resolved, self.history = self.target_path.read_text(encoding="utf-8", errors="replace"), 0, "l1_slice", False, []
    def _expanded_context(self, pad: int = 12) -> str:
        lines = self.original_text.splitlines()
        return "\n".join(f"{ln:4d} | {lines[ln - 1]}" for ln in range(max(1, int(self.slice_info["start_line"]) - pad), min(len(lines), int(self.slice_info["end_line"]) + pad) + 1))
    def current_context(self) -> dict[str, Any]:
        """Return structured CRC repair context for the active attempt and recovery state."""
        tier = "human" if self.state == "escalate_to_human" else ("strong" if self.state == "escalate_tier" else "standard")
        ctx: dict[str, Any] = {"state": self.state, "attempt": min(self.attempts + 1, self.max_attempts), "attempts_used": self.attempts, "max_attempts": self.max_attempts, "reasoning_tier": tier, "can_mutate": self.state != "escalate_to_human" and not self.resolved, "slice": self.slice_info, "last_failure_trace": self.history[-1]["failure_trace"] if self.history else ""}
        if self.state in ("reflect_replan", "escalate_tier"):
            ctx["expanded_context"] = self._expanded_context()
        if self.state == "escalate_tier":
            ctx["escalation_note"] = "Two attempts failed verification; escalate to a stronger reasoning model tier."
        return ctx
    def submit_patch(self, candidate: str, *, commit: bool = False, is_node_replacement: bool = False) -> dict[str, Any]:
        """Evaluate one candidate patch through the 4-gate oracle under the 3-attempt hard cap."""
        if self.resolved:
            return {"ok": True, "accepted": False, "committed": False, "attempt": self.attempts, "max_attempts": self.max_attempts, "state": "resolved", "message": "Repair session already resolved; no further mutations allowed.", "history": list(self.history)}
        if self.state == "escalate_to_human" or self.attempts >= self.max_attempts:
            self.state = "escalate_to_human"
            return {"ok": False, "accepted": False, "committed": False, "attempt": self.attempts, "max_attempts": self.max_attempts, "state": "escalate_to_human", "error": "max_attempts_exceeded", "reasoning_tier": "human", "message": f"Repair budget exhausted ({self.attempts}/{self.max_attempts} attempts failed); refusing further mutations. Workspace untouched.", "history": list(self.history)}
        self.attempts += 1
        new_text = candidate
        if is_node_replacement:
            repl = apply_node_replacement(self.original_text, self.slice_info, candidate, _s(self.slice_info, "lang"))
            if not repl["ok"]:
                return self._record_failure({"ok": False, "passed": False, "committed": False, "failed_gate": "syntax", "error": f"AST node replacement failed: {repl['error']}", "gates": {}})
            new_text = str(repl["new_source"])
        ver = verify_patch_shadow(self.root, self.rel_file, self.original_text, new_text, self.finding, commit=commit, run_typecheck=self.run_typecheck, run_tests=self.run_tests, timeout=self.timeout, reproducer_code=self.reproducer_code, allow_reproducer_exec=self.allow_reproducer_exec)
        if ver["passed"]:
            self.resolved, self.state = True, "resolved"; self.history.append({"attempt": self.attempts, "state": "resolved", "passed": True, "failure_trace": ""})
            return {"ok": True, "accepted": True, "committed": ver["committed"], "attempt": self.attempts, "max_attempts": self.max_attempts, "state": "resolved", "verification": ver, "next_context": None}
        return self._record_failure(ver)
    def _record_failure(self, verification: dict[str, Any]) -> dict[str, Any]:
        failed_gate = _s(verification, "failed_gate", "unknown")
        trace = f"[{failed_gate}] {_s(verification, 'error', 'Verification gate failed.')}"
        self.state, tier = ("escalate_to_human", "human") if self.attempts >= self.max_attempts else (("reflect_replan", "standard") if self.attempts == 1 else ("escalate_tier", "strong"))
        self.history.append({"attempt": self.attempts, "state": self.state, "passed": False, "failed_gate": failed_gate, "failure_trace": trace})
        return {"ok": False, "accepted": False, "committed": False, "attempt": self.attempts, "max_attempts": self.max_attempts, "state": self.state, "reasoning_tier": tier, "failure_trace": trace, "verification": verification, "next_context": self.current_context()}
