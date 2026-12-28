#!/usr/bin/env python3
"""Antigravity lifecycle hook adapter for repo-guard.

Implements strict Antigravity protojson camelCase contracts across `auto`, `engine`,
and `standalone` modes (`REPO_GUARD_HOOK_MODE`, default `auto`):
  - pre-tool:       blocks slopsquatting installs, leaked secrets, git template tampering,
                    cred exfil (plus rm/curl|sh in standalone mode)
  - post-tool:      tracks edited source files, runs LibCST/Tree-sitter SAST + Unicode + JIT
                    hints, and clears dirty state on repo-guard or agent-os verify runs
  - pre-invocation: injects one-shot HIGH security alerts, JIT hints, and 24h freshness notices
  - stop:           yields `{}` in engine mode; prompts once in standalone mode
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

_CODE_EXTS = frozenset(
    ".py .ts .tsx .js .jsx .mjs .cjs .go .rs .java .kt .rb .php .c .cpp .h .hpp .cs .swift .sh .tf .hcl .sql".split()
)
_CODE_FILENAMES = frozenset({"Dockerfile", "Containerfile"})
_PROJECT_MARKERS = (".git", "pyproject.toml", "package.json", "Cargo.toml", "go.mod")
_VERIFY_SUBCOMMANDS = frozenset(
    "check quality drift arch iac ai-appsec polyglot-taint malware value-stream ai-guard sbom".split()
)
_VERIFY_MCP_TOOLS = frozenset(
    "rg_analyze_project rg_check_diff rg_fix_plan repo_guard_apply_and_verify rg_arch_health rg_value_stream".split()
)
_WRITE_TOOL_NAMES = frozenset(
    "write_file write_to_file edit_file replace_file_content multi_replace_file_content".split()
)
_MCP_TOOL_NAMES = frozenset({"call_mcp_tool", "mcp_tool"})
_RG_CLI_RE = re.compile(r"\b(?:repo-guard|ai-repo)\s+([a-z][a-z0-9-]*)")
_AOS_VERIFY_RE = re.compile(
    r"(?:\bagent[-_]os\s+verify\b|\bpython3?\s+-m\s+agent_os(?:\.cli\s+verify|\.verify_harness)\b|\bverify_harness\.py\b)"
)
_FIXTURE_DIRS = frozenset({"tests", "test", "benchmark", "benchmarks", "fixtures", "testdata", "__tests__"})
_SAFE_ID_RE = re.compile(r"[^a-zA-Z0-9._-]+")
_FRESHNESS_STALE_SECONDS = 7 * 24 * 3600
_FRESHNESS_NOTICE_COOLDOWN = 24 * 3600


def _is_exec_file(path: Path) -> bool:
    """Return True when `path` is an existing executable file."""
    return path.is_file() and os.access(path, os.X_OK)


def _python_from_shebang(script: Path) -> Path | None:
    """Extract an executable Python path from a console-script shebang, or None."""
    if not script.is_file():
        return None
    try:
        first = script.read_text(encoding="utf-8", errors="ignore").splitlines()[0].strip()
    except (OSError, IndexError):
        return None
    if not first.startswith("#!"):
        return None
    parts = first[2:].strip().split()
    if not parts or parts[0].endswith("/env") or parts[0] in ("/bin/sh", "/usr/bin/env"):
        return None
    cand = Path(parts[0])
    return cand if _is_exec_file(cand) else None


def _candidate_rg_scripts(home: Path) -> list[Path]:
    """Return candidate repo-guard console-script paths in discovery priority order."""
    found = [Path(p) for name in ("repo-guard", "ai-repo") if (p := shutil.which(name))]
    found.extend([
        home / ".local" / "bin" / "repo-guard",
        Path("/opt/homebrew/bin/repo-guard"),
        Path("/usr/local/bin/repo-guard"),
    ])
    return found


def _discover_repo_guard_python() -> Path | None:
    """Locate the Python interpreter that has `repo-guard` installed without hardcoded user paths."""
    env_py = os.environ.get("REPO_GUARD_PYTHON", "").strip()
    if env_py and _is_exec_file(Path(env_py).expanduser()):
        return Path(env_py).expanduser()
    home = Path.home()
    directs = (
        home / ".local" / "share" / "uv" / "tools" / "repo-guard" / "bin" / "python",
        home / ".local" / "pipx" / "venvs" / "repo-guard" / "bin" / "python",
    )
    for cand in directs:
        if _is_exec_file(cand):
            return cand
    for script in _candidate_rg_scripts(home):
        py = _python_from_shebang(script)
        if py is not None:
            return py
    return None


def _ensure_repo_guard_runtime(argv: list[str]) -> None:
    """Re-exec with the `repo-guard` Python runtime when invoked from a bare system `python3`."""
    if importlib.util.find_spec("agent_runtime") is not None:
        return
    if os.environ.get("_REPO_GUARD_HOOK_REEXEC") == "1":
        return
    py = _discover_repo_guard_python()
    if py is not None and py.resolve() != Path(sys.executable).resolve():
        os.environ["_REPO_GUARD_HOOK_REEXEC"] = "1"
        os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
        os.execv(str(py), [str(py), str(Path(__file__).resolve()), *argv])
    rg_bin = shutil.which("repo-guard") or shutil.which("ai-repo")
    if rg_bin and argv:
        os.environ["_REPO_GUARD_HOOK_REEXEC"] = "1"
        os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
        os.execv(rg_bin, [rg_bin, "hook", *argv, "--format", "antigravity"])


def _read_stdin_json() -> dict[str, Any]:
    """Read hook payload JSON from stdin, returning `{}` on empty or invalid input."""
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _state_file_path(payload: dict[str, Any]) -> Path:
    """Resolve per-conversation hook state path under `artifactDirectoryPath/scratch/`."""
    art_dir = str(payload.get("artifactDirectoryPath") or "").strip()
    if art_dir:
        return Path(art_dir) / "scratch" / ".repo_guard_hook_state.json"
    conv_id = _SAFE_ID_RE.sub("_", str(payload.get("conversationId") or "default"))[:80]
    return Path(tempfile.gettempdir()) / "repo_guard_agy_hooks" / f"{conv_id}.json"


def _load_state(path: Path) -> dict[str, Any]:
    """Load persisted per-conversation hook state, returning defaults if absent."""
    default: dict[str, Any] = {
        "dirty_code_files": [], "pending_blockers": [], "pending_jit_hints": [],
        "notified_jit_files": [], "last_code_edit_at": 0.0, "last_verified_at": 0.0,
    }
    if not path.is_file():
        return default
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return {**default, **loaded} if isinstance(loaded, dict) else default
    except (OSError, json.JSONDecodeError):
        return default


def _save_state(path: Path, state: dict[str, Any]) -> None:
    """Atomically persist hook state JSON without raising on permission errors."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        return


