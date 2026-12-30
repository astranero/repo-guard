#!/usr/bin/env python3
"""
slop_universal — Multi-language Tree-sitter and line-based slop detector.
"""
from __future__ import annotations

from pathlib import Path

import config as _config
import scoring
import security_rules
import ts_engine
from slop_models import (
    SlopFinding,
    SlopReport,
    check_formatting_consistency,
    check_function_metrics,
)
from slop_security import (
    comment_byte_ranges,
    scan_fallback_dangerous_calls,
    scan_ts_dangerous_calls,
    scan_universal_secrets,
)

_BARE_CATCH_LINES = frozenset({
    "except:", "catch (Exception)", "catch (e)", "catch(Exception e)",
})
_TODO_MARKERS = ("TODO", "FIXME", "HACK", "XXX")


class UniversalSlopDetector:
    """Detects quality, security, and complexity issues across non-Python languages."""

    def __init__(self, root: Path):
        self.root = root
        self.findings: list[SlopFinding] = []
        self.cfg = _config.load(root)

    def analyze_files(self, files: list[Path]) -> SlopReport:
        """Analyze a set of source files and return a scored SlopReport."""
        import analysis_cache

        report = SlopReport(project_name=self.root.name)
        cfg_fp = analysis_cache.config_fingerprint(self.cfg)
        with analysis_cache.AnalysisCache() as cache:
            for filepath in files:
                if not filepath.exists():
                    continue
                report.files_analyzed.append(filepath.relative_to(self.root).as_posix())
                self._analyze_file(filepath, cache=cache, cfg_fp=cfg_fp)

        self.findings = _config.filter_disabled(self.cfg, self.findings)
        report.score = scoring.health_score(
            self.findings,
            scoring.count_lines(self.root, report.files_analyzed),
            scoring.QUALITY_POINTS,
        )
        report.findings = self.findings
        report.metadata = scoring.severity_metadata(self.findings)
        return report

    def _analyze_file(
        self,
        filepath: Path,
        *,
        cache: object | None = None,
        cfg_fp: str = "",
    ) -> None:
        """Analyze a single source file using universal, security, and AST checks."""
        try:
            raw_bytes = filepath.read_bytes()
            source = raw_bytes.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except (OSError, UnicodeDecodeError, AttributeError):
            try:
                source = filepath.read_text(encoding="utf-8", errors="replace")
                raw_bytes = source.encode("utf-8", errors="replace")
            except (OSError, UnicodeDecodeError):
                return
        lines = source.splitlines()
        if not lines:
            return

        rel_path = filepath.relative_to(self.root).as_posix()
        cache_key = ""
        if cache is not None:
            cache_key = cache.make_key("universal", cfg_fp, rel_path, raw_bytes)
            cached = cache.get(cache_key)
            if cached is not None:
                self.findings.extend(cached)
                return

        import test_integrity

        start_idx = len(self.findings)
        lang = ts_engine.language_for_ext(filepath.suffix)
        is_test = test_integrity.is_test_path(rel_path)

        self._check_line_heuristics(lines, rel_path)
        self._check_bare_catch(lines, rel_path)
        if not is_test:
            self._check_universal_security(source, lines, lang, rel_path)
        check_formatting_consistency(source, rel_path, self.findings)
        if not is_test and lang:
            self._check_universal_ast(source, lang, rel_path)

        if cache is not None and cache_key:
            cache.put(cache_key, self.findings[start_idx:])

    def _check_line_heuristics(self, lines: list[str], rel_path: str) -> None:
        """Flag excessive blank lines, overly long lines, and dense TODO/FIXME debt."""
        total = len(lines)
        blank_ratio = sum(1 for line in lines if not line.strip()) / total
        if blank_ratio > 0.5:
            self.findings.append(
                SlopFinding(
                    severity="low",
                    category="boilerplate",
                    message=(
                        f"High blank line ratio ({blank_ratio:.0%}) — "
                        "possible excessive spacing or stub content"
                    ),
                    file=rel_path,
                    confidence=0.70,
                )
            )

        long_lines = sum(1 for line in lines if len(line) > 120)
        long_ratio = long_lines / total
        if long_ratio > 0.15:
            self.findings.append(
                SlopFinding(
                    severity="medium",
                    category="style",
                    message=f"{long_lines} lines exceed 120 chars ({long_ratio:.0%} of file)",
                    file=rel_path,
                    confidence=0.80,
                )
            )

        todo_count = sum(1 for line in lines if any(kw in line for kw in _TODO_MARKERS))
        todo_ratio = todo_count / total
        if todo_ratio > 0.02:
            self.findings.append(
                SlopFinding(
                    severity="low",
                    category="convention",
                    message=f"{todo_count} TODO/FIXME markers in {total} lines ({todo_ratio:.1%})",
                    file=rel_path,
                    confidence=0.75,
                )
            )

    def _check_bare_catch(self, lines: list[str], rel_path: str) -> None:
        """Flag bare catch-all exception blocks across languages."""
        for idx, line in enumerate(lines, 1):
            if line.strip() in _BARE_CATCH_LINES:
                self.findings.append(
                    SlopFinding(
                        severity="high",
                        category="convention",
                        message="Bare catch-all exception — catch specific exceptions",
                        file=rel_path,
                        line=idx,
                        confidence=0.90,
                    )
                )

    def _check_universal_security(
        self,
        source: str,
        lines: list[str],
        lang: str | None,
        rel_path: str,
    ) -> None:
        """Run secret scanning, offline OWASP/CWE patterns, and AST/fallback dangerous-call checks."""
        scan_universal_secrets(source, lines, lang, rel_path, self.findings)
        if not (lang and scan_ts_dangerous_calls(source, lang, rel_path, self.findings)):
            scan_fallback_dangerous_calls(lines, rel_path, self.findings)
        ranges_list, parsed_ts = comment_byte_ranges(source, lang)
        ranges = ranges_list if parsed_ts else None
        import secret_engine
        existing_sec = {f.line for f in self.findings if f.file == rel_path and f.category == "security"}
        self.findings.extend(
            security_rules.scan_provider_secrets(source, rel_path, comment_ranges=ranges, existing_lines=existing_sec)
        )
        existing_sec = {f.line for f in self.findings if f.file == rel_path and f.category == "security"}
        self.findings.extend(
            secret_engine.scan_bpe_and_encoded_secrets(source, rel_path, existing_lines=existing_sec)
        )
        self.findings.extend(
            security_rules.scan_universal_security_patterns(source, rel_path, comment_ranges=ranges)
        )

    def _check_universal_ast(self, source: str, lang: str, rel_path: str) -> None:
        """Run Tree-sitter complexity metrics and language-canonical naming checks."""
        check_function_metrics(source, lang, rel_path, self.findings, self.cfg)
        allowed = ts_engine.allowed_styles(lang)
        if allowed is None:
            return
        canonical = ts_engine.canonical_style(lang)
        for name, line_no, style in ts_engine.extract_functions(source, lang):
            if style not in allowed and len(name.strip("_")) > 3:
                self.findings.append(
                    SlopFinding(
                        severity="low",
                        category="style",
                        message=f"Function '{name}' uses {style}, {lang} convention is {canonical}",
                        file=rel_path,
                        line=line_no,
                        confidence=0.80,
                    )
                )
