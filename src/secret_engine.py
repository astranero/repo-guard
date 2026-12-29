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
_TEMPLATE_INTERP_RE = re.compile(
    r"^(?:\{[A-Za-z_][A-Za-z0-9_.\[\]'\":-]*\}|\$\{[^}]+\}|%\([^)]+\)[sdfr]|\{\{[^}]+\}\})$"
)
_BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/=])([A-Za-z0-9+/]{24,}={0,2})(?![A-Za-z0-9+/=])")
_SECRET_ASSIGN_RE = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]{0,40}(?:secret|token|api[_-]?key|passwd|password|credential|auth[_-]?key|private[_-]?key)[A-Za-z0-9_]{0,30})"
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


def _is_non_secret_shape(s: str) -> bool:
    if len(s) < 12 or " " in s:
        return True
    if _UUID_RE.match(s) or _ISO_TS_RE.match(s) or _PATH_LIKE_RE.match(s) or _TEMPLATE_INTERP_RE.match(s):
        return True
    return bool(_PURE_HEX_RE.match(s) and s == s.lower())


def _char_class_count(s: str) -> int:
    return sum((
        any(c.isupper() for c in s),
        any(c.islower() for c in s),
        any(c.isdigit() for c in s),
        any(not c.isalnum() for c in s),
    ))


def _is_benign_base64_prose(s: str) -> bool:
    if len(s) < 16 or len(s) % 4 != 0 or not _BASE64_CANDIDATE_RE.fullmatch(s):
        return False
    try:
        decoded_txt = base64.b64decode(s, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return False
    words = decoded_txt.strip().split()
    return len(words) >= 3 and all(ch.isalpha() or ch in " .,;:!?'-_\n\r\t" for ch in decoded_txt)


def is_likely_high_randomness_secret(value: str) -> bool:
    """Classify a candidate string using Betterleaks-calibrated BPE Token Efficiency."""
    s = value.strip()
    if _is_non_secret_shape(s) or _char_class_count(s) < 2 or _is_benign_base64_prose(s):
        return False
    return bpe_token_efficiency(s) <= 2.35


def _decode_base64_chunks(blob: str) -> list[str]:
    out_items: list[str] = []
    for match in _BASE64_CANDIDATE_RE.finditer(blob):
        raw = match.group(1)
        if len(raw) % 4 != 0:
            continue
        try:
            out = base64.b64decode(raw, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            continue
        if len(out) >= 8 and all(ch.isprintable() or ch in "\n\r\t" for ch in out):
            out_items.append(out)
    return out_items


def _decode_json_values(blob: str) -> list[str]:
    stripped = blob.strip()
    if not (stripped.startswith("{") and stripped.endswith("}")):
        return []
    try:
        parsed = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return []
    if not isinstance(parsed, dict):
        return []
    return [val for val in parsed.values() if isinstance(val, str) and len(val) >= 10]


_HEX_CANDIDATE_RE = re.compile(r"(?<![0-9a-fA-F])([0-9a-fA-F]{32,256})(?![0-9a-fA-F])")
_HEX_ESC_RE = re.compile(r"(?:\\x[0-9a-fA-F]{2}){12,128}")
_K8S_DATA_KV_RE = re.compile(r"^(\s+)([A-Za-z0-9_.-]+)\s*:\s*['\"]?([A-Za-z0-9+/=]{16,})['\"]?\s*$")


def _decode_printable_bytes(raw_bytes: bytes) -> str:
    try:
        out = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return ""
    if len(out) >= 8 and all(ch.isprintable() or ch in "\n\r\t" for ch in out):
        return out
    return ""


def _decode_hex_chunks(blob: str) -> list[str]:
    out_items: list[str] = []
    for match in _HEX_CANDIDATE_RE.finditer(blob):
        raw = match.group(1)
        if len(raw) % 2 != 0:
            continue
        if decoded := _decode_printable_bytes(bytes.fromhex(raw)):
            out_items.append(decoded)
    for match in _HEX_ESC_RE.finditer(blob):
        hex_str = match.group(0).replace("\\x", "")
        if decoded := _decode_printable_bytes(bytes.fromhex(hex_str)):
            out_items.append(decoded)
    return out_items


def _unwrap_single_blob(blob: str) -> list[str]:
    candidates: list[str] = []
    if "%" in blob:
        candidates.append(urllib.parse.unquote(blob))
    candidates.extend(_decode_base64_chunks(blob))
    candidates.extend(_decode_hex_chunks(blob))
    candidates.extend(_decode_json_values(blob))
    return candidates


def unwrap_encoded_layers(text: str, max_depth: int = 3) -> list[str]:
    """Recursively decode URL-encoded, Base64, and JSON-escaped layers up to `max_depth`."""
    decoded: list[str] = []
    seen = {text}
    frontier = [text]
    for _ in range(max_depth):
        next_frontier: list[str] = []
        for blob in frontier:
            for cand in _unwrap_single_blob(blob):
                if cand not in seen:
                    seen.add(cand)
                    decoded.append(cand)
                    next_frontier.append(cand)
        if not next_frontier:
            break
        frontier = next_frontier
    return decoded


def _check_bpe_line(raw: str, rel_path: str, line_no: int, security_rules: Any) -> SlopFinding | None:
    assign_m = _SECRET_ASSIGN_RE.search(raw)
    if assign_m:
        var_name, val = assign_m.group(1), assign_m.group(2)
        if not security_rules.is_placeholder_secret(val) and is_likely_high_randomness_secret(val):
            eff = bpe_token_efficiency(val)
            return SlopFinding(
                severity="high",
                category="security",
                message=f"High-randomness secret assigned to '{var_name}' (BPE efficiency {eff:.2f} <= 2.35) [CWE-798]",
                file=rel_path,
                line=line_no,
                confidence=0.90,
            )
    for decoded in unwrap_encoded_layers(raw, max_depth=3):
        hits = security_rules.scan_provider_secrets(decoded, rel_path)
        if hits:
            return SlopFinding(
                severity="high",
                category="security",
                message=f"Encoded/obfuscated {hits[0].message}",
                file=rel_path,
                line=line_no,
                confidence=0.94,
            )
    return None


_JS_LIKE_EXTS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})
_INLINE_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/")


