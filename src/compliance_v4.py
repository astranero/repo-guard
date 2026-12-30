#!/usr/bin/env python3
"""compliance_v4 — EU CRA, SPDX 3.0.1, CSAF 2.0 VEX, Provenance, License & Upgrade Impact."""
from __future__ import annotations

import ast, base64, datetime, hashlib, importlib.util
import json, re, shutil, subprocess, uuid
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SPDX3_CONTEXT, SPDX3_SPEC_VERSION, CSAF_VERSION = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld", "3.0.1", "2.0"
CISA_TO_SPDX3_JUSTIFICATION: dict[str, str] = {"component_not_present": "componentNotPresent", "vulnerable_code_not_present": "vulnerableCodeNotPresent", "vulnerable_code_not_in_execute_path": "vulnerableCodeNotInExecutePath", "vulnerable_code_cannot_be_controlled_by_adversary": "vulnerableCodeCannotBeControlledByAdversary", "inline_mitigations_already_exist": "inlineMitigationsAlreadyExist"}
CISA_JUSTIFICATIONS: tuple[str, ...] = tuple(CISA_TO_SPDX3_JUSTIFICATION)
SPDX3_TO_CISA_JUSTIFICATION: dict[str, str] = {v: k for k, v in CISA_TO_SPDX3_JUSTIFICATION.items()}
_VEX_DISCLAIMER = "Manufacturer assessment disclaimer: VEX reflects static/verified analysis; not_affected requires verified Tier 3 reachability or explicit attestation."
_BSI_PROPS = ("bsi:component:filename", "bsi:component:executable", "bsi:component:archive", "bsi:component:structured")
_EXEC_EXTS = frozenset(".exe .dll .so .dylib .elf .bin .wasm .msi .sh .bat .cmd .ps1 .app .o .a".split())
_ARCH_EXTS = frozenset(".zip .tar .gz .tgz .bz2 .xz .7z .rar .whl .jar .war .ear .egg .gem .crate .nupkg .deb .rpm .apk".split())
_STRUCT_EXTS = frozenset(".json .xml .yaml .yml .toml .csv .ini .sql .proto .graphql .spdx .cdx .html .svg .plist".split())
_ALLOW_LICENSES = frozenset("MIT MIT-0 Apache-2.0 BSD-2-Clause BSD-3-Clause BSD-3-Clause-Clear ISC 0BSD Unlicense Zlib PSF-2.0 Python-2.0 CC0-1.0 BSL-1.0 BlueOak-1.0.0 PostgreSQL Unicode-3.0 Unicode-DFS-2016 HPND".split())
_KNOWN_SPDX = _ALLOW_LICENSES | frozenset("MPL-2.0 Artistic-2.0 EPL-1.0 EPL-2.0 CDDL-1.0 CC-BY-4.0 WTFPL NCSA OpenSSL OFL-1.1 JSON GPL-2.0 GPL-3.0 LGPL-2.1 LGPL-3.0 AGPL-3.0 GFDL-1.2 GFDL-1.3 SSPL-1.0 EUPL-1.2 CPAL-1.0 GPL-2.0-only GPL-2.0-or-later GPL-3.0-only GPL-3.0-or-later LGPL-2.1-only LGPL-2.1-or-later LGPL-3.0-only LGPL-3.0-or-later AGPL-3.0-only AGPL-3.0-or-later GFDL-1.2-or-later GFDL-1.3-or-later".split())
_KNOWN_EXC = frozenset("Classpath-exception-2.0 LLVM-exception GCC-exception-3.1 Bison-exception-2.2 Font-exception-2.0 Autoconf-exception-2.0 Autoconf-exception-3.0 Libtool-exception OpenVPN-openssl-exception Universal-FOSS-exception-1.0".split())
_COPYLEFT_PREFIXES = ("GPL-", "AGPL-", "SSPL-", "EUPL-", "CPAL-")
_LEGACY_PLUS = frozenset("GPL-2.0 GPL-3.0 LGPL-2.1 LGPL-3.0 AGPL-3.0 GFDL-1.2 GFDL-1.3".split())
_HASH_MAP = {"sha512": "sha512", "sha-512": "sha512", "sha384": "sha384", "sha-384": "sha384", "sha256": "sha256", "sha-256": "sha256", "sha1": "sha1", "sha-1": "sha1"}
_SPDX3_VEX_CLS = {"affected": ("security_VexAffectedVulnAssessmentRelationship", "affects"), "not_affected": ("security_VexNotAffectedVulnAssessmentRelationship", "doesNotAffect"), "fixed": ("security_VexFixedVulnAssessmentRelationship", "fixedIn"), "under_investigation": ("security_VexUnderInvestigationVulnAssessmentRelationship", "underInvestigationFor")}
_CSAF_BUCKETS = {"affected": "known_affected", "not_affected": "known_not_affected", "fixed": "fixed", "under_investigation": "under_investigation"}
_OID_SAN, _OID_FULCIO = b"\x06\x03\x55\x1d\x11", (b"\x06\x0a\x2b\x06\x01\x04\x01\x83\xbf\x30\x01\x08", b"\x06\x0a\x2b\x06\x01\x04\x01\x83\xbf\x30\x01\x01")
_TS_FN_RE = re.compile(r"export\s+(?:declare\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\s*\(([^)]*)\)")
_TS_TYPE_RE = re.compile(r"export\s+(?:declare\s+)?(class|interface|type)\s+([A-Za-z_$][\w$]*)")

def _utc_now(ts: str = "") -> str:
    return ts or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-") or "item"
def _first(mapping: dict[str, Any], keys: tuple[str, ...], default: str = "") -> str:
    return next((str(mapping[k]).strip() for k in keys if mapping.get(k)), default)
def _as_dict(item: Any) -> dict[str, Any]:
    return dict(item) if isinstance(item, dict) else dict(item.to_dict() if hasattr(item, "to_dict") else vars(item))
def _spdx_hashes(hashes: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"type": "Hash", "algorithm": alg, "hashValue": val} for h in hashes if (alg := _HASH_MAP.get(_first(h, ("alg", "algorithm")).lower())) and (val := _first(h, ("content", "hashValue", "value")).lower())]
def _has_sha512(items: list[dict[str, Any]]) -> bool:
    return any(h["algorithm"] == "sha512" for h in _spdx_hashes(items))
def _verified_not_affected(vuln: dict[str, Any]) -> bool:
    if vuln.get("kev"):
        return False
    proof, reach = str(vuln.get("reachability_proof", "")).lower(), str(vuln.get("reachability", "")).lower()
    return bool(vuln.get("explicit_attestation") or vuln.get("attested") or ((vuln.get("reachability_tier") == 3 or proof.startswith("tier3")) and vuln.get("reachability_verified", True) is True and ("unreachable" in reach or "unreachable" in proof)))
def _explicit_not_affected_ok(vuln: dict[str, Any]) -> bool:
    return (
        bool(vuln.get("explicit_attestation") or vuln.get("attested"))
        and not vuln.get("kev")
        and not vuln.get("native_hits")
        and not int(vuln.get("dynamic_blocker_count") or 0)
    )
def _not_affected_tuple(vuln: dict[str, Any], name: str, ver: str) -> tuple[str, str, str, str]:
    import reachability_verdicts
    if not (_explicit_not_affected_ok(vuln) or (_verified_not_affected(vuln) and reachability_verdicts.allows_auto_vex_not_affected(vuln))):
        return "under_investigation", "", "", ""
    raw_j = str(vuln.get("justification", "")).strip()
    just = raw_j if raw_j in CISA_TO_SPDX3_JUSTIFICATION else SPDX3_TO_CISA_JUSTIFICATION.get(raw_j, "vulnerable_code_not_in_execute_path")
    return "not_affected", just, _first(vuln, ("impact_statement",), f"Verified non-exploitable in {name}@{ver} ({just})."), ""
