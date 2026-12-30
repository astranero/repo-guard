#!/usr/bin/env python3
"""
slop_security — Multi-language dangerous-call/secret scanners and Semgrep merge bridge.
"""
from __future__ import annotations

from bisect import bisect_right
import inspect
import logging
import re
from pathlib import Path
from typing import Any

import config as _config
import ts_engine
from slop_models import SlopFinding, SlopReport, rescore

_LOGGER = logging.getLogger(__name__)

_TS_CALL_TYPES = frozenset({
    "call_expression", "call", "method_invocation",
    "function_call_expression", "invocation_expression",
})
_TS_MEMBER_TYPES = frozenset({
    "member_expression", "field_expression", "selector_expression",
    "attribute", "navigation_expression",
})
_CHILD_PROCESS_MODULES = frozenset({"child_process", "node:child_process"})
_GLOBAL_EVAL_OWNERS = frozenset({"window", "global", "globalThis"})
_CHILD_PROCESS_METHODS = frozenset({"exec", "execSync"})
_DECL_BEFORE_CALL_RE = re.compile(
    r"\b(?:def|function|async|public|private|protected|static|readonly|override|fn|func|sub)\s+$"
)
_FALLBACK_DANGER_RE = re.compile(
    r"(?<![\w.])(eval|exec)\s*\(|(?:\bchild_process|\bchildProcess)\.(exec|execSync)\s*\("
)
_UNIVERSAL_SECRET_RE = re.compile(
    r"(password|passwd|pwd|secret|api[_-]?key|token|private[_.-]?key)"
    r"\s*[=:]\s*(['\"])([^\2\n]*?)\2",
    re.IGNORECASE,
)
_SEV_RANK = {"low": 0, "medium": 1, "high": 2}


def _ts_text(node: Any, source: bytes) -> str:
    """Decode the source slice corresponding to a Tree-sitter node."""
    return source[node.start_byte:node.end_byte].decode("utf-8", "replace")


def _strip_quotes(text: str) -> str:
    """Strip surrounding single, double, or backtick quotes."""
    return text.strip().strip("'\"`")


def _is_child_process_require(node: Any, source: bytes) -> bool:
    """Return True if `node` is `require('child_process')` or `require('node:child_process')`."""
    if node is None or node.type != "call_expression":
        return False
    callee = node.child_by_field_name("function")
    if callee is None or _ts_text(callee, source) != "require":
        return False
    args = node.child_by_field_name("arguments")
    if args is None:
        return False
    return any(
        child.is_named and _strip_quotes(_ts_text(child, source)) in _CHILD_PROCESS_MODULES
        for child in args.children
    )


def _extract_named_import_sinks(
    named_imports: Any,
    source: bytes,
    direct_sinks: dict[str, str],
) -> None:
    """Record local bindings for `import { execSync, exec as run } from 'child_process'`."""
    for child in named_imports.children:
        if child.type != "import_specifier":
            continue
        orig_node = child.child_by_field_name("name")
        alias_node = child.child_by_field_name("alias")
        if orig_node is None:
            idents = [c for c in child.children if c.type in ("identifier", "string")]
            if not idents:
                continue
            orig_node = idents[0]
            alias_node = idents[-1] if len(idents) > 1 else None
        orig = _strip_quotes(_ts_text(orig_node, source))
        if orig not in _CHILD_PROCESS_METHODS:
            continue
        local = _ts_text(alias_node, source) if alias_node is not None else orig
        direct_sinks[local] = f"child_process.{orig}"


def _extract_import_bindings(
    import_node: Any,
    source: bytes,
    aliases: set[str],
    direct_sinks: dict[str, str],
) -> None:
    """Extract default, namespace, and named bindings from a child_process import."""
    # TypeScript `import type` bindings are erased at compile time and cannot be called.
    if any(not child.is_named and child.type == "type" for child in import_node.children):
        return
    stack = [c for c in import_node.children if c.type == "import_clause"]
    while stack:
        node = stack.pop()
        if node.type == "identifier":
            aliases.add(_ts_text(node, source))
        elif node.type == "namespace_import":
            aliases.update(
                _ts_text(child, source) for child in node.children if child.type == "identifier"
            )
        elif node.type == "named_imports":
            _extract_named_import_sinks(node, source, direct_sinks)
        else:
            stack.extend(node.children)


