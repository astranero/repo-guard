#!/usr/bin/env python3
"""
sbom — CycloneDX 1.6 (ECMA-424) & SPDX 2.3 SBOM generator and supply-chain auditor.

Produces deterministic, standards-compliant Software Bills of Materials with
Package URLs (purl), cryptographic hashes, dependency graphs, licenses, and
embedded OSV Vulnerability Disclosure Reports (VDR), plus NTIA SBOM quality
scoring and offline supply-chain hygiene / anti-slopsquatting checks.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sarif_reporter import DEFAULT_TOOL_NAME, get_tool_version
from sbom_parsers import SbomComponent, make_purl, parse_all_ecosystems

CYCLONEDX_SCHEMA = "http://cyclonedx.org/schema/bom-1.6.schema.json"
CYCLONEDX_SPEC_VERSION = "1.6"
SPDX_VERSION = "SPDX-2.3"

# High-value packages frequently targeted by typosquatting / AI slopsquatting.
_POPULAR_PYPI = frozenset({
    "requests", "urllib3", "numpy", "pandas", "scipy", "matplotlib", "scikit-learn",
    "torch", "tensorflow", "transformers", "fastapi", "flask", "django", "pydantic",
    "sqlalchemy", "pytest", "click", "typer", "httpx", "aiohttp", "beautifulsoup4",
    "pillow", "cryptography", "pyyaml", "boto3", "openai", "anthropic", "langchain",
    "uvicorn", "gunicorn", "celery", "redis", "psycopg2", "pymongo", "jinja2",
    "colorama", "setuptools", "wheel", "paramiko", "pyjwt", "alembic", "starlette",
})
_POPULAR_NPM = frozenset({
    "react", "react-dom", "next", "express", "lodash", "axios", "typescript", "vite",
    "webpack", "eslint", "prettier", "tailwindcss", "zod", "prisma", "mongoose",
    "jsonwebtoken", "bcrypt", "dotenv", "chalk", "commander", "yargs", "moment",
    "dayjs", "uuid", "cors", "helmet", "socket.io", "graphql", "apollo-server",
    "svelte", "vue", "angular", "rxjs", "playwright", "vitest", "jest", "esbuild",
})
# Legitimate ecosystem packages that are 1 edit away from a popular package name.
_KNOWN_SAFE_NEIGHBORS = frozenset({
    "urllib", "urllib2", "urllib5", "pyjwt", "pyyaml", "pillow-simd", "clickhouse",
    "pytest-cov", "flask-cors", "cors-anywhere", "types", "tslib", "esbuild-wasm",
    "lodash-es", "react-is", "vue-router", "next-auth", "zod-to-json-schema",
    "httpx-ws", "anyio", "rich", "idna", "certifi", "h11", "httpcore", "sniffio",
})
_COPYLEFT_PREFIXES = ("GPL", "AGPL", "LGPL", "SSPL", "EUPL", "CPAL")


@dataclass
class SbomInventory:
    """Normalized repository software inventory across all discovered ecosystems."""

    project_name: str
    project_version: str
    project_licenses: list[str] = field(default_factory=list)
    components: list[SbomComponent] = field(default_factory=list)
    unpinned: list[str] = field(default_factory=list)
    manifests: list[str] = field(default_factory=list)
    lockfiles: list[str] = field(default_factory=list)
    missing_lockfiles: list[str] = field(default_factory=list)

    def ecosystems(self) -> dict[str, int]:
        """Return component counts keyed by ecosystem name."""
        counts: dict[str, int] = {}
        for comp in self.components:
            counts[comp.ecosystem] = counts.get(comp.ecosystem, 0) + 1
        return dict(sorted(counts.items()))

    def to_summary_dict(self, vulns: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Build a compact JSON-serializable summary for CLI JSON and HTML dashboard."""
        quality = score_sbom_quality(self, vulns)
        return {
            "project_name": self.project_name,
            "project_version": self.project_version,
            "project_licenses": list(self.project_licenses),
            "manifests": list(self.manifests),
            "lockfiles": list(self.lockfiles),
            "missing_lockfiles": list(self.missing_lockfiles),
            "unpinned": list(self.unpinned),
            "ecosystems": self.ecosystems(),
            "quality": quality,
            "components": [c.to_dict() for c in self.components],
            "vulnerabilities": list(vulns or []),
        }


