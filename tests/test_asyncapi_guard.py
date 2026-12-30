#!/usr/bin/env python3
"""R3: Bridge-first AsyncAPI 3.0 breaking-change diff and catalog MAJOR+ADR governance."""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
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

_ORDERS_CAT_TMPL = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders
spec:
  type: service
  owner: team-orders
  providesApis:
    - orders-events
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-events
{annotations}spec:
  type: asyncapi
  owner: team-orders
  definition:
    $text: ./contracts/asyncapi.yaml
"""

_BILLING_CAT = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing
spec:
  type: service
  owner: team-billing
  consumesApis:
    - orders-events
"""

_ASYNCAPI_V1 = """asyncapi: 3.0.0
info:
  title: Orders Events
  version: {version}
channels:
  orderCreated:
    address: orders.created
    messages:
      orderCreatedMsg:
        $ref: '#/components/messages/OrderCreated'
  orderCancelled:
    address: orders.cancelled
    messages:
      orderCancelledMsg:
        $ref: '#/components/messages/OrderCancelled'
operations:
  sendOrderCreated:
    action: send
    channel:
      $ref: '#/channels/orderCreated'
  receiveOrderCancelled:
    action: receive
    channel:
      $ref: '#/channels/orderCancelled'
components:
  messages:
    OrderCreated:
      payload:
        $ref: '#/components/schemas/OrderCreatedPayload'
    OrderCancelled:
      payload:
        schemaFormat: application/vnd.aai.asyncapi;version=3.0.0
        schema:
          type: object
          required: [orderId]
          properties:
            orderId:
              type: string
  schemas:
    CustomerRef:
      type: object
      required: [email]
      properties:
        email:
          type: string
    OrderCreatedPayload:
      type: object
      required: [orderId, amount, customer]
      properties:
        orderId:
          type: string
        amount:
          type: number
        nickname:
          type: string
        tags:
          type: array
          items:
            type: string
        customer:
          $ref: '#/components/schemas/CustomerRef'
"""


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout


