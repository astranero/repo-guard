#!/usr/bin/env python3
"""Unit tests for SOTA-RG-01 security precision, single-file scanning, and timeout.

Covers:
1. Zero false positives on TS/JS/Python method declarations (`async exec(...)`,
   `def exec(...)`, `exec(cmd)`), comments, docstrings, and `RegExp.exec(...)`.
2. 100% recall on real `eval(...)`, `exec(...)`, `child_process.exec(...)`,
   `cp.exec(...)`, `require('child_process').exec(...)`, and
   `subprocess(..., shell=True)`.
3. Zero false positives on empty-string / whitespace / `None` / env-var secret
   placeholders (`_API_KEY = ""`, `TOKEN = ''`, `SECRET = None`,
   `os.environ.get(...)`), with 100% recall on real hardcoded secrets.
4. Single-file scanning in `slop_detector.py`, `drift_detector.py`, and
   `ai_repo_cli.py quality`.
5. Configurable `--security-timeout` (default 60s) with graceful timeout notice
   in `security_bridge.py`, `slop_detector.py`, and `ai_repo_cli.py check`.
"""
import inspect
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import ai_repo_cli as cli  # noqa: E402
import security_bridge as sb  # noqa: E402
import slop_detector as sd  # noqa: E402
import ts_engine  # noqa: E402


def _offline_env() -> dict[str, str]:
    env = os.environ.copy()
    if os.name == "nt":
        py_dir = str(pathlib.Path(sys.executable).resolve().parent)
        parts = [
            p for p in env.get("PATH", "").split(os.pathsep)
            if p and not (pathlib.Path(p) / "semgrep.exe").exists()
            and not (pathlib.Path(p) / "opengrep.exe").exists()
        ]
        if py_dir not in parts:
            parts.insert(0, py_dir)
        env["PATH"] = os.pathsep.join(parts)
    else:
        env["PATH"] = "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _security_findings(filename: str, source: str) -> list[sd.SlopFinding]:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        target = root / filename
        target.write_text(source, encoding="utf-8")
        if target.suffix == ".py":
            rep = sd.PythonSlopDetector(root, {}).analyze_files([target])
        else:
            rep = sd.UniversalSlopDetector(root).analyze_files([target])
        return [f for f in rep.findings if f.category == "security"]