def _vex_disposition(vuln: dict[str, Any]) -> tuple[str, str, str, str]:
    import reachability_verdicts
    status = str(vuln.get("status", "")).lower().strip()
    verdict = reachability_verdicts.verdict_from_vuln(vuln)
    name, ver = _first(vuln, ("name",), "component"), _first(vuln, ("version",), "0")
    if status == "fixed":
        return "fixed", "", "", ""
    if status in ("affected", "known_affected") or verdict == reachability_verdicts.VERDICT_REACHABLE:
        fix = str(vuln.get("fixed_version", ""))
        return "affected", "", "", _first(vuln, ("action_statement",), f"Upgrade {name} to {fix} or later." if fix else f"Mitigate vulnerability in {name}@{ver}.")
    if status in ("not_affected", "known_not_affected") or verdict == reachability_verdicts.VERDICT_UNREACHABLE:
        return _not_affected_tuple(vuln, name, ver)
    return "under_investigation", "", "", ""
def _primary_vid(vuln: dict[str, Any]) -> tuple[str, list[str]]:
    explicit = _first(vuln, ("id", "cve"))
    pool = ([explicit] if explicit else []) + [str(x) for k in ("aliases", "ids") for x in (vuln.get(k) or ()) if x]
    primary = next((x for x in pool if x.upper().startswith("CVE-")), pool[0] if pool else "UNKNOWN")
    return primary, [x for x in dict.fromkeys(pool) if x != primary][:5]

# --- Pillar 1: Native SPDX 3.0.1 JSON-LD Serializer & Separate Security VEX ---
def _spdx3_header(ns: str, creator: str, tool_ver: str, ts: str) -> tuple[list[dict[str, Any]], str]:
    ci, aid, tid = "_:creationInfo", f"{ns}/agent/{_slug(creator)}", f"{ns}/tool/{_slug(creator)}-{_slug(tool_ver)}"
    return [{"type": "CreationInfo", "@id": ci, "specVersion": SPDX3_SPEC_VERSION, "created": ts, "createdBy": [aid], "createdUsing": [tid]}, {"type": "Agent", "spdxId": aid, "creationInfo": ci, "name": creator}, {"type": "Tool", "spdxId": tid, "creationInfo": ci, "name": f"{creator}-{tool_ver}"}], ci
def _spdx3_pkg(comp: dict[str, Any], pkg_id: str, ci: str) -> dict[str, Any]:
    name, ver = _first(comp, ("name",), "unknown"), _first(comp, ("version",), "0.0.0")
    node: dict[str, Any] = {"type": "software_Package", "spdxId": pkg_id, "creationInfo": ci, "name": name, "software_packageVersion": ver, "software_packageUrl": _first(comp, ("purl",), f"pkg:generic/{_slug(name)}@{ver}"), "software_primaryPurpose": _first(comp, ("primary_purpose",), "library")}
    for field, val in (("verifiedUsing", _spdx_hashes(list(comp.get("hashes") or ()))), ("software_downloadLocation", _first(comp, ("uri", "download_location"))), ("declaredLicense", _first(comp, ("effective_license",)) or " AND ".join(comp.get("licenses") or ()))):
        if val:
            node[field] = val
    bsi_props = dict(comp["bsi_properties"]) if isinstance(comp.get("bsi_properties"), dict) and comp["bsi_properties"] else ({
        "bsi:component:filename": f"{name}-{ver}", **{f"bsi:component:{k}": str(v).lower() for k, v in classify_bsi_artifact_flags(f"{name}-{ver}").items()},
    } if node["software_primaryPurpose"] == "library" else {})
    if bsi_props:
        node["extension"] = [{"type": "extension_CdxPropertiesExtension", "extension_cdxProperty": [{"type": "extension_CdxPropertyEntry", "extension_cdxPropertyName": k, "extension_cdxPropertyValue": str(v)} for k, v in sorted(bsi_props.items())]}]
    return node
def _spdx3_build_pkgs(comps: list[dict[str, Any]], ns: str, ci: str) -> tuple[list[dict[str, Any]], list[str], list[str], dict[str, str]]:
    nodes, pkg_ids, direct_ids, ref_map = [], [], [], {}
    for idx, comp in enumerate(comps, 1):
        pid = f"{ns}/pkg/{_slug(_first(comp, ('name',), 'pkg'))}-{idx}"
        node = _spdx3_pkg(comp, pid, ci)
        nodes.append(node)
        pkg_ids.append(pid)
        ref_map[node["software_packageUrl"]] = ref_map[node["name"]] = pid
        if comp.get("direct", True):
            direct_ids.append(pid)
    return nodes, pkg_ids, direct_ids, ref_map
def _spdx3_dep_rels(comps: list[dict[str, Any]], pkg_ids: list[str], ref_map: dict[str, str], ctx: tuple[str, str, str]) -> list[dict[str, Any]]:
    ns, ci, mark = ctx
    return [{"type": "Relationship", "spdxId": f"{ns}/rel/depends-{i}", "creationInfo": ci, "from": pkg_ids[i - 1], "to": t, "relationshipType": "dependsOn", "completeness": mark} for i, c in enumerate(comps, 1) if (t := sorted({ref_map[d] for d in (c.get("dependencies") or ()) if d in ref_map}))]
def build_spdx3_jsonld(inventory: Any, *, creator: str = "repo-guard", tool_version: str = "4.0.0", namespace: str = "", timestamp: str = "") -> dict[str, Any]:
    """Emit a native SPDX 3.0.1 JSON-LD SBOM document (zero embedded vulnerabilities)."""
    src = inventory if isinstance(inventory, dict) else vars(inventory)
    proj, pver, comps = _first(src, ("project_name",), "project"), _first(src, ("project_version",), "0.0.0"), [_as_dict(c) for c in (src.get("components") or ())]
    ns = (namespace or f"https://repo-guard.local/spdx3/{_slug(proj)}/{uuid.uuid4().hex[:12]}").rstrip("/")
    graph, ci = _spdx3_header(ns, creator, tool_version, _utc_now(timestamp))
    root_id, mark = f"{ns}/pkg/root-{_slug(proj)}", ("incomplete" if (src.get("missing_lockfiles") or src.get("unpinned")) else "complete")
    graph.append(_spdx3_pkg({"name": proj, "version": pver, "primary_purpose": "application", "licenses": list(src.get("project_licenses") or ())}, root_id, ci))
    pkg_nodes, pkg_ids, direct_ids, ref_map = _spdx3_build_pkgs(comps, ns, ci)
    graph.extend(pkg_nodes)
    graph.extend({"type": "Relationship", "spdxId": f"{ns}/rel/{rn}", "creationInfo": ci, "from": root_id, "to": tgts, "relationshipType": rt, "completeness": mark} for rn, rt, tgts in (("contains-root", "contains", pkg_ids), ("depends-root", "dependsOn", direct_ids)) if tgts)
    graph.extend(_spdx3_dep_rels(comps, pkg_ids, ref_map, (ns, ci, mark)))
    graph.append({"type": "SpdxDocument", "spdxId": f"{ns}/document", "creationInfo": ci, "name": f"{proj}-sbom", "dataLicense": "https://spdx.org/licenses/CC0-1.0", "profileConformance": ["core", "software", "simpleLicensing"], "rootElement": [root_id], "element": [n["spdxId"] for n in graph if "spdxId" in n]})
    return {"@context": SPDX3_CONTEXT, "@graph": graph}
def _spdx3_vex_nodes(vuln: dict[str, Any], idx: int, ns: str, ci: str, ts: str) -> tuple[list[dict[str, Any]], str]:
    vid, _ = _primary_vid(vuln)
    status, just, impact, action = _vex_disposition(vuln)
    cls_name, rel_type = _SPDX3_VEX_CLS[status]
    vuln_id, pkg_id, rel_id = f"{ns}/vuln/{_slug(vid)}-{idx}", f"{ns}/pkg/{_slug(_first(vuln, ('name',), 'pkg'))}-{idx}", f"{ns}/vex/{idx}"
    v_node = {"type": "security_Vulnerability", "spdxId": vuln_id, "creationInfo": ci, "summary": _first(vuln, ("summary",), f"Advisory {vid}"), "security_publishedTime": _first(vuln, ("published_time",), ts), "externalIdentifier": [{"type": "ExternalIdentifier", "externalIdentifierType": "cve" if vid.upper().startswith("CVE-") else "securityOther", "identifier": vid}]}
    extra = {"security_impactStatement": impact, "security_justificationType": CISA_TO_SPDX3_JUSTIFICATION[just]} if status == "not_affected" else ({"security_actionStatement": action} if status == "affected" else {})
    r_node = {"type": cls_name, "spdxId": rel_id, "creationInfo": ci, "from": vuln_id, "to": [pkg_id], "relationshipType": rel_type, "security_assessedElement": pkg_id, "security_publishedTime": ts, "comment": _VEX_DISCLAIMER} | extra
    return [v_node, _spdx3_pkg(vuln, pkg_id, ci), r_node], rel_id
