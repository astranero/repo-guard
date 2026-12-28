#!/usr/bin/env python3
"""Tests for Slice 1C: Opengrep-first LGPL-2.1 SAST bridge with Semgrep fallback & local rulesets."""
from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import security_bridge  # noqa: E402
import security_updater  # noqa: E402
import slopsquat_guard  # noqa: E402


class TestOpengrepFirstSastBridge(unittest.TestCase):
    """Verify Opengrep preference, env override, offline ruleset discovery, and Semgrep fallback."""

    def test_engine_resolution_prefers_opengrep_and_respects_override(self) -> None:
        def fake_which(name: str) -> str | None:
            return {"opengrep": "/opt/homebrew/bin/opengrep", "semgrep": "/usr/local/bin/semgrep"}.get(name)

        with mock.patch("shutil.which", side_effect=fake_which):
            self.assertEqual(security_bridge.resolve_sast_engine(), ("opengrep", "/opt/homebrew/bin/opengrep"))
            self.assertEqual(security_bridge.active_engine(), "opengrep")
            self.assertTrue(security_bridge.available())
            with mock.patch.dict(os.environ, {"REPO_GUARD_SAST_ENGINE": "semgrep"}, clear=False):
                self.assertEqual(security_bridge.resolve_sast_engine(), ("semgrep", "/usr/local/bin/semgrep"))

        with mock.patch("shutil.which", side_effect=lambda n: "/usr/local/bin/semgrep" if n == "semgrep" else None):
            self.assertEqual(security_bridge.resolve_sast_engine(), ("semgrep", "/usr/local/bin/semgrep"))

        with mock.patch("shutil.which", return_value=None):
            self.assertEqual(security_bridge.resolve_sast_engine(), (None, None))
            self.assertFalse(security_bridge.available())

    def test_run_sast_engine_invokes_opengrep_with_intrafile_taint_and_tags_engine(self) -> None:
        sample_out = json.dumps({
            "results": [{
                "check_id": "python.lang.security.audit.sqli",
                "path": "app.py",
                "start": {"line": 12},
                "extra": {"severity": "ERROR", "message": "SQL injection", "metadata": {"cwe": ["CWE-89"]}},
            }]
        })
        fake_proc = mock.Mock(returncode=0, stdout=sample_out, stderr="")
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/opengrep" if n == "opengrep" else None):
            with mock.patch("subprocess.run", return_value=fake_proc) as run_mock:
                findings = security_bridge.run_sast_engine(["app.py"], config="auto")

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].engine, "opengrep")
        self.assertEqual(findings[0].to_dict()["engine"], "opengrep")
        called_cmd = run_mock.call_args[0][0]
        self.assertEqual(called_cmd[0], "/opt/bin/opengrep")
        self.assertIn("--taint-intrafile", called_cmd)
        self.assertFalse(run_mock.call_args[1].get("shell", False))

    def test_local_cached_sast_rules_directory_used_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rules_dir = pathlib.Path(tmp) / "feeds" / "sast-rules"
            rules_dir.mkdir(parents=True)
            (rules_dir / "custom.yaml").write_text("rules: []\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                resolved = security_bridge.default_sast_config("auto")
                self.assertEqual(resolved, str(rules_dir.resolve()))

    def test_doctor_and_updater_include_opengrep(self) -> None:
        self.assertIn("opengrep", security_updater.MANAGED_TOOLS)
        with mock.patch.object(security_bridge, "resolve_sast_engine", return_value=("opengrep", "/opt/bin/opengrep")):
            chk = slopsquat_guard._doctor_check_semgrep()
            self.assertEqual(chk["status"], "ok")
            self.assertIn("Opengrep", chk["detail"])


if __name__ == "__main__":
    unittest.main()
