#!/usr/bin/env python3
"""security_feeds — Unified threat-intel feed storage, hardened HTTPS fetcher & ReDoS-safe loader."""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import http.client
import json
import os
import re
import ssl
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]
try:
    import msvcrt
except ImportError:  # pragma: no cover - POSIX fallback
    msvcrt = None  # type: ignore[assignment]

MAX_FEED_BYTES = 10 * 1024 * 1024  # 10 MiB hard cap per HTTPS feed response
MAX_REDIRECTS = 3
HTTP_TIMEOUT = 15.0
MAX_REGEX_LEN = 300
MAX_REGEX_BENCH_MS = 5.0
MAX_PACK_RULES = 200
DEFAULT_POPULAR_LIMIT = 500
DEFAULT_NPM_TARGET_LIMIT = 200
KNOWN_ALLOWLIST_LIMIT = 8000
_SMALL_HASH_BYTES = 128 * 1024

CISA_KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
SPDX_LICENSES_URL = "https://raw.githubusercontent.com/spdx/license-list-data/main/json/licenses.json"
SPDX_EXCEPTIONS_URL = "https://raw.githubusercontent.com/spdx/license-list-data/main/json/exceptions.json"
TOP_PYPI_URL = "https://hugovk.github.io/top-pypi-packages/top-pypi-packages-30-days.min.json"
TOP_NPM_URL = (
    "https://packages.ecosyste.ms/api/v1/registries/npmjs.org/package_names"
    "?sort=dependent_packages_count&order=desc&per_page=500&page=1"
)

_CWE_RE = re.compile(r"^CWE-\d{1,5}$")
_BACKREF_RE = re.compile(r"(?<!\\)\\[1-9]")
_LOOKBEHIND_VAR_RE = re.compile(r"\(\?<[=!][^)]*[+*?{]")
_ALLOWED_SEVERITIES = frozenset({"high", "medium", "low"})
_PROBES: tuple[str, ...] = ("a" * 28 + "!", "a" * 2048 + "!", "0" * 2048 + "!", "_" * 2048 + "!", "/" * 2048 + "!")

_MEMO_LOCK = threading.Lock()
_FILE_MEMO: dict[str, tuple[tuple[int, int, int], Any]] = {}


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted as ISO-8601 `YYYY-MM-DDTHH:MM:SSZ`."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cache_root() -> Path:
    """Return user-scoped repo-guard cache directory, honoring `REPO_GUARD_CACHE_DIR`."""
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    base = Path(override).expanduser().resolve() if override else (Path.home() / ".cache" / "repo-guard")
    try:
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        return base
    except OSError:
        uid = getattr(os, "getuid", lambda: "user")()
        fallback = Path(tempfile.gettempdir()) / f"repo-guard-{uid}"
        fallback.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fallback


def feeds_dir() -> Path:
    """Return `<cache_root>/feeds` directory, creating it lazily with `0o700` permissions."""
    target = cache_root() / "feeds"
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    return target


