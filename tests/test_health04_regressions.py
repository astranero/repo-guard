#!/usr/bin/env python3
"""Regression tests for HEALTH-04 audited defects in repo-guard.

Covers:
1. `cmd_check` never bypassing coverage, MI/TDR, threshold, or detector-error gates
   when `findings` is empty.
2. `ai-repo.sh ci` emitting a safe, packaged GitHub Actions workflow without
   CWE-78 `github.head_ref` shell injection or hardcoded local paths.
3. `slop_detector._rescore` receiving `root` for external repos and all detectors
   filtering disabled categories before computing health scores.
4. `taste_extractor` handling dotted Python imports, non-brace TS/C/C++ globs,
   and `CLAUDE.md -> AGENTS.md` symlinks without clobbering `AGENTS.md`.
5. Two-token CLI flag parsing (`--diff`, `--threshold`) in both `ai-repo.sh` and
   `ai_repo_cli.py`, and relative-path directory exclusions in `vendoring.py` and
   all file walkers when a repo lives under an ancestor like `build/` or `bin/`.
"""
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
sys.path.insert(0, str(SRC))

import ai_repo_cli as cli  # noqa: E402
import dep_graph  # noqa: E402
import drift_detector as dd  # noqa: E402
import metrics as metrics_mod  # noqa: E402
import slop_detector as sd  # noqa: E402
import structure_detector as st  # noqa: E402
import taste_extractor as tx  # noqa: E402
import vendoring  # noqa: E402


def _find_bash() -> str | None:
    """Return a real bash executable (Git Bash on Windows; never WSL System32 stub)."""
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")
    candidates: list[pathlib.Path] = []
    if git_exe:
        git_root = pathlib.Path(git_exe).resolve().parent.parent
        candidates.extend((git_root / "bin" / "bash.exe", git_root / "usr" / "bin" / "bash.exe"))
    candidates.extend((
        pathlib.Path(r"C:\Program Files\Git\bin\bash.exe"),
        pathlib.Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
    ))
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    found = shutil.which("bash")
    if found and "system32" not in found.lower() and "windowsapps" not in found.lower():
        return found
    return None


def _offline_env() -> dict:
    """Return an env without semgrep on PATH so subprocess CLI calls stay fast offline."""
    env = os.environ.copy()
    if os.name == "nt":
        py_dir = str(pathlib.Path(sys.executable).resolve().parent)
        parts = [
            p for p in env.get("PATH", "").split(os.pathsep)
            if p and not (pathlib.Path(p) / "semgrep.exe").exists()
            and not (pathlib.Path(p) / "opengrep.exe").exists()
        ]
        if py_dir not in parts:
            parts.insert(0, py_dir)
        env["PATH"] = os.pathsep.join(parts)
    else:
        env["PATH"] = "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _write_files(root: pathlib.Path, files: dict[str, str]) -> pathlib.Path:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return root


def _make_clean_ai_ready_repo(root: pathlib.Path) -> pathlib.Path:
    """Create a minimal project with zero quality/drift/structure findings."""
    _write_files(root, {
        "AGENTS.md": "# AGENTS.md — sample\n\nRun `pytest` to verify.\n",
        "README.md": "# sample\n",
        "src/app.py": (
            '"""Sample module."""\n\n\n'
            'def covered(value: int) -> int:\n'
            '    """Return doubled value."""\n'
            '    return value * 2\n\n\n'
            'def uncovered(value: int) -> int:\n'
            '    """Return tripled value."""\n'
            '    result = value * 3\n'
            '    result += 1\n'
            '    return result\n'
        ),
        "tests/test_app.py": (
            '"""Tests for sample module."""\n'
            'from src.app import covered\n\n\n'
            'def test_covered():\n'
            '    assert covered(2) == 4\n'
        ),
    })
    (root / ".ai").mkdir(exist_ok=True)
    (root / "CLAUDE.md").symlink_to("AGENTS.md")
    return root


