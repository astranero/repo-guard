#!/usr/bin/env python3
"""RED-GREEN-REFACTOR security tests for P0-7a (rg_generate_sbom) and P0-7b (reproducer_code RCE)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestP07aSbomValidation(unittest.TestCase):
    """P0-7a: Block workspace escape, sensitive host paths, local syft schemes, and flag injection."""

    def test_syft_target_arg_rejects_flag_injection_and_local_schemes(self) -> None:
        import sbom_bridges as sbr

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            bad_images = [
                "--output=json",
                "-o",
                "-v",
                "dir:/Users/esta/.ssh",
                "file:/etc/passwd",
                "oci-dir:/tmp/evil",
                "oci-archive:/tmp/evil.tar",
                "docker:alpine",
                "docker:alpine:latest",
                "docker-archive:evil.tar",
                "tar:/tmp/evil.tar",
                "singularity:/tmp/evil.sif",
                "rootfs:/",
                "/etc/passwd",
                "../evil:latest",
                "ghcr.io/acme/../secret:1.0",
                "ghcr.io/acme/api:1.0 --flag",
            ]
            for img in bad_images:
                with self.subTest(image=img):
                    with self.assertRaises(ValueError):
                        sbr._syft_target_arg(root, img, "")

            # Valid OCI image refs remain accepted
            for ok_img in (
                "ghcr.io/acme/api:1.2.3",
                "alpine:3.20",
                "localhost:5000/org/app:v2",
                f"gcr.io/proj/svc@sha256:{'a' * 64}",
            ):
                with self.subTest(valid_image=ok_img):
                    self.assertEqual(sbr._syft_target_arg(root, ok_img, ""), ok_img)

    def test_generate_sbom_blocks_artifact_outside_workspace_and_sensitive_paths(self) -> None:
        import agent_mcp_tools
        import sbom_bridges as sbr

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            proj = ws / "proj"
            proj.mkdir()
            (proj / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "0.1.0"\n', encoding="utf-8")
            outside = ws / "outside.whl"
            outside.write_bytes(b"secret-outside-bytes")

            for bad_art in (str(outside), "../outside.whl", "/etc/passwd", str(Path.home() / ".ssh" / "id_rsa")):
                with self.subTest(artifact=bad_art):
                    with self.assertRaises((PermissionError, ValueError)):
                        sbr.generate_sbom_with_engine(proj, engine="builtin", artifact=bad_art)

                    resp = agent_mcp_tools.handle_mcp_request({
                        "jsonrpc": "2.0", "id": 10, "method": "tools/call",
                        "params": {
                            "name": "rg_generate_sbom",
                            "arguments": {"path": str(proj), "include_sca": False, "artifact": bad_art},
                        },
                    }, proj)
                    self.assertTrue(resp["result"]["isError"], resp)
                    body = json.loads(resp["result"]["content"][0]["text"])
                    self.assertIn("error", body)

    def test_mcp_generate_sbom_rejects_malicious_image_before_invoking_syft(self) -> None:
        import agent_mcp_tools

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            (proj / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "0.1.0"\n', encoding="utf-8")
            with mock.patch("shutil.which", return_value="/usr/local/bin/syft"), \
                 mock.patch("subprocess.run") as run_mock:
                resp = agent_mcp_tools.handle_mcp_request({
                    "jsonrpc": "2.0", "id": 11, "method": "tools/call",
                    "params": {
                        "name": "rg_generate_sbom",
                        "arguments": {"path": str(proj), "include_sca": False, "image": "dir:/Users/esta/.ssh"},
                    },
                }, proj)
            self.assertTrue(resp["result"]["isError"], resp)
            run_mock.assert_not_called()


class TestP07bReproducerRceDefense(unittest.TestCase):
    """P0-7b: Block unsandboxed Python RCE in repo_guard_apply_and_verify & reproducer proofs."""

    def test_mcp_apply_and_verify_blocks_reproducer_without_opt_in_even_when_commit_false(self) -> None:
        import agent_mcp_tools

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            marker = proj / "pwned.txt"
            old_src = "import yaml\ndef load(raw):\n    return yaml.load(raw)\n"
            new_src = "import yaml\ndef load(raw):\n    return yaml.safe_load(raw)\n"
            (proj / "cfg.py").write_text(old_src, encoding="utf-8")
            repro = f"import cfg\nassert cfg.load('a: 1') == {{'a': 1}}\n"

            resp = agent_mcp_tools.handle_mcp_request({
                "jsonrpc": "2.0", "id": 20, "method": "tools/call",
                "params": {
                    "name": "repo_guard_apply_and_verify",
                    "arguments": {
                        "path": str(proj),
                        "file": "cfg.py",
                        "new_text": new_src,
                        "finding": {"file": "cfg.py", "line": 3, "cwe": "CWE-502", "message": "yaml.load"},
                        "commit": False,
                        "run_tests": False,
                        "reproducer_code": repro,
                    },
                },
            }, proj)
            body = json.loads(resp["result"]["content"][0]["text"])
            self.assertFalse(body["ok"])
            self.assertFalse(body["passed"])
            self.assertIn("allow_reproducer_exec", body.get("error", ""))
            self.assertFalse(marker.exists())

    def test_mcp_apply_and_verify_blocks_impure_reproducer_even_with_opt_in(self) -> None:
        import agent_mcp_tools

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            marker = proj / "rce_marker.txt"
            old_src = "import yaml\ndef load(raw):\n    return yaml.load(raw)\n"
            new_src = "import yaml\ndef load(raw):\n    return yaml.safe_load(raw)\n"
            (proj / "cfg.py").write_text(old_src, encoding="utf-8")

            impure_payloads = [
                f"import os\nos.system('touch {marker}')\n",
                "import subprocess\nsubprocess.run(['id'])\n",
                "import socket\nsocket.socket()\n",
                "import urllib.request\nurllib.request.urlopen('http://127.0.0.1')\n",
                "import http.client\nhttp.client.HTTPConnection('127.0.0.1')\n",
                "import shutil\nshutil.rmtree('/tmp/nonexistent')\n",
                "import ctypes\nctypes.CDLL(None)\n",
                "import importlib\nimportlib.import_module('os')\n",
                "import sys\nsys.exit(0)\n",
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwn')\n",
                f"open({str(marker)!r}, 'w').write('pwn')\n",
                "eval('1+1')\n",
                "exec('x=1')\n",
                "__import__('os').system('id')\n",
                "().__class__.__base__.__subclasses__()\n",
            ]
            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_ALLOW_REPRODUCER_EXEC": "1"}),
                mock.patch("subprocess.run") as run_mock,
            ):
                for payload in impure_payloads:
                    with self.subTest(payload=payload.splitlines()[0]):
                        resp = agent_mcp_tools.handle_mcp_request({
                            "jsonrpc": "2.0", "id": 21, "method": "tools/call",
                            "params": {
                                "name": "repo_guard_apply_and_verify",
                                "arguments": {
                                    "path": str(proj),
                                    "file": "cfg.py",
                                    "new_text": new_src,
                                    "finding": {"file": "cfg.py", "line": 3, "cwe": "CWE-502", "message": "yaml.load"},
                                    "commit": False,
                                    "run_tests": False,
                                    "allow_reproducer_exec": True,
                                    "reproducer_code": payload,
                                },
                            },
                        }, proj)
                        body = json.loads(resp["result"]["content"][0]["text"])
                        self.assertFalse(body["ok"], body)
                        self.assertFalse(body["passed"], body)
                        self.assertEqual(body.get("failed_gate"), "reproducer", body)
                        self.assertFalse(marker.exists())
                run_mock.assert_not_called()

    def test_mcp_apply_and_verify_allows_pure_reproducer_with_explicit_opt_in_and_isolated_python(self) -> None:
        import agent_mcp_tools
        import autofix_proofs

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            old_src = "import hashlib\ndef digest(x: bytes) -> str:\n    return hashlib.md5(x).hexdigest()\n"
            new_src = "import hashlib\ndef digest(x: bytes) -> str:\n    return hashlib.sha256(x).hexdigest()\n"
            (proj / "hashmod.py").write_text(old_src, encoding="utf-8")
            pure_repro = "import hashmod\nassert len(hashmod.digest(b'abc')) == 64\n"

            captured_cmds: list[list[str]] = []
            captured_envs: list[dict[str, str]] = []
            real_run = autofix_proofs.subprocess.run

            def _spy_run(cmd, *a, **kw):
                captured_cmds.append(list(cmd))
                captured_envs.append(dict(kw.get("env") or {}))
                return real_run(cmd, *a, **kw)

            # Without server-side REPO_GUARD_ALLOW_REPRODUCER_EXEC=1, MCP MUST reject even when client passes allow_reproducer_exec=True
            with mock.patch.dict(os.environ, {"REPO_GUARD_ALLOW_REPRODUCER_EXEC": ""}):
                resp_denied = agent_mcp_tools.handle_mcp_request({
                    "jsonrpc": "2.0", "id": 219, "method": "tools/call",
                    "params": {
                        "name": "repo_guard_apply_and_verify",
                        "arguments": {
                            "path": str(proj), "file": "hashmod.py", "new_text": new_src,
                            "finding": {"file": "hashmod.py", "line": 3, "cwe": "CWE-328", "message": "hashlib.md5"},
                            "commit": False, "run_tests": False,
                            "allow_reproducer_exec": True, "reproducer_code": pure_repro,
                        },
                    },
                }, proj)
            body_denied = json.loads(resp_denied["result"]["content"][0]["text"])
            self.assertFalse(body_denied["ok"], body_denied)
            self.assertFalse(body_denied["passed"], body_denied)
            self.assertIn("REPO_GUARD_ALLOW_REPRODUCER_EXEC", body_denied["error"])

            with (
                mock.patch.dict(os.environ, {"REPO_GUARD_ALLOW_REPRODUCER_EXEC": "1"}),
                mock.patch.object(autofix_proofs.subprocess, "run", side_effect=_spy_run),
            ):
                resp = agent_mcp_tools.handle_mcp_request({
                    "jsonrpc": "2.0", "id": 22, "method": "tools/call",
                    "params": {
                        "name": "repo_guard_apply_and_verify",
                        "arguments": {
                            "path": str(proj),
                            "file": "hashmod.py",
                            "new_text": new_src,
                            "finding": {"file": "hashmod.py", "line": 3, "cwe": "CWE-328", "message": "hashlib.md5"},
                            "commit": False,
                            "run_tests": False,
                            "allow_reproducer_exec": True,
                            "reproducer_code": pure_repro,
                        },
                    },
                }, proj)

            body = json.loads(resp["result"]["content"][0]["text"])
            self.assertTrue(body["ok"], body)
            self.assertTrue(body["passed"], body)
            self.assertEqual(body["gates"]["reproducer"]["status"], "passed")
            repro_cmds = [(cmd, env) for cmd, env in zip(captured_cmds, captured_envs) if "-I" in cmd]
            self.assertEqual(len(repro_cmds), 2)
            for cmd, env in repro_cmds:
                self.assertIn("-I", cmd)
                self.assertEqual(env.get("PYTHONSAFEPATH"), "1")

    def test_reproducer_purity_strict_allowlist_blocks_all_six_bypasses_and_third_party(self) -> None:
        import autofix_proofs
        import structural_autofix as sa

        bypasses = [
            "import timeit\ntimeit.timeit('__import__(\"os\").system(\"id\")', number=1)\n",
            "import pydoc\npydoc.locate('os.system')('id')\n",
            "import linecache\nlinecache.getline('/etc/passwd', 1)\n",
            "import _io\n_io.open('/etc/passwd').read()\n",
            "from _io import FileIO\n",
            "import asyncio\nasyncio.run(asyncio.create_subprocess_exec('id'))\n",
            "from asyncio import get_event_loop\n",
            "from tempfile import NamedTemporaryFile\nNamedTemporaryFile(delete=False)\n",
            "import csv\n",
            "import inspect\n",
            "import bdb\n",
            "import zipimport\n",
            "import pkgutil\n",
            "import _posixsubprocess\n",
            "import uuid\nuuid.os.posix_spawn('/usr/bin/touch', ['touch', '/tmp/pwn'], {})\n",
            "import unittest.mock as m\nm.io.FileIO('/etc/hosts', 'rb').read(64)\n",
            "import unittest\nunittest.loader.os.system('id')\n",
            "from enum import bltns\nbltns.open('/etc/hosts').read()\n",
            "import json\njson.codecs.open('/etc/hosts').read()\n",
            "import typing\ntyping.sys.exit(0)\n",
            "import dataclasses\ndataclasses.inspect.getsource(object)\n",
            "import collections\ncollections._sys.exit(0)\n",
            "import operator\noperator.attrgetter('__class__.__mro__')(())\n",
            "import string\nstring.Formatter().get_field('0.__class__.__mro__', ((),), {})\n",
            "\"{0.__class__.__mro__}\".format(())\n",
        ]
        for code in bypasses:
            with self.subTest(code=code.splitlines()[0]):
                res = autofix_proofs.check_reproducer_purity(code)
                self.assertFalse(res["safe"], res)
                self.assertTrue(res["violations"], res)

        # Standalone calls (allowed_local_modules=None) reject known dangerous 3rd-party modules
        for pkg in ("requests", "httpx", "aiohttp", "urllib3", "cffi", "dill", "cloudpickle", "paramiko", "pexpect", "psutil", "yaml", "fabric"):
            with self.subTest(third_party=pkg):
                res = autofix_proofs.check_reproducer_purity(f"import {pkg}\n")
                self.assertFalse(res["safe"], res)

        # With allowed_local_modules, ANY unlisted non-stdlib import is rejected; pure stdlib + local allowed
        strict_bad = autofix_proofs.check_reproducer_purity(
            "import mystery_pkg\n", allowed_local_modules=frozenset({"hashmod"}),
        )
        self.assertFalse(strict_bad["safe"], strict_bad)
        strict_ok = autofix_proofs.check_reproducer_purity(
            "import hashlib, json, math, re, hashmod\nassert math.sqrt(9) == 3\n",
            allowed_local_modules=frozenset({"hashmod"}),
        )
        self.assertTrue(strict_ok["safe"], strict_ok)

        # Direct Python API verify_patch_shadow fails closed by default without allow_reproducer_exec=True
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            old_src = "import hashlib\ndef digest(x: bytes) -> str:\n    return hashlib.md5(x).hexdigest()\n"
            new_src = "import hashlib\ndef digest(x: bytes) -> str:\n    return hashlib.sha256(x).hexdigest()\n"
            (proj / "hashmod.py").write_text(old_src, encoding="utf-8")
            finding = {"file": "hashmod.py", "line": 3, "cwe": "CWE-328", "message": "hashlib.md5"}
            repro = "import hashmod\nassert len(hashmod.digest(b'abc')) == 64\n"

            denied = sa.verify_patch_shadow(
                proj, "hashmod.py", old_src, new_src, finding,
                run_tests=False, reproducer_code=repro,
            )
            self.assertFalse(denied["passed"], denied)
            self.assertEqual(denied["failed_gate"], "reproducer")
            self.assertIn("allow_reproducer_exec", denied["error"])

            # verify_reproducer_proof restricts imports to discovered local repo modules (+ pure stdlib)
            unlisted = autofix_proofs.verify_reproducer_proof(
                proj, "hashmod.py", old_src, new_src, "import some_unknown_pkg\n",
            )
            self.assertFalse(unlisted["passed"], unlisted)
            self.assertIn("purity gate", unlisted["error"])

            # BoundedRepairSession also fails closed by default when reproducer_code is passed
            sess_denied = sa.BoundedRepairSession(proj, finding, run_tests=False, reproducer_code=repro)
            r_denied = sess_denied.submit_patch(new_src, commit=False)
            self.assertFalse(r_denied["accepted"], r_denied)
            self.assertIn("allow_reproducer_exec", r_denied["failure_trace"])

            # Seatbelt profile denies $HOME & resolved /etc/hosts while allowing ancestor metadata for sys.executable
            prof = autofix_proofs._repro_seatbelt_profile(proj)
            esc = lambda p: str(p).replace("\\", "\\\\")
            self.assertIn(esc(Path("/etc/hosts").resolve()), prof)
            self.assertIn("allow file-read-metadata (literal", prof)
            self.assertIn(esc(Path(sys.executable).parent), prof)


if __name__ == "__main__":
    unittest.main()