class TestAsyncApiGuardBuiltin(unittest.TestCase):
    """Verify built-in AsyncAPI 3.0 parser, $ref resolution, and breaking-change checks."""

    def test_load_asyncapi_spec_yaml_json_and_errors(self) -> None:
        import asyncapi_guard as ag

        with tempfile.TemporaryDirectory() as tmp:
            p_yaml = Path(tmp) / "asyncapi.yaml"
            p_yaml.write_text("asyncapi: 3.0.0\ninfo:\n  title: T\n  version: 1.0.0\n  x-date: 2026-01-02\n", encoding="utf-8")
            doc = ag.load_asyncapi_spec(p_yaml)
            self.assertEqual(doc["asyncapi"], "3.0.0")
            self.assertEqual(doc["info"]["x-date"], "2026-01-02")

            p_json = Path(tmp) / "asyncapi.json"
            p_json.write_text(json.dumps({"asyncapi": "3.0.0", "info": {"version": "1.0.0"}}), encoding="utf-8")
            self.assertEqual(ag.load_asyncapi_spec(p_json)["info"]["version"], "1.0.0")

            with mock.patch("contract_guard.import_yaml_module", return_value=None):
                with self.assertRaises(ValueError):
                    ag.load_asyncapi_spec(p_yaml)

    def test_builtin_detects_all_breaking_changes_and_allows_compatible_changes(self) -> None:
        import asyncapi_guard as ag
        import bridge_registry as br

        with tempfile.TemporaryDirectory() as tmp:
            old_p = Path(tmp) / "old.yaml"
            old_p.write_text(_ASYNCAPI_V1.format(version="1.0.0"), encoding="utf-8")
            old_spec = ag.load_asyncapi_spec(old_p)

        # 1. Compatible change: add new channel, add optional field, remove optional `nickname`
        compat_spec = json.loads(json.dumps(old_spec))
        compat_spec["channels"]["orderShipped"] = {"address": "orders.shipped", "messages": {}}
        del compat_spec["components"]["schemas"]["OrderCreatedPayload"]["properties"]["nickname"]
        compat_spec["components"]["schemas"]["OrderCreatedPayload"]["properties"]["memo"] = {"type": "string"}
        rep_ok = ag.diff_asyncapi_specs(old_spec, compat_spec, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertTrue(rep_ok["passed"], rep_ok["breaking_changes"])
        self.assertEqual(rep_ok["engine"], "builtin")
        self.assertTrue(rep_ok["degraded"])

        # 2. Breaking changes across channels, operations, messages, required fields, nested $ref & types
        brk_spec = json.loads(json.dumps(old_spec))
        del brk_spec["channels"]["orderCancelled"]
        brk_spec["channels"]["orderCreated"]["address"] = "orders.v2.created"
        del brk_spec["operations"]["receiveOrderCancelled"]
        brk_spec["operations"]["sendOrderCreated"]["action"] = "receive"
        payload_schema = brk_spec["components"]["schemas"]["OrderCreatedPayload"]
        payload_schema["required"] = ["orderId", "customer"]
        del payload_schema["properties"]["amount"]
        payload_schema["properties"]["orderId"]["type"] = "integer"
        payload_schema["properties"]["tags"]["items"]["type"] = "integer"
        del brk_spec["components"]["schemas"]["CustomerRef"]["properties"]["email"]

        rep_brk = ag.diff_asyncapi_specs(old_spec, brk_spec, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertFalse(rep_brk["passed"])
        kinds = {b["kind"] for b in rep_brk["breaking_changes"]}
        self.assertIn("removed_channel", kinds)
        self.assertIn("channel_address_changed", kinds)
        self.assertIn("removed_operation", kinds)
        self.assertIn("operation_action_changed", kinds)
        self.assertIn("removed_required_field", kinds)
        self.assertIn("incompatible_field_type", kinds)
        details = " ".join(b["detail"] for b in rep_brk["breaking_changes"])
        self.assertIn("amount", details)
        self.assertIn("customer.email", details)
        self.assertIn("orderId", details)
        self.assertIn("tags", details)

        # 3. Removed message on surviving channel
        msg_rem_spec = json.loads(json.dumps(old_spec))
        del msg_rem_spec["channels"]["orderCreated"]["messages"]["orderCreatedMsg"]
        rep_msg = ag.diff_asyncapi_specs(old_spec, msg_rem_spec, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertFalse(rep_msg["passed"])
        self.assertIn("removed_message", {b["kind"] for b in rep_msg["breaking_changes"]})

        # 4. Cyclic $ref terminates cleanly without RecursionError
        cyclic = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "channels": {"c": {"messages": {"m": {"payload": {"$ref": "#/components/schemas/Loop"}}}}},
            "components": {"schemas": {"Loop": {"$ref": "#/components/schemas/Loop"}}},
        }
        rep_cyc = ag.diff_asyncapi_specs(cyclic, cyclic, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertTrue(rep_cyc["passed"])

        # 5. Standalone components.messages removal & union-type change & strict-mode degraded flag
        comp_old = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "components": {"messages": {
                "M1": {"payload": {"type": "object", "required": ["x"], "properties": {"x": {"type": "string"}}}},
                "M2": {"payload": {"type": "object", "properties": {"y": {"type": "string"}}}},
            }},
        }
        comp_new = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "components": {"messages": {
                "M1": {"payload": {"type": "object", "required": ["x"], "properties": {"x": {"type": ["string", "null"]}}}},
            }},
        }
        with mock.patch("shutil.which", return_value=None):
            rep_comp = ag.diff_asyncapi_specs(comp_old, comp_new, bridge_policy=br.BridgePolicy(mode="strict"))
        self.assertFalse(rep_comp["passed"])
        self.assertTrue(rep_comp["degraded"])
        self.assertEqual({b["kind"] for b in rep_comp["breaking_changes"]}, {"removed_message", "incompatible_field_type"})

    def test_builtin_handles_array_payload_allof_scalar_implicit_object_and_removals(self) -> None:
        import asyncapi_guard as ag
        import bridge_registry as br

        policy = br.BridgePolicy(mode="builtin")
        # 1. Top-level array payload with $ref items
        old_arr = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "channels": {"batch": {"address": "orders.batch", "messages": {
                "m": {"payload": {"type": "array", "items": {"$ref": "#/components/schemas/Item"}}},
            }}},
            "components": {"schemas": {"Item": {"type": "object", "required": ["id"], "properties": {"id": {"type": "string"}}}}},
        }
        new_arr = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "channels": {"batch": {"messages": {
                "m": {"payload": {"type": "array", "items": {"$ref": "#/components/schemas/Item"}}},
            }}},
            "components": {"schemas": {"Item": {"type": "object", "required": [], "properties": {}}}},
        }
        rep_arr = ag.diff_asyncapi_specs(old_arr, new_arr, bridge_policy=policy)
        self.assertFalse(rep_arr["passed"])
        kinds = {b["kind"] for b in rep_arr["breaking_changes"]}
        self.assertIn("removed_required_field", kinds)
        self.assertIn("channel_address_changed", kinds)

        # 2. allOf wrapping a scalar $ref + implicit object -> scalar + nested array-of-arrays
        old_adv = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "channels": {"c": {"messages": {"m": {"payload": {
                "type": "object", "required": ["id"],
                "properties": {
                    "id": {"allOf": [{"$ref": "#/components/schemas/IdType"}]},
                    "meta": {"properties": {"k": {"type": "string"}}},
                    "matrix": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
                },
            }}}}},
            "components": {"schemas": {"IdType": {"type": "string"}}},
        }
        new_adv = json.loads(json.dumps(old_adv))
        new_adv["components"]["schemas"]["IdType"]["type"] = "integer"
        new_adv["channels"]["c"]["messages"]["m"]["payload"]["properties"]["meta"] = {"type": "string"}
        new_adv["channels"]["c"]["messages"]["m"]["payload"]["properties"]["matrix"]["items"]["items"]["type"] = "integer"
        rep_adv = ag.diff_asyncapi_specs(old_adv, new_adv, bridge_policy=policy)
        self.assertFalse(rep_adv["passed"])
        type_paths = {b["path"] for b in rep_adv["breaking_changes"] if b["kind"] == "incompatible_field_type"}
        self.assertIn("channels/c/messages/m/payload/id", type_paths)
        self.assertIn("channels/c/messages/m/payload/meta", type_paths)
        self.assertIn("channels/c/messages/m/payload/matrix[][]", type_paths)

        # 3. Broken channel & operation $ref targets + external path-traversal $ref blocked
        old_ref = {
            "asyncapi": "3.0.0",
            "channels": {"c": {"$ref": "#/components/channels/C"}},
            "operations": {"op": {"$ref": "#/components/operations/Op"}},
            "components": {
                "channels": {"C": {"address": "a.b", "messages": {}}},
                "operations": {"Op": {"action": "send", "channel": {"$ref": "#/channels/c"}}},
            },
        }
        new_ref = {
            "asyncapi": "3.0.0",
            "channels": {"c": {"$ref": "#/components/channels/C"}},
            "operations": {"op": {"$ref": "#/components/operations/Op"}},
            "components": {"channels": {}, "operations": {}},
        }
        rep_ref = ag.diff_asyncapi_specs(old_ref, new_ref, bridge_policy=policy)
        self.assertEqual({b["kind"] for b in rep_ref["breaking_changes"]}, {"removed_channel", "removed_operation"})

        with tempfile.TemporaryDirectory() as tmp:
            spec_p = Path(tmp) / "contracts" / "asyncapi.yaml"
            spec_p.parent.mkdir(parents=True)
            trav = {
                "asyncapi": "3.0.0",
                "channels": {"c": {"messages": {"m": {"payload": {"$ref": "../../../../etc/passwd"}}}}},
            }
            rep_trav = ag.diff_asyncapi_specs(trav, trav, old_path=spec_p, new_path=spec_p, bridge_policy=policy)
            self.assertTrue(rep_trav["passed"])


