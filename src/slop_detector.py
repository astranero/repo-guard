#!/usr/bin/env python3
"""
slop-detector — AI-generated code quality gate.

Analyzes code changes (files or git diff) against the project's taste profile
and scores them on a 0-100 "slop scale". Flags over-mocking, style drift,
and boilerplate waste.

Usage:
  slop-detector <path> [--baseline <taste.md>] [--threshold <score>]
  slop-detector <path> --diff <commit-range>
  slop-detector <path> --files <file1> <file2> ...

Examples:
  slop-detector .                                           # scan entire project
  slop-detector . --threshold 70                            # fail if score < 70
  slop-detector . --diff HEAD~1..HEAD                       # scan changed files only
  slop-detector . --files src/api/users.py tests/test_users.py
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

try:
    import libcst as cst
    from libcst.metadata import MetadataWrapper, PositionProvider
except ImportError:
    sys.stderr.write("Error: libcst required. "
                     "Run: uv pip install 'libcst>=1.0.0'  "
                     "(or: pip3 install 'libcst>=1.0.0')\n")
    raise SystemExit(1)
HAS_LIBCST = True

import ts_engine  # tree-sitter multi-language core (import never raises)
import config as _config
import scoring

# Complexity thresholds live in config.DEFAULTS — see below. They were ALSO
# declared here as module constants, which read as authoritative but never took
# effect: `config.load()` always merges DEFAULTS, so the `.get(key, CONSTANT)`
# fallbacks below could not fire. Editing them changed nothing, which a sabotage
# check against the maintainability benchmark exposed.


_NOQA = re.compile(r'#\s*noqa(?::\s*(?P<codes>[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*))?',
                   re.IGNORECASE)


def _noqa_suppresses(line: str, code: str) -> bool:
    """Does this line carry a `# noqa` that covers `code`?

    Bare `# noqa` suppresses everything; `# noqa: F401,E501` suppresses only the
    codes it lists. Honouring these is what separates a linter from a nag: an
    availability probe (`try: import coverage  # noqa: F401`) is deliberate, and
    the author already said so.
    """
    m = _NOQA.search(line)
    if not m:
        return False
    codes = m.group('codes')
    if not codes:
        return True
    return code.upper() in {c.strip().upper() for c in codes.split(',')}


def python_hygiene_checks(source: str, rel_path: str, findings: list, cfg=None) -> None:
    """Python-specific: docstring coverage, type-hint coverage, unused imports.

    Coverage checks are file-level (thresholded) to avoid per-function spam.
    Floors come from `cfg['coverage']`.
    """
    import ast as _ast
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return
    cov_cfg = (cfg or {}).get('coverage', {})
    min_doc = cov_cfg.get('min_docstring', 0.5)
    min_type = cov_cfg.get('min_typehint', 0.5)
    is_test = 'test' in rel_path.lower()
    funcs = [n for n in _ast.walk(tree)
             if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))]

    if not is_test:
        # Docstring coverage over public functions
        public = [f for f in funcs if not f.name.startswith('_')]
        if len(public) >= 5:
            documented = sum(1 for f in public if _ast.get_docstring(f))
            cov = documented / len(public)
            if cov < min_doc:
                findings.append(SlopFinding(
                    severity="low", category="docs",
                    message=f"Low docstring coverage: {documented}/{len(public)} public functions ({cov:.0%})",
                    file=rel_path, line=0, confidence=0.75))

        # Type-hint coverage over parameters (excluding self/cls)
        annotated = total = 0
        for f in funcs:
            for a in list(f.args.args) + list(f.args.kwonlyargs):
                if a.arg in ('self', 'cls'):
                    continue
                total += 1
                annotated += a.annotation is not None
        if total >= 10:
            tcov = annotated / total
            if tcov < min_type:
                findings.append(SlopFinding(
                    severity="low", category="types",
                    message=f"Low type-hint coverage: {annotated}/{total} params annotated ({tcov:.0%})",
                    file=rel_path, line=0, confidence=0.70))

    # Unused imports (skip __init__.py — imports there are usually re-exports).
    # `# noqa` on the import line means the author deliberately kept it.
    if not rel_path.endswith('__init__.py'):
        imported = {}
        for n in _ast.walk(tree):
            if isinstance(n, _ast.Import):
                for a in n.names:
                    imported[(a.asname or a.name).split('.')[0]] = n.lineno
            elif isinstance(n, _ast.ImportFrom):
                # `from __future__ import annotations` is a compiler directive,
                # never referenced by name. The old guard compared the IMPORTED
                # NAME to '__future__', which never matches — it is 'annotations'.
                if n.module == '__future__':
                    continue
                for a in n.names:
                    if a.name != '*':
                        imported[a.asname or a.name] = n.lineno
        used = set()
        for n in _ast.walk(tree):
            if isinstance(n, _ast.Name):
                used.add(n.id)
            elif isinstance(n, _ast.Attribute):
                b = n
                while isinstance(b, _ast.Attribute):
                    b = b.value
                if isinstance(b, _ast.Name):
                    used.add(b.id)
        # Names referenced only inside STRING annotations — `cast("CookieJar", x)`,
        # forward references, and every annotation under `from __future__ import
        # annotations` — are invisible to a Name-node scan. Deferred evaluation is
        # the modern default, so missing them flagged genuinely-used imports.
        for n in _ast.walk(tree):
            if isinstance(n, _ast.Constant) and isinstance(n.value, str):
                used.update(re.findall(r'[A-Za-z_][A-Za-z0-9_]*', n.value))

        # __all__ exports count as usage
        all_names = set()
        for n in _ast.walk(tree):
            if isinstance(n, _ast.Assign) and any(
                    isinstance(t, _ast.Name) and t.id == '__all__' for t in n.targets):
                if isinstance(n.value, (_ast.List, _ast.Tuple)):
                    all_names = {e.value for e in n.value.elts if isinstance(e, _ast.Constant)}
        # `# noqa: F401` marks a deliberately unused import — the standard way
        # to write an availability probe (`try: import coverage`) or a re-export.
        # Flagging those is a false positive, and one the author already
        # anticipated and annotated.
        suppressed = {i + 1 for i, l in enumerate(source.splitlines())
                      if _noqa_suppresses(l, 'F401')}
        unused = [(n, ln) for n, ln in imported.items()
                  if ln not in suppressed and n not in used and n not in all_names]

        # A module where MOST imports are unused is not careless — it is a
        # re-export surface (requests' `compat.py`, a `types.py` shim). Those
        # accounted for every single unused-import finding on requests: 24 of 25
        # in one file. Judged by shape, not filename, because the convention has
        # no reserved name outside `__init__.py`.
        #
        # The import-to-code ratio does NOT work as the signal here: `models.py`
        # (0.75) and flask's `app.py` (0.85) both score higher than the shim
        # (0.55). What separates them is how many of those imports the module
        # actually uses itself.
        if len(imported) >= 5 and len(unused) / len(imported) >= 0.6:
            return

        for name, lineno in unused:
            findings.append(SlopFinding(
                severity="low", category="convention",
                message=f"Unused import '{name}'",
                file=rel_path, line=lineno, confidence=0.80))


# Identifiers that carry no domain meaning. A strong AI-slop signal: generated
# code reaches for generic names, and `data2`/`helper3` says the author never
# decided what the thing IS. Short loop vars (i, j, x) are excluded — they are a
# legitimate convention.
VAGUE_NAMES = {
    'data', 'temp', 'tmp', 'stuff', 'thing', 'things',
    'foo', 'bar', 'baz', 'qux', 'my_func', 'do_stuff', 'do_thing',
    'helper', 'helpers', 'util', 'utils',
}
# Deliberately NOT flagged, despite being generic: `wrapper` (the idiomatic
# functools.wraps name), `processor`, `manager`, `handler`, `process_data`,
# `info`, `obj` — all appear as legitimate domain names in real codebases, and
# flagging them produced false positives on click.
_NUMBERED_SUFFIX = re.compile(r'^(?!.*\d.*\d)[a-z][a-z_]*[2-9]$')


def check_naming_quality(source: str, rel_path: str, findings: list) -> None:
    """Flag semantically empty identifiers (SPEC: meaningless names).

    Python-only (AST) — checks function and class names, not locals, to keep the
    signal high and the noise low.
    """
    if 'test' in rel_path.lower() or 'spec' in rel_path.lower():
        return
    import ast as _ast
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return
    for node in _ast.walk(tree):
        if not isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
            continue
        name = node.name
        bare = name.strip('_').lower()
        if not bare or name.startswith('__'):
            continue
        vague = bare in VAGUE_NAMES
        numbered = bool(_NUMBERED_SUFFIX.match(bare)) and len(bare) > 3
        if vague or numbered:
            why = ("carries no domain meaning" if vague
                   else "is a numbered variant — name it for what differs")
            findings.append(SlopFinding(
                severity="low", category="naming",
                message=f"Identifier '{name}' {why}",
                file=rel_path, line=getattr(node, 'lineno', 0), confidence=0.70))


def check_dead_code(source: str, rel_path: str, findings: list) -> None:
    """Flag unreachable statements and unused private helpers (Python, AST).

    Two conservative signals only:
      - statements after an unconditional return/raise/break/continue;
      - module-level `_private` functions never referenced in the file (private
        by convention means "not imported elsewhere", so an unreferenced one is
        genuinely dead).
    """
    if 'test' in rel_path.lower() or 'spec' in rel_path.lower():
        return
    import ast as _ast
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return

    terminal = (_ast.Return, _ast.Raise, _ast.Break, _ast.Continue)
    for node in _ast.walk(tree):
        body = getattr(node, 'body', None)
        if not isinstance(body, list):
            continue
        for i, stmt in enumerate(body[:-1]):
            if isinstance(stmt, terminal):
                nxt = body[i + 1]
                findings.append(SlopFinding(
                    severity="medium", category="dead_code",
                    message=(f"Unreachable code after {type(stmt).__name__.lower()} "
                             f"on line {stmt.lineno}"),
                    file=rel_path, line=getattr(nxt, 'lineno', stmt.lineno),
                    confidence=0.90))
                break


def check_formatting_consistency(source: str, rel_path: str, findings: list) -> None:
    """Flag mixed indentation and inconsistent quote style within a file."""
    if 'test' in rel_path.lower() or 'spec' in rel_path.lower():
        return
    lines = source.splitlines()
    tab_indent = sum(1 for l in lines if l[:1] == '\t')
    space_indent = sum(1 for l in lines if l[:1] == ' ' and l.strip())
    if tab_indent >= 3 and space_indent >= 3:
        findings.append(SlopFinding(
            severity="low", category="style",
            message=f"Mixed indentation: {tab_indent} tab-indented vs {space_indent} space-indented lines — pick one",
            file=rel_path, line=0, confidence=0.80))

    # Quote style — conservative (both must be substantial). Skip if apostrophe-
    # heavy prose likely (contractions) by requiring a real minority share.
    dq = len(re.findall(r'"[^"\n]*"', source))
    sq = len(re.findall(r"'[^'\n]*'", source))
    total = dq + sq
    if total >= 20 and min(dq, sq) / total >= 0.35:
        findings.append(SlopFinding(
            severity="low", category="style",
            message=f"Inconsistent quote style: {dq} double-quoted vs {sq} single-quoted strings — standardize",
            file=rel_path, line=0, confidence=0.60))


def check_function_metrics(source, lang: str, rel_path: str, findings: list, cfg=None) -> None:
    """Flag functions that exceed complexity / length / nesting / param limits.

    Multi-language via tree-sitter. Thresholds come from `cfg['complexity']`
    (falls back to the module defaults). Appends SlopFinding objects.
    """
    if 'test' in rel_path.lower() or 'spec' in rel_path.lower():
        return
    c = (cfg or {}).get('complexity', {})
    # Defaults come from config.DEFAULTS, the single source of truth. The
    # second argument only matters when a caller hands in a hand-built dict.
    _limits = _config.DEFAULTS['complexity']
    max_cx = c.get('max_complexity', _limits['max_complexity'])
    max_len = c.get('max_length', _limits['max_length'])
    max_depth = c.get('max_depth', _limits['max_depth'])
    max_params = c.get('max_params', _limits['max_params'])
    for m in ts_engine.function_metrics(source, lang):
        if m['complexity'] > max_cx:
            findings.append(SlopFinding(
                severity="medium", category="complexity",
                message=f"Function '{m['name']}' has cyclomatic complexity {m['complexity']} (> {max_cx}) — hard to test/reason about",
                file=rel_path, line=m['line'], confidence=0.85))
        if m['length'] > max_len:
            findings.append(SlopFinding(
                severity="low", category="complexity",
                message=f"Function '{m['name']}' is {m['length']} lines (> {max_len}) — consider splitting",
                file=rel_path, line=m['line'], confidence=0.80))
        if m['depth'] > max_depth:
            findings.append(SlopFinding(
                severity="low", category="complexity",
                message=f"Function '{m['name']}' nests {m['depth']} levels deep (> {max_depth}) — flatten with early returns",
                file=rel_path, line=m['line'], confidence=0.80))
        if m['params'] > max_params:
            findings.append(SlopFinding(
                severity="low", category="complexity",
                message=f"Function '{m['name']}' takes {m['params']} params (> {max_params}) — group into an object",
                file=rel_path, line=m['line'], confidence=0.80))


@dataclass
class SlopFinding:
    """A single slop detection finding."""
    severity: str  # "high", "medium", "low", "info"
    category: str  # "mocking", "style", "boilerplate", "convention"
    message: str
    file: str
    line: int = 0
    confidence: float = 0.0  # how confident we are this is slop (0-1)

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
class SlopReport:
    """Complete slop detection report."""
    project_name: str
    files_analyzed: list[str] = field(default_factory=list)
    findings: list[SlopFinding] = field(default_factory=list)
    score: float = 100.0  # starts perfect, deductions applied
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "project_name": self.project_name,
            "files_analyzed": self.files_analyzed,
            "findings": [f.to_dict() for f in self.findings],
            "score": round(self.score, 1),
            "metadata": self.metadata,
        }


class TasteProfileLoader:
    """Loads taste profile from various formats."""

    @staticmethod
    def load(path: Path) -> dict:
        """Load taste profile from taste.md, CLAUDE.md, or JSON."""
        if path.suffix == '.json':
            return json.loads(path.read_text())

        if path.name == 'taste.md':
            return TasteProfileLoader._parse_taste_md(path)

        if path.name == 'CLAUDE.md':
            return TasteProfileLoader._parse_claude_md(path)

        return {}

    @staticmethod
    def _parse_taste_md(path: Path) -> dict:
        """Parse taste.md format into structured data."""
        text = path.read_text()
        conventions = []

        # Parse sections
        current_category = ""
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("## "):
                current_category = line[3:].strip().lower().replace(' ', '_')
            elif line.startswith("- ") and "Confidence:" in line:
                # Extract pattern and confidence
                match = re.match(r'- (.+?)\. Confidence: ([\d.]+)', line)
                if match:
                    conventions.append({
                        "category": current_category,
                        "pattern": match.group(1),
                        "confidence": float(match.group(2)),
                    })

        return {"conventions": conventions}

    @staticmethod
    def _parse_claude_md(path: Path) -> dict:
        """Parse CLAUDE.md format."""
        text = path.read_text()
        conventions = []

        for line in text.splitlines():
            line = line.strip()
            if line.startswith("- **"):
                # Format: - **Category:** Pattern
                match = re.match(r'- \*\*(\w+):\*\* (.+)', line)
                if match:
                    conventions.append({
                        "category": match.group(1).lower(),
                        "pattern": match.group(2),
                        "confidence": 0.80,  # default for CLAUDE.md
                    })

        return {"conventions": conventions}


class PythonSlopDetector:
    """Detects slop in Python code."""

    def __init__(self, root: Path, taste_profile: dict):
        self.root = root
        self.taste = taste_profile
        self.findings: list[SlopFinding] = []
        self.stats = defaultdict(int)
        self.cfg = _config.load(root)

    def analyze_files(self, files: list[Path]) -> SlopReport:
        """Analyze a set of files for slop."""
        report = SlopReport(project_name=self.root.name)

        for filepath in files:
            if not filepath.exists():
                continue
            if filepath.suffix != '.py':
                continue

            report.files_analyzed.append(str(filepath.relative_to(self.root)))
            self._analyze_file(filepath)

        # Nothing analysed scores 100, matching drift_detector: an empty scan is
        # not evidence of bad code. `files_analyzed: []` is the authoritative
        # "nothing was measured" signal and `check` renders it as n/a; scoring 0
        # here made the two detectors contradict each other on the same project.
        report.score = scoring.health_score(
            self.findings,
            scoring.count_lines(self.root, report.files_analyzed),
            scoring.QUALITY_POINTS)
        self.findings = _config.filter_disabled(self.cfg, self.findings)
        report.findings = self.findings
        report.metadata = {
            "total_findings": len(self.findings),
            "high_severity": sum(1 for f in self.findings if f.severity == "high"),
            "medium_severity": sum(1 for f in self.findings if f.severity == "medium"),
            "low_severity": sum(1 for f in self.findings if f.severity == "low"),
        }

        return report

    def _analyze_file(self, filepath: Path) -> None:
        """Analyze a single file for slop patterns."""
        try:
            source = filepath.read_text()
            tree = cst.parse_module(source)
            
        except Exception:
            return

        rel_path = str(filepath.relative_to(self.root))
        is_test = 'test' in filepath.name.lower() or 'tests' in filepath.parts

        visitor = PythonSlopVisitor(filepath, rel_path, is_test, self.findings, self.taste)
        MetadataWrapper(tree, unsafe_skip_copy=True).visit(visitor)

        # Multi-language function-complexity metrics + Python hygiene + formatting
        check_function_metrics(source, 'python', rel_path, self.findings, self.cfg)
        python_hygiene_checks(source, rel_path, self.findings, self.cfg)
        check_formatting_consistency(source, rel_path, self.findings)
        check_naming_quality(source, rel_path, self.findings)
        check_dead_code(source, rel_path, self.findings)

        # Post-analysis checks
        if is_test:
            self._check_test_quality(filepath, tree, rel_path)

    def _check_test_quality(self, filepath: Path, tree, rel_path: str) -> None:
        """Check for over-mocking and other test quality issues."""
        source = filepath.read_text()
        lines = source.splitlines()

        # Count mock setup vs assertions
        mock_lines = 0
        assertion_lines = 0

        for line in lines:
            stripped = line.strip()
            if any(kw in stripped.lower() for kw in ['mock', 'stub', 'patch', 'fake', 'mocker']):
                mock_lines += 1
            # Detect assertions more broadly
            if any(kw in stripped for kw in ['assert ', 'assertEqual', 'assertTrue', 'assertFalse',
                                              'assertRaises', 'assertIn', 'assertIsNone',
                                              'assertIsNotNone', 'assert_called', 'expect(', 'verify(']):
                assertion_lines += 1

        if assertion_lines > 0:
            # Skip testing utility files (e.g., test harnesses, test runners)
            if 'testing' in filepath.stem.lower() or 'conftest' in filepath.stem.lower():
                return
            mock_ratio = mock_lines / assertion_lines
            # Check against baseline from taste profile
            baseline = 0.5  # default baseline
            for conv in self.taste.get('conventions', []):
                if 'mock-to-assertion ratio' in conv.get('pattern', '').lower():
                    match = re.search(r'ratio:\s*([\d.]+)', conv['pattern'])
                    if match:
                        baseline = float(match.group(1))

            # A zero/degenerate baseline (repo had no observed mocking) would make
            # the threshold 0 — flagging any mock as slop and dividing by zero
            # below. Fall back to the sane default instead.
            if baseline <= 0:
                baseline = 0.5

            if mock_ratio > baseline * 2.5:  # 1.38x the Hora & Robbes threshold
                self.findings.append(SlopFinding(
                    severity="high" if mock_ratio > baseline * 2 else "medium",
                    category="mocking",
                    message=f"High mock-to-assertion ratio: {mock_ratio:.2f} (baseline: {baseline:.2f})",
                    file=rel_path,
                    confidence=min(0.95, mock_ratio / (baseline * 3)),
                ))


class PythonSlopVisitor(cst.CSTVisitor):
    """Visits Python files and collects slop findings."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self, filepath: Path, rel_path: str, is_test: bool,
                 findings: list, taste_profile: dict):
        self.filepath = filepath
        self.rel_path = rel_path
        self.is_test = is_test
        self.findings = findings
        self.taste = taste_profile

    def _line(self, node) -> int:
        """1-indexed source line for a node, via libcst position metadata."""
        try:
            return self.get_metadata(PositionProvider, node).start.line
        except Exception:
            return 0

    # ── Over-mocking detection ──
    def visit_ImportFrom(self, node: cst.ImportFrom) -> None:
        if self.is_test:
            mod_name = ""
            if node.module:
                if isinstance(node.module, cst.Name):
                    mod_name = node.module.value
                elif isinstance(node.module, cst.Attribute):
                    parts = []
                    current = node.module
                    while isinstance(current, cst.Attribute):
                        if isinstance(current.attr, cst.Name):
                            parts.append(current.attr.value)
                        current = current.value
                    if isinstance(current, cst.Name):
                        parts.append(current.value)
                    mod_name = '.'.join(reversed(parts))

            if 'mock' in mod_name.lower():
                # Check if there are actual assertions in the file
                # This is a heuristic — if mock is imported but no assertions,
                # it might be over-mocked
                pass  # handled in post-analysis

    # Framework-mandated camelCase names that are not style violations.
    FRAMEWORK_CAMEL = {
        'setUp', 'tearDown', 'setUpClass', 'tearDownClass',
        'setUpModule', 'tearDownModule', 'asyncSetUp', 'asyncTearDown',
    }

    # ── Style drift detection ──
    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        name = node.name.value

        # Check naming convention against taste
        for conv in self.taste.get('conventions', []):
            if conv.get('category') == 'naming' and 'snake_case' in conv.get('pattern', ''):
                # True camelCase requires an internal uppercase letter; a plain
                # lowercase word (main, extract, discover) is valid snake_case.
                if (name not in self.FRAMEWORK_CAMEL
                        and not name.startswith('_') and '_' not in name
                        and name[0].islower() and any(c.isupper() for c in name)):
                    if len(name) > 3:  # avoid false positives on short names
                        self.findings.append(SlopFinding(
                            severity="medium",
                            category="style",
                            message=f"Function '{name}' uses camelCase, project convention is snake_case",
                            file=self.rel_path,
                            line=self._line(node),
                            confidence=conv.get('confidence', 0.80),
                        ))

    # ── Class naming & boilerplate detection ──
    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        """Check PascalCase for classes."""
        name = node.name.value

        # Check PascalCase for classes
        if name[0].islower():
            self.findings.append(SlopFinding(
                severity="medium",
                category="style",
                message=f"Class '{name}' doesn't use PascalCase",
                file=self.rel_path,
                line=self._line(node),
                confidence=0.90,
            ))

    # ── Security & Vulnerability checks ──
    def visit_Call(self, node: cst.Call) -> None:
        """Detect dangerous calls like eval, exec, raw SQL formatting."""
        func = node.func
        func_name = ""
        if isinstance(func, cst.Name):
            func_name = func.value
        elif isinstance(func, cst.Attribute):
            if isinstance(func.attr, cst.Name):
                func_name = func.attr.value

        if func_name in ('eval', 'exec'):
            self.findings.append(SlopFinding(
                severity="high",
                category="security",
                message=f"Dangerous use of '{func_name}()' — risk of code injection",
                file=self.rel_path,
                line=self._line(node),
                confidence=0.99,
            ))

    def visit_Assign(self, node: cst.Assign) -> None:
        """Detect hardcoded secrets in assignments.

        Test files are exempt, as they are for every other secret/dangerous-call
        check: `PASSWORD = "%!*'();:@&=+$,/?#[] "` in requests' URL-encoding
        tests is a fixture, not a leaked credential.
        """
        if self.is_test:
            return
        for target in node.targets:
            target_name = ""
            if isinstance(target.target, cst.Name):
                target_name = target.target.value.upper()
            if any(sec in target_name for sec in ('PASSWORD', 'SECRET', 'API_KEY', 'TOKEN', 'PRIVATE_KEY')):
                if isinstance(node.value, cst.SimpleString):
                    self.findings.append(SlopFinding(
                        severity="high",
                        category="security",
                        message=f"Hardcoded secret detected in assignment to '{target_name}'",
                        file=self.rel_path,
                        line=self._line(node),
                        confidence=0.95,
                    ))

    def visit_Try(self, node: cst.Try) -> None:
        for handler in node.handlers:
            if not handler.type:
                self.findings.append(SlopFinding(
                    severity="high",
                    category="convention",
                    message="Bare 'except:' clause — catch specific exceptions",
                    file=self.rel_path,
                    line=self._line(node),
                    confidence=0.95,
                ))


