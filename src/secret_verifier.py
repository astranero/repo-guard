#!/usr/bin/env python3
"""secret_verifier — Opt-in, rate-limited live credential verification & offline PyPI Macaroon inspector."""
from __future__ import annotations

import base64
import concurrent.futures
import hashlib
import hmac
import http.client
import json
import re
import ssl
import threading
import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ALLOWLISTED_METADATA_FIELDS: tuple[str, ...] = ("account", "user", "scopes", "livemode", "caveats", "expires_at")
_ALLOWLISTED_SET = frozenset(ALLOWLISTED_METADATA_FIELDS)
_KNOWN_PREFIXES = (
    "github_pat_", "sk_live_", "sk_test_", "rk_live_", "rk_test_", "sk-ant-", "sk-proj-",
    "pypi-", "ghp_", "gho_", "ghu_", "ghs_", "ghr_", "xoxb-", "xoxp-", "xoxa-", "xoxr-",
    "npm_", "AKIA", "ASIA", "sk-",
)
_GH_CLASSES = (("github_pat_", "fine_grained_pat"), ("ghp_", "classic_pat"), ("gho_", "oauth"), ("ghu_", "user_to_server"), ("ghs_", "server_to_server"), ("ghr_", "refresh"))
_SAFE_CUSTOM_METHODS = frozenset({"GET", "HEAD", "POST"})
_MAX_RESPONSE_BYTES, _PYPI_MIN_B64_LEN = 65_536, 85
_AWS_ACCOUNT_RE, _AWS_ARN_RE, _AWS_USERID_RE = re.compile(r"<Account>(\d{12})</Account>"), re.compile(r"<Arn>([^<]{1,256})</Arn>"), re.compile(r"<UserId>([^<]{1,128})</UserId>")
_TIME_LT_CAVEAT_RE = re.compile(r"^time\s*<\s*([0-9T:\-Z.+]+)$", re.IGNORECASE)
_PEM_HEADER_RE = re.compile(r"-{5}BEGIN (?:RSA |EC )?PRIVATE KEY-{5}")


@dataclass(frozen=True)
class HttpResponse:
    """Minimal immutable HTTP response returned by transport hooks."""

    status: int
    headers: dict[str, str]
    body: bytes


HttpClientFn = Callable[[str, str, dict[str, str], bytes | None, float], HttpResponse | tuple[int, dict[str, str], bytes]]


def _build_redacted_preview(raw: str) -> str:
    if len(raw) < 8:
        return "****"
    for prefix in _KNOWN_PREFIXES:
        if raw.startswith(prefix) and len(raw) >= len(prefix) + 8:
            return f"{prefix}****{raw[-4:]}"
    return f"{raw[:3]}****{raw[-4:]}" if len(raw) >= 12 else f"****{raw[-4:]}"


class SecretBuffer:
    """Immutable redacting secret container. Raw value only exposed via `.reveal_for_transport()`."""

    __slots__ = ("_raw_bytes", "_preview", "_sha256")

    def __init__(self, raw: str | bytes) -> None:
        raw_bytes = raw.encode("utf-8") if isinstance(raw, str) else bytes(raw)
        object.__setattr__(self, "_raw_bytes", raw_bytes)
        object.__setattr__(self, "_preview", _build_redacted_preview(raw_bytes.decode("utf-8", errors="replace")))
        object.__setattr__(self, "_sha256", hashlib.sha256(raw_bytes).hexdigest())

    @classmethod
    def coerce(cls, value: SecretBuffer | str | bytes) -> SecretBuffer:
        """Coerce raw str/bytes or SecretBuffer into an immutable SecretBuffer."""
        return value if isinstance(value, cls) else cls(value)

    def __setattr__(self, name: str, value: Any) -> None: raise AttributeError("SecretBuffer is immutable")
    def __delattr__(self, name: str) -> None: raise AttributeError("SecretBuffer is immutable")
    def __len__(self) -> int: return len(self._raw_bytes)
    def __repr__(self) -> str: return f"SecretBuffer({self._preview!r})"
    def __str__(self) -> str: return self._preview
    def __format__(self, format_spec: str) -> str: return format(self._preview, format_spec)

    @property
    def preview(self) -> str:
        """Irreversible redacted preview string."""
        return self._preview
    @property
    def sha256(self) -> str:
        """Hex SHA-256 digest of the raw secret bytes."""
        return self._sha256
    def to_dict(self) -> dict[str, Any]:
        """Serialize strictly redacted metadata (never raw bytes or secret text)."""
        return {"preview": self._preview, "length": len(self._raw_bytes), "sha256_prefix": self._sha256[:12]}
    def reveal_for_transport(self) -> str:
        """Explicitly reveal raw secret text strictly for live transport or offline decoding."""
        return self._raw_bytes.decode("utf-8", errors="surrogateescape")
    def reveal_bytes_for_transport(self) -> bytes:
        """Explicitly reveal raw secret bytes strictly for HMAC signing or binary decoding."""
        return bytes(self._raw_bytes)


