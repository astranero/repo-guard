#!/usr/bin/env python3
"""
Security-detection benchmark for ai-repo.

Methodology mirrors SARD/Juliet: paired *bad* (vulnerable) and *good* (safe)
cases per CWE. We run the detector's SECURITY findings against each case and
score it as a binary classifier:

    bad  case + finding  -> TP     bad  case + no finding -> FN
    good case + finding  -> FP     good case + no finding -> TN

Reports precision / recall / F1 overall and per-CWE. Cases where the built-in
engine is expected to miss (SQLi, XSS — need Semgrep) are included on purpose so
the coverage gap is measured, not hidden.

Usage:
    python benchmark/run_benchmark.py            # built-in labeled suite
    python benchmark/run_benchmark.py --sard DIR # score a SARD/Juliet-style tree
                                                 # (files named *_bad.* / *_good.*)
"""
import argparse
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import slop_detector as sd  # noqa: E402


# (cwe, label, lang, code) — label is "bad" (vulnerable) or "good" (safe).
CASES = [
    # CWE-95 — eval injection
    ("CWE-95 eval-injection", "bad", "py", "def run(x):\n    return eval(x)\n"),
    ("CWE-95 eval-injection", "good", "py", "import ast\ndef run(x):\n    return ast.literal_eval(x)\n"),
    # CWE-95 — exec
    ("CWE-95 exec", "bad", "py", "def run(code):\n    exec(code)\n"),
    ("CWE-95 exec", "good", "py", "def run(fn):\n    return fn()\n"),
    # CWE-798 — hardcoded credentials
    ("CWE-798 hardcoded-secret", "bad", "py", "API_KEY = 'sk_live_9f8a7b6c5d4e'\n"),
    ("CWE-798 hardcoded-secret", "good", "py", "import os\nAPI_KEY = os.environ['API_KEY']\n"),
    # CWE-703 — bare except swallowing errors
    ("CWE-703 bare-except", "bad", "py", "def f():\n    try:\n        risky()\n    except:\n        pass\n"),
    ("CWE-703 bare-except", "good", "py", "def f():\n    try:\n        risky()\n    except ValueError:\n        handle()\n"),
    # CWE-95 — JS eval
    ("CWE-95 js-eval", "bad", "js", "function run(x){ return eval(x); }\n"),
    ("CWE-95 js-eval", "good", "js", "function run(x){ return JSON.parse(x); }\n"),
    # ── Known coverage gaps (built-in cannot see these; Semgrep can) ──
    ("CWE-89 sql-injection", "bad", "py", "def q(uid):\n    return db.execute('SELECT * FROM u WHERE id=' + uid)\n"),
    ("CWE-89 sql-injection", "good", "py", "def q(uid):\n    return db.execute('SELECT * FROM u WHERE id=?', (uid,))\n"),
    ("CWE-79 xss", "bad", "js", "function show(s){ el.innerHTML = s; }\n"),
    ("CWE-79 xss", "good", "js", "function show(s){ el.textContent = s; }\n"),
]

EXT = {"py": ".py", "js": ".js"}


USE_SEMGREP = False


def _has_security_finding(code: str, lang: str) -> bool:
    """True if the detector flags the case as a security/error-handling issue.

    Counts the `security` category plus bare catch-all findings (CWE-703 lands
    in `convention` internally but is a genuine detection). When USE_SEMGREP is
    set, the Semgrep bridge is also consulted (closes the SQLi/XSS gap).
    """
    tmp = pathlib.Path(tempfile.mkdtemp())
    f = tmp / ("case" + EXT[lang])
    f.write_text(code)
    if lang == "py":
        report = sd.PythonSlopDetector(tmp, {}).analyze_files([f])
    else:
        report = sd.UniversalSlopDetector(tmp).analyze_files([f])
    for x in report.findings:
        if x.category == "security":
            return True
        if "catch-all" in x.message.lower() or "bare" in x.message.lower():
            return True
    if USE_SEMGREP:
        import security_bridge as sb
        if sb.available() and sb.run_semgrep([f], auto_update=False):
            return True
    return False


def _sard_label(path: pathlib.Path) -> str | None:
    name = path.name.lower()
    parent = path.parent.name.lower()
    if "_bad" in name or "bad" in parent:
        return "bad"
    if "_good" in name or "good" in parent:
        return "good"
    return None


def _load_sard(root: pathlib.Path):
    cases = []
    valid_ext = set(EXT.values())
    for f in root.rglob("*"):
        if f.suffix.lstrip(".") not in valid_ext and f.suffix not in (".py", ".js"):
            continue
        label = _sard_label(f)
        if label is None:
            continue
        lang = "py" if f.suffix == ".py" else "js"
        try:
            cases.append((f"SARD {f.stem}", label, lang, f.read_text(errors="replace")))
        except OSError:
            continue
    return cases


def _prf(d: dict[str, int]) -> tuple[float, float, float]:
    tp, fp, fn = d["tp"], d["fp"], d["fn"]
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f1


def _score_cases(cases):
    from collections import defaultdict
    per = defaultdict(lambda: {"tp": 0, "fp": 0, "tn": 0, "fn": 0})
    for cwe, label, lang, code in cases:
        found = _has_security_finding(code, lang)
        bucket = ("tp" if found else "fn") if label == "bad" else ("fp" if found else "tn")
        per[cwe][bucket] += 1
    return per


def run(cases):
    per = _score_cases(cases)
    print(f"{'CWE':<28} {'TP':>3} {'FP':>3} {'TN':>3} {'FN':>3}  {'Prec':>5} {'Rec':>5} {'F1':>5}")
    print("-" * 72)
    tot = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
    for cwe in sorted(per):
        d = per[cwe]
        for k in tot:
            tot[k] += d[k]
        p, r, f1 = _prf(d)
        print(f"{cwe:<28} {d['tp']:>3} {d['fp']:>3} {d['tn']:>3} {d['fn']:>3}  {p:>5.2f} {r:>5.2f} {f1:>5.2f}")
    print("-" * 72)
    p, r, f1 = _prf(tot)
    acc = (tot["tp"] + tot["tn"]) / max(1, sum(tot.values()))
    print(f"{'OVERALL':<28} {tot['tp']:>3} {tot['fp']:>3} {tot['tn']:>3} {tot['fn']:>3}  {p:>5.2f} {r:>5.2f} {f1:>5.2f}")
    print(f"\nAccuracy: {acc:.0%}   (built-in engine; install semgrep for the gap CWEs)")
    return tot


def main():
    ap = argparse.ArgumentParser(description="ai-repo security-detection benchmark")
    ap.add_argument("--sard", default=None, help="Path to a SARD/Juliet-style tree (files *_bad.* / *_good.*)")
    ap.add_argument("--semgrep", action="store_true", help="Also consult the Semgrep bridge (closes SQLi/XSS gap)")
    args = ap.parse_args()
    if args.semgrep:
        globals()["USE_SEMGREP"] = True
    cases = CASES
    if args.sard:
        loaded = _load_sard(pathlib.Path(args.sard))
        print(f"Loaded {len(loaded)} SARD cases from {args.sard}\n")
        cases = loaded or CASES
    run(cases)


if __name__ == "__main__":
    main()
