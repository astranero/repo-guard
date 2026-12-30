#!/usr/bin/env python3
"""
check_runner — Core `repo-guard check` orchestration, scoring, gate evaluation, and telemetry.

Separated from `ai_repo_cli.py` so CLI argument dispatch and report rendering stay
concise while preserving full backwards-compatible re-exports in `ai_repo_cli`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import logging
import sys
from pathlib import Path
from typing import Any, Sequence

import cli_scaffolding
import state_paths

_LOGGER = logging.getLogger(__name__)

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
NON_BLOCKING_HIGH_CATEGORIES = frozenset({"structure"})
ADVISORY_HIGH_RULE_PREFIXES = ("repo-guard/arch/",)
SECURITY_CATEGORIES = frozenset({
    "security", "ai_guard", "ai_appsec", "iac", "malware", "dependency", "supply_chain", "license",
})


def parse_check_args(args: Sequence[str]) -> tuple[argparse.Namespace | None, int | None]:
    """Parse CLI arguments for `check` supporting flags before or after path."""
    parser = argparse.ArgumentParser(
        prog="ai-repo check",
        description="Run quality, security, drift, structure, and optional coverage checks.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Path to project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--diff", "-d", dest="diff_range", default=None, help="Git diff range")
    parser.add_argument("--threshold", "-t", type=float, default=70.0, help="Minimum passing score")
    parser.add_argument("--coverage", action="store_true", help="Enforce line coverage floor")
    parser.add_argument("--no-sca", action="store_true", help="Skip dependency vulnerability scan")
    parser.add_argument("--no-security", action="store_true", help="Skip Semgrep SAST pass")
    parser.add_argument("--no-ai-guard", action="store_true", help="Skip AI-guard, CI/CD & Dockerfile checks")
    parser.add_argument("--deep", action="store_true", help="Enable zero-compile Datalog IR deep inter-procedural taint scan")
    parser.add_argument("--scan-history", action="store_true", help="Scan git commit history for leaked secrets")
    parser.add_argument("--record-history", action="store_true", help="Append metrics snapshot to .repo-guard/metrics-history.jsonl")
    parser.add_argument("--security-timeout", type=int, default=60, help="Semgrep timeout in seconds")
    parser.add_argument("--bridges", choices=["auto", "builtin", "strict"], default=None, help="External OSS bridge mode (auto|builtin|strict)")
    parser.add_argument("--ingest-sarif", dest="ingest_sarif", action="append", default=[], help="Ingest external SARIF 2.1.0 file (repeatable)")
    parser.add_argument("--format", dest="output_format", choices=["text", "json", "sarif", "agent-plan"], default="text", help="Stdout output format")
    parser.add_argument("--sarif", dest="sarif_path", default=None, help="Write SARIF 2.1.0 report")
    parser.add_argument("--baseline-sarif", dest="baseline_sarif", default=None, help="Compute SARIF 2.1.0 baselineState diff")
    parser.add_argument("--html", dest="html_path", default=None, help="Write HTML dashboard")
    parser.add_argument("--sbom", dest="sbom_path", default=None, help="Write CycloneDX/SPDX SBOM file")
    parser.add_argument("--sbom-format", dest="sbom_format", choices=["cyclonedx", "spdx", "spdx3"], default="cyclonedx", help="SBOM format")
    parser.add_argument("--sbom-profile", dest="sbom_profile", choices=["standard", "eu-cra"], default="standard", help="CycloneDX profile")
    parser.add_argument("--vex", dest="vex_path", default=None, help="Write standalone OpenVEX 0.2.0 file")
    parser.add_argument("--csaf-vex", dest="csaf_vex_path", default=None, help="Write standalone OASIS CSAF 2.0 VEX file")
    parser.add_argument("--exposure", choices=["internet_facing", "internal", "library", "isolated"], default=None, help="Asset exposure for SSVC")
    return cli_scaffolding.parse_args(parser, args)


def is_blocking_high_finding(finding: dict[str, Any]) -> bool:
    """Return True if a critical/high-severity finding blocks the gate (SPEC §2.3 & §5)."""
    if finding.get("severity") not in ("critical", "high"):
        return False
    if finding.get("category") in NON_BLOCKING_HIGH_CATEGORIES:
        return False
    rule_id = str(finding.get("rule_id") or "")
    if any(rule_id.startswith(prefix) for prefix in ADVISORY_HIGH_RULE_PREFIXES):
        return False
    return True


def has_blocking_high(findings: list[dict[str, Any]]) -> bool:
    """Return True if any blocking security/code/layer-boundary high-severity finding is present."""
    return any(is_blocking_high_finding(f) for f in findings)


def evaluate_check_gates(
    findings: list[dict[str, Any]], scores: tuple[float | None, ...], *,
    threshold: float, baselined: int, failed_gates: tuple[bool, ...],
) -> bool:
    """Return True if any blocking check gate failed (SPEC §5)."""
    if any(failed_gates) or has_blocking_high(findings):
        return True
    if baselined and not findings:
        return False
    numeric = [s for s in scores if isinstance(s, (int, float))]
    return (min(numeric) if numeric else 100) < threshold


def validate_target_dir(target: str) -> Path | None:
    """Return the validated target directory Path, or None after printing an error."""
    tpath = Path(target)
    if not tpath.exists():
        sys.stderr.write(f"Error: path does not exist: {target}\n")
        return None
    if not tpath.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return None
    return tpath


def collect_detector_findings(reports: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten findings across core detector reports while tagging their source."""
    findings: list[dict[str, Any]] = []
    for source_name, report in reports.items():
        for finding in report.get("findings", []):
            findings.append({**finding, "_from": source_name})
    return findings


