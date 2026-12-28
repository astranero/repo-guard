#!/usr/bin/env python3
"""reachability_verdicts — Conservative 4-Verdict SCA Reachability & Fail-Closed VEX Gate.

Enforces the strict four-verdict reachability contract:
  - `reachable`: confirmed production call path, direct import, or native binary hit.
  - `conditionally_reachable`: potentially reachable depending on exposure, config, or guards.
  - `unreachable`: statically proven non-reachable with inspected symbols, zero dynamic
    blockers, zero uninspected candidate packages, and test roots excluded.
  - `unknown`: undecidable dynamic dispatch/reflection, uninspected packages, or missing
    vulnerable-symbol metadata inside a reachable package subgraph. NEVER auto-suppressed
    or emitted as VEX `not_affected`.
"""
from __future__ import annotations

from typing import Any

VERDICT_REACHABLE = "reachable"
VERDICT_CONDITIONALLY_REACHABLE = "conditionally_reachable"
VERDICT_UNREACHABLE = "unreachable"
VERDICT_UNKNOWN = "unknown"

ALL_VERDICTS: tuple[str, ...] = (
    VERDICT_REACHABLE,
    VERDICT_CONDITIONALLY_REACHABLE,
    VERDICT_UNREACHABLE,
    VERDICT_UNKNOWN,
)

_DYNAMIC_TIERS = frozenset({
    "TIER_3_DYNAMIC",
    "Tier 3-Dynamic: Ambiguous Reflection/Eval",
})
_BLOCKED_TIERS = frozenset({
    "TIER_2_DIRECT",
    "TIER_3_TRANSITIVE",
    "TIER_3_DYNAMIC",
    "TIER_4_NATIVE",
    "Tier 2: Direct Import",
    "Tier 3: Transitive Symbol-Verified",
    "Tier 3-Dynamic: Ambiguous Reflection/Eval",
    "Tier 4: Vendored Native Binary",
})
_AFFECTED_REACH_LABELS = frozenset({
    "Reachable Function", "Reachable Dependency", "Reachable by Inclusion",
})
_UNREACHABLE_REACH_LABELS = frozenset({"Unreachable Dependency", "Unreachable Function", "Test/Dev-Only"})
_CONDITIONAL_REACH_LABELS = frozenset({"Potentially Reachable"})


def _verdict_result(verdict: str, reason: str) -> dict[str, Any]:
    return {
        "verdict": verdict,
        "auto_vex_not_affected": verdict == VERDICT_UNREACHABLE,
        "reason": reason,
    }


def _unknown_blocker_reason(entry: dict[str, Any]) -> str | None:
    """Return an `unknown` blocker reason if static reachability is undecidable, else None."""
    tier = str(entry.get("tier") or "")
    checks = (
        (entry.get("source_files_seen") == 0, "no_supported_source_files_scanned"),
        (entry.get("ecosystem_supported") is False, "unsupported_ecosystem"),
        (entry.get("dag_incomplete") is True, "incomplete_or_flat_dependency_graph"),
        (bool(entry.get("target_uninspected")), "target_package_source_uninspected"),
        (bool(entry.get("dynamic_blockers")) or int(entry.get("dynamic_blocker_count") or 0) > 0, "dynamic_dispatch_blocker"),
        (tier in _DYNAMIC_TIERS or bool(entry.get("uninspected_packages")), "dynamic_or_uninspected_package"),
        (entry.get("has_symbols") is False and bool(entry.get("candidate_packages")), "missing_vulnerable_symbols_in_prod_subgraph"),
        (tier in _BLOCKED_TIERS, f"blocked_tier_{tier.lower()}"),
        (not entry.get("test_roots_excluded", False), "test_roots_not_excluded"),
    )
    return next((reason for cond, reason in checks if cond), None)


def classify_verdict(entry: dict[str, Any]) -> dict[str, Any]:
    """Classify one transitive-reachability result into the conservative 4-verdict model."""
    if not isinstance(entry, dict):
        return _verdict_result(VERDICT_UNKNOWN, "invalid_entry")
    if entry.get("native_hits"):
        return _verdict_result(VERDICT_REACHABLE, "native_binary_hit")
    if entry.get("paths") or entry.get("reachable") is True:
        return _verdict_result(VERDICT_REACHABLE, "confirmed_call_path")
    if entry.get("conditional") is True:
        return _verdict_result(VERDICT_CONDITIONALLY_REACHABLE, "conditional_guard_or_exposure")
    blocker = _unknown_blocker_reason(entry)
    if blocker is not None:
        return _verdict_result(VERDICT_UNKNOWN, blocker)
    return _verdict_result(VERDICT_UNREACHABLE, "statically_proven_unreachable")


def _verdict_from_tier1_label(vuln: dict[str, Any]) -> str:
    reach = str(vuln.get("reachability") or "").strip()
    if reach in _AFFECTED_REACH_LABELS:
        return VERDICT_REACHABLE
    if reach in _CONDITIONAL_REACH_LABELS:
        return VERDICT_CONDITIONALLY_REACHABLE
    if reach in _UNREACHABLE_REACH_LABELS:
        return VERDICT_UNKNOWN if vuln.get("auto_vex_not_affected") is False else VERDICT_UNREACHABLE
    return VERDICT_UNKNOWN


def verdict_from_vuln(vuln: dict[str, Any]) -> str:
    """Resolve the conservative 4-verdict classification for a normalized vulnerability dict."""
    if not isinstance(vuln, dict):
        return VERDICT_UNKNOWN
    if vuln.get("native_hits") or vuln.get("transitive_reachable") is True:
        return VERDICT_REACHABLE
    if int(vuln.get("dynamic_blocker_count") or 0) > 0:
        return VERDICT_UNKNOWN
    explicit = str(vuln.get("verdict") or vuln.get("reachability_verdict") or "").strip().lower()
    return explicit if explicit in ALL_VERDICTS else _verdict_from_tier1_label(vuln)


def allows_auto_vex_not_affected(vuln: dict[str, Any]) -> bool:
    """Return True ONLY when a vulnerability safely qualifies for automatic VEX `not_affected`."""
    if not isinstance(vuln, dict) or vuln.get("kev") or vuln.get("auto_vex_not_affected") is False:
        return False
    epss = vuln.get("epss")
    if epss is not None and float(epss) >= 0.01:
        return False
    if vuln.get("native_hits") or int(vuln.get("dynamic_blocker_count") or 0) > 0:
        return False
    return verdict_from_vuln(vuln) == VERDICT_UNREACHABLE


__all__ = [
    "ALL_VERDICTS",
    "VERDICT_CONDITIONALLY_REACHABLE",
    "VERDICT_REACHABLE",
    "VERDICT_UNKNOWN",
    "VERDICT_UNREACHABLE",
    "allows_auto_vex_not_affected",
    "classify_verdict",
    "verdict_from_vuln",
]
