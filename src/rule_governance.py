#!/usr/bin/env python3
"""rule_governance — Closed-Loop Google Tricorder Effective-FP Ledger & Rule Auto-Demotion.

Tracks per-rule presentations vs. developer dismissals (`not_useful`) under a strict
10% effective false-positive ceiling with a minimum sample floor (`MIN_SAMPLES = 10`)
and a 2-cycle probation window before auto-demoting noisy advisory rules to `info`.

Security invariant: `critical`/`high` security, malware, secret, taint, MCP, and
`NEVER_GRANTABLE` rules are strictly immune from automatic demotion; when noisy, they
are surfaced as `tune_required` for rule-author refinement instead of being silenced.
"""
from __future__ import annotations

import datetime
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import baseline as _baseline
import state_paths
from workbench_git import atomic_write_text, load_json_dict

GOVERNANCE_FILENAME = "rule-governance.json"
MIN_SAMPLES = 10
FP_CEILING = 0.10
PROBATION_CYCLES_TO_DEMOTE = 2

PROTECTED_CATEGORIES = frozenset({
    "security", "ai_guard", "ai_appsec", "iac", "malware", "supply_chain", "secret", "dependency",
})
PROTECTED_RULE_PREFIXES: tuple[str, ...] = (
    "repo-guard/security/",
    "repo-guard/secret/",
    "repo-guard/malware/",
    "repo-guard/taint/",
    "repo-guard/datalog/",
    "repo-guard/mcp/",
    "repo-guard/agent-env/",
    "repo-guard/ai-appsec/",
    "repo-guard/ai-guard/",
    "repo-guard/iac/",
    "repo-guard/supply-chain/",
    "repo-guard/sca/",
    "semgrep/",
    "opengrep/",
    "never-grantable/",
)


def _rule_id_of(finding: dict[str, Any]) -> str:
    return str(finding.get("rule_id") or f"repo-guard/{finding.get('category', 'general')}")


def is_protected_rule(rule_id: str, finding: dict[str, Any] | None = None) -> bool:
    """Return True if a rule is immune from automatic Tricorder demotion."""
    low = rule_id.lower()
    if low.startswith(PROTECTED_RULE_PREFIXES) or "secret" in low or "never_grantable" in low:
        return True
    if finding is None:
        return False
    sev = str(finding.get("severity") or "").lower()
    cat = str(finding.get("category") or "").lower()
    return sev == "critical" or cat in PROTECTED_CATEGORIES


def load_governance(root: Path) -> dict[str, Any]:
    """Read `.repo-guard/rule-governance.json` (or legacy `.ai/` fallback), returning empty ledger if absent."""
    path = state_paths.resolve_read_path(root, GOVERNANCE_FILENAME)
    data = load_json_dict(path)
    if not isinstance(data, dict) or not isinstance(data.get("rules"), dict):
        return {"version": 1, "rules": {}}
    return {"version": int(data.get("version") or 1), "rules": dict(data["rules"])}