def atomic_write_json(path: Path, payload: Any) -> str:
    """Atomically write JSON to `path` (`0o600`) via unpredictable mkstemp + `os.replace`."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise OSError(f"Refusing to overwrite symlinked feed target: {path}")
    raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-rg-", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
        os.replace(tmp_path, path)
    except OSError:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise
    return digest


def read_json_file(path: Path) -> Any | None:
    """Read and parse a JSON file safely, returning None when absent or corrupt."""
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def _try_acquire_fd_lock(fd: int) -> bool:
    """Attempt one non-blocking exclusive advisory lock on `fd` (POSIX flock or Windows msvcrt)."""
    try:
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        elif msvcrt is not None:
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"0")
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        return True
    except OSError:
        return False


def _release_fd_lock(fd: int) -> None:
    """Release an advisory lock held on `fd`."""
    with contextlib.suppress(OSError):
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_UN)
        elif msvcrt is not None:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)


@contextlib.contextmanager
def update_lock(timeout_s: float = 0.0) -> Iterator[bool]:
    """Acquire non-blocking (or bounded) advisory lock on `<cache_root>/.update.lock`."""
    if fcntl is None and msvcrt is None:  # pragma: no cover - unsupported platform fallback
        yield True
        return
    fd = os.open(str(cache_root() / ".update.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    acquired, deadline = False, time.monotonic() + max(0.0, float(timeout_s))
    try:
        while not (acquired := _try_acquire_fd_lock(fd)):
            if time.monotonic() >= deadline:
                break
            time.sleep(0.05)
        yield acquired
    finally:
        if acquired:
            _release_fd_lock(fd)
        with contextlib.suppress(OSError):
            os.close(fd)


def _read_https_response(resp: Any, url: str, max_bytes: int) -> dict[str, Any]:
    """Read one HTTP response enforcing redirects, 200 status, and `max_bytes` payload cap."""
    if resp.status in (301, 302, 303, 307, 308):
        loc = resp.getheader("Location") or ""
        return {"status": resp.status, "redirect": urllib.parse.urljoin(url, loc) if loc else "", "data": None}
    if resp.status != 200:
        return {"status": resp.status, "redirect": "", "data": None}
    cl_raw = resp.getheader("Content-Length")
    if cl_raw and cl_raw.isdigit() and int(cl_raw) > max_bytes:
        return {"status": 413, "redirect": "", "data": None}
    raw = resp.read(max_bytes + 1)
    if len(raw) > max_bytes:
        return {"status": 413, "redirect": "", "data": None}
    return {"status": 200, "redirect": "", "data": raw}


def open_https_connection(host: str, port: int = 443, timeout: float = HTTP_TIMEOUT) -> http.client.HTTPSConnection:
    """Open a verified TLS `HTTPSConnection` using Python's default CA bundle & hostname checks."""
    return http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
        host, port, timeout=timeout, context=ssl.create_default_context()
    )


