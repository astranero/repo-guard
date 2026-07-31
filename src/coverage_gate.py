#!/usr/bin/env python3
"""
coverage_gate — optional line-coverage measurement (SPEC §2.5).

Line coverage is the one quality signal that requires EXECUTING the project's
test suite, so it is strictly opt-in (`ai-repo check --coverage`). Running
arbitrary tests as part of a default scan would be slow and unsafe.

Complements the static test-health checks in `structure_detector` (test presence,
test/source ratio, assertion density): those answer "are there real tests?"
cheaply, this answers "do they actually reach the code?" expensively.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_MIN = 80.0
TIMEOUT = 900


def available() -> bool:
    """True if coverage.py is importable in the current interpreter."""
    try:
        import coverage  # noqa: F401
        return True
    except Exception:
        return False


def _parse_total(text: str):
    """Extract the TOTAL percentage from a `coverage report` table."""
    for line in reversed(text.strip().splitlines()):
        if line.strip().upper().startswith("TOTAL"):
            m = re.search(r'(\d+(?:\.\d+)?)%', line)
            if m:
                return float(m.group(1))
    return None


def measure(root, source_dir: str = "src", tests_dir: str = "tests",
            timeout: int = TIMEOUT) -> dict:
    """Run the suite under coverage.py and return a result dict.

    Returns {'ok': False, 'reason': ...} when coverage cannot be measured
    (coverage.py missing, no tests directory, suite failed, unparsable output) —
    never raises, and never fabricates a number.
    """
    root = Path(root)
    if not available():
        return {"ok": False, "reason": "coverage.py not installed (uv pip install coverage)"}
    tests = root / tests_dir
    if not tests.is_dir():
        return {"ok": False, "reason": f"no {tests_dir}/ directory to run"}

    src = root / source_dir
    source_arg = f"--source={source_dir}" if src.is_dir() else "--source=."
    data_file = Path(tempfile.mkdtemp()) / ".coverage"
    env_run = [sys.executable, "-m", "coverage", "run", source_arg,
               f"--data-file={data_file}", "-m", "pytest", tests_dir, "-q"]
    try:
        run = subprocess.run(env_run, cwd=root, capture_output=True, text=True,
                             timeout=timeout)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"ok": False, "reason": f"test run failed: {type(exc).__name__}"}

    suite_passed = run.returncode == 0
    try:
        rep = subprocess.run([sys.executable, "-m", "coverage", "report",
                              f"--data-file={data_file}"],
                             cwd=root, capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"ok": False, "reason": f"coverage report failed: {type(exc).__name__}"}

    total = _parse_total(rep.stdout)
    if total is None:
        return {"ok": False, "reason": "could not parse coverage output",
                "suite_passed": suite_passed}
    return {"ok": True, "percent": total, "suite_passed": suite_passed,
            "report": rep.stdout}


def check(root, cfg: dict = None) -> dict:
    """Measure coverage and compare against the configured floor."""
    tcfg = (cfg or {}).get("testing", {})
    minimum = tcfg.get("min_line_coverage", DEFAULT_MIN)
    result = measure(root,
                     source_dir=tcfg.get("source_dir", "src"),
                     tests_dir=tcfg.get("tests_dir", "tests"))
    result["minimum"] = minimum
    if result.get("ok"):
        result["passed"] = result["percent"] >= minimum
    return result
