#!/usr/bin/env python3
"""RED-GREEN-REFACTOR tests for `bridge_registry.py` and `--bridges` CLI control plane."""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestBridgeRegistryCore(unittest.TestCase):
    """Verify ToolSpec registry, policy resolution, subprocess runner, deduper & probe."""

    def test_tool_registry_contains_core_oss_bridges_with_metadata(self) -> None:
        import bridge_registry as br

        for name in (
            "opengrep", "semgrep", "zizmor", "osv-scanner",
            "govulncheck", "cargo-audit", "guarddog", "oasdiff", "buf",
            "gitleaks", "betterleaks", "kingfisher", "trufflehog",
            "syft", "cdxgen", "grype", "sbomqs", "ruff", "biome",
        ):
            spec = br.get_tool_spec(name)
            self.assertIsNotNone(spec, f"Missing ToolSpec for {name}")
            self.assertEqual(spec.name, name)
            self.assertTrue(spec.domain)
            self.assertTrue(spec.license_id)
            self.assertGreater(spec.default_timeout, 0)

        self.assertTrue(br.get_tool_spec("trufflehog").opt_in_only)
        self.assertFalse(br.get_tool_spec("zizmor").opt_in_only)

    def test_resolve_bridge_policy_merges_config_and_cli_precedence(self) -> None:
        import bridge_registry as br

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Default when no config exists
            pol_default = br.resolve_bridge_policy(root)
            self.assertEqual(pol_default.mode, "auto")
            self.assertTrue(br.should_run_bridge(pol_default, "zizmor"))
            self.assertFalse(br.should_run_bridge(pol_default, "trufflehog"))

            # Project config overrides default mode, enabled, disabled, and timeouts
            cfg_dir = root / ".repo-guard"
            cfg_dir.mkdir()
            (cfg_dir / "config.json").write_text(json.dumps({
                "bridges": {
                    "mode": "builtin",
                    "enabled": ["trufflehog", "zizmor"],
                    "disabled": ["guarddog"],
                    "timeouts": {"osv-scanner": 90, "zizmor": -5},
                }
            }), encoding="utf-8")

            pol_cfg = br.resolve_bridge_policy(root)
            self.assertEqual(pol_cfg.mode, "builtin")
            self.assertFalse(br.should_run_bridge(pol_cfg, "zizmor"))
            self.assertEqual(br.bridge_timeout(pol_cfg, "osv-scanner"), 90)
            # Non-positive timeout falls back to spec default
            self.assertEqual(br.bridge_timeout(pol_cfg, "zizmor"), br.get_tool_spec("zizmor").default_timeout)

            # Explicit CLI mode overrides config mode
            pol_strict = br.resolve_bridge_policy(root, cli_mode="strict")
            self.assertEqual(pol_strict.mode, "strict")
            self.assertTrue(br.should_run_bridge(pol_strict, "trufflehog"))
            self.assertFalse(br.should_run_bridge(pol_strict, "guarddog"))

    def test_run_cli_tool_handles_missing_success_timeout_and_truncation(self) -> None:
        import bridge_registry as br

        spec = br.get_tool_spec("zizmor")
        with mock.patch("shutil.which", return_value=None):
            miss = br.run_cli_tool(spec, ["--version"])
            self.assertFalse(miss.available)
            self.assertFalse(miss.ok)
            self.assertIn("not found", miss.error.lower())

        fake_ok = mock.Mock(returncode=0, stdout="A" * 200, stderr="")
        with mock.patch("shutil.which", return_value="/opt/bin/zizmor"), \
             mock.patch("subprocess.run", return_value=fake_ok) as run_mock:
            res = br.run_cli_tool(spec, ["--format", "json"], cwd=Path("."), timeout=12, max_output_bytes=50)
            self.assertTrue(res.available)
            self.assertTrue(res.ok)
            self.assertEqual(len(res.stdout), 50)
            self.assertTrue(res.truncated)
            self.assertFalse(run_mock.call_args.kwargs["shell"])
            self.assertEqual(run_mock.call_args.args[0], ["/opt/bin/zizmor", "--format", "json"])

        with mock.patch("shutil.which", return_value="/opt/bin/zizmor"), \
             mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["zizmor"], timeout=5)):
            to_res = br.run_cli_tool(spec, ["--format", "json"], timeout=5)
            self.assertTrue(to_res.available)
            self.assertFalse(to_res.ok)
            self.assertTrue(to_res.timed_out)
            self.assertIn("timed out", to_res.error.lower())

    def test_dedupe_findings_prefers_higher_severity_and_preserves_distinct_packages(self) -> None:
        import bridge_registry as br

        builtin = [
            {
                "file": "./src/app.py", "line": 42, "severity": "medium",
                "cwe": "CWE-89", "rule_id": "repo-guard/security/sqli",
                "message": "Potential SQL injection", "engine": "builtin",
            },
            {
                "file": "requirements.txt", "line": 0, "severity": "medium",
                "cwe": "CWE-1395", "rule_id": "repo-guard/sca/pypi",
                "package": "requests", "advisory_id": "CVE-2024-1111",
                "message": "Vulnerable dependency requests 2.31.0", "engine": "builtin",
            },
            {
                "file": "requirements.txt", "line": 0, "severity": "medium",
                "cwe": "CWE-1395", "rule_id": "repo-guard/sca/pypi",
                "package": "urllib3", "advisory_id": "CVE-2024-2222",
                "message": "Vulnerable dependency urllib3 1.26.0", "engine": "builtin",
            },
        ]
        external = [
            {
                "file": "src/app.py", "line": 42, "severity": "high",
                "cwe": ["CWE-89: SQL Injection"], "rule_id": "codeql/py/sql-injection",
                "message": "Confirmed cross-file SQLi", "engine": "sarif:codeql",
            },
            {
                "file": "requirements.txt", "line": 0, "severity": "high",
                "cwe": "CWE-1395", "rule_id": "osv-scanner/CVE-2024-1111",
                "package": "requests", "advisory_id": "CVE-2024-1111",
                "message": "osv-scanner requests vuln", "engine": "osv-scanner",
            },
            {
                "file": "src/new.py", "line": 10, "severity": "critical",
                "cwe": "CWE-78", "rule_id": "sarif/cmdi",
                "message": "Command injection", "engine": "sarif:codeql",
            },
        ]

        merged = br.dedupe_findings(builtin, external)
        # 1) src/app.py:42 CWE-89 collapsed to higher-severity external finding
        sqli = [f for f in merged if f["file"] == "src/app.py" and f["line"] == 42]
        self.assertEqual(len(sqli), 1)
        self.assertEqual(sqli[0]["severity"], "high")
        self.assertEqual(sqli[0]["engine"], "sarif:codeql")
        self.assertIn("builtin", sqli[0].get("corroborated_by", []))

        # 2) Distinct line-0 packages preserved (requests AND urllib3 both present, requests upgraded)
        req_hits = [f for f in merged if f.get("package") == "requests"]
        url_hits = [f for f in merged if f.get("package") == "urllib3"]
        self.assertEqual(len(req_hits), 1)
        self.assertEqual(req_hits[0]["severity"], "high")
        self.assertEqual(req_hits[0]["engine"], "osv-scanner")
        self.assertEqual(len(url_hits), 1)

        # 3) New external finding preserved
        self.assertTrue(any(f["file"] == "src/new.py" and f["severity"] == "critical" for f in merged))

    def test_strict_missing_bridges_and_probe_all_bridges(self) -> None:
        import bridge_registry as br

        pol_strict = br.BridgePolicy(mode="strict", enabled=frozenset({"zizmor", "osv-scanner"}))
        receipts = [
            br.BridgeResult(tool="zizmor", domain="iac", available=False, mode="fallback").to_receipt(),
            br.BridgeResult(tool="osv-scanner", domain="sca", available=True, used=True, mode="oss").to_receipt(),
        ]
        with mock.patch("shutil.which", side_effect=lambda n: "/usr/bin/osv-scanner" if n == "osv-scanner" else None):
            missing = br.strict_missing_bridges(pol_strict, receipts)
            self.assertEqual(missing, ["zizmor"])
            self.assertEqual(br.strict_missing_bridges(br.BridgePolicy(mode="auto"), receipts), [])
            self.assertEqual(br.strict_missing_bridges(br.BridgePolicy(mode="builtin"), receipts), [])

        fake_ver = mock.Mock(returncode=0, stdout="zizmor 1.5.2\n", stderr="")
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/homebrew/bin/zizmor" if n == "zizmor" else None), \
             mock.patch("subprocess.run", return_value=fake_ver), \
             mock.patch("security_bridge.detect_tool_manager", side_effect=lambda n: "homebrew" if n == "zizmor" else "missing"):
            matrix = br.probe_all_bridges()
            by_name = {row["name"]: row for row in matrix}
            self.assertTrue(by_name["zizmor"]["installed"])
            self.assertEqual(by_name["zizmor"]["version"], "zizmor 1.5.2")
            self.assertEqual(by_name["zizmor"]["manager"], "homebrew")
            self.assertFalse(by_name["gitleaks"]["installed"])


