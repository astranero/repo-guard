#!/usr/bin/env python3
"""Built-in OpenAPI $ref unit checks & optional real-binary `oasdiff`/`buf` integration tests."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SRC_DIR = TESTS_DIR.parent / "src"
for _p in (SRC_DIR, TESTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from test_contract_catalog_diff import (  # noqa: E402
    _ACCOUNTS_CAT_TMPL,
    _BILLING_CAT,
    _OPENAPI_TMPL,
    _ROOT_CAT,
    _SCHEMA_V1,
    _SCHEMA_V2_BREAKING,
    _git,
)


class TestBuiltinOpenApiRefAndRequestBody(unittest.TestCase):
    """Built-in OpenAPI diff must resolve internal/external $refs and check request bodies."""

    def test_builtin_resolves_internal_ref_allof_and_request_body_breaks(self) -> None:
        import bridge_registry as br
        import contract_guard as cg

        old_spec = {
            "openapi": "3.0.3", "info": {"title": "Orders", "version": "1.0.0"},
            "components": {
                "schemas": {
                    "OrderResp": {"type": "object", "properties": {"id": {"type": "string"}, "total": {"type": "number"}}},
                    "OrderReq": {"type": "object", "required": ["item"], "properties": {"item": {"type": "string"}}},
                },
                "requestBodies": {"CreateOrder": {"required": False, "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/OrderReq"}},
                    "application/xml": {"schema": {"type": "object"}},
                }}},
            },
            "paths": {"/orders": {"post": {
                "requestBody": {"$ref": "#/components/requestBodies/CreateOrder"},
                "responses": {"200": {"content": {"application/json": {"schema": {"allOf": [{"$ref": "#/components/schemas/OrderResp"}]}}}}},
            }}},
        }
        new_spec = {
            "openapi": "3.0.3", "info": {"title": "Orders", "version": "1.0.0"},
            "components": {
                "schemas": {
                    "OrderResp": {"type": "object", "properties": {"id": {"type": "string"}}},
                    "OrderReq": {"type": "object", "required": ["item", "currency"], "properties": {"item": {"type": "string"}, "currency": {"type": "string"}}},
                },
                "requestBodies": {"CreateOrder": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/OrderReq"}}}}},
            },
            "paths": old_spec["paths"],
        }
        rep = cg.diff_openapi_specs(old_spec, new_spec, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertFalse(rep["passed"])
        self.assertTrue(rep["degraded"])
        kinds = {b["kind"] for b in rep["breaking_changes"]}
        self.assertIn("removed_response_field", kinds)
        self.assertIn("request_body_became_required", kinds)
        self.assertIn("added_required_request_field", kinds)
        self.assertIn("removed_request_media_type", kinds)

    def test_builtin_resolves_external_relative_ref_and_guards_cycles(self) -> None:
        import bridge_registry as br
        import contract_guard as cg

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for tag, schema_text in (("old", _SCHEMA_V1), ("new", _SCHEMA_V2_BREAKING)):
                (root / tag / "schemas").mkdir(parents=True)
                (root / tag / "schemas" / "account.yaml").write_text(schema_text, encoding="utf-8")
                (root / tag / "openapi.yaml").write_text(_OPENAPI_TMPL.format(version="1.0.0"), encoding="utf-8")
            old_p, new_p = root / "old" / "openapi.yaml", root / "new" / "openapi.yaml"
            rep = cg.diff_openapi_specs(
                cg.load_openapi_spec(old_p), cg.load_openapi_spec(new_p),
                old_path=old_p, new_path=new_p, bridge_policy=br.BridgePolicy(mode="builtin"),
            )
            self.assertFalse(rep["passed"])
            self.assertIn("removed_response_field", {b["kind"] for b in rep["breaking_changes"]})

        cyclic = {
            "openapi": "3.0.3",
            "components": {"schemas": {"Node": {"$ref": "#/components/schemas/Node"}}},
            "paths": {"/n": {"get": {"responses": {"200": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Node"}}}}}}}},
        }
        rep_cyc = cg.diff_openapi_specs(cyclic, cyclic, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertTrue(rep_cyc["passed"])


class TestCatalogContractDiff(unittest.TestCase):
    """Real `oasdiff`/`buf` binary integration tests (skipped cleanly when binaries are absent)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "t@example.invalid")
        _git(self.root, "config", "user.name", "t")
        _git(self.root, "config", "commit.gpgsign", "false")
        self.write("catalog-info.yaml", _ROOT_CAT)
        self.write("services/accounts/catalog-info.yaml", _ACCOUNTS_CAT_TMPL.format(annotations=""))
        self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_TMPL.format(version="1.0.0"))
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V1)
        self.write("services/billing/catalog-info.yaml", _BILLING_CAT)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "base catalog")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, rel: str, text: str) -> None:
        fp = self.root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(text, encoding="utf-8")

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        import v4_cli

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = v4_cli.dispatch_command("contracts", argv)
        return int(code), out.getvalue(), err.getvalue()

    @unittest.skipUnless(shutil.which("oasdiff"), "oasdiff binary not installed")
    def test_clean_catalog_diff_passes_with_real_oasdiff(self) -> None:
        code, out, err = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertTrue(payload["passed"])
        cat = payload["catalog"]
        self.assertTrue(cat["has_catalog"])
        self.assertFalse(cat["degraded"])
        self.assertEqual(cat["apis"][0]["engine"], "oasdiff")
        self.assertEqual(cat["apis"][0]["consumers"], ["billing"])

    @unittest.skipUnless(shutil.which("buf") and shutil.which("oasdiff"), "buf and oasdiff binaries not installed")
    def test_proto_catalog_uses_real_buf_with_imports_and_added_api_passes(self) -> None:
        self.write(
            "services/ledger/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: ledger\n"
            "spec:\n  providesApis: [ledger-grpc]\n---\n"
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: ledger-grpc\n"
            "spec:\n  type: grpc\n  definition:\n    $text: ./contracts/ledger.proto\n",
        )
        self.write("services/ledger/contracts/common.proto", 'syntax = "proto3";\npackage acme.v1;\nmessage Meta { string id = 1; }\n')
        self.write("services/ledger/contracts/ledger.proto", 'syntax = "proto3";\npackage acme.v1;\nimport "common.proto";\nmessage Entry { Meta m = 1; string note = 2; }\n')
        code_add, out_add, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code_add, 0)
        by_name = {a["name"]: a for a in json.loads(out_add)["catalog"]["apis"]}
        self.assertEqual(by_name["ledger-grpc"]["status"], "added")

        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "add ledger")
        self.write("services/ledger/contracts/ledger.proto", 'syntax = "proto3";\npackage acme.v1;\nimport "common.proto";\nmessage Entry { Meta m = 1; }\n')
        code_brk, out_brk, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
        self.assertEqual(code_brk, 1)
        by_name2 = {a["name"]: a for a in json.loads(out_brk)["catalog"]["apis"]}
        self.assertEqual(by_name2["ledger-grpc"]["engine"], "buf")
        self.assertEqual(by_name2["ledger-grpc"]["status"], "breaking")

    @unittest.skipUnless(shutil.which("oasdiff"), "oasdiff binary not installed")
    def test_real_oasdiff_resolves_cross_dir_shared_ref(self) -> None:
        self.write(
            "shared/schemas/money.yaml",
            "Money:\n  type: object\n  required: [amount, currency]\n  properties:\n    amount: {type: integer}\n    currency: {type: string}\n",
        )
        self.write(
            "services/accounts/contracts/openapi.yaml",
            _OPENAPI_TMPL.format(version="1.0.0").replace(
                "./schemas/account.yaml#/Account", "../../../shared/schemas/money.yaml#/Money",
            ),
        )
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "shared ref real oasdiff")
        code_ok, out_ok, err_ok = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
        self.assertEqual(code_ok, 0, err_ok)
        self.assertFalse(json.loads(out_ok)["catalog"]["degraded"])
        self.write("shared/schemas/money.yaml", "Money:\n  type: object\n  required: [amount]\n  properties:\n    amount: {type: integer}\n")
        code_brk, out_brk, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
        self.assertEqual(code_brk, 1)
        self.assertEqual(json.loads(out_brk)["catalog"]["apis"][0]["status"], "breaking")

    @unittest.skipUnless(shutil.which("oasdiff") and shutil.which("buf"), "oasdiff and buf binaries not installed")
    def test_real_oasdiff_merge_and_real_buf_compile_error(self) -> None:
        import contract_guard as cg

        old_arr = {
            "openapi": "3.0.3", "info": {"title": "A", "version": "1.0.0"},
            "paths": {"/items": {"post": {
                "requestBody": {"required": False, "content": {
                    "application/json": {"schema": {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}}}},
                    "application/xml": {"schema": {"type": "object"}},
                }},
                "responses": {"200": {"description": "ok"}},
            }}},
        }
        new_arr = {
            "openapi": "3.0.3", "info": {"title": "A", "version": "1.0.0"},
            "paths": {"/items": {"post": {
                "requestBody": {"required": True, "content": {
                    "application/json": {"schema": {"type": "object", "required": ["a", "b", "c"], "properties": {"a": {"type": "string"}, "b": {"type": "string"}, "c": {"type": "string"}}}},
                }},
                "responses": {"200": {"description": "ok"}},
            }}},
        }
        rep_oas = cg.diff_openapi_specs(old_arr, new_arr)
        self.assertEqual(len([b for b in rep_oas["breaking_changes"] if b["kind"] == "added_required_request_field"]), 2)
        self.assertEqual(len([b for b in rep_oas["breaking_changes"] if "application/xml" in b["detail"]]), 1)
        old_proto = 'syntax = "proto3";\npackage acme.v1;\nmessage M { string id = 1; }\n'
        new_proto = 'syntax = "proto3";\npackage acme.v1;\nimport "missing.proto";\nmessage M { string id = 1; }\n'
        prep = cg.diff_proto_schemas(old_proto, new_proto)
        self.assertTrue(prep["degraded"])
        self.assertIn("does not exist", prep["tool_error"])


if __name__ == "__main__":
    unittest.main()
