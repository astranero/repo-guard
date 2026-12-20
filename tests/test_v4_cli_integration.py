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


if __name__ == "__main__":
    unittest.main()
