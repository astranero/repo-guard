#!/usr/bin/env python3
"""
taste-extractor — Convention extractor for AI-friendly codebases.

Analyzes a codebase using AST parsing and extracts structural conventions
as a portable taste profile. Generates AGENTS.md, taste.md, CLAUDE.md, .cursorrules.

Usage:
  taste-extractor <path> [--format taste|claude|cursor|agents|all] [--output <dir>]
  taste-extractor scan <path>                           # print JSON analysis
  taste-extractor extract <path> --format all           # generate all formats

Examples:
  taste-extractor ./my-project                          # extract to .ai/
  taste-extractor ./my-project --format all
  taste-extractor scan ./my-project | jq '.conventions'
"""
import argparse
import json
import sys
from pathlib import Path
from dataclasses import dataclass, field
from collections import Counter, defaultdict
from datetime import datetime

# ─── Language parsers ────────────────────────────────────────────────────────
try:
    import libcst as cst
except ImportError:
    sys.stderr.write("Error: libcst required. "
                     "Run: uv pip install 'libcst>=1.0.0'  "
                     "(or: pip3 install 'libcst>=1.0.0')\n")
    raise SystemExit(1)
HAS_LIBCST = True

import ts_engine  # tree-sitter multi-language core (import never raises)

# ─── Convention model ────────────────────────────────────────────────────────

@dataclass
class Convention:
    """A single extracted convention with confidence score."""
    category: str          # e.g. "naming", "imports", "error_handling"
    pattern: str           # e.g. "snake_case for function names"
    evidence: str          # what we observed
    confidence: float      # 0.0 - 1.0
    sample_count: int      # how many instances observed
    total_count: int       # total relevant instances

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "pattern": self.pattern,
            "evidence": self.evidence,
            "confidence": round(self.confidence, 2),
            "sample_count": self.sample_count,
            "total_count": self.total_count,
        }


@dataclass
class TasteProfile:
    """Complete taste profile for a codebase."""
    project_name: str
    language: str
    conventions: list[Convention] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "project_name": self.project_name,
            "language": self.language,
            "conventions": [c.to_dict() for c in self.conventions],
            "metadata": self.metadata,
        }


# ─── Python convention extractor ─────────────────────────────────────────────

# ─── Universal Convention Extractor ──────────────────────────────────────────

