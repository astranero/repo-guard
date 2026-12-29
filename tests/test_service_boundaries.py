#!/usr/bin/env python3
"""R4: Static service-boundary enforcement & consumer optional-field removal detection."""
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

_ACCOUNTS_CAT = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: accounts
  annotations:
    agent-os.dev/owns-data: accounts_db
    agent-os.dev/base-url-env: ACCOUNTS_BASE_URL
    agent-os.dev/client: ./client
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
spec:
  type: openapi
  owner: team-accounts
  definition:
    $text: ./contracts/openapi.yaml
"""

_BILLING_CAT = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing
  annotations:
    agent-os.dev/owns-data: billing_db
spec:
  type: service
  owner: team-billing
  consumesApis:
    - accounts-http
"""

_NOTIF_CAT = """apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notifications
  annotations:
    agent-os.dev/owns-data: notif_db
spec:
  type: service
  owner: team-notif
"""

_OPENAPI_V1 = """openapi: 3.0.3
info:
  title: Accounts
  version: 1.0.0
paths:
  /v1/accounts/{id}:
    get:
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
  properties:
    id:
      type: string
    nickname:
      type: string
    unused_opt:
      type: string
"""

_SCHEMA_V2_OPT_REMOVED = """Account:
  type: object
  required:
    - id
  properties:
    id:
      type: string
"""


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


class _BoundaryRepoMixin:
    root: Path

    def write(self, rel: str, text: str) -> None:
        fp = self.root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(text, encoding="utf-8")

    def setup_base_repo(self) -> None:
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "t@example.invalid")
        _git(self.root, "config", "user.name", "t")
        _git(self.root, "config", "commit.gpgsign", "false")
        self.write("catalog-info.yaml", _ROOT_CAT)
        self.write("services/accounts/catalog-info.yaml", _ACCOUNTS_CAT)
        self.write("services/accounts/contracts/openapi.yaml", _OPENAPI_V1)
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V1)
        self.write("services/accounts/client/http.py", "def get_account(aid):\n    return aid\n")
        self.write("services/billing/catalog-info.yaml", _BILLING_CAT)
        self.write("services/notifications/catalog-info.yaml", _NOTIF_CAT)

    def run_contracts_cli(self, argv: list[str]) -> tuple[int, str, str]:
        import v4_cli

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = v4_cli.dispatch_command("contracts", argv)
        return int(code), out.getvalue(), err.getvalue()


