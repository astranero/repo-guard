#!/usr/bin/env python3
"""
custom_rules — Blanket guardrail-suppression detection and project-local custom rules.

Provides two deterministic enforcement layers promoted from recurring agent failures:
1. AST/token comment scanning for unqualified lint/type suppressions (`# noqa`,
   `# ruff: noqa`, `# type: ignore`, `@ts-ignore`, `@ts-nocheck`, rule-less `eslint-disable`).
2. Project-local regex/glob rules stored under `custom_rules` in `.repo-guard/config.json`,
   managed via `repo-guard rule add|list|remove` and enforced during `quality` and `check`.
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import re
import sys
import tokenize
from typing import Any, Sequence

import config as _config
import state_paths
import ts_engine
from slop_models import SlopFinding

JS_TS_EXTS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})
VALID_SEVERITIES = ("low", "medium", "high")

_PY_BLANKET_RE = re.compile(
    r"^#\s*((?:(?:ruff|flake8):\s*)?noqa(?:\s*$|\s+#)|type:\s*ignore(?!\s*\[)(?:\s*$|\s+.*$))",
    re.IGNORECASE,
)
_JS_BLANKET_RE = re.compile(
    r"^(?://|/\*)\s*(@ts-(?:ignore|nocheck)\b|eslint-disable(?:-next-line|-line)?\s*(?:--.*)?(?:\*/|$))"
)
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _rel_posix(path: Path, root: Path) -> str:
    """Return a clean POSIX path relative to `root`."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _scan_python_suppressions(text: str, rel: str) -> list[SlopFinding]:
    """Inspect real Python COMMENT tokens for unqualified `# noqa` or `# type: ignore`."""
    findings: list[SlopFinding] = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for tok in tokens:
            if tok.type != tokenize.COMMENT:
                continue
            match = _PY_BLANKET_RE.search(tok.string.strip())
            if not match:
                continue
            directive = match.group(1).strip()
            findings.append(
                SlopFinding(
                    severity="medium",
                    category="guardrail_suppression",
                    message=(
                        f"Blanket Python suppression `#{directive}` without a specific error code — "
                        "fix the root cause or scope to an explicit code"
                    ),
                    file=rel,
                    line=tok.start[0],
                    confidence=0.95,
                    rule_id="repo-guard/quality/blanket-suppression",
                    remediation="Remove the blanket suppression or scope it to a specific lint/type error code.",
                )
            )
    except (tokenize.TokenError, IndentationError):
        return findings
    return findings


def _extract_js_comment_nodes(source_bytes: bytes, ext: str) -> list[tuple[int, str]]:
    """Return `(1_based_line, comment_text)` tuples using Tree-sitter comment AST nodes."""
    lang = ts_engine.language_for_ext(ext)
    parser = ts_engine.get_parser(lang) if lang else None
    if parser is None:
        return _extract_js_comments_fallback(source_bytes.decode("utf-8", errors="replace"))

    tree = parser.parse(source_bytes)
    comments: list[tuple[int, str]] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "comment":
            snippet = source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace").strip()
            comments.append((node.start_point[0] + 1, snippet))
        else:
            stack.extend(reversed(node.children))
    return comments


def _extract_js_comments_fallback(text: str) -> list[tuple[int, str]]:
    """Line-start fallback when Tree-sitter is unavailable."""
    out: list[tuple[int, str]] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if stripped.startswith(("//", "/*")):
            out.append((lineno, stripped))
    return out


