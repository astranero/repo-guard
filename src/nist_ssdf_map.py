#!/usr/bin/env python3
"""nist_ssdf_map — NIST SP 800-218A (Generative AI SSDF) & OWASP ASVS 5.0 Control Mapping.

Maps local repo-guard SBOM, VEX, SAST/taint, AI-Guard, provenance, malware, and signed-feed
controls onto NIST SP 800-218A (Secure Software Development Practices for Generative AI and
Dual-Use Foundation Models) and OWASP ASVS 5.0 verification chapters for audit readiness.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import state_paths


def _control(cid: str, title: str, passed: bool, ok_msg: str, gap_msg: str) -> dict[str, Any]:
    return {"id": cid, "title": title, "passed": bool(passed), "evidence": ok_msg if passed else gap_msg}


def _extract_posture(flags: dict[str, Any]) -> dict[str, bool]:
    verdicts = flags.get("sbom_verdicts") or {}
    cra_ok = bool((verdicts.get("eu_cra_floor") or {}).get("passed"))
    bsi_ok = bool((verdicts.get("bsi_tr_03183_2_v21") or {}).get("passed"))
    return {
        "cra": cra_ok,
        "bsi": bsi_ok,
        "vex": bool(flags.get("has_vex", False)),
        "prov": bool(flags.get("has_provenance_policy", False)),
        "sast": bool(flags.get("has_sast_and_taint", False)),
        "ai": bool(flags.get("has_ai_guard", False)),
        "mal": bool(flags.get("has_malware_gate", False)),
        "feeds": bool(flags.get("has_signed_feeds", False)),
    }


def _build_nist_controls(p: dict[str, bool]) -> list[dict[str, Any]]:
    specs = (
        ("PO.1.1", "Identify and document AI & software security governance requirements", p["ai"],
         "AI-Guard rules, Unicode/MCP integrity, and agent-surface policy checks active",
         "Enable AI-Guard & governance policy checks"),
        ("PS.1", "Protect all forms of code, supply-chain feeds, and provenance from tampering", p["prov"] and p["feeds"],
         "Signed threat/rule feeds and provenance verification policy active",
         "Configure signed feed trust and SLSA/Sigstore provenance policy"),
        ("PW.4", "Reuse vetted components with separated SBOM/VEX and malware screening", p["cra"] and p["bsi"] and p["mal"],
         "EU-CRA/BSI TR-03183-2 zero-vuln SBOM and package malware gate passed",
         "Satisfy EU-CRA/BSI SBOM separation and package malware checks"),
        ("PW.7", "Review and analyze human- and AI-generated code via deterministic SAST & taint", p["sast"],
         "Polyglot taint + AST/Opengrep static analysis active",
         "Enable SAST and polyglot taint analysis"),
        ("PW.8", "Test executable/agent code for vulnerabilities and reward-hacking regressions", p["sast"] and p["ai"],
         "Test-integrity, AI-AppSec, and SAST verification gates active",
         "Enable AI-AppSec and test-integrity verification gates"),
        ("RV.1", "Identify, triage, and continuously track vulnerabilities with Living VEX", p["vex"] and p["cra"],
         "Separate VEX tracking paired with SBOM inventory active",
         "Generate and maintain separate OpenVEX/CSAF VEX artifact alongside SBOM"),
    )
    return [_control(cid, title, ok, ok_msg, gap_msg) for cid, title, ok, ok_msg, gap_msg in specs]


def _build_asvs_summary(p: dict[str, bool]) -> dict[str, Any]:
    chapters = {
        "V1_architecture_ai_guard": p["ai"],
        "V5_validation_sast_taint": p["sast"],
        "V10_supply_chain_sbom_vex": p["cra"] and p["bsi"] and p["mal"] and p["vex"],
        "V14_config_provenance_feeds": p["prov"] and p["feeds"],
    }
    passed = sum(1 for ok in chapters.values() if ok)
    return {
        "passed": passed == len(chapters),
        "score": round((passed / len(chapters)) * 100.0, 1),
        "chapters": chapters,
    }


def evaluate_nist_800_218a(**flags: Any) -> dict[str, Any]:
    """Evaluate repository posture against NIST SP 800-218A and OWASP ASVS 5.0 controls."""
    posture = _extract_posture(flags)
    controls = _build_nist_controls(posture)
    passed_count = sum(1 for c in controls if c["passed"])
    missing = [c["id"] for c in controls if not c["passed"]]
    return {
        "framework": "NIST SP 800-218A (GenAI SSDF)",
        "passed": not missing,
        "score": round((passed_count / len(controls)) * 100.0, 1),
        "controls": controls,
        "missing_controls": missing,
        "owasp_asvs_5": _build_asvs_summary(posture),
    }


def _has_signed_feeds_configured() -> bool:
    import os
    import feed_trust

    if os.environ.get("REPO_GUARD_RULE_PACK_IDENTITY", "").strip() and os.environ.get("REPO_GUARD_RULE_PACK_ISSUER", "").strip():
        return True
    feeds = feed_trust.load_trust_state().get("feeds") or {}
    return any(isinstance(meta, dict) and bool(meta.get("signed")) for meta in feeds.values())


def summarize_project_nist_800_218a(
    root: Path | str,
    sbom_verdicts: dict[str, Any] | None,
    *,
    has_ai_guard: bool = True,
    has_sast_and_taint: bool = True,
    has_malware_gate: bool = True,
) -> dict[str, Any]:
    """Compute NIST SP 800-218A summary from repository state and v4 compliance verdicts."""
    tpath = Path(root).resolve()
    has_vex = any(
        state_paths.resolve_read_path(tpath, name).is_file()
        for name in ("vex.openvex.json", "vex.csaf.json", "vex.spdx3.json")
    )
    has_prov = (
        state_paths.resolve_read_path(tpath, "mcp-lock.json").is_file()
        or any(tpath.glob("*.sigstore*"))
    )
    return evaluate_nist_800_218a(
        sbom_verdicts=sbom_verdicts,
        has_vex=has_vex,
        has_provenance_policy=has_prov,
        has_sast_and_taint=has_sast_and_taint,
        has_ai_guard=has_ai_guard,
        has_malware_gate=has_malware_gate,
        has_signed_feeds=_has_signed_feeds_configured(),
    )


__all__ = ["evaluate_nist_800_218a", "summarize_project_nist_800_218a"]
