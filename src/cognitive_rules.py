#!/usr/bin/env python3
"""
cognitive_rules — Shared SonarSource Cognitive Complexity models, Python AST engine,
and Tree-sitter node-classification helpers.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any

# ─── Shared data model ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class CognitiveMetric:
    """Cognitive complexity measurement for a single top-level function or method."""

    name: str
    line: int
    cognitive_complexity: int

    def to_dict(self) -> dict[str, object]:
        """Serialize metric to the plain dict shape used by detector callers."""
        return {
            "name": self.name,
            "line": self.line,
            "cognitive_complexity": self.cognitive_complexity,
        }


def count_operator_sequences(ops: list[str]) -> int:
    """Return +1 for the first logical operator and +1 on every operator change."""
    if not ops:
        return 0
    sequences = 1
    prev = ops[0]
    for op in ops[1:]:
        if op != prev:
            sequences += 1
            prev = op
    return sequences


# ─── Python AST implementation ───────────────────────────────────────────────


def _is_elif_node(node: ast.If, source_lines: list[bytes]) -> bool:
    """Distinguish `elif cond:` from `else:\\n    if cond:` in Python's AST."""
    if node.lineno <= 0 or node.lineno > len(source_lines):
        return False
    line_bytes = source_lines[node.lineno - 1]
    return line_bytes[node.col_offset:].startswith(b"elif")


def _extract_py_bool_chain(
    node: ast.BoolOp,
    ops: list[str],
    leaves: list[ast.AST],
) -> None:
    """Collect left-to-right logical operators and non-BoolOp leaf operands."""
    op_name = "and" if isinstance(node.op, ast.And) else "or"
    for idx, value in enumerate(node.values):
        if idx > 0:
            ops.append(op_name)
        if isinstance(value, ast.BoolOp):
            _extract_py_bool_chain(value, ops, leaves)
        else:
            leaves.append(value)


def _py_call_target_name(call: ast.Call) -> str | None:
    """Return the called function/method name if it can be a direct self-call."""
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        if func.value.id in ("self", "cls"):
            return func.attr
    return None


