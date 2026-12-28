#!/usr/bin/env python3
"""feed_trust — TUF-Aligned Anti-Rollback, Anti-Freeze & Sigstore Rule-Pack Verification.

Protects `repo-guard update` against mirror compromise, downgrade/rollback attacks,
freeze attacks, and tampered custom rule packs:
  - Monotonic `version` watermarks persisted in `<cache_root>/feed-trust-state.json`
    (failing closed on truncated/corrupt trust state rather than resetting to 0).
  - Mandatory anti-freeze `expires_at` UTC expiration validation.
  - Canonical SHA-256 envelope digest binding `schema_version`, `version`, `issued_at`,
    `expires_at`, `provider_secrets`, and `universal_patterns`.
  - Fail-closed Sigstore/DSSE cryptographic verification pinned to explicit signer
    `cert_identity` and `cert_oidc_issuer`, with `--allow-unsigned` opt-in for local dev.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import compliance_v4
import security_feeds

TRUST_STATE_FILENAME = "feed-trust-state.json"


def trust_state_path() -> Path:
    """Return `<cache_root>/feed-trust-state.json`."""
    return security_feeds.cache_root() / TRUST_STATE_FILENAME


def _load_trust_state_strict() -> dict[str, Any]:
    path = trust_state_path()
    if not path.exists():
        return {"state": {"schema_version": 1, "feeds": {}}, "error": ""}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        return {"state": {"schema_version": 1, "feeds": {}}, "error": f"Corrupt feed trust state ({path.name}): {exc}"}
    if not isinstance(raw, dict) or not isinstance(raw.get("feeds"), dict):
        return {"state": {"schema_version": 1, "feeds": {}}, "error": f"Invalid feed trust state schema in {path.name}"}
    return {"state": {"schema_version": 1, "feeds": dict(raw["feeds"])}, "error": ""}


def load_trust_state() -> dict[str, Any]:
    """Load persisted feed trust watermarks, returning an empty schema if absent."""
    return dict(_load_trust_state_strict()["state"])


def save_trust_state(state: dict[str, Any]) -> None:
    """Atomically persist `feed-trust-state.json`."""
    payload = {
        "schema_version": 1,
        "updated_at": security_feeds.utc_now_iso(),
        "feeds": state.get("feeds") or {},
    }
    security_feeds.atomic_write_json(trust_state_path(), payload)


def canonical_rules_digest(pack: dict[str, Any]) -> str:
    """Compute canonical SHA-256 digest binding TUF metadata + rule-pack pattern arrays."""
    body = {
        "schema_version": pack.get("schema_version", 1),
        "version": pack.get("version"),
        "issued_at": pack.get("issued_at", ""),
        "expires_at": pack.get("expires_at", ""),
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
    version = int(raw_ver) if (isinstance(raw_ver, int) and not isinstance(raw_ver, bool)) else -1
    if version < 1:
        errors.append("Invalid rule pack version: must be an explicit positive integer")
    elif version < pinned_version:
        errors.append(f"Rollback detected: rule pack version {version} < pinned version {pinned_version}")

    exp_dt = _parse_utc(pack.get("expires_at"))
    if exp_dt is None:
        errors.append("Missing or invalid expires_at timestamp in rule pack")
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
        if not (cert_identity and cert_oidc_issuer):
            errors.append("Missing pinned cert_identity/cert_oidc_issuer for Sigstore verification")
            return computed, False, errors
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

    loaded = _load_trust_state_strict()
    if loaded["error"]:
        return {"ok": False, "signed": False, "version": 0, "sha256": "", "errors": [loaded["error"]]}
    state = loaded["state"]
    prev = state["feeds"].get(feed_key) if isinstance(state["feeds"].get(feed_key), dict) else {}
    pinned_version = int(prev.get("version") or 0)
    now_dt = options.get("now") or datetime.datetime.now(datetime.timezone.utc)
    cert_identity = str(options.get("cert_identity") or os.environ.get("REPO_GUARD_RULE_PACK_IDENTITY", "")).strip()
    cert_oidc_issuer = str(options.get("cert_oidc_issuer") or os.environ.get("REPO_GUARD_RULE_PACK_ISSUER", "")).strip()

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


def record_feed_watermark(
    feed_key: str, *, sha256: str, count: int, allow_truncation: bool = False,
) -> None:
    """Record SHA-256 and item count watermark for a public upstream feed (fail-closed)."""
    loaded = _load_trust_state_strict()
    if loaded["error"]:
        raise ValueError(loaded["error"])
    state = loaded["state"]
    prev = state["feeds"].get(feed_key) if isinstance(state["feeds"].get(feed_key), dict) else {}
    prev_count = int(prev.get("count") or 0)
    if not allow_truncation and prev_count >= 20 and int(count) < max(1, int(prev_count * 0.5)):
        raise ValueError(
            f"Feed truncation guard rejected {feed_key}: count dropped from {prev_count} to {int(count)}"
        )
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