class TestCheckCliBridgesAndSarifFlags(unittest.TestCase):
    """Verify `--bridges` and `--ingest-sarif` CLI parsing and end-to-end `check` execution."""

    def test_parse_check_args_accepts_bridges_and_ingest_sarif(self) -> None:
        import check_runner

        parsed, rc = check_runner.parse_check_args([
            ".", "--bridges", "strict", "--ingest-sarif", "a.sarif", "--ingest-sarif", "b.sarif",
        ])
        self.assertIsNone(rc)
        self.assertEqual(parsed.bridges, "strict")
        self.assertEqual(parsed.ingest_sarif, ["a.sarif", "b.sarif"])

        parsed_def, rc_def = check_runner.parse_check_args(["."])
        self.assertIsNone(rc_def)
        self.assertIsNone(parsed_def.bridges)
        self.assertEqual(parsed_def.ingest_sarif, [])

    def test_cmd_check_strict_fails_when_configured_bridge_missing_and_builtin_passes(self) -> None:
        import ai_repo_cli

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text('"""App."""\n\n\ndef add(a: int, b: int) -> int:\n    """Add."""\n    return a + b\n', encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text("def test_add():\n    assert 1 + 2 == 3\n", encoding="utf-8")
            (root / ".repo-guard").mkdir()
            (root / ".repo-guard" / "config.json").write_text(
                json.dumps({"bridges": {"enabled": ["zizmor"]}}), encoding="utf-8",
            )

            with mock.patch("shutil.which", return_value=None):
                buf_strict = io.StringIO()
                with redirect_stdout(buf_strict):
                    rc_strict = ai_repo_cli.cmd_check([
                        str(root), "--no-sca", "--no-security", "--bridges", "strict", "--format", "json",
                    ])
                self.assertEqual(rc_strict, 1)
                data_strict = json.loads(buf_strict.getvalue())
                self.assertFalse(data_strict["passed"])
                self.assertTrue(any("zizmor" in r for r in data_strict["gate"]["reasons"]))

                buf_builtin = io.StringIO()
                with redirect_stdout(buf_builtin):
                    rc_builtin = ai_repo_cli.cmd_check([
                        str(root), "--no-sca", "--no-security", "--bridges", "builtin", "--format", "json",
                    ])
                self.assertEqual(rc_builtin, 0)
                data_builtin = json.loads(buf_builtin.getvalue())
                self.assertTrue(data_builtin["passed"])
                self.assertEqual(data_builtin["bridges"]["mode"], "builtin")
                # Backwards-compatible schema keys preserved for agent-os
                for key in (
                    "project_name", "scores", "metrics", "sbom", "ai_guard",
                    "gate", "forensics", "arch_health", "value_stream",
                    "baselined", "findings", "passed",
                ):
                    self.assertIn(key, data_builtin)


if __name__ == "__main__":
    unittest.main()
