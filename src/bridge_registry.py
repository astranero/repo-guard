#!/usr/bin/env python3
"""
bridge_registry — Shared OSS CLI bridge registry, policy engine, runner & finding deduper.

Provides one consistent control plane for all optional external open-source tools
(`opengrep`, `semgrep`, `zizmor`, `osv-scanner`, `govulncheck`, `cargo-audit`,
`guarddog`, `oasdiff`, `buf`, secret scanners, SBOM tools, and linters) using
strict list-form `subprocess.run(..., shell=False)` with bounded output and timeouts.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import config as _config
import sarif_reporter

VALID_BRIDGE_MODES = frozenset({"auto", "builtin", "strict"})
DEFAULT_MAX_OUTPUT_BYTES = 16 * 1024 * 1024
_MAX_TIMEOUT_SECONDS = 600
_SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
_CWE_RE = re.compile(r"\bCWE[-_]?0*(\d+)\b", re.IGNORECASE)
_RULE_PREFIX_RE = re.compile(
    r"^(?:repo-guard/(?:gha|tf|k8s|oci|security|sca|malware)/|zizmor/|guarddog/|osv-scanner/|cargo-audit/|govulncheck/|sarif/)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ToolSpec:
    """Declarative metadata for one optional external OSS CLI bridge."""

    name: str
    domain: str
    license_id: str
    version_args: tuple[str, ...] = ("--version",)
    default_timeout: int = 45
    install_hint: str = ""
    opt_in_only: bool = False
    opt_in_network: bool = False
    upgrade_spec: str = ""


@dataclass(frozen=True)
class BridgePolicy:
    """Resolved execution policy combining project config and CLI `--bridges` mode."""

    mode: str = "auto"
    enabled: frozenset[str] = frozenset()
    disabled: frozenset[str] = frozenset()
    timeouts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class CliRunOutcome:
    """Bounded subprocess outcome for one external CLI invocation."""

    tool: str
    available: bool
    ok: bool
    returncode: int = -1
    stdout: str = ""
    stderr: str = ""
    elapsed_ms: int = 0
    timed_out: bool = False
    truncated: bool = False
    error: str = ""


@dataclass
class BridgeResult:
    """Normalized execution result and provenance receipt for one OSS bridge."""

    tool: str
    domain: str
    available: bool
    version: str = ""
    used: bool = False
    mode: str = "fallback"
    findings: list[dict[str, Any]] = field(default_factory=list)
    artifacts: dict[str, Any] = field(default_factory=dict)
    elapsed_ms: int = 0
    error: str = ""

    def to_receipt(self) -> dict[str, Any]:
        """Serialize compact execution provenance suitable for CLI JSON & Workbench."""
        return {
            "tool": self.tool,
            "domain": self.domain,
            "available": self.available,
            "version": self.version,
            "used": self.used,
            "mode": self.mode,
            "findings_count": len(self.findings),
            "artifacts_keys": sorted(self.artifacts),
            "elapsed_ms": self.elapsed_ms,
            "error": self.error,
        }


TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec("opengrep", "sast", "LGPL-2.1", ("--version",), 60, "https://github.com/opengrep/opengrep/releases"),
    ToolSpec("semgrep", "sast", "LGPL-2.1", ("--version",), 60, "uv tool install semgrep"),
    ToolSpec("souffle", "sast", "UPL-1.0", ("--version",), 30, "brew install souffle-lang/souffle/souffle"),
    ToolSpec("betterleaks", "secrets", "MIT", ("version",), 45, "brew install betterleaks"),
    ToolSpec("gitleaks", "secrets", "MIT", ("version",), 45, "brew install gitleaks"),
    ToolSpec("kingfisher", "secrets", "Apache-2.0", ("--version",), 45, "brew install kingfisher", opt_in_network=True),
    ToolSpec("trufflehog", "secrets", "AGPL-3.0", ("--version",), 60, "brew install trufflehog", opt_in_only=True, opt_in_network=True),
    ToolSpec("syft", "sbom", "Apache-2.0", ("--version",), 60, "brew install syft"),
    ToolSpec("cdxgen", "sbom", "Apache-2.0", ("--version",), 60, "npm install -g @cyclonedx/cdxgen"),
    ToolSpec("sbomqs", "sbom", "Apache-2.0", ("version",), 30, "brew install interlynk-io/interlynk/sbomqs"),
    ToolSpec("osv-scanner", "sca", "Apache-2.0", ("--version",), 45, "brew install osv-scanner"),
    ToolSpec("grype", "sca", "Apache-2.0", ("--version",), 60, "brew install grype"),
    ToolSpec("govulncheck", "sca", "BSD-3-Clause", ("-version",), 45, "go install golang.org/x/vuln/cmd/govulncheck@latest", upgrade_spec="golang.org/x/vuln/cmd/govulncheck@latest"),
    ToolSpec("cargo-audit", "sca", "Apache-2.0", ("audit", "--version"), 45, "cargo install cargo-audit"),
    ToolSpec("zizmor", "iac", "MIT", ("--version",), 30, "brew install zizmor"),
    ToolSpec("guarddog", "malware", "Apache-2.0", ("--version",), 45, "uv tool install guarddog", opt_in_network=True),
    ToolSpec("oasdiff", "contracts", "AGPL-3.0", ("--version",), 20, "brew install oasdiff"),
    ToolSpec("buf", "contracts", "Apache-2.0", ("--version",), 20, "brew install buf"),
    ToolSpec("asyncapi", "contracts", "Apache-2.0", ("--version",), 25, "npm install -g @asyncapi/cli"),
    ToolSpec("api-smart-diff", "contracts", "Apache-2.0", ("--version",), 25, "npm install -g api-smart-diff"),
    ToolSpec("ruff", "linter", "MIT", ("--version",), 30, "uv tool install ruff"),
    ToolSpec("biome", "linter", "MIT", ("--version",), 30, "brew install biome"),
)
TOOL_REGISTRY: dict[str, ToolSpec] = {spec.name: spec for spec in TOOL_SPECS}


def get_tool_spec(name: str) -> ToolSpec | None:
    """Look up a registered `ToolSpec` by normalized CLI binary name."""
    return TOOL_REGISTRY.get(str(name or "").strip().lower())


def _normalize_name_set(raw: Any) -> frozenset[str]:
    """Normalize an iterable of tool names into a lowercase frozenset."""
    if not isinstance(raw, (list, tuple, set, frozenset)):
        return frozenset()
    return frozenset(str(item).strip().lower() for item in raw if str(item).strip())


def _parse_timeouts(raw: Any) -> dict[str, int]:
    """Parse positive bounded per-tool timeout overrides from config."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, int] = {}
    for key, val in raw.items():
        if isinstance(val, bool):
            continue
        try:
            sec = int(val)
        except (TypeError, ValueError):
            continue
        if 1 <= sec <= _MAX_TIMEOUT_SECONDS:
            out[str(key).strip().lower()] = sec
    return out