def _https_fetch_once(url: str, timeout: float, max_bytes: int) -> dict[str, Any]:
    """Execute one HTTPS GET request enforcing strict `https://` scheme and byte cap."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return {"status": 0, "redirect": "", "data": None}
    target = f"{parsed.path or '/'}?{parsed.query}" if parsed.query else (parsed.path or "/")
    conn = open_https_connection(parsed.hostname, parsed.port or 443, timeout=timeout)
    try:
        conn.request("GET", target, headers={"Accept": "application/json", "User-Agent": "repo-guard/4.0"})
        return _read_https_response(conn.getresponse(), url, max_bytes)
    except (http.client.HTTPException, OSError, ValueError):
        return {"status": 0, "redirect": "", "data": None}
    finally:
        conn.close()


def https_get_json(
    url: str,
    *,
    timeout: float = HTTP_TIMEOUT,
    max_bytes: int = MAX_FEED_BYTES,
    max_redirects: int = MAX_REDIRECTS,
) -> Any | None:
    """Fetch JSON strictly over HTTPS with bounded payload size and HTTPS-only redirects."""
    current = url
    for _ in range(max_redirects + 1):
        res = _https_fetch_once(current, timeout, max_bytes)
        if res["redirect"]:
            current = res["redirect"]
            continue
        raw = res["data"]
        if res["status"] != 200 or not isinstance(raw, bytes):
            return None
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None
        return parsed if isinstance(parsed, (dict, list)) else None
    return None


def _strip_escapes_and_classes(pattern: str) -> str:
    """Replace escaped sequences and bracket character classes with neutral tokens."""
    out: list[str] = []
    in_class = False
    idx = 0
    while idx < len(pattern):
        ch = pattern[idx]
        if ch == "\\":
            idx += 2
            continue
        if ch == "[" and not in_class:
            in_class = True
        elif ch == "]" and in_class:
            in_class = False
        elif not in_class:
            out.append(ch)
        idx += 1
    return "".join(out)


def _pop_group_risk(stack: list[bool], quantified: bool) -> bool:
    """Pop top group risk flag, propagate to parent, and return True if nested quantifier found."""
    inner_risk = stack.pop()
    if inner_risk and quantified:
        return True
    if stack and (inner_risk or quantified):
        stack[-1] = True
    return False


def _has_nested_quantifier(pattern: str) -> bool:
    """Detect groups containing quantifiers or alternations that are themselves quantified."""
    stripped = _strip_escapes_and_classes(pattern)
    stack: list[bool] = []
    for idx, ch in enumerate(stripped):
        if ch == "(":
            stack.append(False)
        elif ch == ")" and stack:
            quantified = (idx + 1) < len(stripped) and stripped[idx + 1] in "+*{"
            if _pop_group_risk(stack, quantified):
                return True
        elif ch in "+*{|" and stack:
            stack[-1] = True
    return False


def is_safe_regex(pattern: str) -> bool:
    """Return True if `pattern` compiles cleanly and passes static + runtime ReDoS checks."""
    if not isinstance(pattern, str) or not pattern or len(pattern) > MAX_REGEX_LEN:
        return False
    if _BACKREF_RE.search(pattern) or _LOOKBEHIND_VAR_RE.search(pattern) or _has_nested_quantifier(pattern):
        return False
    try:
        compiled = re.compile(pattern)
    except re.error:
        return False
    for probe in _PROBES:
        t0 = time.perf_counter()
        compiled.search(probe)
        if ((time.perf_counter() - t0) * 1000.0) > MAX_REGEX_BENCH_MS:
            return False
    return True


def _validate_secret_rule(item: Any) -> dict[str, str] | None:
    """Validate one declarative provider secret rule entry, returning normalized dict or None."""
    if not isinstance(item, dict):
        return None
    name, cwe, pattern = str(item.get("name") or "").strip(), str(item.get("cwe") or "CWE-798").strip().upper(), str(item.get("pattern") or "")
    if not name or not _CWE_RE.match(cwe) or not is_safe_regex(pattern):
        return None
    return {"name": name[:120], "cwe": cwe, "pattern": pattern}


def _validate_universal_rule(item: Any) -> dict[str, Any] | None:
    """Validate one declarative universal SAST rule entry, returning normalized dict or None."""
    if not isinstance(item, dict):
        return None
    sev = str(item.get("severity") or "").strip().lower()
    cwe = str(item.get("cwe") or "").strip().upper()
    msg, pattern = str(item.get("message") or "").strip(), str(item.get("pattern") or "")
    if sev not in _ALLOWED_SEVERITIES or not msg or not _CWE_RE.match(cwe) or not is_safe_regex(pattern):
        return None
    return {"severity": sev, "cwe": cwe, "message": msg[:200], "pattern": pattern, "ignore_case": bool(item.get("ignore_case", False))}


def _collect_validated(items: Any, validator: Any, prefix: str, rejected: list[str]) -> list[dict[str, Any]]:
    """Validate bounded list of rule entries, recording rejected indices."""
    accepted: list[dict[str, Any]] = []
    for idx, item in enumerate((items or ())[:MAX_PACK_RULES]):
        clean = validator(item)
        if clean is not None:
            accepted.append(clean)
        else:
            rejected.append(f"{prefix}[{idx}]")
    return accepted


def validate_rule_pack(payload: Any) -> dict[str, Any]:
    """Validate a declarative JSON rule pack, filtering unsafe/ReDoS patterns."""
    if not isinstance(payload, dict):
        return {"valid": False, "provider_secrets": [], "universal_patterns": [], "rejected": ["root_not_object"]}
    rejected: list[str] = []
    secrets_out = _collect_validated(payload.get("provider_secrets"), _validate_secret_rule, "provider_secrets", rejected)
    universal_out = _collect_validated(payload.get("universal_patterns"), _validate_universal_rule, "universal_patterns", rejected)
    return {"valid": True, "schema_version": 1, "provider_secrets": secrets_out, "universal_patterns": universal_out, "rejected": rejected}


def _extract_str_ids(payload: Any, list_key: str, id_key: str, *, upper: bool = False) -> list[str]:
    """Extract sorted non-empty string identifiers from a JSON object list."""
    rows = payload.get(list_key) if isinstance(payload, dict) else None
    out = set()
    for item in (rows or ()):
        if isinstance(item, dict) and item.get(id_key):
            val = str(item[id_key]).strip()
            out.add(val.upper() if upper else val)
    return sorted(out)


def refresh_cisa_kev(*, url: str = CISA_KEV_URL) -> dict[str, Any]:
    """Fetch CISA KEV JSON over HTTPS and atomically persist `<cache_root>/cisa-kev.json`."""
    payload = https_get_json(url)
    cves = _extract_str_ids(payload, "vulnerabilities", "cveID", upper=True)
    if not cves:
        return {"status": "error", "error": "CISA KEV fetch failed or empty"}
    now_iso = utc_now_iso()
    ver = str(payload.get("catalogVersion") or "") if isinstance(payload, dict) else ""
    digest = atomic_write_json(
        cache_root() / "cisa-kev.json",
        {"cves": cves, "updated_at": now_iso, "catalog_version": ver, "count": len(cves)},
    )
    return {"status": "ok", "count": len(cves), "sha256": digest, "updated_at": now_iso}


def refresh_spdx_licenses(*, licenses_url: str = SPDX_LICENSES_URL, exceptions_url: str = SPDX_EXCEPTIONS_URL) -> dict[str, Any]:
    """Fetch official SPDX license + exception lists and persist `feeds/spdx-licenses.json`."""
    lic_payload = https_get_json(licenses_url)
    licenses = _extract_str_ids(lic_payload, "licenses", "licenseId")
    if not licenses:
        return {"status": "error", "error": "SPDX licenses fetch failed or empty"}
    exceptions = _extract_str_ids(https_get_json(exceptions_url), "exceptions", "licenseExceptionId")
    now_iso = utc_now_iso()
    ver = str(lic_payload.get("licenseListVersion") or "") if isinstance(lic_payload, dict) else ""
    digest = atomic_write_json(
        feeds_dir() / "spdx-licenses.json",
        {"updated_at": now_iso, "version": ver, "licenses": licenses, "exceptions": exceptions},
    )
    return {"status": "ok", "count": len(licenses), "exceptions": len(exceptions), "sha256": digest, "updated_at": now_iso}


def _normalize_pkg_names(raw_names: list[str], limit: int) -> list[str]:
    """Normalize unscoped popular package names for typosquat matching."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in raw_names:
        text = str(raw or "").strip().lower()
        if not text or text.startswith("@") or "/" in text:
            continue
        norm = re.sub(r"[-_.]+", "-", text)
        if len(norm) >= 5 and norm not in seen:
            seen.add(norm)
            out.append(norm)
            if len(out) >= limit:
                break
    return out


