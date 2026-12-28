#!/usr/bin/env python3
"""
security_rules — Zero-dependency SOTA offline SAST (OWASP 2025 / CWE Top 25) & remediation KB.

Provides:
1. High-precision provider secret detection (AWS, GitHub, OpenAI/Anthropic, Stripe,
   Google, Slack, PyPI, npm, PEM private keys, credentialed DB URLs).
2. Python AST offline SAST rules (SQLi CWE-89, OS Command Injection CWE-78,
   Deserialization CWE-502 incl. pickle/yaml/torch.load, TLS verify=False CWE-295,
   Weak Hash CWE-328, JWT verify=False CWE-347, Tarfile Zip-Slip CWE-22,
   Insecure Tempfile CWE-377, World-Writable chmod CWE-732, XXE CWE-611, XSS CWE-79).
3. Multi-language offline SAST patterns (DOM XSS, new Function, rejectUnauthorized: false,
   JS template SQLi, weak crypto hashes, shell: true spawns).
4. Canonical CWE + OWASP 2025 + Remediation enrichment for all repo-guard findings.
"""
from __future__ import annotations

import ast
import math
import re
from bisect import bisect_right
from typing import Any

import security_feeds
from security_rule_catalog import (
    CATEGORY_META as _CATEGORY_META,
    PLACEHOLDER_MARKERS as _PLACEHOLDER_MARKERS,
    PROVIDER_SECRET_PATTERNS as _PROVIDER_SECRET_PATTERNS,
    RULE_META as _RULE_META,
    UNIVERSAL_SECURITY_PATTERNS as _UNIVERSAL_SECURITY_PATTERNS,
)
from slop_models import SlopFinding

_SQL_VERBS_RE = re.compile(
    r"\b(?:SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+(?:TABLE|DATABASE)|UNION\s+SELECT)\b",
    re.IGNORECASE,
)
_SQL_METHODS = frozenset({"execute", "executemany", "executescript", "raw"})
_SAFE_YAML_LOADERS = frozenset({"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"})
_PICKLE_MODS = frozenset({"pickle", "_pickle", "cPickle", "dill", "cloudpickle"})
_PICKLE_FUNCS = frozenset({"load", "loads"})

__all__ = [
    "enrich_finding",
    "is_placeholder_secret",
    "scan_provider_secrets",
    "scan_python_security_ast",
    "scan_universal_security_patterns",
    "shannon_entropy",
    "_PROVIDER_SECRET_PATTERNS",
    "_dotted_name",
]


def shannon_entropy(value: str) -> float:
    """Compute Shannon entropy (bits/char) for secret-likelihood checks."""
    if not value:
        return 0.0
    counts: dict[str, int] = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    length = len(value)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def is_placeholder_secret(value: str) -> bool:
    """Return True if a string looks like an example/template placeholder rather than a secret."""
    low = value.strip().lower()
    if len(low) < 4:
        return True
    if any(marker in low for marker in _PLACEHOLDER_MARKERS):
        return True
    return len(set(low)) <= 2


def _offset_in_ranges(offset: int, starts: list[int], ranges: list[tuple[int, int]]) -> bool:
    """Return True if `offset` lies inside any sorted `[start, end)` byte span."""
    pos = bisect_right(starts, offset) - 1
    return pos >= 0 and ranges[pos][0] <= offset < ranges[pos][1]


def _match_in_comment(
    line: str,
    start_col: int,
    byte_offset: int,
    comment_starts: list[int],
    comment_ranges: list[tuple[int, int]] | None,
) -> bool:
    """Return True when a regex match at `start_col` falls inside a parsed comment range."""
    if not comment_ranges:
        return False
    m_byte = byte_offset + len(line[:start_col].encode("utf-8"))
    return _offset_in_ranges(m_byte, comment_starts, comment_ranges)


def _has_real_secret_match(
    line: str, label: str, pattern: re.Pattern[str],
    comment_ctx: tuple[int, list[int], list[tuple[int, int]] | None],
) -> bool:
    byte_offset, comment_starts, comment_ranges = comment_ctx
    for match in pattern.finditer(line):
        token = match.group(1) if match.lastindex else match.group(0)
        if label != "Private Key Material" and is_placeholder_secret(token):
            continue
        if not _match_in_comment(line, match.start(), byte_offset, comment_starts, comment_ranges):
            return True
    return False


def _match_provider_secret_line(
    line: str,
    byte_offset: int,
    comment_starts: list[int],
    comment_ranges: list[tuple[int, int]] | None,
    patterns: tuple[tuple[str, str, re.Pattern[str]], ...] | None = None,
) -> tuple[str, str] | None:
    """Return `(label, cwe)` for the first non-placeholder provider secret on `line`, else None."""
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "//", "/*", "*")):
        return None
    active = patterns if patterns is not None else security_feeds.get_provider_secret_patterns(_PROVIDER_SECRET_PATTERNS)
    ctx = (byte_offset, comment_starts, comment_ranges)
    for label, cwe, pattern in active:
        if _has_real_secret_match(line, label, pattern, ctx):
            return label, cwe
    return None