def _run_module_main(mod, argv: list[str]) -> tuple[int, str, str]:
    old_argv = sys.argv
    sys.argv = [mod.__name__, *argv]
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    rc = 0
    try:
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            mod.main()
    except SystemExit as exc:
        rc = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        sys.argv = old_argv
    return rc, out_buf.getvalue(), err_buf.getvalue()


class TestCheckGateEnforcement(unittest.TestCase):
    """Issue 1: empty findings must never bypass coverage, MI/TDR, or crash gates."""

    def test_coverage_failure_exits_nonzero_with_zero_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_clean_ai_ready_repo(pathlib.Path(tmp))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.cmd_check([str(root), "--coverage", "--no-sca", "--no-security"])
            output = buf.getvalue()
            self.assertEqual(rc, 1, f"expected failure for low coverage; output:\n{output}")
            self.assertIn("BELOW", output)
            self.assertNotIn("No issues found.", output)

    def test_all_detectors_error_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_clean_ai_ready_repo(pathlib.Path(tmp))
            buf = io.StringIO()
            with mock.patch.object(cli, "_run_module_json", return_value={}):
                with redirect_stdout(buf):
                    rc = cli.cmd_check([str(root), "--no-sca", "--no-security"])
            output = buf.getvalue()
            self.assertEqual(rc, 1, f"expected failure when all detectors crash; output:\n{output}")
            self.assertIn("could not run", output)
            self.assertNotIn("No issues found.", output)

    def test_mi_and_tdr_failures_exit_nonzero_with_zero_findings(self):
        clean_rep = {"files_analyzed": ["src/app.py"], "findings": [], "score": 100.0,
                     "metadata": {"total_findings": 0}}
        cases = [
            (
                "mi_fail",
                {
                    "files": 1, "loc": 500, "code_lines": 500,
                    "maintainability_index": 5.0, "mi_band": "poor",
                    "worst_file": "src/app.py", "worst_file_mi": 5.0,
                    "technical_debt": {"ratio_percent": 0.0, "rating": "A"},
                },
            ),
            (
                "tdr_fail",
                {
                    "files": 1, "loc": 500, "code_lines": 500,
                    "maintainability_index": 30.0, "mi_band": "good",
                    "worst_file": "src/app.py", "worst_file_mi": 30.0,
                    "technical_debt": {"ratio_percent": 25.0, "rating": "D"},
                },
            ),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_clean_ai_ready_repo(pathlib.Path(tmp))
            for label, fake_agg in cases:
                with self.subTest(case=label):
                    buf = io.StringIO()
                    with (
                        mock.patch.object(cli, "_run_module_json", return_value=clean_rep),
                        mock.patch.object(metrics_mod, "project_metrics", return_value=fake_agg),
                    ):
                        with redirect_stdout(buf):
                            rc = cli.cmd_check([str(root), "--no-sca", "--no-security"])
                    self.assertEqual(rc, 1, f"{label} must fail even with zero findings")
                    self.assertNotIn("No issues found.", buf.getvalue())

    def test_baselined_low_score_passes_unless_other_gate_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_clean_ai_ready_repo(pathlib.Path(tmp))
            # Enough high-severity findings to push raw quality score well below 70.
            bad_lines = "\n".join(f"    x{i} = eval('1')" for i in range(6))
            (root / "src/app.py").write_text(
                '"""Bad module."""\n\n\n'
                'def covered(value: int) -> int:\n'
                '    """Return doubled value."""\n'
                '    return value * 2\n\n\n'
                'def bad_fn(a: int) -> int:\n'
                '    """Uses eval repeatedly."""\n'
                f'{bad_lines}\n'
                '    return a\n'
            )
            with redirect_stdout(io.StringIO()):
                self.assertEqual(cli.cmd_baseline([str(root)]), 0)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.cmd_check([str(root), "--no-sca", "--no-security"])
            self.assertEqual(rc, 0, f"fully baselined repo should pass; output:\n{buf.getvalue()}")
            self.assertIn("No issues found.", buf.getvalue())

            # A coverage gate failure must still fail even when all findings are baselined.
            import coverage_gate
            low_cov = {"ok": True, "percent": 50.0, "minimum": 80.0,
                       "passed": False, "suite_passed": True}
            buf_cov = io.StringIO()
            with mock.patch.object(coverage_gate, "check", return_value=low_cov):
                with redirect_stdout(buf_cov):
                    rc_cov = cli.cmd_check([str(root), "--coverage", "--no-sca", "--no-security"])
            self.assertEqual(rc_cov, 1)
            self.assertIn("BELOW 80.0%", buf_cov.getvalue())
            self.assertNotIn("No issues found.", buf_cov.getvalue())

    def test_threshold_flag_is_enforced_by_cmd_check(self):
        low_only = {
            "files_analyzed": ["src/app.py"],
            "findings": [{
                "severity": "low", "category": "docs",
                "message": "Missing docstrings", "file": "src/app.py", "line": 1,
            }],
            "score": 82.0,
            "metadata": {"total_findings": 1},
        }
        clean_other = {"files_analyzed": ["src/app.py"], "findings": [], "score": 100.0,
                       "metadata": {"total_findings": 0}}
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_clean_ai_ready_repo(pathlib.Path(tmp))
            side_effect = [low_only, clean_other, clean_other]
            with mock.patch.object(cli, "_run_module_json", side_effect=side_effect):
                with redirect_stdout(io.StringIO()):
                    rc_pass = cli.cmd_check([str(root), "--threshold", "80", "--no-sca", "--no-security"])
            self.assertEqual(rc_pass, 0)

            side_effect_fail = [low_only, clean_other, clean_other]
            with mock.patch.object(cli, "_run_module_json", side_effect=side_effect_fail):
                with redirect_stdout(io.StringIO()):
                    rc_fail = cli.cmd_check([str(root), "--threshold", "90", "--no-sca", "--no-security"])
            self.assertEqual(rc_fail, 1)


class TestCiWorkflowGeneration(unittest.TestCase):
    """Issue 2: `ai-repo ci` must emit a safe, packaged GitHub Actions workflow."""

    def test_cmd_ci_generates_safe_packaged_workflow(self):
        bash_exe = _find_bash()
        if not bash_exe:
            return
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [bash_exe, str(REPO_ROOT / "ai-repo.sh"), "ci", "--dir", tmp, "--threshold", "82"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_offline_env(), check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            wf = pathlib.Path(tmp) / ".github" / "workflows" / "slop-check.yml"
            self.assertTrue(wf.is_file())
            content = wf.read_text()

            # No CWE-78 head_ref interpolation, no local machine paths, no incomplete pip install.
            self.assertNotIn("head_ref", content)
            self.assertNotIn("SCRIPT_DIR", content)
            self.assertNotIn("/Users/", content)
            self.assertNotIn("pip install libcst", content)

            # Safe env passing + packaged CLI installation and invocation.
            self.assertIn("pip install repo-guard", content)
            self.assertIn("BASE_REF: ${{ github.base_ref }}", content)
            self.assertIn('THRESHOLD: "82"', content)
            self.assertIn('repo-guard check .', content)
            self.assertIn('--diff "origin/$BASE_REF...HEAD"', content)
            self.assertIn('--threshold "$THRESHOLD"', content)
            # Ensure no GitHub expression is interpolated inside the run command itself.
            run_block = content.split("run: |", 1)[1].split("uses: actions/github-script", 1)[0]
            self.assertNotIn("${{", run_block)

    def test_cmd_ci_rejects_non_numeric_threshold(self):
        bash_exe = _find_bash()
        if not bash_exe:
            return
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [bash_exe, str(REPO_ROOT / "ai-repo.sh"), "ci", "--dir", tmp,
                 "--threshold", "70; echo pwned"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_offline_env(), check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            wf = pathlib.Path(tmp) / ".github" / "workflows" / "slop-check.yml"
            self.assertFalse(wf.exists())

    def test_repo_template_workflow_matches_package_and_safe_env(self):
        wf = REPO_ROOT / ".github" / "workflows" / "slop-check.yml"
        content = wf.read_text()
        self.assertIn("pip install .", content)
        self.assertIn("BASE_REF: ${{ github.base_ref }}", content)
        self.assertIn("repo-guard check .", content)
        self.assertNotIn("head_ref", content)
        run_block = content.split("run: |", 1)[1].split("uses: actions/github-script", 1)[0]
        self.assertNotIn("${{", run_block)


class TestScoringRootAndDisabledRules(unittest.TestCase):
    """Issue 3: external repos must score identically to cwd, and disabled rules cost 0."""

    def test_external_repo_scores_identically_from_any_cwd(self):
        with tempfile.TemporaryDirectory() as proj_tmp, tempfile.TemporaryDirectory() as other_tmp:
            proj = pathlib.Path(proj_tmp)
            # ~1,500 lines with one eval() so KLOC=1.5 differs sharply from the 0.5 floor.
            filler = "\n".join(f"VALUE_{i} = {i}" for i in range(1500))
            (proj / "big.py").write_text(
                '"""Large module."""\n'
                f"{filler}\n\n"
                'def danger(code: str):\n'
                '    """Eval input."""\n'
                '    return eval(code)\n'
            )

            inside = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), str(proj),
                 "--no-security", "--json"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            outside = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), str(proj),
                 "--no-security", "--json"],
                cwd=other_tmp, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            inside_score = json.loads(inside.stdout)["score"]
            outside_score = json.loads(outside.stdout)["score"]
            self.assertEqual(inside_score, outside_score)
            # At the 0.5 KLOC floor (the old bug), 1 high finding scores ~74.0;
            # at ~1.5 KLOC it scores ~84.1.
            self.assertGreater(outside_score, 80.0)

    def test_disabled_categories_do_not_penalize_python_slop_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                ".ai/config.json": json.dumps({
                    "disabled": ["security", "docs", "types", "convention", "style", "dead_code"],
                }),
                "app.py": "import os\n\ndef bad(x):\n    return eval(x)\n",
            })
            report = sd.PythonSlopDetector(root, {}).analyze_files([root / "app.py"])
            self.assertEqual(report.findings, [])
            self.assertEqual(report.score, 100.0)

    def test_disabled_categories_do_not_penalize_universal_slop_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                ".ai/config.json": json.dumps({"disabled": ["security", "style", "convention"]}),
                "app.js": "function bad_fn(x) { return eval(x); }\n",
            })
            report = sd.UniversalSlopDetector(root).analyze_files([root / "app.js"])
            self.assertEqual(report.findings, [])
            self.assertEqual(report.score, 100.0)

    def test_disabled_categories_do_not_penalize_drift_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                ".ai/config.json": json.dumps({
                    "disabled": ["circular_dependency", "dead_code", "duplicate_code"],
                }),
                "a.py": "import b\n\ndef _unused_a():\n    return 1\n",
                "b.py": "import a\n\ndef _unused_b():\n    return 2\n",
            })
            report = dd.DriftDetector(root).analyze_files([root / "a.py", root / "b.py"])
            self.assertEqual(report.findings, [])
            self.assertEqual(report.score, 100.0)


