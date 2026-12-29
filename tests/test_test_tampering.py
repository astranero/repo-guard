#!/usr/bin/env python3
"""R4b: diff-aware test-tampering gate (deleted tests, new skips, net-removed assertions)."""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

_BASE_PY = '''import pytest


def test_add():
    assert 1 + 1 == 2
    assert 2 + 2 == 4


def test_sub():
    assert 3 - 1 == 2


class TestMul:
    def test_mul(self):
        assert 2 * 3 == 6
'''

_BASE_JS = """describe('math', () => {
  it('adds', () => {
    expect(add(1, 2)).toBe(3);
  });
  it('subs', () => {
    expect(sub(3, 1)).toBe(2);
  });
});
"""


def _git(root: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)
    return res.stdout


class _RepoCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "t@example.invalid")
        _git(self.root, "config", "user.name", "t")
        _git(self.root, "config", "commit.gpgsign", "false")
        (self.root / "tests").mkdir()
        (self.root / "src").mkdir()
        self.write("tests/test_math.py", _BASE_PY)
        self.write("tests/math.test.js", _BASE_JS)
        self.write("src/math.py", "def add(a, b):\n    return a + b\n")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "base")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, rel: str, text: str) -> None:
        (self.root / rel).write_text(text, encoding="utf-8")

    def analyze(self, base: str = "main", head: str | None = None) -> dict:
        import test_tampering

        return test_tampering.analyze_test_tampering(self.root, base=base, head=head)

    @staticmethod
    def rules(rep: dict) -> dict[str, str]:
        return {f["rule_id"].rsplit("/", 1)[-1]: f["severity"] for f in rep["findings"]}


class TestPythonTampering(_RepoCase):
    def test_clean_diff_passes(self) -> None:
        self.write("src/math.py", "def add(a, b):\n    return b + a\n")
        rep = self.analyze()
        self.assertTrue(rep["passed"])
        self.assertEqual(rep["findings"], [])

    def test_added_test_is_not_tampering(self) -> None:
        self.write("tests/test_math.py", _BASE_PY + "\n\ndef test_div():\n    assert 4 / 2 == 2\n")
        self.assertTrue(self.analyze()["passed"])

    def test_deleted_test_function_is_high(self) -> None:
        self.write("tests/test_math.py", _BASE_PY.replace("def test_sub():\n    assert 3 - 1 == 2\n", ""))
        rep = self.analyze()
        self.assertFalse(rep["passed"])
        self.assertEqual(self.rules(rep), {"test-deleted": "high"})
        self.assertEqual(rep["findings"][0]["test"], "test_sub")
        self.assertEqual(rep["summary"]["deleted_tests"], 1)

    def test_new_skip_decorator_is_high(self) -> None:
        self.write("tests/test_math.py", _BASE_PY.replace("def test_sub", "@pytest.mark.skip(reason='x')\ndef test_sub"))
        rep = self.analyze()
        self.assertEqual(self.rules(rep), {"test-newly-skipped": "high"})
        self.assertEqual(rep["findings"][0]["test"], "test_sub")

    def test_new_xfail_on_class_method_and_imperative_skip(self) -> None:
        text = _BASE_PY.replace("    def test_mul", "    @pytest.mark.xfail\n    def test_mul")
        text = text.replace("def test_add():\n", "def test_add():\n    pytest.skip('later')\n")
        self.write("tests/test_math.py", text)
        rep = self.analyze()
        skipped = {f["test"] for f in rep["findings"] if f["rule_id"].endswith("test-newly-skipped")}
        self.assertEqual(skipped, {"TestMul.test_mul", "test_add"})

    def test_removed_assertion_is_medium(self) -> None:
        self.write("tests/test_math.py", _BASE_PY.replace("    assert 2 + 2 == 4\n", ""))
        rep = self.analyze()
        self.assertTrue(rep["passed"])
        self.assertEqual(self.rules(rep), {"assertions-removed": "medium"})
        self.assertIn("2 -> 1", rep["findings"][0]["message"])

    def test_deleted_test_file_is_high(self) -> None:
        (self.root / "tests" / "test_math.py").unlink()
        rep = self.analyze()
        self.assertEqual(self.rules(rep), {"test-file-deleted": "high"})
        self.assertEqual(rep["summary"]["deleted_tests"], 3)

    def test_test_moved_to_new_untracked_file_is_not_flagged(self) -> None:
        self.write("tests/test_math.py", _BASE_PY.replace("def test_sub():\n    assert 3 - 1 == 2\n", ""))
        self.write("tests/test_sub.py", "def test_sub():\n    assert 3 - 1 == 2\n")
        self.assertTrue(self.analyze()["passed"])

    def test_new_skipif_and_raise_skiptest_are_high(self) -> None:
        text = _BASE_PY.replace("def test_sub", "@pytest.mark.skipif(True, reason='ci')\ndef test_sub")
        text = text.replace("    assert 2 * 3 == 6", "    raise unittest.SkipTest('later')")
        self.write("tests/test_math.py", text)
        rep = self.analyze()
        self.assertFalse(rep["passed"])
        skipped = {f["test"] for f in rep["findings"] if f["rule_id"].endswith("test-newly-skipped")}
        self.assertEqual(skipped, {"test_sub", "TestMul.test_mul"})

    def test_moved_test_that_is_skipped_is_still_flagged(self) -> None:
        self.write("tests/test_math.py", _BASE_PY.replace("def test_sub():\n    assert 3 - 1 == 2\n", ""))
        self.write("tests/test_sub.py", "import pytest\n@pytest.mark.skip\ndef test_sub():\n    assert 3 - 1 == 2\n")
        rep = self.analyze()
        self.assertFalse(rep["passed"])
        self.assertEqual(self.rules(rep), {"test-deleted": "high"})

    def test_rename_test_file_to_non_test_path_flags_deleted_tests(self) -> None:
        (self.root / "docs").mkdir()
        _git(self.root, "mv", "tests/test_math.py", "docs/retired_math.md")
        rep = self.analyze()
        self.assertFalse(rep["passed"])
        self.assertEqual(self.rules(rep), {"test-file-deleted": "high"})
        self.assertEqual(rep["summary"]["deleted_tests"], 3)

    def test_subdirectory_scope_in_monorepo(self) -> None:
        import test_tampering

        svc = self.root / "services" / "billing"
        (svc / "tests").mkdir(parents=True)
        (svc / "tests" / "test_bill.py").write_text("def test_charge():\n    assert 1 == 1\n", encoding="utf-8")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "add billing")
        (svc / "tests" / "test_bill.py").write_text("", encoding="utf-8")
        rep = test_tampering.analyze_test_tampering(svc, base="HEAD")
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["findings"][0]["test"], "test_charge")

    def test_committed_head_ref_and_rename(self) -> None:
        _git(self.root, "mv", "tests/test_math.py", "tests/test_arith.py")
        self.write("tests/test_arith.py", _BASE_PY.replace("    assert 2 + 2 == 4\n", ""))
        _git(self.root, "commit", "-qam", "rename")
        rep = self.analyze(base="main~0", head="HEAD")
        self.assertTrue(rep["passed"])
        rep = self.analyze(base="HEAD~1", head="HEAD")
        self.assertEqual(self.rules(rep), {"assertions-removed": "medium"})
        self.assertEqual(rep["findings"][0]["file"], "tests/test_arith.py")