def _extract_ordered_rows(payload: Any, list_key: str, id_key: str) -> list[str]:
    """Extract non-empty string identifiers preserving upstream popularity rank order."""
    rows = payload.get(list_key) if isinstance(payload, dict) else None
    return [str(item[id_key]).strip() for item in (rows or ()) if isinstance(item, dict) and item.get(id_key)]


def _fallback_pkg_list(fresh: list[str], prior: dict[str, Any], key: str, default: list[str] | None = None) -> list[str]:
    """Return `fresh` if non-empty, otherwise fall back to prior persisted list or `default`."""
    if fresh:
        return fresh
    prev = prior.get(key)
    if isinstance(prev, list) and prev:
        return [str(x) for x in prev]
    return list(default or ())


def refresh_popular_packages(*, pypi_url: str = TOP_PYPI_URL, npm_url: str = TOP_NPM_URL, limit: int = DEFAULT_POPULAR_LIMIT) -> dict[str, Any]:
    """Fetch top PyPI and npm feeds, storing target tiers plus deep known-legitimate allowlists."""
    pypi_raw = _extract_ordered_rows(https_get_json(pypi_url), "rows", "project")
    npm_payload = https_get_json(npm_url)
    npm_raw = [str(item) for item in npm_payload] if isinstance(npm_payload, list) else []
    pypi_known = _normalize_pkg_names(pypi_raw, KNOWN_ALLOWLIST_LIMIT)
    npm_known = _normalize_pkg_names(npm_raw, KNOWN_ALLOWLIST_LIMIT)
    if not pypi_known and not npm_known:
        return {"status": "error", "error": "Popular package feeds unavailable"}
    prior = read_json_file(feeds_dir() / "popular-packages.json")
    prior_dict = prior if isinstance(prior, dict) else {}
    pypi_names = _fallback_pkg_list(pypi_known[:limit], prior_dict, "pypi")
    npm_names = _fallback_pkg_list(npm_known[:min(limit, DEFAULT_NPM_TARGET_LIMIT)], prior_dict, "npm")
    pypi_known = _fallback_pkg_list(pypi_known, prior_dict, "pypi_known", pypi_names)
    npm_known = _fallback_pkg_list(npm_known, prior_dict, "npm_known", npm_names)
    now_iso = utc_now_iso()
    digest = atomic_write_json(
        feeds_dir() / "popular-packages.json",
        {"updated_at": now_iso, "pypi": pypi_names, "npm": npm_names, "pypi_known": pypi_known, "npm_known": npm_known},
    )
    return {
        "status": "ok", "pypi": len(pypi_names), "npm": len(npm_names),
        "pypi_known": len(pypi_known), "npm_known": len(npm_known),
        "sha256": digest, "updated_at": now_iso,
    }


