#!/usr/bin/env python3
"""
fast_core — Automatic PyO3 Rust (`repo_guard_core`) + Optimized Python Hot-Path Bridge.

Accelerates three CPU-bound scanning primitives without requiring Rust at install time:
  1. Trojan Source BiDi / invisible Unicode Tag / zero-width scalar scanning
  2. Shannon entropy & high-entropy secret token scanning
  3. Batch SHA-256 content-hash indexing + incremental LSP latency telemetry (<15ms p95 SLA)
"""
from __future__ import annotations

import ast
import hashlib
import math
import re
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Any

try:
    import repo_guard_core as _NATIVE  # type: ignore[import-not-found]
except ImportError:
    _NATIVE = None

_TOKEN_RE = re.compile(r"[A-Za-z0-9+/=_-]{16,}")
_BIDI_RANGE = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A)) | {0x061C, 0x200E, 0x200F}
_ZERO_WIDTH = {0x200B, 0x200C, 0x200D, 0xFEFF}


def backend_info() -> dict[str, Any]:
    """Report whether the compiled PyO3 Rust extension or Python fallback is active."""
    native = _NATIVE is not None
    return {
        "backend": "rust_pyo3" if native else "python_fast",
        "gil_free": native,
        "crate": "crates/repo_guard_core",
    }


def _classify_cp(cp: int) -> str | None:
    if cp in _BIDI_RANGE:
        return "trojan_bidi"
    if (0xE0000 <= cp <= 0xE007F) or (0xE0100 <= cp <= 0xE01EF):
        return "invisible_tag"
    if cp in _ZERO_WIDTH:
        return "zero_width"
    return None


def scan_unicode_hazards(text: str) -> list[dict[str, Any]]:
    """Scan `text` for Trojan Source BiDi overrides, invisible Unicode Tags, and zero-width chars."""
    if _NATIVE is not None:
        raw = _NATIVE.scan_unicode_hazards(text)
        return [{"line": ln, "codepoint": f"U+{cp:04X}", "kind": kind} for ln, cp, kind in raw]
    hits: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for ch in line:
            cp = ord(ch)
            if cp < 0x061C:
                continue
            kind = _classify_cp(cp)
            if kind is not None:
                hits.append({"line": line_no, "codepoint": f"U+{cp:04X}", "kind": kind})
    return hits


def shannon_entropy(text: str) -> float:
    """Compute byte-level Shannon entropy in bits per byte."""
    if _NATIVE is not None:
        return float(_NATIVE.shannon_entropy(text))
    raw = text.encode("utf-8", errors="replace")
    if not raw:
        return 0.0
    length = float(len(raw))
    counts = Counter(raw)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def scan_high_entropy_tokens(
    text: str, *, min_len: int = 20, threshold: float = 4.2,
) -> list[dict[str, Any]]:
    """Find candidate high-entropy secret-like tokens across `text` lines."""
    hits: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for match in _TOKEN_RE.finditer(line):
            tok = match.group(0)
            if len(tok) < min_len:
                continue
            ent = shannon_entropy(tok)
            if ent >= threshold:
                hits.append({"line": line_no, "length": len(tok), "entropy": round(ent, 3)})
    return hits


def batch_content_hashes(paths: list[str | Path]) -> dict[str, str]:
    """Compute SHA-256 content hashes for `paths` (Rayon parallel when Rust crate is built)."""
    str_paths = [str(p) for p in paths]
    if _NATIVE is not None:
        return dict(_NATIVE.batch_content_hashes(str_paths))
    out: dict[str, str] = {}
    for sp in str_paths:
        p = Path(sp)
        try:
            if p.is_file():
                out[sp] = hashlib.sha256(p.read_bytes()).hexdigest()
        except OSError:
            continue
    return out


_SPECIAL_COMMENT_RE = re.compile(r"#.*\b(?:TODO|FIXME|HACK|XXX|noqa|type:\s*ignore|repo-guard)\b", re.I)


def python_structural_fingerprint(source: str) -> str | None:
    """Return a fast line-preserving AST + Unicode + directive-comment fingerprint for LSP early-cutoff."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    h = hashlib.sha256()
    h.update(ast.dump(tree, include_attributes=True).encode("utf-8"))
    for haz in scan_unicode_hazards(source):
        h.update(f"|{haz['line']}:{haz['codepoint']}".encode("ascii"))
    for idx, ln in enumerate(source.splitlines(), start=1):
        if "#" in ln and _SPECIAL_COMMENT_RE.search(ln):
            h.update(f"\n{idx}:{ln.strip()}".encode("utf-8", errors="replace"))
    return h.hexdigest()


def benchmark_lsp_incremental_ms(root: Path | str, *, iterations: int = 20) -> dict[str, Any]:
    """Measure warm incremental single-file LSP diagnostic latency (`p50_ms`, `p95_ms`)."""
    import query_engine

    root_path = Path(root).resolve()
    py_files = sorted(p for p in root_path.rglob("*.py") if p.is_file())
    if not py_files:
        return {"iterations": 0, "p50_ms": 0.0, "p95_ms": 0.0, "passes_15ms_sla": True}
    target = py_files[0]
    rel = target.relative_to(root_path).as_posix()
    base_text = target.read_text(encoding="utf-8", errors="replace")

    engine = query_engine.IncrementalEngine()
    # Warm cache once before measuring incremental edits
    engine.analyze_file_fast(root_path, rel, text=base_text)
    samples: list[float] = []
    for idx in range(max(5, int(iterations))):
        edited = base_text + f"\n# edit {idx}\n"
        t0 = time.perf_counter()
        engine.analyze_file_fast(root_path, rel, text=edited)
        samples.append((time.perf_counter() - t0) * 1000.0)

    ordered = sorted(samples)
    p50 = round(statistics.median(ordered), 2)
    p95 = round(ordered[min(len(ordered) - 1, int(math.ceil(0.95 * len(ordered))) - 1)], 2)
    return {
        "backend": backend_info()["backend"],
        "file": rel,
        "iterations": len(ordered),
        "p50_ms": p50,
        "p95_ms": p95,
        "passes_15ms_sla": p95 < 15.0,
    }
