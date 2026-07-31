#!/usr/bin/env python3
"""
differential_test — check our detectors against INDEPENDENT implementations.

Mutation testing asks "do our tests constrain our code?". This asks a different
and equally important question: "is our code's ANSWER actually correct?" — which
our own tests cannot establish, because a test written against a buggy
implementation happily encodes the bug.

The fix is an external oracle. For each metric we compute, an established tool
computes it independently; disagreement is a bug in one of us and gets
investigated by hand.

  our metric                    independent oracle
  ---------------------------   --------------------------------
  cyclomatic complexity         radon cc
  maintainability index         radon mi
  unused imports                pylint W0611
  circular imports              pylint R0401 (cyclic-import)
  security (eval/exec/secrets)  bandit
  vulnerable dependencies       pip-audit (OSV/PyPI advisories)

Agreement is evidence. Disagreement is a lead. Neither is proof on its own — but
two implementations built from different code agreeing on the same number is far
stronger than one implementation agreeing with its own test suite.

Usage:
  python validation/differential_test.py [path]
"""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))


def _run(cmd, cwd=None, timeout=300):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                              timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None


def have(module: str) -> bool:
    try:
        __import__(module)
        return True
    except Exception:
        return False


# ── 1. Cyclomatic complexity vs radon ────────────────────────────────────────
def diff_complexity(target: Path) -> dict:
    """Compare our per-function complexity against `radon cc`."""
    if not have("radon"):
        return {"skipped": "radon not installed"}
    import ts_engine

    proc = _run([sys.executable, "-m", "radon", "cc", "-j", str(target)])
    if proc is None or not proc.stdout.strip():
        return {"skipped": "radon produced no output"}
    try:
        radon_data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"skipped": "radon output unparsable"}

    agree = disagree = 0
    examples = []
    for fname, entries in radon_data.items():
        if isinstance(entries, dict) and entries.get("error"):
            continue
        p = Path(fname)
        if not p.is_file():
            continue
        try:
            src = p.read_text(errors="replace")
        except OSError:
            continue
        ours = {m["name"]: m["complexity"]
                for m in ts_engine.function_metrics(src, "python")}
        for e in entries:
            if e.get("type") not in ("function", "method"):
                continue
            name, theirs = e.get("name"), e.get("complexity")
            if name not in ours:
                continue
            mine = ours[name]
            # Both implement McCabe but count boolean operators and comprehensions
            # slightly differently; treat within-2 as agreement and record the rest.
            if abs(mine - theirs) <= 2:
                agree += 1
            else:
                disagree += 1
                if len(examples) < 8:
                    examples.append({"file": p.name, "function": name,
                                     "ours": mine, "radon": theirs})
    total = agree + disagree
    return {"compared": total, "agree": agree, "disagree": disagree,
            "agreement_pct": round(agree / total * 100, 1) if total else None,
            "examples": examples}


# ── 2. Maintainability index vs radon ────────────────────────────────────────
def diff_mi(target: Path) -> dict:
    if not have("radon"):
        return {"skipped": "radon not installed"}
    import metrics

    proc = _run([sys.executable, "-m", "radon", "mi", "-j", str(target)])
    if proc is None or not proc.stdout.strip():
        return {"skipped": "radon produced no output"}
    try:
        radon_data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"skipped": "radon output unparsable"}

    pairs, deltas, both_scores = [], [], []
    for fname, entry in radon_data.items():
        if not isinstance(entry, dict) or "mi" not in entry:
            continue
        p = Path(fname)
        if not p.is_file():
            continue
        try:
            mine = metrics.file_metrics(p.read_text(errors="replace"), "python")["mi"]
        except OSError:
            continue
        theirs = entry["mi"]
        deltas.append(abs(mine - theirs))
        both_scores.append((mine, theirs))
        if len(pairs) < 8:
            pairs.append({"file": p.name, "ours": round(mine, 1),
                          "radon": round(theirs, 1)})
    if not deltas:
        return {"skipped": "no comparable files"}
    within_15 = sum(1 for d in deltas if d <= 15)
    result = {"compared": len(deltas),
              "mean_abs_diff": round(sum(deltas) / len(deltas), 1),
              "within_15_points": within_15,
              "within_15_pct": round(within_15 / len(deltas) * 100, 1),
              "examples": pairs}
    result.update(_rank_agreement(both_scores))
    return result


