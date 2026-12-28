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

import logging
from typing import Any

import ts_engine
from cognitive_rules import (
    CALL_NODE_TYPES,
    CATCH_TYPES,
    DO_TYPES,
    ELIF_TYPES,
    ELSE_TYPES,
    GOTO_TYPES,
    IF_TYPES,
    JUMP_TYPES,
    LABEL_CHILD_TYPES,
    LOOP_TYPES,
    NESTED_FUNC_TYPES,
    SWITCH_TYPES,
    TERNARY_TYPES,
    CognitiveMetric,
    analyze_python,
    count_operator_sequences,
    extract_ts_bool_chain,
    function_body,
    go_receiver_name,
    has_jump_label,
    is_swift_do_catch,
    logical_op_of,
    named_children,
    node_key,
    ts_call_target_name,
)

_LOGGER = logging.getLogger(__name__)

__all__ = [
    "CognitiveMetric",
    "analyze_python",
    "analyze_tree_sitter",
    "function_cognitive_complexity",
]


class _TreeSitterCognitiveCalculator:
    """Compute SonarSource Cognitive Complexity over a Tree-sitter function body."""

    def __init__(self, source: bytes, func_name: str, extra_receivers: set[str]) -> None:
        self._source = source
        self._active_names: list[str] = [func_name]
        self._receivers: set[str] = {"self", "cls", "this", "Self"} | extra_receivers
        self._recursive_names: set[str] = set()
        self.score = 0
        self._dispatch: dict[str, Any] = self._build_dispatch()

    def _build_dispatch(self) -> dict[str, Any]:
        table: dict[str, Any] = {}
        groups: list[tuple[set[str], Any]] = [
            (IF_TYPES, self._visit_if_node),
            (ELIF_TYPES, self._visit_elif_clause),
            (ELSE_TYPES, self._visit_else_clause),
            (LOOP_TYPES, self._visit_loop),
            (DO_TYPES, self._visit_do),
            (SWITCH_TYPES, self._visit_switch),
            (CATCH_TYPES, self._visit_structural_nested),
            (TERNARY_TYPES, self._visit_structural_nested),
            (GOTO_TYPES, self._visit_goto),
            (JUMP_TYPES, self._visit_jump),
            (NESTED_FUNC_TYPES, self._visit_nested_func),
        ]
        for node_types, handler in groups:
            for node_type in node_types:
                table[node_type] = handler
        return table

    def compute(self, body_node: Any) -> int:
        """Evaluate cognitive complexity for `body_node` starting at nesting 0."""
        self._visit(body_node, nesting=0)
        return self.score + len(self._recursive_names)

    def _visit(self, node: Any, nesting: int) -> None:
        if node is None or not node.is_named or node.type == "comment":
            return
        handler = self._dispatch.get(node.type)
        if handler is not None:
            handler(node, nesting)
        elif logical_op_of(node, self._source) is not None:
            self._visit_logical(node, nesting)
        else:
            self._visit_default(node, nesting)

    def _visit_goto(self, _node: Any, _nesting: int) -> None:
        self.score += 1

    def _visit_jump(self, node: Any, nesting: int) -> None:
        if has_jump_label(node):
            self.score += 1
        for child in named_children(node):
            if child.type not in LABEL_CHILD_TYPES:
                self._visit(child, nesting)

    def _visit_if_node(self, node: Any, nesting: int) -> None:
        self._visit_if(node, nesting, is_elif=False)

    def _visit_if(self, node: Any, nesting: int, is_elif: bool) -> None:
        self.score += 1 if is_elif else (1 + nesting)
        cond = node.child_by_field_name("condition")
        cons = node.child_by_field_name("consequence")
        alt = node.child_by_field_name("alternative")

        if cond is not None:
            self._visit(cond, nesting)
        if cons is not None:
            self._visit(cons, nesting + 1)

        handled = {node_key(n) for n in (cond, cons, alt) if n is not None}
        for child in named_children(node):
            if node_key(child) in handled:
                continue
            self._visit_extra_if_child(node, child, cons is None, nesting)

        if alt is not None:
            self._visit_alternative(alt, nesting)

    def _visit_extra_if_child(
        self,
        if_node: Any,
        child: Any,
        no_named_consequence: bool,
        nesting: int,
    ) -> None:
        if child.type in ELIF_TYPES or child.type in ELSE_TYPES:
            self._visit(child, nesting)
        elif no_named_consequence:
            self._visit_if_positional_child(if_node, child, nesting)
        else:
            self._visit(child, nesting)

    def _visit_if_positional_child(self, if_node: Any, child: Any, nesting: int) -> None:
        """Handle grammars (like Ruby/Swift/C#/Kotlin) without named if fields."""
        named = named_children(if_node)
        if not named:
            return
        if node_key(child) == node_key(named[0]):
            self._visit(child, nesting)
            return
        if self._preceded_by_else_token(if_node, child):
            self._visit_alternative(child, nesting)
            return
        self._visit(child, nesting + 1)

    @staticmethod
    def _preceded_by_else_token(parent: Any, target: Any) -> bool:
        target_key = node_key(target)
        saw_else = False
        for ch in parent.children:
            if node_key(ch) == target_key:
                return saw_else
            if ch.type == "else":
                saw_else = True
        return False

    def _visit_alternative(self, alt: Any, nesting: int) -> None:
        if alt.type in ELSE_TYPES:
            self._visit_else_clause(alt, nesting)
        elif alt.type in ELIF_TYPES:
            self._visit_elif_clause(alt, nesting)
        elif alt.type in IF_TYPES:
            self._visit_if(alt, nesting, is_elif=True)
        elif alt.type == "control_structure_body":
            kids = named_children(alt)
            if len(kids) == 1 and kids[0].type in IF_TYPES:
                self._visit_if(kids[0], nesting, is_elif=True)
            else:
                self.score += 1
                self._visit(alt, nesting + 1)
        else:
            self.score += 1
            self._visit(alt, nesting + 1)

    def _visit_elif_clause(self, node: Any, nesting: int) -> None:
        self.score += 1
        cond = node.child_by_field_name("condition")
        cons = node.child_by_field_name("consequence")
        alt = node.child_by_field_name("alternative")
        if cond is not None:
            self._visit(cond, nesting)
        if cons is not None:
            self._visit(cons, nesting + 1)
        handled = {node_key(n) for n in (cond, cons, alt) if n is not None}
        self._visit_extra_elif_children(node, handled, cond is None, nesting)
        if alt is not None:
            self._visit_alternative(alt, nesting)

    def _visit_extra_elif_children(
        self,
        node: Any,
        handled: set[tuple[int, int, str]],
        no_named_cond: bool,
        nesting: int,
    ) -> None:
        named = named_children(node)
        first_key = node_key(named[0]) if named else None
        for child in named:
            key = node_key(child)
            if key in handled:
                continue
            if child.type in ELIF_TYPES or child.type in ELSE_TYPES:
                self._visit(child, nesting)
            elif no_named_cond and key == first_key:
                self._visit(child, nesting)
            else:
                self._visit(child, nesting + 1)

    def _visit_else_clause(self, node: Any, nesting: int) -> None:
        children = named_children(node)
        if len(children) == 1 and children[0].type in IF_TYPES:
            self._visit_if(children[0], nesting, is_elif=True)
            return
        self.score += 1
        for child in children:
            self._visit(child, nesting + 1)

    def _visit_loop(self, node: Any, nesting: int) -> None:
        self.score += 1 + nesting
        body = function_body(node)
        body_key = node_key(body) if body is not None else None
        for child in named_children(node):
            if body_key is not None and node_key(child) == body_key:
                self._visit(child, nesting + 1)
            elif child.type in ELSE_TYPES:
                self._visit_else_clause(child, nesting)
            elif body_key is None:
                self._visit(child, nesting + 1)
            else:
                self._visit(child, nesting)

    def _visit_do(self, node: Any, nesting: int) -> None:
        if is_swift_do_catch(node):
            # Swift `do { ... } catch { ... }` behaves like try/catch, not do-while.
            for child in named_children(node):
                self._visit(child, nesting)
            return
        self._visit_loop(node, nesting)

    def _visit_switch(self, node: Any, nesting: int) -> None:
        self.score += 1 + nesting
        cond = (
            node.child_by_field_name("condition")
            or node.child_by_field_name("value")
            or node.child_by_field_name("subject")
        )
        cond_key = node_key(cond) if cond is not None else None
        for child in named_children(node):
            if cond_key is not None and node_key(child) == cond_key:
                self._visit(child, nesting)
            elif child.type in ELSE_TYPES:
                # Default arms in switch/case blocks (e.g. Ruby `case ... else`) do not
                # add an extra hybrid increment; visit their body at switch nesting + 1.
                for branch_child in named_children(child):
                    self._visit(branch_child, nesting + 1)
            else:
                self._visit(child, nesting + 1)

    def _visit_structural_nested(self, node: Any, nesting: int) -> None:
        self.score += 1 + nesting
        for child in named_children(node):
            self._visit(child, nesting + 1)

    def _visit_logical(self, node: Any, nesting: int) -> None:
        ops: list[str] = []
        leaves: list[Any] = []
        extract_ts_bool_chain(node, self._source, ops, leaves)
        self.score += count_operator_sequences(ops)
        for leaf in leaves:
            self._visit(leaf, nesting)

    def _visit_nested_func(self, node: Any, nesting: int) -> None:
        name = ts_engine.name_of(node, self._source)
        if name:
            self._active_names.append(name)
        body = function_body(node)
        if body is not None:
            self._visit(body, nesting + 1)
        else:
            params = node.child_by_field_name("parameters")
            params_key = node_key(params) if params is not None else None
            for child in named_children(node):
                if params_key is None or node_key(child) != params_key:
                    self._visit(child, nesting + 1)
        if name:
            self._active_names.pop()

    def _visit_default(self, node: Any, nesting: int) -> None:
        if node.type in CALL_NODE_TYPES:
            target = ts_call_target_name(node, self._source, self._receivers)
            if target is not None and target in self._active_names:
                self._recursive_names.add(target)
        for child in named_children(node):
            self._visit(child, nesting)


def _score_ts_function(node: Any, source: bytes) -> CognitiveMetric:
    """Measure one Tree-sitter function/method node."""
    name = ts_engine.name_of(node, source) or "?"
    line = node.start_point[0] + 1
    body = function_body(node)
    if body is None:
        return CognitiveMetric(name, line, 0)
    recv = go_receiver_name(node, source)
    extra = {recv} if recv else set()
    score = _TreeSitterCognitiveCalculator(source, name, extra).compute(body)
    return CognitiveMetric(name, line, score)


def _collect_ts_top_functions(
    node: Any,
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
    if ts_engine.is_function_node(node, source):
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
        tree = ts_engine.get_parser(lang).parse(raw)
    except (KeyError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
        _LOGGER.debug("Tree-sitter cognitive parse skipped for %s: %s", lang, exc)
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
