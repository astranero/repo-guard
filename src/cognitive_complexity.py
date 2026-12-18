#!/usr/bin/env python3
"""
cognitive_complexity — exact SonarSource Cognitive Complexity (G. Ann Campbell).

Implements the SonarSource Cognitive Complexity specification across both Python
(via stdlib `ast` with source-token `elif` discrimination) and 35+ Tree-sitter
languages (via `ts_engine`).

Specification summary:
  - Structural breaks (`if`, ternary `? :`, `switch`/`match` counted once per
    block rather than per case, `for`/`foreach`/`while`/`do-while`/`loop`,
    `catch`/`except`/`rescue`): `+1 + nesting_level`, and increase nesting for
    their body.
  - Hybrid constructs (`else`, `elif`/`elsif`/`elseif`, `else if`): `+1` flat
    (no nesting penalty for themselves), and increase nesting for their body.
  - Fundamental jumps to labels (`goto LABEL`, labeled `break LABEL`, labeled
    `continue LABEL`): `+1` flat (no nesting penalty).
  - Binary logical operator sequences (`and`/`or`, `&&`/`||`): `+1` for each
    homogeneous sequence, `+1` whenever the operator changes (`a && b && c` = +1,
    `a && b || c` = +2, `a && !(b && c)` = +2). Null-coalescing (`??`) is ignored.
  - Nested functions, lambdas, closures, and anonymous classes: `+0` increment
    for themselves, `+1` nesting level for control flow inside them.
  - Direct recursion (a function calling itself by name): `+1` flat once per
    function.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass

import ts_engine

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


def _count_operator_sequences(ops: list[str]) -> int:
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
        self.score += _count_operator_sequences(ops)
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


# ─── Tree-sitter multi-language implementation ───────────────────────────────

_IF_TYPES = {"if_statement", "if_expression", "if", "unless"}
_ELIF_TYPES = {"elif_clause", "elsif", "else_if_clause", "elseif_clause"}
_ELSE_TYPES = {"else_clause", "else"}

_LOOP_TYPES = {
    "for_statement", "for_in_statement", "for_of_statement", "for_expression",
    "enhanced_for_statement", "foreach_statement", "for_range_loop",
    "while_statement", "while_expression", "while", "until",
    "loop_expression", "repeat_statement",
}
_DO_TYPES = {"do_statement", "do_while_statement"}

_SWITCH_TYPES = {
    "switch_statement", "switch_expression",
    "expression_switch_statement", "type_switch_statement", "select_statement",
    "match_statement", "match_expression", "case", "case_match", "when_expression",
}

_CATCH_TYPES = {
    "catch_clause", "catch_block", "except_clause", "rescue", "rescue_clause",
}

_TERNARY_TYPES = {"conditional_expression", "ternary_expression"}

_GOTO_TYPES = {"goto_statement", "goto_expression"}
_JUMP_TYPES = {
    "break_statement", "continue_statement",
    "break_expression", "continue_expression",
    "control_transfer_statement",
}
_LABEL_CHILD_TYPES = {
    "statement_identifier", "label", "label_name",
    "identifier", "simple_identifier",
}

_NESTED_FUNC_TYPES = {
    "function_definition", "function_declaration", "function_item",
    "method_declaration", "method_definition", "function",
    "arrow_function", "function_expression", "lambda", "lambda_expression",
    "lambda_literal", "closure_expression", "func_literal",
    "anonymous_function", "anonymous_method_expression", "do_block",
}

_PAREN_TYPES = {"parenthesized_expression", "parenthesized", "grouping"}
_LOGICAL_NODE_TYPES = {
    "binary_expression", "boolean_operator", "binary",
    "conjunction_expression", "disjunction_expression",
    "binary_operation", "logical_expression",
}
_LOGICAL_OPS = {"&&": "&&", "||": "||", "and": "&&", "or": "||"}

_CALL_NODE_TYPES = {
    "call_expression", "call", "method_invocation",
    "function_call_expression", "member_call_expression",
    "invocation_expression", "method_call",
}

_MEMBER_CALLEE_TYPES = {
    "member_expression", "field_expression", "selector_expression",
    "attribute", "scoped_identifier", "navigation_expression",
}

_BODY_FIELD_FALLBACKS = {
    "block", "compound_statement", "statement_block",
    "function_body", "body", "body_statement", "suite",
    "control_structure_body",
}


def _node_key(node) -> tuple[int, int, str]:
    """Stable value identity for a Tree-sitter node across wrapper instances."""
    return (node.start_byte, node.end_byte, node.type)


def _node_text(node, source: bytes) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8", "replace")


def _named_children(node) -> list:
    return [c for c in node.children if c.is_named and c.type != "comment"]


def _unwrap_parens(node):
    while node is not None and node.type in _PAREN_TYPES:
        named = _named_children(node)
        if len(named) != 1:
            break
        node = named[0]
    return node


def _logical_op_of(node, source: bytes) -> str | None:
    """Return normalized logical operator ('&&' or '||') if node is binary logical."""
    if node is None or node.type not in _LOGICAL_NODE_TYPES:
        return None
    if node.type == "conjunction_expression":
        return "&&"
    if node.type == "disjunction_expression":
        return "||"
    op_node = node.child_by_field_name("operator")
    if op_node is not None:
        return _LOGICAL_OPS.get(_node_text(op_node, source).strip())
    for child in node.children:
        if not child.is_named:
            norm = _LOGICAL_OPS.get(_node_text(child, source).strip())
            if norm is not None:
                return norm
    return None


def _logical_operands(node) -> tuple:
    left = node.child_by_field_name("left")
    right = node.child_by_field_name("right")
    if left is not None and right is not None:
        return left, right
    named = _named_children(node)
    if len(named) >= 2:
        return named[0], named[-1]
    return None, None


def _extract_ts_bool_chain(node, source: bytes, ops: list[str], leaves: list) -> None:
    """Collect left-to-right logical operators across a Tree-sitter expression."""
    unwrapped = _unwrap_parens(node)
    op = _logical_op_of(unwrapped, source)
    if op is None:
        leaves.append(unwrapped)
        return
    left, right = _logical_operands(unwrapped)
    if left is not None:
        _extract_ts_bool_chain(left, source, ops, leaves)
    ops.append(op)
    if right is not None:
        _extract_ts_bool_chain(right, source, ops, leaves)


def _has_jump_label(node) -> bool:
    """Return True if a break/continue statement targets an explicit label."""
    if node.type in ("break_expression", "continue_expression"):
        # In Rust, `break expr` returns a value; only a `label` child (`'outer`) is labeled.
        return any(c.type == "label" for c in node.children)
    if node.type == "control_transfer_statement":
        tokens = [c.type for c in node.children if not c.is_named]
        if not any(t in ("break", "continue") for t in tokens):
            return False
        return any(c.type in ("simple_identifier", "identifier", "label") for c in node.children)
    return any(c.is_named and c.type in _LABEL_CHILD_TYPES for c in node.children)


def _is_swift_do_catch(node) -> bool:
    """Distinguish Swift `do { } catch { }` from C-family `do { } while (cond)`."""
    return any(c.type in _CATCH_TYPES for c in node.children)


def _go_receiver_name(fn_node, source: bytes) -> str | None:
    """Return the receiver identifier name for a Go `method_declaration`, if any."""
    receiver = fn_node.child_by_field_name("receiver")
    if receiver is None:
        return None
    stack = [receiver]
    while stack:
        cur = stack.pop(0)
        if cur.type == "identifier":
            return _node_text(cur, source)
        stack.extend(cur.children)
    return None


def _resolve_callee_node(call_node):
    """Extract the callee subnode of a Tree-sitter call expression."""
    callee = call_node.child_by_field_name("function") or call_node.child_by_field_name("method")
    if callee is not None:
        return callee
    named = _named_children(call_node)
    return named[0] if named else None


def _ts_call_target_name(node, source: bytes, receiver_names: set[str]) -> str | None:
    """Return the invoked function/method name if it matches a direct self-call."""
    if node.type == "method_invocation":
        obj = node.child_by_field_name("object")
        name_node = node.child_by_field_name("name")
        if name_node is None:
            return None
        if obj is None or _node_text(obj, source) in receiver_names:
            return _node_text(name_node, source)
        return None

    callee = _resolve_callee_node(node)
    if callee is None:
        return None
    if callee.type in ("identifier", "simple_identifier", "field_identifier"):
        return _node_text(callee, source)
    if callee.type in _MEMBER_CALLEE_TYPES:
        parts = _named_children(callee)
        if len(parts) >= 2 and _node_text(parts[0], source) in receiver_names:
            return _node_text(parts[-1], source)
    return None


def _function_body(node):
    body = node.child_by_field_name("body")
    if body is not None:
        return body
    for child in node.children:
        if child.type in _BODY_FIELD_FALLBACKS:
            return child
    return None


class _TreeSitterCognitiveCalculator:
    """Compute SonarSource Cognitive Complexity over a Tree-sitter function body."""

    def __init__(self, source: bytes, func_name: str, extra_receivers: set[str]) -> None:
        self._source = source
        self._active_names: list[str] = [func_name]
        self._receivers: set[str] = {"self", "cls", "this", "Self"} | extra_receivers
        self._recursive_names: set[str] = set()
        self.score = 0
        self._dispatch: dict[str, object] = self._build_dispatch()

    def _build_dispatch(self) -> dict[str, object]:
        table: dict[str, object] = {}
        groups: list[tuple[set[str], object]] = [
            (_IF_TYPES, self._visit_if_node),
            (_ELIF_TYPES, self._visit_elif_clause),
            (_ELSE_TYPES, self._visit_else_clause),
            (_LOOP_TYPES, self._visit_loop),
            (_DO_TYPES, self._visit_do),
            (_SWITCH_TYPES, self._visit_switch),
            (_CATCH_TYPES, self._visit_structural_nested),
            (_TERNARY_TYPES, self._visit_structural_nested),
            (_GOTO_TYPES, self._visit_goto),
            (_JUMP_TYPES, self._visit_jump),
            (_NESTED_FUNC_TYPES, self._visit_nested_func),
        ]
        for node_types, handler in groups:
            for node_type in node_types:
                table[node_type] = handler
        return table

    def compute(self, body_node) -> int:
        """Evaluate cognitive complexity for `body_node` starting at nesting 0."""
        self._visit(body_node, nesting=0)
        return self.score + len(self._recursive_names)

    def _visit(self, node, nesting: int) -> None:
        if node is None or not node.is_named or node.type == "comment":
            return
        handler = self._dispatch.get(node.type)
        if handler is not None:
            handler(node, nesting)  # type: ignore[operator]
        elif _logical_op_of(node, self._source) is not None:
            self._visit_logical(node, nesting)
        else:
            self._visit_default(node, nesting)

    def _visit_goto(self, _node, _nesting: int) -> None:
        self.score += 1

    def _visit_jump(self, node, nesting: int) -> None:
        if _has_jump_label(node):
            self.score += 1
        for child in _named_children(node):
            if child.type not in _LABEL_CHILD_TYPES:
                self._visit(child, nesting)

    def _visit_if_node(self, node, nesting: int) -> None:
        self._visit_if(node, nesting, is_elif=False)

    def _visit_if(self, node, nesting: int, is_elif: bool) -> None:
        self.score += 1 if is_elif else (1 + nesting)
        cond = node.child_by_field_name("condition")
        cons = node.child_by_field_name("consequence")
        alt = node.child_by_field_name("alternative")

        if cond is not None:
            self._visit(cond, nesting)
        if cons is not None:
            self._visit(cons, nesting + 1)

        handled = {_node_key(n) for n in (cond, cons, alt) if n is not None}
        for child in _named_children(node):
            if _node_key(child) in handled:
                continue
            self._visit_extra_if_child(node, child, cons is None, nesting)

        if alt is not None:
            self._visit_alternative(alt, nesting)

    def _visit_extra_if_child(
        self,
        if_node,
        child,
        no_named_consequence: bool,
        nesting: int,
    ) -> None:
        if child.type in _ELIF_TYPES or child.type in _ELSE_TYPES:
            self._visit(child, nesting)
        elif no_named_consequence:
            self._visit_if_positional_child(if_node, child, nesting)
        else:
            self._visit(child, nesting)

    def _visit_if_positional_child(self, if_node, child, nesting: int) -> None:
        """Handle grammars (like Ruby/Swift/C#/Kotlin) without named if fields."""
        named = _named_children(if_node)
        if not named:
            return
        if _node_key(child) == _node_key(named[0]):
            self._visit(child, nesting)
            return
        if self._preceded_by_else_token(if_node, child):
            self._visit_alternative(child, nesting)
            return
        self._visit(child, nesting + 1)

    @staticmethod
    def _preceded_by_else_token(parent, target) -> bool:
        target_key = _node_key(target)
        saw_else = False
        for ch in parent.children:
            if _node_key(ch) == target_key:
                return saw_else
            if not ch.is_named and ch.type == "else":
                saw_else = True
        return False

    def _visit_alternative(self, alt, nesting: int) -> None:
        if alt.type in _ELSE_TYPES:
            self._visit_else_clause(alt, nesting)
        elif alt.type in _ELIF_TYPES:
            self._visit_elif_clause(alt, nesting)
        elif alt.type in _IF_TYPES:
            self._visit_if(alt, nesting, is_elif=True)
        else:
            self.score += 1
            self._visit(alt, nesting + 1)

    def _visit_elif_clause(self, node, nesting: int) -> None:
        self.score += 1
        cond = node.child_by_field_name("condition")
        cons = node.child_by_field_name("consequence")
        alt = node.child_by_field_name("alternative")
        if cond is not None:
            self._visit(cond, nesting)
        if cons is not None:
            self._visit(cons, nesting + 1)
        handled = {_node_key(n) for n in (cond, cons, alt) if n is not None}
        self._visit_extra_elif_children(node, handled, cond is None, nesting)
        if alt is not None:
            self._visit_alternative(alt, nesting)

    def _visit_extra_elif_children(
        self,
        node,
        handled: set[tuple[int, int, str]],
        no_named_cond: bool,
        nesting: int,
    ) -> None:
        named = _named_children(node)
        first_key = _node_key(named[0]) if named else None
        for child in named:
            key = _node_key(child)
            if key in handled:
                continue
            if child.type in _ELIF_TYPES or child.type in _ELSE_TYPES:
                self._visit(child, nesting)
            elif no_named_cond and key == first_key:
                self._visit(child, nesting)
            else:
                self._visit(child, nesting + 1)

    def _visit_else_clause(self, node, nesting: int) -> None:
        children = _named_children(node)
        if len(children) == 1 and children[0].type in _IF_TYPES:
            self._visit_if(children[0], nesting, is_elif=True)
            return
        self.score += 1
        for child in children:
            self._visit(child, nesting + 1)

    def _visit_loop(self, node, nesting: int) -> None:
        self.score += 1 + nesting
        body = _function_body(node)
        body_key = _node_key(body) if body is not None else None
        for child in _named_children(node):
            if body_key is not None and _node_key(child) == body_key:
                self._visit(child, nesting + 1)
            elif child.type in _ELSE_TYPES:
                self._visit_else_clause(child, nesting)
            elif body_key is None:
                self._visit(child, nesting + 1)
            else:
                self._visit(child, nesting)

    def _visit_do(self, node, nesting: int) -> None:
        if _is_swift_do_catch(node):
            # Swift `do { ... } catch { ... }` behaves like try/catch, not do-while.
            for child in _named_children(node):
                self._visit(child, nesting)
            return
        self._visit_loop(node, nesting)

    def _visit_switch(self, node, nesting: int) -> None:
        self.score += 1 + nesting
        cond = (
            node.child_by_field_name("condition")
            or node.child_by_field_name("value")
            or node.child_by_field_name("subject")
        )
        cond_key = _node_key(cond) if cond is not None else None
        for child in _named_children(node):
            if cond_key is not None and _node_key(child) == cond_key:
                self._visit(child, nesting)
            elif child.type in _ELSE_TYPES:
                # Default arms in switch/case blocks (e.g. Ruby `case ... else`) do not
                # add an extra hybrid increment; visit their body at switch nesting + 1.
                for branch_child in _named_children(child):
                    self._visit(branch_child, nesting + 1)
            else:
                self._visit(child, nesting + 1)

    def _visit_structural_nested(self, node, nesting: int) -> None:
        self.score += 1 + nesting
        for child in _named_children(node):
            self._visit(child, nesting + 1)

    def _visit_logical(self, node, nesting: int) -> None:
        ops: list[str] = []
        leaves: list = []
        _extract_ts_bool_chain(node, self._source, ops, leaves)
        self.score += _count_operator_sequences(ops)
        for leaf in leaves:
            self._visit(leaf, nesting)

    def _visit_nested_func(self, node, nesting: int) -> None:
        name = ts_engine._name_of(node, self._source)
        if name:
            self._active_names.append(name)
        body = _function_body(node)
        if body is not None:
            self._visit(body, nesting + 1)
        else:
            params = node.child_by_field_name("parameters")
            params_key = _node_key(params) if params is not None else None
            for child in _named_children(node):
                if params_key is None or _node_key(child) != params_key:
                    self._visit(child, nesting + 1)
        if name:
            self._active_names.pop()

    def _visit_default(self, node, nesting: int) -> None:
        if node.type in _CALL_NODE_TYPES:
            target = _ts_call_target_name(node, self._source, self._receivers)
            if target is not None and target in self._active_names:
                self._recursive_names.add(target)
        for child in _named_children(node):
            self._visit(child, nesting)


def _score_ts_function(node, source: bytes) -> CognitiveMetric:
    """Measure one Tree-sitter function/method node."""
    name = ts_engine._name_of(node, source) or "?"
    line = node.start_point[0] + 1
    body = _function_body(node)
    if body is None:
        return CognitiveMetric(name, line, 0)
    recv = _go_receiver_name(node, source)
    extra = {recv} if recv else set()
    score = _TreeSitterCognitiveCalculator(source, name, extra).compute(body)
    return CognitiveMetric(name, line, score)


def _collect_ts_top_functions(
    node,
    source: bytes,
    out: list[CognitiveMetric],
    seen: set[tuple[str, int]],
) -> None:
    """Walk top-level and class/impl containers to find functions to score.

    Once a function node is reached, nested functions inside its body contribute
    to the enclosing function's cognitive complexity at `nesting + 1` and are not
    reported a second time as standalone entries.
    """
    if not node.is_named:
        return
    if ts_engine._is_function_node(node, source):
        metric = _score_ts_function(node, source)
        key = (metric.name, metric.line)
        if key not in seen:
            seen.add(key)
            out.append(metric)
        return

    for child in node.children:
        if child.is_named:
            _collect_ts_top_functions(child, source, out, seen)


def analyze_tree_sitter(source: str | bytes, lang: str) -> list[dict[str, object]]:
    """Compute SonarSource Cognitive Complexity via Tree-sitter for `lang`.

    Supports all languages available in `tree_sitter_language_pack`. Returns an
    empty list (never raises) if Tree-sitter or the grammar is unavailable.
    """
    if not ts_engine.HAS_TS or not lang or not source:
        return []
    raw = source.encode("utf-8") if isinstance(source, str) else source
    try:
        tree = ts_engine._parser(lang).parse(raw)
    except Exception:
        return []

    metrics: list[CognitiveMetric] = []
    _collect_ts_top_functions(tree.root_node, raw, metrics, set())
    return [m.to_dict() for m in metrics]


def function_cognitive_complexity(source: str | bytes, lang: str) -> list[dict[str, object]]:
    """Compute SonarSource Cognitive Complexity for all functions in `source`.

    Uses Python's stdlib AST engine for `'python'` (exact `elif` discrimination
    and zero parser overhead) and the Tree-sitter engine for all other languages.
    """
    if not source or not lang:
        return []
    if lang == "python":
        text = source.decode("utf-8", "replace") if isinstance(source, bytes) else source
        return analyze_python(text)
    return analyze_tree_sitter(source, lang)