class UniversalConventionExtractor:
    """Universal convention extractor supporting any language."""

    def __init__(self, root: Path, lang: str = "python"):
        self.root = root
        self.lang = lang
        self.conventions = []

    def extract(self) -> TasteProfile:
        exclude_dirs = {'.git', '__pycache__', '.venv', 'node_modules', 'dist', 'build', 'target'}
        ext_map = {
            'py': '*.py', 'python': '*.py',
            'ts': '*.{ts,tsx,js,jsx}', 'typescript': '*.{ts,tsx,js,jsx}', 'javascript': '*.{ts,tsx,js,jsx}',
            'rs': '*.rs', 'rust': '*.rs',
            'go': '*.go',
            'cpp': '*.{cpp,cc,cxx,hpp,h}', 'c': '*.{c,h}', 'c++': '*.{cpp,cc,cxx,hpp,h}',
            'java': '*.java', 'kotlin': '*.kt',
            'ruby': '*.rb', 'php': '*.php', 'swift': '*.swift'
        }
        pattern = ext_map.get(self.lang, '*.*')

        files = [f for f in self.root.rglob(pattern) if not any(p in exclude_dirs for p in f.parts)]
        if not files:
            # Fallback to scan all files if specific extension not found
            files = [f for f in self.root.rglob('*.*') if not any(p in exclude_dirs for p in f.parts) and f.is_file() and not f.name.endswith(('.png', '.jpg', '.ico', '.pdf', '.zip'))]

        if not files:
            return TasteProfile(project_name=self.root.name, language=self.lang, conventions=[], metadata={"error": "No files found"})

        total_lines = 0
        comment_lines = 0
        indent_tabs = 0
        indent_spaces = 0
        semicolons = 0
        total_statements = 0

        for f in files:
            try:
                lines = f.read_text().splitlines()
                for line in lines:
                    total_lines += 1
                    stripped = line.strip()
                    if not stripped:
                        continue
                    if line.startswith('\t'):
                        indent_tabs += 1
                    elif line.startswith('    ') or line.startswith('  '):
                        indent_spaces += 1

                    if stripped.startswith(('#', '//', '/*')):
                        comment_lines += 1

                    if stripped.endswith(';'):
                        semicolons += 1
                    total_statements += 1
            except Exception:
                continue

        if total_lines > 0:
            comm_ratio = comment_lines / total_lines
            self.conventions.append(Convention(
                category="documentation",
                pattern=f"Comment density target (~{comm_ratio:.1%})",
                evidence=f"{comment_lines} comment lines / {total_lines} total lines",
                confidence=0.85,
                sample_count=comment_lines,
                total_count=total_lines
            ))

        if indent_tabs > indent_spaces:
            self.conventions.append(Convention("formatting", "Use tabs for indentation", f"{indent_tabs} tab lines vs {indent_spaces} space lines", 0.90, indent_tabs, indent_tabs + indent_spaces))
        else:
            self.conventions.append(Convention("formatting", "Use spaces for indentation", f"{indent_spaces} space lines vs {indent_tabs} tab lines", 0.90, indent_spaces, indent_tabs + indent_spaces))

        if self.lang in ('ts', 'typescript') and total_statements > 0:
            semi_ratio = semicolons / total_statements
            if semi_ratio > 0.5:
                self.conventions.append(Convention("syntax", "Use semicolons at statement ends", f"{semicolons} semicolons found in {total_statements} statements", semi_ratio, semicolons, total_statements))
            else:
                self.conventions.append(Convention("syntax", "Omit semicolons (standard TS style)", f"Only {semicolons} semicolons in {total_statements} statements", 1 - semi_ratio, semicolons, total_statements))

        # ── AST-based naming convention (tree-sitter, multi-language) ──
        tally = {'snake_case': 0, 'camelCase': 0, 'PascalCase': 0}
        for f in files:
            lang = ts_engine.language_for_ext(f.suffix)
            if not lang:
                continue
            try:
                for _name, _ln, style in ts_engine.extract_functions(f.read_text(), lang):
                    if style == 'lower':      # bare lowercase word → count as snake-ish
                        style = 'snake_case'
                    if style in tally:
                        tally[style] += 1
            except Exception:
                continue
        total_funcs = sum(tally.values())
        if total_funcs >= 3:
            dom = max(tally, key=lambda s: tally[s])
            ratio = tally[dom] / total_funcs
            if ratio > 0.6:
                self.conventions.append(Convention(
                    category="naming",
                    pattern=f"Use {dom} for function names",
                    evidence=f"{tally[dom]} of {total_funcs} functions use {dom}",
                    confidence=round(ratio, 2),
                    sample_count=tally[dom],
                    total_count=total_funcs,
                ))

        return TasteProfile(
            project_name=self.root.name,
            language=self.lang,
            conventions=self.conventions,
            metadata={"files_analyzed": len(files), "total_lines": total_lines}
        )