def collect_inventory(root: Path | str) -> SbomInventory:
    """Discover and normalize all software components for `root`."""
    parsed = parse_all_ecosystems(Path(root))
    proj = parsed["project"]
    return SbomInventory(
        project_name=proj["name"],
        project_version=proj["version"],
        project_licenses=list(proj.get("licenses") or []),
        components=parsed["components"],
        unpinned=parsed["unpinned"],
        manifests=parsed["manifests"],
        lockfiles=parsed["lockfiles"],
        missing_lockfiles=parsed["missing_lockfiles"],
    )


def _cdx_license_entries(licenses: list[str]) -> list[dict[str, Any]]:
    """Format SPDX license strings into CycloneDX 1.6 `licenses` array items."""
    out: list[dict[str, Any]] = []
    for lic in licenses:
        clean = lic.strip()
        if not clean:
            continue
        if any(op in clean for op in (" AND ", " OR ", " WITH ")):
            out.append({"expression": clean})
        else:
            out.append({"license": {"id": clean}})
    return out


def _cdx_component(comp: SbomComponent, *, eu_cra: bool = False) -> dict[str, Any]:
    """Serialize one `SbomComponent` into a CycloneDX 1.6 component object."""
    props = [
        {"name": "repo-guard:ecosystem", "value": comp.ecosystem},
        {"name": "repo-guard:manifest", "value": comp.manifest},
        {"name": "repo-guard:direct", "value": str(comp.direct).lower()},
        {"name": "repo-guard:pinned", "value": str(comp.pinned).lower()},
    ]
    if eu_cra:
        props.extend([
            {"name": "bsi:component:filename", "value": f"{comp.name}-{comp.version}"},
            {"name": "bsi:component:executable", "value": "false"},
            {"name": "bsi:component:archive", "value": "true"},
            {"name": "bsi:component:structured", "value": "true"},
        ])
    entry: dict[str, Any] = {
        "type": "library",
        "bom-ref": comp.bom_ref,
        "name": comp.name,
        "version": comp.version,
        "purl": comp.purl,
        "scope": "optional" if comp.dev else "required",
        "properties": props,
    }
    if comp.hashes:
        entry["hashes"] = list(comp.hashes)
    if comp.licenses:
        entry["licenses"] = _cdx_license_entries(comp.licenses)
    return entry


def _cdx_vulnerabilities(
    vulns: list[dict[str, Any]],
    bom_refs_by_key: dict[tuple[str, str, str], str],
) -> list[dict[str, Any]]:
    """Build CycloneDX 1.6 VDR `vulnerabilities` objects from SCA records."""
    cdx_vulns: list[dict[str, Any]] = []
    for v in vulns:
        eco = str(v.get("ecosystem") or "")
        name = str(v.get("name") or "")
        ver = str(v.get("version") or "")
        ref = bom_refs_by_key.get((eco, name, ver)) or make_purl(eco, name, ver)
        sev = str(v.get("severity") or "medium").lower()
        sev_cdx = "critical" if sev == "critical" else (sev if sev in ("high", "medium", "low") else "medium")
        primary_id = (v.get("ids") or ["UNKNOWN"])[0]
        rating: dict[str, Any] = {"severity": sev_cdx, "method": "CVSSv31"}
        if isinstance(v.get("cvss_score"), (int, float)):
            rating["score"] = float(v["cvss_score"])
        item: dict[str, Any] = {
            "id": primary_id,
            "source": {"name": "OSV", "url": v.get("url") or f"https://osv.dev/vulnerability/{primary_id}"},
            "ratings": [rating],
            "description": v.get("summary") or f"Known vulnerability in {name} {ver} ({eco}).",
            "affects": [{"ref": ref}],
        }
        aliases = [a for a in (v.get("aliases") or []) if a != primary_id]
        if aliases:
            item["references"] = [{"id": alias, "source": {"name": "CVE/Alias"}} for alias in aliases[:5]]
        if v.get("fixed_version"):
            item["recommendation"] = f"Upgrade {name} to {v['fixed_version']} or later."
        cdx_vulns.append(item)
    return cdx_vulns


