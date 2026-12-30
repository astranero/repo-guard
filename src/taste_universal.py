#!/usr/bin/env python3
"""
taste_universal — Multi-language convention extractor backed by Tree-sitter.
"""
from __future__ import annotations

from pathlib import Path

import gitignore_filter
import ts_engine
from taste_render import Convention, TasteProfile

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "node_modules", "dist", "build", "target",
}
_EXT_GROUPS: dict[str, set[str]] = {
    "py": {".py"}, "python": {".py"},
    "ts": {".ts", ".tsx", ".js", ".jsx"},
    "typescript": {".ts", ".tsx", ".js", ".jsx"},
    "javascript": {".ts", ".tsx", ".js", ".jsx"},
    "rs": {".rs"}, "rust": {".rs"},
    "go": {".go"},
    "cpp": {".cpp", ".cc", ".cxx", ".hpp", ".h"},
    "c": {".c", ".h"},
    "c++": {".cpp", ".cc", ".cxx", ".hpp", ".h"},
    "java": {".java"}, "kotlin": {".kt"},
    "ruby": {".rb"}, "php": {".php"}, "swift": {".swift"},
}
_BINARY_SUFFIXES = (".png", ".jpg", ".ico", ".pdf", ".zip")


class UniversalConventionExtractor:
    """Universal convention extractor supporting 35+ languages."""

    def __init__(self, root: Path, lang: str = "python"):
        self.root = root
        self.lang = lang
        self.conventions: list[Convention] = []

    def _discover_files(self) -> list[Path]:
        """Discover source files matching `self.lang`, falling back to text files."""
        wanted_exts = _EXT_GROUPS.get(self.lang)
        files = gitignore_filter.walk_files(
            self.root,
            extensions=wanted_exts,
            exclude_dirs=_EXCLUDE_DIRS,
            respect_gitignore=True,
        )
        if files:
            return files
        return [
            f for f in gitignore_filter.walk_files(
                self.root, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True,
            )
            if f.suffix and not f.name.endswith(_BINARY_SUFFIXES)
        ]

    @staticmethod
    def _accumulate_lines(lines: list[str], stats: dict[str, int]) -> None:
        """Update aggregate formatting and comment statistics for one file's lines."""
        for line in lines:
            stats["total_lines"] += 1
            stripped = line.strip()
            if not stripped:
                continue
            if line.startswith("\t"):
                stats["indent_tabs"] += 1
            elif line.startswith(("    ", "  ")):
                stats["indent_spaces"] += 1
            if stripped.startswith(("#", "//", "/*")):
                stats["comment_lines"] += 1
            if stripped.endswith(";"):
                stats["semicolons"] += 1
            stats["total_statements"] += 1

    @classmethod
    def _measure_file_stats(cls, files: list[Path]) -> dict[str, int]:
        """Measure line, comment, indentation, and semicolon counts across `files`."""
        stats = {
            "total_lines": 0, "comment_lines": 0, "indent_tabs": 0,
            "indent_spaces": 0, "semicolons": 0, "total_statements": 0,
        }
        for filepath in files:
            try:
                cls._accumulate_lines(filepath.read_text(encoding="utf-8", errors="replace").splitlines(), stats)
            except Exception:
                continue
        return stats

    def _append_line_conventions(self, stats: dict[str, int]) -> None:
        """Append comment-density, indentation, and TypeScript semicolon conventions."""
        total_lines = stats["total_lines"]
        if total_lines > 0:
            comm_ratio = stats["comment_lines"] / total_lines
            self.conventions.append(Convention(
                category="documentation",
                pattern=f"Comment density target (~{comm_ratio:.1%})",
                evidence=f"{stats['comment_lines']} comment lines / {total_lines} total lines",
                confidence=0.85,
                sample_count=stats["comment_lines"],
                total_count=total_lines,
            ))

        tabs, spaces = stats["indent_tabs"], stats["indent_spaces"]
        if tabs > spaces:
            self.conventions.append(Convention(
                "formatting", "Use tabs for indentation",
                f"{tabs} tab lines vs {spaces} space lines", 0.90, tabs, tabs + spaces,
            ))
        else:
            self.conventions.append(Convention(
                "formatting", "Use spaces for indentation",
                f"{spaces} space lines vs {tabs} tab lines", 0.90, spaces, tabs + spaces,
            ))

        stmts = stats["total_statements"]
        if self.lang in ("ts", "typescript") and stmts > 0:
            semis = stats["semicolons"]
            semi_ratio = semis / stmts
            if semi_ratio > 0.5:
                self.conventions.append(Convention(
                    "syntax", "Use semicolons at statement ends",
                    f"{semis} semicolons found in {stmts} statements", semi_ratio, semis, stmts,
                ))
            else:
                self.conventions.append(Convention(
                    "syntax", "Omit semicolons (standard TS style)",
                    f"Only {semis} semicolons in {stmts} statements", 1 - semi_ratio, semis, stmts,
                ))

    def _append_ast_naming(self, files: list[Path]) -> None:
        """Extract dominant function naming style via Tree-sitter ASTs."""
        tally = {"snake_case": 0, "camelCase": 0, "PascalCase": 0}
        for filepath in files:
            lang = ts_engine.language_for_ext(filepath.suffix)
            if not lang:
                continue
            try:
                text = filepath.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for _name, _ln, style in ts_engine.extract_functions(text, lang):
                normalized = "snake_case" if style == "lower" else style
                if normalized in tally:
                    tally[normalized] += 1

        total_funcs = sum(tally.values())
        if total_funcs < 3:
            return
        dominant = max(tally, key=lambda style: tally[style])
        ratio = tally[dominant] / total_funcs
        if ratio > 0.6:
            self.conventions.append(Convention(
                category="naming",
                pattern=f"Use {dominant} for function names",
                evidence=f"{tally[dominant]} of {total_funcs} functions use {dominant}",
                confidence=round(ratio, 2),
                sample_count=tally[dominant],
                total_count=total_funcs,
            ))

    def extract(self) -> TasteProfile:
        """Run universal extraction pipeline across the repository."""
        files = self._discover_files()
        if not files:
            return TasteProfile(
                project_name=self.root.name,
                language=self.lang,
                conventions=[],
                metadata={"error": "No files found"},
            )
        stats = self._measure_file_stats(files)
        self._append_line_conventions(stats)
        self._append_ast_naming(files)
        return TasteProfile(
            project_name=self.root.name,
            language=self.lang,
            conventions=self.conventions,
            metadata={"files_analyzed": len(files), "total_lines": stats["total_lines"]},
        )
