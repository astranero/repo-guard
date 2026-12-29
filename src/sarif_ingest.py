#!/usr/bin/env python3
"""
sarif_ingest — First-class SARIF 2.1.0 ingester for CodeQL & external OSS scanners.

Ingests SARIF 2.1.0 reports emitted by CodeQL, Gitleaks, Opengrep, Grype, Checkov,
Ruff, and other SARIF-producing tools into canonical `repo-guard` findings with
`engine="sarif:<driver>"`, enforcing workspace path-traversal and 50 MiB size guards.
"""
from __future__ import annotations

import json
import posixpath
import re
import urllib.parse
from pathlib import Path
from typing import Any, Sequence

import mcp_ext_tools
import sarif_reporter

MAX_SARIF_BYTES = 50 * 1024 * 1024
_CWE_RE = re.compile(r"(?:external/cwe/)?cwe[-_]?0*(\d+)\b", re.IGNORECASE)
_LEVEL_TO_SEV = {"error": "high", "warning": "medium", "note": "low", "none": "info"}
_VALID_SEVS = frozenset({"critical", "high", "medium", "low", "info"})
_DRIVER_CATEGORIES = {
    "gitleaks": "security",
    "betterleaks": "security",
    "trufflehog": "security",
    "kingfisher": "security",
    "grype": "dependency",
    "osv-scanner": "dependency",
    "trivy": "dependency",
    "checkov": "iac",
    "zizmor": "iac",
    "ruff": "style",
    "biome": "style",
    "eslint": "style",
}


def _slug_driver(name: str) -> str:
    """Normalize a SARIF driver name into a lowercase slug for `sarif:<driver>`."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower()).strip("-")
    return slug or "unknown"


def _sanitize_artifact_uri(raw_uri: str, root: Path | None) -> str:
    """Normalize a SARIF artifactLocation URI and neutralize `..` path traversal."""
    text = str(raw_uri or "").strip()
    if not text:
        return "."
    if text.lower().startswith("file://"):
        text = urllib.parse.unquote(urllib.parse.urlparse(text).path)
    else:
        text = urllib.parse.unquote(text)
    posix = sarif_reporter.normalize_posix_path(text, root)
    parts = [seg for seg in posix.split("/") if seg not in ("", ".", "..")]
    clean = posixpath.normpath("/".join(parts)) if parts else "."
    return "." if clean in ("", ".", "..") else clean


def _index_source_rules(src: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> None:
    """Populate `by_id` with rules from one SARIF driver or extension object."""
    for idx, rule in enumerate(src.get("rules") or ()):
        if not isinstance(rule, dict):
            continue
        rid = str(rule.get("id") or "").strip()
        if rid:
            by_id[rid] = rule
        by_id.setdefault(f"__idx_{idx}", rule)


def _index_run_rules(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Index SARIF driver and extension rule objects by `id` and ordinal string index."""
    tool = run.get("tool") if isinstance(run.get("tool"), dict) else {}
    driver = tool.get("driver") if isinstance(tool.get("driver"), dict) else {}
    sources = [driver, *(ext for ext in (tool.get("extensions") or ()) if isinstance(ext, dict))]
    by_id: dict[str, dict[str, Any]] = {}
    for src in sources:
        _index_source_rules(src, by_id)
    return by_id