def build_cyclonedx(
    inventory: SbomInventory,
    vulnerabilities: list[dict[str, Any]] | None = None,
    *,
    tool_version: str | None = None,
    profile: str = "standard",
) -> dict[str, Any]:
    """Generate a CycloneDX 1.6 (ECMA-424) JSON document (`standard` or BSI `eu-cra` profile)."""
    eu_cra = profile == "eu-cra"
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    root_ref = f"pkg:generic/{re.sub(r'[^A-Za-z0-9._-]+', '-', inventory.project_name)}@{inventory.project_version}"
    root_comp: dict[str, Any] = {
        "type": "application",
        "bom-ref": root_ref,
        "name": inventory.project_name,
        "version": inventory.project_version,
    }
    if inventory.project_licenses:
        root_comp["licenses"] = _cdx_license_entries(inventory.project_licenses)

    bom_refs_by_key = {(c.ecosystem, c.name, c.version): c.bom_ref for c in inventory.components}
    direct_refs = [c.bom_ref for c in inventory.components if c.direct]
    dep_graph: list[dict[str, Any]] = [{"ref": root_ref, "dependsOn": sorted(set(direct_refs))}]
    for comp in inventory.components:
        if comp.dependencies:
            dep_graph.append({"ref": comp.bom_ref, "dependsOn": sorted(set(comp.dependencies))})

    meta: dict[str, Any] = {
        "timestamp": now,
        "tools": {
            "components": [{
                "type": "application",
                "name": DEFAULT_TOOL_NAME,
                "version": tool_version or get_tool_version(),
            }]
        },
        "component": root_comp,
    }
    if eu_cra:
        meta["properties"] = [{"name": "bsi:tr-03183-2:profile", "value": "2.1.0"}]

    doc: dict[str, Any] = {
        "$schema": CYCLONEDX_SCHEMA,
        "bomFormat": "CycloneDX",
        "specVersion": CYCLONEDX_SPEC_VERSION,
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": meta,
        "components": [_cdx_component(c, eu_cra=eu_cra) for c in inventory.components],
        "dependencies": dep_graph,
    }
    # BSI TR-03183-2 prohibits embedding vulnerabilities inside EU CRA SBOM files;
    # emit separate OpenVEX 0.2.0 artifacts instead when `eu-cra` profile is active.
    if vulnerabilities and not eu_cra:
        doc["vulnerabilities"] = _cdx_vulnerabilities(vulnerabilities, bom_refs_by_key)
    return doc


def _spdx_id(prefix: str, text: str, idx: int) -> str:
    """Create a valid SPDXRef identifier containing only `[A-Za-z0-9.-]`."""
    clean = re.sub(r"[^A-Za-z0-9.-]+", "-", text).strip("-") or "pkg"
    return f"SPDXRef-{prefix}-{clean}-{idx}"


def build_spdx(
    inventory: SbomInventory,
    *,
    tool_version: str | None = None,
) -> dict[str, Any]:
    """Generate an SPDX 2.3 JSON document from an inventory."""
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    root_spdx_id = "SPDXRef-RootApplication"
    packages: list[dict[str, Any]] = [{
        "SPDXID": root_spdx_id,
        "name": inventory.project_name,
        "versionInfo": inventory.project_version,
        "downloadLocation": "NOASSERTION",
        "filesAnalyzed": False,
        "licenseDeclared": " AND ".join(inventory.project_licenses) if inventory.project_licenses else "NOASSERTION",
    }]
    relationships: list[dict[str, str]] = [
        {"spdxElementId": "SPDXRef-DOCUMENT", "relationshipType": "DESCRIBES", "relatedSpdxElement": root_spdx_id}
    ]
    for idx, comp in enumerate(inventory.components, start=1):
        pkg_id = _spdx_id(comp.ecosystem, f"{comp.name}-{comp.version}", idx)
        pkg_obj: dict[str, Any] = {
            "SPDXID": pkg_id,
            "name": comp.name,
            "versionInfo": comp.version,
            "downloadLocation": "NOASSERTION",
            "filesAnalyzed": False,
            "licenseDeclared": " AND ".join(comp.licenses) if comp.licenses else "NOASSERTION",
            "externalRefs": [{
                "referenceCategory": "PACKAGE-MANAGER",
                "referenceType": "purl",
                "referenceLocator": comp.purl,
            }],
        }
        if comp.hashes:
            pkg_obj["checksums"] = [
                {"algorithm": h["alg"].replace("-", ""), "checksumValue": h["content"]}
                for h in comp.hashes
            ]
        packages.append(pkg_obj)
        if comp.direct:
            relationships.append({
                "spdxElementId": root_spdx_id,
                "relationshipType": "DEPENDS_ON",
                "relatedSpdxElement": pkg_id,
            })

    return {
        "spdxVersion": SPDX_VERSION,
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"{inventory.project_name}-sbom",
        "documentNamespace": f"https://repo-guard.local/spdx/{inventory.project_name}/{uuid.uuid4()}",
        "creationInfo": {
            "created": now,
            "creators": [f"Tool: {DEFAULT_TOOL_NAME}-{tool_version or get_tool_version()}"],
        },
        "packages": packages,
        "relationships": relationships,
    }