class PythonConventionExtractor:
    """Extracts conventions from Python codebases using libcst."""

    def __init__(self, root: Path):
        self.root = root
        self.py_files: list[Path] = []
        self.conventions: list[Convention] = []
        self._stats = defaultdict(Counter)

    def discover_files(self) -> list[Path]:
        """Find all Python files, excluding common noise."""
        exclude_dirs = {'.git', '__pycache__', '.venv', 'venv', 'env', '.env',
                        'node_modules', 'dist', 'build', '.eggs', 'site-packages',
                        '.tox', '.mypy_cache', '.pytest_cache', 'egg-info'}
        self.py_files = [
            f for f in self.root.rglob("*.py")
            if not any(part in exclude_dirs for part in f.parts)
        ]
        return self.py_files

    def extract(self) -> TasteProfile:
        """Run full extraction pipeline."""
        self.discover_files()
        if not self.py_files:
            return TasteProfile(
                project_name=self.root.name,
                language="python",
                conventions=[],
                metadata={"error": "No Python files found"}
            )

        for f in self.py_files:
            try:
                self._analyze_file(f)
            except Exception as e:
                pass

        self._compute_conventions()
        return TasteProfile(
            project_name=self.root.name,
            language="python",
            conventions=self.conventions,
            metadata={
                "files_analyzed": len(self.py_files),
                "total_lines": self._count_lines(),
            }
        )

    def _count_lines(self) -> int:
        return sum(len(f.read_text().splitlines()) for f in self.py_files)

    def _analyze_file(self, filepath: Path) -> None:
        """Parse a single file and collect statistics."""
        try:
            source = filepath.read_text()
            tree = cst.parse_module(source)
        except Exception:
            return

        rel_path = filepath.relative_to(self.root)
        self._stats['files']['total'] += 1

        is_test = 'test' in filepath.name.lower() or 'tests' in filepath.parts
        if is_test:
            self._stats['test_files']['count'] += 1

        # Use visitor to collect all stats in one pass
        visitor = PythonFileVisitor(filepath, rel_path, is_test, self._stats)
        tree.visit(visitor)

    def _compute_conventions(self) -> None:
        """Compute final conventions from collected statistics."""
        s = self._stats

        # ── Imports ──
        total_imports = s['imports']['absolute'] + s['imports']['relative']
        if total_imports > 0:
            abs_ratio = s['imports']['absolute'] / total_imports
            if abs_ratio > 0.5:
                self.conventions.append(Convention(
                    category="imports",
                    pattern="Prefer absolute imports over relative",
                    evidence=f"{s['imports']['absolute']} absolute vs {s['imports']['relative']} relative",
                    confidence=abs_ratio,
                    sample_count=s['imports']['absolute'],
                    total_count=total_imports
                ))
            elif abs_ratio < 0.3:
                self.conventions.append(Convention(
                    category="imports",
                    pattern="Prefer relative imports",
                    evidence=f"{s['imports']['relative']} relative vs {s['imports']['absolute']} absolute",
                    confidence=1 - abs_ratio,
                    sample_count=s['imports']['relative'],
                    total_count=total_imports
                ))

        if s['imports']['star_imports'] > 0:
            total = s['imports']['absolute'] + s['imports']['relative']
            if total > 0:
                self.conventions.append(Convention(
                    category="imports",
                    pattern="Avoid 'import *' — use explicit imports",
                    evidence=f"{s['imports']['star_imports']} star imports found",
                    confidence=min(0.95, s['imports']['star_imports'] / max(1, total)),
                    sample_count=s['imports']['star_imports'],
                    total_count=total
                ))

        # ── Naming ──
        total_funcs = s['naming']['public_functions'] + s['naming']['private_functions']
        if total_funcs > 0:
            snake_ratio = s['naming']['snake_case_functions'] / total_funcs
            if snake_ratio > 0.7:
                self.conventions.append(Convention(
                    category="naming",
                    pattern="Use snake_case for function names",
                    evidence=f"{s['naming']['snake_case_functions']} of {total_funcs} functions use snake_case",
                    confidence=snake_ratio,
                    sample_count=s['naming']['snake_case_functions'],
                    total_count=total_funcs
                ))

        total_classes = s['naming']['pascal_case_classes'] + s['naming']['snake_case_classes']
        if total_classes > 0:
            pascal_ratio = s['naming']['pascal_case_classes'] / total_classes
            if pascal_ratio > 0.9:
                self.conventions.append(Convention(
                    category="naming",
                    pattern="Use PascalCase for class names",
                    evidence=f"{s['naming']['pascal_case_classes']} of {total_classes} classes use PascalCase",
                    confidence=pascal_ratio,
                    sample_count=s['naming']['pascal_case_classes'],
                    total_count=total_classes
                ))

        if s['naming']['constants'] > 0:
            self.conventions.append(Convention(
                category="naming",
                pattern="Use UPPER_SNAKE_CASE for constants",
                evidence=f"{s['naming']['constants']} constants found",
                confidence=0.85 if s['naming']['constants'] > 5 else 0.60,
                sample_count=s['naming']['constants'],
                total_count=s['naming']['constants']
            ))

        # ── Error handling ──
        try_count = s['error_handling']['try_blocks']
        if try_count > 0:
            bare_except = s['error_handling']['bare_except']
            if bare_except > 0:
                self.conventions.append(Convention(
                    category="error_handling",
                    pattern="Avoid bare 'except:' clauses — catch specific exceptions",
                    evidence=f"{bare_except} bare except clauses in {try_count} try blocks",
                    confidence=min(0.95, bare_except / try_count),
                    sample_count=bare_except,
                    total_count=try_count
                ))

            raise_count = s['error_handling']['raise_statements']
            custom_exc = sum(v for k, v in s['error_handling'].items()
                           if k.startswith('except_') and k not in ('except_Exception', 'except_BaseException'))
            if custom_exc > 0:
                self.conventions.append(Convention(
                    category="error_handling",
                    pattern="Use custom exception types for domain errors",
                    evidence=f"{custom_exc} custom exception types caught across {try_count} try blocks",
                    confidence=0.75 if custom_exc > 3 else 0.50,
                    sample_count=custom_exc,
                    total_count=try_count
                ))

        # ── Testing ──
        if s['test_patterns']['pytest_test_functions'] > 0:
            self.conventions.append(Convention(
                category="testing",
                pattern="Use pytest with test_ prefix for test functions",
                evidence=f"{s['test_patterns']['pytest_test_functions']} test functions found",
                confidence=0.90,
                sample_count=s['test_patterns']['pytest_test_functions'],
                total_count=s['test_patterns']['pytest_test_functions']
            ))

        if s['test_patterns']['pytest_fixtures'] > 0:
            self.conventions.append(Convention(
                category="testing",
                pattern="Use pytest fixtures for test setup",
                evidence=f"{s['test_patterns']['pytest_fixtures']} fixtures found",
                confidence=0.85,
                sample_count=s['test_patterns']['pytest_fixtures'],
                total_count=s['test_patterns']['pytest_fixtures']
            ))

        # Mock ratio (for slop detection baseline)
        mock_imports = s['test_patterns']['mock_imports']
        assertions = s['test_patterns']['assertions']
        if assertions > 0:
            mock_ratio = mock_imports / assertions
            self.conventions.append(Convention(
                category="testing",
                pattern=f"Mock-to-assertion ratio: {mock_ratio:.2f} (baseline)",
                evidence=f"{mock_imports} mock imports / {assertions} assertions",
                confidence=0.80,
                sample_count=mock_imports,
                total_count=assertions
            ))

        # ── Documentation & Comments ──
        total_lines = self._count_lines()
        comment_lines = s['comments']['lines']
        if total_lines > 0:
            comment_ratio = comment_lines / total_lines
            self.conventions.append(Convention(
                category="documentation",
                pattern="Comment density baseline",
                evidence=f"{comment_lines} comment lines out of {total_lines} total lines ({comment_ratio:.1%})",
                confidence=0.85,
                sample_count=comment_lines,
                total_count=total_lines
            ))

        # ── Structure ──
        total_classes = s['structure']['classes']
        total_funcs = s['structure']['functions']
        if total_classes > 0 and total_funcs > 0:
            class_func_ratio = total_classes / total_funcs
            if class_func_ratio < 0.3:
                self.conventions.append(Convention(
                    category="structure",
                    pattern="Prefer functions over classes (functional style)",
                    evidence=f"{total_classes} classes / {total_funcs} functions = {class_func_ratio:.2f} ratio",
                    confidence=0.80,
                    sample_count=total_classes,
                    total_count=total_classes + total_funcs
                ))

        # Test file naming
        test_prefix = s['structure']['test_file_prefix']
        test_suffix = s['structure']['test_file_suffix']
        total_test_files = test_prefix + test_suffix
        if total_test_files > 0:
            if test_prefix > test_suffix:
                self.conventions.append(Convention(
                    category="structure",
                    pattern="Use test_ prefix for test files",
                    evidence=f"{test_prefix} files with test_ prefix vs {test_suffix} with _test suffix",
                    confidence=test_prefix / total_test_files,
                    sample_count=test_prefix,
                    total_count=total_test_files
                ))