def _build_sca_finding(v: dict[str, Any], fallback_manifest: str) -> dict[str, Any]:
    """Build one normalized SCA vulnerability finding dict."""
    fix_hint = f" (fix: upgrade to {v['fixed_version']})" if v.get("fixed_version") else ""
    aliases = v.get("aliases") or []
    id_label = ", ".join((aliases[:1] + v["ids"][:2])[:2])
    remed = (
        f"Upgrade {v['name']} to {v['fixed_version']} or later and regenerate lockfile."
        if v.get("fixed_version")
        else f"Review advisory {id_label} on osv.dev and upgrade or mitigate {v['name']}."
    )
    return {
        "severity": v["severity"], "category": "dependency", "cwe": "CWE-1395",
        "rule_id": f"repo-guard/sca/{v['ecosystem'].lower()}",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "message": f"Vulnerable dependency {v['name']} {v['version']} ({v['ecosystem']}): {v['count']} known advisory(ies) — {id_label}{fix_hint}",
        "file": v.get("manifest") or fallback_manifest, "line": 0, "confidence": 0.95,
        "remediation": remed, "_from": "sca",
    }


def run_sca_check_full(tpath: Path) -> tuple[list[dict[str, Any]], str | None, list[dict[str, Any]]]:
    """Run dependency vulnerability scan and return `(findings, summary_note, raw_vulns)`."""
    import sca as _sca
    dep = _sca.scan(tpath)
    if dep["error"]:
        return [], f"dependency scan skipped ({dep['error']})", []
    if not dep["manifests"]:
        return [], None, []
    fallback_manifest = dep["manifests"][0]
    sca_findings = [_build_sca_finding(v, fallback_manifest) for v in dep["vulnerable"]]
    bits = [f"{dep['dependencies']} deps checked"]
    if dep["unpinned"]:
        bits.append(f"{len(dep['unpinned'])} unpinned (not checkable)")
    if dep["truncated"]:
        bits.append("truncated at scan cap")
    return sca_findings, ", ".join(bits), list(dep["vulnerable"])


def run_sca_check(tpath: Path) -> tuple[list[dict[str, Any]], str | None]:
    """Run dependency vulnerability scan and return `(findings, summary_note)`."""
    findings, note, _ = run_sca_check_full(tpath)
    return findings, note


def _append_enabled(
    target: list[dict[str, Any]], items: list[dict[str, Any]], disabled: set[str], source: str,
) -> None:
    """Append non-disabled findings tagged with `_from=source` into `target`."""
    for item in items:
        if item.get("category") not in disabled:
            target.append({**item, "_from": source})


