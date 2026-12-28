#!/usr/bin/env python3
"""Behavioral tests for Phase 4B/4C: Cross-Repo Contract Guard, DX Core 4 & eBPF Runtime Importer."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestContractGuard(unittest.TestCase):
    """Verify OpenAPI/x-sunset, Protobuf breaking changes, IfThisThenThat, SCIP diff & MCP tool."""

    def test_openapi_breaking_changes_and_expired_sunset(self) -> None:
        import contract_guard as cg

        old_api = {
            "openapi": "3.0.3",
            "paths": {
                "/v1/users": {
                    "get": {
                        "parameters": [{"name": "limit", "in": "query", "required": False}],
                        "responses": {"200": {"content": {"application/json": {"schema": {"properties": {"id": {}, "email": {}}}}}}},
                    },
                    "delete": {"x-sunset": "2025-01-01"},
                },
                "/v1/legacy": {"get": {"x-sunset": "2024-06-01"}},
            },
        }
        new_api = {
            "openapi": "3.0.3",
            "paths": {
                "/v1/users": {
                    "get": {
                        "parameters": [
                            {"name": "limit", "in": "query", "required": False},
                            {"name": "tenant_id", "in": "header", "required": True},
                        ],
                        "responses": {"200": {"content": {"application/json": {"schema": {"properties": {"id": {}}}}}}},
                    },
                },
                "/v1/legacy": {"get": {"x-sunset": "2024-06-01"}},
            },
        }
        rep = cg.diff_openapi_specs(old_api, new_api, now_iso="2026-12-28")
        self.assertFalse(rep["passed"])
        kinds = {b["kind"] for b in rep["breaking_changes"]}
        self.assertIn("removed_method", kinds)
        self.assertIn("added_required_param", kinds)
        self.assertIn("removed_response_field", kinds)
        self.assertTrue(rep["expired_sunsets"])

    def test_proto_breaking_changes_and_if_this_then_that_and_scip_diff(self) -> None:
        import contract_guard as cg

        old_proto = (
            "syntax = \"proto3\";\npackage acme.v1;\n"
            "message Order { string id = 1; int64 amount_cents = 2; }\n"
            "service Billing { rpc Charge(Order) returns (Order); rpc Refund(Order) returns (Order); }\n"
        )
        new_proto = (
            "syntax = \"proto3\";\npackage acme.v2;\n"
            "message Order { string id = 1; string amount_cents = 2; }\n"
            "service Billing { rpc Charge(Order) returns (Order); }\n"
        )
        prep = cg.diff_proto_schemas(old_proto, new_proto)
        self.assertFalse(prep["passed"])
        pkinds = {b["kind"] for b in prep["breaking_changes"]}
        self.assertIn("package_changed", pkinds)
        self.assertIn("field_type_changed", pkinds)
        self.assertIn("removed_rpc", pkinds)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "schema.py").write_text(
                "# LINT.IfChange\nSTATUSES = ('open', 'closed')\n# LINT.ThenChange(docs/api.md)\n",
                encoding="utf-8",
            )
            (root / "docs").mkdir()
            (root / "docs" / "api.md").write_text("Statuses: open, closed\n", encoding="utf-8")

            miss = cg.check_if_this_then_that(root, changed_files=["schema.py"])
            self.assertFalse(miss["passed"])
            self.assertEqual(len(miss["violations"]), 1)

            ok = cg.check_if_this_then_that(root, changed_files=["schema.py", "docs/api.md"])
            self.assertTrue(ok["passed"])

        scip_old = {"definitions": [{"name": "verify_token", "file": "auth.py"}, {"name": "legacy_fn", "file": "auth.py"}]}
        scip_new = {"definitions": [{"name": "verify_token", "file": "auth.py"}]}
        sdiff = cg.diff_scip_snapshots(scip_old, scip_new)
        self.assertFalse(sdiff["passed"])
        self.assertEqual(sdiff["removed_symbols"][0]["name"], "legacy_fn")

    def test_rg_contract_impact_exposed_via_mcp(self) -> None:
        import agent_mcp_tools as mcp

        self.assertIn("rg_contract_impact", {t["name"] for t in mcp.MCP_TOOLS})


class TestDxCore4AndRuntimeEbpf(unittest.TestCase):
    """Verify DX Core 4 oppositional metric pairs and Tier-3 eBPF SBOM/VEX trace ingestion."""

    def test_dx_core4_detects_goodhart_velocity_vs_rework_trap(self) -> None:
        import dx_metrics

        bad_dx = dx_metrics.evaluate_dx_core4(
            dora={"commits_analyzed": 40, "median_batch_loc": 420.0, "p90_batch_loc": 900.0, "rework_rate_pct": 38.0, "revert_commits": 4, "oversized_commits_gt400": 15, "ai_commit_share_pct": 75.0},
            test_integrity={"score": 65.0, "tests_analyzed": 10},
            capabilities={"score": 66.7, "passed_count": 4, "total_count": 6},
            friction={"level": "high", "noisy_rule_count": 3},
            findings=[{"severity": "high", "category": "security"}],
        )
        self.assertTrue(bad_dx["goodhart_warning"])
        self.assertEqual(len(bad_dx["oppositional_pairs"]), 4)
        self.assertTrue(bad_dx["alerts"])

        good_dx = dx_metrics.evaluate_dx_core4(
            dora={"commits_analyzed": 20, "median_batch_loc": 80.0, "p90_batch_loc": 180.0, "rework_rate_pct": 5.0, "revert_commits": 0, "oversized_commits_gt400": 0, "ai_commit_share_pct": 50.0},
            test_integrity={"score": 100.0, "tests_analyzed": 40},
            capabilities={"score": 100.0, "passed_count": 6, "total_count": 6},
            friction={"level": "low", "noisy_rule_count": 0},
            findings=[],
        )
        self.assertFalse(good_dx["goodhart_warning"])
        self.assertEqual(good_dx["alerts"], [])

    def test_ebpf_tetragon_and_falco_trace_ingestion_and_separate_vex(self) -> None:
        import runtime_ebpf

        sbom_doc = {
            "bomFormat": "CycloneDX",
            "components": [
                {"name": "urllib3", "version": "2.0.0", "purl": "pkg:pypi/urllib3@2.0.0"},
                {"name": "unused-pkg", "version": "1.0.0", "purl": "pkg:pypi/unused-pkg@1.0.0"},
                {"name": "lodash", "version": "4.17.21", "purl": "pkg:npm/lodash@4.17.21"},
            ],
        }
        vulns = [
            {"name": "urllib3", "ids": ["CVE-2026-0001"], "verdict": "unknown"},
            {"name": "unused-pkg", "ids": ["CVE-2026-0002"], "verdict": "unknown"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            trace_file = Path(tmp) / "tetragon_falco.jsonl"
            events = [
                {"process_kprobe": {"function_name": "security_file_open", "args": [{"file_arg": {"path": "/app/.venv/lib/python3.12/site-packages/urllib3/poolmanager.py"}}]}},
                {"rule": "Read Node Module", "output_fields": {"fd.name": "/srv/app/node_modules/lodash/index.js"}},
            ]
            trace_file.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")

            res = runtime_ebpf.ingest_runtime_traces(sbom_doc, [trace_file], vulnerabilities=vulns)
            self.assertEqual(res["events_parsed"], 2)
            self.assertIn("urllib3", res["runtime_confirmed_active"])
            self.assertIn("lodash", res["runtime_confirmed_active"])
            self.assertIn("unused-pkg", res["runtime_dormant"])

            # Matching CVE for urllib3 upgrades to Tier-3 runtime_confirmed_reachable
            u_vuln = next(v for v in res["enriched_vulnerabilities"] if v["name"] == "urllib3")
            self.assertEqual(u_vuln["reachability_verdict"], "runtime_confirmed_reachable")

            # Separate OpenVEX enrichment preserves zero-vuln SBOM separation
            vex_doc = runtime_ebpf.build_runtime_vex_enrichment("demo-app", res["enriched_vulnerabilities"])
            self.assertIn("@context", vex_doc)
            self.assertEqual(vex_doc["statements"][0]["status"], "affected")


if __name__ == "__main__":
    unittest.main()