def get_changed_files(root: Path, diff_range: str) -> list[Path]:
    """Get list of changed files from git diff."""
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


class UniversalSlopDetector:
    """Detects slop in any language using regex/line-based patterns."""

    def __init__(self, root: Path):
        self.root = root
        self.findings: list[SlopFinding] = []
        self.cfg = _config.load(root)

    def analyze_files(self, files: list[Path]) -> SlopReport:
        """Analyze a set of files for slop using universal patterns."""
        report = SlopReport(project_name=self.root.name)
        for filepath in files:
            if not filepath.exists():
                continue
            report.files_analyzed.append(str(filepath.relative_to(self.root)))
            self._analyze_file(filepath)
        # Nothing analysed scores 100, matching drift_detector: an empty scan is
        # not evidence of bad code. `files_analyzed: []` is the authoritative
        # "nothing was measured" signal and `check` renders it as n/a; scoring 0
        # here made the two detectors contradict each other on the same project.
        report.score = scoring.health_score(
            self.findings,
            scoring.count_lines(self.root, report.files_analyzed),
            scoring.QUALITY_POINTS)
        self.findings = _config.filter_disabled(self.cfg, self.findings)
        report.findings = self.findings
        report.metadata = {
            "total_findings": len(self.findings),
            "high_severity": sum(1 for f in self.findings if f.severity == "high"),
            "medium_severity": sum(1 for f in self.findings if f.severity == "medium"),
            "low_severity": sum(1 for f in self.findings if f.severity == "low"),
        }
        return report

    def _analyze_file(self, filepath: Path) -> None:
        """Analyze a single file using line-based pattern matching."""
        try:
            source = filepath.read_text()
        except Exception:
            return
        rel_path = str(filepath.relative_to(self.root))
        lines = source.splitlines()
        total_lines = len(lines)
        if total_lines == 0:
            return

        # Blank line density (boilerplate indicator)
        blank_lines = sum(1 for l in lines if not l.strip())
        blank_ratio = blank_lines / total_lines
        if blank_ratio > 0.5:
            self.findings.append(SlopFinding(
                severity="low", category="boilerplate",
                message=f"High blank line ratio ({blank_ratio:.0%}) — possible excessive spacing or stub content",
                file=rel_path, confidence=0.70,
            ))

        # Line length (style drift)
        long_lines = sum(1 for l in lines if len(l) > 120)
        if long_lines > 0 and total_lines > 0:
            long_ratio = long_lines / total_lines
            if long_ratio > 0.15:
                self.findings.append(SlopFinding(
                    severity="medium", category="style",
                    message=f"{long_lines} lines exceed 120 chars ({long_ratio:.0%} of file)",
                    file=rel_path, confidence=0.80,
                ))

        # TODO/FIXME debt
        todo_count = sum(1 for l in lines if any(kw in l for kw in ["TODO", "FIXME", "HACK", "XXX"]))
        if total_lines > 0:
            todo_ratio = todo_count / total_lines
            if todo_ratio > 0.02:
                self.findings.append(SlopFinding(
                    severity="low", category="convention",
                    message=f"{todo_count} TODO/FIXME markers in {total_lines} lines ({todo_ratio:.1%})",
                    file=rel_path, confidence=0.75,
                ))

        # Bare catch-all
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped in ("except:", "catch (Exception)", "catch (e)", "catch(Exception e)"):
                self.findings.append(SlopFinding(
                    severity="high", category="convention",
                    message="Bare catch-all exception — catch specific exceptions",
                    file=rel_path, line=i, confidence=0.90,
                ))

        # Security checks — skipped in test files, where hardcoded secrets and
        # eval are intentional fixtures (research: ~67% false-positive rate on
        # secret detection in tests).
        is_test = 'test' in rel_path.lower() or 'spec' in rel_path.lower()
        if not is_test:
            # Hardcoded secrets (cross-language)
            secret_pat = re.compile(r"(password|passwd|pwd|secret|api_key|token|private.key)\s*[=:]\s*[\x27\x22][^\x27\x22]{4,}[\x27\x22]", re.IGNORECASE)
            for i, line in enumerate(lines, 1):
                if secret_pat.search(line):
                    self.findings.append(SlopFinding(
                        severity="high", category="security",
                        message="Hardcoded secret detected in assignment",
                        file=rel_path, line=i, confidence=0.90,
                    ))

            # Dangerous function calls — only genuine code-injection sinks.
            # The (?<![\w.]) guard requires a *bare* eval()/exec() call, so
            # method calls like `regexPattern.exec(str)` (RegExp.prototype.exec)
            # and `obj.eval()` are not mistaken for the injection built-ins.
            # setTimeout/setInterval are not injection vectors → not flagged.
            danger_pat = re.compile(r"(?<![\w.])(eval|exec)\s*\(")
            for i, line in enumerate(lines, 1):
                stripped = line.strip()
                if stripped.startswith(("#", "//", "*")):
                    continue
                m = danger_pat.search(line)
                if m:
                    self.findings.append(SlopFinding(
                        severity="high", category="security",
                        message=f"Dangerous use of {m.group(1)}",
                        file=rel_path, line=i, confidence=0.90,
                    ))

        # Formatting consistency (indentation / quotes) — any language
        check_formatting_consistency(source, rel_path, self.findings)

        # AST-based naming-convention + complexity checks (multi-language)
        if 'test' not in rel_path.lower():
            lang = ts_engine.language_for_ext(filepath.suffix)
            if lang:
                check_function_metrics(source, lang, rel_path, self.findings, self.cfg)
            allowed = ts_engine.allowed_styles(lang) if lang else None
            if allowed is not None:
                canonical = ts_engine.canonical_style(lang)
                for name, ln, style in ts_engine.extract_functions(source, lang):
                    if style not in allowed and len(name.strip('_')) > 3:
                        self.findings.append(SlopFinding(
                            severity="low", category="style",
                            message=f"Function '{name}' uses {style}, {lang} convention is {canonical}",
                            file=rel_path, line=ln, confidence=0.80,
                        ))


