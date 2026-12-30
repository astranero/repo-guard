#!/usr/bin/env python3
"""Production-hardening regression tests (CI matrix, Windows cp1252, SQLite handles, security)."""
from __future__ import annotations

import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestWindowsEncodingAndHandles(unittest.TestCase):
    """C4, C6, C7, H4, H5: cp1252 stdout/file IO, non-destructive quality_check, SQLite closing."""

    def test_cli_commands_succeed_under_cp1252_io_encoding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "app.py").write_text(
                '"""Module with unicode — café — arrow →."""\n\n'
                "def bad(raw: str) -> str:\n"
                "    return str(eval(raw))\n",
                encoding="utf-8",
            )
            env = {
                **os.environ,
                "PYTHONIOENCODING": "cp1252",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(SRC_DIR),
            }
            for args in (
                ["quality", str(proj), "--threshold", "0", "--no-security"],
                ["drift", str(proj), "--threshold", "0"],
                ["reflect", str(proj)],
                ["taste", str(proj), "--format", "json"],
            ):
                with self.subTest(args=args):
                    proc = subprocess.run(
                        [sys.executable, str(SRC_DIR / "ai_repo_cli.py"), *args],
                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env=env, timeout=60, check=False,
                    )
                    self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}\nstdout={proc.stdout!r}")
                    self.assertNotIn("UnicodeEncodeError", proc.stderr)
                    self.assertNotIn("UnicodeDecodeError", proc.stderr)

    def test_slop_models_get_changed_files_rejects_option_injection(self) -> None:
        import slop_models

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch.object(slop_models.subprocess, "run") as m_run:
                self.assertEqual(slop_models.get_changed_files(root, "--output=/tmp/pwn"), [])
                self.assertEqual(slop_models.get_changed_files(root, "-p"), [])
                self.assertEqual(slop_models.get_changed_files(root, "HEAD --evil"), [])
                self.assertEqual(slop_models.get_changed_files(root, ""), [])
                m_run.assert_not_called()

            fake_res = subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
            with mock.patch.object(slop_models.subprocess, "run", return_value=fake_res) as m_run:
                slop_models.get_changed_files(root, "main...HEAD")
                cmd = m_run.call_args.args[0]
                self.assertEqual(cmd[-1], "--")
                self.assertEqual(m_run.call_args.kwargs.get("encoding"), "utf-8")

    def test_doctor_sqlite_cache_closes_connection_cleanly(self) -> None:
        import analysis_cache
        import slopsquat_guard

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "ast-cache-v1.sqlite"
            conn = sqlite3.connect(str(db))
            try:
                conn.execute("CREATE TABLE file_findings (k TEXT PRIMARY KEY, v TEXT)")
                conn.execute("INSERT INTO file_findings VALUES ('a', '[]')")
                conn.commit()
            finally:
                conn.close()

            closed_flag = {"closed": False}
            real_connect = sqlite3.connect

            class _TrackingConn:
                def __init__(self, inner: sqlite3.Connection) -> None:
                    self._inner = inner

                def execute(self, *args, **kwargs):
                    return self._inner.execute(*args, **kwargs)

                def close(self) -> None:
                    closed_flag["closed"] = True
                    self._inner.close()

            with (
                mock.patch.object(analysis_cache, "_cache_db_path", return_value=db),
                mock.patch.object(slopsquat_guard.sqlite3, "connect", side_effect=lambda *a, **kw: _TrackingConn(real_connect(*a, **kw))),
            ):
                res = slopsquat_guard._doctor_check_sqlite_cache()
            self.assertTrue(closed_flag["closed"], "SQLite connection must be explicitly closed")
            self.assertIn("1 cached file entries", res["detail"])

    def test_quality_check_feedback_and_formats_do_not_dirty_repo(self) -> None:
        import importlib.util

        agents = ROOT / "AGENTS.md"
        cursorrules = ROOT / ".cursorrules"
        feedback_log = ROOT / ".repo-guard" / "feedback-log.json"
        agents_before = agents.read_bytes() if agents.exists() else None
        cursor_before = cursorrules.exists()
        fb_before = feedback_log.read_bytes() if feedback_log.exists() else None

        spec = importlib.util.spec_from_file_location("quality_check_mod", str(ROOT / "quality_check.py"))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.test_feedback()
        mod.test_formats()

        self.assertEqual(agents.read_bytes() if agents.exists() else None, agents_before)
        self.assertEqual(cursorrules.exists(), cursor_before)
        self.assertEqual(feedback_log.read_bytes() if feedback_log.exists() else None, fb_before)

    def test_core_cli_emits_zero_encoding_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "app.py").write_text('"""Café — →."""\ndef add(a: int, b: int) -> int:\n    return a + b\n', encoding="utf-8")
            env = {
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(SRC_DIR),
                "PYTHONWARNDEFAULTENCODING": "1",
            }
            for args in (
                ["quality", str(proj), "--threshold", "0", "--no-security"],
                ["drift", str(proj), "--threshold", "0"],
                ["reflect", str(proj)],
                ["taste", str(proj), "--format", "json"],
            ):
                with self.subTest(cmd=args[0]):
                    proc = subprocess.run(
                        [sys.executable, "-X", "warn_default_encoding", str(SRC_DIR / "ai_repo_cli.py"), *args],
                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env=env, timeout=60, check=False,
                    )
                    self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}")
                    ew = [ln for ln in proc.stderr.splitlines() if "EncodingWarning" in ln]
                    self.assertEqual(ew, [], f"Unexpected EncodingWarnings: {ew}")

    def test_ai_repo_sh_resolves_python_fallback_when_python3_fails(self) -> None:
        if os.name == "nt":
            return
        bash_exe = shutil.which("bash")
        if not bash_exe:
            return
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp)
            # Broken python3 stub (simulates Windows Store alias exiting 9009)
            bad_py3 = fake_bin / "python3"
            bad_py3.write_text("#!/bin/sh\nexit 127\n", encoding="utf-8")
            bad_py3.chmod(bad_py3.stat().st_mode | stat.S_IXUSR)
            # Working python fallback pointing to real sys.executable
            good_py = fake_bin / "python"
            good_py.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
            good_py.chmod(good_py.stat().st_mode | stat.S_IXUSR)

            env = {**os.environ, "PATH": f"{fake_bin}:/usr/bin:/bin"}
            proc = subprocess.run(
                [bash_exe, str(ROOT / "ai-repo.sh"), "--help"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=env, timeout=30, check=False,
            )
            self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}")
            self.assertIn("repo-guard", proc.stdout)

            # A Python 2 stub that accepts `-c ""` but fails a Python 3 version check must be rejected.
            # Shadow `/bin/python3` (Ubuntu symlinks /bin -> /usr/bin) with a failing python3 stub too.
            py2_dir = Path(tmp) / "py2only"
            py2_dir.mkdir()
            bad_py3_2 = py2_dir / "python3"
            bad_py3_2.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            bad_py3_2.chmod(bad_py3_2.stat().st_mode | stat.S_IXUSR)
            fake_py2 = py2_dir / "python"
            fake_py2.write_text('#!/bin/sh\n[ "$2" = "" ] && exit 0 || exit 1\n', encoding="utf-8")
            fake_py2.chmod(fake_py2.stat().st_mode | stat.S_IXUSR)
            proc2 = subprocess.run(
                [bash_exe, str(ROOT / "ai-repo.sh"), "--help"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PATH": f"{py2_dir}:/usr/bin:/bin"}, timeout=30, check=False,
            )
            self.assertEqual(proc2.returncode, 127, f"Expected exit 127 for Python 2 stub, got {proc2.returncode}")


class TestPathSafetyReDoSSymlinkAndGitHardening(unittest.TestCase):
    """H1, H2, H3, H6, M5, L5: Windows/UNC path-safety, ReDoS + multi-field destructuring, symlinks, git guards."""

    _UNSAFE_REFS = (
        "/etc/*",
        r"\etc\*",
        "C:foo/*",
        "C:/evil",
        r"\\attacker.com\share\x",
        "//attacker.com/share/x",
        r"/\attacker.com/share/x",
        r"\/attacker.com\share\x",
        r"\\?\C:\evil",
        r"\\.\pipe\foo",
        "file:///etc/passwd",
    )

    def test_h1_h2_unsafe_relative_refs_blocked_before_resolve_or_glob(self) -> None:
        import asyncapi_guard as ag
        import contract_catalog as cc
        import contract_catalog_diff as ccd
        import contract_guard as cg
        import contract_perf as cp
        import service_boundaries as sb

        for bad in self._UNSAFE_REFS:
            with self.subTest(ref=bad):
                self.assertTrue(cp.is_unsafe_relative_ref(bad, allow_parent=False))
                self.assertTrue(cp.is_unsafe_relative_ref(bad, allow_parent=True))
                self.assertEqual(ccd._glob_tracked("services/a", bad, "", {"etc/passwd", "C:/evil"}), [])
                self.assertIsNone(ccd._norm_repo_rel("services/a", bad))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "services" / "a" / "contracts").mkdir(parents=True)
            base_dir = root / "services" / "a" / "contracts"

            # Catalog Location glob, non-glob Location, and API $text must reject BEFORE glob/resolve
            for bad in self._UNSAFE_REFS:
                with self.subTest(catalog_ref=bad):
                    cat_ctx = cc._ScanCtx(root=root)
                    cat_file = root / "catalog-info.yaml"
                    cc._resolve_one_location(cat_ctx, root, "catalog-info.yaml", "loc", bad)
                    self.assertTrue(
                        any(f["rule_id"].endswith("location-target-outside-root") for f in cat_ctx.findings),
                        f"Expected location-target-outside-root for {bad!r}, got {cat_ctx.findings}",
                    )
                    cat_ctx2 = cc._ScanCtx(root=root)
                    cc._resolve_api_definition(cat_ctx2, cat_file, "catalog-info.yaml", "api", {"definition": {"$text": bad}})
                    self.assertTrue(
                        any(f["rule_id"].endswith("api-definition-outside-root") for f in cat_ctx2.findings),
                        f"Expected api-definition-outside-root for {bad!r}, got {cat_ctx2.findings}",
                    )

            # External $ref loaders & proto import resolver & LINT.IfChange must block before resolve
            for bad in self._UNSAFE_REFS:
                with self.subTest(loader_ref=bad):
                    with mock.patch.object(Path, "resolve", side_effect=AssertionError(f"resolve called for {bad!r}")):
                        self.assertEqual(cg._load_external_ref(bad, "", base_dir), ({}, {}, base_dir))
                        self.assertEqual(ag._resolve_external_ref(bad, "", base_dir, frozenset()), ({}, ({}, base_dir)))
                        self.assertEqual(sb._load_external_openapi(bad, "", base_dir, frozenset()), ({}, {}, base_dir))
                        self.assertEqual(cp._resolve_proto_import_disk(base_dir / "a.proto", bad, root), (None, []))

            # check_if_this_then_that must not resolve unsafe relative paths
            res_ittt = cg.check_if_this_then_that(root, list(self._UNSAFE_REFS))
            self.assertTrue(res_ittt["passed"])

            # extract_tar_safely must reject Windows drive, backslash traversal, and UNC member names
            import io
            import tarfile

            for bad_member in (
                "/etc/passwd", "C:/evil.txt", "C:rel.txt", r"\\attacker.com\share\x",
                r"a\..\..\escape.txt", ".", "./", "file:///etc/passwd",
            ):
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w") as tf:
                    info = tarfile.TarInfo(name=bad_member)
                    info.size = 1
                    tf.addfile(info, io.BytesIO(b"x"))
                with self.assertRaises(ValueError, msg=f"tar member {bad_member!r} must raise ValueError"):
                    ccd.extract_tar_safely(buf.getvalue(), root / "out")

    def test_h2_mcp_blocks_unc_and_drive_relative_before_resolve(self) -> None:
        import contract_perf as cp
        import mcp_ext_tools

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            bad_paths = (
                r"\\attacker.com\share\x",
                "//attacker.com/share/x",
                r"/\attacker.com",
                r"\/attacker.com",
                r"\Windows\System32",
                r"\\?\C:\evil",
                r"\\.\pipe\foo",
                "C:foo/bar",
            )
            for bad in bad_paths:
                with self.subTest(mcp_bad=bad):
                    with self.assertRaises(PermissionError):
                        mcp_ext_tools.resolve_safe_workspace_path(bad, root)
                    with self.assertRaises(PermissionError):
                        mcp_ext_tools.resolve_safe_output_path(bad, root, root)
                    with self.assertRaises(PermissionError):
                        mcp_ext_tools._safe_contract_file(root, bad)
            # On Windows (os.name == "nt"), root-relative "/etc/passwd" has no drive letter and must be rejected.
            with mock.patch.object(cp.os, "name", "nt"):
                self.assertTrue(cp.is_unc_or_drive_relative("/etc/passwd"))
                self.assertFalse(cp.is_unc_or_drive_relative(r"C:\Users\dev\repo"))

    def test_h3_service_boundaries_redos_linear_and_multi_field_destructuring(self) -> None:
        import time

        import service_boundaries as sb

        t0 = time.perf_counter()
        self.assertIsNone(sb._JS_IMPORT_PATS[0].search("export * " + " " * 30_000 + "x"))
        self.assertEqual(sb._JS_IMPORT_PATS[0].findall("import {" * 3_000), [])
        self.assertEqual(sb._JS_ENV_DESTRUCT_RE.findall("{" * 15_000), [])
        self.assertEqual(sb._find_field_accesses("a.ts", "const {" + "nick," * 4_000 + "x", {"nick"}), [])
        self.assertEqual(sb._find_field_accesses("a.ts", "(" + "{}" * 4_000 + "x", {"nick"}), [])
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.35, f"Potential ReDoS regression: took {elapsed:.3f}s")

        js_src = (
            "const { nick, bio, keep } = resp;\n"
            "const render = ({ nick, bio }: User) => nick + bio;\n"
            "const { user: { nick }, bio } = nested;\n"
            "function show({ nick, bio }: { nick: string; bio: string }) { return 1; }\n"
        )
        hits = sb._find_field_accesses("consumer.ts", js_src, {"nick", "bio"})
        self.assertEqual(
            hits,
            [(1, "bio"), (1, "nick"), (2, "bio"), (2, "nick"), (3, "bio"), (3, "nick"), (4, "bio"), (4, "nick")],
        )
        # Local alias and TS parameter type annotation must NOT trigger false positives for removed field `bio`.
        non_hit_src = (
            "const { ok: bio } = resp;\n"
            "const f = ({ ok }: { bio: string }) => ok;\n"
        )
        self.assertEqual(sb._find_field_accesses("alias.ts", non_hit_src, {"bio"}), [])

    def test_h6_service_boundaries_skips_escaping_symlink(self) -> None:
        import service_boundaries as sb

        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp).resolve()
            outside_file = outer / "secret.py"
            outside_file.write_text("import os\n", encoding="utf-8")
            repo = outer / "repo"
            (repo / "services" / "svc" / "src").mkdir(parents=True)
            (repo / "catalog-info.yaml").write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Location\nmetadata:\n  name: root\n"
                "spec:\n  targets:\n    - ./services/svc/catalog-info.yaml\n",
                encoding="utf-8",
            )
            (repo / "services" / "svc" / "catalog-info.yaml").write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: svc\n"
                "spec:\n  type: service\n  owner: team\n",
                encoding="utf-8",
            )
            (repo / "services" / "svc" / "src" / "ok.py").write_text("x = 1\n", encoding="utf-8")
            escape_link = repo / "services" / "svc" / "src" / "escape.py"
            try:
                os.symlink(outside_file, escape_link)
            except OSError:
                return
            rep = sb.analyze_service_boundaries(repo)
            self.assertTrue(rep["passed"])
            self.assertEqual(rep["files_scanned"], 1)

    def test_m5_git_cat_file_rejects_newlines_diff_has_dashdash_and_closure_checks_all_tracked(self) -> None:
        import contract_perf as cp

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.assertRaises(ValueError):
                cp.git_cat_file_batch(root, ["HEAD:a.py\nHEAD:b.py"])
            with self.assertRaises(ValueError):
                cp.git_cat_file_batch(root, ["HEAD:a.py\rHEAD:b.py"])

            # Verify inspect_worktree_api_closure detects untracked transitive $ref file
            (root / "schemas").mkdir()
            (root / "schemas" / "extra.yaml").write_text("Extra:\n  type: object\n", encoding="utf-8")
            spec = root / "openapi.yaml"
            spec.write_text(
                "openapi: 3.1.0\ninfo:\n  title: A\n  version: 1.0.0\npaths:\n  /a:\n    get:\n"
                "      responses:\n        '200':\n          description: ok\n          content:\n"
                "            application/json:\n              schema:\n"
                "                $ref: './schemas/extra.yaml#/Extra'\n",
                encoding="utf-8",
            )
            unchanged, _digest, rels = cp.inspect_worktree_api_closure(
                spec, "openapi", root, set(), base_tracked={"openapi.yaml"},
            )
            self.assertFalse(unchanged, f"Untracked transitive ref in {rels} must mark closure changed")

            # Verify git_preflight_parallel appends "--" to `git diff --name-only -z <base> --`
            seen_cmds: list[list[str]] = []

            def _fake_git_bytes(_git_root: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
                seen_cmds.append(list(args))
                return subprocess.CompletedProcess(["git", *args], 0, stdout=b"", stderr=b"")

            with (
                mock.patch.object(cp, "validate_git_ref"),
                mock.patch.object(cp, "git_ls_tree_names", return_value=set()),
                mock.patch.object(cp, "_run_git_bytes", side_effect=_fake_git_bytes),
            ):
                cp.git_preflight_parallel(root, "main", None)
            diff_cmds = [c for c in seen_cmds if c and c[0] == "diff"]
            self.assertTrue(diff_cmds and diff_cmds[0][-1] == "--", f"Expected '--' in diff cmd: {diff_cmds}")

    def test_l1_l2_m2_shared_anchor_public_sunset_and_grouped_pair_params(self) -> None:
        import inspect

        import asyncapi_guard as ag
        import contract_cache as cc
        import contract_guard as cg
        import contract_perf as cp

        self.assertIs(cg.resolve_ref_anchor, cp.resolve_ref_anchor)
        self.assertTrue(callable(cg.check_sunset_expiry))
        self.assertFalse(hasattr(ag, "_ref_anchor"))
        self.assertFalse(hasattr(cg, "_ref_anchor"))
        sig = inspect.signature(cc.cached_diff_contract_pair)
        self.assertLessEqual(len(sig.parameters), 6, f"Too many params: {sig}")
        self.assertIs(cp.ContractPairRequest, cc.ContractPairRequest)

    def test_windows_safe_resolve_inside_blocks_leading_slash_and_unc(self) -> None:
        import json

        import agent_runtime
        import contract_perf as cp
        import structural_autofix as sa

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "app.py").write_text("x = 1\n", encoding="utf-8")
            with mock.patch.object(cp.os, "name", "nt"):
                for bad in ("/etc/passwd", r"\etc\passwd", r"\\attacker.com\share\x", "C:rel.py"):
                    with self.subTest(bad=bad):
                        with self.assertRaises(PermissionError) as ctx:
                            sa._safe_resolve_inside(root, bad)
                        self.assertIn("traversal", str(ctx.exception).lower())

                resp = agent_runtime.handle_mcp_request({
                    "jsonrpc": "2.0", "id": 7, "method": "tools/call",
                    "params": {
                        "name": "repo_guard_apply_and_verify",
                        "arguments": {"path": "", "file": "/etc/passwd", "new_text": "x = 1\n"},
                    },
                }, root)
                payload = json.loads(resp["result"]["content"][0]["text"])
                self.assertFalse(payload["ok"])
                self.assertIn("traversal", payload.get("error", "").lower())

    def test_windows_update_lock_enforces_mutual_exclusion_via_msvcrt(self) -> None:
        import types

        import security_feeds

        held: set[int] = set()

        class _FakeMsvcrt(types.SimpleNamespace):
            LK_NBLCK = 2
            LK_UNLCK = 0

            @staticmethod
            def locking(fd: int, mode: int, nbytes: int) -> None:
                ino = os.fstat(fd).st_ino
                if mode == _FakeMsvcrt.LK_NBLCK:
                    if ino in held:
                        raise PermissionError(13, "Permission denied")
                    held.add(ino)
                elif mode == _FakeMsvcrt.LK_UNLCK:
                    held.discard(ino)

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False),
                mock.patch.object(security_feeds, "fcntl", None),
                mock.patch.object(security_feeds, "msvcrt", _FakeMsvcrt(), create=True),
            ):
                with security_feeds.update_lock(timeout_s=0.0) as first:
                    self.assertTrue(first)
                    with security_feeds.update_lock(timeout_s=0.0) as second:
                        self.assertFalse(second, "concurrent Windows msvcrt lock must fail cleanly")
                with security_feeds.update_lock(timeout_s=0.0) as third:
                    self.assertTrue(third, "Windows msvcrt lock must release on exit")

    def test_windows_launchd_helpers_do_not_require_os_getuid(self) -> None:
        import security_updater

        class _WinOsProxy:
            def __getattr__(self, name: str):
                if name == "getuid":
                    raise AttributeError("module 'os' has no attribute 'getuid'")
                return getattr(os, name)

        with tempfile.TemporaryDirectory() as tmp:
            plist_dest = Path(tmp) / f"{security_updater.LAUNCHD_LABEL}.plist"
            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": tmp}, clear=False),
                mock.patch.object(security_updater, "launchd_plist_path", return_value=plist_dest),
                mock.patch.object(security_updater.sys, "platform", "darwin"),
                mock.patch.object(security_updater, "os", _WinOsProxy()),
                mock.patch.object(
                    security_updater.subprocess, "run",
                    return_value=mock.Mock(returncode=0, stdout="", stderr=""),
                ),
            ):
                inst = security_updater.install_launchd_schedule(cadence="daily", hour=9, repo_guard_bin="/usr/local/bin/rg")
                self.assertTrue(inst["installed"])
                st = security_updater.launchd_schedule_status(check_launchctl=True)
                self.assertTrue(st["loaded"])
                un = security_updater.uninstall_launchd_schedule()
                self.assertTrue(un["removed"])

    def test_windows_posix_relative_paths_in_semgrep_and_baseline_display(self) -> None:
        from pathlib import PureWindowsPath

        import slop_models
        import slop_security

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "pkg").mkdir()
            vuln = root / "pkg" / "vuln.py"
            vuln.write_text("x = 1\n", encoding="utf-8")
            with mock.patch.object(Path, "relative_to", return_value=PureWindowsPath("pkg\\vuln.py")):
                self.assertEqual(slop_security._normalize_semgrep_path(str(vuln), root), "pkg/vuln.py")
            with mock.patch.object(Path, "relative_to", return_value=PureWindowsPath(".ai\\taste.md")):
                self.assertEqual(slop_models._display_baseline_path(root / ".ai" / "taste.md", root), ".ai/taste.md")


if __name__ == "__main__":
    unittest.main()