def resolve_bridge_policy(
    root: Path | str,
    cli_mode: str | None = None,
    *,
    cfg: dict[str, Any] | None = None,
) -> BridgePolicy:
    """Merge `.repo-guard/config.json` `bridges` policy with explicit CLI `--bridges` override."""
    effective_cfg = cfg if cfg is not None else _config.load(Path(root))
    bcfg = effective_cfg.get("bridges") if isinstance(effective_cfg, dict) else {}
    bcfg = bcfg if isinstance(bcfg, dict) else {}

    cfg_mode = str(bcfg.get("mode") or "auto").strip().lower()
    raw_mode = str(cli_mode).strip().lower() if cli_mode else cfg_mode
    mode = raw_mode if raw_mode in VALID_BRIDGE_MODES else "auto"
    return BridgePolicy(
        mode=mode,
        enabled=_normalize_name_set(bcfg.get("enabled")),
        disabled=_normalize_name_set(bcfg.get("disabled")),
        timeouts=_parse_timeouts(bcfg.get("timeouts")),
    )


def should_run_bridge(policy: BridgePolicy, tool_name: str) -> bool:
    """Return True when `policy` permits invoking `tool_name`."""
    key = str(tool_name or "").strip().lower()
    if not key or policy.mode == "builtin" or key in policy.disabled:
        return False
    spec = get_tool_spec(key)
    if spec is not None and spec.opt_in_only:
        return key in policy.enabled
    return True


