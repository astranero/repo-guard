#!/usr/bin/env python3
"""Second round of survivor-targeted tests (held-out seed 31337).

Same discipline as `test_mutation_kills.py`: each test names the mutant it
kills and asserts an exact outcome. Two survivors from that run are NOT here —
`metrics.py:58` and `taste_extractor.py:917` are proven equivalent and recorded
in the harness's EQUIVALENT table with their proofs.
"""
import inspect
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import drift_detector as dd  # noqa: E402
import sca  # noqa: E402
import security_bridge  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class TestSemgrepAutoUpdateStaysOff(unittest.TestCase):
    """Kills security_bridge.py:156 and :188 [False->True].

    Not a cosmetic default. When auto-update ran on every scan it shelled out to
    a package install before any analysis, and a scan appeared to hang until the
    user interrupted it. The default must stay off; opting in is the caller's
    choice.
    """

    def test_run_semgrep_does_not_auto_update_by_default(self):
        self.assertIs(
            inspect.signature(security_bridge.run_semgrep).parameters['auto_update'].default,
            False)

    def test_scan_does_not_auto_update_by_default(self):
        self.assertIs(
            inspect.signature(security_bridge.scan).parameters['auto_update'].default,
            False)

    def test_scan_does_not_invoke_the_updater_on_a_default_call(self):
        called = []
        orig_update, orig_run = security_bridge.update_semgrep, security_bridge.run_semgrep
        security_bridge.update_semgrep = lambda *a, **k: called.append(1)
        security_bridge.run_semgrep = lambda paths, **kw: []
        try:
            security_bridge.scan(mkproj({"a.py": "x = 1\n"}), use_baseline=False)
        finally:
            security_bridge.update_semgrep, security_bridge.run_semgrep = orig_update, orig_run
        self.assertEqual(called, [], "a default scan must not shell out to an installer")


class TestSelfComparisonInCloneDetection(unittest.TestCase):
    """Kills drift_detector.py:479 [add->sub].

    `range(i + 1, ...)` becomes `range(i - 1, ...)`, so the inner loop starts at
    j = -1 and reaches j = i — comparing every function with ITSELF. Jaccard of a
    set with itself is 1.0, so the tool reports "Function 'beta' is 100% similar
    to 'beta'": a fabricated finding on completely clean code.

    Both functions must clear `min_lines` (4) and land in the same size bucket,
    or the loop is never entered and the mutant survives untouched.
    """

    DISSIMILAR = '''
def alpha(a, b):
    total = 0
    for i in range(a):
        total += i * b
        total -= 1
    return total


def beta(text):
    words = text.split(",")
    joined = "-".join(words)
    trimmed = joined.strip()
    return trimmed.upper()
'''

    def test_two_dissimilar_functions_produce_no_similarity_finding(self):
        root = mkproj({"m.py": self.DISSIMILAR})
        det = dd.DriftDetector(root)
        rep = det.analyze_files([root / "m.py"])
        self.assertEqual(len(det._functions), 2,
                         "both functions must qualify or the loop is never entered")
        self.assertEqual([f.message for f in rep.findings
                          if f.category == "similar_code"], [])

    def test_a_function_is_never_reported_as_similar_to_itself(self):
        root = mkproj({"m.py": self.DISSIMILAR})
        rep = dd.DriftDetector(root).analyze_files([root / "m.py"])
        for f in rep.findings:
            self.assertNotIn("similar to 'alpha'", f.message)
            self.assertNotIn("similar to 'beta'", f.message)

    def test_genuinely_similar_functions_are_still_reported(self):
        """The guard against self-comparison must not disable real detection."""
        code = '''
def compute_alpha(values, factor):
    total = 0
    for item in values:
        total += item * factor
    return total


def compute_beta(numbers, weight):
    total = 0
    for entry in numbers:
        total += entry * weight
    return total
'''
        root = mkproj({"m.py": code})
        rep = dd.DriftDetector(root).analyze_files([root / "m.py"])
        self.assertTrue([f for f in rep.findings
                         if f.category in ("similar_code", "duplicate_code")])