class PythonFileVisitor(cst.CSTVisitor):
    """Visits a single Python file and collects statistics."""

    def __init__(self, filepath: Path, rel_path: Path, is_test: bool, stats: defaultdict):
        self.filepath = filepath
        self.rel_path = rel_path
        self.is_test = is_test
        self.stats = stats

    # ── Imports ──
    def visit_ImportFrom(self, node: cst.ImportFrom) -> None:
        if node.relative:
            self.stats['imports']['relative'] += 1
        else:
            self.stats['imports']['absolute'] += 1

        if node.names and isinstance(node.names, cst.ImportStar):
            self.stats['imports']['star_imports'] += 1

        if node.module:
            self._note_test_framework_import(self._get_module_name(node.module))

        if node.module and not node.relative:
            mod_name = self._get_module_name(node.module)
            if mod_name:
                if self._is_stdlib(mod_name):
                    self.stats['imports']['stdlib'] += 1
                else:
                    self.stats['imports']['third_party'] += 1

    def visit_Import(self, node: cst.Import) -> None:
        self.stats['imports']['absolute'] += 1
        for alias in node.names:
            mod_name = alias.name.value
            self._note_test_framework_import(mod_name)
            if self._is_stdlib(mod_name):
                self.stats['imports']['stdlib'] += 1
            else:
                self.stats['imports']['third_party'] += 1

    def _note_test_framework_import(self, mod_name: str) -> None:
        """Tally unittest / mock imports from a dotted module name.

        Called from the `visit_Import` / `visit_ImportFrom` hooks because those
        are what libcst actually dispatches; walking `Module.body` sees only
        SimpleStatementLine wrappers and matches nothing.
        """
        if not mod_name:
            return
        if 'unittest' in mod_name:
            self.stats['test_patterns']['unittest_usage'] += 1
        if 'mock' in mod_name.lower():
            self.stats['test_patterns']['mock_imports'] += 1

    def _get_module_name(self, node) -> str:
        if isinstance(node, cst.Name):
            return node.value
        elif isinstance(node, cst.Attribute):
            parts = []
            current = node
            while isinstance(current, cst.Attribute):
                if isinstance(current.attr, cst.Name):
                    parts.append(current.attr.value)
                current = current.value
            if isinstance(current, cst.Name):
                parts.append(current.value)
            return '.'.join(reversed(parts))
        return ""

    def _is_stdlib(self, module_name: str) -> bool:
        stdlib = {
            'os', 'sys', 'json', 're', 'pathlib', 'typing', 'collections',
            'functools', 'itertools', 'datetime', 'math', 'random', 'io',
            'abc', 'asyncio', 'logging', 'argparse', 'subprocess', 'shutil',
            'tempfile', 'unittest', 'pytest', 'dataclasses', 'enum', 'copy',
            'hashlib', 'base64', 'urllib', 'http', 'socket', 'threading',
            'multiprocessing', 'queue', 'signal', 'time', 'calendar',
            'decimal', 'fractions', 'statistics', 'struct', 'codecs',
            'csv', 'configparser', 'sqlite3', 'xml', 'html', 'email',
            'mimetypes', 'uuid', 'secrets', 'string', 'textwrap',
            'warnings', 'contextlib', 'inspect', 'traceback', 'types',
            'weakref', 'gc', 'ctypes', 'platform', 'errno', 'glob',
        }
        return module_name.split('.')[0] in stdlib

    # ── Functions & Classes ──
    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        name = node.name.value
        self.stats['structure']['functions'] += 1

        if name.startswith('_'):
            self.stats['naming']['private_functions'] += 1
        else:
            self.stats['naming']['public_functions'] += 1

        # Classify naming style (strip leading underscores for dunder/private)
        bare = name.lstrip('_')
        if bare:
            if bare[0].isupper():
                self.stats['naming']['pascal_case_functions'] += 1
            elif bare == bare.lower():
                # all-lowercase incl. single-word (main, run) and multi-word snake
                self.stats['naming']['snake_case_functions'] += 1
            else:
                self.stats['naming']['camel_case_functions'] += 1

        # Test patterns
        if self.is_test:
            if name.startswith('test_'):
                self.stats['test_patterns']['pytest_test_functions'] += 1
            elif name.startswith('Test'):
                self.stats['test_patterns']['pytest_test_classes'] += 1

            # Check for pytest fixtures
            for decorator in node.decorators:
                if isinstance(decorator.decorator, cst.Name):
                    if decorator.decorator.value == 'fixture':
                        self.stats['test_patterns']['pytest_fixtures'] += 1

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        name = node.name.value
        self.stats['structure']['classes'] += 1

        if name[0].isupper():
            self.stats['naming']['pascal_case_classes'] += 1
        else:
            self.stats['naming']['snake_case_classes'] += 1

    # ── Error handling ──
    def visit_Try(self, node: cst.Try) -> None:
        self.stats['error_handling']['try_blocks'] += 1

        for handler in node.handlers:
            if handler.type:
                if isinstance(handler.type, cst.Name):
                    self.stats['error_handling'][f'except_{handler.type.value}'] += 1
                elif isinstance(handler.type, cst.Tuple):
                    for elt in handler.type.elements:
                        if isinstance(elt, cst.Name):
                            self.stats['error_handling'][f'except_{elt.value}'] += 1
            else:
                self.stats['error_handling']['bare_except'] += 1

        if node.finalbody:
            self.stats['error_handling']['finally_blocks'] += 1

    def visit_Raise(self, node: cst.Raise) -> None:
        self.stats['error_handling']['raise_statements'] += 1

    def visit_With(self, node: cst.With) -> None:
        self.stats['error_handling']['context_managers'] += 1

    # ── Assignments (constants) ──
    def visit_Assign(self, node: cst.Assign) -> None:
        for target in node.targets:
            if isinstance(target.target, cst.Name):
                name = target.target.value
                if name.isupper():
                    self.stats['naming']['constants'] += 1
                elif '_' in name:
                    self.stats['naming']['snake_case_vars'] += 1

    # ── Test patterns ──
    def visit_Assert(self, node: cst.Assert) -> None:
        # `assert` is a statement, not a call — count it here (pytest style)
        if self.is_test:
            self.stats['test_patterns']['assertions'] += 1

    def visit_Call(self, node: cst.Call) -> None:
        if self.is_test:
            # Count unittest-style assertions: bare assertEqual(...) or self.assertEqual(...)
            fname = ""
            if isinstance(node.func, cst.Name):
                fname = node.func.value
            elif isinstance(node.func, cst.Attribute) and isinstance(node.func.attr, cst.Name):
                fname = node.func.attr.value
            if fname.startswith('assert') and fname != 'assert':
                self.stats['test_patterns']['assertions'] += 1

    # ── Structure ──
    def visit_Module(self, node: cst.Module) -> None:
        filename = self.filepath.stem
        if filename.startswith('test_'):
            self.stats['structure']['test_file_prefix'] += 1
        elif filename.endswith('_test'):
            self.stats['structure']['test_file_suffix'] += 1
        elif filename == '__init__':
            self.stats['structure']['init_files'] += 1
        elif filename == 'conftest':
            self.stats['structure']['conftest_files'] += 1

        # NOTE: unittest/mock detection deliberately does NOT live here.
        # `node.body` holds SimpleStatementLine wrappers, never bare Import /
        # ImportFrom nodes, so an `isinstance(stmt, cst.Import)` test over it can
        # never match. It silently counted zero — which is why this project's own
        # generated profile read "0 mock imports / 400 assertions". Detection now
        # happens in `_note_test_framework_import`, called from the visitor hooks
        # libcst actually dispatches.


