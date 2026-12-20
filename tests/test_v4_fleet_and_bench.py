#!/usr/bin/env python3
"""Comprehensive unit tests for repo-guard v4.0 `fleet_bench` (Zero-SaaS Fleet & 5-Tier Bench)."""
from __future__ import annotations

import ast
import contextlib
import io
import json
import pathlib
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import compliance_v4  # noqa: E402
import fleet_bench as fb  # noqa: E402
import sarif_reporter  # noqa: E402


def _make_cdx_doc(project_name: str, components: list[dict], *, cra_profile: bool = False) -> dict:
    meta: dict = {
        "timestamp": "2026-03-01T00:00:00Z",
        "component": {"type": "application", "bom-ref": f"pkg:generic/{project_name}@1.0.0", "name": project_name, "version": "1.0.0"},
    }
    if cra_profile:
        meta["properties"] = [{"name": "bsi:tr-03183-2:profile", "value": "2.1.0"}]
    direct_refs = [c["bom-ref"] for c in components if c.get("_direct")]
    clean_comps = [{k: v for k, v in c.items() if not k.startswith("_")} for c in components]
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "metadata": meta,
        "components": clean_comps,
        "dependencies": [{"ref": meta["component"]["bom-ref"], "dependsOn": direct_refs}],
    }


def _make_summary(
    repo_name: str,
    *,
    passed: bool = True,
    cra_ready: bool = True,
    scores: dict | None = None,
    findings: list[dict] | None = None,
    packages: list[dict] | None = None,
) -> dict:
    return {
        "project_name": repo_name,
        "path": f"/srv/repos/{repo_name}",
        "scanned_at": "2026-03-10T12:00:00Z",
        "passed": passed,
        "cra_ready": cra_ready,
        "scores": scores or {"quality": 92.0, "security": 95.0, "drift": 90.0, "sbom": 88.0},
        "findings": findings or [],
        "sbom": {"components": packages or [], "quality": {"score": (scores or {}).get("sbom", 88.0)}},
    }


