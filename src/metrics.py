#!/usr/bin/env python3
"""
metrics — system-level maintainability aggregates (SPEC §3).

Per-rule gates miss global rot: research shows AI-assisted code is *locally*
simple while duplication surges and reuse declines, so a codebase can pass every
per-function threshold and still be degrading. Two aggregates capture that:

- **Maintainability Index (MI)** — Coleman–Oman, normalized to 0–100.
- **Technical Debt Ratio (TDR)** — remediation effort ÷ development effort, as %.

Both are ESTIMATES built from deterministic inputs. The Halstead volume term uses
a token proxy (see `ts_engine.count_tokens`), not textbook operator/operand
classification, and the TDR effort weights are conventions — tune them in
`.repo-guard/config.json` rather than treating either number as ground truth.

KNOWN LIMITATION — MI is size-dominated. In the Coleman-Oman formula the
complexity term is only `-0.23 * CC`, which the `ln(LOC)` and `ln(volume)` terms
swamp. A single function with cyclomatic complexity 76 still scores ~22 ("good").
MI therefore tracks size/comment density, NOT complexity; per-function complexity
is gated separately (SPEC §2.1). Do not use MI to catch complexity rot.
"""
import math
from pathlib import Path

import gitignore_filter
import ts_engine

# Line-comment / block-comment openers by language family (proxy, not a lexer).
_LINE_COMMENT = {
    "python": ("#",), "ruby": ("#",), "bash": ("#",), "r": ("#",), "perl": ("#",),
    "javascript": ("//",), "typescript": ("//",), "tsx": ("//",), "java": ("//",),
    "c": ("//",), "cpp": ("//",), "csharp": ("//",), "go": ("//",),
    "rust": ("//",), "kotlin": ("//",), "swift": ("//",), "scala": ("//",),
    "php": ("//", "#"), "lua": ("--",),
}

MI_MAX = 171.0  # theoretical maximum of the Coleman-Oman formula


def _comment_and_code_lines(source: str, lang: str):
    """(comment_lines, code_lines) — blank lines counted as neither."""
    openers = _LINE_COMMENT.get(lang, ("#", "//"))
    comments = code = 0
    for raw in source.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(openers) or line.startswith(("/*", "*", '"""', "'''")):
            comments += 1
        else:
            code += 1
    return comments, code


def halstead_volume(source: str, lang: str) -> float:
    """V = N * log2(n) using the AST-token proxy. 0.0 when unavailable."""
    total, distinct = ts_engine.count_tokens(source, lang)
    if total <= 0 or distinct <= 1:
        return 0.0
    return total * math.log2(distinct)


def maintainability_index(volume: float, complexity: float, loc: int,
                          comment_ratio: float) -> float:
    """Coleman-Oman MI, clamped and normalized to 0-100.

    MI = 171 - 5.2*ln(V) - 0.23*CC - 16.2*ln(LOC) + 50*sin(sqrt(2.4*comment_ratio))
    """
    if loc <= 0:
        return 100.0
    v = max(volume, 1.0)
    raw = (MI_MAX
           - 5.2 * math.log(v)
           - 0.23 * complexity
           - 16.2 * math.log(max(loc, 1))
           + 50.0 * math.sin(math.sqrt(2.4 * max(0.0, min(1.0, comment_ratio)))))
    return max(0.0, min(100.0, raw * 100.0 / MI_MAX))


def file_metrics(source: str, lang: str) -> dict:
    """Per-file inputs and MI."""
    comments, code = _comment_and_code_lines(source, lang)
    loc = comments + code
    fns = ts_engine.function_metrics(source, lang) if lang else []
    avg_cx = (sum(f["complexity"] for f in fns) / len(fns)) if fns else 1.0
    max_cx = max((f["complexity"] for f in fns), default=1)
    vol = halstead_volume(source, lang)
    ratio = (comments / loc) if loc else 0.0
    return {
        "loc": loc, "code_lines": code, "comment_lines": comments,
        "comment_ratio": ratio, "avg_complexity": avg_cx, "max_complexity": max_cx,
        "volume": vol, "functions": len(fns),
        "mi": maintainability_index(vol, avg_cx, loc, ratio),
    }