def _strip_leading_block_comments(raw: str, is_js_like: bool) -> str:
    cleaned = _INLINE_BLOCK_COMMENT_RE.sub(" ", raw) if "/*" in raw and "*/" in raw else raw
    stripped = cleaned.strip()
    if not stripped or stripped.startswith(("//", "/*", "*")):
        return ""
    if stripped.startswith("#") and not is_js_like:
        return ""
    return cleaned


def _classify_k8s_secret_val(decoded: str, rel_path: str, security_rules: Any) -> str:
    if not decoded or security_rules.is_placeholder_secret(decoded):
        return ""
    if security_rules.scan_provider_secrets(decoded, rel_path):
        return "provider credential"
    return "high-randomness secret" if is_likely_high_randomness_secret(decoded) else ""


def _parse_k8s_data_line(raw: str, rel_path: str, lineno: int, security_rules: Any) -> SlopFinding | None:
    kv = _K8S_DATA_KV_RE.match(raw)
    if not kv or len(kv.group(3)) % 4 != 0:
        return None
    try:
        decoded = base64.b64decode(kv.group(3), validate=True).decode("utf-8").strip()
    except (ValueError, UnicodeDecodeError):
        return None
    reason = _classify_k8s_secret_val(decoded, rel_path, security_rules)
    if not reason:
        return None
    return SlopFinding(
        severity="high", category="security",
        message=f"Kubernetes Secret data key '{kv.group(2)}' contains {reason} [CWE-798]",
        file=rel_path, line=lineno, confidence=0.94,
    )


def _scan_k8s_doc_lines(doc_lines: list[tuple[int, str]], rel_path: str, security_rules: Any) -> list[SlopFinding]:
    if not any(re.match(r"^\s*kind:\s*Secret\b", ln) for _, ln in doc_lines):
        return []
    hits: list[SlopFinding] = []
    data_indent: int | None = None
    for lineno, raw in doc_lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if re.match(r"^\s*data:\s*$", raw):
            data_indent = indent
        elif data_indent is not None and indent > data_indent:
            if hit := _parse_k8s_data_line(raw, rel_path, lineno, security_rules):
                hits.append(hit)
        else:
            data_indent = None
    return hits


def scan_k8s_secret_data(source: str, rel_path: str) -> list[SlopFinding]:
    """Decode Base64 values inside Kubernetes `kind: Secret` `data:` blocks (multi-doc aware)."""
    import security_rules

    docs: list[list[tuple[int, str]]] = [[]]
    for lineno, raw in enumerate(source.splitlines(), 1):
        if raw.strip() == "---":
            docs.append([])
        else:
            docs[-1].append((lineno, raw))
    out: list[SlopFinding] = []
    for doc in docs:
        if doc:
            out.extend(_scan_k8s_doc_lines(doc, rel_path, security_rules))
    return out


def scan_repo_k8s_secrets(root: Path | str) -> list[dict[str, Any]]:
    """Scan repository `.yml`/`.yaml` manifests for Base64 secrets in Kubernetes `kind: Secret`."""
    import gitignore_filter

    root_path = Path(root)
    exclude = frozenset({".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build", "target"})
    out: list[dict[str, Any]] = []
    for yml_path in gitignore_filter.walk_files(root_path, extensions={".yml", ".yaml"}, exclude_dirs=exclude):
        try:
            text = yml_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "kind:" not in text or "Secret" not in text:
            continue
        rel = yml_path.relative_to(root_path).as_posix()
        for hit in scan_k8s_secret_data(text, rel):
            out.append({
                "severity": hit.severity, "category": "security", "rule_id": "repo-guard/security/k8s-secret-data",
                "cwe": "CWE-798", "owasp": "A07:2025 Authentication Failures",
                "message": hit.message, "file": rel, "line": hit.line,
                "confidence": hit.confidence, "engine": "secret_engine",
                "remediation": "Store Kubernetes Secrets in an external secret manager (ESO/SOPS/Vault), not Git.",
            })
    return out


