#!/usr/bin/env python3
"""RED-GREEN-REFACTOR tests for Slice 2.1: Secret scanning OSS bridges & fallback decoding."""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

RAW_GH = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz1234567890"
RAW_STRIPE = "sk_" + "live_51SecretBridgeFixtureToken9a2f"
RAW_AWS = "AKIA" + "IOSFODNN7REALKEY"
RAW_SLACK = "xoxb-" + "123456789012-987654321098-AbCdEfGhIjKlMnOp"


def _golden_leaks_json(secret: str, *, commit: str = "") -> str:
    return json.dumps([
        {
            "RuleID": "github-pat",
            "Description": f"Detected GitHub Personal Access Token ({secret})",
            "File": "src/settings.py",
            "StartLine": 14,
            "EndLine": 14,
            "Secret": secret,
            "Match": f'GITHUB_TOKEN = "{secret}"',
            "Commit": commit,
            "Fingerprint": "fp-123",
        }
    ])


def _golden_kingfisher_json(secret: str, *, validated: bool = False) -> str:
    return json.dumps({
        "phase": "text",
        "findings": [
            {
                "ruleId": "kingfisher.stripe.1",
                "finding_fingerprint": "14085685380484734428",
                "file": "billing/client.py",
                "line": 27,
                "secret": secret,
                "validation": {
                    "outcome": "valid" if validated else "assumed",
                    "status": "Active" if validated else "Not Validated",
                },
            }
        ],
    })


def _golden_trufflehog_ndjson(secret: str, *, is_git: bool = False, verified: bool = False) -> str:
    if is_git:
        meta = {"Git": {"commit": "deadbeef1234567890", "file": "deploy/env.sh", "line": 9}}
    else:
        meta = {"Filesystem": {"file": "deploy/env.sh", "line": 9}}
    entry = {
        "SourceMetadata": {"Data": meta},
        "DetectorName": "Slack",
        "DetectorDescription": "Slack bot token",
        "Verified": verified,
        "Raw": secret,
        "Redacted": secret,
    }
    return "info: starting scan\n" + json.dumps(entry) + "\n"


