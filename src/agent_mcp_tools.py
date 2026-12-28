#!/usr/bin/env python3
"""
agent_mcp_tools — Zero-Dependency Native MCP JSON-RPC 2.0 Tool Definitions & Dispatch.

Exposes the 15 structured repo-guard MCP tools over stdio and Streamable HTTP
while delegating PreToolUse/PostToolUse hooks and fix-plan generation to `agent_runtime`.
"""
from __future__ import annotations

import contextlib
import functools
import json
import sys
from pathlib import Path
from typing import Any, Callable

from mcp_ext_tools import EXT_MCP_HANDLERS, EXT_MCP_TOOLS
from sarif_reporter import get_tool_version

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "rg_analyze_project",
        "description": (
            "Run a complete repo-guard quality, security (OWASP/CWE SAST + BPE secrets), "
            "AI/MCP guard, git forensics, and SBOM/OSV/KEV/EPSS analysis on a local project directory. "
            "Optionally writes HTML, CycloneDX/EU-CRA SBOM, and OpenVEX artifacts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or workspace-relative project directory path."},
                "include_sca": {"type": "boolean", "description": "Query live OSV.dev + KEV/EPSS advisories (default true)."},
                "include_security": {"type": "boolean", "description": "Also invoke external Semgrep CLI if installed (default false)."},
                "include_ai_guard": {"type": "boolean", "description": "Run AI rules, Unicode, MCP & CI/CD checks (default true)."},
                "scan_history": {"type": "boolean", "description": "Scan git commit history for leaked secrets (default false)."},
                "threshold": {"type": "number", "description": "Minimum passing score threshold (default 70)."},
                "html_output": {"type": "string", "description": "Optional file path to write the interactive HTML dashboard."},
                "sbom_output": {"type": "string", "description": "Optional file path to write CycloneDX 1.6 SBOM JSON."},
                "sbom_profile": {"type": "string", "enum": ["standard", "eu-cra"], "description": "CycloneDX profile (default standard)."},
                "vex_output": {"type": "string", "description": "Optional file path to write OpenVEX 0.2.0 JSON."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_list_projects",
        "description": "Discover analyzable code projects in a workspace directory with detected ecosystems and paths.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace": {"type": "string", "description": "Workspace directory to scan (defaults to server workspace)."},
            },
        },
    },
    {
        "name": "rg_check_diff",
        "description": "Run fast incremental quality, security, secret, and Unicode checks on a file or directory.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "File or directory path to inspect."}},
            "required": ["path"],
        },
    },
    {
        "name": "rg_verify_package",
        "description": "Verify a PyPI, npm, or crates.io package against slopsquatting, hallucinations, and 30-day release-age cooldowns before installing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ecosystem": {"type": "string", "enum": ["PyPI", "npm", "crates.io"]},
                "name": {"type": "string"},
                "live": {"type": "boolean", "description": "Query live public registry for existence and 30-day age cooldown (default true)."},
                "cooldown_days": {"type": "integer", "description": "Minimum package age in days before warning (default 30)."},
            },
            "required": ["ecosystem", "name"],
        },
    },
    {
        "name": "rg_hotspot_context",
        "description": "Return git-churn hotspot risk, bus factor, and temporal change-coupled files before editing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "file": {"type": "string", "description": "Optional relative file path."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_audit_mcp",
        "description": "Audit MCP configs, SHA-256 pin drift, repo hooks, and supply-chain malware indicators.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Repository root path."}},
            "required": ["path"],
        },
    },
    {
        "name": "rg_generate_sbom",
        "description": "Generate CycloneDX 1.6 (standard or EU CRA BSI), SPDX 2.3, SPDX 3.0.1 JSON-LD, OpenVEX 0.2.0, or CSAF 2.0 VEX.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project directory path."},
                "format": {"type": "string", "enum": ["cyclonedx", "spdx", "spdx3", "openvex", "csaf2"], "description": "Output format (default cyclonedx)."},
                "profile": {"type": "string", "enum": ["standard", "eu-cra"], "description": "CycloneDX profile (default standard)."},
                "include_sca": {"type": "boolean", "description": "Check OSV/KEV/EPSS vulnerabilities (default true)."},
                "output_path": {"type": "string", "description": "Optional file path to write the generated document."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "rg_fix_plan",
        "description": "Return CodeReduce minimal-context remediation slices and verification commands for a file or project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root or file path."},
                "max_items": {"type": "integer", "description": "Maximum findings to include (default 25)."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "repo_guard_get_repair_slice",
        "description": "Extract a minimal AST-anchored repair slice (SLICEPATCH/CodeReduce) for a single finding.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "finding": {"type": "object", "description": "Finding dict containing file, line, rule_id, cwe, message."},
            },
            "required": ["path", "finding"],
        },
    },
    {
        "name": "repo_guard_apply_and_verify",
        "description": "Run the 4-gate deterministic shadow verification oracle (syntax, security delta, typecheck, tests) on a candidate patch.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository root path."},
                "file": {"type": "string", "description": "Relative file path inside repository."},
                "new_text": {"type": "string", "description": "Full candidate file contents to verify."},
                "finding": {"type": "object", "description": "Target finding dict that must be resolved."},
                "commit": {"type": "boolean", "description": "Atomically write to disk if all enabled gates pass (default false)."},
                "run_typecheck": {"type": "boolean", "description": "Run Gate 3 static typecheck (default false)."},
                "run_tests": {"type": "boolean", "description": "Run Gate 4 local unit test proof (default true)."},
                "reproducer_code": {"type": "string", "description": "Optional Gate 5 fail-before/pass-after reproducer proof script."},
                "timeout": {"type": "integer", "description": "Optional per-gate timeout seconds (default 30)."},
            },
            "required": ["path", "file", "new_text"],
        },
    },
    {
        "name": "rg_arch_health",
        "description": "Analyze architecture health: LCOM4 cohesion, Martin instability/SDP, hidden temporal coupling, and anti-lasagna shallow wrappers.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Repository root path."}},
            "required": ["path"],
        },
    },
    {
        "name": "rg_audit_iac",
        "description": "Run daemonless IaC security audit across GitHub Actions, Terraform/OpenTofu, Kubernetes YAML & Helm templates.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Repository root path."}},
            "required": ["path"],
        },
    },
    {
        "name": "rg_value_stream",
        "description": "Diagnose DORA 2025 local delivery flow (batch size, rework/revert, AI vs human), test integrity, foundational capabilities & primary bottleneck.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Repository root path."}},
            "required": ["path"],
        },
    },
    *EXT_MCP_TOOLS,
]


