#!/usr/bin/env python3
"""
security_bridge — optional SOTA SAST via Semgrep.

Rationale (from research): don't reinvent taint analysis. Semgrep's Pro engine
adds cross-file dataflow (+50-71% true positives) across 35+ languages. This
bridge shells out to `semgrep` when it is installed and streams its JSON, then
maps results into the same finding shape the detectors use. When semgrep is
absent it is a silent no-op — callers keep their built-in regex/AST checks.

Alert-fatigue defense (research: the #1 reason teams abandon SAST):
- Baseline suppression: known findings recorded in .repo-guard/security-baseline.json
  (with legacy .ai/security-baseline.json fallback) are hidden, so only NEW issues surface.
- Diff scoping is handled by the caller (slop --diff), so CI can scan only
  changed files.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import security_feeds
import state_paths

BASELINE_REL = Path(state_paths.STATE_DIR) / "security-baseline.json"
DEFAULT_TIMEOUT = 60

# Opengrep/Semgrep severity → our severity buckets.
_SEV_MAP = {"CRITICAL": "critical", "ERROR": "high", "WARNING": "medium", "INFO": "low"}


@dataclass
class SecurityFinding:
    check_id: str
    path: str
    line: int
    severity: str          # high | medium | low
    message: str
    cwe: list = field(default_factory=list)
    engine: str = "semgrep"

    def fingerprint(self) -> str:
        """Stable id for baseline matching (line-independent-ish, path+rule+msg)."""
        raw = f"{self.check_id}|{self.path}|{self.message}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict:
        return {
            "check_id": self.check_id, "path": self.path, "line": self.line,
            "severity": self.severity, "message": self.message,
            "cwe": self.cwe, "engine": self.engine, "fingerprint": self.fingerprint(),
        }


def resolve_sast_engine(prefer: str | None = None) -> tuple[str | None, str | None]:
    """Resolve the preferred SAST engine binary (`opengrep` first, `semgrep` fallback)."""
    choice = (prefer or os.environ.get("REPO_GUARD_SAST_ENGINE") or "auto").strip().lower()
    order = ("opengrep",) if choice == "opengrep" else (("semgrep",) if choice == "semgrep" else ("opengrep", "semgrep"))
    for name in order:
        exe = shutil.which(name)
        if exe:
            return name, exe
    return None, None


def active_engine(prefer: str | None = None) -> str | None:
    """Return the active SAST engine name (`opengrep` or `semgrep`), or None."""
    return resolve_sast_engine(prefer)[0]


def available() -> bool:
    """True if Opengrep or Semgrep CLI is on PATH."""
    return resolve_sast_engine()[0] is not None


def default_sast_config(config: str | None = None) -> str:
    """Resolve SAST config: explicit arg -> env var -> cached offline rules dir -> `auto`."""
    if config and config != "auto":
        return config
    env_cfg = os.environ.get("REPO_GUARD_SAST_CONFIG", "").strip()
    if env_cfg:
        return env_cfg
    import sast_rules_sync
    if sast_rules_sync.has_cached_sast_rules():
        return str(sast_rules_sync.sast_rules_dir())
    return config or "auto"


def parse_semgrep_json(data: dict, *, engine: str = "semgrep") -> list:
    """Pure: map an opengrep/semgrep --json payload into SecurityFinding objects.

    Tolerant of missing keys; never raises on well-formed-ish input.
    """
    findings = []
    for r in (data or {}).get("results", []):
        extra = r.get("extra", {}) or {}
        meta = extra.get("metadata", {}) or {}
        cwe = meta.get("cwe", [])
        if isinstance(cwe, str):
            cwe = [cwe]
        findings.append(SecurityFinding(
            check_id=r.get("check_id", f"{engine}.rule"),
            path=r.get("path", "?"),
            line=int((r.get("start", {}) or {}).get("line", 0) or 0),
            severity=_SEV_MAP.get(str(extra.get("severity", "INFO")).upper(), "low"),
            message=extra.get("message", "").strip() or r.get("check_id", "issue"),
            cwe=list(cwe),
            engine=engine,
        ))
    return findings


def load_baseline(root: Path) -> set:
    """Return suppressed fingerprints from `.repo-guard/security-baseline.json` (or `.ai/` fallback)."""
    path = state_paths.resolve_read_path(root, "security-baseline.json")
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return set(data.get("fingerprints", []))
    except Exception:
        return set()


def apply_baseline(findings: list, baseline: set) -> list:
    """Drop findings whose fingerprint is in the baseline."""
    if not baseline:
        return findings
    return [f for f in findings if f.fingerprint() not in baseline]


def write_baseline(root: Path, findings: list) -> Path:
    """Record all current findings as the accepted baseline. Returns the path."""
    path = state_paths.state_path(root, "security-baseline.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "fingerprints": sorted({f.fingerprint() for f in findings}),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


UPDATE_MARKER = Path(state_paths.STATE_DIR) / ".semgrep-update"
_GO_INSTALL_MODULES = {
    "govulncheck": "golang.org/x/vuln/cmd/govulncheck@latest",
}


def _global_update_marker() -> Path:
    """Return global cache marker path so updates never pollute scanned repositories."""
    return security_feeds.cache_root() / ".semgrep-update"


def detect_tool_manager(tool: str = "semgrep") -> str:
    """Inspect executable path/symlink to identify the package manager owning `tool`."""
    exe = shutil.which(tool)
    if not exe:
        return "missing"
    resolved = os.path.realpath(exe).replace("\\", "/")
    raw_norm = exe.replace("\\", "/")
    combined = f"{raw_norm}\n{resolved}"
    if "/uv/tools/" in combined:
        return "uv"
    if "/Cellar/" in combined or "/opt/homebrew/" in combined or "/homebrew/" in combined:
        return "homebrew"
    if "/pipx/venvs/" in combined:
        return "pipx"
    if "/.cargo/bin/" in combined:
        return "cargo"
    if "/go/bin/" in combined:
        return "go"
    venv = os.environ.get("VIRTUAL_ENV", "").strip().replace("\\", "/")
    if venv and (raw_norm.startswith(venv) or resolved.startswith(venv)):
        return "venv"
    return "unknown"


_MANAGER_UPGRADE_SPECS: dict[str, tuple[str, tuple[str, ...]]] = {
    "uv": ("uv", ("uv", "tool", "upgrade")),
    "homebrew": ("brew", ("brew", "upgrade")),
    "pipx": ("pipx", ("pipx", "upgrade")),
    "cargo": ("cargo", ("cargo", "install")),
}


def ownership_upgrade_command(tool: str) -> list[str] | None:
    """Return the package-manager-safe upgrade argv for an already-installed `tool`."""
    manager = detect_tool_manager(tool)
    spec = _MANAGER_UPGRADE_SPECS.get(manager)
    if spec is not None:
        bin_name, prefix = spec
        return [*prefix, tool] if shutil.which(bin_name) else None
    if manager == "go" and tool in _GO_INSTALL_MODULES and shutil.which("go"):
        return ["go", "install", _GO_INSTALL_MODULES[tool]]
    if manager == "venv":
        return (
            ["uv", "pip", "install", "-U", "--quiet", tool]
            if shutil.which("uv")
            else [sys.executable, "-m", "pip", "install", "-U", "--quiet", tool]
        )
    return None


def _recently_updated(marker: Path, max_age_hours: float) -> bool:
    """Return True if the semgrep update marker was refreshed within `max_age_hours`."""
    if not marker.exists():
        return False
    try:
        return (time.time() - marker.stat().st_mtime) < max_age_hours * 3600
    except OSError:
        return False


def _upgrade_commands() -> list[list[str]]:
    """Build ordered candidate commands for upgrading semgrep."""
    cmds: list[list[str]] = []
    if shutil.which("uv"):
        if os.environ.get("VIRTUAL_ENV"):
            cmds.append(["uv", "pip", "install", "-U", "--quiet", "semgrep"])
        cmds.append(["uv", "tool", "install", "--upgrade", "--quiet", "semgrep"])
    cmds.append([sys.executable, "-m", "pip", "install", "-U", "--quiet", "semgrep"])
    return cmds


def _run_first_succeeding(cmds: list[list[str]]) -> bool:
    """Run candidate upgrade commands in order and return True on first exit 0."""
    for cmd in cmds:
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=240)
        except (subprocess.TimeoutExpired, OSError):
            continue
        if proc.returncode == 0:
            return True
    return False


def update_semgrep(root: Path, max_age_hours: float = 24, force: bool = False) -> bool:
    """Best-effort: keep semgrep fresh before scanning, throttled by `max_age_hours`."""
    if not available():
        return False
    global_marker = _global_update_marker()
    legacy_marker = state_paths.resolve_read_path(root, ".semgrep-update")
    if not force and (
        _recently_updated(global_marker, max_age_hours)
        or _recently_updated(legacy_marker, max_age_hours)
    ):
        return False
    if not _run_first_succeeding(_upgrade_commands()):
        return False
    try:
        global_marker.parent.mkdir(parents=True, exist_ok=True)
        global_marker.write_text(str(time.time()), encoding="utf-8")
    except OSError:
        return True
    return True


def _build_sast_cmd(
    engine: str,
    exe: str,
    cfg: str,
    paths: list[str],
    *,
    intrafile: bool = True,
) -> list[str]:
    """Construct list-form argv for Opengrep or Semgrep without shell interpolation."""
    if engine == "opengrep":
        cmd = [exe, "scan", "--config", cfg, "--json", "--quiet", "--no-git-ignore", "--timeout", "0"]
        if intrafile:
            cmd.append("--taint-intrafile")
        return [*cmd, *paths]
    return [exe, "--config", cfg, "--json", "--quiet", "--no-git-ignore", "--timeout", "0", *paths]


def _exec_sast_json(cmd: list[str], engine: str, timeout: int) -> tuple[str, int]:
    """Run one SAST invocation and return `(stdout, returncode)` with timeout safety."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        sys.stderr.write(
            f"  ({engine} timed out after {timeout}s — skipping SAST; "
            f"increase with --security-timeout or pass --no-security)\n"
        )
        return "", -1
    except OSError:
        return "", -1
    return proc.stdout, int(proc.returncode)


