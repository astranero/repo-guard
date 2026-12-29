#!/usr/bin/env python3
"""
linter_bridges — Optional fast-path native linter bridges (`ruff`, `biome`, `eslint`).

Delegates language-native lint rules to compiled/native CLIs when installed on PATH
while preserving `repo-guard`'s unique Cognitive Complexity, LCOM4, Martin SDP,
coupling, and AI-slop analyzers.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import bridge_registry
import sarif_reporter


def _rel_path(raw: str, root: Path) -> str:
    return sarif_reporter.normalize_posix_path(raw, root)


def _run_linter_cli(
    tool: str,
    args: list[str],
    root: Path | str,
    policy: bridge_registry.BridgePolicy | None,
    parser: Callable[[str, Path], list[dict[str, Any]]],
) -> bridge_registry.BridgeResult:
    """Shared bounded subprocess runner for optional native linter CLIs."""
    tpath = Path(root).resolve()
    eff = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    if eff.mode == "builtin" or tool in eff.disabled:
        return bridge_registry.BridgeResult(tool, "linter", available=False, used=False, mode="skipped")
    if bridge_registry.get_tool_spec(tool) is not None and not bridge_registry.should_run_bridge(eff, tool):
        return bridge_registry.BridgeResult(tool, "linter", available=False, used=False, mode="skipped")
    timeout = bridge_registry.bridge_timeout(eff, tool, fallback=30)
    cwd = tpath if tpath.is_dir() else tpath.parent
    run = bridge_registry.run_cli_tool(tool, [*args, str(tpath)], cwd=cwd, timeout=timeout)
    if not run.available or run.error:
        return bridge_registry.BridgeResult(tool, "linter", available=run.available, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error)
    return bridge_registry.BridgeResult(tool, "linter", available=True, used=True, mode="oss", findings=parser(run.stdout, tpath), elapsed_ms=run.elapsed_ms)


def _ruff_item_to_finding(item: dict[str, Any], root: Path) -> dict[str, Any]:
    code = str(item.get("code") or "RUFF")
    is_sec = code.upper().startswith("S")
    loc = item.get("location") if isinstance(item.get("location"), dict) else {}
    return {
        "severity": "medium" if is_sec else "low",
        "category": "security" if is_sec else "style",
        "rule_id": f"ruff/{code}",
        "cwe": "CWE-703" if is_sec else "",
        "file": _rel_path(str(item.get("filename") or "."), root),
        "line": max(1, int(loc.get("row") or 1)),
        "message": f"ruff ({code}): {item.get('message') or code}",
        "confidence": 0.95,
        "engine": "ruff",
    }


def parse_ruff_json(stdout: str, root: Path) -> list[dict[str, Any]]:
    """Parse `ruff check --output-format json` array into canonical findings."""
    raw = (stdout or "").strip()
    if not raw.startswith("["):
        return []
    try:
        items = json.loads(raw)
    except ValueError:
        return []
    return [_ruff_item_to_finding(it, root) for it in items if isinstance(it, dict)]


def run_ruff_bridge(
    root: Path | str, *, policy: bridge_registry.BridgePolicy | None = None,
) -> bridge_registry.BridgeResult:
    """Run optional `ruff check --output-format json` over `root`."""
    return _run_linter_cli("ruff", ["check", "--output-format", "json"], root, policy, parse_ruff_json)


def _biome_diag_to_finding(diag: dict[str, Any], root: Path) -> dict[str, Any]:
    loc = diag.get("location") if isinstance(diag.get("location"), dict) else {}
    path_obj = loc.get("path") if isinstance(loc.get("path"), dict) else {}
    raw_file = str(path_obj.get("file") or loc.get("file") or ".")
    sev_raw = str(diag.get("severity") or "warning").lower()
    sev = "medium" if sev_raw in ("error", "fatal") else "low"
    cat = str(diag.get("category") or "lint")
    desc = str(diag.get("description") or diag.get("message") or cat)
    return {
        "severity": sev, "category": "style", "rule_id": f"biome/{cat}", "cwe": "",
        "file": _rel_path(raw_file, root), "line": max(1, int(loc.get("line") or 1)),
        "message": f"biome ({cat}): {desc}", "confidence": 0.92, "engine": "biome",
    }


def parse_biome_json(stdout: str, root: Path) -> list[dict[str, Any]]:
    """Parse `biome check --reporter json` diagnostics into canonical findings."""
    try:
        data = json.loads((stdout or "").strip() or "{}")
    except ValueError:
        return []
    diags = data.get("diagnostics") if isinstance(data, dict) else []
    if not isinstance(diags, list):
        return []
    return [_biome_diag_to_finding(d, root) for d in diags if isinstance(d, dict)]


def run_biome_bridge(
    root: Path | str, *, policy: bridge_registry.BridgePolicy | None = None,
) -> bridge_registry.BridgeResult:
    """Run optional `biome check --reporter json` over `root`."""
    return _run_linter_cli("biome", ["check", "--reporter", "json"], root, policy, parse_biome_json)


def _eslint_entry_findings(entry: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    rel = _rel_path(str(entry.get("filePath") or "."), root)
    out: list[dict[str, Any]] = []
    for msg in entry.get("messages") or ():
        if not isinstance(msg, dict):
            continue
        rid = str(msg.get("ruleId") or "eslint")
        sev = "medium" if int(msg.get("severity") or 1) >= 2 else "low"
        out.append({
            "severity": sev, "category": "style", "rule_id": f"eslint/{rid}", "cwe": "",
            "file": rel, "line": max(1, int(msg.get("line") or 1)),
            "message": f"eslint ({rid}): {msg.get('message') or rid}", "confidence": 0.90, "engine": "eslint",
        })
    return out


def parse_eslint_json(stdout: str, root: Path) -> list[dict[str, Any]]:
    """Parse `eslint --format json` file-report array into canonical findings."""
    try:
        entries = json.loads((stdout or "").strip() or "[]")
    except ValueError:
        return []
    if not isinstance(entries, list):
        return []
    out: list[dict[str, Any]] = []
    for entry in entries:
        if isinstance(entry, dict):
            out.extend(_eslint_entry_findings(entry, root))
    return out


def run_eslint_bridge(
    root: Path | str, *, policy: bridge_registry.BridgePolicy | None = None,
) -> bridge_registry.BridgeResult:
    """Run optional `eslint --format json` over `root`."""
    return _run_linter_cli("eslint", ["--format", "json"], root, policy, parse_eslint_json)


def run_applicable_linters(
    root: Path | str, *, policy: bridge_registry.BridgePolicy | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run installed language-native linters applicable to `root` and return `(findings, receipts)`."""
    tpath = Path(root).resolve()
    eff = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    findings: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    has_py = any((tpath / m).exists() for m in ("pyproject.toml", "setup.py", "requirements.txt")) or any(tpath.glob("*.py"))
    has_js = (tpath / "package.json").is_file() or (tpath / "tsconfig.json").is_file()
    if has_py:
        res = run_ruff_bridge(tpath, policy=eff)
        if res.used:
            findings.extend(res.findings)
            receipts.append(res.to_receipt())
    if has_js:
        res_b = run_biome_bridge(tpath, policy=eff)
        if res_b.used:
            findings.extend(res_b.findings)
            receipts.append(res_b.to_receipt())
    return findings, receipts


__all__ = [
    "parse_biome_json",
    "parse_eslint_json",
    "parse_ruff_json",
    "run_applicable_linters",
    "run_biome_bridge",
    "run_eslint_bridge",
    "run_ruff_bridge",
]
