#!/usr/bin/env python3
"""R2: Catalog contract diff via git archive, real-path oasdiff/buf, strict mode, $ref & governance."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Callable
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

_ROOT_CAT = """apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
spec:
  owner: team-platform
---
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: services
spec:
  targets:
    - ./services/*/catalog-info.yaml
"""

_ACCOUNTS_CAT_TMPL = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: accounts
spec:
  type: service
  owner: team-accounts
  providesApis:
    - accounts-http
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: accounts-http
{annotations}spec:
  type: openapi
  owner: team-accounts
  definition:
    $text: ./contracts/openapi.yaml
"""

_BILLING_CAT = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing
spec:
  type: service
  owner: team-billing
  consumesApis:
    - accounts-http
"""

_OPENAPI_TMPL = """openapi: 3.0.3
info:
  title: Accounts
  version: {version}
paths:
  /v1/accounts/{{id}}:
    get:
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: ok
          content:
            application/json:
              schema:
                $ref: './schemas/account.yaml#/Account'
"""

_SCHEMA_V1 = """Account:
  type: object
  required:
    - id
    - email
  properties:
    id:
      type: string
    email:
      type: string
"""

_SCHEMA_V2_BREAKING = """Account:
  type: object
  required:
    - id
  properties:
    id:
      type: string
"""


def _git(root: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    return res.stdout


@contextlib.contextmanager
def _mock_contract_tools(
    *,
    oasdiff_stdout: str = "[]",
    oasdiff_rc: int = 0,
    buf_stdout: str = "",
    buf_rc: int = 0,
    handler: Callable[[str, list[str]], Any] | None = None,
):
    """Mock `shutil.which` + `bridge_registry.run_cli_tool` with realistic oasdiff/buf payloads."""
    import bridge_registry as br

    orig_which = shutil.which

    def _fake_which(name: str, *args: Any, **kwargs: Any) -> str | None:
        if name in ("oasdiff", "buf"):
            return f"/usr/bin/{name}"
        return orig_which(name, *args, **kwargs)

    def _fake_run(tool_name: str, argv: list[str], **_kwargs: Any) -> br.CliRunOutcome:
        if handler is not None:
            custom = handler(tool_name, argv)
            if custom is not None:
                return custom
        if tool_name == "oasdiff":
            return br.CliRunOutcome(tool="oasdiff", available=True, ok=(oasdiff_rc == 0), returncode=oasdiff_rc, stdout=oasdiff_stdout, stderr="")
        if tool_name == "buf":
            return br.CliRunOutcome(tool="buf", available=True, ok=(buf_rc == 0), returncode=buf_rc, stdout=buf_stdout, stderr="")
        return br.CliRunOutcome(tool=tool_name, available=False, ok=False, error=f"{tool_name} not mocked")

    with mock.patch("shutil.which", side_effect=_fake_which), mock.patch.object(br, "run_cli_tool", side_effect=_fake_run):
        yield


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


class TestCatalogContractDiff(_RepoBase := unittest.TestCase):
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

    def test_clean_catalog_diff_passes_with_mocked_oasdiff(self) -> None:
        with _mock_contract_tools(oasdiff_stdout="[]"):
            code, out, err = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertTrue(payload["passed"])
        cat = payload["catalog"]
        self.assertTrue(cat["has_catalog"])
        self.assertFalse(cat["degraded"])
        self.assertEqual(cat["apis"][0]["engine"], "oasdiff")
        self.assertEqual(cat["apis"][0]["consumers"], ["billing"])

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

    def test_external_ref_breaking_change_requires_major_bump_and_adr(self) -> None:
        oas_break = json.dumps([{
            "id": "response-required-property-removed",
            "path": "/v1/accounts",
            "operation": "GET",
            "text": "removed the required property `email` from the response with the '200' status",
        }])
        with _mock_contract_tools(oasdiff_stdout=oas_break, oasdiff_rc=1):
            # 1. Remove required field in external $ref schema only (openapi.yaml untouched) -> HIGH
            self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V2_BREAKING)
            code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
            self.assertEqual(code, 1)
            cat = json.loads(out)["catalog"]
            self.assertFalse(cat["passed"])
            self.assertEqual(cat["apis"][0]["status"], "breaking")
            self.assertEqual(cat["apis"][0]["engine"], "oasdiff")
            highs = [f for f in cat["findings"] if f["severity"] == "high"]
            self.assertTrue(highs)
            self.assertEqual(highs[0]["consumers"], ["billing"])

            # 2. MAJOR version bump WITHOUT ADR annotation -> STILL HIGH
            self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_TMPL.format(version="2.0.0"))
            code2, out2, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
            self.assertEqual(code2, 1)
            self.assertIn("agent-os.dev/adr", json.loads(out2)["catalog"]["findings"][0]["message"])

            # 3. ADR annotation WITHOUT MAJOR bump (1.0.0 -> 1.1.0) -> STILL HIGH
            adr_block = "  annotations:\n    agent-os.dev/adr: docs/adr/002-accounts-v2.md\n"
            self.write("services/accounts/catalog-info.yaml", _ACCOUNTS_CAT_TMPL.format(annotations=adr_block))
            self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_TMPL.format(version="1.1.0"))
            code3, out3, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
            self.assertEqual(code3, 1)
            self.assertIn("MAJOR", json.loads(out3)["catalog"]["findings"][0]["message"])

            # 4. BOTH MAJOR bump (2.0.0) AND ADR annotation -> PASSES (governed)
            self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_TMPL.format(version="2.0.0"))
            code4, out4, err4 = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
            self.assertEqual(code4, 0, err4)
            cat4 = json.loads(out4)["catalog"]
            self.assertTrue(cat4["passed"])
            self.assertEqual(cat4["apis"][0]["status"], "breaking_governed")
            self.assertTrue(cat4["apis"][0]["waived"])
            self.assertEqual(cat4["apis"][0]["adr"], "docs/adr/002-accounts-v2.md")

    def test_missing_oasdiff_is_strict_high_and_labelled_degraded(self) -> None:
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V2_BREAKING)
        with mock.patch("shutil.which", return_value=None):
            code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertTrue(cat["degraded"])
        self.assertEqual(cat["apis"][0]["engine"], "builtin")
        self.assertTrue(cat["apis"][0]["degraded"])
        rules = {f["rule_id"].rsplit("/", 1)[-1] for f in cat["findings"] if f["severity"] == "high"}
        self.assertIn("strict-tool-unavailable", rules)
        self.assertIn("breaking-change", rules)

        # Even on an unchanged contract, missing oasdiff is HIGH in strict catalog mode
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V1)
        with mock.patch("shutil.which", return_value=None):
            code_clean, out_clean, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
            code_allow, out_allow, _ = self.run_cli(
                [str(self.root), "--catalog", "--base", "main", "--allow-degraded", "--json"]
            )
        self.assertEqual(code_clean, 1)
        self.assertTrue(json.loads(out_clean)["catalog"]["degraded"])
        self.assertEqual(code_allow, 0)
        self.assertTrue(json.loads(out_allow)["catalog"]["degraded"])

    def test_proto_catalog_governance_with_mocked_buf(self) -> None:
        self.write(
            "services/ledger/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: ledger\n"
            "spec:\n  providesApis: [ledger-grpc]\n---\n"
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: ledger-grpc\n"
            "spec:\n  type: grpc\n  definition:\n    $text: ./contracts/ledger.proto\n",
        )
        self.write("services/ledger/contracts/common.proto", 'syntax = "proto3";\npackage acme.v1;\nmessage Meta { string id = 1; }\n')
        self.write("services/ledger/contracts/ledger.proto", 'syntax = "proto3";\npackage acme.v1;\nimport "common.proto";\nmessage Entry { Meta m = 1; string note = 2; }\n')
        buf_break = json.dumps({
            "path": "ledger.proto",
            "start_line": 4,
            "type": "FIELD_NO_DELETE",
            "message": 'Previously present field "2" with name "note" on message "Entry" was deleted.',
        }) + "\n"
        with _mock_contract_tools(oasdiff_stdout="[]", buf_stdout=buf_break, buf_rc=100):
            # Before commit, ledger-grpc is newly added vs main -> status=added, passes
            code_add, out_add, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
            self.assertEqual(code_add, 0)
            by_name = {a["name"]: a for a in json.loads(out_add)["catalog"]["apis"]}
            self.assertEqual(by_name["ledger-grpc"]["status"], "added")

            # Commit ledger, then delete field 2 -> buf NDJSON FIELD_NO_DELETE fails strict check
            _git(self.root, "add", "-A")
            _git(self.root, "commit", "-q", "-m", "add ledger")
            self.write("services/ledger/contracts/ledger.proto", 'syntax = "proto3";\npackage acme.v1;\nimport "common.proto";\nmessage Entry { Meta m = 1; }\n')
            code_brk, out_brk, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
            self.assertEqual(code_brk, 1)
            by_name2 = {a["name"]: a for a in json.loads(out_brk)["catalog"]["apis"]}
            self.assertEqual(by_name2["ledger-grpc"]["engine"], "buf")
            self.assertEqual(by_name2["ledger-grpc"]["status"], "breaking")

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
        # Before commit, ledger-grpc is newly added vs main -> status=added, passes
        code_add, out_add, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code_add, 0)
        by_name = {a["name"]: a for a in json.loads(out_add)["catalog"]["apis"]}
        self.assertEqual(by_name["ledger-grpc"]["status"], "added")

        # Commit ledger, then delete field 2 -> buf catches FIELD_NO_DELETE on real dir
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "add ledger")
        self.write("services/ledger/contracts/ledger.proto", 'syntax = "proto3";\npackage acme.v1;\nimport "common.proto";\nmessage Entry { Meta m = 1; }\n')
        code_brk, out_brk, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
        self.assertEqual(code_brk, 1)
        by_name2 = {a["name"]: a for a in json.loads(out_brk)["catalog"]["apis"]}
        self.assertEqual(by_name2["ledger-grpc"]["engine"], "buf")
        self.assertEqual(by_name2["ledger-grpc"]["status"], "breaking")

    def test_mcp_tool_supports_catalog_base_and_rejects_bad_ref(self) -> None:
        import mcp_ext_tools

        tool = next(t for t in mcp_ext_tools.EXT_MCP_TOOLS if t["name"] == "rg_contract_impact")
        props = tool["inputSchema"]["properties"]
        self.assertIn("catalog", props)
        self.assertIn("base", props)

        with _mock_contract_tools(oasdiff_stdout="[]"):
            res = mcp_ext_tools.EXT_MCP_HANDLERS["rg_contract_impact"](
                {"path": str(self.root), "catalog": True, "base": "main"}, self.root,
            )
        self.assertTrue(res["passed"])
        self.assertTrue(res["catalog"]["has_catalog"])

        with self.assertRaises(ValueError):
            mcp_ext_tools.EXT_MCP_HANDLERS["rg_contract_impact"](
                {"path": str(self.root), "catalog": True, "base": "--exec=bad"}, self.root,
            )

        code_bad, _out, err_bad = self.run_cli([str(self.root), "--catalog", "--base=--exec=bad"])
        self.assertEqual(code_bad, 2)
        self.assertIn("Invalid git ref", err_bad)

    def test_committed_head_ref_and_catalog_integrity_and_no_catalog(self) -> None:
        # 1. Committed breaking change diffed via --base HEAD~1 --head HEAD
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V2_BREAKING)
        _git(self.root, "commit", "-qam", "breaking schema")
        code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD~1", "--head", "HEAD", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertEqual(cat["head"], "HEAD")
        self.assertEqual(cat["apis"][0]["status"], "breaking")

        # 2. Catalog without --base runs integrity check cleanly
        self.write("services/billing/catalog-info.yaml", _BILLING_CAT.replace("accounts-http", "ghost-api"))
        code_int, out_int, _ = self.run_cli([str(self.root), "--catalog", "--json"])
        self.assertEqual(code_int, 1)
        self.assertGreaterEqual(json.loads(out_int)["catalog"]["summary"]["integrity_errors"], 1)

        # 3. Repo with no catalog passes cleanly with strict_tools=False
        with tempfile.TemporaryDirectory() as empty_tmp:
            ep = Path(empty_tmp).resolve()
            _git(ep, "init", "-q", "-b", "main")
            _git(ep, "config", "user.email", "t@example.invalid")
            _git(ep, "config", "user.name", "t")
            _git(ep, "config", "commit.gpgsign", "false")
            (ep / "README.md").write_text("hi\n", encoding="utf-8")
            _git(ep, "add", "-A")
            _git(ep, "commit", "-q", "-m", "init")
            code_e, out_e, err_e = self.run_cli([str(ep), "--catalog", "--base", "main", "--json"])
            self.assertEqual(code_e, 0, err_e)
            cat_e = json.loads(out_e)["catalog"]
            self.assertFalse(cat_e["has_catalog"])
            self.assertFalse(cat_e["strict_tools"])

    def test_oasdiff_crash_is_detected_as_degraded_strict_high(self) -> None:
        import bridge_registry as br

        fake_outcome = br.CliRunOutcome(
            tool="oasdiff", available=True, ok=False, returncode=101,
            stdout="", stderr="Error: failed to load spec",
        )
        with mock.patch("bridge_registry.run_cli_tool", return_value=fake_outcome):
            code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertTrue(cat["degraded"])
        self.assertIn("failed to load spec", cat["apis"][0]["tool_error"])
        rules = {f["rule_id"].rsplit("/", 1)[-1] for f in cat["findings"] if f["severity"] == "high"}
        self.assertIn("strict-tool-unavailable", rules)

    def test_extract_tar_safely_blocks_traversal_and_ignores_symlinks(self) -> None:
        import tarfile

        import contract_catalog as cc

        def _make_tar(entries: list[tuple[str, bytes | None, str | None]]) -> bytes:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as tf:
                for name, data, link in entries:
                    info = tarfile.TarInfo(name=name)
                    if link is not None:
                        info.type = tarfile.SYMTYPE
                        info.linkname = link
                        tf.addfile(info)
                    else:
                        payload = data or b""
                        info.size = len(payload)
                        tf.addfile(info, io.BytesIO(payload))
            return buf.getvalue()

        with tempfile.TemporaryDirectory() as td:
            dest = Path(td)
            with self.assertRaises(ValueError):
                cc._extract_tar_safely(_make_tar([("../escape.txt", b"x", None)]), dest)
            with self.assertRaises(ValueError):
                cc._extract_tar_safely(_make_tar([("/etc/passwd", b"x", None)]), dest)
            cc._extract_tar_safely(_make_tar([("ok/link", None, "/etc/passwd"), ("ok/file.yaml", b"a: 1\n", None)]), dest)
            self.assertFalse((dest / "ok" / "link").exists())
            self.assertEqual((dest / "ok" / "file.yaml").read_text(encoding="utf-8"), "a: 1\n")

    def test_head_ref_ignores_uncommitted_worktree_adr_and_catalog_edits(self) -> None:
        # Commit breaking change with MAJOR bump but WITHOUT ADR at HEAD
        self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_TMPL.format(version="2.0.0"))
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V2_BREAKING)
        _git(self.root, "commit", "-qam", "breaking without adr")
        # Add ADR only in dirty working tree (not in HEAD!)
        adr_block = "  annotations:\n    agent-os.dev/adr: docs/adr/002.md\n"
        self.write("services/accounts/catalog-info.yaml", _ACCOUNTS_CAT_TMPL.format(annotations=adr_block))
        code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD~1", "--head", "HEAD", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertFalse(cat["passed"])
        self.assertEqual(cat["apis"][0]["status"], "breaking")
        self.assertEqual(cat["apis"][0]["adr"], "")

    def test_text_path_rename_does_not_bypass_breaking_check(self) -> None:
        (self.root / "services/accounts/contracts/openapi.yaml").unlink()
        self.write("services/accounts/contracts/api.yaml", _OPENAPI_TMPL.format(version="1.0.0"))
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V2_BREAKING)
        self.write(
            "services/accounts/catalog-info.yaml",
            _ACCOUNTS_CAT_TMPL.format(annotations="").replace("./contracts/openapi.yaml", "./contracts/api.yaml"),
        )
        code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertFalse(cat["passed"])
        self.assertEqual(cat["apis"][0]["status"], "breaking")

    def test_deleted_api_entity_vs_base_is_high_breaking(self) -> None:
        self.write(
            "services/accounts/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: accounts\nspec:\n  type: service\n",
        )
        self.write(
            "services/billing/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: billing\nspec:\n  type: service\n",
        )
        (self.root / "services/accounts/contracts/openapi.yaml").unlink()
        code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertFalse(cat["passed"])
        self.assertEqual(cat["apis"][0]["status"], "removed")
        self.assertEqual(cat["apis"][0]["consumers"], ["billing"])
        rules = {f["rule_id"].rsplit("/", 1)[-1] for f in cat["findings"] if f["severity"] == "high"}
        self.assertIn("api-removed", rules)

    def test_cross_dir_shared_ref_and_external_text_and_boolean_adr(self) -> None:
        import bridge_registry as br

        def _shared_ref_handler(tool_name: str, argv: list[str]) -> br.CliRunOutcome | None:
            if tool_name != "oasdiff" or len(argv) < 3:
                return None
            old_p, new_p = Path(argv[1]), Path(argv[2])
            old_money = next((p / "shared/schemas/money.yaml" for p in old_p.parents if (p / "shared/schemas/money.yaml").is_file()), None)
            new_money = next((p / "shared/schemas/money.yaml" for p in new_p.parents if (p / "shared/schemas/money.yaml").is_file()), None)
            if old_money and new_money and "currency" in old_money.read_text(encoding="utf-8") and "currency" not in new_money.read_text(encoding="utf-8"):
                payload = json.dumps([{"id": "response-required-property-removed", "path": "/v1/accounts", "operation": "GET", "text": "removed `currency`"}])
                return br.CliRunOutcome(tool="oasdiff", available=True, ok=False, returncode=1, stdout=payload, stderr="")
            return br.CliRunOutcome(tool="oasdiff", available=True, ok=True, returncode=0, stdout="[]", stderr="")

        with _mock_contract_tools(handler=_shared_ref_handler):
            # 1. Shared schema in ../../../shared/schemas/money.yaml works with oasdiff + builtin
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
            _git(self.root, "commit", "-q", "-m", "shared ref")
            code_ok, out_ok, err_ok = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
            self.assertEqual(code_ok, 0, err_ok)
            self.assertFalse(json.loads(out_ok)["catalog"]["degraded"])

            # Remove required field in shared schema -> oasdiff AND builtin catch it
            self.write("shared/schemas/money.yaml", "Money:\n  type: object\n  required: [amount]\n  properties:\n    amount: {type: integer}\n")
            # Boolean agent-os.dev/adr: true must NOT waive breaking changes even with MAJOR bump
            self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_TMPL.format(version="2.0.0").replace(
                "./schemas/account.yaml#/Account", "../../../shared/schemas/money.yaml#/Money",
            ))
            self.write("services/accounts/catalog-info.yaml", _ACCOUNTS_CAT_TMPL.format(annotations="  annotations:\n    agent-os.dev/adr: true\n"))
            code_brk, out_brk, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
            self.assertEqual(code_brk, 1)
            cat_brk = json.loads(out_brk)["catalog"]
            self.assertFalse(cat_brk["degraded"])
            self.assertEqual(cat_brk["apis"][0]["status"], "breaking")

            # 2. $text pointing outside catalog-info.yaml dir (../../shared/contracts/ext.yaml) works
            self.write("shared/contracts/ext.yaml", _OPENAPI_TMPL.format(version="1.0.0").replace(
                "./schemas/account.yaml#/Account", "../schemas/money.yaml#/Money",
            ))
            self.write(
                "services/accounts/catalog-info.yaml",
                _ACCOUNTS_CAT_TMPL.format(annotations="").replace("./contracts/openapi.yaml", "../../shared/contracts/ext.yaml"),
            )
            _git(self.root, "add", "-A")
            _git(self.root, "commit", "-q", "-m", "external text")
            code_ext, out_ext, err_ext = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
            self.assertEqual(code_ext, 0, err_ext)
            self.assertFalse(json.loads(out_ext)["catalog"]["degraded"])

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

    def test_inline_api_definition_is_diffed_and_mcp_handles_empty_refs(self) -> None:
        import mcp_ext_tools

        inline_v1 = (
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: inline-http\n"
            "spec:\n  type: openapi\n  definition: |\n"
            "    openapi: 3.0.3\n    info:\n      title: Inline\n      version: 1.0.0\n"
            "    paths:\n      /ping:\n        get:\n          responses:\n            '200':\n              description: ok\n"
        )
        inline_v2 = inline_v1.replace("/ping:\n        get:\n          responses:\n            '200':\n              description: ok\n", "{}\n").replace("paths:\n      {}", "paths: {}")
        self.write("services/inline/catalog-info.yaml", inline_v1)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "add inline")
        self.write("services/inline/catalog-info.yaml", inline_v2)
        code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
        self.assertEqual(code, 1)
        by_name = {a["name"]: a for a in json.loads(out)["catalog"]["apis"]}
        self.assertEqual(by_name["inline-http"]["status"], "breaking")

        # Empty string base/head in MCP args should not crash with Invalid git ref ''
        res = mcp_ext_tools.EXT_MCP_HANDLERS["rg_contract_impact"](
            {"path": str(self.root), "catalog": True, "base": "", "head": ""}, self.root,
        )
        self.assertTrue(res["catalog"]["has_catalog"])

    def test_merge_preserves_multiple_same_kind_breaks_array_items_and_buf_compile_error(self) -> None:
        import bridge_registry as br
        import contract_guard as cg

        # 1. Built-in resolves array items $ref and reports BOTH removed properties (not collapsed)
        old_arr = {
            "openapi": "3.0.3", "info": {"title": "A", "version": "1.0.0"},
            "components": {"schemas": {"Acc": {"type": "object", "properties": {"id": {"type": "string"}, "email": {"type": "string"}, "phone": {"type": "string"}}}}},
            "paths": {"/items": {"post": {
                "requestBody": {"required": False, "content": {
                    "application/json": {"schema": {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}}}},
                    "application/xml": {"schema": {"type": "object"}},
                }},
                "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {"type": "array", "items": {"$ref": "#/components/schemas/Acc"}}}}}},
            }}},
        }
        new_arr = {
            "openapi": "3.0.3", "info": {"title": "A", "version": "1.0.0"},
            "components": {"schemas": {"Acc": {"type": "object", "properties": {"id": {"type": "string"}}}}},
            "paths": {"/items": {"post": {
                "requestBody": {"required": True, "content": {
                    "application/json": {"schema": {"type": "object", "required": ["a", "b", "c"], "properties": {"a": {"type": "string"}, "b": {"type": "string"}, "c": {"type": "string"}}}},
                }},
                "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {"type": "array", "items": {"$ref": "#/components/schemas/Acc"}}}}}},
            }}},
        }
        rep_b = cg.diff_openapi_specs(old_arr, new_arr, bridge_policy=br.BridgePolicy(mode="builtin"))
        removed_details = [b["detail"] for b in rep_b["breaking_changes"] if b["kind"] == "removed_response_field"]
        self.assertEqual(len(removed_details), 2, removed_details)

        oas_multi = json.dumps([
            {"id": "new-required-request-property", "path": "/items", "operation": "POST", "text": "added the new required request property `b`"},
            {"id": "new-required-request-property", "path": "/items", "operation": "POST", "text": "added the new required request property `c`"},
            {"id": "request-body-media-type-removed", "path": "/items", "operation": "POST", "text": "removed the media type `application/xml` from the request body"},
        ])
        buf_compile = json.dumps({
            "path": "schema.proto",
            "start_line": 3,
            "type": "COMPILE",
            "message": 'import "missing.proto": file does not exist',
        }) + "\n"
        with _mock_contract_tools(oasdiff_stdout=oas_multi, oasdiff_rc=1, buf_stdout=buf_compile, buf_rc=100):
            rep_oas = cg.diff_openapi_specs(old_arr, new_arr)
            req_added = [b for b in rep_oas["breaking_changes"] if b["kind"] == "added_required_request_field"]
            self.assertEqual(len(req_added), 2, req_added)
            media_removed = [b for b in rep_oas["breaking_changes"] if "application/xml" in b["detail"]]
            self.assertEqual(len(media_removed), 1, media_removed)

            # 2. buf COMPILE error surfaces actual diagnostic text in tool_error
            old_proto = 'syntax = "proto3";\npackage acme.v1;\nmessage M { string id = 1; }\n'
            new_proto = 'syntax = "proto3";\npackage acme.v1;\nimport "missing.proto";\nmessage M { string id = 1; }\n'
            prep = cg.diff_proto_schemas(old_proto, new_proto)
            self.assertTrue(prep["degraded"])
            self.assertIn("does not exist", prep["tool_error"])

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