class TestAsyncApiBridges(unittest.TestCase):
    """Verify bridge-first dispatch via bridge_registry for asyncapi CLI and api-smart-diff."""

    def test_bridge_registry_registers_asyncapi_tools(self) -> None:
        import bridge_registry as br

        for name in ("asyncapi", "api-smart-diff"):
            spec = br.get_tool_spec(name)
            self.assertIsNotNone(spec, f"Missing ToolSpec for {name}")
            self.assertEqual(spec.domain, "contracts")

    def test_prefers_asyncapi_cli_then_api_smart_diff_and_handles_crash(self) -> None:
        import asyncapi_guard as ag
        import bridge_registry as br

        base = {"asyncapi": "3.0.0", "info": {"version": "1.0.0"}, "channels": {}, "operations": {}}
        # 1. asyncapi CLI succeeds and emits breaking + non-breaking changes
        fake_asyncapi = br.CliRunOutcome(
            tool="asyncapi", available=True, ok=True, returncode=0,
            stdout=json.dumps({"changes": [
                {"type": "breaking", "action": "remove", "path": "/channels/orders"},
                {"type": "non-breaking", "action": "add", "path": "/channels/audit"},
            ]}),
        )
        with mock.patch("bridge_registry.run_cli_tool", return_value=fake_asyncapi) as run_m:
            rep = ag.diff_asyncapi_specs(base, base)
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["engine"], "asyncapi")
        self.assertTrue(rep["bridge_used"])
        self.assertFalse(rep["degraded"])
        self.assertEqual(len(rep["breaking_changes"]), 1)
        self.assertEqual(run_m.call_args.args[0], "asyncapi")
        self.assertEqual(run_m.call_args.args[1][0], "diff")

        # 2. asyncapi absent -> falls through to api-smart-diff
        miss_async = br.CliRunOutcome(tool="asyncapi", available=False, ok=False, error="not found")
        fake_smart = br.CliRunOutcome(
            tool="api-smart-diff", available=True, ok=True, returncode=0,
            stdout=json.dumps({"diffs": [
                {"type": "breaking", "action": "remove", "description": "Removed message Foo"},
                {"type": "non-breaking", "action": "add", "description": "Added header"},
            ]}),
        )
        with mock.patch("bridge_registry.run_cli_tool", side_effect=[miss_async, fake_smart]):
            rep2 = ag.diff_asyncapi_specs(base, base)
        self.assertFalse(rep2["passed"])
        self.assertEqual(rep2["engine"], "api-smart-diff")
        self.assertTrue(rep2["bridge_used"])
        self.assertEqual(len(rep2["breaking_changes"]), 1)

        # 3. asyncapi installed but crashes -> degrades cleanly to builtin with tool_error
        crash_async = br.CliRunOutcome(
            tool="asyncapi", available=True, ok=False, returncode=2, stdout="", stderr="parse failure",
        )
        miss_smart = br.CliRunOutcome(tool="api-smart-diff", available=False, ok=False, error="not found")
        with mock.patch("bridge_registry.run_cli_tool", side_effect=[crash_async, miss_smart]):
            rep3 = ag.diff_asyncapi_specs(base, base)
        self.assertEqual(rep3["engine"], "builtin")
        self.assertTrue(rep3["degraded"])
        self.assertIn("parse failure", rep3["tool_error"])

    def test_bridge_handles_error_json_breaking_field_and_banner_prefix(self) -> None:
        import asyncapi_guard as ag
        import bridge_registry as br

        base = {"asyncapi": "3.0.0", "info": {"version": "1.0.0"}, "channels": {"c": {"address": "a", "messages": {}}}}
        broken = {"asyncapi": "3.0.0", "info": {"version": "1.0.0"}, "channels": {}}

        # 1. Error JSON dict must NOT be treated as empty pass -> degrades to builtin and catches break
        err_json = br.CliRunOutcome(tool="asyncapi", available=True, ok=True, returncode=0, stdout='{"error": "bad spec"}')
        miss_smart = br.CliRunOutcome(tool="api-smart-diff", available=False, ok=False, error="not found")
        with mock.patch("bridge_registry.run_cli_tool", side_effect=[err_json, miss_smart]):
            rep_err = ag.diff_asyncapi_specs(base, broken)
        self.assertEqual(rep_err["engine"], "builtin")
        self.assertTrue(rep_err["degraded"])
        self.assertFalse(rep_err["passed"])

        # 2. @asyncapi/diff `breaking: "non-breaking"` & `breaking: false` + leading/trailing CLI banner
        banner_out = "[INFO] update available\n" + json.dumps({"changes": [
            {"path": "/info/version", "action": "edit", "breaking": "non-breaking"},
            {"path": "/info/title", "action": "edit", "breaking": False},
        ]}) + "\nDone.\n"
        ok_banner = br.CliRunOutcome(tool="asyncapi", available=True, ok=True, returncode=0, stdout=banner_out)
        with mock.patch("bridge_registry.run_cli_tool", return_value=ok_banner):
            rep_nb = ag.diff_asyncapi_specs(base, base)
        self.assertEqual(rep_nb["engine"], "asyncapi")
        self.assertTrue(rep_nb["passed"], rep_nb["breaking_changes"])
        self.assertFalse(rep_nb["degraded"])

        # 3. `breaking: "breaking"` is still reported as breaking
        brk_out = json.dumps({"changes": [{"path": "/channels/c", "action": "remove", "breaking": "breaking"}]})
        with mock.patch("bridge_registry.run_cli_tool", return_value=br.CliRunOutcome(tool="asyncapi", available=True, ok=True, returncode=0, stdout=brk_out)):
            rep_b = ag.diff_asyncapi_specs(base, broken)
        self.assertFalse(rep_b["passed"])
        self.assertEqual(len(rep_b["breaking_changes"]), 1)