def _rank_agreement(pairs) -> dict:
    """Spearman rank correlation between our scores and the oracle's.

    Absolute agreement is the WRONG test for our MI: we use a token-proxy
    Halstead volume, so a constant offset from radon is expected and harmless.
    What actually matters for a gate is whether we RANK files the same — do we
    agree on which code is worst? Spearman measures exactly that.
    """
    if len(pairs) < 3:
        return {"rank_note": "too few files for rank correlation"}
    ours = [p[0] for p in pairs]
    theirs = [p[1] for p in pairs]

    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        for pos, i in enumerate(order):
            r[i] = pos
        return r

    ro, rt = ranks(ours), ranks(theirs)
    n = len(ro)
    d2 = sum((a - b) ** 2 for a, b in zip(ro, rt))
    rho = 1 - (6 * d2) / (n * (n * n - 1))
    # Do we agree on the single worst file?
    worst_ours = min(range(n), key=lambda i: ours[i])
    worst_theirs = min(range(n), key=lambda i: theirs[i])
    return {"spearman_rho": round(rho, 3),
            "agree_on_worst_file": worst_ours == worst_theirs}


# ── 3. Unused imports vs pylint ──────────────────────────────────────────────
def diff_unused_imports(target: Path) -> dict:
    if not have("pylint"):
        return {"skipped": "pylint not installed"}
    import slop_detector

    proc = _run([sys.executable, "-m", "pylint", "--disable=all",
                 "--enable=W0611", "-f", "json", str(target)])
    if proc is None:
        return {"skipped": "pylint failed to run"}
    try:
        msgs = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        return {"skipped": "pylint output unparsable"}

    theirs = set()
    for m in msgs:
        mo = re.search(r'Unused (?:import|\S+ imported from \S+)\s*(\S+)?', m.get("message", ""))
        name = None
        if mo and mo.group(1):
            name = mo.group(1).strip().rstrip(')')
        else:
            mo2 = re.search(r'Unused import (\S+)', m.get("message", ""))
            name = mo2.group(1) if mo2 else None
        if name:
            theirs.add((Path(m["path"]).name, name))

    ours = set()
    files = [target] if target.is_file() else list(target.rglob("*.py"))
    for p in files:
        if any(x in p.parts for x in ('__pycache__', '.venv', 'venv')):
            continue
        found = []
        try:
            slop_detector.python_hygiene_checks(p.read_text(errors="replace"), p.name, found)
        except OSError:
            continue
        for f in found:
            mo = re.match(r"Unused import '([^']+)'", f.message)
            if mo:
                ours.add((p.name, mo.group(1)))

    return {"ours": len(ours), "pylint": len(theirs),
            "both": len(ours & theirs),
            "only_ours": sorted(f"{a}:{b}" for a, b in (ours - theirs))[:10],
            "only_pylint": sorted(f"{a}:{b}" for a, b in (theirs - ours))[:10]}


# ── 4. Circular imports vs pylint ────────────────────────────────────────────
def diff_cycles(target: Path) -> dict:
    if not have("pylint"):
        return {"skipped": "pylint not installed"}
    import dep_graph

    edges, _ = dep_graph.build_graph(target)
    ours = dep_graph.find_cycles(edges)
    proc = _run([sys.executable, "-m", "pylint", "--disable=all",
                 "--enable=R0401", "-f", "json", str(target)], cwd=target)
    theirs = []
    if proc is not None:
        try:
            for m in json.loads(proc.stdout or "[]"):
                if m.get("symbol") == "cyclic-import":
                    theirs.append(m.get("message", ""))
        except json.JSONDecodeError:
            pass
    return {"our_cycles": len(ours),
            "our_members": [c[:4] for c in ours[:4]],
            "pylint_cyclic_import_msgs": len(theirs),
            "pylint_examples": theirs[:4]}