def mi_band(mi: float) -> str:
    """Banding for the NORMALIZED 0-100 MI scale.

    Important: the familiar ">85 / 65-85 / <65" thresholds belong to the RAW
    0-171 Coleman-Oman output. Once normalized to 0-100 (as done here, and as
    Visual Studio and radon do), real-world well-engineered code lands in the
    teens and twenties — so the correct convention is VS/radon's:
        >= 20  good        10-19  moderate        < 10  poor
    Using the raw-scale thresholds on normalized values rated click, cobra and
    byteorder all "difficult", which was plainly wrong.
    """
    if mi >= 20:
        return "good"
    if mi >= 10:
        return "moderate"
    return "poor"


def technical_debt_ratio(findings, code_lines: int, cfg: dict = None) -> dict:
    """TDR = remediation effort / development effort, as a percentage.

    Remediation minutes per finding come from severity; development effort uses a
    cost-per-line convention (SonarQube's default is ~30 min/line). Both are
    configurable estimates, not measurements.
    """
    mcfg = (cfg or {}).get("metrics", {})
    per_sev = {**{"critical": 120, "high": 60, "medium": 30, "low": 10, "info": 0},
               **(mcfg.get("remediation_minutes") or {})}
    dev_per_line = mcfg.get("dev_minutes_per_line", 30)

    remediation = 0
    for f in findings:
        sev = f.get("severity") if isinstance(f, dict) else getattr(f, "severity", "low")
        remediation += per_sev.get(sev, 10)
    dev_cost = max(1, code_lines) * dev_per_line
    ratio = remediation / dev_cost * 100.0
    return {
        "remediation_minutes": remediation,
        "development_minutes": dev_cost,
        "ratio_percent": round(ratio, 2),
        "rating": tdr_rating(ratio),
    }


def tdr_rating(ratio: float) -> str:
    """SonarQube rating scale."""
    if ratio <= 5:
        return "A"
    if ratio <= 10:
        return "B"
    if ratio <= 20:
        return "C"
    if ratio <= 50:
        return "D"
    return "E"


EXCLUDE_DIRS = {".git", "__pycache__", ".venv", "venv", "env", "node_modules",
                "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor"}


def _measure_source_file(filepath: Path) -> dict | None:
    """Measure one non-test source file's metrics, or return None if skipped."""
    lang = ts_engine.language_for_ext(filepath.suffix)
    if not lang:
        return None
    name = filepath.name.lower()
    if name.startswith("test_") or name.endswith(("_test.py", "_test.go", ".test.ts", ".test.tsx", ".test.js", ".test.jsx", ".spec.ts", ".spec.tsx", ".spec.js", ".spec.jsx")):
        return None
    try:
        src = filepath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    measured = file_metrics(src, lang)
    return measured if measured["loc"] > 0 else None


def project_metrics(root, findings=None, cfg: dict = None) -> dict:
    """LOC-weighted project MI plus TDR. Returns {} when there is nothing to measure."""
    root = Path(root).resolve()
    files, total_loc, total_code, weighted = 0, 0, 0, 0.0
    worst = None
    candidates = gitignore_filter.walk_files(
        root,
        extensions=set(ts_engine.EXT_LANG),
        exclude_dirs=EXCLUDE_DIRS,
        respect_gitignore=True,
    )
    for filepath in candidates:
        measured = _measure_source_file(filepath)
        if measured is None:
            continue
        files += 1
        total_loc += measured["loc"]
        total_code += measured["code_lines"]
        weighted += measured["mi"] * measured["loc"]
        rel = filepath.relative_to(root).as_posix()
        if worst is None or measured["mi"] < worst[1]:
            worst = (rel, measured["mi"])
    if not files:
        return {}
    mi = weighted / max(1, total_loc)
    tdr = technical_debt_ratio(findings or [], total_code, cfg)
    return {
        "files": files, "loc": total_loc, "code_lines": total_code,
        "maintainability_index": round(mi, 1), "mi_band": mi_band(mi),
        "worst_file": worst[0] if worst else None,
        "worst_file_mi": round(worst[1], 1) if worst else None,
        "technical_debt": tdr,
    }