def build_spdx3_security_vex(project_name: str, vulnerabilities: list[dict[str, Any]], *, creator: str = "repo-guard", tool_version: str = "4.0.0", timestamp: str = "") -> dict[str, Any]:
    """Emit a separate SPDX 3.0.1 Security Profile VEX JSON-LD document."""
    ts, ns = _utc_now(timestamp), f"https://repo-guard.local/spdx3-vex/{_slug(project_name)}/{uuid.uuid4().hex[:12]}"
    graph, ci = _spdx3_header(ns, creator, tool_version, ts)
    built = [_spdx3_vex_nodes(v, i, ns, ci, ts) for i, v in enumerate(vulnerabilities, 1)]
    for nodes, _ in built:
        graph.extend(nodes)
    graph.append({"type": "SpdxDocument", "spdxId": f"{ns}/document", "creationInfo": ci, "name": f"{project_name}-vex", "dataLicense": "https://spdx.org/licenses/CC0-1.0", "profileConformance": ["core", "security"], "rootElement": [r for _, r in built], "element": [n["spdxId"] for n in graph if "spdxId" in n]})
    return {"@context": SPDX3_CONTEXT, "@graph": graph}

# --- Pillar 2: OASIS CSAF 2.0 VEX Profile 5 Emitter ---
def _csaf_product_ref(vuln: dict[str, Any], products: dict[tuple[str, str], dict[str, Any]]) -> str:
    name, ver = _first(vuln, ("name",), "unknown"), _first(vuln, ("version",), "0.0.0")
    purl = _first(vuln, ("purl",), f"pkg:generic/{_slug(name)}@{ver}")
    sha512 = _first(vuln, ("sha512",)).lower() or next((h["hashValue"] for h in _spdx_hashes(list(vuln.get("hashes") or ())) if h["algorithm"] == "sha512"), "")
    if (key := (purl, sha512)) not in products:
        ident = {"purl": purl} | ({"hashes": [{"file_hashes": [{"algorithm": "sha512", "value": sha512}]}]} if sha512 else {})
        products[key] = {"product_id": f"PID-{len(products) + 1}", "name": f"{name}@{ver}", "product_identification_helper": ident}
    return products[key]["product_id"]
def _csaf_vuln_entry(vuln: dict[str, Any], pid: str, ts: str) -> dict[str, Any]:
    vid, others = _primary_vid(vuln)
    status, just, impact, action = _vex_disposition(vuln)
    entry: dict[str, Any] = {"product_status": {_CSAF_BUCKETS[status]: [pid]}, "notes": [{"category": "description", "text": _first(vuln, ("summary",), f"Assessment for {vid}")}]}
    entry["cve" if vid.upper().startswith("CVE-") else "ids"] = vid if vid.upper().startswith("CVE-") else [{"system_name": "Advisory", "text": vid}]
    if others:
        entry.setdefault("ids", []).extend({"system_name": "Alias", "text": a} for a in others)
    extra = {"flags": [{"label": just, "product_ids": [pid], "date": ts}], "threats": [{"category": "impact", "details": impact, "product_ids": [pid]}]} if status == "not_affected" else ({"remediations": [{"category": "vendor_fix" if vuln.get("fixed_version") else "mitigation", "details": action, "product_ids": [pid]}]} if status == "affected" else {})
    return entry | extra
def build_csaf2_vex(project_name: str, vulnerabilities: list[dict[str, Any]], *, publisher: str = "repo-guard", doc_id: str = "", timestamp: str = "") -> dict[str, Any]:
    """Emit an OASIS CSAF 2.0 VEX Profile 5 document keyed by PURL/SHA-512."""
    ts, tid = _utc_now(timestamp), doc_id or f"RG-CSAF-VEX-{_slug(project_name).upper()}-{uuid.uuid4().hex[:8].upper()}"
    products: dict[tuple[str, str], dict[str, Any]] = {}
    entries = [_csaf_vuln_entry(v, _csaf_product_ref(v, products), ts) for v in vulnerabilities]
    return {"document": {"category": "csaf_vex", "csaf_version": CSAF_VERSION, "title": f"CSAF 2.0 VEX Advisory for {project_name}", "publisher": {"category": "vendor", "name": publisher, "namespace": f"https://repo-guard.local/{_slug(publisher)}"}, "tracking": {"id": tid, "status": "final", "version": "1", "initial_release_date": ts, "current_release_date": ts, "revision_history": [{"date": ts, "number": "1", "summary": "Initial CSAF 2.0 VEX publication"}], "generator": {"engine": {"name": "repo-guard", "version": "4.0.0"}, "date": ts}}, "notes": [{"category": "legal_disclaimer", "title": "Manufacturer Assessment Disclaimer", "text": _VEX_DISCLAIMER}]}, "product_tree": {"full_product_names": list(products.values())}, "vulnerabilities": entries}

# --- Pillar 3: Separate Unblended Regulatory Verdicts + SHA-512 ---
def compute_file_sha512(path: Path | str) -> str:
    """Compute a streaming lowercase hex SHA-512 digest for a file."""
    with Path(path).open("rb") as fh:
        return hashlib.file_digest(fh, "sha512").hexdigest()
def classify_bsi_artifact_flags(filename: str) -> dict[str, bool]:
    """Classify a component filename into BSI TR-03183-2 executable/archive/structured flags."""
    lower = Path(filename).name.lower()
    ext = Path(lower).suffix
    return {"executable": ext in _EXEC_EXTS, "archive": ext in _ARCH_EXTS or lower.endswith((".tar.gz", ".tar.xz", ".tar.bz2")), "structured": ext in _STRUCT_EXTS}
def _by_type(graph: list[dict[str, Any]], kind: str) -> dict[str, Any]:
    return next((n for n in graph if n.get("type") == kind), {})
def _spdx3_ext_props(node: dict[str, Any]) -> dict[str, str]:
    props = dict(node.get("bsi_properties") or {})
    for ext in node.get("extension") or ():
        for ent in (ext.get("extension_cdxProperty") or ()) if isinstance(ext, dict) else ():
            props[str(ent.get("extension_cdxPropertyName", ""))] = str(ent.get("extension_cdxPropertyValue", ""))
    return props
def _inspect_cdx_comp(comp: dict[str, Any]) -> dict[str, Any]:
    props = {str(p.get("name", "")): str(p.get("value", "")) for p in (comp.get("properties") or ()) if isinstance(p, dict)}
    hashes, ext_uri = list(comp.get("hashes") or ()), any(isinstance(r, dict) and r.get("url") for r in (comp.get("externalReferences") or ()))
    return {"name": bool(comp.get("name")), "version": bool(comp.get("version")), "purl": bool(comp.get("purl")), "supplier": bool(_first(comp, ("supplier", "author", "publisher"))), "sha512": _has_sha512(hashes), "any_hash": bool(hashes), "license": bool(comp.get("licenses") or _first(props, ("bsi:component:effectiveLicence", "bsi:component:effectiveLicense"))), "uri": bool(ext_uri or props.get("bsi:component:uri") or comp.get("downloadLocation")), "bsi_ok": all(bool(props.get(k)) for k in _BSI_PROPS)}