# ─── Output formatters ────────────────────────────────────────────────────────

def format_taste_md(profile: TasteProfile) -> str:
    """Generate taste.md format (Command Code)."""
    lines = [
        f"# Taste Profile — {profile.project_name}",
        "",
        f"Auto-extracted from {profile.metadata.get('files_analyzed', '?')} files.",
        "Edit to refine confidence scores.",
        "",
    ]

    by_category = defaultdict(list)
    for conv in profile.conventions:
        by_category[conv.category].append(conv)

    for category, convs in by_category.items():
        header = category.replace('_', ' ').title()
        lines.append(f"## {header}")
        lines.append("")
        for c in sorted(convs, key=lambda x: -x.confidence):
            lines.append(f"- {c.pattern}. Confidence: {c.confidence:.2f}")
        lines.append("")

    return "\n".join(lines)


def format_claude_md(profile: TasteProfile) -> str:
    """Generate CLAUDE.md format (Anthropic Claude Code)."""
    lines = [
        f"# CLAUDE.md — {profile.project_name}",
        "",
        f"**Language:** {profile.language}",
        f"**Files analyzed:** {profile.metadata.get('files_analyzed', '?')}",
        "",
        "## Project conventions",
        "",
        "This project follows these conventions (auto-extracted):",
        "",
    ]

    for c in sorted(profile.conventions, key=lambda x: -x.confidence):
        lines.append(f"- **{c.category.title()}:** {c.pattern}")
        lines.append(f"  - Evidence: {c.evidence} (confidence: {c.confidence:.0%})")

    lines.extend([
        "",
        "## Before writing code",
        "1. Read this file",
        "2. Check .ai/rules/conventions.md for detailed rules",
        "3. Follow the patterns above",
    ])

    return "\n".join(lines)


