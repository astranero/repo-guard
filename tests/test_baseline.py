#!/usr/bin/env python3
"""Tests for SPEC §4 gating: general quality baseline + --diff scoping."""
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import baseline as bl  # noqa: E402
import ai_repo_cli as cli  # noqa: E402


F_COMPLEX = {"category": "complexity", "file": "a.py",
             "message": "Function 'messy' has cyclomatic complexity 15 (> 12)"}
F_WORSE = {"category": "complexity", "file": "a.py",
           "message": "Function 'messy' has cyclomatic complexity 40 (> 12)"}
F_SEC = {"category": "security", "file": "b.py", "message": "Dangerous use of 'eval()'"}


class TestFingerprint(unittest.TestCase):
    def test_stable_and_line_independent(self):
        a = dict(F_COMPLEX, line=10)
        b = dict(F_COMPLEX, line=999)
        self.assertEqual(bl.fingerprint(a), bl.fingerprint(b))

    def test_differs_by_category_file_message(self):
        self.assertNotEqual(bl.fingerprint(F_COMPLEX), bl.fingerprint(F_SEC))
        self.assertNotEqual(bl.fingerprint(F_COMPLEX),
                            bl.fingerprint(dict(F_COMPLEX, file="other.py")))

    def test_accepts_objects_not_just_dicts(self):
        class Obj:
            category, file, message = "complexity", "a.py", F_COMPLEX["message"]
        self.assertEqual(bl.fingerprint(Obj()), bl.fingerprint(F_COMPLEX))


class TestBaselineIO(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())

    def test_missing_baseline_is_empty(self):
        self.assertEqual(bl.load(self.root), set())

    def test_roundtrip_and_suppression(self):
        bl.write(self.root, [F_COMPLEX, F_SEC])
        sup = bl.load(self.root)
        self.assertEqual(len(sup), 2)
        self.assertEqual(bl.apply([F_COMPLEX, F_SEC], sup), [])

    def test_new_finding_survives_baseline(self):
        bl.write(self.root, [F_COMPLEX])
        remaining = bl.apply([F_COMPLEX, F_SEC], bl.load(self.root))
        self.assertEqual(remaining, [F_SEC])

    def test_worsened_finding_resurfaces(self):
        """A finding that gets WORSE must not stay silently suppressed."""
        bl.write(self.root, [F_COMPLEX])
        self.assertEqual(bl.apply([F_WORSE], bl.load(self.root)), [F_WORSE])

    def test_corrupt_baseline_is_ignored(self):
        p = bl.path_for(self.root)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{ not json")
        self.assertEqual(bl.load(self.root), set())


class TestCheckGating(unittest.TestCase):
    """End-to-end: baseline flips a failing project to passing, new debt re-fails."""

    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        (self.root / "a.py").write_text("def bad(x):\n    return eval(x)\n")
        (self.root / "test_a.py").write_text("def test_a():\n    assert True\n")

    def _check(self, extra=None):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.cmd_check([str(self.root), *(extra or [])])
        return rc, buf.getvalue()

    def test_baseline_flips_fail_to_pass(self):
        rc, _ = self._check()
        self.assertEqual(rc, 1, "eval() should fail before baselining")

        with redirect_stdout(io.StringIO()):
            self.assertEqual(cli.cmd_baseline([str(self.root)]), 0)

        rc, out = self._check()
        self.assertEqual(rc, 0, "baselined findings must not fail the gate")
        self.assertIn("Baselined", out)

    def test_new_debt_fails_past_baseline(self):
        with redirect_stdout(io.StringIO()):
            cli.cmd_baseline([str(self.root)])
        (self.root / "b.py").write_text("def worse(y):\n    return exec(y)\n")
        rc, out = self._check()
        self.assertEqual(rc, 1, "newly added violation must fail")
        self.assertIn("exec", out)

    def test_baseline_rejects_non_directory(self):
        f = self.root / "x.txt"
        f.write_text("hi")
        self.assertEqual(cli.cmd_baseline([str(f)]), 2)


class TestDiffScoping(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        def git(*a):
            subprocess.run(["git", *a], cwd=self.root, capture_output=True, check=True)
        try:
            git("init", "-q", ".")
            git("config", "user.email", "t@t")
            git("config", "user.name", "t")
            (self.root / "old.py").write_text("def old_bad(x):\n    return eval(x)\n")
            (self.root / "test_t.py").write_text("def test_t():\n    assert True\n")
            git("add", "-A"); git("commit", "-qm", "base")
            (self.root / "new.py").write_text("def new_bad(y):\n    return exec(y)\n")
            git("add", "-A"); git("commit", "-qm", "change")
        except Exception:
            self.skipTest("git unavailable")

    def test_diff_scopes_to_changed_files(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.cmd_check([str(self.root), "--diff", "HEAD~1..HEAD"])
        out = buf.getvalue()
        self.assertIn("new.py", out)          # changed file IS scanned
        self.assertNotIn("old.py", out)       # untouched file is NOT
        self.assertIn("Scope", out)

    def test_diff_without_range_errors(self):
        self.assertEqual(cli.cmd_check([str(self.root), "--diff"]), 2)


if __name__ == "__main__":
    unittest.main()
