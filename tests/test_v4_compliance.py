#!/usr/bin/env python3
"""Comprehensive tests for repo-guard v4.0 Phase-3 Compliance & Supply-Chain module."""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import compliance_v4 as cv4  # noqa: E402
import sbom  # noqa: E402
from sbom_parsers import SbomComponent  # noqa: E402
import vex  # noqa: E402


def _make_der_cert(san_uri: str, oidc_issuer: str) -> str:
    """Build minimal ASN.1 DER bytes containing SAN URI (0x86) and Fulcio v2 OIDC Issuer OID."""
    san_bytes = san_uri.encode("utf-8")
    san_tlv = bytes([0x86, len(san_bytes)]) + san_bytes
    oid_san = b"\x06\x03\x55\x1d\x11" + bytes([0x04, len(san_tlv)]) + san_tlv
    iss_bytes = oidc_issuer.encode("utf-8")
    iss_tlv = bytes([0x0C, len(iss_bytes)]) + iss_bytes
    oid_fulcio_v2 = b"\x06\x0a\x2b\x06\x01\x04\x01\x83\xbf\x30\x01\x08" + bytes([0x04, len(iss_tlv)]) + iss_tlv
    body = oid_san + oid_fulcio_v2
    return base64.b64encode(b"\x30\x82" + len(body).to_bytes(2, "big") + body).decode("ascii")


def _make_sigstore_bundle(
    *,
    sha256: str = "a" * 64,
    repo: str = "https://github.com/acme/widget",
    commit: str = "deadbeef1234567890",
    san: str = "https://github.com/acme/widget/.github/workflows/release.yml@refs/tags/v1.0.0",
    issuer: str = "https://token.actions.githubusercontent.com",
    include_tlog: bool = True,
    predicate_type: str = "https://slsa.dev/provenance/v1",
    payload_type: str = "application/vnd.in-toto+json",
) -> dict:
    """Create a realistic offline .sigstore v0.3 bundle with DER Fulcio claims & SLSA v1.0 DSSE."""
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": "widget-1.0.0.whl", "digest": {"sha256": sha256}}],
        "predicateType": predicate_type,
        "predicate": {
            "buildDefinition": {
                "buildType": "https://slsa-framework.github.io/github-actions-buildtypes/workflow/v1",
                "externalParameters": {"workflow": {"repository": repo, "ref": "refs/tags/v1.0.0"}},
                "resolvedDependencies": [{"uri": f"git+{repo}@refs/tags/v1.0.0", "digest": {"gitCommit": commit}}],
            },
            "runDetails": {"builder": {"id": "https://github.com/actions/runner/github-hosted"}},
        },
    }
    payload_b64 = base64.b64encode(json.dumps(statement).encode("utf-8")).decode("ascii")
    ver_mat: dict = {"certificate": {"rawBytes": _make_der_cert(san, issuer)}}
    if include_tlog:
        ver_mat["tlogEntries"] = [{"logIndex": "42", "integratedTime": "1735689600"}]
    return {
        "mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json",
        "verificationMaterial": ver_mat,
        "dsseEnvelope": {
            "payloadType": payload_type,
            "payload": payload_b64,
            "signatures": [{"sig": base64.b64encode(b"sig-bytes").decode("ascii")}],
        },
    }


def _bsi_component_props(filename: str) -> dict[str, str]:
    flags = cv4.classify_bsi_artifact_flags(filename)
    return {
        "bsi:component:filename": filename,
        "bsi:component:executable": str(flags["executable"]).lower(),
        "bsi:component:archive": str(flags["archive"]).lower(),
        "bsi:component:structured": str(flags["structured"]).lower(),
    }


