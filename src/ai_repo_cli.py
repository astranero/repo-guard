#!/usr/bin/env python3
"""
ai_repo_cli — Python console entry point for `ai-repo`.

Makes the analysis commands installable and runnable anywhere via
`uv tool install ai-repo` / `pipx install ai-repo`, dispatching to the detector
modules (which install as top-level modules). Scaffolding commands that live in
the shell CLI (new/init/ci/sync/health) are delegated to the bundled
`ai-repo.sh` when running from a source checkout.

This is a thin launcher, not a reimplementation — the shell script remains the
full-featured dev CLI.
"""
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

# Commands implemented by Python detector modules (installable everywhere).
# `quality` is the current name for what used to be `slop`; `slop` stays as an alias.
MODULE_CMDS = {
    "taste": "taste_extractor",
    "quality": "slop_detector",
    "slop": "slop_detector",   # deprecated alias
    "drift": "drift_detector",
}
# Commands that only the shell CLI provides (scaffolding / orchestration).
SHELL_CMDS = {"new", "init", "ci", "sync", "health"}

USAGE = """ai-repo — AI-friendly coding toolkit

Analysis (works installed):
  ai-repo check   [path]                    ALL checks at once (quality+security+drift) — for AI
  ai-repo quality [path] [--no-security]    Code quality + Semgrep SAST (security on by default)
  ai-repo drift   [path] [--json ...]       Structural drift + duplicate-code detection
  ai-repo taste   [path] [--format ...]     Extract conventions
  ai-repo reflect [path]                    Condensed quality + drift for AI loops

Scaffolding (source checkout / shell CLI):
  ai-repo new | init | ci | sync | health

`quality` reports a 0-100 Code Health score (higher = better). Security (Semgrep)
runs by default; use --no-security to skip. Run `ai-repo <cmd> --help` for options.
"""


def _normalize(args):
    """Translate shell-style `--dir PATH` into the positional `path` the
    detector modules expect. Returns (path_or_None, remaining_args)."""
    out, path = [], None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--dir" and i + 1 < len(args):
            path = args[i + 1]
            i += 2
            continue
        out.append(a)
        i += 1
    return path, out


def _run_module(module: str, args) -> int:
    path, rest = _normalize(args)
    argv = [module]
    # First non-flag token is treated as the path; otherwise default to '.'.
    if path is not None:
        argv.append(path)
    elif not rest or rest[0].startswith("-"):
        argv.append(".")
    argv.extend(rest)
    sys.argv = argv
    try:
        runpy.run_module(module, run_name="__main__")
        return 0
    except SystemExit as e:  # argparse / detector exit codes
        return int(e.code) if isinstance(e.code, int) else (0 if e.code is None else 1)


