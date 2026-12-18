#!/usr/bin/env python3
"""Unit & integration tests for the expanded MCP server, install-mcp, and Live Workbench server."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import agent_runtime  # noqa: E402
import dashboard_server  # noqa: E402
import reporters  # noqa: E402


def _make_workspace() -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="rg_wb_"))
    p1 = root / "alpha-py"
    (p1 / "src").mkdir(parents=True)
    (p1 / "pyproject.toml").write_text('[project]\nname = "alpha-py"\nversion = "0.1.0"\ndependencies = ["rich==13.9.0"]\n', encoding="utf-8")
    (p1 / "requirements.txt").write_text("rich==13.9.0\n", encoding="utf-8")
    (p1 / "src" / "app.py").write_text('"""Alpha app."""\n\n\ndef add(a: int, b: int) -> int:\n    """Add two numbers."""\n    return a + b\n', encoding="utf-8")
    (p1 / "tests").mkdir()
    (p1 / "tests" / "test_app.py").write_text("def test_add():\n    assert 1 + 1 == 2\n", encoding="utf-8")

    p2 = root / "beta-vuln"
    p2.mkdir()
    (p2 / "package.json").write_text('{"name": "beta-vuln", "version": "1.0.0"}', encoding="utf-8")
    (p2 / "vuln.py").write_text('def run(x):\n    return eval(x)\n', encoding="utf-8")
    return root


class TestExpandedMcpAndWorkbench(unittest.TestCase):
    """Verify full-project MCP execution, install-mcp merging, and live HTTP workbench."""

    def test_mcp_list_analyze_sbom_and_install_config(self):
        ws = _make_workspace()

        # 1. rg_list_projects discovers both sibling repos.
        list_resp = agent_runtime.handle_mcp_request({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "rg_list_projects", "arguments": {"workspace": str(ws)}},
        }, ws)
        self.assertFalse(list_resp["result"]["isError"])
        listed = json.loads(list_resp["result"]["content"][0]["text"])
        names = [p["name"] for p in listed["projects"]]
        self.assertEqual(names, ["alpha-py", "beta-vuln"])

        # 2. rg_analyze_project runs full check and writes HTML + EU-CRA SBOM artifacts.
        out_html = ws / "out" / "beta.html"
        out_sbom = ws / "out" / "alpha.cdx.json"
        an_resp = agent_runtime.handle_mcp_request({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {
                "name": "rg_analyze_project",
                "arguments": {
                    "path": str(ws / "beta-vuln"),
                    "include_sca": False,
                    "html_output": str(out_html),
                },
            },
        }, ws)
        an_data = json.loads(an_resp["result"]["content"][0]["text"])
        self.assertEqual(an_data["project_name"], "beta-vuln")
        self.assertFalse(an_data["passed"])
        self.assertTrue(out_html.is_file())
        self.assertTrue(any("eval" in f["message"].lower() for f in an_data["top_findings"]))

        # 3. rg_generate_sbom emits EU CRA BSI CycloneDX 1.6 cleanly.
        sbom_resp = agent_runtime.handle_mcp_request({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {
                "name": "rg_generate_sbom",
                "arguments": {
                    "path": str(ws / "alpha-py"),
                    "format": "cyclonedx",
                    "profile": "eu-cra",
                    "include_sca": False,
                    "output_path": str(out_sbom),
                },
            },
        }, ws)
        sbom_data = json.loads(sbom_resp["result"]["content"][0]["text"])
        self.assertEqual(sbom_data["components_count"], 1)
        self.assertTrue(out_sbom.is_file())
        self.assertEqual(json.loads(out_sbom.read_text(encoding="utf-8"))["specVersion"], "1.6")

        # 4. install_mcp_config merges cleanly without destroying existing servers.
        cfg_file = ws / "mcp_config.json"
        cfg_file.write_text(json.dumps({"mcpServers": {"existing": {"command": "echo"}}}), encoding="utf-8")
        written = agent_runtime.install_mcp_config("antigravity", workspace=ws, config_path=cfg_file)
        saved = json.loads(written.read_text(encoding="utf-8"))
        self.assertIn("existing", saved["mcpServers"])
        self.assertIn("repo-guard", saved["mcpServers"])
        self.assertIn("mcp-serve", saved["mcpServers"]["repo-guard"]["args"])

    def test_static_html_omits_project_switcher_while_workbench_renders_it(self):
        static_html = reporters.format_html([], project_name="static-proj")
        self.assertNotIn('id="project-switcher-btn"', static_html)
        self.assertNotIn('id="project-modal"', static_html)

        wb_html = reporters.format_html(
            [], project_name="live-proj",
            workbench={"enabled": True, "workspace": "/tmp/ws", "project_path": "/tmp/ws/live-proj", "projects": []},
        )
        self.assertIn('id="project-switcher-btn"', wb_html)
        self.assertIn('id="project-modal"', wb_html)
        self.assertIn('id="rescan-btn"', wb_html)

    def test_live_workbench_http_api_project_switch_and_streamable_mcp(self):
        ws = _make_workspace()
        server, state = dashboard_server.create_workbench_server(
            ws, initial_project=ws / "alpha-py", host="127.0.0.1", port=0, include_sca=False,
        )
        port = server.server_address[1]
        auth_headers = {"Content-Type": "application/json", "X-RG-Token": state.auth_token}
        bearer_headers = {"Content-Type": "application/json", "Authorization": f"Bearer {state.auth_token}"}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            # GET /api/health confirms SPA is enabled and defensive headers are set
            with opener.open(f"{base}/api/health", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(resp.headers.get("X-Frame-Options"), "SAMEORIGIN")
                self.assertEqual(resp.headers.get("Referrer-Policy"), "no-referrer")
                health = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(health["ok"])
                self.assertTrue(health["spa_enabled"])
                self.assertEqual(health["mcp_endpoint"], "/mcp")

            # GET / renders the React SPA shell with injected per-session auth token meta
            with opener.open(f"{base}/", timeout=10) as resp:
                html_doc = resp.read().decode("utf-8")
                self.assertIn('<div id="root"></div>', html_doc)
                self.assertIn(f'<meta name="rg-auth-token" content="{state.auth_token}" />', html_doc)

            # Mutating POST endpoints reject missing token, wrong token, cross-origin, and cross-site
            for bad_headers in (
                {"Content-Type": "application/json"},
                {"Content-Type": "application/json", "X-RG-Token": "wrong-token"},
                {**auth_headers, "Origin": "https://evil.example"},
                {**auth_headers, "Sec-Fetch-Site": "cross-site"},
            ):
                blocked = urllib.request.Request(
                    f"{base}/api/analyze",
                    data=json.dumps({"path": str(ws / "beta-vuln"), "include_sca": False}).encode("utf-8"),
                    headers=bad_headers,
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as auth_err:
                    opener.open(blocked, timeout=5)
                self.assertEqual(auth_err.exception.code, 403)

            # GET /api/report returns full structured analysis for alpha-py
            with opener.open(f"{base}/api/report", timeout=20) as resp:
                rep = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(rep["ok"])
                self.assertEqual(rep["project_name"], "alpha-py")
                self.assertIn("scores", rep)

            # GET /api/file returns safe source context and blocks traversal
            with opener.open(f"{base}/api/file?file=src/app.py&line=4&radius=3", timeout=10) as resp:
                fctx = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(fctx["ok"])
                self.assertEqual(fctx["language"], "python")
                self.assertTrue(any(row["focus"] for row in fctx["lines"]))
            with self.assertRaises(urllib.error.HTTPError) as trav:
                opener.open(f"{base}/api/file?file=../../etc/passwd&line=1", timeout=5)
            self.assertEqual(trav.exception.code, 403)

            # GET /api/mcp-info lists all 8 MCP tools
            with opener.open(f"{base}/api/mcp-info", timeout=10) as resp:
                minfo = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(minfo["tools"]), 8)

            # POST /api/analyze switches live to beta-vuln and embeds full SPA report
            req = urllib.request.Request(
                f"{base}/api/analyze",
                data=json.dumps({"path": str(ws / "beta-vuln"), "include_sca": False}).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(req, timeout=20) as resp:
                an = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(an["ok"])
                self.assertEqual(an["project_name"], "beta-vuln")
                self.assertFalse(an["passed"])
                self.assertEqual(an["report"]["project_name"], "beta-vuln")

            # GET /api/projects shows both projects scanned now
            with opener.open(f"{base}/api/projects", timeout=10) as resp:
                projs = json.loads(resp.read().decode("utf-8"))["projects"]
                by_name = {p["name"]: p for p in projs}
                self.assertTrue(by_name["alpha-py"]["scanned"])
                self.assertTrue(by_name["beta-vuln"]["scanned"])
                self.assertTrue(by_name["beta-vuln"]["active"])

            # POST /mcp serves Streamable HTTP JSON-RPC 2.0 (authenticated via Bearer token)
            mcp_req = urllib.request.Request(
                f"{base}/mcp",
                data=json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/list"}).encode("utf-8"),
                headers=bearer_headers,
                method="POST",
            )
            with opener.open(mcp_req, timeout=10) as resp:
                mcp_body = json.loads(resp.read().decode("utf-8"))
                tool_names = {t["name"] for t in mcp_body["result"]["tools"]}
                self.assertIn("rg_analyze_project", tool_names)
                self.assertIn("rg_list_projects", tool_names)

            # DNS rebinding Host header guard rejects non-localhost Host
            bad_req = urllib.request.Request(f"{base}/api/health", headers={"Host": "evil.example.com"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                opener.open(bad_req, timeout=5)
            self.assertEqual(ctx.exception.code, 403)

            # GET /api/portfolio summarizes workspace repos
            with opener.open(f"{base}/api/portfolio", timeout=10) as resp:
                port_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(port_data["ok"])
                self.assertEqual(port_data["summary"]["total_repos"], 2)

            # POST /api/autofix/preview -> apply -> 409 conflict -> revert on beta-vuln/vuln.py
            prev_req = urllib.request.Request(
                f"{base}/api/autofix/preview",
                data=json.dumps({
                    "project": str(ws / "beta-vuln"),
                    "finding": {"file": "vuln.py", "line": 2, "category": "security", "message": "Dangerous eval()"},
                }).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(prev_req, timeout=10) as resp:
                prev = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(prev["available"])
                self.assertIn("ast.literal_eval(", prev["diff"])

            # Bad SHA-256 must return 409 Conflict
            conflict_req = urllib.request.Request(
                f"{base}/api/autofix/apply",
                data=json.dumps({
                    "project": str(ws / "beta-vuln"), "file": "vuln.py",
                    "new_text": prev["new_text"], "expected_sha256": "deadbeef",
                }).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as cctx:
                opener.open(conflict_req, timeout=10)
            self.assertEqual(cctx.exception.code, 409)

            apply_req = urllib.request.Request(
                f"{base}/api/autofix/apply",
                data=json.dumps({
                    "project": str(ws / "beta-vuln"), "file": "vuln.py",
                    "new_text": prev["new_text"], "expected_sha256": prev["file_sha256"],
                }).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(apply_req, timeout=10) as resp:
                applied = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(applied["ok"])
                self.assertIn("ast.literal_eval", (ws / "beta-vuln" / "vuln.py").read_text(encoding="utf-8"))

            rev_req = urllib.request.Request(
                f"{base}/api/autofix/revert",
                data=json.dumps({"revert_id": applied["revert_id"]}).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(rev_req, timeout=10) as resp:
                self.assertTrue(json.loads(resp.read().decode("utf-8"))["reverted"])
                self.assertIn("eval(x)", (ws / "beta-vuln" / "vuln.py").read_text(encoding="utf-8"))

            # POST /api/triage/action (not_useful + unmute) & POST /api/vex/statement
            tr_req = urllib.request.Request(
                f"{base}/api/triage/action",
                data=json.dumps({
                    "project": str(ws / "beta-vuln"), "action": "not_useful",
                    "findings": [{"file": "vuln.py", "line": 2, "category": "security", "rule_id": "repo-guard/test", "message": "eval"}],
                    "reason": "False positive",
                }).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(tr_req, timeout=10) as resp:
                tr_res = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(tr_res["ok"])
                self.assertTrue((ws / "beta-vuln" / ".ai" / "rule-feedback.jsonl").is_file())

            vex_req = urllib.request.Request(
                f"{base}/api/vex/statement",
                data=json.dumps({
                    "project": str(ws / "alpha-py"), "cve_id": "CVE-2026-0001",
                    "purl": "pkg:pypi/rich@13.9.0", "status": "not_affected",
                    "justification": "vulnerable_code_not_in_execute_path",
                    "impact_statement": "Not called by app.",
                }).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(vex_req, timeout=10) as resp:
                vex_res = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(vex_res["ok"])
                self.assertTrue((ws / "alpha-py" / ".ai" / "vex.openvex.json").is_file())

            # POST /api/scans (202 Accepted) + GET /api/scans/{id}/stream (SSE)
            scan_req = urllib.request.Request(
                f"{base}/api/scans",
                data=json.dumps({"path": str(ws / "alpha-py"), "include_sca": False}).encode("utf-8"),
                headers=auth_headers,
                method="POST",
            )
            with opener.open(scan_req, timeout=10) as resp:
                self.assertEqual(resp.status, 202)
                scan_meta = json.loads(resp.read().decode("utf-8"))
            with opener.open(f"{base}{scan_meta['stream_url']}", timeout=20) as resp:
                self.assertIn("text/event-stream", resp.headers.get("Content-Type", ""))
                sse_body = resp.read().decode("utf-8")
                self.assertIn("event: scan_start", sse_body)
                self.assertIn("event: scan_complete", sse_body)
        finally:
            state.stop_watcher()
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
