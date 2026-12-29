#!/usr/bin/env python3
"""RED-GREEN-REFACTOR regression tests for Wave 1 Slice 1.2 bugfixes & dead OSS bridge wiring."""
from __future__ import annotations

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


class TestSlice12BugFixes(unittest.TestCase):
    """Verify all 5 Slice 1.2 bug fixes with explicit regression tests."""

    def test_contract_guard_unions_oasdiff_and_buf_even_when_builtin_finds_changes(self) -> None:
        import arch_health
        import contract_guard as cg

        # 1. OpenAPI: built-in finds removed_method AND oasdiff finds an extra breaking change
        old_api = {"openapi": "3.0.3", "paths": {"/v1/users": {"get": {}, "delete": {}}}}
        new_api = {"openapi": "3.0.3", "paths": {"/v1/users": {"get": {}}}}
        oasdiff_json = json.dumps([
            {"id": "endpoint-method-removed", "path": "/v1/users", "operation": "DELETE", "text": "removed DELETE /v1/users"},
            {"id": "response-media-type-removed", "path": "/v1/users", "operation": "GET", "text": "removed application/xml"},
        ])
        fake_oas = mock.Mock(returncode=1, stdout=oasdiff_json, stderr="")
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/oasdiff" if n == "oasdiff" else None), \
             mock.patch("subprocess.run", return_value=fake_oas):
            rep = cg.diff_openapi_specs(old_api, new_api)
        self.assertTrue(rep["oasdiff_used"])
        kinds = {b["kind"] for b in rep["breaking_changes"]}
        self.assertIn("response-media-type-removed", kinds, "oasdiff unique breaking change was discarded!")
        self.assertTrue(any(b.get("engine") == "oasdiff" for b in rep["breaking_changes"]))

        # 2. Protobuf: built-in finds removed_field AND buf finds an extra enum-value-removed break
        old_proto = "syntax = \"proto3\";\npackage acme.v1;\nmessage Order { string id = 1; string note = 2; }\n"
        new_proto = "syntax = \"proto3\";\npackage acme.v1;\nmessage Order { string id = 1; }\n"
        buf_ndjson = "\n".join([
            json.dumps({"path": "schema.proto", "type": "FIELD_NO_DELETE", "message": "Previously present field 2 was deleted."}),
            json.dumps({"path": "schema.proto", "type": "ENUM_VALUE_NO_DELETE", "message": "Enum value PAID was deleted."}),
        ])
        fake_buf = mock.Mock(returncode=100, stdout=buf_ndjson, stderr="")
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/buf" if n == "buf" else None), \
             mock.patch("subprocess.run", return_value=fake_buf):
            prep = cg.diff_proto_schemas(old_proto, new_proto)
        self.assertTrue(prep["buf_used"])
        pkinds = {b["kind"] for b in prep["breaking_changes"]}
        self.assertIn("ENUM_VALUE_NO_DELETE", pkinds, "buf unique breaking change was discarded!")
        self.assertTrue(any(b.get("engine") == "buf" for b in prep["breaking_changes"]))

        # 3. Verify repo-guard/arch/error-idiom-drift is eliminated in src/contract_guard.py
        import ast
        tree = ast.parse((SRC_DIR / "contract_guard.py").read_text(encoding="utf-8"))
        idioms = arch_health._inspect_error_idioms(tree)
        self.assertIsNone(
            arch_health._error_idiom_finding("src/contract_guard.py", idioms),
            f"contract_guard.py still triggers error-idiom-drift: {idioms}",
        )

    def test_mcp_datalog_scan_uses_args_path_and_scans_subdirectory(self) -> None:
        import mcp_ext_tools

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            sub = ws / "service"
            sub.mkdir()
            (sub / "vuln.py").write_text(
                "import os\n"
                "def handler(request):\n"
                "    cmd = request.args.get('c')\n"
                "    os.system(cmd)\n",
                encoding="utf-8",
            )
            res = mcp_ext_tools.EXT_MCP_HANDLERS["rg_datalog_scan"](
                {"path": str(sub), "use_souffle": "python"}, ws,
            )
            self.assertGreater(res.get("functions_indexed", 0), 0, "rg_datalog_scan failed to scan args['path']!")
            self.assertTrue(
                any(f.get("cwe") == "CWE-78" for f in res.get("findings", [])),
                f"Expected CWE-78 finding from service/vuln.py, got: {res}",
            )
            with self.assertRaises(PermissionError):
                mcp_ext_tools.EXT_MCP_HANDLERS["rg_datalog_scan"]({"path": "/etc/passwd"}, ws)

    def test_workbench_count_severities_keeps_critical_bucket(self) -> None:
        import workbench_analysis as wa

        counts = wa.count_severities([
            {"severity": "critical"},
            {"severity": "CRITICAL"},
            {"severity": "high"},
            {"severity": "medium"},
            {"severity": "low"},
            {"severity": "info"},
        ])
        self.assertEqual(counts["critical"], 2)
        self.assertEqual(counts["high"], 1)
        self.assertEqual(counts["medium"], 1)
        self.assertEqual(counts["low"], 1)
        self.assertEqual(counts["info"], 1)

    def test_iac_scanner_zizmor_preserves_rule_id_severity_and_runs_under_auto_policy(self) -> None:
        import bridge_registry as br
        import iac_scanner

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf = root / ".github" / "workflows"
            wf.mkdir(parents=True)
            sha = "a" * 40
            (wf / "ci.yml").write_text(
                f"name: CI\non: push\npermissions:\n  contents: read\njobs:\n  t:\n    steps:\n      - uses: actions/checkout@{sha}\n",
                encoding="utf-8",
            )
            zizmor_json = json.dumps([
                {
                    "ident": "template-injection",
                    "desc": "code injection via template expansion",
                    "determinations": {"severity": "High", "confidence": "High"},
                    "locations": [{
                        "symbolic": {"kind": "Primary", "key": {"Local": {"given_path": ".github/workflows/ci.yml"}}},
                        "concrete": {"location": {"start_point": {"row": 7, "column": 4}}},
                    }],
                },
                {
                    "ident": "unpinned-uses",
                    "desc": "action is not pinned to a full length commit SHA",
                    "severity": "Informational",
                    "file": ".github/workflows/ci.yml",
                    "line": 8,
                },
            ])
            fake_ziz = mock.Mock(returncode=1, stdout=zizmor_json, stderr="")

            # Auto policy invokes zizmor by default without needing run_external=True!
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/zizmor" if n == "zizmor" else None), \
                 mock.patch("subprocess.run", return_value=fake_ziz):
                hits = iac_scanner.scan_github_actions(root)
            by_rule = {f["rule_id"]: f for f in hits}
            self.assertIn("zizmor/template-injection", by_rule)
            self.assertEqual(by_rule["zizmor/template-injection"]["severity"], "high")
            self.assertEqual(by_rule["zizmor/template-injection"]["line"], 8)  # 0-based row 7 -> line 8
            self.assertEqual(by_rule["zizmor/template-injection"]["engine"], "zizmor")
            self.assertIn("zizmor/unpinned-uses", by_rule)
            self.assertEqual(by_rule["zizmor/unpinned-uses"]["severity"], "info")

            # Builtin bridge policy suppresses external zizmor call
            with mock.patch("shutil.which", return_value="/opt/bin/zizmor"), \
                 mock.patch("subprocess.run") as run_mock:
                builtin_hits = iac_scanner.scan_github_actions(root, bridge_policy=br.BridgePolicy(mode="builtin"))
                run_mock.assert_not_called()
            self.assertEqual(builtin_hits, [])

    def test_cli_scaffolding_ci_workflow_sha_pinned_permissions_and_opengrep(self) -> None:
        import cli_scaffolding
        import iac_scanner

        yml = cli_scaffolding.render_ci_workflow("80")
        self.assertIn("permissions:\n  contents: read", yml)
        self.assertIn("pull-requests: write", yml)
        self.assertIn("actions/checkout@11d5960a326750d5838078e36cf38b85af677262", yml)
        self.assertIn("actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065", yml)
        self.assertIn("actions/github-script@f28e40c7f34bde8b3046d885e986cb6290c5673b", yml)
        self.assertIn("uv tool install repo-guard", yml)
        self.assertIn("opengrep", yml)
        self.assertIn("https://github.com/opengrep/opengrep/releases", yml)
        self.assertNotIn("semgrep", yml)
        self.assertNotIn("curl ", yml)

        # Generated workflow must pass repo-guard's own IaC GHA scanner with 0 findings!
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "slop-check.yml").write_text(yml, encoding="utf-8")
            self.assertEqual(iac_scanner.scan_github_actions(root, run_external=False), [])


