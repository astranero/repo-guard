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


_NOT_AFFECTED_REACH = frozenset({"Unreachable Dependency", "Test/Dev-Only"})
_AFFECTED_REACH = frozenset({"Reachable Function", "Reachable Dependency", "Reachable by Inclusion"})


def _primary_vuln_id(aliases: list[Any], ids: list[Any]) -> str:
    """Select the first CVE alias when present, otherwise the primary advisory ID."""
    for alias in aliases:
        if str(alias).upper().startswith("CVE-"):
            return alias
    return ids[0]


def _classify_vex_disposition(
    vuln: dict[str, Any],
    cve_id: str,
    reach: str,
    valid_until: str,
) -> tuple[str, str, str, str, str]:
    """Determine `(status, justification, impact, action, verdict)` using conservative 4-verdict rules."""
    import reachability_verdicts as rv

    verdict = rv.verdict_from_vuln(vuln)
    if verdict == rv.VERDICT_UNREACHABLE and rv.allows_auto_vex_not_affected(vuln):
        impact = (
            f"Static reachability classified {vuln.get('name')}@{vuln.get('version')} as "
            f"'{reach}' (verdict={verdict}) with no production call path (valid until {valid_until})."
        )
        return "not_affected", "vulnerable_code_not_in_execute_path", impact, "", verdict
    if verdict == rv.VERDICT_REACHABLE or reach in _AFFECTED_REACH:
        fix_ver = vuln.get("fixed_version")
        if fix_ver:
            action = f"Upgrade {vuln.get('name')} from {vuln.get('version')} to {fix_ver} or later."
        else:
            action = f"Mitigate or replace {vuln.get('name')}@{vuln.get('version')} per advisory {cve_id}."
        return "affected", "", "", action, verdict
    return "under_investigation", "", "", "", verdict


def _build_vex_statement(
    vuln: dict[str, Any],
    now_iso: str,
    valid_until: str,
    artifact_digest: str,
) -> dict[str, Any]:
    """Build one OpenVEX 0.2.0 statement with Living VEX validity horizon metadata."""
    aliases = vuln.get("aliases") or []
    ids = vuln.get("ids") or ["UNKNOWN"]
    cve_id = _primary_vuln_id(aliases, ids)
    default_purl = f"pkg:generic/{vuln.get('name', 'unknown')}@{vuln.get('version', '0')}"
    purl = str(vuln.get("purl") or default_purl)
    reach = str(vuln.get("reachability") or "Potentially Reachable")
    status, justification, impact, action, verdict = _classify_vex_disposition(vuln, cve_id, reach, valid_until)
    other_ids = [a for a in (list(aliases) + list(ids)) if a != cve_id][:5]
    stmt: dict[str, Any] = {
        "vulnerability": {"name": cve_id, "aliases": other_ids},
        "products": [{"@id": purl}],
        "status": status,
        "timestamp": now_iso,
        "x_repo_guard_horizon": {
            "valid_until": valid_until,
            "artifact_sha256": artifact_digest,
            "reachability": reach,
            "verdict": verdict,
            "kev_at_triage": bool(vuln.get("kev")),
            "epss_at_triage": vuln.get("epss"),
        },
    }
    optional_fields = (
        ("justification", justification),
        ("impact_statement", impact),
        ("action_statement", action),
    )
    for key, value in optional_fields:
        if value:
            stmt[key] = value
    return stmt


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
    statements = [_build_vex_statement(v, now_iso, valid_until, artifact_digest) for v in vulnerabilities]
    return {
        "@context": OPENVEX_CONTEXT,
        "@id": f"https://repo-guard.local/vex/{project_name}/{uuid.uuid4()}",
        "author": author,
        "timestamp": now_iso,
        "version": 1,
        "statements": statements,
    }


def _index_vulns_by_id(vulns: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Index live vulnerability records by uppercase alias and primary ID."""
    by_id: dict[str, dict[str, Any]] = {}
    for vuln in vulns:
        for cid in (*(vuln.get("aliases") or ()), *(vuln.get("ids") or ())):
            by_id[str(cid).upper()] = vuln
    return by_id


def _check_horizon_expiry(horizon: dict[str, Any], now_dt: datetime.datetime) -> str | None:
    """Return an expiration reason if the statement's `valid_until` has passed."""
    valid_until_str = str(horizon.get("valid_until") or "")
    if not valid_until_str:
        return None
    try:
        exp = datetime.datetime.fromisoformat(valid_until_str.replace("Z", "+00:00"))
    except ValueError:
        return None
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=datetime.timezone.utc)
    cmp_now = now_dt.replace(tzinfo=datetime.timezone.utc) if now_dt.tzinfo is None else now_dt
    return f"expired on {valid_until_str}" if cmp_now > exp else None


