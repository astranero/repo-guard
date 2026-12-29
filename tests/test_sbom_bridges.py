#!/usr/bin/env python3
"""Tests for Slice 2.3: SBOM, Container/Artifact & EU CRA OSS bridges (syft/cdxgen/grype/sbomqs)."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _golden_syft_cdx() -> dict:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": "urn:uuid:11111111-1111-1111-1111-111111111111",
        "metadata": {
            "timestamp": "2026-12-29T00:00:00Z",
            "tools": {"components": [{"name": "syft", "version": "1.18.0"}]},
            "component": {"type": "container", "name": "acme/api", "version": "1.2.3"},
        },
        "components": [
            {"type": "library", "name": "openssl", "version": "3.0.15", "purl": "pkg:deb/debian/openssl@3.0.15"},
        ],
        "vulnerabilities": [{"id": "CVE-2026-0001"}],
    }


def _golden_grype_json() -> str:
    return json.dumps({
        "matches": [{
            "vulnerability": {"id": "CVE-2026-12345", "severity": "Critical", "fix": {"versions": ["3.0.16"]}},
            "artifact": {"name": "openssl", "version": "3.0.15"},
        }],
    })


def _golden_sbomqs_json() -> str:
    return json.dumps({
        "files": [{
            "file_name": "sbom.json",
            "spec": "cyclonedx",
            "spec_version": "1.6",
            "avg_score": 8.75,
            "scores": [{"category": "BSI", "feature": "comp_with_checksums", "score": 10.0}],
        }],
    })


class TestSbomBridges(unittest.TestCase):
    """Verify syft, cdxgen, grype, sbomqs, BSI split, and deployable SHA-512 artifact hashing."""

    def test_syft_container_and_artifact_with_bsi_zero_vuln_split_and_real_sha512(self) -> None:
        import bridge_registry as br
        import sbom_bridges as sbr

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wheel = root / "demo-1.0.0-py3-none-any.whl"
            wheel.write_bytes(b"fake-wheel-binary-payload")
            expected_sha512 = hashlib.sha512(b"fake-wheel-binary-payload").hexdigest()

            fake_syft = mock.Mock(returncode=0, stdout=json.dumps(_golden_syft_cdx()), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/syft" if n == "syft" else None), \
                 mock.patch("subprocess.run", return_value=fake_syft) as run_mock:
                res = sbr.generate_sbom_with_engine(
                    root, engine="auto", fmt="cyclonedx", profile="eu-cra",
                    image="ghcr.io/acme/api:1.2.3", artifact=str(wheel),
                    policy=br.BridgePolicy(mode="auto"),
                )

            self.assertEqual(res["engine"], "syft")
            self.assertEqual(res["mode"], "oss")
            self.assertIn("ghcr.io/acme/api:1.2.3", run_mock.call_args.args[0])
            doc = res["document"]
            # BSI TR-03183-2 Section 3.1: embedded vulnerabilities stripped out!
            self.assertNotIn("vulnerabilities", doc)
            self.assertEqual(len(res["stripped_vulnerabilities"]), 1)
            root_comp = doc["metadata"]["component"]
            self.assertEqual(root_comp["hashes"][0]["alg"], "SHA-512")
            self.assertEqual(root_comp["hashes"][0]["content"], expected_sha512)
            props = {p["name"]: p["value"] for p in root_comp["properties"]}
            self.assertEqual(props["bsi:component:filename"], wheel.name)
            self.assertEqual(props["bsi:component:archive"], "true")
            self.assertIn("EN 40000", res["legal_note"])

    def test_cdxgen_bridge_and_builtin_fallback(self) -> None:
        import bridge_registry as br
        import sbom_bridges as sbr

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "1.0.0"\n', encoding="utf-8")

            def _fake_cdxgen(argv, **kwargs):
                out_idx = argv.index("-o") + 1
                Path(argv[out_idx]).write_text(json.dumps(_golden_syft_cdx()), encoding="utf-8")
                return mock.Mock(returncode=0, stdout="", stderr="")

            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/cdxgen" if n == "cdxgen" else None), \
                 mock.patch("subprocess.run", side_effect=_fake_cdxgen):
                res = sbr.generate_sbom_with_engine(root, engine="auto", fmt="cyclonedx", profile="eu-cra")
            self.assertEqual(res["engine"], "cdxgen")
            self.assertEqual(res["mode"], "oss")
            self.assertNotIn("vulnerabilities", res["document"])

            # Builtin fallback when no external binary available
            with mock.patch("shutil.which", return_value=None):
                fb = sbr.generate_sbom_with_engine(root, engine="auto", fmt="cyclonedx", profile="eu-cra", policy=br.BridgePolicy(mode="auto"))
            self.assertEqual(fb["engine"], "builtin")
            self.assertEqual(fb["mode"], "fallback")

    def test_grype_matching_and_sbomqs_validation(self) -> None:
        import sbom_bridges as sbr

        fake_grype = mock.Mock(returncode=0, stdout=_golden_grype_json(), stderr="")
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/grype" if n == "grype" else None), \
             mock.patch("subprocess.run", return_value=fake_grype):
            gres = sbr.run_grype_sbom_bridge(_golden_syft_cdx())
        self.assertTrue(gres.used)
        self.assertEqual(gres.findings[0]["severity"], "critical")
        self.assertEqual(gres.findings[0]["rule_id"], "grype/CVE-2026-12345")
        self.assertEqual(gres.findings[0]["fixed_version"], "3.0.16")

        fake_sbomqs = mock.Mock(returncode=0, stdout=_golden_sbomqs_json(), stderr="")
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/sbomqs" if n == "sbomqs" else None), \
             mock.patch("subprocess.run", return_value=fake_sbomqs):
            vres = sbr.validate_sbom_external(_golden_syft_cdx())
        self.assertTrue(vres["sbomqs"]["used"])
        self.assertEqual(vres["sbomqs"]["score"], 8.75)
        self.assertIn("bsi_tr_03183_2_v21", vres["internal"])

    def test_builtin_uv_lock_url_and_spdx3_bsi_properties_plus_cli_and_mcp(self) -> None:
        import agent_mcp_tools
        import compliance_v4
        import sbom

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "1.0.0"\nlicense = {text = "MIT"}\n', encoding="utf-8")
            (root / "uv.lock").write_text(
                'version = 1\n\n[[package]]\nname = "click"\nversion = "8.1.7"\n'
                'sdist = { url = "https://files.pythonhosted.org/click-8.1.7.tar.gz", hash = "sha256:' + "a" * 64 + '" }\n',
                encoding="utf-8",
            )
            inv = sbom.collect_inventory(root)
            self.assertEqual(inv.components[0].download_url, "https://files.pythonhosted.org/click-8.1.7.tar.gz")
            cdx = sbom.build_cyclonedx(inv, profile="eu-cra")
            self.assertEqual(cdx["components"][0]["externalReferences"][0]["url"], "https://files.pythonhosted.org/click-8.1.7.tar.gz")

            spdx3 = compliance_v4.build_spdx3_jsonld(inv)
            fw = compliance_v4.evaluate_compliance_frameworks(spdx3)
            self.assertNotIn("bsi_component_properties", fw["bsi_tr_03183_2_v21"]["missing_fields"])
            self.assertNotIn("component_uri", fw["bsi_tr_03183_2_v21"]["missing_fields"])

            # CLI sbom --validate & MCP rg_generate_sbom
            with mock.patch("shutil.which", return_value=None):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = sbom.main([str(root), "--profile", "eu-cra", "--validate", "--no-sca"])
                self.assertEqual(rc, 0)
                cli_out = json.loads(buf.getvalue())
                self.assertIn("validation", cli_out)
                self.assertEqual(cli_out["engine"], "builtin")

                mcp_out = agent_mcp_tools._mcp_generate_sbom(
                    {"path": str(root), "profile": "eu-cra", "include_sca": False, "validate": True}, root,
                )
                self.assertEqual(mcp_out["engine"], "builtin")
                self.assertIsNotNone(mcp_out["validation"])
                self.assertIn("EN 40000", mcp_out["legal_note"])


if __name__ == "__main__":
    unittest.main()
