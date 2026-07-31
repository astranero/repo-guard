#!/usr/bin/env python3
"""Tests for SPEC §2.3 — import graph, cycle detection, layer rules."""
import json
import pathlib
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

import dep_graph as dg  # noqa: E402
import drift_detector as dd  # noqa: E402


def mkproj(files: dict) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class TestGraphBuild(unittest.TestCase):
    def test_python_absolute_and_package_member(self):
        root = mkproj({
            "pkg/__init__.py": "",
            "pkg/mod.py": "def f(): pass\n",
            "main.py": "from pkg import mod\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertIn("pkg/mod.py", edges["main.py"])

    def test_python_relative_import(self):
        root = mkproj({
            "pkg/__init__.py": "",
            "pkg/a.py": "from .b import g\n",
            "pkg/b.py": "def g(): pass\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertIn("pkg/b.py", edges["pkg/a.py"])

    def test_third_party_and_stdlib_are_not_edges(self):
        root = mkproj({"m.py": "import os\nfrom dataclasses import dataclass\nimport requests\n"})
        edges, _ = dg.build_graph(root)
        self.assertEqual(edges["m.py"], set())

    def test_typescript_relative(self):
        root = mkproj({
            "m1.ts": "import {a} from './m2';\n",
            "m2.ts": "export const a = 1;\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertIn("m2.ts", edges["m1.ts"])

    def test_ts_bare_specifier_ignored(self):
        root = mkproj({"m.ts": "import React from 'react';\n"})
        edges, _ = dg.build_graph(root)
        self.assertEqual(edges["m.ts"], set())

    def test_project_file_does_not_shadow_stdlib(self):
        """Regression: a project file named `types.py` must not capture stdlib
        `from types import ...`. This bug fabricated a 15-module cycle in click."""
        root = mkproj({
            "src/pkg/types.py": "class T: pass\n",
            "src/pkg/_compat.py": "from types import TracebackType\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertEqual(edges["src/pkg/_compat.py"], set())

    def test_source_root_relative_key_still_resolves(self):
        """`src/` is a source root, so `from pkg.types import T` must resolve."""
        root = mkproj({
            "src/pkg/__init__.py": "",
            "src/pkg/types.py": "class T: pass\n",
            "src/app.py": "from pkg.types import T\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertIn("src/pkg/types.py", edges["src/app.py"])

    def test_type_checking_import_is_not_an_edge(self):
        """Regression: `if TYPE_CHECKING:` imports exist to BREAK runtime cycles;
        counting them fabricated an 11-module cycle in click."""
        root = mkproj({
            "core.py": "from helpers import pop\n",
            "helpers.py": ("import typing as t\n"
                           "if t.TYPE_CHECKING:\n    from core import Ctx\n"
                           "def pop(): pass\n"),
        })
        edges, _ = dg.build_graph(root)
        self.assertEqual(dg.find_cycles(edges), [])

    def test_function_level_import_is_not_an_edge(self):
        """Lazy imports inside functions are a cycle-breaking technique."""
        root = mkproj({
            "x.py": "import y\n",
            "y.py": "def f():\n    import x\n    return x\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertEqual(dg.find_cycles(edges), [])

    def test_platform_conditional_module_level_import_counts(self):
        """A real module-level import under `if sys.platform...` IS an edge."""
        root = mkproj({
            "a.py": "import sys\nif sys.platform.startswith('win'):\n    import b\n",
            "b.py": "import a\n",
        })
        edges, _ = dg.build_graph(root)
        self.assertEqual(dg.find_cycles(edges), [["a.py", "b.py"]])

    def test_syntax_error_file_falls_back_without_crashing(self):
        root = mkproj({"bad.py": "def broken(\nimport os\n"})
        edges, _ = dg.build_graph(root)
        self.assertIn("bad.py", edges)


class TestCycles(unittest.TestCase):
    def test_two_node_cycle(self):
        edges = {"a.py": {"b.py"}, "b.py": {"a.py"}}
        self.assertEqual(dg.find_cycles(edges), [["a.py", "b.py"]])

    def test_three_node_cycle(self):
        edges = {"x": {"y"}, "y": {"z"}, "z": {"x"}}
        self.assertEqual(dg.find_cycles(edges), [["x", "y", "z"]])

    def test_acyclic_has_no_cycles(self):
        edges = {"a": {"b"}, "b": {"c"}, "c": set()}
        self.assertEqual(dg.find_cycles(edges), [])

    def test_self_loop(self):
        self.assertEqual(dg.find_cycles({"a": {"a"}}), [["a"]])

    def test_deep_chain_no_recursion_error(self):
        n = 3000
        edges = {f"m{i}": {f"m{i+1}"} for i in range(n)}
        edges[f"m{n}"] = set()
        self.assertEqual(dg.find_cycles(edges), [])  # iterative Tarjan, no stack overflow

    def test_disjoint_cycles_both_found(self):
        edges = {"a": {"b"}, "b": {"a"}, "c": {"d"}, "d": {"c"}}
        self.assertEqual(len(dg.find_cycles(edges)), 2)


class TestLayers(unittest.TestCase):
    LAYERS = [
        {"name": "api", "path": "api/", "may_depend_on": ["domain"]},
        {"name": "domain", "path": "domain/", "may_depend_on": []},
        {"name": "infra", "path": "infra/", "may_depend_on": ["domain"]},
    ]

    def test_allowed_edge_not_flagged(self):
        edges = {"api/r.py": {"domain/s.py"}}
        self.assertEqual(dg.layer_violations(edges, self.LAYERS), [])

    def test_disallowed_edge_flagged(self):
        edges = {"domain/s.py": {"infra/db.py"}}
        v = dg.layer_violations(edges, self.LAYERS)
        self.assertEqual(len(v), 1)
        self.assertEqual(v[0][2:], ("domain", "infra"))

    def test_same_layer_always_allowed(self):
        edges = {"domain/a.py": {"domain/b.py"}}
        self.assertEqual(dg.layer_violations(edges, self.LAYERS), [])

    def test_no_layers_configured_is_noop(self):
        self.assertEqual(dg.layer_violations({"a": {"b"}}, []), [])

    def test_unlayered_file_ignored(self):
        edges = {"scripts/x.py": {"infra/db.py"}}
        self.assertEqual(dg.layer_violations(edges, self.LAYERS), [])


class TestDriftIntegration(unittest.TestCase):
    def test_cycle_reported_as_high(self):
        root = mkproj({"a.py": "import b\ndef f(): pass\n", "b.py": "import a\ndef g(): pass\n"})
        rep = dd.DriftDetector(root).analyze_files([root / "a.py", root / "b.py"])
        cyc = [f for f in rep.findings if f.category == "circular_dependency"]
        self.assertEqual(len(cyc), 1)
        self.assertEqual(cyc[0].severity, "high")

    def test_layer_violation_from_config(self):
        root = mkproj({
            "api/r.py": "from domain import s\n",
            "domain/s.py": "from infra import db\n",
            "infra/db.py": "def q(): pass\n",
            ".ai/config.json": json.dumps({"architecture": {"layers": TestLayers.LAYERS}}),
        })
        files = [root / p for p in ("api/r.py", "domain/s.py", "infra/db.py")]
        rep = dd.DriftDetector(root).analyze_files(files)
        viol = [f for f in rep.findings if f.category == "architecture_violation"]
        self.assertEqual(len(viol), 1)
        self.assertIn("domain → infra", viol[0].message)

    def test_clean_project_has_no_arch_findings(self):
        root = mkproj({"a.py": "def f(): pass\n", "b.py": "import a\ndef g(): pass\n"})
        rep = dd.DriftDetector(root).analyze_files([root / "a.py", root / "b.py"])
        self.assertEqual(
            [f for f in rep.findings
             if f.category in ("circular_dependency", "architecture_violation")], [])

    def test_cycles_can_be_disabled(self):
        root = mkproj({
            "a.py": "import b\n", "b.py": "import a\n",
            ".ai/config.json": json.dumps({"architecture": {"detect_cycles": False}}),
        })
        rep = dd.DriftDetector(root).analyze_files([root / "a.py", root / "b.py"])
        self.assertEqual([f for f in rep.findings if f.category == "circular_dependency"], [])


if __name__ == "__main__":
    unittest.main()
