#!/usr/bin/env python3
"""Comprehensive tests for automatic periodic security updates, feeds, hot-reload & launchd."""
from __future__ import annotations

import json
import os
import pathlib
import plistlib
import sys
import tempfile
import time
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
sys.path.insert(0, str(SRC))

import analysis_cache  # noqa: E402
import compliance_v4  # noqa: E402
import query_engine  # noqa: E402
import reachability  # noqa: E402
import sbom_audit  # noqa: E402
import sca_cache  # noqa: E402
import security_bridge  # noqa: E402
import security_feeds  # noqa: E402
import security_rules  # noqa: E402
import security_updater  # noqa: E402
import slop_python  # noqa: E402
import slopsquat_guard  # noqa: E402


class TestSecurityFeedsAndSafety(unittest.TestCase):
    """Verify atomic storage, advisory locking, strict HTTPS, and ReDoS validation."""

    def test_atomic_write_lock_and_osv_cache_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                target = security_feeds.feeds_dir() / "sample.json"
                digest = security_feeds.atomic_write_json(target, {"ok": True, "n": 42})
                self.assertEqual(len(digest), 64)
                self.assertEqual(security_feeds.read_json_file(target), {"ok": True, "n": 42})
                self.assertEqual(sca_cache.osv_cache_dir(), pathlib.Path(tmp).resolve() / "osv")

                with security_feeds.update_lock(timeout_s=0.0) as first:
                    self.assertTrue(first)
                    with security_feeds.update_lock(timeout_s=0.0) as second:
                        self.assertFalse(second, "concurrent non-blocking flock must fail cleanly")
                with security_feeds.update_lock(timeout_s=0.0) as third:
                    self.assertTrue(third, "lock must release after context exit")

    def test_https_only_scheme_redirect_downgrade_and_size_cap(self):
        with mock.patch.object(security_feeds.http.client, "HTTPSConnection") as conn_cls:
            self.assertIsNone(security_feeds.https_get_json("http://example.com/feed.json"))
            self.assertIsNone(security_feeds.https_get_json("file:///etc/passwd"))
            self.assertIsNone(security_feeds.https_get_json("ftp://example.com/feed.json"))
            conn_cls.assert_not_called()

        # Oversized body must be rejected before JSON decoding.
        class _BigResp:
            status = 200

            def getheader(self, name):
                return None

            def read(self, n=-1):
                return b"x" * n

        class _DowngradeResp:
            status = 302

            def getheader(self, name):
                return "http://insecure.example/feed.json" if name == "Location" else None

            def read(self, n=-1):
                return b""

        class _FakeConn:
            def __init__(self, resp):
                self._resp = resp

            def request(self, *a, **k):
                return None

            def getresponse(self):
                return self._resp

            def close(self):
                return None

        with mock.patch.object(security_feeds.http.client, "HTTPSConnection", return_value=_FakeConn(_BigResp())):
            self.assertIsNone(security_feeds.https_get_json("https://example.com/big.json", max_bytes=128))

        with mock.patch.object(security_feeds.http.client, "HTTPSConnection", return_value=_FakeConn(_DowngradeResp())):
            self.assertIsNone(security_feeds.https_get_json("https://example.com/redirect.json"))

    def test_redos_validator_rejects_unsafe_patterns_and_accepts_safe_rules(self):
        for bad in (
            "",
            "a" * 301,
            r"(a+)+$",
            r"(\w*)*$",
            r"(.+)+",
            r"((ab)+)+",
            r"(a|aa)+",
            r"([a-z]+){2,}",
            r"(\w+)\1",
            r"(?<=a+)secret",
            r"[unclosed",
        ):
            self.assertFalse(security_feeds.is_safe_regex(bad), f"expected rejection for {bad!r}")

        self.assertTrue(security_feeds.is_safe_regex(r"\bacme_live_[A-Za-z0-9]{24}\b"))
        pack = security_feeds.validate_rule_pack({
            "provider_secrets": [
                {"name": "Acme Key", "cwe": "CWE-798", "pattern": r"\bacme_live_[A-Za-z0-9]{24}\b"},
                {"name": "Evil ReDoS", "cwe": "CWE-798", "pattern": r"(a+)+$"},
            ],
            "universal_patterns": [
                {"severity": "high", "cwe": "CWE-95", "message": "Bad exec", "pattern": r"\bunsafeEval\s*\("},
                {"severity": "bogus", "cwe": "CWE-95", "message": "Invalid sev", "pattern": r"foo"},
            ],
        })
        self.assertTrue(pack["valid"])
        self.assertEqual(len(pack["provider_secrets"]), 1)
        self.assertEqual(len(pack["universal_patterns"]), 1)
        self.assertEqual(pack["rejected"], ["provider_secrets[1]", "universal_patterns[1]"])
        self.assertFalse(security_feeds.validate_rule_pack(["not-a-dict"])["valid"])