def format_cursorrules(profile: TasteProfile) -> str:
    """Generate .cursorrules format."""
    lines = [
        f"You are an expert {profile.language} developer working on {profile.project_name}.",
        "",
        "Follow these conventions:",
        "",
    ]

    for c in sorted(profile.conventions, key=lambda x: -x.confidence)[:10]:
        lines.append(f"- {c.pattern}")

    return "\n".join(lines)


def format_agents_md(profile: TasteProfile) -> str:
    """Generate AGENTS.md format (cross-tool canonical source)."""
    lines = [
        f"# AGENTS.md — {profile.project_name}",
        "",
        f"**Language:** {profile.language}",
        f"**Files analyzed:** {profile.metadata.get('files_analyzed', '?')}",
        "",
        "## Project conventions",
        "",
        "This project follows these conventions (auto-extracted):",
        "",
    ]

    for c in sorted(profile.conventions, key=lambda x: -x.confidence):
        lines.append(f"- **{c.category.title()}:** {c.pattern}")
        lines.append(f"  - Evidence: {c.evidence} (confidence: {c.confidence:.0%})")

    lines.extend([
        "",
        "## Before writing code",
        "1. Read this file",
        "2. Check .ai/rules/conventions.md for detailed rules",
        "3. Follow the patterns above",
    ])

    return "\n".join(lines)


