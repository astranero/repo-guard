#!/usr/bin/env python3
"""
taste_python — LibCST-based Python convention extractor and AST visitor.
"""
from __future__ import annotations

import logging
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

_LOGGER = logging.getLogger(__name__)

try:
    import libcst as cst
except ImportError:
    sys.stderr.write(
        "Error: libcst required. "
        "Run: uv pip install 'libcst>=1.0.0'  (or: pip3 install 'libcst>=1.0.0')\n"
    )
    raise SystemExit(1)

HAS_LIBCST = True

import gitignore_filter  # noqa: E402
from taste_render import Convention, TasteProfile  # noqa: E402

_PY_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", ".env",
    "node_modules", "dist", "build", ".eggs", "site-packages",
    ".tox", ".mypy_cache", ".pytest_cache", "egg-info",
}

_STDLIB_MODULES = frozenset({
    "os", "sys", "json", "re", "pathlib", "typing", "collections",
    "functools", "itertools", "datetime", "math", "random", "io",
    "abc", "asyncio", "logging", "argparse", "subprocess", "shutil",
    "tempfile", "unittest", "pytest", "dataclasses", "enum", "copy",
    "hashlib", "base64", "urllib", "http", "socket", "threading",
    "multiprocessing", "queue", "signal", "time", "calendar",
    "decimal", "fractions", "statistics", "struct", "codecs",
    "csv", "configparser", "sqlite3", "xml", "html", "email",
    "mimetypes", "uuid", "secrets", "string", "textwrap",
    "warnings", "contextlib", "inspect", "traceback", "types",
    "weakref", "gc", "ctypes", "platform", "errno", "glob",
})


