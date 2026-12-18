#!/usr/bin/env python3
"""
slop_python — Python AST/CST code-quality detector and shared hygiene/metrics rules.
"""
from __future__ import annotations

import ast as _ast
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    import libcst as cst
    from libcst.metadata import MetadataWrapper, PositionProvider
except ImportError:
    sys.stderr.write(
        "Error: libcst required. "
        "Run: uv pip install 'libcst>=1.0.0'  (or: pip3 install 'libcst>=1.0.0')\n"
    )
    raise SystemExit(1)

HAS_LIBCST = True

import config as _config  # noqa: E402
import scoring  # noqa: E402
import security_rules  # noqa: E402
from slop_models import (  # noqa: E402
    SlopFinding,
    SlopReport,
    check_formatting_consistency,
    check_function_metrics,
)

_NOQA = re.compile(
    r"#\s*noqa(?::\s*(?P<codes>[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*))?",
    re.IGNORECASE,
)

VAGUE_NAMES = {
    "data", "temp", "tmp", "stuff", "thing", "things",
    "foo", "bar", "baz", "qux", "my_func", "do_stuff", "do_thing",
    "helper", "helpers", "util", "utils",
}
_NUMBERED_SUFFIX = re.compile(r"^(?!.*\d.*\d)[a-z][a-z_]*[2-9]$")

_MOCK_KEYWORDS = ("mock", "stub", "patch", "fake", "mocker")
_ASSERT_KEYWORDS = (
    "assert ", "assertEqual", "assertTrue", "assertFalse", "assertRaises",
    "assertIn", "assertIsNone", "assertIsNotNone", "assert_called",
    "expect(", "verify(",
)


def _noqa_suppresses(line: str, code: str) -> bool:
    """Return True if `line` carries a bare `# noqa` or one listing `code`."""
    match = _NOQA.search(line)
    if not match:
        return False
    codes = match.group("codes")
    if not codes:
        return True
    return code.upper() in {c.strip().upper() for c in codes.split(",")}


def _check_docstring_coverage(
    funcs: list[_ast.AST],
    rel_path: str,
    min_doc: float,
    findings: list[SlopFinding],
) -> None:
    """Emit a file-level finding when public-function docstring coverage falls below `min_doc`."""
    public = [f for f in funcs if not f.name.startswith("_")]
    if len(public) < 5:
        return
    documented = sum(1 for f in public if _ast.get_docstring(f))
    cov = documented / len(public)
    if cov < min_doc:
        findings.append(
            SlopFinding(
                severity="low",
                category="docs",
                message=f"Low docstring coverage: {documented}/{len(public)} public functions ({cov:.0%})",
                file=rel_path,
                line=0,
                confidence=0.75,
            )
        )


def _check_typehint_coverage(
    funcs: list[_ast.AST],
    rel_path: str,
    min_type: float,
    findings: list[SlopFinding],
) -> None:
    """Emit a file-level finding when parameter type-hint coverage falls below `min_type`."""
    params = [
        arg
        for fn in funcs
        for arg in list(fn.args.args) + list(fn.args.kwonlyargs)
        if arg.arg not in ("self", "cls")
    ]
    if len(params) < 10:
        return
    annotated = sum(1 for arg in params if arg.annotation is not None)
    tcov = annotated / len(params)
    if tcov < min_type:
        findings.append(
            SlopFinding(
                severity="low",
                category="types",
                message=f"Low type-hint coverage: {annotated}/{len(params)} params annotated ({tcov:.0%})",
                file=rel_path,
                line=0,
                confidence=0.70,
            )
        )


def _record_import_aliases(node: _ast.AST, imported: dict[str, int]) -> None:
    """Record imported local names from one Import or ImportFrom AST node."""
    if isinstance(node, _ast.Import):
        for alias in node.names:
            imported[(alias.asname or alias.name).split(".")[0]] = node.lineno
    elif isinstance(node, _ast.ImportFrom) and node.module != "__future__":
        for alias in node.names:
            if alias.name != "*":
                imported[alias.asname or alias.name] = node.lineno


def _collect_imported_names(tree: _ast.AST) -> dict[str, int]:
    """Return `{local_name: lineno}` for all non-star, non-`__future__` imports."""
    imported: dict[str, int] = {}
    for node in _ast.walk(tree):
        _record_import_aliases(node, imported)
    return imported


