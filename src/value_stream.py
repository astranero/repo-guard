#!/usr/bin/env python3
"""
value_stream — Local-First DORA 2025 Value-Stream, Foundational Capabilities & Bottleneck Engine.

Synthesizes git delivery flow (batch size, rework/revert stability, AI vs. human flow delta),
AI test-integrity verification, foundational AI-era engineering capabilities, guardrail friction,
and a Theory-of-Constraints Primary Bottleneck diagnosis — 100% locally with zero SaaS dependency.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import context_scaffold
import git_forensics
import state_paths
import test_integrity as _test_integrity
import workbench_ops

_CI_MARKERS = (
    ".gitlab-ci.yml", "Jenkinsfile", ".circleci/config.yml", "azure-pipelines.yml",
    "bitbucket-pipelines.yml", ".buildkite/pipeline.yml",
)
_GUARDRAIL_MARKERS = (
    ".agents/hooks.json", ".ai/policies/role-permissions.yaml",
    ".claude/settings.json", ".claude/settings.local.json", ".claude/rules",
    ".cursor/hooks.json", ".cursor/rules", ".codex/hooks.json",
    ".agents/rules", ".mcp.json", ".pre-commit-config.yaml", ".repo-guard",
)
_SECURITY_CATS = frozenset({
    "security", "ai_guard", "ai_appsec", "iac", "malware", "dependency", "supply_chain",
})


def _has_ci_workflow(root: Path) -> bool:
    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir() and any(wf_dir.glob("*.y*ml")):
        return True
    return any((root / marker).exists() for marker in _CI_MARKERS)


def _agent_context_status(root: Path) -> tuple[bool, str]:
    doc = context_scaffold.find_primary_context_doc(root)
    if doc is None:
        return False, "No scoped AGENTS.md, CLAUDE.md, or GEMINI.md"
    ev = context_scaffold.evaluate_context_doc(
        doc.read_text(encoding="utf-8", errors="replace"), max_lines=150,
    )
    if ev["too_long"]:
        return False, f"{doc.name} is bloated ({ev['line_count']} lines > 150)"
    if ev["todo_count"]:
        return False, f"{doc.name} contains {ev['todo_count']} unfilled TODO/TBD stub(s)"
    if not ev["has_verify_command"]:
        return False, f"{doc.name} missing runnable verify/test command"
    return True, f"{doc.name} ({ev['line_count']} lines, verify command present)"


def _has_active_guardrails(root: Path) -> tuple[bool, str]:
    found = [m for m in _GUARDRAIL_MARKERS if (root / m).exists()]
    if found:
        return True, f"Configured ({', '.join(found[:2])})"
    return False, "No pre-commit, MCP, or agent lifecycle hooks found"


def load_org_telemetry(root: Path) -> dict[str, Any]:
    """Load optional `.repo-guard/org-telemetry.json` for production DORA & DX/SPACE perception data."""
    p = state_paths.resolve_read_path(root, "org-telemetry.json")
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _cap_item(cap_id: str, label: str, passed: bool, detail: str, *, source: str = "local_proxy") -> dict[str, Any]:
    return {"id": cap_id, "label": label, "passed": passed, "detail": detail, "source": source}


def _small_batches_capability(forensics: dict[str, Any], org: dict[str, Any]) -> dict[str, Any]:
    if "small_batches_ok" in org:
        ok = bool(org["small_batches_ok"])
        return _cap_item("working_in_small_batches", "Working in Small Batches", ok, str(org.get("small_batches_detail") or "From org telemetry"), source="org_telemetry")
    dora = forensics.get("dora", {}) if isinstance(forensics, dict) else {}
    med = float(dora.get("median_batch_loc", 0.0))
    passed = med <= 400.0
    detail = f"Median batch {med:.0f} LOC (target <= 400)" if med > 0 else "No oversized commits detected"
    return _cap_item("working_in_small_batches", "Working in Small Batches", passed, detail, source="local_proxy")


def _user_centric_capability(org: dict[str, Any]) -> dict[str, Any]:
    score = org.get("user_centric_score")
    if isinstance(score, (int, float)):
        passed = float(score) >= 70.0
        return _cap_item("user_centric_focus", "User-Centric Focus", passed, f"Org telemetry score {float(score):.0f}/100", source="org_telemetry")
    return _cap_item("user_centric_focus", "User-Centric Focus", False, "Requires org/DX telemetry (.repo-guard/org-telemetry.json)", source="unconfigured")


def _data_ecosystem_capability(test_rep: dict[str, Any], sbom_summary: dict[str, Any], org: dict[str, Any]) -> dict[str, Any]:
    if "healthy_data_ecosystems" in org:
        ok = bool(org["healthy_data_ecosystems"])
        return _cap_item("healthy_data_ecosystems", "Healthy Data Ecosystems", ok, str(org.get("data_ecosystem_detail") or "From org telemetry"), source="org_telemetry")
    tests_n, t_score = int(test_rep.get("tests_analyzed", 0)), float(test_rep.get("score", 0.0))
    locks = sbom_summary.get("lockfiles", [])
    passed = tests_n > 0 and t_score >= 80.0 and (bool(locks) or not sbom_summary.get("manifests"))
    detail = f"{tests_n} verified tests (integrity {t_score:.0f}/100) · lockfile-pinned schemas" if passed else "Add verified tests and pinned dependency manifests"
    return _cap_item("healthy_data_ecosystems", "Healthy Data Ecosystems", passed, detail, source="local_proxy")


def _version_control_capability(sbom_summary: dict[str, Any], ci_ok: bool) -> dict[str, Any]:
    locks, manifests = sbom_summary.get("lockfiles", []), sbom_summary.get("manifests", [])
    mal_hits = int(sbom_summary.get("malware", {}).get("findings_count", 0))
    reach_vulns = int(sbom_summary.get("transitive_summary", {}).get("reachable_vulns", 0))
    pinned = bool(locks) or not bool(manifests)
    passed = ci_ok and pinned and mal_hits == 0 and reach_vulns == 0
    detail = f"CI={'yes' if ci_ok else 'no'} · {len(locks)} lockfile(s) · {reach_vulns} reachable CVE(s)"
    return _cap_item("strong_version_control", "Strong Version Control Practices", passed, detail, source="local_proxy")


def _platform_capability(arch_health: dict[str, Any], guard_ok: bool, guard_detail: str) -> dict[str, Any]:
    arch_score = float(arch_health.get("score", 100.0))
    god_cnt = sum(1 for c in arch_health.get("top_classes", []) if c.get("is_god_class"))
    passed = guard_ok and arch_score >= 75.0 and god_cnt == 0
    return _cap_item("quality_internal_platforms", "Quality Internal Platforms", passed, f"Arch {arch_score:.1f}/100 · {guard_detail}", source="local_proxy")


def evaluate_foundational_capabilities(
    root: Path,
    *,
    arch_health: dict[str, Any],
    sbom_summary: dict[str, Any],
    test_rep: dict[str, Any],
    forensics: dict[str, Any] | None = None,
    org_telemetry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit all 7 official DORA 2025 AI Capabilities (tagging local_proxy vs org_telemetry)."""
    org = org_telemetry if org_telemetry is not None else load_org_telemetry(root)
    ci_ok = _has_ci_workflow(root)
    ctx_ok, ctx_detail = _agent_context_status(root)
    guard_ok, guard_detail = _has_active_guardrails(root)
    ai_stance_ok = bool(org.get("clear_ai_stance")) if "clear_ai_stance" in org else ctx_ok
    ai_stance_src = "org_telemetry" if "clear_ai_stance" in org else "local_proxy"
    items = [
        _cap_item("clear_ai_stance", "Clear & Communicated AI Stance", ai_stance_ok, ctx_detail, source=ai_stance_src),
        _data_ecosystem_capability(test_rep, sbom_summary, org),
        _cap_item("ai_accessible_internal_data", "AI-Accessible Internal Data", ctx_ok and guard_ok, f"{ctx_detail} · {guard_detail}", source="local_proxy"),
        _version_control_capability(sbom_summary, ci_ok),
        _small_batches_capability(forensics or {}, org),
        _user_centric_capability(org),
        _platform_capability(arch_health, guard_ok, guard_detail),
    ]
    measured = [it for it in items if it["source"] != "unconfigured"]
    passed_cnt = sum(1 for item in items if item["passed"])
    score = round((passed_cnt / max(1, len(measured))) * 100.0, 1)
    return {
        "model": "DORA 2025 (7 AI Capabilities)",
        "passed_count": passed_cnt,
        "measured_count": len(measured),
        "total_count": len(items),
        "score": score,
        "items": items,
    }