def _inspect_spdx3_comp(node: dict[str, Any]) -> dict[str, Any]:
    props, verified = _spdx3_ext_props(node), list(node.get("verifiedUsing") or ())
    return {"name": bool(node.get("name")), "version": bool(node.get("software_packageVersion")), "purl": bool(node.get("software_packageUrl")), "supplier": bool(_first(node, ("suppliedBy", "originatedBy", "creationInfo"))), "sha512": _has_sha512(verified), "any_hash": bool(verified), "license": bool(_first(node, ("declaredLicense", "effectiveLicense")) or props.get("bsi:component:effectiveLicence")), "uri": bool(node.get("software_downloadLocation") or props.get("bsi:component:uri")), "bsi_ok": all(bool(props.get(k)) for k in _BSI_PROPS)}
def _inspect_spdx2_comp(pkg: dict[str, Any]) -> dict[str, Any]:
    checks = list(pkg.get("checksums") or ())
    return {"name": bool(pkg.get("name")), "version": bool(pkg.get("versionInfo")), "supplier": bool(pkg.get("supplier")), "purl": any(r.get("referenceType") == "purl" for r in (pkg.get("externalRefs") or ())), "sha512": any(str(c.get("algorithm", "")).upper() == "SHA512" for c in checks), "any_hash": bool(checks), "license": pkg.get("licenseDeclared") not in (None, "", "NOASSERTION"), "uri": pkg.get("downloadLocation") not in (None, "", "NOASSERTION"), "bsi_ok": False}
def _cdx_tools(meta: dict[str, Any]) -> tuple[bool, bool, bool]:
    tools = meta.get("tools") or {}
    t_list = tools.get("components") if isinstance(tools, dict) else (tools if isinstance(tools, list) else [])
    first_t = t_list[0] if t_list and isinstance(t_list[0], dict) else {}
    return bool(t_list), bool(first_t.get("name")), bool(first_t.get("version"))
def _inspect_cdx_doc(doc: dict[str, Any]) -> dict[str, Any]:
    meta, deps = doc.get("metadata") or {}, list(doc.get("dependencies") or ())
    root_c, (has_t, t_name, t_ver) = meta.get("component") or {}, _cdx_tools(meta)
    return {"format": "cyclonedx", "version": str(doc.get("specVersion", "")), "embedded_vulns": bool(doc.get("vulnerabilities")), "author": bool(_first(meta, ("authors", "manufacturer", "supplier")) or has_t), "timestamp": bool(meta.get("timestamp")), "tool_name": t_name, "tool_version": t_ver, "doc_id": bool(doc.get("serialNumber")), "root_name": bool(root_c.get("name")), "root_version": bool(root_c.get("version")), "dep_rels": bool(deps), "transitive": len(deps) > 1 or any(d.get("dependsOn") for d in deps), "completeness": bool(_first(meta, ("lifecycles", "properties")) or doc.get("compositions")), "sec_txt": "security.txt" in json.dumps(meta).lower(), "components": [_inspect_cdx_comp(c) for c in (doc.get("components") or ())]}
def _spdx3_graph_stats(graph: list[dict[str, Any]], sdoc: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], bool]:
    pkgs, rels = [n for n in graph if n.get("type") == "software_Package"], [n for n in graph if n.get("type") == "Relationship"]
    root_ids = set(sdoc.get("rootElement") or ())
    root_p = next((p for p in pkgs if p.get("spdxId") in root_ids), pkgs[0] if pkgs else {})
    embedded = any(str(n.get("type", "")).startswith(("security_Vex", "security_Vulnerability")) for n in graph)
    return root_p, [p for p in pkgs if p is not root_p], rels, embedded
def _inspect_spdx3_doc(doc: dict[str, Any]) -> dict[str, Any]:
    graph = [n for n in (doc.get("@graph") or ()) if isinstance(n, dict)]
    ci, sdoc, tool = _by_type(graph, "CreationInfo"), _by_type(graph, "SpdxDocument"), _by_type(graph, "Tool")
    root_p, comp_pkgs, rels, embedded = _spdx3_graph_stats(graph, sdoc)
    return {"format": "spdx3", "version": str(ci.get("specVersion", "")), "embedded_vulns": embedded, "author": bool(ci.get("createdBy")), "timestamp": bool(ci.get("created")), "tool_name": bool(tool.get("name")), "tool_version": "-" in str(tool.get("name", "")), "doc_id": bool(sdoc.get("spdxId")), "root_name": bool(root_p.get("name")), "root_version": bool(root_p.get("software_packageVersion")), "dep_rels": bool(rels), "transitive": any(r.get("relationshipType") == "dependsOn" for r in rels), "completeness": any(r.get("completeness") for r in rels), "sec_txt": "security.txt" in json.dumps(sdoc).lower(), "components": [_inspect_spdx3_comp(p) for p in comp_pkgs]}
def _inspect_spdx2_doc(doc: dict[str, Any]) -> dict[str, Any]:
    pkgs, cinfo = list(doc.get("packages") or ()), doc.get("creationInfo") or {}
    root_p, creators = (pkgs[0] if pkgs else {}), list(cinfo.get("creators") or ())
    return {"format": "spdx2", "version": str(doc.get("spdxVersion", "")), "embedded_vulns": bool(doc.get("vulnerabilities")), "author": bool(creators), "timestamp": bool(cinfo.get("created")), "tool_name": any(str(c).startswith("Tool:") for c in creators), "tool_version": any("-" in str(c) for c in creators), "doc_id": bool(doc.get("documentNamespace")), "root_name": bool(root_p.get("name")), "root_version": bool(root_p.get("versionInfo")), "dep_rels": bool(doc.get("relationships")), "transitive": len(doc.get("relationships") or ()) > 1, "completeness": False, "sec_txt": False, "components": [_inspect_spdx2_comp(p) for p in pkgs[1:]]}
def _inspect_sbom(doc: dict[str, Any]) -> dict[str, Any]:
    if doc.get("bomFormat") == "CycloneDX":
        return _inspect_cdx_doc(doc)
    if "@graph" in doc or "spdx.org/rdf/3." in str(doc.get("@context", "")):
        return _inspect_spdx3_doc(doc)
    if str(doc.get("spdxVersion", "")).startswith("SPDX-2."):
        return _inspect_spdx2_doc(doc)
    return {k: False for k in ("embedded_vulns", "author", "timestamp", "tool_name", "tool_version", "doc_id", "root_name", "root_version", "dep_rels", "transitive", "completeness", "sec_txt")} | {"format": "unknown", "version": "", "components": []}
def _all_comp(comps: list[dict[str, Any]], key: str) -> bool:
    return bool(comps) and all(c[key] for c in comps)
def _score_verdict(checks: list[tuple[str, bool]], notes: list[str], hard_fail: bool = False) -> dict[str, Any]:
    missing = [name for name, ok in checks if not ok]
    return {"passed": (not missing) and (not hard_fail), "score": round((len(checks) - len(missing)) / len(checks) * 100.0, 1) if checks else 0.0, "missing_fields": missing, "notes": notes}
