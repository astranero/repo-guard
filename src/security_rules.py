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

from slop_models import SlopFinding

_PLACEHOLDER_MARKERS = (
    "example", "dummy", "changeme", "placeholder", "your_", "your-",
    "xxxx", "test_", "fake", "sample", "mock", "redact", "replace_me",
    "${", "{{", "<your", "****", "000000", "123456",
)

# High-confidence provider secret signatures (minimal false-positive rate).
_PROVIDER_SECRET_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("AWS Access Key ID", "CWE-798", re.compile(r"\b(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}\b")),
    ("GitHub Token", "CWE-798", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})\b")),
    ("OpenAI / Anthropic API Key", "CWE-798", re.compile(r"\b(?:sk-proj-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{20,})\b")),
    ("Google API Key", "CWE-798", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Stripe Live Secret Key", "CWE-798", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{24,}\b")),
    ("Slack API Token", "CWE-798", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("PyPI API Token", "CWE-798", re.compile(r"\bpypi-AgEI[A-Za-z0-9_-]{20,}\b")),
    ("npm Access Token", "CWE-798", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("Private Key Material", "CWE-321", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    (
        "Database Credential URL",
        "CWE-798",
        re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^:\s/'\"]+:([^@\s/'\"]{6,})@"),
    ),
)

_SQL_VERBS_RE = re.compile(
    r"\b(?:SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+(?:TABLE|DATABASE)|UNION\s+SELECT)\b",
    re.IGNORECASE,
)
_SQL_METHODS = frozenset({"execute", "executemany", "executescript", "raw"})
_SAFE_YAML_LOADERS = frozenset({"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"})
_PICKLE_MODS = frozenset({"pickle", "_pickle", "cPickle", "dill", "cloudpickle"})
_PICKLE_FUNCS = frozenset({"load", "loads"})

_UNIVERSAL_SECURITY_PATTERNS: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("high", "CWE-95", "Dynamic code execution via new Function()", re.compile(r"\bnew\s+Function\s*\(")),
    (
        "high", "CWE-79", "DOM XSS sink (innerHTML/outerHTML/document.write/dangerouslySetInnerHTML)",
        re.compile(r"(?:\.(?:innerHTML|outerHTML)\s*=|\bdocument\.write\s*\(|\bdangerouslySetInnerHTML\b)"),
    ),
    (
        "high", "CWE-295", "TLS certificate verification disabled (rejectUnauthorized: false / NODE_TLS_REJECT_UNAUTHORIZED=0)",
        re.compile(r"(?:\brejectUnauthorized\s*:\s*false\b|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]0['\"])"),
    ),
    (
        "high", "CWE-78", "Child process spawned with shell: true — risk of command injection",
        re.compile(r"\bspawn(?:Sync)?\s*\([^;\n]*shell\s*:\s*true"),
    ),
    (
        "high", "CWE-89", "Potential SQL injection via interpolated template literal in query",
        re.compile(r"\.(?:query|execute)\s*\(\s*`[^`]*(?:SELECT|INSERT|UPDATE|DELETE|DROP)[^`]*\$\{", re.IGNORECASE),
    ),
    (
        "medium", "CWE-328", "Weak cryptographic hash algorithm (MD5/SHA-1)",
        re.compile(r"\bcreateHash\s*\(\s*['\"](?:md5|sha1)['\"]\s*\)", re.IGNORECASE),
    ),
)

