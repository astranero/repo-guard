#!/usr/bin/env python3
"""
secret_bridges — Priority-ordered OSS secret-scanning CLI bridges & redaction layer.

Delegates working-tree and unlimited Git-history secret scanning to proven compiled
CLI scanners (`betterleaks` -> `gitleaks` -> `kingfisher` -> opt-in `trufflehog`)
via `bridge_registry`, enforcing zero raw-secret leakage via `SecretBuffer` redaction
and strictly opt-in live network credential verification (`verify=False` default).
"""
from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Any, Sequence

import bridge_registry
import secret_verifier

SECRET_TOOL_ORDER: tuple[str, ...] = ("betterleaks", "gitleaks", "kingfisher", "trufflehog")
_OWASP_AUTH = "A07:2025 Authentication Failures"


@dataclass(frozen=True)
class _SecretHit:
    tool: str
    rule_id: str
    file_path: str
    line: int
    raw_secret: str
    description: str
    severity: str = "high"
    commit: str = ""
    verified: bool = False


def _redact(raw: str) -> str:
    """Return a non-reversible masked preview via `SecretBuffer`."""
    return secret_verifier.SecretBuffer(raw).preview if raw else "****"


def _scrub_text(text: str, raw: str, preview: str) -> str:
    """Strip any occurrence of `raw` (or its interior slice) from `text`."""
    if not text or not raw:
        return text
    cleaned = text.replace(raw, preview)
    if len(raw) >= 12:
        cleaned = cleaned.replace(raw[4:-4], "****")
    return cleaned


def _make_secret_finding(hit: _SecretHit) -> dict[str, Any]:
    """Build a canonical, redacted `repo-guard` secret finding dict."""
    preview = _redact(hit.raw_secret)
    desc = _scrub_text(hit.description or hit.rule_id, hit.raw_secret, preview)
    short_commit = hit.commit[:12] if hit.commit else ""
    suffix = f" (commit {short_commit})" if short_commit else ""
    finding: dict[str, Any] = {
        "severity": hit.severity,
        "category": "security",
        "rule_id": f"{hit.tool}/{hit.rule_id}",
        "cwe": "CWE-798",
        "owasp": _OWASP_AUTH,
        "message": f"{hit.tool}: {desc}{suffix} [{preview}]",
        "file": str(hit.file_path or "."),
        "line": max(1, int(hit.line or 1)),
        "secret_preview": preview,
        "verified": hit.verified,
        "confidence": 0.96 if hit.verified else 0.94,
        "remediation": "Revoke and rotate the exposed credential immediately; purge it from Git history.",
        "engine": hit.tool,
    }
    if short_commit:
        finding["commit"] = short_commit
    return finding


def resolve_secret_tool(policy: bridge_registry.BridgePolicy) -> str | None:
    """Return the highest-priority installed secret CLI permitted by `policy`, or None."""
    for tool in SECRET_TOOL_ORDER:
        if bridge_registry.should_run_bridge(policy, tool) and shutil.which(tool):
            return tool
    return None


def _first_str(*vals: Any, default: str = "") -> str:
    for val in vals:
        if val:
            return str(val)
    return default


def _strip_prefix(raw: str, prefix: str) -> str | None:
    clean = prefix.lstrip("/").rstrip("/")
    if clean and (raw == clean or raw.startswith(clean + "/")):
        return raw[len(clean):].lstrip("/") or "."
    return None


def _relativize_abs_path(cand: Path, base: Path) -> str | None:
    if not cand.is_absolute():
        return None
    for c_try, b_try in ((cand, base), (cand.resolve(), base.resolve())):
        try:
            return c_try.relative_to(b_try).as_posix() or "."
        except (ValueError, OSError):
            continue
    return None