class TestV4PipelineDeadBridgeWiring(unittest.TestCase):
    """Verify osv-scanner, govulncheck, cargo-audit, guarddog & zizmor are wired into v4_pipeline."""

    def _make_polyglot_repo(self, root: Path) -> None:
        (root / ".github" / "workflows").mkdir(parents=True)
        sha = "c" * 40
        (root / ".github" / "workflows" / "ci.yml").write_text(
            f"name: CI\non: push\npermissions:\n  contents: read\njobs:\n  b:\n    steps:\n      - uses: actions/checkout@{sha}\n",
            encoding="utf-8",
        )
        (root / "requirements.txt").write_text("urllib3==1.26.4\n", encoding="utf-8")
        (root / "go.mod").write_text("module example.com/demo\n\ngo 1.22\n", encoding="utf-8")
        (root / "Cargo.lock").write_text('version = 3\n\n[[package]]\nname = "rustls"\nversion = "0.23.4"\n', encoding="utf-8")
        (root / "src").mkdir()
        (root / "src" / "app.py").write_text('"""Demo."""\n\n\ndef ok(x: int) -> int:\n    """Ok."""\n    return x + 1\n', encoding="utf-8")

    def test_v4_pipeline_runs_all_5_oss_bridges_and_records_receipts(self) -> None:
        import bridge_registry as br
        import sbom
        import v4_pipeline

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_polyglot_repo(root)
            inv = sbom.collect_inventory(root)
            state = {
                "inventory": inv,
                "sbom_summary": inv.to_summary_dict([]),
                "ai_guard_meta": {"enabled": True},
                "forensics": {},
                "findings": [],
                "sca_vulns": [],
                "cfg": {},
                "bridge_policy": br.BridgePolicy(mode="auto"),
                "bridge_receipts": [],
                "include_sca": True,
                "include_security": True,
            }

            osv_ret = {
                "tool": "osv-scanner", "available": True, "returncode": 1,
                "findings": [{"id": "GHSA-osv-1", "aliases": ["CVE-2023-45803"], "package": "urllib3", "version": "1.26.4", "ecosystem": "PyPI", "tier": "tier1"}],
            }
            gov_ret = {
                "tool": "govulncheck", "available": True, "returncode": 3,
                "findings": [{"id": "GO-2024-2687", "aliases": ["CVE-2023-45288"], "summary": "HTTP/2 flood", "fixed_version": "v0.23.0", "tier": "tier3", "reachable": True, "call_stack": ["main"]}],
            }
            cargo_ret = {
                "tool": "cargo-audit", "available": True, "returncode": 1,
                "findings": [{"id": "RUSTSEC-2024-0336", "aliases": [], "cves": [], "has_cve": False, "package": "rustls", "version": "0.23.4", "title": "infinite loop", "patched": [">=0.23.5"], "tier": "tier1"}],
            }
            gd_ret = {
                "available": True,
                "findings": [{"severity": "high", "category": "malware", "rule_id": "guarddog/exec-base64", "cwe": "CWE-506", "message": "suspicious exec", "file": str(root), "line": 0}],
            }
            ziz_out = json.dumps([{
                "ident": "excessive-permissions", "desc": "broad token",
                "determinations": {"severity": "Medium"},
                "locations": [{"symbolic": {"key": {"Local": {"given_path": ".github/workflows/ci.yml"}}}, "concrete": {"location": {"start_point": {"row": 0, "column": 0}}}}],
            }])
            fake_ziz = mock.Mock(returncode=1, stdout=ziz_out, stderr="")

            with mock.patch("transitive_reachability.run_osv_scanner_bridge", return_value=osv_ret) as m_osv, \
                 mock.patch("transitive_reachability.run_govulncheck_bridge", return_value=gov_ret) as m_gov, \
                 mock.patch("transitive_reachability.run_cargo_audit_bridge", return_value=cargo_ret) as m_cargo, \
                 mock.patch("package_malware.run_guarddog_bridge", return_value=gd_ret) as m_gd, \
                 mock.patch("shutil.which", side_effect=lambda n: f"/opt/bin/{n}" if n == "zizmor" else None), \
                 mock.patch("subprocess.run", return_value=fake_ziz):
                v4_findings, _ = v4_pipeline.run_v4_enrichment(root, state)

            m_osv.assert_called_once()
            m_gov.assert_called_once()
            m_cargo.assert_called_once()
            m_gd.assert_called()

            engines = {f.get("engine") for f in v4_findings}
            for expected_engine in ("osv-scanner", "govulncheck", "cargo-audit", "guarddog", "zizmor"):
                self.assertIn(expected_engine, engines, f"Missing findings from wired bridge: {expected_engine}")

            receipt_tools = {r["tool"]: r for r in state["bridge_receipts"]}
            for tool in ("osv-scanner", "govulncheck", "cargo-audit", "guarddog", "zizmor"):
                self.assertIn(tool, receipt_tools)
                self.assertEqual(receipt_tools[tool]["mode"], "oss")
                self.assertTrue(receipt_tools[tool]["used"])

    def test_v4_pipeline_fast_paths_respect_no_sca_no_security_and_builtin_mode(self) -> None:
        import bridge_registry as br
        import sbom
        import v4_pipeline

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_polyglot_repo(root)
            inv = sbom.collect_inventory(root)
            state = {
                "inventory": inv,
                "sbom_summary": inv.to_summary_dict([]),
                "ai_guard_meta": {"enabled": True},
                "forensics": {},
                "findings": [],
                "sca_vulns": [],
                "cfg": {},
                "bridge_policy": br.BridgePolicy(mode="auto"),
                "bridge_receipts": [],
                "include_sca": False,
                "include_security": False,
            }
            with mock.patch("transitive_reachability.run_osv_scanner_bridge") as m_osv, \
                 mock.patch("transitive_reachability.run_govulncheck_bridge") as m_gov, \
                 mock.patch("transitive_reachability.run_cargo_audit_bridge") as m_cargo, \
                 mock.patch("package_malware.run_guarddog_bridge") as m_gd, \
                 mock.patch("iac_scanner._maybe_run_external_gha") as m_ziz:
                v4_pipeline.run_v4_enrichment(root, state)

            m_osv.assert_not_called()
            m_gov.assert_not_called()
            m_cargo.assert_not_called()
            m_gd.assert_not_called()
            m_ziz.assert_not_called()

    def test_cmd_check_strict_mode_fails_when_applicable_wired_bridge_unavailable(self) -> None:
        import ai_repo_cli

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_polyglot_repo(root)
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text("def test_ok():\n    assert len('ok') == 2\n", encoding="utf-8")

            with mock.patch("shutil.which", return_value=None):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = ai_repo_cli.cmd_check([
                        str(root), "--no-sca", "--bridges", "strict", "--format", "json",
                    ])
            self.assertEqual(rc, 1)
            data = json.loads(buf.getvalue())
            self.assertFalse(data["passed"])
            self.assertIn("zizmor", data["bridges"]["missing_strict"])


if __name__ == "__main__":
    unittest.main()
