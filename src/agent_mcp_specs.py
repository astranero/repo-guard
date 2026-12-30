#!/usr/bin/env python3
"""
agent_mcp_specs — JSON-Schema Tool Specifications for repo-guard's Native MCP Server.

Separated from `agent_mcp_tools.py` so declarative tool schemas stay isolated from
JSON-RPC 2.0 dispatch and workspace path-containment handlers.
"""
from __future__ import annotations

from typing import Any

from mcp_ext_tools import EXT_MCP_TOOLS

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
                "engine": {"type": "string", "enum": ["auto", "syft", "cdxgen", "builtin"], "description": "SBOM engine (default auto)."},
                "image": {"type": "string", "description": "Optional OCI container image ref or .tar for syft."},
                "artifact": {"type": "string", "description": "Optional deployable build artifact path for SHA-512 & BSI properties."},
                "validate": {"type": "boolean", "description": "Run BSI/CRA + optional sbomqs/cyclonedx validation (default false)."},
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
                "reproducer_code": {"type": "string", "description": "Optional Gate 5 fail-before/pass-after pure reproducer proof script (requires allow_reproducer_exec=true)."},
                "allow_reproducer_exec": {"type": "boolean", "description": "Explicit opt-in to run statically pure reproducer_code in isolated mode (default false)."},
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
