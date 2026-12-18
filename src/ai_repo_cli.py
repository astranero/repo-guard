#!/usr/bin/env python3
"""
ai_repo_cli — Pure-Python console entry point for `repo-guard` / `ai-repo`.

Provides 100% of analysis (`check`, `quality`/`slop`/`lint`, `drift`, `taste`,
`reflect`, `baseline`) and scaffolding (`init`, `ci`, `sync`, `health`, `new`)
commands cross-platform with zero Bash dependency.
"""
from __future__ import annotations

import argparse
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import cli_scaffolding
import reporters

MODULE_CMDS = {
    "taste": "taste_extractor", "quality": "slop_detector",
    "slop": "slop_detector", "lint": "slop_detector", "drift": "drift_detector",
}
SCAFFOLD_CMDS = {
    "init": cli_scaffolding.cmd_init, "ci": cli_scaffolding.cmd_ci,
    "sync": cli_scaffolding.cmd_sync, "health": cli_scaffolding.cmd_health,
    "new": cli_scaffolding.cmd_new, "create": cli_scaffolding.cmd_new,
}

USAGE = """repo-guard (alias: ai-repo) — SOTA AI-native quality, security, AI-guard, SBOM & VEX toolkit

Analysis & Compliance:
  repo-guard check         [path] [--diff RANGE] [--threshold N] [--coverage] [--no-sca]
                                  [--no-security] [--no-ai-guard] [--scan-history] [--record-history]
                                  [--format text|json|sarif|agent-plan] [--sarif FILE] [--html FILE]
                                  [--sbom FILE] [--sbom-format cyclonedx|spdx] [--sbom-profile standard|eu-cra]
                                  [--vex FILE] [--exposure internet_facing|internal|library|isolated]
  repo-guard quality       [path] [--no-security] [--format text|json|sarif] [--sarif FILE] [--html FILE]
  repo-guard drift         [path] [--json] [--diff RANGE]
  repo-guard sbom          [path] [--format cyclonedx|spdx|text] [--profile standard|eu-cra] [-o FILE]
  repo-guard vex           [path] [--exposure ...] [-o FILE] [--no-sca]
  repo-guard ai-guard      [path] [--json]
  repo-guard taste         [path] [--format ...]   (alias: scan)
  repo-guard reflect       [path] [--no-security]  Condensed quality + drift for AI loops
  repo-guard baseline      [path]                  Gate future checks on new debt only

In-Loop AI Agent Runtime, Workbench & MCP:
  repo-guard serve         [workspace] [--project PATH] [--port 18766]  Live project-switcher UI + HTTP MCP
  repo-guard mcp-serve     [workspace]             Start native MCP JSON-RPC 2.0 stdio server (8 tools)
  repo-guard install-mcp   [--target antigravity|claude|cursor|codex|all] [--workspace PATH]
  repo-guard mcp-pin       [path]                  Pin MCP configs into .ai/mcp-lock.json (CVE-2025-54136)
  repo-guard hook          pre-tool|post-tool      Claude Code / Cursor / Codex lifecycle hook handler
  repo-guard install-hooks [path] --target claude|cursor|codex

Scaffolding & Readiness (pure Python, cross-platform):
  repo-guard new <name> [--lang py|ts|rs|go] | init | ci | sync | health

Run `repo-guard <cmd> --help` for full options. Flags may appear before or after path.
"""

_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def _normalize(args: Sequence[str]) -> tuple[str | None, list[str]]:
    """Translate shell-style `--dir PATH` into `(path_or_None, remaining_args)`."""
    out: list[str] = []
    path: str | None = None
    i = 0
    while i < len(args):
        token = args[i]
        if token == "--dir" and i + 1 < len(args):
            path = args[i + 1]
            i += 2
            continue
        out.append(token)
        i += 1
    return path, out


def _run_module(module: str, args: Sequence[str]) -> int:
    """Invoke a detector module's CLI entrypoint preserving argument order."""
    sys.argv = [module, *args]
    try:
        runpy.run_module(module, run_name="__main__")
        return 0
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else (0 if exc.code is None else 1)


