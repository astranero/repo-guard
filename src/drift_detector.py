#!/usr/bin/env python3
"""
drift-detector — Deterministic structural drift detection.

Analyzes Python/TS/Rust/Go codebases using AST analysis + git history
to detect structural drift: pattern fragmentation, architecture violations,
and mutant duplicates. No LLM needed — deterministic, fast, CI-grade.

Usage:
  drift-detector <path> [--threshold <score>] [--json]
  drift-detector <path> --diff <commit-range>
  drift-detector <path> --files <file1> <file2> ...

Examples:
  drift-detector .                                          # scan entire project
  drift-detector . --threshold 70                           # fail if score < 70
  drift-detector . --diff HEAD~1..HEAD                      # scan changed files only
"""
import argparse
import json
import re
import subprocess
import math
import sys
from pathlib import Path
from dataclasses import dataclass, field
from collections import defaultdict

import ts_engine  # tree-sitter multi-language core + shared style tables (import never raises)
import config as _config
import dep_graph
import scoring
import vendoring

# Extensions worth analyzing: everything the AST engine supports, plus the
# line-based C/C++ headers. Derived rather than hardcoded so adding a language to
# ts_engine.EXT_LANG cannot silently leave drift blind to it.
ANALYZABLE_EXTS = set(ts_engine.EXT_LANG) | {'.h', '.hpp', '.hh'}

# Directories holding code the project did not write, or generated artifacts that
# duplicate it. `single_include` is the giveaway case: nlohmann/json ships an
# amalgamated single-header build of the whole library, which produced 469
# "duplicate function" findings that are real but entirely unactionable.
VENDOR_DIRS = vendoring.VENDOR_DIRS   # single source of truth (see vendoring.py)


@dataclass
class DriftFinding:
    severity: str  # "high", "medium", "low", "info"
    category: str  # "pattern_fragmentation", "architecture_violation", "mutant_duplicate", "naming_drift"
    message: str
    file: str
    line: int = 0
    confidence: float = 0.0

    def to_dict(self) -> dict:
        return {
            "severity": self.severity,
            "category": self.category,
            "message": self.message,
            "file": self.file,
            "line": self.line,
            "confidence": round(self.confidence, 2),
        }


@dataclass
class DriftReport:
    project_name: str
    files_analyzed: list[str] = field(default_factory=list)
    findings: list[DriftFinding] = field(default_factory=list)
    score: float = 100.0
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "project_name": self.project_name,
            "files_analyzed": self.files_analyzed,
            "findings": [f.to_dict() for f in self.findings],
            "score": round(self.score, 1),
            "metadata": self.metadata,
        }


