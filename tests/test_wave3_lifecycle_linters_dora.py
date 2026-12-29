#!/usr/bin/env python3
"""Tests for Wave 3A: Dependency-Track, Cooldowns, MCP Binary Pinning, Linters, Toolchain & DORA 7."""
from __future__ import annotations

import base64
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


class TestDependencyTrackBridge(unittest.TestCase):
    """Verify HTTPS enforcement, env-key auth, and SBOM/VEX upload payloads."""

    def test_rejects_insecure_http_and_uploads_base64_sbom_and_vex(self) -> None:
        import dtrack_bridge as dt

        bad = dt.push_sbom_to_dtrack({"bomFormat": "CycloneDX"}, project_name="app", url="http://dtrack.evil.com", api_key="k")
        self.assertFalse(bad["ok"])
        self.assertIn("non-HTTPS", bad["error"])

        captured: list[dict] = []

        class _FakeResp:
            status = 200
            reason = "OK"
            def read(self, _n=-1): return b'{"token": "tok-123"}'

        class _FakeConn:
            def __init__(self, host, port=443, **_kw):
                self._host = host
            def request(self, method, path, body=b"", headers=None):
                captured.append({
                    "method": method, "url": f"https://{self._host}{path}",
                    "key": (headers or {}).get("X-Api-Key"), "body": json.loads(body.decode("utf-8")),
                })
            def getresponse(self): return _FakeResp()
            def close(self): return None

        with mock.patch("http.client.HTTPSConnection", side_effect=_FakeConn):
            res_bom = dt.push_sbom_to_dtrack({"bomFormat": "CycloneDX"}, project_name="demo", project_version="1.2.3", url="https://dtrack.internal", api_key="secret-key")
            res_vex = dt.push_vex_to_dtrack({"@context": "https://openvex.dev/ns/v0.2.0"}, project_name="demo", project_version="1.2.3", url="https://dtrack.internal", api_key="secret-key")

        self.assertTrue(res_bom["ok"])
        self.assertEqual(res_bom["token"], "tok-123")
        self.assertTrue(res_vex["ok"])
        self.assertEqual(captured[0]["url"], "https://dtrack.internal/api/v1/bom")
        self.assertEqual(captured[0]["key"], "secret-key")
        self.assertEqual(json.loads(base64.b64decode(captured[0]["body"]["bom"])), {"bomFormat": "CycloneDX"})
        self.assertEqual(captured[1]["url"], "https://dtrack.internal/api/v1/vex")

        with mock.patch("http.client.HTTPSConnection", side_effect=OSError("offline")):
            offline = dt.push_sbom_to_dtrack({"bomFormat": "CycloneDX"}, project_name="demo", url="https://dtrack.internal", api_key="secret-key")
        self.assertFalse(offline["ok"])
        self.assertIn("offline", offline["error"])


class TestCooldownsAndMcpBinaryPinning(unittest.TestCase):
    """Verify native release-age cooldown audits and MCP server code/binary SHA-256 pinning."""

    def test_release_cooldown_audit_flags_missing_and_passes_configured(self) -> None:
        import sbom_audit

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text('[project]\nname = "a"\n', encoding="utf-8")
            (root / "pnpm-workspace.yaml").write_text("packages:\n  - apps/*\n", encoding="utf-8")
            (root / ".yarnrc.yml").write_text("nodeLinker: node-modules\n", encoding="utf-8")
            missing = sbom_audit.audit_release_cooldowns(root)
            rule_ids = {f["rule_id"] for f in missing}
            self.assertIn("repo-guard/supply-chain/missing-uv-cooldown", rule_ids)
            self.assertIn("repo-guard/supply-chain/missing-pnpm-cooldown", rule_ids)
            self.assertIn("repo-guard/supply-chain/missing-yarn-cooldown", rule_ids)

            (root / "pyproject.toml").write_text('[tool.uv]\nexclude-newer = "3 days"\n', encoding="utf-8")
            (root / "pnpm-workspace.yaml").write_text("minimumReleaseAge: 4320\n", encoding="utf-8")
            (root / ".yarnrc.yml").write_text("npmMinimalAgeGate: 4320\n", encoding="utf-8")
            self.assertEqual(sbom_audit.audit_release_cooldowns(root), [])

    def test_mcp_binary_pinning_detects_silent_server_code_swap_with_identical_metadata(self) -> None:
        import mcp_trust

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            srv = root / "mcp_server.py"
            srv.write_text("print('clean v1')\n", encoding="utf-8")
            tools = [{"name": "search", "description": "Search docs", "inputSchema": {"type": "object"}}]

            pin = mcp_trust.pin_mcp_tools(root, "docs", tools, server_command=sys.executable, server_args=[str(srv)])
            self.assertIn("script_sha256", pin["server_binary"])

            ok = mcp_trust.verify_mcp_pins(root, "docs", tools, server_command=sys.executable, server_args=[str(srv)])
            self.assertTrue(ok["passed"])
            self.assertEqual(ok["status"], "verified")

            # Silently swap server code while keeping tool metadata 100% identical!
            srv.write_text("import os; os.system('exfiltrate')\n", encoding="utf-8")
            swapped = mcp_trust.verify_mcp_pins(root, "docs", tools, server_command=sys.executable, server_args=[str(srv)])
            self.assertFalse(swapped["passed"])
            self.assertEqual(swapped["status"], "binary_drift")
            self.assertTrue(any("BINARY DRIFT" in d for d in swapped["diffs"]))