def _verify_pack_trust_if_needed(raw: Any, target_url: str, allow_unsigned: bool) -> str | None:
    import feed_trust
    has_envelope = isinstance(raw, dict) and any(k in raw for k in ("sigstore_bundle", "payload_sha256", "expires_at"))
    if not (target_url or has_envelope):
        return None
    trust = feed_trust.verify_rule_pack_envelope(raw, allow_unsigned=allow_unsigned, commit_watermark=False)
    return None if trust["ok"] else "; ".join(trust["errors"])


def refresh_rule_pack(*, url: str = "", allow_unsigned: bool = False) -> dict[str, Any]:
    """Refresh declarative `feeds/rule-pack.json` with TUF/Sigstore trust checks for remote URLs."""
    import feed_trust
    import security_rule_catalog

    target_url = (url or os.environ.get("REPO_GUARD_RULE_PACK_URL", "")).strip()
    pack_path, now_iso = feeds_dir() / "rule-pack.json", utc_now_iso()
    builtin_count = len(security_rule_catalog.PROVIDER_SECRET_PATTERNS) + len(security_rule_catalog.UNIVERSAL_SECURITY_PATTERNS)
    raw = https_get_json(target_url) if target_url else read_json_file(pack_path)
    if err := _verify_pack_trust_if_needed(raw, target_url, allow_unsigned):
        return {"status": "error", "error": err}
    validated = validate_rule_pack(raw) if raw is not None else {"valid": not target_url, "provider_secrets": [], "universal_patterns": [], "rejected": []}
    if target_url and not validated["valid"]:
        return {"status": "error", "error": f"Invalid rule pack from {target_url}"}
    doc = {
        "schema_version": 1, "source": target_url or "builtin", "updated_at": now_iso,
        "provider_secrets": validated["provider_secrets"], "universal_patterns": validated["universal_patterns"],
    }
    digest = atomic_write_json(pack_path, doc)
    if target_url:
        feed_trust.verify_rule_pack_envelope(raw, allow_unsigned=allow_unsigned, commit_watermark=True)
    extra = len(doc["provider_secrets"]) + len(doc["universal_patterns"])
    return {"status": "ok", "rules": builtin_count + extra, "extra_rules": extra, "rejected": len(validated.get("rejected") or ()), "sha256": digest, "updated_at": now_iso}


