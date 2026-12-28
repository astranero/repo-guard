#!/usr/bin/env python3
"""Behavioral tests validating Phase 4D distribution manifests (Actions, Homebrew, IDE LSP) & SOTA runner."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BENCH_DIR = ROOT_DIR / "benchmark"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))


class TestDistributionAndBenchmarks(unittest.TestCase):
    """Verify GitHub Action, Homebrew formula, IDE LSP manifests, and Phase 3/4 benchmark suite."""

    def test_distribution_manifests_present_and_valid(self) -> None:
        action = (ROOT_DIR / ".github" / "actions" / "repo-guard-action" / "action.yml").read_text(encoding="utf-8")
        self.assertIn("upload-sarif", action)
        self.assertIn("repo-guard", action)

        brew = (ROOT_DIR / "packaging" / "homebrew" / "repo-guard.rb").read_text(encoding="utf-8")
        self.assertIn("class RepoGuard < Formula", brew)
        self.assertIn('license "MIT"', brew)

        vscode_pkg = json.loads((ROOT_DIR / "editors" / "vscode" / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(vscode_pkg["name"], "repo-guard-lsp")
        vscode_js = (ROOT_DIR / "editors" / "vscode" / "extension.js").read_text(encoding="utf-8")
        self.assertIn('args: ["lsp"]', vscode_js)

        zed = (ROOT_DIR / "editors" / "zed" / "extension.toml").read_text(encoding="utf-8")
        self.assertIn("[language_servers.repo-guard]", zed)

        jb = (ROOT_DIR / "editors" / "jetbrains" / "plugin.xml").read_text(encoding="utf-8")
        self.assertIn("repoGuardLsp", jb)

    def test_sota_suite_benchmarks_meet_kpis(self) -> None:
        import run_sota_suite as suite

        jit = suite.bench_jit_context_tokens()
        self.assertTrue(jit["passes_18pct_kpi"], f"JIT token KPI failed: {jit}")
        cg = suite.bench_contract_guard()
        self.assertTrue(cg["passes_95pct_kpi"], f"Contract guard KPI failed: {cg}")
        self.assertEqual(cg["false_positives"], 0)


if __name__ == "__main__":
    unittest.main()