def bridge_timeout(policy: BridgePolicy, tool_name: str, fallback: int = 45) -> int:
    """Resolve effective timeout in seconds for `tool_name`."""
    key = str(tool_name or "").strip().lower()
    if key in policy.timeouts:
        return policy.timeouts[key]
    spec = get_tool_spec(key)
    return spec.default_timeout if spec is not None else fallback


def _bound_text(text: str, limit: int) -> tuple[str, bool]:
    """Truncate text to at most `limit` characters and return `(bounded, truncated)`."""
    if limit > 0 and len(text) > limit:
        return text[:limit], True
    return text, False


def _exec_cli_subprocess(
    tool_name: str, argv: list[str], cwd: Path | str | None, eff_timeout: int, max_output_bytes: int,
) -> CliRunOutcome:
    """Execute one bounded list-form subprocess and wrap timeout/OS errors cleanly."""
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            argv, cwd=str(cwd) if cwd is not None else None, shell=False,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(1, eff_timeout), check=False,
        )
    except subprocess.TimeoutExpired:
        elapsed = int(round((time.monotonic() - t0) * 1000))
        return CliRunOutcome(
            tool=tool_name, available=True, ok=False, elapsed_ms=elapsed,
            timed_out=True, error=f"{tool_name} timed out after {eff_timeout}s",
        )
    except OSError as exc:
        elapsed = int(round((time.monotonic() - t0) * 1000))
        return CliRunOutcome(tool=tool_name, available=True, ok=False, elapsed_ms=elapsed, error=str(exc))

    elapsed = int(round((time.monotonic() - t0) * 1000))
    stdout, trunc_out = _bound_text(proc.stdout or "", max_output_bytes)
    stderr, trunc_err = _bound_text(proc.stderr or "", max_output_bytes)
    return CliRunOutcome(
        tool=tool_name, available=True, ok=(proc.returncode == 0), returncode=int(proc.returncode),
        stdout=stdout, stderr=stderr, elapsed_ms=elapsed, truncated=(trunc_out or trunc_err),
    )


def run_cli_tool(
    spec: ToolSpec | str,
    args: list[str],
    cwd: Path | str | None = None,
    timeout: int | None = None,
    *,
    max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
) -> CliRunOutcome:
    """Invoke a registered external CLI safely via list-form `subprocess.run(..., shell=False)`."""
    resolved_spec = get_tool_spec(spec) if isinstance(spec, str) else spec
    tool_name = resolved_spec.name if resolved_spec is not None else str(spec)
    exe = shutil.which(tool_name)
    if not exe:
        return CliRunOutcome(tool=tool_name, available=False, ok=False, error=f"{tool_name} binary not found on PATH")
    default_to = resolved_spec.default_timeout if resolved_spec is not None else 45
    eff_timeout = int(timeout if timeout is not None else default_to)
    return _exec_cli_subprocess(tool_name, [exe, *[str(a) for a in args]], cwd, eff_timeout, max_output_bytes)


def _extract_cwe_key(finding: dict[str, Any]) -> str:
    """Extract canonical `CWE-<n>` identifier from string or list `cwe` fields."""
    raw = finding.get("cwe")
    candidates = raw if isinstance(raw, (list, tuple)) else [raw]
    for item in candidates:
        match = _CWE_RE.search(str(item or ""))
        if match:
            return f"CWE-{int(match.group(1))}"
    return ""