def _run_module_json(module: str, args: Sequence[str]) -> dict[str, Any]:
    """Run a detector module via `-m` and return its parsed `--json` output."""
    env = os.environ.copy()
    src_dir = str(Path(__file__).resolve().parent)
    env["PYTHONPATH"] = src_dir + os.pathsep + env.get("PYTHONPATH", "")
    try:
        proc = subprocess.run(
            [sys.executable, "-m", module, *args, "--json"],
            capture_output=True, text=True, env=env, timeout=600,
        )
        return json.loads(proc.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return {}


def _parse_check_args(args: Sequence[str]) -> tuple[argparse.Namespace | None, int | None]:
    """Parse CLI arguments for `check` supporting flags before or after path."""
    parser = argparse.ArgumentParser(
        prog="ai-repo check",
        description="Run quality, security, drift, structure, and optional coverage checks.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Path to project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--diff", "-d", dest="diff_range", default=None, help="Git diff range")
    parser.add_argument("--threshold", "-t", type=float, default=70.0, help="Minimum passing score")
    parser.add_argument("--coverage", action="store_true", help="Enforce line coverage floor")
    parser.add_argument("--no-sca", action="store_true", help="Skip dependency vulnerability scan")
    parser.add_argument("--no-security", action="store_true", help="Skip Semgrep SAST pass")
    parser.add_argument("--no-ai-guard", action="store_true", help="Skip AI-guard, CI/CD & Dockerfile checks")
    parser.add_argument("--scan-history", action="store_true", help="Scan git commit history for leaked secrets")
    parser.add_argument("--record-history", action="store_true", help="Append metrics snapshot to .ai/metrics-history.jsonl")
    parser.add_argument("--security-timeout", type=int, default=60, help="Semgrep timeout in seconds")
    parser.add_argument(
        "--format", dest="output_format", choices=["text", "json", "sarif", "agent-plan"], default="text",
        help="Stdout output format (default: text)",
    )
    parser.add_argument("--sarif", dest="sarif_path", default=None, help="Write SARIF 2.1.0 report")
    parser.add_argument("--html", dest="html_path", default=None, help="Write HTML dashboard")
    parser.add_argument("--sbom", dest="sbom_path", default=None, help="Write CycloneDX/SPDX SBOM file")
    parser.add_argument(
        "--sbom-format", dest="sbom_format", choices=["cyclonedx", "spdx"], default="cyclonedx",
        help="SBOM format for --sbom output (default: cyclonedx)",
    )
    parser.add_argument(
        "--sbom-profile", dest="sbom_profile", choices=["standard", "eu-cra"], default="standard",
        help="CycloneDX profile (`eu-cra` enforces BSI TR-03183-2)",
    )
    parser.add_argument("--vex", dest="vex_path", default=None, help="Write standalone OpenVEX 0.2.0 file")
    parser.add_argument(
        "--exposure", choices=["internet_facing", "internal", "library", "isolated"], default=None,
        help="Asset exposure level for SSVC risk tiering",
    )
    return cli_scaffolding._parse_args(parser, args)


def _has_blocking_high(findings: list[dict[str, Any]]) -> bool:
    """Return True if any non-structure high-severity finding is present."""
    return any(f.get("severity") == "high" and f.get("category") != "structure" for f in findings)


def _evaluate_check_gates(
    findings: list[dict[str, Any]], scores: tuple[float | None, ...], *,
    threshold: float, baselined: int, failed_gates: tuple[bool, ...],
) -> bool:
    """Return True if any blocking check gate failed (SPEC §5)."""
    if any(failed_gates) or _has_blocking_high(findings):
        return True
    if baselined and not findings:
        return False
    numeric = [s for s in scores if isinstance(s, (int, float))]
    return (min(numeric) if numeric else 100) < threshold


def _validate_target_dir(target: str) -> Path | None:
    """Return the validated target directory Path, or None after printing an error."""
    tpath = Path(target)
    if not tpath.exists():
        sys.stderr.write(f"Error: path does not exist: {target}\n")
        return None
    if not tpath.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return None
    return tpath


def _run_core_detectors(
    target: str,
    diff_range: str | None,
    no_security: bool,
    security_timeout: int | None = None,
) -> dict[str, dict[str, Any]]:
    """Run quality, drift, and structure detectors and return their parsed reports."""
    scope = ["--diff", diff_range] if diff_range else []
    quality_args = [target, *scope]
    if no_security:
        quality_args.append("--no-security")
    if security_timeout is not None:
        quality_args.extend(["--security-timeout", str(security_timeout)])
    return {
        "quality": _run_module_json("slop_detector", quality_args),
        "drift": _run_module_json("drift_detector", [target, *scope]),
        "structure": _run_module_json("structure_detector", [target]),
    }


def _collect_detector_findings(reports: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten findings across core detector reports while tagging their source."""
    findings: list[dict[str, Any]] = []
    for source_name, report in reports.items():
        for finding in report.get("findings", []):
            findings.append({**finding, "_from": source_name})
    return findings


_SECURITY_CATEGORIES = frozenset({"security", "ai_guard", "dependency", "supply_chain", "license"})


def _run_sca_check_full(tpath: Path) -> tuple[list[dict[str, Any]], str | None, list[dict[str, Any]]]:
    """Run dependency vulnerability scan and return `(findings, summary_note, raw_vulns)`."""
    import sca as _sca
    dep = _sca.scan(tpath)
    if dep["error"]:
        return [], f"dependency scan skipped ({dep['error']})", []
    if not dep["manifests"]:
        return [], None, []
    fallback_manifest = dep["manifests"][0]
    sca_findings = []
    for v in dep["vulnerable"]:
        fix_hint = f" (fix: upgrade to {v['fixed_version']})" if v.get("fixed_version") else ""
        aliases = v.get("aliases") or []
        id_label = ", ".join((aliases[:1] + v["ids"][:2])[:2])
        sca_findings.append({
            "severity": v["severity"],
            "category": "dependency",
            "rule_id": f"repo-guard/sca/{v['ecosystem'].lower()}",
            "cwe": "CWE-1395",
            "owasp": "A03:2025 Software Supply Chain Failures",
            "message": (
                f"Vulnerable dependency {v['name']} {v['version']} "
                f"({v['ecosystem']}): {v['count']} known advisory(ies) "
                f"— {id_label}{fix_hint}"
            ),
            "file": v.get("manifest") or fallback_manifest,
            "line": 0,
            "confidence": 0.95,
            "remediation": (
                f"Upgrade {v['name']} to {v['fixed_version']} or later and regenerate lockfile."
                if v.get("fixed_version")
                else f"Review advisory {id_label} on osv.dev and upgrade or mitigate {v['name']}."
            ),
            "_from": "sca",
        })
    bits = [f"{dep['dependencies']} deps checked"]
    if dep["unpinned"]:
        bits.append(f"{len(dep['unpinned'])} unpinned (not checkable)")
    if dep["truncated"]:
        bits.append("truncated at scan cap")
    return sca_findings, ", ".join(bits), list(dep["vulnerable"])


def _run_sca_check(tpath: Path) -> tuple[list[dict[str, Any]], str | None]:
    """Run dependency vulnerability scan and return `(findings, summary_note)`."""
    findings, note, _ = _run_sca_check_full(tpath)
    return findings, note


def _append_enabled(
    target: list[dict[str, Any]], items: list[dict[str, Any]], disabled: set[str], source: str,
) -> None:
    """Append non-disabled findings tagged with `_from=source` into `target`."""
    for item in items:
        if item.get("category") not in disabled:
            target.append({**item, "_from": source})


def _run_cross_file_taint(
    tpath: Path, disabled: set[str], extra: list[dict[str, Any]], ai_meta: dict[str, Any],
) -> None:
    """Run 2-pass cross-file taint analysis and attach Boundary Honesty metadata."""
    if "security" in disabled:
        return
    import taint_engine as _taint
    taint_rep = _taint.analyze_cross_file_taint(tpath)
    _append_enabled(extra, taint_rep.get("cross_file_findings") or [], disabled, "taint")
    ai_meta["taint"] = {
        "files_scanned": taint_rep["files_scanned"],
        "functions_summarized": taint_rep["functions_summarized"],
        "cross_file_count": len(taint_rep.get("cross_file_findings") or []),
        "boundary_honesty": taint_rep["boundary_honesty"],
    }


def _run_ai_guard_and_sbom(
    tpath: Path, cfg: dict[str, Any], diff_range: str | None, no_ai_guard: bool,
) -> tuple[Any, list[dict[str, Any]], dict[str, Any]]:
    """Collect offline SBOM inventory, supply-chain hygiene, AI-guard, and cross-file taint."""
    import ai_guard as _ai_guard
    import sbom as _sbom

    inventory = _sbom.collect_inventory(tpath)
    extra: list[dict[str, Any]] = []
    ai_meta: dict[str, Any] = {"enabled": not no_ai_guard}
    if diff_range:
        return inventory, extra, ai_meta

    disabled = set((cfg or {}).get("disabled") or [])
    if (cfg.get("sbom") or {}).get("check_supply_chain", True):
        _append_enabled(extra, _sbom.audit_supply_chain(inventory, cfg), disabled, "sbom")
    if not no_ai_guard and (cfg.get("ai_guard") or {}).get("enabled", True):
        guard_rep = _ai_guard.analyze_ai_guard(tpath, cfg)
        ai_meta = {**(guard_rep.get("metadata") or {}), "enabled": True}
        _append_enabled(extra, guard_rep.get("findings") or [], disabled, "ai_guard")
    _run_cross_file_taint(tpath, disabled, extra, ai_meta)
    return inventory, extra, ai_meta


def _compute_security_score(findings: list[dict[str, Any]], code_lines: int) -> float:
    """Compute a 0-100 Security & AI-Guard posture score from security-domain findings."""
    import scoring as _scoring

    class _Item:
        def __init__(self, sev: str) -> None:
            self.severity = sev

    sec_items = [
        _Item(str(f.get("severity") or "low"))
        for f in findings
        if str(f.get("category") or "").lower() in _SECURITY_CATEGORIES
    ]
    if not sec_items:
        return 100.0
    points = {"high": 12, "medium": 5, "low": 2, "info": 0}
    return round(_scoring.health_score(sec_items, code_lines, points), 1)


def _collect_gate_reasons(
    findings: list[dict[str, Any]], scores: dict[str, float | None], gate_state: dict[str, Any],
) -> list[str]:
    """Build explicit human-readable reasons explaining any quality/security gate failure."""
    reasons: list[str] = []
    errored = gate_state.get("errored") or []
    if errored:
        reasons.append(f"Detector crash/error: {', '.join(errored)}")
    blocking = [f for f in findings if f.get("severity") == "high" and f.get("category") != "structure"]
    if blocking:
        reasons.append(f"{len(blocking)} blocking high-severity finding(s)")
    threshold = float(gate_state.get("threshold", 70.0))
    for key in ("quality", "drift"):
        val = scores.get(key)
        if isinstance(val, (int, float)) and val < threshold:
            reasons.append(f"{key.title()} score {val:.0f} < threshold {threshold:.0f}")
    flag_labels = (
        ("mi_fail", "Maintainability Index (MI) below configured floor"),
        ("tdr_fail", "Technical Debt Ratio (TDR) exceeds configured ceiling"),
        ("cov_fail", "Line coverage below configured minimum"),
    )
    for flag, label in flag_labels:
        if gate_state.get(flag):
            reasons.append(label)
    return reasons


def _apply_baseline_and_sort(
    tpath: Path, findings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """Suppress baselined findings and sort remaining items worst-severity first."""
    import baseline as _baseline
    suppressed = _baseline.load(tpath)
    before = len(findings)
    findings = _baseline.apply(findings, suppressed) if suppressed else list(findings)
    findings.sort(key=lambda f: (_SEVERITY_ORDER.get(f.get("severity"), 9), f.get("category", "")))
    return findings, before - len(findings)


def _format_report_score(report: dict[str, Any]) -> tuple[str, float | None]:
    """Return `(display_score, numeric_score)` distinguishing crashes from empty scans."""
    if not report:
        return "error", None
    is_empty_scan = (
        report.get("files_analyzed") == []
        and "score" in report
        and report.get("metadata", {}).get("total_findings", 0) == 0
    )
    if is_empty_scan:
        return "n/a", None
    score = report.get("score")
    if isinstance(score, (int, float)):
        return f"{score:.0f}", score
    return "error", None


def _evaluate_maintainability(
    tpath: Path, findings: list[dict[str, Any]], cfg: dict[str, Any], diff_range: str | None,
) -> tuple[dict[str, Any], bool, bool]:
    """Compute whole-project MI/TDR aggregates and return `(agg, mi_fail, tdr_fail)`."""
    if diff_range:
        return {}, False, False
    import metrics as _metrics
    agg = _metrics.project_metrics(tpath, findings, cfg)
    if not agg:
        return {}, False, False
    mcfg = cfg.get("metrics", {})
    gateable = agg["code_lines"] >= mcfg.get("min_code_lines_for_gate", 200)
    mi_fail = gateable and agg["maintainability_index"] < mcfg.get("min_maintainability_index", 10)
    tdr_fail = gateable and agg["technical_debt"]["ratio_percent"] > mcfg.get("max_debt_ratio_percent", 10)
    return agg, mi_fail, tdr_fail


def _print_maintainability(agg: dict[str, Any], cfg: dict[str, Any], mi_fail: bool, tdr_fail: bool) -> None:
    """Render human-readable maintainability summary lines."""
    if not agg:
        return
    mcfg = cfg.get("metrics", {})
    mi_min = mcfg.get("min_maintainability_index", 10)
    tdr_max = mcfg.get("max_debt_ratio_percent", 10)
    min_lines = mcfg.get("min_code_lines_for_gate", 200)
    mi = agg["maintainability_index"]
    tdr = agg["technical_debt"]
    mi_note = f", BELOW {mi_min}" if mi_fail else ""
    tdr_note = f", ABOVE {tdr_max}%" if tdr_fail else ""
    print(
        f"Maintainability — MI: {mi}/100 ({agg['mi_band']}{mi_note})   "
        f"Debt ratio: {tdr['ratio_percent']}% (rating {tdr['rating']}{tdr_note})"
    )
    if agg["code_lines"] < min_lines:
        print(
            f"               (advisory only — {agg['code_lines']} code lines is "
            f"below the {min_lines}-line threshold for gating)"
        )
    elif agg.get("worst_file"):
        print(f"               worst file: {agg['worst_file']} (MI {agg['worst_file_mi']})")


def _capture_coverage(tpath: Path, cfg: dict[str, Any], out_lines: list[str]) -> bool:
    """Evaluate coverage gate and buffer display lines for text output."""
    import coverage_gate
    cov = coverage_gate.check(tpath, cfg)
    if not cov.get("ok"):
        out_lines.append(f"Line coverage  — not measured ({cov.get('reason')})")
        return False
    note = "" if cov["passed"] else f", BELOW {cov['minimum']}%"
    out_lines.append(f"Line coverage  — {cov['percent']:.1f}%{note}")
    if not cov.get("suite_passed"):
        out_lines.append("               ⚠ test suite reported failures — coverage may be partial")
    return not cov["passed"]


def _has_no_source(reports: dict[str, dict[str, Any]]) -> bool:
    """Return True when both quality and drift reports analyzed zero source files."""
    quality = reports.get("quality")
    drift = reports.get("drift")
    return (
        isinstance(quality, dict)
        and isinstance(drift, dict)
        and quality.get("files_analyzed") == []
        and drift.get("files_analyzed") == []
    )


def _errored_detectors(reports: dict[str, dict[str, Any]]) -> list[str]:
    """Return detector names whose JSON report is empty."""
    return [name for name, report in reports.items() if not report]


def _print_check_notes(
    reports: dict[str, dict[str, Any]],
    *,
    sca_note: str | None,
    diff_range: str | None,
    baselined: int,
    total_issues: int,
) -> list[str]:
    """Print diagnostic notes for a check run and return errored detector names."""
    errored = _errored_detectors(reports)
    if errored:
        print(f"⚠ could not run: {', '.join(errored)} (see stderr — e.g. no analyzable files, or a crash)")
    if _has_no_source(reports):
        print("⚠ No source code found — only structure/testing checks apply "
              "(add code, or this may be the wrong directory).")
    skipped = (reports.get("drift") or {}).get("metadata", {}).get("skipped", {})
    if skipped.get("total"):
        bits = ", ".join(f"{k}: {v}" for k, v in skipped.get("by_reason", {}).items())
        print(f"Not analyzed : {skipped['total']} file(s) — {bits}")
    if sca_note:
        print(f"Dependencies : {sca_note}")
    if diff_range:
        print(f"Scope        : changed files in {diff_range}")
    if baselined:
        print(f"Baselined    : {baselined} pre-existing finding(s) suppressed (gating on new debt only)")
    print(f"Total issues : {total_issues}")
    return errored


def _print_findings(findings: list[dict[str, Any]], gate_failed: bool) -> None:
    """Print either a clean pass summary or grouped findings."""
    if not findings and not gate_failed:
        print("No issues found. ✅")
        return
    if not findings:
        return
    print()
    current_group = None
    for finding in findings:
        group = (finding.get("severity"), finding.get("category"))
        if group != current_group:
            current_group = group
            severity = finding.get("severity", "?").upper()
            print(f"[{severity}] {finding.get('category', '?')}")
        line = finding.get("line", 0)
        file_name = finding.get("file", "?")
        loc = f"{file_name}:{line}" if line else file_name
        print(f"  - {loc}  {finding.get('message', '')[:90]}")


def _write_optional_artifacts(
    parsed: argparse.Namespace,
    tpath: Path,
    findings: list[dict[str, Any]],
    context: dict[str, Any],
) -> None:
    """Write optional `--sarif`, `--sbom`, `--vex`, and `--html` report files."""
    if parsed.sarif_path:
        reporters.write_report_file(parsed.sarif_path, reporters.format_sarif(findings, root=tpath))
    inventory = context.get("inventory")
    if getattr(parsed, "sbom_path", None) and inventory is not None:
        import sbom as _sbom
        fmt = getattr(parsed, "sbom_format", "cyclonedx")
        prof = getattr(parsed, "sbom_profile", "standard")
        doc = (
            _sbom.build_spdx(inventory) if fmt == "spdx"
            else _sbom.build_cyclonedx(inventory, vulnerabilities=context.get("sca_vulns"), profile=prof)
        )
        reporters.write_report_file(parsed.sbom_path, json.dumps(doc, indent=2) + "\n")
    if getattr(parsed, "vex_path", None) and inventory is not None:
        import vex as _vex
        digest = _vex.lockfile_digest(tpath, inventory.lockfiles)
        vdoc = _vex.build_openvex(inventory.project_name, (context.get("sbom_summary") or {}).get("vulnerabilities") or [], artifact_digest=digest)
        reporters.write_report_file(parsed.vex_path, json.dumps(vdoc, indent=2) + "\n")
    if parsed.html_path:
        meta = {
            "diff_range": parsed.diff_range, "baselined": context["baselined"],
            "threshold": parsed.threshold, "sca_skipped": bool(parsed.no_sca),
            "semgrep_skipped": bool(parsed.no_security),
        }
        html_text = reporters.format_html(
            findings, project_name=tpath.resolve().name, scores=context["scores"],
            metrics=context["metrics"], metadata=meta, sbom=context.get("sbom_summary"),
            ai_guard=context.get("ai_guard_meta"), gate=context.get("gate_info"),
            forensics=context.get("forensics"), history=context.get("history"),
        )
        reporters.write_report_file(parsed.html_path, html_text)


def _fmt_opt_score(value: Any) -> str:
    """Format an optional 0-100 float score for text summary lines."""
    return f"{value:.0f}" if isinstance(value, (int, float)) else "n/a"


def _print_text_check_summary(
    parsed: argparse.Namespace,
    reports: dict[str, dict[str, Any]],
    findings: list[dict[str, Any]],
    context: dict[str, Any],
) -> None:
    """Print consolidated text health scores, notes, artifact paths, and findings."""
    scores = context["scores"]
    q_disp, _ = _format_report_score(reports["quality"])
    d_disp, _ = _format_report_score(reports["drift"])
    s_disp, _ = _format_report_score(reports["structure"])
    print("=== ai-repo check (all checks) ===")
    print(
        f"Code Health  — quality: {q_disp}/100   security: {_fmt_opt_score(scores.get('security'))}/100   "
        f"drift: {d_disp}/100   structure: {s_disp}/100   sbom: {_fmt_opt_score(scores.get('sbom'))}/100"
    )
    _print_maintainability(context["metrics"], context["cfg"], context["mi_fail"], context["tdr_fail"])
    if parsed.coverage:
        context["print_cov"]()
    _print_check_notes(
        reports, sca_note=context["sca_note"], diff_range=parsed.diff_range,
        baselined=context["baselined"], total_issues=len(findings),
    )
    for label, path in (
        ("SARIF report", parsed.sarif_path),
        ("SBOM report ", getattr(parsed, "sbom_path", None)),
        ("VEX report  ", getattr(parsed, "vex_path", None)),
        ("HTML report ", parsed.html_path),
    ):
        if path:
            print(f"{label} : {path}")
    _print_findings(findings, context["gate_failed"])


def _emit_check_output(
    parsed: argparse.Namespace,
    tpath: Path,
    reports: dict[str, dict[str, Any]],
    findings: list[dict[str, Any]],
    context: dict[str, Any],
) -> None:
    """Emit check report in text, JSON, SARIF, or agent-plan format and write artifacts."""
    _write_optional_artifacts(parsed, tpath, findings, context)
    if parsed.output_format == "sarif":
        print(reporters.format_sarif(findings, root=tpath))
        return
    if parsed.output_format == "agent-plan":
        import agent_runtime as _ar
        print(json.dumps(_ar.build_agent_plan(tpath, findings), indent=2))
        return
    if parsed.output_format == "json":
        payload = {
            "project_name": tpath.resolve().name, "scores": context["scores"],
            "metrics": context["metrics"], "sbom": context.get("sbom_summary") or {},
            "ai_guard": context.get("ai_guard_meta") or {}, "gate": context.get("gate_info") or {},
            "forensics": context.get("forensics") or {},
            "baselined": context["baselined"], "findings": findings, "passed": not context["gate_failed"],
        }
        print(json.dumps(payload, indent=2))
        return
    _print_text_check_summary(parsed, reports, findings, context)


def _attach_snippets(tpath: Path, findings: list[dict[str, Any]], limit: int = 60) -> None:
    """Attach compact inline source snippets (`+/-2` lines) to top line-anchored findings."""
    import agent_runtime as _ar
    attached = 0
    for item in findings:
        if attached >= limit:
            break
        ln = int(item.get("line") or 0)
        if ln > 0 and item.get("file"):
            snip = _ar.extract_code_snippet(tpath, str(item["file"]), ln, radius=2)
            if snip:
                item["snippet"] = snip
                attached += 1


def _enrich_v2_telemetry(
    tpath: Path,
    parsed: argparse.Namespace,
    findings: list[dict[str, Any]],
    inventory: Any,
    sbom_summary: dict[str, Any],
    cfg: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Run reachability/KEV/EPSS/SSVC enrichment, Living VEX check, and git forensics."""
    import git_forensics as _gf
    import reachability as _reach

    exposure = getattr(parsed, "exposure", None) or (cfg.get("sbom") or {}).get("exposure", "internal")
    _reach.enrich_sbom_and_vulns(tpath, sbom_summary, exposure=exposure, allow_network=not parsed.no_sca)

    vex_file = tpath / ".ai" / "vex.openvex.json"
    if vex_file.is_file():
        import vex as _vex
        try:
            vdoc = json.loads(vex_file.read_text(encoding="utf-8"))
            digest = _vex.lockfile_digest(tpath, inventory.lockfiles)
            findings.extend(_vex.validate_living_vex(vdoc, sbom_summary.get("vulnerabilities") or [], current_digest=digest))
        except Exception:
            pass

    if getattr(parsed, "scan_history", False):
        import secret_engine as _se
        findings.extend(_se.scan_git_history_secrets(tpath))

    forensics = _gf.analyze_git_forensics(tpath, findings) if not parsed.diff_range else {}
    history = _gf.load_history(tpath)
    return forensics, history


def _assemble_check_context(
    parsed: argparse.Namespace,
    tpath: Path,
    reports: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Aggregate findings, SBOM/AI-guard/reachability telemetry, forensics, scores, and gate verdict."""
    import security_rules as _sec_rules

    findings = _collect_detector_findings(reports)
    inventory, extra_findings, ai_guard_meta = _run_ai_guard_and_sbom(
        tpath, cfg, parsed.diff_range, parsed.no_ai_guard,
    )
    findings.extend(extra_findings)
    sca_note, sca_vulns = None, []
    if not parsed.diff_range and not parsed.no_sca:
        sca_findings, sca_note, sca_vulns = _run_sca_check_full(tpath)
        findings.extend(sca_findings)

    sbom_summary = inventory.to_summary_dict(sca_vulns)
    forensics, history = _enrich_v2_telemetry(tpath, parsed, findings, inventory, sbom_summary, cfg)
    findings = [_sec_rules.enrich_finding(f) for f in findings]
    findings, baselined = _apply_baseline_and_sort(tpath, findings)
    if parsed.html_path:
        _attach_snippets(tpath, findings)

    _, q_num = _format_report_score(reports["quality"])
    _, d_num = _format_report_score(reports["drift"])
    _, s_num = _format_report_score(reports["structure"])
    agg, mi_fail, tdr_fail = _evaluate_maintainability(tpath, findings, cfg, parsed.diff_range)
    scores = {
        "quality": q_num, "security": _compute_security_score(findings, int(agg.get("code_lines") or 0)),
        "drift": d_num, "structure": s_num, "sbom": (sbom_summary.get("quality") or {}).get("score"),
    }
    if getattr(parsed, "record_history", False):
        import git_forensics as _gf
        _gf.record_history(tpath, scores, findings, agg)
        history = _gf.load_history(tpath)
    cov_lines: list[str] = []
    cov_fail = _capture_coverage(tpath, cfg, cov_lines) if parsed.coverage else False
    errored = _errored_detectors(reports)
    gate_failed = _evaluate_check_gates(
        findings, (q_num, d_num), threshold=parsed.threshold,
        baselined=baselined, failed_gates=(bool(errored), mi_fail, tdr_fail, cov_fail),
    )
    gate_state = {"threshold": parsed.threshold, "errored": errored, "mi_fail": mi_fail, "tdr_fail": tdr_fail, "cov_fail": cov_fail}
    reasons = _collect_gate_reasons(findings, scores, gate_state) if gate_failed else []
    context = {
        "scores": scores, "metrics": agg, "cfg": cfg, "mi_fail": mi_fail, "tdr_fail": tdr_fail,
        "sca_note": sca_note, "sca_vulns": sca_vulns, "inventory": inventory,
        "sbom_summary": sbom_summary, "ai_guard_meta": ai_guard_meta,
        "forensics": forensics, "history": history,
        "gate_info": {"passed": not gate_failed, "threshold": parsed.threshold, "reasons": reasons},
        "baselined": baselined, "gate_failed": gate_failed,
        "print_cov": lambda: [print(line) for line in cov_lines],
    }
    return findings, context


def cmd_check(args: Sequence[str]) -> int:
    """Run every check at once and emit consolidated text, JSON, SARIF, SBOM, or HTML output."""
    parsed, exit_code = _parse_check_args(args)
    if exit_code is not None:
        return exit_code

    target = parsed.dir_path or parsed.path or "."
    tpath = _validate_target_dir(target)
    if tpath is None:
        return 2

    import config as _cfg

    cfg = _cfg.load(tpath)
    reports = _run_core_detectors(
        target, parsed.diff_range, parsed.no_security, parsed.security_timeout,
    )
    findings, context = _assemble_check_context(parsed, tpath, reports, cfg)
    _emit_check_output(parsed, tpath, reports, findings, context)
    return 1 if context["gate_failed"] else 0


def cmd_baseline(args: Sequence[str]) -> int:
    """Record all current findings as the accepted baseline (SPEC §4 step 1)."""
    parser = argparse.ArgumentParser(
        prog="ai-repo baseline",
        description="Record current findings as the accepted baseline.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project directory (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--no-security", action="store_true", help="Skip Semgrep SAST pass")
    parser.add_argument("--security-timeout", type=int, default=60, help="Semgrep timeout")
    parsed, exit_code = cli_scaffolding._parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    target = parsed.dir_path or parsed.path or "."
    tpath = _validate_target_dir(target)
    if tpath is None:
        return 2

    import baseline as _baseline
    slop_args = [target, "--security-timeout", str(parsed.security_timeout)]
    if parsed.no_security:
        slop_args.append("--no-security")
    findings = []
    for module, mod_args in (
        ("slop_detector", slop_args),
        ("drift_detector", [target]),
        ("structure_detector", [target]),
    ):
        findings.extend(_run_module_json(module, mod_args).get("findings", []))

    out = _baseline.write(tpath, findings)
    unique = len({_baseline.fingerprint(f) for f in findings})
    print(f"Baseline written: {out}")
    print(f"  {unique} finding(s) recorded — future `check` runs gate on NEW debt only.")
    print("  Review and shrink this file over time (SPEC §4 step 3).")
    return 0


def _cmd_reflect(args: Sequence[str]) -> int:
    """Run condensed quality and drift reflection loops for AI feedback."""
    parser = argparse.ArgumentParser(
        prog="ai-repo reflect",
        description="Run condensed quality + drift reflection loops for AI agents.",
    )
    parser.add_argument("path", nargs="?", default=None, help="Project path (default: .)")
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument("--threshold", "-t", type=float, default=None, help="Minimum passing score")
    parser.add_argument("--diff", "-d", dest="diff_range", default=None, help="Git diff range")
    parser.add_argument("--no-security", action="store_true", help="Skip Semgrep SAST pass")
    parser.add_argument("--security-timeout", type=int, default=None, help="Semgrep timeout")
    parsed, exit_code = cli_scaffolding._parse_args(parser, args)
    if exit_code is not None:
        return exit_code

    target = parsed.dir_path or parsed.path or "."
    shared = ["--reflect"]
    if parsed.threshold is not None:
        shared.extend(["--threshold", str(parsed.threshold)])
    if parsed.diff_range:
        shared.extend(["--diff", parsed.diff_range])

    quality_args = [target, *shared]
    if parsed.no_security:
        quality_args.append("--no-security")
    if parsed.security_timeout is not None:
        quality_args.extend(["--security-timeout", str(parsed.security_timeout)])

    print("=== quality ===")
    rc = _run_module("slop_detector", quality_args)
    print("=== drift ===")
    rc |= _run_module("drift_detector", [target, *shared])
    return rc


def _cmd_mcp_pin(rest: list[str]) -> int:
    """Pin MCP configs into `.ai/mcp-lock.json` and report pinned server count."""
    import mcp_guard as _mg
    out, count = _mg.write_mcp_lock(rest[0] if rest else ".")
    print(f"MCP lock written: {out} ({count} server(s) pinned)")
    return 0


def _dispatch_extended(cmd: str, rest: list[str]) -> int | None:
    """Dispatch SOTA v2 compliance, workbench, and in-loop agent runtime commands."""
    handlers = {
        "sbom": lambda a: __import__("sbom").main(a),
        "vex": lambda a: __import__("vex").main(a),
        "ai-guard": lambda a: __import__("ai_guard").main(a),
        "ai_guard": lambda a: __import__("ai_guard").main(a),
        "hook": lambda a: __import__("agent_runtime").cmd_hook(a),
        "install-hooks": lambda a: __import__("agent_runtime").cmd_install_hooks(a),
        "install-mcp": lambda a: __import__("agent_runtime").cmd_install_mcp(a),
        "mcp-serve": lambda a: __import__("agent_runtime").run_mcp_stdio(a[0] if a else "."),
        "mcp-pin": _cmd_mcp_pin,
        "serve": lambda a: __import__("dashboard_server").cmd_serve(a),
        "workbench": lambda a: __import__("dashboard_server").cmd_serve(a),
        "doctor": lambda a: __import__("slopsquat_guard").cmd_doctor(a),
    }
    fn = handlers.get(cmd)
    return fn(rest) if fn is not None else None


def main() -> int:
    """CLI entry point dispatching analysis, compliance, agent runtime, and scaffolding commands."""
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        sys.stdout.write(USAGE)
        return 0

    cmd, rest = argv[0], argv[1:]
    if cmd in ("check", "all"):
        return cmd_check(rest)
    ext_rc = _dispatch_extended(cmd, list(rest))
    if ext_rc is not None:
        return ext_rc
    if cmd == "baseline":
        return cmd_baseline(rest)
    if cmd == "scan":
        return _run_module("taste_extractor", ["--format", "json", *rest])
    if cmd in MODULE_CMDS:
        return _run_module(MODULE_CMDS[cmd], rest)
    if cmd == "reflect":
        return _cmd_reflect(rest)
    if cmd in SCAFFOLD_CMDS:
        return SCAFFOLD_CMDS[cmd](rest)

    sys.stderr.write(f"Unknown command: {cmd}\n\n{USAGE}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