def _extract_tool_call(payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Return lowercased `(tool_name, args_dict)` from an Antigravity hook payload."""
    tc = payload.get("toolCall")
    if not isinstance(tc, dict):
        return "", {}
    name = str(tc.get("name") or "").strip().lower()
    args = tc.get("args")
    return name, (args if isinstance(args, dict) else {})


def _extract_edited_path(args: dict[str, Any]) -> str:
    """Extract target file path from write/edit tool arguments."""
    for key in ("Path", "TargetFile", "AbsolutePath", "path", "file_path"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _is_under_ignored_root(resolved: Path) -> bool:
    """Return True if path lives in Antigravity artifacts, global config, or temp dirs."""
    posix = resolved.as_posix()
    home_gemini = (Path.home() / ".gemini").resolve().as_posix()
    tmp_root = Path(tempfile.gettempdir()).resolve().as_posix()
    if posix.startswith(home_gemini + "/") or posix.startswith(tmp_root + "/"):
        return True
    return posix.startswith("/tmp/") or posix.startswith("/private/tmp/")


def _find_project_root(target: Path, workspaces: list[str]) -> Path | None:
    """Return enclosing git/manifest repository root or matching workspace path, else None."""
    home = Path.home().resolve()
    cur = target.parent
    for _ in range(8):
        if cur == home or cur == cur.parent:
            break
        if any((cur / marker).exists() for marker in _PROJECT_MARKERS):
            return cur
        cur = cur.parent
    for ws in workspaces:
        try:
            ws_path = Path(ws).resolve()
            if target.is_relative_to(ws_path):
                return ws_path
        except (OSError, ValueError):
            continue
    return None


def _resolve_candidate_path(raw_path: str, payload: dict[str, Any]) -> Path | None:
    """Resolve `raw_path` relative to hook `cwd`, returning None on invalid or missing file."""
    if not raw_path:
        return None
    target = Path(raw_path)
    if not target.is_absolute():
        cwd = str(payload.get("cwd") or "").strip()
        if not cwd:
            return None
        target = Path(cwd) / target
    try:
        resolved = target.resolve()
    except OSError:
        return None
    return resolved if resolved.is_file() else None


def _is_project_code_file(raw_path: str, payload: dict[str, Any]) -> Path | None:
    """Return resolved Path when `raw_path` is a tracked project source file, else None."""
    resolved = _resolve_candidate_path(raw_path, payload)
    if resolved is None or _is_under_ignored_root(resolved):
        return None
    if resolved.suffix.lower() not in _CODE_EXTS and resolved.name not in _CODE_FILENAMES:
        return None
    workspaces = [str(w) for w in (payload.get("workspacePaths") or []) if w]
    return resolved if _find_project_root(resolved, workspaces) is not None else None


def _is_test_or_fixture(path: Path) -> bool:
    """Return True for test or benchmark fixture files that may intentionally hold payloads."""
    if {p.lower() for p in path.parts} & _FIXTURE_DIRS:
        return True
    name = path.name.lower()
    return name.startswith("test_") or name.endswith("_test.py") or ".test." in name or ".spec." in name


def _to_blocker_record(target: Path, finding: dict[str, Any]) -> dict[str, Any]:
    """Normalize a high-severity finding dict into a compact hook alert record."""
    tag = finding.get("cwe") or finding.get("rule_id") or finding.get("category") or "security"
    return {
        "file": str(target), "line": int(finding.get("line") or 0), "tag": str(tag),
        "message": str(finding.get("message") or ""), "remediation": str(finding.get("remediation") or ""),
    }


def _scan_file_high_blockers(target: Path) -> list[dict[str, Any]]:
    """Run fast single-file security, secret, and Unicode threat scan returning HIGH blockers."""
    import ai_guard
    import security_rules
    import slop_detector as sd

    detector = sd.PythonSlopDetector(target.parent, {}) if target.suffix.lower() == ".py" else sd.UniversalSlopDetector(target.parent)
    findings = [f.to_dict() for f in detector.analyze_files([target]).findings]
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    if text:
        findings.extend(ai_guard.scan_unicode_threats(text, target.name))
    enriched = [security_rules.enrich_finding(f) for f in findings]
    return [
        _to_blocker_record(target, f) for f in enriched
        if f.get("severity") == "high" and f.get("category") in ("security", "ai_guard", "supply_chain")
    ][:5]


def _is_repo_guard_verification(tool_name: str, args: dict[str, Any]) -> bool:
    """Return True if the completed tool call executed repo-guard or agent-os verify."""
    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        if _AOS_VERIFY_RE.search(cmd):
            return True
        return any(match.group(1) in _VERIFY_SUBCOMMANDS for match in _RG_CLI_RE.finditer(cmd))
    if tool_name in _MCP_TOOL_NAMES:
        server = str(args.get("ServerName") or args.get("server_name") or "").strip().lower()
        tname = str(args.get("ToolName") or args.get("tool_name") or "").strip()
        return server == "repo-guard" and tname in _VERIFY_MCP_TOOLS
    return False


def _resolve_payload_root(payload: dict[str, Any]) -> Path | None:
    """Resolve the active repository/workspace directory from hook payload fields."""
    candidates = [str(payload.get("cwd") or "").strip()]
    candidates.extend(str(w).strip() for w in (payload.get("workspacePaths") or []) if w)
    for raw in candidates:
        if not raw:
            continue
        cand = Path(raw)
        if cand.exists():
            return cand.resolve() if cand.is_dir() else cand.resolve().parent
    return None


def _effective_hook_mode(payload: dict[str, Any], *, mode: str | None = None) -> str:
    """Resolve `engine` vs `standalone` mode for Antigravity hooks (zero subprocess)."""
    import agent_runtime

    return agent_runtime.resolve_hook_mode(
        mode, root=_resolve_payload_root(payload), harness="antigravity", home=Path.home(),
    )


def _build_pre_tool_input(tool_name: str, args: dict[str, Any], root: Path) -> dict[str, str]:
    """Normalize Antigravity PreToolUse arguments into `agent_runtime.evaluate_pre_tool` input."""
    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        return {"command": cmd} if cmd.strip() else {}
    if tool_name not in _WRITE_TOOL_NAMES:
        return {}
    fpath = _extract_edited_path(args)
    if not fpath:
        return {}
    resolved = Path(fpath) if Path(fpath).is_absolute() else (root / fpath)
    return {} if _is_under_ignored_root(resolved.resolve()) else {"file_path": fpath}


def handle_pre_tool(payload: dict[str, Any], *, mode: str | None = None) -> dict[str, Any]:
    """Evaluate `PreToolUse` in `engine` or `standalone` mode and return allow/deny JSON."""
    import agent_runtime
    import config as _cfg

    tool_name, args = _extract_tool_call(payload)
    root = _resolve_payload_root(payload) or Path(str(payload.get("cwd") or "."))
    tool_input = _build_pre_tool_input(tool_name, args, root)
    if not tool_input:
        return {"decision": "allow"}
    eff_mode = _effective_hook_mode(payload, mode=mode)
    rc, err_msg, _out = agent_runtime.evaluate_pre_tool(
        {"tool_input": tool_input}, root, _cfg.load(root), mode=eff_mode,
    )
    return {"decision": "deny", "reason": err_msg} if (rc != 0 and err_msg) else {"decision": "allow"}


def _touched_rel_paths(dirty_files: Any, proj_root: Path) -> set[str]:
    """Return POSIX relative paths under `proj_root` for recorded dirty code files."""
    touched: set[str] = set()
    for dirty_str in dirty_files or ():
        try:
            touched.add(Path(dirty_str).resolve().relative_to(proj_root).as_posix())
        except (ValueError, OSError):
            continue
    return touched


def _collect_jit_hints_for_edit(
    resolved: Path, payload: dict[str, Any], state: dict[str, Any],
) -> list[str]:
    """Collect deduplicated layer-boundary and change-coupling JIT hints for `resolved`."""
    import agent_runtime
    import config as _cfg

    workspaces = [str(w) for w in (payload.get("workspacePaths") or ()) if w]
    proj_root = _find_project_root(resolved, workspaces) or resolved.parent
    touched_rels = _touched_rel_paths(state.get("dirty_code_files"), proj_root)
    raw_hints = agent_runtime.collect_jit_context_hints(
        resolved, proj_root, _cfg.load(proj_root), touched_files=touched_rels,
    )
    notified: list[str] = list(state.get("notified_jit_files") or ())
    file_str = str(resolved)
    if file_str in notified:
        return [h for h in raw_hints if h.startswith("JIT layer boundary:")]
    if raw_hints:
        notified.append(file_str)
        state["notified_jit_files"] = notified[-100:]
    return raw_hints


def handle_post_tool(payload: dict[str, Any]) -> dict[str, Any]:
    """Track edited code files, detect immediate HIGH blockers, collect JIT hints, and record checks."""
    if payload.get("error"):
        return {}
    tool_name, args = _extract_tool_call(payload)
    state_path = _state_file_path(payload)

    if _is_repo_guard_verification(tool_name, args):
        state = _load_state(state_path)
        state["dirty_code_files"] = []
        state["pending_blockers"] = []
        state["pending_jit_hints"] = []
        state["last_verified_at"] = time.time()
        _save_state(state_path, state)
        return {}

    if tool_name not in _WRITE_TOOL_NAMES:
        return {}
    resolved = _is_project_code_file(_extract_edited_path(args), payload)
    if resolved is None:
        return {}

    state = _load_state(state_path)
    dirty: list[str] = list(state.get("dirty_code_files") or [])
    file_str = str(resolved)
    if file_str not in dirty:
        dirty.append(file_str)
    state["dirty_code_files"] = dirty[-50:]
    state["last_code_edit_at"] = time.time()

    if not _is_test_or_fixture(resolved):
        blockers = _scan_file_high_blockers(resolved)
        if blockers:
            state["pending_blockers"] = (list(state.get("pending_blockers") or []) + blockers)[-10:]
        jit_hints = _collect_jit_hints_for_edit(resolved, payload, state)
        if jit_hints:
            merged = list(dict.fromkeys(list(state.get("pending_jit_hints") or []) + jit_hints))
            state["pending_jit_hints"] = merged[-6:]

    _save_state(state_path, state)
    return {}


def _stale_days(raw_ts: Any, now: float) -> int | None:
    """Return age in whole days when ISO timestamp `raw_ts` exceeds freshness SLA, else None."""
    if not isinstance(raw_ts, str) or not raw_ts.strip():
        return None
    try:
        dt = datetime.datetime.fromisoformat(raw_ts.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    ts = (dt if dt.tzinfo is not None else dt.replace(tzinfo=datetime.timezone.utc)).timestamp()
    return int((now - ts) // 86400) if (now - ts) > _FRESHNESS_STALE_SECONDS else None


def _freshness_stale_reason(data: dict[str, Any], now: float) -> str:
    """Return a concise staleness/error reason from `update-state.json`, or empty string."""
    last_status = str(data.get("last_status") or "")
    if last_status in ("error", "failed"):
        return f"last scheduled security update status is '{last_status}'"
    run_days = _stale_days(data.get("last_run_at"), now)
    if run_days is not None:
        return f"security feeds were last updated {run_days}d ago"
    feeds = data.get("feeds") if isinstance(data.get("feeds"), dict) else {}
    for name, info in feeds.items():
        age = _stale_days(info.get("updated_at"), now) if isinstance(info, dict) else None
        if age is not None:
            return f"security feed '{name}' is {age}d old"
    return ""


def _check_security_freshness_notice() -> str | None:
    """Return a rate-limited (1/24h), zero-network notice if `update-state.json` is stale or failed."""
    override = os.environ.get("REPO_GUARD_CACHE_DIR", "").strip()
    cache_dir = Path(override).expanduser().resolve() if override else (Path.home() / ".cache" / "repo-guard")
    state_file = cache_dir / "update-state.json"
    if not state_file.is_file():
        return None
    now = time.time()
    marker = cache_dir / ".freshness-notice-at"
    try:
        if marker.is_file() and (now - marker.stat().st_mtime) < _FRESHNESS_NOTICE_COOLDOWN:
            return None
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    reason = _freshness_stale_reason(data, now) if isinstance(data, dict) else ""
    if not reason:
        return None
    try:
        marker.write_text(str(now), encoding="utf-8")
    except OSError:
        return None
    return f"Security freshness advisory: {reason}. Run `repo-guard update` to refresh threat-intel feeds and scanners."


def _format_blocker_section(blockers: list[dict[str, Any]]) -> str:
    """Format pending HIGH-severity security findings as an injectable alert section."""
    lines = [
        f"[repo-guard in-loop security alert] {len(blockers)} HIGH security finding(s) introduced in recent edit(s):"
    ]
    for b in blockers[:5]:
        fname = Path(str(b.get("file") or "")).name
        lines.append(
            f"  - {fname}:L{b.get('line', 0)} [{b.get('tag', 'security')}]: "
            f"{b.get('message', '')} | Fix: {b.get('remediation', '')}"
        )
    lines.append("Fix these blockers and re-verify with repo-guard before finishing.")
    return "\n".join(lines)


def _build_pre_invocation_sections(
    blockers: list[dict[str, Any]], jit_hints: list[str], freshness_notice: str | None,
) -> list[str]:
    """Assemble injectable pre-invocation alert sections."""
    sections: list[str] = []
    if blockers:
        sections.append(_format_blocker_section(blockers))
    if jit_hints:
        sections.append("\n".join(["[repo-guard JIT context]"] + [f"  - {hint}" for hint in jit_hints[:6]]))
    if freshness_notice:
        sections.append(f"[repo-guard security freshness]\n  - {freshness_notice}")
    return sections


def handle_pre_invocation(payload: dict[str, Any]) -> dict[str, Any]:
    """Inject pending one-shot HIGH security alerts, JIT hints, and rate-limited freshness notices."""
    state_path = _state_file_path(payload)
    state = _load_state(state_path) if state_path.is_file() else {}
    blockers = list(state.get("pending_blockers") or [])
    jit_hints = list(state.get("pending_jit_hints") or [])
    freshness_notice = _check_security_freshness_notice()
    sections = _build_pre_invocation_sections(blockers, jit_hints, freshness_notice)
    if not sections:
        return {}
    if blockers or jit_hints:
        state["pending_blockers"] = []
        state["pending_jit_hints"] = []
        _save_state(state_path, state)
    return {"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(sections)}}], "terminationBehavior": ""}


def handle_stop(payload: dict[str, Any], *, mode: str | None = None) -> dict[str, Any]:
    """Yield `{}` in engine mode; prompt once in standalone mode when dirty code is unverified."""
    if (
        _effective_hook_mode(payload, mode=mode) == "engine"
        or payload.get("terminationReason") != "NO_TOOL_CALL"
        or payload.get("continuationActive")
        or payload.get("fullyIdle") is False
    ):
        return {}
    state_path = _state_file_path(payload)
    state = _load_state(state_path) if state_path.is_file() else {}
    dirty = list(state.get("dirty_code_files") or [])
    if not dirty:
        return {}

    state["dirty_code_files"] = []
    _save_state(state_path, state)
    preview = ", ".join(Path(p).name for p in dirty[:5])
    extra = f" (+{len(dirty) - 5} more)" if len(dirty) > 5 else ""
    return {
        "decision": "continue",
        "reason": (
            f"repo-guard verification gate: you modified project code ({preview}{extra}) "
            "without running repo-guard after the final edit. Run `repo-guard check` "
            "(or MCP `rg_check_diff` / `rg_fix_plan`), fix any new CRITICAL/HIGH blockers, "
            "and include the repo-guard verification summary and any remaining Fix Plan items "
            "before concluding."
        ),
    }


def _parse_cli_args(args: list[str]) -> tuple[str, str | None]:
    """Parse `<phase>` and optional `--mode <val>` from hook CLI arguments."""
    phase = args[0] if args else ""
    mode: str | None = None
    for idx, tok in enumerate(args[1:], start=1):
        if tok == "--mode" and idx + 1 < len(args):
            mode = args[idx + 1]
        elif tok.startswith("--mode="):
            mode = tok.split("=", 1)[1]
    return phase, mode


def main(argv: list[str] | None = None) -> int:
    """Dispatch Antigravity lifecycle hook phase and emit strict protojson stdout."""
    args = list(sys.argv[1:] if argv is None else argv)
    _ensure_repo_guard_runtime(args)
    phase, mode = _parse_cli_args(args)
    payload = _read_stdin_json()
    handlers = {
        "pre-tool": lambda p: handle_pre_tool(p, mode=mode),
        "post-tool": handle_post_tool,
        "pre-invocation": handle_pre_invocation,
        "stop": lambda p: handle_stop(p, mode=mode),
    }
    fn = handlers.get(phase)
    if fn is None:
        sys.stdout.write("{}\n")
        return 0
    try:
        result = fn(payload)
    except Exception:
        result = {"decision": "allow"} if phase == "pre-tool" else {}
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
