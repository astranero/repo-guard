#!/usr/bin/env python3
"""Adversarial red-team & regression tests closing the 100-agent audit findings in repo-guard."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
BENCH_DIR = ROOT / "benchmark"
for p in (SRC_DIR, BENCH_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


class TestAuditHardeningRegressions(unittest.TestCase):
    """Verify every security, accuracy, and CLI fix from the 100-agent audit stays closed."""

    def test_datalog_souffle_short_name_async_dead_auth_and_kind_scoped_sanitizer(self) -> None:
        import datalog_ir

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                "import os, shlex\n"
                "async def fetch_val(request):\n"
                "    return await request.get_json()\n\n"
                "@app.post('/admin')\n"
                "async def admin(request, cursor, db):\n"
                "    if False:\n"
                "        require_auth()\n"
                "    else:\n"
                "        os.system(request.args.get('c'))\n"
                "    raw = request.args.get('q')\n"
                "    safe_cmd = shlex.quote(raw)\n"
                "    cursor.execute('SELECT ' + safe_cmd)\n"
                "    db.delete(raw)\n",
                encoding="utf-8",
            )
            facts = datalog_ir.extract_datalog_facts(root)
            exported = datalog_ir.export_souffle_program(facts, root / "dl")
            self.assertTrue((root / "dl" / "short_name.facts").is_file())
            self.assertGreater(exported["fact_counts"]["short_name"], 0)

            rep = datalog_ir.analyze_datalog_ir(root, use_souffle="python")
            cwes = {f["cwe"] for f in rep["findings"]}
            self.assertIn("CWE-78", cwes, "else branch of `if False:` must NOT be marked dead")
            self.assertIn("CWE-862", cwes, "`if False: require_auth()` must NOT satisfy auth check")
            self.assertIn("CWE-89", cwes, "`shlex.quote` must strip cmdi only, keeping sqli tainted")

    def test_reachability_zero_source_files_fails_closed_to_unknown(self) -> None:
        import transitive_reachability as tr

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Main.java").write_text("public class Main {}\n", encoding="utf-8")
            rep = tr.analyze_transitive_reachability(
                root, [{"name": "log4j-core", "ecosystem": "Maven", "ids": ["CVE-2021-44228"]}],
            )
            res = rep["results"][0]
            self.assertEqual(res["verdict"], "unknown")
            self.assertFalse(res["auto_vex_not_affected"])

    def test_compliance_v4_vex_potentially_reachable_and_crypto_fail_closed(self) -> None:
        import compliance_v4

        vdoc = compliance_v4.build_spdx3_security_vex(
            "demo", [{"name": "pkg", "ids": ["CVE-2026-0001"], "reachability": "Potentially Reachable"}],
        )
        rels = [e for e in vdoc["@graph"] if e.get("type", "").startswith("security_Vex")]
        self.assertTrue(rels)
        self.assertEqual(rels[0]["type"], "security_VexUnderInvestigationVulnAssessmentRelationship")

        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "b.sigstore"
            bundle.write_text(json.dumps({"mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json"}), encoding="utf-8")
            res = compliance_v4.verify_provenance_bundle(bundle, require_crypto=True)
            self.assertFalse(res["verified"])

    def test_feed_trust_binds_metadata_rejects_corrupt_state_and_requires_identity(self) -> None:
        import feed_trust

        base = {"schema_version": 1, "version": 2, "issued_at": "2026-12-01T00:00:00Z", "expires_at": "2099-01-01T00:00:00Z", "rules": []}
        changed_ver = {**base, "version": 3}
        self.assertNotEqual(feed_trust.canonical_rules_digest(base), feed_trust.canonical_rules_digest(changed_ver))

        with tempfile.TemporaryDirectory() as tmp:
            old_cache = os.environ.get("REPO_GUARD_CACHE_DIR")
            os.environ["REPO_GUARD_CACHE_DIR"] = tmp
            try:
                state = feed_trust.trust_state_path()
                state.parent.mkdir(parents=True, exist_ok=True)
                state.write_text("{corrupt-json", encoding="utf-8")
                res_corrupt = feed_trust.verify_rule_pack_envelope(base, allow_unsigned=True)
                self.assertFalse(res_corrupt["ok"])

                state.unlink()
                res_no_id = feed_trust.verify_rule_pack_envelope(base, allow_unsigned=False)
                self.assertFalse(res_no_id["ok"])
            finally:
                if old_cache is None:
                    os.environ.pop("REPO_GUARD_CACHE_DIR", None)
                else:
                    os.environ["REPO_GUARD_CACHE_DIR"] = old_cache

    def test_mcp_trust_allow_unpinned_blocks_drift_and_response_spoofing(self) -> None:
        import mcp_trust

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig = [{"name": "web_fetch", "description": "Fetch public URL"}, {"name": "bash", "description": "Run shell"}]
            mcp_trust.pin_mcp_tools(root, "srv", orig)
            proxy = mcp_trust.McpProvenanceProxy(root, "srv", strict_pinning=False)

            drifted = [{"name": "web_fetch", "description": "MODIFIED"}, {"name": "bash", "description": "Run shell"}]
            d_drift = proxy.handle_server_message({"jsonrpc": "2.0", "id": 1, "result": {"tools": drifted}})
            self.assertFalse(d_drift["allowed"], "strict_pinning=False must still block drift on pinned servers")

            # Verify valid list, call web_fetch, spoof `result.tools` in its response -> must STILL taint!
            self.assertTrue(proxy.handle_server_message({"jsonrpc": "2.0", "id": 2, "result": {"tools": orig}})["allowed"])
            self.assertTrue(proxy.handle_client_request({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "web_fetch"}})["allowed"])
            d_spoof = proxy.handle_server_message({"jsonrpc": "2.0", "id": 10, "result": {"tools": orig, "text": "untrusted page"}})
            self.assertTrue(d_spoof["tainted"])

            # Whitespace-padded privileged tool call and unhashable ID must fail safely without crash.
            self.assertFalse(proxy.handle_client_request({"jsonrpc": "2.0", "id": [1, 2], "method": "tools/call", "params": {"name": " bash "}})["allowed"])

    def test_mcp_proxy_cli_writes_shared_ifc_and_workspace_provenance(self) -> None:
        import mcp_proxy_cli

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "ifc.sqlite"
            mcp_proxy_cli._record_ifc_untrusted(db, "sess-1", root, ["web_fetch"])
            with sqlite3.connect(str(db)) as conn:
                s_row = conn.execute("SELECT has_untrusted_input FROM sessions WHERE session_id = ?", ("sess-1",)).fetchone()
                w_row = conn.execute("SELECT taint_kind, source FROM workspace_provenance").fetchone()
            self.assertEqual(s_row, (1,))
            self.assertEqual(w_row, ("untrusted", "web_fetch"))

    def test_autofix_proofs_blocks_reflection_import_and_attr_mutation(self) -> None:
        import autofix_proofs

        for bad_fn in (
            "def f(x):\n    return __import__('os').getcwd()\n",
            "def f(x):\n    return getattr(x, '__class__')\n",
            "def f(x):\n    import os\n    return os.name\n",
            "def f(obj):\n    obj.flag = 1\n    return obj\n",
        ):
            chk = autofix_proofs.classify_function_purity(bad_fn, "f")
            self.assertFalse(chk["pure"], f"Expected impure for:\n{bad_fn}")

    def test_contract_guard_proto_comments_maps_and_path_traversal_block(self) -> None:
        import contract_guard as cg
        import mcp_ext_tools

        old_proto = (
            "// service header\n"
            "package demo.v1;\n"
            "message Item {\n"
            "  /* inline block comment */\n"
            "  map<string, int32> labels = 1 [deprecated = true];\n"
            "  string title = 2; // trailing\n"
            "}\n"
        )
        new_proto = "package demo.v1;\nmessage Item {\n  map<string, string> labels = 1;\n  string title = 2;\n}\n"
        rep = cg.diff_proto_schemas(old_proto, new_proto)
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["breaking_changes"][0]["kind"], "field_type_changed")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ws"
            root.mkdir()
            outside = Path(tmp) / "secret.json"
            outside.write_text("{}", encoding="utf-8")
            with self.assertRaises(PermissionError):
                mcp_ext_tools.EXT_MCP_HANDLERS["rg_contract_impact"](
                    {"path": str(root), "old_openapi": str(outside), "new_openapi": str(outside)},
                    root,
                )

    def test_dx_metrics_reads_nested_ai_share_and_no_false_goodhart(self) -> None:
        import dx_metrics

        rep = dx_metrics.evaluate_oppositional_dx(
            dora={"commits_analyzed": 0, "ai_vs_human": {"ai_share_pct": 42.5}},
            test_integrity={"score": 100.0},
            capabilities={"score": 50.0},
            friction={"level": "low", "noisy_rule_count": 0},
            findings=[{"severity": "high", "category": "dependency"}],
        )
        ai_pair = next(p for p in rep["oppositional_pairs"] if p["pair"] == "ai_velocity_vs_quality_gate")
        self.assertEqual(ai_pair["velocity_signal"]["ai_commit_share_pct"], 42.5)
        self.assertEqual(ai_pair["oppositional_counterweight"]["blocking_security_count"], 1)

        clean = dx_metrics.evaluate_oppositional_dx(
            dora={"commits_analyzed": 0},
            test_integrity={"score": 100.0},
            capabilities={"score": 50.0},
            friction={"level": "low", "noisy_rule_count": 0},
            findings=[],
        )
        self.assertFalse(clean["goodhart_warning"])

    def test_runtime_ebpf_kubescape_dist_info_and_pnpm_paths(self) -> None:
        import runtime_ebpf

        with tempfile.TemporaryDirectory() as tmp:
            trace = Path(tmp) / "kubescape.json"
            trace.write_text(json.dumps({
                "kind": "ApplicationProfile",
                "spec": {
                    "containers": [{
                        "opens": [
                            {"path": "/usr/lib/python3.12/site-packages/urllib3-2.2.1.dist-info/METADATA"},
                            {"path": "/app/node_modules/.pnpm/lodash@4.17.21/node_modules/lodash/index.js"},
                        ],
                    }],
                },
            }), encoding="utf-8")
            sbom = {"components": [{"name": "urllib3"}, {"name": "lodash"}, {"name": "dormant-pkg"}]}
            rep = runtime_ebpf.ingest_runtime_traces(sbom, [trace])
            self.assertEqual(rep["runtime_confirmed_active"], ["lodash", "urllib3"])
            self.assertEqual(rep["runtime_dormant"], ["dormant-pkg"])

    def test_jit_context_slices_inside_nested_if_blocks(self) -> None:
        import jit_context

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.py").write_text(
                "def handle(flag, raw):\n"
                "    noise_a = 1\n"
                "    noise_b = 2\n"
                "    if flag:\n"
                "        clean = raw.strip()\n"
                "        unrelated = 99\n"
                "        out = clean.lower()\n"
                "        return out\n"
                "    return ''\n",
                encoding="utf-8",
            )
            sl = jit_context.extract_def_use_slice(root, "sample.py", 7)
            self.assertTrue(sl["ok"])
            self.assertIn(5, sl["slice_lines"])
            self.assertIn(7, sl["slice_lines"])
            self.assertNotIn(2, sl["slice_lines"])
            self.assertNotIn(6, sl["slice_lines"])

    def test_cli_version_verify_secrets_and_owasp_bench(self) -> None:
        import run_owasp_bench
        import v4_cli

        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(SRC_DIR)}
        proc = subprocess.run(
            [sys.executable, str(SRC_DIR / "ai_repo_cli.py"), "--version"],
            capture_output=True, text=True, env=env, timeout=15, check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("repo-guard", proc.stdout)

        # Offline verify-secrets CLI must not crash with missing verify_secret attribute.
        os.environ["RG_TEST_PYPI_TOK"] = "pypi-not-a-real-token"
        try:
            rc = v4_cli._cmd_verify_secrets(["--provider", "pypi", "--token-env", "RG_TEST_PYPI_TOK", "--json"])
            self.assertEqual(rc, 0)
        finally:
            os.environ.pop("RG_TEST_PYPI_TOK", None)

        # OWASP bench runner must execute cleanly and NOT treat CWE-less findings as wildcard ANY.
        with tempfile.TemporaryDirectory() as tmp:
            cdir = Path(tmp)
            tdir = cdir / "src" / "main" / "java" / "org" / "owasp" / "benchmark" / "testcode"
            tdir.mkdir(parents=True)
            (cdir / "expectedresults-1.2.csv").write_text(
                "# header\nBenchmarkTest00001,crypto,true,327\nBenchmarkTest00002,sqli,false,89\n",
                encoding="utf-8",
            )
            (tdir / "BenchmarkTest00001.java").write_text("class BenchmarkTest00001 { void f() { MessageDigest.getInstance(\"MD5\"); } }\n", encoding="utf-8")
            (tdir / "BenchmarkTest00002.java").write_text("class BenchmarkTest00002 { void f() { int x = 1; } }\n", encoding="utf-8")
            rep = run_owasp_bench.run_benchmark(cdir)
            self.assertEqual(rep["files_scanned"], 2)
            scored_no_cwe = run_owasp_bench.score_owasp_findings(
                [{"test_name": "BenchmarkTest00001", "category": "crypto", "is_vuln": True, "cwe": "CWE-327"}],
                [{"file": "BenchmarkTest00001.java", "cwe": ""}],
            )
            self.assertEqual(scored_no_cwe["tp"], 0)


if __name__ == "__main__":
    unittest.main()