def _scan_js_suppressions(source_bytes: bytes, ext: str, rel: str) -> list[SlopFinding]:
    """Inspect real JS/TS comment nodes for `@ts-ignore`, `@ts-nocheck`, and rule-less `eslint-disable`."""
    findings: list[SlopFinding] = []
    for lineno, comment in _extract_js_comment_nodes(source_bytes, ext):
        match = _JS_BLANKET_RE.search(comment)
        if not match:
            continue
        directive = match.group(1).rstrip("*/").strip()
        findings.append(
            SlopFinding(
                severity="medium",
                category="guardrail_suppression",
                message=(
                    f"Blanket JS/TS suppression `{directive}` silences guardrails — "
                    "fix the root cause or specify an explicit rule / `@ts-expect-error` rationale"
                ),
                file=rel,
                line=lineno,
                confidence=0.95,
                rule_id="repo-guard/quality/blanket-suppression",
                remediation="Fix the underlying issue or scope the directive to a specific rule name.",
            )
        )
    return findings


def scan_blanket_suppressions(root: Path, files: Sequence[Path]) -> list[SlopFinding]:
    """Scan Python and JS/TS source files for unqualified lint/type suppressions."""
    findings: list[SlopFinding] = []
    for filepath in files:
        ext = filepath.suffix.lower()
        if ext != ".py" and ext not in JS_TS_EXTS:
            continue
        rel = _rel_posix(filepath, root)
        try:
            raw = filepath.read_bytes()
        except OSError:
            continue
        if ext == ".py":
            findings.extend(_scan_python_suppressions(raw.decode("utf-8", errors="replace"), rel))
        else:
            findings.extend(_scan_js_suppressions(raw, ext, rel))
    return findings


def _normalize_rule_item(item: Any) -> dict[str, Any] | None:
    """Validate and normalize one custom rule dict, returning None when incomplete."""
    if not isinstance(item, dict):
        return None
    rule_id = str(item.get("id") or "").strip()
    pattern = str(item.get("pattern") or "").strip()
    message = str(item.get("message") or "").strip()
    if not (rule_id and pattern and message):
        return None
    sev = str(item.get("severity") or "medium").lower()
    return {
        "id": rule_id,
        "pattern": pattern,
        "severity": sev if sev in VALID_SEVERITIES else "medium",
        "message": message,
        "glob": str(item.get("glob") or "").strip(),
        "remediation": str(item.get("remediation") or "").strip(),
    }