def _normalize_leaks_path(fpath: str, root: Path | None) -> str:
    """Relativize absolute, `./`-prefixed, or leading-slash-stripped leak paths against `root`."""
    raw = str(fpath or "").strip().replace("\\", "/")
    while raw.startswith("./"):
        raw = raw[2:]
    if not raw or raw == ".":
        return "."
    if root is None:
        return raw.lstrip("/") or "."
    cand = Path(raw)
    for base in (root, root.resolve()):
        rel = _relativize_abs_path(cand, base) or _strip_prefix(raw, base.as_posix())
        if rel is not None:
            return rel
    return raw.lstrip("/") or "."


def _leaks_item_to_finding(it: dict[str, Any], tool: str, *, root: Path | None = None) -> dict[str, Any]:
    loc = it.get("location") if isinstance(it.get("location"), dict) else {}
    match_obj = it.get("match") if isinstance(it.get("match"), dict) else {}
    attrs = it.get("attributes") if isinstance(it.get("attributes"), dict) else {}
    rule_id = _first_str(it.get("RuleID"), it.get("rule_id"), default="secret")
    fpath = _normalize_leaks_path(_first_str(it.get("File"), loc.get("path"), default="."), root)
    lineno = int(it.get("StartLine") or loc.get("start_line") or 1)
    raw = _first_str(it.get("Secret"), match_obj.get("value"), match_obj.get("full"), it.get("Match"))
    desc = _first_str(it.get("Description"), it.get("description"), default=rule_id)
    commit = _first_str(it.get("Commit"), attrs.get("git.sha"))
    return _make_secret_finding(_SecretHit(
        tool=tool, rule_id=rule_id, file_path=fpath, line=lineno,
        raw_secret=raw, description=desc, commit=commit,
    ))


def _is_git_internal_path(fpath: str) -> bool:
    norm = fpath.replace("\\", "/")
    return (
        norm.startswith(".git/") or "/.git/" in norm
        or norm.startswith("__pycache__/") or "/__pycache__/" in norm
    )


def _parse_leaks_json(
    stdout: str, tool: str, *, root: Path | None = None, skip_git_internals: bool = False,
) -> list[dict[str, Any]]:
    """Parse `betterleaks` v2 (`{findings: [...]}`) or `gitleaks` JSON array into redacted findings."""
    try:
        parsed = json.loads((stdout or "").strip() or "[]")
    except ValueError:
        return []
    items = parsed.get("findings") if isinstance(parsed, dict) else parsed
    if not isinstance(items, list):
        return []
    hits = [_leaks_item_to_finding(it, tool, root=root) for it in items if isinstance(it, dict)]
    return [h for h in hits if not (skip_git_internals and _is_git_internal_path(str(h.get("file") or "")))]


def _run_leaks_cli(
    tool: str, root: Path, policy: bridge_registry.BridgePolicy, scan_history: bool,
) -> bridge_registry.BridgeResult:
    """Invoke `betterleaks` (`filesystem`/`git --output - --silent`) or `gitleaks` (`dir`/`git`)."""
    use_git = bool(scan_history and (root / ".git").exists())
    if tool == "betterleaks":
        subcmd = "git" if use_git else "filesystem"
        args = [subcmd, ".", "--output", "-", "--silent"]
    else:
        subcmd = "git" if use_git else "dir"
        args = [subcmd, ".", "--report-format", "json", "--report-path", "-", "--no-banner"]
    timeout = bridge_registry.bridge_timeout(policy, tool, fallback=45)
    run = bridge_registry.run_cli_tool(tool, args, cwd=root, timeout=timeout)
    if not run.available or run.error:
        return bridge_registry.BridgeResult(
            tool=tool, domain="secrets", available=run.available, used=False,
            mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error,
        )
    hits = _parse_leaks_json(run.stdout, tool, root=root, skip_git_internals=not use_git)
    return bridge_registry.BridgeResult(
        tool=tool, domain="secrets", available=True, used=True, mode="oss",
        findings=hits, artifacts={"history_unlimited": use_git}, elapsed_ms=run.elapsed_ms,
    )


