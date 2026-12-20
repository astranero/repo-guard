#!/usr/bin/env python3
"""Comprehensive tests for repo-guard v4.0 `structural_autofix` AST slicer, oracle, and bounded loop."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import structural_autofix as sa  # noqa: E402


def _write_sqli_slice_fixture(root: pathlib.Path) -> tuple[str, int]:
    padding = "\n".join(
        f"def unrelated_worker_{i}(value: int) -> int:\n    return value + {i}\n"
        for i in range(18)
    )
    db_py = (
        "import sqlite3\n"
        "from pathlib import Path\n\n"
        f"{padding}\n"
        "def run_query(conn: sqlite3.Connection, user_id: str):\n"
        "    cur = conn.cursor()\n"
        "    return cur.execute(f'SELECT * FROM users WHERE id = {user_id}').fetchall()\n"
    )
    route_py = (
        "from db import run_query\n\n"
        "def handle_user_request(conn, request):\n"
        "    uid = request.args.get('id', '')\n"
        "    return run_query(conn, uid)\n"
    )
    (root / "db.py").write_text(db_py, encoding="utf-8")
    (root / "routes.py").write_text(route_py, encoding="utf-8")
    sink_line = next(i for i, ln in enumerate(db_py.splitlines(), 1) if "cur.execute" in ln)
    return db_py, sink_line


class TestMinimalAstSlicerAndNodeAnchor(unittest.TestCase):
    """Verify SLICEPATCH token reduction, taint witness pruning, and AST-anchored replacement."""

    def test_extract_repair_slice_high_reduction_and_cross_file_taint_witness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_py, sink_line = _write_sqli_slice_fixture(root)
            finding = {
                "file": "db.py",
                "line": sink_line,
                "rule_id": "repo-guard/security/sql-injection",
                "cwe": "CWE-89",
                "message": "Potential SQL injection: dynamically constructed query passed to execute() [CWE-89]",
                "taint_trace": [
                    {"file": "routes.py", "line": 4, "symbol": "handle_user_request", "role": "source"},
                    {"file": "db.py", "line": sink_line, "symbol": "run_query", "role": "sink"},
                ],
            }
            sl = sa.extract_repair_slice(root, finding)
            self.assertRegex(sl["slice_node_id"], r"^py:func:run_query:\d+-\d+$")
            self.assertGreater(sl["reduction_pct"], 75.0)
            self.assertEqual(sl["remediation_contract"]["reduction_pct"], sl["reduction_pct"])
            self.assertEqual(sl["remediation_contract"]["cwe"], "CWE-89")
            self.assertIn("import sqlite3", sl["in_scope_imports"])
            self.assertIn("from pathlib import Path", sl["in_scope_imports"])
            self.assertEqual(len(sl["taint_witness"]), 2)
            self.assertEqual(sl["taint_witness"][0]["signature"], "def handle_user_request(conn, request):")
            self.assertIn("request.args.get", sl["taint_witness"][0]["snippet"])
            self.assertTrue(any("cursor.execute" in s for s in sl["available_sanitizers"]))

            replacement = (
                "def run_query(conn: sqlite3.Connection, user_id: str):\n"
                "    cur = conn.cursor()\n"
                "    return cur.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchall()"
            )
            patched = sa.apply_node_replacement(db_py, sl, replacement, "python")
            self.assertTrue(patched["ok"])
            self.assertEqual(patched["slice_node_id"], sl["slice_node_id"])
            self.assertIn("WHERE id = ?', (user_id,)", patched["new_source"])
            self.assertIn("def unrelated_worker_0", patched["new_source"])

            # Stale anchor detection when source mutated underneath
            stale = sa.apply_node_replacement(db_py.replace("run_query", "run_other"), sl, replacement, "python")
            self.assertFalse(stale["ok"])
            self.assertEqual(stale["error"], "stale_anchor")

    def test_indented_method_and_ts_function_node_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            py_cls = (
                "import yaml\n\n"
                "class ConfigLoader:\n"
                "    def load(self, text: str) -> dict:\n"
                "        return yaml.load(text)\n"
            )
            (root / "loader.py").write_text(py_cls, encoding="utf-8")
            sl = sa.extract_repair_slice(root, {"file": "loader.py", "line": 5, "cwe": "CWE-502"})
            # Agent returns dedented method body — replacement re-indents cleanly!
            dedented_fix = "def load(self, text: str) -> dict:\n    return yaml.safe_load(text)\n"
            res = sa.apply_node_replacement(py_cls, sl, dedented_fix, "python")
            self.assertTrue(res["ok"])
            self.assertIn("    def load(self, text: str) -> dict:\n        return yaml.safe_load(text)", res["new_source"])

            ts_code = (
                "import fs from 'node:fs';\n\n"
                "export function handler(el: HTMLElement, raw: string) {\n"
                "  el.innerHTML = raw;\n"
                "}\n"
            )
            (root / "handler.ts").write_text(ts_code, encoding="utf-8")
            ts_sl = sa.extract_repair_slice(root, {"file": "handler.ts", "line": 4, "cwe": "CWE-79"})
            self.assertRegex(ts_sl["slice_node_id"], r"^ts:fn:handler:\d+-\d+$")
            ts_fix = "function handler(el: HTMLElement, raw: string) {\n  el.textContent = raw;\n}"
            ts_res = sa.apply_node_replacement(ts_code, ts_sl, ts_fix, "typescript")
            self.assertTrue(ts_res["ok"])
            self.assertIn("el.textContent = raw;", ts_res["new_source"])

            # Path traversal outside project root must be blocked
            with self.assertRaises(PermissionError):
                sa.extract_repair_slice(root, {"file": "../escape.py", "line": 1})


class TestFourGateShadowOracleAndBoundedLoop(unittest.TestCase):
    """Verify 4-gate shadow oracle invariants and 3-attempt CRC bounded recovery loop."""

    def test_oracle_passes_genuine_fix_and_respects_commit_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_src = "import yaml\n\ndef load_cfg(raw: str):\n    return yaml.load(raw)\n"
            new_src = "import yaml\n\ndef load_cfg(raw: str):\n    return yaml.safe_load(raw)\n"
            target = root / "cfg.py"
            target.write_text(old_src, encoding="utf-8")
            finding = {"file": "cfg.py", "line": 4, "cwe": "CWE-502", "message": "yaml.load() without SafeLoader"}

            dry = sa.verify_patch_shadow(root, "cfg.py", old_src, new_src, finding, commit=False)
            self.assertTrue(dry["passed"])
            self.assertFalse(dry["committed"])
            self.assertEqual(dry["gates"]["syntax"]["status"], "passed")
            self.assertEqual(dry["gates"]["security_delta"]["status"], "passed")
            self.assertTrue(dry["gates"]["security_delta"]["target_eliminated"])
            self.assertEqual(dry["gates"]["typecheck"]["status"], "skipped")
            self.assertEqual(dry["gates"]["tests"]["status"], "skipped")
            self.assertEqual(target.read_text(encoding="utf-8"), old_src)

            live = sa.verify_patch_shadow(root, "cfg.py", old_src, new_src, finding, commit=True)
            self.assertTrue(live["passed"])
            self.assertTrue(live["committed"])
            self.assertEqual(target.read_text(encoding="utf-8"), new_src)

    def test_oracle_rejects_security_regression_and_syntax_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_src = "import yaml\n\ndef load_cfg(raw: str, user_input: str):\n    return yaml.load(raw)\n"
            target = root / "cfg.py"
            target.write_text(old_src, encoding="utf-8")
            finding = {"file": "cfg.py", "line": 4, "cwe": "CWE-502", "message": "yaml.load() without SafeLoader"}

            # Fixes yaml.load BUT introduces eval(user_input) -> Gate 2 MUST REJECT!
            regression_src = (
                "import yaml\n\n"
                "def load_cfg(raw: str, user_input: str):\n"
                "    _ = eval(user_input)\n"
                "    return yaml.safe_load(raw)\n"
            )
            reg_res = sa.verify_patch_shadow(root, "cfg.py", old_src, regression_src, finding, commit=True)
            self.assertFalse(reg_res["passed"])
            self.assertFalse(reg_res["committed"])
            self.assertEqual(reg_res["failed_gate"], "security_delta")
            self.assertTrue(reg_res["gates"]["security_delta"]["target_eliminated"])
            self.assertTrue(reg_res["gates"]["security_delta"]["introduced_security"])
            self.assertEqual(target.read_text(encoding="utf-8"), old_src)

            # Broken syntax -> Gate 1 MUST REJECT!
            broken_src = "import yaml\ndef load_cfg(raw: str:\n    return yaml.safe_load(raw)\n"
            syn_res = sa.verify_patch_shadow(root, "cfg.py", old_src, broken_src, finding, commit=True)
            self.assertFalse(syn_res["passed"])
            self.assertFalse(syn_res["committed"])
            self.assertEqual(syn_res["failed_gate"], "syntax")
            self.assertEqual(target.read_text(encoding="utf-8"), old_src)

    def test_oracle_gate3_typecheck_skip_and_gate4_behavioral_test_proof(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "tests").mkdir()
            old_src = (
                "import hashlib\n\n"
                "def checksum(payload: bytes) -> str:\n"
                "    return hashlib.md5(payload).hexdigest()\n"
            )
            good_src = (
                "import hashlib\n\n"
                "def checksum(payload: bytes) -> str:\n"
                "    return hashlib.sha256(payload).hexdigest()\n"
            )
            bad_behavior = (
                "import hashlib\n\n"
                "def checksum(payload: bytes) -> str:\n"
                "    return ''\n"
            )
            (root / "crypto_mod.py").write_text(old_src, encoding="utf-8")
            (root / "tests" / "test_crypto_mod.py").write_text(
                "import sys, pathlib\n"
                "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))\n"
                "import crypto_mod\n"
                "def test_checksum_non_empty():\n"
                "    assert len(crypto_mod.checksum(b'hello')) >= 32\n",
                encoding="utf-8",
            )
            finding = {"file": "crypto_mod.py", "line": 4, "cwe": "CWE-328", "message": "Weak cryptographic hash hashlib.md5"}

            with mock.patch("shutil.which", return_value=None):
                ok_res = sa.verify_patch_shadow(
                    root, "crypto_mod.py", old_src, good_src, finding,
                    run_typecheck=True, run_tests=True, commit=False,
                )
            self.assertTrue(ok_res["passed"])
            self.assertEqual(ok_res["gates"]["typecheck"]["status"], "skipped")
            self.assertEqual(ok_res["gates"]["tests"]["status"], "passed")
            # Workspace file still untouched when commit=False
            self.assertEqual((root / "crypto_mod.py").read_text(encoding="utf-8"), old_src)

            fail_res = sa.verify_patch_shadow(
                root, "crypto_mod.py", old_src, bad_behavior, finding,
                run_typecheck=False, run_tests=True, commit=True,
            )
            self.assertFalse(fail_res["passed"])
            self.assertFalse(fail_res["committed"])
            self.assertEqual(fail_res["failed_gate"], "tests")
            self.assertEqual((root / "crypto_mod.py").read_text(encoding="utf-8"), old_src)

    def test_bounded_repair_session_crc_transitions_and_hard_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig = "import yaml\n\ndef load_cfg(raw: str):\n    return yaml.load(raw)\n"
            target = root / "cfg.py"
            target.write_text(orig, encoding="utf-8")
            finding = {"file": "cfg.py", "line": 4, "cwe": "CWE-502", "message": "yaml.load() without SafeLoader"}

            # Hard cap enforces max 3 even when caller asks for 10
            session = sa.BoundedRepairSession(root, finding, max_attempts=10)
            self.assertEqual(session.max_attempts, 3)
            ctx0 = session.current_context()
            self.assertEqual(ctx0["state"], "l1_slice")
            self.assertEqual(ctx0["attempt"], 1)
            self.assertTrue(ctx0["can_mutate"])

            # Attempt 1 fails Gate 1 -> reflect_replan with trace + expanded_context
            r1 = session.submit_patch("def load_cfg(:\n", commit=True)
            self.assertFalse(r1["accepted"])
            self.assertFalse(r1["committed"])
            self.assertEqual(r1["attempt"], 1)
            self.assertEqual(r1["state"], "reflect_replan")
            self.assertIn("[syntax]", r1["failure_trace"])
            self.assertIn("expanded_context", r1["next_context"])

            # Attempt 2 fails Gate 2 security regression -> escalate_tier (strong reasoning tier)
            r2 = session.submit_patch(
                "import yaml\n\ndef load_cfg(raw: str):\n    eval(raw)\n    return yaml.safe_load(raw)\n",
                commit=True,
            )
            self.assertFalse(r2["accepted"])
            self.assertEqual(r2["attempt"], 2)
            self.assertEqual(r2["state"], "escalate_tier")
            self.assertEqual(r2["reasoning_tier"], "strong")
            self.assertIn("[security_delta]", r2["failure_trace"])
            self.assertIn("escalation_note", r2["next_context"])

            # Attempt 3 fails Gate 2 (target not eliminated) -> escalate_to_human
            r3 = session.submit_patch(orig, commit=True)
            self.assertFalse(r3["accepted"])
            self.assertEqual(r3["attempt"], 3)
            self.assertEqual(r3["state"], "escalate_to_human")
            self.assertEqual(r3["reasoning_tier"], "human")
            self.assertFalse(r3["next_context"]["can_mutate"])

            # Attempt 4 MUST BE REFUSED even with a valid fix & commit=True, keeping workspace untouched!
            valid_fix = "import yaml\n\ndef load_cfg(raw: str):\n    return yaml.safe_load(raw)\n"
            r4 = session.submit_patch(valid_fix, commit=True)
            self.assertFalse(r4["accepted"])
            self.assertFalse(r4["committed"])
            self.assertEqual(r4["state"], "escalate_to_human")
            self.assertEqual(r4["error"], "max_attempts_exceeded")
            self.assertEqual(target.read_text(encoding="utf-8"), orig)

    def test_bounded_repair_session_succeeds_on_attempt2_via_node_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig = "import yaml\n\ndef load_cfg(raw: str):\n    return yaml.load(raw)\n"
            target = root / "cfg.py"
            target.write_text(orig, encoding="utf-8")
            finding = {"file": "cfg.py", "line": 4, "cwe": "CWE-502", "message": "yaml.load() without SafeLoader"}

            session = sa.BoundedRepairSession(root, finding)
            r1 = session.submit_patch("def load_cfg(raw: str):\n    return yaml.load(raw)", is_node_replacement=True)
            self.assertEqual(r1["state"], "reflect_replan")

            r2 = session.submit_patch(
                "def load_cfg(raw: str):\n    return yaml.safe_load(raw)",
                is_node_replacement=True,
                commit=True,
            )
            self.assertTrue(r2["accepted"])
            self.assertTrue(r2["committed"])
            self.assertEqual(r2["state"], "resolved")
            self.assertIn("yaml.safe_load(raw)", target.read_text(encoding="utf-8"))

    def test_oracle_typescript_security_delta_passes_fix_and_rejects_regression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_ts = "export function render(el: HTMLElement, raw: string) {\n  el.innerHTML = raw;\n}\n"
            good_ts = "export function render(el: HTMLElement, raw: string) {\n  el.textContent = raw;\n}\n"
            bad_ts = "export function render(el: HTMLElement, raw: string) {\n  el.textContent = raw;\n  return new Function(raw);\n}\n"
            (root / "view.ts").write_text(old_ts, encoding="utf-8")
            finding = {"file": "view.ts", "line": 2, "cwe": "CWE-79", "message": "DOM XSS sink innerHTML"}

            ok = sa.verify_patch_shadow(root, "view.ts", old_ts, good_ts, finding, commit=False)
            self.assertTrue(ok["passed"])
            self.assertTrue(ok["gates"]["security_delta"]["target_eliminated"])

            rej = sa.verify_patch_shadow(root, "view.ts", old_ts, bad_ts, finding, commit=True)
            self.assertFalse(rej["passed"])
            self.assertFalse(rej["committed"])
            self.assertEqual(rej["failed_gate"], "security_delta")
            self.assertTrue(rej["gates"]["security_delta"]["introduced_security"])
            self.assertEqual((root / "view.ts").read_text(encoding="utf-8"), old_ts)


if __name__ == "__main__":
    unittest.main()