class _PythonCognitiveCalculator:
    """Compute SonarSource Cognitive Complexity for one Python function/method."""

    def __init__(self, source_lines: list[bytes], func_name: str) -> None:
        self._source_lines = source_lines
        self._active_names: list[str] = [func_name]
        self._recursive_names: set[str] = set()
        self.score = 0
        self._handlers: dict[type[ast.AST], object] = self._build_handlers()

    def _build_handlers(self) -> dict[type[ast.AST], object]:
        handlers: dict[type[ast.AST], object] = {
            ast.If: self._visit_if_stmt,
            ast.For: self._visit_loop,
            ast.AsyncFor: self._visit_loop,
            ast.While: self._visit_loop,
            ast.Try: self._visit_try,
            ast.IfExp: self._visit_ternary,
            ast.BoolOp: self._visit_bool_op,
            ast.FunctionDef: self._visit_nested_func,
            ast.AsyncFunctionDef: self._visit_nested_func,
            ast.Lambda: self._visit_lambda,
            ast.ClassDef: self._visit_nested_class,
        }
        if hasattr(ast, "TryStar"):
            handlers[ast.TryStar] = self._visit_try
        if hasattr(ast, "Match"):
            handlers[ast.Match] = self._visit_match
        return handlers

    def compute(self, body: list[ast.stmt]) -> int:
        """Evaluate all statements in a function body starting at nesting 0."""
        self._visit_stmts(body, nesting=0)
        return self.score + len(self._recursive_names)

    def _visit_stmts(self, stmts: list[ast.stmt], nesting: int) -> None:
        for stmt in stmts:
            self._visit(stmt, nesting)

    def _visit(self, node: ast.AST, nesting: int) -> None:
        handler = self._handlers.get(type(node))
        if handler is not None:
            handler(node, nesting)  # type: ignore[operator]
        else:
            self._visit_default(node, nesting)

    def _visit_if_stmt(self, node: ast.If, nesting: int) -> None:
        self._visit_if(node, nesting, is_elif=False)

    def _visit_if(self, node: ast.If, nesting: int, is_elif: bool) -> None:
        self.score += 1 if is_elif else (1 + nesting)
        self._visit(node.test, nesting)
        self._visit_stmts(node.body, nesting + 1)
        if not node.orelse:
            return
        if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
            if _is_elif_node(node.orelse[0], self._source_lines):
                self._visit_if(node.orelse[0], nesting, is_elif=True)
                return
        # Plain `else:` is a hybrid increment (+1, no nesting penalty) with nested body.
        self.score += 1
        self._visit_stmts(node.orelse, nesting + 1)

    def _visit_loop(self, node: ast.AST, nesting: int) -> None:
        self.score += 1 + nesting
        if isinstance(node, (ast.For, ast.AsyncFor)):
            self._visit(node.target, nesting)
            self._visit(node.iter, nesting)
        else:
            self._visit(node.test, nesting)  # type: ignore[attr-defined]
        self._visit_stmts(node.body, nesting + 1)  # type: ignore[attr-defined]
        orelse = getattr(node, "orelse", None)
        if orelse:
            self.score += 1
            self._visit_stmts(orelse, nesting + 1)

    def _visit_try(self, node: ast.AST, nesting: int) -> None:
        # `try:` and `finally:` neither increment nor increase nesting depth.
        self._visit_stmts(node.body, nesting)  # type: ignore[attr-defined]
        for handler in getattr(node, "handlers", ()):
            self.score += 1 + nesting
            if handler.type is not None:
                self._visit(handler.type, nesting)
            self._visit_stmts(handler.body, nesting + 1)
        orelse = getattr(node, "orelse", None)
        if orelse:
            self.score += 1
            self._visit_stmts(orelse, nesting + 1)
        finalbody = getattr(node, "finalbody", None)
        if finalbody:
            self._visit_stmts(finalbody, nesting)

    def _visit_match(self, node: ast.AST, nesting: int) -> None:
        # `match` is counted once for the whole block, not per `case`.
        self.score += 1 + nesting
        self._visit(node.subject, nesting)  # type: ignore[attr-defined]
        for case in getattr(node, "cases", ()):
            if case.guard is not None:
                self._visit(case.guard, nesting + 1)
            self._visit_stmts(case.body, nesting + 1)

    def _visit_ternary(self, node: ast.IfExp, nesting: int) -> None:
        self.score += 1 + nesting
        self._visit(node.test, nesting + 1)
        self._visit(node.body, nesting + 1)
        self._visit(node.orelse, nesting + 1)

    def _visit_bool_op(self, node: ast.BoolOp, nesting: int) -> None:
        ops: list[str] = []
        leaves: list[ast.AST] = []
        _extract_py_bool_chain(node, ops, leaves)
        self.score += count_operator_sequences(ops)
        for leaf in leaves:
            self._visit(leaf, nesting)

    def _visit_nested_func(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        nesting: int,
    ) -> None:
        for dec in node.decorator_list:
            self._visit(dec, nesting)
        self._active_names.append(node.name)
        self._visit_stmts(node.body, nesting + 1)
        self._active_names.pop()

    def _visit_lambda(self, node: ast.Lambda, nesting: int) -> None:
        self._visit(node.body, nesting + 1)

    def _visit_nested_class(self, node: ast.ClassDef, nesting: int) -> None:
        self._visit_stmts(node.body, nesting + 1)

    def _visit_default(self, node: ast.AST, nesting: int) -> None:
        if isinstance(node, ast.Call):
            target = _py_call_target_name(node)
            if target is not None and target in self._active_names:
                self._recursive_names.add(target)
        for child in ast.iter_child_nodes(node):
            self._visit(child, nesting)


def _collect_python_top_functions(
    stmts: list[ast.stmt],
    source_lines: list[bytes],
    out: list[CognitiveMetric],
) -> None:
    """Walk module and class bodies to measure top-level functions and methods."""
    for stmt in stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            calc = _PythonCognitiveCalculator(source_lines, stmt.name)
            score = calc.compute(stmt.body)
            out.append(CognitiveMetric(stmt.name, stmt.lineno, score))
        elif isinstance(stmt, ast.ClassDef):
            _collect_python_top_functions(stmt.body, source_lines, out)


