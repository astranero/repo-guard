#!/usr/bin/env python3
"""security_rule_catalog — Offline SAST patterns, provider secret signatures & OWASP/CWE KB."""
from __future__ import annotations

import re

PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "example", "dummy", "changeme", "placeholder", "your_", "your-",
    "xxxx", "test_", "fake", "sample", "mock", "redact", "replace_me",
    "${", "{{", "<your", "****", "000000", "123456",
)

# High-confidence provider secret signatures (minimal false-positive rate).
PROVIDER_SECRET_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("AWS Access Key ID", "CWE-798", re.compile(r"\b(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}\b")),
    ("GitHub Token", "CWE-798", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})\b")),
    ("OpenAI / Anthropic API Key", "CWE-798", re.compile(r"\b(?:sk-proj-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{20,})\b")),
    ("Google API Key", "CWE-798", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Stripe Live Secret Key", "CWE-798", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{24,}\b")),
    ("Slack API Token", "CWE-798", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("PyPI API Token", "CWE-798", re.compile(r"\bpypi-AgEI[A-Za-z0-9_-]{20,}\b")),
    ("npm Access Token", "CWE-798", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("GitLab Personal Access Token", "CWE-798", re.compile(r"\bglpat-[0-9A-Za-z_-]{20,}\b")),
    ("HuggingFace Access Token", "CWE-798", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("Supabase Personal Access Token", "CWE-798", re.compile(r"\bsbp_[0-9a-fA-F]{40}\b")),
    ("SendGrid API Key", "CWE-798", re.compile(r"\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b")),
    ("Twilio API Key", "CWE-798", re.compile(r"\bSK[0-9a-f]{32}\b")),
    ("DigitalOcean Personal Access Token", "CWE-798", re.compile(r"\bdop_v1_[0-9a-f]{64}\b")),
    ("Linear API Key", "CWE-798", re.compile(r"\blin_api_[A-Za-z0-9]{40}\b")),
    ("Private Key Material", "CWE-321", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    (
        "Database Credential URL",
        "CWE-798",
        re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^:\s/'\"]+:([^@\s/'\"]{6,})@"),
    ),
)

UNIVERSAL_SECURITY_PATTERNS: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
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
        re.compile(r"\.(?:query|execute)\s*\(\s*`[^`\n]{0,200}(?:SELECT|INSERT|UPDATE|DELETE|DROP)[^`\n]{0,200}\$\{", re.IGNORECASE),
    ),
    (
        "medium", "CWE-328", "Weak cryptographic hash algorithm (MD5/SHA-1)",
        re.compile(r"\bcreateHash\s*\(\s*['\"](?:md5|sha1)['\"]\s*\)", re.IGNORECASE),
    ),
)

# Remediation & OWASP/CWE lookup keyed by category or rule substring.
RULE_META: tuple[tuple[str, dict[str, str]], ...] = (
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
    ("private key", {
        "rule_id": "repo-guard/security/private-key",
        "cwe": "CWE-321",
        "owasp": "A04:2025 Cryptographic Failures",
        "remediation": "Remove the private key from source control, purge git history if committed, and rotate the keypair.",
    }),
    ("hardcoded secret", {
        "rule_id": "repo-guard/security/hardcoded-secret",
        "cwe": "CWE-798",
        "owasp": "A07:2025 Authentication Failures",
        "remediation": "Revoke/rotate the exposed credential immediately and load secrets from environment variables or a secret manager.",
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

CATEGORY_META: dict[str, dict[str, str]] = {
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
        "remediation": "Maintain concise, command-backed AGENTS.md (<=150 lines) and modular source files (<=600 lines).",
    },
}

__all__ = [
    "CATEGORY_META",
    "PLACEHOLDER_MARKERS",
    "PROVIDER_SECRET_PATTERNS",
    "RULE_META",
    "UNIVERSAL_SECURITY_PATTERNS",
]