def evaluate_compliance_frameworks(sbom_doc: dict[str, Any], *, security_txt_present: bool = False, retention_years: int = 10) -> dict[str, dict[str, Any]]:
    """Return 3 separate unblended verdicts: EU CRA floor, BSI TR-03183-2 v2.1, CISA 2026."""
    view = _inspect_sbom(sbom_doc)
    comps, ver = view["components"], tuple(int(n) for n in re.findall(r"\d+", view["version"])[:3]) or (0,)
    bsi_fmt = (view["format"] == "cyclonedx" and ver >= (1, 6)) or (view["format"] == "spdx3" and ver >= (3, 0, 1))
    cra = [("machine_readable_format", view["format"] in ("cyclonedx", "spdx2", "spdx3")), ("top_level_dependencies", bool(comps) and view["dep_rels"]), ("component_names_and_versions", _all_comp(comps, "name") and _all_comp(comps, "version")), ("retention_policy_10y", retention_years >= 10)]
    bsi = [("unsupported_format_cdx16_or_spdx301_required", bsi_fmt), ("prohibited_embedded_vulnerabilities", not view["embedded_vulns"]), ("components_present", bool(comps)), ("sha512_component_hashes", _all_comp(comps, "sha512")), ("bsi_component_properties", _all_comp(comps, "bsi_ok")), ("effective_licence", _all_comp(comps, "license")), ("component_purl", _all_comp(comps, "purl")), ("component_uri", _all_comp(comps, "uri")), ("security_txt", bool(security_txt_present or view["sec_txt"]))]
    cisa = [("sbom_author", view["author"]), ("timestamp", view["timestamp"]), ("tool_name", view["tool_name"]), ("tool_version", view["tool_version"]), ("format_spec_version", bool(view["version"])), ("document_identifier", view["doc_id"]), ("root_component_name", view["root_name"]), ("root_component_version", view["root_version"]), ("component_names", _all_comp(comps, "name")), ("component_versions", _all_comp(comps, "version")), ("component_suppliers", _all_comp(comps, "supplier")), ("component_purls", _all_comp(comps, "purl")), ("component_hashes", _all_comp(comps, "any_hash")), ("component_licenses", _all_comp(comps, "license")), ("dependency_relationships", view["dep_rels"]), ("transitive_dependency_graph", view["transitive"]), ("completeness_markers", view["completeness"])]
    return {"eu_cra_floor": _score_verdict(cra, [f"EU CRA Art. 13(10) mandates >= 10-year SBOM retention (configured: {retention_years}y)."]), "bsi_tr_03183_2_v21": _score_verdict(bsi, ["BSI TR-03183-2 v2.1 rejects SPDX 2.x and prohibits embedded vulnerabilities[]."], hard_fail=(not bsi_fmt) or view["embedded_vulns"]), "cisa_2026_minimum_elements": _score_verdict(cisa, ["Evaluated independently against all 17 CISA 2026 Minimum Elements."])}

# --- Pillar 4: Offline .sigstore / in-toto / SLSA v1.0 Provenance Policy Verifier ---
def _der_san(raw: bytes) -> str:
    tail = raw[idx + len(_OID_SAN) : idx + 256] if (idx := raw.find(_OID_SAN)) != -1 else b""
    for tag in (0x86, 0x81):
        if (tp := tail.find(bytes([tag]))) != -1 and tp + 2 < len(tail):
            ln, st = (tail[tp + 1], tp + 2) if tail[tp + 1] < 0x80 else (int.from_bytes(tail[tp + 2 : tp + 2 + (tail[tp + 1] & 0x7F)], "big"), tp + 2 + (tail[tp + 1] & 0x7F))
            if 3 <= ln <= 200 and st + ln <= len(tail):
                return tail[st : st + ln].decode("utf-8", errors="ignore")
    return ""
def _der_issuer(raw: bytes) -> str:
    return next((m.group(0).decode("ascii", errors="ignore") for oid in _OID_FULCIO if (pos := raw.find(oid)) != -1 and (m := re.search(rb"https?://[A-Za-z0-9._:/-]+", raw[pos + len(oid) : pos + 256]))), "")
def _cert_claims(ver_mat: dict[str, Any]) -> tuple[str, str]:
    chain = (ver_mat.get("x509CertificateChain") or {}).get("certificates") or ()
    cert = ver_mat.get("certificate") if isinstance(ver_mat.get("certificate"), dict) else (chain[0] if chain and isinstance(chain[0], dict) else {})
    ident, issuer = _first(cert, ("san", "subjectAlternativeName", "identity")), _first(cert, ("oidcIssuer", "issuer"))
    if (raw_b64 := str(cert.get("rawBytes", ""))) and not (ident and issuer):
        try:
            raw = base64.b64decode(raw_b64)
            ident, issuer = ident or _der_san(raw), issuer or _der_issuer(raw)
        except ValueError:
            pass
    return ident, issuer
def _iter_kv_pairs(root: Any) -> list[tuple[str, str]]:
    out, stack = [], [root]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            [out.append((str(k), v)) if isinstance(v, str) else stack.append(v) for k, v in cur.items()]
        elif isinstance(cur, list):
            stack.extend(cur)
    return out
def _resolved_dep_coords(deps: Any) -> tuple[list[str], list[str]]:
    dicts = [d for d in (deps or ()) if isinstance(d, dict)]
    return [str(d["uri"]) for d in dicts if d.get("uri")], [str((d.get("digest") or {})[k]) for d in dicts for k in ("gitCommit", "sha1", "sha256") if (d.get("digest") or {}).get(k)]
def _slsa_coords(predicate: dict[str, Any]) -> tuple[list[str], list[str]]:
    bdef = predicate.get("buildDefinition") or {}
    pairs = _iter_kv_pairs(bdef.get("externalParameters") or {})
    d_repos, d_commits = _resolved_dep_coords(bdef.get("resolvedDependencies"))
    return [v for _, v in pairs if v.startswith(("http://", "https://", "git+"))] + d_repos, [v for k, v in pairs if k.lower() in ("commit", "gitcommit", "sha", "sha1", "revision")] + d_commits
def _norm_repo(url: str) -> str:
    return url.strip().lower().removeprefix("git+").split("@", 1)[0].rstrip("/").removesuffix(".git")
@dataclass(frozen=True)
class _SigstoreCheck:
    ok: bool
    note: str
def _try_sigstore(bundle_dict: dict[str, Any], identity: str, issuer: str, *, require_crypto: bool = True) -> _SigstoreCheck:
    if not require_crypto:
        return _SigstoreCheck(False, "offline_policy_only: skipped live Sigstore network check.")
    if not (identity and issuer):
        return _SigstoreCheck(False, "missing_sigstore_identity_or_issuer_policy: cert_identity and cert_oidc_issuer are required when require_crypto=True.")
    try:
        from sigstore.errors import Error as _SigstoreError  # type: ignore[import-not-found]
        from sigstore.models import Bundle  # type: ignore[import-not-found]
        from sigstore.verify import Verifier, policy  # type: ignore[import-not-found]
    except ImportError:
        return _SigstoreCheck(False, f"sigstore not installed{' (cosign binary present)' if shutil.which('cosign') else ''}; ran offline SLSA/in-toto policy verification only.")
    try:
        Verifier.production().verify_dsse(Bundle.from_json(json.dumps(bundle_dict)), policy.Identity(identity=identity, issuer=issuer))
        return _SigstoreCheck(True, "Cryptographic ECDSA/Fulcio/Rekor verification succeeded via sigstore.")
    except (_SigstoreError, OSError, ValueError, RuntimeError, TypeError, AttributeError) as exc:
        return _SigstoreCheck(False, f"sigstore cryptographic verification failed: {exc}")
def _parse_bundle_envelope(doc: dict[str, Any]) -> tuple[dict[str, Any], bool, list[str]]:
    env = doc.get("dsseEnvelope") or {}
    errs = [m for ok, m in ((env.get("payloadType") == "application/vnd.in-toto+json", "invalid_payload_type: expected application/vnd.in-toto+json"), (bool(env.get("signatures")), "missing_dsse_signatures"), ("sigstore.bundle" in str(doc.get("mediaType", "")), "invalid_media_type: expected sigstore bundle mediaType")) if not ok]
    try:
        stmt = json.loads(base64.b64decode(str(env.get("payload", ""))).decode("utf-8"))
    except (ValueError, TypeError, UnicodeDecodeError):
        stmt, errs = {}, errs + ["invalid_dsse_payload_encoding"]
    ver_mat, pred_type = doc.get("verificationMaterial") or {}, str(stmt.get("predicateType", ""))
    has_ts = bool(ver_mat.get("tlogEntries") or (ver_mat.get("timestampVerificationData") or {}).get("rfc3161Timestamps"))
    return stmt, has_ts, errs + [m for ok, m in ((pred_type.startswith("https://slsa.dev/provenance/v1"), f"unsupported_predicate_type: {pred_type or 'missing'}"), (has_ts, "missing_rekor_or_rfc3161_timestamp")) if not ok]