def _destructured_binding(item: Any, source: bytes) -> tuple[str | None, str | None]:
    """Return `(exported_name, local_name)` from one `object_pattern` destructuring entry."""
    if item.type == "shorthand_property_identifier_pattern":
        name = _ts_text(item, source)
        return name, name
    if item.type == "object_assignment_pattern":
        left = item.child_by_field_name("left")
        if left is not None:
            name = _ts_text(left, source)
            return name, name
        return None, None
    if item.type == "pair_pattern":
        key = item.child_by_field_name("key")
        val = item.child_by_field_name("value")
        if val is not None and val.type == "assignment_pattern":
            val = val.child_by_field_name("left")
        if key is not None and val is not None and val.type == "identifier":
            return _strip_quotes(_ts_text(key, source)), _ts_text(val, source)
    return None, None


def _extract_destructured_require_sinks(
    pattern_node: Any,
    source: bytes,
    direct_sinks: dict[str, str],
) -> None:
    """Record local bindings from `const { execSync, exec: run } = require('child_process')`."""
    for child in pattern_node.children:
        orig, local = _destructured_binding(child, source)
        if orig in _CHILD_PROCESS_METHODS and local:
            direct_sinks[local] = f"child_process.{orig}"


def _child_process_member_sink(node: Any, source: bytes) -> str | None:
    """Return `'child_process.<method>'` for `require('child_process').execSync`."""
    if node.type not in _TS_MEMBER_TYPES:
        return None
    named = [c for c in node.children if c.is_named]
    if len(named) < 2 or not _is_child_process_require(named[0], source):
        return None
    prop = _ts_text(named[-1], source)
    return f"child_process.{prop}" if prop in _CHILD_PROCESS_METHODS else None


def _extract_require_bindings(
    decl_node: Any,
    source: bytes,
    aliases: set[str],
    direct_sinks: dict[str, str],
) -> None:
    """Extract alias or destructured method bindings from a `child_process` declarator."""
    name = decl_node.child_by_field_name("name")
    value = decl_node.child_by_field_name("value")
    if name is None or value is None:
        return
    is_cp_source = _is_child_process_require(value, source) or (
        value.type == "identifier" and _ts_text(value, source) in aliases
    )
    if is_cp_source:
        if name.type == "identifier":
            aliases.add(_ts_text(name, source))
        elif name.type == "object_pattern":
            _extract_destructured_require_sinks(name, source, direct_sinks)
        return
    if name.type == "identifier":
        sink = _child_process_member_sink(value, source)
        if sink is not None:
            direct_sinks[_ts_text(name, source)] = sink


def _collect_child_process_bindings(
    root_node: Any,
    source: bytes,
) -> tuple[set[str], dict[str, str]]:
    """Collect `(module_aliases, direct_method_sinks)` imported or required from `child_process`."""
    aliases: set[str] = {"child_process", "childProcess"}
    direct_sinks: dict[str, str] = {}
    stack = [root_node]
    while stack:
        node = stack.pop()
        if node.type == "import_statement":
            src = node.child_by_field_name("source")
            if src is not None and _strip_quotes(_ts_text(src, source)) in _CHILD_PROCESS_MODULES:
                _extract_import_bindings(node, source, aliases, direct_sinks)
        elif node.type == "variable_declarator":
            _extract_require_bindings(node, source, aliases, direct_sinks)
        # Push children in reverse so source-order declarations populate `aliases` first.
        stack.extend(reversed(node.children))
    return aliases, direct_sinks


def _ts_member_sink_label(callee: Any, source: bytes, cp_aliases: set[str]) -> str | None:
    """Return sink label for member calls like `child_process.exec` or `globalThis.eval`."""
    named = [c for c in callee.children if c.is_named]
    if len(named) < 2:
        return None
    owner_node, prop_node = named[0], named[-1]
    prop = _ts_text(prop_node, source)
    owner = _ts_text(owner_node, source)
    if prop == "eval" and owner in _GLOBAL_EVAL_OWNERS:
        return "eval"
    if prop in _CHILD_PROCESS_METHODS and (
        owner in cp_aliases or _is_child_process_require(owner_node, source)
    ):
        return f"child_process.{prop}"
    return None


def _ts_dangerous_call_label(
    call_node: Any,
    source: bytes,
    cp_aliases: set[str],
    cp_direct_sinks: dict[str, str],
) -> str | None:
    """Return a short sink label if `call_node` invokes eval, exec, or child_process.exec."""
    callee = call_node.child_by_field_name("function") or call_node.child_by_field_name("method")
    if callee is None:
        return None
    if callee.type in ("identifier", "simple_identifier"):
        name = _ts_text(callee, source)
        if name in cp_direct_sinks:
            return cp_direct_sinks[name]
        return name if name in ("eval", "exec") else None
    if callee.type in _TS_MEMBER_TYPES:
        return _ts_member_sink_label(callee, source, cp_aliases)
    return None


