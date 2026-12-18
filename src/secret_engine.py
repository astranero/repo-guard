#!/usr/bin/env python3
"""
secret_engine — BPE Token-Efficiency secret scanner, recursive decoding & git-history sweep.

Implements Betterleaks-style Byte-Pair Encoding (BPE) Token Efficiency scoring in
pure Python (zero external dependencies) to overcome Shannon entropy's 21% precision
floor on natural-language / identifier strings, plus recursive Base64/URL/JSON
unwrapping and optional full git-history blob-deduplicated secret scanning.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

from slop_models import SlopFinding

# Compact high-frequency English & programming subwords approximating a GPT-4 BPE table.
# Natural language and identifiers match multi-character chunks (efficiency >= 2.8);
# random cryptographic secrets fragment into 1-2 char pieces (efficiency <= 2.4).
_BPE_VOCAB: tuple[str, ...] = tuple(sorted({
    "tion", "ment", "ness", "able", "ible", "ing", "ed", "er", "es", "ly", "al", "ic", "or", "ar",
    "the", "and", "for", "with", "from", "that", "this", "have", "not", "are", "was", "were",
    "config", "configuration", "default", "example", "sample", "placeholder", "template",
    "password", "passwd", "secret", "token", "apikey", "client", "server", "service", "account",
    "project", "module", "package", "import", "export", "return", "function", "method", "class",
    "object", "string", "number", "boolean", "array", "value", "result", "response", "request",
    "header", "cookie", "session", "cookie", "bearer", "basic", "oauth", "openid", "scope",
    "access", "refresh", "public", "private", "local", "remote", "global", "internal", "external",
    "admin", "user", "owner", "member", "group", "role", "permission", "policy", "rule", "guard",
    "check", "valid", "verify", "parse", "format", "render", "build", "create", "update", "delete",
    "fetch", "query", "search", "filter", "index", "cache", "store", "database", "table", "schema",
    "model", "view", "route", "handler", "worker", "queue", "event", "stream", "socket", "bridge",
    "error", "warning", "debug", "trace", "info", "status", "health", "metric", "report", "score",
    "version", "release", "commit", "branch", "merge", "patch", "diff", "file", "path", "dir",
    "name", "title", "label", "desc", "text", "data", "item", "list", "dict", "node", "tree",
    "test", "mock", "fake", "dummy", "fixture", "stub", "spec", "bench", "prod", "stage", "dev",
    "http", "https", "localhost", "domain", "host", "port", "endpoint", "webhook", "callback",
    "github", "gitlab", "google", "amazon", "azure", "cloud", "docker", "kube", "linux", "macos",
    "python", "script", "types", "style", "theme", "color", "width", "height", "margin", "padding",
    "border", "radius", "shadow", "font", "size", "grid", "flex", "align", "center", "left", "right",
    "start", "stop", "open", "close", "read", "write", "load", "save", "init", "main", "core",
    "util", "helper", "common", "shared", "base", "meta", "extra", "custom", "auto", "manual",
    "enable", "disable", "allow", "deny", "block", "skip", "ignore", "force", "strict", "safe",
    "true", "false", "none", "null", "empty", "zero", "first", "last", "next", "prev", "count",
    "total", "limit", "max", "min", "avg", "sum", "rate", "ratio", "level", "grade", "band",
    "pro", "pre", "sub", "out", "over", "under", "inter", "trans", "super", "anti", "multi",
    "com", "org", "net", "edu", "gov", "api", "app", "web", "src", "lib", "bin", "var", "tmp",
    "auth", "cert", "hash", "sign", "crypt", "enc", "dec", "key", "pub", "priv", "env", "cfg",
    "str", "int", "float", "bool", "byte", "char", "line", "word", "code", "html", "json", "yaml",
    "toml", "xml", "csv", "sql", "url", "uri", "uid", "uuid", "guid", "sha", "md5", "utf",
    "ion", "ent", "ant", "est", "ist", "ous", "ful", "less", "ize", "ise", "ate", "ify",
    "ter", "der", "ver", "ner", "per", "ser", "con", "res", "req", "gen", "reg", "log", "sys",
    "man", "run", "set", "get", "put", "add", "pop", "map", "zip", "all", "any", "new", "old",
    "in", "on", "at", "to", "of", "by", "as", "is", "be", "or", "no", "up", "go", "do", "id",
}, key=len, reverse=True))

_BPE_BY_FIRST: dict[str, list[str]] = {}
for _tok in _BPE_VOCAB:
    _BPE_BY_FIRST.setdefault(_tok[0], []).append(_tok)

_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?$")
_PURE_HEX_RE = re.compile(r"^[0-9a-fA-F]{32,128}$")
_PATH_LIKE_RE = re.compile(r"^(?:\.?/|[A-Za-z]:\\|https?://|pkg:|urn:)")
_BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/=])([A-Za-z0-9+/]{24,}={0,2})(?![A-Za-z0-9+/=])")
_SECRET_ASSIGN_RE = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]*(?:secret|token|api[_-]?key|passwd|password|credential|auth[_-]?key|private[_-]?key)[A-Za-z0-9_]*)"
    r"\s*[=:]\s*['\"]([^'\"\n]{12,160})['\"]",
    re.IGNORECASE,
)


def bpe_token_count(text: str) -> int:
    """Count greedy subword tokens using the calibrated English/code BPE vocabulary."""
    if not text:
        return 0
    low = text.lower()
    n = len(low)
    idx = 0
    tokens = 0
    while idx < n:
        ch = low[idx]
        matched = 0
        for cand in _BPE_BY_FIRST.get(ch, ()):
            clen = len(cand)
            if idx + clen <= n and low.startswith(cand, idx):
                matched = clen
                break
        if matched:
            idx += matched
        else:
            # Advance single char (or contiguous separator run of <=2).
            idx += 1
        tokens += 1
    return tokens


def bpe_token_efficiency(text: str) -> float:
    """Return `len(text) / bpe_token_count(text)`. Lower values indicate high randomness."""
    cleaned = text.strip()
    if not cleaned:
        return 10.0
    count = bpe_token_count(cleaned)
    return len(cleaned) / max(1, count)


def is_likely_high_randomness_secret(value: str) -> bool:
    """Classify a candidate string using Betterleaks-calibrated BPE Token Efficiency."""
    s = value.strip()
    if len(s) < 12 or " " in s or _UUID_RE.match(s) or _ISO_TS_RE.match(s) or _PATH_LIKE_RE.match(s):
        return False
    # Ignore pure lowercase hex digests unless explicitly labeled as a secret elsewhere.
    if _PURE_HEX_RE.match(s) and s == s.lower():
        return False
    # Require mixed character classes (at least 2 of upper, lower, digit, symbol).
    classes = sum((
        any(c.isupper() for c in s),
        any(c.islower() for c in s),
        any(c.isdigit() for c in s),
        any(not c.isalnum() for c in s),
    ))
    if classes < 2:
        return False
    # If value is Base64-encoded benign natural-language prose, don't flag raw Base64 entropy.
    if len(s) >= 16 and len(s) % 4 == 0 and _BASE64_CANDIDATE_RE.fullmatch(s):
        try:
            decoded_txt = base64.b64decode(s, validate=True).decode("utf-8")
            words = decoded_txt.strip().split()
            if len(words) >= 3 and all(ch.isalpha() or ch in " .,;:!?'-_\n\r\t" for ch in decoded_txt):
                return False
        except Exception:
            pass
    eff = bpe_token_efficiency(s)
    return eff <= 2.35


def unwrap_encoded_layers(text: str, max_depth: int = 3) -> list[str]:
    """Recursively decode URL-encoded, Base64, and JSON-escaped layers up to `max_depth`."""
    decoded: list[str] = []
    seen = {text}
    frontier = [text]
    for _ in range(max_depth):
        next_frontier: list[str] = []
        for blob in frontier:
            # 1. URL decode
            if "%" in blob:
                unq = urllib.parse.unquote(blob)
                if unq not in seen:
                    seen.add(unq)
                    decoded.append(unq)
                    next_frontier.append(unq)
            # 2. Embedded Base64 chunks
            for match in _BASE64_CANDIDATE_RE.finditer(blob):
                raw = match.group(1)
                if len(raw) % 4 != 0:
                    continue
                try:
                    out = base64.b64decode(raw, validate=True).decode("utf-8")
                except Exception:
                    continue
                if len(out) >= 8 and all(ch.isprintable() or ch in "\n\r\t" for ch in out) and out not in seen:
                    seen.add(out)
                    decoded.append(out)
                    next_frontier.append(out)
            # 3. Embedded JSON string objects
            stripped = blob.strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                try:
                    parsed = json.loads(stripped)
                except Exception:
                    parsed = None
                if isinstance(parsed, dict):
                    for val in parsed.values():
                        if isinstance(val, str) and len(val) >= 10 and val not in seen:
                            seen.add(val)
                            decoded.append(val)
                            next_frontier.append(val)
        frontier = next_frontier
        if not frontier:
            break
    return decoded


def scan_bpe_and_encoded_secrets(
    source: str,
    rel_path: str,
    existing_lines: set[int] | None = None,
) -> list[SlopFinding]:
    """Detect obfuscated (Base64/URL/JSON) and high-randomness BPE secrets outside comments."""
    import security_rules

    findings: list[SlopFinding] = []
    seen = set(existing_lines or ())
    for line_no, raw in enumerate(source.splitlines(), 1):
        stripped = raw.strip()
        if line_no in seen or not stripped or stripped.startswith(("#", "//", "/*", "*")):
            continue
        # Check assigned secret candidates with BPE Token Efficiency.
        assign_m = _SECRET_ASSIGN_RE.search(raw)
        if assign_m:
            var_name, val = assign_m.group(1), assign_m.group(2)
            if not security_rules.is_placeholder_secret(val) and is_likely_high_randomness_secret(val):
                seen.add(line_no)
                eff = bpe_token_efficiency(val)
                findings.append(SlopFinding(
                    severity="high",
                    category="security",
                    message=(
                        f"High-randomness secret assigned to '{var_name}' "
                        f"(BPE efficiency {eff:.2f} <= 2.35) [CWE-798]"
                    ),
                    file=rel_path,
                    line=line_no,
                    confidence=0.90,
                ))
                continue
        # Check recursively decoded Base64 / URL / JSON blobs for provider tokens.
        for decoded in unwrap_encoded_layers(raw, max_depth=3):
            hits = security_rules.scan_provider_secrets(decoded, rel_path)
            if hits:
                seen.add(line_no)
                findings.append(SlopFinding(
                    severity="high",
                    category="security",
                    message=f"Encoded/obfuscated {hits[0].message}",
                    file=rel_path,
                    line=line_no,
                    confidence=0.94,
                ))
                break
    return findings


def _scan_git_history_dulwich(root: Path, max_commits: int) -> list[dict[str, Any]] | None:
    """Scan git history blobs using Dulwich (pure Python, zero git subprocess), or None if absent."""
    try:
        from dulwich.repo import Repo  # type: ignore[import-not-found]
    except ImportError:
        return None
    import security_rules

    try:
        repo = Repo(str(root))
    except Exception:
        return []
    findings: list[dict[str, Any]] = []
    seen_blobs: set[bytes] = set()
    try:
        walker = repo.get_walker(max_entries=max_commits)
    except Exception:
        return []
    for entry in walker:
        commit = entry.commit
        commit_sha = commit.id.decode("ascii", "replace")[:10]
        for change in entry.changes():
            new_obj = getattr(change, "new", None)
            if not new_obj or not getattr(new_obj, "sha", None) or new_obj.sha in seen_blobs:
                continue
            seen_blobs.add(new_obj.sha)
            rel = new_obj.path.decode("utf-8", "replace") if isinstance(new_obj.path, bytes) else str(new_obj.path)
            if "test" in rel.lower() or rel.endswith((".lock", ".png", ".jpg", ".pdf", ".woff2")):
                continue
            try:
                blob = repo[new_obj.sha]
                raw_bytes = blob.as_raw_string()
                if len(raw_bytes) > 250_000 or b"\x00" in raw_bytes[:512]:
                    continue
                text = raw_bytes.decode("utf-8", "replace")
            except Exception:
                continue
            for hit in security_rules.scan_provider_secrets(text, rel):
                findings.append({
                    "severity": "high",
                    "category": "security",
                    "rule_id": "repo-guard/security/git-history-secret",
                    "cwe": "CWE-798",
                    "owasp": "A07:2025 Authentication Failures",
                    "message": f"Historical secret in commit {commit_sha}: {hit.message}",
                    "file": rel,
                    "line": hit.line,
                    "confidence": 0.94,
                    "remediation": "Rotate the leaked credential immediately and purge it from git history (`git filter-repo`).",
                })
    return findings


def scan_git_history_secrets(root: Path | str, max_commits: int = 200) -> list[dict[str, Any]]:
    """Scan git commit history for leaked provider secrets (Dulwich first, git fallback)."""
    root_path = Path(root).resolve()
    if not (root_path / ".git").exists():
        return []
    dulwich_res = _scan_git_history_dulwich(root_path, max_commits)
    if dulwich_res is not None:
        return dulwich_res
    import security_rules

    try:
        proc = subprocess.run(
            ["git", "-C", str(root_path), "log", f"-n{max_commits}", "--pretty=format:__COMMIT__%h", "-p", "--no-color"],
            capture_output=True, text=True, timeout=30, errors="replace",
        )
    except (subprocess.SubprocessError, OSError):
        return []
    findings: list[dict[str, Any]] = []
    seen_hits: set[tuple[str, str]] = set()
    cur_commit, cur_file = "", ""
    for line in proc.stdout.splitlines():
        if line.startswith("__COMMIT__"):
            cur_commit = line[10:].strip()
        elif line.startswith("+++ b/"):
            cur_file = line[6:].strip()
        elif line.startswith("+") and not line.startswith("+++") and "test" not in cur_file.lower():
            for hit in security_rules.scan_provider_secrets(line[1:], cur_file):
                key = (cur_file, hit.message)
                if key not in seen_hits:
                    seen_hits.add(key)
                    findings.append({
                        "severity": "high",
                        "category": "security",
                        "rule_id": "repo-guard/security/git-history-secret",
                        "cwe": "CWE-798",
                        "owasp": "A07:2025 Authentication Failures",
                        "message": f"Historical secret in commit {cur_commit}: {hit.message}",
                        "file": cur_file,
                        "line": 0,
                        "confidence": 0.94,
                        "remediation": "Rotate the leaked credential immediately and scrub it from git history (`git filter-repo`).",
                    })
    return findings