def analyze_python(source: str) -> list[dict[str, object]]:
    """Compute SonarSource Cognitive Complexity for each Python function/method.

    Returns a list of dicts `{name, line, cognitive_complexity}`. Never raises
    on syntax errors.
    """
    if not source:
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    source_lines = source.encode("utf-8").splitlines()
    metrics: list[CognitiveMetric] = []
    _collect_python_top_functions(tree.body, source_lines, metrics)
    return [m.to_dict() for m in metrics]


# ─── Tree-sitter node-type sets & CST helpers ────────────────────────────────

IF_TYPES = {"if_statement", "if_expression", "if", "unless"}
ELIF_TYPES = {"elif_clause", "elsif", "else_if_clause", "elseif_clause"}
ELSE_TYPES = {"else_clause", "else"}

LOOP_TYPES = {
    "for_statement", "for_in_statement", "for_of_statement", "for_expression",
    "enhanced_for_statement", "foreach_statement", "for_range_loop",
    "while_statement", "while_expression", "while", "until",
    "loop_expression", "repeat_statement",
}
DO_TYPES = {"do_statement", "do_while_statement"}

SWITCH_TYPES = {
    "switch_statement", "switch_expression",
    "expression_switch_statement", "type_switch_statement", "select_statement",
    "match_statement", "match_expression", "case", "case_match", "when_expression",
}

CATCH_TYPES = {
    "catch_clause", "catch_block", "except_clause", "rescue", "rescue_clause",
}

TERNARY_TYPES = {"conditional_expression", "ternary_expression"}

GOTO_TYPES = {"goto_statement", "goto_expression"}
JUMP_TYPES = {
    "break_statement", "continue_statement",
    "break_expression", "continue_expression",
    "control_transfer_statement",
}
LABEL_CHILD_TYPES = {
    "statement_identifier", "label", "label_name",
    "identifier", "simple_identifier",
}

NESTED_FUNC_TYPES = {
    "function_definition", "function_declaration", "function_item",
    "method_declaration", "method_definition", "function",
    "arrow_function", "function_expression", "lambda", "lambda_expression",
    "lambda_literal", "closure_expression", "func_literal",
    "anonymous_function", "anonymous_method_expression", "do_block",
}

PAREN_TYPES = {"parenthesized_expression", "parenthesized", "grouping"}
LOGICAL_NODE_TYPES = {
    "binary_expression", "boolean_operator", "binary",
    "conjunction_expression", "disjunction_expression",
    "binary_operation", "logical_expression",
}
LOGICAL_OPS = {"&&": "&&", "||": "||", "and": "&&", "or": "||"}

CALL_NODE_TYPES = {
    "call_expression", "call", "method_invocation",
    "function_call_expression", "member_call_expression",
    "invocation_expression", "method_call",
}

MEMBER_CALLEE_TYPES = {
    "member_expression", "field_expression", "selector_expression",
    "attribute", "scoped_identifier", "navigation_expression",
}

BODY_FIELD_FALLBACKS = {
    "block", "compound_statement", "statement_block",
    "function_body", "body", "body_statement", "suite",
    "control_structure_body",
}


def node_key(node: Any) -> tuple[int, int, str]:
    """Return stable value identity for a Tree-sitter node across wrapper instances."""
    return (node.start_byte, node.end_byte, node.type)


def node_text(node: Any, source: bytes) -> str:
    """Decode UTF-8 source slice corresponding to `node`."""
    return source[node.start_byte:node.end_byte].decode("utf-8", "replace")


def named_children(node: Any) -> list[Any]:
    """Return non-comment named children of a Tree-sitter node."""
    return [c for c in node.children if c.is_named and c.type != "comment"]


def unwrap_parens(node: Any) -> Any:
    """Strip surrounding single-child parenthesized grouping expressions."""
    while node is not None and node.type in PAREN_TYPES:
        named = named_children(node)
        if len(named) != 1:
            break
        node = named[0]
    return node


