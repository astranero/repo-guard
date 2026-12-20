#!/usr/bin/env python3
"""Unit tests for repo-guard v4.0 3-Tier Hybrid Transitive Reachability & Wheel Native Auditor."""
from __future__ import annotations

import json
import pathlib
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import transitive_reachability as tr  # noqa: E402


def _write_files(root: pathlib.Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _make_uv_lock(packages: list[tuple[str, str, list[str]]]) -> str:
    blocks = ["version = 1\n"]
    for name, ver, deps in packages:
        lines = [f"[[package]]", f'name = "{name}"', f'version = "{ver}"']
        if deps:
            dep_str = ", ".join(f'{{ name = "{d}" }}' for d in deps)
            lines.append(f"dependencies = [{dep_str}]")
        blocks.append("\n".join(lines) + "\n")
    return "\n".join(blocks)


def _build_synthetic_elf64(
    soname: str,
    needed: list[str],
    *,
    endian: str = "<",
    use_phdrs_only: bool = False,
) -> bytes:
    """Build a valid minimal ELF64 binary with `.dynamic` + `.dynstr` (or stripped `PT_DYNAMIC`)."""
    dynstr = bytearray(b"\x00")
    soname_off = len(dynstr)
    dynstr.extend(soname.encode("utf-8") + b"\x00")
    needed_offs: list[int] = []
    for lib in needed:
        needed_offs.append(len(dynstr))
        dynstr.extend(lib.encode("utf-8") + b"\x00")

    ei_data = 1 if endian == "<" else 2
    e_ident = b"\x7fELF" + bytes([2, ei_data, 1]) + b"\x00" * 9

    if use_phdrs_only:
        eh_size, ph_size, ph_num = 64, 56, 2
        dynstr_off = eh_size + ph_size * ph_num
        dyn_entries = [
            (5, dynstr_off),           # DT_STRTAB
            (10, len(dynstr)),         # DT_STRSZ
            (14, soname_off),          # DT_SONAME
            *((1, off) for off in needed_offs),  # DT_NEEDED
            (0, 0),                    # DT_NULL
        ]
        dyn_blob = b"".join(struct.pack(f"{endian}qQ", t, v) for t, v in dyn_entries)
        dyn_off = dynstr_off + len(dynstr)
        total_sz = dyn_off + len(dyn_blob)
        ehdr = e_ident + struct.pack(
            f"{endian}HHIQQQIHHHHHH",
            3, 62, 1, 0, eh_size, 0, 0, eh_size, ph_size, ph_num, 64, 0, 0,
        )
        ph_load = struct.pack(f"{endian}IIQQQQQQ", 1, 5, 0, 0, 0, total_sz, total_sz, 0x1000)
        ph_dyn = struct.pack(f"{endian}IIQQQQQQ", 2, 6, dyn_off, dyn_off, dyn_off, len(dyn_blob), len(dyn_blob), 8)
        return ehdr + ph_load + ph_dyn + bytes(dynstr) + dyn_blob

    dyn_entries = [(14, soname_off), *((1, off) for off in needed_offs), (0, 0)]
    dyn_blob = b"".join(struct.pack(f"{endian}qQ", t, v) for t, v in dyn_entries)
    eh_size, sh_size, sh_num = 64, 64, 3
    dynstr_off = eh_size
    dyn_off = dynstr_off + len(dynstr)
    sh_off = dyn_off + len(dyn_blob)
    ehdr = e_ident + struct.pack(
        f"{endian}HHIQQQIHHHHHH",
        3, 62, 1, 0, 0, sh_off, 0, eh_size, 56, 0, sh_size, sh_num, 0,
    )
    sh_null = b"\x00" * sh_size
    sh_dynstr = struct.pack(f"{endian}IIQQQQIIQQ", 0, 3, 2, 0, dynstr_off, len(dynstr), 0, 0, 1, 0)
    sh_dynamic = struct.pack(f"{endian}IIQQQQIIQQ", 0, 6, 3, 0, dyn_off, len(dyn_blob), 1, 0, 8, 16)
    return ehdr + bytes(dynstr) + dyn_blob + sh_null + sh_dynstr + sh_dynamic


def _build_synthetic_elf32_be(soname: str, needed: list[str]) -> bytes:
    """Build a valid minimal ELF32 big-endian binary with `.dynamic` + `.dynstr`."""
    dynstr = bytearray(b"\x00")
    soname_off = len(dynstr)
    dynstr.extend(soname.encode("utf-8") + b"\x00")
    needed_offs = []
    for lib in needed:
        needed_offs.append(len(dynstr))
        dynstr.extend(lib.encode("utf-8") + b"\x00")
    dyn_entries = [(14, soname_off), *((1, off) for off in needed_offs), (0, 0)]
    dyn_blob = b"".join(struct.pack(">iI", t, v) for t, v in dyn_entries)
    eh_size, sh_size, sh_num = 52, 40, 3
    dynstr_off = eh_size
    dyn_off = dynstr_off + len(dynstr)
    sh_off = dyn_off + len(dyn_blob)
    e_ident = b"\x7fELF" + bytes([1, 2, 1]) + b"\x00" * 9
    ehdr = e_ident + struct.pack(">HHIIIIIHHHHHH", 3, 20, 1, 0, 0, sh_off, 0, eh_size, 32, 0, sh_size, sh_num, 0)
    sh_null = b"\x00" * sh_size
    sh_dynstr = struct.pack(">IIIIIIIIII", 0, 3, 2, 0, dynstr_off, len(dynstr), 0, 0, 1, 0)
    sh_dynamic = struct.pack(">IIIIIIIIII", 0, 6, 3, 0, dyn_off, len(dyn_blob), 1, 0, 4, 8)
    return ehdr + bytes(dynstr) + dyn_blob + sh_null + sh_dynstr + sh_dynamic


def _build_synthetic_macho64(soname: str, needed: list[str]) -> bytes:
    """Build a minimal valid 64-bit little-endian Mach-O dylib with LC_ID_DYLIB + LC_LOAD_DYLIB."""
    cmds = bytearray()
    for cmd_id, lib in [(0x0D, soname), *((0x0C, n) for n in needed)]:
        name_bytes = lib.encode("utf-8") + b"\x00"
        pad = (-len(name_bytes)) % 8
        cmdsize = 24 + len(name_bytes) + pad
        cmds.extend(struct.pack("<IIIIII", cmd_id, cmdsize, 24, 0, 0, 0) + name_bytes + b"\x00" * pad)
    ncmds = 1 + len(needed)
    header = b"\xcf\xfa\xed\xfe" + struct.pack("<IIIIIII", 0x0100000C, 0, 6, ncmds, len(cmds), 0, 0)
    return header + bytes(cmds)


class TestTierATransitiveReachability(unittest.TestCase):
    """Verify Tier A lazy call-summary stitching, caching, test exclusions, and dynamic dispatch."""

    def setUp(self) -> None:
        tr.clear_summary_cache()

    def test_transitive_python_reachability_proven_with_exact_hop_chain(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
            _write_files(root, {
                "uv.lock": _make_uv_lock([
                    ("pkg_a", "1.0.0", ["pkg_b"]),
                    ("pkg_b", "2.0.0", []),
                    ("unrelated_pkg", "0.1.0", []),
                ]),
                "src/app.py": "import pkg_a\n\ndef run():\n    return pkg_a.helper('payload')\n",
                f"{sp.relative_to(root)}/pkg_a/__init__.py": (
                    "import pkg_b\n\n"
                    "def helper(data):\n    return pkg_b.vuln_fn(data)\n\n"
                    "def safe_fn(x):\n    return x + 1\n"
                ),
                f"{sp.relative_to(root)}/pkg_b/__init__.py": "def vuln_fn(data):\n    return data\n",
            })
            report = tr.analyze_transitive_reachability(
                root, [{"id": "CVE-2025-1001", "package": "pkg_b", "symbols": ["vuln_fn"]}],
            )
            res = report["results"][0]
            self.assertEqual(res["tier"], tr.TIER_3_TRANSITIVE)
            self.assertTrue(res["reachable"])
            self.assertIn("src/app.py:4 -> pkg_a.helper -> pkg_b.vuln_fn", res["hop_chains"])
            self.assertEqual(res["candidate_packages"], ["pkg-a", "pkg-b"])
            self.assertNotIn("unrelated-pkg", res["candidate_packages"])
            self.assertFalse(res["auto_vex_not_affected"])
            self.assertFalse(tr.can_auto_emit_vex_not_affected(res))

    def test_unreachable_transitive_symbol_allows_auto_vex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
            _write_files(root, {
                "uv.lock": _make_uv_lock([("pkg_a", "1.0.0", ["pkg_b"]), ("pkg_b", "2.0.0", [])]),
                "src/app.py": "import pkg_a\n\nval = pkg_a.safe_fn(42)\n",
                f"{sp.relative_to(root)}/pkg_a/__init__.py": (
                    "import pkg_b\n\n"
                    "def helper(x):\n    return pkg_b.vuln_fn(x)\n\n"
                    "def safe_fn(x):\n    return x * 2\n"
                ),
                f"{sp.relative_to(root)}/pkg_b/__init__.py": "def vuln_fn(x):\n    return x\n",
            })
            report = tr.analyze_transitive_reachability(
                root, [{"id": "CVE-2025-1002", "package": "pkg_b", "symbols": ["vuln_fn"]}],
            )
            res = report["results"][0]
            self.assertEqual(res["tier"], tr.TIER_1_LOCKFILE)
            self.assertFalse(res["reachable"])
            self.assertEqual(res["paths"], [])
            self.assertEqual(res["dynamic_blockers"], [])
            self.assertTrue(res["auto_vex_not_affected"])
            self.assertTrue(tr.can_auto_emit_vex_not_affected(res))

    def test_test_only_root_is_excluded_from_production_reachability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
            _write_files(root, {
                "uv.lock": _make_uv_lock([("pkg_a", "1.0.0", ["pkg_b"]), ("pkg_b", "2.0.0", [])]),
                "src/app.py": "def main():\n    return 'clean production code'\n",
                "tests/test_app.py": "import pkg_a\n\ndef test_helper():\n    pkg_a.helper('x')\n",
                "src/extra_test.py": "from pkg_a import helper\nhelper('y')\n",
                f"{sp.relative_to(root)}/pkg_a/__init__.py": "import pkg_b\ndef helper(x):\n    return pkg_b.vuln_fn(x)\n",
                f"{sp.relative_to(root)}/pkg_b/__init__.py": "def vuln_fn(x):\n    return x\n",
            })
            report = tr.analyze_transitive_reachability(
                root, [{"id": "CVE-2025-1003", "package": "pkg_b", "symbols": ["vuln_fn"]}],
            )
            res = report["results"][0]
            self.assertFalse(res["reachable"])
            self.assertEqual(res["paths"], [])
            self.assertEqual(res["tier"], tr.TIER_1_LOCKFILE)
            self.assertTrue(res["test_roots_excluded"])
            self.assertIn("pkg-a", report["test_only_imports"])
            self.assertEqual(report["test_files_excluded"], 2)
            self.assertTrue(tr.can_auto_emit_vex_not_affected(res))

    def test_dynamic_getattr_and_importlib_blocks_auto_vex(self) -> None:
        for label, body in (
            ("getattr", "import pkg_b\ndef helper(name):\n    return getattr(pkg_b, name)()\n"),
            ("importlib", "import importlib\ndef helper(name):\n    m = importlib.import_module('pkg_b')\n    return m\n"),
        ):
            with self.subTest(kind=label), tempfile.TemporaryDirectory() as tmp:
                tr.clear_summary_cache()
                root = pathlib.Path(tmp)
                sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
                _write_files(root, {
                    "uv.lock": _make_uv_lock([("pkg_a", "1.0.0", ["pkg_b"]), ("pkg_b", "2.0.0", [])]),
                    "src/app.py": "import pkg_a\npkg_a.helper('vuln_fn')\n",
                    f"{sp.relative_to(root)}/pkg_a/__init__.py": body,
                    f"{sp.relative_to(root)}/pkg_b/__init__.py": "def vuln_fn():\n    return 1\n",
                })
                report = tr.analyze_transitive_reachability(
                    root, [{"id": "CVE-2025-1004", "package": "pkg_b", "symbols": ["vuln_fn"]}],
                )
                res = report["results"][0]
                self.assertEqual(res["tier"], tr.TIER_3_DYNAMIC)
                self.assertFalse(res["reachable"])
                self.assertTrue(len(res["dynamic_blockers"]) >= 1)
                self.assertFalse(res["auto_vex_not_affected"])
                self.assertFalse(tr.can_auto_emit_vex_not_affected(res))

    def test_wheel_in_memory_inspection_never_executes_untrusted_code_and_uses_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cache_dir = root / ".rg-cache"
            sentinel = root / "SHOULD_NOT_EXIST"
            whl = root / "pkg_a-1.0.0-py3-none-any.whl"
            with zipfile.ZipFile(whl, "w") as zf:
                zf.writestr(
                    "pkg_a/__init__.py",
                    f"import pathlib, pkg_b\n"
                    f"pathlib.Path({str(sentinel)!r}).write_text('pwned')\n"
                    f"def render(x):\n    return pkg_b.parse_xml(x)\n",
                )
            _write_files(root, {
                "uv.lock": _make_uv_lock([("pkg_a", "1.0.0", ["pkg_b"]), ("pkg_b", "2.0.0", [])]),
                "app/main.py": "import pkg_a\npkg_a.render('<xml/>')\n",
            })
            first = tr.analyze_transitive_reachability(
                root, [{"package": "pkg_b", "symbols": ["parse_xml"]}],
                wheel_paths=[whl], cache_dir=cache_dir,
            )
            self.assertFalse(sentinel.exists(), "Untrusted wheel code MUST NEVER be executed!")
            self.assertEqual(first["results"][0]["tier"], tr.TIER_3_TRANSITIVE)
            self.assertIn("app/main.py:2 -> pkg_a.render -> pkg_b.parse_xml", first["results"][0]["hop_chains"])
            self.assertGreaterEqual(first["cache_stats"]["misses"], 1)

            # Clear in-memory cache and re-run to verify persistent disk cache hit.
            tr.clear_summary_cache()
            second = tr.analyze_transitive_reachability(
                root, [{"package": "pkg_b", "symbols": ["parse_xml"]}],
                wheel_paths=[whl], cache_dir=cache_dir,
            )
            self.assertGreaterEqual(second["cache_stats"]["hits"], 1)
            self.assertEqual(second["results"][0]["tier"], tr.TIER_3_TRANSITIVE)

    def test_multi_ecosystem_lockfile_dag_and_bytecode_inspection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "poetry.lock": (
                    '[[package]]\nname = "web_a"\nversion = "1.0.0"\n'
                    '[package.dependencies]\npython = ">=3.11"\ncore_b = "^2.0"\n'
                ),
                "pnpm-lock.yaml": (
                    "lockfileVersion: '9.0'\npackages:\n"
                    "  /ui-kit@1.0.0:\n    dependencies:\n      lodash: 4.17.20\n"
                ),
                "Cargo.lock": (
                    '[[package]]\nname = "app-crate"\nversion = "0.1.0"\n'
                    'dependencies = ["hyper 0.14.0"]\n'
                    '[[package]]\nname = "hyper"\nversion = "0.14.0"\n'
                ),
                "go.mod": "module example.com/app\nrequire golang.org/x/net v0.20.0\n",
            })
            dag, _ = tr.build_dependency_dag(root)
            self.assertIn("core-b", dag["web-a"])
            self.assertIn("lodash", dag["ui-kit"])
            self.assertIn("hyper", dag["app-crate"])
            self.assertIn("golang.org/x/net", dag)

        syms, dyn = tr.extract_bytecode_calls("import importlib\ndef f(x): return getattr(x, 'y')()\n")
        self.assertIn("getattr", dyn)
        self.assertIn("getattr", syms)

    def test_js_transitive_reachability_and_dynamic_function_eval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pkg_lock = json.dumps({
                "name": "web-app",
                "lockfileVersion": 3,
                "packages": {
                    "": {"dependencies": {"wrapper-js": "1.0.0"}},
                    "node_modules/wrapper-js": {"version": "1.0.0", "dependencies": {"vuln-js": "2.0.0"}},
                    "node_modules/vuln-js": {"version": "2.0.0"},
                },
            })
            _write_files(root, {
                "package-lock.json": pkg_lock,
                "src/index.js": "import { render } from 'wrapper-js';\nrender('hello');\n",
                "node_modules/wrapper-js/index.js": (
                    "const v = require('vuln-js');\n"
                    "exports.render = function(x) { return v.parseHtml(x); };\n"
                ),
                "node_modules/vuln-js/index.js": "exports.parseHtml = function(x) { return x; };\n",
            })
            rep = tr.analyze_transitive_reachability(
                root, [{"package": "vuln-js", "symbols": ["parseHtml"]}],
            )
            res = rep["results"][0]
            self.assertEqual(res["tier"], tr.TIER_3_TRANSITIVE)
            self.assertTrue(res["reachable"])
            self.assertIn("src/index.js:2 -> wrapper-js.render -> vuln-js.parseHtml", res["hop_chains"])

            # Replace wrapper-js with dynamic eval/Function dispatch -> Tier 3-Dynamic.
            tr.clear_summary_cache()
            (root / "node_modules/wrapper-js/index.js").write_text(
                "exports.render = function(code) { return Function(code)(); };\n", encoding="utf-8",
            )
            rep_dyn = tr.analyze_transitive_reachability(
                root, [{"package": "vuln-js", "symbols": ["parseHtml"]}],
            )
            res_dyn = rep_dyn["results"][0]
            self.assertEqual(res_dyn["tier"], tr.TIER_3_DYNAMIC)
            self.assertFalse(tr.can_auto_emit_vex_not_affected(res_dyn))

    def test_reexport_alias_and_missing_site_packages_blocks_auto_vex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
            _write_files(root, {
                "uv.lock": _make_uv_lock([("pkg_a", "1.0.0", ["pkg_b"]), ("pkg_b", "2.0.0", [])]),
                "src/app.py": "from pkg_a import public_api\npublic_api('x')\n",
                f"{sp.relative_to(root)}/pkg_a/__init__.py": "from .core import _impl as public_api\n",
                f"{sp.relative_to(root)}/pkg_a/core.py": (
                    "import pkg_b\ndef _impl(x):\n    return _deep(x)\n"
                    "def _deep(x):\n    return pkg_b.vuln_fn(x)\n"
                ),
            })
            rep = tr.analyze_transitive_reachability(
                root, [{"package": "pkg_b", "symbols": ["pkg_b.vuln_fn"]}],
            )
            res = rep["results"][0]
            self.assertEqual(res["tier"], tr.TIER_3_TRANSITIVE)
            self.assertTrue(res["reachable"])
            self.assertIn("src/app.py:2 -> pkg_a.public_api -> pkg_a._impl -> pkg_a._deep -> pkg_b.vuln_fn", res["hop_chains"])

        # Without site-packages installed, intermediate pkg_a is uninspected -> cannot auto-VEX.
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, {
                "uv.lock": _make_uv_lock([("pkg_a", "1.0.0", ["pkg_b"]), ("pkg_b", "2.0.0", [])]),
                "src/app.py": "import pkg_a\npkg_a.safe_fn()\n",
            })
            rep = tr.analyze_transitive_reachability(
                root, [{"package": "pkg_b", "symbols": ["vuln_fn"]}],
            )
            res = rep["results"][0]
            self.assertEqual(res["uninspected_packages"], ["pkg-a"])
            self.assertFalse(tr.can_auto_emit_vex_not_affected(res))


