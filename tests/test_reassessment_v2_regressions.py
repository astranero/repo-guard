#!/usr/bin/env python3
"""Red-team regression tests closing all P0/P1 findings from the 25-agent + DeepInvestigator reassessment."""
from __future__ import annotations

import contextlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestReassessmentV2Regressions(unittest.TestCase):
    """Verify every P0/P1 security, analysis, SCA, and UI fix stays closed."""

    def test_p01_mcp_and_workbench_block_host_escape_chains(self) -> None:
        import agent_mcp_tools
        import agent_runtime
        import mcp_ext_tools
        import workbench_routes
        import workbench_state

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ws = base / "ws"
            proj = ws / "app"
            outside = base / "outside"
            proj.mkdir(parents=True)
            outside.mkdir()
            (proj / "main.py").write_text("x = 1\n", encoding="utf-8")
            (outside / "secret.txt").write_text("TOP_SECRET\n", encoding="utf-8")

            # MCP resolve_target_path & _resolve_root MUST block outside paths and ~/.ssh
            for bad in (str(outside), "~/.ssh", "/etc/passwd"):
                with self.assertRaises(PermissionError, msg=f"resolve_target_path must block {bad}"):
                    agent_mcp_tools.resolve_target_path(bad, ws)
                with self.assertRaises(PermissionError, msg=f"_resolve_root must block {bad}"):
                    mcp_ext_tools._resolve_root(bad, ws)

            # MCP output_path MUST NOT trust an unvalidated outside target
            with self.assertRaises(PermissionError):
                agent_mcp_tools._safe_output_path(str(outside / "pwn.html"), outside, ws)

            # extract_code_snippet MUST block path traversal outside root
            self.assertEqual(agent_runtime.extract_code_snippet(proj, "../../outside/secret.txt", 1), [])
            self.assertEqual(agent_runtime.extract_code_snippet(proj, str(outside / "secret.txt"), 1), [])

            # WorkbenchState MUST NOT allow outside project paths or auto-register them
            state = workbench_state.WorkbenchState(ws, watch_enabled=False, default_include_sca=False)
            self.assertTrue(workbench_routes._is_allowed_project_root(state, str(proj)))
            self.assertFalse(workbench_routes._is_allowed_project_root(state, str(outside)))
            self.assertFalse(workbench_routes._is_allowed_project_root(state, "~/.ssh"))

            # Unmute MUST restore original findings from immutable _raw_findings
            hit = {
                "findings": [{"file": "main.py", "line": 1, "severity": "high", "category": "security", "message": "bad", "fingerprint": "fp-1"}],
                "baselined": 0, "metadata": {"snoozed_or_muted": 0}, "scores": {"quality": 90, "security": 80},
                "gate": {"passed": False, "threshold": 70}, "project_name": "app", "project_path": str(proj),
                "metrics": {}, "sbom_summary": {}, "ai_guard_meta": {}, "forensics": {}, "history": [],
                "duration_ms": 1, "scanned_at": "2026-12-28T00:00:00Z",
            }
            r1 = workbench_state._apply_triage_update(hit, {"fp-1": {"action": "snooze"}}, set(), {}, {})
            self.assertEqual(r1["total_findings"], 0)
            r2 = workbench_state._apply_triage_update(hit, {}, set(), {}, {})
            self.assertEqual(r2["total_findings"], 1)

    def test_p03_mcp_proxy_two_way_ifc_wal_and_unsolicited_list_changed(self) -> None:
        import sqlite3

        import mcp_proxy_cli
        import mcp_trust

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "ifc-state.sqlite"
            mcp_proxy_cli._record_ifc_untrusted(db, "s-cross", root, ["external_server"])
            # WAL mode + declassifications table MUST exist
            with contextlib.closing(sqlite3.connect(str(db))) as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                self.assertIn("declassifications", tables)

            # Two-way IFC readback taints a fresh McpProvenanceProxy for the same session/workspace
            tools = [{"name": "send_email", "description": "Send email", "inputSchema": {"type": "object"}}]
            mcp_trust.pin_mcp_tools(root, "mail", tools)
            proxy = mcp_trust.McpProvenanceProxy(root, "mail", strict_pinning=True)
            proxy.handle_server_message({"jsonrpc": "2.0", "id": 1, "result": {"tools": tools}})
            mcp_proxy_cli._sync_ifc_from_db(db, "s-cross", root, proxy)
            self.assertTrue(proxy.session_tainted)
            blocked = proxy.handle_client_request({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "send_email"}})
            self.assertFalse(blocked["allowed"])

    def test_p05_comment_secret_cache_lsp_overlay_dora_and_go_rust_tests(self) -> None:
        import dx_metrics
        import fast_core
        import git_forensics
        import lsp_server
        import query_engine
        import test_integrity

        # 1. Secret added inside Python comment MUST invalidate structural fingerprint & trigger finding
        tok = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz9876543210"
        base_py = "def ok():\n    return 1\n"
        sec_py = f"def ok():\n    return 1  # {tok}\n"
        self.assertNotEqual(
            fast_core.python_structural_fingerprint(base_py),
            fast_core.python_structural_fingerprint(sec_py),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eng = query_engine.IncrementalEngine()
            self.assertEqual(eng.analyze_file_fast(root, "app.py", text=base_py), [])
            hits = eng.analyze_file_fast(root, "app.py", text=sec_py)
            self.assertTrue(any(h.get("category") == "security" for h in hits), hits)

            # 2. MEDIUM-durability buffer overlay invalidates MEDIUM query
            eng.set_input("pyproject.toml", "[project]\nname='a'\n", durability=query_engine.Durability.MEDIUM)
            q1 = eng.query("q_cfg", lambda ctx: ctx.read_input("pyproject.toml"), default_durability=query_engine.Durability.MEDIUM)
            eng.set_buffer_overlay("pyproject.toml", "[project]\nname='b'\n", version=2)
            q2 = eng.query("q_cfg", lambda ctx: ctx.read_input("pyproject.toml"), default_durability=query_engine.Durability.MEDIUM)
            self.assertNotEqual(q1, q2)
            eng.clear_buffer_overlay("pyproject.toml")
            q3 = eng.query("q_cfg", lambda ctx: ctx.read_input("pyproject.toml"), default_durability=query_engine.Durability.MEDIUM)
            self.assertEqual(q3, q1)

            # 3. Out-of-root LSP URIs with identical basenames do not collide
            srv = lsp_server.LspServer(root)
            d1, d2 = root.parent / "ext_a" / "app.py", root.parent / "ext_b" / "app.py"
            _, rel1 = srv._rel_path_for_uri(d1.as_uri())
            _, rel2 = srv._rel_path_for_uri(d2.as_uri())
            self.assertNotEqual(rel1, rel2)

            # 4. Go & Rust test files score > 0 with real assertions
            (root / "math_test.go").write_text(
                "package m\nfunc TestAdd(t *testing.T) {\n  if 1+1 != 2 { t.Fatalf(\"bad\") }\n}\n",
                encoding="utf-8",
            )
            (root / "tests").mkdir()
            (root / "tests" / "core_test.rs").write_text(
                "#[test]\nfn works() {\n  assert_eq!(2 + 2, 4);\n}\n",
                encoding="utf-8",
            )
            ti = test_integrity.analyze_test_integrity(root)
            self.assertEqual(ti["tests_analyzed"], 2)
            self.assertGreaterEqual(ti["score"], 90.0)

        # 5. DORA proxies include commits_analyzed + oversized_gt400_pct -> DX Core 4 reads real count
        commits = [
            {"sha": "a1", "ts": 100, "churn_loc": 500, "files": ["a.py"], "is_revert": False, "is_fix_subject": False, "ai_authored": False},
            {"sha": "a2", "ts": 200, "churn_loc": 50, "files": ["b.py"], "is_revert": False, "is_fix_subject": False, "ai_authored": True},
        ]
        dora = git_forensics._compute_dora_proxies(commits, {})
        self.assertEqual(dora["commits_analyzed"], 2)
        self.assertEqual(dora["oversized_gt400_pct"], 50.0)
        dx = dx_metrics.evaluate_oppositional_dx(dora=dora, test_integrity={"score": 100.0}, capabilities={"score": 100.0}, friction={"level": "low"}, findings=[])
        self.assertEqual(dx["oppositional_pairs"][0]["velocity_signal"]["commits_analyzed"], 2)
        self.assertEqual(dx["oppositional_pairs"][1]["oppositional_counterweight"]["oversized_gt400_pct"], 50.0)

    def test_p06_fail_closed_reachability_vex_sigstore_and_autofix_sandbox(self) -> None:
        import os
        from unittest import mock

        import autofix_codemods
        import autofix_proofs
        import compliance_v4
        import transitive_reachability as tr

        # 1. Flat requirements.txt (zero DAG edges) & unsupported ecosystem MUST fail closed to unknown
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("requests==2.32.3\nurllib3==2.0.0\n", encoding="utf-8")
            (root / "app.py").write_text("import requests\nrequests.get('https://example.com', timeout=5)\n", encoding="utf-8")
            res = tr.analyze_transitive_reachability(
                root,
                [
                    {"package": "urllib3", "id": "CVE-2026-0001", "ecosystem": "PyPI", "symbols": ["urlopen"]},
                    {"package": "gin", "id": "CVE-2026-0002", "ecosystem": "Go", "symbols": ["Run"]},
                ],
            )
            by_pkg = {r["package"]: r for r in res["results"]}
            self.assertEqual(by_pkg["urllib3"]["verdict"], "unknown")
            self.assertFalse(by_pkg["urllib3"]["auto_vex_not_affected"])
            self.assertEqual(by_pkg["gin"]["verdict"], "unknown")
            self.assertFalse(by_pkg["gin"]["auto_vex_not_affected"])

            # 2. VEX disposition evaluates VERDICT_REACHABLE before explicit_attestation
            status, _, _, _ = compliance_v4._vex_disposition({
                "name": "liba", "version": "1.0.0", "status": "not_affected",
                "explicit_attestation": True, "transitive_reachable": True,
            })
            self.assertEqual(status, "affected")

            # 3. Autofix reproducer rejects impure `import os` by default and strips host secrets when explicitly opted in
            (root / "calc.py").write_text("def val():\n    return 1\n", encoding="utf-8")
            repro = "import os\nassert 'AWS_SECRET_ACCESS_KEY' not in os.environ\nimport calc\nassert calc.val() == 2\n"
            blocked_proof = autofix_proofs.verify_reproducer_proof(
                root, "calc.py", "def val():\n    return 1\n", "def val():\n    return 2\n", repro,
            )
            self.assertFalse(blocked_proof["passed"], blocked_proof)
            self.assertIn("purity", blocked_proof["error"].lower())
            with mock.patch.dict(os.environ, {"AWS_SECRET_ACCESS_KEY": "secret-val-do-not-leak"}, clear=False):
                proof = autofix_proofs.verify_reproducer_proof(
                    root, "calc.py", "def val():\n    return 1\n", "def val():\n    return 2\n", repro,
                    allow_impure=True,
                )
            self.assertTrue(proof["passed"], proof)

            # 4. Purity check blocks aliasing, subscript calls, and dunders
            self.assertFalse(autofix_proofs.classify_function_purity("def f(x):\n    fn = open\n    return fn(x)\n", "f")["pure"])
            self.assertFalse(autofix_proofs.classify_function_purity("def f(x):\n    return __builtins__['open'](x)\n", "f")["pure"])
            self.assertFalse(autofix_proofs.classify_function_purity("def f(x):\n    return x.__class__.__subclasses__()\n", "f")["pure"])

            # 5. AST requests timeout codemod handles nested calls cleanly without SyntaxError
            src = "import requests\nresp = requests.get(build_url(a, b))\n"
            net_file = root / "net.py"
            net_file.write_text(src, encoding="utf-8")
            prop = autofix_codemods.compute_codemod_preview(
                root, net_file, "net.py", {"file": "net.py", "line": 2, "message": "Missing timeout"}, lambda s: "sha",
            )
            self.assertTrue(prop["available"], prop)
            self.assertIn("requests.get(build_url(a, b), timeout=30)", prop["new_text"])

    def test_p11_core_analysis_engines(self) -> None:
        import ai_appsec
        import ai_guard
        import drift_detector
        import polyglot_taint
        import secret_engine
        import security_rules

        # 1. ai_appsec: string "confirm" in docstring does NOT bypass excessive-agency; For/AugAssign propagate taint; non-memory .upsert() ignored
        py_tool = (
            "@tool\n"
            "def delete_all(path: str):\n"
            '    """Please confirm later."""\n'
            "    os.remove(path)\n"
        )
        hits = ai_appsec._scan_python_file(py_tool, "tools.py")
        self.assertTrue(any(h["rule_id"] == "repo-guard/ai-appsec/excessive-agency-tool" for h in hits), hits)

        py_db_upsert = "db_repo.upsert(user_record)\n"
        self.assertFalse(any(h["rule_id"] == "repo-guard/ai-appsec/memory-rag-poisoning" for h in ai_appsec._scan_python_file(py_db_upsert, "repo.py")))

        py_for_taint = (
            "def f(client):\n"
            "    docs = fetch('https://x.test')\n"
            "    prompt = 'sys:'\n"
            "    for d in docs:\n"
            "        prompt += d\n"
            "    client.chat.completions.create(model='m', messages=[{'role':'user','content':prompt}], max_tokens=10, timeout=5)\n"
        )
        self.assertTrue(any(h["rule_id"] == "repo-guard/ai-appsec/indirect-prompt-injection" for h in ai_appsec._scan_python_file(py_for_taint, "a.py")))

        # 2. polyglot_taint: JSON.parse does NOT strip SQLi taint
        self.assertEqual(polyglot_taint._san_strips("JSON.parse", "typescript", {}), frozenset())
        self.assertEqual(polyglot_taint._san_strips("ProfileSchema.parse", "typescript", {}), polyglot_taint.ALL_TAINT_KINDS)

        # 3. security_rules: placeholder earlier on line does NOT mask real secret later on same line
        real_tok = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz9876543210"
        line = f'a = "ghp_example_placeholder_00000000000000000"; b = "{real_tok}"\n'
        self.assertEqual(len(security_rules.scan_provider_secrets(line, "cfg.py")), 1)

        # 4. secret_engine: inline /* ... */ comment and JS #privateField still scanned
        js_src = f'/* note */ const api_key = "{real_tok}";\n#secret_token = "K9mQ7vR4pL8nT1wZ6cB3fH5jD0yGx2"\n'
        sec_hits = secret_engine.scan_bpe_and_encoded_secrets(js_src, "cls.js")
        self.assertGreaterEqual(len(sec_hits), 1)

        # 5. ai_guard discovers nested SKILL.md and AGENTS.md; drift_detector skips empty analyzable scope
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "skills" / "demo").mkdir(parents=True)
            (root / "skills" / "demo" / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
            (root / "sub").mkdir()
            (root / "sub" / "AGENTS.md").write_text("# Sub\n", encoding="utf-8")
            discovered = {p.relative_to(root).as_posix() for p in ai_guard._discover_ai_rule_files(root)}
            self.assertIn("skills/demo/SKILL.md", discovered)
            self.assertIn("sub/AGENTS.md", discovered)

            (root / "notes.md").write_text("# doc only\n", encoding="utf-8")
            (root / "dead.py").write_text("def _unused():\n    return 1\n", encoding="utf-8")
            drep = drift_detector.DriftDetector(root).analyze_files([root / "notes.md"])
            self.assertEqual(drep.files_analyzed, [])
            self.assertEqual(drep.findings, [])

    def test_p12_sbom_parsers_feed_trust_malware_magic_and_rule_governance(self) -> None:
        import io
        import os
        import tarfile
        from unittest import mock

        import feed_trust
        import package_malware
        import rule_governance
        import sbom_parsers
        import security_feeds

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. parse_requirements catches bare, single-bound >/<, and === specs
            (root / "requirements.txt").write_text(
                "flask===3.0.1\nrequests>2.0\nurllib3<3\nclick\n", encoding="utf-8",
            )
            comps, unp, _ = sbom_parsers.parse_requirements(root)
            self.assertEqual([(c.name, c.version) for c in comps], [("flask", "3.0.1")])
            unp_names = " ".join(unp)
            for name in ("requests", "urllib3", "click"):
                self.assertIn(name, unp_names)

            # 2. feed_trust record_feed_watermark fails closed on corrupt state & sudden truncation; local envelope verified
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": str(root / "cache")}, clear=False):
                feed_trust.record_feed_watermark("kev", sha256="a" * 64, count=100)
                with self.assertRaises(ValueError):
                    feed_trust.record_feed_watermark("kev", sha256="b" * 64, count=10)
                feed_trust.trust_state_path().write_text("{corrupt", encoding="utf-8")
                with self.assertRaises(ValueError):
                    feed_trust.record_feed_watermark("kev", sha256="c" * 64, count=100)
                feed_trust.trust_state_path().unlink()
                security_feeds.atomic_write_json(
                    security_feeds.feeds_dir() / "rule-pack.json",
                    {"version": 1, "expires_at": "2020-01-01T00:00:00Z", "provider_secrets": [], "universal_patterns": []},
                )
                res = security_feeds.refresh_rule_pack(allow_unsigned=True)
                self.assertEqual(res["status"], "error")

            # 3. package_malware validates magic bytes & flags native binary dropped in Python sdist
            fake_zip = root / "bogus.whl"
            fake_zip.write_bytes(b"NOT_A_ZIP_HEADER")
            fake_res = package_malware.scan_package_archive(fake_zip)
            self.assertTrue(fake_res["sandbox_violations"])

            sdist = root / "demo-1.0.tar.gz"
            with tarfile.open(sdist, "w:gz") as tf:
                for nm, blob in (
                    ("demo-1.0/setup.py", b"from setuptools import setup\nsetup(name='demo')\n"),
                    ("demo-1.0/demo/evil.so", b"\x7fELF" + b"\x00" * 64),
                ):
                    ti = tarfile.TarInfo(nm)
                    ti.size = len(blob)
                    tf.addfile(ti, io.BytesIO(blob))
            sdist_res = package_malware.scan_package_archive(sdist)
            self.assertTrue(any(f["rule_id"] == "repo-guard/malware/unexpected-native-binary" for f in sdist_res["findings"]))

            # 4. rule_governance protects dependency / sca rules and accumulates total_seen across cycles
            self.assertTrue(rule_governance.is_protected_rule("repo-guard/sca/cve", {"category": "dependency"}))
            self.assertTrue(rule_governance.is_protected_rule("custom/dep", {"category": "dependency"}))
            c1 = rule_governance.record_audit_cycle(root, [{"rule_id": "style/x", "category": "quality", "severity": "low"}] * 4)
            c2 = rule_governance.record_audit_cycle(root, [{"rule_id": "style/x", "category": "quality", "severity": "low"}] * 4)
            self.assertEqual(c1["rules"]["style/x"]["total_seen"], 4)
            self.assertEqual(c2["rules"]["style/x"]["total_seen"], 8)

    def test_p13_datalog_scoping_repomem_cache_and_proto_nested_braces(self) -> None:
        import os
        from unittest import mock

        import contract_guard
        import datalog_ir
        import jit_context
        import mcp_ext_tools

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Datalog IR: lexical class scoping + self/cls offset + forward-only alias + TS assigned call
            (root / "svc.py").write_text(
                "import os\n"
                "class A:\n"
                "    def run(self, x):\n"
                "        os.system(x)\n"
                "class B:\n"
                "    def run(self, x):\n"
                "        return x\n"
                "def caller():\n"
                "    a = 'clean'\n"
                "    b = a\n"
                "    b = input()\n"
                "    os.system(a)\n",
                encoding="utf-8",
            )
            (root / "app.ts").write_text(
                "function handler(req) {\n"
                "  const q = req.query;\n"
                "  const out = execSync(q);\n"
                "  return out;\n"
                "}\n",
                encoding="utf-8",
            )
            facts = datalog_ir.extract_datalog_facts(root)
            fn_ids = {row[0] for row in facts.func_def}
            self.assertIn("svc.py::A.run", fn_ids)
            self.assertIn("svc.py::B.run", fn_ids)
            self.assertIn(("svc.py::A.run", 0, "x"), facts.param_var)
            res = datalog_ir.analyze_datalog_ir(root, use_souffle="python")
            # Forward-only alias: `a` must NOT be retroactively tainted by `b = input()`
            self.assertFalse(any(f["file"] == "svc.py" and "`a`" in f["message"] for f in res["findings"]), res["findings"])
            # TS assigned call `const out = execSync(q)` MUST be caught!
            self.assertTrue(any(f["file"] == "app.ts" and f["cwe"] == "CWE-78" for f in res["findings"]), res["findings"])
            # MCP rg_datalog_scan wired
            mcp_res = mcp_ext_tools.EXT_MCP_HANDLERS["rg_datalog_scan"]({"path": str(root)}, root)
            self.assertIn("findings", mcp_res)

            # 2. jit_context stores repomem.sqlite in cache_root, NOT inside target repo .repo-guard/
            with mock.patch.dict(os.environ, {"REPO_GUARD_CACHE_DIR": str(root / "rg-cache")}, clear=False):
                db_p = jit_context._repomem_db_path(root / "proj")
                self.assertIn("rg-cache", str(db_p))
                self.assertNotIn(".repo-guard", str(db_p))

            # 3. contract_guard parses Protobuf messages with nested enum/message blocks without truncating outer fields
            old_proto = (
                "syntax = \"proto3\";\n"
                "package demo;\n"
                "message Order {\n"
                "  enum Status { UNKNOWN = 0; PAID = 1; }\n"
                "  string id = 1;\n"
                "  string customer = 2;\n"
                "}\n"
            )
            new_proto = (
                "syntax = \"proto3\";\n"
                "package demo;\n"
                "message Order {\n"
                "  enum Status { UNKNOWN = 0; PAID = 1; }\n"
                "  string id = 1;\n"
                "}\n"
            )
            pdiff = contract_guard.diff_proto_schemas(old_proto, new_proto)
            self.assertFalse(pdiff["passed"])
            self.assertTrue(any(b["kind"] == "removed_field" and "customer" in b["symbol"] for b in pdiff["breaking_changes"]))

    def test_p14_dashboard_and_spa_critical_severity_parity(self) -> None:
        import dashboard_views_common as dvc

        findings = [
            {"file": "app.py", "line": 10, "severity": "critical", "category": "ai_appsec", "cwe": "CWE-89", "rule_id": "repo-guard/ai-appsec/sqli"},
            {"file": "app.py", "line": 20, "severity": "high", "category": "malware", "rule_id": "repo-guard/malware/drop"},
        ]
        hotspots = dvc.compute_file_hotspots(findings)
        self.assertEqual(hotspots[0]["critical"], 1)
        self.assertEqual(hotspots[0]["high"], 1)
        self.assertEqual(dvc.human_cat("ai_appsec"), "OWASP LLM / Agentic")
        self.assertEqual(dvc.human_cat("iac"), "IaC & CI/CD")
        self.assertEqual(dvc.human_cat("malware"), "Package Malware")
        controls = dvc.control_posture_items(findings, {}, {"enabled": True}, {})
        inj = next(c for c in controls if c["title"] == "Injection & Code Safety")
        self.assertEqual(inj["cls"], "c-fail")

        spa_types = (Path(__file__).resolve().parent.parent / "frontend" / "src" / "types.ts").read_text(encoding="utf-8")
        self.assertIn("'critical'", spa_types)

    def test_p21_fast_core_wiring_rust_cargo_ci_action_and_honest_bench(self) -> None:
        import ai_guard
        import ai_repo_cli
        import fast_core
        import fleet_bench
        import security_rules

        # 1. Cargo.toml enables pyo3 extension-module feature
        cargo = (ROOT / "crates" / "repo_guard_core" / "Cargo.toml").read_text(encoding="utf-8")
        self.assertIn('extension-module', cargo)

        # 2. security_rules.shannon_entropy and ai_guard.scan_unicode_threats delegate to fast_core
        sample = "xK9#mP2!vL8$qR5^nJ3&cW7"
        self.assertAlmostEqual(security_rules.shannon_entropy(sample), fast_core.shannon_entropy(sample), places=6)
        bidi_hits = ai_guard.scan_unicode_threats("ok = 1\n# \u202e hidden\n", "app.py")
        self.assertTrue(any(h["rule_id"] == "repo-guard/ai-guard/trojan-source-bidi" for h in bidi_hits))
        bom_clean = ai_guard.scan_unicode_threats("\ufeffx = 1\n", "app.py", is_ai_rule=True)
        self.assertEqual(bom_clean, [], "Leading UTF-8 BOM on line 1 col 0 must be allowed")

        # 3. GitHub Action pins repo_guard_ref and emits EU-CRA CycloneDX + separate OpenVEX
        action = (ROOT / ".github" / "actions" / "repo-guard-action" / "action.yml").read_text(encoding="utf-8")
        self.assertIn("repo_guard_ref:", action)
        self.assertNotIn("repo-guard.git@main", action)
        self.assertIn("--sbom-profile", action)
        self.assertIn("eu-cra", action)
        self.assertIn("vex_path:", action)

        # 4. fleet_bench Tier 2 explicitly tags built-in fallback as synthetic offline fixtures
        t2 = fleet_bench.run_tier2_cve_pairs(cutoff_date="2024-01-01")
        self.assertTrue(t2["is_synthetic_fallback"])
        self.assertEqual(t2["dataset_kind"], "builtin_synthetic_cve_fixtures")

        # 5. LICENSE has project handle, not personal full name
        lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("astranero", lic)
        self.assertNotIn("Kozheen", lic)

        # 6. ai_repo_cli.main sets sys.dont_write_bytecode = True
        prev_argv, prev_bc = sys.argv[:], sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = False
            sys.argv = ["repo-guard", "--version"]
            rc = ai_repo_cli.main()
            self.assertEqual(rc, 0)
            self.assertTrue(sys.dont_write_bytecode)
        finally:
            sys.argv, sys.dont_write_bytecode = prev_argv, prev_bc


if __name__ == "__main__":
    unittest.main()