def load_custom_rules(cfg: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return validated custom rule entries from effective project configuration."""
    raw_rules = (cfg or {}).get("custom_rules") or []
    if not isinstance(raw_rules, list):
        return []
    return [rule for item in raw_rules if (rule := _normalize_rule_item(item)) is not None]


def compile_glob_pattern(glob_pattern: str) -> re.Pattern[str]:
    """Compile a root-anchored POSIX glob (`**/` zero-or-more dirs, `*` within segment)."""
    normalized = glob_pattern.strip().replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    normalized = normalized.lstrip("/")
    parts: list[str] = [r"\A"]
    i = 0
    length = len(normalized)
    while i < length:
        if normalized[i : i + 3] == "**/":
            parts.append("(?:.+/)?")
            i += 3
        elif normalized[i : i + 2] == "**":
            parts.append(".*")
            i += 2
        elif normalized[i] == "*":
            parts.append("[^/]*")
            i += 1
        elif normalized[i] == "?":
            parts.append("[^/]")
            i += 1
        else:
            parts.append(re.escape(normalized[i]))
            i += 1
    parts.append(r"\Z")
    return re.compile("".join(parts))


def _compile_rules(
    rules: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], re.Pattern[str], re.Pattern[str] | None]]:
    """Compile valid custom-rule regexes and optional anchored globs."""
    compiled: list[tuple[dict[str, Any], re.Pattern[str], re.Pattern[str] | None]] = []
    for rule in rules:
        try:
            rx = re.compile(rule["pattern"])
        except re.error:
            continue
        glob_rx = compile_glob_pattern(rule["glob"]) if rule["glob"] else None
        compiled.append((rule, rx, glob_rx))
    return compiled


def _scan_file_with_rules(
    filepath: Path,
    rel: str,
    compiled: list[tuple[dict[str, Any], re.Pattern[str], re.Pattern[str] | None]],
) -> list[SlopFinding]:
    """Apply compiled project custom rules to one file's text."""
    applicable = [(rule, rx) for rule, rx, grx in compiled if grx is None or grx.match(rel)]
    if not applicable:
        return []
    try:
        lines = filepath.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    hits: list[SlopFinding] = []
    for lineno, line in enumerate(lines, start=1):
        for rule, rx in applicable:
            if rx.search(line):
                hits.append(
                    SlopFinding(
                        severity=rule["severity"],
                        category="custom_rule",
                        message=f"[{rule['id']}] {rule['message']}",
                        file=rel,
                        line=lineno,
                        confidence=0.95,
                        rule_id=f"repo-guard/custom/{rule['id']}",
                        remediation=rule["remediation"] or f"Resolve custom rule `{rule['id']}`: {rule['message']}",
                    )
                )
    return hits


def scan_custom_rules(
    root: Path,
    files: Sequence[Path],
    cfg: dict[str, Any] | None = None,
) -> list[SlopFinding]:
    """Run project-local custom rules from `.repo-guard/config.json` across `files`."""
    effective_cfg = cfg if cfg is not None else _config.load(root)
    compiled = _compile_rules(load_custom_rules(effective_cfg))
    if not compiled:
        return []

    findings: list[SlopFinding] = []
    for filepath in files:
        rel = _rel_posix(filepath, root)
        if rel.startswith((".repo-guard/", ".ai/")):
            continue
        findings.extend(_scan_file_with_rules(filepath, rel, compiled))
    return findings


def _read_raw_config(root: Path) -> tuple[Path, dict[str, Any]]:
    """Load raw `.repo-guard/config.json`, raising ValueError on malformed JSON."""
    write_path = state_paths.state_path(root, "config.json")
    read_path = state_paths.resolve_read_path(root, "config.json")
    if not read_path.is_file():
        return write_path, {}
    try:
        loaded = json.loads(read_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in {read_path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected a JSON object in {read_path}")
    return write_path, loaded


def _write_raw_config(path: Path, data: dict[str, Any]) -> None:
    """Atomically write `.repo-guard/config.json`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _slugify_id(raw_id: str) -> str:
    """Normalize a custom rule ID into lowercase kebab-case."""
    return _SLUG_RE.sub("-", raw_id.lower()).strip("-")[:64]


def _build_rule_entry(spec: dict[str, Any]) -> dict[str, Any]:
    """Validate non-empty fields and regex, then build a normalized rule dictionary."""
    slug = _slugify_id(str(spec.get("id") or ""))
    pattern = str(spec.get("pattern") or "").strip()
    message = str(spec.get("message") or "").strip()
    if not slug or not pattern or not message:
        raise ValueError("Custom rules require non-empty --id, --pattern, and --message")
    re.compile(pattern)  # Raises re.error if pattern is invalid
    raw_sev = str(spec.get("severity") or "medium").lower()
    entry: dict[str, Any] = {
        "id": slug,
        "pattern": pattern,
        "severity": raw_sev if raw_sev in VALID_SEVERITIES else "medium",
        "message": message,
    }
    for key in ("glob", "remediation"):
        val = str(spec.get(key) or "").strip()
        if val:
            entry[key] = val
    return entry


def add_custom_rule(root: Path, spec: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    """Validate and persist a custom project rule into `.repo-guard/config.json`."""
    entry = _build_rule_entry(spec)
    write_path, data = _read_raw_config(root)
    existing = [
        r for r in (data.get("custom_rules") or [])
        if isinstance(r, dict) and r.get("id") != entry["id"]
    ]
    existing.append(entry)
    data["custom_rules"] = existing
    _write_raw_config(write_path, data)
    return write_path, entry


def remove_custom_rule(root: Path, rule_id: str) -> tuple[Path, bool]:
    """Remove a custom rule by ID from `.repo-guard/config.json`; return `(path, removed)`."""
    slug = _slugify_id(rule_id)
    write_path, data = _read_raw_config(root)
    before = [r for r in (data.get("custom_rules") or []) if isinstance(r, dict)]
    after = [r for r in before if r.get("id") not in (rule_id, slug)]
    if len(after) == len(before):
        return write_path, False
    data["custom_rules"] = after
    _write_raw_config(write_path, data)
    return write_path, True


def _build_rule_parser() -> argparse.ArgumentParser:
    """Build argument parser for `repo-guard rule add|list|remove`."""
    parser = argparse.ArgumentParser(
        prog="repo-guard rule",
        description="Manage promotable project-local custom rules in .repo-guard/config.json.",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    p_add = sub.add_parser("add", help="Add or update a custom banned-pattern rule.")
    p_add.add_argument("path", nargs="?", default=".", help="Project root (default: .)")
    p_add.add_argument("--id", required=True, help="Stable kebab-case rule ID.")
    p_add.add_argument("--pattern", required=True, help="Python regular expression to flag.")
    p_add.add_argument("--message", required=True, help="Actionable message when rule triggers.")
    p_add.add_argument("--severity", choices=VALID_SEVERITIES, default="medium")
    p_add.add_argument("--glob", dest="glob_pattern", default="", help="Optional anchored glob (e.g. src/**/*.py).")
    p_add.add_argument("--remediation", default="", help="Optional remediation hint.")

    p_list = sub.add_parser("list", help="List configured project-local custom rules.")
    p_list.add_argument("path", nargs="?", default=".", help="Project root (default: .)")
    p_list.add_argument("--json", dest="as_json", action="store_true", help="Output JSON.")

    p_rm = sub.add_parser("remove", help="Remove a custom rule by ID.")
    p_rm.add_argument("rule_id", help="Rule ID to remove.")
    p_rm.add_argument("path", nargs="?", default=".", help="Project root (default: .)")
    return parser


def _handle_rule_add(root: Path, parsed: argparse.Namespace) -> int:
    """Execute `repo-guard rule add` with strict validation."""
    try:
        cfg_path, entry = add_custom_rule(
            root,
            {
                "id": parsed.id,
                "pattern": parsed.pattern,
                "message": parsed.message,
                "severity": parsed.severity,
                "glob": parsed.glob_pattern,
                "remediation": parsed.remediation,
            },
        )
    except (re.error, ValueError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 2
    print(f"[rule added] {entry['id']} ({entry['severity']}) -> {cfg_path}")
    return 0


def _handle_rule_list(root: Path, as_json: bool) -> int:
    """Execute `repo-guard rule list`."""
    rules = load_custom_rules(_config.load(root))
    if as_json:
        print(json.dumps(rules, indent=2))
        return 0
    if not rules:
        print(f"No custom rules configured in {root}")
        return 0
    for rule in rules:
        scope = f" [{rule['glob']}]" if rule["glob"] else ""
        print(f"- [{rule['severity']}] {rule['id']}{scope}: {rule['message']} (/{rule['pattern']}/)")
    return 0


def _handle_rule_remove(root: Path, rule_id: str) -> int:
    """Execute `repo-guard rule remove` without clobbering malformed configs."""
    try:
        cfg_path, removed = remove_custom_rule(root, rule_id)
    except ValueError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 2
    if not removed:
        sys.stderr.write(f"Rule not found: {rule_id}\n")
        return 1
    print(f"[rule removed] {rule_id} from {cfg_path}")
    return 0


def cmd_rule(args: Sequence[str]) -> int:
    """CLI handler for `repo-guard rule add|list|remove`."""
    parsed = _build_rule_parser().parse_args(list(args))
    root = Path(parsed.path).resolve()
    if not root.is_dir():
        sys.stderr.write(f"Error: not a directory: {parsed.path}\n")
        return 2
    if parsed.action == "add":
        return _handle_rule_add(root, parsed)
    if parsed.action == "list":
        return _handle_rule_list(root, parsed.as_json)
    return _handle_rule_remove(root, parsed.rule_id)