class PythonConventionExtractor:
    """Extracts coding conventions from Python codebases using LibCST."""

    def __init__(self, root: Path):
        self.root = root
        self.py_files: list[Path] = []
        self.conventions: list[Convention] = []
        self._stats: defaultdict[str, Counter[str]] = defaultdict(Counter)

    def discover_files(self) -> list[Path]:
        """Find all Python files, excluding common noise and gitignored paths."""
        self.py_files = gitignore_filter.walk_files(
            self.root,
            extensions={".py"},
            exclude_dirs=_PY_EXCLUDE_DIRS,
            respect_gitignore=True,
        )
        return self.py_files

    def extract(self) -> TasteProfile:
        """Run full Python convention extraction pipeline."""
        self.discover_files()
        if not self.py_files:
            return TasteProfile(
                project_name=self.root.name,
                language="python",
                conventions=[],
                metadata={"error": "No Python files found"},
            )

        for filepath in self.py_files:
            try:
                self._analyze_file(filepath)
            except (OSError, UnicodeDecodeError, cst.ParserSyntaxError, ValueError) as exc:
                _LOGGER.debug("Skipping %s during convention extraction: %s", filepath, exc)

        self._compute_conventions()
        return TasteProfile(
            project_name=self.root.name,
            language="python",
            conventions=self.conventions,
            metadata={
                "files_analyzed": len(self.py_files),
                "total_lines": self._count_lines(),
            },
        )

    def _count_lines(self) -> int:
        """Count total lines across discovered Python files."""
        return sum(len(f.read_text(encoding="utf-8", errors="replace").splitlines()) for f in self.py_files)

    def _analyze_file(self, filepath: Path) -> None:
        """Parse a single Python file and collect convention statistics."""
        try:
            source = filepath.read_text(encoding="utf-8")
            tree = cst.parse_module(source)
        except (OSError, UnicodeDecodeError, cst.ParserSyntaxError, ValueError) as exc:
            _LOGGER.debug("Failed to parse %s with libcst: %s", filepath, exc)
            return

        rel_path = filepath.relative_to(self.root)
        self._stats["files"]["total"] += 1
        is_test = "test" in filepath.name.lower() or "tests" in rel_path.parts[:-1]
        if is_test:
            self._stats["test_files"]["count"] += 1

        visitor = PythonFileVisitor(filepath, rel_path, is_test, self._stats)
        tree.visit(visitor)

    def _compute_conventions(self) -> None:
        """Synthesize confidence-weighted conventions from collected statistics."""
        self._add_import_conventions()
        self._add_naming_conventions()
        self._add_error_conventions()
        self._add_testing_conventions()
        self._add_doc_and_structure_conventions()

    def _add_import_conventions(self) -> None:
        """Derive absolute/relative and star-import conventions."""
        imp = self._stats["imports"]
        total = imp["absolute"] + imp["relative"]
        if total > 0:
            abs_ratio = imp["absolute"] / total
            if abs_ratio > 0.5:
                self.conventions.append(Convention(
                    category="imports",
                    pattern="Prefer absolute imports over relative",
                    evidence=f"{imp['absolute']} absolute vs {imp['relative']} relative",
                    confidence=abs_ratio,
                    sample_count=imp["absolute"],
                    total_count=total,
                ))
            elif abs_ratio < 0.3:
                self.conventions.append(Convention(
                    category="imports",
                    pattern="Prefer relative imports",
                    evidence=f"{imp['relative']} relative vs {imp['absolute']} absolute",
                    confidence=1 - abs_ratio,
                    sample_count=imp["relative"],
                    total_count=total,
                ))

        if imp["star_imports"] > 0 and total > 0:
            self.conventions.append(Convention(
                category="imports",
                pattern="Avoid 'import *' — use explicit imports",
                evidence=f"{imp['star_imports']} star imports found",
                confidence=min(0.95, imp["star_imports"] / max(1, total)),
                sample_count=imp["star_imports"],
                total_count=total,
            ))

    def _add_naming_conventions(self) -> None:
        """Derive function, class, and constant naming conventions."""
        naming = self._stats["naming"]
        total_funcs = naming["public_functions"] + naming["private_functions"]
        if total_funcs > 0:
            snake_ratio = naming["snake_case_functions"] / total_funcs
            if snake_ratio > 0.7:
                self.conventions.append(Convention(
                    category="naming",
                    pattern="Use snake_case for function names",
                    evidence=f"{naming['snake_case_functions']} of {total_funcs} functions use snake_case",
                    confidence=snake_ratio,
                    sample_count=naming["snake_case_functions"],
                    total_count=total_funcs,
                ))

        total_classes = naming["pascal_case_classes"] + naming["snake_case_classes"]
        if total_classes > 0:
            pascal_ratio = naming["pascal_case_classes"] / total_classes
            if pascal_ratio > 0.9:
                self.conventions.append(Convention(
                    category="naming",
                    pattern="Use PascalCase for class names",
                    evidence=f"{naming['pascal_case_classes']} of {total_classes} classes use PascalCase",
                    confidence=pascal_ratio,
                    sample_count=naming["pascal_case_classes"],
                    total_count=total_classes,
                ))

        if naming["constants"] > 0:
            self.conventions.append(Convention(
                category="naming",
                pattern="Use UPPER_SNAKE_CASE for constants",
                evidence=f"{naming['constants']} constants found",
                confidence=0.85 if naming["constants"] > 5 else 0.60,
                sample_count=naming["constants"],
                total_count=naming["constants"],
            ))

    def _add_error_conventions(self) -> None:
        """Derive exception handling conventions from try/except statistics."""
        err = self._stats["error_handling"]
        try_count = err["try_blocks"]
        if try_count <= 0:
            return
        if err["bare_except"] > 0:
            self.conventions.append(Convention(
                category="error_handling",
                pattern="Avoid bare 'except:' clauses — catch specific exceptions",
                evidence=f"{err['bare_except']} bare except clauses in {try_count} try blocks",
                confidence=min(0.95, err["bare_except"] / try_count),
                sample_count=err["bare_except"],
                total_count=try_count,
            ))

        custom_exc = sum(
            val for key, val in err.items()
            if key.startswith("except_") and key not in ("except_Exception", "except_BaseException")
        )
        if custom_exc > 0:
            self.conventions.append(Convention(
                category="error_handling",
                pattern="Use custom exception types for domain errors",
                evidence=f"{custom_exc} custom exception types caught across {try_count} try blocks",
                confidence=0.75 if custom_exc > 3 else 0.50,
                sample_count=custom_exc,
                total_count=try_count,
            ))

    def _add_testing_conventions(self) -> None:
        """Derive pytest, fixture, and mock-to-assertion ratio baselines."""
        tp = self._stats["test_patterns"]
        if tp["pytest_test_functions"] > 0:
            self.conventions.append(Convention(
                category="testing",
                pattern="Use pytest with test_ prefix for test functions",
                evidence=f"{tp['pytest_test_functions']} test functions found",
                confidence=0.90,
                sample_count=tp["pytest_test_functions"],
                total_count=tp["pytest_test_functions"],
            ))
        if tp["pytest_fixtures"] > 0:
            self.conventions.append(Convention(
                category="testing",
                pattern="Use pytest fixtures for test setup",
                evidence=f"{tp['pytest_fixtures']} fixtures found",
                confidence=0.85,
                sample_count=tp["pytest_fixtures"],
                total_count=tp["pytest_fixtures"],
            ))
        if tp["assertions"] > 0:
            mock_ratio = tp["mock_imports"] / tp["assertions"]
            self.conventions.append(Convention(
                category="testing",
                pattern=f"Mock-to-assertion ratio: {mock_ratio:.2f} (baseline)",
                evidence=f"{tp['mock_imports']} mock imports / {tp['assertions']} assertions",
                confidence=0.80,
                sample_count=tp["mock_imports"],
                total_count=tp["assertions"],
            ))

    def _add_doc_and_structure_conventions(self) -> None:
        """Derive comment density, class/function ratio, and test file naming conventions."""
        total_lines = self._count_lines()
        comment_lines = self._stats["comments"]["lines"]
        if total_lines > 0:
            comment_ratio = comment_lines / total_lines
            self.conventions.append(Convention(
                category="documentation",
                pattern="Comment density baseline",
                evidence=f"{comment_lines} comment lines out of {total_lines} total lines ({comment_ratio:.1%})",
                confidence=0.85,
                sample_count=comment_lines,
                total_count=total_lines,
            ))

        st = self._stats["structure"]
        if st["classes"] > 0 and st["functions"] > 0:
            class_func_ratio = st["classes"] / st["functions"]
            if class_func_ratio < 0.3:
                self.conventions.append(Convention(
                    category="structure",
                    pattern="Prefer functions over classes (functional style)",
                    evidence=f"{st['classes']} classes / {st['functions']} functions = {class_func_ratio:.2f} ratio",
                    confidence=0.80,
                    sample_count=st["classes"],
                    total_count=st["classes"] + st["functions"],
                ))

        total_tests = st["test_file_prefix"] + st["test_file_suffix"]
        if total_tests > 0 and st["test_file_prefix"] > st["test_file_suffix"]:
            self.conventions.append(Convention(
                category="structure",
                pattern="Use test_ prefix for test files",
                evidence=f"{st['test_file_prefix']} files with test_ prefix vs {st['test_file_suffix']} with _test suffix",
                confidence=st["test_file_prefix"] / total_tests,
                sample_count=st["test_file_prefix"],
                total_count=total_tests,
            ))


