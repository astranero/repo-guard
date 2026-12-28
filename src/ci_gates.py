#!/usr/bin/env python3
"""ci_gates — PR-Delta Gating, Enhanced SARIF 2.1.0, Ratchet Policies & Dual-Forge Emitters."""
from __future__ import annotations

import ast
import copy
import datetime
import hashlib
import json
import re
import tomllib
import uuid
from pathlib import Path
from typing import Any

import autofix_codemods
import sarif_reporter
import state_paths
import ts_engine
import workbench_ops

_SECURITY_SEVERITY = {"critical": "9.5", "high": "8.9", "medium": "5.5", "low": "2.5", "info": "0.5"}
_RD_SEVERITY = {"critical": "ERROR", "high": "ERROR", "medium": "WARNING", "low": "INFO", "info": "INFO"}
_GL_SAST_SEV = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low", "info": "Info"}
_GL_CQ_SEV = {"critical": "blocker", "high": "critical", "medium": "major", "low": "minor", "info": "info"}
_MODE_BLOCK_SEVS = {
    "inform": frozenset(),
    "block_critical": frozenset({"critical"}),
    "block_high": frozenset({"critical", "high"}),
    "strict": frozenset({"critical", "high", "medium", "low"}),
}
_DEFAULT_POLICY: dict[str, Any] = {
    "mode": "inform",
    "ratchet": {"enabled": False, "max_debt": None, "block_debt_increase": True},
    "suppressions": [],
}
_TRACE_HOP_RE = re.compile(r"([A-Za-z0-9_./\\-]+\.[A-Za-z0-9_]+):(\d+)(?:\s*\(([^)]+)\))?")
_INLINE_SUPPRESS_RE = re.compile(r"(?:#|//)\s*repo-guard:\s*(?:ignore|suppress)(?:\[([^\]]+)\])?(.*)$", re.IGNORECASE)
_INLINE_KV_RE = re.compile(r"""(\w+)\s*=\s*(?:"([^"]*)"|'([^']*)'|(\S+))""")
_UUID_NS = uuid.UUID("7f3b5c1a-4c8d-4b2f-9d0a-1e6c3b2a4f80")

_GITLAB_MR_CI_SNIPPET = """workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

repo_guard_mr_gate:
  stage: test
  image: python:3.12-slim
  script:
    - pip install --no-cache-dir repo-guard
    - repo-guard check . --format json > gl-repo-guard.json || true
  artifacts:
    when: always
    reports:
      sast: gl-sast-report.json
      codequality: gl-code-quality-report.json
"""


def _finding_coords(raw: dict[str, Any], root: Path | None) -> tuple[str, int, str]:
    """Return `(rel_posix_file, start_line, rule_id)` for a finding dict."""
    return (
        sarif_reporter.normalize_posix_path(raw.get("file"), root),
        max(1, int(raw.get("line") or 1)),
        sarif_reporter._derive_rule_meta(raw)[0],
    )

def _resolve_source_file(raw_path: str | Path | None, root: Path | None) -> Path | None:
    """Resolve a finding's file path to an existing readable file on disk, or None."""
    text = str(raw_path or "").strip()
    if not text:
        return None
    cand = Path(text)
    if cand.is_file():
        return cand
    joined = (root / sarif_reporter.normalize_posix_path(text, root)) if root is not None else None
    return joined if (joined is not None and joined.is_file()) else None

