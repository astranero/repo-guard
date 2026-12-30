#!/usr/bin/env python3
"""Integration tests for pure-Python CLI unification, flag ordering, scaffolding, and reporters."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
sys.path.insert(0, str(SRC))

import slop_detector as sd  # noqa: E402
import taste_extractor as tx  # noqa: E402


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


def _run_cli(*args: str, cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SRC / "ai_repo_cli.py"), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_offline_env(),
    )


class TestFlagOrderingAndSingleFile(unittest.TestCase):
    """Flags may appear before or after path across all subcommands."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        (self.root / "AGENTS.md").write_text("# AGENTS.md\n- **Naming:** snake_case\n")
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")
        (self.root / ".cursorrules").write_text("Follow snake_case.\n")
        (self.root / "README.md").write_text("# sample\n")
        (self.root / ".ai").mkdir()
        (self.root / "src").mkdir()
        (self.root / "tests").mkdir()
        self.sample_file = self.root / "src" / "app.py"
        self.sample_file.write_text(
            '"""Sample module."""\n\n\n'
            "def add_values(left: int, right: int) -> int:\n"
            '    """Return sum of two integers."""\n'
            "    return left + right\n"
        )
        (self.root / "tests" / "test_app.py").write_text(
            "def test_add_values():\n    assert 1 + 1 == 2\n"
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_quality_flag_before_and_after_single_file_and_aliases(self):
        for cmd in ("quality", "slop", "lint"):
            before = _run_cli(cmd, "--no-security", "--json", str(self.sample_file))
            after = _run_cli(cmd, str(self.sample_file), "--no-security", "--json")
            self.assertEqual(before.returncode, 0, before.stderr)
            self.assertEqual(after.returncode, 0, after.stderr)
            self.assertEqual(json.loads(before.stdout)["files_analyzed"], ["app.py"])
            self.assertEqual(json.loads(after.stdout)["files_analyzed"], ["app.py"])

    def test_check_drift_taste_reflect_baseline_accept_flags_before_path(self):
        chk = _run_cli("check", "--no-sca", "--no-security", str(self.root))
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)

        drf = _run_cli("drift", "--json", str(self.sample_file))
        self.assertEqual(drf.returncode, 0, drf.stderr)
        self.assertEqual(json.loads(drf.stdout)["files_analyzed"], ["app.py"])

        tst = _run_cli("taste", "--format", "json", str(self.root))
        self.assertEqual(tst.returncode, 0, tst.stderr)
        self.assertIn("conventions", json.loads(tst.stdout))

        ref = _run_cli("reflect", "--no-security", str(self.root))
        self.assertEqual(ref.returncode, 0, ref.stderr)
        self.assertIn("=== quality ===", ref.stdout)
        self.assertIn("=== drift ===", ref.stdout)

        base = _run_cli("baseline", "--no-security", str(self.root))
        self.assertEqual(base.returncode, 0, base.stderr)
        self.assertTrue((self.root / ".repo-guard" / "quality-baseline.json").is_file())


class TestCliSarifAndHtmlReporters(unittest.TestCase):
    """Verify `--format sarif`, `--sarif`, and `--html` on `check` and `quality`."""

    def test_check_and_quality_emit_valid_sarif_and_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "app.py").write_text('"""Demo."""\n\n\ndef bad(x: str):\n    return eval(x)\n')
            (root / "test_app.py").write_text("def test_ok():\n    assert True\n")
            sarif_out = root / "out" / "report.sarif"
            html_out = root / "out" / "report.html"

            proc = _run_cli(
                "check", "--no-sca", "--no-security",
                "--sarif", str(sarif_out), "--html", str(html_out),
                "--security-timeout", "30",
                str(root),
            )
            self.assertEqual(proc.returncode, 1)  # high eval() finding fails gate
            sarif_doc = json.loads(sarif_out.read_text(encoding="utf-8"))
            self.assertEqual(sarif_doc["version"], "2.1.0")
            self.assertEqual(sarif_doc["runs"][0]["tool"]["driver"]["name"], "repo-guard")
            self.assertTrue(sarif_doc["runs"][0]["results"])
            html_text = html_out.read_text(encoding="utf-8")
            self.assertIn("Maintainability (MI)", html_text)
            self.assertIn("Debt Ratio (TDR)", html_text)
            self.assertIn("eval()", html_text)

            # `--format sarif` emits pure SARIF JSON directly on stdout.
            q_sarif = _run_cli("quality", "--no-security", "--format", "sarif", str(root / "app.py"))
            self.assertEqual(q_sarif.returncode, 0, q_sarif.stderr)
            q_doc = json.loads(q_sarif.stdout)
            self.assertEqual(q_doc["version"], "2.1.0")
            self.assertEqual(
                q_doc["runs"][0]["results"][0]["ruleId"],
                "repo-guard/security/dangerous-call",
            )