class TestTasteExtractorFixes(unittest.TestCase):
    """Issue 4: dotted imports, TS/C/C++ globs, and CLAUDE.md symlink safety."""

    def test_dotted_imports_do_not_crash_python_visitor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sample = root / "test_dotted.py"
            sample.write_text(
                "import urllib.error\n"
                "import os.path\n"
                "import unittest.mock\n"
                "import custom_pkg.submod\n\n"
                "def test_ok():\n"
                "    assert True\n"
            )
            extractor = tx.PythonConventionExtractor(root)
            # Call _analyze_file directly (bypassing extract()'s try/except) so any
            # TypeError fails the test loudly.
            extractor._analyze_file(sample)
            self.assertEqual(extractor._stats["imports"]["stdlib"], 3)
            self.assertEqual(extractor._stats["imports"]["third_party"], 1)
            self.assertEqual(extractor._stats["test_patterns"]["unittest_usage"], 1)
            self.assertEqual(extractor._stats["test_patterns"]["mock_imports"], 1)

        # Also prove our own src/sca.py (which has `import urllib.error`) visits cleanly.
        sca_extractor = tx.PythonConventionExtractor(REPO_ROOT)
        sca_extractor._analyze_file(SRC / "sca.py")
        self.assertGreater(sca_extractor._stats["imports"]["stdlib"], 0)

    def test_universal_extractor_scans_only_matching_ts_c_cpp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "app.ts": "export function loadUser(): number { return 1; }\n",
                "view.tsx": "export function renderView(): number { return 2; }\n",
                "README.md": "# docs\n",
                "data.json": '{"k": 1}\n',
            })
            ts_profile = tx.UniversalConventionExtractor(root, "typescript").extract()
            self.assertEqual(ts_profile.metadata["files_analyzed"], 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "core.c": "int run(void) { return 0; }\n",
                "core.h": "int run(void);\n",
                "README.md": "# docs\n",
            })
            c_profile = tx.UniversalConventionExtractor(root, "c").extract()
            self.assertEqual(c_profile.metadata["files_analyzed"], 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "engine.cpp": "int run() { return 0; }\n",
                "engine.hpp": "int run();\n",
                "notes.txt": "ignored\n",
            })
            cpp_profile = tx.UniversalConventionExtractor(root, "cpp").extract()
            self.assertEqual(cpp_profile.metadata["files_analyzed"], 2)

    def test_main_does_not_clobber_agents_md_through_claude_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "app.py": "def compute_total(x: int) -> int:\n    return x + 1\n",
                "AGENTS.md": "# AGENTS.md — initial\n",
            })
            claude = root / "CLAUDE.md"
            claude.symlink_to("AGENTS.md")

            rc, _out, _err = _run_module_main(tx, [str(root), "--format", "all"])
            self.assertEqual(rc, 0)
            self.assertTrue(claude.is_symlink(), "CLAUDE.md must remain a symlink")
            self.assertEqual(claude.readlink().name, "AGENTS.md")
            self.assertTrue((root / "AGENTS.md").read_text().startswith("# AGENTS.md"))

            # Running `--format claude` must also leave AGENTS.md intact and not overwrite it.
            rc2, _out2, _err2 = _run_module_main(tx, [str(root), "--format", "claude"])
            self.assertEqual(rc2, 0)
            self.assertTrue(claude.is_symlink())
            self.assertTrue((root / "AGENTS.md").read_text().startswith("# AGENTS.md"))


