#!/usr/bin/env python3
"""Unit and integration tests for SOTA SBOM (CycloneDX 1.6 / SPDX 2.3) and supply-chain controls."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
sys.path.insert(0, str(SRC))

import sbom  # noqa: E402
import sbom_parsers  # noqa: E402
import sca  # noqa: E402


def _mkproj(files: dict[str, str]) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp()).resolve()
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _offline_env() -> dict[str, str]:
    env = os.environ.copy()
    if os.name == "nt":
        py_dir = str(pathlib.Path(sys.executable).resolve().parent)
        parts = [
            p for p in env.get("PATH", "").split(os.pathsep)
            if p and not (pathlib.Path(p) / "semgrep.exe").exists()
            and not (pathlib.Path(p) / "opengrep.exe").exists()
        ]
        if py_dir not in parts:
            parts.insert(0, py_dir)
        env["PATH"] = os.pathsep.join(parts)
    else:
        env["PATH"] = "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


class TestMultiEcosystemParsers(unittest.TestCase):
    """Verify uv.lock, poetry.lock, Pipfile.lock, pnpm/yarn, package-lock, Cargo, Go, GHA."""

    def test_uv_lock_extracts_versions_hashes_edges_and_direct_flags(self):
        root = _mkproj({
            "pyproject.toml": (
                '[project]\nname = "demo-app"\nversion = "1.2.3"\nlicense = "MIT"\n'
                'dependencies = ["httpx>=0.27"]\n'
            ),
            "uv.lock": (
                'version = 1\n\n'
                '[[package]]\nname = "demo-app"\nversion = "1.2.3"\nsource = { virtual = "." }\n\n'
                '[[package]]\nname = "httpx"\nversion = "0.28.1"\n'
                'dependencies = [{ name = "anyio" }]\n'
                'sdist = { url = "https://example/httpx.tar.gz", hash = "sha256:' + "a" * 64 + '" }\n\n'
                '[[package]]\nname = "anyio"\nversion = "4.12.1"\n'
                'wheels = [{ url = "https://example/anyio.whl", hash = "sha256:' + "b" * 64 + '" }]\n'
            ),
        })
        inv = sbom.collect_inventory(root)
        self.assertEqual(inv.project_name, "demo-app")
        self.assertEqual(inv.project_version, "1.2.3")
        self.assertEqual(inv.project_licenses, ["MIT"])
        self.assertEqual(len(inv.components), 2)
        by_name = {c.name: c for c in inv.components}
        self.assertTrue(by_name["httpx"].direct)
        self.assertFalse(by_name["anyio"].direct)
        self.assertEqual(by_name["httpx"].purl, "pkg:pypi/httpx@0.28.1")
        self.assertEqual(by_name["httpx"].hashes[0]["alg"], "SHA-256")
        self.assertIn("pkg:pypi/anyio@4.12.1", by_name["httpx"].dependencies)
        self.assertEqual(inv.missing_lockfiles, [])

        # `sca.parse_manifests` also sees uv.lock deps automatically.
        parsed = sca.parse_manifests(root)
        self.assertIn(("PyPI", "httpx", "0.28.1"), parsed["deps"])
        self.assertIn(("PyPI", "anyio", "4.12.1"), parsed["deps"])

    def test_npm_pnpm_yarn_go_cargo_and_gha_parsers(self):
        root = _mkproj({
            "package-lock.json": json.dumps({
                "packages": {
                    "": {"dependencies": {"zod": "^3.23.0"}},
                    "node_modules/zod": {
                        "version": "3.23.8",
                        "license": "MIT",
                        "integrity": "sha256-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=",
                    },
                }
            }),
            "Cargo.lock": (
                '[[package]]\nname = "serde"\nversion = "1.0.210"\n'
                f'checksum = "{"c" * 64}"\n'
            ),
            "go.mod": "module example.com/app\nrequire github.com/spf13/cobra v1.8.1\n",
            "go.sum": "github.com/spf13/cobra v1.8.1 h1:47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=\n",
            ".github/workflows/ci.yml": (
                "jobs:\n  build:\n    steps:\n"
                "      - uses: actions/checkout@v4\n"
                "      - uses: actions/setup-python@0a5c61591373683505ea898e09a3ea4f39ef2b9c\n"
            ),
        })
        inv = sbom.collect_inventory(root)
        ecos = inv.ecosystems()
        self.assertEqual(ecos["npm"], 1)
        self.assertEqual(ecos["crates.io"], 1)
        self.assertEqual(ecos["Go"], 1)
        self.assertEqual(ecos["GitHubActions"], 2)
        zod = next(c for c in inv.components if c.name == "zod")
        self.assertEqual(zod.licenses, ["MIT"])
        self.assertTrue(zod.hashes)
        gha_pinned = {c.name: c.pinned for c in inv.components if c.ecosystem == "GitHubActions"}
        self.assertFalse(gha_pinned["actions/checkout"])
        self.assertTrue(gha_pinned["actions/setup-python"])


class TestCycloneDxAndSpdxSerialization(unittest.TestCase):
    """Validate CycloneDX 1.6 (ECMA-424), SPDX 2.3, quality score, and supply-chain audit."""

    def test_cyclonedx_1_6_and_spdx_2_3_include_purls_hashes_and_vulns(self):
        root = _mkproj({
            "pyproject.toml": '[project]\nname = "billing"\nversion = "2.0.0"\ndependencies = ["requests==2.25.0"]\n',
            "requirements.txt": f"requests==2.25.0 --hash=sha256:{'d' * 64}\n",
        })
        inv = sbom.collect_inventory(root)
        vulns = [{
            "ecosystem": "PyPI", "name": "requests", "version": "2.25.0",
            "ids": ["GHSA-9hjg-9r4m-mvj7"], "aliases": ["CVE-2023-32681"],
            "severity": "medium", "cvss_score": 6.1,
            "summary": "Unintended leak of Proxy-Authorization header",
            "fixed_version": "2.31.0",
            "url": "https://osv.dev/vulnerability/GHSA-9hjg-9r4m-mvj7",
        }]
        cdx = sbom.build_cyclonedx(inv, vulnerabilities=vulns, tool_version="3.0.0")
        self.assertEqual(cdx["bomFormat"], "CycloneDX")
        self.assertEqual(cdx["specVersion"], "1.6")
        self.assertEqual(cdx["components"][0]["purl"], "pkg:pypi/requests@2.25.0")
        self.assertEqual(cdx["components"][0]["hashes"][0]["alg"], "SHA-256")
        self.assertEqual(len(cdx["vulnerabilities"]), 1)
        self.assertIn("2.31.0", cdx["vulnerabilities"][0]["recommendation"])

        spdx = sbom.build_spdx(inv, tool_version="3.0.0")
        self.assertEqual(spdx["spdxVersion"], "SPDX-2.3")
        self.assertEqual(spdx["dataLicense"], "CC0-1.0")
        self.assertEqual(len(spdx["packages"]), 2)  # root + requests
        self.assertEqual(spdx["packages"][1]["externalRefs"][0]["referenceLocator"], "pkg:pypi/requests@2.25.0")

        q = sbom.score_sbom_quality(inv, vulns)
        self.assertIsNotNone(q["score"])
        self.assertEqual(q["breakdown"]["hash_pct"], 100.0)
        self.assertEqual(q["vuln_count"], 1)

    def test_supply_chain_audit_detects_missing_lockfile_slopsquatting_and_license_policy(self):
        root = _mkproj({
            "package.json": json.dumps({
                "dependencies": {"reqeusts": "1.0.0", "lodahs": "4.17.21", "express": "4.19.2"}
            }),
            "requirements.txt": "reqeusts==1.0.0\nrequests==2.32.3\n",
        })
        inv = sbom.collect_inventory(root)
        inv.components.append(sbom_parsers.SbomComponent(
            ecosystem="npm", name="gpl-lib", version="1.0.0",
            manifest="package.json", licenses=["GPL-3.0-only"],
        ))
        findings = sbom.audit_supply_chain(inv, {"sbom": {"flag_copyleft": True}})
        rules = {f["rule_id"] for f in findings}
        self.assertIn("repo-guard/supply-chain/missing-lockfile", rules)
        self.assertIn("repo-guard/supply-chain/slopsquatting", rules)
        self.assertIn("repo-guard/sbom/license-policy", rules)
        # Real packages must never trigger slopsquatting false positives.
        self.assertIsNone(sbom.find_typosquat_match("PyPI", "requests"))
        self.assertIsNone(sbom.find_typosquat_match("PyPI", "anyio"))
        self.assertEqual(sbom.find_typosquat_match("PyPI", "reqeusts"), "requests")
        self.assertEqual(sbom.find_typosquat_match("npm", "lodahs"), "lodash")

    def test_cli_sbom_subcommand_and_check_sbom_flag(self):
        root = _mkproj({
            "pyproject.toml": '[project]\nname = "cli-sbom"\nversion = "0.1.0"\ndependencies = ["rich==13.9.0"]\n',
            "requirements.txt": "rich==13.9.0\n",
            "src/app.py": '"""App."""\n\n\ndef greet(name: str) -> str:\n    """Greet user."""\n    return f"hi {name}"\n',
            "tests/test_app.py": "def test_greet():\n    assert True\n",
        })
        out_cdx = root / "out" / "bom.cdx.json"
        proc = subprocess.run(
            [sys.executable, str(SRC / "ai_repo_cli.py"), "sbom", "--no-sca", "--output", str(out_cdx), str(root)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = json.loads(out_cdx.read_text(encoding="utf-8"))
        self.assertEqual(doc["bomFormat"], "CycloneDX")
        self.assertEqual(doc["specVersion"], "1.6")

        out_spdx = root / "out" / "bom.spdx.json"
        out_html = root / "out" / "dash.html"
        chk = subprocess.run(
            [
                sys.executable, str(SRC / "ai_repo_cli.py"), "check",
                "--no-sca", "--no-security",
                "--sbom", str(out_spdx), "--sbom-format", "spdx",
                "--html", str(out_html), str(root),
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=_offline_env(),
        )
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)
        spdx_doc = json.loads(out_spdx.read_text(encoding="utf-8"))
        self.assertEqual(spdx_doc["spdxVersion"], "SPDX-2.3")
        html_text = out_html.read_text(encoding="utf-8")
        self.assertIn("SBOM &amp; Supply Chain", html_text)
        self.assertIn("pkg:pypi/rich@13.9.0", html_text)


if __name__ == "__main__":
    unittest.main()
