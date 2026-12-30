#!/usr/bin/env python3
"""Regression tests for POLISH-08 bug fixes and complexity refactors in repo-guard.

Covers:
1. Relative and external `--baseline` path handling in `slop_detector.py` (no ValueError).
2. CVSS v2/v3 base-score and explicit-severity classification in `sca.py` (no `/AV:N/` false highs).
3. Consistent POSIX `.as_posix()` module/graph keys and Windows-path normalization in `dep_graph.py`.
4. Canonical resolved target validation in `taste_extractor._write_output_file`.
5. Complexity/length decomposition of `ai-repo.sh:_write_ci_workflow` and `ai_repo_cli.py:cmd_check`.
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
from contextlib import redirect_stdout
from pathlib import PureWindowsPath
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
sys.path.insert(0, str(SRC))

import ai_repo_cli as cli  # noqa: E402
import dep_graph  # noqa: E402
import sca  # noqa: E402
import slop_detector as sd  # noqa: E402
import taste_extractor as tx  # noqa: E402
import ts_engine  # noqa: E402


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


def _offline_env() -> dict[str, str]:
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


class TestSlopBaselinePathResolution(unittest.TestCase):
    """Goal 1: relative and external `--baseline` paths must never raise ValueError."""

    TASTE_MD = (
        "# Taste Profile\n\n"
        "## Naming\n\n"
        "- Use snake_case for function names. Confidence: 0.95\n"
    )
    SAMPLE_PY = (
        '"""Sample module."""\n\n\n'
        'def badCamelName(value: int) -> int:\n'
        '    """Return incremented value."""\n'
        '    return value + 1\n'
    )

    def test_relative_baseline_inside_project_loads_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _write_files(pathlib.Path(tmp), {
                ".ai/taste.md": self.TASTE_MD,
                "app.py": self.SAMPLE_PY,
            })
            proc = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), ".",
                 "--baseline", ".ai/taste.md", "--json", "--no-security"],
                cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            self.assertNotIn("ValueError", proc.stderr)
            self.assertIn("Loaded taste profile from .ai/taste.md", proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(
                any("camelCase" in f["message"] for f in data["findings"]),
                f"expected loaded taste profile to flag camelCase; got {data['findings']}",
            )

    def test_relative_baseline_resolves_against_project_root_from_other_cwd(self):
        with tempfile.TemporaryDirectory() as proj_tmp, tempfile.TemporaryDirectory() as other_tmp:
            root = _write_files(pathlib.Path(proj_tmp), {
                "custom/taste.md": self.TASTE_MD,
                "app.py": self.SAMPLE_PY,
            })
            proc = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), str(root),
                 "--baseline", "custom/taste.md", "--json", "--no-security"],
                cwd=other_tmp, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            self.assertNotIn("ValueError", proc.stderr)
            self.assertIn("Loaded taste profile from custom/taste.md", proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(any("camelCase" in f["message"] for f in data["findings"]))

    def test_external_baseline_outside_project_root_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            proj = _write_files(base / "project", {"app.py": self.SAMPLE_PY})
            ext_taste = base / "shared" / "taste.md"
            ext_taste.parent.mkdir(parents=True)
            ext_taste.write_text(self.TASTE_MD)

            for baseline_arg in ("../shared/taste.md", str(ext_taste)):
                with self.subTest(baseline=baseline_arg):
                    proc = subprocess.run(
                        [sys.executable, str(SRC / "slop_detector.py"), ".",
                         "--baseline", baseline_arg, "--json", "--no-security"],
                        cwd=proj, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
                    )
                    self.assertNotIn("ValueError", proc.stderr)
                    self.assertIn("Loaded taste profile from", proc.stderr)
                    data = json.loads(proc.stdout)
                    self.assertTrue(any("camelCase" in f["message"] for f in data["findings"]))

    def test_relative_symlinked_claude_md_baseline_keeps_parser_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _write_files(pathlib.Path(tmp), {
                "AGENTS.md": "- **Naming:** Use snake_case for function names\n",
                "app.py": self.SAMPLE_PY,
            })
            (root / "CLAUDE.md").symlink_to("AGENTS.md")
            proc = subprocess.run(
                [sys.executable, str(SRC / "slop_detector.py"), ".",
                 "--baseline", "CLAUDE.md", "--json", "--no-security"],
                cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
            )
            self.assertNotIn("ValueError", proc.stderr)
            self.assertIn("Loaded taste profile from CLAUDE.md", proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(any("camelCase" in f["message"] for f in data["findings"]))

    def test_baseline_path_helpers_and_agents_md_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _write_files(pathlib.Path(tmp), {
                "AGENTS.md": "- **Naming:** Use snake_case for function names\n",
            })
            resolved = sd._resolve_baseline_path("AGENTS.md", root)
            self.assertEqual(sd._display_baseline_path(resolved, root), "AGENTS.md")
            profile = sd.TasteProfileLoader.load(resolved)
            self.assertTrue(profile.get("conventions"))
            outside = pathlib.Path(tmp).parent / "external_taste.md"
            self.assertEqual(sd._display_baseline_path(outside, root), str(outside))


class TestScaCvssSeverityClassification(unittest.TestCase):
    """Goal 2: `/AV:N/` must not blindly classify low/medium vulnerabilities as high."""

    def test_cvss3_network_low_and_medium_not_promoted_to_high(self):
        low_vec = "CVSS:3.1/AV:N/AC:H/PR:L/UI:R/S:U/C:L/I:N/A:N"       # 2.6 LOW
        med_vec = "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:L/I:N/A:N"       # 4.3 MEDIUM
        xss_vec = "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N"       # 6.1 MEDIUM
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V3", "score": low_vec}]}), "low")
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V3", "score": med_vec}]}), "medium")
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V3", "score": xss_vec}]}), "medium")

    def test_cvss3_high_and_critical_including_local_vector(self):
        crit_vec = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"      # 9.8 CRITICAL
        local_high = "CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H"    # 7.8 HIGH (no AV:N)
        v30_crit = "CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H"      # 10.0 CRITICAL
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V3", "score": crit_vec}]}), "high")
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V3", "score": local_high}]}), "high")
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V3", "score": v30_crit}]}), "high")

    def test_cvss2_vectors_scored_accurately(self):
        med_v2 = "AV:N/AC:M/Au:N/C:N/I:P/A:N"    # 4.3 MEDIUM
        high_v2 = "AV:N/AC:L/Au:N/C:P/I:P/A:P"   # 7.5 HIGH
        low_v2 = "AV:L/AC:H/Au:S/C:P/I:N/A:N"    # 1.0 LOW
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V2", "score": med_v2}]}), "medium")
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V2", "score": high_v2}]}), "high")
        self.assertEqual(sca._severity_of({"severity": [{"type": "CVSS_V2", "score": low_v2}]}), "low")

    def test_numeric_and_explicit_severity_boundaries(self):
        self.assertEqual(sca._severity_of({"severity": [{"score": "7.0"}]}), "high")
        self.assertEqual(sca._severity_of({"severity": [{"score": 9.1}]}), "high")
        self.assertEqual(sca._severity_of({"severity": [{"score": "6.9"}]}), "medium")
        self.assertEqual(sca._severity_of({"severity": [{"score": "4.0"}]}), "medium")
        self.assertEqual(sca._severity_of({"severity": [{"score": "3.9"}]}), "low")
        self.assertEqual(sca._severity_of({"database_specific": {"severity": "LOW"}}), "low")
        self.assertEqual(sca._severity_of({"database_specific": {"severity": "MODERATE"}}), "medium")
        self.assertEqual(sca._severity_of({"database_specific": {"severity": "CRITICAL"}}), "high")
        self.assertEqual(sca._severity_of({"database_specific": {"cvss": {"score": 8.4}}}), "high")

    def test_unrecognized_cvss4_network_vector_falls_back_to_explicit_severity(self):
        cvss4 = "CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:A/VC:L/VI:N/VA:N/SC:N/SI:N/SA:N"
        self.assertEqual(
            sca._severity_of({
                "severity": [{"type": "CVSS_V4", "score": cvss4}],
                "database_specific": {"severity": "LOW"},
            }),
            "low",
        )
        # Without explicit metadata, unknown vector uses neutral medium fallback — not high.
        self.assertEqual(
            sca._severity_of({"severity": [{"type": "CVSS_V4", "score": cvss4}]}),
            "medium",
        )
        # Non-finite or out-of-range numeric strings are ignored safely.
        self.assertEqual(sca._severity_of({"severity": [{"score": "nan"}]}), "medium")
        self.assertEqual(sca._severity_of({"severity": [{"score": "99.0"}]}), "medium")


class TestDepGraphPosixNormalization(unittest.TestCase):
    """Goal 3: dep_graph keys and resolution must work identically with Windows separators."""

    def test_build_graph_resolves_ts_and_py_with_simulated_windows_relative_paths(self):
        class _WinRelProxy:
            """Delegate I/O to a real Path while returning PureWindowsPath from relative_to()."""

            def __init__(self, real: pathlib.Path, root: pathlib.Path):
                self._real = real
                self._root = root
                self.suffix = real.suffix

            def relative_to(self, _other: pathlib.Path) -> PureWindowsPath:
                rel_parts = self._real.relative_to(self._root).parts
                return PureWindowsPath(*rel_parts)

            def read_text(self, *args, **kwargs) -> str:
                return self._real.read_text(*args, **kwargs)

            def __hash__(self) -> int:
                return hash(self._real)

            def __eq__(self, other) -> bool:
                return isinstance(other, _WinRelProxy) and self._real == other._real

        with tempfile.TemporaryDirectory() as tmp:
            root = _write_files(pathlib.Path(tmp), {
                "src/ui/app.ts": (
                    "import { sum } from '../utils/math';\n"
                    "import { Button } from './components';\n"
                ),
                "src/utils/math.ts": "export const sum = (a: number, b: number) => a + b;\n",
                "src/ui/components/index.ts": "export const Button = () => null;\n",
                "src/pkg/__init__.py": "",
                "src/pkg/a.py": "from .b import helper\n",
                "src/pkg/b.py": "def helper():\n    return 1\n",
            })
            real_files = list(dep_graph._iter_source_files(root))
            proxies = [_WinRelProxy(f, root) for f in real_files]
            with mock.patch.object(dep_graph, "_iter_source_files", return_value=proxies):
                edges, files = dep_graph.build_graph(root)

            for path_key in files:
                self.assertNotIn("\\", path_key)
            self.assertIn("src/utils/math.ts", edges["src/ui/app.ts"])
            self.assertIn("src/ui/components/index.ts", edges["src/ui/app.ts"])
            self.assertIn("src/pkg/b.py", edges["src/pkg/a.py"])

    def test_resolve_relative_accepts_pure_windows_path(self):
        index = {
            "src/utils/math": "src/utils/math.ts",
            "src/ui/components": "src/ui/components/index.ts",
        }
        me = PureWindowsPath("src\\ui\\app.ts")
        self.assertEqual(dep_graph._resolve_relative("../utils/math", me, index), "src/utils/math.ts")
        self.assertEqual(dep_graph._resolve_relative("./components", me, index), "src/ui/components/index.ts")

    def test_layer_violations_matches_windows_and_posix_separators(self):
        layers = [
            {"name": "domain", "path": "domain/", "may_depend_on": []},
            {"name": "infra", "path": "infra/", "may_depend_on": ["domain"]},
        ]
        violations = dep_graph.layer_violations({"domain\\service.py": {"infra\\db.py"}}, layers)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0][2:], ("domain", "infra"))


class TestTasteSymlinkCanonicalTarget(unittest.TestCase):
    """Goal 4: `_write_output_file` must verify canonical target == output_dir / 'AGENTS.md'."""

    def test_external_symlink_named_agents_md_is_rejected_and_not_clobbered(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            outside_agents = base / "outside" / "AGENTS.md"
            outside_agents.parent.mkdir(parents=True)
            outside_agents.write_text("# EXTERNAL SENTINEL\n")

            proj = _write_files(base / "proj", {"AGENTS.md": "# LOCAL AGENTS\n"})
            claude = proj / "CLAUDE.md"
            claude.symlink_to(os.path.relpath(outside_agents, proj))

            # `--format claude` must replace bogus symlink with a regular CLAUDE.md.
            tx._write_output_file(claude, "# LOCAL CLAUDE\n", proj, format_name="claude", is_all_mode=False)
            self.assertFalse(claude.is_symlink())
            self.assertEqual(claude.read_text(), "# LOCAL CLAUDE\n")
            self.assertEqual(outside_agents.read_text(), "# EXTERNAL SENTINEL\n")
            self.assertEqual((proj / "AGENTS.md").read_text(), "# LOCAL AGENTS\n")

            # `--format all` must re-point bogus symlink to local AGENTS.md.
            claude.unlink()
            claude.symlink_to(os.path.relpath(outside_agents, proj))
            tx._write_output_file(claude, "# LOCAL CLAUDE\n", proj, format_name="claude", is_all_mode=True)
            self.assertTrue(claude.is_symlink())
            self.assertEqual(claude.resolve(), (proj / "AGENTS.md").resolve())
            self.assertEqual(outside_agents.read_text(), "# EXTERNAL SENTINEL\n")

    def test_subdir_symlink_and_chained_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            proj = _write_files(base / "proj", {
                "AGENTS.md": "# LOCAL AGENTS\n",
                "sub/AGENTS.md": "# SUB AGENTS\n",
            })
            claude = proj / "CLAUDE.md"
            claude.symlink_to("sub/AGENTS.md")
            tx._write_output_file(claude, "# FRESH CLAUDE\n", proj, format_name="claude", is_all_mode=False)
            self.assertFalse(claude.is_symlink())
            self.assertEqual((proj / "sub/AGENTS.md").read_text(), "# SUB AGENTS\n")

            # Chained symlink: CLAUDE.md -> AGENTS.md -> ../outside/secret.md
            outside_secret = base / "outside" / "secret.md"
            outside_secret.parent.mkdir(parents=True)
            outside_secret.write_text("SECRET\n")
            (proj / "AGENTS.md").unlink()
            (proj / "AGENTS.md").symlink_to(outside_secret)
            claude.unlink()
            claude.symlink_to("AGENTS.md")

            tx._write_output_file(claude, "# SAFE CLAUDE\n", proj, format_name="claude", is_all_mode=False)
            self.assertFalse(claude.is_symlink())
            self.assertEqual(claude.read_text(), "# SAFE CLAUDE\n")
            self.assertEqual(outside_secret.read_text(), "SECRET\n")

    def test_symlink_loop_and_valid_canonical_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = _write_files(pathlib.Path(tmp), {"AGENTS.md": "# CANONICAL\n"})
            claude = proj / "CLAUDE.md"
            try:
                claude.symlink_to("CLAUDE.md")
            except OSError:
                return
            tx._write_output_file(claude, "# RECOVERED\n", proj, format_name="claude", is_all_mode=False)
            self.assertFalse(claude.is_symlink())
            self.assertEqual(claude.read_text(), "# RECOVERED\n")

            # Valid sibling symlink (`./AGENTS.md` / `.\AGENTS.md`) resolves to canonical sibling.
            claude.unlink()
            try:
                claude.symlink_to(f".{os.sep}AGENTS.md")
            except OSError:
                return
            label = tx._write_output_file(claude, "# IGNORED\n", proj, format_name="claude", is_all_mode=False)
            self.assertTrue(claude.is_symlink())
            self.assertIn("symlink preserved", label)
            self.assertEqual((proj / "AGENTS.md").read_text(), "# CANONICAL\n")


class TestComplexityAndWorkflowHotspots(unittest.TestCase):
    """Goal 5: `_write_ci_workflow` and `ai_repo_cli.py` helpers stay small and clean."""

    def test_write_ci_workflow_is_concise_and_emits_valid_yaml(self):
        if ts_engine.HAS_TS:
            metrics = {m["name"]: m for m in ts_engine.function_metrics((REPO_ROOT / "ai-repo.sh").read_text(), "bash")}
            for fn_name in ("_write_ci_workflow", "_emit_ci_setup_steps", "_emit_ci_check_and_comment_steps"):
                self.assertIn(fn_name, metrics)
                self.assertLessEqual(metrics[fn_name]["length"], 60, f"{fn_name} exceeded 60 lines")
                self.assertLessEqual(metrics[fn_name]["complexity"], 12, f"{fn_name} exceeded CC 12")

        bash_exe = _find_bash()
        if not bash_exe:
            return
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [bash_exe, str(REPO_ROOT / "ai-repo.sh"), "ci", "--dir", tmp, "--threshold", "75"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_offline_env(), check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            content = (pathlib.Path(tmp) / ".github/workflows/slop-check.yml").read_text()
            self.assertIn("actions/checkout@v4", content)
            self.assertIn("BASE_REF: ${{ github.base_ref }}", content)
            self.assertIn('THRESHOLD: "75"', content)
            self.assertIn("actions/github-script@v7", content)

    def test_ai_repo_cli_functions_meet_complexity_and_length_limits(self):
        if not ts_engine.HAS_TS:
            self.skipTest("tree-sitter unavailable")
        metrics = ts_engine.function_metrics((SRC / "ai_repo_cli.py").read_text(), "python")
        by_name = {m["name"]: m for m in metrics}
        self.assertIn("cmd_check", by_name)
        for m in metrics:
            self.assertLessEqual(m["complexity"], 12, f"{m['name']} CC={m['complexity']} > 12")
            self.assertLessEqual(m["length"], 60, f"{m['name']} len={m['length']} > 60")
            self.assertLessEqual(m["depth"], 5, f"{m['name']} depth={m['depth']} > 5")
            self.assertLessEqual(m["params"], 6, f"{m['name']} params={m['params']} > 6")

    def test_decomposed_check_helpers_preserve_contract(self):
        self.assertEqual(cli._format_report_score({}), ("error", None))
        self.assertEqual(
            cli._format_report_score({"files_analyzed": [], "score": 100.0, "metadata": {"total_findings": 0}}),
            ("n/a", None),
        )
        self.assertEqual(cli._format_report_score({"files_analyzed": ["a.py"], "score": 87.4}), ("87", 87.4))

        fake_scan = {
            "manifests": ["requirements.txt"],
            "dependencies": 2,
            "unpinned": ["requests (requirements)"],
            "vulnerable": [{
                "ecosystem": "PyPI", "name": "django", "version": "3.0.0",
                "ids": ["GHSA-1", "GHSA-2"], "count": 2, "severity": "high",
            }],
            "error": None,
            "truncated": True,
        }
        with mock.patch.object(sca, "scan", return_value=fake_scan):
            findings, note = cli._run_sca_check(REPO_ROOT)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["severity"], "high")
        self.assertEqual(findings[0]["_from"], "sca")
        self.assertIn("2 deps checked", note)
        self.assertIn("1 unpinned", note)
        self.assertIn("truncated", note)

        buf = io.StringIO()
        with redirect_stdout(buf):
            cli._print_findings([], gate_failed=False)
        self.assertIn("No issues found.", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