def _line0_discriminator(finding: dict[str, Any], line: int, cwe: str, raw_rule: str) -> str:
    """Keep distinct package/advisory findings anchored at line 0 from collapsing together."""
    if line != 0:
        return ""
    pkg = str(finding.get("package") or "").strip().lower()
    adv = str(finding.get("advisory_id") or "").strip().lower()
    if pkg or adv:
        return f"{pkg}:{adv}"
    return "" if cwe else raw_rule


def _finding_dedupe_key(finding: dict[str, Any]) -> tuple[str, int, str, str]:
    """Compute `(rel_path, line, family_or_cwe, package_disc)` deduplication key."""
    rel = sarif_reporter.normalize_posix_path(finding.get("file"))
    line = max(0, int(finding.get("line") or 0))
    cwe = _extract_cwe_key(finding)
    raw_rule = str(finding.get("rule_id") or finding.get("category") or "general").strip().lower()
    family = cwe or _RULE_PREFIX_RE.sub("", raw_rule) or raw_rule
    return (rel, line, family, _line0_discriminator(finding, line, cwe, raw_rule))


def _sev_score(finding: dict[str, Any]) -> int:
    """Return ordinal severity rank for precedence comparisons."""
    return _SEVERITY_RANK.get(str(finding.get("severity") or "low").lower(), 1)