def logical_op_of(node: Any, source: bytes) -> str | None:
    """Return normalized logical operator (`&&` or `||`) if node is binary logical."""
    if node is None or node.type not in LOGICAL_NODE_TYPES:
        return None
    if node.type == "conjunction_expression":
        return "&&"
    if node.type == "disjunction_expression":
        return "||"
    op_node = node.child_by_field_name("operator")
    if op_node is not None:
        return LOGICAL_OPS.get(node_text(op_node, source).strip())
    for child in node.children:
        if not child.is_named:
            norm = LOGICAL_OPS.get(node_text(child, source).strip())
            if norm is not None:
                return norm
    return None


def logical_operands(node: Any) -> tuple[Any, Any]:
    """Return `(left, right)` child nodes for a binary logical expression."""
    left = node.child_by_field_name("left")
    right = node.child_by_field_name("right")
    if left is not None and right is not None:
        return left, right
    named = named_children(node)
    if len(named) >= 2:
        return named[0], named[-1]
    return None, None


def extract_ts_bool_chain(node: Any, source: bytes, ops: list[str], leaves: list[Any]) -> None:
    """Collect left-to-right logical operators across a Tree-sitter expression."""
    unwrapped = unwrap_parens(node)
    op = logical_op_of(unwrapped, source)
    if op is None:
        leaves.append(unwrapped)
        return
    left, right = logical_operands(unwrapped)
    if left is not None:
        extract_ts_bool_chain(left, source, ops, leaves)
    ops.append(op)
    if right is not None:
        extract_ts_bool_chain(right, source, ops, leaves)


def has_jump_label(node: Any) -> bool:
    """Return True if a break/continue statement targets an explicit label."""
    if node.type in ("break_expression", "continue_expression"):
        # In Rust, `break expr` returns a value; only a `label` child (`'outer`) is labeled.
        return any(c.type == "label" for c in node.children)
    if node.type == "control_transfer_statement":
        tokens = [c.type for c in node.children if not c.is_named]
        if not any(t in ("break", "continue") for t in tokens):
            return False
        return any(c.type in ("simple_identifier", "identifier", "label") for c in node.children)
    return any(c.is_named and c.type in LABEL_CHILD_TYPES for c in node.children)


def is_swift_do_catch(node: Any) -> bool:
    """Distinguish Swift `do { } catch { }` from C-family `do { } while (cond)`."""
    return any(c.type in CATCH_TYPES for c in node.children)


def go_receiver_name(fn_node: Any, source: bytes) -> str | None:
    """Return the receiver identifier name for a Go `method_declaration`, if any."""
    receiver = fn_node.child_by_field_name("receiver")
    if receiver is None:
        return None
    stack = [receiver]
    while stack:
        cur = stack.pop(0)
        if cur.type == "identifier":
            return node_text(cur, source)
        stack.extend(cur.children)
    return None


def resolve_callee_node(call_node: Any) -> Any:
    """Extract the callee subnode of a Tree-sitter call expression."""
    callee = call_node.child_by_field_name("function") or call_node.child_by_field_name("method")
    if callee is not None:
        return callee
    named = named_children(call_node)
    return named[0] if named else None


def ts_call_target_name(node: Any, source: bytes, receiver_names: set[str]) -> str | None:
    """Return the invoked function/method name if it matches a direct self-call."""
    if node.type == "method_invocation":
        obj = node.child_by_field_name("object")
        name_node = node.child_by_field_name("name")
        if name_node is None:
            return None
        if obj is None or node_text(obj, source) in receiver_names:
            return node_text(name_node, source)
        return None

    callee = resolve_callee_node(node)
    if callee is None:
        return None
    if callee.type in ("identifier", "simple_identifier", "field_identifier"):
        return node_text(callee, source)
    if callee.type in MEMBER_CALLEE_TYPES:
        parts = named_children(callee)
        if len(parts) >= 2 and node_text(parts[0], source) in receiver_names:
            return node_text(parts[-1], source)
    return None


def function_body(node: Any) -> Any:
    """Return the body child of a Tree-sitter function or loop node, if present."""
    body = node.child_by_field_name("body")
    if body is not None:
        return body
    for child in node.children:
        if child.type in BODY_FIELD_FALLBACKS:
            return child
    return None