class TestSpdx3JsonLdAndSecurityVex(unittest.TestCase):
    """Pillar 1: Native SPDX 3.0.1 JSON-LD SBOM + separate Security Profile VEX."""

    def test_spdx3_jsonld_with_sbom_inventory_hashes_and_relationships(self) -> None:
        sha512_val = "ab" * 64
        c1 = SbomComponent(
            ecosystem="PyPI", name="requests", version="2.32.3", manifest="uv.lock",
            hashes=[{"alg": "SHA-512", "content": sha512_val}], licenses=["Apache-2.0"],
            direct=True, dependencies=["pkg:pypi/urllib3@2.2.3"],
        )
        c2 = SbomComponent(
            ecosystem="PyPI", name="urllib3", version="2.2.3", manifest="uv.lock",
            hashes=[{"alg": "SHA-512", "content": "cd" * 64}], licenses=["MIT"], direct=False,
        )
        inv = sbom.SbomInventory(project_name="demo-app", project_version="1.2.0", project_licenses=["MIT"], components=[c1, c2])

        doc = cv4.build_spdx3_jsonld(inv, timestamp="2026-06-01T00:00:00Z")
        self.assertEqual(doc["@context"], "https://spdx.org/rdf/3.0.1/spdx-context.jsonld")
        graph = doc["@graph"]
        types = {n["type"] for n in graph}
        self.assertTrue({"CreationInfo", "SpdxDocument", "software_Package", "Relationship"}.issubset(types))
        self.assertFalse(any(t.startswith("security_") for t in types))

        ci = next(n for n in graph if n["type"] == "CreationInfo")
        self.assertEqual(ci["specVersion"], "3.0.1")

        pkgs = [n for n in graph if n["type"] == "software_Package"]
        req_pkg = next(p for p in pkgs if p["name"] == "requests")
        self.assertEqual(req_pkg["software_packageUrl"], "pkg:pypi/requests@2.32.3")
        self.assertEqual(req_pkg["software_primaryPurpose"], "library")
        self.assertEqual(req_pkg["verifiedUsing"], [{"type": "Hash", "algorithm": "sha512", "hashValue": sha512_val}])

        rels = [n for n in graph if n["type"] == "Relationship"]
        rel_types = {r["relationshipType"] for r in rels}
        self.assertEqual(rel_types, {"contains", "dependsOn"})
        self.assertTrue(all(r["completeness"] == "complete" for r in rels))
        self.assertGreaterEqual(len([r for r in rels if r["relationshipType"] == "dependsOn"]), 2)

        # Missing lockfiles marks completeness as incomplete
        inv.missing_lockfiles = ["requirements.txt"]
        inc_doc = cv4.build_spdx3_jsonld(inv)
        inc_rels = [n for n in inc_doc["@graph"] if n["type"] == "Relationship"]
        self.assertTrue(all(r["completeness"] == "incomplete" for r in inc_rels))

    def test_spdx3_security_vex_all_four_classes_and_mandatory_prefixes(self) -> None:
        vulns = [
            {"id": "CVE-2026-0001", "name": "liba", "version": "1.0.0", "purl": "pkg:pypi/liba@1.0.0", "status": "affected", "fixed_version": "1.0.1"},
            {"id": "CVE-2026-0002", "name": "libb", "version": "2.0.0", "purl": "pkg:pypi/libb@2.0.0", "status": "not_affected", "justification": "vulnerable_code_not_in_execute_path", "reachability": "Unreachable Function", "reachability_tier": 3, "reachability_verified": True},
            {"id": "CVE-2026-0003", "name": "libc", "version": "3.0.0", "purl": "pkg:pypi/libc@3.0.0", "status": "fixed"},
            {"id": "CVE-2026-0004", "name": "libd", "version": "4.0.0", "purl": "pkg:pypi/libd@4.0.0", "status": "not_affected", "reachability": "Unreachable Dependency"},
        ]
        vex_doc = cv4.build_spdx3_security_vex("demo-app", vulns, timestamp="2026-06-01T00:00:00Z")
        self.assertEqual(vex_doc["@context"], cv4.SPDX3_CONTEXT)
        graph = vex_doc["@graph"]
        spdx_doc = next(n for n in graph if n["type"] == "SpdxDocument")
        self.assertIn("security", spdx_doc["profileConformance"])

        by_type = {n["type"]: n for n in graph if n["type"].startswith("security_Vex")}
        self.assertEqual(set(by_type), {
            "security_VexAffectedVulnAssessmentRelationship",
            "security_VexNotAffectedVulnAssessmentRelationship",
            "security_VexFixedVulnAssessmentRelationship",
            "security_VexUnderInvestigationVulnAssessmentRelationship",
        })
        affected = by_type["security_VexAffectedVulnAssessmentRelationship"]
        self.assertIn("security_publishedTime", affected)
        self.assertIn("security_actionStatement", affected)
        self.assertIn("1.0.1", affected["security_actionStatement"])

        not_aff = by_type["security_VexNotAffectedVulnAssessmentRelationship"]
        self.assertEqual(not_aff["security_justificationType"], "vulnerableCodeNotInExecutePath")
        self.assertIn("security_impactStatement", not_aff)
        self.assertIn("security_publishedTime", not_aff)

        # Unverified not_affected (libd) MUST downgrade to UnderInvestigation!
        under_inv = by_type["security_VexUnderInvestigationVulnAssessmentRelationship"]
        self.assertEqual(under_inv["relationshipType"], "underInvestigationFor")
        self.assertIn("security_publishedTime", under_inv)


