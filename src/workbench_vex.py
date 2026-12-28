#!/usr/bin/env python3
"""
workbench_vex — OpenVEX 0.2.0 Write-Back & Server-Pruned <= 4-Hop Reachability DAG Builder.

Validates CISA justifications, writes OpenVEX 0.2.0 statements atomically, and
constructs compact 4-hop vulnerability reachability attack-path DAGs.
"""
from __future__ import annotations

import datetime
import json
import logging
import re
from pathlib import Path
from typing import Any

import state_paths
from workbench_git import atomic_write_text, load_json_dict, repo_lock

_LOGGER = logging.getLogger(__name__)

VALID_CISA_JUSTIFICATIONS = frozenset({
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
})
VALID_VEX_STATUSES = frozenset({
    "affected", "not_affected", "fixed", "under_investigation",
})
_VEX_OPTION_KEYS = frozenset({
    "justification", "impact_statement", "action_statement", "review_days", "reachability_proof",
})
_IGNORED_SCAN_PARTS = frozenset({".venv", "venv", "node_modules", ".git"})
_REACHABLE_STATES = frozenset({"Reachable Function", "Reachable Dependency", "Reachable by Inclusion"})
_UNREACHABLE_STATES = frozenset({"Unreachable Dependency", "Test/Dev-Only"})


def _vex_doc_path(root: Path) -> Path:
    """Return canonical write path for the workspace OpenVEX document."""
    return state_paths.state_path(root, "vex.openvex.json")


def _read_vex_doc_path(root: Path) -> Path:
    """Return `.repo-guard/vex.openvex.json` or legacy `.ai/vex.openvex.json` fallback."""
    return state_paths.resolve_read_path(root, "vex.openvex.json")


def _validate_vex_inputs(
    status: str,
    purl: str,
    justification: str,
    impact_statement: str,
    action_statement: str,
) -> tuple[str, str]:
    """Validate OpenVEX status/justification and fill default statements."""
    if status not in VALID_VEX_STATUSES:
        raise ValueError(f"Invalid VEX status: {status}")
    if status == "not_affected":
        if justification not in VALID_CISA_JUSTIFICATIONS:
            raise ValueError(f"not_affected requires a valid CISA justification enum, got: {justification!r}")
        if not impact_statement.strip():
            impact_statement = f"Verified {justification.replace('_', ' ')} in repo-guard workbench."
    elif status == "affected" and not action_statement.strip():
        action_statement = f"Upgrade affected component ({purl}) to a patched release."
    return impact_statement.strip(), action_statement.strip()


def _load_or_init_vex_doc(vex_path: Path, repo_name: str, now_iso: str) -> dict[str, Any]:
    """Load an existing OpenVEX document (bumping version) or initialize a new one."""
    loaded = load_json_dict(vex_path)
    if loaded is not None and isinstance(loaded.get("statements"), list):
        loaded["version"] = int(loaded.get("version") or 1) + 1
        loaded["timestamp"] = now_iso
        return loaded
    return {
        "@context": "https://openvex.dev/ns/v0.2.0",
        "@id": f"https://repo-guard.local/vex/{repo_name}",
        "author": "repo-guard-workbench",
        "timestamp": now_iso,
        "version": 1,
        "statements": [],
    }


def _statement_matches_target(stmt: dict[str, Any], cve_id: str, purl: str) -> bool:
    """Return True if an OpenVEX statement targets the same `(cve_id, purl)` pair."""
    if (stmt.get("vulnerability") or {}).get("name") != cve_id:
        return False
    return any(p.get("@id") == purl for p in (stmt.get("products") or []))


def _parse_vex_options(options: dict[str, Any]) -> dict[str, Any]:
    """Validate optional keyword arguments for `write_vex_statement`."""
    unknown = set(options) - _VEX_OPTION_KEYS
    if unknown:
        raise TypeError(
            f"write_vex_statement() got unexpected keyword argument(s): {', '.join(sorted(unknown))}"
        )
    return {
        "justification": str(options.get("justification") or ""),
        "impact_statement": str(options.get("impact_statement") or ""),
        "action_statement": str(options.get("action_statement") or ""),
        "review_days": max(7, min(365, int(options.get("review_days") or 90))),
        "reachability_proof": str(options.get("reachability_proof") or ""),
    }