class DriftDetector:
    """Deterministic structural drift detection using AST analysis + git history."""

    def __init__(self, root: Path):
        self.root = root
        self.findings: list[DriftFinding] = []
        # function signatures across all files, for multi-tier clone detection
        self._functions: list[dict] = []
        self.cfg = _config.load(root)

    def analyze_files(self, files: list[Path]) -> DriftReport:
        report = DriftReport(project_name=self.root.name)
        self.skips = vendoring.SkipLog()

        existing = [f for f in files if f.exists()]
        # Principled vendored/generated detection (.gitattributes + generator
        # markers + path heuristics), recording WHY each file was excluded so the
        # caller can report it rather than silently scanning nothing.
        for f in existing:
            ext = f.suffix.lower()
            if ext not in ANALYZABLE_EXTS:
                self.skips.record(f, f"unsupported {ext or 'no extension'}")
        candidates = [f for f in existing if f.suffix.lower() in ANALYZABLE_EXTS]
        own = vendoring.own_code_files(candidates, self.root, self.cfg, self.skips)

        for filepath in own:
            report.files_analyzed.append(str(filepath.relative_to(self.root)))
            self._analyze_file(filepath)

        self._detect_clones()
        self._detect_architecture(report.files_analyzed)
        self._detect_dead_private_code(report.files_analyzed)

        # Health score = defect DENSITY (points per KLOC), not points per file.
        # See scoring.py: the old per-file denominator made the score depend on
        # how source was split across files rather than on its quality.
        report.score = scoring.health_score(
            self.findings,
            scoring.count_lines(self.root, report.files_analyzed),
            scoring.DRIFT_POINTS)
        self.findings = _config.filter_disabled(self.cfg, self.findings)
        report.findings = self.findings
        report.metadata = dict(scoring.severity_metadata(self.findings),
                               # Never let "analyzed nothing" look like "found nothing".
                               skipped=self.skips.to_dict())
        return report

    def _analyze_file(self, filepath: Path) -> None:
        try:
            source = filepath.read_text()
        except Exception:
            return

        rel_path = str(filepath.relative_to(self.root))
        lines = source.splitlines()
        ext = filepath.suffix.lower()

        # Analyze every language the AST engine understands. A hardcoded subset
        # here silently skipped 21 supported extensions — a Ruby project (147
        # .rb files) reported "0 files analyzed" while claiming success.
        if ext not in ANALYZABLE_EXTS:
            return

        # ── Pattern fragmentation: same concern solved conflicting ways ──
        error_patterns = defaultdict(list)
        for i, line in enumerate(lines, 1):
            for kw in ['error', 'exception', 'panic', 'unwrap', 'throw']:
                if kw in line.lower():
                    error_patterns[kw].append(i)

        # Check for mixed error handling styles
        styles_present = [(s, locs[0]) for s, locs in error_patterns.items() if len(locs) > 2]
        if len(styles_present) >= 3:
            styles_str = ", ".join(s for s, _ in styles_present)
            first_line = min(loc for _, loc in styles_present)
            self.findings.append(DriftFinding(
                severity="medium",
                category="pattern_fragmentation",
                message=f"Mixed error handling styles: {styles_str} — use one consistent pattern",
                file=rel_path,
                line=first_line,
                confidence=0.80,
            ))

        # ── Naming drift: detect inconsistent naming conventions ──
        # Prefer real AST symbol extraction (tree-sitter); this catches methods,
        # nested declarators (C/C++), and avoids regex mis-parses. Fall back to
        # regex line-matching when tree-sitter is unavailable or the language is
        # unmapped.
        funcs: list[tuple[str, int, str]] = []  # (name, line, style)
        lang = ts_engine.language_for_ext(ext)
        if lang:
            funcs = ts_engine.extract_functions(source, lang)
        if not funcs:
            for i, line in enumerate(lines, 1):
                stripped = line.strip()
                m = re.match(
                    r'^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:pub\s+)?'
                    r'(?:def|fn|func|function)\s+([A-Za-z_][A-Za-z0-9_]*)',
                    stripped,
                )
                if m:
                    funcs.append((m.group(1), i, ts_engine.style_of(m.group(1))))

        style_counts = {'camelCase': 0, 'snake_case': 0, 'PascalCase': 0}
        style_first = {'camelCase': 0, 'snake_case': 0, 'PascalCase': 0}
        for name, ln, style in funcs:
            if style in style_counts:
                style_counts[style] += 1
                if style_first[style] == 0 or ln < style_first[style]:
                    style_first[style] = ln

        camel_case = style_counts['camelCase']
        snake_case = style_counts['snake_case']
        pascal_case = style_counts['PascalCase']
        first_camel_line = style_first['camelCase']
        first_snake_line = style_first['snake_case']
        first_pascal_line = style_first['PascalCase']

        total = camel_case + snake_case + pascal_case
        buckets = [('camelCase', camel_case, first_camel_line),
                   ('snake_case', snake_case, first_snake_line),
                   ('PascalCase', pascal_case, first_pascal_line)]
        if total >= 5:
            # Test files commonly mix styles (unittest camelCase + pytest snake_case)
            if 'test' in rel_path.lower():
                return

            allowed = ts_engine.allowed_styles(lang) if lang else None
            if allowed is not None:
                # Deterministic: measure deviation from the language's canonical style,
                # not statistical dominance. Correct for polyglot repos (e.g. Rust
                # snake_case is right even if a file happens to hold more camelCase).
                canonical = ts_engine.canonical_style(lang)
                offenders = [(n, c, ln) for n, c, ln in buckets if c > 0 and n not in allowed]
                for name, count, first_line in offenders:
                    ratio = count / total
                    if ratio > 0.30:
                        self.findings.append(DriftFinding(
                            severity="low",
                            category="naming_drift",
                            message=f"{count} functions use {name} but {ext} convention is {canonical} ({ratio:.0%})",
                            file=rel_path,
                            line=first_line,
                            confidence=0.85,
                        ))
            else:
                # Unknown language: fall back to statistical dominance.
                dominant = max(buckets, key=lambda x: x[1])
                others = [(n, c, ln) for n, c, ln in buckets if c > 0 and n != dominant[0]]
                for name, count, first_line in others:
                    ratio = count / total
                    if ratio > 0.30:
                        self.findings.append(DriftFinding(
                            severity="low",
                            category="naming_drift",
                            message=f"{count} functions use {name} but dominant style is {dominant[0]} ({ratio:.0%})",
                            file=rel_path,
                            line=first_line,
                            confidence=0.75,
                        ))

        # ── Architecture violation: forbidden layer imports ──
        if ext == '.py':
            imports = [l for l in lines if l.strip().startswith('import ') or l.strip().startswith('from ')]
            for imp in imports:
                imp_clean = imp.strip()
                # Check for DB imports in API layer. Match on path COMPONENTS,
                # not a '/api/' substring: the substring form silently missed
                # the commonest layout of all — an `api/` directory at the
                # repository root, whose relative path has no leading slash.
                _parts = set(rel_path.replace('\\', '/').split('/')[:-1])
                if _parts & {'api', 'routes'}:
                    if any(db_kw in imp_clean for db_kw in ['import sqlalchemy', 'import django.db', 'import psycopg', 'from sqlalchemy', 'from django.db', 'from psycopg']):
                        self.findings.append(DriftFinding(
                            severity="high",
                            category="architecture_violation",
                            message=f"DB import in API layer: {imp_clean[:60]}",
                            file=rel_path,
                            line=lines.index(imp) + 1,
                            confidence=0.90,
                        ))

        # ── Import-to-code ratio: high value suggests a god-module / dumping ground ──
        import_patterns = set()
        for imp in [l.strip() for l in lines if l.strip().startswith('import ') or l.strip().startswith('from ') or l.strip().startswith('use ')]:
            import_patterns.add(imp)
        if len(import_patterns) > 20 and len(lines) < 200:
            import_ratio = len(import_patterns) / len(lines)
            if import_ratio > 0.3:
                self.findings.append(DriftFinding(
                    severity="low",
                    category="import_ratio",
                    message=f"High import-to-code ratio: {len(import_patterns)} unique imports in {len(lines)} lines ({import_ratio:.0%})",
                    file=rel_path,
                    line=1,
                    confidence=0.70,
                ))

        # ── Accumulate function signatures for cross-file clone detection ──
        lang = ts_engine.language_for_ext(ext)
        if lang:
            cc = self.cfg.get('clone', {})
            for sig in ts_engine.function_signatures(
                    source, lang,
                    min_lines=cc.get('min_lines', 4), min_tokens=cc.get('min_tokens', 12)):
                self._functions.append({**sig, 'file': rel_path})

    def _detect_dead_private_code(self, analyzed: list) -> None:
        """Repo-wide unused private helpers (Python).

        Must be repo-wide, not per-file: Python's `_name` convention is advisory
        and sibling modules import private helpers freely (click's `utils.py`
        exports 7 such names). A per-file check reported all of them as dead —
        a false positive. Only names referenced NOWHERE in the project qualify.
        """
        import ast as _ast
        defined: dict = {}      # name -> (rel_path, line)
        used: set = set()
        for f in self.root.rglob('*.py'):
            if any(p in {'.git', '__pycache__', '.venv', 'venv', 'node_modules',
                         'build', 'dist', '.tox'} for p in f.parts):
                continue
            try:
                tree = _ast.parse(f.read_text(errors='replace'))
            except (SyntaxError, OSError):
                continue
            rel = str(f.relative_to(self.root))
            is_test = 'test' in rel.lower() or 'spec' in rel.lower()
            for node in tree.body:
                if (isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef))
                        and node.name.startswith('_')
                        and not node.name.startswith('__')
                        and not is_test):
                    defined.setdefault(node.name, (rel, node.lineno))
            for node in _ast.walk(tree):
                if isinstance(node, _ast.Name):
                    used.add(node.id)
                elif isinstance(node, _ast.Attribute):
                    used.add(node.attr)
                elif isinstance(node, _ast.ImportFrom):
                    for a in node.names:
                        used.add(a.name)
        scope = set(analyzed) if analyzed else None
        for name, (rel, line) in sorted(defined.items()):
            # A definition counts as a "use" of its own name, so require >1.
            if name in used:
                continue
            if scope and rel not in scope:
                continue
            self.findings.append(DriftFinding(
                severity="low", category="dead_code",
                message=f"Private function '{name}' is never referenced anywhere in the project",
                file=rel, line=line, confidence=0.80))

    def _detect_architecture(self, analyzed: list) -> None:
        """SPEC §2.3: circular dependencies + config-declared layer rules.

        Cycles are the clearest 'hard to reason about' signal — you cannot
        understand one module without the other. Reported as `high`.
        """
        acfg = self.cfg.get('architecture', {})
        layers = acfg.get('layers') or []
        if not acfg.get('detect_cycles', True) and not layers:
            return
        try:
            edges, _files = dep_graph.build_graph(self.root)
        except Exception:
            return
        if not edges:
            return

        # When scoped to a diff/file subset, only report issues touching those files.
        scope = set(analyzed) if analyzed else None

        if acfg.get('detect_cycles', True):
            for comp in dep_graph.find_cycles(edges):
                if scope and not (scope & set(comp)):
                    continue
                shown = " → ".join(comp[:4]) + (" → …" if len(comp) > 4 else "")
                self.findings.append(DriftFinding(
                    severity="high", category="circular_dependency",
                    message=(f"Circular import cycle across {len(comp)} modules "
                             f"({shown}) — break the cycle; neither module can be "
                             f"understood alone"),
                    file=comp[0], line=0, confidence=0.95))

        # Coupling: high fan-out (CBO) means a module reaches into many others,
        # so it cannot be understood — or changed — in isolation.
        max_fanout = acfg.get('max_fanout', 12)
        for mod, deps in sorted(edges.items()):
            if scope and mod not in scope:
                continue
            if len(deps) > max_fanout:
                self.findings.append(DriftFinding(
                    severity="low", category="coupling",
                    message=(f"High coupling: '{mod}' imports {len(deps)} internal "
                             f"modules (> {max_fanout}) — consider narrowing its "
                             f"responsibilities"),
                    file=mod, line=0, confidence=0.75))

        for src, dst, ls, ld in dep_graph.layer_violations(edges, layers):
            if scope and src not in scope:
                continue
            self.findings.append(DriftFinding(
                severity="high", category="architecture_violation",
                message=(f"Layer violation: {ls} → {ld} ({src} imports {dst}); "
                         f"'{ls}' may not depend on '{ld}'"),
                file=src, line=0, confidence=0.95))

    @staticmethod
    def _sites(group: list) -> list:
        """Distinct (file, line) occurrences, deterministic order."""
        seen = {}
        for f in group:
            seen.setdefault((f['file'], f['line']), f)
        return [seen[k] for k in sorted(seen)]

    def _emit_clone(self, sites: list, kind: str) -> None:
        first = sites[0]
        others = ", ".join(f"{s['file']}:{s['line']}" for s in sites[1:][:4])
        n = len(sites)
        if kind == 'identical':
            # Name every member. A clone group often spans DIFFERENT names —
            # Alamofire's performDataRequest / performDataStreamRequest /
            # performWebSocketRequest have byte-identical bodies — and naming
            # only the first read as "three functions called performDataRequest",
            # which sent a reader looking for something that does not exist.
            names = sorted({s['name'] for s in sites})
            shown = ", ".join(f"'{x}'" for x in names[:4])
            if len(names) > 4:
                shown += f", +{len(names) - 4} more"
            subject = (f"{n} functions share an identical body ({first['length']} lines): {shown}"
                       if len(names) > 1
                       else f"Duplicated function '{first['name']}' ({first['length']} lines) — {n} identical copies")
            msg = f"{subject}; at {others}"
            sev = "medium" if n > 2 else "low"
        else:  # renamed
            msg = f"Function '{first['name']}' is structurally identical to {n - 1} other(s) (renamed copy) — refactor to share; see {others}"
            sev = "low"
        self.findings.append(DriftFinding(
            severity=sev, category="duplicate_code", message=msg,
            file=first['file'], line=first['line'], confidence=0.85))

    def _detect_clones(self) -> None:
        """Detect duplicated / similar functions across the repo in 3 tiers:
        identical (Type-1), structurally identical / renamed (Type-2), and
        near-similar suggestions (Type-3, Jaccard >= configured threshold)."""
        funcs = self._functions
        if len(funcs) < 2:
            return
        flagged = set()

        def key(f):
            return (f['file'], f['line'])

        # Tier 1 — identical normalized body (Type-1)
        by_raw = defaultdict(list)
        for f in funcs:
            by_raw[f['raw']].append(f)
        for group in by_raw.values():
            sites = self._sites(group)
            if len(sites) >= 2:
                self._emit_clone(sites, 'identical')
                flagged.update(key(s) for s in sites)

        # Tier 2 — same structure but >= 2 DISTINCT bodies = renamed clone (Type-2).
        # Requiring multiple distinct raw hashes avoids re-reporting a pure Type-1
        # cluster, and catches renamed copies even when one variant also has an
        # exact twin already flagged above.
        by_struct = defaultdict(list)
        for f in funcs:
            by_struct[f['struct']].append(f)
        for group in by_struct.values():
            sites = self._sites(group)
            distinct_raw = {f['raw'] for f in sites}
            if len(sites) >= 2 and len(distinct_raw) >= 2:
                self._emit_clone(sites, 'renamed')
                flagged.update(key(s) for s in sites)

        # Tier 3 — near-similar → improvement SUGGESTION (info; does not lower score)
        similarity = self.cfg.get('clone', {}).get('similarity', 0.80)
        remaining = [f for f in funcs if key(f) not in flagged]
        buckets = defaultdict(list)
        for f in remaining:
            buckets[round(f['length'] / 5)].append(f)  # compare only similar-sized
        comparisons, CAP = 0, 20000
        for group in buckets.values():
            for i in range(len(group)):
                a = group[i]
                if key(a) in flagged:
                    continue
                for j in range(i + 1, len(group)):
                    if comparisons >= CAP:
                        break
                    comparisons += 1
                    b = group[j]
                    if key(b) in flagged:
                        continue
                    sim = ts_engine.jaccard(a['shingles'], b['shingles'])
                    if sim >= similarity:
                        self.findings.append(DriftFinding(
                            severity="info", category="similar_code",
                            message=(f"Function '{a['name']}' is {sim:.0%} similar to "
                                     f"'{b['name']}' at {b['file']}:{b['line']} — consider "
                                     f"extracting shared logic"),
                            file=a['file'], line=a['line'], confidence=round(sim, 2)))
                        flagged.add(key(a))
                        flagged.add(key(b))
                        break