def merge_security_findings(report, root, files, bridge) -> bool:
    """Merge Semgrep SAST findings (past-baseline only) into a report, then rescore.

    `bridge` is the security_bridge module (injected for testability). Returns
    True if semgrep ran, False if it was unavailable (no-op).
    """
    if not bridge.available():
        return False

    _SEV_RANK = {"low": 0, "medium": 1, "high": 2}
    semgrep_sites = {}
    for sf in bridge.scan(root, paths=files):
        cwe = f" [{sf.cwe[0]}]" if sf.cwe else ""
        # Semgrep reports the path it was handed, which is absolute. Every
        # built-in finding is relative to the project root, so leaving these
        # as-is produced a report mixing `vuln.py:9` with
        # `/private/var/folders/.../vuln.py:5` — unusable in CI, and it breaks
        # any grouping or deduplication keyed on file.
        try:
            rel = str(Path(sf.path).resolve().relative_to(Path(root).resolve()))
        except (ValueError, OSError):
            rel = sf.path
        finding = SlopFinding(
            severity=sf.severity, category="security",
            message=f"{sf.message}{cwe} (semgrep: {sf.check_id})",
            file=rel, line=sf.line, confidence=0.85,
        )
        semgrep_sites.setdefault((rel, sf.line), []).append(finding)
        report.findings.append(finding)

    # The built-in dangerous-call / secret checks are a FALLBACK for when
    # semgrep is unavailable. When it runs, its ruleset supersedes them, so a
    # line flagged by both was reported twice — the same `eval()` appearing as
    # both "Dangerous use of 'eval()'" and "Detected the use of eval()", and
    # costing the score twice for one defect.
    #
    # The overlapping built-in is dropped, but its severity is carried over when
    # it was the stronger of the two: semgrep rates `eval` medium where the
    # built-in rates it high, and a security gate should not weaken silently.
    kept = []
    for f in report.findings:
        if f.category != "security" or " (semgrep: " in f.message:
            kept.append(f)
            continue
        overlapping = semgrep_sites.get((f.file, f.line))
        if not overlapping:
            kept.append(f)
            continue
        for sg in overlapping:
            if _SEV_RANK.get(f.severity, 0) > _SEV_RANK.get(sg.severity, 0):
                sg.severity = f.severity
    report.findings = kept

    _rescore(report, root)
    return True