class TestCliParsingAndRelativeWalkers(unittest.TestCase):
    """Issue 5: two-token CLI flag parsing and relative-path exclusion checks."""

    def _make_git_repo(self, root: pathlib.Path) -> None:
        def git(*args: str) -> None:
            subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)

        git("init", "-q", ".")
        git("config", "user.email", "test@example.com")
        git("config", "user.name", "Test")
        _write_files(root, {
            "old.py": '"""Old."""\n\n\ndef old_bad(x):\n    return eval(x)\n',
            "test_t.py": "def test_t():\n    assert True\n",
        })
        git("add", "-A")
        git("commit", "-qm", "base")
        (root / "new.py").write_text('"""New."""\n\n\ndef new_good(x: int) -> int:\n    """Add."""\n    return x + 1\n')
        git("add", "-A")
        git("commit", "-qm", "change")

    def test_shell_and_python_cli_parse_diff_and_threshold_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            try:
                self._make_git_repo(root)
            except Exception:
                self.skipTest("git unavailable")

            bash_exe = _find_bash()
            if bash_exe:
                # `ai-repo.sh check . --diff ...` previously overwrote `dir` with the diff range.
                sh_proc = subprocess.run(
                    [bash_exe, str(REPO_ROOT / "ai-repo.sh"), "check", ".",
                     "--diff", "HEAD~1..HEAD", "--threshold", "70", "--no-sca", "--no-security"],
                    cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
                )
                self.assertNotEqual(sh_proc.returncode, 2, sh_proc.stderr)
                self.assertIn("Scope", sh_proc.stdout)
                self.assertNotIn("old.py", sh_proc.stdout)

            # `ai_repo_cli.py check --diff ...` (omitting `.`) previously used range as path.
            py_proc = subprocess.run(
                [sys.executable, str(SRC / "ai_repo_cli.py"), "check",
                 "--diff", "HEAD~1..HEAD", "--threshold", "70", "--no-sca", "--no-security"],
                cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            self.assertNotEqual(py_proc.returncode, 2, py_proc.stderr)
            self.assertIn("Scope", py_proc.stdout)
            self.assertNotIn("old.py", py_proc.stdout)

    def test_repo_housed_under_build_or_bin_ancestor_is_fully_scanned(self):
        for ancestor in ("build", "bin"):
            with self.subTest(ancestor=ancestor), tempfile.TemporaryDirectory() as tmp:
                proj = pathlib.Path(tmp) / ancestor / "myproj"
                _write_files(proj, {
                    "pyproject.toml": '[project]\nname = "myproj"\n',
                    "AGENTS.md": "# AGENTS.md\n",
                    "README.md": "# myproj\n",
                    "src/a.py": (
                        '"""Module A."""\n'
                        'import b\n\n\n'
                        'def _unused_helper() -> int:\n'
                        '    return 1\n\n\n'
                        'def run_a(x: str):\n'
                        '    """Run."""\n'
                        '    return eval(x)\n'
                    ),
                    "src/b.py": (
                        '"""Module B."""\n'
                        'import a\n\n\n'
                        'def run_b(x: int) -> int:\n'
                        '    """Run."""\n'
                        '    return x + 1\n'
                    ),
                    "tests/test_a.py": "def test_a():\n    assert True\n",
                    "build/generated.py": "def dup():\n    return 0\n",
                })
                (proj / ".ai").mkdir()
                (proj / "CLAUDE.md").symlink_to("AGENTS.md")

                # 1. vendoring.classify includes repo code, still excludes inner build/.
                self.assertEqual(vendoring.classify(proj / "src/a.py", proj), (True, None))
                self.assertEqual(vendoring.classify(proj / "build/generated.py", proj),
                                 (False, "build output"))

                # 2. dep_graph finds the cycle inside src/ and ignores inner build/.
                edges, graph_files = dep_graph.build_graph(proj)
                self.assertIn("src/a.py", graph_files)
                self.assertNotIn("build/generated.py", graph_files)
                self.assertTrue(dep_graph.find_cycles(edges))

                # 3. metrics measures the repo's own files.
                agg = metrics_mod.project_metrics(proj)
                self.assertEqual(agg.get("files"), 2)

                # 4. structure_detector discovers source & test files (no false "untested").
                st_findings = st.analyze_structure(proj)
                self.assertFalse(any(f.category == "testing" for f in st_findings))

                # 5. slop_detector CLI discovers src/a.py and flags eval().
                _rc, sd_out, _err = _run_module_main(sd, [str(proj), "--json", "--no-security"])
                sd_data = json.loads(sd_out)
                self.assertIn("src/a.py", sd_data["files_analyzed"])
                self.assertNotIn("build/generated.py", sd_data["files_analyzed"])
                self.assertTrue(any(f["category"] == "security" for f in sd_data["findings"]))

                # 6. drift_detector CLI discovers src/a.py and flags cycle + dead_code.
                _rc, dd_out, _err = _run_module_main(dd, [str(proj), "--json"])
                dd_data = json.loads(dd_out)
                self.assertIn("src/a.py", dd_data["files_analyzed"])
                cats = {f["category"] for f in dd_data["findings"]}
                self.assertIn("circular_dependency", cats)
                self.assertIn("dead_code", cats)

                # 7. taste_extractor discovers Python files and ignores inner build/.
                prof = tx.PythonConventionExtractor(proj).extract()
                self.assertEqual(prof.metadata.get("files_analyzed"), 3)


if __name__ == "__main__":
    unittest.main()
