#!/usr/bin/env python3
"""RED-GREEN-REFACTOR tests for P0-9 and Items 7, 8, 9 (contracts, AsyncAPI, buf, boundaries, ADR)."""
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


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout


class TestP09ExcludeAiTemplates(unittest.TestCase):
    """P0-9: `.ai/templates/catalog-info.yaml` must never be treated as a live Backstage catalog."""

    def test_ai_templates_catalog_excluded_from_discovery_and_git_diff(self) -> None:
        import contract_catalog as cc

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            _git(root, "init", "-q", "-b", "main")
            _git(root, "config", "user.email", "t@example.invalid")
            _git(root, "config", "user.name", "t")
            _git(root, "config", "commit.gpgsign", "false")

            # Broken template file just like `agent-os init` scaffolds
            tpl = root / ".ai" / "templates" / "catalog-info.yaml"
            tpl.parent.mkdir(parents=True)
            tpl.write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: example-service\n"
                "spec:\n  providesApis: [example-service-http]\n---\n"
                "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: example-service-http\n"
                "spec:\n  type: openapi\n  definition:\n    $text: ./contracts/openapi.yaml\n",
                encoding="utf-8",
            )
            # Also a real service catalog
            svc = root / "services" / "orders"
            (svc / "contracts").mkdir(parents=True)
            (svc / "contracts" / "openapi.yaml").write_text(
                "openapi: 3.1.0\ninfo:\n  title: Orders\n  version: 1.0.0\npaths: {}\n",
                encoding="utf-8",
            )
            (svc / "catalog-info.yaml").write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: orders\n"
                "spec:\n  providesApis: [orders-http]\n---\n"
                "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: orders-http\n"
                "spec:\n  type: openapi\n  definition:\n    $text: ./contracts/openapi.yaml\n",
                encoding="utf-8",
            )
            _git(root, "add", "-A")
            _git(root, "commit", "-q", "-m", "init with template")

            disc = cc.discover_catalog(root)
            self.assertTrue(disc["passed"], disc["findings"])
            self.assertEqual(disc["catalog_files"], ["services/orders/catalog-info.yaml"])

            diff_rep = cc.check_catalog_contracts(root, base="HEAD", allow_degraded=True)
            self.assertTrue(diff_rep["passed"], diff_rep["findings"])
            self.assertEqual(diff_rep["catalog_files"], ["services/orders/catalog-info.yaml"])