# Remediation & OWASP/CWE lookup keyed by category or rule substring.
_RULE_META: tuple[tuple[str, dict[str, str]], ...] = (
    ("sql injection", {
        "rule_id": "repo-guard/security/sql-injection",
        "cwe": "CWE-89",
        "owasp": "A05:2025 Injection",
        "remediation": "Use parameterized queries (`cursor.execute('SELECT ... WHERE id = ?', (val,))`) instead of string formatting or interpolation.",
    }),
    ("command injection", {
        "rule_id": "repo-guard/security/command-injection",
        "cwe": "CWE-78",
        "owasp": "A05:2025 Injection",
        "remediation": "Pass an explicit argument list to `subprocess.run([...], shell=False)` or `execFile` and never pass untrusted input to a shell.",
    }),
    ("dangerous use", {
        "rule_id": "repo-guard/security/dangerous-call",
        "cwe": "CWE-94",
        "owasp": "A05:2025 Injection",
        "remediation": "Replace dynamic execution sinks (`eval`/`exec`/`os.system`/`child_process.exec`) with safe parsers or explicit argument arrays.",
    }),
    ("code injection", {
        "rule_id": "repo-guard/security/code-injection",
        "cwe": "CWE-94",
        "owasp": "A05:2025 Injection",
        "remediation": "Replace `eval()`/`exec()`/`new Function()` with safe parsers (`json.loads`, `ast.literal_eval`, or explicit dispatch maps).",
    }),
    ("hardcoded secret", {
        "rule_id": "repo-guard/security/hardcoded-secret",
        "cwe": "CWE-798",
        "owasp": "A07:2025 Authentication Failures",
        "remediation": "Revoke/rotate the exposed credential immediately and load secrets from environment variables or a secret manager.",
    }),
    ("private key", {
        "rule_id": "repo-guard/security/private-key",
        "cwe": "CWE-321",
        "owasp": "A04:2025 Cryptographic Failures",
        "remediation": "Remove the private key from source control, purge git history if committed, and rotate the keypair.",
    }),
    ("deserialization", {
        "rule_id": "repo-guard/security/insecure-deserialization",
        "cwe": "CWE-502",
        "owasp": "A08:2025 Software or Data Integrity Failures",
        "remediation": "Use safe data formats (`json.loads`, `yaml.safe_load`, `torch.load(..., weights_only=True)`) rather than arbitrary object deserialization.",
    }),
    ("tls certificate", {
        "rule_id": "repo-guard/security/tls-verify-disabled",
        "cwe": "CWE-295",
        "owasp": "A04:2025 Cryptographic Failures",
        "remediation": "Keep TLS verification enabled (`verify=True`); configure a custom CA bundle instead of disabling certificate validation.",
    }),
    ("weak cryptographic hash", {
        "rule_id": "repo-guard/security/weak-hash",
        "cwe": "CWE-328",
        "owasp": "A04:2025 Cryptographic Failures",
        "remediation": "Use SHA-256/SHA-3 (`hashlib.sha256`), Argon2/bcrypt/scrypt for passwords, or pass `usedforsecurity=False` for non-security checksums.",
    }),
    ("jwt", {
        "rule_id": "repo-guard/security/jwt-unverified",
        "cwe": "CWE-347",
        "owasp": "A07:2025 Authentication Failures",
        "remediation": "Always verify JWT signatures with an explicit allowlist of strong algorithms (e.g., `algorithms=['RS256']` or `['HS256']`).",
    }),
    ("dom xss", {
        "rule_id": "repo-guard/security/xss",
        "cwe": "CWE-79",
        "owasp": "A05:2025 Injection",
        "remediation": "Use `textContent`/DOM node builders, auto-escaping templates, or sanitize HTML through DOMPurify + Trusted Types.",
    }),
    ("xss", {
        "rule_id": "repo-guard/security/xss",
        "cwe": "CWE-79",
        "owasp": "A05:2025 Injection",
        "remediation": "Enable template auto-escaping and strictly escape untrusted inputs before rendering into HTML.",
    }),
    ("zip slip", {
        "rule_id": "repo-guard/security/path-traversal",
        "cwe": "CWE-22",
        "owasp": "A01:2025 Broken Access Control",
        "remediation": "Pass `filter='data'` to `tarfile.extractall()` (Python 3.12+) and validate that extracted paths stay inside the target directory.",
    }),
    ("mktemp", {
        "rule_id": "repo-guard/security/insecure-tempfile",
        "cwe": "CWE-377",
        "owasp": "A02:2025 Security Misconfiguration",
        "remediation": "Replace `tempfile.mktemp()` with `tempfile.NamedTemporaryFile()` or `tempfile.TemporaryDirectory()` to prevent TOCTOU races.",
    }),
    ("world-writable", {
        "rule_id": "repo-guard/security/insecure-permissions",
        "cwe": "CWE-732",
        "owasp": "A01:2025 Broken Access Control",
        "remediation": "Restrict file permissions to least privilege (e.g., `0o600` for secrets/configs or `0o755` for directories).",
    }),
    ("xxe", {
        "rule_id": "repo-guard/security/xxe",
        "cwe": "CWE-611",
        "owasp": "A02:2025 Security Misconfiguration",
        "remediation": "Disable external entity resolution (`resolve_entities=False`, `no_network=True`) or use `defusedxml`.",
    }),
    ("trojan source", {
        "rule_id": "repo-guard/ai-guard/unicode-smuggling",
        "cwe": "CWE-1007",
        "owasp": "OWASP Agentic Top 10 (ASI01)",
        "remediation": "Strip bidirectional override and invisible Unicode tag characters immediately and inspect the surrounding diff for hidden payloads.",
    }),
    ("rules-file", {
        "rule_id": "repo-guard/ai-guard/rules-poisoning",
        "cwe": "CWE-74",
        "owasp": "OWASP Agentic Top 10 (ASI01)",
        "remediation": "Review AI context/rules files as privileged code; remove instruction overrides, hidden HTML comments, or remote shell commands.",
    }),
    ("fail-open", {
        "rule_id": "repo-guard/security/fail-open-exception",
        "cwe": "CWE-636",
        "owasp": "A10:2025 Mishandling of Exceptional Conditions",
        "remediation": "Fail closed on security/auth exceptions (`return False` or re-raise) instead of returning `True` or swallowing errors.",
    }),
    ("stack trace", {
        "rule_id": "repo-guard/security/stack-trace-exposure",
        "cwe": "CWE-209",
        "owasp": "A10:2025 Mishandling of Exceptional Conditions",
        "remediation": "Log tracebacks server-side and return generic error responses without internal stack traces.",
    }),
    ("slopsquatting", {
        "rule_id": "repo-guard/supply-chain/slopsquatting",
        "cwe": "CWE-829",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "remediation": "Verify package provenance on PyPI/npm; replace hallucinated or typosquatted package names with the intended upstream dependency.",
    }),
)