def _root_attr_name(node: _ast.Attribute) -> str | None:
    """Walk an attribute chain to its base `Name.id`, or return None."""
    current: _ast.AST = node
    while isinstance(current, _ast.Attribute):
        current = current.value
    return current.id if isinstance(current, _ast.Name) else None


def _collect_used_names(tree: _ast.AST) -> set[str]:
    """Collect identifiers referenced by AST Name/Attribute nodes, strings, and `__all__`."""
    used: set[str] = set()
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Name):
            used.add(node.id)
        elif isinstance(node, _ast.Attribute):
            base = _root_attr_name(node)
            if base:
                used.add(base)
        elif isinstance(node, _ast.Constant) and isinstance(node.value, str):
            used.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", node.value))
    return used


def _collect_all_exports(tree: _ast.AST) -> set[str]:
    """Return string names exported via module-level `__all__`."""
    exports: set[str] = set()
    for node in _ast.walk(tree):
        if not isinstance(node, _ast.Assign):
            continue
        is_all = any(isinstance(t, _ast.Name) and t.id == "__all__" for t in node.targets)
        if is_all and isinstance(node.value, (_ast.List, _ast.Tuple)):
            exports.update(
                elt.value for elt in node.value.elts if isinstance(elt, _ast.Constant)
            )
    return exports


def _check_unused_imports(
    tree: _ast.AST,
    source: str,
    rel_path: str,
    findings: list[SlopFinding],
) -> None:
    """Flag unused imports while honouring `# noqa: F401`, `__all__`, and re-export shims."""
    if rel_path.endswith("__init__.py"):
        return
    imported = _collect_imported_names(tree)
    if not imported:
        return
    used = _collect_used_names(tree) | _collect_all_exports(tree)
    suppressed = {
        idx + 1 for idx, line in enumerate(source.splitlines()) if _noqa_suppresses(line, "F401")
    }
    unused = [
        (name, ln) for name, ln in imported.items() if ln not in suppressed and name not in used
    ]
    # Modules where >=60% of 5+ imports are unused are re-export shims (e.g. compat.py).
    if len(imported) >= 5 and len(unused) / len(imported) >= 0.6:
        return
    for name, lineno in unused:
        findings.append(
            SlopFinding(
                severity="low",
                category="convention",
                message=f"Unused import '{name}'",
                file=rel_path,
                line=lineno,
                confidence=0.80,
            )
        )


def python_hygiene_checks(
    source: str,
    rel_path: str,
    findings: list[SlopFinding],
    cfg: dict[str, Any] | None = None,
) -> None:
    """Run Python docstring coverage, type-hint coverage, and unused-import checks."""
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return
    cov_cfg = (cfg or {}).get("coverage", {})
    funcs = [
        n for n in _ast.walk(tree) if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))
    ]
    if "test" not in rel_path.lower():
        _check_docstring_coverage(funcs, rel_path, cov_cfg.get("min_docstring", 0.5), findings)
        _check_typehint_coverage(funcs, rel_path, cov_cfg.get("min_typehint", 0.5), findings)
    _check_unused_imports(tree, source, rel_path, findings)


def _vague_or_numbered_reason(name: str) -> str | None:
    """Return explanation if `name` is vague or numbered, otherwise None."""
    bare = name.strip("_").lower()
    if not bare or name.startswith("__"):
        return None
    if bare in VAGUE_NAMES:
        return "carries no domain meaning"
    if len(bare) > 3 and _NUMBERED_SUFFIX.match(bare):
        return "is a numbered variant — name it for what differs"
    return None


def check_naming_quality(source: str, rel_path: str, findings: list[SlopFinding]) -> None:
    """Flag semantically empty or numbered function/class names in non-test Python files."""
    if "test" in rel_path.lower() or "spec" in rel_path.lower():
        return
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return
    defs = (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)
    for node in _ast.walk(tree):
        if not isinstance(node, defs):
            continue
        reason = _vague_or_numbered_reason(node.name)
        if reason:
            findings.append(
                SlopFinding(
                    severity="low",
                    category="naming",
                    message=f"Identifier '{node.name}' {reason}",
                    file=rel_path,
                    line=getattr(node, "lineno", 0),
                    confidence=0.70,
                )
            )


