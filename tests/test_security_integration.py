#!/usr/bin/env python3
"""Semgrep integration defects found by installing semgrep and running it.

Every one of these was invisible while semgrep was absent: the bridge had only
ever been exercised through an injected fake, so the real subprocess's output
conventions were never tested against. The tests use a stub finding rather than
requiring semgrep, so they run either way.
"""
import inspect
import os
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import security_bridge  # noqa: E402
import slop_detector as sd  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp()).resolve()
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class _Bridge:
    """Stand-in for security_bridge yielding a fixed finding set."""

    def __init__(self, findings):
        self._findings = findings

    def available(self):
        return True

    def scan(self, root, paths=None):
        return self._findings


def sf(path, line, severity="medium", check_id="rules.eval-detected",
       message="Detected the use of eval().", cwe=None):
    return security_bridge.SecurityFinding(
        check_id=check_id, path=str(path), line=line,
        severity=severity, message=message, cwe=cwe or [])


class TestSemgrepPathsAreRelative(unittest.TestCase):
    """Semgrep echoes back the path it was handed, which is absolute.

    Built-in findings are relative to the project root, so a merged report mixed
    `vuln.py:9` with `/private/var/folders/.../vuln.py:5` — unusable in CI, and
    it breaks any grouping or deduplication keyed on file.
    """

    def test_absolute_semgrep_path_is_made_relative(self):
        root = mkproj({"pkg/vuln.py": "x = 1\n"})
        report = sd.SlopReport(project_name="t")
        sd.merge_security_findings(
            report, root, None, _Bridge([sf(root / "pkg/vuln.py", 5)]))
        self.assertEqual([f.file for f in report.findings], ["pkg/vuln.py"])

    def test_path_outside_the_root_is_left_alone(self):
        """Better an absolute path than a misleading relative one."""
        root = mkproj({"a.py": "x = 1\n"})
        other = mkproj({"b.py": "y = 2\n"}) / "b.py"
        report = sd.SlopReport(project_name="t")
        sd.merge_security_findings(report, root, None, _Bridge([sf(other, 3)]))
        self.assertEqual([f.file for f in report.findings], [str(other)])

    def test_relative_path_is_preserved(self):
        root = mkproj({"a.py": "x = 1\n"})
        report = sd.SlopReport(project_name="t")
        sd.merge_security_findings(report, root, None, _Bridge([sf("a.py", 2)]))
        self.assertEqual([f.file for f in report.findings], ["a.py"])


class TestOverlappingFindingsAreDeduplicated(unittest.TestCase):
    """The built-in dangerous-call checks are a FALLBACK for when semgrep is
    absent. With semgrep installed, one `eval()` was reported twice — as
    "Dangerous use of 'eval()'" and "Detected the use of eval()" — and the score
    was penalised twice for a single defect.
    """

    def _report_with_builtin(self, root, file="v.py", line=2, severity="high"):
        report = sd.SlopReport(project_name="t")
        report.findings.append(sd.SlopFinding(
            severity=severity, category="security",
            message="Dangerous use of 'eval()' — risk of code injection",
            file=file, line=line, confidence=0.9))
        return report

    def test_same_line_yields_one_finding(self):
        root = mkproj({"v.py": "x = 1\n"})
        report = self._report_with_builtin(root)
        sd.merge_security_findings(
            report, root, None, _Bridge([sf(root / "v.py", 2)]))
        security = [f for f in report.findings if f.category == "security"]
        self.assertEqual(len(security), 1)
        self.assertIn("semgrep:", security[0].message)

    def test_the_stronger_severity_is_carried_over(self):
        """semgrep rates `eval` medium where the built-in rates it high; a
        security gate must not weaken silently when semgrep is installed."""
        root = mkproj({"v.py": "x = 1\n"})
        report = self._report_with_builtin(root, severity="high")
        sd.merge_security_findings(
            report, root, None, _Bridge([sf(root / "v.py", 2, severity="medium")]))
        self.assertEqual(
            [f.severity for f in report.findings if f.category == "security"], ["high"])

    def test_semgrep_severity_wins_when_it_is_the_stronger(self):
        root = mkproj({"v.py": "x = 1\n"})
        report = self._report_with_builtin(root, severity="low")
        sd.merge_security_findings(
            report, root, None, _Bridge([sf(root / "v.py", 2, severity="high")]))
        self.assertEqual(
            [f.severity for f in report.findings if f.category == "security"], ["high"])

    def test_a_builtin_finding_on_an_unflagged_line_survives(self):
        """semgrep does not cover everything — hardcoded secrets, for one."""
        root = mkproj({"v.py": "x = 1\n"})
        report = self._report_with_builtin(root, line=99)
        sd.merge_security_findings(
            report, root, None, _Bridge([sf(root / "v.py", 2)]))
        lines = sorted(f.line for f in report.findings if f.category == "security")
        self.assertEqual(lines, [2, 99])

    def test_non_security_findings_are_never_dropped(self):
        root = mkproj({"v.py": "x = 1\n"})
        report = self._report_with_builtin(root)
        report.findings.append(sd.SlopFinding(
            severity="low", category="style", message="long line",
            file="v.py", line=2, confidence=0.5))
        sd.merge_security_findings(
            report, root, None, _Bridge([sf(root / "v.py", 2)]))
        self.assertEqual(
            [f.category for f in report.findings].count("style"), 1)