class TestCsaf2VexProfile5(unittest.TestCase):
    """Pillar 2: OASIS CSAF 2.0 VEX Profile 5 + CISA 5 justifications lossless map."""

    def test_all_five_cisa_justifications_and_lossless_cross_format_mapping(self) -> None:
        self.assertEqual(set(cv4.CISA_JUSTIFICATIONS), set(vex.CISA_JUSTIFICATIONS))
        for cisa_label in cv4.CISA_JUSTIFICATIONS:
            spdx3_val = cv4.CISA_TO_SPDX3_JUSTIFICATION[cisa_label]
            self.assertEqual(cv4.SPDX3_TO_CISA_JUSTIFICATION[spdx3_val], cisa_label)

        sha512 = "ef" * 64
        vulns = [
            {
                "id": f"CVE-2026-100{i}", "name": f"pkg{i}", "version": "1.0.0",
                "purl": f"pkg:pypi/pkg{i}@1.0.0", "sha512": sha512,
                "status": "not_affected", "justification": label, "explicit_attestation": True,
            }
            for i, label in enumerate(cv4.CISA_JUSTIFICATIONS, 1)
        ]
        csaf = cv4.build_csaf2_vex("demo-app", vulns, timestamp="2026-06-01T00:00:00Z")
        self.assertEqual(csaf["document"]["category"], "csaf_vex")
        self.assertEqual(csaf["document"]["csaf_version"], "2.0")
        self.assertTrue(any(n["category"] == "legal_disclaimer" for n in csaf["document"]["notes"]))

        emitted_labels = [v["flags"][0]["label"] for v in csaf["vulnerabilities"]]
        self.assertEqual(emitted_labels, list(cv4.CISA_JUSTIFICATIONS))
        for v in csaf["vulnerabilities"]:
            self.assertIn("known_not_affected", v["product_status"])
            self.assertEqual(v["threats"][0]["category"], "impact")

        # Verify PURL + SHA-512 in product_tree
        pt_entry = csaf["product_tree"]["full_product_names"][0]
        helper = pt_entry["product_identification_helper"]
        self.assertEqual(helper["purl"], "pkg:pypi/pkg1@1.0.0")
        self.assertEqual(helper["hashes"][0]["file_hashes"][0]["algorithm"], "sha512")
        self.assertEqual(helper["hashes"][0]["file_hashes"][0]["value"], sha512)

    def test_never_auto_emits_known_not_affected_without_verified_proof_or_kev_override(self) -> None:
        vulns = [
            {"id": "CVE-2026-2001", "name": "unverified", "version": "1.0", "status": "not_affected", "reachability": "Unreachable Dependency"},
            {"id": "CVE-2026-2002", "name": "kevpkg", "version": "1.0", "status": "not_affected", "explicit_attestation": True, "kev": True},
            {"id": "CVE-2026-2003", "name": "tier3pkg", "version": "1.0", "reachability": "Unreachable Function", "reachability_tier": 3, "reachability_verified": True},
        ]
        csaf = cv4.build_csaf2_vex("demo-app", vulns)
        by_cve = {v["cve"]: v for v in csaf["vulnerabilities"]}
        self.assertIn("under_investigation", by_cve["CVE-2026-2001"]["product_status"])
        self.assertNotIn("flags", by_cve["CVE-2026-2001"])
        self.assertIn("under_investigation", by_cve["CVE-2026-2002"]["product_status"])
        self.assertIn("known_not_affected", by_cve["CVE-2026-2003"]["product_status"])
        self.assertEqual(by_cve["CVE-2026-2003"]["flags"][0]["label"], "vulnerable_code_not_in_execute_path")