def scan_provider_secrets(
    source: str,
    rel_path: str,
    comment_ranges: list[tuple[int, int]] | None = None,
    existing_lines: set[int] | None = None,
) -> list[SlopFinding]:
    """Detect high-confidence cloud/API provider tokens, private keys, and DB creds."""
    findings: list[SlopFinding] = []
    seen = set(existing_lines or ())
    starts = [s for s, _ in (comment_ranges or ())]
    active_patterns = security_feeds.get_provider_secret_patterns(_PROVIDER_SECRET_PATTERNS)
    byte_offset = 0
    for idx, raw_line in enumerate(source.split("\n"), 1):
        line = raw_line.rstrip("\r")
        if idx not in seen:
            hit = _match_provider_secret_line(line, byte_offset, starts, comment_ranges, active_patterns)
            if hit:
                seen.add(idx)
                findings.append(SlopFinding(
                    severity="high",
                    category="security",
                    message=f"Hardcoded secret ({hit[0]}) detected [{hit[1]}]",
                    file=rel_path,
                    line=idx,
                    confidence=0.96,
                ))
        byte_offset += len(raw_line.encode("utf-8")) + 1
    return findings


def _dotted_name(node: ast.AST) -> str:
    """Resolve an `ast.Name` / `ast.Attribute` (and chained `Call`) into a dotted string."""
    parts: list[str] = []
    cur: ast.AST | None = node
    while isinstance(cur, (ast.Attribute, ast.Call)):
        if isinstance(cur, ast.Call):
            cur = cur.func
        else:
            parts.append(cur.attr)
            cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _kwarg_map(call: ast.Call) -> dict[str, ast.AST]:
    """Return `{keyword_name: value_node}` for keyword arguments of a call."""
    return {kw.arg: kw.value for kw in call.keywords if kw.arg}


def _is_bool_const(node: ast.AST | None, expected: bool) -> bool:
    """Return True if `node` is the exact Python boolean literal `expected`."""
    return isinstance(node, ast.Constant) and node.value is expected


def _expr_contains_sql(node: ast.AST) -> bool:
    """Return True if a dynamic string expression embeds a SQL verb."""
    chunks: list[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            chunks.append(sub.value)
    return bool(_SQL_VERBS_RE.search(" ".join(chunks)))


def _is_dynamic_sql_arg(node: ast.AST) -> bool:
    """Return True if `node` dynamically constructs a SQL string via f-string, %, +, or .format."""
    if isinstance(node, ast.JoinedStr):
        return _expr_contains_sql(node)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return _expr_contains_sql(node)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
    ):
        return _expr_contains_sql(node.func.value)
    return False


_VERIFY_FALSE_ATTRS = frozenset({
    "get", "post", "put", "delete", "patch", "request", "Client", "AsyncClient", "decode",
})


