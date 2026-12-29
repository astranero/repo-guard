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
from sbom_audit import audit_supply_chain, find_typosquat_match, score_sbom_quality
from sbom_parsers import SbomComponent, make_purl, parse_all_ecosystems

CYCLONEDX_SCHEMA = "http://cyclonedx.org/schema/bom-1.6.schema.json"
CYCLONEDX_SPEC_VERSION = "1.6"
SPDX_VERSION = "SPDX-2.3"

__all__ = [
    "CYCLONEDX_SCHEMA",
    "CYCLONEDX_SPEC_VERSION",
    "SPDX_VERSION",
    "SbomComponent",
    "SbomInventory",
    "audit_supply_chain",
    "build_cyclonedx",
    "build_spdx",
    "collect_inventory",
    "find_typosquat_match",
    "main",
    "score_sbom_quality",
]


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


_ECO_ARCHIVE_EXT: dict[str, str] = {
    "pypi": ".whl", "npm": ".tgz", "crates.io": ".crate",
    "maven": ".jar", "go": ".zip", "rubygems": ".gem", "nuget": ".nupkg",
}


_KNOWN_ARTIFACT_EXTS = frozenset({
    ".whl", ".tgz", ".tar.gz", ".zip", ".crate", ".jar", ".gem", ".nupkg", ".exe", ".dll", ".so", ".dylib", ".bin",
})


def _bsi_component_filename(comp: SbomComponent) -> str:
    """Derive a BSI TR-03183-2 artifact filename without confusing dotted package names for extensions."""
    low = comp.name.lower()
    if Path(low).suffix in _KNOWN_ARTIFACT_EXTS or low.endswith(".tar.gz"):
        return comp.name
    ext = _ECO_ARCHIVE_EXT.get(comp.ecosystem.lower(), "")
    return f"{comp.name}-{comp.version}{ext}"


