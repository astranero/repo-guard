#!/usr/bin/env python3
"""RED-GREEN-REFACTOR tests for Items 6, 10, and 11 (slopsquat, polyglot_taint O(1), SQLite, malware, hygiene)."""
from __future__ import annotations

import ast
import contextlib
import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestItem6SlopsquatHardening(unittest.TestCase):
    """Item 6: Explicit unverified verdict, safe HTTPS redirects (<=3), compact npm/PyPI endpoints."""

    def test_verify_package_returns_unverified_with_warning_on_registry_errors_and_offline(self) -> None:
        import slopsquat_guard as sg

        for status in (0, 413, 429, 500, 503):
            with self.subTest(status=status):
                with mock.patch.object(sg, "_http_get_json", return_value=(status, None)), \
                     mock.patch.object(sg, "_load_cache", return_value={}), \
                     mock.patch.object(sg, "_save_cache"):
                    res = sg.verify_package("PyPI", "totally-real-pkg-xyz", allow_network=True)
                self.assertEqual(res["verdict"], "unverified", res)
                self.assertFalse(res["safe"])
                self.assertFalse(res["registry_checked"])
                self.assertTrue(res["warnings"], res)

        # Offline mode also surfaces explicit unverified verdict (not silent allow)
        off = sg.verify_package("PyPI", "totally-real-pkg-xyz", allow_network=False)
        self.assertEqual(off["verdict"], "unverified", off)
        self.assertFalse(off["safe"])
        self.assertTrue(off["warnings"], off)

    def test_http_get_json_follows_up_to_3_https_redirects_and_blocks_http_downgrade(self) -> None:
        import slopsquat_guard as sg

        responses = [
            (302, {"Location": "https://cdn.example.org/step2"}, b""),
            (301, {"Location": "/step3"}, b""),
            (200, {}, b'{"ok": true}'),
        ]
        seen_urls: list[tuple[str, str, str]] = []

        class _FakeResp:
            def __init__(self, status: int, headers: dict[str, str], body: bytes) -> None:
                self.status = status
                self._headers = {k.lower(): v for k, v in headers.items()}
                self._body = body

            def getheader(self, name: str, default: str | None = None) -> str | None:
                return self._headers.get(name.lower(), default)

            def read(self, _n: int = -1) -> bytes:
                return self._body

        class _FakeConn:
            def __init__(self, host: str, port: int, **_kw) -> None:
                self._host = host

            def request(self, _m: str, target: str, headers: dict[str, str]) -> None:
                seen_urls.append((self._host, target, headers.get("Accept", "")))

            def getresponse(self) -> _FakeResp:
                st, hdrs, body = responses.pop(0)
                return _FakeResp(st, hdrs, body)

            def close(self) -> None:
                pass

        with mock.patch("http.client.HTTPSConnection", side_effect=_FakeConn):
            st, data = sg._http_get_json("https://registry.npmjs.org/typescript", accept="application/vnd.npm.install-v1+json")
        self.assertEqual(st, 200)
        self.assertEqual(data, {"ok": True})
        self.assertEqual(len(seen_urls), 3)
        self.assertEqual(seen_urls[0][2], "application/vnd.npm.install-v1+json")

        # HTTP downgrade redirect must be blocked
        responses[:] = [(302, {"Location": "http://insecure.example.org/pkg"}, b"")]
        with mock.patch("http.client.HTTPSConnection", side_effect=_FakeConn):
            st_bad, data_bad = sg._http_get_json("https://registry.npmjs.org/pkg")
        self.assertEqual((st_bad, data_bad), (0, None))

    def test_npm_queries_full_first_then_413_compact_fallback_and_pypi_413_simple_json(self) -> None:
        import slopsquat_guard as sg

        seen_calls: list[tuple[str, str]] = []

        def _fake_get(url: str, timeout: float = 4.0, **kw):
            accept = kw.get("accept", "application/json")
            seen_calls.append((url, accept))
            if url.endswith("/established-npm"):
                return 200, {
                    "name": "established-npm",
                    "time": {"created": "2020-01-01T00:00:00Z"},
                    "repository": {"url": "https://github.com/org/established-npm"},
                    "versions": {"1.0.0": {}, "2.0.0": {}},
                }
            if url.endswith("/typescript"):
                if "install-v1" not in accept:
                    return 413, None
                return 200, {"name": "typescript", "versions": {f"{i}.0.0": {} for i in range(12)}, "modified": "2026-01-01T00:00:00Z"}
            if "/pypi/" in url:
                return 413, None
            return 200, {"files": [{"upload-time": "2020-01-01T00:00:00Z"}]}

        with mock.patch.object(sg, "_http_get_json", side_effect=_fake_get), \
             mock.patch.object(sg, "_load_cache", return_value={}), \
             mock.patch.object(sg, "_save_cache"):
            full_npm = sg.verify_package("npm", "established-npm", allow_network=True)
            npm_413 = sg.verify_package("npm", "typescript", allow_network=True)
            pypi_res = sg.verify_package("PyPI", "botocore", allow_network=True)

        # Full packument succeeds on first call without compact header
        self.assertTrue(full_npm["registry_checked"], full_npm)
        self.assertEqual(full_npm["verdict"], "allow", full_npm)
        est_calls = [acc for u, acc in seen_calls if u.endswith("/established-npm")]
        self.assertEqual(est_calls, ["application/json"])

        # npm falls back to compact install-v1 ONLY on HTTP 413, and warns (no verified release timestamp)
        ts_calls = [acc for u, acc in seen_calls if u.endswith("/typescript")]
        self.assertEqual(len(ts_calls), 2, ts_calls)
        self.assertEqual(ts_calls[0], "application/json")
        self.assertIn("application/vnd.npm.install-v1+json", ts_calls[1])
        self.assertTrue(npm_413["registry_checked"], npm_413)
        self.assertEqual(npm_413["verdict"], "warn", npm_413)
        self.assertFalse(npm_413["has_repo_url"], npm_413)
        self.assertTrue(any("release timestamp" in w.lower() for w in npm_413["warnings"]), npm_413)

        # PyPI 413 falls back to PEP 691 simple JSON (which includes upload-time)
        self.assertTrue(pypi_res["registry_checked"], pypi_res)
        self.assertEqual(pypi_res["verdict"], "allow", pypi_res)
        self.assertTrue(any("application/vnd.pypi.simple.v1+json" in acc for _, acc in seen_calls), seen_calls)

    def test_npm_zero_day_package_without_repo_never_silently_allowed(self) -> None:
        import datetime
        import slopsquat_guard as sg

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        for ver_count in (1, 5):
            with self.subTest(mode="full", versions=ver_count):
                payload = {
                    "name": f"fresh-slopsquat-{ver_count}",
                    "time": {"created": now_iso},
                    "versions": {f"0.0.{i}": {} for i in range(ver_count)},
                }
                with mock.patch.object(sg, "_http_get_json", return_value=(200, payload)), \
                     mock.patch.object(sg, "_load_cache", return_value={}), \
                     mock.patch.object(sg, "_save_cache"):
                    res = sg.verify_package("npm", f"fresh-slopsquat-{ver_count}", allow_network=True)
                self.assertEqual(res["verdict"], "block", res)
                self.assertFalse(res["safe"], res)
                self.assertFalse(res["has_repo_url"], res)

        # Abbreviated 413 fallback with 5 versions & no repo MUST warn (NEVER silently allow)
        for ver_count in (1, 5):
            with self.subTest(mode="compact_413", versions=ver_count):
                def _fake_413(url: str, timeout: float = 4.0, **kw):
                    if "install-v1" not in kw.get("accept", "application/json"):
                        return 413, None
                    return 200, {"name": f"huge-fresh-{ver_count}", "versions": {f"0.0.{i}": {} for i in range(ver_count)}}

                with mock.patch.object(sg, "_http_get_json", side_effect=_fake_413), \
                     mock.patch.object(sg, "_load_cache", return_value={}), \
                     mock.patch.object(sg, "_save_cache"):
                    res = sg.verify_package("npm", f"huge-fresh-{ver_count}", allow_network=True)
                self.assertEqual(res["verdict"], "warn", res)
                self.assertFalse(res["safe"], res)
                self.assertFalse(res["has_repo_url"], res)
                self.assertTrue(any("release timestamp" in w.lower() for w in res["warnings"]), res)