class TestSecretBridgesPriorityAndAdapters(unittest.TestCase):
    """Verify priority order, all 4 CLI adapters, git history vs working tree, and redaction."""

    def test_priority_resolution_prefers_betterleaks_then_gitleaks_then_kingfisher_then_optin_trufflehog(self) -> None:
        import bridge_registry as br
        import secret_bridges as sb

        all_bins = {"betterleaks", "gitleaks", "kingfisher", "trufflehog"}
        pol_auto = br.BridgePolicy(mode="auto")

        with mock.patch("shutil.which", side_effect=lambda n: f"/opt/bin/{n}" if n in all_bins else None):
            self.assertEqual(sb.resolve_secret_tool(pol_auto), "betterleaks")

        no_bl = all_bins - {"betterleaks"}
        with mock.patch("shutil.which", side_effect=lambda n: f"/opt/bin/{n}" if n in no_bl else None):
            self.assertEqual(sb.resolve_secret_tool(pol_auto), "gitleaks")

        only_kf_th = {"kingfisher", "trufflehog"}
        with mock.patch("shutil.which", side_effect=lambda n: f"/opt/bin/{n}" if n in only_kf_th else None):
            self.assertEqual(sb.resolve_secret_tool(pol_auto), "kingfisher")

        # trufflehog is AGPL-3.0 opt-in ONLY: not picked in default auto mode
        with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/trufflehog" if n == "trufflehog" else None):
            self.assertIsNone(sb.resolve_secret_tool(pol_auto))
            pol_optin = br.BridgePolicy(mode="auto", enabled=frozenset({"trufflehog"}))
            self.assertEqual(sb.resolve_secret_tool(pol_optin), "trufflehog")

    def test_betterleaks_and_gitleaks_dir_and_full_git_history_with_zero_secret_leakage(self) -> None:
        import bridge_registry as br
        import sarif_reporter
        import secret_bridges as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()

            # 1. Betterleaks working tree (dir)
            fake_dir = mock.Mock(returncode=1, stdout=_golden_leaks_json(RAW_GH), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/betterleaks" if n == "betterleaks" else None), \
                 mock.patch("subprocess.run", return_value=fake_dir) as run_mock:
                res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"), scan_history=False)

            self.assertTrue(res.available)
            self.assertTrue(res.used)
            self.assertEqual(res.tool, "betterleaks")
            self.assertEqual(res.mode, "oss")
            argv = run_mock.call_args.args[0]
            self.assertEqual(argv[:2], ["/opt/bin/betterleaks", "filesystem"])
            self.assertFalse(run_mock.call_args.kwargs.get("shell", False))
            self.assertEqual(len(res.findings), 1)
            hit = res.findings[0]
            self.assertEqual(hit["secret_preview"], "ghp_****7890")
            self.assertEqual(hit["file"], "src/settings.py")
            self.assertEqual(hit["line"], 14)
            self.assertEqual(hit["engine"], "betterleaks")

            # Raw secret MUST NEVER appear in findings, receipt, JSON, or SARIF
            dumped = json.dumps(res.findings) + json.dumps(res.to_receipt())
            sarif_doc = json.dumps(sarif_reporter.build_sarif(res.findings, root=root))
            self.assertNotIn(RAW_GH, dumped)
            self.assertNotIn("AbCdEfGhIjKl", dumped)
            self.assertNotIn(RAW_GH, sarif_doc)

            # 2. Gitleaks full git history (git subcommand, lifting 200-commit ceiling)
            fake_git = mock.Mock(returncode=1, stdout=_golden_leaks_json(RAW_GH, commit="a1b2c3d4e5f60000"), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/gitleaks" if n == "gitleaks" else None), \
                 mock.patch("subprocess.run", return_value=fake_git) as run_mock:
                hist_res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"), scan_history=True)

            self.assertEqual(hist_res.tool, "gitleaks")
            self.assertEqual(hist_res.mode, "oss")
            self.assertEqual(run_mock.call_args.args[0][:2], ["/opt/bin/gitleaks", "git"])
            self.assertTrue(hist_res.artifacts.get("history_unlimited"))
            self.assertEqual(hist_res.findings[0]["commit"], "a1b2c3d4e5f6")
            self.assertIn("a1b2c3d4e5", hist_res.findings[0]["message"])
            self.assertNotIn(RAW_GH, json.dumps(hist_res.findings))

    def test_kingfisher_cli_offline_default_verify_optin_and_secret_verifier_delegation(self) -> None:
        import bridge_registry as br
        import secret_bridges as sb
        import secret_verifier

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_kf = mock.Mock(returncode=0, stdout=_golden_kingfisher_json(RAW_STRIPE, validated=False), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/kingfisher" if n == "kingfisher" else None), \
                 mock.patch("subprocess.run", return_value=fake_kf) as run_mock:
                res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"), scan_history=False, verify=False)

            argv = run_mock.call_args.args[0]
            self.assertEqual(argv[:2], ["/opt/bin/kingfisher", "scan"])
            self.assertIn("--no-validate", argv)
            self.assertIn("--git-history", argv)
            self.assertEqual(res.tool, "kingfisher")
            self.assertEqual(res.mode, "oss")
            self.assertEqual(res.findings[0]["secret_preview"], "sk_live_****9a2f")
            self.assertNotIn(RAW_STRIPE, json.dumps(res.findings))

            # verify=True omits --no-validate and marks validated active secret as critical
            fake_kf_live = mock.Mock(returncode=0, stdout=_golden_kingfisher_json(RAW_STRIPE, validated=True), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/kingfisher" if n == "kingfisher" else None), \
                 mock.patch("subprocess.run", return_value=fake_kf_live) as live_mock:
                live_res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"), scan_history=True, verify=True)
            live_argv = live_mock.call_args.args[0]
            self.assertNotIn("--no-validate", live_argv)
            self.assertNotIn("--git-history", live_argv)
            self.assertEqual(live_res.findings[0]["severity"], "critical")
            self.assertTrue(live_res.findings[0]["verified"])

            # secret_verifier.run_kingfisher_bridge delegates to secret_bridges.run_kingfisher_cli
            with mock.patch("shutil.which", return_value=None):
                self.assertEqual(secret_verifier.run_kingfisher_bridge("inline secret text"), {"available": False, "findings": []})

            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/kingfisher" if n == "kingfisher" else None), \
                 mock.patch("subprocess.run", return_value=fake_kf):
                delegated = secret_verifier.run_kingfisher_bridge("inline secret text")
            self.assertTrue(delegated["available"])
            self.assertEqual(delegated["findings"][0]["secret"], "sk_live_****9a2f")
            self.assertNotIn(RAW_STRIPE, json.dumps(delegated))

    def test_trufflehog_strictly_opt_in_and_no_verification_unless_verify_true(self) -> None:
        import bridge_registry as br
        import secret_bridges as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            pol = br.BridgePolicy(mode="auto", enabled=frozenset({"trufflehog"}))

            # Working tree offline (default verify=False -> MUST pass --no-verification)
            fake_fs = mock.Mock(returncode=0, stdout=_golden_trufflehog_ndjson(RAW_SLACK, is_git=False, verified=False), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/trufflehog" if n == "trufflehog" else None), \
                 mock.patch("subprocess.run", return_value=fake_fs) as run_mock:
                res_off = sb.scan_secrets(root, policy=pol, scan_history=False, verify=False)

            argv_off = run_mock.call_args.args[0]
            self.assertEqual(argv_off[:2], ["/opt/bin/trufflehog", "filesystem"])
            self.assertIn("--no-verification", argv_off)
            self.assertEqual(res_off.tool, "trufflehog")
            self.assertEqual(res_off.findings[0]["severity"], "high")
            self.assertEqual(res_off.findings[0]["secret_preview"], "xoxb-****MnOp")
            self.assertNotIn(RAW_SLACK, json.dumps(res_off.findings))

            # Git history with verify=True -> uses git file:// and omits --no-verification
            fake_git = mock.Mock(returncode=0, stdout=_golden_trufflehog_ndjson(RAW_SLACK, is_git=True, verified=True), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/trufflehog" if n == "trufflehog" else None), \
                 mock.patch("subprocess.run", return_value=fake_git) as run_git:
                res_on = sb.scan_secrets(root, policy=pol, scan_history=True, verify=True)

            argv_on = run_git.call_args.args[0]
            self.assertEqual(argv_on[:2], ["/opt/bin/trufflehog", "git"])
            self.assertTrue(argv_on[2].startswith("file://"))
            self.assertNotIn("--no-verification", argv_on)
            self.assertEqual(res_on.findings[0]["severity"], "critical")
            self.assertEqual(res_on.findings[0]["commit"], "deadbeef1234")
            self.assertNotIn(RAW_SLACK, json.dumps(res_on.findings))

    def test_bridge_policy_builtin_auto_fallback_and_strict_modes(self) -> None:
        import bridge_registry as br
        import secret_bridges as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # builtin mode never invokes external tools even if present on PATH
            with mock.patch("shutil.which", return_value="/opt/bin/betterleaks"), \
                 mock.patch("subprocess.run") as run_mock:
                res_builtin = sb.scan_secrets(root, policy=br.BridgePolicy(mode="builtin"))
            run_mock.assert_not_called()
            self.assertEqual(res_builtin.mode, "fallback")
            self.assertEqual(res_builtin.tool, "secret_engine")

            # auto mode with no binaries falls back cleanly
            with mock.patch("shutil.which", return_value=None):
                res_auto = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"))
            self.assertEqual(res_auto.mode, "fallback")
            self.assertFalse(res_auto.available)
            self.assertEqual(br.strict_missing_bridges(br.BridgePolicy(mode="auto"), [res_auto.to_receipt()]), [])

            # strict mode flags missing secret bridge in strict_missing_bridges
            self.assertEqual(
                br.strict_missing_bridges(br.BridgePolicy(mode="strict"), [res_auto.to_receipt()]),
                ["betterleaks"],
            )

    def test_subprocess_timeout_falls_back_cleanly_without_raising(self) -> None:
        import bridge_registry as br
        import secret_bridges as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/gitleaks" if n == "gitleaks" else None), \
                 mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["gitleaks"], timeout=5)):
                res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"))
            self.assertEqual(res.mode, "fallback")
            self.assertFalse(res.used)
            self.assertIn("timed out", res.error.lower())


class TestBuiltinSecretEngineHexAndK8sFallback(unittest.TestCase):
    """Verify hex-encoded secret unwrapping and Kubernetes `kind: Secret` `data:` Base64 decoding."""

    def test_hex_encoded_and_hex_escaped_secrets_unwrapped_without_flagging_sha256(self) -> None:
        import secret_engine

        hex_aws = RAW_AWS.encode("utf-8").hex()
        hits = secret_engine.scan_bpe_and_encoded_secrets(f'BLOB = "{hex_aws}"\n', "loader.py")
        self.assertEqual(len(hits), 1)
        self.assertIn("Encoded/obfuscated", hits[0].message)
        self.assertNotIn(RAW_AWS, hits[0].message)

        # \xHH hex escape encoding
        esc_aws = "".join(f"\\x{b:02x}" for b in RAW_AWS.encode("utf-8"))
        esc_hits = secret_engine.scan_bpe_and_encoded_secrets(f'RAW = "{esc_aws}"\n', "loader.py")
        self.assertEqual(len(esc_hits), 1)
        self.assertIn("Encoded/obfuscated", esc_hits[0].message)

        # Benign SHA-256 digest MUST NOT be flagged
        sha256_hex = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        self.assertEqual(secret_engine.scan_bpe_and_encoded_secrets(f'DIGEST = "{sha256_hex}"\n', "hash.py"), [])

    def test_k8s_secret_data_base64_decoding_and_multi_doc_filtering(self) -> None:
        import secret_engine

        b64_aws = base64.b64encode(RAW_AWS.encode()).decode()
        rand_pass = "Zq9!kX7#mP2vW8nR4tY6bJ3c"
        b64_rand = base64.b64encode(rand_pass.encode()).decode()
        b64_placeholder = base64.b64encode(b"changeme_example_placeholder").decode()

        k8s_yaml = (
            "apiVersion: v1\n"
            "kind: ConfigMap\n"
            "metadata:\n"
            "  name: app-cfg\n"
            "data:\n"
            f"  ignored_val: {b64_rand}\n"
            "---\n"
            "apiVersion: v1\n"
            "kind: Secret\n"
            "metadata:\n"
            "  name: prod-creds\n"
            "type: Opaque\n"
            "data:\n"
            f"  aws_key: {b64_aws}\n"
            f"  db_password: \"{b64_rand}\"\n"
            f"  demo_value: {b64_placeholder}\n"
        )
        hits = secret_engine.scan_k8s_secret_data(k8s_yaml, "k8s/secret.yaml")
        self.assertEqual(len(hits), 2, f"Expected 2 real K8s secret hits, got: {hits}")
        lines = [h.line for h in hits]
        self.assertEqual(lines, [14, 15])
        for h in hits:
            self.assertNotIn(RAW_AWS, h.message)
            self.assertNotIn(rand_pass, h.message)
            self.assertIn("Kubernetes Secret", h.message)

        # Also exercised automatically via scan_bpe_and_encoded_secrets and repo-level fallback
        via_bpe = secret_engine.scan_bpe_and_encoded_secrets(k8s_yaml, "k8s/secret.yaml")
        self.assertGreaterEqual(len(via_bpe), 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "deploy").mkdir()
            (root / "deploy" / "secret.yaml").write_text(k8s_yaml, encoding="utf-8")
            repo_hits = secret_engine.scan_repo_k8s_secrets(root)
            self.assertEqual(len(repo_hits), 2)
            self.assertEqual(repo_hits[0]["file"], "deploy/secret.yaml")


class TestCheckRunnerSecretBridgeIntegration(unittest.TestCase):
    """Verify check_runner delegates secret scanning and records provenance receipts."""

    def test_check_runner_records_oss_secret_receipt_and_merges_findings(self) -> None:
        import check_runner

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "settings.py").write_text('"""Settings."""\nX = 1\n', encoding="utf-8")
            parsed, rc = check_runner.parse_check_args([str(root), "--no-sca"])
            self.assertIsNone(rc)
            reports = {
                "quality": {"score": 100.0, "files_analyzed": ["src/settings.py"], "findings": [], "metadata": {"total_findings": 0}},
                "drift": {"score": 100.0, "files_analyzed": ["src/settings.py"], "findings": [], "metadata": {"total_findings": 0}},
                "structure": {"score": 100.0, "files_analyzed": [], "findings": [], "metadata": {"total_findings": 0}},
            }
            fake_bl = mock.Mock(returncode=1, stdout=_golden_leaks_json(RAW_GH), stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/betterleaks" if n == "betterleaks" else None), \
                 mock.patch("subprocess.run", return_value=fake_bl):
                findings, ctx = check_runner.assemble_check_context(parsed, root, reports, {})

            receipts = ctx["bridges"]["receipts"]
            sec_recs = [r for r in receipts if r.get("domain") == "secrets"]
            self.assertEqual(len(sec_recs), 1)
            self.assertEqual(sec_recs[0]["tool"], "betterleaks")
            self.assertEqual(sec_recs[0]["mode"], "oss")
            self.assertTrue(sec_recs[0]["used"])
            self.assertTrue(any(f.get("engine") == "betterleaks" for f in findings))
            self.assertNotIn(RAW_GH, json.dumps(findings))
            self.assertTrue(ctx["gate_failed"])

    def test_leaks_cli_uses_dot_arg_and_normalizes_absolute_and_stripped_paths(self) -> None:
        import bridge_registry as br
        import secret_bridges as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            abs_p = (root / "src" / "app.py").as_posix()
            res_p = (root.resolve() / "src" / "app.py").as_posix()
            stripped_p = res_p.lstrip("/")

            self.assertEqual(sb._normalize_leaks_path(abs_p, root), "src/app.py")
            self.assertEqual(sb._normalize_leaks_path(res_p, root), "src/app.py")
            self.assertEqual(sb._normalize_leaks_path(stripped_p, root), "src/app.py")
            self.assertEqual(sb._normalize_leaks_path("./src/app.py", root), "src/app.py")
            fake_root = Path("/Users/esta/proj")
            self.assertEqual(sb._normalize_leaks_path("Users/esta/proj/src/foo.py", fake_root), "src/foo.py")

            payload = json.dumps({
                "findings": [
                    {"RuleID": "github-pat", "File": abs_p, "StartLine": 3, "Secret": RAW_GH, "Description": "gh"},
                    {"RuleID": "github-pat", "File": stripped_p, "StartLine": 4, "Secret": RAW_GH, "Description": "gh"},
                ],
            })
            fake_bl = mock.Mock(returncode=1, stdout=payload, stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/betterleaks" if n == "betterleaks" else None), \
                 mock.patch("subprocess.run", return_value=fake_bl) as run_mock:
                res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"), scan_history=False)

            argv = run_mock.call_args.args[0]
            self.assertEqual(argv[:3], ["/opt/bin/betterleaks", "filesystem", "."])
            self.assertEqual([h["file"] for h in res.findings], ["src/app.py", "src/app.py"])

            fake_gl = mock.Mock(returncode=1, stdout=payload, stderr="")
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/gitleaks" if n == "gitleaks" else None), \
                 mock.patch("subprocess.run", return_value=fake_gl) as gl_mock:
                gl_res = sb.scan_secrets(root, policy=br.BridgePolicy(mode="auto"), scan_history=False)
            self.assertEqual(gl_mock.call_args.args[0][:3], ["/opt/bin/gitleaks", "dir", "."])
            self.assertEqual([h["file"] for h in gl_res.findings], ["src/app.py", "src/app.py"])

    def test_enrich_check_secrets_scopes_to_diff_and_honors_ignore_paths_and_empty_diff_head(self) -> None:
        import ai_repo_cli
        import bridge_registry as br
        import check_runner
        import secret_bridges as sb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for cmd in (
                ["git", "init", "-q", "-b", "main"],
                ["git", "config", "user.email", "t@example.invalid"],
                ["git", "config", "user.name", "t"],
                ["git", "config", "commit.gpgsign", "false"],
            ):
                subprocess.run(cmd, cwd=root, check=True, capture_output=True)
            (root / "README.md").write_text("# Demo\nRun tests with `pytest`.\n", encoding="utf-8")
            (root / "AGENTS.md").write_text("# Agents\n- Run `pytest` after edits.\n", encoding="utf-8")
            (root / "unchanged.py").write_text("X = 1\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_fixture.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
            (root / ".repo-guard.yml").write_text("security:\n  ignore_paths:\n    - tests/\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=root, check=True, capture_output=True)

            # Empty --diff HEAD MUST return passed: True with 0 detector crashes and 0 unrelated secret hits
            fake_payload = json.dumps({
                "findings": [
                    {"RuleID": "github-pat", "File": "unchanged.py", "StartLine": 1, "Secret": RAW_GH, "Description": "gh"},
                    {"RuleID": "github-pat", "File": "tests/test_fixture.py", "StartLine": 1, "Secret": RAW_GH, "Description": "gh"},
                ],
            })
            fake_bl = mock.Mock(returncode=1, stdout=fake_payload, stderr="")
            real_run = subprocess.run

            def _only_bl(argv, *a, **kw):
                if argv and "betterleaks" in str(argv[0]):
                    return fake_bl
                return real_run(argv, *a, **kw)

            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/betterleaks" if n == "betterleaks" else None), \
                 mock.patch("subprocess.run", side_effect=_only_bl), \
                 redirect_stdout(buf):
                rc = ai_repo_cli.cmd_check([str(root), "--no-sca", "--diff", "HEAD", "--format", "json"])
            out_data = json.loads(buf.getvalue())
            self.assertEqual(rc, 0, out_data)
            self.assertTrue(out_data["passed"], out_data["gate"])
            self.assertEqual(out_data["gate"]["reasons"], [])
            self.assertEqual(out_data["findings"], [])

            # Non-empty diff scopes secret bridge hits strictly to changed files AND honors .repo-guard.yml ignore_paths
            (root / "changed.py").write_text("Z = 3\n", encoding="utf-8")
            subprocess.run(["git", "add", "changed.py"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-q", "-m", "add changed"], cwd=root, check=True, capture_output=True)

            diff_payload = json.dumps({
                "findings": [
                    {"RuleID": "github-pat", "File": "unchanged.py", "StartLine": 1, "Secret": RAW_GH, "Description": "gh"},
                    {"RuleID": "github-pat", "File": "changed.py", "StartLine": 1, "Secret": RAW_GH, "Description": "gh"},
                    {"RuleID": "github-pat", "File": "tests/test_fixture.py", "StartLine": 1, "Secret": RAW_GH, "Description": "gh"},
                ],
            })
            parsed_diff, _ = check_runner.parse_check_args([str(root), "--no-sca", "--diff", "HEAD~1..HEAD"])
            receipts: list[dict] = []
            fake_diff_bl = mock.Mock(returncode=1, stdout=diff_payload, stderr="")

            def _only_diff_bl(argv, *a, **kw):
                if argv and "betterleaks" in str(argv[0]):
                    return fake_diff_bl
                return real_run(argv, *a, **kw)

            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/betterleaks" if n == "betterleaks" else None), \
                 mock.patch("subprocess.run", side_effect=_only_diff_bl):
                diff_hits = sb.enrich_check_secrets(root, parsed_diff, br.BridgePolicy(mode="auto"), receipts)
            self.assertEqual([h["file"] for h in diff_hits], ["changed.py"])

            # Full scan (no diff) honors .repo-guard.yml ignore_paths (drops tests/fixture.py, keeps unchanged.py & changed.py)
            parsed_full, _ = check_runner.parse_check_args([str(root), "--no-sca"])
            receipts_full: list[dict] = []
            with mock.patch("shutil.which", side_effect=lambda n: "/opt/bin/betterleaks" if n == "betterleaks" else None), \
                 mock.patch("subprocess.run", side_effect=_only_diff_bl):
                full_hits = sb.enrich_check_secrets(root, parsed_full, br.BridgePolicy(mode="auto"), receipts_full)
            self.assertEqual(sorted(h["file"] for h in full_hits), ["changed.py", "unchanged.py"])


if __name__ == "__main__":
    unittest.main()
