#!/usr/bin/env python3
"""Unit & integration tests for the expanded MCP server, install-mcp, and Live Workbench server."""
from __future__ import annotations

import gzip
import json
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import agent_runtime  # noqa: E402
import dashboard_server  # noqa: E402
import reporters  # noqa: E402
import sca  # noqa: E402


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

            # GET /api/mcp-info lists all 13 MCP tools
            with opener.open(f"{base}/api/mcp-info", timeout=10) as resp:
                minfo = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(minfo["tools"]), 13)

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
                self.assertTrue((ws / "beta-vuln" / ".repo-guard" / "rule-feedback.jsonl").is_file())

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
                self.assertTrue((ws / "alpha-py" / ".repo-guard" / "vex.openvex.json").is_file())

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


class TestWorkbenchPerfAndReliability(unittest.TestCase):
    """Regressions for triage release-gate refresh, gzip/caching, watch loop, portfolio cache, and SCA."""

    def test_baseline_only_high_blocker_flips_release_gate_to_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp)
            proj = ws / "gate-demo"
            (proj / "src").mkdir(parents=True)
            (proj / "tests").mkdir()
            (proj / "README.md").write_text("# Gate Demo\n", encoding="utf-8")
            (proj / "pyproject.toml").write_text('[project]\nname = "gate-demo"\nversion = "0.1.0"\n', encoding="utf-8")
            (proj / "src" / "calc.py").write_text(
                '"""Calculator module."""\n\n\n'
                'def parse_expr(raw: str) -> object:\n'
                '    """Parse a raw expression."""\n'
                '    return eval(raw)\n',
                encoding="utf-8",
            )
            (proj / "tests" / "test_calc.py").write_text("def test_ok() -> None:\n    assert 1 == 1\n", encoding="utf-8")

            server, state = dashboard_server.create_workbench_server(
                ws, initial_project=proj, host="127.0.0.1", port=0,
                include_sca=False, watch_enabled=False,
            )
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                auth_headers = {"Content-Type": "application/json", "X-RG-Token": state.auth_token}

                res = state.analyze(proj, include_sca=False)
                self.assertFalse(res["passed"])
                self.assertFalse(res["gate"]["passed"])
                highs = [f for f in res["findings"] if f.get("severity") == "high" and f.get("category") != "structure"]
                self.assertEqual(len(highs), 1)

                tr_req = urllib.request.Request(
                    f"{base}/api/triage/action",
                    data=json.dumps({
                        "project": str(proj),
                        "action": "baseline",
                        "findings": highs,
                        "reason": "Accepted legacy eval",
                    }).encode("utf-8"),
                    headers=auth_headers,
                    method="POST",
                )
                with opener.open(tr_req, timeout=10) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(payload["ok"])
                updated = payload["report"]
                self.assertTrue(updated["passed"])
                self.assertTrue(updated["gate"]["passed"])
                self.assertEqual(updated["gate"]["reasons"], [])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_gzip_compression_and_cache_control_headers(self):
        ws = _make_workspace()
        server, state = dashboard_server.create_workbench_server(
            ws, initial_project=ws / "alpha-py", host="127.0.0.1", port=0,
            include_sca=False, watch_enabled=False,
        )
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            # Large JSON report with Accept-Encoding: gzip must return gzip-compressed payload
            gz_req = urllib.request.Request(f"{base}/api/report", headers={"Accept-Encoding": "gzip, deflate"})
            with opener.open(gz_req, timeout=20) as resp:
                self.assertEqual(resp.headers.get("Content-Encoding"), "gzip")
                self.assertEqual(resp.headers.get("Vary"), "Accept-Encoding")
                self.assertIn("no-cache", resp.headers.get("Cache-Control", ""))
                rep_gz = json.loads(gzip.decompress(resp.read()).decode("utf-8"))
                self.assertTrue(rep_gz["ok"])

            # Without Accept-Encoding: gzip, response stays uncompressed
            plain_req = urllib.request.Request(f"{base}/api/report", headers={"Accept-Encoding": "identity"})
            with opener.open(plain_req, timeout=20) as resp:
                self.assertIsNone(resp.headers.get("Content-Encoding"))
                rep_plain = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(rep_gz["project_name"], rep_plain["project_name"])

            # Index HTML keeps no-cache; hashed /assets/* gets immutable 1-year caching
            with opener.open(f"{base}/", timeout=10) as resp:
                self.assertIn("no-cache", resp.headers.get("Cache-Control", ""))
            assets_dir = state.spa_dir / "assets"
            if assets_dir.is_dir():
                asset_files = [p for p in assets_dir.iterdir() if p.is_file() and p.suffix in (".js", ".css")]
                if asset_files:
                    asset_req = urllib.request.Request(
                        f"{base}/assets/{asset_files[0].name}",
                        headers={"Accept-Encoding": "gzip"},
                    )
                    with opener.open(asset_req, timeout=10) as resp:
                        self.assertEqual(
                            resp.headers.get("Cache-Control"),
                            "public, max-age=31536000, immutable",
                        )
                        if asset_files[0].stat().st_size >= 1024:
                            self.assertEqual(resp.headers.get("Content-Encoding"), "gzip")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_watch_loop_does_not_swallow_edit_within_cooldown_after_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp)
            proj = ws / "fast-edit"
            proj.mkdir()
            app_py = proj / "app.py"
            app_py.write_text('"""Demo."""\n\n\ndef ok(x: int) -> int:\n    """Ok."""\n    return x + 1\n', encoding="utf-8")

            state = dashboard_server.WorkbenchState(
                ws, initial_project=proj, default_include_sca=False,
                watch_enabled=True, watch_interval=0.15,
            )
            state.start_watcher()
            _, q = state.subscribe_live()
            try:
                # Finish a scan and immediately write an edit (0.05s later — well under old 0.8s swallow window!)
                state.analyze(proj, include_sca=False)
                time.sleep(0.05)
                app_py.write_text('def bad(x):\n    return eval(x)\n', encoding="utf-8")

                ev_name, payload = q.get(timeout=8.0)
                self.assertEqual(ev_name, "live_update")
                self.assertIn("app.py", payload["changed_files"])
                self.assertTrue(
                    any("eval" in f["message"].lower() for f in payload["report"]["findings"])
                )
            finally:
                state.unsubscribe_live(q)
                state.stop_watcher()

    def test_portfolio_snapshot_caches_and_invalidates_on_analyze(self):
        ws = _make_workspace()
        state = dashboard_server.WorkbenchState(
            ws, initial_project=ws / "alpha-py", default_include_sca=False, watch_enabled=False,
        )
        with mock.patch.object(dashboard_server, "_probe_portfolio_repo", wraps=dashboard_server._probe_portfolio_repo) as spy:
            p1 = state.portfolio_snapshot()
            self.assertEqual(spy.call_count, 2)
            p2 = state.portfolio_snapshot()
            self.assertEqual(spy.call_count, 2)
            self.assertEqual(p1, p2)

            # Analyzing a project invalidates the 5s portfolio cache immediately
            state.analyze(ws / "alpha-py", include_sca=False)
            p3 = state.portfolio_snapshot()
            self.assertEqual(spy.call_count, 4)
            self.assertEqual(p3["summary"]["unscanned_or_stale"], 1)

    def test_sca_parallel_details_preserve_order_and_bypass_cache_when_patched(self):
        deps = [("PyPI", "pkg-a", "1.0.0"), ("PyPI", "pkg-b", "2.0.0"), ("PyPI", "pkg-c", "3.0.0")]
        results = [
            {"vulns": [{"id": "GHSA-0001"}]},
            {"vulns": [{"id": "GHSA-0002"}]},
            {"vulns": [{"id": "GHSA-0003"}]},
        ]
        parsed = {"files": ["requirements.txt"], "manifest_by_dep": {}, "purl_by_dep": {}}

        def fake_detail(vid: str, pkg: str = "") -> dict:
            if vid == "GHSA-0001":
                time.sleep(0.05)
            return {
                "severity": "high", "cvss_score": 8.0, "aliases": [], "symbols": [],
                "summary": f"{vid}:{pkg}", "fixed_version": "9.9.9", "url": f"https://osv.dev/vulnerability/{vid}",
            }

        with mock.patch.object(sca, "_fetch_vuln_detail", side_effect=fake_detail):
            entries = sca._collect_vulnerable_entries(deps, results, parsed, detail_budget=3)
        self.assertEqual([e["name"] for e in entries], ["pkg-a", "pkg-b", "pkg-c"])
        self.assertEqual([e["summary"] for e in entries], ["GHSA-0001:pkg-a", "GHSA-0002:pkg-b", "GHSA-0003:pkg-c"])

        # Cache must be bypassed automatically when urlopen is patched
        with mock.patch.object(sca.urllib.request, "urlopen") as fake_open:
            self.assertFalse(sca._can_use_cache())
            self.assertEqual(fake_open.call_count, 0)