_CATEGORY_META: dict[str, dict[str, str]] = {
    "security": {
        "cwe": "CWE-693",
        "owasp": "A02:2025 Security Misconfiguration",
        "remediation": "Audit the flagged security sink and apply input validation, least privilege, or safe standard-library alternatives.",
    },
    "ai_guard": {
        "cwe": "CWE-1007",
        "owasp": "OWASP Agentic Top 10",
        "remediation": "Audit AI agent instructions, Unicode characters, and untrusted inputs to prevent prompt injection and supply-chain hijacking.",
    },
    "dependency": {
        "cwe": "CWE-1395",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "remediation": "Upgrade the affected dependency to a patched version and regenerate your lockfile and SBOM.",
    },
    "supply_chain": {
        "cwe": "CWE-829",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "remediation": "Pin dependencies/actions to immutable digests or lockfiles with SHA-256 hashes and verify package provenance.",
    },
    "license": {
        "cwe": "CWE-1357",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "remediation": "Verify license compatibility against organizational policy or substitute an approved library.",
    },
    "complexity": {
        "cwe": "CWE-1121",
        "owasp": "Maintainability",
        "remediation": "Decompose into small single-responsibility helpers with early returns to keep Cognitive Complexity <= 15 and Cyclomatic <= 12.",
    },
    "duplicate_code": {
        "cwe": "CWE-1041",
        "owasp": "Maintainability",
        "remediation": "Extract the duplicated logic into one shared, well-tested helper function.",
    },
    "similar_code": {
        "cwe": "CWE-1041",
        "owasp": "Maintainability",
        "remediation": "Consider parameterizing the shared algorithm to eliminate near-duplicate drift.",
    },
    "circular_dependency": {
        "cwe": "CWE-1047",
        "owasp": "Architecture",
        "remediation": "Invert the dependency using a shared types/interface module or dependency injection.",
    },
    "architecture_violation": {
        "cwe": "CWE-1047",
        "owasp": "Architecture",
        "remediation": "Route the cross-layer call through the declared domain/service boundary.",
    },
    "dead_code": {
        "cwe": "CWE-561",
        "owasp": "Maintainability",
        "remediation": "Remove unreachable statements or unreferenced private helpers to shrink attack surface and cognitive load.",
    },
    "testing": {
        "cwe": "CWE-1076",
        "owasp": "Verification",
        "remediation": "Add targeted unit/regression tests with meaningful behavioral assertions.",
    },
    "convention": {
        "cwe": "CWE-396",
        "owasp": "Code Quality",
        "remediation": "Follow repository conventions (catch specific exception types, remove unused imports).",
    },
    "structure": {
        "cwe": "CWE-1076",
        "owasp": "AI Readiness",
        "remediation": "Maintain concise AGENTS.md (<=150 lines), .ai/ context hub, and modular source files (<=600 lines).",
    },
}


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


def _match_provider_secret_line(
    line: str,
    byte_offset: int,
    comment_starts: list[int],
    comment_ranges: list[tuple[int, int]] | None,
) -> tuple[str, str] | None:
    """Return `(label, cwe)` for the first non-placeholder provider secret on `line`, else None."""
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "//", "/*", "*")):
        return None
    for label, cwe, pattern in _PROVIDER_SECRET_PATTERNS:
        match = pattern.search(line)
        if not match:
            continue
        token = match.group(1) if match.lastindex else match.group(0)
        if label != "Private Key Material" and is_placeholder_secret(token):
            continue
        if comment_ranges:
            m_byte = byte_offset + len(line[:match.start()].encode("utf-8"))
            if _offset_in_ranges(m_byte, comment_starts, comment_ranges):
                continue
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
    byte_offset = 0
    for idx, raw_line in enumerate(source.split("\n"), 1):
        line = raw_line.rstrip("\r")
        if idx not in seen:
            hit = _match_provider_secret_line(line, byte_offset, starts, comment_ranges)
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