def _grade(score: float) -> str:
    """Convert a 0-100 score into an A-F letter grade."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 55:
        return "D"
    return "F"


def score_sbom_quality(
    inventory: SbomInventory,
    vulns: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute an NTIA / CycloneDX SBOM completeness & supply-chain quality score."""
    total = len(inventory.components)
    if total == 0:
        return {
            "score": None,
            "grade": "N/A",
            "total_components": 0,
            "direct_components": 0,
            "hashed_components": 0,
            "licensed_components": 0,
            "pinned_components": 0,
            "vuln_count": len(vulns or []),
            "breakdown": {},
        }
    versioned = sum(1 for c in inventory.components if bool(c.version))
    purled = sum(1 for c in inventory.components if bool(c.purl))
    hashed = sum(1 for c in inventory.components if bool(c.hashes))
    licensed = sum(1 for c in inventory.components if bool(c.licenses))
    pinned = sum(1 for c in inventory.components if c.pinned)
    direct = sum(1 for c in inventory.components if c.direct)
    with_edges = sum(1 for c in inventory.components if bool(c.dependencies))

    ver_pct = versioned / total * 100.0
    purl_pct = purled / total * 100.0
    hash_pct = hashed / total * 100.0
    pin_pct = pinned / total * 100.0
    lic_pct = licensed / total * 100.0
    graph_pct = 100.0 if (with_edges > 0 or direct > 0) else 40.0
    lock_penalty = min(20.0, len(inventory.missing_lockfiles) * 10.0)
    vuln_penalty = min(30.0, len(vulns or []) * 10.0)

    raw = (
        0.25 * ver_pct
        + 0.15 * purl_pct
        + 0.25 * hash_pct
        + 0.20 * pin_pct
        + 0.10 * graph_pct
        + 0.05 * lic_pct
        - lock_penalty
        - vuln_penalty
    )
    final = round(max(0.0, min(100.0, raw)), 1)
    return {
        "score": final,
        "grade": _grade(final),
        "total_components": total,
        "direct_components": direct,
        "hashed_components": hashed,
        "licensed_components": licensed,
        "pinned_components": pinned,
        "vuln_count": len(vulns or []),
        "breakdown": {
            "version_pct": round(ver_pct, 1),
            "purl_pct": round(purl_pct, 1),
            "hash_pct": round(hash_pct, 1),
            "pin_pct": round(pin_pct, 1),
            "license_pct": round(lic_pct, 1),
            "graph_pct": round(graph_pct, 1),
        },
    }


def _edit_distance_one(a: str, b: str) -> bool:
    """Return True if strings `a` and `b` differ by exactly one character edit or swap."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diffs = [i for i, (ca, cb) in enumerate(zip(a, b)) if ca != cb]
        if len(diffs) == 1:
            return True
        if len(diffs) == 2 and diffs[1] == diffs[0] + 1:
            i, j = diffs
            return a[i] == b[j] and a[j] == b[i]
        return False
    shorter, longer = (a, b) if len(a) < len(b) else (b, a)
    i = j = mismatches = 0
    while i < len(shorter) and j < len(longer):
        if shorter[i] == longer[j]:
            i += 1
            j += 1
        else:
            mismatches += 1
            if mismatches > 1:
                return False
            j += 1
    return True


def find_typosquat_match(ecosystem: str, name: str) -> str | None:
    """Return the popular package name if `name` looks like a 1-edit typosquat, else None."""
    norm = re.sub(r"[-_.]+", "-", name.strip().lower())
    if len(norm) < 5 or norm in _KNOWN_SAFE_NEIGHBORS:
        return None
    pool = _POPULAR_PYPI if ecosystem == "PyPI" else (_POPULAR_NPM if ecosystem == "npm" else frozenset())
    if not pool or norm in pool:
        return None
    for popular in pool:
        if _edit_distance_one(norm, popular):
            return popular
    return None


def audit_supply_chain(inventory: SbomInventory, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Run offline supply-chain hygiene, anti-slopsquatting, and license-policy checks."""
    findings: list[dict[str, Any]] = []
    scfg = (cfg or {}).get("sbom") or {}
    denied = {lic.upper() for lic in (scfg.get("denied_licenses") or [])}
    flag_copyleft = bool(scfg.get("flag_copyleft", False))

    for manifest in inventory.missing_lockfiles:
        findings.append({
            "severity": "medium",
            "category": "supply_chain",
            "rule_id": "repo-guard/supply-chain/missing-lockfile",
            "cwe": "CWE-829",
            "owasp": "A03:2025 Software Supply Chain Failures",
            "message": f"Manifest '{manifest}' has dependencies without a committed lockfile — builds are non-reproducible",
            "file": manifest,
            "line": 0,
            "confidence": 0.90,
            "remediation": "Generate and commit a lockfile (uv.lock, package-lock.json, pnpm-lock.yaml, or Cargo.lock) with integrity hashes.",
        })

    for comp in inventory.components:
        suspect = find_typosquat_match(comp.ecosystem, comp.name)
        if suspect:
            findings.append({
                "severity": "high",
                "category": "supply_chain",
                "rule_id": "repo-guard/supply-chain/slopsquatting",
                "cwe": "CWE-829",
                "owasp": "A03:2025 Software Supply Chain Failures",
                "message": (
                    f"Potential slopsquatting/typosquatting package '{comp.name}' ({comp.ecosystem}) "
                    f"— 1 edit from popular package '{suspect}'"
                ),
                "file": comp.manifest,
                "line": 0,
                "confidence": 0.85,
                "remediation": f"Verify '{comp.name}' is intentional and legitimate; if hallucinated, replace with '{suspect}'.",
            })
        for lic in comp.licenses:
            up = lic.upper()
            if up in denied or (flag_copyleft and up.startswith(_COPYLEFT_PREFIXES)):
                findings.append({
                    "severity": "medium",
                    "category": "license",
                    "rule_id": "repo-guard/sbom/license-policy",
                    "cwe": "CWE-1357",
                    "owasp": "A03:2025 Software Supply Chain Failures",
                    "message": f"Dependency '{comp.name}@{comp.version}' uses restricted license '{lic}'",
                    "file": comp.manifest,
                    "line": 0,
                    "confidence": 0.95,
                    "remediation": "Review legal compatibility or replace with a permissively licensed alternative (MIT/Apache-2.0/BSD).",
                })
    return findings


