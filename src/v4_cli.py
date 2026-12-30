#!/usr/bin/env python3
"""
v4_cli — CLI command adapters for repo-guard v4.0 engines.

Keeps `ai_repo_cli.py` concise while exposing every v4.0 subsystem (`daemon`,
`lsp`, `fleet`, `bench`, `iac`, `arch`, `ai-appsec`, `polyglot-taint`,
`datalog`, `symbols`, `jit-context`, `contracts`, `runtime-trace`,
`audit-agent-env`, `verify-provenance`, `spdx3`, `csaf-vex`, `malware`,
`verify-secrets`, `value-stream`, `mcp-proxy`, `update`, `install-plugin`)
with consistent `--json` and exit-code semantics.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


def _emit_json_or_summary(payload: dict[str, Any], as_json: bool, headline: str) -> None:
    """Print structured JSON when requested, otherwise a compact summary line."""
    if as_json:
        print(json.dumps(payload, indent=2, default=str))
        return
    print(headline)


def _cmd_iac(argv: list[str]) -> int:
    """Run daemonless IaC security audit across GitHub Actions, Terraform, K8s/Helm & OCI."""
    import iac_scanner

    p = argparse.ArgumentParser(prog="repo-guard iac")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--plan", action="append", default=[], help="Terraform show -json plan file")
    p.add_argument("--oci", action="append", default=[], help="OCI/Docker image tarball (.tar)")
    p.add_argument("--external", action="store_true", help="Also run optional zizmor/helm bridges")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    rep = iac_scanner.analyze_iac(
        Path(args.path),
        oci_tarballs=[Path(x) for x in args.oci] or None,
        tf_plans=[Path(x) for x in args.plan] or None,
        run_external=args.external,
    )
    findings = rep.get("findings") or []
    _emit_json_or_summary(rep, args.as_json, f"IaC audit: {len(findings)} finding(s)")
    return 1 if any(f.get("severity") in ("critical", "high") for f in findings) else 0


def _cmd_arch(argv: list[str]) -> int:
    """Run LCOM4 cohesion, Robert Martin SDP, hidden coupling, and anti-lasagna checks."""
    import arch_health
    import git_forensics

    p = argparse.ArgumentParser(prog="repo-guard arch")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.path).resolve()
    forensics = git_forensics.analyze_git_forensics(root, [])
    rep = arch_health.analyze_architecture_health(root, forensics=forensics)
    score = rep.get("architecture_health_score", 100.0)
    count = len(rep.get("findings") or [])
    _emit_json_or_summary(rep, args.as_json, f"Architecture health: {score}/100 ({count} finding(s))")
    return 1 if any(f.get("severity") in ("critical", "high") for f in (rep.get("findings") or [])) else 0


def _cmd_ai_appsec(argv: list[str]) -> int:
    """Run deterministic OWASP LLM01-10 & Agentic ASI01-10 static dataflow rules."""
    import ai_appsec

    p = argparse.ArgumentParser(prog="repo-guard ai-appsec")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    rep = ai_appsec.analyze_ai_appsec(Path(args.path))
    findings = rep.get("findings") or []
    _emit_json_or_summary(rep, args.as_json, f"AI AppSec: {len(findings)} finding(s) across {rep.get('files_scanned', 0)} file(s)")
    return 1 if any(f.get("severity") in ("critical", "high") for f in findings) else 0


def _cmd_polyglot_taint(argv: list[str]) -> int:
    """Run Tree-sitter stack-graph cross-file taint across Python, TS/JS, Go & Rust."""
    import polyglot_taint

    p = argparse.ArgumentParser(prog="repo-guard polyglot-taint")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    rep = polyglot_taint.analyze_polyglot_taint(Path(args.path))
    findings = rep.get("findings") or []
    _emit_json_or_summary(
        rep, args.as_json,
        f"Polyglot taint: {len(findings)} finding(s) across {rep.get('files_scanned', 0)} file(s) "
        f"(call resolution {rep.get('call_resolution_pct', 100.0)}%)",
    )
    return 1 if findings else 0


def _cmd_audit_agent_env(argv: list[str]) -> int:
    """Audit IDE extensions, agent skills/hooks lockfile drift, and planted binaries."""
    import mcp_trust

    p = argparse.ArgumentParser(prog="repo-guard audit-agent-env")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--pin", action="store_true", help="Write/refresh .repo-guard/agent-env-lock.json")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.path).resolve()
    if args.pin:
        pinned = mcp_trust.pin_agent_env(root)
        count = pinned.get("files_pinned", len(pinned.get("hashes") or pinned.get("entries") or {}))
        _emit_json_or_summary(pinned, args.as_json, f"Pinned {count} agent env file(s)")
        return 0
    env_rep = mcp_trust.audit_agent_env(root)
    planted = mcp_trust.detect_workspace_binary_planting(root)
    findings = list(env_rep.get("findings") or []) + list(planted)
    payload = {**env_rep, "binary_planting": planted, "findings": findings}
    _emit_json_or_summary(payload, args.as_json, f"Agent env audit: {len(findings)} finding(s)")
    return 1 if any(f.get("severity") in ("critical", "high") for f in findings) else 0


def _cmd_verify_provenance(argv: list[str]) -> int:
    """Verify an offline .sigstore / SLSA v1.0 DSSE provenance bundle against policy."""
    import compliance_v4

    p = argparse.ArgumentParser(prog="repo-guard verify-provenance")
    p.add_argument("bundle", help="Path to .sigstore JSON bundle")
    p.add_argument("--sha256", dest="artifact_sha256", default=None)
    p.add_argument("--repo", dest="expected_source_repo", default=None)
    p.add_argument("--commit", dest="expected_commit", default=None)
    p.add_argument("--identity", dest="cert_identity", default=None)
    p.add_argument("--issuer", dest="cert_oidc_issuer", default=None)
    p.add_argument("--offline-policy-only", action="store_true", help="Allow offline policy verification without Sigstore crypto check")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    res = compliance_v4.verify_provenance_bundle(
        Path(args.bundle),
        artifact_sha256=args.artifact_sha256 or "",
        expected_source_repo=args.expected_source_repo or "",
        expected_commit=args.expected_commit or "",
        cert_identity=args.cert_identity or "",
        cert_oidc_issuer=args.cert_oidc_issuer or "",
        require_crypto=not args.offline_policy_only,
    )
    ok = bool(res.get("verified"))
    status = "VERIFIED" if ok else "FAILED"
    _emit_json_or_summary(res, args.as_json, f"Provenance policy: {status} (crypto_verified={res.get('crypto_verified')})")
    return 0 if ok else 1


def _cmd_spdx_jsonld(argv: list[str]) -> int:
    """Emit SPDX 3.0.1 JSON-LD SBOM (+ optional separate Security VEX) and CRA/BSI/CISA verdicts."""
    import compliance_v4
    import reporters
    import sbom

    p = argparse.ArgumentParser(prog="repo-guard spdx3")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("-o", "--output", default=None, help="Write SPDX 3.0.1 JSON-LD file")
    p.add_argument("--vex-output", default=None, help="Write separate SPDX 3.0.1 Security VEX file")
    p.add_argument("--no-sca", action="store_true", help="Skip live OSV/KEV/EPSS lookup when writing VEX")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.path).resolve()
    inv = sbom.collect_inventory(root)
    doc = compliance_v4.build_spdx3_jsonld(inv)
    has_sec_txt = (root / ".well-known" / "security.txt").is_file() or (root / "security.txt").is_file()
    verdicts = compliance_v4.evaluate_compliance_frameworks(doc, security_txt_present=has_sec_txt)
    if args.output:
        reporters.write_report_file(args.output, json.dumps(doc, indent=2) + "\n")
    if args.vex_output:
        import reachability
        import sca

        vulns = [] if args.no_sca else (sca.scan(root).get("vulnerable") or [])
        summary = inv.to_summary_dict(vulns)
        if vulns:
            reachability.enrich_sbom_and_vulns(root, summary, allow_network=not args.no_sca)
        vdoc = compliance_v4.build_spdx3_security_vex(inv.project_name, summary.get("vulnerabilities") or [])
        reporters.write_report_file(args.vex_output, json.dumps(vdoc, indent=2) + "\n")
    payload = {"spdx3": doc, "compliance_verdicts": verdicts}
    _emit_json_or_summary(
        payload, args.as_json,
        f"SPDX 3.0.1 generated ({len(inv.components)} component(s)); CRA={verdicts['eu_cra_floor']['passed']}",
    )
    return 0


def _cmd_csaf_vex(argv: list[str]) -> int:
    """Emit standalone OASIS CSAF 2.0 VEX document for a project."""
    import compliance_v4
    import reachability
    import reporters
    import sbom
    import sca

    p = argparse.ArgumentParser(prog="repo-guard csaf-vex")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("-o", "--output", default=None)
    p.add_argument("--no-sca", action="store_true")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.path).resolve()
    inv = sbom.collect_inventory(root)
    vulns = [] if args.no_sca else (sca.scan(root).get("vulnerable") or [])
    summary = inv.to_summary_dict(vulns)
    reachability.enrich_sbom_and_vulns(root, summary, allow_network=not args.no_sca)
    doc = compliance_v4.build_csaf2_vex(inv.project_name, summary.get("vulnerabilities") or [])
    if args.output:
        reporters.write_report_file(args.output, json.dumps(doc, indent=2) + "\n")
    _emit_json_or_summary(doc, args.as_json, f"CSAF 2.0 VEX generated ({len(doc.get('vulnerabilities') or [])} advisory(ies))")
    return 0


def _cmd_malware(argv: list[str]) -> int:
    """Run sandboxed 3-signal behavioral malware scanner on archives or installed packages."""
    import package_malware

    p = argparse.ArgumentParser(prog="repo-guard malware")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--archive", default=None, help="Scan a specific .whl/.zip/.tgz/.tar.gz package archive")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    if args.archive:
        rep = package_malware.scan_package_archive(Path(args.archive))
    else:
        target = Path(args.path).resolve()
        if target.name in ("site-packages", "dist-packages", "node_modules"):
            rep = package_malware.scan_installed_packages(target)
        else:
            rep = package_malware.scan_repo_dependencies(target)
    findings = rep.get("findings") or []
    _emit_json_or_summary(rep, args.as_json, f"Package malware scan: {len(findings)} finding(s)")
    return 1 if any(f.get("severity") in ("critical", "high") for f in findings) else 0


def _cmd_verify_secrets(argv: list[str]) -> int:
    """Inspect a candidate secret offline (PyPI Macaroon) or via opt-in live verification."""
    import secret_verifier

    p = argparse.ArgumentParser(prog="repo-guard verify-secrets")
    p.add_argument("--provider", required=True)
    p.add_argument("--token-env", required=True, help="Environment variable holding candidate token")
    p.add_argument("--verify", action="store_true", help="Opt-in live read-only provider verification")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    import os
    raw = os.environ.get(args.token_env, "")
    buf = secret_verifier.SecretBuffer(raw)
    verifier = secret_verifier.SecretVerifier(allow_network=args.verify)
    res = verifier.verify(args.provider, buf)
    _emit_json_or_summary(res, args.as_json, f"Secret verification ({args.provider}): {res.get('status')}")
    return 1 if res.get("status") == "verified_active" else 0


def _cmd_value_stream(argv: list[str]) -> int:
    """Run DORA 2025 local value-stream, test-integrity & primary bottleneck diagnosis."""
    import value_stream

    p = argparse.ArgumentParser(prog="repo-guard value-stream")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    rep = value_stream.analyze_repo_value_stream(Path(args.path))
    bn = rep.get("primary_bottleneck") or {}
    headline = f"Value Stream flow: {rep.get('flow_score', 100.0)}/100 · Primary bottleneck: {bn.get('title', 'None')}"
    _emit_json_or_summary(rep, args.as_json, headline)
    return 0


def _cmd_datalog(argv: list[str]) -> int:
    """Run zero-compile Neuro-Symbolic Datalog IR analysis (Souffle or in-process fixpoint)."""
    import datalog_ir

    p = argparse.ArgumentParser(prog="repo-guard datalog")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--emit-dl", default=None, help="Export Souffle .dl program and TSV facts to DIR")
    p.add_argument("--solver", choices=["auto", "python"], default="auto")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    rep = datalog_ir.analyze_datalog_ir(Path(args.path), use_souffle=args.solver)
    if args.emit_dl:
        facts = datalog_ir.extract_datalog_facts(Path(args.path))
        rep["exported"] = datalog_ir.export_souffle_program(facts, Path(args.emit_dl))
    findings = rep.get("findings") or []
    _emit_json_or_summary(
        rep, args.as_json,
        f"Datalog IR ({rep['solver']}, {rep['rule_count']} rules): {len(findings)} finding(s)",
    )
    return 1 if findings else 0


def _cmd_symbols(argv: list[str]) -> int:
    """Build or export a hybrid SCIP/LSP/Tree-sitter symbol index."""
    import symbol_resolver

    p = argparse.ArgumentParser(prog="repo-guard symbols")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--export-scip", default=None, help="Write SCIP-compatible JSON snapshot to PATH")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    if args.export_scip:
        res = symbol_resolver.export_scip_snapshot(Path(args.path), Path(args.export_scip))
        _emit_json_or_summary(res, args.as_json, f"Exported SCIP snapshot ({res['definitions_count']} symbol(s))")
        return 0
    idx = symbol_resolver.build_symbol_index(Path(args.path))
    summary = {
        "tier_used": idx["tier_used"],
        "files_scanned": idx["files_scanned"],
        "definitions_count": len(idx["definitions"]),
        "lsp_backends": idx.get("lsp_backends") or {},
    }
    _emit_json_or_summary(
        summary, args.as_json,
        f"Symbols ({summary['tier_used']}): {summary['definitions_count']} symbol(s) across {summary['files_scanned']} file(s)",
    )
    return 0


def _cmd_jit_context(argv: list[str]) -> int:
    """Extract an ARISE AST def-use slice and commit-gated RepoMem lookup."""
    import jit_context

    p = argparse.ArgumentParser(prog="repo-guard jit-context")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--file", required=True, help="Relative source file path")
    p.add_argument("--line", type=int, required=True, help="Target 1-based line number")
    p.add_argument("--var", default="", help="Optional variable name")
    p.add_argument("--query", default="", help="Optional RepoMem search query")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    sl = jit_context.extract_def_use_slice(Path(args.path), args.file, args.line, target_var=args.var)
    mem = jit_context.query_repomem(Path(args.path), args.query or args.file)
    payload = {"slice": sl, "repomem": mem}
    _emit_json_or_summary(
        payload, args.as_json,
        f"JIT context: {len(sl.get('slice_lines') or [])}/{sl.get('full_file_lines', 0)} lines "
        f"(-{sl.get('token_reduction_pct', 0)}% tokens) · RepoMem={'ON' if mem['enabled'] else 'GATED'}",
    )
    return 0 if sl.get("ok") else 1


_CONTRACT_SPEC_ARGS = ("old_openapi", "new_openapi", "old_asyncapi", "new_asyncapi", "old_proto", "new_proto", "old_scip", "new_scip")


def _cli_contract_path(raw: str | None, root: Path) -> str | None:
    """Resolve a CLI spec path against the shell cwd first, then the target root."""
    if not raw:
        return raw
    cand = Path(raw).expanduser()
    if cand.is_absolute():
        return str(cand)
    for resolved in (cand.resolve(), (root / cand).resolve()):
        if resolved.exists():
            return str(resolved)
    raise FileNotFoundError(f"Contract spec not found relative to cwd or {root}: {raw}")


def _cmd_contracts(argv: list[str]) -> int:
    """Run cross-repo contract impact checks (catalog, OpenAPI, Protobuf, SCIP, LINT.IfChange)."""
    import mcp_ext_tools

    p = argparse.ArgumentParser(prog="repo-guard contracts")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--catalog", action="store_true", help="Discover Backstage catalog-info.yaml contracts")
    p.add_argument("--base", default=None, help="Git base ref to diff catalog contracts against")
    p.add_argument("--head", default=None, help="Optional git head ref (default: working tree)")
    p.add_argument("--allow-degraded", action="store_true", help="Downgrade missing oasdiff/buf from HIGH to MEDIUM")
    p.add_argument("--changed", action="append", default=[])
    for name in _CONTRACT_SPEC_ARGS:
        p.add_argument("--" + name.replace("_", "-"), dest=name, default=None)
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.path).expanduser().resolve()
    payload: dict[str, Any] = {
        "path": str(root), "changed_files": args.changed, "catalog": args.catalog,
        "base": args.base, "head": args.head, "allow_degraded": args.allow_degraded,
    }
    try:
        payload.update({name: _cli_contract_path(getattr(args, name), root) for name in _CONTRACT_SPEC_ARGS})
        rep = mcp_ext_tools.EXT_MCP_HANDLERS["rg_contract_impact"](payload, root)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"repo-guard contracts: error: {exc}", file=sys.stderr)
        return 2
    cat = rep.get("catalog")
    headline = f"Contracts: {'PASS' if rep.get('passed') else 'BREAKING CHANGES DETECTED'}"
    if isinstance(cat, dict):
        s = cat["summary"]
        b_note = f", {s['boundary_findings']} boundary" if s.get("boundary_findings") else ""
        headline += f" (catalog: {s['apis_checked']}/{s['apis']} APIs, {s['breaking_apis']} breaking{b_note}, degraded={cat['degraded']})"
    _emit_json_or_summary(rep, args.as_json, headline)
    return 0 if rep.get("passed") else 1


def _cmd_test_tampering(argv: list[str]) -> int:
    """Run the diff-aware test-tampering gate (deleted tests, new skips, removed assertions)."""
    import test_tampering

    p = argparse.ArgumentParser(prog="repo-guard test-tampering")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--base", default="HEAD", help="Git base ref to compare against (default HEAD)")
    p.add_argument("--head", default=None, help="Optional git head ref (default: working tree)")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    try:
        rep = test_tampering.analyze_test_tampering(Path(args.path), base=args.base, head=args.head)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"repo-guard test-tampering: error: {exc}", file=sys.stderr)
        return 2
    s = rep["summary"]
    _emit_json_or_summary(
        rep, args.as_json,
        f"Test tampering vs {args.base}: {'PASS' if rep['passed'] else 'FAIL'} ({s['deleted_tests']} deleted, "
        f"{s['newly_skipped']} newly skipped, {s['assertions_removed']} assertion drop(s))",
    )
    return 0 if rep["passed"] else 1


def _cmd_runtime_trace(argv: list[str]) -> int:
    """Ingest Tier-3 eBPF traces (Tetragon/Falco/Kubescape) against an SBOM and emit VEX."""
    import reporters
    import runtime_ebpf

    p = argparse.ArgumentParser(prog="repo-guard runtime-trace")
    p.add_argument("--sbom", required=True, help="Path to CycloneDX/SPDX SBOM JSON")
    p.add_argument("--trace", action="append", required=True, help="Path to Tetragon/Falco/Kubescape JSON/JSONL trace")
    p.add_argument("--vulns", default=None, help="Optional JSON file of vulnerabilities (list or {vulnerabilities: [...]})")
    p.add_argument("--vex-output", default=None, help="Optional path to write separate OpenVEX enrichment")
    p.add_argument("--json", dest="as_json", action="store_true")
    args = p.parse_args(argv)
    sbom_doc = json.loads(Path(args.sbom).read_text(encoding="utf-8"))
    vulns: list[dict[str, Any]] = []
    if args.vulns:
        raw_v = json.loads(Path(args.vulns).read_text(encoding="utf-8"))
        vulns = raw_v if isinstance(raw_v, list) else list(raw_v.get("vulnerabilities") or [])
    rep = runtime_ebpf.ingest_runtime_traces(sbom_doc, [Path(t) for t in args.trace], vulnerabilities=vulns)
    if args.vex_output:
        vdoc = runtime_ebpf.build_runtime_vex_enrichment(Path(args.sbom).stem, rep["enriched_vulnerabilities"])
        reporters.write_report_file(args.vex_output, json.dumps(vdoc, indent=2) + "\n")
    _emit_json_or_summary(
        rep, args.as_json,
        f"Runtime eBPF ({rep['events_parsed']} events): {len(rep['runtime_confirmed_active'])} active, {len(rep['runtime_dormant'])} dormant",
    )
    return 0


_V4_HANDLERS = {
    "daemon": lambda a: __import__("query_engine").cmd_daemon(a),
    "lsp": lambda a: __import__("lsp_server").cmd_lsp(a),
    "fleet": lambda a: __import__("fleet_bench").cmd_fleet(a),
    "bench": lambda a: __import__("fleet_bench").cmd_bench(a),
    "iac": _cmd_iac,
    "arch": _cmd_arch,
    "ai-appsec": _cmd_ai_appsec,
    "polyglot-taint": _cmd_polyglot_taint,
    "datalog": _cmd_datalog,
    "symbols": _cmd_symbols,
    "jit-context": _cmd_jit_context,
    "contracts": _cmd_contracts,
    "test-tampering": _cmd_test_tampering,
    "runtime-trace": _cmd_runtime_trace,
    "audit-agent-env": _cmd_audit_agent_env,
    "verify-provenance": _cmd_verify_provenance,
    "spdx3": _cmd_spdx_jsonld,
    "csaf-vex": _cmd_csaf_vex,
    "malware": _cmd_malware,
    "verify-secrets": _cmd_verify_secrets,
    "value-stream": _cmd_value_stream,
    "mcp-proxy": lambda a: __import__("mcp_proxy_cli").cmd_mcp_proxy(a),
    "update": lambda a: __import__("security_updater").cmd_update(a),
    "install-plugin": lambda a: __import__("plugin_installer").cmd_install_plugin(a),
}


def dispatch_command(cmd: str, rest: list[str]) -> int | None:
    """Dispatch a repo-guard v4.0 subcommand, or return None if `cmd` is not a v4 command."""
    handler = _V4_HANDLERS.get(cmd)
    return handler(rest) if handler is not None else None


dispatch_v4 = dispatch_command