def _check_python_injection_and_deser(
    call: ast.Call, dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for SQLi, OS command injection, or insecure deserialization."""
    if attr in _SQL_METHODS and call.args and _is_dynamic_sql_arg(call.args[0]):
        return ("high", "Potential SQL injection: dynamically constructed query passed to execute() [CWE-89]", 0.92)
    if dotted in ("os.system", "os.popen"):
        return ("high", f"Dangerous use of '{dotted}()' — risk of command injection [CWE-78]", 0.95)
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


def _check_python_crypto_tls_and_fs(
    call: ast.Call, dotted: str, attr: str, kwargs: dict[str, ast.AST],
) -> tuple[str, str, float] | None:
    """Check a Python call for TLS bypass, weak hashes, insecure tempfiles, perms, XXE, or XSS."""
    if _is_bool_const(kwargs.get("verify"), False) and attr in (
        "get", "post", "put", "delete", "patch", "request", "Client", "AsyncClient", "decode",
    ):
        if attr == "decode" and "jwt" in dotted.lower():
            return ("high", "JWT signature verification disabled (verify=False) [CWE-347]", 0.95)
        if attr != "decode":
            return ("high", "TLS certificate verification disabled (verify=False) [CWE-295]", 0.95)
    if dotted == "ssl._create_unverified_context":
        return ("high", "TLS certificate verification disabled via ssl._create_unverified_context() [CWE-295]", 0.95)
    if dotted in ("hashlib.md5", "hashlib.sha1") and not _is_bool_const(kwargs.get("usedforsecurity"), False):
        return ("medium", f"Weak cryptographic hash '{dotted}()' — use SHA-256 or pass usedforsecurity=False [CWE-328]", 0.85)
    if dotted == "tempfile.mktemp":
        return ("medium", "Insecure temporary file creation via tempfile.mktemp() [CWE-377]", 0.95)
    if dotted == "os.chmod" and len(call.args) >= 2 and isinstance(call.args[1], ast.Constant) and call.args[1].value in (0o777, 0o666):
        return ("high", f"World-writable file permissions ({oct(call.args[1].value)}) in os.chmod() [CWE-732]", 0.92)
    if attr == "extractall" and "filter" not in kwargs and any(tok in dotted.lower() for tok in ("tar", "tf", "archive")):
        return ("medium", "Tarfile extractall() without filter='data' — Zip Slip path traversal risk [CWE-22]", 0.85)
    if dotted.endswith("XMLParser") and _is_bool_const(kwargs.get("resolve_entities"), True):
        return ("high", "XXE vulnerability: XMLParser with resolve_entities=True [CWE-611]", 0.95)
    if dotted.endswith("Environment") and _is_bool_const(kwargs.get("autoescape"), False):
        return ("high", "XSS risk: template Environment initialized with autoescape=False [CWE-79]", 0.92)
    return None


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


def _check_fail_open_handlers(tree: ast.AST, rel_path: str, out: list[SlopFinding]) -> None:
    """Detect OWASP A10:2025 fail-open auth exception handlers (`except ...: return True`)."""
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not _AUTH_FN_RE.search(node.name):
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.ExceptHandler):
                continue
            for stmt in sub.body:
                if isinstance(stmt, ast.Return) and _is_bool_const(stmt.value, True):
                    out.append(SlopFinding(
                        severity="high",
                        category="security",
                        message=f"Fail-open exception handler in '{node.name}()' returns True on error [CWE-636]",
                        file=rel_path,
                        line=getattr(stmt, "lineno", getattr(sub, "lineno", 0)),
                        confidence=0.92,
                    ))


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
    starts: list[int],
    comment_ranges: list[tuple[int, int]] | None,
) -> list[SlopFinding]:
    """Match offline OWASP/CWE patterns on a single non-comment source line."""
    stripped = line.strip()
    if not stripped or stripped.startswith(("//", "/*", "*", "#")):
        return []
    hits: list[SlopFinding] = []
    for sev, cwe, desc, pattern in _UNIVERSAL_SECURITY_PATTERNS:
        match = pattern.search(line)
        if not match:
            continue
        if comment_ranges:
            m_byte = byte_offset + len(line[:match.start()].encode("utf-8"))
            if _offset_in_ranges(m_byte, starts, comment_ranges):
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
    starts = [s for s, _ in (comment_ranges or ())]
    byte_offset = 0
    for idx, raw_line in enumerate(source.split("\n"), 1):
        line = raw_line.rstrip("\r")
        findings.extend(_scan_universal_line(line, idx, byte_offset, rel_path, starts, comment_ranges))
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