class TestUnblendedComplianceVerdictsAndSha512(unittest.TestCase):
    """Pillar 3: Unblended EU CRA / BSI TR-03183-2 v2.1 / CISA 2026 verdicts + SHA-512."""

    def test_compute_file_sha512_and_bsi_artifact_flags(self) -> None:
        payload = b"repo-guard-eu-cra-v4" * 4000
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "artifact.bin"
            target.write_bytes(payload)
            digest = cv4.compute_file_sha512(target)
            self.assertEqual(len(digest), 128)
            self.assertEqual(digest, hashlib.sha512(payload).hexdigest())

        self.assertEqual(cv4.classify_bsi_artifact_flags("runner.exe"), {"executable": True, "archive": False, "structured": False})
        self.assertEqual(cv4.classify_bsi_artifact_flags("pkg-1.0.tar.gz"), {"executable": False, "archive": True, "structured": False})
        self.assertEqual(cv4.classify_bsi_artifact_flags("wheel-1.0.whl"), {"executable": False, "archive": True, "structured": False})
        self.assertEqual(cv4.classify_bsi_artifact_flags("manifest.json"), {"executable": False, "archive": False, "structured": True})

    def test_bsi_rejects_spdx23_and_embedded_vulns_but_passes_clean_cdx16_and_spdx301(self) -> None:
        sha512 = "12" * 64
        c1 = SbomComponent(ecosystem="PyPI", name="httpx", version="0.27.2", manifest="uv.lock", hashes=[{"alg": "SHA-512", "content": sha512}], licenses=["BSD-3-Clause"], direct=True)
        inv = sbom.SbomInventory(project_name="svc", project_version="2.0.0", project_licenses=["MIT"], components=[c1])

        # 1. SPDX 2.3 -> EU CRA floor passes, BSI HARD REJECTS SPDX 2.x!
        spdx23 = sbom.build_spdx(inv)
        v_spdx2 = cv4.evaluate_compliance_frameworks(spdx23, security_txt_present=True)
        self.assertEqual(set(v_spdx2), {"eu_cra_floor", "bsi_tr_03183_2_v21", "cisa_2026_minimum_elements"})
        self.assertTrue(v_spdx2["eu_cra_floor"]["passed"])
        self.assertFalse(v_spdx2["bsi_tr_03183_2_v21"]["passed"])
        self.assertIn("unsupported_format_cdx16_or_spdx301_required", v_spdx2["bsi_tr_03183_2_v21"]["missing_fields"])

        # 2. Clean BSI CycloneDX 1.6 -> passes ALL 3 unblended frameworks!
        cdx_clean = sbom.build_cyclonedx(inv, profile="eu-cra")
        cdx_clean["components"][0]["supplier"] = {"name": "Encode OSS"}
        cdx_clean["components"][0]["externalReferences"] = [{"type": "distribution", "url": "https://pypi.org/project/httpx/"}]
        v_cdx = cv4.evaluate_compliance_frameworks(cdx_clean, security_txt_present=True)
        self.assertTrue(v_cdx["eu_cra_floor"]["passed"])
        self.assertTrue(v_cdx["bsi_tr_03183_2_v21"]["passed"])
        self.assertEqual(v_cdx["bsi_tr_03183_2_v21"]["score"], 100.0)
        self.assertTrue(v_cdx["cisa_2026_minimum_elements"]["passed"])
        self.assertEqual(v_cdx["cisa_2026_minimum_elements"]["score"], 100.0)

        # 3. Same CycloneDX 1.6 WITH embedded vulnerabilities[] -> BSI HARD PROHIBITS!
        cdx_dirty = json.loads(json.dumps(cdx_clean))
        cdx_dirty["vulnerabilities"] = [{"id": "CVE-2026-9999", "affects": [{"ref": c1.purl}]}]
        v_dirty = cv4.evaluate_compliance_frameworks(cdx_dirty, security_txt_present=True)
        self.assertFalse(v_dirty["bsi_tr_03183_2_v21"]["passed"])
        self.assertIn("prohibited_embedded_vulnerabilities", v_dirty["bsi_tr_03183_2_v21"]["missing_fields"])

        # 4. Clean BSI SPDX 3.0.1 JSON-LD with SHA-512 -> passes ALL 3 unblended frameworks!
        spdx3_inv = {
            "project_name": "svc", "project_version": "2.0.0", "project_licenses": ["MIT"],
            "components": [{
                "name": "httpx", "version": "0.27.2", "purl": "pkg:pypi/httpx@0.27.2",
                "hashes": [{"alg": "SHA-512", "content": sha512}], "effective_license": "BSD-3-Clause",
                "uri": "https://pypi.org/project/httpx/", "bsi_properties": _bsi_component_props("httpx-0.27.2.whl"),
            }],
        }
        spdx3_doc = cv4.build_spdx3_jsonld(spdx3_inv)
        v_spdx3 = cv4.evaluate_compliance_frameworks(spdx3_doc, security_txt_present=True)
        self.assertTrue(v_spdx3["eu_cra_floor"]["passed"])
        self.assertTrue(v_spdx3["bsi_tr_03183_2_v21"]["passed"])
        self.assertEqual(v_spdx3["bsi_tr_03183_2_v21"]["score"], 100.0)
        self.assertTrue(v_spdx3["cisa_2026_minimum_elements"]["passed"])
        self.assertEqual(v_spdx3["cisa_2026_minimum_elements"]["score"], 100.0)

        # Missing security.txt fails BSI specifically
        v_no_sec = cv4.evaluate_compliance_frameworks(spdx3_doc, security_txt_present=False)
        self.assertFalse(v_no_sec["bsi_tr_03183_2_v21"]["passed"])
        self.assertIn("security_txt", v_no_sec["bsi_tr_03183_2_v21"]["missing_fields"])

        # SPDX 3.0.1 with embedded security VEX node is rejected by BSI
        spdx3_embedded = json.loads(json.dumps(spdx3_doc))
        spdx3_embedded["@graph"].append({"type": "security_Vulnerability", "spdxId": "urn:v:1"})
        v_emb = cv4.evaluate_compliance_frameworks(spdx3_embedded, security_txt_present=True)
        self.assertFalse(v_emb["bsi_tr_03183_2_v21"]["passed"])
        self.assertIn("prohibited_embedded_vulnerabilities", v_emb["bsi_tr_03183_2_v21"]["missing_fields"])

        # EU CRA retention < 10 years fails eu_cra_floor independently
        v_ret = cv4.evaluate_compliance_frameworks(spdx3_doc, security_txt_present=True, retention_years=5)
        self.assertFalse(v_ret["eu_cra_floor"]["passed"])
        self.assertIn("retention_policy_10y", v_ret["eu_cra_floor"]["missing_fields"])
        self.assertTrue(v_ret["bsi_tr_03183_2_v21"]["passed"])

        # Empty/unknown SBOM fails all 3 frameworks cleanly
        v_unk = cv4.evaluate_compliance_frameworks({})
        self.assertFalse(v_unk["eu_cra_floor"]["passed"])
        self.assertFalse(v_unk["bsi_tr_03183_2_v21"]["passed"])
        self.assertEqual(len(v_unk["cisa_2026_minimum_elements"]["missing_fields"]), 17)


