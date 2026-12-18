#!/usr/bin/env python3
"""Unit tests for SOTA offline OWASP/CWE SAST rules, provider secrets, and enriched dashboard."""
from __future__ import annotations

import pathlib
import sys
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import reporters  # noqa: E402
import security_rules  # noqa: E402


class TestOfflinePythonSastRules(unittest.TestCase):
    """Validate precision & recall of offline Python OWASP/CWE AST rules."""

    def test_catches_sqli_os_system_deser_tls_jwt_hash_and_fs_risks(self):
        bad_py = (
            "import hashlib, os, pickle, ssl, tarfile, tempfile, yaml, torch, jwt, requests\n\n"
            "def bad(cur, uid, blob, url, tok, p):\n"
            '    cur.execute(f"SELECT * FROM users WHERE id = {uid}")\n'
            "    os.system(uid)\n"
            "    pickle.loads(blob)\n"
            "    yaml.load(blob)\n"
            "    torch.load(p)\n"
            "    requests.get(url, verify=False)\n"
            "    ssl._create_unverified_context()\n"
            "    hashlib.md5(blob)\n"
            "    jwt.decode(tok, options={'verify_signature': False}, algorithms=['none'])\n"
            "    tempfile.mktemp()\n"
            "    os.chmod(p, 0o777)\n"
            "    tarfile.open(p).extractall('/tmp/out')\n"
        )
        findings = security_rules.scan_python_security_ast(bad_py, "app.py")
        joined = "\n".join(f.message for f in findings)
        for cwe in ("CWE-89", "CWE-78", "CWE-502", "CWE-295", "CWE-328", "CWE-347", "CWE-377", "CWE-732", "CWE-22"):
            self.assertIn(cwe, joined, f"Expected {cwe} in findings:\n{joined}")
        self.assertGreaterEqual(len(findings), 12)

    def test_safe_idioms_have_zero_false_positives(self):
        safe_py = (
            "import hashlib, subprocess, tarfile, tempfile, yaml, torch, jwt, requests\n\n"
            "def safe(cur, uid, blob, url, tok, p):\n"
            '    cur.execute("SELECT * FROM users WHERE id = ?", (uid,))\n'
            "    subprocess.run(['echo', uid], shell=False, check=True)\n"
            "    yaml.safe_load(blob)\n"
            "    yaml.load(blob, Loader=yaml.SafeLoader)\n"
            "    torch.load(p, weights_only=True)\n"
            "    requests.get(url, verify=True, timeout=10)\n"
            "    hashlib.md5(blob, usedforsecurity=False)\n"
            "    hashlib.sha256(blob)\n"
            "    jwt.decode(tok, 'key', algorithms=['HS256'])\n"
            "    tempfile.NamedTemporaryFile()\n"
            "    tarfile.open(p).extractall('/tmp/out', filter='data')\n"
        )
        self.assertEqual(security_rules.scan_python_security_ast(safe_py, "safe.py"), [])


class TestProviderSecretsAndUniversalSast(unittest.TestCase):
    """Validate high-precision provider secret tokens and JS/TS offline security rules."""

    def test_provider_secrets_catch_real_tokens_and_ignore_placeholders(self):
        aws_key = "AKIA" + "IOSFODNN7REALKEY"
        gh_tok = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
        src = (
            f'KEY_1 = "{aws_key}"\n'
            f'KEY_2 = "{gh_tok}"\n'
            'DB = "postgresql://admin:Sup3rS3cretP@db.internal:5432/app"\n'
            'FAKE_DB = "postgresql://user:changeme123@localhost/dev"\n'
            f'# comment {aws_key}\n'
        )
        found = security_rules.scan_provider_secrets(src, "cfg.py")
        self.assertEqual(sorted(f.line for f in found), [1, 2, 3])

    def test_universal_js_security_patterns_and_comment_skipping(self):
        js = (
            "// el.innerHTML = x; new Function(x);\n"
            "el.innerHTML = untrusted;\n"
            "const fn = new Function('return ' + expr);\n"
            "fetch(u, { rejectUnauthorized: false });\n"
            "db.query(`SELECT * FROM users WHERE id = ${id}`);\n"
            "crypto.createHash('md5');\n"
        )
        found = security_rules.scan_universal_security_patterns(js, "app.ts")
        self.assertEqual(sorted(f.line for f in found), [2, 3, 4, 5, 6])


class TestEnrichmentAndSotaDashboard(unittest.TestCase):
    """Verify CWE/OWASP/remediation enrichment and 5-tab SOTA dashboard rendering."""

    def test_dashboard_renders_five_tabs_controls_remediation_and_sbom(self):
        findings = [
            {
                "severity": "high",
                "category": "security",
                "message": "Potential SQL injection: dynamically constructed query passed to execute() [CWE-89]",
                "file": "src/db.py",
                "line": 19,
            },
            {
                "severity": "high",
                "category": "ai_guard",
                "rule_id": "repo-guard/ai-guard/trojan-source-bidi",
                "message": "Trojan Source bidirectional Unicode control character(s) detected: U+202E",
                "file": "AGENTS.md",
                "line": 4,
            },
        ]
        sbom_data = {
            "project_name": "demo",
            "project_version": "1.0.0",
            "manifests": ["uv.lock"],
            "lockfiles": ["uv.lock"],
            "missing_lockfiles": [],
            "unpinned": [],
            "ecosystems": {"PyPI": 1},
            "quality": {
                "score": 92.0, "grade": "A", "total_components": 1,
                "direct_components": 1, "hashed_components": 1, "licensed_components": 0,
                "breakdown": {"version_pct": 100.0, "purl_pct": 100.0, "hash_pct": 100.0, "pin_pct": 100.0, "graph_pct": 100.0, "license_pct": 0.0},
            },
            "components": [{
                "ecosystem": "PyPI", "name": "httpx", "version": "0.28.1",
                "purl": "pkg:pypi/httpx@0.28.1", "manifest": "uv.lock",
                "hashes": [{"alg": "SHA-256", "content": "a" * 64}],
                "licenses": ["BSD-3-Clause"], "direct": True, "pinned": True, "dev": False, "dependencies": [],
            }],
            "vulnerabilities": [],
        }
        html_doc = reporters.format_html(
            findings,
            project_name="demo",
            scores={"quality": 85.0, "security": 62.0, "drift": 96.0, "structure": 92.0, "sbom": 92.0},
            sbom=sbom_data,
            ai_guard={"enabled": True, "ai_rule_files_checked": 2, "unicode_files_checked": 14, "workflows_checked": 1, "dockerfiles_checked": 0},
            gate={"passed": False, "threshold": 70, "reasons": ["2 blocking high-severity finding(s)"]},
        )
        for token in (
            'data-tab="overview"', 'data-tab="findings"', 'data-tab="hotspots"',
            'data-tab="security"', 'data-tab="sbom"',
            "Gate Failed", "CWE-89", "CWE-1007", "A05:2025 Injection",
            "Remediation &amp; AI Fix Prompt", "Copy AI Fix Prompt",
            "Download CycloneDX 1.6 (.cdx.json)", "Download SPDX 2.3 (.spdx.json)",
            "pkg:pypi/httpx@0.28.1", "Export Filtered JSON", "Export CSV",
        ):
            self.assertIn(token, html_doc)


if __name__ == "__main__":
    unittest.main()