class TestCatalogAsyncApiGovernance(unittest.TestCase):
    """Verify catalog diff integrates AsyncAPI 3.0 under MAJOR + agent-os.dev/adr governance."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "t@example.invalid")
        _git(self.root, "config", "user.name", "t")
        _git(self.root, "config", "commit.gpgsign", "false")
        self.write("catalog-info.yaml", _ROOT_CAT)
        self.write("services/orders/catalog-info.yaml", _ORDERS_CAT_TMPL.format(annotations=""))
        self.write("services/orders/contracts/asyncapi.yaml", _ASYNCAPI_V1.format(version="1.0.0"))
        self.write("services/billing/catalog-info.yaml", _BILLING_CAT)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "base asyncapi catalog")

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

    def test_asyncapi_catalog_diff_not_skipped_and_enforces_major_and_adr(self) -> None:
        # 1. Clean diff passes with --allow-degraded when external AsyncAPI bridge is absent,
        #    and fails strict-tool-unavailable when --allow-degraded is omitted and bridge is absent
        with mock.patch("shutil.which", return_value=None):
            code_strict, out_strict, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code_strict, 1)
        self.assertTrue(json.loads(out_strict)["catalog"]["degraded"])

        code, out, err = self.run_cli([str(self.root), "--catalog", "--base", "main", "--allow-degraded", "--json"])
        self.assertEqual(code, 0, err)
        cat = json.loads(out)["catalog"]
        self.assertTrue(cat["passed"])
        self.assertEqual(cat["apis"][0]["status"], "compatible")
        self.assertEqual(cat["apis"][0]["consumers"], ["billing"])

        # 2. Breaking change (remove required `amount` field) without MAJOR + ADR -> HIGH fail
        broken = _ASYNCAPI_V1.format(version="1.0.0").replace(
            "required: [orderId, amount, customer]", "required: [orderId, customer]",
        ).replace("        amount:\n          type: number\n", "")
        self.write("services/orders/contracts/asyncapi.yaml", broken)
        code_brk, out_brk, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--allow-degraded", "--json"])
        self.assertEqual(code_brk, 1)
        cat_brk = json.loads(out_brk)["catalog"]
        self.assertEqual(cat_brk["apis"][0]["status"], "breaking")
        self.assertTrue(any(f["severity"] == "high" and f["consumers"] == ["billing"] for f in cat_brk["findings"]))

        # 3. MAJOR bump alone without ADR -> still HIGH fail
        self.write("services/orders/contracts/asyncapi.yaml", broken.replace("version: 1.0.0", "version: 2.0.0"))
        code_no_adr, out_no_adr, _ = self.run_cli([str(self.root), "--catalog", "--base", "main", "--allow-degraded", "--json"])
        self.assertEqual(code_no_adr, 1)
        self.assertIn("agent-os.dev/adr", json.loads(out_no_adr)["catalog"]["findings"][-1]["message"])

        # 4. MAJOR bump + existing ADR file -> PASSES as breaking_governed
        adr = "  annotations:\n    agent-os.dev/adr: docs/adr/003-orders-v2.md\n"
        self.write("services/orders/catalog-info.yaml", _ORDERS_CAT_TMPL.format(annotations=adr))
        self.write("docs/adr/003-orders-v2.md", "# ADR 003: Orders Events v2\n")
        code_ok, out_ok, err_ok = self.run_cli([str(self.root), "--catalog", "--base", "main", "--allow-degraded", "--json"])
        self.assertEqual(code_ok, 0, err_ok)
        cat_ok = json.loads(out_ok)["catalog"]
        self.assertTrue(cat_ok["passed"])
        self.assertEqual(cat_ok["apis"][0]["status"], "breaking_governed")
        self.assertTrue(cat_ok["apis"][0]["waived"])
        self.assertEqual(cat_ok["apis"][0]["adr"], "docs/adr/003-orders-v2.md")

    def test_asyncapi_external_ref_materialized_from_git_base(self) -> None:
        self.write(
            "services/orders/contracts/schemas/customer.yaml",
            "Customer:\n  type: object\n  required: [email]\n  properties:\n    email:\n      type: string\n",
        )
        ext_spec = _ASYNCAPI_V1.format(version="1.0.0").replace(
            "#/components/schemas/CustomerRef", "./schemas/customer.yaml#/Customer",
        )
        self.write("services/orders/contracts/asyncapi.yaml", ext_spec)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "external asyncapi ref")
        self.write(
            "services/orders/contracts/schemas/customer.yaml",
            "Customer:\n  type: object\n  required: []\n  properties: {}\n",
        )
        code, out, _ = self.run_cli([str(self.root), "--catalog", "--base", "HEAD", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertEqual(cat["apis"][0]["status"], "breaking")
        self.assertTrue(any("customer.email" in f["message"] for f in cat["findings"]))


if __name__ == "__main__":
    unittest.main()
