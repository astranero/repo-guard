#!/usr/bin/env python3
"""Unit tests for stdlib `.gitignore` awareness (src/gitignore_filter.py).

Covers pattern syntax (comments, negation, trailing `/`, leading `/`, globs
`*` / `**` / `?` / `[...]`), nested `.gitignore` precedence, always skipping
`.git/`, repos hosted inside directories named `build/`, and integration with
`vendoring.py`, `slop_detector.py`, `drift_detector.py`, and explicit `--files`
overrides.
"""
import io
import json
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import dep_graph  # noqa: E402
import drift_detector as dd  # noqa: E402
import gitignore_filter as gf  # noqa: E402
import metrics as metrics_mod  # noqa: E402
import slop_detector as sd  # noqa: E402
import structure_detector as st  # noqa: E402
import vendoring  # noqa: E402


def _mkproj(root: pathlib.Path, files: dict[str, str]) -> pathlib.Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def _run_main(mod, argv: list[str]) -> tuple[int, str, str]:
    old = sys.argv
    sys.argv = [mod.__name__, *argv]
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    try:
        with redirect_stdout(out), redirect_stderr(err):
            mod.main()
    except SystemExit as exc:
        rc = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        sys.argv = old
    return rc, out.getvalue(), err.getvalue()


class TestGitIgnorePatternMatching(unittest.TestCase):
    """Core gitignore grammar rules: comments, negation, /, *, **, ?, escapes."""

    def test_comments_blank_lines_and_escaped_literals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": (
                    "\n"
                    "# Full-line comment\n"
                    "\\#hash_file.py\n"
                    "\\!bang_file.py\n"
                    "trailing_space\\ \n"
                ),
                "#hash_file.py": "x = 1\n",
                "!bang_file.py": "x = 1\n",
                "trailing_space ": "x = 1\n",
                "normal.py": "x = 1\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / "#hash_file.py"))
            self.assertTrue(m.is_ignored(root / "!bang_file.py"))
            self.assertTrue(m.is_ignored(root / "trailing_space "))
            self.assertFalse(m.is_ignored(root / "normal.py"))

    def test_directory_only_trailing_slash_dot_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": ".build/\n",
                ".build/generated.py": "x = 1\n",
                "sub/.build/deep.py": "x = 2\n",
                "src/app.py": "x = 3\n",
            })
            # Regular file literally named `.build` in a subdir must NOT match `.build/`.
            (root / "docs").mkdir()
            (root / "docs" / ".build").write_text("file\n")

            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / ".build", is_dir=True))
            self.assertTrue(m.is_ignored(root / ".build/generated.py"))
            self.assertTrue(m.is_ignored(root / "sub/.build/deep.py"))
            self.assertFalse(m.is_ignored(root / "docs/.build", is_dir=False))
            self.assertFalse(m.is_ignored(root / "src/app.py"))

    def test_negation_unignores_important_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": "*.log\n!important.log\n",
                "debug.log": "skip\n",
                "sub/trace.log": "skip\n",
                "important.log": "keep\n",
                "sub/important.log": "keep\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / "debug.log"))
            self.assertTrue(m.is_ignored(root / "sub/trace.log"))
            self.assertFalse(m.is_ignored(root / "important.log"))
            self.assertFalse(m.is_ignored(root / "sub/important.log"))

    def test_ignored_parent_directory_cannot_be_reincluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": "cache/\n!cache/keep.py\n",
                "cache/keep.py": "x = 1\n",
                "src/live.py": "x = 2\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / "cache/keep.py"))
            self.assertFalse(m.is_ignored(root / "src/live.py"))

    def test_rooted_leading_slash_and_mid_path_anchoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": "/root_only.py\ndoc/gen.py\n",
                "root_only.py": "skip\n",
                "sub/root_only.py": "keep\n",
                "doc/gen.py": "skip\n",
                "other/doc/gen.py": "keep\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / "root_only.py"))
            self.assertFalse(m.is_ignored(root / "sub/root_only.py"))
            self.assertTrue(m.is_ignored(root / "doc/gen.py"))
            self.assertFalse(m.is_ignored(root / "other/doc/gen.py"))

    def test_wildcards_star_doublestar_question_and_charclass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": (
                    "**/auto_*.py\n"
                    "a/**/z.py\n"
                    "out/**\n"
                    "file?.py\n"
                    "part_[0-9].py\n"
                ),
                "auto_1.py": "skip\n",
                "x/y/auto_2.py": "skip\n",
                "a/z.py": "skip\n",
                "a/b/c/z.py": "skip\n",
                "out/nested/x.py": "skip\n",
                "file1.py": "skip\n",
                "file12.py": "keep\n",
                "part_7.py": "skip\n",
                "part_a.py": "keep\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / "auto_1.py"))
            self.assertTrue(m.is_ignored(root / "x/y/auto_2.py"))
            self.assertTrue(m.is_ignored(root / "a/z.py"))
            self.assertTrue(m.is_ignored(root / "a/b/c/z.py"))
            self.assertTrue(m.is_ignored(root / "out/nested/x.py"))
            self.assertTrue(m.is_ignored(root / "file1.py"))
            self.assertFalse(m.is_ignored(root / "file12.py"))
            self.assertTrue(m.is_ignored(root / "part_7.py"))
            self.assertFalse(m.is_ignored(root / "part_a.py"))

    def test_nested_gitignore_scoping_and_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": "*.generated.py\n",
                "root.generated.py": "skip\n",
                "pkg/.gitignore": "!keep.generated.py\n*.local.py\n",
                "pkg/keep.generated.py": "keep\n",
                "pkg/drop.generated.py": "skip\n",
                "pkg/secret.local.py": "skip\n",
                "other/secret.local.py": "keep\n",
                "other/keep.generated.py": "skip\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / "root.generated.py"))
            self.assertFalse(m.is_ignored(root / "pkg/keep.generated.py"))
            self.assertTrue(m.is_ignored(root / "pkg/drop.generated.py"))
            self.assertTrue(m.is_ignored(root / "pkg/secret.local.py"))
            self.assertFalse(m.is_ignored(root / "other/secret.local.py"))
            self.assertTrue(m.is_ignored(root / "other/keep.generated.py"))

    def test_always_skips_dot_git_without_gitignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".git/hooks/pre-commit.py": "eval(x)\n",
                "src/app.py": "x = 1\n",
            })
            m = gf.GitIgnoreMatcher(root)
            self.assertTrue(m.is_ignored(root / ".git/hooks/pre-commit.py"))
            self.assertFalse(m.is_ignored(root / "src/app.py"))
            walked = [p.relative_to(root).as_posix() for p in gf.walk_files(root)]
            self.assertEqual(walked, ["src/app.py"])