def _check_python_deser(
    dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for insecure deserialization (pickle, yaml, torch, etc.)."""
    if dotted.split(".")[0] in _PICKLE_MODS and attr in _PICKLE_FUNCS:
        return ("high", f"Insecure deserialization via '{dotted}()' — arbitrary code execution risk [CWE-502]", 0.92)
    if dotted in ("marshal.loads", "shelve.open", "jsonpickle.decode", "yaml.unsafe_load"):
        return ("high", f"Insecure deserialization via '{dotted}()' [CWE-502]", 0.92)
    if dotted == "yaml.load":
        loader = kwargs.get("Loader")
        loader_name = _dotted_name(loader).split(".")[-1] if loader is not None else ""
        if loader_name not in _SAFE_YAML_LOADERS:
            return ("high", "Insecure deserialization: yaml.load() without SafeLoader [CWE-502]", 0.95)
    if dotted == "torch.load" and not _is_bool_const(kwargs.get("weights_only"), True):
        return ("high", "Insecure deserialization: torch.load() without weights_only=True [CWE-502]", 0.90)
    return None


def _check_python_injection_and_deser(
    call: ast.Call, dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for SQLi, OS command injection, or insecure deserialization."""
    if attr in _SQL_METHODS and call.args and _is_dynamic_sql_arg(call.args[0]):
        return ("high", "Potential SQL injection: dynamically constructed query passed to execute() [CWE-89]", 0.92)
    if dotted in ("os.system", "os.popen"):
        return ("high", f"Dangerous use of '{dotted}()' — risk of command injection [CWE-78]", 0.95)
    return _check_python_deser(dotted, attr, kwargs)


def _check_python_tls_and_crypto(
    dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for TLS/JWT verification bypass or weak cryptographic hashes."""
    if _is_bool_const(kwargs.get("verify"), False) and attr in _VERIFY_FALSE_ATTRS:
        if attr == "decode" and "jwt" in dotted.lower():
            return ("high", "JWT signature verification disabled (verify=False) [CWE-347]", 0.95)
        if attr != "decode":
            return ("high", "TLS certificate verification disabled (verify=False) [CWE-295]", 0.95)
    if dotted == "ssl._create_unverified_context":
        return ("high", "TLS certificate verification disabled via ssl._create_unverified_context() [CWE-295]", 0.95)
    if dotted in ("hashlib.md5", "hashlib.sha1") and not _is_bool_const(kwargs.get("usedforsecurity"), False):
        return ("medium", f"Weak cryptographic hash '{dotted}()' — use SHA-256 or pass usedforsecurity=False [CWE-328]", 0.85)
    return None


def _check_python_fs(
    call: ast.Call, dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for insecure tempfiles, world-writable permissions, or Zip Slip."""
    if dotted == "tempfile.mktemp":
        return ("medium", "Insecure temporary file creation via tempfile.mktemp() [CWE-377]", 0.95)
    if (
        dotted == "os.chmod"
        and len(call.args) >= 2
        and isinstance(call.args[1], ast.Constant)
        and call.args[1].value in (0o777, 0o666)
    ):
        return ("high", f"World-writable file permissions ({oct(call.args[1].value)}) in os.chmod() [CWE-732]", 0.92)
    if attr == "extractall" and "filter" not in kwargs and any(tok in dotted.lower() for tok in ("tar", "tf", "archive")):
        return ("medium", "Tarfile extractall() without filter='data' — Zip Slip path traversal risk [CWE-22]", 0.85)
    return None


def _check_python_markup(
    dotted: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for XXE or template XSS misconfigurations."""
    if dotted.endswith("XMLParser") and _is_bool_const(kwargs.get("resolve_entities"), True):
        return ("high", "XXE vulnerability: XMLParser with resolve_entities=True [CWE-611]", 0.95)
    if dotted.endswith("Environment") and _is_bool_const(kwargs.get("autoescape"), False):
        return ("high", "XSS risk: template Environment initialized with autoescape=False [CWE-79]", 0.92)
    return None


def _check_python_crypto_tls_and_fs(
    call: ast.Call, dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for TLS bypass, weak hashes, insecure tempfiles, perms, XXE, or XSS."""
    return (
        _check_python_tls_and_crypto(dotted, attr, kwargs)
        or _check_python_fs(call, dotted, attr, kwargs)
        or _check_python_markup(dotted, kwargs)
    )


def _check_python_call(call: ast.Call, rel_path: str, out: list[SlopFinding]) -> None:
    """Evaluate one Python `ast.Call` node against offline OWASP/CWE security rules."""
    dotted = _dotted_name(call.func)
    attr = call.func.attr if isinstance(call.func, ast.Attribute) else ""
    kwargs = _kwarg_map(call)
    line = getattr(call, "lineno", 0)
    hit = (
        _check_python_injection_and_deser(call, dotted, attr, kwargs)
        or _check_python_crypto_tls_and_fs(call, dotted, attr, kwargs)
    )
    if hit:
        sev, msg, conf = hit
        out.append(SlopFinding(severity=sev, category="security", message=msg, file=rel_path, line=line, confidence=conf))


def _check_jwt_none_or_unverified(call: ast.Call, rel_path: str, out: list[SlopFinding]) -> None:
    """Detect `jwt.decode(..., options={'verify_signature': False})` or `algorithms=['none']`."""
    dotted = _dotted_name(call.func).lower()
    if not dotted.endswith("jwt.decode"):
        return
    kwargs = _kwarg_map(call)
    line = getattr(call, "lineno", 0)
    opts = kwargs.get("options")
    if isinstance(opts, ast.Dict):
        for k, v in zip(opts.keys, opts.values):
            if isinstance(k, ast.Constant) and k.value == "verify_signature" and _is_bool_const(v, False):
                out.append(SlopFinding(
                    severity="high", category="security",
                    message="JWT signature verification disabled via options={'verify_signature': False} [CWE-347]",
                    file=rel_path, line=line, confidence=0.96,
                ))
    algs = kwargs.get("algorithms")
    if isinstance(algs, (ast.List, ast.Tuple)):
        if any(isinstance(e, ast.Constant) and str(e.value).lower() == "none" for e in algs.elts):
            out.append(SlopFinding(
                severity="high", category="security",
                message="JWT accepts insecure 'none' algorithm [CWE-347]",
                file=rel_path, line=line, confidence=0.96,
            ))


_AUTH_FN_RE = re.compile(r"(?:auth|verify|check_perm|allow|authorize|is_admin|validate_token)", re.IGNORECASE)


def _scan_except_return_true(
    handler: ast.ExceptHandler, func_name: str, rel_path: str, out: list[SlopFinding],
) -> None:
    """Record fail-open `return True` statements inside an auth exception handler."""
    for stmt in handler.body:
        if isinstance(stmt, ast.Return) and _is_bool_const(stmt.value, True):
            out.append(SlopFinding(
                severity="high",
                category="security",
                message=f"Fail-open exception handler in '{func_name}()' returns True on error [CWE-636]",
                file=rel_path,
                line=getattr(stmt, "lineno", getattr(handler, "lineno", 0)),
                confidence=0.92,
            ))


def _check_fail_open_handlers(tree: ast.AST, rel_path: str, out: list[SlopFinding]) -> None:
    """Detect OWASP A10:2025 fail-open auth exception handlers (`except ...: return True`)."""
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not _AUTH_FN_RE.search(node.name):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.ExceptHandler):
                _scan_except_return_true(sub, node.name, rel_path, out)


def scan_python_security_ast(source: str, rel_path: str) -> list[SlopFinding]:
    """Run offline OWASP/CWE AST security checks on a non-test Python module."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    findings: list[SlopFinding] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            _check_python_call(node, rel_path, findings)
            _check_jwt_none_or_unverified(node, rel_path, findings)
    _check_fail_open_handlers(tree, rel_path, findings)
    return findings


def _scan_universal_line(
    line: str,
    idx: int,
    byte_offset: int,
    rel_path: str,
    comment_ctx: tuple[list[int], list[tuple[int, int]] | None],
    patterns: tuple[tuple[str, str, str, re.Pattern[str]], ...] | None = None,
) -> list[SlopFinding]:
    """Match offline OWASP/CWE patterns on a single non-comment source line."""
    stripped = line.strip()
    if not stripped or stripped.startswith(("//", "/*", "*", "#")):
        return []
    starts, comment_ranges = comment_ctx
    hits: list[SlopFinding] = []
    active = patterns if patterns is not None else security_feeds.get_universal_security_patterns(_UNIVERSAL_SECURITY_PATTERNS)
    for sev, cwe, desc, pattern in active:
        match = pattern.search(line)
        if not match or _match_in_comment(line, match.start(), byte_offset, starts, comment_ranges):
            continue
        hits.append(SlopFinding(
            severity=sev, category="security", message=f"{desc} [{cwe}]",
            file=rel_path, line=idx, confidence=0.88,
        ))
    return hits


def scan_universal_security_patterns(
    source: str,
    rel_path: str,
    comment_ranges: list[tuple[int, int]] | None = None,
) -> list[SlopFinding]:
    """Run offline OWASP/CWE security checks on non-Python files outside comments."""
    findings: list[SlopFinding] = []
    comment_ctx = ([s for s, _ in (comment_ranges or ())], comment_ranges)
    active_patterns = security_feeds.get_universal_security_patterns(_UNIVERSAL_SECURITY_PATTERNS)
    byte_offset = 0
    for idx, raw_line in enumerate(source.split("\n"), 1):
        line = raw_line.rstrip("\r")
        findings.extend(_scan_universal_line(line, idx, byte_offset, rel_path, comment_ctx, active_patterns))
        byte_offset += len(raw_line.encode("utf-8")) + 1
    return findings


_CWE_RE = re.compile(r"\b(CWE-\d+)\b", re.IGNORECASE)


def enrich_finding(finding: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical `cwe`, `owasp`, `rule_id`, and `remediation` fields to a finding dict."""
    enriched = dict(finding)
    msg = str(enriched.get("message") or "")
    low = msg.lower()
    cat = str(enriched.get("category") or "general").lower()

    matched: dict[str, str] = {}
    for needle, meta in _RULE_META:
        if needle in low:
            matched = meta
            break
    fallback = _CATEGORY_META.get(cat, {
        "cwe": "", "owasp": "Code Quality",
        "remediation": "Inspect the flagged location and refactor to comply with repository standards.",
    })

    if not enriched.get("cwe"):
        cwe_m = _CWE_RE.search(msg)
        enriched["cwe"] = cwe_m.group(1).upper() if cwe_m else matched.get("cwe", fallback.get("cwe", ""))
    if not enriched.get("owasp"):
        enriched["owasp"] = matched.get("owasp", fallback.get("owasp", "Code Quality"))
    if not enriched.get("remediation"):
        enriched["remediation"] = matched.get("remediation", fallback.get("remediation", ""))
    if not enriched.get("rule_id") and matched.get("rule_id"):
        enriched["rule_id"] = matched["rule_id"]
    return enriched