def scan_bpe_and_encoded_secrets(
    source: str,
    rel_path: str,
    existing_lines: set[int] | None = None,
) -> list[SlopFinding]:
    """Detect obfuscated (Base64/Hex/URL/JSON/K8s Secret) and high-randomness BPE secrets outside comments."""
    import security_rules

    findings: list[SlopFinding] = []
    seen = set(existing_lines or ())
    if Path(rel_path).suffix.lower() in (".yml", ".yaml"):
        for khit in scan_k8s_secret_data(source, rel_path):
            if khit.line not in seen:
                seen.add(khit.line)
                findings.append(khit)
    is_js_like = Path(rel_path).suffix.lower() in _JS_LIKE_EXTS
    for line_no, raw in enumerate(source.splitlines(), 1):
        if line_no in seen:
            continue
        cleaned = _strip_leading_block_comments(raw, is_js_like)
        if not cleaned:
            continue
        hit = _check_bpe_line(cleaned, rel_path, line_no, security_rules)
        if hit is not None:
            seen.add(line_no)
            findings.append(hit)
    return findings


def _make_history_finding(commit_sha: str, rel: str, line: int, message: str) -> dict[str, Any]:
    return {
        "severity": "high",
        "category": "security",
        "rule_id": "repo-guard/security/git-history-secret",
        "cwe": "CWE-798",
        "owasp": "A07:2025 Authentication Failures",
        "message": f"Historical secret in commit {commit_sha}: {message}",
        "file": rel,
        "line": line,
        "confidence": 0.94,
        "remediation": "Rotate the leaked credential immediately and purge it from git history (`git filter-repo`).",
    }


def _scan_dulwich_blob(repo: Any, change: Any, seen_blobs: set[bytes], commit_sha: str, security_rules: Any) -> list[dict[str, Any]]:
    new_obj = getattr(change, "new", None)
    sha = getattr(new_obj, "sha", None)
    if not new_obj or not sha or sha in seen_blobs:
        return []
    seen_blobs.add(sha)
    rel = new_obj.path.decode("utf-8", "replace") if isinstance(new_obj.path, bytes) else str(new_obj.path)
    if "test" in rel.lower() or rel.endswith((".lock", ".png", ".jpg", ".pdf", ".woff2")):
        return []
    try:
        raw_bytes = repo[sha].as_raw_string()
        if len(raw_bytes) > 250_000 or b"\x00" in raw_bytes[:512]:
            return []
        text = raw_bytes.decode("utf-8", "replace")
    except (KeyError, AttributeError, OSError, ValueError):
        return []
    return [_make_history_finding(commit_sha, rel, hit.line, hit.message) for hit in security_rules.scan_provider_secrets(text, rel)]


def _scan_git_history_dulwich(root: Path, max_commits: int) -> list[dict[str, Any]] | None:
    """Scan git history blobs using Dulwich (pure Python, zero git subprocess), or None if absent."""
    try:
        from dulwich.repo import Repo  # type: ignore[import-not-found]
    except ImportError:
        return None
    import security_rules

    try:
        repo = Repo(str(root))
        walker = repo.get_walker(max_entries=max_commits)
    except (OSError, KeyError, ValueError):
        return []
    findings: list[dict[str, Any]] = []
    seen_blobs: set[bytes] = set()
    for entry in walker:
        commit_sha = entry.commit.id.decode("ascii", "replace")[:10]
        for change in entry.changes():
            findings.extend(_scan_dulwich_blob(repo, change, seen_blobs, commit_sha, security_rules))
    return findings


def _parse_git_log_secrets(stdout: str, security_rules: Any) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    seen_hits: set[tuple[str, str]] = set()
    cur_commit, cur_file = "", ""
    for line in stdout.splitlines():
        if line.startswith("__COMMIT__"):
            cur_commit = line[10:].strip()
        elif line.startswith("+++ b/"):
            cur_file = line[6:].strip()
        elif line.startswith("+") and not line.startswith("+++") and "test" not in cur_file.lower():
            for hit in security_rules.scan_provider_secrets(line[1:], cur_file):
                key = (cur_file, hit.message)
                if key not in seen_hits:
                    seen_hits.add(key)
                    findings.append(_make_history_finding(cur_commit, cur_file, 0, hit.message))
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
    return _parse_git_log_secrets(proc.stdout, security_rules)
