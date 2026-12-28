#!/usr/bin/env python3
"""Behavioral tests for Slice 3A: Neuro-Symbolic Datalog IR and Hybrid SCIP/LSP Symbol Resolver."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestDatalogIR(unittest.TestCase):
    """Verify zero-compile Datalog fact extraction, alias/taint/auth rules, and Souffle export."""

    def test_cross_function_alias_taint_and_sanitizer_stripping(self) -> None:
        import datalog_ir

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "db.py").write_text(
                "def run_query(cursor, sql_frag):\n"
                "    q = sql_frag\n"
                "    alias_q = q\n"
                "    return cursor.execute('SELECT * FROM users WHERE name=' + alias_q)\n",
                encoding="utf-8",
            )
            (root / "routes.py").write_text(
                "from db import run_query\n"
                "@app.get('/search')\n"
                "def search(request, cursor):\n"
                "    raw = request.args.get('q')\n"
                "    aliased = raw\n"
                "    return run_query(cursor, aliased)\n",
                encoding="utf-8",
            )
            (root / "safe_routes.py").write_text(
                "import shlex, subprocess\n"
                "@app.get('/ping')\n"
                "def ping(request):\n"
                "    host = request.args.get('host')\n"
                "    safe_host = shlex.quote(host)\n"
                "    return subprocess.run(safe_host, shell=True)\n",
                encoding="utf-8",
            )

            rep = datalog_ir.analyze_datalog_ir(root, use_souffle="python")
            self.assertEqual(rep["solver"], "python_fixpoint")
            self.assertGreaterEqual(rep["rule_count"], 25)
            sqli_hits = [f for f in rep["findings"] if f.get("cwe") == "CWE-89"]
            self.assertTrue(sqli_hits, f"Expected cross-function aliased SQLi finding, got {rep['findings']}")
            cmdi_hits = [f for f in rep["findings"] if f.get("cwe") == "CWE-78"]
            self.assertEqual(cmdi_hits, [], f"shlex.quote must strip cmdi taint, got {cmdi_hits}")

    def test_missing_auth_idor_detection_and_auth_guard_suppression(self) -> None:
        import datalog_ir

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "api.py").write_text(
                "@app.delete('/users/<uid>')\n"
                "def delete_user_unprotected(request, db, uid):\n"
                "    db.delete(uid)\n"
                "    return {'ok': True}\n\n"
                "@app.delete('/projects/<pid>')\n"
                "def delete_project_protected(request, db, pid):\n"
                "    require_auth(request)\n"
                "    db.delete(pid)\n"
                "    return {'ok': True}\n",
                encoding="utf-8",
            )
            rep = datalog_ir.analyze_datalog_ir(root, use_souffle="python")
            auth_hits = [f for f in rep["findings"] if f.get("cwe") == "CWE-862"]
            self.assertEqual(len(auth_hits), 1, f"Expected exactly 1 missing-auth hit, got {auth_hits}")
            self.assertIn("delete_user_unprotected", auth_hits[0]["message"])

    def test_souffle_program_and_tsv_fact_export(self) -> None:
        import datalog_ir

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                "import os\n"
                "def handler(request):\n"
                "    cmd = request.args.get('c')\n"
                "    os.system(cmd)\n",
                encoding="utf-8",
            )
            facts = datalog_ir.extract_datalog_facts(root)
            out_dir = root / "dl_out"
            exported = datalog_ir.export_souffle_program(facts, out_dir)
            dl_path = Path(exported["program_path"])
            self.assertTrue(dl_path.is_file())
            dl_text = dl_path.read_text(encoding="utf-8")
            self.assertIn(".decl taint_flow(", dl_text)
            self.assertIn(".decl route_missing_auth(", dl_text)
            self.assertTrue((out_dir / "taint_source.facts").is_file())
            self.assertTrue((out_dir / "sink_call.facts").is_file())

    def test_ts_js_cross_function_taint_in_datalog_ir(self) -> None:
        import datalog_ir

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "handler.ts").write_text(
                "export function runCmd(cmd: string) {\n"
                "  return execSync(cmd);\n"
                "}\n"
                "export function handle(req: any) {\n"
                "  const raw = req.query.input;\n"
                "  const copied = raw;\n"
                "  return runCmd(copied);\n"
                "}\n",
                encoding="utf-8",
            )
            rep = datalog_ir.analyze_datalog_ir(root, use_souffle="python")
            cmdi = [f for f in rep["findings"] if f.get("cwe") == "CWE-78"]
            self.assertTrue(cmdi, f"Expected TS cross-function CMDi in Datalog IR, got {rep['findings']}")


class TestHybridSymbolResolver(unittest.TestCase):
    """Verify tiered SCIP -> LSP -> Tree-sitter symbol resolution and snapshot export."""

    def test_tree_sitter_fallback_and_scip_snapshot_roundtrip(self) -> None:
        import symbol_resolver

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "auth.py").write_text(
                "def verify_token(token: str) -> bool:\n"
                "    return token.startswith('ok_')\n",
                encoding="utf-8",
            )
            (root / "service.py").write_text(
                "from auth import verify_token\n"
                "def process(tok: str) -> bool:\n"
                "    return verify_token(tok)\n",
                encoding="utf-8",
            )
            index = symbol_resolver.build_symbol_index(root, enable_lsp=False)
            self.assertEqual(index["tier_used"], "tree_sitter")
            hit = symbol_resolver.resolve_symbol(index, "verify_token", from_file="service.py")
            self.assertTrue(hit["resolved"])
            self.assertEqual(hit["definition"]["file"], "auth.py")

            scip_path = root / ".repo-guard" / "scip-index.json"
            symbol_resolver.export_scip_snapshot(root, scip_path)
            self.assertTrue(scip_path.is_file())
            scip_data = json.loads(scip_path.read_text(encoding="utf-8"))
            self.assertEqual(scip_data["schema"], "repo-guard.scip.v1")

            # Rebuilding should automatically upgrade to Tier 1 SCIP snapshot
            scip_index = symbol_resolver.build_symbol_index(root, enable_lsp=False)
            self.assertEqual(scip_index["tier_used"], "scip")
            hit2 = symbol_resolver.resolve_symbol(scip_index, "verify_token", from_file="service.py")
            self.assertTrue(hit2["resolved"])
            self.assertEqual(hit2["definition"]["file"], "auth.py")

    def test_lsp_backend_registry_is_agnostic(self) -> None:
        import symbol_resolver

        registry = symbol_resolver.detect_lsp_backends()
        self.assertIn("python", registry)
        self.assertIn("typescript", registry)
        self.assertIn("rust", registry)
        self.assertGreaterEqual(len(registry["python"]["candidates"]), 2)


if __name__ == "__main__":
    unittest.main()