def _py_enclosing_scope(source: str, line_num: int) -> str:
    """Return dotted Python class/function FQDN enclosing `line_num`, or `<module>`."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return "<module>"
    chain: list[str] = []
    stmts: list[ast.stmt] = list(tree.body)
    while stmts:
        next_body: list[ast.stmt] = []
        for stmt in stmts:
            if isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                start = getattr(stmt, "lineno", 0)
                if start <= line_num <= (getattr(stmt, "end_lineno", start) or start):
                    chain.append(stmt.name)
                    next_body = list(stmt.body)
                    break
        stmts = next_body
    return ".".join(chain) if chain else "<module>"

def _ts_enclosing_scope(source: str, ext: str, line_num: int) -> str:
    """Return dotted Tree-sitter class/function scope enclosing `line_num`, or `<module>`."""
    lang = ts_engine.language_for_ext(ext)
    tree, raw = ts_engine._parse_bytes(source, lang) if lang else (None, b"")
    if tree is None:
        return "<module>"
    row, scopes, stack = max(0, line_num - 1), [], [tree.root_node]
    sym_types = ts_engine.CLASS_TYPES | ts_engine.FUNC_TYPES | ts_engine.EXPR_FUNC_TYPES
    while stack:
        node = stack.pop()
        if not (node.start_point[0] <= row <= node.end_point[0]):
            continue
        if node.is_named and node.type in sym_types:
            sym_name = ts_engine._name_of(node, raw)
            if sym_name:
                scopes.append((node.start_point[0], sym_name))
        stack.extend(node.named_children)
    scopes.sort(key=lambda item: item[0])
    return ".".join(name for _, name in scopes) if scopes else "<module>"

def compute_ast_fingerprint(finding: dict[str, Any], root: Path | None = None) -> str:
    """Compute a line-shift-stable SHA-256 fingerprint anchored to AST scope & normalized code."""
    root_path = Path(root) if root is not None else None
    rel_posix, line_num, raw_rule = _finding_coords(finding, root_path)
    scope = "<module>"
    norm_line = " ".join(re.sub(r":\d+", "", str(finding.get("message") or "")).split())
    source_path = _resolve_source_file(finding.get("file"), root_path)
    if source_path is not None:
        try:
            text = source_path.read_text(encoding="utf-8", errors="replace")
            suffix = source_path.suffix.lower()
            scope = _py_enclosing_scope(text, line_num) if suffix in (".py", ".pyi") else _ts_enclosing_scope(text, suffix, line_num)
            lines = text.splitlines()
            if 1 <= line_num <= len(lines):
                norm_line = " ".join(lines[line_num - 1].strip().split())
        except OSError:
            pass
    return hashlib.sha256(f"{raw_rule.strip().lower()}|{rel_posix}|{scope}|{norm_line}".encode("utf-8")).hexdigest()


def _parse_trace_item(entry: Any, root: Path | None) -> dict[str, Any] | None:
    """Convert one taint_trace or related_location entry into `{uri, line, message}`."""
    if isinstance(entry, dict) and entry.get("file"):
        msg = entry.get("message") or entry.get("symbol") or "Taint hop"
        return {"uri": sarif_reporter.normalize_uri(entry["file"], root), "line": max(1, int(entry.get("line") or 1)), "message": str(msg)}
    if isinstance(entry, str) and (hit := _TRACE_HOP_RE.search(entry)):
        return {"uri": sarif_reporter.normalize_uri(hit.group(1), root), "line": max(1, int(hit.group(2))), "message": hit.group(3) or entry.strip()}
    return None

def _normalize_trace_hops(finding: dict[str, Any], root: Path | None) -> list[dict[str, Any]]:
    """Extract ordered `{uri, line, message}` hops from `taint_trace` or `related_locations`."""
    raw_seq = finding.get("taint_trace") if isinstance(finding.get("taint_trace"), list) else []
    if not raw_seq and isinstance(finding.get("related_locations"), list):
        raw_seq = finding["related_locations"]
    return [parsed for entry in raw_seq if (parsed := _parse_trace_item(entry, root)) is not None]

def _build_code_flows(finding: dict[str, Any], root: Path | None) -> list[dict[str, Any]]:
    """Build SARIF 2.1.0 `codeFlows` / `threadFlows` when multi-hop trace data is present."""
    hops = _normalize_trace_hops(finding, root)
    if not hops:
        return []
    tf_locs = [
        {
            "nestingLevel": 0, "executionOrder": idx,
            "location": {
                "physicalLocation": {"artifactLocation": {"uri": h["uri"]}, "region": {"startLine": h["line"]}},
                "message": {"text": h["message"]},
            },
        }
        for idx, h in enumerate(hops, 1)
    ]
    return [{"threadFlows": [{"locations": tf_locs}]}]

def _load_sarif_payload(baseline_sarif: dict[str, Any] | Path | str | None) -> dict[str, Any] | None:
    """Load a baseline SARIF document from a dict or filesystem path."""
    if isinstance(baseline_sarif, dict):
        return baseline_sarif
    path = Path(baseline_sarif) if baseline_sarif is not None else None
    if path is None or not path.is_file():
        return None
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else None
    except (OSError, json.JSONDecodeError):
        return None

def _result_match_key(result: dict[str, Any]) -> str:
    """Return canonical matching key (AST fingerprint preferred) for SARIF baseline diffing."""
    fps = result.get("partialFingerprints") or {}
    if fps.get("repoGuardAst/v1"):
        return f"ast:{fps['repoGuardAst/v1']}"
    if fps.get("primaryLocationLineHash"):
        return f"line:{fps['primaryLocationLineHash']}"
    loc = ((result.get("locations") or [{}])[0].get("physicalLocation") or {})
    return f"loc:{result.get('ruleId', '')}|{(loc.get('artifactLocation') or {}).get('uri', '')}|{(loc.get('region') or {}).get('startLine', 1)}"

def _classify_baseline_state(res: dict[str, Any], base_by_key: dict[str, dict[str, Any]], matched_keys: set[str]) -> str:
    """Determine SARIF `baselineState` (`new`, `unchanged`, `updated`) for one current result."""
    key = _result_match_key(res)
    prev = base_by_key.get(key)
    if prev is None:
        return "new"
    matched_keys.add(key)
    same = prev.get("level") == res.get("level") and (prev.get("message") or {}).get("text") == (res.get("message") or {}).get("text")
    return "unchanged" if same else "updated"

def _append_absent_results(run: dict[str, Any], base_run: dict[str, Any], base_by_key: dict[str, dict[str, Any]], matched_keys: set[str]) -> None:
    """Append `baselineState: 'absent'` records for resolved alerts and register missing rules."""
    known_rules = {r["id"] for r in run["tool"]["driver"]["rules"]}
    base_rules = {r["id"]: r for r in ((base_run.get("tool") or {}).get("driver") or {}).get("rules", [])}
    for key, prev in base_by_key.items():
        if key in matched_keys:
            continue
        absent_copy = copy.deepcopy(prev)
        absent_copy["baselineState"] = "absent"
        run["results"].append(absent_copy)
        rid = absent_copy.get("ruleId")
        if rid and rid not in known_rules and rid in base_rules:
            run["tool"]["driver"]["rules"].append(copy.deepcopy(base_rules[rid]))
            known_rules.add(rid)

def _apply_baseline_diff(run: dict[str, Any], base_doc: dict[str, Any], baseline_guid: str | None) -> None:
    """Annotate `run['results']` with SARIF `baselineState` and append `absent` alerts."""
    base_run = (base_doc.get("runs") or [{}])[0]
    auto_guid = (base_run.get("automationDetails") or {}).get("guid")
    fallback_guid = str(uuid.uuid5(_UUID_NS, json.dumps(base_run.get("results", []), sort_keys=True)))
    run["baselineGuid"] = baseline_guid or auto_guid or fallback_guid
    base_by_key = {_result_match_key(r): r for r in (base_run.get("results") or []) if r.get("baselineState") != "absent"}
    matched_keys: set[str] = set()
    for res in run["results"]:
        res["baselineState"] = _classify_baseline_state(res, base_by_key, matched_keys)
    _append_absent_results(run, base_run, base_by_key, matched_keys)

def build_enhanced_sarif(
    findings: Any,
    *,
    root: Path | str | None = None,
    baseline_sarif: dict[str, Any] | Path | str | None = None,
    baseline_guid: str | None = None,
) -> dict[str, Any]:
    """Build SARIF 2.1.0 with AST fingerprints, security-severity, codeFlows & baselineState."""
    root_path = Path(root) if root is not None else None
    normalized = sarif_reporter.extract_findings(findings)
    sarif = sarif_reporter.build_sarif(normalized, root=root_path)
    run = sarif["runs"][0]
    run.setdefault("automationDetails", {})["guid"] = str(uuid.uuid4())
    rules_by_id = {rule["id"]: rule for rule in run["tool"]["driver"]["rules"]}
    for finding, result in zip(normalized, run["results"]):
        sec_score = _SECURITY_SEVERITY.get(str(finding.get("severity") or "low").strip().lower(), "2.5")
        result.setdefault("partialFingerprints", {})["repoGuardAst/v1"] = compute_ast_fingerprint(finding, root_path)
        result.setdefault("properties", {})["security-severity"] = sec_score
        if (rule_obj := rules_by_id.get(result["ruleId"])) is not None:
            cur = float(rule_obj.setdefault("properties", {}).get("security-severity", "0.0"))
            rule_obj["properties"]["security-severity"] = str(max(cur, float(sec_score)))
        if (flows := _build_code_flows(finding, root_path)):
            result["codeFlows"] = flows
    if (base_doc := _load_sarif_payload(baseline_sarif)) is not None:
        _apply_baseline_diff(run, base_doc, baseline_guid)
    return sarif


def _extract_taint_hop_files(finding: dict[str, Any], root: Path | None) -> set[str]:
    """Collect POSIX file paths referenced in a finding's taint trace or related locations."""
    files = {sarif_reporter.normalize_posix_path(h["uri"], root) for h in _normalize_trace_hops(finding, root)}
    files.update(sarif_reporter.normalize_posix_path(m.group(1), root) for m in _TRACE_HOP_RE.finditer(str(finding.get("message") or "")))
    return files