def _select_winner_pair(existing: dict[str, Any], candidate: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Select `(winner, loser)` preferring higher severity, then external over builtin."""
    ex_rank, ca_rank = _sev_score(existing), _sev_score(candidate)
    ex_eng = str(existing.get("engine") or "builtin")
    ca_eng = str(candidate.get("engine") or "external")
    prefer_candidate = ca_rank > ex_rank or (ca_rank == ex_rank and ex_eng == "builtin" and ca_eng != "builtin")
    return (dict(candidate), existing) if prefer_candidate else (dict(existing), candidate)


def _merge_pair(existing: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Choose the higher-severity finding while preserving provenance and non-empty fields."""
    winner, loser = _select_winner_pair(existing, candidate)
    for field_name in ("cwe", "remediation", "owasp", "rule_id"):
        if not winner.get(field_name) and loser.get(field_name):
            winner[field_name] = loser[field_name]
    loser_eng = str(loser.get("engine") or "builtin")
    win_eng = str(winner.get("engine") or "builtin")
    if loser_eng and loser_eng != win_eng:
        corroborated = list(winner.get("corroborated_by") or [])
        if loser_eng not in corroborated:
            corroborated.append(loser_eng)
        winner["corroborated_by"] = corroborated
    return winner


def dedupe_findings(
    builtin: list[dict[str, Any]],
    external: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge built-in and external findings by `(rel_path, line, family_or_cwe)` preferring higher severity."""
    ordered: list[dict[str, Any]] = []
    index_by_key: dict[tuple[str, int, str, str], int] = {}

    def _insert(raw: dict[str, Any], default_engine: str) -> None:
        item = dict(raw)
        item.setdefault("engine", default_engine)
        item["file"] = sarif_reporter.normalize_posix_path(item.get("file"))
        key = _finding_dedupe_key(item)
        if key in index_by_key:
            pos = index_by_key[key]
            ordered[pos] = _merge_pair(ordered[pos], item)
        else:
            index_by_key[key] = len(ordered)
            ordered.append(item)

    for item in builtin:
        _insert(item, "builtin")
    for item in external:
        _insert(item, "external")
    return ordered


def strict_missing_bridges(
    policy: BridgePolicy,
    receipts: list[dict[str, Any]],
) -> list[str]:
    """Return sorted missing OSS tool names that must fail the gate in `--bridges strict` mode."""
    if policy.mode != "strict":
        return []
    missing: set[str] = set()
    for tool in policy.enabled:
        if tool not in policy.disabled and not shutil.which(tool):
            missing.add(tool)
    for rec in receipts:
        if not isinstance(rec, dict):
            continue
        tool = str(rec.get("tool") or "").strip().lower()
        if tool and tool not in policy.disabled and rec.get("mode") == "fallback" and not rec.get("available"):
            missing.add(tool)
    return sorted(missing)


def summarize_bridge_run(
    policy: BridgePolicy,
    receipts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build JSON-serializable bridge execution telemetry for CLI, MCP & Workbench."""
    missing = strict_missing_bridges(policy, receipts)
    active = sorted({
        str(r.get("tool")) for r in receipts
        if isinstance(r, dict) and r.get("used") and r.get("mode") == "oss" and r.get("tool")
    })
    return {
        "mode": policy.mode,
        "enabled": sorted(policy.enabled),
        "disabled": sorted(policy.disabled),
        "active_oss": active,
        "missing_strict": missing,
        "receipts": list(receipts),
    }


def finalize_bridge_context(
    tpath: Path,
    findings: list[dict[str, Any]],
    policy: BridgePolicy,
    receipts: list[dict[str, Any]],
    sarif_files: list[str] | tuple[str, ...] = (),
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ingest optional SARIF files, merge into `findings`, and summarize bridge telemetry."""
    merged = findings
    if sarif_files:
        import sarif_ingest as _si
        sarif_hits, sarif_receipts = _si.ingest_sarif_paths(sarif_files, tpath, enforce_workspace=False)
        receipts.extend(sarif_receipts)
        merged = dedupe_findings(findings, sarif_hits)
    return merged, summarize_bridge_run(policy, receipts)


def _probe_version(spec: ToolSpec) -> str:
    """Capture a clean version string for an installed CLI tool (skipping ASCII art banners)."""
    res = run_cli_tool(spec, list(spec.version_args), timeout=5, max_output_bytes=4096)
    lines = [ln.strip() for ln in (res.stdout or res.stderr or "").splitlines() if ln.strip()]
    for ln in lines:
        if ln.lower().startswith(("gitversion:", "version:")):
            return ln.split(":", 1)[1].strip()[:80]
    for ln in lines:
        if any(ch.isdigit() for ch in ln) and not ln.startswith(("/", "\\", "|", "_")):
            return ln[:80]
    return lines[0][:80] if lines else ""


def probe_all_bridges(policy: BridgePolicy | None = None) -> list[dict[str, Any]]:
    """Probe availability, version, and owning package manager for every registered OSS bridge."""
    import security_bridge

    rows: list[dict[str, Any]] = []
    for spec in TOOL_SPECS:
        exe = shutil.which(spec.name)
        installed = bool(exe)
        row: dict[str, Any] = {
            "name": spec.name,
            "domain": spec.domain,
            "license_id": spec.license_id,
            "installed": installed,
            "path": exe or "",
            "version": _probe_version(spec) if installed else "",
            "manager": security_bridge.detect_tool_manager(spec.name) if installed else "missing",
            "opt_in_only": spec.opt_in_only,
            "opt_in_network": spec.opt_in_network,
            "install_hint": spec.install_hint,
        }
        if policy is not None:
            row["policy_enabled"] = should_run_bridge(policy, spec.name)
        rows.append(row)
    return rows


__all__ = [
    "BridgePolicy",
    "BridgeResult",
    "CliRunOutcome",
    "DEFAULT_MAX_OUTPUT_BYTES",
    "TOOL_REGISTRY",
    "TOOL_SPECS",
    "ToolSpec",
    "VALID_BRIDGE_MODES",
    "bridge_timeout",
    "dedupe_findings",
    "finalize_bridge_context",
    "get_tool_spec",
    "probe_all_bridges",
    "resolve_bridge_policy",
    "run_cli_tool",
    "should_run_bridge",
    "strict_missing_bridges",
    "summarize_bridge_run",
]