class TestOfflineSigstoreProvenanceVerifier(unittest.TestCase):
    """Pillar 4: Offline .sigstore / in-toto / SLSA v1.0 Provenance Policy Verifier."""

    def test_matching_bundle_passes_policy_and_extracts_der_claims(self) -> None:
        sha = "9" * 64
        san = "https://github.com/acme/widget/.github/workflows/release.yml@refs/tags/v1.0.0"
        issuer = "https://token.actions.githubusercontent.com"
        bundle = _make_sigstore_bundle(sha256=sha, repo="https://github.com/acme/widget", commit="abc123def", san=san, issuer=issuer)

        res = cv4.verify_provenance_bundle(
            bundle,
            artifact_sha256=sha,
            expected_source_repo="https://github.com/acme/widget.git",
            expected_commit="abc123def",
            cert_identity=san,
            cert_oidc_issuer=issuer,
        )
        self.assertTrue(res["policy_passed"])
        self.assertTrue(res["verified"])
        self.assertFalse(res["crypto_verified"])
        self.assertEqual(res["verification_mode"], "offline_policy_only")
        self.assertEqual(res["cert_identity"], san)
        self.assertEqual(res["cert_oidc_issuer"], issuer)
        self.assertTrue(res["has_rekor_or_timestamp"])
        self.assertEqual(res["failures"], [])

    def test_catches_digest_mismatch_wrong_repo_wrong_identity_and_missing_tlog(self) -> None:
        bundle = _make_sigstore_bundle(sha256="a" * 64, repo="https://github.com/acme/widget", commit="11112222")

        r_sha = cv4.verify_provenance_bundle(bundle, artifact_sha256="b" * 64)
        self.assertFalse(r_sha["verified"])
        self.assertTrue(any("artifact_sha256_mismatch" in f for f in r_sha["failures"]))

        r_repo = cv4.verify_provenance_bundle(bundle, expected_source_repo="https://github.com/other/repo")
        self.assertFalse(r_repo["verified"])
        self.assertTrue(any("source_repo_mismatch" in f for f in r_repo["failures"]))

        r_id = cv4.verify_provenance_bundle(bundle, cert_identity="https://github.com/evil/repo/.github/workflows/ci.yml")
        self.assertFalse(r_id["verified"])
        self.assertTrue(any("cert_identity_mismatch" in f for f in r_id["failures"]))

        no_tlog = _make_sigstore_bundle(include_tlog=False)
        r_tlog = cv4.verify_provenance_bundle(no_tlog, artifact_sha256="a" * 64)
        self.assertFalse(r_tlog["verified"])
        self.assertIn("missing_rekor_or_rfc3161_timestamp", r_tlog["failures"])

    def test_loads_sigstore_bundle_from_file_and_rejects_bad_payload_type(self) -> None:
        bad_bundle = _make_sigstore_bundle(payload_type="application/json")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "release.sigstore"
            path.write_text(json.dumps(bad_bundle), encoding="utf-8")
            res = cv4.verify_provenance_bundle(path)
            self.assertFalse(res["verified"])
            self.assertTrue(any("invalid_payload_type" in f for f in res["failures"]))

    def test_commit_and_oidc_issuer_mismatch_and_rfc3161_timestamp_acceptance(self) -> None:
        bundle = _make_sigstore_bundle(include_tlog=False, commit="cafebabe")
        bundle["verificationMaterial"]["timestampVerificationData"] = {"rfc3161Timestamps": [{"signedTimestamp": "AA=="}]}
        ok = cv4.verify_provenance_bundle(bundle, artifact_sha256="a" * 64, expected_commit="cafebabe")
        self.assertTrue(ok["verified"])
        self.assertTrue(ok["has_rekor_or_timestamp"])

        bad_commit = cv4.verify_provenance_bundle(bundle, expected_commit="00000000")
        self.assertFalse(bad_commit["verified"])
        self.assertTrue(any("commit_mismatch" in f for f in bad_commit["failures"]))

        bad_issuer = cv4.verify_provenance_bundle(bundle, cert_oidc_issuer="https://accounts.google.com")
        self.assertFalse(bad_issuer["verified"])
        self.assertTrue(any("cert_oidc_issuer_mismatch" in f for f in bad_issuer["failures"]))

        bad_json = cv4.verify_provenance_bundle("{not-json")
        self.assertFalse(bad_json["verified"])
        self.assertTrue(any("invalid_bundle_json" in f for f in bad_json["failures"]))


