#!/usr/bin/env python3
"""feed_trust — TUF-Aligned Anti-Rollback, Anti-Freeze & Sigstore Rule-Pack Verification.

Protects `repo-guard update` against mirror compromise, downgrade/rollback attacks,
freeze attacks, and tampered custom rule packs:
  - Monotonic `version` watermarks persisted in `<cache_root>/feed-trust-state.json`.
  - Anti-freeze `expires_at` UTC expiration validation.
  - Canonical SHA-256 payload digest verification.
  - Fail-closed Sigstore/DSSE cryptographic signature verification via `compliance_v4`
    for third-party rule packs, with explicit `allow_unsigned=True` (`--allow-unsigned`)
    opt-in for local development.
"""
from __future__ import annotations

import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

import compliance_v4
import security_feeds

TRUST_STATE_FILENAME = "feed-trust-state.json"


def trust_state_path() -> Path:
    """Return `<cache_root>/feed-trust-state.json`."""
    return security_feeds.cache_root() / TRUST_STATE_FILENAME


def load_trust_state() -> dict[str, Any]:
    """Load persisted feed trust watermarks, returning an empty schema if absent."""
    raw = security_feeds.read_json_file(trust_state_path())
    if not isinstance(raw, dict) or not isinstance(raw.get("feeds"), dict):
        return {"schema_version": 1, "feeds": {}}
    return {"schema_version": 1, "feeds": dict(raw["feeds"])}


def save_trust_state(state: dict[str, Any]) -> None:
    """Atomically persist `feed-trust-state.json`."""
    payload = {
        "schema_version": 1,
        "updated_at": security_feeds.utc_now_iso(),
        "feeds": state.get("feeds") or {},
    }
    security_feeds.atomic_write_json(trust_state_path(), payload)


def canonical_rules_digest(pack: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest over rule-pack pattern arrays."""
    body = {
        "provider_secrets": pack.get("provider_secrets") or [],
        "universal_patterns": pack.get("universal_patterns") or [],
    }
    canon = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canon).hexdigest()


def _parse_utc(raw: Any) -> datetime.datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=datetime.timezone.utc)


def _check_version_and_expiry(
    pack: dict[str, Any],
    pinned_version: int,
    now_dt: datetime.datetime,
) -> tuple[int, list[str]]:
    errors: list[str] = []
    raw_ver = pack.get("version")
    version = 1 if raw_ver is None else (int(raw_ver) if isinstance(raw_ver, int) and not isinstance(raw_ver, bool) else -1)
    if version < 1:
        errors.append("Invalid rule pack version: must be a positive integer")
    elif version < pinned_version:
        errors.append(f"Rollback detected: rule pack version {version} < pinned version {pinned_version}")

    if "expires_at" in pack:
        exp_dt = _parse_utc(pack.get("expires_at"))
        if exp_dt is None:
            errors.append("Invalid expires_at timestamp in rule pack")
        elif exp_dt < now_dt:
            errors.append(f"Expired (freeze) rule pack: expires_at {pack.get('expires_at')} is in the past")
    return version, errors


def _check_digest_and_signature(
    pack: dict[str, Any],
    *,
    allow_unsigned: bool,
    cert_identity: str,
    cert_oidc_issuer: str,
) -> tuple[str, bool, list[str]]:
    errors: list[str] = []
    computed = canonical_rules_digest(pack)
    declared = pack.get("payload_sha256")
    if declared is not None and str(declared).strip().lower() != computed:
        errors.append(f"Payload SHA-256 digest mismatch: expected {declared}, computed {computed}")

    bundle = pack.get("sigstore_bundle")
    if isinstance(bundle, dict):
        res = compliance_v4.verify_provenance_dict(
            bundle,
            artifact_sha256=computed,
            cert_identity=cert_identity,
            cert_oidc_issuer=cert_oidc_issuer,
            require_crypto=True,
        )
        if res.get("verified"):
            return computed, True, errors
        failures = "; ".join(res.get("failures") or ("signature verification failed",))
        errors.append(f"Sigstore signature verification failed: {failures}")
        return computed, False, errors

    if not allow_unsigned:
        errors.append(
            "Unsigned rule pack rejected (missing sigstore_bundle; pass --allow-unsigned for local dev)"
        )
    return computed, False, errors


def verify_rule_pack_envelope(
    pack: Any,
    *,
    feed_key: str = "rule_pack",
    allow_unsigned: bool = False,
    commit_watermark: bool = False,
    **options: Any,
) -> dict[str, Any]:
    """Verify TUF anti-rollback, anti-freeze, SHA-256 digest, and Sigstore signature on a rule pack."""
    if not isinstance(pack, dict):
        return {"ok": False, "signed": False, "version": 0, "sha256": "", "errors": ["Rule pack payload must be a JSON object"]}

    state = load_trust_state()
    prev = state["feeds"].get(feed_key) if isinstance(state["feeds"].get(feed_key), dict) else {}
    pinned_version = int(prev.get("version") or 0)
    now_dt = options.get("now") or datetime.datetime.now(datetime.timezone.utc)
    cert_identity = str(options.get("cert_identity") or "")
    cert_oidc_issuer = str(options.get("cert_oidc_issuer") or "")

    version, ver_errors = _check_version_and_expiry(pack, pinned_version, now_dt)
    digest, signed, sig_errors = _check_digest_and_signature(
        pack, allow_unsigned=allow_unsigned, cert_identity=cert_identity, cert_oidc_issuer=cert_oidc_issuer,
    )
    errors = [*ver_errors, *sig_errors]
    ok = not errors

    if ok and commit_watermark:
        state["feeds"][feed_key] = {
            "version": max(version, pinned_version),
            "sha256": digest,
            "signed": signed,
            "verified_at": security_feeds.utc_now_iso(),
        }
        save_trust_state(state)

    return {"ok": ok, "signed": signed, "version": version, "sha256": digest, "errors": errors}


def record_feed_watermark(feed_key: str, *, sha256: str, count: int) -> None:
    """Record SHA-256 and item count watermark for a public upstream feed."""
    state = load_trust_state()
    prev = state["feeds"].get(feed_key) if isinstance(state["feeds"].get(feed_key), dict) else {}
    state["feeds"][feed_key] = {
        "version": int(prev.get("version") or 0) + 1,
        "sha256": sha256,
        "count": int(count),
        "signed": False,
        "verified_at": security_feeds.utc_now_iso(),
    }
    save_trust_state(state)


__all__ = [
    "TRUST_STATE_FILENAME",
    "canonical_rules_digest",
    "load_trust_state",
    "record_feed_watermark",
    "save_trust_state",
    "trust_state_path",
    "verify_rule_pack_envelope",
]
