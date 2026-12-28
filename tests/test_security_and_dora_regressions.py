#!/usr/bin/env python3
"""Security & DORA regression tests split from test_workbench_mcp.py to keep test modules <= 600 LOC."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import agent_runtime  # noqa: E402
import check_runner  # noqa: E402
import git_forensics  # noqa: E402


def _make_workspace() -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="rg_wb_sec_"))
    p1 = root / "alpha-py"
    (p1 / "src").mkdir(parents=True)
    (p1 / "pyproject.toml").write_text('[project]\nname = "alpha-py"\nversion = "0.1.0"\n', encoding="utf-8")
    (p1 / "src" / "app.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    p2 = root / "beta-vuln"
    p2.mkdir()
    (p2 / "package.json").write_text('{"name": "beta-vuln", "version": "1.0.0"}', encoding="utf-8")
    (p2 / "vuln.py").write_text("def run(x):\n    return eval(x)\n", encoding="utf-8")
    return root


class TestSecurityAndDoraRegressions(unittest.TestCase):
    """Phase 0 & Phase 2.1 regressions: MCP CWE-22 traversal, arch_health findings, unified security cats, DORA git proxies."""

    def test_mcp_apply_and_verify_blocks_path_traversal(self) -> None:
        ws = _make_workspace()
        proj = ws / "alpha-py"
        secret_file = ws / "outside_secret.txt"
        secret_file.write_text("TOP_SECRET_VALUE=12345\n", encoding="utf-8")

        for bad_file in ("../outside_secret.txt", "../../etc/passwd", str(secret_file), "/etc/passwd"):
            resp = agent_runtime.handle_mcp_request({
                "jsonrpc": "2.0", "id": 91, "method": "tools/call",
                "params": {
                    "name": "repo_guard_apply_and_verify",
                    "arguments": {"path": str(proj), "file": bad_file, "new_text": "x = 1\n"},
                },
            }, proj)
            payload = json.loads(resp["result"]["content"][0]["text"])
            self.assertFalse(payload["ok"], f"Expected rejection for {bad_file}")
            self.assertFalse(payload["passed"])
            self.assertIn("traversal", payload.get("error", "").lower())
            self.assertNotIn("TOP_SECRET_VALUE", json.dumps(payload))

    def test_mcp_arch_health_passes_findings_into_forensics(self) -> None:
        ws = _make_workspace()
        proj = ws / "beta-vuln"
        subprocess.run(["git", "-C", str(proj), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(proj), "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", str(proj), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(proj), "add", "."], check=True)
        subprocess.run(["git", "-C", str(proj), "commit", "-q", "-m", "feat: initial"], check=True)

        resp = agent_runtime.handle_mcp_request({
            "jsonrpc": "2.0", "id": 92, "method": "tools/call",
            "params": {"name": "rg_arch_health", "arguments": {"path": str(proj)}},
        }, proj)
        data = json.loads(resp["result"]["content"][0]["text"])
        hotspots = data.get("clean_code_depth", {}).get("churn_weighted_hotspots", [])
        self.assertTrue(any(h["file"] == "vuln.py" and h["base_risk"] > 0 for h in hotspots), hotspots)

    def test_git_forensics_unified_security_categories_and_dora_proxies(self) -> None:
        self.assertEqual(git_forensics._SECURITY_CATEGORIES, check_runner.SECURITY_CATEGORIES)
        self.assertIn("ai_appsec", git_forensics._SECURITY_CATEGORIES)
        self.assertIn("iac", git_forensics._SECURITY_CATEGORIES)

        self.assertTrue(check_runner.has_blocking_high([
            {"severity": "high", "category": "architecture_violation", "rule_id": "layer-boundary"},
        ]))
        self.assertFalse(check_runner.has_blocking_high([
            {"severity": "high", "category": "architecture_violation", "rule_id": "repo-guard/arch/god-class"},
        ]))

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "sub").mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
            (repo / "sub" / "mod.py").write_text("\n".join(f"x_{i} = {i}" for i in range(420)) + "\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "feat: big initial batch"], check=True)
            (repo / "sub" / "mod.py").write_text("x_0 = 99\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "fix: immediate rework"], check=True)
            (repo / "untracked.py").write_text("y = 1\n", encoding="utf-8")

            rep = git_forensics.analyze_git_forensics(
                repo / "sub",
                [{"file": "mod.py", "severity": "high", "category": "ai_appsec"}],
            )
            self.assertTrue(rep["available"])
            dora = rep["dora"]
            self.assertEqual(dora["dirty_files"], 1)
            self.assertGreaterEqual(dora["oversized_commits_gt400"], 1)
            self.assertEqual(dora["rework_commits"], 1)
            self.assertGreater(dora["rework_rate_pct"], 0.0)
            self.assertTrue(any(h["file"] == "mod.py" and h["sec_points"] == 10 for h in rep["hotspots"]))


if __name__ == "__main__":
    unittest.main()