def _run_cross_file_taint(
    tpath: Path, disabled: set[str], extra: list[dict[str, Any]], ai_meta: dict[str, Any],
) -> None:
    """Run 2-pass cross-file taint analysis and attach Boundary Honesty metadata."""
    if "security" in disabled:
        return
    import taint_engine as _taint
    taint_rep = _taint.analyze_cross_file_taint(tpath)
    _append_enabled(extra, taint_rep.get("cross_file_findings") or [], disabled, "taint")
    ai_meta["taint"] = {
        "files_scanned": taint_rep["files_scanned"],
        "functions_summarized": taint_rep["functions_summarized"],
        "cross_file_count": len(taint_rep.get("cross_file_findings") or []),
        "boundary_honesty": taint_rep["boundary_honesty"],
    }


def run_ai_guard_and_sbom(
    tpath: Path, cfg: dict[str, Any], diff_range: str | None, no_ai_guard: bool,
) -> tuple[Any, list[dict[str, Any]], dict[str, Any]]:
    """Collect offline SBOM inventory, supply-chain hygiene, AI-guard, and cross-file taint."""
    import ai_guard as _ai_guard
    import sbom as _sbom

    inventory = _sbom.collect_inventory(tpath)
    extra: list[dict[str, Any]] = []
    ai_meta: dict[str, Any] = {"enabled": not no_ai_guard}
    if diff_range:
        return inventory, extra, ai_meta

    disabled = set((cfg or {}).get("disabled") or [])
    if (cfg.get("sbom") or {}).get("check_supply_chain", True):
        _append_enabled(extra, _sbom.audit_supply_chain(inventory, cfg), disabled, "sbom")
    if not no_ai_guard and (cfg.get("ai_guard") or {}).get("enabled", True):
        guard_rep = _ai_guard.analyze_ai_guard(tpath, cfg)
        ai_meta = {**(guard_rep.get("metadata") or {}), "enabled": True}
        _append_enabled(extra, guard_rep.get("findings") or [], disabled, "ai_guard")
    _run_cross_file_taint(tpath, disabled, extra, ai_meta)
    return inventory, extra, ai_meta


def compute_security_score(findings: list[dict[str, Any]], code_lines: int) -> float:
    """Compute a 0-100 Security & AI-Guard posture score from security-domain findings."""
    import scoring as _scoring

    class _Item:
        def __init__(self, sev: str) -> None:
            self.severity = sev

    sec_items = [
        _Item(str(f.get("severity") or "low"))
        for f in findings
        if str(f.get("category") or "").lower() in SECURITY_CATEGORIES
    ]
    if not sec_items:
        return 100.0
    points = {"critical": 20, "high": 12, "medium": 5, "low": 2, "info": 0}
    return round(_scoring.health_score(sec_items, code_lines, points), 1)


def _score_and_flag_reasons(scores: dict[str, float | None], gate_state: dict[str, Any]) -> list[str]:
    """Format score-threshold and metric-flag gate failure reasons."""
    out: list[str] = []
    threshold = float(gate_state.get("threshold", 70.0))
    for key in ("quality", "drift"):
        val = scores.get(key)
        if isinstance(val, (int, float)) and val < threshold:
            out.append(f"{key.title()} score {val:.0f} < threshold {threshold:.0f}")
    flag_labels = (
        ("mi_fail", "Maintainability Index (MI) below configured floor"),
        ("tdr_fail", "Technical Debt Ratio (TDR) exceeds configured ceiling"),
        ("cov_fail", "Line coverage below configured minimum"),
    )
    out.extend(label for flag, label in flag_labels if gate_state.get(flag))
    return out