def resolve_target_path(raw_path: Any, default_root: Path) -> Path:
    """Resolve a path strictly inside `default_root` (or allowed roots), denying credential paths."""
    from mcp_ext_tools import resolve_safe_workspace_path
    return resolve_safe_workspace_path(raw_path, default_root)


def _run_path_analyzer(
    args: dict[str, Any],
    default_root: Path,
    *,
    module_name: str,
    func_name: str,
    require_dir: bool = False,
) -> dict[str, Any]:
    """Validate `args['path']` and invoke `module_name.func_name(target)`."""
    target = resolve_target_path(args.get("path"), default_root)
    if require_dir and not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    if not target.exists():
        return {"error": f"Path does not exist: {target}"}
    mod = __import__(module_name)
    return getattr(mod, func_name)(target)


def _safe_output_path(raw_out: Any, target: Path, workspace_root: Path | None = None) -> str | None:
    """Resolve an optional MCP output path strictly inside `workspace_root`/`target`."""
    from mcp_ext_tools import resolve_safe_output_path
    return resolve_safe_output_path(raw_out, target, workspace_root)


def _mcp_analyze_project(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Execute full project analysis for `rg_analyze_project`."""
    import dashboard_server as ds

    target = resolve_target_path(args.get("path"), default_root)
    if not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    try:
        html_out = _safe_output_path(args.get("html_output"), target, default_root)
        sbom_out = _safe_output_path(args.get("sbom_output"), target, default_root)
        vex_out = _safe_output_path(args.get("vex_output"), target, default_root)
    except PermissionError as exc:
        return {"error": str(exc)}
    res = ds.run_full_analysis(
        target,
        include_sca=bool(args.get("include_sca", True)),
        include_security=bool(args.get("include_security", False)),
        include_ai_guard=bool(args.get("include_ai_guard", True)),
        scan_history=bool(args.get("scan_history", False)),
        threshold=float(args.get("threshold", 70.0)),
        html_output=html_out,
        sbom_output=sbom_out,
        sbom_profile=str(args.get("sbom_profile") or "standard"),
        vex_output=vex_out,
    )
    sbom_sum = res.get("sbom_summary") or {}
    return {
        "project_name": res["project_name"],
        "project_path": res["project_path"],
        "passed": res["passed"],
        "scores": res["scores"],
        "gate": res["gate"],
        "metrics": res["metrics"],
        "severity_counts": res["severity_counts"],
        "total_findings": res["total_findings"],
        "sbom_overview": {
            "components": len(sbom_sum.get("components") or []),
            "vulnerabilities": len(sbom_sum.get("vulnerabilities") or []),
            "quality": sbom_sum.get("quality") or {},
        },
        "top_findings": [
            {
                "severity": f.get("severity"),
                "category": f.get("category"),
                "file": f.get("file"),
                "line": f.get("line"),
                "cwe": f.get("cwe", ""),
                "message": f.get("message", ""),
                "remediation": f.get("remediation", ""),
            }
            for f in (res.get("findings") or [])[:30]
        ],
        "artifacts": res.get("artifacts") or {},
        "duration_ms": res["duration_ms"],
    }


def _build_mcp_sbom_document(
    target: Path, inv: Any, fmt: str, profile: str, enriched_vulns: list[dict[str, Any]],
) -> dict[str, Any]:
    """Serialize an SBOM or VEX document for `rg_generate_sbom` in the requested format."""
    import sbom as _sbom
    import vex as _vex

    if fmt == "spdx3":
        import compliance_v4
        return compliance_v4.build_spdx3_jsonld(inv)
    if fmt == "csaf2":
        import compliance_v4
        return compliance_v4.build_csaf2_vex(inv.project_name, enriched_vulns)
    if fmt == "spdx":
        return _sbom.build_spdx(inv)
    if fmt == "openvex":
        digest = _vex.lockfile_digest(target, inv.lockfiles)
        return _vex.build_openvex(inv.project_name, enriched_vulns, artifact_digest=digest)
    return _sbom.build_cyclonedx(inv, vulnerabilities=enriched_vulns, profile=profile)


def _mcp_generate_sbom(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Generate CycloneDX 1.6, SPDX 2.3/3.0.1, OpenVEX 0.2.0, or CSAF 2.0 VEX for `rg_generate_sbom`."""
    import reachability as _reach
    import reporters as _rep
    import sbom as _sbom
    import sca as _sca

    target = resolve_target_path(args.get("path"), default_root)
    if not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    fmt = str(args.get("format") or "cyclonedx").lower()
    profile = str(args.get("profile") or "standard").lower()
    include_sca = bool(args.get("include_sca", True))
    inv = _sbom.collect_inventory(target)
    vulns = (_sca.scan(target).get("vulnerable") or []) if include_sca else []
    summary = inv.to_summary_dict(vulns)
    _reach.enrich_sbom_and_vulns(target, summary, allow_network=include_sca)
    enriched_vulns = summary.get("vulnerabilities") or []
    doc = _build_mcp_sbom_document(target, inv, fmt, profile, enriched_vulns)

    written = None
    if args.get("output_path"):
        try:
            safe_out = _safe_output_path(args["output_path"], target, default_root)
        except PermissionError as exc:
            return {"error": str(exc)}
        out_p = _rep.write_report_file(str(safe_out), json.dumps(doc, indent=2) + "\n")
        written = str(out_p)
    return {
        "project_name": inv.project_name,
        "format": fmt,
        "profile": profile,
        "components_count": len(inv.components),
        "vulnerabilities_count": len(enriched_vulns),
        "quality": summary.get("quality") or {},
        "written_path": written,
        "document": doc if not written else None,
    }


def _mcp_list_projects(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Discover analyzable projects in a workspace for `rg_list_projects`."""
    import dashboard_server as ds

    ws = resolve_target_path(args.get("workspace"), default_root)
    return {"workspace": str(ws), "projects": ds.discover_projects(ws)}


def _mcp_verify_package(args: dict[str, Any], _default_root: Path) -> dict[str, Any]:
    """Verify a package against slopsquatting/typosquatting for `rg_verify_package`."""
    import slopsquat_guard

    eco = str(args.get("ecosystem") or "PyPI")
    pkg = str(args.get("name") or "")
    live = bool(args.get("live", True))
    cooldown = int(args.get("cooldown_days") or 30)
    return slopsquat_guard.verify_package(eco, pkg, allow_network=live, cooldown_days=cooldown)


def _collect_lightweight_findings(target: Path) -> list[dict[str, Any]]:
    """Collect cached static quality/drift/architecture findings for hotspot weighting."""
    analysis_root = target if target.is_dir() else target.parent
    if not analysis_root.is_dir():
        return []
    try:
        import dashboard_server as ds

        res = ds.run_full_analysis(analysis_root, include_sca=False, include_security=False)
        return list(res.get("findings") or [])
    except Exception:
        return []


def _mcp_hotspot_context(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Return git-churn hotspots, DORA flow proxies, and temporal coupling for `rg_hotspot_context`."""
    import git_forensics

    target = resolve_target_path(args.get("path"), default_root)
    if not target.exists():
        return {"error": f"Path does not exist: {target}"}
    findings = _collect_lightweight_findings(target)
    rep = git_forensics.analyze_git_forensics(target, findings)
    req_file = str(args.get("file") or "")
    if req_file:
        rep["hotspots"] = [h for h in rep["hotspots"] if h["file"] == req_file]
        rep["change_coupling"] = [c for c in rep["change_coupling"] if req_file in (c["file_a"], c["file_b"])]
    return rep


def _mcp_check_diff(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Run fast quality/security checks on a file or directory for `rg_check_diff`."""
    import agent_runtime

    target = resolve_target_path(args.get("path"), default_root)
    if not target.exists():
        return {"error": f"Path does not exist: {target}"}
    if target.is_dir():
        import dashboard_server as ds

        res = ds.run_full_analysis(target, include_sca=False, include_security=False)
        findings = res.get("findings") or []
        return {"blocked": not res["passed"], "scores": res["scores"], "total_findings": len(findings), "findings": findings[:50]}
    rc, _, out = agent_runtime.evaluate_post_tool({"file_path": str(target)}, default_root)
    return {"blocked": rc == 2, "findings": out.get("findings") or []}


def _mcp_fix_plan(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Build minimal-context remediation slices for `rg_fix_plan`."""
    import agent_runtime

    target = resolve_target_path(args.get("path"), default_root)
    if not target.exists():
        return {"error": f"Path does not exist: {target}"}
    max_items = int(args.get("max_items") or 25)
    if target.is_dir():
        import dashboard_server as ds

        res = ds.run_full_analysis(target, include_sca=False, include_security=False)
        return agent_runtime.build_agent_plan(target, res.get("findings") or [], max_items=max_items)
    _, _, out = agent_runtime.evaluate_post_tool({"file_path": str(target)}, default_root)
    return agent_runtime.build_agent_plan(target.parent, out.get("findings") or [], max_items=max_items)


def _mcp_get_repair_slice(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Extract a minimal AST-anchored repair slice for `repo_guard_get_repair_slice`."""
    import structural_autofix

    target = resolve_target_path(args.get("path"), default_root)
    finding = args.get("finding") if isinstance(args.get("finding"), dict) else {}
    return structural_autofix.extract_repair_slice(target, finding)


def _mcp_apply_and_verify(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Verify (and optionally commit) a candidate patch via 4-gate shadow oracle."""
    import structural_autofix

    target = resolve_target_path(args.get("path"), default_root)
    rel_file = str(args.get("file") or "")
    if not rel_file.strip():
        return {"ok": False, "passed": False, "error": "Missing required 'file' argument"}
    try:
        fpath = structural_autofix._safe_resolve_inside(target, rel_file)
    except PermissionError as exc:
        return {"ok": False, "passed": False, "error": str(exc)}
    if not fpath.is_file():
        return {"ok": False, "passed": False, "error": f"File not found: {rel_file}"}
    safe_rel = str(fpath.relative_to(target.resolve())).replace("\\", "/")
    old_text = fpath.read_text(encoding="utf-8", errors="replace")
    raw_new = args.get("new_text")
    if not isinstance(raw_new, str) or (bool(args.get("commit", False)) and old_text.strip() and not raw_new.strip()):
        return {"ok": False, "passed": False, "error": "Missing or empty 'new_text' string argument"}
    finding = args.get("finding") if isinstance(args.get("finding"), dict) else {}
    return structural_autofix.verify_patch_shadow(
        target, safe_rel, old_text, raw_new, finding,
        commit=bool(args.get("commit", False)),
        run_typecheck=bool(args.get("run_typecheck", False)),
        run_tests=bool(args.get("run_tests", True)),
        timeout=max(5, min(int(args.get("timeout") or 30), 120)),
        reproducer_code=args.get("reproducer_code") if isinstance(args.get("reproducer_code"), str) else None,
    )


def _mcp_arch_health(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Run architecture health audit for `rg_arch_health`."""
    import arch_health
    import git_forensics

    target = resolve_target_path(args.get("path"), default_root)
    if not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    findings = _collect_lightweight_findings(target)
    forensics = git_forensics.analyze_git_forensics(target, findings)
    return arch_health.analyze_architecture_health(target, forensics=forensics, findings=findings)


def _mcp_value_stream(args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Run local DORA value-stream & primary bottleneck diagnosis for `rg_value_stream`."""
    import value_stream

    target = resolve_target_path(args.get("path"), default_root)
    if not target.is_dir():
        return {"error": f"Project directory not found: {target}"}
    return value_stream.analyze_repo_value_stream(target, findings=_collect_lightweight_findings(target))


MCP_TOOL_HANDLERS: dict[str, Callable[[dict[str, Any], Path], dict[str, Any]]] = {
    "rg_analyze_project": _mcp_analyze_project,
    "rg_list_projects": _mcp_list_projects,
    "rg_verify_package": _mcp_verify_package,
    "rg_generate_sbom": _mcp_generate_sbom,
    "rg_audit_mcp": functools.partial(
        _run_path_analyzer, module_name="mcp_guard", func_name="analyze_mcp_and_supply_chain",
    ),
    "rg_hotspot_context": _mcp_hotspot_context,
    "rg_check_diff": _mcp_check_diff,
    "rg_fix_plan": _mcp_fix_plan,
    "repo_guard_get_repair_slice": _mcp_get_repair_slice,
    "repo_guard_apply_and_verify": _mcp_apply_and_verify,
    "rg_arch_health": _mcp_arch_health,
    "rg_audit_iac": functools.partial(
        _run_path_analyzer, module_name="iac_scanner", func_name="analyze_iac", require_dir=True,
    ),
    "rg_value_stream": _mcp_value_stream,
    **EXT_MCP_HANDLERS,
}


def handle_mcp_tool_call(name: str, args: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Execute one MCP tool call locally and return JSON-serializable structured result."""
    handler = MCP_TOOL_HANDLERS.get(name)
    if handler is None:
        return {"error": f"Unknown tool: {name}"}
    return handler(args, default_root)


def _mcp_initialize_result(req: dict[str, Any]) -> dict[str, Any]:
    """Build the MCP JSON-RPC `initialize` result payload."""
    params = req.get("params") if isinstance(req.get("params"), dict) else {}
    proto = str(params.get("protocolVersion") or "2025-03-26")
    return {
        "protocolVersion": proto,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": "repo-guard", "version": get_tool_version()},
        "instructions": (
            "Use rg_list_projects to discover repositories, rg_analyze_project for full quality/security/SBOM "
            "audits, rg_check_diff after edits, rg_verify_package before installing packages, and rg_fix_plan "
            "to get minimal-context remediation slices."
        ),
    }


def _mcp_execute_tool_call(req: dict[str, Any], default_root: Path) -> dict[str, Any]:
    """Dispatch an MCP `tools/call` request with stdout redirected to stderr."""
    params = req.get("params") if isinstance(req.get("params"), dict) else {}
    tool_name = str(params.get("name") or "")
    raw_args = params.get("arguments")
    tool_args = raw_args if isinstance(raw_args, dict) else {}
    try:
        # Never allow accidental stdout prints inside analyzers to corrupt MCP stdio framing.
        with contextlib.redirect_stdout(sys.stderr):
            tool_res = handle_mcp_tool_call(tool_name, tool_args, default_root)
        is_err = isinstance(tool_res, dict) and bool(tool_res.get("error"))
        return {
            "content": [{"type": "text", "text": json.dumps(tool_res, indent=2, default=str)}],
            "isError": is_err,
        }
    except Exception as exc:
        return {
            "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
            "isError": True,
        }


_STATIC_MCP_RESULTS: dict[str, dict[str, Any]] = {
    "ping": {},
    "tools/list": {"tools": MCP_TOOLS},
    "resources/list": {"resources": []},
    "prompts/list": {"prompts": []},
}


def handle_mcp_request(req: dict[str, Any], default_root: Path) -> dict[str, Any] | None:
    """Process one MCP JSON-RPC 2.0 request object and return a response dict (or None for notifications)."""
    method = str(req.get("method") or "")
    req_id = req.get("id")
    if method.startswith("notifications/") or req_id is None:
        return None
    if method == "initialize":
        result: Any = _mcp_initialize_result(req)
    elif method == "tools/call":
        result = _mcp_execute_tool_call(req, default_root)
    elif method in _STATIC_MCP_RESULTS:
        result = _STATIC_MCP_RESULTS[method]
    else:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def run_mcp_stdio(root: Path | str = ".") -> int:
    """Run the newline-delimited JSON-RPC 2.0 MCP stdio loop until EOF."""
    default_root = Path(root).resolve()
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(req, dict):
            resp = handle_mcp_request(req, default_root)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
    return 0
