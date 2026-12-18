#!/usr/bin/env python3
"""
vex — Native OpenVEX 0.2.0 & Living VEX Validity-Horizon Engine (EU CRA / CISA aligned).

Addresses two 2026 compliance findings:
1. BSI TR-03183-2 prohibits embedding vulnerabilities inside EU CRA SBOMs and requires
   separate machine-readable VEX artifacts (OpenVEX 0.2.0 achieves 100% CISA semantic
   retention vs. 67.3% for CycloneDX-embedded VEX).
2. Living VEX Aging Defense: Every `not_affected` statement embeds a validity horizon
   (`valid_until`, lockfile SHA-256 pin, and KEV/EPSS baseline) and is automatically
   invalidated when lockfiles drift, a CVE enters CISA KEV, EPSS spikes >= 0.10, or
   the statement expires.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Any

OPENVEX_CONTEXT = "https://openvex.dev/ns/v0.2.0"
DEFAULT_VALIDITY_DAYS = 90

# CISA's 5 canonical machine-readable `not_affected` justification values.
CISA_JUSTIFICATIONS = frozenset({
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
})


def lockfile_digest(root: Path, lockfiles: list[str]) -> str:
    """Compute a combined SHA-256 pin across all discovered lockfiles."""
    hasher = hashlib.sha256()
    for rel in sorted(lockfiles):
        p = root / rel
        if p.is_file():
            hasher.update(rel.encode("utf-8"))
            hasher.update(p.read_bytes())
    return hasher.hexdigest()


def build_openvex(
    project_name: str,
    vulnerabilities: list[dict[str, Any]],
    *,
    author: str = "repo-guard",
    artifact_digest: str = "",
    validity_days: int = DEFAULT_VALIDITY_DAYS,
) -> dict[str, Any]:
    """Build a CISA-compliant OpenVEX 0.2.0 document with Living VEX validity horizons."""
    now = datetime.datetime.now(datetime.timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    valid_until = (now + datetime.timedelta(days=validity_days)).strftime("%Y-%m-%dT%H:%M:%SZ")

    statements: list[dict[str, Any]] = []
    for v in vulnerabilities:
        aliases = v.get("aliases") or []
        ids = v.get("ids") or ["UNKNOWN"]
        cve_id = next((a for a in aliases if str(a).upper().startswith("CVE-")), ids[0])
        purl = str(v.get("purl") or f"pkg:generic/{v.get('name', 'unknown')}@{v.get('version', '0')}")
        reach = str(v.get("reachability") or "Potentially Reachable")
        is_kev = bool(v.get("kev"))
        epss = v.get("epss")

        # Only auto-draft `not_affected` for unreachable / test-only non-KEV low-EPSS vulns.
        epss_low = epss is None or float(epss) < 0.01
        if reach in ("Unreachable Dependency", "Test/Dev-Only") and not is_kev and epss_low:
            status = "not_affected"
            justification = "vulnerable_code_not_in_execute_path"
            impact = (
                f"Static reachability classified {v.get('name')}@{v.get('version')} as "
                f"'{reach}' with no production import path (valid until {valid_until})."
            )
            action = ""
        elif reach in ("Reachable Function", "Reachable Dependency", "Reachable by Inclusion"):
            status = "affected"
            justification = ""
            impact = ""
            fix_ver = v.get("fixed_version")
            action = (
                f"Upgrade {v.get('name')} from {v.get('version')} to {fix_ver} or later."
                if fix_ver
                else f"Mitigate or replace {v.get('name')}@{v.get('version')} per advisory {cve_id}."
            )
        else:
            status = "under_investigation"
            justification = ""
            impact = ""
            action = ""

        stmt: dict[str, Any] = {
            "vulnerability": {"name": cve_id, "aliases": [a for a in (list(aliases) + list(ids)) if a != cve_id][:5]},
            "products": [{"@id": purl}],
            "status": status,
            "timestamp": now_iso,
            "x_repo_guard_horizon": {
                "valid_until": valid_until,
                "artifact_sha256": artifact_digest,
                "reachability": reach,
                "kev_at_triage": is_kev,
                "epss_at_triage": epss,
            },
        }
        if justification:
            stmt["justification"] = justification
        if impact:
            stmt["impact_statement"] = impact
        if action:
            stmt["action_statement"] = action
        statements.append(stmt)

    return {
        "@context": OPENVEX_CONTEXT,
        "@id": f"https://repo-guard.local/vex/{project_name}/{uuid.uuid4()}",
        "author": author,
        "timestamp": now_iso,
        "version": 1,
        "statements": statements,
    }


def validate_living_vex(
    vex_doc: dict[str, Any],
    current_vulns: list[dict[str, Any]],
    *,
    current_digest: str = "",
    now: datetime.datetime | None = None,
) -> list[dict[str, Any]]:
    """Detect expired, hash-drifted, KEV-escalated, or EPSS-spiked Living VEX claims."""
    now_dt = now or datetime.datetime.now(datetime.timezone.utc)
    by_id: dict[str, dict[str, Any]] = {}
    for v in current_vulns:
        for cid in [*(v.get("aliases") or ()), *(v.get("ids") or ())]:
            by_id[str(cid).upper()] = v

    alerts: list[dict[str, Any]] = []
    for stmt in vex_doc.get("statements") or ():
        if not isinstance(stmt, dict) or stmt.get("status") != "not_affected":
            continue
        vuln_name = str((stmt.get("vulnerability") or {}).get("name") or "UNKNOWN")
        horizon = stmt.get("x_repo_guard_horizon") or {}
        reasons: list[str] = []

        valid_until_str = str(horizon.get("valid_until") or "")
        if valid_until_str:
            try:
                exp = datetime.datetime.fromisoformat(valid_until_str.replace("Z", "+00:00"))
                if now_dt > exp:
                    reasons.append(f"expired on {valid_until_str}")
            except ValueError:
                pass

        pinned_digest = str(horizon.get("artifact_sha256") or "")
        if pinned_digest and current_digest and pinned_digest != current_digest:
            reasons.append("lockfile SHA-256 changed since triage")

        live = by_id.get(vuln_name.upper())
        if live:
            if live.get("kev") and not horizon.get("kev_at_triage"):
                reasons.append("CVE newly added to CISA KEV")
            old_epss = horizon.get("epss_at_triage")
            new_epss = live.get("epss")
            if isinstance(new_epss, (int, float)) and isinstance(old_epss, (int, float)) and (new_epss - old_epss) >= 0.10:
                reasons.append(f"EPSS spiked {old_epss:.2f} -> {new_epss:.2f}")

        if reasons:
            alerts.append({
                "severity": "high" if any("KEV" in r for r in reasons) else "medium",
                "category": "supply_chain",
                "rule_id": "repo-guard/vex/stale-statement",
                "cwe": "CWE-1395",
                "owasp": "A03:2025 Software Supply Chain Failures",
                "message": f"Living VEX `not_affected` claim for {vuln_name} invalidated ({'; '.join(reasons)})",
                "file": ".ai/vex.openvex.json",
                "line": 0,
                "confidence": 0.96,
                "remediation": "Re-verify reachability and regenerate a fresh OpenVEX document (`repo-guard vex`).",
            })
    return alerts


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `repo-guard vex`."""
    parser = argparse.ArgumentParser(
        prog="repo-guard vex",
        description="Generate CISA-aligned OpenVEX 0.2.0 document with Living VEX validity horizons.",
    )
    parser.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    parser.add_argument("--output", "-o", dest="output_path", default=None, help="Write OpenVEX JSON to path")
    parser.add_argument("--exposure", choices=["internet_facing", "internal", "library", "isolated"], default="internal")
    parser.add_argument("--no-sca", action="store_true", help="Skip live OSV/KEV/EPSS lookup")
    args = parser.parse_args(argv)

    target = Path(args.path).resolve()
    if not target.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return 2

    import reachability
    import sbom
    import sca

    inv = sbom.collect_inventory(target)
    vulns = sca.scan(target).get("vulnerable") or [] if not args.no_sca else []
    summary = inv.to_summary_dict(vulns)
    reachability.enrich_sbom_and_vulns(target, summary, exposure=args.exposure, allow_network=not args.no_sca)
    digest = lockfile_digest(target, inv.lockfiles)
    doc = build_openvex(inv.project_name, summary.get("vulnerabilities") or [], artifact_digest=digest)
    rendered = json.dumps(doc, indent=2) + "\n"

    if args.output_path:
        out = Path(args.output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
        print(f"OpenVEX 0.2.0 written: {out} ({len(doc['statements'])} statement(s))")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