def _classify_delta_reason(raw: dict[str, Any], norm_ranges: dict[str, list[Any]], related_set: set[str], root_path: Path | None) -> str:
    """Return PR-delta match reason (`changed_hunk`, `taint_hop`, `related_file`) or `''`."""
    rel_file, line_num = sarif_reporter.normalize_posix_path(raw.get("file"), root_path), int(raw.get("line") or 0)
    spans = norm_ranges.get(rel_file) or []
    if (bool(spans) if line_num <= 0 else any(len(s) >= 2 and int(s[0]) <= line_num <= int(s[1]) for s in spans)):
        return "changed_hunk"
    if _extract_taint_hop_files(raw, root_path) & (set(norm_ranges) | related_set):
        return "taint_hop"
    return "related_file" if rel_file in related_set else ""

def filter_pr_delta_findings(
    findings: list[dict[str, Any]],
    changed_ranges: dict[str, list[Any]],
    *,
    related_files: set[str] | list[str] | None = None,
    root: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Filter findings to changed hunks or 1-hop taint traces touching changed/related files."""
    root_path = Path(root) if root is not None else None
    norm_ranges = {sarif_reporter.normalize_posix_path(k, root_path): v for k, v in (changed_ranges or {}).items()}
    related_set = {sarif_reporter.normalize_posix_path(k, root_path) for k in (related_files or ())}
    return [
        {**raw, "in_pr_delta": True, "pr_delta_reason": reason}
        for raw in findings
        if (reason := _classify_delta_reason(raw, norm_ranges, related_set, root_path))
    ]


def _deep_merge_policy(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep-merge user policy overrides onto defaults without mutating inputs."""
    merged = copy.deepcopy(base)
    for key, val in (override or {}).items():
        merged[key] = _deep_merge_policy(merged[key], val) if isinstance(val, dict) and isinstance(merged.get(key), dict) else copy.deepcopy(val)
    return merged

def _read_policy_file(path: Path, is_toml: bool) -> dict[str, Any] | None:
    """Read a TOML or JSON policy file safely, returning a dict or None."""
    if not path.is_file():
        return None
    try:
        raw_text = path.read_text(encoding="utf-8")
        parsed = tomllib.loads(raw_text) if is_toml else json.loads(raw_text)
        return parsed if isinstance(parsed, dict) else None
    except (OSError, tomllib.TOMLDecodeError, json.JSONDecodeError):
        return None

def load_policy(root: Path | str) -> dict[str, Any]:
    """Load ratchet policy from `.repo-guard/policy.toml`, `.repo-guard/config.json`, or `.ai/config.json`."""
    root_path = Path(root)
    if (toml_cfg := _read_policy_file(state_paths.state_path(root_path, "policy.toml"), True)) is not None:
        return _deep_merge_policy(_DEFAULT_POLICY, toml_cfg)
    cfg_path = state_paths.resolve_read_path(root_path, "config.json")
    if (json_cfg := _read_policy_file(cfg_path, False)) is not None:
        section = json_cfg["policy"] if isinstance(json_cfg.get("policy"), dict) else json_cfg
        return _deep_merge_policy(_DEFAULT_POLICY, section)
    return copy.deepcopy(_DEFAULT_POLICY)

def _parse_iso_date(raw_date: Any) -> datetime.date | None:
    """Parse a `YYYY-MM-DD` string or `datetime.date` safely, returning None if invalid."""
    if isinstance(raw_date, datetime.date) and not isinstance(raw_date, datetime.datetime):
        return raw_date
    try:
        return datetime.date.fromisoformat(raw_date.strip()) if isinstance(raw_date, str) else None
    except ValueError:
        return None

def _parse_inline_marker(line_text: str) -> dict[str, Any] | None:
    """Parse key/value attributes from an inline `repo-guard: ignore` comment."""
    hit = _INLINE_SUPPRESS_RE.search(line_text)
    if not hit:
        return None
    parsed: dict[str, Any] = {"rule_id": (hit.group(1) or "").strip()}
    for kv in _INLINE_KV_RE.finditer(hit.group(2) or ""):
        key, val = kv.group(1).lower(), next((g for g in kv.groups()[1:] if g is not None), "")
        if key in ("expires", "expires_on"):
            parsed["expires_on"] = val
        elif key == "reason":
            parsed["reason"] = val
    return parsed

def _read_inline_suppression(finding: dict[str, Any], root: Path | None) -> dict[str, Any] | None:
    """Extract suppression metadata from finding dict or inline comment on source line."""
    if isinstance(finding.get("suppression"), dict):
        return dict(finding["suppression"])
    source_path, line_num = _resolve_source_file(finding.get("file"), root), int(finding.get("line") or 0)
    if source_path is None or line_num <= 0:
        return None
    try:
        lines = source_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    return _parse_inline_marker(lines[line_num - 1]) if line_num <= len(lines) else None

def _entry_matches_finding(entry: dict[str, Any], ast_fp: str, coords: tuple[str, int, str], root: Path | None) -> bool:
    """Return True if a configured suppression rule matches a finding's coordinates."""
    rel_file, line_num, rule_id = coords
    if not (entry.get("fingerprint") or entry.get("rule_id") or entry.get("file")):
        return False
    if entry.get("fingerprint") and entry["fingerprint"] != ast_fp:
        return False
    if entry.get("rule_id") and entry["rule_id"] != rule_id:
        return False
    if entry.get("file") and sarif_reporter.normalize_posix_path(entry["file"], root) != rel_file:
        return False
    return not (entry.get("line") and int(entry["line"]) != line_num)

def _validate_suppression(sup: dict[str, Any], finding: dict[str, Any], today_date: datetime.date) -> tuple[bool, dict[str, Any] | None]:
    """Validate suppression `reason` and `expires_on`, returning `(is_valid, policy_finding)`."""
    reason, expires_date = str(sup.get("reason") or "").strip(), _parse_iso_date(sup.get("expires_on"))
    rel_file, line_num, rule_id = str(finding.get("file") or ""), int(finding.get("line") or 1), sarif_reporter._derive_rule_meta(finding)[0]
    if not reason or expires_date is None:
        return False, {"severity": "medium", "category": "policy", "rule_id": "repo-guard/policy/invalid-suppression", "message": f"Invalid suppression for {rule_id}: requires non-empty 'reason' and ISO 'expires_on' (YYYY-MM-DD).", "file": rel_file, "line": line_num, "confidence": 1.0}
    if expires_date < today_date:
        return False, {"severity": "high", "category": "policy", "rule_id": "repo-guard/policy/expired-suppression", "message": f"Expired suppression for {rule_id}: expired on {expires_date.isoformat()} (reason: {reason}).", "file": rel_file, "line": line_num, "confidence": 1.0}
    return True, None

def _match_suppression(raw: dict[str, Any], suppressions: list[dict[str, Any]], root_path: Path | None) -> dict[str, Any] | None:
    """Find a configured or inline rule-matching suppression for one finding."""
    ast_fp, coords = compute_ast_fingerprint(raw, root_path), _finding_coords(raw, root_path)
    sup = next((e for e in suppressions if isinstance(e, dict) and _entry_matches_finding(e, ast_fp, coords, root_path)), None)
    if sup is not None:
        return sup
    inline_sup = _read_inline_suppression(raw, root_path)
    if inline_sup is not None and (not inline_sup.get("rule_id") or inline_sup["rule_id"] == coords[2]):
        return inline_sup
    return None


def _partition_suppressions(findings: list[dict[str, Any]], suppressions: list[dict[str, Any]], today_date: datetime.date, root_path: Path | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Split findings into `(active, suppressed, policy_findings, expired_findings)`."""
    active, suppressed, policy_findings, expired_findings = [], [], [], []
    for raw in findings:
        sup = _match_suppression(raw, suppressions, root_path)
        if sup is None:
            active.append(raw)
            continue
        is_valid, pol_issue = _validate_suppression(sup, raw, today_date)
        if is_valid:
            suppressed.append(raw)
            continue
        active.append(raw)
        if pol_issue is not None:
            policy_findings.append(pol_issue)
            if pol_issue["rule_id"].endswith("expired-suppression"):
                expired_findings.append(pol_issue)
    return active, suppressed, policy_findings, expired_findings

def _resolve_baseline_debt(baseline_debt: int | None, ratchet_cfg: dict[str, Any], baseline_sarif: dict[str, Any] | Path | str | None) -> int | None:
    """Resolve effective monotonic debt cap from explicit arg, policy config, or baseline SARIF."""
    if baseline_debt is not None:
        return int(baseline_debt)
    if ratchet_cfg.get("max_debt") is not None:
        return int(ratchet_cfg["max_debt"])
    base_doc = _load_sarif_payload(baseline_sarif) if ratchet_cfg.get("enabled") else None
    runs = (base_doc or {}).get("runs") or []
    return sum(1 for r in (runs[0].get("results") or []) if r.get("baselineState") != "absent") if runs else None

def _tally_and_block(all_active: list[dict[str, Any]], mode: str) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Count findings per severity band and select those blocked by `mode`."""
    counts = {sev: 0 for sev in ("critical", "high", "medium", "low", "info")}
    blocking_sevs = _MODE_BLOCK_SEVS.get(mode, frozenset())
    blocking: list[dict[str, Any]] = []
    for item in all_active:
        sev = str(item.get("severity") or "low").strip().lower()
        counts[sev if sev in counts else "low"] += 1
        if sev in blocking_sevs:
            blocking.append(item)
    return counts, blocking

def evaluate_ratchet_policy(
    findings: list[dict[str, Any]],
    policy: dict[str, Any] | None = None,
    *,
    baseline_sarif: dict[str, Any] | Path | str | None = None,
    baseline_debt: int | None = None,
    today: datetime.date | str | None = None,
    root: Path | str | None = None,
) -> dict[str, Any]:
    """Evaluate progressive mode, monotonic debt ratchet, and expiring suppressions."""
    eff_policy = _deep_merge_policy(_DEFAULT_POLICY, policy or {})
    mode = str(eff_policy.get("mode") or "inform").strip().lower()
    today_date = _parse_iso_date(today) or datetime.date.today()
    root_path = Path(root) if root is not None else None
    active, suppressed, pol_issues, expired = _partition_suppressions(
        sarif_reporter.extract_findings(findings), list(eff_policy.get("suppressions") or []), today_date, root_path
    )
    all_active = active + pol_issues
    counts, blocking = _tally_and_block(all_active, mode)
    reasons = [f"Mode '{mode}' blocked {len(blocking)} finding(s)."] if blocking else []
    ratchet_cfg = eff_policy.get("ratchet") or {}
    eff_baseline = _resolve_baseline_debt(baseline_debt, ratchet_cfg, baseline_sarif)
    ratchet_violated = bool(eff_baseline is not None and ((baseline_debt is not None) or ratchet_cfg.get("enabled")) and len(all_active) > eff_baseline)
    if ratchet_violated:
        reasons.append(f"Debt ratchet violated: total_debt={len(all_active)} exceeds baseline_debt={eff_baseline}.")
    return {
        "passed": not reasons, "mode": mode, "blocking_reasons": reasons, "blocking_findings": blocking,
        "active_findings": all_active, "suppressed_findings": suppressed, "expired_suppressions": expired,
        "policy_findings": pol_issues, "total_debt": len(all_active), "baseline_debt": eff_baseline,
        "ratchet_violated": ratchet_violated, "counts": counts,
    }


def _extract_suggestion_line(root: Path, rel_file: str, finding: dict[str, Any]) -> tuple[str, str] | None:
    """Compute a safe single-line deterministic codemod suggestion `(new_line, title)` if available."""
    target = root / rel_file
    if not target.is_file():
        return None
    preview = autofix_codemods.compute_codemod_preview(root, target, rel_file, finding, workbench_ops.sha256_text)
    if not preview.get("available"):
        return None
    old_lines, new_lines = str(preview.get("old_text") or "").splitlines(), str(preview.get("new_text") or "").splitlines()
    line_num = max(1, int(finding.get("line") or 1))
    if len(old_lines) == len(new_lines) and line_num <= len(new_lines) and old_lines[line_num - 1] != new_lines[line_num - 1]:
        return new_lines[line_num - 1], str(preview.get("title") or "Safe autofix")
    return None

def build_github_pr_review(findings: list[dict[str, Any]], root: Path | str, *, changed_files: set[str] | list[str] | dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a single batched GitHub PR Review payload with ```suggestion blocks & fork fallback."""
    root_path = Path(root)
    allowed = {sarif_reporter.normalize_posix_path(f, root_path) for f in changed_files} if changed_files is not None else None
    comments: list[dict[str, Any]] = []
    for raw in sarif_reporter.extract_findings(findings):
        rel_file, line_num, rule_id = _finding_coords(raw, root_path)
        if allowed is not None and rel_file not in allowed:
            continue
        body = f"**[{str(raw.get('severity') or 'low').upper()}] `{rule_id}`**: {raw.get('message', '')}"
        if (suggestion := _extract_suggestion_line(root_path, rel_file, raw)) is not None:
            body += f"\n\n_{suggestion[1]}_\n```suggestion\n{suggestion[0]}\n```"
        comments.append({"path": rel_file, "line": line_num, "side": "RIGHT", "body": body})
    summary = (
        f"## repo-guard PR Security & Quality Check\nFindings annotated: **{len(comments)}**.\n\n"
        "> **Fork PR fallback**: Fork PRs with read-only `GITHUB_TOKEN` cannot post review comments (HTTP 403); "
        "publish `check_run_summary` to `$GITHUB_STEP_SUMMARY` or upload SARIF instead."
    )
    return {"event": "COMMENT", "body": f"repo-guard automated review ({len(comments)} inline comment(s)).", "comments": comments, "check_run_summary": summary, "fork_pr_fallback": True}

def build_reviewdog_rdformat(findings: list[dict[str, Any]], root: Path | str | None = None) -> dict[str, Any]:
    """Build a Reviewdog Diagnostic Format (`rdjson` / `rdformat`) JSON payload."""
    root_path, diagnostics = (Path(root) if root is not None else None), []
    for raw in sarif_reporter.extract_findings(findings):
        rel_file, line_num, rule_id = _finding_coords(raw, root_path)
        diag: dict[str, Any] = {
            "message": str(raw.get("message") or ""), "code": {"value": rule_id},
            "location": {"path": rel_file, "range": {"start": {"line": line_num, "column": 1}}},
            "severity": _RD_SEVERITY.get(str(raw.get("severity") or "low").lower(), "WARNING"),
        }
        if root_path is not None and (suggestion := _extract_suggestion_line(root_path, rel_file, raw)) is not None:
            pos = {"line": line_num, "column": 1}
            diag["suggestions"] = [{"range": {"start": pos, "end": pos}, "text": suggestion[0]}]
        diagnostics.append(diag)
    return {"source": {"name": sarif_reporter.DEFAULT_TOOL_NAME, "url": sarif_reporter.TOOL_INFO_URI}, "severity": "WARNING", "diagnostics": diagnostics}

def build_gitlab_sast_report(findings: list[dict[str, Any]], root: Path | str | None = None) -> dict[str, Any]:
    """Build a GitLab SAST schema v15.1.4 JSON report dictionary."""
    root_path = Path(root) if root is not None else None
    now_iso, vulns = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), []
    for raw in sarif_reporter.extract_findings(findings):
        rel_file, line_num, rule_id = _finding_coords(raw, root_path)
        ids = [{"type": "repo_guard", "name": rule_id, "value": rule_id}]
        if raw.get("cwe"):
            cwe_val = str(raw["cwe"]).upper()
            ids.append({"type": "cwe", "name": cwe_val, "value": cwe_val.replace("CWE-", "")})
        vulns.append({
            "id": compute_ast_fingerprint(raw, root_path)[:32], "name": rule_id,
            "description": str(raw.get("message") or ""), "identifiers": ids,
            "severity": _GL_SAST_SEV.get(str(raw.get("severity") or "low").lower(), "Medium"),
            "location": {"file": rel_file, "start_line": line_num},
        })
    meta = {"id": "repo-guard", "name": "repo-guard", "version": sarif_reporter.get_tool_version(), "vendor": {"name": "repo-guard"}}
    return {"version": "15.1.4", "scan": {"analyzer": meta, "scanner": dict(meta), "type": "sast", "status": "success", "start_time": now_iso, "end_time": now_iso}, "vulnerabilities": vulns}

def build_gitlab_codequality_report(findings: list[dict[str, Any]], root: Path | str | None = None) -> list[dict[str, Any]]:
    """Build a GitLab Code Quality (CodeClimate subset) JSON array."""
    root_path = Path(root) if root is not None else None
    return [
        {
            "description": str(raw.get("message") or ""), "check_name": coords[2],
            "fingerprint": compute_ast_fingerprint(raw, root_path)[:32],
            "severity": _GL_CQ_SEV.get(str(raw.get("severity") or "low").lower(), "minor"),
            "location": {"path": coords[0], "lines": {"begin": coords[1]}},
        }
        for raw in sarif_reporter.extract_findings(findings)
        if (coords := _finding_coords(raw, root_path))
    ]

def render_gitlab_mr_ci_snippet() -> str:
    """Render a `.gitlab-ci.yml` snippet configured with `workflow:rules` for MR pipelines."""
    return _GITLAB_MR_CI_SNIPPET