def _run_module_json(module: str, args) -> dict:
    """Run a detector module via `-m` and return its parsed --json output."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parent) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        proc = subprocess.run([sys.executable, "-m", module, *args, "--json"],
                              capture_output=True, text=True, env=env, timeout=600)
        return json.loads(proc.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return {}


def cmd_check(args) -> int:
    """Run every check at once and print one consolidated report for an AI/agent.

    quality (with Semgrep security, default-on) + drift (with duplicate-code).
    """
    path, rest = _normalize(args)
    target = path or next((a for a in args if not a.startswith("-")), ".")

    want_coverage = "--coverage" in rest
    diff_range = None
    if "--diff" in rest:
        i = rest.index("--diff")
        if i + 1 >= len(rest):
            sys.stderr.write("Error: --diff requires a git range, e.g. --diff HEAD~1..HEAD\n")
            return 2
        diff_range = rest[i + 1]

    tpath = Path(target)
    if not tpath.exists():
        sys.stderr.write(f"Error: path does not exist: {target}\n")
        return 2
    if not tpath.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return 2

    scope = ["--diff", diff_range] if diff_range else []
    quality = _run_module_json("slop_detector", [target, *scope])
    drift = _run_module_json("drift_detector", [target, *scope])
    # Structure is repo-level; diff scoping does not apply to it.
    structure = _run_module_json("structure_detector", [target])

    # Distinguish "empty project" (no source at all) from a real result.
    no_source = (isinstance(quality, dict) and quality.get("files_analyzed") == []
                 and isinstance(drift, dict) and drift.get("files_analyzed") == [])

    findings = []
    for src, rep in (("quality", quality), ("drift", drift), ("structure", structure)):
        for f in rep.get("findings", []):
            findings.append({**f, "_from": src})

    # SPEC §2.6 SCA: known-vulnerable dependencies. Network-optional; skipped in
    # diff mode (manifests are repo-level) and with --no-sca.
    sca_note = None
    if not diff_range and "--no-sca" not in rest:
        import sca as _sca
        dep = _sca.scan(tpath)
        if dep["error"]:
            sca_note = f"dependency scan skipped ({dep['error']})"
        elif dep["manifests"]:
            for v in dep["vulnerable"]:
                findings.append({
                    "severity": v["severity"], "category": "dependency",
                    "message": (f"Vulnerable dependency {v['name']} {v['version']} "
                                f"({v['ecosystem']}): {v['count']} known advisory(ies) "
                                f"— {', '.join(v['ids'][:2])}"),
                    "file": dep["manifests"][0], "line": 0, "confidence": 0.95,
                    "_from": "sca",
                })
            bits = [f"{dep['dependencies']} deps checked"]
            if dep["unpinned"]:
                bits.append(f"{len(dep['unpinned'])} unpinned (not checkable)")
            if dep["truncated"]:
                bits.append("truncated at scan cap")
            sca_note = ", ".join(bits)

    # SPEC §4: gate on NEW debt only — suppress anything in the baseline.
    import baseline as _baseline
    suppressed = _baseline.load(tpath)
    if suppressed:
        before = len(findings)
        findings = _baseline.apply(findings, suppressed)
        baselined = before - len(findings)
    else:
        baselined = 0

    # Group by (severity, category) so an agent sees the worst first.
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    findings.sort(key=lambda f: (order.get(f.get("severity"), 9), f.get("category", "")))

    def _fmt(rep):
        # Distinguish a crash/unavailable ({}) from "nothing to analyze".
        if not rep:
            return "error", None
        if not rep.get("files_analyzed") and "score" in rep and rep.get("metadata", {}).get("total_findings", 0) == 0:
            # detectors that scan files: empty file list → not applicable
            if rep.get("files_analyzed") == []:
                return "n/a", None
        s = rep.get("score")
        return (f"{s:.0f}" if isinstance(s, (int, float)) else "error"), (s if isinstance(s, (int, float)) else None)

    q_disp, q_num = _fmt(quality)
    d_disp, d_num = _fmt(drift)
    s_disp, s_num = _fmt(structure)
    print("=== ai-repo check (all checks) ===")
    print(f"Code Health  — quality: {q_disp}/100   drift: {d_disp}/100   structure: {s_disp}/100")

    # SPEC §3: system-level aggregates (estimates — see metrics.py docstring).
    # Skipped entirely under --diff: MI/TDR are whole-project measures and cannot
    # be meaningfully scoped to a changed-file subset, and diff mode exists to
    # gate NEW debt only.
    import config as _cfg
    import metrics as _metrics
    cfg = _cfg.load(tpath)
    mcfg = cfg.get("metrics", {})
    mi_fail = tdr_fail = False
    agg = {} if diff_range else _metrics.project_metrics(tpath, findings, cfg)
    if agg:
        mi = agg["maintainability_index"]
        tdr = agg["technical_debt"]
        mi_min = mcfg.get("min_maintainability_index", 10)
        tdr_max = mcfg.get("max_debt_ratio_percent", 10)
        # Too small to be statistically meaningful → report, never gate.
        gateable = agg["code_lines"] >= mcfg.get("min_code_lines_for_gate", 200)
        mi_fail = gateable and mi < mi_min
        tdr_fail = gateable and tdr["ratio_percent"] > tdr_max
        print(f"Maintainability — MI: {mi}/100 ({agg['mi_band']}"
              f"{', BELOW ' + str(mi_min) if mi_fail else ''})   "
              f"Debt ratio: {tdr['ratio_percent']}% (rating {tdr['rating']}"
              f"{', ABOVE ' + str(tdr_max) + '%' if tdr_fail else ''})")
        if not gateable:
            print(f"               (advisory only — {agg['code_lines']} code lines is "
                  f"below the {mcfg.get('min_code_lines_for_gate', 200)}-line "
                  f"threshold for gating)")
        elif agg.get("worst_file"):
            print(f"               worst file: {agg['worst_file']} (MI {agg['worst_file_mi']})")

    # SPEC §2.5 line coverage — opt-in, because it executes the test suite.
    cov_fail = False
    if want_coverage:
        import coverage_gate
        cov = coverage_gate.check(tpath, cfg)
        if cov.get("ok"):
            cov_fail = not cov["passed"]
            note = "" if cov["passed"] else f", BELOW {cov['minimum']}%"
            print(f"Line coverage  — {cov['percent']:.1f}%{note}")
            if not cov.get("suite_passed"):
                print("               ⚠ test suite reported failures — coverage may be partial")
        else:
            print(f"Line coverage  — not measured ({cov.get('reason')})")
    errored = [n for n, r in (("quality", quality), ("drift", drift), ("structure", structure)) if not r]
    if errored:
        print(f"⚠ could not run: {', '.join(errored)} (see stderr — e.g. no analyzable files, or a crash)")
    if no_source:
        print("⚠ No source code found — only structure/testing checks apply "
              "(add code, or this may be the wrong directory).")
    _skipped = (drift or {}).get("metadata", {}).get("skipped", {})
    if _skipped.get("total"):
        bits = ", ".join(f"{k}: {v}" for k, v in _skipped.get("by_reason", {}).items())
        print(f"Not analyzed : {_skipped['total']} file(s) — {bits}")
    if sca_note:
        print(f"Dependencies : {sca_note}")
    if diff_range:
        print(f"Scope        : changed files in {diff_range}")
    if baselined:
        print(f"Baselined    : {baselined} pre-existing finding(s) suppressed "
              f"(gating on new debt only)")
    print(f"Total issues : {len(findings)}")
    if not findings:
        print("No issues found. ✅")
        return 0
    print()
    cur = None
    for f in findings:
        key = (f.get("severity"), f.get("category"))
        if key != cur:
            cur = key
            print(f"[{f.get('severity','?').upper()}] {f.get('category','?')}")
        loc = f"{f.get('file','?')}:{f.get('line',0)}" if f.get("line") else f.get("file", "?")
        print(f"  - {loc}  {f.get('message','')[:90]}")
    # Gate per SPEC §5: quality/drift scores gate; the structure score is ADVISORY
    # (AI-readiness, not maintainability) and never fails a build on its own.
    # Non-structure `high` findings — including §2.5 testing — always fail.
    if errored:
        return 1
    blocking_high = [f for f in findings
                     if f.get("severity") == "high" and f.get("category") != "structure"]
    if blocking_high or mi_fail or tdr_fail or cov_fail:
        return 1
    numeric = [x for x in (q_num, d_num) if isinstance(x, (int, float))]
    worst = min(numeric) if numeric else 100
    return 1 if worst < 70 else 0


def cmd_baseline(args) -> int:
    """Record all current findings as the accepted baseline (SPEC §4 step 1)."""
    import baseline as _baseline
    path, _ = _normalize(args)
    target = path or next((a for a in args if not a.startswith("-")), ".")
    tpath = Path(target)
    if not tpath.is_dir():
        sys.stderr.write(f"Error: not a directory: {target}\n")
        return 2

    findings = []
    for module in ("slop_detector", "drift_detector", "structure_detector"):
        rep = _run_module_json(module, [target])
        findings.extend(rep.get("findings", []))

    out = _baseline.write(tpath, findings)
    unique = len({_baseline.fingerprint(f) for f in findings})
    print(f"Baseline written: {out}")
    print(f"  {unique} finding(s) recorded — future `check` runs gate on NEW debt only.")
    print("  Review and shrink this file over time (SPEC §4 step 3).")
    return 0


def _shell_script() -> Path | None:
    """Locate ai-repo.sh in a source checkout (repo root above src/)."""
    for cand in (Path(__file__).resolve().parent.parent / "ai-repo.sh",
                 Path(__file__).resolve().parent / "ai-repo.sh"):
        if cand.exists():
            return cand
    return None


def _run_shell(cmd: str, args) -> int:
    script = _shell_script()
    if script is None:
        sys.stderr.write(
            f"'{cmd}' is provided by the shell CLI (ai-repo.sh), which isn't "
            f"bundled in this install.\nRun it from a source checkout:\n"
            f"  ./ai-repo.sh {cmd} {' '.join(args)}\n"
        )
        return 2
    return subprocess.call(["bash", str(script), cmd, *args])


def main() -> int:
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        sys.stdout.write(USAGE)
        return 0

    cmd, rest = argv[0], argv[1:]
    if cmd == "check":
        return cmd_check(rest)
    if cmd == "baseline":
        return cmd_baseline(rest)
    if cmd in MODULE_CMDS:
        return _run_module(MODULE_CMDS[cmd], rest)
    if cmd == "reflect":
        path, extra = _normalize(rest)
        target = path or (rest[0] if rest and not rest[0].startswith("-") else ".")
        rc = 0
        for label, module in (("quality", "slop_detector"), ("drift", "drift_detector")):
            print(f"=== {label} ===")
            rc |= _run_module(module, [target, "--reflect", *[a for a in extra if a != target]])
        return rc
    if cmd in SHELL_CMDS:
        return _run_shell(cmd, rest)

    sys.stderr.write(f"Unknown command: {cmd}\n\n{USAGE}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