class TestLockfileEntriesNeedBothFields(unittest.TestCase):
    """Kills sca.py:71 [and->or].

    `if name and ver` becomes `or`, so a package-lock v2 root entry — which has
    a name but no version — is queried against OSV with version None. Garbage
    into the vulnerability lookup.
    """

    def test_entry_without_a_version_is_skipped(self):
        root = mkproj({"package-lock.json": json.dumps({"packages": {
            "": {"name": "root-pkg"},                       # root: no version
            "node_modules/left-pad": {"version": "1.3.0"},
        }})})
        self.assertEqual(sca.parse_manifests(root)["deps"],
                         [("npm", "left-pad", "1.3.0")])

    def test_entry_without_a_name_is_skipped(self):
        root = mkproj({"package-lock.json": json.dumps({"packages": {
            "": {"version": "1.0.0"},                       # root: no name
            "node_modules/ky": {"version": "1.2.0"},
        }})})
        self.assertEqual(sca.parse_manifests(root)["deps"],
                         [("npm", "ky", "1.2.0")])

    def test_complete_entries_are_all_kept(self):
        root = mkproj({"package-lock.json": json.dumps({"packages": {
            "node_modules/a": {"version": "1.0.0"},
            "node_modules/b": {"version": "2.0.0"},
        }})})
        self.assertEqual(sorted(sca.parse_manifests(root)["deps"]),
                         [("npm", "a", "1.0.0"), ("npm", "b", "2.0.0")])


class TestVulnerabilityDetailUrl(unittest.TestCase):
    """Kills sca.py:198 [add->sub].

    `OSV_VULN_URL + ids[0]` becomes `-`, which raises TypeError on two strings.
    The surrounding `except Exception` swallows it and severity silently falls
    back to "medium" — a HIGH advisory would be under-reported as MEDIUM. The
    network call is replaced so the test is offline and deterministic; what
    matters is that the URL is built correctly and the severity survives.
    """

    class _FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def read(self):
            return json.dumps(self._payload).encode()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def test_high_severity_is_reported_not_downgraded(self):
        seen = {}
        payload = {"database_specific": {"severity": "CRITICAL"}}

        def fake_urlopen(url, timeout=None):
            seen["url"] = url
            return self._FakeResponse(payload)

        orig_query, orig_open = sca.query_osv, sca.urllib.request.urlopen
        sca.query_osv = lambda deps: ([{"vulns": [{"id": "GHSA-xxxx"}]}], None)
        sca.urllib.request.urlopen = fake_urlopen
        try:
            out = sca.scan(mkproj({"requirements.txt": "requests==2.32.3\n"}))
        finally:
            sca.query_osv, sca.urllib.request.urlopen = orig_query, orig_open

        self.assertEqual(seen["url"], sca.OSV_VULN_URL + "GHSA-xxxx")
        self.assertEqual(len(out["vulnerable"]), 1)
        self.assertEqual(out["vulnerable"][0]["severity"], "high")


