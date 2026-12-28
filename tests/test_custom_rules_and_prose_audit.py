#!/usr/bin/env python3
"""Behavioral tests for custom_rules (blanket suppressions + promotable rules) and AGENTS.md prose audit."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import context_scaffold  # noqa: E402
import custom_rules  # noqa: E402
import slop_detector  # noqa: E402
import structure_detector  # noqa: E402


class TestBlanketSuppressions(unittest.TestCase):
    """Verify Python token & JS/TS AST comment scanning for blanket suppressions."""

    def test_python_flags_unqualified_and_ignores_strings_and_scoped_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            py_file = root / "sample.py"
            py_file.write_text(
                'LITERAL = "x = 1  # noqa"\n'
                'LITERAL2 = "y = 2  # type: ignore"\n'
                "ok_noqa = 1  # noqa: E501\n"
                "ok_ruff = 2  # ruff: noqa: E501\n"
                "ok_type = 3  # type: ignore[arg-type]\n"
                "bad_noqa = 4  # NOQA\n"
                "bad_ruff = 5  # ruff: noqa\n"
                "bad_type = 6  # type: ignore  some reason\n",
                encoding="utf-8",
            )
            findings = custom_rules.scan_blanket_suppressions(root, [py_file])
            lines = sorted(f.line for f in findings)
            self.assertEqual(lines, [6, 7, 8])
            self.assertTrue(all(f.rule_id == "repo-guard/quality/blanket-suppression" for f in findings))

    def test_js_ts_flags_blanket_and_ignores_strings_and_rule_scoped_comments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ts_file = root / "app.ts"
            ts_file.write_text(
                'const doc = "// @ts-ignore /* eslint-disable */";\n'
                "// eslint-disable-next-line no-console -- temporary\n"
                "// @ts-expect-error intentional test override\n"
                "// @ts-ignore\n"
                "/* eslint-disable -- lazy */\n"
                "// eslint-disable-next-line -- no rule name\n"
                "export const x = 1;\n",
                encoding="utf-8",
            )
            findings = custom_rules.scan_blanket_suppressions(root, [ts_file])
            lines = sorted(f.line for f in findings)
            self.assertEqual(lines, [4, 5, 6])
            self.assertTrue(all(f.severity == "medium" for f in findings))


class TestCustomRulesPromotion(unittest.TestCase):
    """Verify anchored glob scoping, malformed-config safety, validation, and remediation propagation."""

    def test_anchored_glob_never_matches_outside_prefix_or_crosses_segments(self) -> None:
        rx_deep = custom_rules.compile_glob_pattern("src/**/*.py")
        self.assertIsNotNone(rx_deep.match("src/db.py"))
        self.assertIsNotNone(rx_deep.match("src/api/orders.py"))
        self.assertIsNone(rx_deep.match("tests/fixtures/src/db.py"))
        self.assertIsNone(rx_deep.match("vendor/src/api/db.py"))

        rx_shallow = custom_rules.compile_glob_pattern("src/*.py")
        self.assertIsNotNone(rx_shallow.match("src/db.py"))
        self.assertIsNone(rx_shallow.match("src/deep/nested/db.py"))
        self.assertIsNone(rx_shallow.match("tests/src/db.py"))

        rx_dotdir = custom_rules.compile_glob_pattern(".github/workflows/*.yml")
        self.assertIsNotNone(rx_dotdir.match(".github/workflows/ci.yml"))
        self.assertIsNone(rx_dotdir.match("github/workflows/ci.yml"))
        rx_dotfile = custom_rules.compile_glob_pattern("./.eslintrc.js")
        self.assertIsNotNone(rx_dotfile.match(".eslintrc.js"))

    def test_rule_cli_lifecycle_remediation_and_malformed_config_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src" / "api").mkdir(parents=True)
            (root / "tests" / "fixtures" / "src").mkdir(parents=True)
            bad_py = root / "src" / "db.py"
            bad_py.write_text('def q(u):\n    return db.execute(f"SELECT * FROM {u}")\n', encoding="utf-8")
            nested_py = root / "src" / "api" / "orders.py"
            nested_py.write_text('def o(x):\n    return db.execute(f"SELECT * FROM {x}")\n', encoding="utf-8")
            fixture_py = root / "tests" / "fixtures" / "src" / "db.py"
            fixture_py.write_text('db.execute(f"SELECT 1")\n', encoding="utf-8")

            # Reject invalid regex and empty pattern/message
            self.assertEqual(
                custom_rules.cmd_rule(["add", str(root), "--id", "bad", "--pattern", "[unclosed", "--message", "x"]),
                2,
            )
            self.assertEqual(
                custom_rules.cmd_rule(["add", str(root), "--id", "empty", "--pattern", " ", "--message", "x"]),
                2,
            )

            # Add scoped high-severity rule with explicit remediation
            rc = custom_rules.cmd_rule([
                "add", str(root),
                "--id", "no-raw-sql",
                "--pattern", r"execute\(f[\"']",
                "--severity", "high",
                "--glob", "src/**/*.py",
                "--message", "Use parameterized SQL instead of f-strings",
                "--remediation", "Pass bound params tuple to db.execute(sql, params).",
            ])
            self.assertEqual(rc, 0)

            hits = custom_rules.scan_custom_rules(root, [bad_py, nested_py, fixture_py])
            self.assertEqual(sorted(h.file for h in hits), ["src/api/orders.py", "src/db.py"])
            as_dict = hits[0].to_dict()
            self.assertEqual(as_dict["rule_id"], "repo-guard/custom/no-raw-sql")
            self.assertIn("bound params tuple", as_dict["remediation"])

            parser = slop_detector._build_parser()
            args = parser.parse_args([str(root), "--no-security"])
            rep = slop_detector._run_analysis(root, None, [bad_py, nested_py, fixture_py], {}, args)
            custom_hits = [f for f in rep.findings if f.category == "custom_rule"]
            self.assertEqual(len(custom_hits), 2)

            # Remove rule cleanly
            self.assertEqual(custom_rules.cmd_rule(["remove", "no-raw-sql", str(root)]), 0)
            self.assertEqual(custom_rules.scan_custom_rules(root, [bad_py]), [])

            # Malformed config.json MUST NOT be overwritten
            cfg_path = root / ".repo-guard" / "config.json"
            broken_raw = "{broken json"
            cfg_path.write_text(broken_raw, encoding="utf-8")
            self.assertEqual(
                custom_rules.cmd_rule(["add", str(root), "--id", "x", "--pattern", "foo", "--message", "bar"]),
                2,
            )
            self.assertEqual(cfg_path.read_text(encoding="utf-8"), broken_raw)


class TestAgentsProseToCodeAudit(unittest.TestCase):
    """Verify AGENTS.md prose-to-code audit catches mechanical rules without false-positiving ops prose."""

    def test_flags_bloated_mechanical_prose_in_agents_md(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n", encoding="utf-8")
            (root / "AGENTS.md").write_text(
                "# AGENTS.md\n\n"
                "Run `agent-os verify` before shipping.\n\n"
                "## Style Rules\n"
                "- Never leave console.log statements in production code.\n"
                "- Always indent with 2 spaces and use single quotes.\n"
                "- Do not leave unused imports anywhere.\n",
                encoding="utf-8",
            )
            ev = context_scaffold.evaluate_context_doc((root / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue(ev["has_verify_command"])
            self.assertGreaterEqual(ev["mechanical_prose_count"], 3)
            findings = structure_detector.analyze_structure(root)
            self.assertTrue(any("mechanical style/lint prose rule" in f.message for f in findings))

    def test_does_not_false_positive_on_env_var_or_var_paths(self) -> None:
        text = (
            "# AGENTS.md\n\n"
            "Run `pytest` after edits.\n"
            "- Never commit secrets or env var values.\n"
            "- Avoid writing temp files to /var/tmp.\n"
        )
        ev = context_scaffold.evaluate_context_doc(text)
        self.assertEqual(ev["mechanical_prose_count"], 0)

    def test_clean_command_backed_agents_md_has_zero_mechanical_prose_hits(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        repo_agents = (repo_root / "AGENTS.md").read_text(encoding="utf-8")
        ev = context_scaffold.evaluate_context_doc(repo_agents)
        self.assertEqual(ev["mechanical_prose_count"], 0)


if __name__ == "__main__":
    unittest.main()