def _cdx_component(comp: SbomComponent, *, eu_cra: bool = False) -> dict[str, Any]:
    """Serialize one `SbomComponent` into a CycloneDX 1.6 component object."""
    props = [
        {"name": "repo-guard:ecosystem", "value": comp.ecosystem},
        {"name": "repo-guard:manifest", "value": comp.manifest},
        {"name": "repo-guard:direct", "value": str(comp.direct).lower()},
        {"name": "repo-guard:pinned", "value": str(comp.pinned).lower()},
    ]
    if eu_cra:
        import compliance_v4

        fname = _bsi_component_filename(comp)
        flags = compliance_v4.classify_bsi_artifact_flags(fname)
        props.extend([
            {"name": "bsi:component:filename", "value": fname},
            {"name": "bsi:component:executable", "value": str(flags["executable"]).lower()},
            {"name": "bsi:component:archive", "value": str(flags["archive"]).lower()},
            {"name": "bsi:component:structured", "value": str(flags["structured"]).lower()},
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
    if comp.download_url:
        entry["externalReferences"] = [{"type": "distribution", "url": comp.download_url}]
    return entry


_CDX_SEVERITIES = frozenset({"critical", "high", "medium", "low"})


def _cdx_vuln_rating(v: dict[str, Any]) -> dict[str, Any]:
    """Build a CycloneDX 1.6 CVSSv31 rating entry from an SCA vulnerability record."""
    sev = str(v.get("severity") or "medium").lower()
    sev_cdx = sev if sev in _CDX_SEVERITIES else "medium"
    rating: dict[str, Any] = {"severity": sev_cdx, "method": "CVSSv31"}
    if isinstance(v.get("cvss_score"), (int, float)):
        rating["score"] = float(v["cvss_score"])
    return rating


def _cdx_vuln_target(
    v: dict[str, Any],
    bom_refs_by_key: dict[tuple[str, str, str], str],
) -> tuple[str, str, str, str]:
    """Resolve `(eco, name, ver, bom_ref)` for a CycloneDX VDR vulnerability record."""
    eco = str(v.get("ecosystem") or "")
    name = str(v.get("name") or "")
    ver = str(v.get("version") or "")
    ref = bom_refs_by_key.get((eco, name, ver)) or make_purl(eco, name, ver)
    return eco, name, ver, ref


def _cdx_vuln_references(v: dict[str, Any], primary_id: str) -> list[dict[str, Any]]:
    """Build up to five CycloneDX alias reference objects excluding `primary_id`."""
    aliases = [a for a in (v.get("aliases") or []) if a != primary_id]
    return [{"id": alias, "source": {"name": "CVE/Alias"}} for alias in aliases[:5]]


def _cdx_vuln_entry(
    v: dict[str, Any],
    bom_refs_by_key: dict[tuple[str, str, str], str],
) -> dict[str, Any]:
    """Serialize one SCA vulnerability record into a CycloneDX 1.6 VDR object."""
    eco, name, ver, ref = _cdx_vuln_target(v, bom_refs_by_key)
    primary_id = (v.get("ids") or ["UNKNOWN"])[0]
    url = v.get("url") or f"https://osv.dev/vulnerability/{primary_id}"
    desc = v.get("summary") or f"Known vulnerability in {name} {ver} ({eco})."
    item: dict[str, Any] = {
        "id": primary_id,
        "source": {"name": "OSV", "url": url},
        "ratings": [_cdx_vuln_rating(v)],
        "description": desc,
        "affects": [{"ref": ref}],
    }
    refs = _cdx_vuln_references(v, primary_id)
    if refs:
        item["references"] = refs
    if v.get("fixed_version"):
        item["recommendation"] = f"Upgrade {name} to {v['fixed_version']} or later."
    return item


def _cdx_vulnerabilities(
    vulns: list[dict[str, Any]],
    bom_refs_by_key: dict[tuple[str, str, str], str],
) -> list[dict[str, Any]]:
    """Build CycloneDX 1.6 VDR `vulnerabilities` objects from SCA records."""
    return [_cdx_vuln_entry(v, bom_refs_by_key) for v in vulns]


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
        import sbom_bridges
        meta["properties"] = [
            {"name": "bsi:tr-03183-2:profile", "value": "2.1.0"},
            {"name": "repo-guard:legal_note", "value": sbom_bridges.CRA_LEGAL_DISCLAIMER},
        ]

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


def _render_sbom_output(args: argparse.Namespace, inventory: SbomInventory, vulns: list[dict[str, Any]]) -> str:
    """Serialize inventory in the selected CLI format (`text`, `spdx`, or `cyclonedx`)."""
    if args.sbom_format == "text":
        return _format_text_summary(inventory, vulns)
    if args.sbom_format == "spdx":
        return json.dumps(build_spdx(inventory), indent=2)
    return json.dumps(build_cyclonedx(inventory, vulnerabilities=vulns, profile=args.profile), indent=2)


def _build_sbom_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repo-guard sbom",
        description="Generate CycloneDX 1.6 or SPDX 2.3 SBOM and audit software supply chain.",
    )
    parser.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--format", dest="sbom_format", choices=["cyclonedx", "spdx", "text"], default="cyclonedx")
    parser.add_argument("--profile", choices=["standard", "eu-cra"], default="standard", help="Compliance profile (eu-cra enforces BSI TR-03183-2)")
    parser.add_argument("--engine", choices=["auto", "syft", "cdxgen", "builtin"], default="builtin", help="SBOM engine (auto|syft|cdxgen|builtin)")
    parser.add_argument("--image", default="", help="Optional OCI container image ref or .tar for syft")
    parser.add_argument("--artifact", default="", help="Optional deployable build artifact for SHA-512 & BSI properties")
    parser.add_argument("--validate", action="store_true", help="Validate generated SBOM with BSI/CRA & optional sbomqs/cyclonedx")
    parser.add_argument("--push-dtrack", action="store_true", help="Upload CycloneDX SBOM to OWASP Dependency-Track (uses REPO_GUARD_DTRACK_URL/API_KEY)")
    parser.add_argument("--output", "-o", dest="output_path", default=None, help="Write SBOM file to path")
    parser.add_argument("--no-sca", action="store_true", help="Skip live OSV vulnerability enrichment")
    return parser


def _emit_sbom_cli(args: argparse.Namespace, output: str, comp_count: int, val_report: dict[str, Any] | None) -> None:
    if args.output_path:
        out_path = Path(args.output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n", encoding="utf-8")
        print(f"SBOM written ({args.sbom_format}): {out_path} ({comp_count} components)")
        if val_report is not None:
            print(json.dumps(val_report, indent=2))
    else:
        print(output)


def _needs_sbom_bridge(args: argparse.Namespace) -> bool:
    return args.sbom_format != "text" and bool(args.engine != "builtin" or args.image or args.artifact or args.validate or args.push_dtrack)


def _maybe_push_dtrack(args: argparse.Namespace, doc: dict[str, Any], target: Path) -> dict[str, Any] | None:
    if not args.push_dtrack:
        return None
    import dtrack_bridge
    meta_c = (doc.get("metadata") or {}).get("component") or {}
    return dtrack_bridge.push_sbom_to_dtrack(
        doc, project_name=str(meta_c.get("name") or target.name),
        project_version=str(meta_c.get("version") or "0.0.0"),
    )


def _run_sbom_bridge_cli(args: argparse.Namespace, target: Path) -> int:
    import sbom_bridges
    vulns = [] if (args.no_sca or args.profile == "eu-cra") else (__import__("sca").scan(target).get("vulnerable") or [])
    gen = sbom_bridges.generate_sbom_with_engine(
        target, engine=args.engine, fmt=args.sbom_format, profile=args.profile,
        image=args.image, artifact=args.artifact, vulnerabilities=vulns,
    )
    doc = gen["document"]
    val_rep = sbom_bridges.validate_sbom_external(doc) if args.validate else None
    dtrack_res = _maybe_push_dtrack(args, doc, target)
    wrap = bool((args.validate or args.push_dtrack) and not args.output_path)
    payload = {"sbom": doc, "engine": gen["engine"], "mode": gen["mode"], "validation": val_rep, "dependency_track": dtrack_res, "legal_note": gen["legal_note"]} if wrap else doc
    _emit_sbom_cli(args, json.dumps(payload, indent=2), len(doc.get("components") or ()), val_rep)
    return 1 if (dtrack_res is not None and not dtrack_res.get("ok")) else 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `repo-guard sbom`."""
    args = _build_sbom_parser().parse_args(argv)
    if args.sbom_format == "spdx" and args.profile == "eu-cra":
        sys.stderr.write("Error: BSI TR-03183-2 EU-CRA profile requires CycloneDX 1.6 (`--format cyclonedx`) or SPDX 3.0.1 (`repo-guard spdx3`), not SPDX 2.3.\n")
        return 2
    target = Path(args.dir_path or args.path or ".").resolve()
    if not target.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return 2
    if _needs_sbom_bridge(args):
        return _run_sbom_bridge_cli(args, target)
    inventory = collect_inventory(target)
    need_sca = not args.no_sca and bool(inventory.components) and args.profile != "eu-cra"
    vulns = (__import__("sca").scan(target).get("vulnerable") or []) if need_sca else []
    _emit_sbom_cli(args, _render_sbom_output(args, inventory, vulns), len(inventory.components), None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
