#!/usr/bin/env python3
"""Behavioral tests for Slice 3B: Autofix Reproducer Proofs, Purity Gate, Fuzzing & Gate 4 Default."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestAutofixProofs(unittest.TestCase):
    """Verify purity classifier, fail-before/pass-after reproducers, and property fuzzing."""

    def test_purity_gate_allows_pure_predicate_and_blocks_io_side_effects(self) -> None:
        import autofix_proofs

        src = (
            "def is_safe_port(port: int) -> bool:\n"
            "    return isinstance(port, int) and 1024 <= port <= 65535\n\n"
            "def write_audit(path: str, msg: str) -> None:\n"
            "    with open(path, 'w') as fh:\n"
            "        fh.write(msg)\n"
        )
        pure_res = autofix_proofs.classify_function_purity(src, "is_safe_port")
        self.assertTrue(pure_res["pure"])
        self.assertTrue(pure_res["symbolic_eligible"])
        self.assertEqual(pure_res["side_effects"], [])

        impure_res = autofix_proofs.classify_function_purity(src, "write_audit")
        self.assertFalse(impure_res["pure"])
        self.assertFalse(impure_res["symbolic_eligible"])
        self.assertTrue(impure_res["side_effects"])

    def test_fail_before_pass_after_reproducer_proof_accepts_real_fix_and_rejects_noop(self) -> None:
        import autofix_proofs

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_src = (
                "from pathlib import Path\n"
                "def resolve_asset(base: str, name: str) -> str:\n"
                "    return str((Path(base) / name).resolve())\n"
            )
            good_src = (
                "from pathlib import Path\n"
                "def resolve_asset(base: str, name: str) -> str:\n"
                "    root = Path(base).resolve()\n"
                "    target = (root / name).resolve()\n"
                "    if not target.is_relative_to(root):\n"
                "        raise ValueError('traversal')\n"
                "    return str(target)\n"
            )
            reproducer = (
                "import asset_mod\n"
                "try:\n"
                "    asset_mod.resolve_asset('assets', '../../etc/passwd')\n"
                "except ValueError:\n"
                "    pass\n"
                "else:\n"
                "    raise AssertionError('traversal not blocked')\n"
            )
            (root / "asset_mod.py").write_text(old_src, encoding="utf-8")

            proof_ok = autofix_proofs.verify_reproducer_proof(
                root, "asset_mod.py", old_src, good_src, reproducer,
            )
            self.assertTrue(proof_ok["passed"])
            self.assertTrue(proof_ok["failed_before"])
            self.assertTrue(proof_ok["passed_after"])

            # A non-fixing patch must FAIL because the exploit still succeeds after patch
            proof_bad = autofix_proofs.verify_reproducer_proof(
                root, "asset_mod.py", old_src, old_src + "\n# comment\n", reproducer,
            )
            self.assertFalse(proof_bad["passed"])
            self.assertTrue(proof_bad["failed_before"])
            self.assertFalse(proof_bad["passed_after"])

    def test_directed_property_fuzzer_finds_shrunk_counterexample_and_proves_fix(self) -> None:
        import autofix_proofs

        def buggy_sanitize(raw: str) -> str:
            return raw.replace("../", "")

        def fixed_sanitize(raw: str) -> str:
            out = raw
            while ".." in out:
                out = out.replace("..", "")
            return out.lstrip("/")

        def invariant(inp: str, out: str) -> bool:
            return ".." not in out and not out.startswith("/")

        buggy_rep = autofix_proofs.run_property_fuzz_proof(
            buggy_sanitize, invariant, seed_corpus=["../a", "....//etc/passwd", "/etc/shadow", "safe.txt"],
        )
        self.assertFalse(buggy_rep["passed"])
        self.assertIsNotNone(buggy_rep["counterexample"])

        fixed_rep = autofix_proofs.run_property_fuzz_proof(
            fixed_sanitize, invariant, seed_corpus=["../a", "....//etc/passwd", "/etc/shadow", "safe.txt"],
        )
        self.assertTrue(fixed_rep["passed"])
        self.assertGreaterEqual(fixed_rep["cases_executed"], 20)

    def test_structural_autofix_gate4_runs_by_default_and_supports_reproducer_gate(self) -> None:
        import structural_autofix as sa

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            old_src = "import hashlib\ndef digest(x: bytes) -> str:\n    return hashlib.md5(x).hexdigest()\n"
            broken_fix = "import hashlib\ndef digest(x: bytes) -> str:\n    return ''\n"
            good_fix = "import hashlib\ndef digest(x: bytes) -> str:\n    return hashlib.sha256(x).hexdigest()\n"
            (root / "hashmod.py").write_text(old_src, encoding="utf-8")
            (root / "tests" / "test_hashmod.py").write_text(
                "import sys, pathlib\n"
                "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))\n"
                "import hashmod\n"
                "def test_digest_len():\n"
                "    assert len(hashmod.digest(b'abc')) >= 32\n",
                encoding="utf-8",
            )
            finding = {"file": "hashmod.py", "line": 3, "cwe": "CWE-328", "message": "Weak hash hashlib.md5"}

            # Default run_tests is now True -> broken_fix MUST fail Gate 4 even without passing run_tests=True
            rej = sa.verify_patch_shadow(root, "hashmod.py", old_src, broken_fix, finding)
            self.assertFalse(rej["passed"])
            self.assertEqual(rej["failed_gate"], "tests")

            # Reproducer proof gate fails closed without allow_reproducer_exec=True
            repro = (
                "import hashmod\n"
                "assert len(hashmod.digest(b'abc')) == 64, 'still weak md5'\n"
            )
            denied = sa.verify_patch_shadow(
                root, "hashmod.py", old_src, good_fix, finding, reproducer_code=repro,
            )
            self.assertFalse(denied["passed"])
            self.assertEqual(denied["failed_gate"], "reproducer")

            # Reproducer proof gate integrated cleanly with explicit opt-in
            ok = sa.verify_patch_shadow(
                root, "hashmod.py", old_src, good_fix, finding,
                reproducer_code=repro, allow_reproducer_exec=True,
            )
            self.assertTrue(ok["passed"])
            self.assertEqual(ok["gates"]["tests"]["status"], "passed")
            self.assertEqual(ok["gates"]["reproducer"]["status"], "passed")


if __name__ == "__main__":
    unittest.main()
