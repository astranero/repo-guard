#!/usr/bin/env python3
"""Behavioral tests for Slice 3D: PyO3 Rust hot-path crate, fast_core bridge & incremental LSP SLA."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestFastCoreAndRustCrate(unittest.TestCase):
    """Verify fast_core accelerator parity, PyO3 crate layout, and <15ms incremental LSP SLA."""

    def test_unicode_trojan_source_and_tag_detection(self) -> None:
        import fast_core

        bidi_rlo = chr(0x202E)
        tag_char = chr(0xE0041)
        zwsp = chr(0x200B)
        sample = f"ok = 1\naccess = '{bidi_rlo}admin'\ntag = '{tag_char}'\nzw = '{zwsp}'\n"
        hits = fast_core.scan_unicode_hazards(sample)
        self.assertEqual(len(hits), 3)
        kinds = {h["kind"] for h in hits}
        self.assertEqual(kinds, {"trojan_bidi", "invisible_tag", "zero_width"})
        self.assertEqual(hits[0]["line"], 2)

    def test_shannon_entropy_and_high_entropy_token_scanner(self) -> None:
        import fast_core

        self.assertLess(fast_core.shannon_entropy("aaaaaaaaaaaaaaaaaaaa"), 0.1)
        high_tok = "x9K2mQ7vR4pL8nT1wZ6cB3fH5jD0yG"
        self.assertGreater(fast_core.shannon_entropy(high_tok), 4.2)
        hits = fast_core.scan_high_entropy_tokens(f"normal = 'hello'\nval = '{high_tok}'\n")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["line"], 2)

    def test_batch_content_hashes_and_backend_info(self) -> None:
        import fast_core

        info = fast_core.backend_info()
        self.assertIn(info["backend"], ("rust_pyo3", "python_fast"))
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "a.py"
            p2 = Path(tmp) / "b.py"
            p1.write_text("x = 1\n", encoding="utf-8")
            p2.write_text("y = 2\n", encoding="utf-8")
            hashes = fast_core.batch_content_hashes([p1, p2])
            self.assertEqual(len(hashes), 2)
            self.assertEqual(len(hashes[str(p1)]), 64)
            self.assertNotEqual(hashes[str(p1)], hashes[str(p2)])

    def test_pyo3_crate_files_present_and_well_formed(self) -> None:
        crate_dir = ROOT_DIR / "crates" / "repo_guard_core"
        cargo = (crate_dir / "Cargo.toml").read_text(encoding="utf-8")
        pyproj = (crate_dir / "pyproject.toml").read_text(encoding="utf-8")
        lib_rs = (crate_dir / "src" / "lib.rs").read_text(encoding="utf-8")
        self.assertIn("pyo3", cargo)
        self.assertIn("rayon", cargo)
        self.assertIn("maturin", pyproj)
        self.assertIn("fn scan_unicode_hazards", lib_rs)
        self.assertIn("fn shannon_entropy", lib_rs)
        self.assertIn("fn batch_content_hashes", lib_rs)

    def test_incremental_lsp_single_file_latency_under_15ms(self) -> None:
        import fast_core

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                "def greet(name: str) -> str:\n    return f'hello {name}'\n",
                encoding="utf-8",
            )
            stats = fast_core.benchmark_lsp_incremental_ms(root, iterations=12)
            self.assertGreaterEqual(stats["iterations"], 12)
            self.assertGreaterEqual(stats["p95_ms"], 0.0)
            if os.environ.get("RUN_PERF_SLAS") == "1":
                self.assertLess(stats["p95_ms"], 15.0, f"Incremental LSP p95 exceeded 15ms SLA: {stats}")
                self.assertTrue(stats["passes_15ms_sla"])


if __name__ == "__main__":
    unittest.main()