class TestItem7AsyncApiAndCache(unittest.TestCase):
    """Item 7: AsyncAPI degraded parity, strict cache bypass, added required, oneOf/anyOf, deleted op messages."""

    def test_auto_mode_missing_bridges_is_degraded_and_strict_cache_not_false(self) -> None:
        import asyncapi_guard as ag
        import bridge_registry as br
        import contract_cache as ccache

        spec = {"asyncapi": "3.0.0", "info": {"version": "1.0.0"}, "channels": {}, "operations": {}}
        with mock.patch("shutil.which", return_value=None):
            rep_auto = ag.diff_asyncapi_specs(spec, spec, bridge_policy=br.BridgePolicy(mode="auto"))
        self.assertTrue(rep_auto["degraded"])
        self.assertFalse(rep_auto["bridge_used"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "asyncapi.yaml"
            p.write_text("asyncapi: 3.0.0\ninfo:\n  version: 1.0.0\nchannels: {}\n", encoding="utf-8")
            with mock.patch("shutil.which", return_value=None):
                fast_strict = ccache._unchanged_asyncapi_fast(p, "strict")
                self.assertIsNone(fast_strict)
                fast_auto = ccache._unchanged_asyncapi_fast(p, "auto")
                if fast_auto is not None:
                    self.assertTrue(fast_auto["diff"]["degraded"])

    def test_asyncapi_builtin_added_required_oneof_anyof_and_deleted_op_messages_and_cli(self) -> None:
        import asyncapi_guard as ag
        import bridge_registry as br
        import v4_cli

        old_spec = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "channels": {
                "events": {
                    "address": "events.v1",
                    "messages": {
                        "ev": {
                            "payload": {
                                "type": "object",
                                "required": ["id"],
                                "properties": {
                                    "id": {"type": "string"},
                                    "detail": {
                                        "oneOf": [
                                            {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}}},
                                            {"type": "object", "required": ["b"], "properties": {"b": {"type": "integer"}}},
                                        ],
                                    },
                                },
                            },
                        },
                    },
                },
            },
            "operations": {
                "sendEv": {
                    "action": "send",
                    "channel": {"$ref": "#/channels/events"},
                    "messages": [{"$ref": "#/channels/events/messages/ev"}],
                },
            },
        }
        new_spec = {
            "asyncapi": "3.0.0", "info": {"version": "1.0.0"},
            "channels": {
                "events": {
                    "address": "events.v1",
                    "messages": {
                        "ev": {
                            "payload": {
                                "type": "object",
                                "required": ["id", "tenantId"],
                                "properties": {
                                    "id": {"type": "string"},
                                    "tenantId": {"type": "string"},
                                    "detail": {
                                        "oneOf": [
                                            {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer"}}},
                                        ],
                                    },
                                },
                            },
                        },
                    },
                },
            },
            "operations": {
                "sendEv": {
                    "action": "send",
                    "channel": {"$ref": "#/channels/events"},
                },
            },
        }
        rep = ag.diff_asyncapi_specs(old_spec, new_spec, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertFalse(rep["passed"])
        kinds = {b["kind"] for b in rep["breaking_changes"]}
        self.assertIn("added_required_field", kinds, rep["breaking_changes"])
        self.assertIn("incompatible_field_type", kinds, rep["breaking_changes"])
        self.assertIn("removed_required_field", kinds, rep["breaking_changes"])
        self.assertIn("removed_message", kinds, rep["breaking_changes"])

        # CLI --old-asyncapi / --new-asyncapi
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            old_p, new_p = root / "old.json", root / "new.json"
            old_p.write_text(json.dumps(old_spec), encoding="utf-8")
            new_p.write_text(json.dumps(new_spec), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = v4_cli.dispatch_command(
                    "contracts", [str(root), "--old-asyncapi", str(old_p), "--new-asyncapi", str(new_p), "--json"],
                )
            self.assertEqual(rc, 1, err.getvalue())
            data = json.loads(out.getvalue())
            self.assertIn("asyncapi", data)
            self.assertFalse(data["asyncapi"]["passed"])


class TestItem8ContractGuard(unittest.TestCase):
    """Item 8: buf same-dir staging + buf.yaml walkup, OpenAPI 3.1/nested/per-status, Proto oneof/qualifiers, ./ ThenChange."""

    def test_exec_buf_same_directory_stages_isolated_temp_dirs_and_discovers_buf_yaml(self) -> None:
        import bridge_registry as br
        import contract_guard as cg

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            p1 = root / "v1.proto"
            p2 = root / "v2.proto"
            p1.write_text('syntax = "proto3";\npackage a.v1;\nmessage M { string id = 1; }\n', encoding="utf-8")
            p2.write_text('syntax = "proto3";\npackage a.v1;\nmessage M {}\n', encoding="utf-8")

            seen_args: list[list[str]] = []

            def _fake_cli(tool: str, argv: list[str], **_kw):
                seen_args.append(list(argv))
                return br.CliRunOutcome(tool=tool, available=True, ok=True, returncode=0, stdout="", stderr="")

            with mock.patch.object(br, "run_cli_tool", side_effect=_fake_cli):
                cg._exec_buf(p1.read_text(), p2.read_text(), 15, p1, p2)
            self.assertEqual(len(seen_args), 1)
            new_arg, against_arg = seen_args[0][1], seen_args[0][3]
            self.assertNotEqual(Path(new_arg).resolve(), Path(against_arg).resolve())
            self.assertNotEqual(Path(new_arg).resolve(), root)

            # Separate directories with buf.yaml in ancestor -> walks up to buf.yaml root
            old_mod = root / "old_mod"
            new_mod = root / "new_mod"
            (old_mod / "proto" / "v1").mkdir(parents=True)
            (new_mod / "proto" / "v1").mkdir(parents=True)
            (old_mod / "buf.yaml").write_text("version: v1\n", encoding="utf-8")
            (new_mod / "buf.yaml").write_text("version: v1\n", encoding="utf-8")
            op = old_mod / "proto" / "v1" / "api.proto"
            np = new_mod / "proto" / "v1" / "api.proto"
            op.write_text('syntax = "proto3";\n', encoding="utf-8")
            np.write_text('syntax = "proto3";\n', encoding="utf-8")
            seen_args.clear()
            with mock.patch.object(br, "run_cli_tool", side_effect=_fake_cli):
                cg._exec_buf(op.read_text(), np.read_text(), 15, op, np)
            self.assertEqual(Path(seen_args[0][1]).resolve(), new_mod.resolve())
            self.assertEqual(Path(seen_args[0][3]).resolve(), old_mod.resolve())

            # Shared ancestor buf.yaml with v1/a.proto vs v2/a.proto MUST stage into distinct temp dirs (no self-diff)
            shared = root / "shared_mod"
            (shared / "v1").mkdir(parents=True)
            (shared / "v2").mkdir(parents=True)
            (shared / "buf.yaml").write_text("version: v1\n", encoding="utf-8")
            sv1 = shared / "v1" / "a.proto"
            sv2 = shared / "v2" / "a.proto"
            sv1.write_text('syntax = "proto3";\npackage s.v1;\nmessage M { string id = 1; }\n', encoding="utf-8")
            sv2.write_text('syntax = "proto3";\npackage s.v1;\nmessage M {}\n', encoding="utf-8")
            seen_args.clear()
            with mock.patch.object(br, "run_cli_tool", side_effect=_fake_cli):
                cg._exec_buf(sv1.read_text(), sv2.read_text(), 15, sv1, sv2)
            self.assertEqual(len(seen_args), 1)
            s_new, s_against = Path(seen_args[0][1]).resolve(), Path(seen_args[0][3]).resolve()
            self.assertNotEqual(s_new, s_against)
            self.assertNotEqual(s_new, shared.resolve())
            self.assertNotEqual(s_against, shared.resolve())

    def test_openapi_31_type_narrowing_nested_props_and_per_status_response(self) -> None:
        import bridge_registry as br
        import contract_guard as cg

        old_spec = {
            "openapi": "3.1.0", "info": {"version": "1.0.0"},
            "paths": {
                "/users": {
                    "post": {
                        "requestBody": {
                            "required": True,
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "bio": {"type": ["string", "null"]},
                                            "profile": {
                                                "type": "object",
                                                "properties": {"city": {"type": "string"}},
                                            },
                                        },
                                    },
                                },
                            },
                        },
                        "responses": {
                            "200": {
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "type": "object",
                                            "properties": {
                                                "email": {"type": "string"},
                                                "meta": {
                                                    "type": "object",
                                                    "properties": {"tier": {"type": "string"}},
                                                },
                                            },
                                        },
                                    },
                                },
                            },
                            "400": {
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "type": "object",
                                            "properties": {"email": {"type": "string"}},
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        }
        new_spec = json.loads(json.dumps(old_spec))
        # 1. Narrow OpenAPI 3.1 request field type ["string", "null"] -> "string"
        new_spec["paths"]["/users"]["post"]["requestBody"]["content"]["application/json"]["schema"]["properties"]["bio"] = {"type": "string"}
        # 2. Remove `email` from 200 response ONLY (still present in 400!)
        del new_spec["paths"]["/users"]["post"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["email"]
        # 3. Remove nested `meta.tier` from 200 response
        del new_spec["paths"]["/users"]["post"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["meta"]["properties"]["tier"]

        rep = cg.diff_openapi_specs(old_spec, new_spec, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertFalse(rep["passed"])
        details = " ".join(b["detail"] for b in rep["breaking_changes"])
        self.assertIn("bio", details, rep["breaking_changes"])
        self.assertIn("email", details, rep["breaking_changes"])
        self.assertIn("meta.tier", details, rep["breaking_changes"])

    def test_proto_oneof_repeated_optional_stream_and_then_change_dot_slash(self) -> None:
        import bridge_registry as br
        import contract_guard as cg

        old_proto = (
            'syntax = "proto3";\npackage demo.v1;\n'
            'message Event {\n'
            '  string tag = 1;\n'
            '  oneof payload {\n'
            '    string text = 2;\n'
            '    int32 code = 3;\n'
            '  }\n'
            '}\n'
            'service Svc { rpc Watch(Event) returns (Event); }\n'
        )
        new_proto = (
            'syntax = "proto3";\npackage demo.v1;\n'
            'message Event {\n'
            '  repeated string tag = 1;\n'
            '  oneof payload {\n'
            '    string text = 2;\n'
            '  }\n'
            '}\n'
            'service Svc { rpc Watch(Event) returns (stream Event); }\n'
        )
        rep = cg.diff_proto_schemas(old_proto, new_proto, bridge_policy=br.BridgePolicy(mode="builtin"))
        self.assertFalse(rep["passed"])
        kinds = {b["kind"] for b in rep["breaking_changes"]}
        self.assertIn("field_type_changed", kinds, rep["breaking_changes"])
        self.assertIn("removed_field", kinds, rep["breaking_changes"])
        self.assertIn("rpc_signature_changed", kinds, rep["breaking_changes"])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "a.py").write_text("# LINT.IfChange\nx = 1\n# LINT.ThenChange(./b.py)\n", encoding="utf-8")
            (root / "b.py").write_text("y = 2\n", encoding="utf-8")
            res = cg.check_if_this_then_that(root, ["a.py", "b.py"])
            self.assertTrue(res["passed"], res)


class TestItem9BoundariesAndAdr(unittest.TestCase):
    """Item 9: R4 generic FP reduction, R5 Go/Rust/Java/C# + root components, ADR file verification."""

    def test_r4_avoids_generic_property_fps_while_catching_api_response_usage(self) -> None:
        import service_boundaries as sb

        generic_fp_py = (
            "def helper(err, path, node, cfg):\n"
            "    return (err.message, path.name, node.type, cfg.data, err.code)\n"
        )
        self.assertEqual(
            sb._find_field_accesses("services/billing/util.py", generic_fp_py, {"message", "name", "type", "data", "code"}),
            [],
        )
        api_py = (
            "def parse(api_resp, client):\n"
            "    return api_resp.status or api_resp['data'] or client.fetch().code\n"
        )
        hits = sb._find_field_accesses("services/billing/client.py", api_py, {"status", "data", "code"})
        self.assertEqual({f for _, f in hits}, {"status", "data", "code"})

    def test_r5_scans_go_rust_and_root_level_component(self) -> None:
        import service_boundaries as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "catalog-info.yaml").write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: app\n"
                "spec:\n  type: service\n",
                encoding="utf-8",
            )
            (root / "main.go").write_text('package main\nimport "os"\nvar db = os.Getenv("DATABASE_URL")\n', encoding="utf-8")
            rep = sb.analyze_service_boundaries(root)
            self.assertGreaterEqual(rep["files_scanned"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "services" / "alpha").mkdir(parents=True)
            (root / "services" / "beta").mkdir(parents=True)
            (root / "services" / "alpha" / "catalog-info.yaml").write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: alpha\nspec:\n  type: service\n",
                encoding="utf-8",
            )
            (root / "services" / "beta" / "catalog-info.yaml").write_text(
                "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: beta\nspec:\n  type: service\n",
                encoding="utf-8",
            )
            (root / "services" / "alpha" / "db.go").write_text('package alpha\nimport "os"\nvar u = os.Getenv("DATABASE_URL")\n', encoding="utf-8")
            (root / "services" / "beta" / "db.rs").write_text('fn main() { let _ = std::env::var("DATABASE_URL"); }\n', encoding="utf-8")
            rep2 = sb.analyze_service_boundaries(root)
            self.assertFalse(rep2["passed"])
            self.assertEqual(rep2["summary"]["shared_database_ownership"], 1)

    def test_governance_rejects_todo_or_missing_adr_file_and_accepts_existing_adr(self) -> None:
        import contract_catalog_diff as ccd

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            api = {"name": "orders-http", "ref": "default/orders-http", "consumers": ["billing"], "definition_path": "api.yaml"}
            info = {
                "tool": "oasdiff", "old_version": "1.0.0", "new_version": "2.0.0", "major_bumped": True,
                "diff": {"degraded": False, "breaking_changes": [{"kind": "removed_path", "detail": "removed /x"}]},
            }
            st_todo, waived_todo, _ = ccd._governance_findings(api, info, "TODO", True, scope_root=root)
            self.assertEqual(st_todo, "breaking")
            self.assertFalse(waived_todo)

            st_missing, waived_missing, _ = ccd._governance_findings(api, info, "docs/adr/009-missing.md", True, scope_root=root)
            self.assertEqual(st_missing, "breaking")
            self.assertFalse(waived_missing)

            (root / "docs" / "adr").mkdir(parents=True)
            (root / "docs" / "adr" / "009-orders-v2.md").write_text("# ADR 009\n", encoding="utf-8")
            st_ok, waived_ok, _ = ccd._governance_findings(api, info, "docs/adr/009-orders-v2.md", True, scope_root=root)
            self.assertEqual(st_ok, "breaking_governed")
            self.assertTrue(waived_ok)


if __name__ == "__main__":
    unittest.main()