def _check_policy_claims(subjects: list[Any], repos: list[str], commits: list[str], actual: tuple[str, str], exp: dict[str, str]) -> list[str]:
    shas = {str((s.get("digest") or {}).get("sha256", "")).lower() for s in subjects if isinstance(s, dict)}
    rules = ((exp["sha256"], exp["sha256"].strip().lower() in shas, f"artifact_sha256_mismatch: expected {exp['sha256']}"), (exp["repo"], any(_norm_repo(r) == _norm_repo(exp["repo"]) for r in repos), f"source_repo_mismatch: expected {exp['repo']}"), (exp["commit"], any(c.lower() == exp["commit"].strip().lower() for c in commits), f"commit_mismatch: expected {exp['commit']}"), (exp["ident"], actual[0] == exp["ident"].strip(), f"cert_identity_mismatch: got '{actual[0] or 'missing'}'"), (exp["issuer"], actual[1].rstrip("/") == exp["issuer"].strip().rstrip("/"), f"cert_oidc_issuer_mismatch: got '{actual[1] or 'missing'}'"))
    return [msg for want, ok, msg in rules if want and not ok]
def _invalid_provenance_result(reason: str) -> dict[str, Any]:
    return {"verified": False, "passed": False, "policy_passed": False, "crypto_verified": False, "verification_mode": "offline_policy_only", "predicate_type": "", "subjects": [], "source_repos": [], "commits": [], "cert_identity": "", "cert_oidc_issuer": "", "has_rekor_or_timestamp": False, "failures": [reason], "notes": []}
def _load_bundle_doc(bundle: dict[str, Any] | Path | str) -> dict[str, Any]:
    if isinstance(bundle, dict):
        return bundle
    text = bundle if (isinstance(bundle, str) and bundle.lstrip().startswith("{")) else Path(bundle).read_text(encoding="utf-8")
    loaded = json.loads(text)
    if not isinstance(loaded, dict):
        raise ValueError("bundle JSON root must be an object")
    return loaded
def verify_provenance_dict(doc: dict[str, Any], **options: Any) -> dict[str, Any]:
    """Verify an already-parsed `.sigstore` bundle dict (zero filesystem I/O)."""
    if not isinstance(doc, dict):
        return _invalid_provenance_result("invalid_bundle_json: expected dict")
    exp = {k: str(options.get(src) or "") for k, src in (("sha256", "artifact_sha256"), ("repo", "expected_source_repo"), ("commit", "expected_commit"), ("ident", "cert_identity"), ("issuer", "cert_oidc_issuer"))}
    require_crypto = bool(options.get("require_crypto", False))
    stmt, has_ts, failures = _parse_bundle_envelope(doc)
    subjects, (repos, commits), (ident, issuer) = list(stmt.get("subject") or ()), _slsa_coords(stmt.get("predicate") or {}), _cert_claims(doc.get("verificationMaterial") or {})
    failures.extend(_check_policy_claims(subjects, repos, commits, (ident, issuer), exp))
    sig_res = _try_sigstore(doc, exp["ident"], exp["issuer"], require_crypto=require_crypto)
    if require_crypto and not sig_res.ok:
        failures.append(sig_res.note)
    ok = not failures
    return {"verified": ok, "passed": ok, "policy_passed": ok, "crypto_verified": sig_res.ok, "verification_mode": "cryptographic" if sig_res.ok else "offline_policy_only", "predicate_type": str(stmt.get("predicateType", "")), "subjects": subjects, "source_repos": repos, "commits": commits, "cert_identity": ident, "cert_oidc_issuer": issuer, "has_rekor_or_timestamp": has_ts, "failures": failures, "notes": [sig_res.note]}
def verify_provenance_bundle(bundle: dict[str, Any] | Path | str, **options: Any) -> dict[str, Any]:
    """Verify a .sigstore / in-toto / SLSA v1.0 bundle against admission policies (fail-closed when `require_crypto=True`)."""
    try:
        doc = _load_bundle_doc(bundle)
    except (OSError, ValueError, TypeError) as exc:
        return _invalid_provenance_result(f"invalid_bundle_json: {exc}")
    return verify_provenance_dict(doc, **options)

# --- Pillar 5: Deterministic SPDX License-Expression Evaluator & Copyleft DAG ---
def _is_known_spdx(lic_id: str) -> bool:
    if lic_id in _KNOWN_SPDX:
        return True
    import security_feeds
    if lic_id in security_feeds.load_spdx_sets()[0]:
        return True
    try:
        import license_expression  # type: ignore[import-not-found]
        return license_expression.get_spdx_licensing().validate(lic_id).errors == []
    except (ImportError, AttributeError, ValueError):
        return False
def _is_known_exc(exc_id: str) -> bool:
    if exc_id in _KNOWN_EXC:
        return True
    import security_feeds
    return exc_id in security_feeds.load_spdx_sets()[1]
def _norm_spdx_tok(tok: str) -> tuple[str, bool, str]:
    if tok in ("NOASSERTION", "NONE") or tok.startswith(("LicenseRef-", "DocumentRef-")):
        return tok, True, ""
    if tok.endswith("+"):
        base = tok[:-1]
        return (f"{base}-or-later" if base in _LEGACY_PLUS else tok, False, "") if _is_known_spdx(base) else (tok, True, f"Unrecognized SPDX license: {tok}")
    return (tok, False, "") if _is_known_spdx(tok) else (tok, True, f"Unrecognized SPDX license: {tok}")
def _spdx_parse_binop(tokens: list[str], st: list[Any], op: str, sub: Any) -> dict[str, Any]:
    node = sub(tokens, st)
    while st[0] < len(tokens) and tokens[st[0]] == op:
        st[0] += 1
        node = {"op": op, "left": node, "right": sub(tokens, st)}
    return node
def _spdx_parse_with(tokens: list[str], st: list[Any], norm_id: str) -> dict[str, Any]:
    st[0] += 1
    exc = tokens[st[0]] if st[0] < len(tokens) else None
    if not exc or exc in ("AND", "OR", "WITH", "(", ")") or (not _is_known_exc(exc) and not exc.startswith("LicenseRef-")):
        raise ValueError(f"Invalid SPDX exception: {exc or 'missing'}")
    st[0], st[2] = st[0] + 1, st[2] or exc.startswith("LicenseRef-")
    return {"op": "WITH", "license": norm_id, "exception": exc}
def _spdx_parse_atom(tokens: list[str], st: list[Any]) -> dict[str, Any]:
    tok = tokens[st[0]] if st[0] < len(tokens) else None
    if tok == "(":
        st[0] += 1
        inner = _spdx_parse_binop(tokens, st, "OR", lambda t, s: _spdx_parse_binop(t, s, "AND", _spdx_parse_atom))
        if st[0] >= len(tokens) or tokens[st[0]] != ")":
            raise ValueError("Unclosed '(' in SPDX expression")
        st[0] += 1
        return inner
    if not tok or tok in ("AND", "OR", "WITH", ")"):
        raise ValueError(f"Unexpected token '{tok or 'EOF'}'")
    norm_id, review, err = _norm_spdx_tok(tok)
    if err:
        raise ValueError(err)
    st[0], st[2], _ = st[0] + 1, st[2] or review, st[1].append(norm_id)
    return _spdx_parse_with(tokens, st, norm_id) if (st[0] < len(tokens) and tokens[st[0]] == "WITH") else {"op": "ID", "id": norm_id}
def _render_spdx(node: dict[str, Any]) -> str:
    return node["id"] if node["op"] == "ID" else (f"{node['license']} WITH {node['exception']}" if node["op"] == "WITH" else f"({_render_spdx(node['left'])} {node['op']} {_render_spdx(node['right'])})")
def parse_spdx_expression(expr: str) -> dict[str, Any]:
    """Parse an SPDX expression strictly; fail closed on invalid syntax or informal strings."""
    raw = (expr or "").strip()
    tokens = re.findall(r"\(|\)|[^\s()]+", raw)
    err = "Empty license expression" if not raw else ("Invalid space before '+' operator" if re.search(r"\s\+", raw) else ("SPDX operators must be uppercase (AND, OR, WITH)" if any(t in ("and", "or", "with") for t in tokens) else ""))
    st: list[Any] = [0, [], False]
    try:
        if err:
            raise ValueError(err)
        tree = _spdx_parse_binop(tokens, st, "OR", lambda t, s: _spdx_parse_binop(t, s, "AND", _spdx_parse_atom))
        if st[0] != len(tokens):
            raise ValueError(f"Unexpected trailing token '{tokens[st[0]]}'")
    except ValueError as exc:
        return {"valid": False, "raw": raw, "normalized": "", "ast": None, "identifiers": [], "review_required": True, "error": str(exc)}
    return {"valid": True, "raw": raw, "normalized": _render_spdx(tree), "ast": tree, "identifiers": st[1], "review_required": st[2], "error": ""}
