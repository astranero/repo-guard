#!/usr/bin/env python3
"""
Exhaustive branch, mutation-killing, adversarial fuzz, concurrency, and HTTP-security
verification suite for repo-guard v3 engines.
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import json
import os
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import analysis_cache  # noqa: E402
import autofix_codemods  # noqa: E402
import dashboard_server  # noqa: E402
import secret_engine  # noqa: E402
import slop_python  # noqa: E402
import slop_universal  # noqa: E402
import slopsquat_guard  # noqa: E402
import taint_engine  # noqa: E402
import workbench_ops  # noqa: E402


class TestSlopsquatRegistryParsingBranches(unittest.TestCase):
    """Directly exercise `_query_registry` JSON parsing & error branches across PyPI, npm, crates.io."""

    def test_pypi_query_registry_200_404_500_and_malformed(self):
        # 200 OK with releases and project URLs
        payload = {
            "info": {"home_page": "", "project_urls": {"Source": "https://github.com/org/pkg"}},
            "releases": {"0.1.0": [{"upload_time_iso_8601": "2020-01-01T00:00:00Z"}]},
        }
        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(200, payload)):
            res = slopsquat_guard._query_registry("PyPI", "rich")
            self.assertTrue(res["checked"])
            self.assertTrue(res["exists"])
            self.assertTrue(res["has_repo_url"])
            self.assertGreater(res["age_days"], 365)

        # 404 Not Found
        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(404, None)):
            res404 = slopsquat_guard._query_registry("PyPI", "nonexistent-xyz")
            self.assertTrue(res404["checked"])
            self.assertFalse(res404["exists"])

        # 500 Server Error or non-dict JSON -> checked=False
        for bad in ((500, None), (200, ["not-a-dict"])):
            with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=bad):
                res_err = slopsquat_guard._query_registry("PyPI", "flaky")
                self.assertFalse(res_err["checked"])
                self.assertIsNone(res_err["exists"])

    def test_npm_and_crates_query_registry_branches(self):
        npm_ok = {
            "time": {"created": "2021-06-01T00:00:00Z"},
            "versions": {"1.0.0": {}, "1.1.0": {}},
            "repository": {"url": "https://github.com/org/jslib"},
        }
        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(200, npm_ok)):
            r = slopsquat_guard._query_registry("npm", "jslib")
            self.assertTrue(r["checked"] and r["exists"] and r["has_repo_url"])
            self.assertEqual(r["version_count"], 2)

        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(404, None)):
            r404 = slopsquat_guard._query_registry("npm", "missing-npm")
            self.assertTrue(r404["checked"] and r404["exists"] is False)

        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(503, None)):
            r503 = slopsquat_guard._query_registry("npm", "down-npm")
            self.assertFalse(r503["checked"])

        crate_ok = {
            "crate": {"created_at": "2022-01-01T00:00:00Z", "repository": "https://github.com/org/serde"},
            "versions": [{"num": "1.0.0"}],
        }
        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(200, crate_ok)):
            rc = slopsquat_guard._query_registry("crates.io", "serde")
            self.assertTrue(rc["checked"] and rc["exists"] and rc["has_repo_url"])

        with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=(404, None)):
            rc404 = slopsquat_guard._query_registry("cargo", "missing-crate")
            self.assertTrue(rc404["checked"] and rc404["exists"] is False)

        for bad in ((500, None), (200, "bad")):
            with mock.patch.object(slopsquat_guard, "_http_get_json", return_value=bad):
                rc_err = slopsquat_guard._query_registry("crates.io", "bad-crate")
                self.assertFalse(rc_err["checked"])

        # Unsupported ecosystem -> unchecked
        self.assertFalse(slopsquat_guard._query_registry("unknown-eco", "foo")["checked"])

    def test_verify_package_defaults_to_live_network_and_rejects_bad_names(self):
        # Malformed names blocked immediately without network
        bad = slopsquat_guard.verify_package("PyPI", "../evil;rm -rf /", allow_network=False)
        self.assertEqual(bad["verdict"], "block")
        self.assertFalse(bad["safe"])

        # Default allow_network=True MUST invoke _query_registry
        with mock.patch.object(
            slopsquat_guard, "_query_registry",
            return_value={"checked": True, "exists": True, "age_days": 400, "has_repo_url": True},
        ) as m_query, mock.patch.object(slopsquat_guard, "_load_cache", return_value={}), \
           mock.patch.object(slopsquat_guard, "_save_cache"):
            res = slopsquat_guard.verify_package("PyPI", "healthy-established-pkg")
            self.assertTrue(m_query.called)
            self.assertTrue(res["safe"])
            self.assertEqual(res["verdict"], "allow")

        # HTTP scheme rejection in _http_get_json
        self.assertEqual(slopsquat_guard._http_get_json("http://insecure.example/x"), (0, None))
        self.assertEqual(slopsquat_guard._http_get_json("file:///etc/passwd"), (0, None))


class TestAutofixCodemodGuardsAndDependencies(unittest.TestCase):
    """Kill mutation survivors in extension filtering, line scoping, and dependency pin bumps."""

    def test_extension_guards_prevent_cross_language_misrewrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # Python-only rule (`verify=False`) must NOT rewrite a .js file
            js_f = root / "cfg.js"
            js_f.write_text("const verify=False;\n", encoding="utf-8")
            p_js = workbench_ops.preview_autofix(root, {"file": "cfg.js", "line": 1, "category": "security", "message": "tls"})
            self.assertFalse(p_js["available"])

            # JS-only rule (`.innerHTML =`) must NOT rewrite a .py file
            py_f = root / "dom.py"
            py_f.write_text("el.innerHTML = 'hi'\n", encoding="utf-8")
            p_py = workbench_ops.preview_autofix(root, {"file": "dom.py", "line": 1, "category": "security", "message": "xss"})
            self.assertFalse(p_py["available"])

    def test_line_scoping_and_zero_line_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # Line 1 finding should NOT match an eval() down on line 10
            py_f = root / "scoped.py"
            py_f.write_text("x = 1\n" * 9 + "y = eval(z)\n", encoding="utf-8")
            p_miss = workbench_ops.preview_autofix(root, {"file": "scoped.py", "line": 1, "category": "security", "message": "other"})
            self.assertFalse(p_miss["available"])

            # line == 0 file-level finding on GH Actions workflow at line 5 (kills line_num > 0 -> >= 0)
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf = wf_dir / "ci.yml"
            wf.write_text("name: CI\non: [push]\njobs:\n  t:\n    steps:\n      - uses: actions/checkout@v4\n", encoding="utf-8")
            p_wf0 = workbench_ops.preview_autofix(root, {"file": ".github/workflows/ci.yml", "line": 0, "category": "supply_chain", "message": "not pinned"})
            self.assertTrue(p_wf0["available"])
            self.assertIn("11d5960a326750d5838078e36cf38b85af677262", p_wf0["new_text"])

            # Already-pinned GH Action must NOT double-pin (kills tag_ref in cur and pinned_ref not in cur)
            wf.write_text("steps:\n  - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4\n", encoding="utf-8")
            p_pinned = workbench_ops.preview_autofix(root, {"file": ".github/workflows/ci.yml", "line": 2, "category": "supply_chain", "message": "check"})
            self.assertFalse(p_pinned["available"])

            # line == 0 file-level finding on Dockerfile adds USER nonroot cleanly
            df = root / "Dockerfile"
            df.write_text("FROM alpine:3.20\nRUN echo hi\n", encoding="utf-8")
            p_df = workbench_ops.preview_autofix(root, {"file": "Dockerfile", "line": 0, "category": "ai_guard", "message": "Missing non-root USER"})
            self.assertTrue(p_df["available"])
            self.assertIn("USER nonroot", p_df["new_text"])

            # requests.get that ALREADY has timeout= must NOT duplicate timeout=30
            req_ok = root / "ok.py"
            req_ok.write_text('import requests\nrequests.get("https://x", timeout=5)\n', encoding="utf-8")
            p_dup = workbench_ops.preview_autofix(root, {"file": "ok.py", "line": 2, "category": "security", "message": "timeout"})
            self.assertFalse(p_dup["available"])

    def test_dependency_bump_direct_and_transitive_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            req = root / "requirements.txt"
            req.write_text("requests==2.28.0\nrich==13.9.0\n", encoding="utf-8")
            finding = {
                "file": "requirements.txt", "line": 0, "category": "dependency",
                "message": "Vulnerable dependency requests 2.28.0 (PyPI): 1 advisory — CVE-2024-1 (fix: upgrade to 2.32.4)",
            }
            p_dir = workbench_ops.preview_autofix(root, finding)
            self.assertTrue(p_dir["available"])
            self.assertIn("requests==2.32.4", p_dir["new_text"])

            # Transitive uv.lock returns suggested_command cleanly
            (root / "uv.lock").write_text("version = 1\n", encoding="utf-8")
            trans_finding = {
                "file": "uv.lock", "line": 0, "category": "dependency",
                "message": "Vulnerable dependency urllib3 1.26.0 (PyPI): 1 advisory — CVE-2024-2 (fix: upgrade to 2.2.3)",
            }
            p_tr = workbench_ops.preview_autofix(root, trans_finding)
            self.assertFalse(p_tr["available"])
            self.assertIn("uv lock --upgrade-package urllib3", p_tr["suggested_command"])


class TestTaintEdgeCasesAndAdversarialFuzzing(unittest.TestCase):
    """Fuzz all v3 engines with cycles, binary/corrupt files, symlinks, non-ASCII, and sanitizers."""

    def test_taint_handles_cyclic_calls_and_sanitizer_shadowing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            # Mutual recursion between a.py <-> b.py must terminate cleanly within _MAX_CALL_DEPTH
            (r / "a.py").write_text("from b import ping\ndef pong(x):\n    return ping(x)\n", encoding="utf-8")
            (r / "b.py").write_text("from a import pong\ndef ping(x):\n    return pong(x)\n", encoding="utf-8")
            # Helper named `quote` with an unsafe sink must NOT trigger when caller uses bare `quote`
            (r / "sinkmod.py").write_text("def quote(s):\n    return eval(s)\n", encoding="utf-8")
            (r / "web.py").write_text(
                '@app.get("/q")\n'
                'def safe_route(user_in):\n'
                '    return quote(user_in)\n',
                encoding="utf-8",
            )
            rep = taint_engine.analyze_cross_file_taint(r)
            self.assertEqual(rep["cross_file_findings"], [])

    def test_taint_aliases_exact_js_lines_depth_cap_and_helpers(self):
        import ast as _ast

        # Direct helper unit checks (kills _is_dynamic_sql_arg & _has_shell_true & _expr_taint_info mutants)
        self.assertFalse(taint_engine._is_dynamic_sql_arg(_ast.parse('"SELECT 1"').body[0].value))
        self.assertTrue(taint_engine._has_shell_true(_ast.parse("subprocess.run(x, shell=True)").body[0].value))
        self.assertFalse(taint_engine._has_shell_true(_ast.parse("subprocess.run(x, shell=False)").body[0].value))
        expr = _ast.parse('request.args["id"] + suffix').body[0].value
        src_lbl, _ = taint_engine._expr_taint_info(expr, {}, {})
        self.assertEqual(src_lbl, "request.args")

        # Aliased import (`from db import run_sql as exec_db`) must propagate cross-file taint
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            (r / "db.py").write_text('def run_sql(c, u):\n    return c.execute(f"SELECT * FROM t WHERE id={u}")\n', encoding="utf-8")
            (r / "ep.py").write_text(
                'from db import run_sql as exec_db\n'
                '@app.get("/x")\n'
                'def handler(c, uid):\n'
                '    return exec_db(c, uid)\n',
                encoding="utf-8",
            )
            rep = taint_engine.analyze_cross_file_taint(r)
            self.assertEqual(len(rep["cross_file_findings"]), 1)

        # Exact JS line numbers in multi-line function (kills `start_line + l_off` -> `start_line - l_off`)
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            (r / "dom.ts").write_text(
                "export function renderBox(val: string) {\n"
                "  const clean = val;\n"
                "  el.innerHTML = clean;\n"
                "}\n",
                encoding="utf-8",
            )
            (r / "view.ts").write_text(
                "import { renderBox } from './dom';\n"
                "export function show() {\n"
                "  const q = location.search;\n"
                "  renderBox(q);\n"
                "}\n",
                encoding="utf-8",
            )
            rep_js = taint_engine.analyze_cross_file_taint(r)
            self.assertEqual(len(rep_js["cross_file_findings"]), 1)
            self.assertIn("dom.ts:3", rep_js["cross_file_findings"][0]["message"])

        # 8-hop chain exceeds _MAX_CALL_DEPTH (6) and must stop cleanly without exceeding depth cap
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            (r / "h0.py").write_text("def f0(x):\n    return eval(x)\n", encoding="utf-8")
            for i in range(1, 8):
                (r / f"h{i}.py").write_text(f"from h{i-1} import f{i-1}\ndef f{i}(x):\n    return f{i-1}(x)\n", encoding="utf-8")
            (r / "entry.py").write_text('from h7 import f7\n@app.get("/d")\ndef go(u):\n    return f7(u)\n', encoding="utf-8")
            rep_deep = taint_engine.analyze_cross_file_taint(r)
            self.assertEqual(rep_deep["cross_file_findings"], [])

        # Gitignored generated files must NOT be scanned by taint_engine (kills respect_gitignore=True -> False)
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            (r / ".gitignore").write_text("ignored_gen/\n", encoding="utf-8")
            (r / "ignored_gen").mkdir()
            (r / "ignored_gen" / "db.py").write_text('def run(c, u):\n    return c.execute(f"SELECT * FROM x WHERE id={u}")\n', encoding="utf-8")
            (r / "ignored_gen" / "api.py").write_text('from db import run\n@app.get("/i")\ndef ep(c, u):\n    return run(c, u)\n', encoding="utf-8")
            self.assertEqual(taint_engine.analyze_cross_file_taint(r)["cross_file_findings"], [])

    def test_analysis_cache_prunes_oldest_entries_above_max_cap(self):
        import sqlite3

        from slop_models import SlopFinding

        with tempfile.TemporaryDirectory() as tmp_cache:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp_cache}, clear=False), \
                 mock.patch.object(analysis_cache, "_MAX_ENTRIES", 5):
                with analysis_cache.AnalysisCache() as c:
                    for i in range(8):
                        c.put(f"k-{i}", [SlopFinding("low", "style", f"m{i}", "a.py", i, 0.5)])
                db = pathlib.Path(tmp_cache) / "ast-cache-v1.sqlite"
                with contextlib.closing(sqlite3.connect(str(db))) as conn:
                    cnt = conn.execute("SELECT COUNT(*) FROM file_findings").fetchone()[0]
                self.assertLessEqual(cnt, 5)

    def test_fuzz_binary_nullbytes_non_ascii_and_huge_lines_never_crash(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as cache_dir:
            root = pathlib.Path(tmp)
            # Invalid UTF-8 + null bytes
            (root / "corrupt.py").write_bytes(b"\xff\xfe\x00\x00def bad(:\n")
            # Non-ASCII UTF-8 filename + CRLF endings + huge 12,000-char line
            utf_file = root / "café_модуль.py"
            utf_file.write_text('x = "' + ("a" * 12000) + '"\r\ndef ok(v: int) -> int:\r\n    return v + 1\r\n', encoding="utf-8")
            # Malformed JS
            js_corrupt = root / "broken.ts"
            js_corrupt.write_bytes(b"\xff\xfe function {{{ (\x00")

            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": cache_dir}, clear=False):
                # None of these may raise
                slop_python.PythonSlopDetector(root, {}).analyze_files([root / "corrupt.py", utf_file])
                slop_universal.UniversalSlopDetector(root).analyze_files([js_corrupt])
                taint_engine.analyze_cross_file_taint(root)
                secret_engine.scan_bpe_and_encoded_secrets("\x00" + "A" * 10000, "fuzz.py")
                autofix_codemods.run_local_test_proof(root, "café_модуль.py")

    def test_symlink_escape_is_blocked_by_workbench_ops(self):
        with tempfile.TemporaryDirectory() as tmp_outside, tempfile.TemporaryDirectory() as tmp_repo:
            secret_outside = pathlib.Path(tmp_outside) / "host_secret.txt"
            secret_outside.write_text("TOP_SECRET\n", encoding="utf-8")
            repo = pathlib.Path(tmp_repo)
            link = repo / "escape.py"
            try:
                link.symlink_to(secret_outside)
            except OSError:
                self.skipTest("symlinks unavailable on this platform")
            with self.assertRaises(PermissionError):
                workbench_ops.preview_autofix(repo, {"file": "escape.py", "line": 1, "message": "eval"})
            with self.assertRaises(PermissionError):
                dashboard_server.read_file_context(repo, "escape.py", focus_line=1)


class TestConcurrencyAndFullHttpSecurityMatrix(unittest.TestCase):
    """Hammer SQLite cache, atomic write-back, and every POST route's auth/CSRF boundary."""

    def test_concurrent_sqlite_cache_and_atomic_triage_writes(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as tmp_cache:
            root = pathlib.Path(tmp_repo)
            files = []
            for i in range(8):
                f = root / f"m{i}.py"
                f.write_text(f"def fn_{i}(x):\n    return eval(x)\n", encoding="utf-8")
                files.append(f)

            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp_cache}, clear=False):
                def _scan_worker(_idx: int) -> int:
                    rep = slop_python.PythonSlopDetector(root, {}).analyze_files(files)
                    return len(rep.findings)

                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                    counts = list(pool.map(_scan_worker, range(16)))
                self.assertEqual(len(set(counts)), 1, f"Inconsistent concurrent cache counts: {counts}")
                self.assertGreater(counts[0], 0)

            # 12 concurrent atomic triage write-backs must produce valid uncorrupted JSON
            def _triage_worker(idx: int) -> bool:
                res = workbench_ops.apply_triage_action(
                    root, action="baseline",
                    findings=[{"file": f"m{idx % 8}.py", "line": 2, "category": "security", "message": f"msg-{idx}"}],
                )
                return bool(res.get("ok"))

            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                oks = list(pool.map(_triage_worker, range(12)))
            self.assertTrue(all(oks))
            parsed = json.loads((root / ".repo-guard-baseline.json").read_text(encoding="utf-8"))
            self.assertEqual(len(parsed["entries"]), 12)

    def test_every_mutating_post_route_enforces_token_and_csrf(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp)
            proj = ws / "demo"
            proj.mkdir()
            (proj / "app.py").write_text("x = 1\n", encoding="utf-8")

            server, state = dashboard_server.create_workbench_server(
                ws, initial_project=proj, host="127.0.0.1", port=0, include_sca=False, watch_enabled=False,
            )
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                mutating_routes = (
                    "/api/scans",
                    "/api/analyze",
                    "/api/watch",
                    "/api/triage/action",
                    "/api/vex/statement",
                    "/api/autofix/preview",
                    "/api/autofix/apply",
                    "/api/autofix/revert",
                    "/api/autofix/verify-tests",
                    "/mcp",
                )
                for route in mutating_routes:
                    for hdrs in (
                        {"Content-Type": "application/json"},
                        {"Content-Type": "application/json", "X-RG-Token": "invalid"},
                        {"Content-Type": "application/json", "X-RG-Token": state.auth_token, "Origin": "https://evil.test"},
                        {"Content-Type": "application/json", "X-RG-Token": state.auth_token, "Sec-Fetch-Site": "cross-site"},
                    ):
                        req = urllib.request.Request(
                            f"{base}{route}",
                            data=b"{}",
                            headers=hdrs,
                            method="POST",
                        )
                        with self.assertRaises(urllib.error.HTTPError, msg=f"Route {route} allowed {hdrs}") as err:
                            opener.open(req, timeout=5)
                        self.assertEqual(err.exception.code, 403, f"{route} returned {err.exception.code}")
            finally:
                server.shutdown()
                server.server_close()
                t.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
