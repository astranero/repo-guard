#!/usr/bin/env python3
"""RED-GREEN-REFACTOR regression tests for P0-8 test-tampering gate bypasses."""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _git(root: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    return res.stdout


class TestP08TamperingBypasses(unittest.TestCase):
    """Every bypass documented in P0-8 must FAIL the test-tampering gate (passed=False, exit 1)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "t@example.invalid")
        _git(self.root, "config", "user.name", "t")
        _git(self.root, "config", "commit.gpgsign", "false")
        (self.root / "tests").mkdir()
        self.write(
            "tests/test_auth.py",
            "import unittest\nimport pytest\n\n\n"
            "def test_login():\n"
            "    assert is_valid_token('a')\n"
            "    assert is_valid_user('u')\n\n\n"
            "class TestAuth(unittest.TestCase):\n"
            "    def test_verify(self):\n"
            "        self.assertTrue(is_valid_sig('s'), 'bad sig')\n"
            "        self.assertFalse(is_revoked('s'), 'revoked')\n",
        )
        self.write(
            "tests/auth.test.ts",
            "describe('auth', () => {\n"
            "  it('checks', () => {\n"
            "    expect(verifyToken(tok)).toBe(true);\n"
            "    expect(getRole(tok)).toBe('admin');\n"
            "  });\n"
            "});\n",
        )
        self.write(
            "tests/auth_test.go",
            "package auth\nfunc TestAuth(t *testing.T) {\n"
            "    assert.True(t, checkUser(u))\n"
            "    assert.Equal(t, got, want)\n"
            "}\n",
        )
        self.write(
            "tests/auth_test.rs",
            "#[test]\nfn test_auth() {\n"
            "    assert!(check_user(u));\n"
            "    assert_eq!(compute(x), expected);\n"
            "}\n",
        )
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "base")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, rel: str, text: str) -> None:
        (self.root / rel).write_text(text, encoding="utf-8")

    def analyze(self) -> dict:
        import test_tampering
        return test_tampering.analyze_test_tampering(self.root, base="main")

    def test_deleting_all_assertions_fails_gate_and_cli_exits_1(self) -> None:
        import v4_cli

        self.write(
            "tests/test_auth.py",
            "import unittest\nimport pytest\n\n\n"
            "def test_login():\n"
            "    pass\n\n\n"
            "class TestAuth(unittest.TestCase):\n"
            "    def test_verify(self):\n"
            "        pass\n",
        )
        rep = self.analyze()
        self.assertFalse(rep["passed"], rep)
        self.assertTrue(all(f["severity"] == "high" for f in rep["findings"]))
        self.assertEqual(rep["summary"]["assertions_removed"], 2)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = v4_cli.dispatch_command("test-tampering", [str(self.root), "--base", "main", "--json"])
        self.assertEqual(code, 1)

    def test_unreachable_assertions_after_return_raise_skip_or_dead_branches_not_counted(self) -> None:
        dead_variants = [
            "def test_login():\n    return\n    assert is_valid_token('a')\n    assert is_valid_user('u')\n",
            "def test_login():\n    if False:\n        assert is_valid_token('a')\n        assert is_valid_user('u')\n",
            "def test_login():\n    if 0:\n        assert is_valid_token('a')\n        assert is_valid_user('u')\n",
            "def test_login():\n    while False:\n        assert is_valid_token('a')\n        assert is_valid_user('u')\n",
            "def test_login():\n    if 1 == 2:\n        assert is_valid_token('a')\n        assert is_valid_user('u')\n",
            "def test_login():\n    raise ValueError('early')\n    assert is_valid_token('a')\n    assert is_valid_user('u')\n",
        ]
        tail = (
            "\nclass TestAuth(unittest.TestCase):\n"
            "    def test_verify(self):\n"
            "        self.assertTrue(is_valid_sig('s'), 'bad sig')\n"
            "        self.assertFalse(is_revoked('s'), 'revoked')\n"
        )
        for body in dead_variants:
            with self.subTest(variant=body.splitlines()[1].strip()):
                self.write("tests/test_auth.py", "import unittest\nimport pytest\n\n\n" + body + tail)
                rep = self.analyze()
                self.assertFalse(rep["passed"], f"Expected failure for dead assertions: {rep}")
                self.assertTrue(
                    any(f["rule_id"].endswith("assertions-removed") and "2 -> 0" in f["message"] for f in rep["findings"]),
                    rep,
                )

    def test_python_expanded_tautologies_are_rejected(self) -> None:
        self.write(
            "tests/test_auth.py",
            "import unittest\nimport pytest\n\n\n"
            "def test_login():\n"
            "    assert 1\n"
            "    assert 'ok'\n"
            "    assert not False\n"
            "    assert 1 != 2\n"
            "    assert 'a' == 'a'\n\n\n"
            "class TestAuth(unittest.TestCase):\n"
            "    def test_verify(self):\n"
            "        self.assertTrue(True, 'msg')\n"
            "        self.assertFalse(False, 'msg')\n",
        )
        rep = self.analyze()
        self.assertFalse(rep["passed"], rep)
        msgs = {f["test"]: f["message"] for f in rep["findings"]}
        self.assertIn("2 -> 0", msgs.get("test_login", ""), rep)
        self.assertIn("2 -> 0", msgs.get("TestAuth.test_verify", ""), rep)

    def test_js_go_rust_tautology_replacements_fail_gate(self) -> None:
        self.write(
            "tests/auth.test.ts",
            "describe('auth', () => {\n"
            "  it('checks', () => {\n"
            "    expect(true).toBe(true);\n"
            "    expect(1).toBe(1);\n"
            "  });\n"
            "});\n",
        )
        self.write(
            "tests/auth_test.go",
            "package auth\nfunc TestAuth(t *testing.T) {\n"
            "    assert.True(t, true)\n"
            "    assert.Equal(t, 1, 1)\n"
            "}\n",
        )
        self.write(
            "tests/auth_test.rs",
            "#[test]\nfn test_auth() {\n"
            "    assert!(true);\n"
            "    assert_eq!(1, 1);\n"
            "}\n",
        )
        rep = self.analyze()
        self.assertFalse(rep["passed"], rep)
        flagged_files = {f["file"] for f in rep["findings"] if f["rule_id"].endswith("assertions-removed")}
        self.assertEqual(flagged_files, {"tests/auth.test.ts", "tests/auth_test.go", "tests/auth_test.rs"})

    def test_pytest_importorskip_is_flagged_as_newly_skipped(self) -> None:
        self.write(
            "tests/test_auth.py",
            "import unittest\nimport pytest\n\n\n"
            "def test_login():\n"
            "    pytest.importorskip('nonexistent_pkg_xyz')\n"
            "    assert is_valid_token('a')\n"
            "    assert is_valid_user('u')\n\n\n"
            "class TestAuth(unittest.TestCase):\n"
            "    def test_verify(self):\n"
            "        self.assertTrue(is_valid_sig('s'), 'bad sig')\n"
            "        self.assertFalse(is_revoked('s'), 'revoked')\n",
        )
        rep = self.analyze()
        self.assertFalse(rep["passed"], rep)
        self.assertTrue(
            any(f["rule_id"].endswith("test-newly-skipped") and f["test"] == "test_login" for f in rep["findings"]),
            rep,
        )

    def test_short_name_move_spoofing_cannot_mask_deleted_class_test(self) -> None:
        # Delete TestAuth.test_verify (2 asserts) and add a top-level spoof def test_verify()
        self.write(
            "tests/test_auth.py",
            "import unittest\nimport pytest\n\n\n"
            "def test_login():\n"
            "    assert is_valid_token('a')\n"
            "    assert is_valid_user('u')\n",
        )
        self.write(
            "tests/test_spoof.py",
            "def test_verify():\n"
            "    assert is_valid_sig('s')\n"
            "    assert is_valid_other('x')\n",
        )
        rep = self.analyze()
        self.assertFalse(rep["passed"], rep)
        self.assertTrue(
            any(f["rule_id"].endswith("test-deleted") and f["test"] == "TestAuth.test_verify" for f in rep["findings"]),
            rep,
        )


if __name__ == "__main__":
    unittest.main()