def _eval_spdx_id(lic: str, allow: set[str], deny: set[str]) -> tuple[str, str]:
    if lic in ("NOASSERTION", "NONE") or lic.startswith(("LicenseRef-", "DocumentRef-")):
        return "review_required", ""
    return ("denied", "") if (lic in deny or (lic not in allow and lic.startswith(_COPYLEFT_PREFIXES))) else (("allowed", lic) if lic in allow else ("review_required", ""))
def _eval_spdx_binop(op: str, left: tuple[str, str], right: tuple[str, str]) -> tuple[str, str]:
    (l_st, l_eff), (r_st, r_eff) = left, right
    if op == "OR":
        return ("allowed", l_eff) if l_st == "allowed" else (("allowed", r_eff) if r_st == "allowed" else ("review_required" if "review_required" in (l_st, r_st) else "denied", ""))
    return ("allowed", f"{l_eff} AND {r_eff}") if (l_st == "allowed" and r_st == "allowed") else ("denied" if "denied" in (l_st, r_st) else "review_required", "")
def _eval_spdx_node(node: dict[str, Any], allow: set[str], deny: set[str]) -> tuple[str, str]:
    if node["op"] == "ID":
        return _eval_spdx_id(node["id"], allow, deny)
    if node["op"] == "WITH":
        combo = f"{node['license']} WITH {node['exception']}"
        return ("denied", "") if (combo in deny or node["license"] in deny) else (("allowed", combo) if (combo in allow or (node["license"] in allow and _is_known_exc(node["exception"]))) else ("review_required", ""))
    return _eval_spdx_binop(node["op"], _eval_spdx_node(node["left"], allow, deny), _eval_spdx_node(node["right"], allow, deny))