class TestReachabilityAndCatalogHotReload(unittest.TestCase):
    """Verify KEV/EPSS disk fallbacks, dynamic SPDX/typosquat feeds, and zero-restart invalidation."""

    def test_kev_stale_cache_fallback_and_epss_disk_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                kev_file = pathlib.Path(tmp) / "cisa-kev.json"
                kev_file.write_text(json.dumps({"cves": ["CVE-2025-99999", "CVE-2024-88888"]}), encoding="utf-8")
                old = time.time() - (72 * 3600)
                os.utime(kev_file, (old, old))

                # Offline mode MUST fall back to stale disk cache before 9-CVE bundled snapshot.
                offline = reachability.fetch_kev_set(allow_network=False)
                self.assertEqual(offline, {"CVE-2025-99999", "CVE-2024-88888"})

                # Network failure MUST also keep stale disk cache.
                with mock.patch.object(reachability, "_https_get_json", return_value=None):
                    failed_net = reachability.fetch_kev_set(allow_network=True)
                self.assertEqual(failed_net, {"CVE-2025-99999", "CVE-2024-88888"})

                # EPSS populates atomic disk cache on network fetch, hits cache, and survives offline.
                epss_payload = {"data": [{"cve": "CVE-2025-99999", "epss": "0.8421"}]}
                with mock.patch.object(reachability, "_https_get_json", return_value=epss_payload) as net_mock:
                    first = reachability.fetch_epss_scores(["CVE-2025-99999"], allow_network=True)
                    second = reachability.fetch_epss_scores(["CVE-2025-99999"], allow_network=True)
                self.assertEqual(first, {"CVE-2025-99999": 0.8421})
                self.assertEqual(second, {"CVE-2025-99999": 0.8421})
                self.assertEqual(net_mock.call_count, 1, "second call must hit fresh disk cache")

                # Expire EPSS entry -> offline mode still serves stale disk score.
                epss_file = pathlib.Path(tmp) / "epss-cache.json"
                epss_file.write_text(
                    json.dumps({"scores": {"CVE-2025-99999": {"score": 0.8421, "ts": old}}}),
                    encoding="utf-8",
                )
                offline_epss = reachability.fetch_epss_scores(["CVE-2025-99999"], allow_network=False)
                self.assertEqual(offline_epss, {"CVE-2025-99999": 0.8421})

    def test_rule_pack_hot_reload_invalidates_analysis_cache_and_query_engine(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as tmp_cache:
            root = pathlib.Path(tmp_repo)
            app_py = root / "app.py"
            app_py.write_text(
                '"""Demo."""\n\nCFG_VAL = "rgprod_live_9a8b7c6d5e4f3g2h1j0k9m8n"\n',
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp_cache}, clear=False):
                fp_before = analysis_cache.engine_fingerprint()
                det1 = slop_python.PythonSlopDetector(root, {}).analyze_files([app_py])
                self.assertFalse(any("Custom RGProd Token" in f.message for f in det1.findings))

                engine = query_engine.IncrementalEngine()
                q1 = engine.analyze_file_fast(root, "app.py")
                self.assertFalse(any("Custom RGProd Token" in f.get("message", "") for f in q1))
                recomputes_before = engine.stats()["recomputes"]

                # Second call without feed change hits Salsa cache cleanly.
                engine.analyze_file_fast(root, "app.py")
                self.assertEqual(engine.stats()["recomputes"], recomputes_before)

                # Write updated declarative rule-pack.json -> NO restart needed!
                security_feeds.atomic_write_json(
                    security_feeds.feeds_dir() / "rule-pack.json",
                    {
                        "schema_version": 1,
                        "provider_secrets": [
                            {
                                "name": "Custom RGProd Token",
                                "cwe": "CWE-798",
                                "pattern": r"\brgprod_live_[A-Za-z0-9]{24}\b",
                            }
                        ],
                        "universal_patterns": [],
                    },
                )
                fp_after = analysis_cache.engine_fingerprint()
                self.assertNotEqual(fp_before, fp_after)

                det2 = slop_python.PythonSlopDetector(root, {}).analyze_files([app_py])
                self.assertTrue(any("Custom RGProd Token" in f.message for f in det2.findings))

                q2 = engine.analyze_file_fast(root, "app.py")
                self.assertTrue(any("Custom RGProd Token" in f.get("message", "") for f in q2))
                self.assertGreater(engine.stats()["recomputes"], recomputes_before)

    def test_expanded_builtin_provider_secrets_and_dynamic_spdx_and_popular_feeds(self):
        sample = "\n".join([
            'GITLAB = "glpat-AbCdEfGhIjKlMnOpQrStUvWx"',
            'HF = "hf_AbCdEfGhIjKlMnOpQrStUvWxYz98765432"',
            'SUPA = "sbp_9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b"',
            'SENDGRID = "' + 'SG.' + 'AbCdEfGhIjKlMnOpQrStUv.' + 'WxYzAbCdEfGhIjKlMnOpQrStUvWxYz9876543210abc"',
            'DO_TOK = "dop_v1_9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9a8b7c6d5e4f3a2b1c0d9e8f"',
            'LINEAR = "lin_api_AbCdEfGhIjKlMnOpQrStUvWxYz9876543210abcd"',
            'PLACEHOLDER = "glpat-example_placeholder_token_98765"',
        ])
        hits = security_rules.scan_provider_secrets(sample, "cfg.py")
        msgs = " | ".join(h.message for h in hits)
        self.assertIn("GitLab Personal Access Token", msgs)
        self.assertIn("HuggingFace Access Token", msgs)
        self.assertIn("Supabase Personal Access Token", msgs)
        self.assertIn("SendGrid API Key", msgs)
        self.assertIn("DigitalOcean Personal Access Token", msgs)
        self.assertIn("Linear API Key", msgs)
        self.assertEqual(len(hits), 6, "placeholder token must not trigger finding")

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                self.assertFalse(compliance_v4.parse_spdx_expression("RG-Custom-Proprietary-1.0")["valid"])
                security_feeds.atomic_write_json(
                    security_feeds.feeds_dir() / "spdx-licenses.json",
                    {"licenses": ["RG-Custom-Proprietary-1.0"], "exceptions": ["RG-Custom-Exception"]},
                )
                parsed = compliance_v4.parse_spdx_expression("RG-Custom-Proprietary-1.0 WITH RG-Custom-Exception")
                self.assertTrue(parsed["valid"], parsed)

                self.assertIsNone(sbom_audit.find_typosquat_match("PyPI", "polras"))
                security_feeds.atomic_write_json(
                    security_feeds.feeds_dir() / "popular-packages.json",
                    {
                        "pypi": ["attrs", "polars"],
                        "pypi_known": ["attrs", "polars", "cattrs"],
                        "npm": ["drizzle-orm"],
                        "npm_known": ["drizzle-orm"],
                    },
                )
                self.assertEqual(sbom_audit.find_typosquat_match("PyPI", "polras"), "polars")
                self.assertIsNone(sbom_audit.find_typosquat_match("PyPI", "polars"))
                self.assertIsNone(sbom_audit.find_typosquat_match("PyPI", "cattrs"))
                self.assertEqual(sbom_audit.find_typosquat_match("PyPI", "attrsx"), "attrs")
                self.assertEqual(sbom_audit.find_typosquat_match("npm", "drizzl-orm"), "drizzle-orm")


