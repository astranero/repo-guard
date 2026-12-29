#!/usr/bin/env python3
"""R1: Backstage catalog-info.yaml discovery, $text resolution, and integrity checks."""
from __future__ import annotations

import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

_ROOT_CATALOG = """apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
spec:
  owner: team-platform
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  annotations:
    agent-os.dev/topology: modular-monolith
spec:
  owner: team-platform
  domain: commerce
---
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: all-services
spec:
  targets:
    - ./services/*/catalog-info.yaml
"""

_ACCOUNTS_CATALOG = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: accounts
spec:
  type: service
  lifecycle: production
  owner: team-accounts
  system: checkout
  providesApis:
    - accounts-http
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: accounts-http
  annotations:
    agent-os.dev/adr: docs/adr/001-accounts.md
    released-on: 2026-01-15
spec:
  type: openapi
  lifecycle: production
  owner: team-accounts
  system: checkout
  definition:
    $text: ./contracts/openapi.yaml
"""

_BILLING_CATALOG = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing
spec:
  type: service
  lifecycle: production
  owner: team-billing
  system: checkout
  providesApis:
    - api:default/billing-http
  consumesApis:
    - api:default/accounts-http
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: billing-http
spec:
  type: openapi
  lifecycle: production
  owner: team-billing
  system: checkout
  definition:
    $text: ./contracts/openapi.yaml
"""

_MIN_OPENAPI = "openapi: 3.1.0\ninfo:\n  title: Test\n  version: 1.0.0\npaths: {}\n"


class _CatalogCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, rel: str, text: str) -> Path:
        fp = self.root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(text, encoding="utf-8")
        return fp

    def write_valid_workspace(self) -> None:
        self.write("catalog-info.yaml", _ROOT_CATALOG)
        self.write("services/accounts/catalog-info.yaml", _ACCOUNTS_CATALOG)
        self.write("services/accounts/contracts/openapi.yaml", _MIN_OPENAPI)
        self.write("services/billing/catalog-info.yaml", _BILLING_CATALOG)
        self.write("services/billing/contracts/openapi.yaml", _MIN_OPENAPI)

    @staticmethod
    def rule_names(rep: dict) -> set[str]:
        return {f["rule_id"].rsplit("/", 1)[-1] for f in rep["findings"]}


class TestCatalogDiscovery(_CatalogCase):
    def test_empty_repo_has_no_catalog_and_passes(self) -> None:
        import contract_catalog as cc

        self.assertFalse(cc.has_catalog(self.root))
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["has_catalog"])
        self.assertTrue(rep["passed"])
        self.assertEqual(rep["findings"], [])
        self.assertEqual(rep["summary"]["apis"], 0)

    def test_discovers_all_entity_kinds_refs_and_json_safe_annotations(self) -> None:
        import contract_catalog as cc

        self.write_valid_workspace()
        self.assertTrue(cc.has_catalog(self.root))
        rep = cc.discover_catalog(self.root)
        self.assertTrue(rep["passed"], rep["findings"])
        self.assertTrue(rep["has_catalog"])
        self.assertEqual(rep["summary"]["domains"], 1)
        self.assertEqual(rep["summary"]["systems"], 1)
        self.assertEqual(rep["summary"]["components"], 2)
        self.assertEqual(rep["summary"]["apis"], 2)
        self.assertEqual(rep["summary"]["locations"], 1)
        self.assertEqual(rep["providers"]["default/accounts-http"], ["accounts"])
        self.assertEqual(rep["consumers"]["default/accounts-http"], ["billing"])

        by_name = {a["name"]: a for a in rep["entities"]["apis"]}
        acc = by_name["accounts-http"]
        self.assertEqual(acc["definition_path"], "services/accounts/contracts/openapi.yaml")
        self.assertEqual(acc["annotations"]["agent-os.dev/adr"], "docs/adr/001-accounts.md")
        self.assertEqual(acc["annotations"]["released-on"], "2026-01-15")
        json.dumps(rep)

    def test_location_target_discovers_custom_named_catalog_file(self) -> None:
        import contract_catalog as cc

        self.write(
            "catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Location\nmetadata:\n  name: root\n"
            "spec:\n  target: ./custom/apis.yaml\n",
        )
        self.write(
            "custom/apis.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: custom-api\n"
            "spec:\n  type: openapi\n  definition: |\n    openapi: 3.1.0\n",
        )
        rep = cc.discover_catalog(self.root)
        self.assertTrue(rep["passed"], rep["findings"])
        self.assertEqual([a["name"] for a in rep["entities"]["apis"]], ["custom-api"])
        self.assertIsNotNone(rep["entities"]["apis"][0]["definition_inline"])

    def test_yaml_ft_fallback_works_without_pyyaml(self) -> None:
        import contract_catalog as cc

        self.write("catalog-info.yaml", "apiVersion: backstage.io/v1alpha1\nkind: Domain\nmetadata:\n  name: d1\n")
        fake_ft = types.ModuleType("yaml_ft")
        fake_ft.YAMLError = ValueError
        fake_ft.safe_load_all = lambda _raw: [
            {"apiVersion": "backstage.io/v1alpha1", "kind": "Domain", "metadata": {"name": "d1"}}
        ]
        with mock.patch.dict(sys.modules, {"yaml": None, "yaml_ft": fake_ft}):
            rep = cc.discover_catalog(self.root)
        self.assertTrue(rep["passed"])
        self.assertEqual(rep["summary"]["domains"], 1)


