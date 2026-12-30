#!/usr/bin/env python3
"""
v4_pipeline — Concurrent v4.0 intelligence orchestrator for `repo-guard check` & Workbench UI.

Integrates Architecture Health (LCOM4, Robert Martin SDP, LPA modularity, hidden coupling,
anti-lasagna), Daemonless IaC, OWASP LLM/Agentic AI AppSec, Polyglot Stack-Graph Taint,
Transitive Reachability, Sandboxed Package Malware, Workspace Binary Planting, and
EU CRA / BSI TR-03183-2 / CISA 2026 / Transitive SPDX License compliance in parallel.
"""
from __future__ import annotations

import concurrent.futures
from pathlib import Path
from typing import Any


def _class_rank(cls_item: dict[str, Any]) -> tuple[int, int, int]:
    """Sort key putting God-Classes and high-LCOM4 classes first."""
    return (
        -int(bool(cls_item.get("is_god_class"))),
        -int(cls_item.get("lcom4", 1)),
        -int(cls_item.get("methods", 0)),
    )


def _top_cohesion_classes(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Return up to 12 God-Classes or multi-component (LCOM4 >= 2) classes."""
    flagged = [
        c for c in report.get("cohesion", [])
        if c.get("is_god_class") or int(c.get("lcom4", 1)) >= 2
    ]
    return sorted(flagged, key=_class_rank)[:12]


def _top_coupled_modules(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Return up to 12 modules ranked by total coupling (Ca + Ce) and main-sequence distance."""
    items = [
        {"file": mod, **metrics}
        for mod, metrics in report.get("module_metrics", {}).items()
        if int(metrics.get("ca", 0)) + int(metrics.get("ce", 0)) > 0
    ]
    items.sort(key=lambda m: (-(int(m.get("ca", 0)) + int(m.get("ce", 0))), -float(m.get("distance", 0.0))))
    return items[:12]


def _compact_arch_health(report: dict[str, Any]) -> dict[str, Any]:
    """Build a compact JSON-serializable Architecture Health summary for CLI & SPA."""
    depth = report.get("clean_code_depth", {})
    comms = report.get("communities", {})
    return {
        "score": report.get("architecture_health_score", 100.0),
        "summary": report.get("summary", {}),
        "modularity_q": comms.get("modularity_q", 0.0),
        "boundary_leakage_ratio": comms.get("boundary_leakage_ratio", 0.0),
        "communities_count": len(comms.get("clusters", [])),
        "top_classes": _top_cohesion_classes(report),
        "top_modules": _top_coupled_modules(report),
        "hidden_coupling": list(report.get("hidden_coupling", []))[:10],
        "shallow_modules": list(depth.get("shallow_modules", []))[:10],
        "churn_weighted_hotspots": list(depth.get("churn_weighted_hotspots", []))[:15],
    }


def _run_arch_stage(tpath: Path, forensics: dict[str, Any], base_findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Execute v4.0 Architecture Health & Anti-Lasagna analysis."""
    import arch_health
    return arch_health.analyze_architecture_health(tpath, forensics=forensics, findings=base_findings)


def _run_security_v4_stage(
    tpath: Path,
    include_ai: bool,
    *,
    include_security: bool = True,
    bridge_policy: Any = None,
) -> dict[str, Any]:
    """Execute daemonless IaC, OWASP LLM/ASI AppSec, and workspace binary-planting checks."""
    import ai_appsec
    import iac_scanner
    import mcp_trust

    iac_receipts: list[dict[str, Any]] = []
    if include_security:
        iac_rep = iac_scanner.analyze_iac(tpath, bridge_policy=bridge_policy, receipts=iac_receipts)
    else:
        iac_rep = iac_scanner.analyze_iac(tpath, run_external=False)
    ai_rep = ai_appsec.analyze_ai_appsec(tpath) if include_ai else {"findings": [], "files_scanned": 0}
    planted = mcp_trust.detect_workspace_binary_planting(tpath) if include_ai else []
    return {"iac": iac_rep, "ai_appsec": ai_rep, "binary_planting": planted, "bridge_receipts": iac_receipts}


def _run_taint_v4_stage(tpath: Path) -> dict[str, Any]:
    """Execute Tree-sitter Polyglot Stack-Graph cross-file taint analysis."""
    import polyglot_taint
    return polyglot_taint.analyze_polyglot_taint(tpath)


def _norm_osv_finding(item: dict[str, Any]) -> dict[str, Any]:
    adv = str(item.get("id") or "OSV")
    pkg = str(item.get("package") or "unknown")
    ver = str(item.get("version") or "")
    aliases = [str(a) for a in item.get("aliases") or () if str(a)]
    label = f"{adv} ({', '.join(aliases[:2])})" if aliases else adv
    return {
        "severity": "high", "category": "dependency", "rule_id": f"osv-scanner/{adv}",
        "cwe": "CWE-1395", "file": "dependencies", "line": 0, "package": pkg, "advisory_id": adv,
        "message": f"osv-scanner: {pkg} {ver} affected by {label}".strip(), "engine": "osv-scanner",
    }


def _norm_govuln_finding(item: dict[str, Any]) -> dict[str, Any]:
    adv = str(item.get("id") or "GO-VULN")
    reachable = bool(item.get("reachable"))
    sev = "high" if reachable else "medium"
    fix = f" (fixed in {item['fixed_version']})" if item.get("fixed_version") else ""
    summary = str(item.get("summary") or adv)
    return {
        "severity": sev, "category": "dependency", "rule_id": f"govulncheck/{adv}",
        "cwe": "CWE-1395", "file": "go.mod", "line": 0, "advisory_id": adv,
        "message": f"govulncheck: {adv} {summary}{fix}", "engine": "govulncheck",
    }


def _norm_cargo_finding(item: dict[str, Any]) -> dict[str, Any]:
    adv = str(item.get("id") or "RUSTSEC")
    pkg = str(item.get("package") or "crate")
    ver = str(item.get("version") or "")
    title = str(item.get("title") or adv)
    return {
        "severity": "high" if item.get("has_cve") else "medium", "category": "dependency",
        "rule_id": f"cargo-audit/{adv}", "cwe": "CWE-1395", "file": "Cargo.lock", "line": 0,
        "package": pkg, "advisory_id": adv,
        "message": f"cargo-audit: {pkg} {ver} ({adv}): {title}", "engine": "cargo-audit",
    }


def _record_sc_bridge(
    tool: str,
    domain: str,
    res: dict[str, Any],
    norm_hits: list[dict[str, Any]],
    receipts: list[dict[str, Any]],
) -> None:
    import bridge_registry as _br
    avail = bool(res.get("available"))
    err = str(res.get("error") or "")
    used = avail and not err
    receipts.append(_br.BridgeResult(
        tool=tool, domain=domain, available=avail, used=used,
        mode="oss" if used else "fallback", findings=norm_hits, error=err,
    ).to_receipt())


def _has_py_or_npm_manifests(tpath: Path, inventory: Any) -> tuple[bool, str]:
    py_present = any((tpath / name).is_file() for name in ("requirements.txt", "pyproject.toml", "setup.py", "uv.lock"))
    if py_present:
        return True, "pypi"
    if (tpath / "package.json").is_file():
        return True, "npm"
    ecos = {str(getattr(c, "ecosystem", "")).lower() for c in getattr(inventory, "components", ())}
    if "pypi" in ecos:
        return True, "pypi"
    if "npm" in ecos:
        return True, "npm"
    return False, ""


def _invoke_one_sc_bridge(
    spec: tuple[str, str, Any, Any], policy: Any, out: list[dict[str, Any]], receipts: list[dict[str, Any]],
) -> None:
    import bridge_registry as _br
    tool, domain, runner, normalizer = spec
    if not _br.should_run_bridge(policy, tool):
        return
    res = runner(_br.bridge_timeout(policy, tool, 30))
    hits = [normalizer(it) for it in res.get("findings") or ()]
    out.extend(hits)
    _record_sc_bridge(tool, domain, res, hits, receipts)


def _run_supply_chain_bridges(
    tpath: Path, inventory: Any, policy: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Invoke applicable wired SCA/malware OSS bridges under `policy` and collect receipts."""
    import package_malware
    import transitive_reachability as _tr

    out: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    has_deps = bool(getattr(inventory, "lockfiles", None) or getattr(inventory, "manifests", None))
    has_gd, eco = _has_py_or_npm_manifests(tpath, inventory)
    specs = (
        (has_deps, ("osv-scanner", "sca", lambda to: _tr.run_osv_scanner_bridge(tpath, timeout=to), _norm_osv_finding)),
        ((tpath / "go.mod").is_file(), ("govulncheck", "sca", lambda to: _tr.run_govulncheck_bridge(tpath, timeout=to), _norm_govuln_finding)),
        ((tpath / "Cargo.lock").is_file(), ("cargo-audit", "sca", lambda to: _tr.run_cargo_audit_bridge(tpath, timeout=to), _norm_cargo_finding)),
        (has_gd, ("guarddog", "malware", lambda _to: package_malware.run_guarddog_bridge(str(tpath), ecosystem=eco), lambda it: {**it, "engine": "guarddog"})),
    )
    for applicable, spec in specs:
        if applicable:
            _invoke_one_sc_bridge(spec, policy, out, receipts)
    return out, receipts


def _run_supply_chain_v4_stage(
    tpath: Path,
    inventory: Any,
    sca_vulns: list[dict[str, Any]],
    *,
    include_sca: bool = True,
    bridge_policy: Any = None,
) -> dict[str, Any]:
    """Execute Transitive Reachability, Package Malware, EU CRA/BSI/CISA, and License Policy."""
    import compliance_v4
    import package_malware
    import transitive_reachability

    trans_rep = transitive_reachability.analyze_transitive_reachability(tpath, sca_vulns)
    osv_mal = package_malware.classify_osv_malware_advisories(sca_vulns)
    dep_mal = package_malware.scan_repo_dependencies(tpath, max_packages=60)
    dep_findings = list(dep_mal.get("findings", []))
    bridge_hits: list[dict[str, Any]] = []
    bridge_receipts: list[dict[str, Any]] = []
    if include_sca and bridge_policy is not None:
        bridge_hits, bridge_receipts = _run_supply_chain_bridges(tpath, inventory, bridge_policy)
    spdx3_doc = compliance_v4.build_spdx3_jsonld(inventory)
    has_sec_txt = (tpath / ".well-known" / "security.txt").is_file() or (tpath / "security.txt").is_file()
    frameworks = compliance_v4.evaluate_compliance_frameworks(spdx3_doc, security_txt_present=has_sec_txt)
    import nist_ssdf_map

    nist_map = nist_ssdf_map.summarize_project_nist_800_218a(tpath, frameworks)
    lic_policy = compliance_v4.evaluate_license_policy([c.to_dict() for c in inventory.components])
    return {
        "transitive": trans_rep,
        "malware_findings": osv_mal + dep_findings,
        "bridge_findings": bridge_hits,
        "bridge_receipts": bridge_receipts,
        "malware_meta": {
            "packages_scanned": int(dep_mal.get("packages_scanned", 0)),
            "scanned_roots_count": len(dep_mal.get("scanned_roots", [])),
            "findings_count": len(osv_mal) + len(dep_findings),
            "max_score": float(dep_mal.get("max_score", 0.0)),
            "truncated": bool(dep_mal.get("truncated", False)),
        },
        "frameworks": frameworks,
        "nist_sp_800_218a": nist_map,
        "license_policy": lic_policy,
    }


def _finding_key(item: dict[str, Any]) -> tuple[str, int, str]:
    """Return deduplication key `(file, line, cwe)` for a security finding."""
    return (str(item.get("file", "")), int(item.get("line", 0)), str(item.get("cwe", "")))


def _dedupe_polyglot_hits(
    poly_rep: dict[str, Any], existing_findings: list[dict[str, Any]], disabled: set[str],
) -> list[dict[str, Any]]:
    """Return polyglot taint findings not already present in `existing_findings`."""
    if "security" in disabled:
        return []
    seen = {_finding_key(f) for f in existing_findings}
    added: list[dict[str, Any]] = []
    for hit in poly_rep.get("findings", []):
        key = _finding_key(hit)
        if key not in seen:
            seen.add(key)
            added.append({**hit, "_from": "polyglot_taint"})
    return added


def _merge_boundary_honesty(prev_bh: dict[str, Any], bh: dict[str, Any]) -> dict[str, Any]:
    """Combine v3 and v4 polyglot Boundary Honesty dictionaries."""
    fallback_cov = prev_bh.get("static_coverage_pct", 100.0)
    warnings = list(bh.get("warnings", prev_bh.get("warnings", [])))[:25]
    return {
        **prev_bh,
        "static_coverage_pct": bh.get("call_resolution_pct", fallback_cov),
        "call_resolution_pct": bh.get("call_resolution_pct", 100.0),
        "resolved_calls_count": bh.get("resolved_calls_count", 0),
        "unresolved_calls_count": bh.get("unresolved_calls_count", 0),
        "total_calls_count": bh.get("total_calls_count", 0),
        "total_warnings": bh.get("total_warnings", prev_bh.get("total_warnings", 0)),
        "by_kind": bh.get("by_kind", prev_bh.get("by_kind", {})),
        "warnings": warnings,
    }


def _merge_taint_telemetry(
    poly_rep: dict[str, Any],
    ai_meta: dict[str, Any],
    existing_findings: list[dict[str, Any]],
    disabled: set[str],
) -> list[dict[str, Any]]:
    """Deduplicate polyglot taint hits and upgrade `ai_meta['taint']` with stack-graph stats."""
    added = _dedupe_polyglot_hits(poly_rep, existing_findings, disabled)
    prev_taint = dict(ai_meta.get("taint", {}))
    merged_bh = _merge_boundary_honesty(
        dict(prev_taint.get("boundary_honesty", {})),
        dict(poly_rep.get("boundary_honesty", {})),
    )
    ai_meta["taint"] = {
        **prev_taint,
        "engine": "polyglot_stack_graph_v4",
        "files_scanned": max(int(prev_taint.get("files_scanned", 0)), int(poly_rep.get("files_scanned", 0))),
        "functions_summarized": max(
            int(prev_taint.get("functions_summarized", 0)),
            int(poly_rep.get("functions_summarized", 0)),
        ),
        "cross_file_count": int(prev_taint.get("cross_file_count", 0)) + len(added),
        "languages": poly_rep.get("languages", []),
        "boundary_honesty": merged_bh,
    }
    return added


def _annotate_vuln_reachability(vuln: dict[str, Any], match: dict[str, Any]) -> tuple[bool, bool]:
    """Attach transitive reachability fields onto one vulnerability dict."""
    blockers = match.get("dynamic_blockers", [])
    vuln["transitive_tier"] = match.get("tier")
    vuln["transitive_reachable"] = bool(match.get("reachable"))
    vuln["verdict"] = match.get("verdict")
    vuln["hop_chains"] = list(match.get("hop_chains", []))[:5]
    vuln["dynamic_blocker_count"] = int(match.get("dynamic_blocker_count", len(blockers)))
    vuln["auto_vex_not_affected"] = bool(match.get("auto_vex_not_affected"))
    vuln["native_hits"] = list(match.get("native_hits", []))[:5]
    return vuln["transitive_reachable"], vuln["auto_vex_not_affected"]


def _build_license_summary(lic: dict[str, Any]) -> dict[str, Any]:
    """Extract compact transitive license-policy summary for the dashboard."""
    denied = list(lic.get("denied", []))
    review = list(lic.get("review_required", []))
    conflicts = list(lic.get("copyleft_conflicts", []))
    return {
        "passed": bool(lic.get("passed", True)),
        "project_license": lic.get("project_license"),
        "denied_count": len(denied),
        "review_count": len(review),
        "copyleft_conflict_count": len(conflicts),
        "denied": denied[:8],
        "copyleft_conflicts": conflicts[:8],
    }


def _attach_supply_chain_telemetry(sbom_summary: dict[str, Any], sc_data: dict[str, Any]) -> None:
    """Attach transitive reachability, malware telemetry, CRA/BSI/CISA & license policy to `sbom_summary`."""
    trans_rep = sc_data["transitive"]
    results = trans_rep.get("results", [])
    by_pkg = {str(r.get("package", "")).lower(): r for r in results}
    reachable_cnt = 0
    auto_vex_cnt = 0
    for vuln in sbom_summary.get("vulnerabilities", []):
        match = by_pkg.get(str(vuln.get("name", "")).lower())
        if match is None:
            continue
        is_reach, is_auto = _annotate_vuln_reachability(vuln, match)
        reachable_cnt += int(is_reach)
        auto_vex_cnt += int(is_auto)

    native_audit = trans_rep.get("native_audit", {})
    sbom_summary["transitive_summary"] = {
        "total_vulns": len(results),
        "reachable_vulns": reachable_cnt,
        "auto_vex_eligible": auto_vex_cnt,
        "dag_package_count": len(trans_rep.get("dag_edges", {})),
        "test_files_excluded": int(trans_rep.get("test_files_excluded", 0)),
        "native_binaries_scanned": int(native_audit.get("scanned_binaries", native_audit.get("binaries_scanned", 0))),
        "native_hits_count": len(native_audit.get("findings", [])),
    }
    sbom_summary["malware"] = sc_data["malware_meta"]

    fw = sc_data["frameworks"]
    sbom_summary["compliance_v4"] = {
        "eu_cra_floor": fw.get("eu_cra_floor", {}),
        "bsi_tr_03183_2_v21": fw.get("bsi_tr_03183_2_v21", {}),
        "cisa_2026_minimum_elements": fw.get("cisa_2026_minimum_elements", {}),
        "nist_sp_800_218a": sc_data.get("nist_sp_800_218a", {}),
        "license_policy": _build_license_summary(sc_data["license_policy"]),
    }


def _collect_v4_findings(
    arch_rep: dict[str, Any],
    sec_rep: dict[str, Any],
    taint_added: list[dict[str, Any]],
    malware_findings: list[dict[str, Any]],
    disabled: set[str],
    bridge_findings: list[dict[str, Any]] = (),
) -> list[dict[str, Any]]:
    """Gather enabled v4.0 findings tagged with their producing engine."""
    out: list[dict[str, Any]] = []
    buckets = (
        (arch_rep.get("findings", []), "arch_health"),
        (sec_rep["iac"].get("findings", []), "iac_scanner"),
        (sec_rep["ai_appsec"].get("findings", []), "ai_appsec"),
        (sec_rep["binary_planting"], "mcp_trust"),
        (malware_findings, "package_malware"),
        (bridge_findings, "oss_bridge"),
    )
    for items, source in buckets:
        for item in items:
            if item.get("category") not in disabled:
                out.append({**item, "_from": str(item.get("engine") or source)})
    out.extend(taint_added)
    return out


def _execute_v4_stages(
    tpath: Path, state: dict[str, Any], base_findings: list[dict[str, Any]], include_ai_guard: bool,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Run the four independent v4.0 analysis stages concurrently."""
    bridge_policy = state.get("bridge_policy")
    include_sca = bool(state.get("include_sca", True))
    include_security = bool(state.get("include_security", True))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_arch = pool.submit(_run_arch_stage, tpath, state["forensics"], list(base_findings))
        f_sec = pool.submit(
            _run_security_v4_stage, tpath, include_ai_guard,
            include_security=include_security, bridge_policy=bridge_policy,
        )
        f_taint = pool.submit(_run_taint_v4_stage, tpath)
        f_sc = pool.submit(
            _run_supply_chain_v4_stage, tpath, state["inventory"], list(state["sca_vulns"]),
            include_sca=include_sca, bridge_policy=bridge_policy,
        )
        return f_arch.result(), f_sec.result(), f_taint.result(), f_sc.result()


def run_v4_enrichment(
    tpath: Path,
    state: dict[str, Any],
    *,
    include_ai_guard: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run all v4.0 engines concurrently and return `(v4_findings, arch_health_summary)`."""
    sbom_summary = state["sbom_summary"]
    ai_meta = state.get("ai_guard_meta", state.get("ai_meta", {}))
    base_findings = state.get("findings", state.get("base_findings", []))
    disabled = set((state.get("cfg") or {}).get("disabled") or [])

    arch_rep, sec_rep, poly_rep, sc_data = _execute_v4_stages(tpath, state, base_findings, include_ai_guard)
    receipts_out = state.setdefault("bridge_receipts", [])
    receipts_out.extend(sec_rep.get("bridge_receipts") or ())
    receipts_out.extend(sc_data.get("bridge_receipts") or ())

    taint_added = _merge_taint_telemetry(poly_rep, ai_meta, base_findings, disabled)
    _attach_supply_chain_telemetry(sbom_summary, sc_data)
    v4_findings = _collect_v4_findings(
        arch_rep, sec_rep, taint_added, sc_data["malware_findings"], disabled,
        sc_data.get("bridge_findings") or (),
    )
    arch_summary = _compact_arch_health(arch_rep)

    import value_stream
    vs_rep = value_stream.analyze_value_stream(
        tpath, findings=list(base_findings) + v4_findings, forensics=state["forensics"],
        arch_health=arch_summary, sbom_summary=sbom_summary,
    )
    if "testing" not in disabled:
        v4_findings.extend({**hit, "_from": "test_integrity"} for hit in vs_rep.get("findings", []))
    boundary_count = _run_service_boundaries_stage(tpath, disabled, v4_findings, ai_meta)
    state["value_stream"] = {k: v for k, v in vs_rep.items() if k != "findings"}
    ai_meta["v4"] = {
        "iac_findings": len(sec_rep["iac"].get("findings", [])),
        "ai_appsec_findings": len(sec_rep["ai_appsec"].get("findings", [])),
        "binary_planting_findings": len(sec_rep["binary_planting"]),
        "polyglot_taint_findings": len(taint_added),
        "malware_findings": len(sc_data["malware_findings"]),
        "arch_findings": len(arch_rep.get("findings", [])),
        "boundary_findings": boundary_count,
        "arch_score": arch_summary["score"],
        "flow_score": vs_rep.get("flow_score"),
        "primary_bottleneck": (vs_rep.get("primary_bottleneck") or {}).get("id", ""),
    }
    return v4_findings, arch_summary


def _run_service_boundaries_stage(
    tpath: Path, disabled: set[str], v4_findings: list[dict[str, Any]], ai_meta: dict[str, Any],
) -> int:
    """Run static service-boundary checks when a Backstage catalog exists."""
    if "contracts" in disabled:
        return 0
    import contract_catalog
    if not contract_catalog.has_catalog(tpath):
        return 0
    import service_boundaries
    try:
        rep = service_boundaries.analyze_service_boundaries(tpath)
    except (OSError, ValueError):
        return 0
    hits = list(rep.get("findings") or [])
    v4_findings.extend({**hit, "_from": "service_boundaries"} for hit in hits)
    ai_meta["service_boundaries"] = rep.get("summary", {})
    return len(hits)