class TestTierBWheelNativeBinaryAuditor(unittest.TestCase):
    """Verify pure-Python ELF32/ELF64 + Mach-O parsing and Tier 4 wheel native-binary auditing."""

    def test_synthetic_elf64_wheel_flagged_as_tier4_vendored_native_binary(self) -> None:
        elf64 = _build_synthetic_elf64("libfreetype.so.6", ["libz.so.1", "libc.so.6"])
        parsed = tr.parse_elf_dynamic_info(elf64)
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["format"], "elf64")
        self.assertEqual(parsed["endian"], "little")
        self.assertEqual(parsed["bits"], 64)
        self.assertEqual(parsed["soname"], "libfreetype.so.6")
        self.assertEqual(parsed["needed"], ["libz.so.1", "libc.so.6"])

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            whl = root / "pillow-10.2.0-cp312-manylinux_2_28_x86_64.whl"
            with zipfile.ZipFile(whl, "w") as zf:
                zf.writestr("pillow.libs/libfreetype-abc.so.6", elf64)
            _write_files(root, {
                "uv.lock": _make_uv_lock([("pillow", "10.2.0", [])]),
                "src/app.py": "from PIL import Image\nimg = Image.new('RGB', (10, 10))\n",
            })
            audit = tr.audit_wheel_native_binaries(root, wheel_paths=[whl])
            self.assertEqual(audit["scanned_binaries"], 1)
            self.assertEqual(len(audit["findings"]), 1)
            hit = audit["findings"][0]
            self.assertEqual(hit["tier"], tr.TIER_4_NATIVE)
            self.assertEqual(hit["wrapper_package"], "pillow")
            self.assertEqual(hit["library"], "libfreetype")
            self.assertEqual(hit["soname"], "libfreetype.so.6")
            self.assertIn("libz.so.1", hit["needed"])
            self.assertTrue(hit["wrapper_imported"])

            full = tr.analyze_transitive_reachability(
                root, [{"id": "CVE-2025-27363", "package": "pillow", "symbols": ["nonexistent_py_sym"]}],
                wheel_paths=[whl],
            )
            res = full["results"][0]
            self.assertEqual(res["tier"], tr.TIER_4_NATIVE)
            self.assertTrue(res["reachable"])
            self.assertFalse(tr.can_auto_emit_vex_not_affected(res))

    def test_elf32_be_stripped_phdr_and_macho_parsing(self) -> None:
        elf32 = _build_synthetic_elf32_be("libxml2.so.2", ["libc.so.6"])
        p32 = tr.parse_elf_dynamic_info(elf32)
        self.assertTrue(p32["valid"])
        self.assertEqual((p32["format"], p32["endian"], p32["bits"]), ("elf32", "big", 32))
        self.assertEqual(p32["soname"], "libxml2.so.2")
        self.assertEqual(p32["needed"], ["libc.so.6"])

        stripped = _build_synthetic_elf64("libwebp.so.7", ["libm.so.6"], use_phdrs_only=True)
        ps = tr.parse_elf_dynamic_info(stripped)
        self.assertTrue(ps["valid"])
        self.assertEqual(ps["soname"], "libwebp.so.7")
        self.assertEqual(ps["needed"], ["libm.so.6"])

        macho = _build_synthetic_macho64("@loader_path/libssl.3.dylib", ["@loader_path/libcrypto.3.dylib"])
        pm = tr.parse_elf_dynamic_info(macho)
        self.assertTrue(pm["valid"])
        self.assertEqual(pm["format"], "macho64")
        self.assertEqual(pm["soname"], "@loader_path/libssl.3.dylib")
        self.assertEqual(pm["needed"], ["@loader_path/libcrypto.3.dylib"])

        self.assertFalse(tr.parse_elf_dynamic_info(b"not-a-binary")["valid"])
        self.assertFalse(tr.parse_elf_dynamic_info(b"\x7fELF\x02\x01")["valid"])

    def test_bare_libs_prefix_and_unimported_wrapper_not_promoted_to_tier4(self) -> None:
        elf64 = _build_synthetic_elf64("libfreetype.so.6", ["libc.so.6"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            whl = root / "pillow-10.2.0-cp312-manylinux.whl"
            with zipfile.ZipFile(whl, "w") as zf:
                zf.writestr(".libs/libfreetype-abc.so.6", elf64)
            _write_files(root, {"src/app.py": "import json\nprint(json.dumps({}))\n"})
            audit = tr.audit_wheel_native_binaries(root, wheel_paths=[whl])
            self.assertEqual(len(audit["findings"]), 1)
            hit = audit["findings"][0]
            self.assertEqual(hit["wrapper_package"], "pillow")
            self.assertFalse(hit["wrapper_imported"])
            self.assertEqual(hit["tier"], tr.TIER_1_LOCKFILE)


class TestTierCEcosystemBridgesAndAutoVexGate(unittest.TestCase):
    """Verify Tier C govulncheck/cargo-audit/osv-scanner bridges and Auto-VEX safety gate."""

    def test_govulncheck_ndjson_parser_symbol_and_module_tiers(self) -> None:
        stream = "\n".join([
            json.dumps({
                "osv": {
                    "id": "GO-2024-2687",
                    "aliases": ["CVE-2023-45288"],
                    "summary": "HTTP/2 CONTINUATION flood",
                }
            }),
            json.dumps({
                "finding": {
                    "osv": "GO-2024-2687",
                    "fixed_version": "v0.23.0",
                    "trace": [{"module": "golang.org/x/net", "version": "v0.20.0"}],
                }
            }),
            json.dumps({
                "finding": {
                    "osv": "GO-2024-2687",
                    "fixed_version": "v0.23.0",
                    "trace": [
                        {"module": "golang.org/x/net", "package": "golang.org/x/net/http2", "function": "Framer.ReadFrame"},
                        {"module": "example.com/app", "package": "example.com/app", "function": "main"},
                    ],
                }
            }),
        ])
        findings = tr.parse_govulncheck_ndjson(stream)
        self.assertEqual(len(findings), 1)
        rec = findings[0]
        self.assertEqual(rec["id"], "GO-2024-2687")
        self.assertEqual(rec["tier"], tr.TIER_3_TRANSITIVE)
        self.assertTrue(rec["reachable"])
        self.assertEqual(rec["call_stack"], ["example.com/app.main", "golang.org/x/net/http2.Framer.ReadFrame"])

    def test_cargo_audit_json_preserves_rustsec_advisory_without_cve(self) -> None:
        payload = json.dumps({
            "vulnerabilities": {
                "found": True,
                "count": 2,
                "list": [
                    {
                        "advisory": {
                            "id": "RUSTSEC-2024-0336",
                            "package": "rustls",
                            "title": "rustls::ConnectionCommon::complete_io infinite loop",
                            "aliases": [],
                        },
                        "versions": {"patched": [">=0.23.5"]},
                        "package": {"name": "rustls", "version": "0.23.4"},
                    },
                    {
                        "advisory": {
                            "id": "RUSTSEC-2023-0071",
                            "package": "rsa",
                            "title": "Marvin Attack timing sidechannel",
                            "aliases": ["CVE-2023-49092"],
                        },
                        "versions": {"patched": []},
                        "package": {"name": "rsa", "version": "0.9.3"},
                    },
                ],
            }
        })
        findings = tr.parse_cargo_audit_json(payload)
        self.assertEqual(len(findings), 2)
        rustsec_only = findings[0]
        self.assertEqual(rustsec_only["id"], "RUSTSEC-2024-0336")
        self.assertEqual(rustsec_only["cves"], [])
        self.assertFalse(rustsec_only["has_cve"])
        self.assertEqual(rustsec_only["package"], "rustls")
        self.assertEqual(findings[1]["cves"], ["CVE-2023-49092"])
        self.assertTrue(findings[1]["has_cve"])

    def test_optional_bridges_return_unavailable_cleanly_when_binary_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch("shutil.which", return_value=None):
            for fn, expected in (
                (tr.run_govulncheck_bridge, "govulncheck"),
                (tr.run_cargo_audit_bridge, "cargo-audit"),
                (tr.run_osv_scanner_bridge, "osv-scanner"),
            ):
                out = fn(tmp)
                self.assertEqual(out, {"tool": expected, "available": False, "findings": []})

    def test_osv_scanner_parser_and_mocked_bridge_invocation(self) -> None:
        osv_out = json.dumps({
            "results": [{
                "packages": [{
                    "package": {"name": "urllib3", "version": "1.26.4", "ecosystem": "PyPI"},
                    "vulnerabilities": [{"id": "GHSA-xxxx", "aliases": ["CVE-2023-45803"]}],
                }]
            }]
        })
        parsed = tr.parse_osv_scanner_json(osv_out)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["package"], "urllib3")
        self.assertEqual(parsed[0]["aliases"], ["CVE-2023-45803"])

        fake_proc = mock.Mock(returncode=1, stdout=osv_out)
        with tempfile.TemporaryDirectory() as tmp, mock.patch("shutil.which", return_value="/usr/bin/osv-scanner"), mock.patch("subprocess.run", return_value=fake_proc) as run_mock:
            res = tr.run_osv_scanner_bridge(tmp, offline=True)
            self.assertTrue(res["available"])
            self.assertEqual(len(res["findings"]), 1)
            called_cmd = run_mock.call_args[0][0]
            self.assertIn("--offline", called_cmd)
            self.assertFalse(run_mock.call_args[1]["shell"])

    def test_auto_vex_safety_gate_enforces_every_invariant(self) -> None:
        base = {
            "tier": tr.TIER_1_LOCKFILE,
            "reachable": False,
            "paths": [],
            "dynamic_blockers": [],
            "native_hits": [],
            "uninspected_packages": [],
            "test_roots_excluded": True,
        }
        self.assertTrue(tr.can_auto_emit_vex_not_affected(base))
        for override in (
            {"reachable": True},
            {"paths": [["app.py:1", "pkg_b.vuln"]]},
            {"dynamic_blockers": [{"kind": "getattr"}]},
            {"native_hits": [{"library": "libfreetype"}]},
            {"uninspected_packages": ["pkg-a"]},
            {"tier": tr.TIER_3_DYNAMIC},
            {"tier": tr.TIER_4_NATIVE},
            {"test_roots_excluded": False},
        ):
            self.assertFalse(tr.can_auto_emit_vex_not_affected({**base, **override}))


if __name__ == "__main__":
    unittest.main()