class TestPurePythonScaffoldingCommands(unittest.TestCase):
    """Verify `init`, `ci`, `sync`, `health`, and `new` run in pure Python without Bash."""

    def test_init_ci_sync_health_and_new_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "existing"
            root.mkdir()
            (root / "pyproject.toml").write_text('[project]\nname = "existing"\n')
            (root / "main.py").write_text('"""Main."""\n\n\ndef run() -> int:\n    """Run."""\n    return 1\n')

            # init (command-backed AGENTS.md + CLAUDE.md symlink, no .ai/ hub)
            p_init = _run_cli("init", "--dir", str(root))
            self.assertEqual(p_init.returncode, 0, p_init.stderr)
            self.assertTrue((root / "AGENTS.md").is_file())
            self.assertTrue((root / "CLAUDE.md").is_symlink())
            self.assertFalse((root / ".ai").exists())

            # ci (valid + injection rejection)
            p_ci = _run_cli("ci", "--threshold", "85", str(root))
            self.assertEqual(p_ci.returncode, 0, p_ci.stderr)
            wf = root / ".github" / "workflows" / "slop-check.yml"
            self.assertTrue(wf.is_file())
            wf_text = wf.read_text()
            self.assertIn('THRESHOLD: "85"', wf_text)
            self.assertIn("BASE_REF: ${{ github.base_ref }}", wf_text)
            self.assertNotIn("head_ref", wf_text)

            p_bad_ci = _run_cli("ci", str(root), "--threshold", "70; rm -rf /")
            self.assertEqual(p_bad_ci.returncode, 2)

            # sync (passes cleanly right after init; warns when CLAUDE.md symlink is broken)
            p_sync_ok = _run_cli("sync", "--dir", str(root))
            self.assertEqual(p_sync_ok.returncode, 0)
            self.assertIn("aligned and valid", p_sync_ok.stdout)

            (root / "CLAUDE.md").unlink()
            p_sync_warn = _run_cli("sync", str(root))
            self.assertEqual(p_sync_warn.returncode, 0)
            self.assertIn("issue(s) found", p_sync_warn.stdout)
            (root / "CLAUDE.md").symlink_to("AGENTS.md")

            # health
            p_health = _run_cli("health", "--no-security", str(root))
            self.assertEqual(p_health.returncode, 0, p_health.stderr)
            self.assertIn("AI Health Report", p_health.stdout)
            self.assertIn("Code Health:", p_health.stdout)

            # new
            p_new = _run_cli("new", "fresh-app", "--lang", "py", "--dir", tmp)
            self.assertEqual(p_new.returncode, 0, p_new.stderr)
            self.assertTrue((pathlib.Path(tmp) / "fresh-app" / "AGENTS.md").is_file())
            self.assertFalse((pathlib.Path(tmp) / "fresh-app" / ".ai").exists())
            self.assertTrue((pathlib.Path(tmp) / "fresh-app" / "README.md").is_file())


class TestFacadeBackwardsCompatibility(unittest.TestCase):
    """Decomposed slop_detector and taste_extractor preserve all public facade symbols."""

    def test_facades_reexport_all_expected_apis(self):
        for symbol in (
            "SlopFinding", "SlopReport", "TasteProfileLoader",
            "PythonSlopDetector", "PythonSlopVisitor", "UniversalSlopDetector",
            "python_hygiene_checks", "check_naming_quality", "check_dead_code",
            "check_formatting_consistency", "check_function_metrics",
            "merge_security_findings", "get_changed_files", "VAGUE_NAMES", "HAS_LIBCST",
        ):
            self.assertTrue(hasattr(sd, symbol), f"slop_detector missing {symbol}")

        for symbol in (
            "Convention", "TasteProfile", "PythonConventionExtractor",
            "PythonFileVisitor", "UniversalConventionExtractor", "HAS_LIBCST",
            "format_taste_md", "format_claude_md", "format_cursorrules",
            "format_agents_md", "format_skills", "format_conventions_md",
            "_write_output_file",
        ):
            self.assertTrue(hasattr(tx, symbol), f"taste_extractor missing {symbol}")


if __name__ == "__main__":
    unittest.main()
