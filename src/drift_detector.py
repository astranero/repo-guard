#!/usr/bin/env python3
"""
drift_detector — Deterministic structural drift detection.

Analyzes Python/TS/Rust/Go and 35+ languages via Tree-sitter ASTs to detect
pattern fragmentation, architecture violations, circular dependencies,
dead private helpers, naming drift, and multi-tier code clones.
"""
from __future__ import annotations

import ast as _ast
import json
import logging
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import config as _config
import dep_graph
import drift_clones
import scoring
import ts_engine
import vendoring
from slop_models import get_changed_files, print_reflect_report

_LOGGER = logging.getLogger(__name__)

ANALYZABLE_EXTS = set(ts_engine.EXT_LANG) | {".h", ".hpp", ".hh"}
VENDOR_DIRS = vendoring.VENDOR_DIRS

_ERROR_KEYWORDS = ("error", "exception", "panic", "unwrap", "throw")
_DB_IMPORT_KEYWORDS = (
    "import sqlalchemy", "import django.db", "import psycopg",
    "from sqlalchemy", "from django.db", "from psycopg",
)
_FUNC_DECL_RE = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:pub\s+)?"
    r"(?:def|fn|func|function)\s+([A-Za-z_][A-Za-z0-9_]*)"
)
_ORIG_BUILD_GRAPH = dep_graph.build_graph

__all__ = [
    "ANALYZABLE_EXTS",
    "DriftDetector",
    "DriftFinding",
    "DriftReport",
    "VENDOR_DIRS",
    "get_changed_files",
    "main",
    "print_reflect_report",
    "ts_engine",
]


@dataclass
class DriftFinding:
    """A single structural drift, duplication, or architecture finding."""

    severity: str
    category: str
    message: str
    file: str
    line: int = 0
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding into a plain JSON-compatible dictionary."""
        return scoring.finding_to_dict(self)


@dataclass
class DriftReport:
    """Complete structural drift detection report."""

    project_name: str
    files_analyzed: list[str] = field(default_factory=list)
    findings: list[DriftFinding] = field(default_factory=list)
    score: float = 100.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize report into a plain JSON-compatible dictionary."""
        return scoring.report_to_dict(self)


