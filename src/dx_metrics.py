#!/usr/bin/env python3
"""
dx_metrics — DX Core 4 Oppositional Metric Pairs & Goodhart Trap Detector.

Pairs every velocity/throughput indicator against its stability, rework, or quality
counterweight so AI-driven PR volume spikes never mask rising rework, review drag,
or escaped defects.
"""
from __future__ import annotations

from typing import Any


def _pair(name: str, speed: dict[str, Any], counterweight: dict[str, Any], balanced: bool) -> dict[str, Any]:
    return {
        "pair": name,
        "velocity_signal": speed,
        "oppositional_counterweight": counterweight,
        "status": "balanced" if balanced else "imbalanced",
    }


def _count_blocking_security(findings: list[dict[str, Any]]) -> int:
    sec_cats = {"security", "ai_guard", "ai_appsec", "iac", "malware", "supply_chain", "dependency"}
    return sum(
        1 for f in findings
        if str(f.get("severity", "")).lower() in ("critical", "high")
        and str(f.get("category", "")).lower() in sec_cats
    )


def _extract_metrics(
    dora: dict[str, Any], test_integrity: dict[str, Any],
    capabilities: dict[str, Any], friction: dict[str, Any], findings: list[dict[str, Any]],
) -> dict[str, Any]:
    ai_block = dora.get("ai_vs_human") if isinstance(dora.get("ai_vs_human"), dict) else {}
    inferred_commits = int(ai_block.get("ai_commits", 0)) + int(ai_block.get("human_commits", 0))
    commits = int(dora.get("commits_analyzed", 0)) or inferred_commits
    oversized = int(dora.get("oversized_commits_gt400", 0))
    raw_ai_share = ai_block.get("ai_share_pct", dora.get("ai_commit_share_pct", 0.0))
    oversized_pct = (
        float(dora["oversized_gt400_pct"])
        if dora.get("oversized_gt400_pct") is not None
        else (round((oversized / max(1, commits)) * 100.0, 1) if commits else 0.0)
    )
    return {
        "commits": commits,
        "rework": float(dora.get("rework_rate_pct", 0.0)),
        "reverts": int(dora.get("revert_commits", 0)),
        "med_loc": float(dora.get("median_batch_loc", 0.0)),
        "p90_loc": float(dora.get("p90_batch_loc", 0.0)),
        "oversized_pct": oversized_pct,
        "ai_share": float(raw_ai_share or 0.0),
        "test_score": float(test_integrity.get("score", 100.0)),
        "sec_blockers": _count_blocking_security(findings),
        "cap_score": float(capabilities.get("score", 100.0)),
        "fric_level": str(friction.get("level", "low")),
        "noisy_rules": int(friction.get("noisy_rule_count", 0)),
    }


def _is_goodhart_trap(m: dict[str, Any], flags: dict[str, bool], alerts: list[str]) -> bool:
    if not alerts:
        return False
    velocity_imbalanced = not (flags["speed"] and flags["quality"] and flags["batch"])
    high_ai_friction = m["commits"] >= 10 and m["ai_share"] >= 30.0 and not flags["devex"]
    return velocity_imbalanced or high_ai_friction


def _build_pairs_and_alerts(m: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str], bool]:
    flags = {
        "speed": m["rework"] < 20.0 and m["reverts"] < 2,
        "batch": m["med_loc"] <= 250.0 and m["oversized_pct"] < 25.0,
        "quality": m["test_score"] >= 80.0 and m["sec_blockers"] == 0,
        "devex": m["cap_score"] >= 80.0 and m["fric_level"] == "low",
    }
    pairs = [
        _pair("speed_vs_stability", {"commits_analyzed": m["commits"]}, {"rework_rate_pct": m["rework"], "revert_commits": m["reverts"]}, flags["speed"]),
        _pair("batch_efficiency_vs_review_drag", {"median_batch_loc": m["med_loc"], "p90_batch_loc": m["p90_loc"]}, {"oversized_gt400_pct": m["oversized_pct"]}, flags["batch"]),
        _pair("ai_velocity_vs_quality_gate", {"ai_commit_share_pct": m["ai_share"]}, {"test_integrity_score": m["test_score"], "blocking_security_count": m["sec_blockers"]}, flags["quality"]),
        _pair("devex_vs_guardrail_friction", {"capabilities_score": m["cap_score"]}, {"friction_level": m["fric_level"], "noisy_rule_count": m["noisy_rules"]}, flags["devex"]),
    ]
    alert_specs = (
        (not flags["speed"], f"Velocity outrunning stability: {m['rework']:.1f}% rework rate ({m['reverts']} revert(s))."),
        (not flags["batch"], f"Batch bloat driving review drag: median {m['med_loc']:.0f} LOC ({m['oversized_pct']:.1f}% > 400 LOC)."),
        (not flags["quality"], f"Quality gate lagging AI output: test integrity {m['test_score']:.0f}/100, {m['sec_blockers']} security blocker(s)."),
        (not flags["devex"], f"Guardrail friction elevated ({m['fric_level']}; {m['noisy_rules']} noisy rule(s); capabilities {m['cap_score']:.0f}%)."),
    )
    alerts = [msg for cond, msg in alert_specs if cond]
    return pairs, alerts, _is_goodhart_trap(m, flags, alerts)


def evaluate_oppositional_dx(
    *,
    dora: dict[str, Any],
    test_integrity: dict[str, Any],
    capabilities: dict[str, Any],
    friction: dict[str, Any],
    findings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate the 4 oppositional DX Core 4 metric pairs and flag Goodhart velocity traps."""
    metrics = _extract_metrics(dora, test_integrity, capabilities, friction, findings)
    pairs, alerts, goodhart = _build_pairs_and_alerts(metrics)
    return {
        "schema": "dx-core4-oppositional-v1",
        "balanced_pairs": sum(1 for p in pairs if p["status"] == "balanced"),
        "total_pairs": len(pairs),
        "goodhart_warning": goodhart,
        "alerts": alerts,
        "oppositional_pairs": pairs,
    }


evaluate_dx_core4 = evaluate_oppositional_dx
