#!/usr/bin/env python3
"""End-to-end tests for v3 flagship upgrades: cross-file taint, 22+ codemods + test proof,
live anti-slopsquatting cooldown gate, `repo-guard doctor`, and external 56-case benchmark."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "benchmark"))

import dashboard_server  # noqa: E402
import slopsquat_guard  # noqa: E402
import taint_engine  # noqa: E402
import workbench_ops  # noqa: E402


class TestCrossFileTaintAndBoundaryHonesty(unittest.TestCase):
    """Verify multi-hop Python & JS/TS cross-file taint and explicit Boundary Honesty reporting."""

    def test_python_three_hop_sqli_and_sanitizer_suppression(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            (r / "db.py").write_text('def run(cur, uid):\n    return cur.execute(f"SELECT * FROM t WHERE id={uid}")\n', encoding="utf-8")
            (r / "svc.py").write_text("from db import run\ndef get_row(cur, uid):\n    return run(cur, uid)\n", encoding="utf-8")
            (r / "api.py").write_text(
                'from svc import get_row\n'
                '@app.get("/bad")\n'
                'def bad(cur, user_id):\n'
                '    return get_row(cur, user_id)\n'
                '@app.get("/good")\n'
                'def good(cur, user_id):\n'
                '    return get_row(cur, int(user_id))\n'
                'def refl(obj, k):\n'
                '    return getattr(obj, k)()\n',
                encoding="utf-8",
            )
            rep = taint_engine.analyze_cross_file_taint(r)
            self.assertEqual(len(rep["cross_file_findings"]), 1)
            f = rep["cross_file_findings"][0]
            self.assertEqual(f["cwe"], "CWE-89")
            self.assertIn("api.py", f["message"])
            self.assertIn("svc.py", f["message"])
            self.assertIn("db.py", f["message"])
            self.assertGreaterEqual(rep["boundary_honesty"]["total_warnings"], 1)
            self.assertEqual(rep["boundary_honesty"]["warnings"][0]["symbol"], "getattr")

    def test_js_cross_file_xss_and_safe_textcontent(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = pathlib.Path(tmp)
            (r / "dom.ts").write_text(
                "export function unsafeRender(html: string) { el.innerHTML = html; }\n"
                "export function safeRender(txt: string) { el.textContent = txt; }\n",
                encoding="utf-8",
            )
            (r / "page.ts").write_text(
                "import { unsafeRender, safeRender } from './dom';\n"
                "export function init() {\n"
                "  const q = location.search;\n"
                "  unsafeRender(q);\n"
                "  safeRender(q);\n"
                "}\n",
                encoding="utf-8",
            )
            rep = taint_engine.analyze_cross_file_taint(r)
            self.assertEqual(len(rep["cross_file_findings"]), 1)
            self.assertEqual(rep["cross_file_findings"][0]["cwe"], "CWE-79")


class TestExpandedCodemodsAndTestProof(unittest.TestCase):
    """Verify expanded deterministic codemods and real local pytest proof + auto-revert."""

    def test_expanded_codemods_cover_python_js_gh_actions_and_docker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # 1. eval() auto-inserts `import ast`
            py_eval = root / "calc.py"
            py_eval.write_text("def f(x):\n    return eval(x)\n", encoding="utf-8")
            p1 = workbench_ops.preview_autofix(root, {"file": "calc.py", "line": 2, "category": "security", "message": "eval"})
            self.assertTrue(p1["available"])
            self.assertIn("import ast\n", p1["new_text"])
            self.assertIn("ast.literal_eval(x)", p1["new_text"])

            # 2. requests.get missing timeout=
            py_req = root / "net.py"
            py_req.write_text('import requests\ndef pull(u):\n    return requests.get(u)\n', encoding="utf-8")
            p2 = workbench_ops.preview_autofix(root, {"file": "net.py", "line": 3, "category": "security", "message": "missing timeout"})
            self.assertTrue(p2["available"])
            self.assertIn("timeout=30)", p2["new_text"])

            # 3. Unused single import deletion
            py_imp = root / "unused.py"
            py_imp.write_text("import os\nimport sys\nprint(sys.version)\n", encoding="utf-8")
            p3 = workbench_ops.preview_autofix(root, {"file": "unused.py", "line": 1, "category": "convention", "message": "Unused import 'os'"})
            self.assertTrue(p3["available"])
            self.assertNotIn("import os", p3["new_text"])
            self.assertIn("import sys", p3["new_text"])

            # 4. GitHub Actions SHA pinning
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf = wf_dir / "ci.yml"
            wf.write_text("steps:\n  - uses: actions/checkout@v4\n", encoding="utf-8")
            p4 = workbench_ops.preview_autofix(root, {"file": ".github/workflows/ci.yml", "line": 2, "category": "supply_chain", "message": "not pinned"})
            self.assertTrue(p4["available"])
            self.assertIn("11d5960a326750d5838078e36cf38b85af677262", p4["new_text"])

            # 5. JS innerHTML -> textContent
            js_f = root / "ui.ts"
            js_f.write_text("function show(s: string) { el.innerHTML = s; }\n", encoding="utf-8")
            p5 = workbench_ops.preview_autofix(root, {"file": "ui.ts", "line": 1, "category": "security", "message": "XSS"})
            self.assertTrue(p5["available"])
            self.assertIn("el.textContent = s", p5["new_text"])

            # 6. Dockerfile missing USER -> USER nonroot
            df = root / "Dockerfile"
            df.write_text("FROM python:3.12-slim\nCOPY . /app\n", encoding="utf-8")
            p6 = workbench_ops.preview_autofix(root, {"file": "Dockerfile", "line": 1, "category": "ai_guard", "message": "Missing non-root USER"})
            self.assertTrue(p6["available"])
            self.assertIn("USER nonroot", p6["new_text"])

    def test_local_test_proof_passes_and_auto_reverts_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src").mkdir()
            (root / "tests").mkdir()
            mod = root / "src" / "math_mod.py"
            mod.write_text("def val():\n    return eval('1 + 1')\n", encoding="utf-8")
            (root / "tests" / "test_math_mod.py").write_text(
                "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'src'))\n"
                "import math_mod\ndef test_val():\n    assert math_mod.val() == 2\n",
                encoding="utf-8",
            )
            # Apply a patch that breaks the test (`eval('1 + 1')` -> `ast.literal_eval('1 + 1')` raises ValueError!)
            prev = workbench_ops.preview_autofix(root, {"file": "src/math_mod.py", "line": 2, "category": "security", "message": "eval"})
            applied = workbench_ops.apply_autofix(
                root, rel_file="src/math_mod.py", new_text=prev["new_text"], expected_sha256=prev["file_sha256"],
            )
            self.assertTrue(applied["ok"])

            # Verify tests fail and auto_revert restores the original working file cleanly!
            proof_fail = workbench_ops.verify_autofix_tests(
                root, rel_file="src/math_mod.py", revert_id=applied["revert_id"], auto_revert_on_fail=True,
            )
            self.assertEqual(proof_fail["status"], "failed")
            self.assertTrue(proof_fail["auto_reverted"])
            self.assertIn("eval('1 + 1')", mod.read_text(encoding="utf-8"))

            # Now test passing proof via authenticated HTTP POST /api/autofix/verify-tests
            server, state = dashboard_server.create_workbench_server(
                root.parent, initial_project=root, host="127.0.0.1", port=0, include_sca=False, watch_enabled=False,
            )
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/autofix/verify-tests",
                    data=json.dumps({"project": str(root), "file": "src/math_mod.py"}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-RG-Token": state.auth_token},
                    method="POST",
                )
                with opener.open(req, timeout=20) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(body["status"], "passed")
                    self.assertTrue(body["passed"])
            finally:
                server.shutdown()
                server.server_close()
                t.join(timeout=5)


class TestSlopsquatGuardAndDoctor(unittest.TestCase):
    """Verify live anti-slopsquatting cooldown verdicts and 7-point `repo-guard doctor`."""

    def test_hallucinated_and_young_packages_are_blocked_or_warned(self):
        # 1. Mocked HTTP 404 on PyPI + exists on npm -> block + cross-ecosystem collision
        def fake_query(eco: str, name: str, timeout: float = 4.0):
            if eco.lower() == "pypi":
                return {"checked": True, "exists": False}
            return {"checked": True, "exists": True, "age_days": 500, "has_repo_url": True}

        with mock.patch.object(slopsquat_guard, "_query_registry", side_effect=fake_query), \
             mock.patch.object(slopsquat_guard, "_load_cache", return_value={}), \
             mock.patch.object(slopsquat_guard, "_save_cache"):
            res = slopsquat_guard.verify_package("PyPI", "starlette-fake-hallucination", allow_network=True)
            self.assertEqual(res["verdict"], "block")
            self.assertFalse(res["safe"])
            self.assertTrue(res["cross_ecosystem_collision"])

        # 2. Brand-new 3-day-old package with no linked repo -> block
        with mock.patch.object(
            slopsquat_guard, "_query_registry",
            return_value={"checked": True, "exists": True, "age_days": 3, "has_repo_url": False},
        ), mock.patch.object(slopsquat_guard, "_load_cache", return_value={}), \
           mock.patch.object(slopsquat_guard, "_save_cache"):
            res_young = slopsquat_guard.verify_package("PyPI", "brand-new-pkg", allow_network=True, cooldown_days=30)
            self.assertEqual(res_young["verdict"], "block")

        # 3. 12-day-old package with repo URL -> warn (cooldown advisory)
        with mock.patch.object(
            slopsquat_guard, "_query_registry",
            return_value={"checked": True, "exists": True, "age_days": 12, "has_repo_url": True},
        ), mock.patch.object(slopsquat_guard, "_load_cache", return_value={}), \
           mock.patch.object(slopsquat_guard, "_save_cache"):
            res_warn = slopsquat_guard.verify_package("npm", "recent-lib", allow_network=True, cooldown_days=30)
            self.assertEqual(res_warn["verdict"], "warn")
            self.assertTrue(len(res_warn["warnings"]) >= 1)

    def test_doctor_reports_healthy_setup_and_external_benchmark_scores_high(self):
        doc = slopsquat_guard.run_doctor(ROOT)
        self.assertTrue(doc["ok"])
        self.assertEqual(len(doc["checks"]), 9)
        self.assertTrue(isinstance(doc.get("bridges"), list) and len(doc["bridges"]) >= 10)

        import run_external_benchmark
        bench = run_external_benchmark.run_all()
        self.assertGreaterEqual(bench["overall"]["f1"], 0.95)
        self.assertLessEqual(bench["overall"]["fpr"], 0.05)


if __name__ == "__main__":
    unittest.main()