class TestFleetStoreGovernance(unittest.TestCase):
    """Tests for Zero-SaaS SQLite WAL FleetStore ingestion and org-wide queries."""

    def test_wal_mode_and_schema_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = pathlib.Path(tmp) / "nested" / "fleet.sqlite"
            with fb.FleetStore(db_path) as store:
                conn = sqlite3.connect(str(db_path))
                try:
                    mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
                    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                finally:
                    conn.close()
                self.assertEqual(mode, "wal")
                self.assertTrue({"repos", "packages", "findings", "vex_statements"}.issubset(tables))
                self.assertEqual(store.fleet_summary()["total_repos"], 0)

    def test_multi_repo_ingest_summary_cdx_spdx3_sarif_and_queries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = root / "fleet.sqlite"
            with fb.FleetStore(db_path) as store:
                # Repo 1: payments-api (passing, CRA ready, reachable requests@2.31.0)
                sum1 = _make_summary(
                    "payments-api",
                    passed=True,
                    cra_ready=True,
                    scores={"quality": 94.0, "security": 96.0, "drift": 91.0, "sbom": 92.0},
                    findings=[
                        {"severity": "medium", "category": "security", "rule_id": "repo-guard/security/weak-hash", "cwe": "CWE-328", "file": "src/hash.py", "line": 12, "message": "Weak hash MD5 [CWE-328]"},
                    ],
                    packages=[
                        {"name": "requests", "version": "2.31.0", "ecosystem": "PyPI", "purl": "pkg:pypi/requests@2.31.0", "direct": True, "reachable": True, "licenses": ["Apache-2.0"]},
                        {"name": "urllib3", "version": "2.2.1", "ecosystem": "PyPI", "purl": "pkg:pypi/urllib3@2.2.1", "direct": False, "reachable": False, "licenses": ["MIT"]},
                    ],
                )
                rid1 = store.ingest_summary_json(sum1)
                self.assertEqual(rid1, "payments-api")

                # Repo 2: billing-worker (failing gate, not CRA ready, unreachable requests@2.31.0 via CycloneDX + SARIF)
                sum2 = _make_summary(
                    "billing-worker",
                    passed=False,
                    cra_ready=False,
                    scores={"quality": 62.0, "security": 55.0, "drift": 74.0, "sbom": 58.0},
                )
                sum2_file = root / "billing-worker.summary.json"
                sum2_file.write_text(json.dumps(sum2), encoding="utf-8")
                store.ingest_summary_json(sum2_file)

                cdx = _make_cdx_doc(
                    "billing-worker",
                    [
                        {
                            "_direct": True,
                            "type": "library",
                            "bom-ref": "pkg:pypi/requests@2.31.0",
                            "name": "requests",
                            "version": "2.31.0",
                            "purl": "pkg:pypi/requests@2.31.0",
                            "licenses": [{"license": {"id": "Apache-2.0"}}],
                            "properties": [
                                {"name": "repo-guard:ecosystem", "value": "pypi"},
                                {"name": "repo-guard:reachable", "value": "false"},
                            ],
                        },
                        {
                            "_direct": True,
                            "type": "library",
                            "bom-ref": "pkg:npm/%40types/node@20.11.0",
                            "name": "@types/node",
                            "version": "20.11.0",
                            "purl": "pkg:npm/%40types/node@20.11.0",
                            "licenses": [{"license": {"id": "MIT"}}],
                            "properties": [{"name": "repo-guard:reachable", "value": "true"}],
                        },
                    ],
                )
                cdx_path = root / "billing.cdx.json"
                cdx_path.write_text(json.dumps(cdx), encoding="utf-8")
                self.assertEqual(store.ingest_sbom_file("billing-worker", cdx_path), 2)

                sarif_doc = sarif_reporter.build_sarif([
                    {"severity": "high", "category": "security", "message": "Potential SQL injection [CWE-89]", "file": "src/db.py", "line": 44},
                    {"severity": "high", "category": "security", "message": "Potential SQL injection [CWE-89]", "file": "src/orders.py", "line": 19},
                ])
                sarif_path = root / "billing.sarif.json"
                sarif_path.write_text(json.dumps(sarif_doc), encoding="utf-8")
                self.assertEqual(store.ingest_sarif_file("billing-worker", sarif_path), 2)
                # Re-ingesting same SARIF is idempotent (no duplicates).
                self.assertEqual(store.ingest_sarif_file("billing-worker", sarif_path), 2)

                # Repo 3: portal-web (SPDX 3.0.1 JSON-LD + SPDX 3.0.1 Security VEX)
                spdx3_doc = compliance_v4.build_spdx3_jsonld({
                    "project_name": "portal-web",
                    "project_version": "2.0.0",
                    "components": [
                        {
                            "name": "requests",
                            "version": "2.32.3",
                            "purl": "pkg:pypi/requests@2.32.3",
                            "direct": True,
                            "effective_license": "Apache-2.0",
                            "bsi_properties": {"repo-guard:reachable": "true"},
                        },
                    ],
                })
                spdx3_path = root / "portal.spdx.json"
                spdx3_path.write_text(json.dumps(spdx3_doc), encoding="utf-8")
                self.assertEqual(store.ingest_sbom_file("portal-web", spdx3_path), 1)

                spdx3_vex = compliance_v4.build_spdx3_security_vex(
                    "portal-web",
                    [{
                        "id": "CVE-2025-99999",
                        "name": "requests",
                        "version": "2.32.3",
                        "purl": "pkg:pypi/requests@2.32.3",
                        "status": "not_affected",
                        "reachability": "Unreachable Dependency",
                        "reachability_tier": 3,
                        "justification": "vulnerable_code_not_in_execute_path",
                    }],
                )
                vex_path = root / "portal.vex.json"
                vex_path.write_text(json.dumps(spdx3_vex), encoding="utf-8")
                self.assertEqual(store.ingest_vex_file("portal-web", vex_path), 1)

                # Query 1: exact version + reachable_only
                reach_exact = store.query_package("requests@2.31.0", reachable_only=True)
                self.assertEqual([r["repo_id"] for r in reach_exact], ["payments-api"])
                self.assertTrue(reach_exact[0]["reachable"])
                self.assertEqual(reach_exact[0]["license"], "Apache-2.0")

                # Query 2: exact version without reachable filter returns both payments-api and billing-worker
                all_exact = store.query_package("requests@2.31.0", reachable_only=False)
                self.assertEqual({r["repo_id"] for r in all_exact}, {"payments-api", "billing-worker"})

                # Query 3: version operator >= and prefix match + scoped npm package
                ge_matches = store.query_package("requests@>=2.31.0", reachable_only=True)
                self.assertEqual({r["repo_id"] for r in ge_matches}, {"payments-api", "portal-web"})
                prefix_matches = store.query_package("requests@2.31")
                self.assertEqual({r["repo_id"] for r in prefix_matches}, {"payments-api", "billing-worker"})
                scoped_matches = store.query_package("@types/node@20.11.0", reachable_only=True)
                self.assertEqual([r["repo_id"] for r in scoped_matches], ["billing-worker"])

                # Query 4: failing gates
                failing = store.query_failing_gates()
                self.assertEqual([r["repo_id"] for r in failing], ["billing-worker"])
                self.assertEqual(failing[0]["high_count"], 2)
                self.assertEqual(failing[0]["total_findings"], 2)

                # Query 5: CRA readiness
                cra = store.query_cra_readiness()
                self.assertEqual(cra["total_repos"], 3)
                self.assertEqual(cra["cra_ready_count"], 1)
                self.assertEqual(cra["ready_repos"], ["payments-api"])
                self.assertEqual(set(cra["not_ready_repos"]), {"billing-worker", "portal-web"})

                # Query 6: Top CWEs & Fleet Summary
                top_cwes = store.query_top_cwes(limit=5)
                self.assertEqual(top_cwes[0]["cwe"], "CWE-89")
                self.assertEqual(top_cwes[0]["count"], 2)

                summary = store.fleet_summary()
                self.assertEqual(summary["total_repos"], 3)
                self.assertEqual(summary["passing_repos"], 2)
                self.assertEqual(summary["failing_repos"], 1)
                self.assertEqual(summary["total_packages"], 5)
                self.assertEqual(summary["reachable_packages"], 3)
                self.assertEqual(summary["total_findings"], 3)
                self.assertEqual(summary["high_findings"], 2)
                self.assertEqual(summary["total_vex_statements"], 1)

    def test_ingest_directory_and_cmd_fleet_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            artifacts = root / "governance-artifacts"
            (artifacts / "svc-alpha").mkdir(parents=True)
            (artifacts / "svc-beta").mkdir(parents=True)

            (artifacts / "svc-alpha" / "report.summary.json").write_text(
                json.dumps(_make_summary("svc-alpha", passed=True, cra_ready=True)),
                encoding="utf-8",
            )
            (artifacts / "svc-alpha" / "bom.cdx.json").write_text(
                json.dumps(_make_cdx_doc("svc-alpha", [{
                    "_direct": True, "type": "library", "bom-ref": "pkg:pypi/requests@2.31.0",
                    "name": "requests", "version": "2.31.0", "purl": "pkg:pypi/requests@2.31.0",
                    "properties": [{"name": "repo-guard:reachable", "value": "true"}],
                }], cra_profile=True)),
                encoding="utf-8",
            )
            (artifacts / "svc-beta" / "report.summary.json").write_text(
                json.dumps(_make_summary("svc-beta", passed=False, cra_ready=False)),
                encoding="utf-8",
            )
            (artifacts / "svc-beta" / "results.sarif.json").write_text(
                json.dumps(sarif_reporter.build_sarif([
                    {"severity": "high", "category": "security", "message": "Command injection [CWE-78]", "file": "cli.py", "line": 9},
                ])),
                encoding="utf-8",
            )
            (artifacts / "svc-beta" / "invalid.json").write_text("{broken json", encoding="utf-8")

            db_path = root / "cli-fleet.sqlite"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = fb.cmd_fleet(["--db", str(db_path), "--json", "ingest", str(artifacts)])
            self.assertEqual(rc, 0)
            ingested = json.loads(buf.getvalue())
            self.assertEqual(ingested["summaries"], 2)
            self.assertEqual(ingested["sbom_files"], 1)
            self.assertEqual(ingested["sarif_files"], 1)
            self.assertEqual(ingested["skipped"], 1)
            self.assertEqual(ingested["repos_total"], 2)

            # Test CLI flags placed AFTER subcommand as well
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = fb.cmd_fleet(["query-pkg", "requests@2.31.0", "--reachable-only", "--db", str(db_path), "--json"])
            self.assertEqual(rc, 0)
            hits = json.loads(buf.getvalue())
            self.assertEqual([h["repo_id"] for h in hits], ["svc-alpha"])

            for subcmd in ("summary", "failing-gates", "cra-readiness"):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = fb.cmd_fleet([subcmd, "--db", str(db_path), "--json"])
                self.assertEqual(rc, 0)
                parsed = json.loads(buf.getvalue())
                self.assertIsNotNone(parsed)

    def test_duckdb_optional_accelerator_graceful_and_mocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = pathlib.Path(tmp) / "fleet.sqlite"
            with fb.FleetStore(db_path) as store:
                with mock.patch.object(fb, "_load_duckdb", return_value=None):
                    self.assertFalse(store.duckdb_available())
                    with self.assertRaises(RuntimeError):
                        store.export_duckdb(pathlib.Path(tmp) / "out.duckdb")

                executed: list[str] = []

                class _FakeConn:
                    def execute(self, sql: str, _params: object = None) -> None:
                        executed.append(sql)

                    def close(self) -> None:
                        pass

                fake_mod = types.SimpleNamespace(connect=lambda _path: _FakeConn())
                with mock.patch.object(fb, "_load_duckdb", return_value=fake_mod):
                    self.assertTrue(store.duckdb_available())
                    out = store.export_duckdb(pathlib.Path(tmp) / "fleet.duckdb")
                    self.assertEqual(out.name, "fleet.duckdb")
                    self.assertTrue(any("ATTACH ? AS src_fleet" in s for s in executed))
                    self.assertEqual(sum(1 for s in executed if "CREATE OR REPLACE TABLE" in s), 4)

    def test_spdx2_openvex_and_version_operators(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = root / "fleet.sqlite"
            spdx2 = {
                "spdxVersion": "SPDX-2.3",
                "packages": [
                    {"SPDXID": "SPDXRef-RootApplication", "name": "legacy-svc", "versionInfo": "1.0.0"},
                    {
                        "SPDXID": "SPDXRef-pypi-urllib3",
                        "name": "urllib3",
                        "versionInfo": "1.26.18",
                        "licenseDeclared": "MIT",
                        "reachable": True,
                        "externalRefs": [{"referenceType": "purl", "referenceLocator": "pkg:pypi/urllib3@1.26.18"}],
                    },
                    {
                        "SPDXID": "SPDXRef-pypi-click",
                        "name": "click",
                        "versionInfo": "8.1.7",
                        "licenseDeclared": "NOASSERTION",
                        "externalRefs": [{"referenceType": "purl", "referenceLocator": "pkg:pypi/click@8.1.7"}],
                    },
                ],
                "relationships": [
                    {"spdxElementId": "SPDXRef-RootApplication", "relationshipType": "DEPENDS_ON", "relatedSpdxElement": "SPDXRef-pypi-urllib3"},
                ],
            }
            openvex = {
                "@context": "https://openvex.dev/ns/v0.2.0",
                "statements": [
                    {
                        "vulnerability": {"name": "CVE-2025-11111"},
                        "products": [{"@id": "pkg:pypi/urllib3@1.26.18"}],
                        "status": "not_affected",
                        "justification": "vulnerable_code_not_in_execute_path",
                    },
                ],
            }
            with fb.FleetStore(db_path) as store:
                self.assertEqual(store.ingest_sbom_file("legacy-svc", spdx2), 2)
                self.assertEqual(store.ingest_vex_file("legacy-svc", openvex), 1)
                self.assertEqual(len(store.query_package("urllib3@<2.0.0", reachable_only=True)), 1)
                self.assertEqual(len(store.query_package("urllib3@<=1.26.18")), 1)
                self.assertEqual(len(store.query_package("urllib3@>1.26.0")), 1)
                self.assertEqual(len(store.query_package("urllib3@==1.26.18")), 1)
                self.assertEqual(len(store.query_package("urllib3@1.26.*")), 1)
                self.assertEqual(len(store.query_package("urllib3@>=2.0.0")), 0)
                click_rows = store.query_package("click")
                self.assertEqual(len(click_rows), 1)
                self.assertEqual(click_rows[0]["license"], "")
                self.assertFalse(click_rows[0]["direct"])
                self.assertEqual(store.fleet_summary()["total_vex_statements"], 1)


class TestFiveTierBenchHarness(unittest.TestCase):
    """Tests for the 5-Tier De-Leaked Evaluation & Calibration Harness."""

    def test_classification_metrics_math(self) -> None:
        perfect = fb.compute_classification_metrics(10, 0, 10, 0)
        self.assertEqual(perfect["precision"], 1.0)
        self.assertEqual(perfect["recall"], 1.0)
        self.assertEqual(perfect["f1"], 1.0)
        self.assertEqual(perfect["fpr"], 0.0)
        self.assertEqual(perfect["youdens_j"], 1.0)

        blind = fb.compute_classification_metrics(0, 0, 5, 5)
        self.assertEqual(blind["precision"], 0.0)
        self.assertEqual(blind["recall"], 0.0)
        self.assertEqual(blind["youdens_j"], 0.0)

        mixed = fb.compute_classification_metrics(8, 2, 8, 2)
        self.assertAlmostEqual(mixed["precision"], 0.8)
        self.assertAlmostEqual(mixed["recall"], 0.8)
        self.assertAlmostEqual(mixed["fpr"], 0.2)
        self.assertAlmostEqual(mixed["youdens_j"], 0.6)

    def test_tier2_temporal_holdout_and_strict_tp_semantics(self) -> None:
        # Built-in holdout filtering with strict cutoff dates
        res_2025 = fb.run_tier2_cve_pairs(cutoff_date="2025-01-01")
        self.assertEqual(res_2025["excluded_pre_cutoff_count"], 2)
        self.assertEqual(res_2025["evaluated_pairs"], 4)
        self.assertEqual(res_2025["strict_tp_count"], 4)
        self.assertTrue(all(p["disclosed_date"] >= "2025-01-01" for p in res_2025["pairs"]))

        res_late = fb.run_tier2_cve_pairs(cutoff_date="2025-08-01")
        self.assertEqual(res_late["evaluated_pairs"], 2)
        self.assertEqual(res_late["excluded_pre_cutoff_count"], 4)
        self.assertTrue(all(p["disclosed_date"] >= "2025-08-01" for p in res_late["pairs"]))

        # External pinned JSON specs testing strict TP rejection when post-fix still flags or wrong file flagged
        custom_pairs = {
            "pairs": [
                {
                    "id": "CVE-2024-0001",
                    "cwe": "CWE-89",
                    "disclosed_date": "2024-01-10",
                    "vulnerable_file": "old.py",
                    "pre_fix_source": "def q(c, x):\n    return c.execute(f'SELECT * FROM t WHERE id={x}')\n",
                    "post_fix_source": "def q(c, x):\n    return c.execute('SELECT * FROM t WHERE id=?', (x,))\n",
                },
                {
                    "id": "CVE-2026-0001",
                    "cwe": "CWE-95",
                    "disclosed_date": "2026-01-15",
                    "vulnerable_file": "good_pair.py",
                    "pre_fix_source": "def f(x):\n    return eval(x)\n",
                    "post_fix_source": "import ast\ndef f(x):\n    return ast.literal_eval(x)\n",
                },
                {
                    "id": "CVE-2026-0002",
                    "cwe": "CWE-95",
                    "disclosed_date": "2026-01-20",
                    "vulnerable_file": "unfixed_post.py",
                    "pre_fix_source": "def f(x):\n    return eval(x)\n",
                    "post_fix_source": "def f(x):\n    return eval(x)\n",
                },
                {
                    "id": "CVE-2026-0003",
                    "cwe": "CWE-95",
                    "disclosed_date": "2026-01-25",
                    "vulnerable_file": "wrong_target.py",
                    "pre_fix_files": {"other.py": "def f(x):\n    return eval(x)\n", "wrong_target.py": "def ok():\n    return 1\n"},
                    "post_fix_files": {"other.py": "def ok():\n    return 1\n", "wrong_target.py": "def ok():\n    return 1\n"},
                },
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = pathlib.Path(tmp) / "cve_pairs.json"
            spec_path.write_text(json.dumps(custom_pairs), encoding="utf-8")
            ext = fb.run_tier2_cve_pairs(cutoff_date="2025-01-01", pairs_path=spec_path)
            self.assertEqual(ext["excluded_pre_cutoff_count"], 1)
            self.assertEqual(ext["evaluated_pairs"], 3)
            by_id = {p["id"]: p for p in ext["pairs"]}
            self.assertTrue(by_id["CVE-2026-0001"]["strict_tp"])
            self.assertFalse(by_id["CVE-2026-0002"]["strict_tp"])
            self.assertFalse(by_id["CVE-2026-0002"]["post_fix_clean"])
            self.assertFalse(by_id["CVE-2026-0003"]["strict_tp"])
            self.assertFalse(by_id["CVE-2026-0003"]["pre_fix_flagged"])
            self.assertEqual(ext["strict_tp_count"], 1)
            self.assertEqual(ext["metrics"]["fp"], 1)

    def test_tier3_mutate_python_snippet_transforms_and_invariance(self) -> None:
        src = (
            "def read_file(request):\n"
            "    target = request.args[\"path\"]\n"
            "    return open(target).read()\n"
        )
        mut_a = fb.mutate_python_snippet(src, seed=7)
        mut_b = fb.mutate_python_snippet(src, seed=99)
        self.assertEqual(
            set(mut_a["transforms"]),
            {"identifier_renaming", "benign_comment_injection", "dead_branch_insertion", "cross_file_helper_extraction"},
        )
        self.assertEqual(len(mut_a["files"]), 2)
        self.assertIn("app.py", mut_a["files"])
        self.assertNotEqual(mut_a["helper_file"], mut_b["helper_file"])
        # Both generated files parse cleanly as valid Python and contain the mutations.
        for code in mut_a["files"].values():
            ast.parse(code)
            self.assertIn("if False:", code)
            self.assertIn("# ", code)
        self.assertIn("target", mut_a["renamed_symbols"])
        self.assertNotIn("target", mut_a["source"])
        self.assertIn(mut_a["helper_file"].removesuffix(".py"), mut_a["source"])

        # Real repo-guard dataflow still flags the mutated cross-file workspace!
        findings = fb._scan_workspace_security(mut_a["files"])
        self.assertTrue(findings, "Mutated cross-file path traversal must remain detected")

    def test_full_five_tier_bench_suite_and_cli(self) -> None:
        report = fb.run_bench_suite("all", cutoff_date="2025-01-01")
        self.assertEqual(report["schema_version"], "4.0")
        tiers = report["tiers"]
        self.assertEqual(
            set(tiers.keys()),
            {"tier1_synthetic", "tier2_cve_pairs", "tier3_mutations", "tier4_secrets", "tier5_latency"},
        )

        # Tier 1: Youden's J > 0.9 & explicitly synthetic-tagged
        t1 = tiers["tier1_synthetic"]
        self.assertEqual(t1["kind"], "synthetic_regression_floor_only")
        self.assertGreater(t1["overall"]["youdens_j"], 0.9)
        self.assertEqual(t1["overall"]["fpr"], 0.0)
        self.assertTrue({"CWE-89", "CWE-78", "CWE-95", "CWE-79", "CWE-502", "CWE-22", "CWE-328"}.issubset(t1["by_cwe"].keys()))

        # Tier 2: Strict temporal holdout & pre/post-fix TPs
        t2 = tiers["tier2_cve_pairs"]
        self.assertEqual(t2["excluded_pre_cutoff_count"], 2)
        self.assertEqual(t2["strict_tp_count"], t2["evaluated_pairs"])
        self.assertEqual(t2["metrics"]["fpr"], 0.0)

        # Tier 3: Semantic mutation invariance survival rate
        t3 = tiers["tier3_mutations"]
        self.assertGreaterEqual(t3["mutation_survival_rate"], 0.95)
        self.assertEqual(t3["baseline_detected"], t3["baseline_total"])

        # Tier 4: Secret corpus F1 = 1.0, FPR = 0.0
        t4 = tiers["tier4_secrets"]
        self.assertEqual(t4["metrics"]["f1"], 1.0)
        self.assertEqual(t4["metrics"]["fpr"], 0.0)

        # Tier 5: Warm incremental p95 < 100ms & peak memory recorded
        t5 = tiers["tier5_latency"]
        self.assertLess(t5["warm_p95_ms"], 100.0)
        self.assertTrue(t5["budgets"]["within_incremental_budget"])
        self.assertGreater(t5["peak_mb"], 0.0)
        self.assertLessEqual(t5["warm_p50_ms"], t5["warm_p95_ms"])
        self.assertLessEqual(t5["warm_p95_ms"], t5["warm_p99_ms"])

        # CLI `cmd_bench` with `--output` + text and `--json`
        with tempfile.TemporaryDirectory() as tmp:
            out_file = pathlib.Path(tmp) / "bench-report.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = fb.cmd_bench(["--suite", "secrets", "--cutoff", "2025-01-01", "--output", str(out_file)])
            self.assertEqual(rc, 0)
            self.assertIn("Tier 4 Secrets Corpus", buf.getvalue())
            saved = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(saved["tiers"]["tier4_secrets"]["metrics"]["f1"], 1.0)

            buf_json = io.StringIO()
            with contextlib.redirect_stdout(buf_json):
                rc_j = fb.cmd_bench(["--suite", "latency", "--target", str(ROOT / "src" / "metrics.py"), "--json"])
            self.assertEqual(rc_j, 0)
            lat_json = json.loads(buf_json.getvalue())
            self.assertEqual(lat_json["tiers"]["tier5_latency"]["target_file"], "metrics.py")
            self.assertLess(lat_json["tiers"]["tier5_latency"]["warm_p95_ms"], 100.0)

    def test_bench_error_and_mutation_fallback_edges(self) -> None:
        with self.assertRaises(ValueError):
            fb.run_bench_suite("nonexistent-suite")
        plain = fb.mutate_python_snippet("VALUE = 42\n", seed=3)
        self.assertEqual(plain["transforms"], ["benign_comment_injection"])
        self.assertIn("VALUE = 42", plain["source"])


if __name__ == "__main__":
    unittest.main()