def scan_ts_dangerous_calls(
    source: str,
    lang: str,
    rel_path: str,
    findings: list[SlopFinding],
) -> bool:
    """AST-based dangerous call detection via Tree-sitter. Returns True if parsed."""
    if not ts_engine.HAS_TS or not lang:
        return False
    raw = source.encode("utf-8")
    try:
        tree = ts_engine._parser(lang).parse(raw)
    except (KeyError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
        _LOGGER.debug("Tree-sitter parse skipped for %s: %s", rel_path, exc)
        return False

    cp_aliases, cp_direct_sinks = _collect_child_process_bindings(tree.root_node, raw)
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type in _TS_CALL_TYPES:
            label = _ts_dangerous_call_label(node, raw, cp_aliases, cp_direct_sinks)
            if label is not None:
                findings.append(
                    SlopFinding(
                        severity="high",
                        category="security",
                        message=f"Dangerous use of {label}",
                        file=rel_path,
                        line=node.start_point[0] + 1,
                        confidence=0.90,
                    )
                )
        stack.extend(reversed(node.children))
    return True


def comment_byte_ranges(source: str, lang: str | None) -> tuple[list[tuple[int, int]], bool]:
    """Return sorted Tree-sitter comment `(start_byte, end_byte)` spans and parse success."""
    if not ts_engine.HAS_TS or not lang:
        return [], False
    raw = source.encode("utf-8")
    tree = None
    try:
        tree = ts_engine._parser(lang).parse(raw)
    except (KeyError, LookupError, OSError, RuntimeError, TypeError, ValueError) as exc:
        _LOGGER.debug("Tree-sitter comment scan skipped for %s: %s", lang, exc)
    if tree is None:
        return [], False
    ranges: list[tuple[int, int]] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if "comment" in node.type:
            ranges.append((node.start_byte, node.end_byte))
        else:
            stack.extend(reversed(node.children))
    ranges.sort()
    return ranges, True


def _offset_in_ranges(offset: int, starts: list[int], ranges: list[tuple[int, int]]) -> bool:
    """Return True if `offset` falls inside any sorted non-overlapping `[start, end)` span."""
    pos = bisect_right(starts, offset) - 1
    return pos >= 0 and ranges[pos][0] <= offset < ranges[pos][1]


def _line_has_non_comment_secret(
    line: str,
    line_byte_offset: int,
    comment_starts: list[int],
    comment_ranges: list[tuple[int, int]],
) -> bool:
    """Return True if `line` has a secret regex match outside Tree-sitter comment spans."""
    for match in _UNIVERSAL_SECRET_RE.finditer(line):
        if len(match.group(3).strip()) < 4:
            continue
        # Compare UTF-8 byte offsets so multibyte characters earlier on the line stay aligned
        # with Tree-sitter's byte-indexed comment spans.
        match_byte = line_byte_offset + len(line[:match.start()].encode("utf-8"))
        if not _offset_in_ranges(match_byte, comment_starts, comment_ranges):
            return True
    return False


def _ts_secret_lines(source: str, comment_ranges: list[tuple[int, int]]) -> list[int]:
    """Return 1-indexed line numbers with secret matches outside Tree-sitter comments."""
    comment_starts = [start for start, _ in comment_ranges]
    matched: list[int] = []
    byte_offset = 0
    for idx, raw_line in enumerate(source.split("\n"), 1):
        line = raw_line.rstrip("\r")
        if _line_has_non_comment_secret(line, byte_offset, comment_starts, comment_ranges):
            matched.append(idx)
        byte_offset += len(raw_line.encode("utf-8")) + 1
    return matched


def _fallback_secret_lines(lines: list[str]) -> list[int]:
    """Return 1-indexed line numbers with secret assignments outside line/block comments."""
    matched: list[int] = []
    in_block = False
    for idx, line in enumerate(lines, 1):
        skip, in_block = _skip_fallback_line(line.strip(), in_block)
        if skip:
            continue
        match = _UNIVERSAL_SECRET_RE.search(line)
        if match and len(match.group(3).strip()) >= 4:
            matched.append(idx)
    return matched


def scan_universal_secrets(
    source: str,
    lines: list[str],
    lang: str | None,
    rel_path: str,
    findings: list[SlopFinding],
) -> None:
    """Detect hardcoded non-empty secret assignments while ignoring comments/placeholders."""
    ranges, parsed_with_ts = comment_byte_ranges(source, lang)
    secret_lines = (
        _ts_secret_lines(source, ranges)
        if parsed_with_ts
        else _fallback_secret_lines(lines)
    )
    for line_no in secret_lines:
        findings.append(
            SlopFinding(
                severity="high",
                category="security",
                message="Hardcoded secret detected in assignment",
                file=rel_path,
                line=line_no,
                confidence=0.90,
            )
        )


def _skip_fallback_line(stripped: str, in_block: bool) -> tuple[bool, bool]:
    """Advance block-comment state and return `(skip_line, next_in_block)`."""
    if in_block:
        return True, "*/" not in stripped
    if stripped.startswith("/*"):
        return True, "*/" not in stripped
    return stripped.startswith(("#", "//", "*")), False


def scan_fallback_dangerous_calls(
    lines: list[str],
    rel_path: str,
    findings: list[SlopFinding],
) -> None:
    """Regex fallback for languages without a Tree-sitter grammar."""
    in_block = False
    for idx, line in enumerate(lines, 1):
        skip, in_block = _skip_fallback_line(line.strip(), in_block)
        if skip:
            continue
        match = _FALLBACK_DANGER_RE.search(line)
        if not match or _DECL_BEFORE_CALL_RE.search(line[:match.start()]):
            continue
        label = match.group(1) or f"child_process.{match.group(2)}"
        findings.append(
            SlopFinding(
                severity="high",
                category="security",
                message=f"Dangerous use of {label}",
                file=rel_path,
                line=idx,
                confidence=0.90,
            )
        )


def _bridge_supports_timeout(bridge: Any) -> bool:
    """Return True if `bridge.scan` accepts a `timeout` keyword argument."""
    try:
        params = inspect.signature(bridge.scan).parameters
    except (TypeError, ValueError):
        return False
    if "timeout" in params:
        return True
    return any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())


