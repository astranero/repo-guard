#!/usr/bin/env python3
"""Unit and integration tests for DORA 2025 Value-Stream, Test-Integrity & Bottleneck engines."""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import agent_runtime  # noqa: E402
import dashboard_server  # noqa: E402
import git_forensics  # noqa: E402
import test_integrity  # noqa: E402
import v4_cli  # noqa: E402
import value_stream  # noqa: E402


def _write_files(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


class TestTestIntegrityAnalyzer(unittest.TestCase):
    """Verify AST tautological assertion, assertion-free test & changed-file verification checks."""

    def test_detects_python_tautologies_and_assertion_free_tests_without_false_positives(self) -> None:
        files = {
            "src/calc.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
            "src/untested_mod.py": "def orphan() -> int:\n    return 99\n",
            "tests/test_calc.py": (
                "import unittest\n"
                "from src.calc import add\n\n"
                "class TestCalc(unittest.TestCase):\n"
                "    def test_real_behavior(self):\n"
                "        self.assertEqual(add(2, 3), 5)\n\n"
                "    def test_tautology(self):\n"
                "        x = add(1, 1)\n"
                "        assert True\n"
                "        assert x == x\n\n"
                "    def test_empty_smoke(self):\n"
                "        val = add(1, 2)\n"
                "        _ = val + 1\n\n"
                "    @unittest.skip('wip')\n"
                "    def test_skipped_is_ignored(self):\n"
                "        a = 1\n"
                "        b = 2\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_files(root, files)
            rep = test_integrity.analyze_test_integrity(
                root, changed_files=["src/calc.py", "src/untested_mod.py"],
            )
            self.assertEqual(rep["tests_analyzed"], 4)
            self.assertEqual(rep["tautology_count"], 2)
            self.assertEqual(rep["assertion_free_count"], 1)
            self.assertEqual(rep["changed_untested_files"], ["src/untested_mod.py"])
            rules = [f["rule_id"] for f in rep["findings"]]
            self.assertEqual(rules.count("repo-guard/testing/tautological-assert"), 2)
            self.assertEqual(rules.count("repo-guard/testing/assertion-free-test"), 1)
            self.assertLess(rep["score"], 80.0)

    def test_detects_js_tautologies_and_accepts_real_expect_tests(self) -> None:
        files = {
            "tests/widget.test.ts": (
                "it('renders properly', () => {\n"
                "  const val = compute();\n"
                "  expect(val).toBe(42);\n"
                "});\n"
                "test('fake check', () => {\n"
                "  expect(true).toBe(true);\n"
                "});\n"
                "test('no assert at all', () => {\n"
                "  const x = 1;\n"
                "  doWork(x);\n"
                "});\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_files(root, files)
            rep = test_integrity.analyze_test_integrity(root)
            self.assertEqual(rep["tests_analyzed"], 3)
            self.assertEqual(rep["tautology_count"], 1)
            self.assertEqual(rep["assertion_free_count"], 1)


class TestValueStreamAndBottlenecks(unittest.TestCase):
    """Verify DORA AI-vs-human flow, foundational capabilities, friction & Theory-of-Constraints ranking."""

    def test_primary_bottleneck_prioritizes_security_over_refactor_over_batch_over_healthy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_files(root, {
                "AGENTS.md": "# Agent rules\n\nRun `pytest` before merging.\n",
                ".github/workflows/ci.yml": "name: CI\n",
                ".pre-commit-config.yaml": "repos: []\n",
                "uv.lock": "version = 1\n",
                "tests/test_ok.py": "def test_ok():\n    assert 2 + 2 == 4\n",
            })
            clean_forensics = {"commits_analyzed": 5, "dora": {"median_batch_loc": 80.0, "p90_batch_loc": 180.0, "oversized_commits_gt400": 0, "revert_commits": 0, "rework_commits": 0, "rework_rate_pct": 0.0, "dirty_files": 0, "behind": 0}}
            clean_sbom = {"manifests": ["pyproject.toml"], "lockfiles": ["uv.lock"], "vulnerabilities": []}
            clean_arch = {"score": 96.0, "top_classes": []}

            healthy = value_stream.analyze_value_stream(
                root, findings=[], forensics=clean_forensics, arch_health=clean_arch, sbom_summary=clean_sbom,
            )
            self.assertEqual(healthy["primary_bottleneck"]["id"], "healthy_flow")
            self.assertEqual(healthy["capabilities"]["passed_count"], 6)
            self.assertGreaterEqual(healthy["flow_score"], 95.0)

            god_arch = {
                "score": 65.0,
                "top_classes": [{"file": "src/mega.py", "class": "MegaSvc", "methods": 50, "lines": 900, "lcom4": 5, "is_god_class": True}],
            }
            ref_rep = value_stream.analyze_value_stream(
                root, findings=[], forensics=clean_forensics, arch_health=god_arch, sbom_summary=clean_sbom,
            )
            self.assertEqual(ref_rep["primary_bottleneck"]["id"], "refactor_drag")
            self.assertEqual(ref_rep["primary_bottleneck"]["target_file"], "src/mega.py")

            sec_findings = [{"severity": "high", "category": "security", "file": "src/api.py", "line": 12, "message": "SQLi"}]
            sec_rep = value_stream.analyze_value_stream(
                root, findings=sec_findings, forensics=clean_forensics, arch_health=god_arch, sbom_summary=clean_sbom,
            )
            self.assertEqual(sec_rep["primary_bottleneck"]["id"], "security_blocker")
            self.assertEqual(sec_rep["secondary_bottlenecks"][0]["id"], "refactor_drag")

    def test_ai_vs_human_flow_metrics_from_real_git_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                subprocess.run(["git", "config", "user.email", "dev@test.local"], cwd=root, check=True)
                subprocess.run(["git", "config", "user.name", "Dev"], cwd=root, check=True)
            except (subprocess.SubprocessError, OSError):
                self.skipTest("git unavailable")

            (root / "app.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "feat: initial"], cwd=root, check=True)

            (root / "app.py").write_text("\n".join(f"v{i} = {i}" for i in range(40)) + "\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=root, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "fix: ai update\n\nCo-Authored-By: Claude <noreply@anthropic.com>"],
                cwd=root, check=True,
            )

            fg = git_forensics.analyze_git_forensics(root)
            cmp = fg["dora"]["ai_vs_human"]
            self.assertEqual(cmp["ai_commits"], 1)
            self.assertEqual(cmp["human_commits"], 1)
            self.assertEqual(cmp["ai_share_pct"], 50.0)
            self.assertGreater(cmp["ai_median_batch_loc"], cmp["human_median_batch_loc"])
            self.assertEqual(cmp["ai_rework_rate_pct"], 100.0)

    def test_cli_mcp_and_workbench_spa_integration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_files(root, {
                "src/core.py": "def double(n: int) -> int:\n    return n * 2\n",
                "tests/test_core.py": "from src.core import double\ndef test_double():\n    assert double(3) == 6\n",
            })

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = v4_cli.dispatch_command("value-stream", [str(root), "--json"])
            self.assertEqual(rc, 0)
            cli_payload = json.loads(buf.getvalue())
            self.assertIn("flow_score", cli_payload)
            self.assertIn("primary_bottleneck", cli_payload)

            mcp_resp = agent_runtime.handle_mcp_tool_call("rg_value_stream", {"path": str(root)}, root)
            self.assertIn("primary_bottleneck", mcp_resp)
            self.assertEqual(mcp_resp["test_integrity"]["tests_analyzed"], 1)

            full = dashboard_server.run_full_analysis(root, include_sca=False, include_security=False)
            spa = dashboard_server.serialize_spa_report(full)
            self.assertIn("value_stream", spa)
            self.assertIn("primary_bottleneck", spa["value_stream"])
            self.assertIsNotNone(spa["scores"].get("flow"))


if __name__ == "__main__":
    unittest.main()