def check_dead_code(source: str, rel_path: str, findings: list[SlopFinding]) -> None:
    """Flag unreachable statements following return/raise/break/continue."""
    if "test" in rel_path.lower() or "spec" in rel_path.lower():
        return
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return
    terminal = (_ast.Return, _ast.Raise, _ast.Break, _ast.Continue)
    for node in _ast.walk(tree):
        body = getattr(node, "body", None)
        if not isinstance(body, list):
            continue
        for idx, stmt in enumerate(body[:-1]):
            if isinstance(stmt, terminal):
                nxt = body[idx + 1]
                findings.append(
                    SlopFinding(
                        severity="medium",
                        category="dead_code",
                        message=(
                            f"Unreachable code after {type(stmt).__name__.lower()} "
                            f"on line {stmt.lineno}"
                        ),
                        file=rel_path,
                        line=getattr(nxt, "lineno", stmt.lineno),
                        confidence=0.90,
                    )
                )
                break


class PythonSlopDetector:
    """Detects quality, style, test-health, and security issues in Python code."""

    def __init__(self, root: Path, taste_profile: dict[str, Any]):
        self.root = root
        self.taste = taste_profile
        self.findings: list[SlopFinding] = []
        self.stats: dict[str, int] = defaultdict(int)
        self.cfg = _config.load(root)

    def analyze_files(self, files: list[Path]) -> SlopReport:
        """Analyze a set of Python files and return a scored SlopReport."""
        import analysis_cache

        report = SlopReport(project_name=self.root.name)
        cfg_fp = analysis_cache.config_fingerprint(self.cfg, self.taste)
        with analysis_cache.AnalysisCache() as cache:
            for filepath in files:
                if filepath.exists() and filepath.suffix == ".py":
                    report.files_analyzed.append(str(filepath.relative_to(self.root)))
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
        cache: Any = None,
        cfg_fp: str = "",
    ) -> None:
        """Analyze a single Python file with libcst and AST/Tree-sitter checks."""
        try:
            raw_bytes = filepath.read_bytes()
            source = raw_bytes.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except Exception:
            try:
                source = filepath.read_text()
                raw_bytes = source.encode("utf-8", errors="replace")
            except Exception:
                return

        rel_path = str(filepath.relative_to(self.root))
        cache_key = ""
        if cache is not None:
            cache_key = cache.make_key("python", cfg_fp, rel_path, raw_bytes)
            cached = cache.get(cache_key)
            if cached is not None:
                self.findings.extend(cached)
                return

        try:
            tree = cst.parse_module(source)
        except Exception:
            return

        start_idx = len(self.findings)
        is_test = "test" in filepath.name.lower() or "tests" in Path(rel_path).parts[:-1]

        visitor = PythonSlopVisitor(filepath, rel_path, is_test, self.findings, self.taste)
        MetadataWrapper(tree, unsafe_skip_copy=True).visit(visitor)

        if not is_test:
            import secret_engine
            self.findings.extend(security_rules.scan_python_security_ast(source, rel_path))
            existing_sec = {f.line for f in self.findings if f.file == rel_path and f.category == "security"}
            self.findings.extend(
                security_rules.scan_provider_secrets(source, rel_path, existing_lines=existing_sec)
            )
            existing_sec = {f.line for f in self.findings if f.file == rel_path and f.category == "security"}
            self.findings.extend(
                secret_engine.scan_bpe_and_encoded_secrets(source, rel_path, existing_lines=existing_sec)
            )

        check_function_metrics(source, "python", rel_path, self.findings, self.cfg)
        python_hygiene_checks(source, rel_path, self.findings, self.cfg)
        check_formatting_consistency(source, rel_path, self.findings)
        check_naming_quality(source, rel_path, self.findings)
        check_dead_code(source, rel_path, self.findings)

        if is_test:
            self._check_test_quality(filepath, tree, rel_path)

        if cache is not None and cache_key:
            cache.put(cache_key, self.findings[start_idx:])

    def _taste_mock_baseline(self) -> float:
        """Extract mock-to-assertion baseline from taste profile, defaulting to 0.5."""
        baseline = 0.5
        for conv in self.taste.get("conventions", []):
            pattern = conv.get("pattern", "")
            if "mock-to-assertion ratio" in pattern.lower():
                match = re.search(r"ratio:\s*([\d.]+)", pattern)
                if match:
                    baseline = float(match.group(1))
        return baseline if baseline > 0 else 0.5

    def _check_test_quality(self, filepath: Path, _tree: Any, rel_path: str) -> None:
        """Check test files for excessive mocking relative to assertions."""
        if "testing" in filepath.stem.lower() or "conftest" in filepath.stem.lower():
            return
        lines = filepath.read_text().splitlines()
        mock_lines = sum(
            1 for line in lines if any(kw in line.strip().lower() for kw in _MOCK_KEYWORDS)
        )
        assertion_lines = sum(
            1 for line in lines if any(kw in line.strip() for kw in _ASSERT_KEYWORDS)
        )
        if assertion_lines <= 0:
            return
        mock_ratio = mock_lines / assertion_lines
        baseline = self._taste_mock_baseline()
        if mock_ratio > baseline * 2.5:
            self.findings.append(
                SlopFinding(
                    severity="high" if mock_ratio > baseline * 2 else "medium",
                    category="mocking",
                    message=(
                        f"High mock-to-assertion ratio: {mock_ratio:.2f} "
                        f"(baseline: {baseline:.2f})"
                    ),
                    file=rel_path,
                    confidence=min(0.95, mock_ratio / (baseline * 3)),
                )
            )