class TestCatalogIntegrity(_CatalogCase):
    def test_provided_but_unspecified_api_is_high(self) -> None:
        import contract_catalog as cc

        self.write(
            "services/orders/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: orders\n"
            "spec:\n  providesApis:\n    - orders-http\n",
        )
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        self.assertIn("provided-api-unspecified", self.rule_names(rep))
        self.assertEqual(rep["findings"][0]["severity"], "high")

    def test_api_missing_text_target_is_high(self) -> None:
        import contract_catalog as cc

        self.write(
            "services/orders/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: orders\n"
            "spec:\n  providesApis:\n    - orders-http\n---\n"
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: orders-http\n"
            "spec:\n  type: openapi\n  definition:\n    $text: ./contracts/missing.yaml\n",
        )
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        self.assertIn("api-definition-missing", self.rule_names(rep))

    def test_api_text_path_traversal_is_blocked_as_high(self) -> None:
        import contract_catalog as cc

        self.write(
            "services/orders/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: evil-api\n"
            "spec:\n  type: openapi\n  definition:\n    $text: ../../../../etc/passwd\n",
        )
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        self.assertIn("api-definition-outside-root", self.rule_names(rep))
        self.assertIsNone(rep["entities"]["apis"][0]["definition_path"])

    def test_consumed_but_missing_api_is_high(self) -> None:
        import contract_catalog as cc

        self.write_valid_workspace()
        self.write(
            "services/billing/catalog-info.yaml",
            _BILLING_CATALOG.replace("api:default/accounts-http", "nonexistent-api"),
        )
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        self.assertIn("consumed-api-missing", self.rule_names(rep))

    def test_duplicate_entity_names_within_same_kind_is_high(self) -> None:
        import contract_catalog as cc

        self.write_valid_workspace()
        self.write(
            "services/dup/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: accounts-http\n"
            "spec:\n  type: openapi\n  definition: |\n    openapi: 3.1.0\n",
        )
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        self.assertIn("duplicate-entity-name", self.rule_names(rep))

    def test_same_name_across_different_kinds_is_allowed(self) -> None:
        import contract_catalog as cc

        self.write(
            "services/accounts/catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: accounts\n"
            "spec:\n  providesApis:\n    - accounts\n---\n"
            "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: accounts\n"
            "spec:\n  type: openapi\n  definition:\n    $text: ./openapi.yaml\n",
        )
        self.write("services/accounts/openapi.yaml", _MIN_OPENAPI)
        rep = cc.discover_catalog(self.root)
        self.assertTrue(rep["passed"], rep["findings"])

    def test_location_missing_and_traversal_targets_flagged(self) -> None:
        import contract_catalog as cc

        self.write(
            "catalog-info.yaml",
            "apiVersion: backstage.io/v1alpha1\nkind: Location\nmetadata:\n  name: bad-loc\n"
            "spec:\n  targets:\n    - ./services/missing/catalog-info.yaml\n    - ../../../etc/hosts\n",
        )
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        rules = self.rule_names(rep)
        self.assertIn("location-target-missing", rules)
        self.assertIn("location-target-outside-root", rules)

    def test_malformed_yaml_emits_parse_error_finding(self) -> None:
        import contract_catalog as cc

        self.write("catalog-info.yaml", "kind: API\nmetadata: [broken\n")
        rep = cc.discover_catalog(self.root)
        self.assertFalse(rep["passed"])
        self.assertIn("catalog-parse-error", self.rule_names(rep))

    def test_nonexistent_root_raises_file_not_found(self) -> None:
        import contract_catalog as cc

        with self.assertRaises(FileNotFoundError):
            cc.discover_catalog(self.root / "does-not-exist")


if __name__ == "__main__":
    unittest.main()