def _decode_json_objects(text: str) -> list[dict[str, Any]]:
    """Parse a JSON object, JSON array, or NDJSON text stream into dict objects."""
    try:
        parsed = json.loads(text)
        raw_list = parsed if isinstance(parsed, list) else [parsed]
        return [o for o in raw_list if isinstance(o, dict)]
    except ValueError:
        pass
    out: list[dict[str, Any]] = []
    for ln in text.splitlines():
        try:
            obj = json.loads(ln)
        except ValueError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _extract_kingfisher_entries(stdout: str) -> list[dict[str, Any]]:
    """Decode single JSON object, JSON array, or NDJSON output from `kingfisher scan`."""
    text = (stdout or "").strip()
    if not text:
        return []
    entries: list[dict[str, Any]] = []
    for obj in _decode_json_objects(text):
        nested = obj.get("findings")
        if isinstance(nested, list):
            entries.extend(it for it in nested if isinstance(it, dict))
        elif obj.get("ruleId") or obj.get("secret"):
            entries.append(obj)
    return entries


def _kf_item_to_finding(it: dict[str, Any], *, root: Path | None = None) -> dict[str, Any]:
    rule_obj = it.get("rule") if isinstance(it.get("rule"), dict) else {}
    find_obj = it.get("finding") if isinstance(it.get("finding"), dict) else it
    val_meta = find_obj.get("validation") if isinstance(find_obj.get("validation"), dict) else {}
    validated = str(val_meta.get("outcome") or "").strip().lower() == "valid"
    rule_id = _first_str(rule_obj.get("id"), it.get("ruleId"), it.get("rule_id"), default="secret")
    fpath = _normalize_leaks_path(_first_str(find_obj.get("path"), find_obj.get("file"), default="."), root)
    raw = _first_str(find_obj.get("snippet"), find_obj.get("secret"), find_obj.get("match"))
    desc = _first_str(rule_obj.get("description"), it.get("description"), default=rule_id)
    return _make_secret_finding(_SecretHit(
        tool="kingfisher", rule_id=rule_id, file_path=fpath, line=int(find_obj.get("line") or 1),
        raw_secret=raw, description=desc, severity="critical" if validated else "high",
        commit=_first_str(find_obj.get("commit")), verified=validated,
    ))


def _parse_kingfisher_json(stdout: str, *, root: Path | None = None) -> list[dict[str, Any]]:
    """Map `kingfisher scan --format json` output into redacted findings."""
    return [_kf_item_to_finding(it, root=root) for it in _extract_kingfisher_entries(stdout)]


def run_kingfisher_cli(
    target: str | Path,
    *,
    policy: bridge_registry.BridgePolicy | None = None,
    scan_history: bool = False,
    verify: bool = False,
) -> bridge_registry.BridgeResult:
    """Invoke the Apache-2.0 Rust `kingfisher` CLI on a path or inline text snippet."""
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    if not shutil.which("kingfisher"):
        return bridge_registry.BridgeResult(tool="kingfisher", domain="secrets", available=False, used=False, mode="fallback")
    timeout = bridge_registry.bridge_timeout(eff_policy, "kingfisher", fallback=45)
    target_path = Path(target)
    if target_path.exists():
        return _exec_kingfisher(target_path, timeout, scan_history=scan_history, verify=verify)
    with tempfile.TemporaryDirectory(prefix="rg-kf-") as tmp:
        snippet = Path(tmp) / "snippet.txt"
        snippet.write_text(str(target), encoding="utf-8")
        return _exec_kingfisher(snippet, timeout, scan_history=False, verify=verify)


