#!/usr/bin/env python3
"""
ai_repo_cli — Pure-Python console entry point for `repo-guard` / `ai-repo`.

Provides 100% of analysis (`check`, `quality`/`slop`/`lint`, `drift`, `taste`,
`reflect`, `baseline`) and scaffolding (`init`, `ci`, `sync`, `health`, `new`)
commands cross-platform with zero Bash dependency.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import check_runner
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
    "migrate": cli_scaffolding.cmd_migrate,
}

USAGE = """repo-guard v4.0 (alias: ai-repo) — Local-First AI-Native Code Quality, AppSec, Architecture & Supply-Chain Workbench

Analysis, Architecture & Compliance:
  repo-guard check             [path] [--diff RANGE] [--threshold N] [--coverage] [--no-sca]
                                      [--no-security] [--no-ai-guard] [--deep] [--scan-history] [--record-history]
                                      [--bridges auto|builtin|strict] [--ingest-sarif FILE]
                                      [--format text|json|sarif|agent-plan] [--sarif FILE] [--baseline-sarif FILE]
                                      [--html FILE] [--sbom FILE] [--sbom-format cyclonedx|spdx|spdx3]
                                      [--sbom-profile standard|eu-cra] [--vex FILE] [--csaf-vex FILE]
                                      [--exposure internet_facing|internal|library|isolated]
  repo-guard quality|drift|arch|iac|ai-appsec|polyglot-taint|datalog|malware|value-stream [path] [--json]
  repo-guard sbom|spdx3|vex|csaf-vex|runtime-trace|verify-provenance|verify-secrets [path] [flags]
  repo-guard symbols|jit-context|contracts|test-tampering|ai-guard|audit-agent-env|taste|reflect|baseline [path]
  repo-guard rule              add|list|remove      Manage promotable project-local custom rules

Incremental Daemon, IDE LSP, Fleet, Bench & MCP:
  repo-guard serve             [workspace] [--project PATH] [--port 18766]  Live Workbench UI + HTTP MCP
  repo-guard daemon            [PATH]               Warm Salsa incremental query daemon (HTTP/UDS hooks)
  repo-guard lsp               [PATH]               Unified stdio LSP 3.17 server (VS Code/Cursor/Zed/Neovim)
  repo-guard mcp-serve         [workspace]          Native MCP JSON-RPC 2.0 stdio server (16 tools)
  repo-guard mcp-proxy         --server-id ID -- CMD  Inline stdio MCP rug-pull & taint security proxy
  repo-guard install-mcp|install-hooks|install-plugin|mcp-pin|hook|doctor
  repo-guard update            [--feeds-only|--tools|--all] [--check-only] [--force] [--schedule daily|weekly] [--json]
  repo-guard fleet             ingest|query-pkg|summary|failing-gates|cra-readiness
  repo-guard bench             [--suite synthetic|cve-pairs|mutations|secrets|latency|all]
  repo-guard --version                              Print installed repo-guard version

Scaffolding & Readiness (pure Python, cross-platform):
  repo-guard new <name> [--lang py|ts|rs|go] | init | ci | sync | health | migrate