class PythonSlopVisitor(cst.CSTVisitor):
    """Visits Python CST nodes and collects style and security findings."""

    METADATA_DEPENDENCIES = (PositionProvider,)
    FRAMEWORK_CAMEL = {
        "setUp", "tearDown", "setUpClass", "tearDownClass",
        "setUpModule", "tearDownModule", "asyncSetUp", "asyncTearDown",
    }
    _SUBPROCESS_CALLS = frozenset({
        "subprocess", "run", "Popen", "call", "check_call", "check_output",
    })
    _SECRET_KEYWORDS = ("PASSWORD", "SECRET", "API_KEY", "TOKEN", "PRIVATE_KEY")

    def __init__(
        self,
        filepath: Path,
        rel_path: str,
        is_test: bool,
        findings: list[SlopFinding],
        taste_profile: dict[str, Any],
    ):
        self.filepath = filepath
        self.rel_path = rel_path
        self.is_test = is_test
        self.findings = findings
        self.taste = taste_profile

    def _line(self, node: cst.CSTNode) -> int:
        """Return 1-indexed source line for a CST node."""
        try:
            return self.get_metadata(PositionProvider, node).start.line
        except Exception:
            return 0

    def visit_ImportFrom(self, node: cst.ImportFrom) -> None:
        """Hook preserved for visitor subclasses; mock ratio is computed post-parse."""
        _ = node

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        """Check function naming style against snake_case taste profile conventions."""
        name = node.name.value
        is_camel = (
            name not in self.FRAMEWORK_CAMEL
            and not name.startswith("_")
            and "_" not in name
            and len(name) > 3
            and name[0].islower()
            and any(ch.isupper() for ch in name)
        )
        if not is_camel:
            return
        for conv in self.taste.get("conventions", []):
            if conv.get("category") == "naming" and "snake_case" in conv.get("pattern", ""):
                self.findings.append(
                    SlopFinding(
                        severity="medium",
                        category="style",
                        message=f"Function '{name}' uses camelCase, project convention is snake_case",
                        file=self.rel_path,
                        line=self._line(node),
                        confidence=conv.get("confidence", 0.80),
                    )
                )

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        """Flag class names that do not start with an uppercase letter (PascalCase)."""
        name = node.name.value
        if name[0].islower():
            self.findings.append(
                SlopFinding(
                    severity="medium",
                    category="style",
                    message=f"Class '{name}' doesn't use PascalCase",
                    file=self.rel_path,
                    line=self._line(node),
                    confidence=0.90,
                )
            )

    @staticmethod
    def _is_truthy_literal(node: cst.BaseExpression) -> bool:
        """Return True for literal `True` or non-zero integer literals."""
        if isinstance(node, cst.Name):
            return node.value == "True"
        if isinstance(node, cst.Integer):
            try:
                return int(node.value, 0) != 0
            except ValueError:
                return False
        return False

    @classmethod
    def _has_shell_true(cls, node: cst.Call) -> bool:
        """Return True if a call passes `shell=True` as a keyword argument."""
        return any(
            arg.keyword is not None
            and isinstance(arg.keyword, cst.Name)
            and arg.keyword.value == "shell"
            and cls._is_truthy_literal(arg.value)
            for arg in node.args
        )

    @staticmethod
    def _non_empty_string_literal(node: cst.BaseExpression | None) -> bool:
        """Return True if `node` is a string literal with non-whitespace content."""
        if not isinstance(node, cst.SimpleString):
            return False
        try:
            value = node.evaluated_value
        except Exception:
            return False
        if isinstance(value, bytes):
            return bool(value.strip())
        return isinstance(value, str) and bool(value.strip())

    def _record_security(self, message: str, node: cst.CSTNode, confidence: float) -> None:
        """Append a high-severity security finding anchored at `node`."""
        self.findings.append(
            SlopFinding(
                severity="high",
                category="security",
                message=message,
                file=self.rel_path,
                line=self._line(node),
                confidence=confidence,
            )
        )

    def _check_secret_target(
        self,
        target: cst.BaseExpression,
        value: cst.BaseExpression | None,
        line_node: cst.CSTNode,
    ) -> None:
        """Flag hardcoded non-empty string secrets assigned to sensitive names."""
        if self.is_test or not isinstance(target, cst.Name):
            return
        target_name = target.value.upper()
        if any(sec in target_name for sec in self._SECRET_KEYWORDS) and self._non_empty_string_literal(value):
            self._record_security(
                f"Hardcoded secret detected in assignment to '{target_name}'",
                line_node,
                0.95,
            )

    def _check_attribute_call(self, func: cst.Attribute, node: cst.Call) -> None:
        """Inspect attribute calls like `builtins.eval` and `subprocess.run(..., shell=True)`."""
        if not isinstance(func.attr, cst.Name):
            return
        owner = func.value.value if isinstance(func.value, cst.Name) else ""
        attr = func.attr.value
        if owner in ("builtins", "__builtins__") and attr in ("eval", "exec"):
            self._record_security(f"Dangerous use of '{attr}()' — risk of code injection", node, 0.99)
        elif owner == "subprocess" and attr in self._SUBPROCESS_CALLS and self._has_shell_true(node):
            self._record_security(
                "Dangerous use of subprocess with shell=True — risk of command injection",
                node,
                0.95,
            )

    def visit_Call(self, node: cst.Call) -> None:
        """Detect dangerous builtin eval/exec and subprocess(..., shell=True) calls."""
        func = node.func
        if isinstance(func, cst.Name):
            if func.value in ("eval", "exec"):
                self._record_security(
                    f"Dangerous use of '{func.value}()' — risk of code injection", node, 0.99
                )
            elif func.value in self._SUBPROCESS_CALLS and self._has_shell_true(node):
                self._record_security(
                    "Dangerous use of subprocess with shell=True — risk of command injection",
                    node,
                    0.95,
                )
        elif isinstance(func, cst.Attribute):
            self._check_attribute_call(func, node)

    def visit_Assign(self, node: cst.Assign) -> None:
        """Detect hardcoded secrets in assignments while ignoring empty placeholders."""
        for target in node.targets:
            self._check_secret_target(target.target, node.value, node)

    def visit_AnnAssign(self, node: cst.AnnAssign) -> None:
        """Detect hardcoded secrets in type-annotated assignments."""
        self._check_secret_target(node.target, node.value, node)

    def visit_Try(self, node: cst.Try) -> None:
        """Flag bare `except:` clauses lacking a specific exception type."""
        for handler in node.handlers:
            if not handler.type:
                self.findings.append(
                    SlopFinding(
                        severity="high",
                        category="convention",
                        message="Bare 'except:' clause — catch specific exceptions",
                        file=self.rel_path,
                        line=self._line(node),
                        confidence=0.95,
                    )
                )
