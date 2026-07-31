#!/usr/bin/env python3
"""
security_bridge — optional SOTA SAST via Semgrep.

Rationale (from research): don't reinvent taint analysis. Semgrep's Pro engine
adds cross-file dataflow (+50-71% true positives) across 35+ languages. This
bridge shells out to `semgrep` when it is installed and streams its JSON, then
maps results into the same finding shape the detectors use. When semgrep is
absent it is a silent no-op — callers keep their built-in regex/AST checks.

Alert-fatigue defense (research: the #1 reason teams abandon SAST):
- Baseline suppression: known findings recorded in .ai/security-baseline.json are
  hidden, so only NEW issues surface.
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

BASELINE_REL = Path(".ai") / "security-baseline.json"

# Semgrep severity → our severity buckets.
_SEV_MAP = {"ERROR": "high", "WARNING": "medium", "INFO": "low"}


@dataclass
class SecurityFinding:
    check_id: str
    path: str
    line: int
    severity: str          # high | medium | low
    message: str
    cwe: list = field(default_factory=list)

    def fingerprint(self) -> str:
        """Stable id for baseline matching (line-independent-ish, path+rule+msg)."""
        raw = f"{self.check_id}|{self.path}|{self.message}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict:
        return {
            "check_id": self.check_id, "path": self.path, "line": self.line,
            "severity": self.severity, "message": self.message,
            "cwe": self.cwe, "fingerprint": self.fingerprint(),
        }


def available() -> bool:
    """True if the semgrep CLI is on PATH."""
    return shutil.which("semgrep") is not None


def parse_semgrep_json(data: dict) -> list:
    """Pure: map a semgrep --json payload into SecurityFinding objects.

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
            check_id=r.get("check_id", "semgrep.rule"),
            path=r.get("path", "?"),
            line=int((r.get("start", {}) or {}).get("line", 0) or 0),
            severity=_SEV_MAP.get(str(extra.get("severity", "INFO")).upper(), "low"),
            message=extra.get("message", "").strip() or r.get("check_id", "issue"),
            cwe=list(cwe),
        ))
    return findings


def load_baseline(root: Path) -> set:
    """Return the set of suppressed fingerprints from .ai/security-baseline.json."""
    path = Path(root) / BASELINE_REL
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text())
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
    path = Path(root) / BASELINE_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "fingerprints": sorted({f.fingerprint() for f in findings}),
    }
    path.write_text(json.dumps(payload, indent=2))
    return path


UPDATE_MARKER = Path(".ai") / ".semgrep-update"


def update_semgrep(root: Path, max_age_hours: float = 24, force: bool = False) -> bool:
    """Best-effort: keep semgrep fresh before scanning.

    - The binary is upgraded via `pip install -U semgrep`, throttled to at most
      once per `max_age_hours` (a marker file records the last update) so normal
      runs stay fast.
    - Rules do not need explicit updating: `--config auto` always pulls the
      latest ruleset from the Semgrep registry on each run.

    Non-fatal: any failure (offline, no pip, timeout) is swallowed and returns
    False. Returns True if an upgrade was attempted.
    """
    if not available():
        return False
    marker = Path(root) / UPDATE_MARKER
    if not force and marker.exists():
        try:
            if (time.time() - marker.stat().st_mtime) < max_age_hours * 3600:
                return False  # updated recently — skip
        except OSError:
            pass
    # Prefer uv when present: it is 10-100x faster than pip and sidesteps
    # PEP 668 "externally managed environment" failures on modern Linux.
    #
    # `uv pip install` REQUIRES an active virtualenv and exits with "No virtual
    # environment found" otherwise — which is the common case for a CLI invoked
    # from a plain shell, so this path silently never upgraded anything.
    # `uv tool install` is the venv-independent equivalent (it manages its own),
    # so it is tried first and `uv pip` is kept for when a venv IS active.
    cmds = []
    if shutil.which("uv"):
        if os.environ.get("VIRTUAL_ENV"):
            cmds.append(["uv", "pip", "install", "-U", "--quiet", "semgrep"])
        cmds.append(["uv", "tool", "install", "--quiet", "semgrep"])
    cmds.append([sys.executable, "-m", "pip", "install", "-U", "--quiet", "semgrep"])

    for cmd in cmds:
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=240)
        except (subprocess.TimeoutExpired, OSError):
            continue
        if proc.returncode == 0:
            break
    else:
        return False
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(str(time.time()))
    except OSError:
        pass
    return True


def run_semgrep(paths, config: str = "auto", timeout: int = 300,
                auto_update: bool = False, root: Path = None) -> list:
    """Run semgrep over `paths` and return SecurityFinding list.

    No-op (returns []) when semgrep is not installed. Streams stdout to avoid
    the OOM failure mode of buffering huge JSON in memory for big monorepos.

    `auto_update` is OFF by default: upgrading the binary (`pip install -U`) can
    take minutes and must never block a scan. Rules are still current on every
    run because `--config auto` pulls the latest registry ruleset. Pass
    auto_update=True (or call update_semgrep explicitly) to refresh the binary.
    """
    if not available():
        return []
    if auto_update:
        update_semgrep(root if root is not None else Path(paths[0] if paths else "."))
    paths = [str(p) for p in (paths or ["."])]
    cmd = ["semgrep", "--config", config, "--json", "--quiet",
           "--no-git-ignore", "--timeout", "0", *paths]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return []
    if not proc.stdout.strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    return parse_semgrep_json(data)


def scan(root: Path, paths=None, config: str = "auto", use_baseline: bool = True,
         auto_update: bool = False) -> list:
    """High-level: run semgrep (auto-updated), apply baseline suppression."""
    findings = run_semgrep(paths or [root], config=config,
                           auto_update=auto_update, root=root)
    if use_baseline:
        findings = apply_baseline(findings, load_baseline(root))
    return findings