class TestUpdaterWorksOutsideAVirtualenv(unittest.TestCase):
    """`uv pip install` REQUIRES an active virtualenv and exits with "No virtual
    environment found" otherwise — the common case for a CLI run from a plain
    shell. The failure was swallowed as non-fatal, so the uv path silently never
    upgraded anything.
    """

    def test_venv_free_environment_does_not_use_uv_pip(self):
        seen = []
        orig_run, orig_which = security_bridge.subprocess.run, security_bridge.shutil.which
        security_bridge.shutil.which = _which
        security_bridge.subprocess.run = lambda cmd, **kw: seen.append(cmd) or _Ok()
        saved = os.environ.pop("VIRTUAL_ENV", None)
        try:
            security_bridge.update_semgrep(pathlib.Path(tempfile.mkdtemp()), force=True)
        finally:
            security_bridge.subprocess.run, security_bridge.shutil.which = orig_run, orig_which
            if saved is not None:
                os.environ["VIRTUAL_ENV"] = saved
        self.assertTrue(seen, "an install command must be attempted")
        self.assertNotIn(["uv", "pip", "install", "-U", "--quiet", "semgrep"], seen)
        self.assertEqual(seen[0][:3], ["uv", "tool", "install"])

    def test_inside_a_virtualenv_uv_pip_is_tried_first(self):
        seen = []
        orig_run, orig_which = security_bridge.subprocess.run, security_bridge.shutil.which
        security_bridge.shutil.which = _which
        security_bridge.subprocess.run = lambda cmd, **kw: seen.append(cmd) or _Ok()
        os.environ["VIRTUAL_ENV"] = "/tmp/venv"
        try:
            security_bridge.update_semgrep(pathlib.Path(tempfile.mkdtemp()), force=True)
        finally:
            security_bridge.subprocess.run, security_bridge.shutil.which = orig_run, orig_which
            os.environ.pop("VIRTUAL_ENV", None)
        self.assertEqual(seen[0][:3], ["uv", "pip", "install"])

    def test_a_failing_command_falls_through_to_the_next(self):
        seen = []
        orig_run, orig_which = security_bridge.subprocess.run, security_bridge.shutil.which
        security_bridge.shutil.which = _which

        def run(cmd, **kw):
            seen.append(cmd)
            return _Ok() if cmd[0] != "uv" else _Fail()

        security_bridge.subprocess.run = run
        saved = os.environ.pop("VIRTUAL_ENV", None)
        try:
            ok = security_bridge.update_semgrep(
                pathlib.Path(tempfile.mkdtemp()), force=True)
        finally:
            security_bridge.subprocess.run, security_bridge.shutil.which = orig_run, orig_which
            if saved is not None:
                os.environ["VIRTUAL_ENV"] = saved
        self.assertTrue(ok)
        self.assertEqual(len(seen), 2, "uv failing must fall through to pip")
        self.assertIn("pip", seen[-1])

    def test_auto_update_is_still_off_by_default(self):
        self.assertIs(
            inspect.signature(security_bridge.run_semgrep).parameters['auto_update'].default,
            False)


def _which(name):
    """Pretend both `uv` and `semgrep` are installed.

    `update_semgrep` returns early at `if not available()`, and `available()`
    also goes through `shutil.which` — stubbing only `uv` made the function exit
    before attempting any install at all.
    """
    return f"/usr/bin/{name}" if name in ("uv", "semgrep") else None


class _Ok:
    returncode = 0
    stdout = b""
    stderr = b""


class _Fail:
    returncode = 1
    stdout = b""
    stderr = b"No virtual environment found"


if __name__ == "__main__":
    unittest.main()