def collect_gate_reasons(
    findings: list[dict[str, Any]], scores: dict[str, float | None], gate_state: dict[str, Any],
) -> list[str]:
    """Build explicit human-readable reasons explaining any quality/security gate failure."""
    reasons: list[str] = []
    if errored := gate_state.get("errored") or []:
        reasons.append(f"Detector crash/error: {', '.join(errored)}")
    if strict_missing := gate_state.get("strict_missing") or []:
        reasons.append(f"Strict bridge mode: missing required OSS tool(s): {', '.join(strict_missing)}")
    if blocking := [f for f in findings if is_blocking_high_finding(f)]:
        reasons.append(f"{len(blocking)} blocking high-severity finding(s)")
    reasons.extend(_score_and_flag_reasons(scores, gate_state))
    return reasons


def apply_baseline_and_sort(
    tpath: Path, findings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """Suppress baselined findings and sort remaining items worst-severity first."""
    import baseline as _baseline
    suppressed = _baseline.load(tpath)
    before = len(findings)
    findings = _baseline.apply(findings, suppressed) if suppressed else list(findings)
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.get("severity"), 9), f.get("category", "")))
    return findings, before - len(findings)


def format_report_score(report: dict[str, Any]) -> tuple[str, float | None]:
    """Return `(display_score, numeric_score)` distinguishing crashes from empty scans."""
    label = "error"
    numeric: float | None = None
    if report:
        is_empty_scan = (
            report.get("files_analyzed") == []
            and "score" in report
            and report.get("metadata", {}).get("total_findings", 0) == 0
        )
        score = report.get("score")
        if is_empty_scan:
            label = "n/a"
        elif isinstance(score, (int, float)):
            label, numeric = f"{score:.0f}", score
    return (label, numeric)


def finalize_maintainability(
    agg: dict[str, Any], findings: list[dict[str, Any]], cfg: dict[str, Any],
) -> tuple[dict[str, Any], bool, bool]:
    """Attach final TDR from `findings` to `agg` and evaluate MI/TDR gate flags."""
    if not agg:
        return {}, False, False
    if findings:
        import metrics as _metrics
        result = {**agg, "technical_debt": _metrics.technical_debt_ratio(findings, agg["code_lines"], cfg)}
    else:
        result = agg
    mcfg = cfg.get("metrics", {})
    gateable = result["code_lines"] >= mcfg.get("min_code_lines_for_gate", 200)
    mi_fail = gateable and result["maintainability_index"] < mcfg.get("min_maintainability_index", 10)
    tdr_fail = gateable and result["technical_debt"]["ratio_percent"] > mcfg.get("max_debt_ratio_percent", 10)
    return result, mi_fail, tdr_fail


def evaluate_maintainability(
    tpath: Path, findings: list[dict[str, Any]], cfg: dict[str, Any], diff_range: str | None,
) -> tuple[dict[str, Any], bool, bool]:
    """Compute whole-project MI/TDR aggregates and return `(agg, mi_fail, tdr_fail)`."""
    if diff_range:
        return {}, False, False
    import metrics as _metrics
    agg = _metrics.project_metrics(tpath, findings, cfg)
    return finalize_maintainability(agg, [], cfg)


def print_maintainability(agg: dict[str, Any], cfg: dict[str, Any], mi_fail: bool, tdr_fail: bool) -> None:
    """Render human-readable maintainability summary lines."""
    if not agg:
        return
    mcfg = cfg.get("metrics", {})
    mi_min = mcfg.get("min_maintainability_index", 10)
    tdr_max = mcfg.get("max_debt_ratio_percent", 10)
    min_lines = mcfg.get("min_code_lines_for_gate", 200)
    mi = agg["maintainability_index"]
    tdr = agg["technical_debt"]
    mi_note = f", BELOW {mi_min}" if mi_fail else ""
    tdr_note = f", ABOVE {tdr_max}%" if tdr_fail else ""
    print(
        f"Maintainability — MI: {mi}/100 ({agg['mi_band']}{mi_note})   "
        f"Debt ratio: {tdr['ratio_percent']}% (rating {tdr['rating']}{tdr_note})"
    )
    if agg["code_lines"] < min_lines:
        print(
            f"               (advisory only — {agg['code_lines']} code lines is "
            f"below the {min_lines}-line threshold for gating)"
        )
    elif agg.get("worst_file"):
        print(f"               worst file: {agg['worst_file']} (MI {agg['worst_file_mi']})")


