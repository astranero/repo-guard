#!/usr/bin/env python3
"""Comprehensive unit tests for repo-guard v4.0 `secret_verifier`."""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import secret_verifier  # noqa: E402


def _encode_varint(n: int) -> bytes:
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _macaroon_pkt(ftype: int, payload: bytes) -> bytes:
    return bytes([ftype]) + _encode_varint(len(payload)) + payload


def _build_synthetic_pypi_macaroon(
    *,
    location: str = "pypi.org",
    identifier: str = "01234567-89ab-cdef-0123-456789abcdef",
    caveats: list[str] | None = None,
) -> str:
    """Build a valid binary libmacaroons v2 PyPI API token (100% synthetic, offline)."""
    buf = bytearray([0x02])
    buf += _macaroon_pkt(1, location.encode("utf-8"))
    buf += _macaroon_pkt(2, identifier.encode("utf-8"))
    buf.append(0x00)
    for cav in caveats or []:
        buf += _macaroon_pkt(2, cav.encode("utf-8"))
        buf.append(0x00)
    buf.append(0x00)
    buf += _macaroon_pkt(6, b"\xab" * 32)
    b64 = base64.urlsafe_b64encode(bytes(buf)).decode("ascii").rstrip("=")
    return f"pypi-{b64}"


def _sample_gcp_sa_json(*, valid: bool = True) -> str:
    pem_hdr = "-" * 5 + "BEGIN PRIVATE KEY" + "-" * 5
    pem_ftr = "-" * 5 + "END PRIVATE KEY" + "-" * 5
    payload = {
        "type": "service_account" if valid else "authorized_user",
        "project_id": "demo-security-proj-123",
        "private_key_id": "deadbeef1234567890abcdef",
        "private_key": f"{pem_hdr}\nMIIBVQIBADANBgkqhkiG9w0BAQEFAASC\n{pem_ftr}\n" if valid else "",
        "client_email": "ci-bot@demo-security-proj-123.iam.gserviceaccount.com",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    return json.dumps(payload)


def _mock_provider_router(
    method: str, url: str, headers: dict, body: bytes | None, timeout: float,
) -> tuple[int, dict[str, str], bytes]:
    if "api.github.com/user" in url:
        return (200, {"X-OAuth-Scopes": "repo, workflow", "github-authentication-token-expiration": "2027-01-01 00:00:00 UTC"}, json.dumps({"id": 7, "login": "devbot"}).encode())
    if "api.stripe.com/v1/account" in url:
        if ("rk_" + "live_") in headers.get("Authorization", ""):
            return (403, {}, b'{"error":{"message":"restricted key lacks account read"}}')
        return (200, {}, json.dumps({"id": "acct_1LiveAcc"}).encode())
    if "api.openai.com/v1/models" in url:
        return (200, {"openai-organization": "org-openai-1"}, json.dumps({"data": [{"id": "gpt-4o"}, {"id": "gpt-4o-mini"}]}).encode())
    if "api.anthropic.com/v1/models" in url:
        return (200, {"anthropic-organization-id": "org-anth-9"}, json.dumps({"data": [{"id": "claude-3-7"}, {"id": "claude-3-5"}, {"id": "claude-haiku"}]}).encode())
    if "slack.com/api/auth.test" in url:
        return (200, {"x-oauth-scopes": "chat:write,users:read"}, json.dumps({"ok": True, "team_id": "T12345", "user_id": "U99999"}).encode())
    if "registry.npmjs.org/-/whoami" in url:
        return (200, {}, json.dumps({"username": "pkg_maintainer"}).encode())
    return (401, {}, b"{}")


def _make_aws_gcp_custom_http(captured_aws: dict[str, str]):
    def _client(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
        if "sts.amazonaws.com" in url:
            captured_aws.update(headers)
            xml = (
                "<GetCallerIdentityResponse><GetCallerIdentityResult>"
                "<Arn>arn:aws:iam::123456789012:user/ci-deployer</Arn>"
                "<UserId>AIDAEXAMPLE123456</UserId>"
                "<Account>123456789012</Account>"
                "</GetCallerIdentityResult></GetCallerIdentityResponse>"
            )
            return (200, {}, xml.encode("utf-8"))
        if "googleapis.com/robot/v1/metadata/x509/" in url:
            return (200, {}, json.dumps({"deadbeef1234567890abcdef": "CERT_DATA"}).encode())
        if "api.custom.example" in url:
            return (200, {}, json.dumps({"org_id": "acme-42", "login_name": "svc", "secret_leak": "NOPE"}).encode())
        return (401, {}, b"")
    return _client


class TestSecretBufferInvariants(unittest.TestCase):
    """Invariant 1: SecretBuffer is immutable and NEVER leaks raw credentials."""

    def test_redaction_across_repr_str_format_and_json(self) -> None:
        raw = "sk_" + "live_51TestSecretValueNeverLeak9a2f"
        buf = secret_verifier.SecretBuffer(raw)
        self.assertEqual(buf.preview, "sk_live_****9a2f")
        self.assertEqual(str(buf), "sk_live_****9a2f")
        self.assertEqual(repr(buf), "SecretBuffer('sk_live_****9a2f')")
        self.assertIn("sk_live_****9a2f", f"{buf:>20}")
        serialized = json.dumps(buf.to_dict())
        for emitted in (repr(buf), str(buf), f"{buf}", serialized):
            self.assertNotIn(raw, emitted)
            self.assertNotIn("TestSecretValueNeverLeak", emitted)
        self.assertEqual(buf.reveal_for_transport(), raw)
        self.assertEqual(buf.reveal_bytes_for_transport(), raw.encode("utf-8"))

    def test_short_secret_and_bytes_input_and_immutability(self) -> None:
        short_buf = secret_verifier.SecretBuffer("tiny12")
        self.assertEqual(str(short_buf), "****")
        self.assertNotIn("tiny12", repr(short_buf))

        bytes_buf = secret_verifier.SecretBuffer(b"ghp_" + b"AbCdEfGhIjKlMnOpQrStUvWxYz123456")
        self.assertEqual(bytes_buf.preview, "ghp_****3456")
        self.assertNotIn("AbCdEfGh", str(bytes_buf))

        with self.assertRaises(AttributeError):
            bytes_buf.preview = "hacked"  # type: ignore[misc]
        with self.assertRaises(AttributeError):
            del bytes_buf._raw_bytes  # type: ignore[misc]


class TestOfflineDefaultDedupAndCircuitBreaker(unittest.TestCase):
    """Invariants 2, 3, and 4: opt-in offline default, SHA-256 dedup, 429 breaker, allowlisted metadata."""

    def test_offline_default_makes_zero_http_calls(self) -> None:
        calls: list[tuple] = []

        def spy_client(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
            calls.append((method, url))
            raise AssertionError("HTTP client must never be called when allow_network=False")

        verifier = secret_verifier.SecretVerifier(http_client=spy_client)
        self.assertFalse(verifier.allow_network)

        for prov, tok in (
            ("github", "ghp_" + "1234567890abcdefghijklmnopqrstuvwx"),
            ("stripe", "sk_" + "live_1234567890abcdefghijklmnopqr"),
            ("openai", "sk-proj-" + "1234567890abcdefghijklmnopqr"),
            ("anthropic", "sk-ant-" + "1234567890abcdefghijklmnopqr"),
            ("slack", "xoxb-" + "1234567890-abcdefghijklmno"),
            ("npm", "npm_" + "1234567890abcdefghijklmnopqrstuv"),
        ):
            res = verifier.verify(prov, tok)
            self.assertEqual(res["status"], "unverifiable_offline")
            self.assertNotIn(tok, json.dumps(res))

        aws_res = verifier.verify("aws", "AKIA" + "IOSFODNN7EXAMPLE", secondary_secret="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
        self.assertEqual(aws_res["status"], "unverifiable_offline")

        gcp_res = verifier.verify("gcp", _sample_gcp_sa_json(valid=True))
        self.assertEqual(gcp_res["status"], "unverifiable_offline")
        self.assertEqual(gcp_res["metadata"]["account"], "demo-security-proj-123")
        self.assertEqual(gcp_res["metadata"]["user"], "ci-bot@demo-security-proj-123.iam.gserviceaccount.com")

        custom_res = secret_verifier.verify_with_custom_rule(
            "tok_secret_value_123456",
            {"name": "acme", "url": "https://api.acme.example/me", "method": "GET"},
            http_client=spy_client,
        )
        self.assertEqual(custom_res["status"], "unverifiable_offline")
        self.assertEqual(calls, [])

    def test_deduplication_by_sha256_and_batch_dedup(self) -> None:
        calls: list[str] = []

        def fake_http(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
            calls.append(url)
            return secret_verifier.HttpResponse(200, {"X-OAuth-Scopes": "repo, read:org"}, json.dumps({"id": 42, "login": "octocat"}).encode())

        tok = "ghp_" + "DedupTokenValue1234567890abcdef12"
        verifier = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=fake_http)
        expected_hash = hashlib.sha256(f"github:{tok}".encode("utf-8")).hexdigest()

        r1 = verifier.verify("github", tok)
        r2 = verifier.verify("github", tok)
        self.assertEqual(len(calls), 1)
        self.assertEqual(r1["dedup_hash"], expected_hash)
        self.assertFalse(r1["deduplicated"])
        self.assertTrue(r2["deduplicated"])
        self.assertEqual(r2["status"], "verified_active")

        batch_calls: list[str] = []

        def fake_batch(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
            batch_calls.append(url)
            return (200, {}, json.dumps({"username": "npmuser"}).encode())

        bv = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=fake_batch)
        npm_tok = "npm_" + "BatchDupToken1234567890abcdef1234"
        results = bv.verify_batch([
            {"provider": "npm", "secret": npm_tok},
            {"provider": "npm", "secret": npm_tok},
            {"provider": "npm", "secret": npm_tok},
        ])
        self.assertEqual(len(batch_calls), 1)
        self.assertEqual(len(results), 3)
        self.assertFalse(results[0]["deduplicated"])
        self.assertTrue(results[1]["deduplicated"])
        self.assertTrue(results[2]["deduplicated"])

    def test_429_circuit_breaker_per_provider_isolation(self) -> None:
        calls: list[str] = []

        def fake_http(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
            calls.append(url)
            if "github.com" in url:
                return (429, {"Retry-After": "120"}, b'{"message":"API rate limit exceeded"}')
            return (200, {}, json.dumps({"id": "acct_123"}).encode())

        verifier = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=fake_http)
        res1 = verifier.verify("github", "ghp_" + "FirstRateLimitedToken1234567890aa")
        self.assertEqual(res1["status"], "unverified_error")
        self.assertEqual(res1["error"], "rate_limited_429")

        # Second distinct GitHub token MUST be short-circuited without any HTTP call
        res2 = verifier.verify("github", "ghp_" + "SecondTokenBlockedByBreaker1234bb")
        self.assertEqual(res2["status"], "unverified_error")
        self.assertEqual(res2["error"], "circuit_breaker_open")
        self.assertEqual(len(calls), 1)

        # Stripe circuit breaker is independent and still succeeds
        stripe_res = verifier.verify("stripe", "sk_" + "live_StripeIndependentKey12345678cc")
        self.assertEqual(stripe_res["status"], "verified_active")
        self.assertEqual(len(calls), 2)

    def test_token_bucket_throttling_and_sleeper(self) -> None:
        now = [100.0]
        sleeps: list[float] = []
        bucket = secret_verifier._ProviderBucket(rate=2.0, max_concurrency=2, clock=lambda: now[0], sleeper=sleeps.append)
        # Capacity is 2.0: first 2 calls consume tokens without sleep; 3rd sleeps 0.5s
        for _ in range(3):
            self.assertTrue(bucket.acquire())
            bucket.release()
        self.assertEqual(len(sleeps), 1)
        self.assertAlmostEqual(sleeps[0], 0.5, places=3)

    def test_allowlisted_metadata_strips_raw_headers_and_body_fields(self) -> None:
        def fake_http(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
            body_json = {
                "id": 99,
                "login": "alice",
                "email": "private-email@example.com",
                "ssn": "123-45-6789",
                "raw_debug_blob": "SENSITIVE_INTERNAL_DATA",
            }
            resp_headers = {
                "X-OAuth-Scopes": "repo",
                "Set-Cookie": "session=SUPER_SECRET_COOKIE",
                "X-Internal-Secret": "DO_NOT_STORE_ME",
            }
            return (200, resp_headers, json.dumps(body_json).encode())

        verifier = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=fake_http)
        res = verifier.verify("github", "ghp_" + "AllowlistTestSecret1234567890abcd")
        self.assertEqual(set(res["metadata"].keys()), set(secret_verifier.ALLOWLISTED_METADATA_FIELDS))
        dumped = json.dumps(res)
        for forbidden in ("SUPER_SECRET_COOKIE", "DO_NOT_STORE_ME", "SENSITIVE_INTERNAL_DATA", "123-45-6789", "private-email@example.com"):
            self.assertNotIn(forbidden, dumped)


class TestProviderVerifiersMocked(unittest.TestCase):
    """Mocked end-to-end verification tests for all supported live providers and custom rules."""

    def test_github_stripe_openai_anthropic_slack_npm_verifiers(self) -> None:
        v = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=_mock_provider_router)

        gh = v.verify("github", "ghp_" + "MockGitHubSecret1234567890abcdef12")
        self.assertEqual(gh["status"], "verified_active")
        self.assertEqual(gh["metadata"]["user"], "devbot")
        self.assertEqual(gh["metadata"]["scopes"], ["repo", "workflow"])
        self.assertIn("token_class:classic_pat", gh["metadata"]["caveats"])

        st_full = v.verify("stripe", "sk_" + "live_MockStripeSecret1234567890ab")
        self.assertEqual(st_full["status"], "verified_active")
        self.assertEqual(st_full["metadata"]["account"], "acct_1LiveAcc")
        self.assertTrue(st_full["metadata"]["livemode"])

        st_403 = v.verify("stripe", "rk_" + "live_MockRestrictedKey1234567890c")
        self.assertEqual(st_403["status"], "verified_active")
        self.assertIn("restricted_key", st_403["metadata"]["caveats"])
        self.assertTrue(st_403["metadata"]["livemode"])

        oa = v.verify("openai", "sk-proj-" + "MockOpenAISecret1234567890ab")
        self.assertEqual(oa["status"], "verified_active")
        self.assertEqual(oa["metadata"]["account"], "org-openai-1")
        self.assertIn("models:2", oa["metadata"]["scopes"])

        an = v.verify("anthropic", "sk-ant-" + "MockAnthropicSecret1234567890")
        self.assertEqual(an["status"], "verified_active")
        self.assertEqual(an["metadata"]["account"], "org-anth-9")
        self.assertIn("models:3", an["metadata"]["scopes"])

        sl = v.verify("slack", "xoxb-" + "1111111111-2222222222-MockSlack")
        self.assertEqual(sl["status"], "verified_active")
        self.assertEqual(sl["metadata"]["account"], "T12345")
        self.assertEqual(sl["metadata"]["user"], "U99999")

        nm = v.verify("npm", "npm_" + "MockNpmPublishToken1234567890abc")
        self.assertEqual(nm["status"], "verified_active")
        self.assertEqual(nm["metadata"]["user"], "pkg_maintainer")

        # Inactive / revoked responses (401 & Slack ok:false)
        def inactive_http(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
            if "slack.com" in url:
                return (200, {}, b'{"ok": false, "error": "token_revoked"}')
            return (401, {}, b'{"error": "unauthorized"}')

        vi = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=inactive_http)
        for prov, tok in (
            ("github", "ghp_" + "RevokedGitHubToken1234567890abcdef"),
            ("stripe", "sk_test_" + "RevokedStripeKey1234567890ab"),
            ("openai", "sk-proj-" + "RevokedOpenAIKey1234567890ab"),
            ("anthropic", "sk-ant-" + "RevokedAnthropic1234567890abc"),
            ("slack", "xoxb-" + "9999999999-revoked-slack-token"),
            ("npm", "npm_" + "RevokedNpmToken1234567890abcdef1"),
        ):
            r = vi.verify(prov, tok)
            self.assertEqual(r["status"], "verified_inactive", f"{prov} should be verified_inactive")

    def test_aws_sigv4_sts_and_gcp_live_and_custom_rule_and_kingfisher_bridge(self) -> None:
        captured_aws: dict[str, str] = {}
        aws_and_gcp_http = _make_aws_gcp_custom_http(captured_aws)
        v = secret_verifier.SecretVerifier(allow_network=True, rate_per_sec=100.0, http_client=aws_and_gcp_http)

        # Missing secret key pair -> offline without network call
        aws_id = "AKIA" + "IOSFODNN7EXAMPLE"
        self.assertEqual(v.verify("aws", aws_id)["status"], "unverifiable_offline")

        # Complete AWS pair -> SigV4 signed POST sts:GetCallerIdentity
        aws_ok = v.verify("aws", aws_id, secondary_secret="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
        self.assertEqual(aws_ok["status"], "verified_active")
        self.assertEqual(aws_ok["metadata"]["account"], "123456789012")
        self.assertEqual(aws_ok["metadata"]["user"], "arn:aws:iam::123456789012:user/ci-deployer")
        self.assertIn("user_id:AIDAEXAMPLE123456", aws_ok["metadata"]["caveats"])
        self.assertTrue(captured_aws["Authorization"].startswith(f"AWS4-HMAC-SHA256 Credential={aws_id}/"))

        # GCP active cert + malformed inactive
        self.assertEqual(v.verify("gcp", _sample_gcp_sa_json(valid=True))["status"], "verified_active")
        self.assertEqual(v.verify("gcp", _sample_gcp_sa_json(valid=False))["status"], "verified_inactive")

        # Declarative custom rule
        custom_rule = {
            "name": "acme-cloud",
            "url": "https://api.custom.example/v1/whoami",
            "method": "GET",
            "headers_template": {"Authorization": "Bearer {{secret}}"},
            "active_statuses": [200],
            "inactive_statuses": [401, 403],
            "allowlisted_fields": {"account": "org_id", "user": "login_name", "secret_leak": "secret_leak"},
        }
        c_res = secret_verifier.verify_with_custom_rule("acme_live_secret_value_9999", custom_rule, allow_network=True, http_client=aws_and_gcp_http)
        self.assertEqual(c_res["status"], "verified_active")
        self.assertEqual(c_res["metadata"]["account"], "acme-42")
        self.assertEqual(c_res["metadata"]["user"], "svc")
        self.assertNotIn("secret_leak", c_res["metadata"])

        # Non-HTTPS custom rule rejected cleanly
        bad_rule = secret_verifier.verify_with_custom_rule("acme_live_secret_value_9999", {"url": "http://insecure.local/me"}, allow_network=True, http_client=aws_and_gcp_http)
        self.assertEqual(bad_rule["status"], "unverified_error")

        # Kingfisher bridge unavailable & mocked (legacy Python module fallback when CLI absent)
        import bridge_registry as _br

        _no_cli = _br.BridgeResult(tool="kingfisher", domain="secrets", available=False, used=False, mode="fallback")
        with mock.patch("secret_bridges.run_kingfisher_cli", return_value=_no_cli):
            with mock.patch.dict(sys.modules, {"kingfisher_secret_scanner": None}):
                self.assertEqual(secret_verifier.run_kingfisher_bridge("sample text"), {"available": False, "findings": []})

            fake_kf = types.ModuleType("kingfisher_secret_scanner")
            fake_kf.scan_text = lambda _t: [{"rule": "stripe", "secret": "sk_" + "live_KingfisherRawSecret9a2f"}]  # type: ignore[attr-defined]
            with mock.patch.dict(sys.modules, {"kingfisher_secret_scanner": fake_kf}):
                kf_ok = secret_verifier.run_kingfisher_bridge("sample text")
                self.assertTrue(kf_ok["available"])
                self.assertEqual(kf_ok["findings"][0]["secret"], "sk_live_****9a2f")


class TestPyPIMacaroonOfflineInspector(unittest.TestCase):
    """100% offline PyPI Macaroon v2 binary decoding tests (zero network traffic ever)."""

    def test_project_scoped_v2_macaroon_offline(self) -> None:
        token = _build_synthetic_pypi_macaroon(
            location="pypi.org",
            identifier="macaroon-id-proj-scoped-0001",
            caveats=[json.dumps({"permissions": {"projects": ["repo-guard", "my-lib"]}, "version": 1})],
        )

        def fail_if_network(*_args):
            raise AssertionError("PyPI macaroon inspector MUST NEVER touch the network")

        verifier = secret_verifier.SecretVerifier(allow_network=True, http_client=fail_if_network)
        res = verifier.verify("pypi", token)
        self.assertEqual(res["status"], "verified_offline_macaroon")
        self.assertEqual(res["metadata"]["account"], "pypi.org")
        self.assertEqual(res["metadata"]["user"], "macaroon-id-proj-scoped-0001")
        self.assertTrue(res["metadata"]["livemode"])
        self.assertEqual(res["metadata"]["scopes"], ["project:repo-guard", "project:my-lib"])
        self.assertNotIn(token, json.dumps(res))

    def test_account_wide_testpypi_and_expired_and_malformed_macaroons(self) -> None:
        user_tok = _build_synthetic_pypi_macaroon(
            location="test.pypi.org",
            identifier="macaroon-id-user-wide-0002",
            caveats=[json.dumps({"permissions": "user", "version": 1})],
        )
        res_user = secret_verifier.inspect_pypi_macaroon(user_tok)
        self.assertEqual(res_user["status"], "verified_offline_macaroon")
        self.assertFalse(res_user["metadata"]["livemode"])
        self.assertIn("user:all-projects", res_user["metadata"]["scopes"])

        past_ts = int((datetime.now(timezone.utc) - timedelta(days=2)).timestamp())
        expired_tok = _build_synthetic_pypi_macaroon(
            location="pypi.org",
            identifier="macaroon-id-expired-0003",
            caveats=[json.dumps([1, {"projects": ["old-pkg"]}]), json.dumps([0, past_ts - 3600, past_ts])],
        )
        res_exp = secret_verifier.inspect_pypi_macaroon(expired_tok)
        self.assertEqual(res_exp["status"], "verified_inactive")
        self.assertIn("expired", res_exp["metadata"]["caveats"])
        self.assertIsNotNone(res_exp["metadata"]["expires_at"])

        bad_short = secret_verifier.inspect_pypi_macaroon("pypi-AgEIcHlwaS5vcmc")
        self.assertEqual(bad_short["status"], "verified_inactive")
        bad_bin = secret_verifier.inspect_pypi_macaroon("pypi-" + "A" * 120)
        self.assertEqual(bad_bin["status"], "verified_inactive")


if __name__ == "__main__":
    unittest.main()