class TestItem10PolyglotTaintPreindex(unittest.TestCase):
    """Item 10: Pre-index bases and methods once per analysis context in polyglot_taint."""

    def test_polyglot_taint_preindexes_bases_and_meths_and_resolves_inherited_methods(self) -> None:
        import polyglot_taint as pt

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "base.py").write_text(
                "import sqlite3\n"
                "class BaseRepo:\n"
                "    def run(self, q):\n"
                "        sqlite3.connect(':memory:').execute(q)\n",
                encoding="utf-8",
            )
            (root / "child.py").write_text(
                "from base import BaseRepo\n"
                "class ChildRepo(BaseRepo):\n"
                "    pass\n",
                encoding="utf-8",
            )
            (root / "api.py").write_text(
                "from child import ChildRepo\n"
                "def handler(request):\n"
                "    repo = ChildRepo()\n"
                "    uid = request.args.get('id')\n"
                "    repo.run(f'SELECT * FROM t WHERE id={uid}')\n",
                encoding="utf-8",
            )
            rep = pt.analyze_polyglot_taint(root)
            self.assertTrue(any("sql" in f["rule_id"] for f in rep["findings"]), rep)

        # Inspect _find_meth source to verify it uses pre-indexed ctx['bases'] / ctx['meths'] instead of rebuilding
        src = (SRC_DIR / "polyglot_taint.py").read_text(encoding="utf-8")
        self.assertIn('"bases":', src)
        self.assertIn('"meths":', src)