class TestRepoInsideBuildDirectory(unittest.TestCase):
    """A repo living under `<tmp>/build/myproj` must never be ignored by `build/`."""

    def test_host_ancestor_named_build_does_not_ignore_repo_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp) / "build" / "myproj"
            _mkproj(repo, {
                ".gitignore": "build/\n.build/\n*.log\n!important.log\n",
                "src/app.py": "def run(x: int) -> int:\n    return x + 1\n",
                "build/out.py": "eval(x)\n",
                ".build/cache.py": "eval(x)\n",
            })
            m = gf.GitIgnoreMatcher(repo)
            self.assertFalse(m.is_ignored(repo / "src/app.py"))
            self.assertTrue(m.is_ignored(repo / "build/out.py"))
            self.assertTrue(m.is_ignored(repo / ".build/cache.py"))

            walked = [p.relative_to(repo).as_posix() for p in gf.walk_files(repo, extensions={".py"})]
            self.assertEqual(walked, ["src/app.py"])


class TestDetectorAndVendoringIntegration(unittest.TestCase):
    """Gitignore rules wire cleanly into vendoring and detectors while honoring --files."""

    def test_vendoring_own_code_files_records_gitignored_and_honors_disable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": ".build/\nignored_mod.py\n",
                "src/live.py": "x = 1\n",
                ".build/artifact.py": "x = 2\n",
                "ignored_mod.py": "x = 3\n",
            })
            all_files = [root / "src/live.py", root / ".build/artifact.py", root / "ignored_mod.py"]
            skip_log = vendoring.SkipLog()
            kept = vendoring.own_code_files(all_files, root, {}, skip_log)
            self.assertEqual([p.name for p in kept], ["live.py"])
            self.assertEqual(skip_log.reasons["gitignored"], 2)

            # Disabling vendoring or setting respect_gitignore=False keeps all files.
            kept_override = vendoring.own_code_files(
                all_files, root, {}, vendoring.SkipLog(), respect_gitignore=False
            )
            self.assertEqual(len(kept_override), 3)

    def test_slop_and_drift_respect_gitignore_on_walk_but_honor_explicit_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _mkproj(pathlib.Path(tmp), {
                ".gitignore": ".build/\nignored.py\n",
                "src/clean.py": '"""Clean."""\n\n\ndef add(a: int, b: int) -> int:\n    """Add."""\n    return a + b\n',
                ".build/bad.py": "def bad(x):\n    return eval(x)\n",
                "ignored.py": "def bad2(x):\n    return eval(x)\n",
            })

            # Directory scan skips `.build/bad.py` and `ignored.py`.
            _rc, sd_out, _ = _run_main(sd, [str(root), "--json", "--no-security"])
            sd_data = json.loads(sd_out)
            self.assertEqual(sd_data["files_analyzed"], ["src/clean.py"])

            _rc, dd_out, _ = _run_main(dd, [str(root), "--json"])
            dd_data = json.loads(dd_out)
            self.assertEqual(dd_data["files_analyzed"], ["src/clean.py"])

            # Explicit `--files` overrides `.gitignore` in BOTH slop and drift!
            _rc, sd_exp, _ = _run_main(
                sd, [str(root), "--files", "ignored.py", "--json", "--no-security"]
            )
            sd_exp_data = json.loads(sd_exp)
            self.assertEqual(sd_exp_data["files_analyzed"], ["ignored.py"])
            self.assertTrue(any(f["category"] == "security" for f in sd_exp_data["findings"]))

            _rc, dd_exp, _ = _run_main(dd, [str(root), "--files", "ignored.py", "--json"])
            dd_exp_data = json.loads(dd_exp)
            self.assertEqual(dd_exp_data["files_analyzed"], ["ignored.py"])

            # dep_graph, metrics, and structure_detector also skip `.build/` and `ignored.py`.
            _edges, gfiles = dep_graph.build_graph(root)
            self.assertEqual(gfiles, ["src/clean.py"])
            agg = metrics_mod.project_metrics(root)
            self.assertEqual(agg.get("files"), 1)
            st_findings = st.analyze_structure(root)
            self.assertFalse(any("bad.py" in f.file for f in st_findings))


if __name__ == "__main__":
    unittest.main()