def compute_dedup_hash(provider: str, secret_buf: SecretBuffer, extra_buf: SecretBuffer | None = None) -> str:
    """Compute SHA-256 deduplication key for `provider:raw_secret` without leaking plaintext."""
    hasher = hashlib.sha256(provider.lower().encode("utf-8") + b":" + secret_buf.reveal_bytes_for_transport())
    if extra_buf is not None:
        hasher.update(b":" + extra_buf.reveal_bytes_for_transport())
    return hasher.hexdigest()

def _sanitize_metadata(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    src = raw or {}
    scopes, caveats = src.get("scopes"), src.get("caveats")
    return {
        "account": str(src["account"]) if src.get("account") is not None else None,
        "user": str(src["user"]) if src.get("user") is not None else None,
        "scopes": [str(x) for x in scopes] if isinstance(scopes, (list, tuple)) else [],
        "livemode": src["livemode"] if isinstance(src.get("livemode"), bool) else None,
        "caveats": [str(x) for x in caveats] if isinstance(caveats, (list, tuple)) else [],
        "expires_at": str(src["expires_at"]) if src.get("expires_at") is not None else None,
    }

def _make_result(provider: str, status: str, buf: SecretBuffer, dedup: str, metadata: dict[str, Any] | None = None, error: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"provider": provider, "status": status, "secret_preview": buf.preview, "dedup_hash": dedup, "metadata": _sanitize_metadata(metadata), "deduplicated": False}
    if error:
        out["error"] = error
    return out


class _ProviderBucket:
    """Thread-safe per-provider token bucket rate limiter + HTTP 429 circuit breaker."""

    def __init__(self, rate: float, max_concurrency: int, clock: Callable[[], float], sleeper: Callable[[float], None]) -> None:
        self._rate, self._capacity = max(0.1, float(rate)), max(1.0, float(rate))
        self._tokens, self._clock, self._sleeper, self._last_refill, self._open_until = self._capacity, clock, sleeper, clock(), 0.0
        self._lock, self._sem = threading.Lock(), threading.Semaphore(max(1, int(max_concurrency)))

    def is_circuit_open(self) -> bool:
        """Return True while the provider circuit breaker cooldown is active."""
        with self._lock: return self._clock() < self._open_until
    def trip_circuit(self, cooldown_seconds: float = 60.0) -> None:
        """Trip the circuit breaker for this provider."""
        with self._lock: self._open_until = max(self._open_until, self._clock() + max(1.0, min(cooldown_seconds, 600.0)))
    def acquire(self) -> bool:
        """Consume a token and concurrency slot, or return False if circuit breaker is open."""
        wait = 0.0
        with self._lock:
            now = self._clock()
            if now < self._open_until: return False
            self._tokens = min(self._capacity, self._tokens + (now - self._last_refill) * self._rate)
            self._last_refill = now
            if self._tokens >= 1.0: self._tokens -= 1.0
            else: wait, self._tokens = (1.0 - self._tokens) / self._rate, 0.0
        if wait > 0.0: self._sleeper(wait)
        self._sem.acquire()
        return True
    def release(self) -> None:
        """Release the acquired concurrency semaphore slot."""
        self._sem.release()

def _default_https_request(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> HttpResponse:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Live verification transport requires a valid https:// URL")
    target = f"{parsed.path or '/'}?{parsed.query}" if parsed.query else (parsed.path or "/")
    ctx = ssl.create_default_context()
    # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
    conn = http.client.HTTPSConnection(parsed.hostname, port=parsed.port or 443, timeout=timeout, context=ctx)
    try:
        conn.request(method, target, body=body, headers=headers)
        resp = conn.getresponse()
        return HttpResponse(int(resp.status), {k.lower(): v for k, v in resp.getheaders()}, resp.read(_MAX_RESPONSE_BYTES))
    finally:
        conn.close()

def _normalize_response(raw: HttpResponse | tuple[int, dict[str, str], bytes]) -> HttpResponse:
    s, h, b = (raw.status, raw.headers, raw.body) if isinstance(raw, HttpResponse) else raw
    return HttpResponse(int(s), {k.lower(): v for k, v in h.items()}, bytes(b))

def _parse_json_body(body: bytes) -> dict[str, Any]:
    try:
        parsed = json.loads(body.decode("utf-8", errors="replace"))
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, json.JSONDecodeError):
        return {}

def _retry_after_seconds(headers: dict[str, str]) -> float:
    try:
        return max(1.0, min(float(headers.get("retry-after", "").strip() or "60"), 600.0))
    except ValueError:
        return 60.0

def _read_varint(data: bytes, offset: int) -> tuple[int, int]:
    value, shift, pos = 0, 0, offset
    while pos < len(data) and shift <= 35:
        byte, pos = data[pos], pos + 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return value, pos
        shift += 7
    raise ValueError("Truncated or malformed varint")

def _read_macaroon_packet(data: bytes, offset: int) -> tuple[int, bytes, int]:
    if offset >= len(data):
        raise ValueError("Unexpected end of macaroon stream")
    ftype, offset = data[offset], offset + 1
    if ftype == 0:
        return 0, b"", offset
    length, offset = _read_varint(data, offset)
    if length < 0 or offset + length > len(data):
        raise ValueError("Macaroon packet length exceeds buffer")
    return ftype, data[offset:offset + length], offset + length

def _read_macaroon_section(raw: bytes, pos: int) -> tuple[dict[int, str], int]:
    fields: dict[int, str] = {}
    while True:
        ftype, payload, pos = _read_macaroon_packet(raw, pos)
        if ftype == 0:
            return fields, pos
        if ftype in (1, 2) and ftype not in fields:
            fields[ftype] = payload.decode("utf-8", errors="replace")

def _parse_macaroon_v2_bytes(raw: bytes) -> dict[str, Any]:
    if len(raw) < 10 or raw[0] != 0x02:
        raise ValueError("Unsupported or truncated macaroon v2 header")
    header, pos = _read_macaroon_section(raw, 1)
    caveats: list[str] = []
    while pos < len(raw):
        ftype, payload, pos = _read_macaroon_packet(raw, pos)
        if ftype == 0:
            break
        sub, pos = _read_macaroon_section(raw, pos)
        cid = payload.decode("utf-8", errors="replace") if ftype == 2 else sub.get(2, "")
        if cid:
            caveats.append(cid)
    has_sig = pos < len(raw) and (lambda pkt: pkt[0] == 6 and len(pkt[1]) >= 16)(_read_macaroon_packet(raw, pos))
    if not header.get(2) or not has_sig:
        raise ValueError("Missing macaroon identifier or signature")
    return {"location": header.get(1, ""), "identifier": header[2], "caveats": caveats}

@dataclass(frozen=True)
class _HttpsAttempt:
    """Structured result of a rate-limited HTTPS verification call."""

    response: HttpResponse | None = None
    error: str | None = None


def _extract_iso_expiry(epoch_or_iso: Any) -> tuple[str | None, bool]:
    now, dt = datetime.now(timezone.utc), None
    if isinstance(epoch_or_iso, (int, float)):
        try:
            dt = datetime.fromtimestamp(float(epoch_or_iso), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            dt = None
    elif isinstance(epoch_or_iso, str):
        try:
            dt = datetime.fromisoformat(epoch_or_iso.replace("Z", "+00:00"))
        except ValueError:
            dt = None
    if dt is None:
        return None, False
    dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return dt.isoformat(), dt <= now

def _add_projects_scope(projects: Any, scopes: list[str], caveats_out: list[str]) -> bool:
    if not isinstance(projects, list):
        return False
    projs = [str(p) for p in projects]
    scopes.extend(f"project:{p}" for p in projs)
    caveats_out.append(f"projects:{','.join(projs)}")
    return True

def _interpret_pypi_dict_caveat(parsed: dict[str, Any], scopes: list[str], caveats_out: list[str]) -> tuple[str | None, bool]:
    perms = parsed.get("permissions")
    if perms == "user":
        scopes.append("user:all-projects")
        caveats_out.append("scope:account-wide")
    elif isinstance(perms, dict):
        _add_projects_scope(perms.get("projects"), scopes, caveats_out)
    exp_val = parsed.get("exp") or parsed.get("expires_at")
    return _extract_iso_expiry(exp_val) if exp_val is not None else (None, False)

def _interpret_pypi_list_caveat(parsed: list[Any], scopes: list[str], caveats_out: list[str]) -> tuple[str | None, bool]:
    if len(parsed) >= 3 and parsed[0] == 0:
        caveats_out.append(f"expiry:nbf={parsed[1]},exp={parsed[2]}")
        return _extract_iso_expiry(parsed[2])
    if len(parsed) >= 2 and parsed[0] == 1 and isinstance(parsed[1], dict) and _add_projects_scope(parsed[1].get("projects"), scopes, caveats_out):
        return None, False
    caveats_out.append(json.dumps(parsed, separators=(",", ":"))[:160])
    return None, False

def _interpret_pypi_caveat(raw_caveat: str, scopes: list[str], caveats_out: list[str]) -> tuple[str | None, bool]:
    try:
        parsed = json.loads(raw_caveat)
    except (ValueError, json.JSONDecodeError):
        match = _TIME_LT_CAVEAT_RE.match(raw_caveat.strip())
        caveats_out.append(raw_caveat[:160])
        return _extract_iso_expiry(match.group(1)) if match else (None, False)
    if isinstance(parsed, dict):
        return _interpret_pypi_dict_caveat(parsed, scopes, caveats_out)
    if isinstance(parsed, list):
        return _interpret_pypi_list_caveat(parsed, scopes, caveats_out)
    caveats_out.append(raw_caveat[:160])
    return None, False


def inspect_pypi_macaroon(secret_buf: SecretBuffer | str) -> dict[str, Any]:
    """100% offline PyPI Macaroon v2 binary inspector — NEVER calls any PyPI network endpoint."""
    buf = SecretBuffer.coerce(secret_buf)
    dedup, raw_token = compute_dedup_hash("pypi", buf), buf.reveal_for_transport().strip()
    if not raw_token.startswith("pypi-") or len(raw_token) - 5 < _PYPI_MIN_B64_LEN:
        return _make_result("pypi", "verified_inactive", buf, dedup, {"caveats": ["missing_pypi_prefix" if not raw_token.startswith("pypi-") else "token_too_short"]})
    b64 = raw_token[5:]
    try:
        parsed = _parse_macaroon_v2_bytes(base64.urlsafe_b64decode((b64 + "=" * (-len(b64) % 4)).encode("ascii")))
    except (ValueError, UnicodeEncodeError):
        return _make_result("pypi", "verified_inactive", buf, dedup, {"caveats": ["malformed_macaroon_v2"]})
    scopes, caveats_out, expires_at, expired = [], [], None, False
    for cav in parsed["caveats"]:
        exp_iso, is_exp = _interpret_pypi_caveat(cav, scopes, caveats_out)
        expires_at, expired = exp_iso or expires_at, expired or is_exp
    loc = parsed["location"] or "pypi.org"
    meta = {"account": loc, "user": parsed["identifier"], "scopes": scopes or ["user:unscoped"], "livemode": loc == "pypi.org", "caveats": caveats_out + (["expired"] if expired else []), "expires_at": expires_at}
    return _make_result("pypi", "verified_inactive" if expired else "verified_offline_macaroon", buf, dedup, meta)

def _verify_github(buf: SecretBuffer, resp: HttpResponse) -> tuple[str, dict[str, Any]]:
    tclass = next((lbl for pfx, lbl in _GH_CLASSES if buf.preview.startswith(pfx)), "unknown")
    if resp.status == 200:
        data = _parse_json_body(resp.body)
        scopes = [s.strip() for s in resp.headers.get("x-oauth-scopes", "").split(",") if s.strip()]
        return "verified_active", {"account": str(data["id"]) if data.get("id") is not None else data.get("login"), "user": data.get("login"), "scopes": scopes, "livemode": True, "caveats": [f"token_class:{tclass}"], "expires_at": resp.headers.get("github-authentication-token-expiration")}
    if resp.status == 401: return "verified_inactive", {"caveats": [f"token_class:{tclass}"]}
    if resp.status == 403 and resp.headers.get("x-ratelimit-remaining") != "0": return "verified_active", {"caveats": [f"token_class:{tclass}", "restricted_scope"]}
    return "unverified_error", {"caveats": [f"http_status:{resp.status}"]}
def _verify_stripe(buf: SecretBuffer, resp: HttpResponse) -> tuple[str, dict[str, Any]]:
    is_live = buf.preview.startswith(("sk_live_", "rk_live_"))
    if resp.status == 200: return "verified_active", {"account": _parse_json_body(resp.body).get("id"), "livemode": is_live, "caveats": ["account_access"]}
    if resp.status == 403: return "verified_active", {"livemode": is_live, "caveats": ["restricted_key"]}
    return ("verified_inactive", {"livemode": is_live}) if resp.status == 401 else ("unverified_error", {"livemode": is_live, "caveats": [f"http_status:{resp.status}"]})
def _verify_model_list(resp: HttpResponse, org_header: str) -> tuple[str, dict[str, Any]]:
    if resp.status == 200:
        models = _parse_json_body(resp.body).get("data")
        cnt = len(models) if isinstance(models, list) else 0
        return "verified_active", {"account": resp.headers.get(org_header), "scopes": [f"models:{cnt}"], "livemode": True, "caveats": [f"accessible_models:{cnt}"]}
    return ("verified_inactive", {}) if resp.status == 401 else ("unverified_error", {"caveats": [f"http_status:{resp.status}"]})
def _verify_slack(resp: HttpResponse) -> tuple[str, dict[str, Any]]:
    if resp.status == 200:
        data = _parse_json_body(resp.body)
        if data.get("ok") is True:
            scopes = [s.strip() for s in resp.headers.get("x-oauth-scopes", "").split(",") if s.strip()]
            return "verified_active", {"account": data.get("team_id"), "user": data.get("user_id"), "scopes": scopes, "livemode": True}
        return "verified_inactive", {"caveats": [f"slack_error:{data.get('error', 'invalid_auth')}"]}
    return ("verified_inactive", {}) if resp.status == 401 else ("unverified_error", {"caveats": [f"http_status:{resp.status}"]})
def _verify_npm(resp: HttpResponse) -> tuple[str, dict[str, Any]]:
    if resp.status == 200:
        user = _parse_json_body(resp.body).get("username")
        return "verified_active", {"account": user, "user": user, "livemode": True}
    return ("verified_inactive", {}) if resp.status == 401 else ("unverified_error", {"caveats": [f"http_status:{resp.status}"]})

def _sign_aws_sts_headers(access_buf: SecretBuffer, secret_buf: SecretBuffer, body: bytes) -> dict[str, str]:
    now = datetime.now(timezone.utc)
    amz_date, date_stamp = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    host, ctype, signed = "sts.amazonaws.com", "application/x-www-form-urlencoded; charset=utf-8", "content-type;host;x-amz-date"
    canonical = f"POST\n/\n\ncontent-type:{ctype}\nhost:{host}\nx-amz-date:{amz_date}\n\n{signed}\n{hashlib.sha256(body).hexdigest()}"
    scope = f"{date_stamp}/us-east-1/sts/aws4_request"
    sts = f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"
    key = b"AWS4" + secret_buf.reveal_bytes_for_transport()
    for part in (date_stamp.encode("utf-8"), b"us-east-1", b"sts", b"aws4_request"):
        key = hmac.new(key, part, hashlib.sha256).digest()
    sig = hmac.new(key, sts.encode("utf-8"), hashlib.sha256).hexdigest()
    return {"Host": host, "Content-Type": ctype, "X-Amz-Date": amz_date, "Authorization": f"AWS4-HMAC-SHA256 Credential={access_buf.reveal_for_transport()}/{scope}, SignedHeaders={signed}, Signature={sig}"}

def _parse_aws_sts_response(resp: HttpResponse) -> tuple[str, dict[str, Any]]:
    if resp.status == 200:
        xml = resp.body.decode("utf-8", errors="replace")
        acc, arn, uid = _AWS_ACCOUNT_RE.search(xml), _AWS_ARN_RE.search(xml), _AWS_USERID_RE.search(xml)
        return "verified_active", {"account": acc.group(1) if acc else None, "user": arn.group(1) if arn else None, "livemode": True, "caveats": [f"user_id:{uid.group(1)}"] if uid else []}
    return ("verified_inactive", {}) if resp.status in (401, 403) else ("unverified_error", {"caveats": [f"http_status:{resp.status}"]})

def _extract_gcp_service_account(buf: SecretBuffer) -> tuple[bool, dict[str, Any], str]:
    try:
        data = json.loads(buf.reveal_for_transport())
    except (ValueError, json.JSONDecodeError):
        return False, {"caveats": ["invalid_json"]}, ""
    if not isinstance(data, dict) or data.get("type") != "service_account":
        return False, {"caveats": ["not_service_account"]}, ""
    email, proj, kid = str(data.get("client_email", "")).strip(), str(data.get("project_id", "")).strip(), str(data.get("private_key_id", "")).strip()
    token_uri = str(data.get("token_uri", "https://oauth2.googleapis.com/token")).strip()
    if not (email and proj and kid and _PEM_HEADER_RE.search(str(data.get("private_key", "")))):
        return False, {"account": proj or None, "user": email or None, "caveats": ["incomplete_service_account"]}, ""
    return True, {"account": proj, "user": email, "livemode": True, "caveats": [f"private_key_id:{kid[:16]}", f"token_uri:{token_uri}"]}, kid

def _build_provider_request(provider: str, buf: SecretBuffer) -> tuple[str, str, dict[str, str], bytes | None]:
    raw = buf.reveal_for_transport()
    specs: dict[str, tuple[str, str, dict[str, str], bytes | None]] = {
        "github": ("GET", "https://api.github.com/user", {"Authorization": f"Bearer {raw}", "Accept": "application/vnd.github+json", "User-Agent": "repo-guard/4.0", "X-GitHub-Api-Version": "2022-11-28"}, None),
        "stripe": ("GET", "https://api.stripe.com/v1/account", {"Authorization": f"Bearer {raw}"}, None),
        "openai": ("GET", "https://api.openai.com/v1/models", {"Authorization": f"Bearer {raw}"}, None),
        "anthropic": ("GET", "https://api.anthropic.com/v1/models", {"x-api-key": raw, "anthropic-version": "2023-06-01"}, None),
        "slack": ("POST", "https://slack.com/api/auth.test", {"Authorization": f"Bearer {raw}", "Content-Type": "application/x-www-form-urlencoded"}, b""),
        "npm": ("GET", "https://registry.npmjs.org/-/whoami", {"Authorization": f"Bearer {raw}"}, None),
    }
    if provider not in specs:
        raise ValueError(f"Unsupported provider: {provider}")
    return specs[provider]

_PROVIDER_CLASSIFIERS: dict[str, Callable[[SecretBuffer, HttpResponse], tuple[str, dict[str, Any]]]] = {
    "github": _verify_github, "stripe": _verify_stripe,
    "openai": lambda _b, r: _verify_model_list(r, "openai-organization"),
    "anthropic": lambda _b, r: _verify_model_list(r, "anthropic-organization-id"),
    "slack": lambda _b, r: _verify_slack(r), "npm": lambda _b, r: _verify_npm(r),
}


class SecretVerifier:
    """Opt-in, deduplicated, rate-limited credential verifier with per-provider circuit breaker."""

    def __init__(self, *, allow_network: bool = False, rate_per_sec: float = 5.0, max_concurrency: int = 4, timeout: float = 5.0, http_client: HttpClientFn | None = None) -> None:
        self.allow_network, self.rate_per_sec = bool(allow_network), float(rate_per_sec)
        self.max_concurrency, self.timeout = max(1, int(max_concurrency)), float(timeout)
        self._http_client = http_client or _default_https_request
        self._buckets: dict[str, _ProviderBucket] = {}
        self._cache: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def _bucket_for(self, provider: str) -> _ProviderBucket:
        with self._lock: return self._buckets.setdefault(provider, _ProviderBucket(self.rate_per_sec, self.max_concurrency, time.monotonic, time.sleep))
    def _execute_https(self, provider: str, method: str, url: str, headers: dict[str, str], body: bytes | None) -> _HttpsAttempt:
        bucket = self._bucket_for(provider)
        if not bucket.acquire(): return _HttpsAttempt(error="circuit_breaker_open")
        try: resp = _normalize_response(self._http_client(method, url, headers, body, self.timeout))
        except (OSError, ValueError, http.client.HTTPException) as exc: return _HttpsAttempt(error=f"transport_error:{type(exc).__name__}")
        finally: bucket.release()
        if resp.status == 429:
            bucket.trip_circuit(_retry_after_seconds(resp.headers))
            return _HttpsAttempt(error="rate_limited_429")
        return _HttpsAttempt(response=resp)
    def _verify_aws(self, access_buf: SecretBuffer, secret_buf: SecretBuffer | None, dedup: str) -> dict[str, Any]:
        if secret_buf is None or len(secret_buf) == 0: return _make_result("aws", "unverifiable_offline", access_buf, dedup, {"caveats": ["missing_aws_secret_key"]})
        if not self.allow_network: return _make_result("aws", "unverifiable_offline", access_buf, dedup)
        body = b"Action=GetCallerIdentity&Version=2011-06-15"
        attempt = self._execute_https("aws", "POST", "https://sts.amazonaws.com/", _sign_aws_sts_headers(access_buf, secret_buf, body), body)
        if attempt.error or attempt.response is None: return _make_result("aws", "unverified_error", access_buf, dedup, error=attempt.error)
        status, meta = _parse_aws_sts_response(attempt.response)
        return _make_result("aws", status, access_buf, dedup, meta)
    def _verify_gcp(self, buf: SecretBuffer, dedup: str) -> dict[str, Any]:
        valid, meta, kid = _extract_gcp_service_account(buf)
        if not valid: return _make_result("gcp", "verified_inactive", buf, dedup, meta)
        if not self.allow_network: return _make_result("gcp", "unverifiable_offline", buf, dedup, meta)
        url = f"https://www.googleapis.com/robot/v1/metadata/x509/{urllib.parse.quote(str(meta['user']), safe='')}"
        attempt = self._execute_https("gcp", "GET", url, {"Accept": "application/json"}, None)
        if attempt.error or attempt.response is None: return _make_result("gcp", "unverified_error", buf, dedup, meta, error=attempt.error)
        resp = attempt.response
        if resp.status == 200: return _make_result("gcp", "verified_active" if kid in _parse_json_body(resp.body) else "verified_inactive", buf, dedup, meta)
        return _make_result("gcp", "verified_inactive" if resp.status == 404 else "unverified_error", buf, dedup, meta)
    def _verify_standard(self, prov: str, buf: SecretBuffer, dedup: str) -> dict[str, Any]:
        try: method, url, headers, body = _build_provider_request(prov, buf)
        except ValueError as exc: return _make_result(prov, "unverifiable_offline", buf, dedup, error=str(exc))
        attempt = self._execute_https(prov, method, url, headers, body)
        if attempt.error or attempt.response is None: return _make_result(prov, "unverified_error", buf, dedup, error=attempt.error)
        status, meta = _PROVIDER_CLASSIFIERS[prov](buf, attempt.response)
        return _make_result(prov, status, buf, dedup, meta)

    def verify(self, provider: str, secret: SecretBuffer | str | bytes, *, secondary_secret: SecretBuffer | str | bytes | None = None) -> dict[str, Any]:
        """Verify a single secret credential respecting opt-in, dedup, and rate-limit invariants."""
        prov, buf = provider.strip().lower(), SecretBuffer.coerce(secret)
        sec_buf = SecretBuffer.coerce(secondary_secret) if secondary_secret is not None else None
        dedup = compute_dedup_hash(prov, buf, sec_buf)
        with self._lock:
            if (hit := self._cache.get(dedup)) is not None:
                return {**hit, "metadata": dict(hit["metadata"]), "deduplicated": True}
        if prov == "pypi":
            res = inspect_pypi_macaroon(buf)
        elif prov == "gcp":
            res = self._verify_gcp(buf, dedup)
        elif prov == "aws":
            res = self._verify_aws(buf, sec_buf, dedup)
        elif not self.allow_network:
            return _make_result(prov, "unverifiable_offline", buf, dedup)
        else:
            res = self._verify_standard(prov, buf, dedup)
        if res["status"] != "unverifiable_offline":
            with self._lock:
                self._cache[dedup] = dict(res)
        return res

    def verify_batch(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Deduplicate and verify a batch of `{provider, secret, secondary_secret?}` items concurrently."""
        ordered_keys, unique_jobs = _dedup_batch_items(items)
        results_by_key: dict[str, dict[str, Any]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_concurrency) as pool:
            futs = {pool.submit(self.verify, j["provider"], j["secret"], secondary_secret=j["secondary_secret"]): k for k, j in unique_jobs.items()}
            for fut in concurrent.futures.as_completed(futs):
                results_by_key[futs[fut]] = fut.result()
        return _expand_batch_results(ordered_keys, results_by_key)

def _dedup_batch_items(items: list[dict[str, Any]]) -> tuple[list[str], dict[str, dict[str, Any]]]:
    ordered_keys, unique_jobs = [], {}
    for item in items:
        prov, buf = str(item.get("provider", "")).strip().lower(), SecretBuffer.coerce(item["secret"])
        sec = SecretBuffer.coerce(item["secondary_secret"]) if item.get("secondary_secret") is not None else None
        key = compute_dedup_hash(prov, buf, sec)
        ordered_keys.append(key)
        unique_jobs.setdefault(key, {"provider": prov, "secret": buf, "secondary_secret": sec})
    return ordered_keys, unique_jobs
def _expand_batch_results(ordered_keys: list[str], results_by_key: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    seen_out, output = set(), []
    for key in ordered_keys:
        output.append({**results_by_key[key], "metadata": dict(results_by_key[key]["metadata"]), "deduplicated": key in seen_out})
        seen_out.add(key)
    return output
def _extract_custom_metadata(body: bytes, field_map: Any) -> dict[str, Any]:
    data = _parse_json_body(body)
    if isinstance(field_map, dict): return _sanitize_metadata({k: data[str(src)] for k, src in field_map.items() if k in _ALLOWLISTED_SET and str(src) in data})
    if isinstance(field_map, (list, tuple)): return _sanitize_metadata({k: data[k] for k in field_map if k in _ALLOWLISTED_SET and k in data})
    return _sanitize_metadata()
def _classify_custom_response(provider: str, buf: SecretBuffer, dedup: str, resp: HttpResponse, rule_spec: dict[str, Any]) -> dict[str, Any]:
    active, inactive = {int(s) for s in rule_spec.get("active_statuses", [200])}, {int(s) for s in rule_spec.get("inactive_statuses", [401, 403])}
    if resp.status in active: return _make_result(provider, "verified_active", buf, dedup, _extract_custom_metadata(resp.body, rule_spec.get("allowlisted_fields")))
    if resp.status in inactive: return _make_result(provider, "verified_inactive", buf, dedup)
    return _make_result(provider, "unverified_error", buf, dedup, {"caveats": [f"http_status:{resp.status}"]})


def verify_with_custom_rule(
    secret_buf: SecretBuffer | str | bytes, rule_spec: dict[str, Any], *,
    allow_network: bool = False, http_client: HttpClientFn | None = None, timeout: float = 5.0,
) -> dict[str, Any]:
    """Verify a credential against a declarative JSON/YAML rule with strict HTTPS & metadata allowlisting."""
    buf = SecretBuffer.coerce(secret_buf)
    provider = str(rule_spec.get("name") or rule_spec.get("provider") or "custom").strip().lower()
    dedup = compute_dedup_hash(provider, buf)
    if not allow_network:
        return _make_result(provider, "unverifiable_offline", buf, dedup)
    url, method = str(rule_spec.get("url", "")).strip(), str(rule_spec.get("method", "GET")).strip().upper()
    if not url.startswith("https://") or method not in _SAFE_CUSTOM_METHODS:
        return _make_result(provider, "unverified_error", buf, dedup, error="invalid_rule_spec")
    raw = buf.reveal_for_transport()
    headers = {str(k): str(v).replace("{{secret}}", raw).replace("{secret}", raw) for k, v in (rule_spec.get("headers_template") or {}).items()}
    try:
        resp = _normalize_response((http_client or _default_https_request)(method, url, headers, None, float(timeout)))
    except (OSError, ValueError, http.client.HTTPException) as exc:
        return _make_result(provider, "unverified_error", buf, dedup, error=f"transport_error:{type(exc).__name__}")
    return _classify_custom_response(provider, buf, dedup, resp, rule_spec)


def _run_legacy_kingfisher_module(text_or_path: str | Path) -> dict[str, Any]:
    try:
        import kingfisher_secret_scanner  # type: ignore[import-not-found]
    except ImportError:
        return {"available": False, "findings": []}
    target = str(text_or_path)
    scanner = (getattr(kingfisher_secret_scanner, "scan_path", None) if Path(target).exists() else None) or getattr(kingfisher_secret_scanner, "scan_text", None) or getattr(kingfisher_secret_scanner, "scan", None)
    if not callable(scanner):
        return {"available": True, "findings": []}
    sanitized: list[dict[str, Any]] = []
    for hit in scanner(target) or []:
        item = dict(hit) if isinstance(hit, dict) else {"message": str(hit)}
        for key in ("secret", "match", "raw", "value"):
            if isinstance(item.get(key), str):
                item[key] = SecretBuffer(item[key]).preview
        sanitized.append(item)
    return {"available": True, "findings": sanitized}


def run_kingfisher_bridge(text_or_path: str | Path, *, verify: bool = False) -> dict[str, Any]:
    """Optional bridge preferring Apache-2.0 Rust `kingfisher` CLI with legacy module fallback."""
    import secret_bridges

    res = secret_bridges.run_kingfisher_cli(text_or_path, verify=verify)
    if res.available:
        sanitized = [
            {"secret": f.get("secret_preview", "****"), **{k: v for k, v in f.items() if k != "secret_preview"}}
            for f in res.findings
        ]
        return {"available": True, "findings": sanitized}
    return _run_legacy_kingfisher_module(text_or_path)