Run `repo-guard <cmd> --help` for full options. Flags may appear before or after path.
"""

# Facade re-exports preserved for Workbench (`dashboard_server`) and regression tests.
_SEVERITY_ORDER = check_runner.SEVERITY_ORDER
_NON_BLOCKING_HIGH_CATEGORIES = check_runner.NON_BLOCKING_HIGH_CATEGORIES
_SECURITY_CATEGORIES = check_runner.SECURITY_CATEGORIES
_parse_check_args = check_runner.parse_check_args
_has_blocking_high = check_runner.has_blocking_high
_evaluate_check_gates = check_runner.evaluate_check_gates
_validate_target_dir = check_runner.validate_target_dir
_collect_detector_findings = check_runner.collect_detector_findings
_run_sca_check_full = check_runner.run_sca_check_full
_run_sca_check = check_runner.run_sca_check
_run_ai_guard_and_sbom = check_runner.run_ai_guard_and_sbom
_compute_security_score = check_runner.compute_security_score
_collect_gate_reasons = check_runner.collect_gate_reasons
_apply_baseline_and_sort = check_runner.apply_baseline_and_sort
_format_report_score = check_runner.format_report_score
_finalize_maintainability = check_runner.finalize_maintainability
_evaluate_maintainability = check_runner.evaluate_maintainability
_print_maintainability = check_runner.print_maintainability
_capture_coverage = check_runner.capture_coverage
_has_no_source = check_runner.has_no_source
_errored_detectors = check_runner.errored_detectors
_attach_snippets = check_runner.attach_snippets
_assemble_check_context = check_runner.assemble_check_context

__all__ = [
    "MODULE_CMDS",
    "SCAFFOLD_CMDS",
    "USAGE",
    "_apply_baseline_and_sort",
    "_assemble_check_context",
    "_attach_snippets",
    "_capture_coverage",
    "_collect_detector_findings",
    "_collect_gate_reasons",
    "_compute_security_score",
    "_errored_detectors",
    "_evaluate_check_gates",
    "_evaluate_maintainability",
    "_finalize_maintainability",
    "_format_report_score",
    "_has_blocking_high",
    "_has_no_source",
    "_normalize",
    "_parse_check_args",
    "_print_findings",
    "_print_maintainability",
    "_run_ai_guard_and_sbom",
    "_run_core_detectors",
    "_run_module",
    "_run_module_json",
    "_run_sca_check",
    "_run_sca_check_full",
    "_validate_target_dir",
    "_write_optional_artifacts",
    "cmd_baseline",
    "cmd_check",
    "main",
]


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


def _run_core_detectors(
    target: str,
    diff_range: str | None,
    no_security: bool,
    security_timeout: int | None = None,
) -> dict[str, dict[str, Any]]:
    """Run quality, drift, and structure detectors concurrently and return their reports."""
    scope = ["--diff", diff_range] if diff_range else []
    quality_args = [target, *scope]
    if no_security:
        quality_args.append("--no-security")
    if security_timeout is not None:
        quality_args.extend(["--security-timeout", str(security_timeout)])
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_quality = pool.submit(_run_module_json, "slop_detector", quality_args)
        f_drift = pool.submit(_run_module_json, "drift_detector", [target, *scope])
        f_structure = pool.submit(_run_module_json, "structure_detector", [target])
        return {
            "quality": f_quality.result(),
            "drift": f_drift.result(),
            "structure": f_structure.result(),
        }


def _print_check_notes(
    reports: dict[str, dict[str, Any]],
    *,
    sca_note: str | None,
    diff_range: str | None,
    baselined: int,
    total_issues: int,
) -> list[str]:
    """Print diagnostic notes for a check run and return errored detector names."""
    errored = check_runner.errored_detectors(reports)
    if errored:
        print(f"⚠ could not run: {', '.join(errored)} (see stderr — e.g. no analyzable files, or a crash)")
    if check_runner.has_no_source(reports):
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


def _build_sbom_doc(inventory: Any, fmt: str, prof: str, vulns: Any) -> dict[str, Any]:
    """Serialize `inventory` in CycloneDX 1.6, SPDX 2.3, or SPDX 3.0.1 JSON-LD format."""
    if fmt == "spdx3":
        import compliance_v4
        return compliance_v4.build_spdx3_jsonld(inventory)
    import sbom as _sbom
    if fmt == "spdx":
        return _sbom.build_spdx(inventory)
    return _sbom.build_cyclonedx(inventory, vulnerabilities=vulns, profile=prof)


def _format_sarif_with_optional_baseline(
    findings: list[dict[str, Any]], tpath: Path, baseline_sarif: str | None,
) -> str:
    """Format SARIF 2.1.0, upgrading to AST-anchored baselineState diff when baseline is provided."""
    if not baseline_sarif:
        return reporters.format_sarif(findings, root=tpath)
    import ci_gates
    doc = ci_gates.build_enhanced_sarif(findings, root=tpath, baseline_sarif=Path(baseline_sarif))
    return json.dumps(doc, indent=2) + "\n"


def _write_compliance_artifacts(
    parsed: argparse.Namespace,
    tpath: Path,
    context: dict[str, Any],
) -> None:
    """Write optional SBOM (`--sbom`), OpenVEX (`--vex`), and CSAF 2.0 (`--csaf-vex`) files."""
    inventory = context.get("inventory")
    if inventory is None:
        return
    if getattr(parsed, "sbom_path", None):
        doc = _build_sbom_doc(
            inventory,
            getattr(parsed, "sbom_format", "cyclonedx"),
            getattr(parsed, "sbom_profile", "standard"),
            context.get("sca_vulns"),
        )
        reporters.write_report_file(parsed.sbom_path, json.dumps(doc, indent=2) + "\n")
    vulns = (context.get("sbom_summary") or {}).get("vulnerabilities") or []
    if getattr(parsed, "vex_path", None):
        import vex as _vex
        digest = _vex.lockfile_digest(tpath, inventory.lockfiles)
        vdoc = _vex.build_openvex(inventory.project_name, vulns, artifact_digest=digest)
        reporters.write_report_file(parsed.vex_path, json.dumps(vdoc, indent=2) + "\n")
    if getattr(parsed, "csaf_vex_path", None):
        import compliance_v4
        cdoc = compliance_v4.build_csaf2_vex(inventory.project_name, vulns)
        reporters.write_report_file(parsed.csaf_vex_path, json.dumps(cdoc, indent=2) + "\n")


def _write_optional_artifacts(
    parsed: argparse.Namespace,
    tpath: Path,
    findings: list[dict[str, Any]],
    context: dict[str, Any],
) -> None:
    """Write optional `--sarif`, `--sbom`, `--vex`, `--csaf-vex`, and `--html` report files."""
    if parsed.sarif_path:
        sarif_text = _format_sarif_with_optional_baseline(findings, tpath, getattr(parsed, "baseline_sarif", None))
        reporters.write_report_file(parsed.sarif_path, sarif_text)
    _write_compliance_artifacts(parsed, tpath, context)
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
    q_disp, _ = check_runner.format_report_score(reports["quality"])
    d_disp, _ = check_runner.format_report_score(reports["drift"])
    s_disp, _ = check_runner.format_report_score(reports["structure"])
    print("=== ai-repo check (all checks) ===")
    print(
        f"Code Health  — quality: {q_disp}/100   security: {_fmt_opt_score(scores.get('security'))}/100   "
        f"drift: {d_disp}/100   structure: {s_disp}/100   sbom: {_fmt_opt_score(scores.get('sbom'))}/100"
    )
    check_runner.print_maintainability(context["metrics"], context["cfg"], context["mi_fail"], context["tdr_fail"])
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
            "forensics": context.get("forensics") or {}, "arch_health": context.get("arch_health") or {},
            "value_stream": context.get("value_stream") or {}, "bridges": context.get("bridges") or {},
            "baselined": context["baselined"], "findings": findings, "passed": not context["gate_failed"],
        }
        print(json.dumps(payload, indent=2))
        return
    _print_text_check_summary(parsed, reports, findings, context)


def cmd_check(args: Sequence[str]) -> int:
    """Run every check at once and emit consolidated text, JSON, SARIF, SBOM, or HTML output."""
    parsed, exit_code = _parse_check_args(args)
    if exit_code is not None:
        return exit_code

    target = parsed.dir_path or parsed.path or "."
    tpath = _validate_target_dir(target)
    if tpath is None:
        return 2

    import bridge_registry as _br
    import config as _cfg

    cfg = _cfg.load(tpath)
    bridge_policy = _br.resolve_bridge_policy(tpath, getattr(parsed, "bridges", None), cfg=cfg)
    skip_ext_sast = bool(parsed.no_security or bridge_policy.mode == "builtin")
    reports = _run_core_detectors(
        target, parsed.diff_range, skip_ext_sast, parsed.security_timeout,
    )
    try:
        findings, context = _assemble_check_context(parsed, tpath, reports, cfg)
    except (FileNotFoundError, PermissionError, ValueError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 2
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
    parsed, exit_code = cli_scaffolding.parse_args(parser, args)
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
    parsed, exit_code = cli_scaffolding.parse_args(parser, args)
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
    """Pin MCP configs into `.repo-guard/mcp-lock.json` and report pinned server count."""
    p = argparse.ArgumentParser(prog="repo-guard mcp-pin", description="Pin MCP configs into .repo-guard/mcp-lock.json.")
    p.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    parsed, rc = cli_scaffolding.parse_args(p, rest)
    if rc is not None or parsed is None:
        return int(rc or 0)
    import mcp_guard as _mg
    out, count = _mg.write_mcp_lock(parsed.path)
    print(f"MCP lock written: {out} ({count} server(s) pinned)")
    return 0


def _cmd_mcp_serve(rest: list[str]) -> int:
    """Launch native MCP JSON-RPC 2.0 stdio server."""
    p = argparse.ArgumentParser(prog="repo-guard mcp-serve", description="Start the native 16-tool MCP JSON-RPC 2.0 stdio server.")
    p.add_argument("workspace", nargs="?", default=".", help="Workspace root directory (default: .)")
    parsed, rc = cli_scaffolding.parse_args(p, rest)
    if rc is not None or parsed is None:
        return int(rc or 0)
    return __import__("agent_runtime").run_mcp_stdio(parsed.workspace)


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
        "mcp-serve": _cmd_mcp_serve,
        "mcp-pin": _cmd_mcp_pin,
        "serve": lambda a: __import__("dashboard_server").cmd_serve(a),
        "workbench": lambda a: __import__("dashboard_server").cmd_serve(a),
        "doctor": lambda a: __import__("slopsquat_guard").cmd_doctor(a),
        "toolchain": lambda a: __import__("toolchain_cli").cmd_toolchain(a),
        "rule": lambda a: __import__("custom_rules").cmd_rule(a),
    }
    fn = handlers.get(cmd)
    if fn is not None:
        return fn(rest)
    import v4_cli
    return v4_cli.dispatch_command(cmd, rest)


def main() -> int:
    """CLI entry point dispatching analysis, compliance, agent runtime, and scaffolding commands."""
    sys.dont_write_bytecode = True
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        sys.stdout.write(USAGE)
        return 0
    if argv[0] in ("-V", "--version", "version"):
        import sarif_reporter
        print(f"repo-guard {sarif_reporter.get_tool_version()}")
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
    sys.exit(main())
