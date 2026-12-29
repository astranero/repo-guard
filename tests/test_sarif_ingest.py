#!/usr/bin/env python3
"""RED-GREEN-REFACTOR tests for `sarif_ingest.py` and `--ingest-sarif` CLI integration."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _codeql_sarif() -> dict:
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "CodeQL",
                        "version": "2.19.0",
                        "rules": [
                            {
                                "id": "py/sql-injection",
                                "shortDescription": {"text": "SQL query built from user-controlled sources"},
                                "help": {"text": "Use parameterized SQL queries instead of string formatting."},
                                "defaultConfiguration": {"level": "error"},
                                "properties": {
                                    "security-severity": "9.8",
                                    "tags": ["security", "external/cwe/cwe-089"],
                                },
                            },
                            {
                                "id": "py/weak-hash",
                                "shortDescription": {"text": "Weak hash algorithm"},
                                "defaultConfiguration": {"level": "warning"},
                                "properties": {"tags": ["security", "external/cwe/cwe-328"]},
                            },
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": "py/sql-injection",
                        "level": "error",
                        "message": {"text": "This SQL query depends on a user-provided value."},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "src/db.py"},
                                    "region": {"startLine": 27},
                                }
                            }
                        ],
                        "partialFingerprints": {"primaryLocationLineHash": "abc123def456"},
                    },
                    {
                        "ruleId": "py/weak-hash",
                        "message": {"text": "MD5 is weak."},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "src/hash.py"},
                                    "region": {"startLine": 12},
                                }
                            }
                        ],
                        "suppressions": [{"kind": "inSource", "status": "accepted"}],
                    },
                ],
            }
        ],
    }


def _multi_driver_sarif() -> dict:
    return {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"name": "Gitleaks", "rules": []}},
                "results": [{
                    "ruleId": "aws-access-token",
                    "level": "error",
                    "message": {"text": "AWS Access Key detected"},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": "config/prod.env"}, "region": {"startLine": 3}}}],
                    "taxa": [{"id": "CWE-798"}],
                }],
            },
            {
                "tool": {"driver": {"name": "Grype", "rules": []}},
                "results": [{
                    "ruleId": "CVE-2024-9999",
                    "level": "warning",
                    "message": {"text": "Vulnerable openssl package"},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": "Dockerfile"}, "region": {"startLine": 1}}}],
                }],
            },
            {
                "tool": {"driver": {"name": "Ruff", "rules": []}},
                "results": [{
                    "ruleId": "F401",
                    "level": "note",
                    "message": {"text": "Unused import"},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": "../../etc/passwd"}, "region": {"startLine": 1}}}],
                }],
            },
        ],
    }


class TestSarifIngest(unittest.TestCase):
    """Verify SARIF 2.1.0 parsing, CWE/severity mapping, suppression, and security guards."""

    def test_parse_codeql_sarif_maps_critical_cwe_fingerprints_and_skips_suppressed(self) -> None:
        import sarif_ingest

        findings = sarif_ingest.parse_sarif_document(_codeql_sarif())
        self.assertEqual(len(findings), 1)
        f = findings[0]
        self.assertEqual(f["engine"], "sarif:codeql")
        self.assertEqual(f["rule_id"], "py/sql-injection")
        self.assertEqual(f["severity"], "critical")  # security-severity 9.8
        self.assertEqual(f["cwe"], "CWE-89")
        self.assertEqual(f["file"], "src/db.py")
        self.assertEqual(f["line"], 27)
        self.assertEqual(f["partial_fingerprints"]["primaryLocationLineHash"], "abc123def456")
        self.assertIn("parameterized", f["remediation"].lower())

        all_findings = sarif_ingest.parse_sarif_document(_codeql_sarif(), include_suppressed=True)
        self.assertEqual(len(all_findings), 2)
        self.assertEqual(all_findings[1]["severity"], "medium")
        self.assertEqual(all_findings[1]["cwe"], "CWE-328")

    def test_multi_driver_categories_taxa_cwe_and_artifact_uri_traversal_guard(self) -> None:
        import sarif_ingest

        findings = sarif_ingest.parse_sarif_document(_multi_driver_sarif())
        by_engine = {f["engine"]: f for f in findings}
        self.assertEqual(by_engine["sarif:gitleaks"]["category"], "security")
        self.assertEqual(by_engine["sarif:gitleaks"]["cwe"], "CWE-798")
        self.assertEqual(by_engine["sarif:gitleaks"]["severity"], "high")
        self.assertEqual(by_engine["sarif:grype"]["category"], "dependency")
        self.assertEqual(by_engine["sarif:grype"]["severity"], "medium")
        # Path traversal URI must NEVER pass through with `..` components
        self.assertEqual(by_engine["sarif:ruff"]["category"], "style")
        self.assertNotIn("..", by_engine["sarif:ruff"]["file"])

    def test_file_security_guards_workspace_confinement_sensitive_paths_and_size_limit(self) -> None:
        import sarif_ingest

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "repo"
            ws.mkdir()
            inside = ws / "codeql.sarif"
            inside.write_text(json.dumps(_codeql_sarif()), encoding="utf-8")
            outside = Path(tmp) / "outside.sarif"
            outside.write_text(json.dumps(_codeql_sarif()), encoding="utf-8")

            # Inside workspace passes
            ok_findings = sarif_ingest.ingest_sarif_file(inside, root=ws)
            self.assertEqual(len(ok_findings), 1)

            # Outside workspace rejected by default (`enforce_workspace=True`)
            with self.assertRaises(PermissionError):
                sarif_ingest.ingest_sarif_file(outside, root=ws)

            # Sensitive host paths always rejected even with enforce_workspace=False (POSIX + Windows)
            with self.assertRaises(PermissionError):
                sarif_ingest.ingest_sarif_file("/etc/passwd", root=ws, enforce_workspace=False)
            with self.assertRaises(PermissionError):
                sarif_ingest.ingest_sarif_file(Path(tmp) / ".ssh" / "id_rsa", root=ws, enforce_workspace=False)
            import mcp_ext_tools
            self.assertTrue(mcp_ext_tools.is_sensitive_host_path(Path("C:/etc/passwd")))

            # Max file size limit enforced
            with self.assertRaises(ValueError):
                sarif_ingest.ingest_sarif_file(inside, root=ws, max_bytes=16)

            # Invalid JSON & missing file raise typed errors
            bad_json = ws / "bad.sarif"
            bad_json.write_text("{not-json", encoding="utf-8")
            with self.assertRaises(ValueError):
                sarif_ingest.ingest_sarif_file(bad_json, root=ws)

            with self.assertRaises(FileNotFoundError):
                sarif_ingest.ingest_sarif_file(ws / "missing.sarif", root=ws)

    def test_cmd_check_ingest_sarif_flows_into_gate_and_json_output(self) -> None:
        import ai_repo_cli

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj"
            (root / "src").mkdir(parents=True)
            (root / "src" / "db.py").write_text('"""DB helper."""\n\n\ndef fetch(x: str) -> str:\n    """Fetch."""\n    return x\n', encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_db.py").write_text("def test_fetch():\n    assert len('abc') == 3\n", encoding="utf-8")
            sarif_file = Path(tmp) / "codeql.sarif"
            sarif_file.write_text(json.dumps(_codeql_sarif()), encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = ai_repo_cli.cmd_check([
                    str(root), "--no-sca", "--no-security", "--bridges", "builtin",
                    "--ingest-sarif", str(sarif_file), "--format", "json",
                ])
            self.assertEqual(rc, 1)  # critical CodeQL finding blocks gate
            payload = json.loads(buf.getvalue())
            self.assertFalse(payload["passed"])
            sarif_hits = [f for f in payload["findings"] if f.get("engine") == "sarif:codeql"]
            self.assertEqual(len(sarif_hits), 1)
            self.assertEqual(sarif_hits[0]["cwe"], "CWE-89")
            self.assertEqual(sarif_hits[0]["severity"], "critical")


if __name__ == "__main__":
    unittest.main()