def get_changed_files(root: Path, diff_range: str) -> list[Path]:
    try:
        result = subprocess.run(
            ['git', 'diff', '--name-only', diff_range],
            capture_output=True, text=True, cwd=root, timeout=10
        )
        files = []
        for line in result.stdout.strip().splitlines():
            if line:
                filepath = root / line
                if filepath.exists():
                    files.append(filepath)
        return files
    except Exception:
        return []


def main():
    parser = argparse.ArgumentParser(
        description="Detect structural code drift — pattern fragmentation, architecture violations, naming drift"
    )
    parser.add_argument("path", help="Path to project root")
    parser.add_argument("--threshold", "-t", type=float, default=70.0,
                        help="Minimum score to pass (default: 70)")
    parser.add_argument("--diff", "-d", default=None,
                        help="Git diff range to analyze (e.g., HEAD~1..HEAD)")
    parser.add_argument("--files", "-f", nargs="+", default=None,
                        help="Specific files to analyze")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--reflect", action="store_true", help="Condensed machine-readable output for AI feedback loops")

    args = parser.parse_args()

    root = Path(args.path).resolve()
    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    # Determine files
    if args.diff:
        files = get_changed_files(root, args.diff)
        if not files:
            print(f"Error: no changed files in diff '{args.diff}'", file=sys.stderr)
            sys.exit(1)
    elif args.files:
        files = [root / f for f in args.files]
    else:
        # Scan every analyzable language. This list was previously hardcoded and
        # out of sync with ANALYZABLE_EXTS, so discovery dropped Ruby/PHP/C#/etc
        # before the per-file filter ever saw them: a Ruby project reported
        # "0 files analyzed" and a perfect score. Derived from one source now.
        # Only prune what would be pathologically slow to walk. Vendored and
        # generated files are deliberately LEFT IN so `analyze_files` classifies
        # them and records the exclusion — a file dropped here would be invisible
        # in the skip report, recreating the silent-skip problem one layer up.
        exclude_dirs = {'.git', '__pycache__', '.venv', 'venv', '.tox',
                        'node_modules', 'site-packages'}
        files = [f for f in root.rglob("*.*")
                 if f.suffix in ANALYZABLE_EXTS
                 and not any(part in exclude_dirs for part in f.parts)]

    detector = DriftDetector(root)
    report = detector.analyze_files(files)

    if args.reflect:
        from collections import OrderedDict
        grouped = OrderedDict()
        for f in report.findings:
            key = (f.category, f.message)
            if key not in grouped:
                grouped[key] = {"severity": f.severity, "locs": []}
            loc = f"{f.file}:{f.line}" if f.line else f.file
            grouped[key]["locs"].append(loc)

        if grouped:
            for (cat, msg), info in grouped.items():
                locs = info["locs"]
                joined = ", ".join(locs[:5])
                if len(locs) > 5:
                    joined += f" ... +{len(locs) - 5} more"
                print(f"  [{cat}] {msg} ({len(locs)}x)")
                print(f"    → {joined}")
            print(f"---")
            print(f"Code Health: {report.score:.1f}/100")
            print(f"Issues: {report.metadata.get('total_findings', 0)}")
        else:
            print(f"  Clean: 0 issues")

        if report.score < args.threshold:
            sys.exit(1)
        return

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"\n{'='*60}")
        print(f"  CODE HEALTH — {report.project_name}")
        print(f"{'='*60}")
        print(f"  Health: {report.score:.1f}/100  (threshold: {args.threshold})")
        print(f"  Files: {len(report.files_analyzed)}")
        print(f"  Findings: {report.metadata.get('total_findings', 0)}")
        _sk = report.metadata.get('skipped', {})
        if _sk.get('total'):
            bits = ", ".join(f"{k}: {v}" for k, v in _sk.get('by_reason', {}).items())
            print(f"  Skipped:  {_sk['total']} file(s) — {bits}")
        if report.metadata.get('high_severity', 0) > 0:
            print(f"    ⚠ High: {report.metadata['high_severity']}")
        if report.metadata.get('medium_severity', 0) > 0:
            print(f"    ⚠ Medium: {report.metadata['medium_severity']}")
        if report.metadata.get('low_severity', 0) > 0:
            print(f"    ⚠ Low: {report.metadata['low_severity']}")
        print(f"{'='*60}")

        if report.findings:
            print("\nFindings:\n")
            for f in sorted(report.findings, key=lambda x: -x.confidence):
                icon = "🔴" if f.severity == "high" else "🟡" if f.severity == "medium" else "🟢"
                loc = f"{f.file}:{f.line}" if f.line else f.file
                print(f"  {icon} [{f.category}] {f.message}")
                print(f"     → {loc}")
        else:
            print("\n  No drift detected. Clean structure!\n")

        print(f"\n  {'✅ PASS' if report.score >= args.threshold else '❌ FAIL'} "
              f"(score {report.score:.1f} {'>=' if report.score >= args.threshold else '<'} {args.threshold})\n")

    if report.score < args.threshold:
        sys.exit(1)


if __name__ == "__main__":
    main()