class TestSecurityAndDoraRegressions(unittest.TestCase):
    """Phase 0 & Phase 2.1 regressions: MCP CWE-22 traversal, arch_health findings, unified security cats, DORA git proxies."""

    def test_mcp_apply_and_verify_blocks_path_traversal(self):
        ws = _make_workspace()
        proj = ws / "alpha-py"
        secret_file = ws / "outside_secret.txt"
        secret_file.write_text("TOP_SECRET_VALUE=12345\n", encoding="utf-8")

        for bad_file in ("../outside_secret.txt", "../../etc/passwd", str(secret_file), "/etc/passwd"):
            resp = agent_runtime.handle_mcp_request({
                "jsonrpc": "2.0", "id": 91, "method": "tools/call",
                "params": {
                    "name": "repo_guard_apply_and_verify",
                    "arguments": {"path": str(proj), "file": bad_file, "new_text": "x = 1\n"},
                },
            }, proj)
            payload = json.loads(resp["result"]["content"][0]["text"])
            self.assertFalse(payload["ok"], f"Expected rejection for {bad_file}")
            self.assertFalse(payload["passed"])
            self.assertIn("traversal", payload.get("error", "").lower())
            self.assertNotIn("TOP_SECRET_VALUE", json.dumps(payload))

    def test_mcp_arch_health_passes_findings_into_forensics(self):
        import subprocess
        ws = _make_workspace()
        proj = ws / "beta-vuln"
        subprocess.run(["git", "-C", str(proj), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(proj), "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", str(proj), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(proj), "add", "."], check=True)
        subprocess.run(["git", "-C", str(proj), "commit", "-q", "-m", "feat: initial"], check=True)

        resp = agent_runtime.handle_mcp_request({
            "jsonrpc": "2.0", "id": 92, "method": "tools/call",
            "params": {"name": "rg_arch_health", "arguments": {"path": str(proj)}},
        }, proj)
        data = json.loads(resp["result"]["content"][0]["text"])
        hotspots = data.get("clean_code_depth", {}).get("churn_weighted_hotspots", [])
        self.assertTrue(any(h["file"] == "vuln.py" and h["base_risk"] > 0 for h in hotspots), hotspots)

    def test_git_forensics_unified_security_categories_and_dora_proxies(self):
        import subprocess
        import check_runner
        import git_forensics

        self.assertEqual(git_forensics._SECURITY_CATEGORIES, check_runner.SECURITY_CATEGORIES)
        self.assertIn("ai_appsec", git_forensics._SECURITY_CATEGORIES)
        self.assertIn("iac", git_forensics._SECURITY_CATEGORIES)

        # Verify SPEC §2.3 explicit layer violation blocks while v4 arch_health heuristic stays advisory.
        self.assertTrue(check_runner.has_blocking_high([
            {"severity": "high", "category": "architecture_violation", "rule_id": "layer-boundary"},
        ]))
        self.assertFalse(check_runner.has_blocking_high([
            {"severity": "high", "category": "architecture_violation", "rule_id": "repo-guard/arch/god-class"},
        ]))

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "sub").mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
            (repo / "sub" / "mod.py").write_text("\n".join(f"x_{i} = {i}" for i in range(420)) + "\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "feat: big initial batch"], check=True)
            (repo / "sub" / "mod.py").write_text("x_0 = 99\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "fix: immediate rework"], check=True)
            (repo / "untracked.py").write_text("y = 1\n", encoding="utf-8")

            # Analyzing from a subdirectory still resolves git root and computes DORA proxies.
            rep = git_forensics.analyze_git_forensics(
                repo / "sub",
                [{"file": "mod.py", "severity": "high", "category": "ai_appsec"}],
            )
            self.assertTrue(rep["available"])
            dora = rep["dora"]
            self.assertEqual(dora["dirty_files"], 1)
            self.assertGreaterEqual(dora["oversized_commits_gt400"], 1)
            self.assertEqual(dora["rework_commits"], 1)
            self.assertGreater(dora["rework_rate_pct"], 0.0)
            self.assertTrue(any(h["file"] == "mod.py" and h["sec_points"] == 10 for h in rep["hotspots"]))


if __name__ == "__main__":
    unittest.main()