# ── 5. Security vs bandit ────────────────────────────────────────────────────
def diff_security(target: Path) -> dict:
    if not have("bandit"):
        return {"skipped": "bandit not installed"}
    import slop_detector

    proc = _run([sys.executable, "-m", "bandit", "-r", str(target), "-f", "json", "-q"])
    if proc is None:
        return {"skipped": "bandit failed to run"}
    try:
        results = json.loads(proc.stdout or "{}").get("results", [])
    except json.JSONDecodeError:
        return {"skipped": "bandit output unparsable"}
    theirs = {(Path(r["filename"]).name, r["line_number"]) for r in results}

    ours = set()
    files = [target] if target.is_file() else list(target.rglob("*.py"))
    py = [p for p in files
          if not any(x in p.parts for x in ('__pycache__', '.venv', 'venv'))]
    if py:
        rep = slop_detector.PythonSlopDetector(
            target if target.is_dir() else target.parent, {}).analyze_files(py)
        for f in rep.findings:
            if f.category == "security":
                ours.add((Path(f.file).name, f.line))
    return {"ours": len(ours), "bandit": len(theirs),
            "same_file_and_line": len(ours & theirs),
            "bandit_total_issues": len(results),
            "note": ("bandit has a far broader rule set (asserts, subprocess, "
                     "weak hashes); overlap only expected on eval/exec/secrets")}


# ── 6. Vulnerable dependencies vs pip-audit ──────────────────────────────────
def diff_sca(target: Path) -> dict:
    if not have("pip_audit"):
        return {"skipped": "pip-audit not installed"}
    import sca

    req = target / "requirements.txt"
    if not req.is_file():
        return {"skipped": "no requirements.txt to compare"}

    ours_scan = sca.scan(target)
    if ours_scan.get("error"):
        return {"skipped": f"our OSV lookup unavailable: {ours_scan['error']}"}
    ours = {v["name"].lower() for v in ours_scan["vulnerable"]}

    # `--no-deps` audits the pinned versions as written. Without it pip-audit
    # resolves and installs the full tree, which fails on any version conflict —
    # and a silently-failed oracle reporting "no vulnerabilities" would fabricate
    # agreement, the exact error this harness exists to prevent.
    proc = _run([sys.executable, "-m", "pip_audit", "-r", str(req), "--no-deps",
                 "-f", "json", "--progress-spinner", "off"], timeout=300)
    if proc is None:
        return {"oracle_failed": "pip-audit did not run (timeout/OSError)"}
    if not proc.stdout.strip():
        return {"oracle_failed": "pip-audit produced no output",
                "stderr_tail": (proc.stderr or "")[-300:]}
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"oracle_failed": "pip-audit output unparsable",
                "stderr_tail": (proc.stderr or "")[-300:]}

    theirs = set()
    for dep in data.get("dependencies", data if isinstance(data, list) else []):
        if dep.get("vulns"):
            theirs.add(str(dep.get("name", "")).lower())
    return {"ours": sorted(ours), "pip_audit": sorted(theirs),
            "both": sorted(ours & theirs),
            "only_ours": sorted(ours - theirs),
            "only_pip_audit": sorted(theirs - ours),
            "agreement": ("exact" if ours == theirs else "partial" if (ours & theirs)
                          else "none")}


def main() -> int:
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "src"
    print(f"Differential validation against independent tools — target: {target}\n")

    checks = [
        ("Cyclomatic complexity  vs radon cc", diff_complexity),
        ("Maintainability index  vs radon mi", diff_mi),
        ("Unused imports         vs pylint W0611", diff_unused_imports),
        ("Circular imports       vs pylint R0401", diff_cycles),
        ("Security findings      vs bandit", diff_security),
        ("Vulnerable deps        vs pip-audit", diff_sca),
    ]
    out = {}
    for label, fn in checks:
        print(f"── {label}")
        try:
            res = fn(target)
        except Exception as exc:            # a broken check must not hide the others
            res = {"error": f"{type(exc).__name__}: {exc}"}
        out[label] = res
        for k, v in res.items():
            print(f"     {k}: {v}")
        print()
    Path("/tmp/differential.json").write_text(json.dumps(out, indent=2, default=str))
    print("JSON: /tmp/differential.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