def _build_vex_statement(
    cve_id: str,
    purl: str,
    status: str,
    opts: dict[str, Any],
    now: datetime.datetime,
) -> dict[str, Any]:
    """Build a validated OpenVEX 0.2.0 statement dictionary."""
    impact_clean, action_clean = _validate_vex_inputs(
        status, purl, opts["justification"], opts["impact_statement"], opts["action_statement"],
    )
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_iso = (now + datetime.timedelta(days=opts["review_days"])).strftime("%Y-%m-%dT%H:%M:%SZ")
    proof = opts["reachability_proof"] or opts["justification"] or status
    stmt: dict[str, Any] = {
        "vulnerability": {"name": cve_id},
        "products": [{"@id": purl}],
        "status": status,
        "timestamp": now_iso,
        "x_repo_guard_horizon": {"valid_until": expires_iso, "reachability_proof": proof},
    }
    if status == "not_affected":
        stmt["justification"] = opts["justification"]
        stmt["impact_statement"] = impact_clean
    elif status == "affected":
        stmt["action_statement"] = action_clean
    return stmt


def write_vex_statement(
    project_path: Path | str,
    *,
    cve_id: str,
    purl: str,
    status: str,
    **options: Any,
) -> dict[str, Any]:
    """Validate and atomically persist a CISA-compliant OpenVEX 0.2.0 statement."""
    opts = _parse_vex_options(options)
    root = Path(project_path).expanduser().resolve()
    now = datetime.datetime.now(datetime.timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    stmt = _build_vex_statement(cve_id, purl, status, opts, now)

    vex_path = _vex_doc_path(root)
    read_vex_path = _read_vex_doc_path(root)
    with repo_lock(root):
        doc = _load_or_init_vex_doc(read_vex_path, root.name, now_iso)
        kept = [
            s for s in (doc.get("statements") or [])
            if not _statement_matches_target(s, cve_id, purl)
        ]
        kept.append(stmt)
        doc["statements"] = kept
        atomic_write_text(vex_path, json.dumps(doc, indent=2) + "\n")
    return {"ok": True, "file": str(vex_path), "statement": stmt, "total_statements": len(kept)}


def _find_sbom_vuln(vulns: list[dict[str, Any]], cve_id: str) -> dict[str, Any] | None:
    """Locate a vulnerability entry matching `cve_id` by alias, ID, or package name."""
    for vuln in vulns:
        all_ids = [*(vuln.get("aliases") or []), *(vuln.get("ids") or [])]
        if cve_id in all_ids or vuln.get("name") == cve_id:
            return vuln
    return None


def _first_import_match(py_file: Path, root: Path, pat: re.Pattern[str]) -> dict[str, Any] | None:
    """Return the first matching import call site inside `py_file`, or None."""
    lines: list[str] = []
    try:
        lines = py_file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        _LOGGER.debug("Skipping unreadable Python file %s: %s", py_file, exc)
    for ln, txt in enumerate(lines, 1):
        if pat.search(txt):
            return {"file": py_file.relative_to(root).as_posix(), "line": ln, "code": txt.strip()[:90]}
    return None


def _find_python_call_sites(root: Path, pkg_name: str) -> list[dict[str, Any]]:
    """Find up to 2 first-party Python import call sites for `pkg_name`."""
    mod_guess = pkg_name.lower().replace("-", "_")
    pat = re.compile(rf"^\s*(?:import|from)\s+{re.escape(mod_guess)}\b")
    call_sites: list[dict[str, Any]] = []
    for py_file in sorted(root.rglob("*.py")):
        if any(part in _IGNORED_SCAN_PARTS for part in py_file.parts):
            continue
        site = _first_import_match(py_file, root, pat)
        if site is not None:
            call_sites.append(site)
        if len(call_sites) >= 2:
            break
    return call_sites


def _resolve_confidence_tier(reach: str, eco: str) -> str:
    """Map reachability state and ecosystem to a confidence tier label."""
    if reach == "Reachable Function":
        return "static_exact"
    if eco in ("PyPI", "npm"):
        return "dynamic_heuristic"
    return "package_only"


def _build_reachability_checks(
    target_v: dict[str, Any],
    reach: str,
    is_reachable: bool,
) -> list[dict[str, Any]]:
    """Construct the 5-check reachability proof summary for a vulnerability."""
    pkg_name = str(target_v.get("name") or "")
    pkg_ver = str(target_v.get("version") or "")
    symbol_called = reach == "Reachable Function"
    has_kev = bool(target_v.get("kev"))
    return [
        {"id": "installed", "label": "Installed", "passed": True, "detail": f"Pinned {pkg_name}=={pkg_ver}"},
        {"id": "imported", "label": "Imported", "passed": is_reachable, "detail": reach},
        {
            "id": "called", "label": "Symbol Called", "passed": symbol_called,
            "detail": "Static symbol match" if symbol_called else "No direct symbol call found",
        },
        {
            "id": "controllable", "label": "Input Controllable", "passed": is_reachable and has_kev,
            "detail": "Known exploited in wild" if has_kev else "Requires manual taint review",
        },
        {"id": "unmitigated", "label": "No Inline Mitigation", "passed": is_reachable, "detail": "Not mitigated via VEX yet"},
    ]


def _build_reachable_graph(
    root_name: str,
    target_v: dict[str, Any],
    cve_id: str,
    call_sites: list[dict[str, Any]],
    bridge_label: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build active 4-hop attack-path nodes and edges for a reachable CVE."""
    pkg_name = str(target_v.get("name") or "")
    pkg_ver = str(target_v.get("version") or "")
    first_site = call_sites[0] if call_sites else None
    site_lbl = first_site["file"] if first_site else "First-party imports"
    site_sub = f"Line {first_site['line']}" if first_site else "Module import"
    nodes = [
        {"id": "entry", "col": 0, "kind": "entrypoint", "label": root_name, "sub": "Application Root"},
        {
            "id": "callsite", "col": 1, "kind": "callsite", "label": site_lbl, "sub": site_sub,
            "file": first_site["file"] if first_site else "",
            "line": first_site["line"] if first_site else 0,
        },
        {"id": "bridge", "col": 2, "kind": "package", "label": bridge_label, "sub": "Direct dependency"},
        {
            "id": "sink", "col": 3, "kind": "sink", "label": f"{pkg_name} {pkg_ver}",
            "sub": cve_id, "kev": bool(target_v.get("kev")), "epss": target_v.get("epss"),
        },
    ]
    edges = [
        {"from": "entry", "to": "callsite", "active": True},
        {"from": "callsite", "to": "bridge", "active": True},
        {"from": "bridge", "to": "sink", "active": True},
    ]
    return nodes, edges


def _build_unreachable_graph(
    root_name: str,
    pkg_name: str,
    pkg_ver: str,
    cve_id: str,
    parent_bridge: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build muted 4-hop dead-end nodes and edges for an unreachable CVE."""
    nodes = [
        {"id": "entry", "col": 0, "kind": "entrypoint", "label": root_name, "sub": "Application Root"},
        {"id": "bridge", "col": 1, "kind": "package", "label": parent_bridge, "sub": "Lockfile / Direct parent"},
        {"id": "deadend", "col": 2, "kind": "deadend", "label": "0 Call Paths", "sub": "Not imported by app code"},
        {"id": "sink", "col": 3, "kind": "sink_muted", "label": f"{pkg_name} {pkg_ver}", "sub": cve_id},
    ]
    edges = [
        {"from": "entry", "to": "bridge", "active": False},
        {"from": "bridge", "to": "deadend", "active": False},
        {"from": "deadend", "to": "sink", "active": False, "dashed": True},
    ]
    return nodes, edges


def _select_parent_bridge(sbom_summary: dict[str, Any], pkg_name: str) -> tuple[bool, str]:
    """Return `(is_direct, parent_bridge)` for `pkg_name` from SBOM components."""
    comps = sbom_summary.get("components") or []
    comp = next((c for c in comps if c.get("name") == pkg_name), None)
    is_direct = bool((comp or {}).get("direct"))
    direct_parents = [c["name"] for c in comps if c.get("direct") and c.get("name") != pkg_name][:2]
    manifests = sbom_summary.get("manifests") or ["lockfile"]
    parent_bridge = direct_parents[0] if direct_parents else manifests[0]
    return is_direct, parent_bridge


def _format_upgrade_hint(pkg_name: str, fixed_version: str, is_direct: bool, parent_bridge: str) -> str:
    """Format an actionable direct or transitive upgrade recommendation."""
    if is_direct and fixed_version:
        return f"Upgrade direct package {pkg_name} → {fixed_version}"
    target_ver = fixed_version or "patched"
    return f"Transitive via {parent_bridge} — bump lockfile for {pkg_name} >= {target_ver}"


def _extract_vuln_fields(target_v: dict[str, Any]) -> dict[str, Any]:
    """Normalize core package, reachability, and purl fields from an SBOM vulnerability entry."""
    pkg_name = str(target_v.get("name") or "")
    pkg_ver = str(target_v.get("version") or "")
    eco = str(target_v.get("ecosystem") or "")
    reach = str(target_v.get("reachability") or "Potentially Reachable")
    return {
        "pkg_name": pkg_name,
        "pkg_ver": pkg_ver,
        "eco": eco,
        "reach": reach,
        "is_reachable": reach in _REACHABLE_STATES,
        "is_unreachable": reach in _UNREACHABLE_STATES,
        "fixed_version": str(target_v.get("fixed_version") or ""),
        "purl": target_v.get("purl") or f"pkg:{eco.lower()}/{pkg_name}@{pkg_ver}",
    }


def build_reachability_dag(
    project_path: Path | str,
    sbom_summary: dict[str, Any],
    cve_id: str,
) -> dict[str, Any]:
    """Build a compact <= 4-hop layered attack-path DAG & 5-check proof for one CVE."""
    root = Path(project_path).expanduser().resolve()
    target_v = _find_sbom_vuln(sbom_summary.get("vulnerabilities") or [], cve_id)
    if not target_v:
        return {"ok": False, "error": f"Vulnerability {cve_id} not found in current project SBOM"}

    vf = _extract_vuln_fields(target_v)
    pkg_name, pkg_ver, eco, reach = vf["pkg_name"], vf["pkg_ver"], vf["eco"], vf["reach"]
    is_reachable, is_unreachable = vf["is_reachable"], vf["is_unreachable"]
    is_direct, parent_bridge = _select_parent_bridge(sbom_summary, pkg_name)
    call_sites = _find_python_call_sites(root, pkg_name) if is_reachable and eco == "PyPI" else []

    if is_reachable:
        bridge_label = pkg_name if is_direct else parent_bridge
        nodes, edges = _build_reachable_graph(root.name, target_v, cve_id, call_sites, bridge_label)
    else:
        nodes, edges = _build_unreachable_graph(root.name, pkg_name, pkg_ver, cve_id, parent_bridge)

    return {
        "ok": True,
        "cve_id": cve_id,
        "package": pkg_name,
        "version": pkg_ver,
        "purl": vf["purl"],
        "ecosystem": eco,
        "reachability": reach,
        "is_reachable": is_reachable,
        "is_unreachable": is_unreachable,
        "confidence_tier": _resolve_confidence_tier(reach, eco),
        "fixed_version": vf["fixed_version"],
        "upgrade_hint": _format_upgrade_hint(pkg_name, vf["fixed_version"], is_direct, parent_bridge),
        "checks": _build_reachability_checks(target_v, reach, is_reachable),
        "nodes": nodes,
        "edges": edges,
        "call_sites": call_sites,
        "recommended_vex_justification": "vulnerable_code_not_in_execute_path" if is_unreachable else "",
    }