class TestLanguageDetectionIgnoresExcludedDirs(unittest.TestCase):
    """Kills taste_extractor.py:816 [drop-not].

    Dropping the `not` inverts the filter: only files inside `.venv`, `build`,
    `node_modules` … are kept. A TypeScript project carrying a Python
    virtualenv is then analysed as Python.

    A JS-only fixture would NOT catch this — with no `.ts`/`.rs`/`.go` present
    the language falls back to "python" anyway, so both versions agree. The
    `.ts` file is what makes the two outcomes differ.
    """

    def _language(self, files):
        root = mkproj(files)
        proc = subprocess.run(
            [sys.executable, str(SRC / "taste_extractor.py"), str(root), "--format", "json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)["language"]

    def test_python_inside_a_virtualenv_does_not_make_it_a_python_project(self):
        self.assertEqual(self._language({
            "app.ts": "const a: number = 1;\n",
            ".venv/lib/helper.py": "def helper():\n    return 1\n",
        }), "typescript")

    def test_python_inside_node_modules_is_ignored_too(self):
        self.assertEqual(self._language({
            "app.ts": "const a: number = 1;\n",
            "node_modules/pkg/setup.py": "x = 1\n",
        }), "typescript")

    def test_real_python_at_the_root_still_wins(self):
        self.assertEqual(self._language({
            "app.ts": "const a: number = 1;\n",
            "main.py": "def main():\n    return 1\n",
        }), "python")


class TestSemicolonCounters(unittest.TestCase):
    """Kills taste_extractor.py:133 and :134 [add->sub].

    Both counters feed `semi_ratio = semicolons / total_statements`, which picks
    between the two opposite TypeScript conventions. Negating either flips the
    verdict, so the tool would advise "omit semicolons" to a project that uses
    them everywhere.
    """

    def _syntax(self, files):
        root = mkproj(files)
        proc = subprocess.run(
            [sys.executable, str(SRC / "taste_extractor.py"), str(root), "--format", "json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        convs = json.loads(proc.stdout)["conventions"]
        return [c for c in convs if c["category"] == "syntax"]

    def test_semicolon_heavy_file_recommends_semicolons(self):
        got = self._syntax({"x.ts": "const a = 1;\nconst b = 2;\nlet c = 3;\n"})
        self.assertEqual(len(got), 1)
        self.assertIn("Use semicolons", got[0]["pattern"])
        self.assertEqual(got[0]["evidence"], "3 semicolons found in 3 statements")
        self.assertEqual(got[0]["confidence"], 1.0)

    def test_semicolon_free_file_recommends_omitting_them(self):
        got = self._syntax({"x.ts": "const a = 1\nconst b = 2\nlet c = 3\n"})
        self.assertEqual(len(got), 1)
        self.assertIn("Omit semicolons", got[0]["pattern"])
        self.assertEqual(got[0]["evidence"], "Only 0 semicolons in 3 statements")

    def test_ratio_of_exactly_one_half_is_not_a_semicolon_project(self):
        """`semi_ratio > 0.5` — a dead tie takes the "omit" branch."""
        got = self._syntax({"x.ts": "const a = 1;\nconst b = 2\nlet c = 3;\nlet d = 4\n"})
        self.assertEqual(len(got), 1)
        self.assertIn("Omit semicolons", got[0]["pattern"])
        self.assertEqual(got[0]["evidence"], "Only 2 semicolons in 4 statements")
        self.assertEqual(got[0]["confidence"], 0.5)

    def test_just_over_half_flips_to_recommending_semicolons(self):
        got = self._syntax({"x.ts": "const a = 1;\nconst b = 2;\nlet c = 3;\nlet d = 4\n"})
        self.assertIn("Use semicolons", got[0]["pattern"])
        self.assertEqual(got[0]["evidence"], "3 semicolons found in 4 statements")


class TestMetricGatesDefaultToPassing(unittest.TestCase):
    """Kills ai_repo_cli.py:198 [False->True].

    `mi_fail = tdr_fail = False` initialises the gate flags. Flipped to True,
    any project whose metrics are skipped — diff mode, or a project too small to
    be statistically meaningful — fails the gate having never been measured.
    Failing closed on a metric you did not compute is not caution, it is noise.
    """

    # A project small enough that metrics are advisory-only, but complete
    # enough that nothing ELSE fails — otherwise the exit code proves nothing
    # about the metric gate.
    CLEAN = {
        "main.py": ('"""Entry point."""\n\n\ndef main() -> int:\n'
                    '    """Run."""\n    return 0\n'),
        "test_main.py": ('"""Tests."""\nimport main\n\n\n'
                         'def test_main() -> None:\n'
                         '    """Check."""\n    assert main.main() == 0\n'),
        "AGENTS.md": "# Agents\n\nContext for AI agents.\n",
        "README.md": "# Demo\n\nEntry point.\n",
        ".ai/rules/conventions.md": "# Conventions\n\nsnake_case.\n",
    }

    def test_a_clean_project_passes_the_check(self):
        proc = subprocess.run(
            [sys.executable, str(SRC / "ai_repo_cli.py"), "check", str(mkproj(self.CLEAN))],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0,
                         f"stdout={proc.stdout[-2500:]}\nstderr={proc.stderr[-1000:]}")

    def test_diff_mode_does_not_gate_on_unmeasured_metrics(self):
        """The path where the initial value actually survives.

        In `--diff` mode `agg` is empty by design — MI and TDR are whole-project
        numbers that cannot be scoped to a changed-file subset. So the gate flags
        keep whatever they were initialised to. Initialised to True, every diff
        run fails on metrics that were never computed.
        """
        root = mkproj(self.CLEAN)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.t",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t.t"}
        def git(*args):
            subprocess.run(["git", *args], cwd=root, env=env,
                           capture_output=True, check=True)
        git("init", "-q", ".")
        git("add", "-A")
        git("commit", "-qm", "init")
        (root / "main.py").write_text('"""Entry point."""\n\n\ndef main() -> int:\n'
                                      '    """Run."""\n    return 1\n', encoding="utf-8")
        git("add", "-A")
        git("commit", "-qm", "change")

        proc = subprocess.run(
            [sys.executable, str(SRC / "ai_repo_cli.py"), "check", str(root),
             "--diff", "HEAD~1..HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0,
                         f"stdout={proc.stdout[-2000:]}\nstderr={proc.stderr[-1000:]}")
        self.assertIn("changed files in HEAD~1..HEAD", proc.stdout)

    def test_metrics_are_advisory_below_the_size_threshold(self):
        """Too small to be statistically meaningful → report, never gate."""
        proc = subprocess.run(
            [sys.executable, str(SRC / "ai_repo_cli.py"), "check", str(mkproj(self.CLEAN))],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertIn("advisory only", proc.stdout)


if __name__ == "__main__":
    unittest.main()