class DriftDetector:
    """Deterministic structural drift detection using AST analysis and import graphs."""

    _sites = staticmethod(drift_clones.distinct_sites)
    _scan_py_defs_and_uses = staticmethod(drift_clones.scan_py_defs_and_uses)
    _collect_private_defs = staticmethod(drift_clones.collect_private_defs)
    _record_tree_uses = staticmethod(drift_clones.record_tree_uses)

    def __init__(self, root: Path):
        self.root = root
        self.findings: list[DriftFinding] = []
        self._functions: list[dict[str, Any]] = []
        self.cfg = _config.load(root)
        self.skips = vendoring.SkipLog()
        self._source_cache: dict[Path, str] = {}
        self._ast_cache: dict[Path, _ast.Module | None] = {}
        self._line_counts: dict[str, int] = {}

    def _read_source_cached(self, filepath: Path, *, strict: bool = False) -> str | None:
        """Read and cache file text once per `DriftDetector` instance."""
        cached = self._source_cache.get(filepath)
        if cached is not None:
            return cached
        try:
            text = (
                filepath.read_text(encoding="utf-8")
                if strict
                else filepath.read_text(encoding="utf-8", errors="replace")
            )
        except (OSError, UnicodeDecodeError) as exc:
            _LOGGER.debug("Skipping unreadable file %s: %s", filepath, exc)
            return None
        self._source_cache[filepath] = text
        return text

    def _parse_py_ast(self, filepath: Path) -> _ast.Module | None:
        """Parse and cache a Python file's `ast.Module` once per `DriftDetector` instance."""
        if filepath in self._ast_cache:
            return self._ast_cache[filepath]
        source = self._read_source_cached(filepath)
        if source is None:
            self._ast_cache[filepath] = None
            return None
        try:
            tree = _ast.parse(source)
        except SyntaxError:
            tree = None
        self._ast_cache[filepath] = tree
        return tree

    def _total_analyzed_lines(self, analyzed: list[str]) -> int:
        """Sum cached line counts for analyzed files, falling back for unreadable ones."""
        missing = [rel for rel in analyzed if rel not in self._line_counts]
        total = sum(self._line_counts.get(rel, 0) for rel in analyzed)
        if missing:
            total += scoring.count_lines(self.root, missing)
        return total

    def analyze_files(self, files: list[Path], *, respect_gitignore: bool = True) -> DriftReport:
        """Analyze candidate files and return a scored DriftReport."""
        report = DriftReport(project_name=self.root.name)
        self.skips = vendoring.SkipLog()

        existing = [f for f in files if f.exists()]
        for filepath in existing:
            ext = filepath.suffix.lower()
            if ext not in ANALYZABLE_EXTS:
                self.skips.record(filepath, f"unsupported {ext or 'no extension'}")

        candidates = [f for f in existing if f.suffix.lower() in ANALYZABLE_EXTS]
        own = vendoring.own_code_files(
            candidates, self.root, self.cfg, self.skips, respect_gitignore=respect_gitignore,
        )
        for filepath in own:
            report.files_analyzed.append(filepath.relative_to(self.root).as_posix())
            self._analyze_file(filepath)

        if not report.files_analyzed:
            report.metadata = dict(scoring.severity_metadata(self.findings), skipped=self.skips.to_dict())
            return report

        self._detect_clones()
        self._detect_architecture(report.files_analyzed)
        self._detect_dead_private_code(report.files_analyzed)

        self.findings = _config.filter_disabled(self.cfg, self.findings)
        report.score = scoring.health_score(
            self.findings,
            self._total_analyzed_lines(report.files_analyzed),
            scoring.DRIFT_POINTS,
        )
        report.findings = self.findings
        report.metadata = dict(
            scoring.severity_metadata(self.findings),
            skipped=self.skips.to_dict(),
        )
        return report

    def _analyze_file(self, filepath: Path) -> None:
        """Run per-file fragmentation, naming, layer, import-ratio, and signature passes."""
        source = self._read_source_cached(filepath, strict=True)
        if source is None:
            return
        ext = filepath.suffix.lower()
        if ext not in ANALYZABLE_EXTS:
            return

        rel_path = filepath.relative_to(self.root).as_posix()
        lines = source.splitlines()
        self._line_counts[rel_path] = len(lines)
        lang = ts_engine.language_for_ext(ext)

        self._check_pattern_fragmentation(lines, rel_path, source=source)
        skip_rest = self._check_naming_drift(source, lines, ext, lang, rel_path)
        if skip_rest:
            return
        if ext == ".py":
            self._check_layer_imports(lines, rel_path)
        self._check_import_ratio(lines, rel_path)
        self._collect_function_signatures(source, lang, rel_path)

    @staticmethod
    def _might_have_fragmentation(source: str | None) -> bool:
        """Fast necessary-condition precheck before scanning lines for mixed error idioms."""
        if source is None:
            return True
        low_src = source.lower()
        return sum(1 for kw in _ERROR_KEYWORDS if low_src.count(kw) > 2) >= 3

    def _check_pattern_fragmentation(
        self,
        lines: list[str],
        rel_path: str,
        *,
        source: str | None = None,
    ) -> None:
        """Flag files mixing three or more conflicting error-handling idioms."""
        if not self._might_have_fragmentation(source):
            return
        error_patterns: defaultdict[str, list[int]] = defaultdict(list)
        for idx, line in enumerate(lines, 1):
            lower = line.lower()
            for kw in _ERROR_KEYWORDS:
                if kw in lower:
                    error_patterns[kw].append(idx)

        styles_present = [(s, locs[0]) for s, locs in error_patterns.items() if len(locs) > 2]
        if len(styles_present) >= 3:
            styles_str = ", ".join(s for s, _ in styles_present)
            first_line = min(loc for _, loc in styles_present)
            self.findings.append(
                DriftFinding(
                    severity="medium",
                    category="pattern_fragmentation",
                    message=f"Mixed error handling styles: {styles_str} — use one consistent pattern",
                    file=rel_path,
                    line=first_line,
                    confidence=0.80,
                )
            )

    def _extract_file_functions(
        self,
        source: str,
        lines: list[str],
        lang: str | None,
    ) -> list[tuple[str, int, str]]:
        """Extract `(name, line, style)` tuples using Tree-sitter or regex fallback."""
        if lang and ts_engine.can_parse(lang):
            return ts_engine.extract_functions(source, lang)
        fallback: list[tuple[str, int, str]] = []
        for idx, line in enumerate(lines, 1):
            match = _FUNC_DECL_RE.match(line.strip())
            if match:
                fallback.append((match.group(1), idx, ts_engine.style_of(match.group(1))))
        return fallback

    def _tally_function_styles(
        self,
        funcs: list[tuple[str, int, str]],
    ) -> list[tuple[str, int, int]]:
        """Return `[(style, count, first_line), ...]` for camelCase, snake_case, and PascalCase."""
        counts = {"camelCase": 0, "snake_case": 0, "PascalCase": 0}
        first_seen = {"camelCase": 0, "snake_case": 0, "PascalCase": 0}
        for _name, line_no, style in funcs:
            if style in counts:
                counts[style] += 1
                if first_seen[style] == 0 or line_no < first_seen[style]:
                    first_seen[style] = line_no
        return [(style, counts[style], first_seen[style]) for style in counts]

    def _check_naming_drift(
        self,
        source: str,
        lines: list[str],
        ext: str,
        lang: str | None,
        rel_path: str,
    ) -> bool:
        """Detect inconsistent function naming; returns True to halt test-file checks."""
        buckets = self._tally_function_styles(self._extract_file_functions(source, lines, lang))
        total = sum(count for _, count, _ in buckets)
        if total < 5:
            return False
        if "test" in rel_path.lower():
            return True

        allowed = ts_engine.allowed_styles(lang) if lang else None
        if allowed is not None:
            canonical = ts_engine.canonical_style(lang)
            offenders = [(n, c, ln) for n, c, ln in buckets if c > 0 and n not in allowed]
            self._emit_naming_offenders(offenders, total, rel_path, f"{ext} convention is {canonical}", 0.85)
        else:
            dominant = max(buckets, key=lambda item: item[1])
            others = [(n, c, ln) for n, c, ln in buckets if c > 0 and n != dominant[0]]
            self._emit_naming_offenders(others, total, rel_path, f"dominant style is {dominant[0]}", 0.75)
        return False

    def _emit_naming_offenders(
        self,
        offenders: list[tuple[str, int, int]],
        total: int,
        rel_path: str,
        expected_desc: str,
        confidence: float,
    ) -> None:
        """Emit naming_drift findings for any non-conforming style exceeding 30%."""
        for style_name, count, first_line in offenders:
            ratio = count / total
            if ratio > 0.30:
                self.findings.append(
                    DriftFinding(
                        severity="low",
                        category="naming_drift",
                        message=f"{count} functions use {style_name} but {expected_desc} ({ratio:.0%})",
                        file=rel_path,
                        line=first_line,
                        confidence=confidence,
                    )
                )

    def _check_layer_imports(self, lines: list[str], rel_path: str) -> None:
        """Flag direct database driver imports inside `api/` or `routes/` packages."""
        parts = set(rel_path.replace("\\", "/").split("/")[:-1])
        if not (parts & {"api", "routes"}):
            return
        for idx, line in enumerate(lines, 1):
            imp_clean = line.strip()
            if not imp_clean.startswith(("import ", "from ")):
                continue
            if any(db_kw in imp_clean for db_kw in _DB_IMPORT_KEYWORDS):
                self.findings.append(
                    DriftFinding(
                        severity="high",
                        category="architecture_violation",
                        message=f"DB import in API layer: {imp_clean[:60]}",
                        file=rel_path,
                        line=idx,
                        confidence=0.90,
                    )
                )

    def _check_import_ratio(self, lines: list[str], rel_path: str) -> None:
        """Flag compact modules with abnormally high unique import density."""
        if len(lines) >= 200 or len(lines) <= 20:
            return
        prefixes = ("import ", "from ", "use ")
        import_patterns = {line.strip() for line in lines if line.strip().startswith(prefixes)}
        if len(import_patterns) <= 20:
            return
        import_ratio = len(import_patterns) / len(lines)
        if import_ratio > 0.3:
            self.findings.append(
                DriftFinding(
                    severity="low",
                    category="import_ratio",
                    message=(
                        f"High import-to-code ratio: {len(import_patterns)} unique imports "
                        f"in {len(lines)} lines ({import_ratio:.0%})"
                    ),
                    file=rel_path,
                    line=1,
                    confidence=0.70,
                )
            )

    def _collect_function_signatures(
        self,
        source: str,
        lang: str | None,
        rel_path: str,
    ) -> None:
        """Accumulate AST function signatures for cross-file clone detection."""
        if not lang:
            return
        cc = self.cfg.get("clone", {})
        sigs = ts_engine.function_signatures(
            source, lang,
            min_lines=cc.get("min_lines", 4),
            min_tokens=cc.get("min_tokens", 12),
        )
        for sig in sigs:
            self._functions.append({**sig, "file": rel_path})

    def _detect_dead_private_code(self, analyzed: list[str]) -> None:
        """Flag repo-wide unreferenced private Python helper functions."""
        dead_defs = drift_clones.find_dead_private_defs(
            self.root, analyzed, self._read_source_cached, self._parse_py_ast, self._ast_cache,
        )
        for name, rel, line in dead_defs:
            self.findings.append(
                DriftFinding(
                    severity="low",
                    category="dead_code",
                    message=f"Private function '{name}' is never referenced anywhere in the project",
                    file=rel,
                    line=line,
                    confidence=0.80,
                )
            )

    def _emit_cycles(self, edges: dict[str, set[str]], scope: set[str] | None) -> None:
        """Emit high-severity findings for circular module import cycles."""
        for comp in dep_graph.find_cycles(edges):
            if scope and not (scope & set(comp)):
                continue
            shown = " → ".join(comp[:4]) + (" → …" if len(comp) > 4 else "")
            self.findings.append(
                DriftFinding(
                    severity="high",
                    category="circular_dependency",
                    message=(
                        f"Circular import cycle across {len(comp)} modules ({shown}) — "
                        "break the cycle; neither module can be understood alone"
                    ),
                    file=comp[0],
                    line=0,
                    confidence=0.95,
                )
            )

    def _emit_coupling(self, edges: dict[str, set[str]], scope: set[str] | None, max_fanout: int) -> None:
        """Emit low-severity findings for modules exceeding internal import fan-out."""
        for mod, deps in sorted(edges.items()):
            if (scope and mod not in scope) or len(deps) <= max_fanout:
                continue
            self.findings.append(
                DriftFinding(
                    severity="low",
                    category="coupling",
                    message=(
                        f"High coupling: '{mod}' imports {len(deps)} internal modules "
                        f"(> {max_fanout}) — consider narrowing its responsibilities"
                    ),
                    file=mod,
                    line=0,
                    confidence=0.75,
                )
            )

    def _emit_layer_violations(
        self,
        edges: dict[str, set[str]],
        layers: list[dict[str, Any]],
        scope: set[str] | None,
    ) -> None:
        """Emit high-severity findings for forbidden cross-layer imports."""
        for src, dst, ls, ld in dep_graph.layer_violations(edges, layers):
            if scope and src not in scope:
                continue
            self.findings.append(
                DriftFinding(
                    severity="high",
                    category="architecture_violation",
                    message=f"Layer violation: {ls} → {ld} ({src} imports {dst}); '{ls}' may not depend on '{ld}'",
                    file=src,
                    line=0,
                    confidence=0.95,
                )
            )

    def _detect_architecture(self, analyzed: list[str]) -> None:
        """Check circular dependencies, coupling fan-out, and configured layer rules."""
        acfg = self.cfg.get("architecture", {})
        layers = acfg.get("layers") or []
        if not acfg.get("detect_cycles", True) and not layers:
            return
        try:
            edges = drift_clones.build_cached_dep_graph(
                self.root, self._read_source_cached, self._parse_py_ast, _ORIG_BUILD_GRAPH,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            _LOGGER.debug("Dependency graph analysis skipped: %s", exc)
            return
        if not edges:
            return

        scope = set(analyzed) if analyzed else None
        if acfg.get("detect_cycles", True):
            self._emit_cycles(edges, scope)
        self._emit_coupling(edges, scope, acfg.get("max_fanout", 12))
        self._emit_layer_violations(edges, layers, scope)

    def _emit_clone(self, sites: list[dict[str, Any]], kind: str) -> None:
        """Record an identical (Type-1) or renamed (Type-2) duplicate-code finding."""
        first = sites[0]
        sev, msg = drift_clones.format_clone_message(sites, kind)
        self.findings.append(
            DriftFinding(
                severity=sev,
                category="duplicate_code",
                message=msg,
                file=first["file"],
                line=first["line"],
                confidence=0.85,
            )
        )

    def _detect_clones(self) -> None:
        """Detect Type-1 identical, Type-2 renamed, and Type-3 near-similar clones."""
        similarity = self.cfg.get("clone", {}).get("similarity", 0.80)
        exact_groups, similar_pairs = drift_clones.find_clone_groups(self._functions, similarity=similarity)
        for kind, sites in exact_groups:
            self._emit_clone(sites, kind)
        for left, right, sim in similar_pairs:
            self.findings.append(
                DriftFinding(
                    severity="info",
                    category="similar_code",
                    message=(
                        f"Function '{left['name']}' is {sim:.0%} similar to "
                        f"'{right['name']}' at {right['file']}:{right['line']} — "
                        "consider extracting shared logic"
                    ),
                    file=left["file"],
                    line=left["line"],
                    confidence=round(sim, 2),
                )
            )


_build_parser = drift_clones.build_drift_parser
_print_text = drift_clones.print_drift_text


def run_json_report(argv: list[str] | tuple[str, ...]) -> dict[str, Any]:
    """Thread-safe in-process JSON report runner (avoids subprocess fork from `ai_repo_cli`)."""
    try:
        args = drift_clones.build_drift_parser().parse_args(list(argv))
    except SystemExit:
        return {}
    raw_target = args.dir_path or args.path or "."
    target = Path(raw_target).resolve()
    if not target.exists():
        return {}
    single_file: Path | None = target if target.is_file() else None
    root = target.parent if single_file is not None else target
    try:
        files, explicit_files = drift_clones.discover_drift_files(
            args, root, single_file, ANALYZABLE_EXTS, quiet=True,
        )
    except SystemExit:
        return {}
    report = DriftDetector(root).analyze_files(files, respect_gitignore=not explicit_files)
    if single_file is not None:
        report.project_name = single_file.name
    return report.to_dict()


def main() -> None:
    """CLI entrypoint for `drift_detector` (`repo-guard drift`)."""
    import state_paths

    state_paths.configure_utf8_stdio()
    args = drift_clones.build_drift_parser().parse_args()
    raw_target = args.dir_path or args.path or "."
    target = Path(raw_target).resolve()
    if not target.exists():
        print(f"Error: {target} does not exist", file=sys.stderr)
        sys.exit(1)

    single_file: Path | None = target if target.is_file() else None
    root = target.parent if single_file is not None else target
    files, explicit_files = drift_clones.discover_drift_files(args, root, single_file, ANALYZABLE_EXTS)

    report = DriftDetector(root).analyze_files(files, respect_gitignore=not explicit_files)
    if single_file is not None:
        report.project_name = single_file.name

    if args.reflect:
        print_reflect_report(report)
    elif args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        drift_clones.print_drift_text(report, args.threshold)

    if report.score < args.threshold:
        sys.exit(1)


if __name__ == "__main__":
    main()