def save_governance(root: Path, ledger: dict[str, Any]) -> Path:
    """Atomically persist `.repo-guard/rule-governance.json`."""
    path = state_paths.state_path(root, GOVERNANCE_FILENAME)
    payload = {
        "version": 1,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rules": ledger.get("rules") or {},
    }
    atomic_write_text(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def _read_feedback_counts(root: Path) -> tuple[dict[str, int], int]:
    """Count dismissal events per rule in `.repo-guard/rule-feedback.jsonl`."""
    log_path = state_paths.resolve_read_path(root, "rule-feedback.jsonl")
    by_rule: dict[str, int] = {}
    total = 0
    if not log_path.is_file():
        return by_rule, total
    for raw in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = str(ev.get("rule_id") or ev.get("category") or "unknown")
        by_rule[rid] = by_rule.get(rid, 0) + 1
        total += 1
    return by_rule, total


def _active_counts_and_samples(
    findings: list[dict[str, Any]] | None,
) -> tuple[dict[str, int], dict[str, dict[str, Any]]]:
    counts: dict[str, int] = {}
    sample: dict[str, dict[str, Any]] = {}
    for item in findings or ():
        rid = _rule_id_of(item)
        counts[rid] = counts.get(rid, 0) + 1
        sample.setdefault(rid, item)
    return counts, sample


@dataclass(frozen=True)
class _EvalPolicy:
    protected: bool
    min_samples: int
    fp_ceiling: float
    advance_cycle: bool


def _classify_rule_entry(
    rid: str,
    dismissed: int,
    total_seen: int,
    prev: dict[str, Any],
    policy: _EvalPolicy,
) -> dict[str, Any]:
    rate = (dismissed / total_seen) if total_seen > 0 else 0.0
    over_ceiling = total_seen >= policy.min_samples and rate > policy.fp_ceiling
    prev_cycles = int(prev.get("probation_cycles") or 0)
    cycles = ((prev_cycles + 1) if over_ceiling else 0) if policy.advance_cycle else prev_cycles

    if not over_ceiling:
        status = "active"
    elif policy.protected:
        status = "tune_required"
    elif cycles >= PROBATION_CYCLES_TO_DEMOTE:
        status = "demoted"
    else:
        status = "probation"

    return {
        "rule_id": rid,
        "dismissed": dismissed,
        "total_seen": total_seen,
        "effective_fp_rate": round(rate, 4),
        "mute_rate_pct": round(rate * 100.0, 1),
        "probation_cycles": cycles,
        "protected": policy.protected,
        "status": status,
    }


def evaluate_rule_stats(
    root: Path,
    findings: list[dict[str, Any]] | None = None,
    *,
    min_samples: int = MIN_SAMPLES,
    fp_ceiling: float = FP_CEILING,
    advance_cycle: bool = False,
) -> dict[str, Any]:
    """Compute Tricorder per-rule effective FP stats and probation/demotion statuses."""
    ledger = load_governance(root)
    prev_rules: dict[str, Any] = ledger.get("rules") or {}
    by_rule, total_dismissals = _read_feedback_counts(root)
    active_by_rule, sample_by_rule = _active_counts_and_samples(findings)

    all_ids = sorted(set(prev_rules) | set(by_rule) | set(active_by_rule))
    rules_out: dict[str, dict[str, Any]] = {}
    noisy: list[dict[str, Any]] = []
    probation: list[str] = []
    demoted: list[str] = []

    for rid in all_ids:
        prev = prev_rules.get(rid) if isinstance(prev_rules.get(rid), dict) else {}
        dismissed = by_rule.get(rid, 0)
        active = active_by_rule.get(rid, 0)
        prev_seen = int(prev.get("total_seen") or 0)
        shown = max(prev_seen + active, dismissed + active) if advance_cycle else max(prev_seen, dismissed + active)
        protected = bool(prev.get("protected")) or is_protected_rule(rid, sample_by_rule.get(rid))
        entry = _classify_rule_entry(
            rid, dismissed, shown, prev,
            _EvalPolicy(
                protected=protected, min_samples=min_samples,
                fp_ceiling=fp_ceiling, advance_cycle=advance_cycle,
            ),
        )
        rules_out[rid] = entry
        if entry["status"] in ("probation", "demoted", "tune_required"):
            noisy.append(entry)
        if entry["status"] == "probation":
            probation.append(rid)
        elif entry["status"] == "demoted":
            demoted.append(rid)

    return {
        "total_dismissals": total_dismissals,
        "by_rule": by_rule,
        "rules": rules_out,
        "noisy_rules": noisy,
        "probation_rules": probation,
        "demoted_rules": demoted,
    }


def record_audit_cycle(
    root: Path,
    findings: list[dict[str, Any]],
    *,
    min_samples: int = MIN_SAMPLES,
    fp_ceiling: float = FP_CEILING,
) -> dict[str, Any]:
    """Advance Tricorder probation counters by one audit cycle and persist the ledger."""
    stats = evaluate_rule_stats(
        root, findings, min_samples=min_samples, fp_ceiling=fp_ceiling, advance_cycle=True,
    )
    save_governance(root, {"version": 1, "rules": stats["rules"]})
    return stats


def has_governance_artifacts(root: Path) -> bool:
    """Return True when `root` has any Tricorder governance or triage feedback files."""
    return any(
        state_paths.resolve_read_path(root, name).is_file()
        for name in (GOVERNANCE_FILENAME, "rule-feedback.jsonl", "triage-state.json")
    )


def apply_governance(
    root: Path,
    findings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Apply active Workbench triage suppressions and Tricorder auto-demotions to `findings`."""
    if not findings or not has_governance_artifacts(root):
        return list(findings), {"suppressed_count": 0, "demoted_count": 0, "demoted_rules": []}

    import workbench_ops

    suppressed = workbench_ops.active_suppressed_fingerprints(root)
    ledger_rules = load_governance(root).get("rules") or {}
    demoted_ids = {
        rid for rid, meta in ledger_rules.items()
        if isinstance(meta, dict) and meta.get("status") == "demoted" and not meta.get("protected")
    }

    out: list[dict[str, Any]] = []
    suppressed_count = 0
    demoted_count = 0
    for item in findings:
        fp = _baseline.fingerprint(item)
        if fp in suppressed:
            suppressed_count += 1
            continue
        rid = _rule_id_of(item)
        if rid in demoted_ids and not is_protected_rule(rid, item):
            out.append({**item, "severity": "info", "demoted_by": "tricorder_fp_gate"})
            demoted_count += 1
        else:
            out.append(item)
    return out, {
        "suppressed_count": suppressed_count,
        "demoted_count": demoted_count,
        "demoted_rules": sorted(demoted_ids),
    }


__all__ = [
    "FP_CEILING",
    "GOVERNANCE_FILENAME",
    "MIN_SAMPLES",
    "PROBATION_CYCLES_TO_DEMOTE",
    "apply_governance",
    "evaluate_rule_stats",
    "has_governance_artifacts",
    "is_protected_rule",
    "load_governance",
    "record_audit_cycle",
    "save_governance",
]
