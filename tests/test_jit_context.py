#!/usr/bin/env python3
"""Behavioral tests for Slice 3C: ARISE AST Def-Use Slicer, RepoMem (>=50 commit gate) & MCP tool."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _init_git_repo(root: Path, commit_count: int) -> None:
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(root), check=True)
    for i in range(commit_count):
        target = root / ("auth.py" if i % 2 == 0 else "billing.py")
        target.write_text(f"# rev {i}\ndef fn_{i}():\n    return {i}\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=str(root), check=True)
        msg = f"fix auth token verification {i}" if i % 2 == 0 else f"update billing invoice {i}"
        subprocess.run(["git", "commit", "-q", "-m", msg], cwd=str(root), check=True)


class TestJitContextAndRepoMem(unittest.TestCase):
    """Verify ARISE def-use slicing token reduction, RepoMem 50-commit floor, and MCP exposure."""

    def test_arise_def_use_slice_cuts_unrelated_statements_and_reduces_tokens(self) -> None:
        import jit_context

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            unrelated = "\n".join(f"    noise_{i} = {i} * 2" for i in range(40))
            src = (
                "import hashlib\n"
                "import json\n\n"
                "def helper_unused():\n"
                "    return sum(range(100))\n\n"
                "def compute_sig(secret: str, payload: str) -> str:\n"
                f"{unrelated}\n"
                "    normalized = payload.strip().lower()\n"
                "    material = f'{secret}:{normalized}'\n"
                "    digest = hashlib.sha256(material.encode()).hexdigest()\n"
                "    return digest\n"
            )
            (root / "crypto.py").write_text(src, encoding="utf-8")
            target_line = len(src.splitlines()) - 1  # digest = hashlib.sha256(...)
            sl = jit_context.extract_def_use_slice(root, "crypto.py", target_line)
            self.assertTrue(sl["ok"])
            self.assertGreaterEqual(sl["token_reduction_pct"], 40.0)
            self.assertIn("normalized", sl["slice_code"])
            self.assertIn("material", sl["slice_code"])
            self.assertIn("digest", sl["slice_code"])
            self.assertNotIn("noise_0", sl["slice_code"])

    def test_repomem_hard_disables_below_50_commits_and_enables_at_50(self) -> None:
        import jit_context

        with tempfile.TemporaryDirectory() as tmp_small:
            small = Path(tmp_small)
            _init_git_repo(small, 5)
            gated = jit_context.query_repomem(small, "auth token verification")
            self.assertFalse(gated["enabled"])
            self.assertTrue(gated["gated_disabled"])
            self.assertEqual(gated["min_commits"], 50)
            self.assertEqual(gated["matches"], [])

        with tempfile.TemporaryDirectory() as tmp_large:
            large = Path(tmp_large)
            _init_git_repo(large, 52)
            res = jit_context.query_repomem(large, "auth token verification")
            self.assertTrue(res["enabled"])
            self.assertFalse(res["gated_disabled"])
            self.assertGreaterEqual(res["commit_count"], 50)
            self.assertTrue(res["matches"])
            self.assertEqual(res["matches"][0]["file"], "auth.py")

    def test_rg_jit_context_exposed_via_mcp_tools(self) -> None:
        import agent_mcp_tools as mcp

        tool_names = {t["name"] for t in mcp.MCP_TOOLS}
        self.assertIn("rg_jit_context", tool_names)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mod.py").write_text(
                "def calc(a: int, b: int) -> int:\n"
                "    x = a + 1\n"
                "    y = b * 2\n"
                "    return x + y\n",
                encoding="utf-8",
            )
            out = mcp.handle_mcp_tool_call(
                "rg_jit_context",
                {"path": str(root), "file": "mod.py", "line": 4},
                root,
            )
            self.assertTrue(out["slice"]["ok"])
            self.assertIn("repomem", out)


if __name__ == "__main__":
    unittest.main()