def _format_text_summary(inventory: SbomInventory, vulns: list[dict[str, Any]]) -> str:
    """Format a concise terminal SBOM summary."""
    q = score_sbom_quality(inventory, vulns)
    ecos = ", ".join(f"{k}: {v}" for k, v in inventory.ecosystems().items()) or "none"
    lines = [
        f"=== repo-guard SBOM — {inventory.project_name} ({inventory.project_version}) ===",
        f"Components   : {q['total_components']} total ({q['direct_components']} direct, {q['hashed_components']} hashed)",
        f"Ecosystems   : {ecos}",
        f"Manifests    : {', '.join(inventory.manifests) or 'none'}",
        f"SBOM Quality : {q['score'] if q['score'] is not None else 'n/a'}/100 (grade {q['grade']})",
        f"Known Vulns  : {len(vulns)}",
    ]
    if inventory.missing_lockfiles:
        lines.append(f"Missing Lock : {', '.join(inventory.missing_lockfiles)}")
    if inventory.unpinned:
        lines.append(f"Unpinned     : {len(inventory.unpinned)} spec(s)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `repo-guard sbom`."""
    parser = argparse.ArgumentParser(
        prog="repo-guard sbom",
        description="Generate CycloneDX 1.6 or SPDX 2.3 SBOM and audit software supply chain.",
    )
    parser.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--format", dest="sbom_format", choices=["cyclonedx", "spdx", "text"], default="cyclonedx")
    parser.add_argument("--profile", choices=["standard", "eu-cra"], default="standard", help="Compliance profile (eu-cra enforces BSI TR-03183-2)")
    parser.add_argument("--output", "-o", dest="output_path", default=None, help="Write SBOM file to path")
    parser.add_argument("--no-sca", action="store_true", help="Skip live OSV vulnerability enrichment")
    args = parser.parse_args(argv)

    target = Path(args.dir_path or args.path or ".").resolve()
    if not target.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return 2

    inventory = collect_inventory(target)
    vulns: list[dict[str, Any]] = []
    if not args.no_sca and inventory.components and args.profile != "eu-cra":
        import sca as _sca
        sca_res = _sca.scan(target)
        vulns = sca_res.get("vulnerable") or []

    if args.sbom_format == "text":
        output = _format_text_summary(inventory, vulns)
    elif args.sbom_format == "spdx":
        output = json.dumps(build_spdx(inventory), indent=2)
    else:
        output = json.dumps(build_cyclonedx(inventory, vulnerabilities=vulns, profile=args.profile), indent=2)

    if args.output_path:
        out_path = Path(args.output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n", encoding="utf-8")
        print(f"SBOM written ({args.sbom_format}): {out_path} ({len(inventory.components)} components)")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
