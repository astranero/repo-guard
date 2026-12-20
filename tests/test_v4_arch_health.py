#!/usr/bin/env python3
"""Unit tests for repo-guard v4.0 Architecture Quality & Anti-Lasagna Clean-Code analysis."""
from __future__ import annotations

import math
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import arch_health  # noqa: E402
import ts_engine  # noqa: E402


def _write_files(root: pathlib.Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


class TestClassCohesionAndGodClass(unittest.TestCase):
    """Verify LCOM4 connected-component cohesion and God-Class detection."""

    def test_cohesive_lcom4_one_class_is_not_flagged(self) -> None:
        code = (
            "class LedgerAccount:\n"
            "    def __init__(self, balance: float):\n"
            "        self._balance = balance\n"
            "        self._entries = []\n"
            "    def __repr__(self) -> str:\n"
            "        return f'LedgerAccount({self._balance})'\n"
            "    def __str__(self) -> str:\n"
            "        return repr(self)\n"
            "    def deposit(self, amt: float) -> None:\n"
            "        self._balance += amt\n"
            "        self._record('deposit', amt)\n"
            "    def withdraw(self, amt: float) -> None:\n"
            "        self._balance -= amt\n"
            "        self._record('withdraw', -amt)\n"
            "    def _record(self, kind: str, amt: float) -> None:\n"
            "        self._entries.append((kind, amt, self._balance))\n"
            "    def summary(self) -> dict:\n"
            "        return {'balance': self._balance, 'count': len(self._entries)}\n"
            "    def history(self) -> list:\n"
            "        return list(self._entries)\n"
            "    def is_overdrawn(self) -> bool:\n"
            "        return self._balance < 0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {"src/ledger.py": code})
            res = arch_health.analyze_class_cohesion(root)
            self.assertEqual(len(res["classes"]), 1)
            cls_rec = res["classes"][0]
            self.assertEqual(cls_rec["class"], "LedgerAccount")
            self.assertEqual(cls_rec["methods"], 6)
            self.assertEqual(cls_rec["lcom4"], 1)
            self.assertFalse(cls_rec["is_god_class"])
            self.assertEqual(res["findings"], [])

    def test_split_responsibility_lcom4_three_class_is_flagged(self) -> None:
        # __init__ touches every attr, but dunders are excluded so LCOM4 == 3.
        code = (
            "class KitchenSink:\n"
            "    def __init__(self):\n"
            "        self.db = None\n"
            "        self.mailer = None\n"
            "        self.cache = {}\n"
            "    def load_user(self, uid):\n"
            "        return self.db.get(uid)\n"
            "    def save_user(self, uid, val):\n"
            "        self.db.set(uid, val)\n"
            "    def send_welcome(self, addr):\n"
            "        self.mailer.send(addr, 'hi')\n"
            "    def send_reset(self, addr):\n"
            "        self.mailer.send(addr, 'reset')\n"
            "    def cache_get(self, k):\n"
            "        return self.cache.get(k)\n"
            "    def cache_put(self, k, v):\n"
            "        self.cache[k] = v\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {"src/sink.py": code})
            res = arch_health.analyze_class_cohesion(root)
            self.assertEqual(len(res["classes"]), 1)
            self.assertEqual(res["classes"][0]["lcom4"], 3)
            self.assertEqual(res["classes"][0]["methods"], 6)
            self.assertEqual(len(res["findings"]), 1)
            hit = res["findings"][0]
            self.assertEqual(hit["category"], "architecture_violation")
            self.assertEqual(hit["rule_id"], "repo-guard/arch/lcom4")

    def test_god_class_flagged_high(self) -> None:
        lines = ["class MegaController:"]
        for i in range(8):
            lines.append(f"    def alpha_{i}(self):")
            lines.extend([f"        x_{j} = self.alpha_state + {j}" for j in range(18)])
            lines.append("        return x_0")
        for i in range(8):
            lines.append(f"    def beta_{i}(self):")
            lines.extend([f"        y_{j} = self.beta_state + {j}" for j in range(18)])
            lines.append("        return y_0")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {"src/mega.py": "\n".join(lines) + "\n"})
            res = arch_health.analyze_class_cohesion(root)
            rec = res["classes"][0]
            self.assertGreaterEqual(rec["methods"], 15)
            self.assertGreaterEqual(rec["lines"], 300)
            self.assertEqual(rec["lcom4"], 2)
            self.assertTrue(rec["is_god_class"])
            self.assertEqual(len(res["findings"]), 1)
            self.assertEqual(res["findings"][0]["rule_id"], "repo-guard/arch/god-class")
            self.assertEqual(res["findings"][0]["severity"], "high")

    def test_typescript_lcom4_tree_sitter_and_regex_fallback(self) -> None:
        ts_code = (
            "export class SplitService {\n"
            "  constructor() { this.db = null; this.mail = null; this.log = null; }\n"
            "  load() { return this.db; }\n"
            "  save() { this.db = 1; }\n"
            "  notify() { return this.mail; }\n"
            "  blast() { this.mail = 2; }\n"
            "  trace() { return this.log; }\n"
            "  flush() { this.log = 3; }\n"
            "}\n"
            "export class CohesiveBox {\n"
            "  constructor() { this.items = []; }\n"
            "  add(x: number) { this.items.push(x); }\n"
            "  count() { return this.items.length; }\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {"src/svc.ts": ts_code})
            res = arch_health.analyze_class_cohesion(root)
            by_name = {c["class"]: c for c in res["classes"]}
            self.assertEqual(by_name["SplitService"]["lcom4"], 3)
            self.assertEqual(by_name["CohesiveBox"]["lcom4"], 1)
            self.assertEqual([f["rule_id"] for f in res["findings"]], ["repo-guard/arch/lcom4"])

            # Verify regex fallback produces identical LCOM4 results when Tree-sitter is absent.
            with mock.patch.object(ts_engine, "_parse_bytes", return_value=(None, b"")):
                fallback = arch_health.analyze_class_cohesion(root)
            fb_by_name = {c["class"]: c for c in fallback["classes"]}
            self.assertEqual(fb_by_name["SplitService"]["lcom4"], 3)
            self.assertEqual(fb_by_name["CohesiveBox"]["lcom4"], 1)


class TestRobertMartinMetricsAndSDP(unittest.TestCase):
    """Verify Ca, Ce, Instability I, Abstractness A, Distance D, SDP violations, and Hubs."""

    def test_sdp_violation_and_abstractness_metrics(self) -> None:
        files = {
            # Stable core (ca=4, ce=1 -> I=0.20 <= 0.25) depends on volatile leaf!
            "src/core.py": (
                "from abc import ABC, abstractmethod\n"
                "import leaf\n"
                "class Store(ABC):\n"
                "    @abstractmethod\n"
                "    def get(self): ...\n"
                "def boot():\n"
                "    return leaf.run()\n"
            ),
            # 4 dependents make core stable (ca=4).
            "src/app_a.py": "import core\n",
            "src/app_b.py": "import core\n",
            "src/app_c.py": "import core\n",
            "src/app_d.py": "import core\n",
            # Volatile leaf: imported only by core (ca=1), imports 4 leaves (ce=4) -> I=0.80 >= 0.80.
            "src/leaf.py": "import d1, d2, d3, d4\ndef run():\n    return 1\n",
            "src/d1.py": "X = 1\n",
            "src/d2.py": "X = 2\n",
            "src/d3.py": "X = 3\n",
            "src/d4.py": "X = 4\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res = arch_health.compute_module_metrics(root)
            core_m = res["modules"]["src/core.py"]
            leaf_m = res["modules"]["src/leaf.py"]
            self.assertEqual(core_m["ca"], 4)
            self.assertEqual(core_m["ce"], 1)
            self.assertAlmostEqual(core_m["instability"], 0.2, places=3)
            self.assertAlmostEqual(core_m["abstractness"], 0.5, places=3)
            self.assertAlmostEqual(core_m["distance"], 0.3, places=3)
            self.assertEqual(leaf_m["ca"], 1)
            self.assertEqual(leaf_m["ce"], 4)
            self.assertAlmostEqual(leaf_m["instability"], 0.8, places=3)

            sdp_hits = [f for f in res["findings"] if f["rule_id"] == "repo-guard/arch/sdp-violation"]
            self.assertEqual(len(sdp_hits), 1)
            self.assertEqual(sdp_hits[0]["file"], "src/core.py")
            self.assertEqual(sdp_hits[0]["target"], "src/leaf.py")

    def test_high_blast_radius_hub_detection(self) -> None:
        edges: dict[str, set[str]] = {"src/hub.py": {f"src/dep_{i}.py" for i in range(8)}}
        for i in range(8):
            edges[f"src/dep_{i}.py"] = set()
        for i in range(10):
            edges[f"src/caller_{i}.py"] = {"src/hub.py"}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {m: "def f():\n    return 1\n" for m in edges})
            res = arch_health.compute_module_metrics(root, edges=edges)
            hub_hits = [f for f in res["findings"] if f["rule_id"] == "repo-guard/arch/hub-module"]
            self.assertEqual(len(hub_hits), 1)
            self.assertEqual(hub_hits[0]["file"], "src/hub.py")
            self.assertEqual(hub_hits[0]["severity"], "high")


class TestBoundariesAndCommunities(unittest.TestCase):
    """Verify private cross-module imports and unsupervised LPA community modularity."""

    def test_private_import_flagged_in_src_but_allowed_in_tests(self) -> None:
        files = {
            "src/provider.py": "def public_api():\n    return _internal_helper()\ndef _internal_helper():\n    return 42\n",
            "src/consumer.py": "from provider import _internal_helper\ndef use():\n    return _internal_helper()\n",
            "src/clean_user.py": "from provider import public_api\ndef ok():\n    return public_api()\n",
            "tests/test_provider.py": "from provider import _internal_helper\ndef test_h():\n    assert _internal_helper() == 42\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res = arch_health.analyze_boundaries(root)
            priv_hits = [f for f in res["findings"] if f["rule_id"] == "repo-guard/arch/private-import"]
            self.assertEqual(len(priv_hits), 1)
            self.assertEqual(priv_hits[0]["file"], "src/consumer.py")
            self.assertEqual(priv_hits[0]["symbol"], "_internal_helper")

    def test_private_submodule_allowed_in_package_init_but_flagged_cross_dir(self) -> None:
        files = {
            "src/pkg/__init__.py": "from ._internal import PublicApi\n",
            "src/pkg/_internal.py": "class PublicApi:\n    pass\n",
            "src/other/caller.py": "from pkg._internal import PublicApi\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res = arch_health.analyze_boundaries(root)
            priv_hits = [f for f in res["findings"] if f["rule_id"] == "repo-guard/arch/private-import"]
            self.assertEqual(len(priv_hits), 1)
            self.assertEqual(priv_hits[0]["file"], "src/other/caller.py")

    def test_community_detection_modularity_and_boundary_leakage(self) -> None:
        # Two dense triangles in auth/ and billing/ with zero cross-dir edges -> Q == 0.5, leakage == 0.0
        files = {
            "src/auth/a1.py": "from auth import a2, a3\n",
            "src/auth/a2.py": "from auth import a3\n",
            "src/auth/a3.py": "from auth import a1\n",
            "src/billing/b1.py": "from billing import b2, b3\n",
            "src/billing/b2.py": "from billing import b3\n",
            "src/billing/b3.py": "from billing import b1\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res1 = arch_health.analyze_boundaries(root)
            res2 = arch_health.analyze_boundaries(root)
            self.assertEqual(res1["communities"], res2["communities"])
            self.assertEqual(len(res1["communities"]), 2)
            self.assertAlmostEqual(res1["modularity_q"], 0.5, places=3)
            self.assertEqual(res1["boundary_leakage_ratio"], 0.0)
            self.assertEqual(res1["cross_dir_edges"], 0)
            self.assertGreater(res1["intra_dir_edges"], 0)

            # Add one cross-directory bridge -> still 2 natural communities, leakage > 0, Q > 0.30.
            (root / "src/billing/b1.py").write_text(
                "from billing import b2, b3\nfrom auth import a1\n", encoding="utf-8",
            )
            bridged = arch_health.analyze_boundaries(root)
            self.assertEqual(len(bridged["communities"]), 2)
            self.assertGreater(bridged["modularity_q"], 0.30)
            self.assertEqual(bridged["cross_dir_edges"], 1)
            self.assertGreater(bridged["boundary_leakage_ratio"], 0.0)


class TestHiddenLogicalCoupling(unittest.TestCase):
    """Verify temporal vs static import cross-reference for hidden logical coupling."""

    def test_hidden_coupling_flags_unrelated_dirs_and_ignores_tests_and_imports(self) -> None:
        edges = {
            "src/billing/tax.py": set(),
            "src/notify/email.py": set(),
            "src/api/routes.py": {"src/domain/orders.py"},
            "src/domain/orders.py": {"src/db/store.py"},
            "src/db/store.py": set(),
            "src/foo.py": set(),
            "tests/test_foo.py": {"src/foo.py"},
        }
        forensics = {
            "available": True,
            "change_coupling": [
                # True hidden coupling: unrelated dirs, no static import edge, 75% across 6 commits.
                {"file_a": "src/billing/tax.py", "file_b": "src/notify/email.py", "shared_commits": 6, "coupling_pct": 75.0},
                # Test-to-source pair -> MUST be ignored.
                {"file_a": "src/foo.py", "file_b": "tests/test_foo.py", "shared_commits": 8, "coupling_pct": 100.0},
                # Direct static import -> MUST be ignored.
                {"file_a": "src/api/routes.py", "file_b": "src/domain/orders.py", "shared_commits": 7, "coupling_pct": 85.0},
                # 1-hop static import (routes -> orders -> store) -> MUST be ignored.
                {"file_a": "src/api/routes.py", "file_b": "src/db/store.py", "shared_commits": 5, "coupling_pct": 70.0},
                # Below 55% coupling threshold -> MUST be ignored.
                {"file_a": "src/billing/tax.py", "file_b": "src/foo.py", "shared_commits": 5, "coupling_pct": 45.0},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            res = arch_health.detect_hidden_coupling(pathlib.Path(tmp), forensics=forensics, edges=edges)
            self.assertEqual(len(res["pairs"]), 1)
            self.assertEqual(res["pairs"][0]["file_a"], "src/billing/tax.py")
            self.assertEqual(res["pairs"][0]["file_b"], "src/notify/email.py")
            self.assertTrue(res["pairs"][0]["different_directories"])
            self.assertEqual(len(res["findings"]), 1)
            self.assertEqual(res["findings"][0]["rule_id"], "repo-guard/arch/hidden-coupling")


class TestCleanCodeDepthAndUnifiedHealth(unittest.TestCase):
    """Verify shallow-wrapper lasagna guard, AST error-idiom checks, churn hotspots & unified report."""

    def test_shallow_wrapper_lasagna_flagged_only_above_threshold(self) -> None:
        lasagna = (
            "def f1(x): return core(x)\n"
            "def f2(x): return core(x)\n"
            "def f3(x):\n    '''Wrap core.'''\n    return core(x)\n"
            "def f4(x):\n    res = core(x)\n    return res\n"
            "def f5(x): return core(x)\n"
            "def real_work(items):\n"
            "    total = 0\n"
            "    for it in items:\n"
            "        if it > 0:\n"
            "            total += it * 2\n"
            "    return total\n"
        )
        clean_mod = (
            "def f1(x): return core(x)\n"
            "def f2(x): return core(x)\n"
            "def real_a(xs):\n    out = []\n    for x in xs:\n        out.append(x + 1)\n    return out\n"
            "def real_b(xs):\n    out = []\n    for x in xs:\n        out.append(x * 2)\n    return out\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {"src/lasagna.py": lasagna, "src/deep.py": clean_mod})
            res = arch_health.analyze_clean_code_depth(root, forensics={"hotspots": []})
            shallow_hits = [f for f in res["findings"] if f["rule_id"] == "repo-guard/arch/shallow-wrappers"]
            self.assertEqual(len(shallow_hits), 1)
            self.assertEqual(shallow_hits[0]["file"], "src/lasagna.py")
            self.assertEqual(res["shallow_modules"][0]["shallow_wrappers"], 5)

    def test_ast_error_idioms_ignores_docstring_unwrapping_and_flags_real_drift(self) -> None:
        docstring_clean = (
            "def decode_envelope(raw: str) -> str:\n"
            '    """Responsible for unwrapping payloads without panic or throwing raw error text."""\n'
            "    if not raw:\n"
            "        raise ValueError('empty payload')\n"
            "    return raw.strip()\n"
            "def ignore_syntax(src: str) -> None:\n"
            "    try:\n"
            "        compile(src, '<x>', 'exec')\n"
            "    except SyntaxError:\n"
            "        return\n"
        )
        mixed_drift = (
            "def strict_parse(s: str) -> int:\n"
            "    if not s:\n"
            "        raise ValueError('missing')\n"
            "    return int(s)\n"
            "def legacy_parse(s: str):\n"
            "    if not s:\n"
            "        return None, 'missing input'\n"
            "    return int(s), None\n"
        )
        silent_swallow = (
            "def risky(fn):\n"
            "    try:\n"
            "        fn()\n"
            "    except Exception:\n"
            "        pass\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "src/clean_doc.py": docstring_clean,
                "src/mixed.py": mixed_drift,
                "src/swallow.py": silent_swallow,
            })
            res = arch_health.analyze_clean_code_depth(root, forensics={"hotspots": []})
            flagged_files = {
                f["file"] for f in res["findings"] if f["rule_id"] == "repo-guard/arch/error-idiom-drift"
            }
            self.assertNotIn("src/clean_doc.py", flagged_files)
            self.assertIn("src/mixed.py", flagged_files)
            self.assertIn("src/swallow.py", flagged_files)

    def test_churn_weighted_complexity_and_unified_entrypoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "src/hot.py": "def compute(x):\n    return x + 1\n",
                "src/legacy.py": "def old_calc(x):\n    return x - 1\n",
            })
            forensics = {
                "available": True,
                "hotspots": [
                    {"file": "src/hot.py", "commits": 31, "cx_points": 0},
                    {"file": "src/legacy.py", "commits": 0, "cx_points": 0},
                ],
                "change_coupling": [],
            }
            ext_findings = [
                {"file": "src/hot.py", "severity": "high", "category": "complexity", "message": "high CC"},
                {"file": "src/legacy.py", "severity": "high", "category": "complexity", "message": "high CC"},
            ]
            rep = arch_health.analyze_architecture_health(root, forensics=forensics, findings=ext_findings)
            for key in ("architecture_health_score", "findings", "module_metrics", "cohesion", "communities", "hidden_coupling", "summary"):
                self.assertIn(key, rep)
            self.assertEqual(rep["architecture_health_score"], 100.0)
            hotspots = rep["clean_code_depth"]["churn_weighted_hotspots"]
            self.assertEqual(hotspots[0]["file"], "src/hot.py")
            self.assertEqual(hotspots[1]["file"], "src/legacy.py")
            self.assertAlmostEqual(hotspots[0]["hotspot_weighted_risk"], 10.0 * (1.0 + math.log2(32.0)), places=2)
            self.assertAlmostEqual(hotspots[1]["hotspot_weighted_risk"], 10.0, places=2)

    def test_typescript_abstractness_and_degraded_health_score(self) -> None:
        files = {
            "src/contracts.ts": (
                "export interface Repo { get(id: string): void; }\n"
                "export type RecordId = string;\n"
                "export abstract class BaseRepo { abstract save(): void; }\n"
                "export class ImplRepo { save() {} }\n"
            ),
            "src/provider.py": "def _secret():\n    return 1\n",
            "src/leaker.py": "from provider import _secret\ndef run():\n    return _secret()\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            rep = arch_health.analyze_architecture_health(root, forensics={"hotspots": [], "change_coupling": []})
            ts_mod = rep["module_metrics"]["src/contracts.ts"]
            self.assertAlmostEqual(ts_mod["abstractness"], 0.75, places=3)
            self.assertLess(rep["architecture_health_score"], 100.0)
            self.assertGreaterEqual(rep["architecture_health_score"], 0.0)
            self.assertGreaterEqual(rep["summary"]["total_findings"], 1)


if __name__ == "__main__":
    unittest.main()
