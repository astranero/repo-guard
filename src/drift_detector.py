#!/usr/bin/env python3
"""
drift_detector — Deterministic structural drift detection.

Analyzes Python/TS/Rust/Go and 35+ languages via Tree-sitter ASTs to detect
pattern fragmentation, architecture violations, circular dependencies,
dead private helpers, naming drift, and multi-tier code clones.
"""
from __future__ import annotations

import argparse
import ast as _ast
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import config as _config
import dep_graph
import gitignore_filter
import scoring
import ts_engine
import vendoring
from slop_models import get_changed_files, print_reflect_report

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
_DEAD_CODE_EXCLUDE = {
    ".git", "__pycache__", ".venv", "venv", "node_modules", "build", "dist", ".tox",
}
_DISCOVER_EXCLUDE = {
    ".git", "__pycache__", ".venv", "venv", ".tox", "node_modules", "site-packages",
}
_SEV_ICONS = {"high": "🔴", "medium": "🟡"}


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

    def __init__(self, root: Path):
        self.root = root
        self.findings: list[DriftFinding] = []
        self._functions: list[dict[str, Any]] = []
        self.cfg = _config.load(root)
        self.skips = vendoring.SkipLog()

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
            report.files_analyzed.append(str(filepath.relative_to(self.root)))
            self._analyze_file(filepath)

        self._detect_clones()
        self._detect_architecture(report.files_analyzed)
        self._detect_dead_private_code(report.files_analyzed)

        self.findings = _config.filter_disabled(self.cfg, self.findings)
        report.score = scoring.health_score(
            self.findings,
            scoring.count_lines(self.root, report.files_analyzed),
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
        try:
            source = filepath.read_text()
        except Exception:
            return
        ext = filepath.suffix.lower()
        if ext not in ANALYZABLE_EXTS:
            return

        rel_path = str(filepath.relative_to(self.root))
        lines = source.splitlines()
        lang = ts_engine.language_for_ext(ext)

        self._check_pattern_fragmentation(lines, rel_path)
        skip_rest = self._check_naming_drift(source, lines, ext, lang, rel_path)
        if skip_rest:
            return
        if ext == ".py":
            self._check_layer_imports(lines, rel_path)
        self._check_import_ratio(lines, rel_path)
        self._collect_function_signatures(source, lang, rel_path)

    def _check_pattern_fragmentation(self, lines: list[str], rel_path: str) -> None:
        """Flag files mixing three or more conflicting error-handling idioms."""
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
        prefixes = ("import ", "from ", "use ")
        import_patterns = {line.strip() for line in lines if line.strip().startswith(prefixes)}
        if len(import_patterns) <= 20 or len(lines) >= 200:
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

    @staticmethod
    def _record_tree_uses(tree: _ast.AST, used: set[str]) -> None:
        """Collect all referenced identifier, attribute, and imported names in `tree`."""
        for node in _ast.walk(tree):
            if isinstance(node, _ast.Name):
                used.add(node.id)
            elif isinstance(node, _ast.Attribute):
                used.add(node.attr)
            elif isinstance(node, _ast.ImportFrom):
                used.update(alias.name for alias in node.names)

    @classmethod
    def _scan_py_defs_and_uses(
        cls,
        filepath: Path,
        root: Path,
        defined: dict[str, tuple[str, int]],
        used: set[str],
    ) -> None:
        """Parse one Python file and record module-level private defs and referenced names."""
        try:
            tree = _ast.parse(filepath.read_text(errors="replace"))
        except (SyntaxError, OSError):
            return
        rel = str(filepath.relative_to(root))
        if "test" not in rel.lower() and "spec" not in rel.lower():
            for node in tree.body:
                if (
                    isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef))
                    and node.name.startswith("_")
                    and not node.name.startswith("__")
                ):
                    defined.setdefault(node.name, (rel, node.lineno))
        cls._record_tree_uses(tree, used)

    def _detect_dead_private_code(self, analyzed: list[str]) -> None:
        """Flag repo-wide unreferenced private Python helper functions."""
        defined: dict[str, tuple[str, int]] = {}
        used: set[str] = set()
        py_files = gitignore_filter.walk_files(
            self.root,
            extensions={".py"},
            exclude_dirs=_DEAD_CODE_EXCLUDE,
            respect_gitignore=True,
        )
        for filepath in py_files:
            self._scan_py_defs_and_uses(filepath, self.root, defined, used)

        scope = set(analyzed) if analyzed else None
        for name, (rel, line) in sorted(defined.items()):
            if name in used or (scope and rel not in scope):
                continue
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
            edges, _files = dep_graph.build_graph(self.root)
        except Exception:
            return
        if not edges:
            return

        scope = set(analyzed) if analyzed else None
        if acfg.get("detect_cycles", True):
            self._emit_cycles(edges, scope)
        self._emit_coupling(edges, scope, acfg.get("max_fanout", 12))
        self._emit_layer_violations(edges, layers, scope)

    @staticmethod
    def _sites(group: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Return distinct `(file, line)` occurrences in deterministic order."""
        seen: dict[tuple[str, int], dict[str, Any]] = {}
        for fn in group:
            seen.setdefault((fn["file"], fn["line"]), fn)
        return [seen[k] for k in sorted(seen)]

    def _emit_clone(self, sites: list[dict[str, Any]], kind: str) -> None:
        """Record an identical (Type-1) or renamed (Type-2) duplicate-code finding."""
        first = sites[0]
        others = ", ".join(f"{s['file']}:{s['line']}" for s in sites[1:][:4])
        n = len(sites)
        if kind == "identical":
            names = sorted({s["name"] for s in sites})
            shown = ", ".join(f"'{x}'" for x in names[:4])
            if len(names) > 4:
                shown += f", +{len(names) - 4} more"
            subject = (
                f"{n} functions share an identical body ({first['length']} lines): {shown}"
                if len(names) > 1
                else f"Duplicated function '{first['name']}' ({first['length']} lines) — {n} identical copies"
            )
            msg = f"{subject}; at {others}"
            sev = "medium" if n > 2 else "low"
        else:
            msg = (
                f"Function '{first['name']}' is structurally identical to {n - 1} other(s) "
                f"(renamed copy) — refactor to share; see {others}"
            )
            sev = "low"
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

    def _detect_exact_and_renamed_clones(self) -> set[tuple[str, int]]:
        """Detect Type-1 identical and Type-2 renamed clones; return flagged site keys."""
        flagged: set[tuple[str, int]] = set()
        by_raw: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
        by_struct: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
        for fn in self._functions:
            by_raw[fn["raw"]].append(fn)
            by_struct[fn["struct"]].append(fn)

        for group in by_raw.values():
            sites = self._sites(group)
            if len(sites) >= 2:
                self._emit_clone(sites, "identical")
                flagged.update((s["file"], s["line"]) for s in sites)

        for group in by_struct.values():
            sites = self._sites(group)
            if len(sites) >= 2 and len({s["raw"] for s in sites}) >= 2:
                self._emit_clone(sites, "renamed")
                flagged.update((s["file"], s["line"]) for s in sites)
        return flagged

    def _scan_similarity_bucket(
        self,
        group: list[dict[str, Any]],
        flagged: set[tuple[str, int]],
        threshold: float,
        budget: list[int],
    ) -> None:
        """Pairwise Jaccard similarity check inside one size-bucketed function group."""
        for i, left in enumerate(group):
            left_key = (left["file"], left["line"])
            if left_key in flagged:
                continue
            for right in group[i + 1:]:
                if budget[0] <= 0:
                    return
                budget[0] -= 1
                right_key = (right["file"], right["line"])
                if right_key in flagged:
                    continue
                sim = ts_engine.jaccard(left["shingles"], right["shingles"])
                if sim >= threshold:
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
                    flagged.add(left_key)
                    flagged.add(right_key)
                    break

    def _detect_clones(self) -> None:
        """Detect Type-1 identical, Type-2 renamed, and Type-3 near-similar clones."""
        if len(self._functions) < 2:
            return
        flagged = self._detect_exact_and_renamed_clones()
        similarity = self.cfg.get("clone", {}).get("similarity", 0.80)
        buckets: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
        for fn in self._functions:
            if (fn["file"], fn["line"]) not in flagged:
                buckets[round(fn["length"] / 5)].append(fn)
        budget = [20000]
        for group in buckets.values():
            self._scan_similarity_bucket(group, flagged, similarity, budget)


def _build_parser() -> argparse.ArgumentParser:
    """Create the argument parser supporting flags before or after positional path."""
    parser = argparse.ArgumentParser(
        description="Detect structural code drift — fragmentation, architecture, clones"
    )
    parser.add_argument("path", nargs="?", default=None, help="Project root or single file (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--threshold", "-t", type=float, default=70.0, help="Minimum score (default: 70)")
    parser.add_argument("--diff", "-d", default=None, help="Git diff range to analyze")
    parser.add_argument("--files", "-f", nargs="+", default=None, help="Specific files to analyze")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--reflect", action="store_true", help="Condensed output for AI loops")
    return parser


def _discover_drift_files(
    args: argparse.Namespace,
    root: Path,
    single_file: Path | None,
) -> tuple[list[Path], bool]:
    """Return `(files, explicit_files)` for drift analysis."""
    if args.diff:
        files = get_changed_files(root, args.diff)
        if not files:
            print(f"Error: no changed files in diff '{args.diff}'", file=sys.stderr)
            sys.exit(1)
        return files, False
    if args.files:
        return [root / f for f in args.files], True
    if single_file is not None:
        return [single_file], True
    files = gitignore_filter.walk_files(
        root, extensions=ANALYZABLE_EXTS, exclude_dirs=_DISCOVER_EXCLUDE, respect_gitignore=True,
    )
    return files, False


def _print_text(report: DriftReport, threshold: float) -> None:
    """Print human-readable terminal drift report."""
    print(f"\n{'=' * 60}")
    print(f"  CODE HEALTH — {report.project_name}")
    print(f"{'=' * 60}")
    print(f"  Health: {report.score:.1f}/100  (threshold: {threshold})")
    print(f"  Files: {len(report.files_analyzed)}")
    print(f"  Findings: {report.metadata.get('total_findings', 0)}")
    skipped = report.metadata.get("skipped", {})
    if skipped.get("total"):
        bits = ", ".join(f"{k}: {v}" for k, v in skipped.get("by_reason", {}).items())
        print(f"  Skipped:  {skipped['total']} file(s) — {bits}")
    for key, label in (("high_severity", "High"), ("medium_severity", "Medium"), ("low_severity", "Low")):
        if report.metadata.get(key, 0) > 0:
            print(f"    ⚠ {label}: {report.metadata[key]}")
    print(f"{'=' * 60}")

    if report.findings:
        print("\nFindings:\n")
        for finding in sorted(report.findings, key=lambda x: -x.confidence):
            icon = _SEV_ICONS.get(finding.severity, "🟢")
            loc = f"{finding.file}:{finding.line}" if finding.line else finding.file
            print(f"  {icon} [{finding.category}] {finding.message}")
            print(f"     → {loc}")
    else:
        print("\n  No drift detected. Clean structure!\n")

    passed = report.score >= threshold
    op = ">=" if passed else "<"
    print(f"\n  {'✅ PASS' if passed else '❌ FAIL'} (score {report.score:.1f} {op} {threshold})\n")


def main() -> None:
    """CLI entrypoint for `drift_detector` (`repo-guard drift`)."""
    args = _build_parser().parse_args()
    raw_target = args.dir_path or args.path or "."
    target = Path(raw_target).resolve()
    if not target.exists():
        print(f"Error: {target} does not exist", file=sys.stderr)
        sys.exit(1)

    single_file: Path | None = target if target.is_file() else None
    root = target.parent if single_file is not None else target
    files, explicit_files = _discover_drift_files(args, root, single_file)

    report = DriftDetector(root).analyze_files(files, respect_gitignore=not explicit_files)
    if single_file is not None:
        report.project_name = single_file.name

    if args.reflect:
        print_reflect_report(report)
    elif args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        _print_text(report, args.threshold)

    if report.score < args.threshold:
        sys.exit(1)


if __name__ == "__main__":
    main()