def _bfs_path(adj: dict[str, list[str]], start: str, target: str) -> list[str]:
    queue, seen = deque([[start]]), {start}
    while queue:
        if (path := queue.popleft())[-1] == target:
            return path
        for nxt in adj.get(path[-1], ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(path + [nxt])
    return []
def _runtime_graph(records: list[dict[str, Any]], comp_map: dict[str, dict[str, Any]], proj: str) -> tuple[dict[str, list[str]], dict[str, str]]:
    adj, carriers = {proj: []}, {}
    for rec in [r for r in records if not r["dev"]]:
        adj.setdefault(rec["name"], [])
        if rec["direct"]:
            adj[proj].append(rec["name"])
        adj[rec["name"]].extend(comp_map[d]["name"] for d in rec["dependencies"] if d in comp_map and not comp_map[d]["dev"])
        if rec["status"] != "allowed" and (s := next((i for i in rec["identifiers"] if i.startswith(_COPYLEFT_PREFIXES)), "")):
            carriers[rec["name"]] = s
    return adj, carriers
def _eval_one_comp(raw_comp: Any, allow: set[str], deny: set[str]) -> tuple[dict[str, Any], str]:
    comp = _as_dict(raw_comp)
    name, ver, raw_lic = _first(comp, ("name",), "unknown"), _first(comp, ("version",), "0.0.0"), str(comp.get("license") or " AND ".join(comp.get("licenses") or ())).strip()
    parsed = parse_spdx_expression(raw_lic)
    status, eff = _eval_spdx_node(parsed["ast"], allow, deny) if (parsed["valid"] and parsed["ast"] is not None) else ("review_required", "")
    reason = ("elected allowlisted branch" if status == "allowed" else f"license policy {status}") if parsed["valid"] else (parsed["error"] or "Unparseable license")
    return {"name": name, "version": ver, "raw_license": raw_lic, "normalized": parsed["normalized"], "status": status, "effective_license": eff, "reason": reason, "dev": bool(comp.get("dev", False)), "direct": bool(comp.get("direct", True)), "dependencies": list(comp.get("dependencies") or ()), "identifiers": parsed["identifiers"]}, str(comp.get("purl", ""))
def _map_comps(components: list[Any], allow: set[str], deny: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    results, rows, comp_map = [], [], {}
    for raw in components:
        rec, purl = _eval_one_comp(raw, allow, deny)
        results.append(rec)
        rows.append({k: v for k, v in rec.items() if k not in ("direct", "dependencies", "identifiers")})
        for key in (rec["name"], purl, f"{rec['name']}@{rec['version']}"):
            if key:
                comp_map[key] = rec
    return results, rows, comp_map
def evaluate_license_policy(components: list[Any], *, allowlist: set[str] | list[str] | None = None, denylist: set[str] | list[str] | None = None, project_name: str = "app", project_license: str = "MIT") -> dict[str, Any]:
    """Evaluate SPDX license expressions and emit transitive runtime copyleft witness paths."""
    allow = set(allowlist) if allowlist is not None else set(_ALLOW_LICENSES)
    results, rows, comp_map = _map_comps(components, allow, set(denylist or ()))
    adj, carriers = _runtime_graph(results, comp_map, project_name)
    conflicts = [{"target": t, "license": lic, "path": p, "witness": f"{' -> '.join(p)} [{lic}]"} for t, lic in sorted(carriers.items()) if (p := _bfs_path(adj, project_name, t))]
    denied, review = [r["name"] for r in rows if r["status"] == "denied"], [r["name"] for r in rows if r["status"] == "review_required"]
    return {"passed": not (denied or review or conflicts), "project_license": project_license, "components": rows, "denied": denied, "review_required": review, "copyleft_conflicts": conflicts}

# --- Pillar 6: Upgrade Blast-Radius Estimator ---
def _load_sources(spec: dict[str, str] | Path | str) -> dict[str, str]:
    if isinstance(spec, dict):
        return dict(spec)
    p = Path(spec)
    return {p.name: p.read_text(encoding="utf-8", errors="replace")} if p.is_file() else {f.relative_to(p).as_posix(): f.read_text(encoding="utf-8", errors="replace") for f in sorted(p.rglob("*")) if f.is_file() and f.suffix in (".py", ".ts", ".tsx", ".js", ".rs")}
def _safe_ast(code: str) -> ast.Module | None:
    try:
        return ast.parse(code)
    except SyntaxError:
        return None
def _py_sig(node: ast.FunctionDef | ast.AsyncFunctionDef, fname: str, is_method: bool) -> dict[str, Any]:
    pos = [a.arg for a in list(node.args.posonlyargs) + list(node.args.args)]
    pos = pos[1:] if (is_method and pos and pos[0] in ("self", "cls")) else pos
    defs = (set(pos[-len(node.args.defaults):]) if node.args.defaults else set()) | {a.arg for a, d in zip(node.args.kwonlyargs, node.args.kw_defaults) if d is not None}
    return {"kind": "method" if is_method else "function", "file": fname, "params": pos, "kwonly": [a.arg for a in node.args.kwonlyargs], "defaults": defs, "vararg": node.args.vararg is not None, "kwarg": node.args.kwarg is not None}
def _collect_py_class(cls_node: ast.ClassDef, fname: str, api: dict[str, dict[str, Any]]) -> None:
    api[cls_node.name] = {"kind": "class", "file": fname, "params": [], "kwonly": [], "defaults": set(), "vararg": False, "kwarg": False}
    api.update({f"{cls_node.name}.{m.name}": _py_sig(m, fname, True) for m in cls_node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not m.name.startswith("_") or m.name == "__init__")})
def _extract_py_api(sources: dict[str, str]) -> dict[str, dict[str, Any]]:
    api: dict[str, dict[str, Any]] = {}
    for fname, code in [(f, c) for f, c in sources.items() if f.endswith(".py")]:
        for node in (tree.body if (tree := _safe_ast(code)) else ()):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                api[node.name] = _py_sig(node, fname, False)
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                _collect_py_class(node, fname, api)
    return api
def _parse_ts_params(param_str: str) -> tuple[list[str], set[str]]:
    raws = [(r, r.split(":", 1)[0].split("=", 1)[0].strip().lstrip(".")) for c in param_str.split(",") if (r := c.strip())]
    return [pn.rstrip("?") for _, pn in raws if pn.rstrip("?")], {pn.rstrip("?") for r, pn in raws if pn.rstrip("?") and (pn.endswith("?") or "=" in r)}
def _extract_ts_api(sources: dict[str, str]) -> dict[str, dict[str, Any]]:
    api: dict[str, dict[str, Any]] = {}
    for fname, code in [(f, c) for f, c in sources.items() if f.endswith((".d.ts", ".ts", ".tsx"))]:
        for m in _TS_FN_RE.finditer(code):
            p, d = _parse_ts_params(m.group(2))
            api[m.group(1)] = {"kind": "function", "file": fname, "params": p, "kwonly": [], "defaults": d, "vararg": "..." in m.group(2), "kwarg": False}
        api.update({m.group(2): {"kind": m.group(1), "file": fname, "params": [], "kwonly": [], "defaults": set(), "vararg": False, "kwarg": False} for m in _TS_TYPE_RE.finditer(code)})
    return api
def _diff_sig(sym: str, old_s: dict[str, Any], new_s: dict[str, Any]) -> list[dict[str, str]]:
    breaks, old_p, new_p = [], old_s["params"], new_s["params"]
    old_all, new_all = set(old_p) | set(old_s["kwonly"]), set(new_p) | set(new_s["kwonly"])
    for idx, name in enumerate(old_p):
        if name not in new_all:
            if idx < len(new_p) and new_p[idx] not in old_all:
                breaks.append({"symbol": sym, "kind": old_s["kind"], "change": "renamed_parameter", "detail": f"Parameter '{name}' renamed to '{new_p[idx]}'", "file": new_s["file"]})
            elif not new_s["kwarg"]:
                breaks.append({"symbol": sym, "kind": old_s["kind"], "change": "removed_parameter", "detail": f"Removed parameter '{name}'", "file": new_s["file"]})
        elif name in old_s["defaults"] and name not in new_s["defaults"]:
            breaks.append({"symbol": sym, "kind": old_s["kind"], "change": "removed_default", "detail": f"Parameter '{name}' lost default value", "file": new_s["file"]})
    return breaks + [{"symbol": sym, "kind": old_s["kind"], "change": "added_required_parameter", "detail": f"Added required parameter '{n}'", "file": new_s["file"]} for n in list(new_p) + list(new_s["kwonly"]) if n not in old_all and n not in new_s["defaults"] and not old_s["vararg"]]
def _diff_apis(old_api: dict[str, dict[str, Any]], new_api: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    breaks: list[dict[str, str]] = []
    for sym, old_s in sorted(old_api.items()):
        breaks.append({"symbol": sym, "kind": old_s["kind"], "change": "removed_symbol", "detail": f"Removed {old_s['kind']} '{sym}'", "file": old_s["file"]}) if sym not in new_api else breaks.extend(_diff_sig(sym, old_s, new_api[sym]))
    return breaks
def _record_hits(fname: str, line: int, brks: list[dict[str, str]], seen: set[tuple[str, int, str]], hits: list[dict[str, Any]]) -> None:
    for b in brks:
        if (k := (fname, line, b["symbol"])) not in seen:
            seen.add(k)
            hits.append({"file": fname, "line": line, "symbol": b["symbol"], "change": b["change"], "detail": b["detail"]})
def _py_node_syms(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Call):
        return [node.func.id] if isinstance(node.func, ast.Name) else ([node.func.attr] if isinstance(node.func, ast.Attribute) else [])
    return [b.id for b in node.bases if isinstance(b, ast.Name)] if isinstance(node, ast.ClassDef) else []
def _scan_py_callers(callers: dict[str, str], by_leaf: dict[str, list[dict[str, str]]]) -> list[dict[str, Any]]:
    hits, seen = [], set()
    for fname, code in [(f, c) for f, c in callers.items() if f.endswith(".py")]:
        for node in (ast.walk(tree) if (tree := _safe_ast(code)) else ()):
            [_record_hits(fname, getattr(node, "lineno", 0), by_leaf[s], seen, hits) for s in _py_node_syms(node) if s in by_leaf]
    return hits
def _scan_ts_callers(callers: dict[str, str], by_leaf: dict[str, list[dict[str, str]]]) -> list[dict[str, Any]]:
    hits, seen = [], set()
    pats = {lf: re.compile(rf"(?<![\w$]){re.escape(lf)}\s*(?:\(|<)|(?::|implements|extends|new)\s+{re.escape(lf)}(?![\w$])") for lf in by_leaf}
    for fname, code in [(f, c) for f, c in callers.items() if f.endswith((".ts", ".tsx", ".js", ".jsx"))]:
        for ln, text in enumerate(code.splitlines(), 1):
            [_record_hits(fname, ln, by_leaf[lf], seen, hits) for lf, pat in pats.items() if pat.search(text)]
    return hits
def _cargo_semver(path_spec: Any, bridges: list[str]) -> list[dict[str, str]]:
    if not (exe := shutil.which("cargo-semver-checks")) or not isinstance(path_spec, (str, Path)) or not Path(path_spec).is_dir():
        return []
    bridges.append("cargo-semver-checks")
    try:
        res = subprocess.run([exe, "check-release"], cwd=str(path_spec), capture_output=True, text=True, timeout=30, check=False)
        return [] if res.returncode == 0 else [{"symbol": "crate", "kind": "rust_api", "change": "semver_break", "detail": (res.stdout or res.stderr).strip()[:200], "file": "Cargo.toml"}]
    except (OSError, subprocess.SubprocessError):
        return []
def _detect_and_diff(old_map: dict[str, str], new_map: dict[str, str], new_spec: Any, language: str, bridges: list[str]) -> tuple[str, list[dict[str, str]]]:
    names = list(old_map) + list(new_map)
    lang = language if language != "auto" else ("typescript" if any(f.endswith((".d.ts", ".ts", ".tsx")) for f in names) else ("rust" if any(f.endswith(".rs") for f in names) else "python"))
    if lang == "rust":
        return lang, _cargo_semver(new_spec, bridges)
    if lang == "typescript":
        return lang, _diff_apis(_extract_ts_api(old_map), _extract_ts_api(new_map))
    if importlib.util.find_spec("griffe") is not None:
        bridges.append("griffe")
    return lang, _diff_apis(_extract_py_api(old_map), _extract_py_api(new_map))
def _index_breaks(breaks: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    by_leaf: dict[str, list[dict[str, str]]] = {}
    for brk in breaks:
        leaf = brk["symbol"].split(".")[-1]
        by_leaf.setdefault(leaf, []).append(brk)
        if leaf == "__init__" and "." in brk["symbol"]:
            by_leaf.setdefault(brk["symbol"].split(".")[0], []).append(brk)
    return by_leaf
def estimate_upgrade_impact(old_sources: dict[str, str] | Path | str, new_sources: dict[str, str] | Path | str, caller_sources: dict[str, str] | Path | str, *, language: str = "auto", package_name: str = "", high_threshold: int = 5) -> dict[str, Any]:
    """Estimate upgrade blast radius by intersecting public API breaks with first-party call sites."""
    old_map, new_map, caller_map, bridges = _load_sources(old_sources), _load_sources(new_sources), _load_sources(caller_sources), []
    lang, breaks = _detect_and_diff(old_map, new_map, new_sources, language, bridges)
    hits = (_scan_ts_callers if lang == "typescript" else _scan_py_callers)(caller_map, _index_breaks(breaks))
    files = sorted({h["file"] for h in hits})
    tier = "SAFE_AUTO_BUMP" if not hits else ("HIGH_BLAST_RADIUS" if (len(hits) >= high_threshold or len(files) >= 4) else "CONTAINED_IMPACT")
    return {"classification": tier, "package_name": package_name, "language": lang, "breaking_changes": breaks, "affected_call_sites": hits, "affected_files": files, "affected_count": len(hits), "summary": f"{tier}: {len(hits)} affected call site(s) in {len(files)} file(s) from {len(breaks)} API break(s).", "bridges_used": bridges}
