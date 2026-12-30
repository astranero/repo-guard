#!/usr/bin/env python3
"""Verification tests for P0-10 CI Actions & Release Supply Chain hardening."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestP010CiAndReleaseSupplyChain(unittest.TestCase):
    """Verify Node-24 upload-sarif, frozen CI installs, timeouts, fork-safe comments, and SLSA/SBOM release."""

    def test_repo_guard_action_uses_node24_upload_sarif_v4(self) -> None:
        action = (ROOT_DIR / ".github" / "actions" / "repo-guard-action" / "action.yml").read_text(encoding="utf-8")
        self.assertIn("github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c", action)
        self.assertNotIn("v3.39.5", action)

    def test_ci_workflow_has_timeouts_and_frozen_uv_lock_installs(self) -> None:
        import contract_guard as cg

        yaml_mod = cg.import_yaml_module()
        self.assertIsNotNone(yaml_mod)
        ci = yaml_mod.safe_load((ROOT_DIR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
        jobs = ci["jobs"]
        for name, job in jobs.items():
            self.assertIn("timeout-minutes", job, f"CI job {name} missing timeout-minutes")
            self.assertGreater(int(job["timeout-minutes"]), 0)
        raw = (ROOT_DIR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("uv sync --frozen", raw)

    def test_slop_check_guards_fork_pr_comments(self) -> None:
        raw = (ROOT_DIR / ".github" / "workflows" / "slop-check.yml").read_text(encoding="utf-8")
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", raw)
        self.assertIn("timeout-minutes:", raw)

    def test_release_workflow_emits_cyclonedx_sbom_and_slsa_provenance(self) -> None:
        import contract_guard as cg

        yaml_mod = cg.import_yaml_module()
        raw = (ROOT_DIR / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        rel = yaml_mod.safe_load(raw)
        build_perms = rel["jobs"]["build"]["permissions"]
        self.assertEqual(build_perms.get("id-token"), "write")
        self.assertEqual(build_perms.get("attestations"), "write")
        self.assertEqual(build_perms.get("contents"), "read")
        self.assertIn("actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8", raw)
        self.assertIn(".cdx.json", raw)

    def test_repo_iac_scan_passes_with_zero_findings(self) -> None:
        import iac_scanner

        rep = iac_scanner.analyze_iac(ROOT_DIR)
        self.assertEqual(rep["findings"], [], rep["findings"])


if __name__ == "__main__":
    unittest.main()