def format_skills(profile: TasteProfile) -> str:
    """Generate Command Code skill format."""
    lines = [
        f"# Project Skills — {profile.project_name}",
        "",
        f"Auto-generated from convention analysis of {profile.project_name}.",
        "",
    ]

    for c in sorted(profile.conventions, key=lambda x: -x.confidence):
        lines.append(f"## {c.category.title()}: {c.pattern}")
        lines.append(f"Evidence: {c.evidence}")
        lines.append(f"Confidence: {c.confidence:.2f}")
        lines.append("")

    return "\n".join(lines)


def format_conventions_md(profile: TasteProfile) -> str:
    """Generate .ai/rules/conventions.md format (detailed rules)."""
    lines = [
        f"# Coding Conventions — {profile.project_name}",
        "",
        f"Auto-extracted from {profile.metadata.get('files_analyzed', '?')} files.",
        "These conventions are learned from the codebase, not hand-written.",
        "",
    ]

    by_category = defaultdict(list)
    for conv in profile.conventions:
        by_category[conv.category].append(conv)

    for category, convs in by_category.items():
        header = category.replace('_', ' ').title()
        lines.append(f"## {header}")
        lines.append("")
        for c in sorted(convs, key=lambda x: -x.confidence):
            lines.append(f"- {c.pattern} (confidence: {c.confidence:.0%})")
            lines.append(f"  - Evidence: {c.evidence}")
        lines.append("")

    return "\n".join(lines)


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Extract coding conventions as a portable taste profile"
    )
    parser.add_argument("path", help="Path to codebase to analyze")
    parser.add_argument("--format", choices=["taste", "claude", "cursor", "agents", "skills", "conventions", "all", "json"],
                        default="all", help="Output format")
    parser.add_argument("--output", "-o", default=None,
                        help="Output directory (default: <path>/.ai/)")
    parser.add_argument("command", nargs="?", default="extract",
                        choices=["extract", "scan"], help="Command to run")
    parser.add_argument("--feedback", "-f", default=None,
                        help="Record feedback: accept or reject a convention pattern (e.g., 'accept naming:snake_case' or 'reject naming:camelCase')")

    args = parser.parse_args()

    root = Path(args.path).resolve()
    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    # Detect language
    py_files = list(root.rglob("*.py"))
    py_files = [f for f in py_files if not any(
        part in {'.git', '__pycache__', '.venv', 'venv', 'env', 'node_modules',
                 'dist', 'build', '.eggs', 'site-packages', '.tox',
                 '.mypy_cache', '.pytest_cache', 'egg-info'}
        for part in f.parts
    )]

    ts_files = list(root.rglob("*.ts")) + list(root.rglob("*.tsx"))
    rs_files = list(root.rglob("*.rs"))
    go_files = list(root.rglob("*.go"))

    if len(py_files) > 0:
        language = "python"
    elif len(ts_files) > 0:
        language = "typescript"
    elif len(rs_files) > 0:
        language = "rust"
    elif len(go_files) > 0:
        language = "go"
    else:
        language = "python"  # fallback

    # Extract
    if language == "python" and HAS_LIBCST:
        extractor = PythonConventionExtractor(root)
    else:
        extractor = UniversalConventionExtractor(root, language)

    profile = extractor.extract()

    # ── Feedback loop ──
    if args.feedback:
        feedback_dir = root / ".ai" / "memory"
        feedback_dir.mkdir(parents=True, exist_ok=True)
        feedback_log = feedback_dir / "feedback-log.json"
        timestamp = datetime.now().isoformat()
        # Format: "accept naming:snake_case" or "reject naming:camelCase"
        fb_parts = args.feedback.split(" ", 1)
        action = fb_parts[0] if fb_parts[0] in ("accept", "reject") else "unknown"
        pattern = fb_parts[1] if len(fb_parts) > 1 else args.feedback

        # Load existing feedback
        feedback_data = []
        if feedback_log.exists():
            try:
                feedback_data = json.loads(feedback_log.read_text())
            except (json.JSONDecodeError, ValueError):
                feedback_data = []

        # Append new feedback entry
        entry = {
            "timestamp": timestamp,
            "action": action,
            "pattern": pattern,
            "session": len(feedback_data) + 1,
        }
        feedback_data.append(entry)
        feedback_log.write_text(json.dumps(feedback_data, indent=2))
        print(f"  Feedback recorded: {action} '{pattern}' (session {len(feedback_data)})", file=sys.stderr)

        # Neuro-symbolic RL: adjust confidence with time-weighted decay
        # Recent feedback matters more than old feedback
        from datetime import datetime as dt
        current_time = dt.now()
        for conv in profile.conventions:
            category = conv.category
            base_pattern = conv.pattern.split(" — ")[0].strip()
            conv_key = f"{category}:{base_pattern}"

            # Filter entries matching this convention, with time decay (weight halves every 7 days)
            weighted_accepts = 0.0
            weighted_rejects = 0.0
            for entry in feedback_data:
                # Match the qualified "category:pattern" key, or the bare pattern
                # for users who omit the category. Comparing against the raw
                # `pattern` argument instead matched EVERY convention, so
                # feedback aimed at one silently re-scored all the others.
                if entry["pattern"] in (conv_key, base_pattern):
                    try:
                        entry_time = dt.fromisoformat(entry["timestamp"])
                        days_old = (current_time - entry_time).days
                        weight = 0.5 ** (days_old / 7)  # half-life of 7 days
                    except (ValueError, TypeError):
                        weight = 1.0
                    if entry["action"] == "accept":
                        weighted_accepts += weight
                    elif entry["action"] == "reject":
                        weighted_rejects += weight

            total = weighted_accepts + weighted_rejects
            if total > 0.5:  # minimum threshold to adjust
                accept_ratio = weighted_accepts / total
                # Confidence = prior confidence adjusted by feedback, clamped to [0.1, 1.0]
                conv.confidence = min(1.0, max(0.1, conv.confidence * 0.7 + 0.3 * accept_ratio))
                # Convergence score: how settled the system is on this convention
                conv.confidence = round(conv.confidence, 2)

        # Print convergence summary
        accepted = sum(1 for e in feedback_data if e["action"] == "accept")
        rejected = sum(1 for e in feedback_data if e["action"] == "reject")
        total_fb = len(feedback_data)
        if total_fb > 0:
            convergence = accepted / total_fb
            print(f"  Convergence: {convergence:.0%} accept rate across {total_fb} signals", file=sys.stderr)

    # Output
    if args.command == "scan" or args.format == "json":
        print(json.dumps(profile.to_dict(), indent=2))
        return

    output_dir = Path(args.output) if args.output else root / ".ai"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "rules").mkdir(exist_ok=True)

    # Root-level files go to project root, .ai/ files go to .ai/
    root_files = {
        "agents": (format_agents_md, "AGENTS.md"),
        "claude": (format_claude_md, "CLAUDE.md"),
        "cursor": (format_cursorrules, ".cursorrules"),
    }
    ai_files = {
        "taste": (format_taste_md, "taste.md"),
        "skills": (format_skills, "skills/project-skills.md"),
        "conventions": (format_conventions_md, "rules/conventions.md"),
    }

    all_formats = {**root_files, **ai_files}

    if args.format == "all":
        for name, (formatter, relpath) in all_formats.items():
            if name in root_files:
                filepath = root / relpath
            else:
                filepath = output_dir / relpath
            filepath.parent.mkdir(parents=True, exist_ok=True)
            filepath.write_text(formatter(profile))
            try:
                display = filepath.relative_to(root)
            except ValueError:
                display = filepath
            print(f"  ✓ {display}")
    else:
        formatter, relpath = all_formats[args.format]
        if args.format in root_files:
            filepath = root / relpath
        else:
            filepath = output_dir / relpath
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(formatter(profile))
        try:
            display = filepath.relative_to(root)
        except ValueError:
            display = filepath
        print(f"  ✓ {display}")

    # Print summary
    print(f"\nExtracted {len(profile.conventions)} conventions from {profile.metadata.get('files_analyzed', 0)} files")


if __name__ == "__main__":
    main()