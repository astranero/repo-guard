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

import json
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

try:
    from repo_guard_plugin.hooks import hook_utils
except ImportError:
    _HOOKS_DIR = str(Path(__file__).resolve().parent)
    if _HOOKS_DIR not in sys.path:
        sys.path.insert(0, _HOOKS_DIR)
    import hook_utils  # type: ignore[import-not-found]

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

# Re-exported helper aliases for tests importing internals directly.
_discover_repo_guard_python = hook_utils.discover_repo_guard_python
_read_stdin_json = hook_utils.read_stdin_json
_state_file_path = hook_utils.state_file_path
_load_state = hook_utils.load_state
_save_state = hook_utils.save_state
_check_security_freshness_notice = hook_utils.check_security_freshness_notice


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
    state_path = hook_utils.state_file_path(payload)

    if _is_repo_guard_verification(tool_name, args):
        state = hook_utils.load_state(state_path)
        state["dirty_code_files"] = []
        state["pending_blockers"] = []
        state["pending_jit_hints"] = []
        state["last_verified_at"] = time.time()
        hook_utils.save_state(state_path, state)
        return {}

    if tool_name not in _WRITE_TOOL_NAMES:
        return {}
    resolved = _is_project_code_file(_extract_edited_path(args), payload)
    if resolved is None:
        return {}

    state = hook_utils.load_state(state_path)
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

    hook_utils.save_state(state_path, state)
    return {}


def handle_pre_invocation(payload: dict[str, Any]) -> dict[str, Any]:
    """Inject pending one-shot HIGH security alerts, JIT hints, and rate-limited freshness notices."""
    state_path = hook_utils.state_file_path(payload)
    state = hook_utils.load_state(state_path) if state_path.is_file() else {}
    blockers = list(state.get("pending_blockers") or [])
    jit_hints = list(state.get("pending_jit_hints") or [])
    freshness_notice = hook_utils.check_security_freshness_notice(home=Path.home())
    sections = hook_utils.build_pre_invocation_sections(blockers, jit_hints, freshness_notice)
    if not sections:
        return {}
    if blockers or jit_hints:
        state["pending_blockers"] = []
        state["pending_jit_hints"] = []
        hook_utils.save_state(state_path, state)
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
    state_path = hook_utils.state_file_path(payload)
    state = hook_utils.load_state(state_path) if state_path.is_file() else {}
    dirty = list(state.get("dirty_code_files") or [])
    if not dirty:
        return {}

    state["dirty_code_files"] = []
    hook_utils.save_state(state_path, state)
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
    hook_utils.ensure_repo_guard_runtime(Path(__file__), args)
    phase, mode = _parse_cli_args(args)
    payload = hook_utils.read_stdin_json()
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