class PythonFileVisitor(cst.CSTVisitor):
    """Visits a single Python CST and tallies style, import, error, and test statistics."""

    def __init__(
        self,
        filepath: Path,
        rel_path: Path,
        is_test: bool,
        stats: defaultdict[str, Counter[str]],
    ):
        self.filepath = filepath
        self.rel_path = rel_path
        self.is_test = is_test
        self.stats = stats

    def visit_ImportFrom(self, node: cst.ImportFrom) -> None:
        """Tally relative/absolute, star, stdlib/third-party, and test-framework imports."""
        self.stats["imports"]["relative" if node.relative else "absolute"] += 1
        if node.names and isinstance(node.names, cst.ImportStar):
            self.stats["imports"]["star_imports"] += 1
        if not node.module:
            return
        mod_name = self._get_module_name(node.module)
        self._note_test_framework_import(mod_name)
        if not node.relative and mod_name:
            bucket = "stdlib" if self._is_stdlib(mod_name) else "third_party"
            self.stats["imports"][bucket] += 1

    def visit_Import(self, node: cst.Import) -> None:
        """Tally absolute, stdlib/third-party, and test-framework direct imports."""
        self.stats["imports"]["absolute"] += 1
        for alias in node.names:
            mod_name = self._get_module_name(alias.name)
            self._note_test_framework_import(mod_name)
            bucket = "stdlib" if self._is_stdlib(mod_name) else "third_party"
            self.stats["imports"][bucket] += 1

    def _note_test_framework_import(self, mod_name: str) -> None:
        """Tally unittest and mock imports from a dotted module name."""
        if not mod_name:
            return
        if "unittest" in mod_name:
            self.stats["test_patterns"]["unittest_usage"] += 1
        if "mock" in mod_name.lower():
            self.stats["test_patterns"]["mock_imports"] += 1

    def _get_module_name(self, node: Any) -> str:
        """Extract a dotted module name from a LibCST Name or Attribute node."""
        if isinstance(node, cst.Name):
            return node.value
        if not isinstance(node, cst.Attribute):
            return ""
        parts: list[str] = []
        current: Any = node
        while isinstance(current, cst.Attribute):
            if isinstance(current.attr, cst.Name):
                parts.append(current.attr.value)
            current = current.value
        if isinstance(current, cst.Name):
            parts.append(current.value)
        return ".".join(reversed(parts))

    def _is_stdlib(self, module_name: str) -> bool:
        """Return True if the top-level package belongs to the Python standard library."""
        return module_name.split(".")[0] in _STDLIB_MODULES

    def _classify_function_name(self, name: str) -> None:
        """Classify function visibility and casing style."""
        vis = "private_functions" if name.startswith("_") else "public_functions"
        self.stats["naming"][vis] += 1
        bare = name.lstrip("_")
        if not bare:
            return
        if bare[0].isupper():
            self.stats["naming"]["pascal_case_functions"] += 1
        elif bare == bare.lower():
            self.stats["naming"]["snake_case_functions"] += 1
        else:
            self.stats["naming"]["camel_case_functions"] += 1

    def _record_test_function(self, node: cst.FunctionDef, name: str) -> None:
        """Count pytest test functions, classes, and `@fixture` decorators."""
        if name.startswith("test_"):
            self.stats["test_patterns"]["pytest_test_functions"] += 1
        elif name.startswith("Test"):
            self.stats["test_patterns"]["pytest_test_classes"] += 1
        for decorator in node.decorators:
            if isinstance(decorator.decorator, cst.Name) and decorator.decorator.value == "fixture":
                self.stats["test_patterns"]["pytest_fixtures"] += 1

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        """Collect function counts, naming style, and test/fixture usage."""
        name = node.name.value
        self.stats["structure"]["functions"] += 1
        self._classify_function_name(name)
        if self.is_test:
            self._record_test_function(node, name)

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        """Collect class counts and PascalCase vs snake_case naming."""
        name = node.name.value
        self.stats["structure"]["classes"] += 1
        bucket = "pascal_case_classes" if name[0].isupper() else "snake_case_classes"
        self.stats["naming"][bucket] += 1

    def _record_except_handler(self, handler: cst.ExceptHandler) -> None:
        """Record bare or typed exception handlers for one except clause."""
        if not handler.type:
            self.stats["error_handling"]["bare_except"] += 1
            return
        if isinstance(handler.type, cst.Name):
            self.stats["error_handling"][f"except_{handler.type.value}"] += 1
        elif isinstance(handler.type, cst.Tuple):
            for elt in handler.type.elements:
                if isinstance(elt, cst.Name):
                    self.stats["error_handling"][f"except_{elt.value}"] += 1

    def visit_Try(self, node: cst.Try) -> None:
        """Tally try blocks, except handlers, and finally blocks."""
        self.stats["error_handling"]["try_blocks"] += 1
        for handler in node.handlers:
            self._record_except_handler(handler)
        if node.finalbody:
            self.stats["error_handling"]["finally_blocks"] += 1

    def visit_Raise(self, node: cst.Raise) -> None:
        """Count raise statements."""
        _ = node
        self.stats["error_handling"]["raise_statements"] += 1

    def visit_With(self, node: cst.With) -> None:
        """Count context-manager `with` statements."""
        _ = node
        self.stats["error_handling"]["context_managers"] += 1

    def visit_Assign(self, node: cst.Assign) -> None:
        """Count UPPER_SNAKE constants and snake_case variable assignments."""
        for target in node.targets:
            if not isinstance(target.target, cst.Name):
                continue
            name = target.target.value
            if name.isupper():
                self.stats["naming"]["constants"] += 1
            elif "_" in name:
                self.stats["naming"]["snake_case_vars"] += 1

    def visit_Assert(self, node: cst.Assert) -> None:
        """Count pytest `assert` statements in test files."""
        _ = node
        if self.is_test:
            self.stats["test_patterns"]["assertions"] += 1

    def visit_Call(self, node: cst.Call) -> None:
        """Count unittest-style `assert*()` calls in test files."""
        if not self.is_test:
            return
        fname = ""
        if isinstance(node.func, cst.Name):
            fname = node.func.value
        elif isinstance(node.func, cst.Attribute) and isinstance(node.func.attr, cst.Name):
            fname = node.func.attr.value
        if fname.startswith("assert") and fname != "assert":
            self.stats["test_patterns"]["assertions"] += 1

    def visit_Module(self, node: cst.Module) -> None:
        """Classify module filename patterns (`test_*`, `*_test`, `__init__`, `conftest`)."""
        _ = node
        filename = self.filepath.stem
        if filename.startswith("test_"):
            self.stats["structure"]["test_file_prefix"] += 1
        elif filename.endswith("_test"):
            self.stats["structure"]["test_file_suffix"] += 1
        elif filename == "__init__":
            self.stats["structure"]["init_files"] += 1
        elif filename == "conftest":
            self.stats["structure"]["conftest_files"] += 1