class TestSpdxLicenseParserAndCopyleftDag(unittest.TestCase):
    """Pillar 5: Strict SPDX recursive-descent parser & transitive copyleft DAG."""

    def test_spdx_parser_strict_grammar_and_legacy_normalization(self) -> None:
        p_legacy = cv4.parse_spdx_expression("GPL-2.0+")
        self.assertTrue(p_legacy["valid"])
        self.assertEqual(p_legacy["normalized"], "GPL-2.0-or-later")

        p_with = cv4.parse_spdx_expression("Apache-2.0 WITH LLVM-exception")
        self.assertTrue(p_with["valid"])
        self.assertEqual(p_with["normalized"], "Apache-2.0 WITH LLVM-exception")

        # Strict syntax rejections
        for bad in ("GPL-2.0 +", "MIT or Apache-2.0", "MIT and ISC", "Apache-2.0WITHLLVM-exception", "Apache 2", "BSD", ""):
            res = cv4.parse_spdx_expression(bad)
            self.assertFalse(res["valid"], f"Expected invalid for {bad!r}")
            self.assertTrue(res["review_required"], f"Expected review_required for {bad!r}")

        for custom in ("LicenseRef-Custom", "NOASSERTION", "NONE"):
            res = cv4.parse_spdx_expression(custom)
            self.assertTrue(res["review_required"])

    def test_license_policy_or_election_and_denial_and_fail_closed_review(self) -> None:
        comps = [
            {"name": "dual_ok", "version": "1.0", "license": "(MIT OR AGPL-3.0-only)"},
            {"name": "both_bad", "version": "1.0", "license": "(MIT AND GPL-3.0-only)"},
            {"name": "informal_apache", "version": "1.0", "license": "Apache 2"},
            {"name": "custom_ref", "version": "1.0", "license": "LicenseRef-Custom"},
            {"name": "with_ok", "version": "1.0", "license": "Apache-2.0 WITH LLVM-exception"},
        ]
        ev = cv4.evaluate_license_policy(comps)
        by_name = {c["name"]: c for c in ev["components"]}

        self.assertEqual(by_name["dual_ok"]["status"], "allowed")
        self.assertEqual(by_name["dual_ok"]["effective_license"], "MIT")
        self.assertEqual(by_name["with_ok"]["status"], "allowed")
        self.assertEqual(by_name["with_ok"]["effective_license"], "Apache-2.0 WITH LLVM-exception")

        self.assertEqual(by_name["both_bad"]["status"], "denied")
        self.assertIn("both_bad", ev["denied"])

        self.assertEqual(by_name["informal_apache"]["status"], "review_required")
        self.assertEqual(by_name["custom_ref"]["status"], "review_required")
        self.assertEqual(set(ev["review_required"]), {"informal_apache", "custom_ref"})
        self.assertFalse(ev["passed"])

    def test_transitive_copyleft_dag_witness_path_ignores_dev_and_elected_dual(self) -> None:
        comps = [
            {"name": "pkg_a", "version": "1.0", "license": "MIT", "direct": True, "dependencies": ["pkg_b", "pkg_dual"]},
            {"name": "pkg_b", "version": "2.0", "license": "AGPL-3.0-only", "direct": False, "dependencies": []},
            {"name": "pkg_dual", "version": "1.0", "license": "(MIT OR AGPL-3.0-only)", "direct": False, "dependencies": []},
            {"name": "pkg_dev", "version": "1.0", "license": "GPL-3.0-only", "direct": True, "dev": True, "dependencies": []},
        ]
        ev = cv4.evaluate_license_policy(comps, project_name="app")
        witnesses = [c["witness"] for c in ev["copyleft_conflicts"]]
        self.assertEqual(witnesses, ["app -> pkg_a -> pkg_b [AGPL-3.0-only]"])
        self.assertEqual(ev["copyleft_conflicts"][0]["path"], ["app", "pkg_a", "pkg_b"])

    def test_spdx_precedence_and_binds_tighter_than_or(self) -> None:
        parsed = cv4.parse_spdx_expression("MIT OR Apache-2.0 AND GPL-3.0-only")
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["normalized"], "(MIT OR (Apache-2.0 AND GPL-3.0-only))")
        ev = cv4.evaluate_license_policy([{"name": "prec_pkg", "version": "1.0", "license": "MIT OR Apache-2.0 AND GPL-3.0-only"}])
        self.assertTrue(ev["passed"])
        self.assertEqual(ev["components"][0]["effective_license"], "MIT")


