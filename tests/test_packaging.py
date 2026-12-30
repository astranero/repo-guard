#!/usr/bin/env python3
"""The installed package must contain every module the tool imports.

`py-modules` in pyproject.toml is hand-maintained, and a missing entry is
INVISIBLE in a dev checkout: `src/` is on `sys.path`, so everything imports
fine. It only breaks after `pip install`, for someone who is not the author.

Adding `scoring.py` without updating that list broke `ai-repo drift` with
`ModuleNotFoundError: No module named 'scoring'` — caught by a clean-room
install, not by 493 passing tests.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).parent.parent
SRC = ROOT / "src"


def declared_modules() -> set:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    block = re.search(r"py-modules\s*=\s*\[(.*?)\]", text, re.DOTALL)
    assert block, "py-modules not found in pyproject.toml"
    return set(re.findall(r'"([^"]+)"', block.group(1)))


def source_modules() -> set:
    return {p.stem for p in SRC.glob("*.py")
            if not p.name.startswith("_")}


class TestPackagingCompleteness(unittest.TestCase):
    def test_every_source_module_is_packaged(self):
        missing = source_modules() - declared_modules()
        self.assertEqual(
            missing, set(),
            f"src/ modules absent from pyproject py-modules: {sorted(missing)}. "
            "They will import fine here and fail after pip install.")

    def test_no_packaged_module_is_missing_from_source(self):
        """A stale entry makes the build fail outright, which is at least loud —
        but it should still not be there."""
        extra = declared_modules() - source_modules()
        self.assertEqual(extra, set(),
                         f"py-modules lists modules with no source: {sorted(extra)}")

    def test_the_entry_point_target_exists(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        m = re.search(r'ai-repo\s*=\s*"([^:]+):(\w+)"', text)
        self.assertIsNotNone(m, "console script `ai-repo` not declared")
        module, func = m.group(1), m.group(2)
        self.assertIn(module, declared_modules(),
                      "the entry point's module must itself be packaged")
        self.assertIn(f"def {func}(", (SRC / f"{module}.py").read_text(encoding="utf-8"),
                      f"{module}.py does not define {func}()")

    def test_workbench_ui_assets_are_packaged(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('"repo_guard_ui"', text)
        self.assertIn("repo_guard_ui =", text)
        self.assertTrue(
            (SRC / "repo_guard_ui" / "dist" / "index.html").is_file(),
            "src/repo_guard_ui/dist/index.html missing — run `npm run build` in frontend/",
        )

    def test_plugin_docs_cover_contracts_and_test_tampering(self):
        plugin = SRC / "repo_guard_plugin"
        rules = (plugin / "rules" / "AGENTS.md").read_text(encoding="utf-8")
        skill = (plugin / "skills" / "repo-guard-workflow" / "SKILL.md").read_text(encoding="utf-8")
        for doc_name, text, max_lines in (
            ("AGENTS.md", rules, 50),
            ("SKILL.md", skill, 90),
        ):
            with self.subTest(doc=doc_name):
                self.assertLessEqual(len(text.splitlines()), max_lines, f"{doc_name} exceeded lean line budget")
                self.assertIn("repo-guard contracts . --catalog --base", text)
                self.assertIn("rg_contract_impact", text)
                self.assertIn("repo-guard test-tampering --base", text)


class TestDeclaredDependencies(unittest.TestCase):
    """Runtime imports must be covered by `dependencies`, or a clean install
    raises ImportError on first use."""

    # Modules imported at runtime that are NOT third-party: stdlib, or our own.
    LOCAL = source_modules()

    def test_third_party_imports_are_declared(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        deps = re.search(r"dependencies\s*=\s*\[(.*?)\]", text, re.DOTALL)
        declared = " ".join(re.findall(r'"([^"]+)"', deps.group(1))).lower()

        # Import name -> distribution name, where they differ.
        third_party = {"libcst": "libcst",
                       "tree_sitter_language_pack": "tree-sitter-language-pack"}
        for import_name, dist in third_party.items():
            with self.subTest(module=import_name):
                used = any(f"import {import_name}" in p.read_text(encoding="utf-8")
                           for p in SRC.glob("*.py"))
                if used:
                    self.assertIn(dist, declared,
                                  f"{import_name} is imported but {dist} is not declared")


if __name__ == "__main__":
    unittest.main()