def _exec_kingfisher(
    scan_target: Path, timeout: int, *, scan_history: bool, verify: bool,
) -> bridge_registry.BridgeResult:
    """Run `kingfisher scan` against an existing filesystem path."""
    args = ["scan", str(scan_target), "--format", "json", "--no-update-check"]
    if not verify:
        args.append("--no-validate")
    if not scan_history:
        args.extend(["--git-history", "none"])
    cwd = scan_target if scan_target.is_dir() else scan_target.parent
    run = bridge_registry.run_cli_tool("kingfisher", args, cwd=cwd, timeout=timeout)
    if not run.available or run.error:
        return bridge_registry.BridgeResult(
            tool="kingfisher", domain="secrets", available=run.available, used=False,
            mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error,
        )
    hits = _parse_kingfisher_json(run.stdout, root=cwd)
    return bridge_registry.BridgeResult(
        tool="kingfisher", domain="secrets", available=True, used=True, mode="oss",
        findings=hits, artifacts={"history_unlimited": scan_history}, elapsed_ms=run.elapsed_ms,
    )


def _trufflehog_location(item: dict[str, Any]) -> tuple[str, int, str]:
    """Extract `(file, line, commit)` from TruffleHog `SourceMetadata.Data`."""
    meta = item.get("SourceMetadata") if isinstance(item.get("SourceMetadata"), dict) else {}
    data = meta.get("Data") if isinstance(meta.get("Data"), dict) else {}
    src = data.get("Git") if isinstance(data.get("Git"), dict) else data.get("Filesystem")
    if not isinstance(src, dict):
        return ".", 1, ""
    return str(src.get("file") or "."), int(src.get("line") or 1), str(src.get("commit") or "")


def _th_item_to_finding(item: dict[str, Any], *, root: Path | None = None) -> dict[str, Any]:
    fpath, lineno, commit = _trufflehog_location(item)
    fpath = _normalize_leaks_path(fpath, root)
    verified = bool(item.get("Verified"))
    det = str(item.get("DetectorName") or "secret")
    return _make_secret_finding(_SecretHit(
        tool="trufflehog", rule_id=det.lower().replace(" ", "-"), file_path=fpath, line=lineno,
        raw_secret=str(item.get("Raw") or item.get("Redacted") or ""),
        description=str(item.get("DetectorDescription") or det),
        severity="critical" if verified else "high", commit=commit, verified=verified,
    ))


def _parse_trufflehog_ndjson(stdout: str, *, root: Path | None = None) -> list[dict[str, Any]]:
    """Parse TruffleHog NDJSON lines (ignoring non-JSON info lines) into redacted findings."""
    findings: list[dict[str, Any]] = []
    for obj in _decode_json_objects(stdout or ""):
        if obj.get("DetectorName") or obj.get("Raw"):
            findings.append(_th_item_to_finding(obj, root=root))
    return findings


def _run_trufflehog_cli(
    root: Path, policy: bridge_registry.BridgePolicy, scan_history: bool, verify: bool,
) -> bridge_registry.BridgeResult:
    """Invoke opt-in TruffleHog CLI with `--no-verification` unless `verify=True`."""
    use_git = bool(scan_history and (root / ".git").exists())
    args = (
        ["git", f"file://{root.resolve().as_posix()}", "--json"]
        if use_git
        else ["filesystem", str(root), "--json"]
    )
    if not verify:
        args.append("--no-verification")
    timeout = bridge_registry.bridge_timeout(policy, "trufflehog", fallback=60)
    run = bridge_registry.run_cli_tool("trufflehog", args, cwd=root, timeout=timeout)
    if not run.available or run.error:
        return bridge_registry.BridgeResult(
            tool="trufflehog", domain="secrets", available=run.available, used=False,
            mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error,
        )
    hits = _parse_trufflehog_ndjson(run.stdout, root=root)
    return bridge_registry.BridgeResult(
        tool="trufflehog", domain="secrets", available=True, used=True, mode="oss",
        findings=hits, artifacts={"history_unlimited": use_git}, elapsed_ms=run.elapsed_ms,
    )


