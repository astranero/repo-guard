#!/usr/bin/env python3
"""R0 regressions: YAML OpenAPI loading without PyYAML, JSON-safe dates, CLI relative paths."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

_SPEC_V1 = """openapi: 3.0.3
info:
  title: Accounts
  version: 1.0.0
paths:
  /v1/users:
    get:
      x-sunset: 2020-01-01
      responses:
        '200':
          description: ok
  /v1/teams:
    get:
      responses:
        '200':
          description: ok
"""
_SPEC_V2 = _SPEC_V1.split("  /v1/teams:")[0]


@contextlib.contextmanager
def _chdir(path: Path):
    prev = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(prev)


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    import v4_cli

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = v4_cli.dispatch_command("contracts", argv)
    return int(code), out.getvalue(), err.getvalue()


class TestYamlLoaderFallback(unittest.TestCase):
    """`load_openapi_spec` must work with PyYAML-ft when PyYAML is absent (installed CLI env)."""

    def setUp(self) -> None:
        import contract_perf

        contract_perf.clear_caches()

    def test_falls_back_to_yaml_ft_when_pyyaml_missing(self) -> None:
        import contract_guard as cg

        calls: list[str] = []
        fake_ft = types.ModuleType("yaml_ft")
        fake_ft.safe_load = lambda raw: calls.append(raw) or {"openapi": "3.1.0", "paths": {}}
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "api.yaml"
            spec.write_text("openapi: 3.1.0\npaths: {}\n", encoding="utf-8")
            with mock.patch.dict(sys.modules, {"yaml": None, "yaml_ft": fake_ft}):
                loaded = cg.load_openapi_spec(spec)
        self.assertEqual(loaded, {"openapi": "3.1.0", "paths": {}})
        self.assertEqual(len(calls), 1)

    def test_clean_value_error_when_no_yaml_library(self) -> None:
        import contract_guard as cg

        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "api.yml"
            spec.write_text("openapi: 3.1.0\n", encoding="utf-8")
            with mock.patch.dict(sys.modules, {"yaml": None, "yaml_ft": None}):
                with self.assertRaises(ValueError) as ctx:
                    cg.load_openapi_spec(spec)
        self.assertIn("api.yml", str(ctx.exception))
        self.assertIn("PyYAML", str(ctx.exception))

    def test_malformed_yaml_raises_value_error(self) -> None:
        import contract_guard as cg

        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "bad.yaml"
            spec.write_text("paths: [unclosed\n  - : :\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                cg.load_openapi_spec(spec)


class TestJsonSafeDates(unittest.TestCase):
    """Unquoted YAML dates (e.g. `x-sunset: 2020-01-01`) must not crash JSON serialization."""

    def test_unquoted_dates_become_iso_strings(self) -> None:
        import contract_guard as cg

        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "api.yaml"
            spec.write_text(_SPEC_V1, encoding="utf-8")
            loaded = cg.load_openapi_spec(spec)
        sunset = loaded["paths"]["/v1/users"]["get"]["x-sunset"]
        self.assertEqual(sunset, "2020-01-01")
        json.dumps(loaded)
        rep = cg.diff_openapi_specs(loaded, loaded, now_iso="2026-12-29")
        self.assertTrue(rep["passed"])
        self.assertEqual(rep["expired_sunsets"][0]["x_sunset"], "2020-01-01")


class TestContractsCliRelativePaths(unittest.TestCase):
    """`repo-guard contracts <rel-root> --old-openapi <rel> ...` must not double-join paths."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.parent = Path(self._tmp.name).resolve()
        self.proj = self.parent / "proj"
        (self.proj / "api").mkdir(parents=True)
        (self.proj / "api" / "old.yaml").write_text(_SPEC_V1, encoding="utf-8")
        (self.proj / "api" / "same.yaml").write_text(_SPEC_V1, encoding="utf-8")
        (self.proj / "api" / "new.yaml").write_text(_SPEC_V2, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_relative_root_and_cwd_relative_specs_pass(self) -> None:
        with _chdir(self.parent):
            code, out, err = _run_cli([
                "proj", "--old-openapi", "proj/api/old.yaml", "--new-openapi", "proj/api/same.yaml", "--json",
            ])
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["passed"])

    def test_relative_specs_detect_removed_path(self) -> None:
        with _chdir(self.parent):
            code, out, _err = _run_cli([
                "proj", "--old-openapi", "proj/api/old.yaml", "--new-openapi", "proj/api/new.yaml", "--json",
            ])
        self.assertEqual(code, 1)
        kinds = {b["kind"] for b in json.loads(out)["openapi"]["breaking_changes"]}
        self.assertIn("removed_path", kinds)

    def test_root_relative_specs_still_work(self) -> None:
        with _chdir(self.parent):
            code, out, err = _run_cli([
                "proj", "--old-openapi", "api/old.yaml", "--new-openapi", "api/same.yaml", "--json",
            ])
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["passed"])

    def test_missing_spec_is_clean_error(self) -> None:
        with _chdir(self.parent):
            code, out, err = _run_cli([
                "proj", "--old-openapi", "proj/api/nope.yaml", "--new-openapi", "proj/api/new.yaml",
            ])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("nope.yaml", err)
        self.assertNotIn("Traceback", err)

    def test_spec_outside_root_is_clean_error(self) -> None:
        outside = self.parent / "outside.yaml"
        outside.write_text(_SPEC_V1, encoding="utf-8")
        with _chdir(self.parent):
            code, _out, err = _run_cli([
                "proj", "--old-openapi", "outside.yaml", "--new-openapi", "proj/api/new.yaml",
            ])
        self.assertEqual(code, 2)
        self.assertIn("outside", err)


if __name__ == "__main__":
    unittest.main()