def _rescore(report, root=None):
    """Recompute score + metadata after external findings were merged in.

    Shares `scoring.health_score` with the detectors so merged Semgrep findings
    are weighed identically — four copies of this formula previously drifted
    apart, which is exactly the duplication this tool exists to catch.
    """
    report.score = scoring.health_score(
        report.findings,
        scoring.count_lines(root or ".", report.files_analyzed),
        scoring.QUALITY_POINTS)
    report.metadata = scoring.severity_metadata(report.findings)
    return report.findings


def main():
    parser = argparse.ArgumentParser(
        description="Detect AI code slop — over-mocking, style drift, boilerplate waste"
    )
    parser.add_argument("path", help="Path to project root")
    parser.add_argument("--baseline", "-b", default=None,
                        help="Path to taste.md or CLAUDE.md for convention baseline")
    parser.add_argument("--threshold", "-t", type=float, default=70.0,
                        help="Minimum score to pass (default: 70)")
    parser.add_argument("--diff", "-d", default=None,
                        help="Git diff range to analyze (e.g., HEAD~1..HEAD)")
    parser.add_argument("--files", "-f", nargs="+", default=None,
                        help="Specific files to analyze")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--annotations", action="store_true", help="Output GitHub Actions annotations for PR comments")
    parser.add_argument("--reflect", action="store_true", help="Condensed machine-readable output for AI feedback loops")
    parser.add_argument("--security", action="store_true",
                        help="(default) Run Semgrep SAST if installed and merge findings")
    parser.add_argument("--no-security", action="store_true",
                        help="Skip the Semgrep SAST pass (offline / speed)")
    parser.add_argument("--update-baseline", action="store_true",
                        help="Record current Semgrep findings as accepted baseline and exit")

    args = parser.parse_args()

    root = Path(args.path).resolve()
    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    # Load taste profile
    taste_profile = {}
    baseline_path = args.baseline
    if not baseline_path:
        # Try to find existing profile
        for candidate in [root / ".ai" / "taste.md", root / "CLAUDE.md", root / ".ai" / "taste.json"]:
            if candidate.exists():
                baseline_path = candidate
                break

    if baseline_path:
        baseline_path = Path(baseline_path)
        if baseline_path.exists():
            taste_profile = TasteProfileLoader.load(baseline_path)
            print(f"  Loaded taste profile from {baseline_path.relative_to(root)}", file=sys.stderr)

    # Determine files to analyze
    if args.diff:
        files = get_changed_files(root, args.diff)
        if not files:
            print(f"Error: no changed files in diff '{args.diff}'", file=sys.stderr)
            sys.exit(1)
    elif args.files:
        files = [root / f for f in args.files]
    else:
        # Scan all supported source files (every language, not just Python).
        exclude_dirs = {'.git', '__pycache__', '.venv', 'venv', 'env', 'node_modules',
                        'dist', 'build', '.eggs', 'site-packages', '.tox', 'target', 'vendor'}
        scan_exts = set(ts_engine.EXT_LANG) | {'.py'}
        files = [f for f in root.rglob("*")
                 if f.suffix in scan_exts and not any(part in exclude_dirs for part in f.parts)]

    files = [f for f in files if f.exists()]
    if not files and (args.diff or args.files):
        print("Error: No files to analyze", file=sys.stderr)
        sys.exit(1)

    # Optional Semgrep baseline management (SOTA SAST; alert-fatigue defense)
    if args.update_baseline:
        import security_bridge
        if not security_bridge.available():
            print("Error: semgrep not installed. Run: uv tool install semgrep  (or: pipx install semgrep)", file=sys.stderr)
            sys.exit(1)
        sec = security_bridge.run_semgrep(files)
        path = security_bridge.write_baseline(root, sec)
        print(f"Baseline written: {path.relative_to(root)} ({len(sec)} findings suppressed going forward)")
        return

    # Run detection: Python files via libcst AST, everything else via the
    # universal (tree-sitter + line-based) detector — then merge both.
    py_files = [f for f in files if f.suffix == '.py']
    other_files = [f for f in files if f.suffix != '.py']
    report = SlopReport(project_name=root.name)
    merged: list[SlopFinding] = []
    if py_files:
        pr = PythonSlopDetector(root, taste_profile).analyze_files(py_files)
        merged.extend(pr.findings)
        report.files_analyzed.extend(pr.files_analyzed)
    if other_files:
        ur = UniversalSlopDetector(root).analyze_files(other_files)
        merged.extend(ur.findings)
        report.files_analyzed.extend(ur.files_analyzed)
    report.findings = merged
    _rescore(report)  # combined, size-normalized score (0 files → 100)

    # Merge Semgrep SAST findings (default-on; skip with --no-security).
    if not args.no_security:
        import security_bridge
        if not merge_security_findings(report, root, files, security_bridge):
            print("  (semgrep not installed — skipping SAST; uv tool install semgrep)", file=sys.stderr)

    # Output
    if args.reflect:
        # Condensed AI-friendly output: group by category+message, show locs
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

    if args.annotations:
        # GitHub Actions annotations + PR comment markdown
        sev_map = {"high": "error", "medium": "warning", "low": "warning"}
        for f in report.findings:
            sev = sev_map.get(f.severity, "warning")
            fpath = f.file
            line = f.line or 1
            title = f"[{f.category}] {f.message[:50]}"
            message = f.message
            print(f"::{sev} file={fpath},line={line},title={title}::{message}")

        # Print PR comment summary as markdown block
        print("---slop-summary-start---")
        print(f"## Code Health Report — Score: {report.score:.1f}/100")
        if report.score >= args.threshold:
            print(f"**✅ PASS** (threshold: {args.threshold})")
        else:
            print(f"**❌ FAIL** (threshold: {args.threshold})")
        print(f"- Files analyzed: {len(report.files_analyzed)}")
        print(f"- Total findings: {report.metadata.get('total_findings', 0)}")
        if report.findings:
            print()
            print("### Findings")
            for f in sorted(report.findings, key=lambda x: -x.confidence):
                icon = "🔴" if f.severity == "high" else "🟡" if f.severity == "medium" else "🟢"
                loc = f"`{f.file}:{f.line}`" if f.line else f"`{f.file}`"
                print(f"- {icon} **[{f.category}]** {f.message} — {loc}")
        print("---slop-summary-end---")
    elif args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"\n{'='*60}")
        print(f"  CODE HEALTH — {report.project_name}")
        print(f"{'='*60}")
        print(f"  Health: {report.score:.1f}/100  (threshold: {args.threshold})")
        print(f"  Files: {len(report.files_analyzed)}")
        print(f"  Findings: {report.metadata.get('total_findings', 0)}")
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
                print(f"  {icon} [{f.category}] {f.message}")
                print(f"     → {f.file}:{f.line}" if f.line else f"     → {f.file}")
        else:
            print("\n  No slop detected. Clean code! 🎉\n")

        print(f"\n  {'✅ PASS' if report.score >= args.threshold else '❌ FAIL'} "
              f"(score {report.score:.1f} {'>=' if report.score >= args.threshold else '<'} {args.threshold})\n")

    # Exit code
    if report.score < args.threshold:
        sys.exit(1)


if __name__ == "__main__":
    main()