class TestUpgradeBlastRadiusEstimator(unittest.TestCase):
    """Pillar 6: Upgrade blast-radius estimator (Python AST & TypeScript .d.ts)."""

    def test_removed_unused_symbol_is_safe_auto_bump(self) -> None:
        old_src = {"lib.py": "def keep(x):\n    return x\ndef obsolete(y):\n    return y\n"}
        new_src = {"lib.py": "def keep(x):\n    return x\n"}
        callers = {"app.py": "from lib import keep\nkeep(1)\n"}
        res = cv4.estimate_upgrade_impact(old_src, new_src, callers, package_name="mylib")
        self.assertEqual(res["classification"], "SAFE_AUTO_BUMP")
        self.assertEqual(len(res["breaking_changes"]), 1)
        self.assertEqual(res["breaking_changes"][0]["symbol"], "obsolete")
        self.assertEqual(res["affected_count"], 0)

    def test_renamed_parameter_on_called_symbol_is_contained_impact(self) -> None:
        old_src = {"client.py": "def send(url, timeout=10):\n    return url\n"}
        new_src = {"client.py": "def send(endpoint, timeout=10):\n    return endpoint\n"}
        callers = {"service.py": "import client\ndef run():\n    return client.send('https://x', timeout=5)\n"}
        res = cv4.estimate_upgrade_impact(old_src, new_src, callers, package_name="client")
        self.assertEqual(res["classification"], "CONTAINED_IMPACT")
        self.assertEqual(res["affected_count"], 1)
        hit = res["affected_call_sites"][0]
        self.assertEqual(hit["file"], "service.py")
        self.assertEqual(hit["line"], 3)
        self.assertEqual(hit["symbol"], "send")
        self.assertEqual(hit["change"], "renamed_parameter")

    def test_widespread_break_is_high_blast_radius(self) -> None:
        old_src = {"core.py": "def parse(text):\n    return text\n"}
        new_src = {"core.py": "def parse(text, strict):\n    return text\n"}
        callers = {f"mod_{i}.py": "from core import parse\nparse('a')\n" for i in range(5)}
        res = cv4.estimate_upgrade_impact(old_src, new_src, callers, package_name="core")
        self.assertEqual(res["classification"], "HIGH_BLAST_RADIUS")
        self.assertEqual(res["affected_count"], 5)
        self.assertEqual(len(res["affected_files"]), 5)

    def test_typescript_dts_exported_break_detected(self) -> None:
        old_dts = {"index.d.ts": "export interface AuthOpts { secret: string; }\nexport declare function verifyToken(raw: string, opts?: AuthOpts): boolean;\n"}
        new_dts = {"index.d.ts": "export declare function verifyToken(jwt: string, opts: object): boolean;\n"}
        callers = {"auth.ts": "function check(cfg: AuthOpts) {\n  return verifyToken('abc', cfg);\n}\n"}
        res = cv4.estimate_upgrade_impact(old_dts, new_dts, callers, package_name="jwt-kit")
        self.assertEqual(res["language"], "typescript")
        self.assertEqual(res["classification"], "CONTAINED_IMPACT")
        broken_syms = {b["symbol"] for b in res["breaking_changes"]}
        self.assertEqual(broken_syms, {"AuthOpts", "verifyToken"})
        hit_syms = {h["symbol"] for h in res["affected_call_sites"]}
        self.assertEqual(hit_syms, {"AuthOpts", "verifyToken"})

    def test_directory_path_loading_and_class_init_break(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_dir, new_dir, app_dir = root / "old", root / "new", root / "app"
            for d in (old_dir, new_dir, app_dir):
                d.mkdir()
            (old_dir / "sdk.py").write_text("class Client:\n    def __init__(self, host, retries=3):\n        pass\n", encoding="utf-8")
            (new_dir / "sdk.py").write_text("class Client:\n    def __init__(self, host, retries):\n        pass\n", encoding="utf-8")
            (app_dir / "main.py").write_text("from sdk import Client\nc = Client('api.local')\n", encoding="utf-8")
            res = cv4.estimate_upgrade_impact(old_dir, new_dir, app_dir, package_name="sdk")
            self.assertEqual(res["classification"], "CONTAINED_IMPACT")
            self.assertEqual(res["breaking_changes"][0]["change"], "removed_default")
            self.assertEqual(res["affected_call_sites"][0]["symbol"], "Client.__init__")
            self.assertEqual(res["affected_call_sites"][0]["line"], 2)


if __name__ == "__main__":
    unittest.main()