class TestDangerousCallPrecisionAndRecall(unittest.TestCase):
    """AST/Tree-sitter call-site checks: 0% FP on declarations/comments, 100% recall on sinks."""

    def test_typescript_and_js_method_declarations_and_comments_are_not_flagged(self):
        ts_src = (
            "// Do not call exec(cmd) or eval(code) directly\n"
            "/* Multi-line comment mentioning\n"
            " * exec(cmd) and child_process.exec(cmd)\n"
            " */\n"
            "export interface CommandRunner {\n"
            "  exec(cmd: string): Promise<string>;\n"
            "}\n"
            "export class ShellRunner implements CommandRunner {\n"
            "  async exec(cmd: string): Promise<string> {\n"
            "    const help = 'usage: exec(cmd) or eval(x)';\n"
            "    const match = /foo/.exec(cmd);\n"
            "    return match ? match[0] : help;\n"
            "  }\n"
            "  execSync(cmd: string): string {\n"
            "    return this.exec(cmd) as unknown as string;\n"
            "  }\n"
            "}\n"
        )
        self.assertEqual(_security_findings("runner.ts", ts_src), [])
        self.assertEqual(
            _security_findings(
                "runner.js",
                "class Runner {\n  async exec(cmd) {\n    return /ab/.exec(cmd);\n  }\n}\n",
            ),
            [],
        )

    def test_typescript_and_js_real_sinks_are_all_caught(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        ts_bad = (
            "import cp from 'child_process';\n"
            "import * as proc from 'node:child_process';\n"
            "const c2 = require('child_process');\n"
            "export function runAll(input: string): void {\n"
            "  eval(input);\n"
            "  exec(input);\n"
            "  child_process.exec(input);\n"
            "  cp.exec(input);\n"
            "  proc.execSync(input);\n"
            "  c2.exec(input);\n"
            "  require('child_process').exec(input);\n"
            "}\n"
        )
        findings = _security_findings("sinks.ts", ts_bad)
        lines = sorted(f.line for f in findings)
        self.assertEqual(lines, [5, 6, 7, 8, 9, 10, 11])

    def test_destructured_child_process_imports_and_requires_are_caught(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        ts_esm = (
            'import { execSync, exec, execSync as runSync, spawn } from "child_process";\n'
            'import cp, { execSync as nodeSync } from "node:child_process";\n'
            "export function runImported(cmd: string): void {\n"
            "  execSync(cmd);\n"
            "  exec(cmd);\n"
            "  runSync(cmd);\n"
            "  nodeSync(cmd);\n"
            "  cp.execSync(cmd);\n"
            "  spawn('ls', ['-la']);\n"
            "}\n"
        )
        esm_findings = _security_findings("esm_cp.ts", ts_esm)
        self.assertEqual(sorted(f.line for f in esm_findings), [4, 5, 6, 7, 8])

        js_cjs = (
            'const { execSync, exec: runAsync, fork } = require("child_process");\n'
            'const { execSync: nodeRun = fallback } = require("node:child_process");\n'
            'const directSync = require("child_process").execSync;\n'
            "function runRequired(cmd) {\n"
            "  execSync(cmd);\n"
            "  runAsync(cmd);\n"
            "  nodeRun(cmd);\n"
            "  directSync(cmd);\n"
            "  fork('./worker.js');\n"
            "}\n"
        )
        cjs_findings = _security_findings("cjs_cp.js", js_cjs)
        self.assertEqual(sorted(f.line for f in cjs_findings), [5, 6, 7, 8])

        # Unrelated execSync helper (not imported from child_process) must remain clean.
        safe_js = (
            'const { execSync } = require("my-safe-db");\n'
            "function query(sql) { return execSync(sql); }\n"
        )
        self.assertEqual(_security_findings("safe_db.js", safe_js), [])

    def test_python_method_defs_comments_and_non_builtin_methods_are_not_flagged(self):
        py_safe = (
            '"""Wrapper module describing exec(cmd) and eval(expr) safely."""\n'
            "# Calling exec(cmd) in a comment is safe.\n"
            "import subprocess\n\n"
            "class Runner:\n"
            "    def exec(self, cmd: str) -> str:\n"
            "        return cmd\n\n"
            "    async def run(self, session, model, cmd: str):\n"
            "        model.eval()\n"
            "        session.exec(cmd)\n"
            "        subprocess.run(['echo', cmd], shell=False)\n"
            "        return self.exec(cmd)\n"
        )
        self.assertEqual(_security_findings("runner.py", py_safe), [])

    def test_python_real_eval_exec_and_subprocess_shell_true_are_caught(self):
        py_bad = (
            "import builtins\n"
            "import subprocess\n\n"
            "def run_bad(cmd: str, code: str) -> None:\n"
            "    eval(code)\n"
            "    exec(code)\n"
            "    builtins.eval(code)\n"
            "    subprocess.run(cmd, shell=True)\n"
            "    subprocess.Popen(cmd, shell=True)\n"
            "    subprocess(cmd, shell=True)\n"
        )
        findings = _security_findings("bad.py", py_bad)
        lines = sorted(f.line for f in findings)
        self.assertEqual(lines, [5, 6, 7, 8, 9, 10])


class TestSecretDetectionPrecisionAndRecall(unittest.TestCase):
    """Empty placeholders and env lookups have 0% FP; real secrets have 100% recall."""

    def test_python_empty_placeholders_none_and_env_get_not_flagged(self):
        py_safe = (
            "import os\n\n"
            '_API_KEY = ""\n'
            "TOKEN = ''\n"
            'SECRET = "   "\n'
            "PRIVATE_KEY: str = ''\n"
            "PASSWORD = None\n"
            'API_KEY = os.environ.get("API_KEY", "")\n'
            'AUTH_TOKEN = os.getenv("AUTH_TOKEN")\n'
        )
        self.assertEqual(_security_findings("settings.py", py_safe), [])

    def test_python_real_hardcoded_secrets_are_caught(self):
        py_bad = (
            'API_KEY = "sk_live_9f8a7b6c5d4e"\n'
            'PASSWORD = "hunter2"\n'
            'TOKEN: str = "ghp_realTokenValue1234"\n'
        )
        findings = _security_findings("secrets.py", py_bad)
        lines = sorted(f.line for f in findings)
        self.assertEqual(lines, [1, 2, 3])

    def test_universal_empty_placeholders_and_comments_not_flagged(self):
        ts_safe = (
            '// API_KEY = "sk_live_comment_only"\n'
            '/* SECRET = "block_comment_secret" */\n'
            'export const API_KEY = "";\n'
            "export const TOKEN = '';\n"
            'export const SECRET = "    ";\n'
            "export const PASSWORD = null;\n"
            "export const ENV_KEY = process.env.API_KEY;\n"
        )
        self.assertEqual(_security_findings("config.ts", ts_safe), [])

    def test_universal_real_hardcoded_secrets_are_caught(self):
        ts_bad = (
            'export const API_KEY = "sk_live_9f8a7b6c5d4e";\n'
            "export const token = 'ghp_1234567890abcdef';\n"
        )
        findings = _security_findings("secrets.ts", ts_bad)
        lines = sorted(f.line for f in findings)
        self.assertEqual(lines, [1, 2])

    def test_universal_secrets_respect_comment_byte_ranges_with_inline_and_trailing_comments(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        ts_mixed = (
            'const API_KEY = "sk-live-real-secret-99999"; // TODO rotate\n'
            'const label = "café"; const TOKEN = "ghp_realMultibyte1234"; // trailing\n'
            '/* API_KEY = "fake-comment-secret" */ const SECRET = "real-after-block-99";\n'
            'const safe = 1; // API_KEY = "sk-live-in-trailing-comment-only"\n'
            '/*\n'
            ' * PASSWORD = "multiline-comment-secret"\n'
            ' */\n'
        )
        findings = _security_findings("mixed_secrets.ts", ts_mixed)
        self.assertEqual(sorted(f.line for f in findings), [1, 2, 3])


class TestSingleFileScanning(unittest.TestCase):
    """Passing a single file path scans that file instead of reporting Files: 0."""

    def test_slop_detector_single_python_and_ts_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            py_file = root / "single.py"
            py_file.write_text('"""Module."""\n\n\ndef bad(x: str):\n    return eval(x)\n')
            ts_file = root / "single.ts"
            ts_file.write_text("export function run(x: string) { return eval(x); }\n")

            py_proc = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), str(py_file),
                 "--json", "--no-security"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            py_data = json.loads(py_proc.stdout)
            self.assertEqual(py_data["files_analyzed"], ["single.py"])
            self.assertTrue(any(f["category"] == "security" for f in py_data["findings"]))

            ts_proc = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), str(ts_file),
                 "--json", "--no-security"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            ts_data = json.loads(ts_proc.stdout)
            self.assertEqual(ts_data["files_analyzed"], ["single.ts"])
            self.assertTrue(any(f["category"] == "security" for f in ts_data["findings"]))

    def test_drift_detector_single_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            py_file = pathlib.Path(tmp) / "solo.py"
            py_file.write_text("def _orphan():\n    return 1\n\ndef public():\n    return 2\n")
            proc = subprocess.run(
                [sys.executable, str(SRC / "drift_detector.py"), str(py_file), "--json"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            data = json.loads(proc.stdout)
            self.assertEqual(data["files_analyzed"], ["solo.py"])
            self.assertTrue(any(f["category"] == "dead_code" for f in data["findings"]))

    def test_ai_repo_cli_quality_single_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            py_file = pathlib.Path(tmp) / "target.py"
            py_file.write_text('"""Target."""\n\n\ndef bad(x: str):\n    return eval(x)\n')
            proc = subprocess.run(
                [sys.executable, str(SRC / "ai_repo_cli.py"), "quality",
                 str(py_file), "--json", "--no-security"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            data = json.loads(proc.stdout)
            self.assertEqual(data["files_analyzed"], ["target.py"])
            self.assertTrue(any(f["category"] == "security" for f in data["findings"]))


class TestConfigurableSecurityTimeout(unittest.TestCase):
    """Semgrep timeout defaults to 60s, is configurable, and fails gracefully with notice."""

    def test_default_timeout_is_60_seconds(self):
        self.assertEqual(sb.DEFAULT_TIMEOUT, 60)
        self.assertEqual(inspect.signature(sb.run_semgrep).parameters["timeout"].default, 60)
        self.assertEqual(inspect.signature(sb.scan).parameters["timeout"].default, 60)

    def test_semgrep_timeout_emits_clear_notice_and_returns_empty(self):
        err = io.StringIO()
        with (
            mock.patch.object(sb, "available", return_value=True),
            mock.patch.object(sb, "resolve_sast_engine", return_value=("semgrep", "/usr/bin/semgrep")),
            mock.patch.object(
                sb.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(cmd=["semgrep"], timeout=12),
            ) as mocked_run,
            redirect_stderr(err),
        ):
            findings = sb.scan(pathlib.Path("."), timeout=12, use_baseline=False)
        self.assertEqual(findings, [])
        self.assertEqual(mocked_run.call_args.kwargs["timeout"], 12)
        self.assertIn("timed out after 12s", err.getvalue())
        self.assertIn("--security-timeout", err.getvalue())

    def test_slop_detector_forwards_security_timeout_flag(self):
        captured: list[int] = []

        class _RecordingBridge:
            def available(self) -> bool:
                return True

            def scan(self, root, paths=None, timeout: int = 60):
                captured.append(timeout)
                return []

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / "app.py"
            target.write_text('"""Clean."""\n\n\ndef add(a: int, b: int) -> int:\n    return a + b\n')

            report = sd.SlopReport(project_name="app")
            report.files_analyzed = ["app.py"]
            sd.merge_security_findings(report, root, [target], _RecordingBridge(), timeout=25)
            self.assertEqual(captured, [25])

        # CLI check parser accepts `--security-timeout` with default 60 and custom override.
        parsed_default, code_default = cli._parse_check_args(["."])
        self.assertIsNone(code_default)
        self.assertEqual(parsed_default.security_timeout, 60)

        parsed_custom, code_custom = cli._parse_check_args([".", "--security-timeout", "15"])
        self.assertIsNone(code_custom)
        self.assertEqual(parsed_custom.security_timeout, 15)


if __name__ == "__main__":
    unittest.main()