def capture_coverage(tpath: Path, cfg: dict[str, Any], out_lines: list[str]) -> bool:
    """Evaluate coverage gate and buffer display lines for text output."""
    import coverage_gate
    cov = coverage_gate.check(tpath, cfg)
    if not cov.get("ok"):
        out_lines.append(f"Line coverage  — not measured ({cov.get('reason')})")
        return False
    note = "" if cov["passed"] else f", BELOW {cov['minimum']}%"
    out_lines.append(f"Line coverage  — {cov['percent']:.1f}%{note}")
    if not cov.get("suite_passed"):
        out_lines.append("               ⚠ test suite reported failures — coverage may be partial")
    return not cov["passed"]


def has_no_source(reports: dict[str, dict[str, Any]]) -> bool:
    """Return True when both quality and drift reports analyzed zero source files."""
    quality = reports.get("quality")
    drift = reports.get("drift")
    return (
        isinstance(quality, dict)
        and isinstance(drift, dict)
        and quality.get("files_analyzed") == []
        and drift.get("files_analyzed") == []
    )


def errored_detectors(reports: dict[str, dict[str, Any]]) -> list[str]:
    """Return detector names whose JSON report is empty."""
    return [name for name, report in reports.items() if not report]


def attach_snippets(tpath: Path, findings: list[dict[str, Any]], limit: int = 60) -> None:
    """Attach compact inline source snippets (`+/-2` lines) to top line-anchored findings."""
    import agent_runtime as _ar
    attached = 0
    for item in findings:
        if attached >= limit:
            break
        ln = int(item.get("line") or 0)
        if ln > 0 and item.get("file"):
            snip = _ar.extract_code_snippet(tpath, str(item["file"]), ln, radius=2)
            if snip:
                item["snippet"] = snip
                attached += 1


def _collect_sbom_and_sca(
    tpath: Path, cfg: dict[str, Any], parsed: argparse.Namespace,
) -> tuple[Any, list[dict[str, Any]], dict[str, Any], list[dict[str, Any]], str | None, list[dict[str, Any]]]:
    """Run AI-guard/SBOM and SCA concurrently when SCA is enabled, preserving determinism."""
    if parsed.diff_range or parsed.no_sca:
        inv, extra, ai_meta = run_ai_guard_and_sbom(tpath, cfg, parsed.diff_range, parsed.no_ai_guard)
        return inv, extra, ai_meta, [], None, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_sbom = pool.submit(run_ai_guard_and_sbom, tpath, cfg, parsed.diff_range, parsed.no_ai_guard)
        f_sca = pool.submit(run_sca_check_full, tpath)
        inv, extra, ai_meta = f_sbom.result()
        sca_findings, sca_note, sca_vulns = f_sca.result()
    return inv, extra, ai_meta, sca_findings, sca_note, sca_vulns


def _validate_living_vex_file(
    tpath: Path, inventory: Any, sbom_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    """Validate `.repo-guard/vex.openvex.json` (or `.ai/` fallback) against enriched SBOM vulns."""
    vex_file = state_paths.resolve_read_path(tpath, "vex.openvex.json")
    if not vex_file.is_file():
        return []
    import vex as _vex
    try:
        vdoc = json.loads(vex_file.read_text(encoding="utf-8"))
        digest = _vex.lockfile_digest(tpath, inventory.lockfiles)
        return list(_vex.validate_living_vex(vdoc, sbom_summary.get("vulnerabilities") or [], current_digest=digest))
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        _LOGGER.debug("Skipping invalid living VEX file %s: %s", vex_file, exc)
        return []


def _enrich_telemetry(
    tpath: Path,
    parsed: argparse.Namespace,
    findings: list[dict[str, Any]],
    inventory: Any,
    sbom_summary: dict[str, Any],
    cfg: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any] | None]:
    """Overlap reachability, git forensics (when findings are stable), and maintainability metrics."""
    import git_forensics as _gf
    import metrics as _metrics
    import reachability as _reach

    exposure = getattr(parsed, "exposure", None) or (cfg.get("sbom") or {}).get("exposure", "internal")
    has_vex = state_paths.resolve_read_path(tpath, "vex.openvex.json").is_file()
    scan_hist = bool(getattr(parsed, "scan_history", False))
    can_overlap_forensics = not parsed.diff_range and not has_vex and not scan_hist

    if parsed.diff_range:
        _reach.enrich_sbom_and_vulns(tpath, sbom_summary, exposure=exposure, allow_network=not parsed.no_sca)
        findings.extend(_validate_living_vex_file(tpath, inventory, sbom_summary))
        return {}, _gf.load_history(tpath), None

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_reach = pool.submit(
            _reach.enrich_sbom_and_vulns,
            tpath, sbom_summary, exposure=exposure, allow_network=not parsed.no_sca,
        )
        f_metrics = pool.submit(_metrics.project_metrics, tpath, [], cfg)
        f_forensics = (
            pool.submit(_gf.analyze_git_forensics, tpath, list(findings))
            if can_overlap_forensics
            else None
        )
        f_reach.result()
        findings.extend(_validate_living_vex_file(tpath, inventory, sbom_summary))
        forensics = f_forensics.result() if f_forensics is not None else _gf.analyze_git_forensics(tpath, findings)
        pre_metrics = f_metrics.result()

    return forensics, _gf.load_history(tpath), pre_metrics