def scan_secrets(
    root: Path | str,
    *,
    policy: bridge_registry.BridgePolicy | None = None,
    scan_history: bool = False,
    verify: bool = False,
) -> bridge_registry.BridgeResult:
    """Run the highest-priority permitted OSS secret scanner, or report fallback provenance."""
    root_path = Path(root)
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    if eff_policy.mode == "builtin":
        return bridge_registry.BridgeResult(
            tool="secret_engine", domain="secrets", available=True, used=False, mode="fallback",
        )
    tool = resolve_secret_tool(eff_policy)
    if tool is None:
        return bridge_registry.BridgeResult(
            tool="betterleaks", domain="secrets", available=False, used=False, mode="fallback",
        )
    if tool in ("betterleaks", "gitleaks"):
        return _run_leaks_cli(tool, root_path, eff_policy, scan_history)
    if tool == "kingfisher":
        return run_kingfisher_cli(root_path, policy=eff_policy, scan_history=scan_history, verify=verify)
    return _run_trufflehog_cli(root_path, eff_policy, scan_history, verify)


def _collect_secret_ignore_paths(cfg: dict[str, Any] | None) -> tuple[str, ...]:
    if not isinstance(cfg, dict):
        return ()
    buckets = (
        (cfg.get("security") or {}).get("ignore_paths") if isinstance(cfg.get("security"), dict) else None,
        (cfg.get("secrets") or {}).get("ignore_paths") if isinstance(cfg.get("secrets"), dict) else None,
        cfg.get("ignore_paths"),
        cfg.get("exclude_paths"),
    )
    out: list[str] = []
    for raw in buckets:
        if isinstance(raw, (list, tuple, set)):
            out.extend(str(p).strip() for p in raw if str(p or "").strip())
    return tuple(out)


def _matches_ignore_pattern(rel: str, pattern: str) -> bool:
    pat = pattern.replace("\\", "/").lstrip("./")
    if not pat:
        return False
    base = pat.rstrip("/")
    if rel == base or rel.startswith(base + "/"):
        return True
    return fnmatch(rel, pat) or fnmatch(rel, base + "/*")


def _filter_secret_hits(
    hits: Sequence[dict[str, Any]],
    tpath: Path,
    changed_rels: set[str] | None,
    ignore_paths: tuple[str, ...],
) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for item in hits:
        norm = _normalize_leaks_path(str(item.get("file") or ""), tpath)
        if changed_rels is not None and norm not in changed_rels:
            continue
        if any(_matches_ignore_pattern(norm, pat) for pat in ignore_paths):
            continue
        kept.append({**item, "file": norm} if item.get("file") != norm else item)
    return kept


def enrich_check_secrets(
    tpath: Path,
    parsed: Any,
    policy: bridge_registry.BridgePolicy,
    receipts: list[dict[str, Any]],
    *,
    cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Run OSS secret bridge (or built-in K8s + git-history fallback) for `check_runner`."""
    if getattr(parsed, "no_security", False):
        return []
    diff_range = getattr(parsed, "diff_range", None)
    changed_rels: set[str] | None = None
    if diff_range:
        import slop_models
        changed_rels = {
            _normalize_leaks_path(str(p), tpath)
            for p in slop_models.get_changed_files(tpath, diff_range)
        }
        if not changed_rels:
            return []
    scan_hist = bool(getattr(parsed, "scan_history", False))
    res = scan_secrets(tpath, policy=policy, scan_history=scan_hist, verify=False)
    receipt = res.to_receipt()
    receipts.append(receipt)
    if res.used:
        raw_hits: Sequence[dict[str, Any]] = res.findings
    else:
        import secret_engine
        raw_hits = list(secret_engine.scan_repo_k8s_secrets(tpath))
        if scan_hist:
            raw_hits = [*raw_hits, *secret_engine.scan_git_history_secrets(tpath)]
    import config as _config
    eff_cfg = cfg if cfg is not None else _config.load(tpath)
    filtered = _filter_secret_hits(raw_hits, tpath, changed_rels, _collect_secret_ignore_paths(eff_cfg))
    if res.used:
        receipt["findings_count"] = len(filtered)
    return filtered


__all__ = [
    "SECRET_TOOL_ORDER",
    "enrich_check_secrets",
    "resolve_secret_tool",
    "run_kingfisher_cli",
    "scan_secrets",
]
