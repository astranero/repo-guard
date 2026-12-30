#!/usr/bin/env python3
"""Quality check script for ai-repo project. Returns non-zero exit on failure."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
for _stream in (sys.stdout, sys.stderr):
    _reconf = getattr(_stream, "reconfigure", None)
    if callable(_reconf):
        try:
            _reconf(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            continue

errors = 0


def check(name, func):
    """Run a single named verification check and record any failure."""
    global errors
    try:
        func()
        print(f"  ✅ {name}")
    except Exception as e:
        print(f"  ❌ {name}: {e}")
        errors += 1


def _run_json_detector(script: str, extra_args: list[str] | None = None) -> dict:
    """Execute a CLI detector script in JSON mode and parse stdout."""
    cmd = [sys.executable, script, ".", "--json", *(extra_args or ())]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
    if r.returncode != 0:
        raise Exception(r.stderr)
    return json.loads(r.stdout)


# 1. Syntax check
def test_syntax():
    """Verify core detector modules parse cleanly."""
    import ast
    for f in ["src/taste_extractor.py", "src/slop_detector.py", "src/drift_detector.py"]:
        with open(f, encoding="utf-8") as fh:
            ast.parse(fh.read())


# 2. Unit tests
def test_unit():
    """Run the full unittest discovery suite."""
    r = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, check=False,
    )
    if r.returncode != 0:
        raise Exception(r.stdout[-3000:] + r.stderr[-3000:])
    if "FAILED" in r.stdout or "ERROR" in r.stdout:
        raise Exception("Tests failed")
    m = re.search(r"^Ran (\d+) tests", r.stderr or r.stdout, re.MULTILINE)
    test_unit.count = int(m.group(1)) if m else 0


# 3. Self-test: taste
def test_taste():
    """Confirm taste extractor finds repository conventions."""
    r = subprocess.run(
        [sys.executable, "src/taste_extractor.py", ".", "--format", "json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False,
    )
    if r.returncode != 0:
        raise Exception(r.stderr)
    data = json.loads(r.stdout)
    assert len(data["conventions"]) >= 5, f"Expected >=5 conventions, got {len(data['conventions'])}"


# 4. Self-test: drift
def test_drift():
    """Confirm drift detector returns a valid score payload."""
    data = _run_json_detector("src/drift_detector.py")
    assert "score" in data


# 5. Self-test: slop
def test_slop():
    """Confirm slop detector returns a valid score payload."""
    data = _run_json_detector("src/slop_detector.py", ["--threshold", "0"])
    assert "score" in data


# 6. Self-test: AGENTS.md exists
def test_agents():
    """Confirm generated agent instruction files exist."""
    assert os.path.exists("AGENTS.md"), "AGENTS.md missing"
    assert os.path.islink("CLAUDE.md") or os.path.exists("CLAUDE.md"), "CLAUDE.md missing"


def _make_isolated_sample(dest: str) -> None:
    """Copy a minimal sample of repository sources into a temporary directory."""
    src_dir = os.path.join(dest, "src")
    os.makedirs(src_dir, exist_ok=True)
    for fname in ("taste_extractor.py", "slop_models.py", "state_paths.py"):
        shutil.copy2(os.path.join(ROOT, "src", fname), os.path.join(src_dir, fname))


# 7. Feedback loop
def test_feedback():
    """Confirm taste feedback recording works without dirtying the repo."""
    taste_script = os.path.join(ROOT, "src", "taste_extractor.py")
    with tempfile.TemporaryDirectory(prefix="rg-qc-fb-") as tmp:
        _make_isolated_sample(tmp)
        r = subprocess.run(
            [sys.executable, taste_script, tmp, "--feedback", "accept naming:test"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False,
        )
        assert r.returncode == 0, f"Feedback failed: {r.stderr}"
        assert "Feedback recorded" in r.stderr
        assert os.path.isfile(os.path.join(tmp, ".repo-guard", "feedback-log.json"))


# 8. All output formats
def test_formats():
    """Confirm all taste output formats render without dirtying tracked repo files."""
    taste_script = os.path.join(ROOT, "src", "taste_extractor.py")
    with tempfile.TemporaryDirectory(prefix="rg-qc-fmt-") as tmp:
        _make_isolated_sample(tmp)
        for fmt in ["taste", "claude", "cursor", "agents", "skills", "conventions", "json"]:
            r = subprocess.run(
                [sys.executable, taste_script, tmp, "--format", fmt],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False,
            )
            assert r.returncode == 0, f"Format {fmt} failed: {r.stderr}"


# 9. Drift detector on self
def test_drift_self():
    """Confirm self drift score meets minimum threshold."""
    data = _run_json_detector("src/drift_detector.py")
    assert data["score"] >= 70, f"Drift score {data['score']} < 70"


# 10. File presence
def test_files():
    """Confirm required repository files are present."""
    required = ["README.md", "pyproject.toml", "requirements.txt", "ai-repo.sh",
                "src/taste_extractor.py", "src/slop_detector.py", "src/drift_detector.py",
                "tests/test_detector.py", "tests/test_edge_cases.py"]
    for f in required:
        assert os.path.exists(f), f"{f} missing"

def main() -> int:
    """Run all 10 quality checks from the repository root."""
    global errors
    errors = 0
    os.chdir(ROOT)
    print("ai-repo quality check")
    print("=" * 40)

    check("Syntax check", test_syntax)
    check("Unit tests", test_unit)
    check("Self: taste extraction", test_taste)
    check("Self: drift detection", test_drift)
    check("Self: slop detection", test_slop)
    check("Convention files present", test_agents)
    check("Feedback loop", test_feedback)
    check("All output formats", test_formats)
    check("Code Health >= 70", test_drift_self)
    check("Required files", test_files)

    print()
    if errors == 0:
        print(f"✅ All {10} checks passed.")
        return 0
    print(f"❌ {errors}/10 checks failed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