def _run_enrichment_if_full(
    parsed: argparse.Namespace,
    tpath: Path,
    state: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run concurrent v4.0 engines on full-repo scans and return `(arch_summary, value_stream)`."""
    if parsed.diff_range:
        return {}, {}
    import v4_pipeline
    v4_findings, arch_summary = v4_pipeline.run_v4_enrichment(
        tpath, state, include_ai_guard=not parsed.no_ai_guard,
    )
    state["findings"].extend(v4_findings)
    return arch_summary, dict(state.get("value_stream") or {})


def _compute_check_scores(
    reports: dict[str, dict[str, Any]],
    findings: list[dict[str, Any]],
    agg: dict[str, Any],
    sbom_summary: dict[str, Any],
    arch_summary: dict[str, Any],
) -> tuple[dict[str, float | None], float | None, float | None]:
    """Assemble the consolidated check score dictionary and return `(scores, q_num, d_num)`."""
    _, q_num = format_report_score(reports["quality"])
    _, d_num = format_report_score(reports["drift"])
    _, s_num = format_report_score(reports["structure"])
    scores: dict[str, float | None] = {
        "quality": q_num,
        "security": compute_security_score(findings, int(agg.get("code_lines") or 0)),
        "drift": d_num,
        "structure": s_num,
        "sbom": (sbom_summary.get("quality") or {}).get("score"),
        "architecture": arch_summary.get("score"),
    }
    return scores, q_num, d_num


def _finalize_findings(
    tpath: Path, parsed: argparse.Namespace, findings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """Enrich, baseline, apply Tricorder FP governance, and attach HTML snippets."""
    import rule_governance as _rgov
    import security_rules as _sec_rules

    findings, baselined = apply_baseline_and_sort(tpath, [_sec_rules.enrich_finding(f) for f in findings])
    if not parsed.diff_range and _rgov.has_governance_artifacts(tpath):
        _rgov.record_audit_cycle(tpath, findings)
    findings, gov_meta = _rgov.apply_governance(tpath, findings)
    if gov_meta["demoted_count"]:
        findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.get("severity"), 9), f.get("category", "")))
    if parsed.html_path:
        attach_snippets(tpath, findings)
    return findings, baselined


def _build_enrich_state(
    parsed: argparse.Namespace, tpath: Path, cfg: dict[str, Any], core: dict[str, Any],
) -> dict[str, Any]:
    """Construct enrichment state dict including bridge policy and scan feature flags."""
    import bridge_registry as _br
    return {
        **core, "cfg": cfg, "bridge_receipts": [],
        "bridge_policy": _br.resolve_bridge_policy(tpath, getattr(parsed, "bridges", None), cfg=cfg),
        "include_sca": not bool(getattr(parsed, "no_sca", False)),
        "include_security": not bool(getattr(parsed, "no_security", False)),
    }


def assemble_check_context(
    parsed: argparse.Namespace, tpath: Path, reports: dict[str, dict[str, Any]], cfg: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Aggregate findings, SBOM/AI-guard/reachability telemetry, forensics, scores, and gate verdict."""
    import bridge_registry as _br

    findings = collect_detector_findings(reports)
    inventory, extra_findings, ai_guard_meta, sca_findings, sca_note, sca_vulns = _collect_sbom_and_sca(tpath, cfg, parsed)
    findings.extend(extra_findings)
    findings.extend(sca_findings)
    sbom_summary = inventory.to_summary_dict(sca_vulns)
    forensics, history, pre_metrics = _enrich_telemetry(tpath, parsed, findings, inventory, sbom_summary, cfg)
    enrich_state = _build_enrich_state(parsed, tpath, cfg, {
        "inventory": inventory, "sbom_summary": sbom_summary, "ai_guard_meta": ai_guard_meta,
        "forensics": forensics, "findings": findings, "sca_vulns": sca_vulns,
    })
    arch_health_summary, value_stream_summary = _run_enrichment_if_full(parsed, tpath, enrich_state)
    import secret_bridges as _sb
    sec_hits = _sb.enrich_check_secrets(tpath, parsed, enrich_state["bridge_policy"], enrich_state["bridge_receipts"], cfg=cfg)
    findings = _br.dedupe_findings(findings, sec_hits)
    if getattr(parsed, "deep", False):
        import datalog_ir as _datalog_ir
        findings.extend({**f, "_from": "datalog_ir"} for f in (_datalog_ir.analyze_datalog_ir(tpath).get("findings") or ()))
    findings, bridge_summary = _br.finalize_bridge_context(
        tpath, findings, enrich_state["bridge_policy"], enrich_state["bridge_receipts"],
        list(getattr(parsed, "ingest_sarif", None) or ()),
    )
    ai_guard_meta["bridges"] = bridge_summary
    findings, baselined = _finalize_findings(tpath, parsed, findings)

    agg, mi_fail, tdr_fail = (
        finalize_maintainability(pre_metrics, findings, cfg) if pre_metrics is not None
        else evaluate_maintainability(tpath, findings, cfg, parsed.diff_range)
    )
    scores, q_num, d_num = _compute_check_scores(reports, findings, agg, sbom_summary, arch_health_summary)
    if isinstance(value_stream_summary.get("flow_score"), (int, float)):
        scores["flow"] = value_stream_summary["flow_score"]
    if getattr(parsed, "record_history", False):
        import git_forensics as _gf
        _gf.record_history(tpath, scores, findings, agg)
        history = _gf.load_history(tpath)
    cov_lines: list[str] = []
    cov_fail = capture_coverage(tpath, cfg, cov_lines) if parsed.coverage else False
    errored, strict_missing = errored_detectors(reports), bridge_summary["missing_strict"]
    gate_failed = evaluate_check_gates(
        findings, (q_num, d_num), threshold=parsed.threshold, baselined=baselined,
        failed_gates=(bool(errored), bool(strict_missing), mi_fail, tdr_fail, cov_fail),
    )
    gate_state = {"threshold": parsed.threshold, "errored": errored, "strict_missing": strict_missing, "mi_fail": mi_fail, "tdr_fail": tdr_fail, "cov_fail": cov_fail}
    reasons = collect_gate_reasons(findings, scores, gate_state) if gate_failed else []
    context = {
        "scores": scores, "metrics": agg, "cfg": cfg, "mi_fail": mi_fail, "tdr_fail": tdr_fail,
        "sca_note": sca_note, "sca_vulns": sca_vulns, "inventory": inventory, "bridges": bridge_summary,
        "sbom_summary": sbom_summary, "ai_guard_meta": ai_guard_meta, "forensics": forensics,
        "history": history, "arch_health": arch_health_summary, "value_stream": value_stream_summary,
        "gate_info": {"passed": not gate_failed, "threshold": parsed.threshold, "reasons": reasons},
        "baselined": baselined, "gate_failed": gate_failed, "print_cov": lambda: [print(line) for line in cov_lines],
    }
    return findings, context
