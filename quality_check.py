#!/usr/bin/env python3
"""Quality check script for ai-repo project. Returns non-zero exit on failure."""
import re
import subprocess, sys, json, os

# Change to script's directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Change to script's directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

errors = 0

def check(name, func):
    global errors
    try:
        func()
        print(f"  ✅ {name}")
    except Exception as e:
        print(f"  ❌ {name}: {e}")
        errors += 1

# 1. Syntax check
def test_syntax():
    for f in ["src/taste_extractor.py", "src/slop_detector.py", "src/drift_detector.py"]:
        import ast
        with open(f) as fh:
            ast.parse(fh.read())

# 2. Unit tests
def test_unit():
    # 600s, not 30s: with semgrep installed the integration tests really shell
    # out to it, and the suite grew from 7 tests to several hundred. A timeout
    # was being reported as a test FAILURE, which is a lie about what happened.
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise Exception(r.stdout[-3000:] + r.stderr[-3000:])
    if "FAILED" in r.stdout or "ERROR" in r.stdout:
        raise Exception("Tests failed")
    m = re.search(r"^Ran (\d+) tests", r.stderr or r.stdout, re.MULTILINE)
    test_unit.count = int(m.group(1)) if m else 0

# 3. Self-test: taste
def test_taste():
    r = subprocess.run([sys.executable, "src/taste_extractor.py", ".", "--format", "json"],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise Exception(r.stderr)
    data = json.loads(r.stdout)
    assert len(data["conventions"]) >= 5, f"Expected >=5 conventions, got {len(data['conventions'])}"

# 4. Self-test: drift
def test_drift():
    r = subprocess.run([sys.executable, "src/drift_detector.py", ".", "--json"],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise Exception(r.stderr)
    data = json.loads(r.stdout)
    assert "score" in data

# 5. Self-test: slop
def test_slop():
    r = subprocess.run([sys.executable, "src/slop_detector.py", ".", "--json", "--threshold", "0"],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise Exception(r.stderr)
    data = json.loads(r.stdout)
    assert "score" in data

# 6. Self-test: AGENTS.md exists
def test_agents():
    assert os.path.exists("AGENTS.md"), "AGENTS.md missing"
    assert os.path.islink("CLAUDE.md"), "CLAUDE.md not a symlink"
    assert os.path.exists(".cursorrules"), ".cursorrules missing"

# 7. Feedback loop
def test_feedback():
    r = subprocess.run([sys.executable, "src/taste_extractor.py", ".", "--feedback", "accept naming:test"],
                       capture_output=True, text=True, timeout=30)
    assert "Feedback recorded" in r.stderr

# 8. All output formats
def test_formats():
    for fmt in ["taste", "claude", "cursor", "agents", "skills", "conventions", "json"]:
        r = subprocess.run([sys.executable, "src/taste_extractor.py", ".", "--format", fmt],
                           capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, f"Format {fmt} failed: {r.stderr}"

# 9. Drift detector on self
def test_drift_self():
    r = subprocess.run([sys.executable, "src/drift_detector.py", ".", "--json"],
                       capture_output=True, text=True, timeout=30)
    data = json.loads(r.stdout)
    assert data["score"] >= 70, f"Drift score {data['score']} < 70"

# 10. File presence
def test_files():
    required = ["README.md", "pyproject.toml", "requirements.txt", "ai-repo.sh",
                "src/taste_extractor.py", "src/slop_detector.py", "src/drift_detector.py",
                "tests/test_detector.py", "tests/test_edge_cases.py"]
    for f in required:
        assert os.path.exists(f), f"{f} missing"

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
    sys.exit(0)
else:
    print(f"❌ {errors}/10 checks failed.")
    sys.exit(1)