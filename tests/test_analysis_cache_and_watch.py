#!/usr/bin/env python3
"""Tests for lossless content-hash SQLite AST caching and live file-watcher SSE auto-rescan."""
from __future__ import annotations

import json
import os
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

import analysis_cache  # noqa: E402
import dashboard_server  # noqa: E402
import slop_python  # noqa: E402
import slop_universal  # noqa: E402


class TestAnalysisCacheFidelity(unittest.TestCase):
    """Prove the content-hash cache is 100% lossless and invalidates on every input change."""

    def test_python_and_universal_warm_cache_matches_cold_exact(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as tmp_cache:
            root = pathlib.Path(tmp_repo)
            py_a = root / "app.py"
            py_a.write_text(
                "def bad_func(x):\n"
                "    try:\n"
                "        return eval(x)\n"
                "    except:\n"
                "        pass\n",
                encoding="utf-8",
            )
            js_a = root / "web.js"
            js_a.write_text("function run(s) { return eval(s); }\n", encoding="utf-8")

            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp_cache}, clear=False):
                # Cold pass
                cold_py = slop_python.PythonSlopDetector(root, {}).analyze_files([py_a])
                cold_js = slop_universal.UniversalSlopDetector(root).analyze_files([js_a])
                self.assertTrue(len(cold_py.findings) >= 2)
                self.assertTrue(len(cold_js.findings) >= 1)

                # Warm pass must return byte-for-byte identical findings & scores
                warm_py = slop_python.PythonSlopDetector(root, {}).analyze_files([py_a])
                warm_js = slop_universal.UniversalSlopDetector(root).analyze_files([js_a])
                self.assertEqual(cold_py.findings, warm_py.findings)
                self.assertEqual(cold_py.score, warm_py.score)
                self.assertEqual(cold_js.findings, warm_js.findings)
                self.assertEqual(cold_js.score, warm_js.score)

                # Verify SQLite actually recorded entries and served hits
                with analysis_cache.AnalysisCache() as c:
                    cfg_fp = analysis_cache.config_fingerprint(slop_python.PythonSlopDetector(root, {}).cfg, {})
                    key = c.make_key("python", cfg_fp, "app.py", py_a.read_bytes())
                    hit = c.get(key)
                    self.assertIsNotNone(hit)
                    self.assertEqual(c.hits, 1)

    def test_single_byte_edit_and_config_change_invalidate_immediately(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as tmp_cache:
            root = pathlib.Path(tmp_repo)
            py_a = root / "mod.py"
            py_a.write_text('"""Doc."""\n\n\ndef safe(x: int) -> int:\n    """Safe."""\n    return x + 1\n', encoding="utf-8")

            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp_cache}, clear=False):
                r1 = slop_python.PythonSlopDetector(root, {}).analyze_files([py_a])
                self.assertFalse(any(f.category == "security" for f in r1.findings))

                # Mutate file content -> must immediately detect eval() with zero stale cache hit
                py_a.write_text('"""Doc."""\n\n\ndef safe(x: str) -> object:\n    """Unsafe."""\n    return eval(x)\n', encoding="utf-8")
                r2 = slop_python.PythonSlopDetector(root, {}).analyze_files([py_a])
                self.assertTrue(any("eval" in f.message.lower() for f in r2.findings))

                # Changing .ai/config.json disabled categories / limits changes config fingerprint
                fp_before = analysis_cache.config_fingerprint({"complexity": {"max_complexity": 12}})
                fp_after = analysis_cache.config_fingerprint({"complexity": {"max_complexity": 5}})
                self.assertNotEqual(fp_before, fp_after)

    def test_env_opt_out_disables_cache_cleanly(self):
        with mock.patch.dict(os.environ, {"REPO_GUARD_NO_CACHE": "1"}, clear=False):
            self.assertFalse(analysis_cache.is_cache_enabled())
            with analysis_cache.AnalysisCache() as c:
                self.assertIsNone(c.get("any-key"))


class TestLiveFileWatcherAndSse(unittest.TestCase):
    """Verify background watcher detects source edits, skips .ai metadata, and pushes SSE updates."""

    def test_snapshot_skips_ai_metadata_and_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("x = 1\n", encoding="utf-8")
            (root / ".ai").mkdir()
            (root / ".ai" / "rule-feedback.jsonl").write_text("{}\n", encoding="utf-8")
            (root / ".repo-guard").mkdir()
            (root / ".repo-guard" / "rule-feedback.jsonl").write_text("{}\n", encoding="utf-8")
            (root / ".repo-guard-baseline.json").write_text("{}\n", encoding="utf-8")
            (root / ".tmp-atomic.py").write_text("x = 2\n", encoding="utf-8")

            snap = dashboard_server._snapshot_watch_tree(root)
            self.assertIn("src/main.py", snap)
            self.assertNotIn(".ai/rule-feedback.jsonl", snap)
            self.assertNotIn(".repo-guard/rule-feedback.jsonl", snap)
            self.assertNotIn(".repo-guard-baseline.json", snap)
            self.assertNotIn(".tmp-atomic.py", snap)

    def test_live_watcher_emits_update_on_edit_and_watch_toggle_requires_auth(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp)
            proj = ws / "live-demo"
            proj.mkdir()
            app_py = proj / "app.py"
            app_py.write_text('"""Demo."""\n\n\ndef add(a: int, b: int) -> int:\n    """Add."""\n    return a + b\n', encoding="utf-8")

            server, state = dashboard_server.create_workbench_server(
                ws, initial_project=proj, host="127.0.0.1", port=0,
                include_sca=False, watch_enabled=True, watch_interval=0.2,
            )
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                auth_headers = {"Content-Type": "application/json", "X-RG-Token": state.auth_token}

                # POST /api/watch rejects unauthenticated call with 403
                bad_req = urllib.request.Request(
                    f"{base}/api/watch",
                    data=json.dumps({"enabled": False}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as err:
                    opener.open(bad_req, timeout=5)
                self.assertEqual(err.exception.code, 403)

                # Subscribe directly to live queue and trigger a real file edit
                enabled, q = state.subscribe_live()
                self.assertTrue(enabled)
                try:
                    # Wait for watcher baseline snapshot + cooldown window
                    time.sleep(1.1)
                    app_py.write_text('def bad(x):\n    return eval(x)\n', encoding="utf-8")

                    ev_name, payload = q.get(timeout=8.0)
                    self.assertEqual(ev_name, "live_update")
                    self.assertIn("app.py", payload["changed_files"])
                    self.assertTrue(
                        any("eval" in f["message"].lower() for f in payload["report"]["findings"])
                    )
                finally:
                    state.unsubscribe_live(q)

                # Authenticated POST /api/watch toggles watch state cleanly
                toggle_req = urllib.request.Request(
                    f"{base}/api/watch",
                    data=json.dumps({"enabled": False}).encode("utf-8"),
                    headers=auth_headers,
                    method="POST",
                )
                with opener.open(toggle_req, timeout=5) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(body["ok"])
                    self.assertFalse(body["watch_enabled"])
            finally:
                state.stop_watcher()
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