def _collect_friction_signals(
    noisy_cnt: int, dirty: int, behind: int, guard_ok: bool,
) -> list[str]:
    signals: list[str] = []
    if noisy_cnt:
        signals.append(f"{noisy_cnt} rule(s) exceed 10% 'Not Useful' dismissal rate")
    if dirty > 15:
        signals.append(f"{dirty} uncommitted dirty files — consider smaller incremental commits")
    if behind >= 10:
        signals.append(f"Branch is {behind} commits behind upstream — sync early to avoid merge friction")
    if not guard_ok:
        signals.append("No active pre-commit or agent hooks — feedback arrives late")
    return signals


def evaluate_guardrail_friction(
    root: Path,
    *,
    forensics: dict[str, Any],
    findings: list[dict[str, Any]],
    rule_feedback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Measure developer-facing guardrail friction (noisy rules, dirty tree, unhooked repo)."""
    fb = rule_feedback if rule_feedback is not None else workbench_ops.load_rule_feedback_stats(root, findings)
    noisy_cnt = len(fb.get("noisy_rules", []))
    dora = forensics.get("dora", {})
    dirty = int(dora.get("dirty_files", 0))
    behind = int(dora.get("behind", 0))
    guard_ok, _ = _has_active_guardrails(root)
    signals = _collect_friction_signals(noisy_cnt, dirty, behind, guard_ok)
    level = "high" if (noisy_cnt >= 2 or len(signals) >= 3) else ("moderate" if signals else "low")
    return {
        "level": level,
        "noisy_rule_count": noisy_cnt,
        "dirty_files": dirty,
        "behind_upstream": behind,
        "signals": signals,
    }


def _bottleneck(
    bid: str, title: str, category: str, severity: str, meta: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": bid,
        "title": title,
        "category": category,
        "severity": severity,
        "priority": int(meta.get("priority", 50)),
        "evidence": str(meta.get("evidence", "")),
        "intervention": str(meta.get("intervention", "")),
        "target_file": str(meta.get("target_file", "")),
        "target_tab": str(meta.get("target_tab", "overview")),
    }


def _is_high_sec_finding(finding: dict[str, Any]) -> bool:
    sev = str(finding.get("severity", "")).lower()
    cat = str(finding.get("category", "")).lower()
    return sev in ("critical", "high") and cat in _SECURITY_CATS


def _security_evidence(blockers: list[dict[str, Any]], kev_hits: list[dict[str, Any]]) -> str:
    parts = [f"{len(blockers)} blocking high-severity security finding(s)"]
    if kev_hits:
        parts.append(f"{len(kev_hits)} CISA KEV CVE(s)")
    if blockers:
        parts.append(f"top: {blockers[0].get('file')}:{blockers[0].get('line')}")
    return " · ".join(parts)


def _security_constraint(findings: list[dict[str, Any]], sbom_summary: dict[str, Any]) -> dict[str, Any] | None:
    blockers = [f for f in findings if _is_high_sec_finding(f)]
    kev_hits = [v for v in sbom_summary.get("vulnerabilities", []) if v.get("kev")]
    if not blockers and not kev_hits:
        return None
    top_file = str(blockers[0].get("file", "")) if blockers else ""
    return _bottleneck(
        "security_blocker",
        "Blocking Security & Supply-Chain Exposure",
        "security_blocker",
        "critical" if kev_hits else "high",
        {
            "priority": 100,
            "evidence": _security_evidence(blockers, kev_hits),
            "intervention": "Resolve blocking security/KEV items first before expanding feature throughput.",
            "target_file": top_file,
            "target_tab": "security" if blockers else "packages",
        },
    )


def _refactor_constraint(arch_health: dict[str, Any]) -> dict[str, Any] | None:
    gods = [c for c in arch_health.get("top_classes", []) if c.get("is_god_class")]
    if not gods:
        return None
    worst = gods[0]
    ev = (
        f"God-Class '{worst['class']}' in {worst['file']} "
        f"({worst['methods']} methods, {worst['lines']} lines, LCOM4={worst['lcom4']})"
    )
    is_severe = int(worst.get("lcom4", 2)) >= 4 or int(worst.get("methods", 0)) >= 40
    return _bottleneck(
        "refactor_drag",
        f"Refactor & Review Drag in {Path(worst['file']).name}",
        "refactor_drag",
        "high" if is_severe else "medium",
        {
            "priority": 82,
            "evidence": ev,
            "intervention": f"Split '{worst['class']}' into {worst['lcom4']} cohesive single-responsibility classes to cut review friction and AI context load.",
            "target_file": str(worst.get("file", "")),
            "target_tab": "codebase",
        },
    )


def _batch_size_constraint(dora: dict[str, Any], commits: int) -> dict[str, Any] | None:
    med_loc = float(dora.get("median_batch_loc", 0.0))
    p90_loc = float(dora.get("p90_batch_loc", 0.0))
    oversized = int(dora.get("oversized_commits_gt400", 0))
    if not (med_loc > 250.0 or p90_loc > 600.0 or (oversized / max(1, commits)) >= 0.25):
        return None
    return _bottleneck(
        "batch_size_bloat",
        "Oversized Change Batches Slowing Reviews",
        "batch_size_bloat",
        "high" if med_loc > 400.0 else "medium",
        {
            "priority": 74,
            "evidence": f"Median commit {med_loc:.0f} LOC · p90 {p90_loc:.0f} LOC · {oversized}/{commits} commits exceed 400 LOC",
            "intervention": "Slice AI-assisted tasks into small vertical PRs (<200 LOC) gated by `repo-guard check --diff`.",
            "target_tab": "codebase",
        },
    )


def _rework_constraint(dora: dict[str, Any], commits: int) -> dict[str, Any] | None:
    rework = float(dora.get("rework_rate_pct", 0.0))
    reverts = int(dora.get("revert_commits", 0))
    if rework < 25.0 and reverts < 2:
        return None
    sev = "high" if (rework >= 35.0 or reverts >= 3) else "medium"
    return _bottleneck(
        "rework_instability",
        "High Rework & Fix-on-Fix Churn",
        "rework_instability",
        sev,
        {
            "priority": 78,
            "evidence": f"{rework:.1f}% 14-day rework rate ({dora.get('rework_commits', 0)}/{commits} commits, {reverts} revert(s))",
            "intervention": "Enable `repo-guard install-hooks` + pre-merge verification so regressions are caught before commit.",
            "target_tab": "codebase",
        },
    )


def _flow_constraints(forensics: dict[str, Any]) -> list[dict[str, Any]]:
    commits = int(forensics.get("commits_analyzed", 0))
    if commits < 3:
        return []
    dora = forensics.get("dora", {})
    hits = (_batch_size_constraint(dora, commits), _rework_constraint(dora, commits))
    return [h for h in hits if h is not None]


def _verification_constraint(test_rep: dict[str, Any]) -> dict[str, Any] | None:
    tests_n = int(test_rep.get("tests_analyzed", 0))
    taut = int(test_rep.get("tautology_count", 0))
    free = int(test_rep.get("assertion_free_count", 0))
    untested = list(test_rep.get("changed_untested_files", []))
    if tests_n == 0:
        return _bottleneck(
            "missing_tests",
            "Missing Automated Verification Suite",
            "verification_gap",
            "high",
            {
                "priority": 85,
                "evidence": "0 test files detected — AI edits ship without automated behavioral proof",
                "intervention": "Add fast unit tests around core entrypoints and enforce them in CI before accelerating AI throughput.",
                "target_tab": "overview",
            },
        )
    if taut > 0 or free >= 3 or len(untested) >= 2:
        return _bottleneck(
            "verification_gap",
            "Weak or Missing Behavioral Test Coverage",
            "verification_gap",
            "medium",
            {
                "priority": 68,
                "evidence": f"{taut} tautological assert(s), {free} assertion-free test(s), {len(untested)} untested changed file(s)",
                "intervention": "Replace tautological/empty tests with concrete behavioral assertions and test changed modules.",
                "target_file": untested[0] if untested else "",
                "target_tab": "issues",
            },
        )
    return None


def _friction_constraint(friction: dict[str, Any], capabilities: dict[str, Any]) -> dict[str, Any] | None:
    missing = [c["label"] for c in capabilities.get("items", []) if not c["passed"]]
    if friction["level"] == "low" and len(missing) <= 1:
        return None
    signals = list(friction.get("signals", []))
    ev = "; ".join(signals[:2]) if signals else f"Missing foundational capabilities: {', '.join(missing[:3])}"
    sev = "medium" if (friction["level"] == "high" or len(missing) >= 3) else "low"
    return _bottleneck(
        "guardrail_friction",
        "Delivery Friction & Missing AI Foundations",
        "guardrail_friction",
        sev,
        {
            "priority": 55,
            "evidence": ev,
            "intervention": "Install local hooks (`repo-guard install-hooks`), tune noisy rules, and close missing foundational rails.",
            "target_tab": "security" if friction["noisy_rule_count"] else "codebase",
        },
    )


def diagnose_bottlenecks(state: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Rank delivery constraints by Theory-of-Constraints leverage and return `(primary, secondary)`."""
    candidates: list[dict[str, Any]] = []
    for item in (
        _security_constraint(state["findings"], state["sbom_summary"]),
        _refactor_constraint(state["arch_health"]),
        _verification_constraint(state["test_integrity"]),
        _friction_constraint(state["friction"], state["capabilities"]),
    ):
        if item is not None:
            candidates.append(item)
    candidates.extend(_flow_constraints(state["forensics"]))
    candidates.sort(key=lambda c: -int(c.get("priority", 0)))
    if not candidates:
        healthy = _bottleneck(
            "healthy_flow",
            "Healthy Local Delivery Value Stream",
            "healthy_flow",
            "healthy",
            {
                "priority": 0,
                "evidence": "Zero security blockers, small change batches, clean architecture, and verified tests.",
                "intervention": "Maintain small batches (`--diff`) and keep hooks active as AI adoption scales.",
                "target_tab": "overview",
            },
        )
        return healthy, []
    return candidates[0], candidates[1:3]


def _dora_flow_penalty(dora: dict[str, Any]) -> float:
    med = float(dora.get("median_batch_loc", 0.0))
    rework = float(dora.get("rework_rate_pct", 0.0))
    batch_pen = 18.0 if med > 400.0 else (9.0 if med > 250.0 else 0.0)
    rework_pen = 18.0 if rework >= 35.0 else (9.0 if rework >= 20.0 else 0.0)
    revert_pen = min(12.0, int(dora.get("revert_commits", 0)) * 4.0)
    return batch_pen + rework_pen + revert_pen


def _compute_flow_score(
    forensics: dict[str, Any],
    test_rep: dict[str, Any],
    capabilities: dict[str, Any],
    friction: dict[str, Any],
) -> float:
    """Compute a 0-100 DORA Delivery Flow & AI-Readiness score."""
    penalty = _dora_flow_penalty(forensics.get("dora", {}))
    measured_caps = int(capabilities.get("measured_count", capabilities["total_count"]))
    missing_caps = max(0, measured_caps - int(capabilities["passed_count"]))
    penalty += missing_caps * 5.0
    if int(test_rep.get("tests_analyzed", 0)) == 0:
        penalty += 15.0
    else:
        penalty += min(15.0, (100.0 - float(test_rep.get("score", 100.0))) * 0.2)
    friction_pen = {"high": 10.0, "moderate": 4.0}.get(str(friction.get("level", "low")), 0.0)
    return round(max(0.0, min(100.0, 100.0 - penalty - friction_pen)), 1)


def analyze_value_stream(
    root: Path | str,
    *,
    findings: list[dict[str, Any]] | None = None,
    forensics: dict[str, Any] | None = None,
    arch_health: dict[str, Any] | None = None,
    sbom_summary: dict[str, Any] | None = None,
    rule_feedback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run full local DORA 2025 Value-Stream, Test-Integrity & Primary Bottleneck analysis."""
    root_path = Path(root).resolve()
    base_findings = list(findings or [])
    forensics_rep = forensics if forensics is not None else git_forensics.analyze_git_forensics(root_path, base_findings)
    arch_rep = arch_health if arch_health is not None else {}
    sbom_rep = sbom_summary if sbom_summary is not None else {}

    diff_scope = workbench_ops.get_git_diff_scope(root_path, base="working")
    changed = list((diff_scope.get("changed_files") or {}).keys()) if diff_scope.get("available") else []
    test_rep = _test_integrity.analyze_test_integrity(root_path, changed_files=changed)
    org_telemetry = load_org_telemetry(root_path)
    capabilities = evaluate_foundational_capabilities(
        root_path, arch_health=arch_rep, sbom_summary=sbom_rep, test_rep=test_rep,
        forensics=forensics_rep, org_telemetry=org_telemetry,
    )
    friction = evaluate_guardrail_friction(
        root_path, forensics=forensics_rep, findings=base_findings, rule_feedback=rule_feedback,
    )
    primary, secondary = diagnose_bottlenecks({
        "findings": base_findings,
        "forensics": forensics_rep,
        "arch_health": arch_rep,
        "sbom_summary": sbom_rep,
        "test_integrity": test_rep,
        "capabilities": capabilities,
        "friction": friction,
    })
    flow_score = _compute_flow_score(forensics_rep, test_rep, capabilities, friction)
    compact_test = {k: v for k, v in test_rep.items() if k != "findings"}
    import dx_metrics
    dx_core4 = dx_metrics.evaluate_oppositional_dx(
        dora=forensics_rep.get("dora", {}),
        test_integrity=compact_test,
        capabilities=capabilities,
        friction=friction,
        findings=base_findings,
    )
    return {
        "flow_score": flow_score,
        "dora": forensics_rep.get("dora", {}),
        "dx_core4": dx_core4,
        "test_integrity": compact_test,
        "capabilities": capabilities,
        "org_telemetry_loaded": bool(org_telemetry),
        "friction": friction,
        "primary_bottleneck": primary,
        "secondary_bottlenecks": secondary,
        "findings": test_rep["findings"],
    }


def analyze_repo_value_stream(
    root: Path | str, *, findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Standalone convenience entrypoint running forensics, arch, SBOM & value-stream together."""
    import arch_health
    import sbom

    root_path = Path(root).resolve()
    base = list(findings or [])
    forensics = git_forensics.analyze_git_forensics(root_path, base)
    arch_rep = arch_health.analyze_architecture_health(root_path, forensics=forensics, findings=base)
    inv = sbom.collect_inventory(root_path)
    arch_compact = {
        "score": arch_rep.get("architecture_health_score", 100.0),
        "top_classes": [c for c in arch_rep.get("cohesion", []) if c.get("is_god_class")][:10],
    }
    return analyze_value_stream(
        root_path,
        findings=base,
        forensics=forensics,
        arch_health=arch_compact,
        sbom_summary=inv.to_summary_dict([]),
    )