def _check_live_escalation(horizon: dict[str, Any], live: dict[str, Any] | None) -> list[str]:
    """Return KEV or EPSS escalation reasons comparing live signals to triage baseline."""
    if not live:
        return []
    reasons: list[str] = []
    if live.get("kev") and not horizon.get("kev_at_triage"):
        reasons.append("CVE newly added to CISA KEV")
    old_epss = horizon.get("epss_at_triage")
    new_epss = live.get("epss")
    if isinstance(new_epss, (int, float)):
        base_epss = float(old_epss) if isinstance(old_epss, (int, float)) else 0.0
        if (float(new_epss) - base_epss) >= 0.10:
            reasons.append(f"EPSS spiked {base_epss:.2f} -> {float(new_epss):.2f}")
    return reasons


def _statement_invalidation_reasons(
    stmt: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    current_digest: str,
    now_dt: datetime.datetime,
) -> tuple[str, list[str]]:
    """Evaluate expiry, digest drift, and threat escalations for one `not_affected` claim."""
    vuln_name = str((stmt.get("vulnerability") or {}).get("name") or "UNKNOWN")
    horizon = stmt.get("x_repo_guard_horizon") or {}
    reasons: list[str] = []
    expired = _check_horizon_expiry(horizon, now_dt)
    if expired:
        reasons.append(expired)
    pinned_digest = str(horizon.get("artifact_sha256") or "")
    if pinned_digest and current_digest and pinned_digest != current_digest:
        reasons.append("lockfile SHA-256 changed since triage")
    reasons.extend(_check_live_escalation(horizon, by_id.get(vuln_name.upper())))
    return vuln_name, reasons


def _stale_vex_alert(vuln_name: str, reasons: list[str]) -> dict[str, Any]:
    """Build a standardized finding payload for an invalidated Living VEX claim."""
    return {
        "severity": "high" if any("KEV" in r for r in reasons) else "medium",
        "category": "supply_chain",
        "rule_id": "repo-guard/vex/stale-statement",
        "cwe": "CWE-1395",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "message": f"Living VEX `not_affected` claim for {vuln_name} invalidated ({'; '.join(reasons)})",
        "file": ".repo-guard/vex.openvex.json",
        "line": 0,
        "confidence": 0.96,
        "remediation": "Re-verify reachability and regenerate a fresh OpenVEX document (`repo-guard vex`).",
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
    by_id = _index_vulns_by_id(current_vulns)
    alerts: list[dict[str, Any]] = []
    for stmt in vex_doc.get("statements") or ():
        if not isinstance(stmt, dict) or stmt.get("status") != "not_affected":
            continue
        vuln_name, reasons = _statement_invalidation_reasons(stmt, by_id, current_digest, now_dt)
        if reasons:
            alerts.append(_stale_vex_alert(vuln_name, reasons))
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
    import transitive_reachability

    inv = sbom.collect_inventory(target)
    vulns = sca.scan(target).get("vulnerable") or [] if not args.no_sca else []
    summary = inv.to_summary_dict(vulns)
    reachability.enrich_sbom_and_vulns(target, summary, exposure=args.exposure, allow_network=not args.no_sca)
    if vulns:
        trans = transitive_reachability.analyze_transitive_reachability(target, vulns)
        by_pkg = {str(r.get("package", "")).lower(): r for r in trans.get("results", [])}
        for vuln in summary.get("vulnerabilities") or []:
            if match := by_pkg.get(str(vuln.get("name", "")).lower()):
                vuln.update({
                    "verdict": match.get("verdict"),
                    "transitive_reachable": bool(match.get("reachable")),
                    "dynamic_blocker_count": int(match.get("dynamic_blocker_count", 0)),
                    "auto_vex_not_affected": bool(match.get("auto_vex_not_affected")),
                    "native_hits": list(match.get("native_hits", []))[:5],
                })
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
