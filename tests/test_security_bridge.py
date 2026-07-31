#!/usr/bin/env python3
"""Tests for the optional Semgrep security bridge (src/security_bridge.py).

These do NOT require semgrep to be installed — the subprocess path is a no-op
when semgrep is absent, and parsing/baseline logic is pure.
"""
import unittest
import tempfile
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "src"))
import security_bridge as sb  # noqa: E402


SAMPLE = {
    "results": [
        {
            "check_id": "python.lang.security.audit.dangerous-exec",
            "path": "app/main.py",
            "start": {"line": 42},
            "extra": {
                "severity": "ERROR",
                "message": "Detected use of exec()",
                "metadata": {"cwe": ["CWE-95: Improper Neutralization"]},
            },
        },
        {
            "check_id": "generic.secrets.hardcoded-token",
            "path": "app/config.py",
            "start": {"line": 7},
            "extra": {"severity": "WARNING", "message": "Hardcoded token"},
        },
    ],
    "errors": [],
}


class TestParse(unittest.TestCase):
    def test_parse_maps_fields_and_severity(self):
        findings = sb.parse_semgrep_json(SAMPLE)
        self.assertEqual(len(findings), 2)
        f0 = findings[0]
        self.assertEqual(f0.path, "app/main.py")
        self.assertEqual(f0.line, 42)
        self.assertEqual(f0.severity, "high")  # ERROR -> high
        self.assertEqual(findings[1].severity, "medium")  # WARNING -> medium
        self.assertIn("CWE-95: Improper Neutralization", f0.cwe)

    def test_parse_empty_and_garbage(self):
        self.assertEqual(sb.parse_semgrep_json({}), [])
        self.assertEqual(sb.parse_semgrep_json(None), [])
        self.assertEqual(sb.parse_semgrep_json({"results": []}), [])

    def test_fingerprint_stable_and_line_independent(self):
        a = sb.parse_semgrep_json(SAMPLE)[0]
        # Same rule/path/message but a different line → same fingerprint (code moved).
        b = sb.SecurityFinding(a.check_id, a.path, 999, a.severity, a.message, a.cwe)
        self.assertEqual(a.fingerprint(), b.fingerprint())


class TestBaseline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.findings = sb.parse_semgrep_json(SAMPLE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_write_then_suppress_all(self):
        sb.write_baseline(self.root, self.findings)
        self.assertTrue((self.root / sb.BASELINE_REL).exists())
        baseline = sb.load_baseline(self.root)
        self.assertEqual(len(baseline), 2)
        # Everything baselined → nothing surfaces.
        self.assertEqual(sb.apply_baseline(self.findings, baseline), [])

    def test_new_finding_surfaces_past_baseline(self):
        # Baseline only the first finding.
        sb.write_baseline(self.root, self.findings[:1])
        baseline = sb.load_baseline(self.root)
        remaining = sb.apply_baseline(self.findings, baseline)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0].path, "app/config.py")

    def test_missing_baseline_is_empty(self):
        self.assertEqual(sb.load_baseline(self.root), set())


class TestNoSemgrep(unittest.TestCase):
    def test_run_is_noop_when_absent(self):
        if sb.available():
            self.skipTest("semgrep is installed; no-op path not exercised")
        self.assertEqual(sb.run_semgrep(["."]), [])
        self.assertEqual(sb.scan(pathlib.Path(".")), [])


class _FakeBridge:
    """Stand-in for the security_bridge module so the merge path is tested
    without semgrep installed."""
    def __init__(self, findings, ok=True):
        self._findings = findings
        self._ok = ok

    def available(self):
        return self._ok

    def scan(self, root, paths=None):
        return self._findings


class TestMergeIntoSlopReport(unittest.TestCase):
    def setUp(self):
        import slop_detector as sd
        self.sd = sd

    def test_merge_adds_security_findings_and_rescores(self):
        sd = self.sd
        report = sd.SlopReport(project_name="x")
        report.files_analyzed = ["a.py", "b.py"]
        report.findings = []
        sd._rescore(report)  # baseline 100 with no findings
        self.assertEqual(report.score, 100.0)

        fake = _FakeBridge(sb.parse_semgrep_json(SAMPLE))
        ran = sd.merge_security_findings(report, pathlib.Path("."), ["a.py"], fake)
        self.assertTrue(ran)
        cats = [f.category for f in report.findings]
        self.assertEqual(cats.count("security"), 2)
        self.assertLess(report.score, 100.0)  # findings lowered the score
        self.assertEqual(report.metadata["high_severity"], 1)
        self.assertEqual(report.metadata["medium_severity"], 1)

    def test_merge_noop_when_bridge_unavailable(self):
        sd = self.sd
        report = sd.SlopReport(project_name="x")
        report.files_analyzed = ["a.py"]
        report.findings = []
        ran = sd.merge_security_findings(report, pathlib.Path("."), ["a.py"],
                                         _FakeBridge([], ok=False))
        self.assertFalse(ran)
        self.assertEqual(report.findings, [])


if __name__ == "__main__":
    unittest.main()
