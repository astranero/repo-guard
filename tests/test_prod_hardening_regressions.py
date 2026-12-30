#!/usr/bin/env python3
"""Production-hardening regression tests (CI matrix, Windows cp1252, SQLite handles, security)."""
from __future__ import annotations

import os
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

        spec = importlib.util.spec_from_file_location("quality_check_mod", str(ROOT / "quality_check.py"))
        assert spec and spec.loader
        src = (ROOT / "quality_check.py").read_text(encoding="utf-8")
        self.assertIn("TemporaryDirectory", src)
        self.assertNotIn('".", "--feedback"', src)
        self.assertNotIn('".", "--format", fmt', src)

    def test_ai_repo_sh_resolves_python_fallback_when_python3_fails(self) -> None:
        if os.name == "nt":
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
                ["bash", str(ROOT / "ai-repo.sh"), "--help"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=env, timeout=30, check=False,
            )
            self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}")
            self.assertIn("repo-guard", proc.stdout)


if __name__ == "__main__":
    unittest.main()