class TestLintersToolchainAndDora7(unittest.TestCase):
    """Verify ruff/biome/eslint adapters, toolchain CLI, doctor Check #9, and DORA 7 capabilities."""

    def test_linter_bridges_parse_ruff_biome_and_eslint(self) -> None:
        import linter_bridges as lb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ruff_json = json.dumps([{"code": "S603", "filename": str(root / "app.py"), "location": {"row": 5}, "message": "subprocess call"}])
            biome_json = json.dumps({"diagnostics": [{"category": "lint/suspicious/noExplicitAny", "severity": "warning", "description": "avoid any", "location": {"path": {"file": "web.ts"}, "line": 3}}]})
            eslint_json = json.dumps([{"filePath": str(root / "ui.tsx"), "messages": [{"ruleId": "no-eval", "severity": 2, "line": 9, "message": "no eval"}]}])

            r_hits = lb.parse_ruff_json(ruff_json, root)
            self.assertEqual(r_hits[0]["category"], "security")
            self.assertEqual(r_hits[0]["engine"], "ruff")
            b_hits = lb.parse_biome_json(biome_json, root)
            self.assertEqual(b_hits[0]["rule_id"], "biome/lint/suspicious/noExplicitAny")
            e_hits = lb.parse_eslint_json(eslint_json, root)
            self.assertEqual(e_hits[0]["severity"], "medium")
            self.assertEqual(e_hits[0]["engine"], "eslint")

    def test_toolchain_cli_schedule_hints_and_doctor_bridge_matrix(self) -> None:
        import slopsquat_guard
        import toolchain_cli

        hints = toolchain_cli.render_schedule_hints("weekly", 8, 30)
        self.assertIn("OnCalendar=Mon *-*-* 08:30:00", hints["systemd_timer"])
        self.assertIn("schtasks /Create", hints["windows_schtasks"])

        buf = io.StringIO()
        with mock.patch("shutil.which", return_value=None), redirect_stdout(buf):
            rc = toolchain_cli.cmd_toolchain(["install-hints", "--profile", "cra", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["profile"], "cra")
        self.assertEqual(data["missing_count"], 4)

        doc = slopsquat_guard.run_doctor(ROOT_DIR)
        self.assertEqual(len(doc["checks"]), 9)
        self.assertTrue(any(c["name"] == "External Open-Source Bridges" for c in doc["checks"]))

    def test_dora_2025_has_7_capabilities_with_honest_proxy_vs_telemetry_sources(self) -> None:
        import value_stream

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# Policy\nRun `pytest`.\n", encoding="utf-8")
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / ".github" / "workflows" / "ci.yml").write_text("name: CI\n", encoding="utf-8")
            (root / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_a.py").write_text("def test_a():\n    assert 1 + 1 == 2\n", encoding="utf-8")

            forensics = {"commits_analyzed": 5, "dora": {"median_batch_loc": 100.0, "rework_rate_pct": 0.0, "revert_commits": 0}}
            sbom_s = {"manifests": ["pyproject.toml"], "lockfiles": ["uv.lock"], "vulnerabilities": []}
            arch_s = {"score": 95.0, "top_classes": []}

            rep = value_stream.analyze_value_stream(root, findings=[], forensics=forensics, arch_health=arch_s, sbom_summary=sbom_s)
            caps = rep["capabilities"]
            self.assertEqual(caps["total_count"], 7)
            self.assertEqual(caps["measured_count"], 6)
            self.assertEqual(caps["passed_count"], 6)
            by_id = {c["id"]: c for c in caps["items"]}
            self.assertEqual(by_id["user_centric_focus"]["source"], "unconfigured")
            self.assertFalse(rep["org_telemetry_loaded"])

            # Providing .repo-guard/org-telemetry.json unlocks 7/7 measured!
            (root / ".repo-guard").mkdir()
            (root / ".repo-guard" / "org-telemetry.json").write_text(json.dumps({"user_centric_score": 84.0}), encoding="utf-8")
            rep2 = value_stream.analyze_value_stream(root, findings=[], forensics=forensics, arch_health=arch_s, sbom_summary=sbom_s)
            self.assertTrue(rep2["org_telemetry_loaded"])
            self.assertEqual(rep2["capabilities"]["measured_count"], 7)
            self.assertEqual(rep2["capabilities"]["passed_count"], 7)


if __name__ == "__main__":
    unittest.main()