def _lookup_rule(result: dict[str, Any], rules_index: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    """Resolve `(rule_id, rule_metadata)` for one SARIF result."""
    rule_ref = result.get("rule") if isinstance(result.get("rule"), dict) else {}
    rule_id = str(result.get("ruleId") or rule_ref.get("id") or "").strip()
    if rule_id and rule_id in rules_index:
        return rule_id, rules_index[rule_id]
    r_idx = result.get("ruleIndex", rule_ref.get("index"))
    if isinstance(r_idx, int) and f"__idx_{r_idx}" in rules_index:
        rule_obj = rules_index[f"__idx_{r_idx}"]
        return rule_id or str(rule_obj.get("id") or f"sarif/rule-{r_idx}"), rule_obj
    return rule_id or "sarif/rule", {}


def _is_suppressed(result: dict[str, Any]) -> bool:
    """Return True when a SARIF result carries an active (non-rejected) suppression."""
    suppressions = result.get("suppressions")
    if not isinstance(suppressions, list) or not suppressions:
        return False
    return any(
        isinstance(s, dict) and str(s.get("status") or "accepted").lower() != "rejected"
        for s in suppressions
    )


def _severity_from_security_score(raw: Any) -> str:
    """Map CodeQL `properties.security-severity` float string (`0.0`-`10.0`) to severity, or empty string."""
    if raw is None or isinstance(raw, bool):
        return ""
    try:
        score = float(raw)
    except (TypeError, ValueError):
        return ""
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    return "medium" if score >= 4.0 else "low"


def _resolve_severity(result: dict[str, Any], rule: dict[str, Any]) -> str:
    """Determine normalized severity from security-severity, explicit property, or SARIF level."""
    res_props = result.get("properties") if isinstance(result.get("properties"), dict) else {}
    rule_props = rule.get("properties") if isinstance(rule.get("properties"), dict) else {}
    for props in (res_props, rule_props):
        sec_sev = _severity_from_security_score(props.get("security-severity"))
        if sec_sev:
            return sec_sev
        explicit = str(props.get("severity") or "").strip().lower()
        if explicit in _VALID_SEVS:
            return explicit
    default_cfg = rule.get("defaultConfiguration") if isinstance(rule.get("defaultConfiguration"), dict) else {}
    level = str(result.get("level") or default_cfg.get("level") or "warning").strip().lower()
    return _LEVEL_TO_SEV.get(level, "medium")


def _dict_id_tokens(items: Any, *, nested_key: str = "") -> list[str]:
    """Extract string `id` tokens from a list of SARIF mapping objects."""
    out: list[str] = []
    for entry in items or ():
        target = entry.get(nested_key) if (nested_key and isinstance(entry, dict)) else entry
        if isinstance(target, dict) and target.get("id"):
            out.append(str(target["id"]))
    return out


def _collect_cwe_tokens(result: dict[str, Any], rule: dict[str, Any]) -> list[str]:
    """Collect candidate CWE strings from SARIF taxa, relationships, and tags."""
    tokens = _dict_id_tokens(result.get("taxa")) + _dict_id_tokens(rule.get("relationships"), nested_key="target")
    for obj in (result, rule):
        props = obj.get("properties")
        if isinstance(props, dict):
            tokens.extend(str(tag) for tag in (props.get("tags") or ()))
    return tokens


def _extract_cwes(result: dict[str, Any], rule: dict[str, Any]) -> list[str]:
    """Extract deduplicated canonical `CWE-<n>` values from taxa, relationships, and tags."""
    cwes: list[str] = []
    for tok in _collect_cwe_tokens(result, rule):
        for match in _CWE_RE.finditer(tok):
            cid = f"CWE-{int(match.group(1))}"
            if cid not in cwes:
                cwes.append(cid)
    return cwes


def _extract_location(result: dict[str, Any], root: Path | None) -> tuple[str, int]:
    """Extract `(sanitized_rel_file, start_line)` from the primary SARIF location."""
    locs = result.get("locations")
    first = locs[0] if isinstance(locs, list) and locs and isinstance(locs[0], dict) else {}
    phys = first.get("physicalLocation") if isinstance(first.get("physicalLocation"), dict) else {}
    art = phys.get("artifactLocation") if isinstance(phys.get("artifactLocation"), dict) else {}
    region = phys.get("region") if isinstance(phys.get("region"), dict) else {}
    rel = _sanitize_artifact_uri(str(art.get("uri") or ""), root) if art else "."
    try:
        line = max(0, int(region.get("startLine") or 0))
    except (TypeError, ValueError):
        line = 0
    return rel, line


def _resolve_category(driver_slug: str, cwes: list[str], rule: dict[str, Any]) -> str:
    """Resolve canonical repo-guard category from SARIF driver name and rule tags."""
    base = _DRIVER_CATEGORIES.get(driver_slug)
    if base == "style" and cwes:
        return "security"
    if base:
        return base
    props = rule.get("properties") if isinstance(rule.get("properties"), dict) else {}
    tags = {str(t).lower() for t in (props.get("tags") or ())}
    if cwes or "security" in tags:
        return "security"
    return "security"


def _extract_text(obj: Any) -> str:
    """Extract plain text from a SARIF message/help mapping."""
    if not isinstance(obj, dict):
        return ""
    return str(obj.get("text") or obj.get("markdown") or "").strip()


def _result_to_finding(
    result: dict[str, Any],
    rules_index: dict[str, dict[str, Any]],
    driver_name: str,
    driver_slug: str,
    root: Path | None,
) -> dict[str, Any]:
    """Convert one SARIF 2.1.0 result object into a canonical repo-guard finding dict."""
    rule_id, rule = _lookup_rule(result, rules_index)
    cwes = _extract_cwes(result, rule)
    rel_file, start_line = _extract_location(result, root)
    message = _extract_text(result.get("message")) or _extract_text(rule.get("shortDescription")) or rule_id
    remediation = (
        _extract_text(rule.get("help"))
        or _extract_text(rule.get("fullDescription"))
        or f"Review {driver_name} finding `{rule_id}` and apply remediation."
    )[:300]
    raw_fps = result.get("partialFingerprints")
    partial_fps = {str(k): str(v) for k, v in raw_fps.items()} if isinstance(raw_fps, dict) else {}
    finding: dict[str, Any] = {
        "severity": _resolve_severity(result, rule),
        "category": _resolve_category(driver_slug, cwes, rule),
        "rule_id": rule_id,
        "cwe": cwes[0] if cwes else "",
        "message": message,
        "file": rel_file,
        "line": start_line,
        "confidence": 0.90,
        "remediation": remediation,
        "engine": f"sarif:{driver_slug}",
        "sarif_driver": driver_name,
        "partial_fingerprints": partial_fps,
        "_from": "sarif_ingest",
    }
    if len(cwes) > 1:
        finding["cwes"] = cwes
    return finding


def _parse_sarif_run(
    run: dict[str, Any], root_path: Path | None, include_suppressed: bool,
) -> list[dict[str, Any]]:
    """Extract canonical findings from a single SARIF 2.1.0 `run` mapping."""
    tool = run.get("tool") if isinstance(run.get("tool"), dict) else {}
    driver = tool.get("driver") if isinstance(tool.get("driver"), dict) else {}
    driver_name = str(driver.get("name") or "unknown").strip() or "unknown"
    driver_slug = _slug_driver(driver_name)
    rules_index = _index_run_rules(run)
    out: list[dict[str, Any]] = []
    for res in run.get("results") or ():
        if isinstance(res, dict) and (include_suppressed or not _is_suppressed(res)):
            out.append(_result_to_finding(res, rules_index, driver_name, driver_slug, root_path))
    return out


def parse_sarif_document(
    document: dict[str, Any],
    *,
    root: Path | str | None = None,
    include_suppressed: bool = False,
) -> list[dict[str, Any]]:
    """Parse an in-memory SARIF 2.1.0 JSON object into canonical `repo-guard` findings."""
    if not isinstance(document, dict) or not isinstance(document.get("runs"), list):
        raise ValueError("Invalid SARIF document: expected JSON object with a 'runs' list")
    root_path = Path(root).resolve() if root is not None else None
    findings: list[dict[str, Any]] = []
    for run in document["runs"]:
        if isinstance(run, dict):
            findings.extend(_parse_sarif_run(run, root_path, include_suppressed))
    return findings


def _resolve_sarif_path(sarif_path: Path | str, root: Path | str | None, *, enforce_workspace: bool) -> Path:
    """Validate SARIF file path against sensitive host paths and optional workspace root."""
    if root is not None and enforce_workspace:
        return mcp_ext_tools.resolve_safe_workspace_path(sarif_path, Path(root))
    cand = Path(str(sarif_path)).expanduser()
    resolved = cand.resolve() if cand.is_absolute() else (
        (Path(root).resolve() / cand).resolve() if root is not None else cand.resolve()
    )
    if mcp_ext_tools.is_sensitive_host_path(resolved):
        raise PermissionError(f"Access to sensitive host credential path is forbidden: {sarif_path}")
    return resolved


def ingest_sarif_file(
    sarif_path: Path | str,
    *,
    root: Path | str | None = None,
    enforce_workspace: bool = True,
    max_bytes: int = MAX_SARIF_BYTES,
    include_suppressed: bool = False,
) -> list[dict[str, Any]]:
    """Load, validate, and parse a SARIF 2.1.0 file with path-traversal and 50 MiB size guards."""
    resolved = _resolve_sarif_path(sarif_path, root, enforce_workspace=enforce_workspace)
    if not resolved.is_file():
        raise FileNotFoundError(f"SARIF file not found: {sarif_path}")
    size = resolved.stat().st_size
    if size > max_bytes:
        raise ValueError(f"SARIF file exceeds max size limit ({size} > {max_bytes} bytes): {resolved.name}")
    try:
        doc = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to parse SARIF JSON from {resolved.name}: {exc}") from exc
    return parse_sarif_document(doc, root=root, include_suppressed=include_suppressed)


def ingest_sarif_paths(
    paths: Sequence[Path | str],
    root: Path | str,
    *,
    enforce_workspace: bool = False,
    include_suppressed: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Ingest one or more SARIF files and return `(findings, receipts)` for `check_runner`."""
    all_findings: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    for raw_path in paths:
        hits = ingest_sarif_file(
            raw_path, root=root, enforce_workspace=enforce_workspace, include_suppressed=include_suppressed,
        )
        all_findings.extend(hits)
        drivers = sorted({str(h.get("engine") or "sarif:unknown") for h in hits}) or ["sarif"]
        receipts.append({
            "tool": drivers[0] if len(drivers) == 1 else "sarif",
            "domain": "sast",
            "available": True,
            "version": "2.1.0",
            "used": True,
            "mode": "oss",
            "findings_count": len(hits),
            "source": str(raw_path),
            "elapsed_ms": 0,
            "error": "",
        })
    return all_findings, receipts


__all__ = [
    "MAX_SARIF_BYTES",
    "ingest_sarif_file",
    "ingest_sarif_paths",
    "parse_sarif_document",
]
