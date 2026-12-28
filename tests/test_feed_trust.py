#!/usr/bin/env python3
"""Tests for Slice 1E: TUF-aligned anti-rollback, anti-freeze & Sigstore-signed rule-pack trust."""
from __future__ import annotations

import base64
import datetime
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import security_feeds  # noqa: E402
import security_updater  # noqa: E402


def _make_pack(version: int, expires_days: int = 30, *, signed: bool = False, tamper_digest: bool = False) -> dict:
    import feed_trust

    now = datetime.datetime.now(datetime.timezone.utc)
    expires = (now + datetime.timedelta(days=expires_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rules_payload = {
        "provider_secrets": [
            {"label": "Signed Token", "pattern": r"\bsgtok_[A-Za-z0-9]{16}\b", "cwe": "CWE-798"},
        ],
        "universal_patterns": [],
    }
    pack = {
        "schema_version": 1,
        "version": version,
        "issued_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": expires,
        **rules_payload,
    }
    digest = ("0" * 64) if tamper_digest else feed_trust.canonical_rules_digest(pack)
    pack["payload_sha256"] = digest
    if signed:
        stmt = {
            "_type": "https://in-toto.io/Statement/v1",
            "subject": [{"name": "rule-pack.json", "digest": {"sha256": digest}}],
            "predicateType": "https://slsa.dev/provenance/v1",
            "predicate": {"buildDefinition": {"externalParameters": {"repo": "https://github.com/astranero/repo-guard"}}},
        }
        pack["sigstore_bundle"] = {
            "mediaType": "application/vnd.dev.sigstore.bundle+json;version=0.3",
            "verificationMaterial": {"tlogEntries": [{"logIndex": "42"}]},
            "dsseEnvelope": {
                "payloadType": "application/vnd.in-toto+json",
                "payload": base64.b64encode(json.dumps(stmt).encode("utf-8")).decode("ascii"),
                "signatures": [{"sig": "AAAA"}],
            },
        }
    return pack


class TestFeedTrustAndSignedRulePacks(unittest.TestCase):
    """Verify TUF anti-rollback, anti-freeze, digest check, and fail-closed signature verification."""

    def test_rejects_unsigned_pack_by_default_and_accepts_with_explicit_allow_unsigned(self) -> None:
        import feed_trust

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                pack = _make_pack(version=2, expires_days=30, signed=False)
                denied = feed_trust.verify_rule_pack_envelope(pack, allow_unsigned=False)
                self.assertFalse(denied["ok"])
                self.assertTrue(any("unsigned" in e.lower() or "sigstore" in e.lower() for e in denied["errors"]))

                allowed = feed_trust.verify_rule_pack_envelope(pack, allow_unsigned=True)
                self.assertTrue(allowed["ok"])
                self.assertEqual(allowed["version"], 2)

    def test_blocks_rollback_expired_freeze_and_digest_tampering(self) -> None:
        import feed_trust

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                # Commit version 5 first.
                ok_v5 = feed_trust.verify_rule_pack_envelope(_make_pack(version=5), allow_unsigned=True, commit_watermark=True)
                self.assertTrue(ok_v5["ok"])

                # Rollback to version 4 MUST fail.
                rb = feed_trust.verify_rule_pack_envelope(_make_pack(version=4), allow_unsigned=True)
                self.assertFalse(rb["ok"])
                self.assertTrue(any("rollback" in e.lower() for e in rb["errors"]))

                # Freeze/expired metadata MUST fail.
                exp = feed_trust.verify_rule_pack_envelope(_make_pack(version=6, expires_days=-2), allow_unsigned=True)
                self.assertFalse(exp["ok"])
                self.assertTrue(any("expired" in e.lower() for e in exp["errors"]))

                # Payload SHA-256 tamper MUST fail.
                tampered = feed_trust.verify_rule_pack_envelope(_make_pack(version=6, tamper_digest=True), allow_unsigned=True)
                self.assertFalse(tampered["ok"])
                self.assertTrue(any("digest" in e.lower() or "sha256" in e.lower() for e in tampered["errors"]))

    def test_accepts_cryptographically_verified_signed_pack_without_allow_unsigned(self) -> None:
        import compliance_v4
        import feed_trust

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                pack = _make_pack(version=3, signed=True)
                fake_ok = {"verified": True, "passed": True, "crypto_verified": True, "failures": []}
                with mock.patch.object(compliance_v4, "verify_provenance_dict", return_value=fake_ok) as ver_mock:
                    res = feed_trust.verify_rule_pack_envelope(
                        pack,
                        allow_unsigned=False,
                        commit_watermark=True,
                        cert_identity="https://github.com/astranero/repo-guard/.github/workflows/release.yml@refs/heads/main",
                        cert_oidc_issuer="https://token.actions.githubusercontent.com",
                    )
                self.assertTrue(res["ok"])
                self.assertTrue(res["signed"])
                self.assertTrue(ver_mock.call_args[1]["require_crypto"])

                # Missing pinned identity/issuer MUST fail closed even with sigstore_bundle present!
                no_pin = feed_trust.verify_rule_pack_envelope(pack, allow_unsigned=False)
                self.assertFalse(no_pin["ok"])
                self.assertTrue(any("cert_identity" in e for e in no_pin["errors"]))

    def test_refresh_rule_pack_and_updater_cli_wire_allow_unsigned_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                pack = _make_pack(version=2, signed=False)
                with mock.patch.object(security_feeds, "https_get_json", return_value=pack):
                    res_strict = security_feeds.refresh_rule_pack(url="https://example.com/rules.json", allow_unsigned=False)
                    self.assertEqual(res_strict["status"], "error")
                    res_dev = security_feeds.refresh_rule_pack(url="https://example.com/rules.json", allow_unsigned=True)
                    self.assertEqual(res_dev["status"], "ok")

        parser = security_updater._build_parser()
        parsed = parser.parse_args(["--rule-pack-url", "https://example.com/rules.json", "--allow-unsigned"])
        self.assertTrue(parsed.allow_unsigned)


if __name__ == "__main__":
    unittest.main()