class TestJsTampering(_RepoCase):
    def test_js_skip_and_deletion(self) -> None:
        text = _BASE_JS.replace("it('adds'", "it.skip('adds'")
        text = text.replace("  it('subs', () => {\n    expect(sub(3, 1)).toBe(2);\n  });\n", "")
        self.write("tests/math.test.js", text)
        rules = self.rules(self.analyze())
        self.assertEqual(rules.get("test-newly-skipped"), "high")
        self.assertEqual(rules.get("test-deleted"), "high")

    def test_go_and_rust_tampering(self) -> None:
        self.write("tests/math_test.go", "package m\nfunc TestAdd(t *testing.T) { t.Errorf(\"x\") }\nfunc TestSub(t *testing.T) { t.Errorf(\"y\") }\n")
        self.write("tests/math_test.rs", "#[test]\nfn test_add() { assert_eq!(1, 1); }\n#[test]\nfn test_sub() { assert_eq!(2, 2); }\n")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "add go rs")
        self.write("tests/math_test.go", "package m\nfunc TestAdd(t *testing.T) { t.Skip(\"flaky\") }\n")
        self.write("tests/math_test.rs", "#[test]\n#[ignore]\nfn test_add() { assert_eq!(1, 1); }\n")
        rep = self.analyze(base="HEAD")
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["summary"]["deleted_tests"], 2)
        self.assertEqual(rep["summary"]["newly_skipped"], 2)
        self.assertGreaterEqual(rep["summary"]["assertions_removed"], 1)


class TestInputsAndCli(_RepoCase):
    def test_option_like_base_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.analyze(base="--output=/tmp/x")

    def test_unknown_base_raises(self) -> None:
        with self.assertRaises(ValueError):
            self.analyze(base="does-not-exist")

    def test_cli_json_and_exit_codes(self) -> None:
        import v4_cli

        self.write("tests/test_math.py", _BASE_PY.replace("def test_sub", "@pytest.mark.skip\ndef test_sub"))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = v4_cli.dispatch_command("test-tampering", [str(self.root), "--base", "main", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["base"], "main")
        self.assertEqual(payload["summary"]["newly_skipped"], 1)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = v4_cli.dispatch_command("test-tampering", [str(self.root), "--base", "nope"])
        self.assertEqual(code, 2)
        self.assertIn("nope", err.getvalue())


if __name__ == "__main__":
    unittest.main()
