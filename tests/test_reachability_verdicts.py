#!/usr/bin/env python3
"""Tests for Slice 1A-2: 4-verdict reachability, fail-closed VEX, BSI artifact flags & NIST SP 800-218A."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


class TestFourVerdictReachabilityAndVex(unittest.TestCase):
    """Verify strict 4-verdict model (`reachable`, `conditionally_reachable`, `unreachable`, `unknown`)."""

    def test_four_verdict_classification_and_unknown_never_auto_vex(self) -> None:
        import reachability_verdicts as rv

        self.assertEqual(
            rv.classify_verdict({
                "tier": "TIER_3_TRANSITIVE", "reachable": True,
                "paths": [["app.py:1", "pkg.vuln"]], "has_symbols": True,
            })["verdict"],
            rv.VERDICT_REACHABLE,
        )
        self.assertEqual(
            rv.classify_verdict({
                "tier": "TIER_3_DYNAMIC", "reachable": False,
                "dynamic_blockers": [{"kind": "getattr"}], "has_symbols": True,
            })["verdict"],
            rv.VERDICT_UNKNOWN,
        )
        # Missing symbols in a candidate prod subgraph MUST be `unknown`, never `unreachable`.
        sym_missing = rv.classify_verdict({
            "tier": "TIER_1_LOCKFILE", "reachable": False, "paths": [],
            "candidate_packages": ["pkg-a", "pkg-b"], "has_symbols": False,
            "test_roots_excluded": True,
        })
        self.assertEqual(sym_missing["verdict"], rv.VERDICT_UNKNOWN)
        self.assertFalse(sym_missing["auto_vex_not_affected"])

        # Conditional/isolated exposure yields `conditionally_reachable` and blocks auto not_affected.
        cond = rv.classify_verdict({
            "tier": "TIER_2_DIRECT", "reachable": False, "conditional": True,
            "has_symbols": True, "test_roots_excluded": True,
        })
        self.assertEqual(cond["verdict"], rv.VERDICT_CONDITIONALLY_REACHABLE)
        self.assertFalse(cond["auto_vex_not_affected"])

        # Proven static non-reachability with inspected symbols & zero blockers yields `unreachable`.
        proven = rv.classify_verdict({
            "tier": "TIER_1_LOCKFILE", "reachable": False, "paths": [],
            "dynamic_blockers": [], "native_hits": [], "uninspected_packages": [],
            "has_symbols": True, "test_roots_excluded": True,
        })
        self.assertEqual(proven["verdict"], rv.VERDICT_UNREACHABLE)
        self.assertTrue(proven["auto_vex_not_affected"])

    def test_transitive_reachability_without_symbols_in_prod_subgraph_is_unknown(self) -> None:
        import transitive_reachability as tr

        tr.clear_summary_cache()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
            (root / "uv.lock").write_text(
                'version = 1\n[[package]]\nname = "pkg_a"\nversion = "1.0.0"\n'
                'dependencies = [{ name = "pkg_b" }]\n[[package]]\nname = "pkg_b"\nversion = "2.0.0"\n',
                encoding="utf-8",
            )
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("import pkg_a\npkg_a.run()\n", encoding="utf-8")
            (sp / "pkg_a").mkdir(parents=True)
            (sp / "pkg_a" / "__init__.py").write_text("import pkg_b\ndef run(): return pkg_b.fn()\n", encoding="utf-8")
            (sp / "pkg_b").mkdir(parents=True)
            (sp / "pkg_b" / "__init__.py").write_text("def fn(): return 1\n", encoding="utf-8")

            report = tr.analyze_transitive_reachability(
                root, [{"id": "CVE-2026-0001", "package": "pkg_b"}],
            )
            res = report["results"][0]
            self.assertEqual(res["verdict"], "unknown")
            self.assertFalse(res["auto_vex_not_affected"])
            self.assertFalse(tr.can_auto_emit_vex_not_affected(res))

    def test_vex_fails_closed_when_dynamic_blockers_or_unknown_verdict_present(self) -> None:
        import vex

        doc = vex.build_openvex("demo", [
            {
                "name": "libx", "version": "1.0.0", "ids": ["CVE-2026-1111"],
                "reachability": "Unreachable Dependency", "verdict": "unknown",
                "dynamic_blocker_count": 1, "auto_vex_not_affected": False,
            },
            {
                "name": "libnative", "version": "1.0.0", "ids": ["CVE-2026-2222"],
                "reachability": "Unreachable Dependency", "verdict": "reachable",
                "native_hits": [{"library": "libssl", "cve": "CVE-2026-2222"}],
            },
            {
                "name": "libsafe", "version": "1.0.0", "ids": ["CVE-2026-3333"],
                "reachability": "Unreachable Dependency", "verdict": "unreachable",
                "auto_vex_not_affected": True,
            },
        ])
        by_cve = {s["vulnerability"]["name"]: s for s in doc["statements"]}
        self.assertEqual(by_cve["CVE-2026-1111"]["status"], "under_investigation")
        self.assertEqual(by_cve["CVE-2026-2222"]["status"], "affected")
        self.assertEqual(by_cve["CVE-2026-3333"]["status"], "not_affected")
        self.assertEqual(by_cve["CVE-2026-1111"]["x_repo_guard_horizon"]["verdict"], "unknown")

    def test_sbom_eu_cra_uses_bsi_artifact_flag_classifier(self) -> None:
        import sbom

        inv = sbom.SbomInventory(
            project_name="demo",
            project_version="1.0.0",
            components=[
                sbom.SbomComponent(name="helper.exe", version="1.0.0", ecosystem="Generic", manifest="bin", purl="pkg:generic/helper.exe@1.0.0"),
                sbom.SbomComponent(name="requests", version="2.32.3", ecosystem="PyPI", manifest="requirements.txt", purl="pkg:pypi/requests@2.32.3"),
            ],
        )
        cdx = sbom.build_cyclonedx(inv, profile="eu-cra")
        comps = {c["name"]: {p["name"]: p["value"] for p in c["properties"]} for c in cdx["components"]}
        self.assertEqual(comps["helper.exe"]["bsi:component:executable"], "true")
        self.assertEqual(comps["helper.exe"]["bsi:component:archive"], "false")
        self.assertEqual(comps["requests"]["bsi:component:executable"], "false")
        self.assertEqual(comps["requests"]["bsi:component:archive"], "true")


class TestNistSp800218aComplianceMap(unittest.TestCase):
    """Verify NIST SP 800-218A (Generative AI SSDF) and OWASP ASVS 5.0 control mapping."""

    def test_nist_800_218a_and_asvs5_mapping_scores_controls_and_gaps(self) -> None:
        import nist_ssdf_map as nsm

        full_report = nsm.evaluate_nist_800_218a(
            sbom_verdicts={"eu_cra_floor": {"passed": True}, "bsi_tr_03183_2_v21": {"passed": True}},
            has_vex=True,
            has_provenance_policy=True,
            has_sast_and_taint=True,
            has_ai_guard=True,
            has_malware_gate=True,
            has_signed_feeds=True,
        )
        self.assertTrue(full_report["passed"])
        self.assertEqual(full_report["score"], 100.0)
        control_ids = {c["id"] for c in full_report["controls"]}
        for required in ("PO.1.1", "PS.1", "PW.4", "PW.7", "PW.8", "RV.1"):
            self.assertIn(required, control_ids)
        self.assertIn("owasp_asvs_5", full_report)

        partial = nsm.evaluate_nist_800_218a(
            sbom_verdicts={"eu_cra_floor": {"passed": False}, "bsi_tr_03183_2_v21": {"passed": False}},
            has_vex=False,
            has_provenance_policy=False,
            has_sast_and_taint=True,
            has_ai_guard=False,
            has_malware_gate=False,
            has_signed_feeds=False,
        )
        self.assertFalse(partial["passed"])
        self.assertLess(partial["score"], 50.0)
        self.assertTrue(len(partial["missing_controls"]) >= 4)


if __name__ == "__main__":
    unittest.main()