def _stat_key(path: Path) -> tuple[int, int, int] | None:
    """Return `(st_ino, st_mtime_ns, st_size)` for `path`, or None if missing."""
    try:
        st = path.stat()
        return (st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _load_memoized(path: Path, parser: Any, default: Any) -> Any:
    """Load and parse `path` with `(ino, mtime_ns, size)` caching for microsecond hot-reload."""
    skey = _stat_key(path)
    if skey is None:
        return default
    pkey = str(path)
    with _MEMO_LOCK:
        cached = _FILE_MEMO.get(pkey)
        if cached is not None and cached[0] == skey:
            return cached[1]
    raw = read_json_file(path)
    parsed = parser(raw) if raw is not None else default
    with _MEMO_LOCK:
        _FILE_MEMO[pkey] = (skey, parsed)
    return parsed


def _parse_two_sets(raw: Any, key_a: str, key_b: str) -> tuple[frozenset[str], frozenset[str]]:
    """Extract two string frozensets from a cached feed JSON dictionary."""
    if not isinstance(raw, dict):
        return frozenset(), frozenset()
    set_a = frozenset(str(x) for x in (raw.get(key_a) or ()) if isinstance(x, str) and x)
    set_b = frozenset(str(x) for x in (raw.get(key_b) or ()) if isinstance(x, str) and x)
    return set_a, set_b


def load_spdx_sets() -> tuple[frozenset[str], frozenset[str]]:
    """Return hot-reloaded `(spdx_licenses, spdx_exceptions)` sets from local feeds."""
    return _load_memoized(cache_root() / "feeds" / "spdx-licenses.json", lambda r: _parse_two_sets(r, "licenses", "exceptions"), (frozenset(), frozenset()))


def _parse_popular_catalog(raw: Any) -> dict[str, frozenset[str]]:
    """Extract target and known-legitimate package sets from `popular-packages.json`."""
    if not isinstance(raw, dict):
        return {"pypi": frozenset(), "npm": frozenset(), "pypi_known": frozenset(), "npm_known": frozenset()}
    return {
        key: frozenset(str(x) for x in (raw.get(key) or ()) if isinstance(x, str) and x)
        for key in ("pypi", "npm", "pypi_known", "npm_known")
    }


def load_popular_package_catalog() -> dict[str, frozenset[str]]:
    """Return hot-reloaded target and known-legitimate PyPI/npm package sets."""
    empty = {"pypi": frozenset(), "npm": frozenset(), "pypi_known": frozenset(), "npm_known": frozenset()}
    return _load_memoized(cache_root() / "feeds" / "popular-packages.json", _parse_popular_catalog, empty)


def load_popular_packages() -> tuple[frozenset[str], frozenset[str]]:
    """Return hot-reloaded `(pypi_names, npm_names)` target sets from local feeds."""
    cat = load_popular_package_catalog()
    return cat["pypi"], cat["npm"]


def _parse_rule_pack_cache(raw: Any) -> dict[str, tuple[Any, ...]]:
    """Compile validated rule-pack patterns on load."""
    validated = validate_rule_pack(raw)
    if not validated["valid"]:
        return {"provider_secrets": (), "universal_patterns": ()}
    secrets = tuple((i["name"], i["cwe"], re.compile(i["pattern"])) for i in validated["provider_secrets"])
    universal = tuple(
        (i["severity"], i["cwe"], i["message"], re.compile(i["pattern"], re.IGNORECASE if i.get("ignore_case") else 0))
        for i in validated["universal_patterns"]
    )
    return {"provider_secrets": secrets, "universal_patterns": universal}


def load_extra_security_patterns() -> dict[str, tuple[Any, ...]]:
    """Return compiled, ReDoS-verified extra patterns from `feeds/rule-pack.json`."""
    default: dict[str, tuple[Any, ...]] = {"provider_secrets": (), "universal_patterns": ()}
    return _load_memoized(cache_root() / "feeds" / "rule-pack.json", _parse_rule_pack_cache, default)


def get_provider_secret_patterns(
    builtin: tuple[tuple[str, str, re.Pattern[str]], ...],
) -> tuple[tuple[str, str, re.Pattern[str]], ...]:
    """Return built-in provider secret patterns merged with hot-reloaded rule-pack extras."""
    extra = load_extra_security_patterns().get("provider_secrets") or ()
    return (builtin + extra) if extra else builtin


def get_universal_security_patterns(
    builtin: tuple[tuple[str, str, str, re.Pattern[str]], ...],
) -> tuple[tuple[str, str, str, re.Pattern[str]], ...]:
    """Return built-in universal SAST patterns merged with hot-reloaded rule-pack extras."""
    extra = load_extra_security_patterns().get("universal_patterns") or ()
    return (builtin + extra) if extra else builtin


def feeds_digest() -> str:
    """Return short SHA-256 over active feed files so AST/Salsa caches invalidate on update."""
    fdir = cache_root() / "feeds"
    hasher = hashlib.sha256()
    any_file = False
    for name in ("rule-pack.json", "spdx-licenses.json", "popular-packages.json"):
        fpath = fdir / name
        skey = _stat_key(fpath)
        if skey is None:
            continue
        any_file = True
        hasher.update(f"{name}:{skey[0]}:{skey[1]}:{skey[2]}".encode("utf-8"))
        if name == "rule-pack.json" and skey[2] <= _SMALL_HASH_BYTES:
            with contextlib.suppress(OSError):
                hasher.update(fpath.read_bytes())
    return hasher.hexdigest()[:12] if any_file else "builtin"


__all__ = [
    "CISA_KEV_URL", "HTTP_TIMEOUT", "MAX_FEED_BYTES", "MAX_REDIRECTS",
    "MAX_REGEX_BENCH_MS", "MAX_REGEX_LEN", "SPDX_EXCEPTIONS_URL",
    "SPDX_LICENSES_URL", "TOP_NPM_URL", "TOP_PYPI_URL",
    "atomic_write_json", "cache_root", "feeds_dir", "feeds_digest",
    "get_provider_secret_patterns", "get_universal_security_patterns",
    "https_get_json", "is_safe_regex", "load_extra_security_patterns",
    "load_popular_package_catalog", "load_popular_packages", "load_spdx_sets", "read_json_file",
    "refresh_cisa_kev", "refresh_popular_packages", "refresh_rule_pack",
    "refresh_spdx_licenses", "update_lock", "utc_now_iso", "validate_rule_pack",
]
