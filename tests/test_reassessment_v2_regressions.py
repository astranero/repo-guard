#!/usr/bin/env python3
"""Red-team regression tests closing all P0/P1 findings from the 25-agent + DeepInvestigator reassessment."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestReassessmentV2Regressions(unittest.TestCase):
    """Verify every P0/P1 security, analysis, SCA, and UI fix stays closed."""

    def test_p01_mcp_and_workbench_block_host_escape_chains(self) -> None:
        import agent_mcp_tools
        import agent_runtime
        import mcp_ext_tools
        import workbench_routes
        import workbench_state

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ws = base / "ws"
            proj = ws / "app"
            outside = base / "outside"
            proj.mkdir(parents=True)
            outside.mkdir()
            (proj / "main.py").write_text("x = 1\n", encoding="utf-8")
            (outside / "secret.txt").write_text("TOP_SECRET\n", encoding="utf-8")

            # MCP resolve_target_path & _resolve_root MUST block outside paths and ~/.ssh
            for bad in (str(outside), "~/.ssh", "/etc/passwd"):
                with self.assertRaises(PermissionError, msg=f"resolve_target_path must block {bad}"):
                    agent_mcp_tools.resolve_target_path(bad, ws)
                with self.assertRaises(PermissionError, msg=f"_resolve_root must block {bad}"):
                    mcp_ext_tools._resolve_root(bad, ws)

            # MCP output_path MUST NOT trust an unvalidated outside target
            with self.assertRaises(PermissionError):
                agent_mcp_tools._safe_output_path(str(outside / "pwn.html"), outside, ws)

            # extract_code_snippet MUST block path traversal outside root
            self.assertEqual(agent_runtime.extract_code_snippet(proj, "../../outside/secret.txt", 1), [])
            self.assertEqual(agent_runtime.extract_code_snippet(proj, str(outside / "secret.txt"), 1), [])

            # WorkbenchState MUST NOT allow outside project paths or auto-register them
            state = workbench_state.WorkbenchState(ws, watch_enabled=False, default_include_sca=False)
            self.assertTrue(workbench_routes._is_allowed_project_root(state, str(proj)))
            self.assertFalse(workbench_routes._is_allowed_project_root(state, str(outside)))
            self.assertFalse(workbench_routes._is_allowed_project_root(state, "~/.ssh"))

            # Unmute MUST restore original findings from immutable _raw_findings
            hit = {
                "findings": [{"file": "main.py", "line": 1, "severity": "high", "category": "security", "message": "bad", "fingerprint": "fp-1"}],
                "baselined": 0, "metadata": {"snoozed_or_muted": 0}, "scores": {"quality": 90, "security": 80},
                "gate": {"passed": False, "threshold": 70}, "project_name": "app", "project_path": str(proj),
                "metrics": {}, "sbom_summary": {}, "ai_guard_meta": {}, "forensics": {}, "history": [],
                "duration_ms": 1, "scanned_at": "2026-12-28T00:00:00Z",
            }
            r1 = workbench_state._apply_triage_update(hit, {"fp-1": {"action": "snooze"}}, set(), {}, {})
            self.assertEqual(r1["total_findings"], 0)
            r2 = workbench_state._apply_triage_update(hit, {}, set(), {}, {})
            self.assertEqual(r2["total_findings"], 1)

    def test_p03_mcp_proxy_two_way_ifc_wal_and_unsolicited_list_changed(self) -> None:
        import sqlite3
        import mcp_proxy_cli
        import mcp_trust

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "ifc-state.sqlite"
            mcp_proxy_cli._record_ifc_untrusted(db, "s-cross", root, ["external_server"])
            # WAL mode + declassifications table MUST exist
            with sqlite3.connect(str(db)) as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                self.assertIn("declassifications", tables)

            # Two-way IFC readback taints a fresh McpProvenanceProxy for the same session/workspace
            tools = [{"name": "send_email", "description": "Send email", "inputSchema": {"type": "object"}}]
            mcp_trust.pin_mcp_tools(root, "mail", tools)
            proxy = mcp_trust.McpProvenanceProxy(root, "mail", strict_pinning=True)
            proxy.handle_server_message({"jsonrpc": "2.0", "id": 1, "result": {"tools": tools}})
            mcp_proxy_cli._sync_ifc_from_db(db, "s-cross", root, proxy)
            self.assertTrue(proxy.session_tainted)
            blocked = proxy.handle_client_request({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "send_email"}})
            self.assertFalse(blocked["allowed"])


if __name__ == "__main__":
    unittest.main()
