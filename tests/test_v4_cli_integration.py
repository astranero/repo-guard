#!/usr/bin/env python3
"""End-to-end integration tests for repo-guard v4.0 CLI, MCP tools, and hooks."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import agent_runtime
import ai_repo_cli
import v4_cli


class TestV4CliAndMcpIntegration(unittest.TestCase):
    """Verify v4.0 CLI dispatch, MCP tool registrations, and exit-2 control-plane guards."""

    def test_mcp_exposes_all_12_v4_tools_and_executes_repair_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = root / "app.py"
            app.write_text("import yaml\n\ndef load_cfg(raw: str):\n    return yaml.load(raw)\n", encoding="utf-8")

            list_resp = agent_runtime.handle_mcp_request(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, root,
            )
            names = {t["name"] for t in list_resp["result"]["tools"]}
            self.assertGreaterEqual(len(names), 12)
            for req in (
                "repo_guard_get_repair_slice",
                "repo_guard_apply_and_verify",
                "rg_arch_health",
                "rg_audit_iac",
            ):
                self.assertIn(req, names)

            finding = {"file": "app.py", "line": 4, "cwe": "CWE-502", "rule_id": "yaml-load", "message": "unsafe yaml.load"}
            slc = agent_runtime.handle_mcp_tool_call("repo_guard_get_repair_slice", {"path": str(root), "finding": finding}, root)
            self.assertIn("slice_node_id", slc)
            self.assertIn("yaml.load", slc.get("enclosing_code", ""))

            fixed = "import yaml\n\ndef load_cfg(raw: str):\n    return yaml.safe_load(raw)\n"
            ver = agent_runtime.handle_mcp_tool_call(
                "repo_guard_apply_and_verify",
                {"path": str(root), "file": "app.py", "new_text": fixed, "finding": finding, "commit": True},
                root,
            )
            self.assertTrue(ver.get("passed"))
            self.assertIn("safe_load", app.read_text(encoding="utf-8"))

    def test_pre_tool_blocks_immutable_control_plane_with_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rc, err, out = agent_runtime.evaluate_pre_tool(
                {"file_path": str(root / ".claude" / "settings.json")}, root,
            )
            self.assertEqual(rc, 2)
            self.assertEqual(out["decision"], "block")
            self.assertIn("settings.json", err)

            rc_ok, _, out_ok = agent_runtime.evaluate_pre_tool(
                {"file_path": str(root / ".claude" / "settings.json")},
                root,
                cfg={"ai_guard": {"unlock_control_plane": True}},
            )
            self.assertEqual(rc_ok, 0)
            self.assertEqual(out_ok["decision"], "allow")

    def test_v4_cli_subcommands_dispatch_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("requests==2.32.3\n", encoding="utf-8")
            (root / "app.py").write_text("def clean(x: int) -> int:\n    return x + 1\n", encoding="utf-8")

            for cmd, argv in (
                ("arch", [str(root), "--json"]),
                ("iac", [str(root), "--json"]),
                ("ai-appsec", [str(root), "--json"]),
                ("polyglot-taint", [str(root), "--json"]),
                ("audit-agent-env", [str(root), "--json"]),
                ("spdx3", [str(root), "--json"]),
                ("csaf-vex", [str(root), "--no-sca", "--json"]),
                ("bench", ["--suite", "synthetic", "--json"]),
            ):
                with self.subTest(cmd=cmd):
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        rc = v4_cli.dispatch_v4(cmd, argv)
                    self.assertEqual(rc, 0)
                    parsed = json.loads(buf.getvalue())
                    self.assertIsInstance(parsed, dict)

    def test_check_writes_spdx3_csaf_vex_and_enhanced_sarif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("requests==2.32.3\n", encoding="utf-8")
            (root / "app.py").write_text("def clean(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
            spdx_out = root / "sbom.spdx3.json"
            csaf_out = root / "vex.csaf.json"
            sarif_base = root / "base.sarif"
            sarif_new = root / "new.sarif"
            sarif_base.write_text(json.dumps({"version": "2.1.0", "runs": [{"results": []}]}), encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = ai_repo_cli.cmd_check([
                    str(root), "--no-sca", "--no-security",
                    "--sbom", str(spdx_out), "--sbom-format", "spdx3",
                    "--csaf-vex", str(csaf_out),
                    "--sarif", str(sarif_new), "--baseline-sarif", str(sarif_base),
                ])
            self.assertIn(rc, (0, 1))
            spdx_doc = json.loads(spdx_out.read_text(encoding="utf-8"))
            self.assertEqual(spdx_doc["@context"], "https://spdx.org/rdf/3.0.1/spdx-context.jsonld")
            csaf_doc = json.loads(csaf_out.read_text(encoding="utf-8"))
            self.assertEqual(csaf_doc["document"]["category"], "csaf_vex")
            sarif_doc = json.loads(sarif_new.read_text(encoding="utf-8"))
            self.assertEqual(sarif_doc["version"], "2.1.0")
            self.assertIn("baselineGuid", sarif_doc["runs"][0])

    def test_v4_pipeline_integrated_into_workbench_spa_payload(self) -> None:
        import dashboard_server

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text(
                "import os\nfrom pathlib import Path\nimport subprocess\n\n"
                "def config_dir() -> Path:\n"
                "    base = os.environ.get('XDG_CONFIG_HOME') or str(Path.home())\n"
                "    return Path(base) / 'demo'\n\n"
                "def git_status() -> str:\n"
                "    proc = subprocess.run(['git', 'status'], capture_output=True, text=True, check=False)\n"
                "    return proc.stdout\n",
                encoding="utf-8",
            )
            (root / "requirements.txt").write_text("requests==2.32.3\n", encoding="utf-8")
            # Legitimate .node N-API addon inside node_modules must NOT trigger malware alert.
            addon_dir = root / "node_modules" / "fsevents"
            addon_dir.mkdir(parents=True)
            (addon_dir / "package.json").write_text('{"name":"fsevents","version":"2.3.3"}\n', encoding="utf-8")
            (addon_dir / "fsevents.node").write_bytes(b"\xcf\xfa\xed\xfe" + b"\x00" * 32)

            res = dashboard_server.run_full_analysis(root, include_sca=False, include_security=False)
            spa = dashboard_server.serialize_spa_report(res)
            self.assertIn("arch_health", spa)
            self.assertIsNotNone(spa["scores"].get("architecture"))
            self.assertEqual(spa["ai_guard"]["taint"]["engine"], "polyglot_stack_graph_v4")
            self.assertIn("v4", spa["ai_guard"])
            self.assertIn("compliance_v4", spa["sbom"])
            self.assertIn("transitive_summary", spa["sbom"])
            self.assertIn("malware", spa["sbom"])
            self.assertEqual(spa["sbom"]["malware"]["findings_count"], 0)
            # Zero false positives from XDG_CONFIG_HOME -> Path or subprocess.run.
            fp_rules = {f.get("rule_id") for f in spa["findings"]}
            self.assertNotIn("repo-guard/taint/path", fp_rules)
            self.assertNotIn("repo-guard/ai-appsec/improper-output-handling", fp_rules)
            self.assertNotIn("repo-guard/malware/unexpected-native-binary", fp_rules)

    def test_critical_severity_blocks_gate_sorts_first_and_penalizes_score(self) -> None:
        import check_runner

        crit = {"severity": "critical", "category": "malware", "rule_id": "repo-guard/malware/osv-malicious-package"}
        high = {"severity": "high", "category": "malware", "rule_id": "repo-guard/malware/high"}
        self.assertTrue(check_runner.is_blocking_high_finding(crit))
        self.assertTrue(check_runner.has_blocking_high([crit]))
        self.assertLess(check_runner.SEVERITY_ORDER["critical"], check_runner.SEVERITY_ORDER["high"])
        self.assertLess(
            check_runner.compute_security_score([crit], 100),
            check_runner.compute_security_score([high], 100),
        )

    def test_osv_malware_classifier_reads_sca_ids_and_name_shape(self) -> None:
        import package_malware

        hits = package_malware.classify_osv_malware_advisories([{
            "name": "evilpkg",
            "ecosystem": "PyPI",
            "version": "1.0.0",
            "ids": ["MAL-2026-9999"],
            "aliases": [],
            "manifest": "requirements.txt",
        }])
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "critical")
        self.assertEqual(hits[0]["package"], "evilpkg")
        self.assertEqual(hits[0]["mal_id"], "MAL-2026-9999")

    def test_verify_provenance_cli_fails_closed_by_default_and_passes_offline_policy(self) -> None:
        import base64
        import compliance_v4

        stmt = {
            "_type": "https://in-toto.io/Statement/v1",
            "subject": [{"name": "pkg.whl", "digest": {"sha256": "a" * 64}}],
            "predicateType": "https://slsa.dev/provenance/v1",
            "predicate": {"buildDefinition": {"externalParameters": {"repo": "https://github.com/acme/demo"}}},
        }
        bundle = {
            "mediaType": "application/vnd.dev.sigstore.bundle+json;version=0.3",
            "verificationMaterial": {"tlogEntries": [{"logIndex": "1"}]},
            "dsseEnvelope": {
                "payloadType": "application/vnd.in-toto+json",
                "payload": base64.b64encode(json.dumps(stmt).encode("utf-8")).decode("ascii"),
                "signatures": [{"sig": "AAAA"}],
            },
        }
        strict_res = compliance_v4.verify_provenance_bundle(bundle, artifact_sha256="a" * 64, require_crypto=True)
        self.assertFalse(strict_res["verified"])
        self.assertFalse(strict_res["passed"])

        with tempfile.TemporaryDirectory() as tmp:
            bpath = Path(tmp) / "release.sigstore"
            bpath.write_text(json.dumps(bundle), encoding="utf-8")

            buf_strict = io.StringIO()
            with redirect_stdout(buf_strict):
                rc_strict = v4_cli.dispatch_v4("verify-provenance", [str(bpath), "--sha256", "a" * 64, "--json"])
            self.assertEqual(rc_strict, 1)
            self.assertFalse(json.loads(buf_strict.getvalue())["verified"])

            buf_off = io.StringIO()
            with redirect_stdout(buf_off):
                rc_off = v4_cli.dispatch_v4(
                    "verify-provenance",
                    [str(bpath), "--sha256", "a" * 64, "--offline-policy-only", "--json"],
                )
            self.assertEqual(rc_off, 0)
            parsed_off = json.loads(buf_off.getvalue())
            self.assertTrue(parsed_off["verified"])
            self.assertTrue(parsed_off["passed"])

    def test_audit_agent_env_pin_spdx3_vex_and_native_scan_count(self) -> None:
        from unittest import mock
        import sca
        import v4_pipeline

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".claude").mkdir()
            (root / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
            (root / "requirements.txt").write_text("requests==2.31.0\n", encoding="utf-8")
            (root / "app.py").write_text("import requests\n", encoding="utf-8")

            buf_pin = io.StringIO()
            with redirect_stdout(buf_pin):
                rc_pin = v4_cli.dispatch_v4("audit-agent-env", [str(root), "--pin"])
            self.assertEqual(rc_pin, 0)
            self.assertIn("Pinned 1 agent env file(s)", buf_pin.getvalue())

            vex_out = root / "vex.spdx3.json"
            fake_sca = {
                "vulnerable": [{
                    "name": "requests", "version": "2.31.0", "ecosystem": "PyPI",
                    "ids": ["CVE-2024-35195"], "aliases": ["CVE-2024-35195"],
                    "severity": "medium", "purl": "pkg:pypi/requests@2.31.0",
                    "reachability": "Reachable Dependency",
                }],
            }
            buf_spdx = io.StringIO()
            with mock.patch.object(sca, "scan", return_value=fake_sca):
                with redirect_stdout(buf_spdx):
                    rc_spdx = v4_cli.dispatch_v4("spdx3", [str(root), "--vex-output", str(vex_out), "--json"])
            self.assertEqual(rc_spdx, 0)
            vex_doc = json.loads(vex_out.read_text(encoding="utf-8"))
            vuln_nodes = [n for n in vex_doc.get("@graph", []) if n.get("type") == "security_Vulnerability"]
            self.assertEqual(len(vuln_nodes), 1)

        sbom_summary: dict = {"vulnerabilities": []}
        sc_data = {
            "transitive": {"results": [], "dag_edges": {}, "test_files_excluded": 0, "native_audit": {"scanned_binaries": 4, "findings": []}},
            "malware_meta": {},
            "frameworks": {},
            "license_policy": {},
        }
        v4_pipeline._attach_supply_chain_telemetry(sbom_summary, sc_data)
        self.assertEqual(sbom_summary["transitive_summary"]["native_binaries_scanned"], 4)


if __name__ == "__main__":
    unittest.main()