class TestSecurityBridgeAndUpdaterCli(unittest.TestCase):
    """Verify ownership-aware upgrades, cadence throttling, launchd plists, doctor & hook."""

    def test_upgrade_commands_include_upgrade_and_ownership_detection(self):
        with mock.patch.object(security_bridge.shutil, "which", side_effect=lambda n: f"/usr/bin/{n}" if n == "uv" else None):
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("VIRTUAL_ENV", None)
                cmds = security_bridge._upgrade_commands()
        self.assertEqual(cmds[0], ["uv", "tool", "install", "--upgrade", "--quiet", "semgrep"])

        cases = [
            ("/Users/u/.local/bin/semgrep", "/Users/u/.local/share/uv/tools/semgrep/bin/semgrep", "uv", ["uv", "tool", "upgrade", "semgrep"]),
            ("/opt/homebrew/bin/semgrep", "/opt/homebrew/Cellar/semgrep/1.0/bin/semgrep", "homebrew", ["brew", "upgrade", "semgrep"]),
            ("/Users/u/.local/bin/semgrep", "/Users/u/.local/pipx/venvs/semgrep/bin/semgrep", "pipx", ["pipx", "upgrade", "semgrep"]),
            ("/usr/local/bin/semgrep", "/usr/local/bin/semgrep", "unknown", None),
        ]
        for which_path, real_path, exp_mgr, exp_cmd in cases:
            with (
                mock.patch.object(security_bridge.shutil, "which", side_effect=lambda n, wp=which_path: wp if n == "semgrep" else f"/opt/homebrew/bin/{n}"),
                mock.patch.object(security_bridge.os.path, "realpath", return_value=real_path),
            ):
                self.assertEqual(security_bridge.detect_tool_manager("semgrep"), exp_mgr)
                self.assertEqual(security_bridge.ownership_upgrade_command("semgrep"), exp_cmd)

    def test_update_semgrep_uses_global_cache_marker_not_repo(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as tmp_cache:
            repo = pathlib.Path(tmp_repo)
            ok_proc = mock.Mock(returncode=0)
            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp_cache}, clear=False),
                mock.patch.object(security_bridge, "available", return_value=True),
                mock.patch.object(security_bridge.subprocess, "run", return_value=ok_proc),
            ):
                self.assertTrue(security_bridge.update_semgrep(repo, force=True))
                self.assertTrue((pathlib.Path(tmp_cache) / ".semgrep-update").is_file())
                self.assertFalse((repo / ".repo-guard" / ".semgrep-update").exists())
                # Second call without force is throttled by global marker.
                self.assertFalse(security_bridge.update_semgrep(repo, force=False))

    def test_updater_cadence_throttling_check_only_and_error_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                def _fake_kev():
                    security_feeds.atomic_write_json(security_feeds.cache_root() / "cisa-kev.json", {"cves": ["CVE-2024-0001"]})
                    return {"status": "ok", "count": 1, "sha256": "aaa", "updated_at": security_feeds.utc_now_iso()}

                def _fake_spdx():
                    security_feeds.atomic_write_json(security_feeds.feeds_dir() / "spdx-licenses.json", {"licenses": ["MIT"], "exceptions": []})
                    return {"status": "ok", "count": 1, "sha256": "bbb", "updated_at": security_feeds.utc_now_iso()}

                def _fake_pop():
                    security_feeds.atomic_write_json(security_feeds.feeds_dir() / "popular-packages.json", {"pypi": ["requests"], "npm": ["react"]})
                    return {"status": "ok", "pypi": 1, "npm": 1, "sha256": "ccc", "updated_at": security_feeds.utc_now_iso()}

                def _fake_rp(**_k):
                    security_feeds.atomic_write_json(security_feeds.feeds_dir() / "rule-pack.json", {"provider_secrets": [], "universal_patterns": []})
                    return {"status": "ok", "rules": 23, "sha256": "ddd", "updated_at": security_feeds.utc_now_iso()}

                with (
                    mock.patch.object(security_feeds, "refresh_cisa_kev", side_effect=_fake_kev) as m_kev,
                    mock.patch.object(security_feeds, "refresh_spdx_licenses", side_effect=_fake_spdx),
                    mock.patch.object(security_feeds, "refresh_popular_packages", side_effect=_fake_pop),
                    mock.patch.object(security_feeds, "refresh_rule_pack", side_effect=_fake_rp),
                    mock.patch.object(security_updater, "check_self_sca", return_value={"status": "ok", "advisories": 0, "checked_at": security_feeds.utc_now_iso(), "summary": []}),
                    mock.patch.object(security_updater.shutil, "which", return_value=None),
                ):
                    # Check-only does not write update-state.json.
                    chk = security_updater.run_update(feeds=True, tools=True, self_sca=False, check_only=True)
                    self.assertEqual(chk["status"], "check_only")
                    self.assertFalse(security_updater.state_path().exists())

                    # First real update refreshes all feeds and persists state.
                    res1 = security_updater.run_update(feeds=True, tools=True, self_sca=True)
                    self.assertEqual(res1["status"], "ok")
                    self.assertEqual(m_kev.call_count, 1)
                    self.assertTrue(security_updater.state_path().is_file())

                    # Immediate second run without --force skips recent feeds.
                    res2 = security_updater.run_update(feeds=True, tools=True, self_sca=True)
                    self.assertEqual(res2["feeds"]["cisa_kev"]["status"], "skipped_recent")
                    self.assertEqual(m_kev.call_count, 1)

                # Failed refresh on --force must preserve previous good count & updated_at.
                with (
                    mock.patch.object(security_feeds, "refresh_cisa_kev", return_value={"status": "error", "error": "offline"}),
                    mock.patch.object(security_feeds, "refresh_spdx_licenses", side_effect=_fake_spdx),
                    mock.patch.object(security_feeds, "refresh_popular_packages", side_effect=_fake_pop),
                    mock.patch.object(security_feeds, "refresh_rule_pack", side_effect=_fake_rp),
                    mock.patch.object(security_updater.shutil, "which", return_value=None),
                ):
                    res3 = security_updater.run_update(feeds=True, tools=False, self_sca=False, force=True)
                    self.assertEqual(res3["status"], "partial")
                    self.assertEqual(res3["feeds"]["cisa_kev"]["count"], 1)
                    self.assertEqual(res3["feeds"]["cisa_kev"]["last_error"], "offline")

    def test_launchd_plist_generation_install_status_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            plist_dest = pathlib.Path(tmp) / f"{security_updater.LAUNCHD_LABEL}.plist"
            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False),
                mock.patch.object(security_updater, "launchd_plist_path", return_value=plist_dest),
                mock.patch.object(security_updater.sys, "platform", "darwin"),
                mock.patch.object(security_updater.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="", stderr="")) as m_run,
            ):
                with self.assertRaises(ValueError):
                    security_updater.build_launchd_plist(cadence="hourly")
                with self.assertRaises(ValueError):
                    security_updater.build_launchd_plist(cadence="daily", hour=25)

                inst = security_updater.install_launchd_schedule(cadence="weekly", hour=7, repo_guard_bin="/usr/local/bin/repo-guard")
                self.assertTrue(inst["installed"])
                self.assertTrue(inst["loaded"])
                self.assertTrue(plist_dest.is_file())
                parsed = plistlib.loads(plist_dest.read_bytes())
                self.assertEqual(parsed["Label"], security_updater.LAUNCHD_LABEL)
                self.assertEqual(parsed["StartCalendarInterval"], {"Weekday": 1, "Hour": 7, "Minute": 0})
                self.assertEqual(parsed["EnvironmentVariables"]["PYTHONDONTWRITEBYTECODE"], "1")
                self.assertIn("/usr/local/bin/repo-guard", parsed["ProgramArguments"])

                st = security_updater.launchd_schedule_status(check_launchctl=True)
                self.assertTrue(st["installed"])
                self.assertTrue(st["loaded"])
                self.assertEqual(st["cadence"], "weekly")
                self.assertEqual(st["hour"], 7)

                un = security_updater.uninstall_launchd_schedule()
                self.assertTrue(un["removed"])
                self.assertFalse(plist_dest.exists())
                self.assertGreaterEqual(m_run.call_count, 3)

    def test_doctor_freshness_check_and_antigravity_hook_rate_limiting(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as art_dir:
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False):
                # Never-run state -> doctor check warns cleanly (ok=True overall).
                doc_warn = slopsquat_guard.run_doctor(REPO_ROOT)
                self.assertEqual(len(doc_warn["checks"]), 8)
                fresh_chk = doc_warn["checks"][-1]
                self.assertEqual(fresh_chk["name"], "Security Feeds & Scanner Freshness")
                self.assertEqual(fresh_chk["status"], "warn")

                # Fresh state -> doctor check reports ok.
                now_iso = security_feeds.utc_now_iso()
                security_updater.save_update_state({
                    "schema_version": 1,
                    "last_run_at": now_iso,
                    "last_status": "ok",
                    "feeds": {
                        "cisa_kev": {"updated_at": now_iso, "count": 1800, "status": "ok"},
                        "spdx_licenses": {"updated_at": now_iso, "count": 700, "status": "ok"},
                        "popular_packages": {"updated_at": now_iso, "pypi": 500, "status": "ok"},
                        "rule_pack": {"updated_at": now_iso, "rules": 23, "status": "ok"},
                    },
                    "tools": {"semgrep": {"version": "1.190.0", "manager": "uv", "status": "ok"}},
                    "self_sca": {"checked_at": now_iso, "advisories": 0, "summary": []},
                })
                doc_ok = slopsquat_guard.run_doctor(REPO_ROOT)
                self.assertEqual(doc_ok["checks"][-1]["status"], "ok")

                # Antigravity hook stays silent on fresh state, warns once on stale state, then rate-limits 24h.
                from repo_guard_plugin.hooks import antigravity_hook as hook_mod

                payload = {"artifactDirectoryPath": art_dir}
                self.assertEqual(hook_mod.handle_pre_invocation(payload), {})

                security_updater.save_update_state({
                    "schema_version": 1,
                    "last_run_at": "2020-01-01T00:00:00Z",
                    "last_status": "ok",
                    "feeds": {},
                })
                first_notice = hook_mod.handle_pre_invocation(payload)
                self.assertIn("injectSteps", first_notice)
                msg = first_notice["injectSteps"][0]["systemMessage"]["systemMessage"]
                self.assertIn("[repo-guard security freshness]", msg)
                self.assertIn("repo-guard update", msg)
                # Second call within 24h is rate-limited to silent `{}`.
                self.assertEqual(hook_mod.handle_pre_invocation(payload), {})

    def test_cmd_update_cli_flags_and_workbench_health_freshness(self):
        import io
        import workbench_routes

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False),
                mock.patch.object(security_updater.shutil, "which", return_value=None),
            ):
                buf = io.StringIO()
                with mock.patch.object(sys, "stdout", buf):
                    rc = security_updater.cmd_update(["--feeds-only", "--check-only", "--json"])
                self.assertEqual(rc, 0)
                parsed = json.loads(buf.getvalue())
                self.assertEqual(parsed["status"], "check_only")
                self.assertEqual(parsed["feeds"]["cisa_kev"]["status"], "due")

                # Verify workbench GET /api/health embeds security_freshness without network I/O.
                sent: list[tuple[object, dict]] = []
                fake_handler = mock.Mock()
                fake_handler.state.workspace = pathlib.Path(tmp)
                fake_handler.state.has_spa.return_value = True
                fake_handler.state.watch_enabled = False
                fake_handler.send_json.side_effect = lambda code, body: sent.append((code, body))
                workbench_routes.handle_get_health(fake_handler, {})
                self.assertEqual(len(sent), 1)
                self.assertIn("security_freshness", sent[0][1])
                self.assertEqual(sent[0][1]["security_freshness"]["last_status"], "never_run")

    def test_check_self_sca_uses_valid_sca_signature_and_scans_frontend(self):
        import sca

        seen_targets: list[pathlib.Path] = []

        def _fake_scan(root, cfg=None, fetch_details=True):
            self.assertFalse(fetch_details)
            seen_targets.append(pathlib.Path(root))
            if pathlib.Path(root).name == "frontend":
                return {"vulnerable": [{"name": "vite", "version": "5.0.0"}], "error": None}
            return {"vulnerable": [{"name": "mcp", "version": "1.29.0"}], "error": None}

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "pyproject.toml").write_text("[project]\nname='repo-guard'\n", encoding="utf-8")
            (repo / "uv.lock").write_text("", encoding="utf-8")
            (repo / "frontend").mkdir()
            (repo / "frontend" / "package-lock.json").write_text("{}", encoding="utf-8")

            with (
                mock.patch.object(security_updater, "_repo_guard_source_root", return_value=repo),
                mock.patch.object(sca, "scan", side_effect=_fake_scan),
            ):
                offline = security_updater.check_self_sca(allow_network=False)
                self.assertEqual(offline["status"], "offline")
                self.assertEqual(seen_targets, [])

                live = security_updater.check_self_sca(allow_network=True)
                self.assertEqual(live["status"], "ok")
                self.assertEqual(live["advisories"], 2)
                self.assertEqual(live["summary"], ["mcp@1.29.0", "vite@5.0.0"])
                self.assertEqual(len(seen_targets), 2)


if __name__ == "__main__":
    unittest.main()