class TestServiceBoundariesStatic(_BoundaryRepoMixin, unittest.TestCase):
    """Verify static cross-service import, shared DB ownership, and undeclared base-URL env rules."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.setup_base_repo()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_cross_service_imports_python_and_js_and_client_allowlist(self) -> None:
        import service_boundaries as sb

        # Clean allowed client imports + self-import + commented-out import -> PASS
        self.write(
            "services/billing/ok.py",
            "from services.accounts.client import http\n"
            "import services.billing.helpers\n",
        )
        self.write(
            "services/billing/ok.ts",
            "// import { secret } from '../accounts/internal/db';\n"
            "import { fetchAcc } from '../accounts/client/http';\n",
        )
        clean = sb.analyze_service_boundaries(self.root)
        self.assertTrue(clean["passed"], clean["findings"])
        self.assertEqual(clean["summary"]["cross_service_imports"], 0)

        # Violations: Python absolute, relative, `from services import accounts`, dynamic import, prefix-bypass, JS relative & require
        self.write(
            "services/billing/bad.py",
            "import importlib\n"
            "import services.accounts.models\n"
            "from ..accounts import db\n"
            "from services import accounts\n"
            "import services.accounts.client_evil\n"
            'mod = importlib.import_module("services.accounts.secret")\n',
        )
        self.write(
            "services/billing/bad.ts",
            "import { User } from '../accounts/internal/models';\n"
            "const repo = require('services/accounts/repo');\n",
        )
        rep = sb.analyze_service_boundaries(self.root)
        self.assertFalse(rep["passed"])
        imp_hits = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/contracts/cross-service-import"]
        self.assertEqual(len(imp_hits), 7, imp_hits)
        self.assertTrue(all(h["severity"] == "high" and h["target_service"] == "accounts" for h in imp_hits))

    def test_shared_database_ownership_annotation_and_env_vars(self) -> None:
        import service_boundaries as sb

        # Distinct DB env vars & same-service multi-file usage -> PASS
        self.write("services/accounts/db.py", 'import os\nURL = os.environ["ACCOUNTS_DATABASE_URL"]\n')
        self.write("services/accounts/migrate.py", 'import os\nURL = os.getenv("ACCOUNTS_DATABASE_URL")\n')
        self.write("services/billing/db.ts", "export const u = process.env.BILLING_DB_URL;\n")
        clean = sb.analyze_service_boundaries(self.root)
        self.assertTrue(clean["passed"], clean["findings"])

        # 1. Shared DB env var across services (Python + TS reading same DATABASE_URL and REDIS_URL)
        self.write("services/accounts/cache.py", 'import os\nU = os.getenv("DATABASE_URL")\nR = os.environ.get("REDIS_URL")\n')
        self.write("services/billing/cache.ts", 'export const u = process.env["DATABASE_URL"];\nexport const r = process.env.REDIS_URL;\n')
        # 2. Duplicate agent-os.dev/owns-data annotation
        self.write("services/billing/catalog-info.yaml", _BILLING_CAT.replace("billing_db", "accounts_db"))
        rep = sb.analyze_service_boundaries(self.root)
        self.assertFalse(rep["passed"])
        db_hits = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/contracts/shared-database-ownership"]
        self.assertEqual(len(db_hits), 3, db_hits)
        joined = " ".join(h["message"] for h in db_hits)
        self.assertIn("accounts_db", joined)
        self.assertIn("DATABASE_URL", joined)
        self.assertIn("REDIS_URL", joined)

    def test_undeclared_base_url_env_var_python_and_js(self) -> None:
        import service_boundaries as sb

        # Provider reading its own env + declared consumer `billing` -> PASS
        self.write("services/accounts/cfg.py", 'import os\nSELF_URL = os.getenv("ACCOUNTS_BASE_URL")\n')
        self.write("services/billing/client.py", 'import os\nACC_URL = os.environ["ACCOUNTS_BASE_URL"]\n')
        clean = sb.analyze_service_boundaries(self.root)
        self.assertTrue(clean["passed"], clean["findings"])

        # Undeclared service `notifications` reads ACCOUNTS_BASE_URL in Python & TS -> HIGH
        self.write("services/notifications/send.py", 'import os\nU = os.getenv("ACCOUNTS_BASE_URL")\n')
        self.write("services/notifications/web.ts", "const u = process.env.ACCOUNTS_BASE_URL;\n")
        rep = sb.analyze_service_boundaries(self.root)
        self.assertFalse(rep["passed"])
        env_hits = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/contracts/undeclared-base-url-env"]
        self.assertEqual(len(env_hits), 2, env_hits)
        self.assertTrue(all(h["service"] == "notifications" and h["env_var"] == "ACCOUNTS_BASE_URL" for h in env_hits))

        # Also works when agent-os.dev/base-url-env is declared on kind: API
        api_env_cat = _ACCOUNTS_CAT.replace(
            "  name: accounts-http\nspec:",
            "  name: accounts-http\n  annotations:\n    agent-os.dev/base-url-env: ACCOUNTS_API_URL\nspec:",
        )
        self.write("services/accounts/catalog-info.yaml", api_env_cat)
        self.write("services/notifications/api_call.py", 'import os\nV = os.environ["ACCOUNTS_API_URL"]\n')
        rep2 = sb.analyze_service_boundaries(self.root)
        self.assertTrue(any(f.get("env_var") == "ACCOUNTS_API_URL" for f in rep2["findings"]))


class TestConsumerOptionalFieldAndWiring(_BoundaryRepoMixin, unittest.TestCase):
    """Verify removed optional response field consumer scan, CLI JSON output & v4_pipeline stage."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.setup_base_repo()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_removed_optional_response_field_used_by_consumer_is_high(self) -> None:
        self.write(
            "services/billing/invoice.py",
            "def label(acct, raw):\n"
            "    return acct.nickname or raw['nickname'] or raw.get('nickname')\n",
        )
        self.write(
            "services/billing/ui.ts",
            "export function render(acct: any) { const { nickname } = acct; return acct.nickname ?? nickname; }\n",
        )
        # Non-consumer using `.nickname` must NOT be flagged
        self.write("services/notifications/fmt.py", "def fmt(u):\n    return u.nickname\n")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "base with consumer usage")

        # Remove optional `nickname` and `unused_opt` from Account schema
        self.write("services/accounts/contracts/schemas/account.yaml", _SCHEMA_V2_OPT_REMOVED)
        code, out, _ = self.run_contracts_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertFalse(payload["passed"])
        cat = payload["catalog"]
        self.assertIn("boundaries", cat)
        bounds = cat["boundaries"]
        self.assertFalse(bounds["passed"])
        opt_hits = [
            f for f in bounds["findings"]
            if f["rule_id"] == "repo-guard/contracts/consumer-optional-field-removed"
        ]
        self.assertGreaterEqual(len(opt_hits), 2, opt_hits)
        hit_files = {h["file"] for h in opt_hits}
        self.assertIn("services/billing/invoice.py", hit_files)
        self.assertIn("services/billing/ui.ts", hit_files)
        self.assertNotIn("services/notifications/fmt.py", hit_files)
        self.assertTrue(all(h["field"] == "nickname" and h["severity"] == "high" for h in opt_hits))
        # Also verify consumer-optional-field-removed closes the oasdiff blind spot even when
        # diff_openapi_specs returns zero breaking changes (as raw oasdiff does for optional fields)
        empty_oas = {"passed": True, "engine": "oasdiff", "degraded": False, "tool_error": "", "breaking_changes": [], "expired_sunsets": []}
        with mock.patch("contract_guard.diff_openapi_specs", return_value=empty_oas):
            code_blind, out_blind, _ = self.run_contracts_cli([str(self.root), "--catalog", "--base", "main", "--json"])
        self.assertEqual(code_blind, 1)
        blind_cat = json.loads(out_blind)["catalog"]
        self.assertFalse(blind_cat["passed"])
        self.assertGreaterEqual(blind_cat["boundaries"]["summary"]["consumer_optional_field_removed"], 2)

        # Also verify committed --head HEAD materializes service sources accurately
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "remove optional field")
        code_h, out_h, _ = self.run_contracts_cli([str(self.root), "--catalog", "--base", "HEAD~1", "--head", "HEAD", "--json"])
        self.assertEqual(code_h, 1)
        self.assertGreaterEqual(json.loads(out_h)["catalog"]["boundaries"]["summary"]["consumer_optional_field_removed"], 2)

    def test_catalog_without_base_and_v4_pipeline_surface_boundaries(self) -> None:
        import sbom
        import v4_pipeline

        self.write("services/billing/leak.py", "import services.accounts.internal\n")
        code, out, _ = self.run_contracts_cli([str(self.root), "--catalog", "--json"])
        self.assertEqual(code, 1)
        cat = json.loads(out)["catalog"]
        self.assertFalse(cat["boundaries"]["passed"])
        self.assertEqual(cat["boundaries"]["summary"]["cross_service_imports"], 1)

        # Full-scan v4_pipeline surfaces service_boundaries when catalog exists
        inv = sbom.collect_inventory(self.root)
        state = {
            "sbom_summary": inv.to_summary_dict([]),
            "ai_guard_meta": {},
            "findings": [],
            "forensics": {},
            "inventory": inv,
            "sca_vulns": [],
            "cfg": {"disabled": []},
            "include_sca": False,
            "include_security": False,
        }
        v4_findings, _arch = v4_pipeline.run_v4_enrichment(self.root, state, include_ai_guard=False)
        self.assertTrue(any(f.get("rule_id") == "repo-guard/contracts/cross-service-import" for f in v4_findings))
        self.assertEqual(state["ai_guard_meta"]["service_boundaries"]["cross_service_imports"], 1)

        # Repo without catalog-info.yaml skips boundaries cleanly
        with tempfile.TemporaryDirectory() as plain_tmp:
            plain = Path(plain_tmp).resolve()
            (plain / "app.py").write_text("x = 1\n", encoding="utf-8")
            p_inv = sbom.collect_inventory(plain)
            p_state = {**state, "sbom_summary": p_inv.to_summary_dict([]), "ai_guard_meta": {}, "inventory": p_inv}
            p_findings, _ = v4_pipeline.run_v4_enrichment(plain, p_state, include_ai_guard=False)
            self.assertFalse(any(f.get("_from") == "service_boundaries" for f in p_findings))


if __name__ == "__main__":
    unittest.main()