def _should_use_intrafile(engine: str) -> bool:
    """Return True when Opengrep intra-file cross-function taint should be enabled."""
    return engine == "opengrep" and os.environ.get("REPO_GUARD_OPENGREP_INTRAFILE", "1") != "0"


def _parse_sast_stdout(stdout: str, engine: str) -> list:
    """Parse JSON stdout emitted by Opengrep/Semgrep safely."""
    if not stdout.strip():
        return []
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        return []
    return parse_semgrep_json(data, engine=engine)


def update_sast_engine(root: Path, engine: str = "opengrep", max_age_hours: float = 24, force: bool = False) -> bool:
    """Best-effort ownership-aware upgrade for installed `opengrep` or `semgrep`."""
    if engine == "semgrep":
        return update_semgrep(root, max_age_hours=max_age_hours, force=force)
    cmd = ownership_upgrade_command(engine)
    if not cmd:
        return False
    marker = security_feeds.cache_root() / f".{engine}-update"
    if not force and _recently_updated(marker, max_age_hours):
        return False
    if not _run_first_succeeding([cmd]):
        return False
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(str(time.time()), encoding="utf-8")
    except OSError:
        return True
    return True


def run_sast_engine(
    paths,
    config: str = "auto",
    timeout: int = DEFAULT_TIMEOUT,
    auto_update: bool = False,
    root: Path | None = None,
    prefer: str | None = None,
) -> list:
    """Run Opengrep (preferred, LGPL-2.1) or Semgrep over `paths` and return SecurityFinding list."""
    engine, exe = resolve_sast_engine(prefer)
    if not engine or not exe:
        return []
    if auto_update:
        update_sast_engine(root if root is not None else Path(paths[0] if paths else "."), engine=engine)
    target_paths = [str(p) for p in (paths or ["."])]
    cfg = default_sast_config(config)
    use_intra = _should_use_intrafile(engine)
    stdout, rc = _exec_sast_json(_build_sast_cmd(engine, exe, cfg, target_paths, intrafile=use_intra), engine, timeout)
    if use_intra and rc not in (-1, 0, 1) and not stdout.strip():
        stdout, _ = _exec_sast_json(_build_sast_cmd(engine, exe, cfg, target_paths, intrafile=False), engine, timeout)
    return _parse_sast_stdout(stdout, engine)


def run_semgrep(paths, config: str = "auto", timeout: int = DEFAULT_TIMEOUT,
                auto_update: bool = False, root: Path = None) -> list:
    """Backwards-compatible alias delegating to Opengrep-first `run_sast_engine`."""
    return run_sast_engine(paths, config=config, timeout=timeout, auto_update=auto_update, root=root)


def scan(root: Path, paths=None, config: str = "auto", use_baseline: bool = True,
         auto_update: bool = False, timeout: int = DEFAULT_TIMEOUT) -> list:
    """High-level: run Opengrep/Semgrep (with configurable timeout), apply baseline suppression."""
    findings = run_semgrep(paths or [root], config=config, timeout=timeout,
                           auto_update=auto_update, root=root)
    if use_baseline:
        findings = apply_baseline(findings, load_baseline(root))
    return findings
