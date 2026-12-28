#!/usr/bin/env python3
"""
sarif_reporter — GitHub Code Scanning compliant SARIF 2.1.0 serializer.

Normalizes detector findings (dicts or dataclasses) into SARIF 2.1.0 runs with
deduplicated rules, POSIX relative URIs, deterministic SHA-256 partial
fingerprints, and clone/similar-code related locations.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any, Iterable

SARIF_SCHEMA = (
    "https://schemastore.azurewebsites.net/schemas/json/sarif-2.1.0-rtm.5.json"
)
SARIF_VERSION = "2.1.0"
DEFAULT_TOOL_NAME = "repo-guard"
DEFAULT_TOOL_VERSION = "4.0.0"
TOOL_INFO_URI = "https://github.com/astranero/repo-guard"

_SEVERITY_TO_SARIF_LEVEL = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "low": "note",
    "info": "note",
}

_CATEGORY_DESCRIPTIONS = {
    "security": "Security vulnerability or dangerous code pattern",
    "complexity": "Function exceeds complexity, length, nesting, or parameter threshold",
    "duplicate_code": "Duplicated function body detected across codebase",
    "similar_code": "Near-duplicate function body suitable for shared abstraction",
    "circular_dependency": "Circular module import cycle detected",
    "architecture_violation": "Dependency violates configured architecture layer rules",
    "dead_code": "Unreachable statement or unreferenced private function",
    "naming_drift": "Identifier naming deviates from language or project convention",
    "pattern_fragmentation": "Conflicting error-handling styles mixed in the same file",
    "coupling": "Module exceeds internal import fan-out threshold",
    "import_ratio": "Abnormally high import-to-code ratio",
    "mocking": "Excessive test mocking relative to assertions",
    "docs": "Low public-function docstring coverage",
    "types": "Low function parameter type-hint coverage",
    "style": "Code formatting or naming style inconsistency",
    "convention": "Project or language convention violation",
    "boilerplate": "Excessive blank lines or stub boilerplate",
    "naming": "Semantically vague or numbered identifier name",
    "dependency": "Known security advisory in third-party dependency",
    "supply_chain": "Software supply-chain integrity, lockfile, CI/CD, or slopsquatting risk",
    "ai_guard": "AI agent security, rules-file poisoning, or invisible Unicode smuggling risk",
    "license": "Open-source dependency license policy violation",
    "structure": "Repository structure or AI-readiness issue",
    "testing": "Missing or weak automated test coverage signals",
}

_SEMGREP_TAG_RE = re.compile(r"\(semgrep:\s*([^)]+)\)")
_RELATED_TAIL_RE = re.compile(r"(?:;\s*(?:at|see)\s+|\bat\s+)([^\n]+)$")
_LOC_REF_RE = re.compile(r"([A-Za-z0-9_./\\-]+):(\d+)")


def get_tool_version() -> str:
    """Return the installed repo-guard distribution version, or the default."""
    try:
        return importlib.metadata.version("repo-guard")
    except importlib.metadata.PackageNotFoundError:
        return DEFAULT_TOOL_VERSION


def extract_findings(findings_or_report: Any) -> list[dict[str, Any]]:
    """Normalize a report object, report dict, or finding iterable into dicts."""
    raw_items: Iterable[Any]
    if isinstance(findings_or_report, dict) and "findings" in findings_or_report:
        raw_items = findings_or_report.get("findings") or []
    elif hasattr(findings_or_report, "findings"):
        raw_items = getattr(findings_or_report, "findings") or []
    else:
        raw_items = findings_or_report or []

    return [_finding_to_dict(item) for item in raw_items]


def _finding_to_dict(item: Any) -> dict[str, Any]:
    """Convert a finding dataclass or mapping into a plain dictionary."""
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "to_dict"):
        data = item.to_dict()
        related = getattr(item, "related_locations", None)
        if related and "related_locations" not in data:
            data["related_locations"] = related
        return data
    return {
        "severity": getattr(item, "severity", "low"),
        "category": getattr(item, "category", "general"),
        "message": getattr(item, "message", ""),
        "file": getattr(item, "file", ""),
        "line": getattr(item, "line", 0),
        "confidence": getattr(item, "confidence", 0.0),
        "related_locations": getattr(item, "related_locations", None),
    }


_RFC3986_SEGMENT_SAFE = ":@!$&'()*+,;=-._~"


def normalize_posix_path(raw_path: str | Path | None, root: Path | None = None) -> str:
    """Normalize a finding file path into a clean relative POSIX path."""
    text = str(raw_path or "").strip()
    if not text:
        return "."
    if root is not None:
        candidate = Path(text)
        if candidate.is_absolute():
            try:
                text = candidate.resolve().relative_to(root.resolve()).as_posix()
            except (ValueError, OSError):
                text = candidate.as_posix()
    posix = text.replace("\\", "/")
    while posix.startswith("./"):
        posix = posix[2:]
    posix = posix.lstrip("/")
    return posix or "."


def normalize_uri(raw_path: str | Path | None, root: Path | None = None) -> str:
    """Normalize a finding file path into a valid RFC-3986 POSIX relative URI for SARIF."""
    posix = normalize_posix_path(raw_path, root)
    if posix == ".":
        return "."
    # Encode each segment individually so `/` stays a path separator while spaces,
    # `#`, `?`, `%`, and non-ASCII bytes become valid RFC-3986 SARIF 2.1.0 URIs.
    return "/".join(
        urllib.parse.quote(segment, safe=_RFC3986_SEGMENT_SAFE)
        for segment in posix.split("/")
    )


def _slugify(value: str) -> str:
    """Convert arbitrary text into a lowercase hyphenated rule identifier segment."""
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "general"


def _complexity_rule(message_lower: str) -> tuple[str, str]:
    """Return specific complexity (rule_id, short_description) from finding text."""
    if "cognitive complexity" in message_lower:
        return (
            "repo-guard/complexity/cognitive",
            "Function exceeds SonarSource cognitive complexity limit",
        )
    if "cyclomatic complexity" in message_lower:
        return (
            "repo-guard/complexity/cyclomatic",
            "Function exceeds McCabe cyclomatic complexity limit",
        )
    if "levels deep" in message_lower:
        return (
            "repo-guard/complexity/nesting",
            "Function exceeds maximum block nesting depth",
        )
    if "takes " in message_lower and "params" in message_lower:
        return (
            "repo-guard/complexity/params",
            "Function exceeds maximum parameter count",
        )
    if " lines (>" in message_lower:
        return (
            "repo-guard/complexity/length",
            "Function exceeds maximum line length limit",
        )
    return ("repo-guard/complexity", _CATEGORY_DESCRIPTIONS["complexity"])


def _security_rule(message: str, message_lower: str) -> tuple[str, str]:
    """Return specific security (rule_id, short_description) from finding text."""
    semgrep_match = _SEMGREP_TAG_RE.search(message)
    if semgrep_match:
        check_id = semgrep_match.group(1).strip()
        return (
            f"repo-guard/semgrep/{_slugify(check_id)}",
            f"Semgrep SAST rule: {check_id}",
        )
    if "hardcoded secret" in message_lower:
        return (
            "repo-guard/security/hardcoded-secret",
            "Hardcoded credential or secret literal detected",
        )
    if "subprocess" in message_lower and "shell=true" in message_lower:
        return (
            "repo-guard/security/subprocess-shell",
            "Dangerous subprocess invocation with shell=True",
        )
    if "dangerous use" in message_lower:
        return (
            "repo-guard/security/dangerous-call",
            "Dangerous dynamic code or shell execution sink",
        )
    return ("repo-guard/security", _CATEGORY_DESCRIPTIONS["security"])


def _derive_rule_meta(finding: dict[str, Any]) -> tuple[str, str, str]:
    """Derive (rule_id, short_description, sarif_level) for a finding."""
    category = str(finding.get("category") or "general").strip().lower()
    severity = str(finding.get("severity") or "low").strip().lower()
    message = str(finding.get("message") or "")
    level = _SEVERITY_TO_SARIF_LEVEL.get(severity, "warning")

    explicit_id = finding.get("rule_id")
    if isinstance(explicit_id, str) and explicit_id.strip():
        desc = _CATEGORY_DESCRIPTIONS.get(category, f"repo-guard {category} rule")
        return explicit_id.strip(), desc, level

    lower = message.lower()
    if category == "complexity":
        rule_id, desc = _complexity_rule(lower)
        return rule_id, desc, level
    if category == "security":
        rule_id, desc = _security_rule(message, lower)
        return rule_id, desc, level

    rule_id = f"repo-guard/{_slugify(category)}"
    desc = _CATEGORY_DESCRIPTIONS.get(category, f"Repository quality check: {category}")
    return rule_id, desc, level


def _primary_fingerprint(
    rule_id: str,
    uri: str,
    start_line: int,
    message: str,
) -> str:
    """Compute deterministic SHA-256 primaryLocationLineHash for SARIF results."""
    payload = f"{rule_id}|{uri}|{start_line}|{message}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _explicit_related_refs(finding: dict[str, Any]) -> list[tuple[str, int, str]]:
    """Extract structured `related_locations` entries when provided on a finding."""
    explicit = finding.get("related_locations")
    if not isinstance(explicit, list):
        return []
    refs: list[tuple[str, int, str]] = []
    for entry in explicit:
        if isinstance(entry, dict) and entry.get("file"):
            refs.append(
                (str(entry["file"]), int(entry.get("line") or 1), str(entry.get("message") or ""))
            )
    return refs


def _message_related_refs(finding: dict[str, Any]) -> list[tuple[str, int, str]]:
    """Extract secondary `file:line` references from clone or similar-code messages."""
    category = str(finding.get("category") or "").lower()
    message = str(finding.get("message") or "")
    has_clone_hint = (
        category in ("duplicate_code", "similar_code")
        or "; at " in message
        or "; see " in message
    )
    if not has_clone_hint:
        return []
    tail_match = _RELATED_TAIL_RE.search(message)
    if not tail_match:
        return []
    return [
        (m.group(1), int(m.group(2)), f"Duplicate or similar code at {m.group(1)}:{m.group(2)}")
        for m in _LOC_REF_RE.finditer(tail_match.group(1))
    ]


def parse_related_locations(
    finding: dict[str, Any],
    primary_uri: str,
    primary_line: int,
    root: Path | None = None,
) -> list[dict[str, Any]]:
    """Extract SARIF relatedLocations from explicit metadata or clone messages."""
    raw_refs = _explicit_related_refs(finding) + _message_related_refs(finding)
    seen = {(primary_uri, primary_line)}
    related: list[dict[str, Any]] = []
    for ref_file, ref_line, ref_msg in raw_refs:
        uri = normalize_uri(ref_file, root)
        line = max(1, int(ref_line or 1))
        key = (uri, line)
        if key in seen:
            continue
        seen.add(key)
        related.append(
            {
                "id": len(related) + 1,
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": line},
                },
                "message": {"text": ref_msg or f"Related location at {uri}:{line}"},
            }
        )
    return related


def _sarif_result_entry(
    finding: dict[str, Any],
    rule_id: str,
    level: str,
    root_path: Path | None,
) -> dict[str, Any]:
    """Build a single SARIF 2.1.0 result object for a finding."""
    uri = normalize_uri(finding.get("file"), root_path)
    start_line = max(1, int(finding.get("line") or 1))
    message = str(finding.get("message") or "")
    result: dict[str, Any] = {
        "ruleId": rule_id,
        "level": level,
        "message": {"text": message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": start_line},
                }
            }
        ],
        "partialFingerprints": {
            "primaryLocationLineHash": _primary_fingerprint(rule_id, uri, start_line, message),
        },
    }
    related = parse_related_locations(finding, uri, start_line, root_path)
    if related:
        result["relatedLocations"] = related
    return result


def build_sarif(
    findings_or_report: Any,
    *,
    tool_name: str = DEFAULT_TOOL_NAME,
    tool_version: str | None = None,
    root: Path | str | None = None,
) -> dict[str, Any]:
    """Build a GitHub Code Scanning compliant SARIF 2.1.0 dictionary."""
    import security_rules

    root_path = Path(root) if root is not None else None
    rules_by_id: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    for raw_finding in extract_findings(findings_or_report):
        finding = security_rules.enrich_finding(raw_finding)
        rule_id, short_desc, level = _derive_rule_meta(raw_finding)
        category = str(finding.get("category") or "general").strip().lower()
        tags = [category]
        if finding.get("cwe"):
            tags.append(str(finding["cwe"]))
        if finding.get("owasp"):
            tags.append(str(finding["owasp"]))
        rule_entry: dict[str, Any] = {
            "id": rule_id,
            "shortDescription": {"text": short_desc},
            "defaultConfiguration": {"level": level},
            "properties": {"tags": list(dict.fromkeys(tags))},
        }
        if finding.get("remediation"):
            rule_entry["help"] = {"text": str(finding["remediation"])}
        rules_by_id.setdefault(rule_id, rule_entry)
        results.append(_sarif_result_entry(finding, rule_id, level, root_path))

    ordered_rules = [rules_by_id[rid] for rid in sorted(rules_by_id)]
    return {
        "$schema": SARIF_SCHEMA,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "version": tool_version or get_tool_version(),
                        "informationUri": TOOL_INFO_URI,
                        "rules": ordered_rules,
                    }
                },
                "results": results,
            }
        ],
    }


def format_sarif(
    findings_or_report: Any,
    *,
    tool_name: str = DEFAULT_TOOL_NAME,
    tool_version: str | None = None,
    root: Path | str | None = None,
) -> str:
    """Serialize findings into an indented SARIF 2.1.0 JSON string."""
    payload = build_sarif(
        findings_or_report,
        tool_name=tool_name,
        tool_version=tool_version,
        root=root,
    )
    return json.dumps(payload, indent=2)
