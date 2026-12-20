#!/usr/bin/env python3
"""
slop_python_checks — LibCST Python AST visitor for style and security slop checks.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import libcst as cst
from libcst.metadata import PositionProvider

from slop_models import SlopFinding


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
        except (KeyError, AttributeError, ValueError):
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
        except (ValueError, SyntaxError, TypeError):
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