class TestItem11StorageSqliteMalwareHygiene(unittest.TestCase):
    """Item 11: Fleet DB outside repo, SQLite busy_timeout-before-WAL, per-UID IFC DB, EOF spin, malware & misc."""

    def test_default_fleet_db_outside_repo_and_default_ifc_db_per_uid(self) -> None:
        import fleet_bench
        import mcp_proxy_cli

        self.assertNotEqual(fleet_bench.DEFAULT_FLEET_DB, Path(".repo-guard") / "fleet.sqlite")
        self.assertIn(".cache", fleet_bench.DEFAULT_FLEET_DB.parts)
        self.assertNotIn("agent-os-airlock/ifc-state.sqlite", mcp_proxy_cli.DEFAULT_IFC_DB.as_posix())
        if hasattr(os, "getuid"):
            self.assertIn(str(os.getuid()), mcp_proxy_cli.DEFAULT_IFC_DB.as_posix())

    def test_sqlite_pragmas_set_busy_timeout_before_wal_and_close_on_error(self) -> None:
        import fleet_bench
        import jit_context
        import mcp_proxy_cli
        import query_engine

        def _record_pragmas(open_fn, db_path: Path) -> list[str]:
            seen: list[str] = []
            real_connect = sqlite3.connect

            class _Wrap:
                def __init__(self, inner) -> None:
                    self._inner = inner

                def execute(self, sql: str, *a, **kw):
                    if sql.strip().upper().startswith("PRAGMA "):
                        seen.append(sql.strip().upper())
                    return self._inner.execute(sql, *a, **kw)

                def __getattr__(self, name: str):
                    return getattr(self._inner, name)

            with mock.patch("sqlite3.connect", side_effect=lambda *a, **kw: _Wrap(real_connect(*a, **kw))):
                res = open_fn(db_path)
                if hasattr(res, "close"):
                    res.close()
            return seen

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp).resolve()
            for label, fn, dbp in (
                ("query_engine", query_engine._open_sqlite, t / "qe.sqlite"),
                ("fleet_bench", fleet_bench.FleetStore, t / "fl.sqlite"),
                ("mcp_proxy_cli", mcp_proxy_cli._open_ifc_db, t / "ifc_dir" / "ifc.sqlite"),
                ("jit_context", lambda p: jit_context._open_repomem_sqlite(p), t / "rm.sqlite"),
            ):
                with self.subTest(module=label):
                    pragmas = _record_pragmas(fn, dbp)
                    bt_idx = next((i for i, s in enumerate(pragmas) if "BUSY_TIMEOUT" in s), -1)
                    wal_idx = next((i for i, s in enumerate(pragmas) if "JOURNAL_MODE=WAL" in s), -1)
                    self.assertGreaterEqual(bt_idx, 0, f"{label} missing busy_timeout: {pragmas}")
                    self.assertGreaterEqual(wal_idx, 0, f"{label} missing WAL: {pragmas}")
                    self.assertLess(bt_idx, wal_idx, f"{label} must set busy_timeout BEFORE WAL: {pragmas}")
            if os.name == "posix":
                mode = stat.S_IMODE((t / "ifc_dir").stat().st_mode)
                self.assertEqual(mode, 0o700)

    def test_analysis_cache_and_contract_cache_have_auto_vacuum_indexes_and_lru_touch(self) -> None:
        import analysis_cache
        import contract_cache

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                with analysis_cache.AnalysisCache(enabled=True) as cache:
                    cache.put("k1", [])
                db = Path(tmp) / "ast-cache-v1.sqlite"
                with contextlib.closing(sqlite3.connect(str(db))) as conn:
                    av = conn.execute("PRAGMA auto_vacuum").fetchone()[0]
                    idxs = [str(r[1]) for r in conn.execute("PRAGMA index_list(file_findings)").fetchall()]
                    conn.execute("UPDATE file_findings SET last_used = 100 WHERE cache_key = 'k1'")
                    conn.commit()
                self.assertEqual(av, 2, "auto_vacuum must be INCREMENTAL (2)")
                self.assertTrue(any("last_used" in name for name in idxs), idxs)

                # Reading k1 via get() + closing/flushing must refresh last_used > 100
                with analysis_cache.AnalysisCache(enabled=True) as cache2:
                    self.assertEqual(cache2.get("k1"), [])
                with contextlib.closing(sqlite3.connect(str(db))) as conn:
                    ts = conn.execute("SELECT last_used FROM file_findings WHERE cache_key = 'k1'").fetchone()[0]
                self.assertGreater(ts, 100)

                # contract_cache also sets auto_vacuum=INCREMENTAL and ts index
                with contract_cache.ToolDiffCache() as tc:
                    tc.put("ck1", {"ok": True})
                cdb = Path(tmp) / "contract-tools-v2.sqlite"
                with contextlib.closing(sqlite3.connect(str(cdb))) as conn:
                    cav = conn.execute("PRAGMA auto_vacuum").fetchone()[0]
                    cidxs = [str(r[1]) for r in conn.execute("PRAGMA index_list(kv)").fetchall()]
                self.assertEqual(cav, 2)
                self.assertTrue(any("ts" in name for name in cidxs), cidxs)

                # Pruning excess entries in AnalysisCache.flush() executes PRAGMA incremental_vacuum(200)
                seen_sql: list[str] = []
                real_connect = sqlite3.connect

                class _SpyConn:
                    def __init__(self, inner) -> None:
                        self._inner = inner

                    def execute(self, sql: str, *a, **kw):
                        seen_sql.append(sql.strip())
                        return self._inner.execute(sql, *a, **kw)

                    def __enter__(self):
                        self._inner.__enter__()
                        return self

                    def __exit__(self, *a):
                        return self._inner.__exit__(*a)

                    def __getattr__(self, name: str):
                        return getattr(self._inner, name)

                with mock.patch.object(analysis_cache, "_MAX_ENTRIES", 2), \
                     mock.patch("sqlite3.connect", side_effect=lambda *a, **kw: _SpyConn(real_connect(*a, **kw))):
                    with analysis_cache.AnalysisCache(enabled=True) as cache3:
                        for i in range(4):
                            cache3.put(f"prune-{i}", [])
                self.assertTrue(
                    any("PRAGMA incremental_vacuum(200)" in s for s in seen_sql),
                    f"Expected PRAGMA incremental_vacuum(200) after prune, saw: {seen_sql}",
                )

    def test_package_malware_sibling_dist_info_truncated_and_guarddog_bridge(self) -> None:
        import package_malware as pm

        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "site-packages"
            (sp / "evilpkg").mkdir(parents=True)
            (sp / "evilpkg-1.0.0.dist-info").mkdir(parents=True)
            (sp / "evilpkg" / "__init__.py").write_text("X = 1\n", encoding="utf-8")
            (sp / "evilpkg" / "backdoor.py").write_text("Y = 2\n", encoding="utf-8")
            (sp / "evilpkg-1.0.0.dist-info" / "RECORD").write_text(
                "evilpkg/__init__.py,,\nevilpkg-1.0.0.dist-info/RECORD,,\n", encoding="utf-8",
            )
            rep = pm.scan_installed_packages(sp)
            rules = {f["rule_id"] for f in rep["findings"]}
            self.assertIn("repo-guard/malware/dist-info-record-divergence", rules, rep["findings"])

            # Truncated flag when max_packages cap reached
            repo = Path(tmp) / "repo"
            nm = repo / "node_modules"
            for i in range(4):
                (nm / f"pkg{i}").mkdir(parents=True)
                (nm / f"pkg{i}" / "index.js").write_text("module.exports = 1;\n", encoding="utf-8")
            dep_rep = pm.scan_repo_dependencies(repo, max_packages=2)
            self.assertTrue(dep_rep.get("truncated"), dep_rep)
            self.assertEqual(dep_rep["packages_scanned"], 2)

            # v4_pipeline._run_supply_chain_v4_stage forwards `truncated` into malware_meta
            import sbom
            import v4_pipeline
            inv = sbom.collect_inventory(repo)
            with mock.patch.object(pm, "scan_repo_dependencies", return_value={
                "packages_scanned": 60, "scanned_roots": ["node_modules"],
                "findings": [], "max_score": 0.0, "truncated": True,
            }):
                sc_res = v4_pipeline._run_supply_chain_v4_stage(repo, inv, [], include_sca=False)
            self.assertIn("truncated", sc_res["malware_meta"])
            self.assertTrue(sc_res["malware_meta"]["truncated"])

            # guarddog bridge passes `--` separator and surfaces explicit error key on failure
            with mock.patch("shutil.which", return_value="/usr/bin/guarddog"), \
                 mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("guarddog", 30)) as run_m:
                gd_err = pm.run_guarddog_bridge("-evil", "pypi")
            self.assertTrue(gd_err["available"])
            self.assertTrue(gd_err.get("error"), gd_err)
            argv = run_m.call_args.args[0]
            self.assertIn("--", argv)
            self.assertEqual(argv[argv.index("--") + 1], "-evil")

    def test_mcp_proxy_no_eof_busy_spin_cli_timeouts_hook_mkstemp_and_docstring(self) -> None:
        import agent_mcp_tools
        import cli_scaffolding
        import mcp_proxy_cli

        # 1. agent_mcp_tools docstring updated to "16 structured"
        self.assertIn("16 structured", agent_mcp_tools.__doc__ or "")

        # 2. cli_scaffolding subprocess.run calls all pass timeout=60
        tree = ast.parse((SRC_DIR / "cli_scaffolding.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "run":
                kws = {kw.arg for kw in node.keywords}
                self.assertIn("timeout", kws, f"cli_scaffolding subprocess.run at line {node.lineno} missing timeout")

        # 3. hook_utils.save_state uses mkstemp (not fixed .tmp suffix)
        hook_src = (SRC_DIR / "repo_guard_plugin" / "hooks" / "hook_utils.py").read_text(encoding="utf-8")
        self.assertIn("mkstemp", hook_src)
        self.assertNotIn('.with_suffix(".tmp")', hook_src)

        # 4. mcp_proxy_cli does not busy-spin when upstream exits/closes stdout immediately
        if os.name == "posix":
            import threading

            r_in, w_in = os.pipe()
            in_fh = os.fdopen(r_in, "r", encoding="utf-8")
            proc = subprocess.Popen(
                [sys.executable, "-c", "import sys; sys.exit(0)"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
            )
            try:
                reader = mcp_proxy_cli._ByteLineReader(proc.stdout)
                with tempfile.TemporaryDirectory() as tmp:
                    cfg = mcp_proxy_cli.ProxyConfig(root=Path(tmp), server_id="s", strict_pinning=False)
                    import mcp_trust
                    proxy = mcp_trust.McpProvenanceProxy(Path(tmp), "s", strict_pinning=False)
                    err_box: list[BaseException] = []

                    def _run_pump() -> None:
                        try:
                            with mock.patch("sys.stdin", in_fh):
                                mcp_proxy_cli._pump_bidirectional(proc, reader, proxy, cfg)
                        except BaseException as exc:  # pragma: no cover
                            err_box.append(exc)

                    th = threading.Thread(target=_run_pump, daemon=True)
                    th.start()
                    th.join(timeout=2.0)
                    exited_cleanly = not th.is_alive()
                self.assertTrue(exited_cleanly, "_pump_bidirectional busy-spun on upstream EOF")
                self.assertEqual(err_box, [])
            finally:
                with contextlib.suppress(OSError):
                    os.close(w_in)
                with contextlib.suppress(OSError):
                    in_fh.close()
                with contextlib.suppress(OSError):
                    if proc.stdin:
                        proc.stdin.close()
                    if proc.stdout:
                        proc.stdout.close()
                proc.wait(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