def _normalize_semgrep_path(raw_path: str, root: Path | str) -> str:
    """Normalize Semgrep's absolute finding path relative to `root`."""
    try:
        return Path(raw_path).resolve().relative_to(Path(root).resolve()).as_posix()
    except (ValueError, OSError):
        return raw_path


def _is_external_sast_msg(msg: str) -> bool:
    return " (semgrep: " in msg or " (opengrep: " in msg


def _dedupe_overlapping_builtins(
    findings: list[SlopFinding],
    semgrep_sites: dict[tuple[str, int], list[SlopFinding]],
) -> list[SlopFinding]:
    """Drop built-in security findings superseded by Opengrep/Semgrep, preserving max severity."""
    kept: list[SlopFinding] = []
    for finding in findings:
        if finding.category != "security" or _is_external_sast_msg(finding.message):
            kept.append(finding)
            continue
        overlapping = semgrep_sites.get((finding.file, finding.line))
        if not overlapping:
            kept.append(finding)
            continue
        for sg in overlapping:
            if _SEV_RANK.get(finding.severity, 0) > _SEV_RANK.get(sg.severity, 0):
                sg.severity = finding.severity
    return kept


def merge_security_findings(
    report: SlopReport,
    root: Path | str,
    files: list[Path] | None,
    bridge: Any,
    timeout: int = 60,
) -> bool:
    """Merge Opengrep/Semgrep SAST findings (past-baseline only) into a report, then rescore."""
    if not bridge.available():
        return False
    if files is not None and not files:
        return True

    scan_results = (
        bridge.scan(root, paths=files, timeout=timeout)
        if _bridge_supports_timeout(bridge)
        else bridge.scan(root, paths=files)
    )
    semgrep_sites: dict[tuple[str, int], list[SlopFinding]] = {}
    for sf in scan_results:
        cwe = f" [{sf.cwe[0]}]" if sf.cwe else ""
        rel = _normalize_semgrep_path(sf.path, root)
        eng = str(getattr(sf, "engine", "") or "semgrep").strip().lower()
        finding = SlopFinding(
            severity=sf.severity,
            category="security",
            message=f"{sf.message}{cwe} ({eng}: {sf.check_id})",
            file=rel,
            line=sf.line,
            confidence=0.85,
        )
        semgrep_sites.setdefault((rel, sf.line), []).append(finding)
        report.findings.append(finding)

    kept = _dedupe_overlapping_builtins(report.findings, semgrep_sites)
    report.findings = _config.filter_disabled(_config.load(root), kept)
    rescore(report, root)
    return True


# Backwards-compatible aliases preserved for external callers and slop_detector facade.
_comment_byte_ranges = comment_byte_ranges
_scan_fallback_dangerous_calls = scan_fallback_dangerous_calls
_scan_ts_dangerous_calls = scan_ts_dangerous_calls
_scan_universal_secrets = scan_universal_secrets
