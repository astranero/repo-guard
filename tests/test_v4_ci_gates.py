"""Comprehensive tests for repo-guard v4.0 module: ci_gates.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

import ci_gates  # noqa: E402

_ROUTES_SRC = (
    "def handle(req):\n"
    "    q = req.args.get('q')\n"
    "    cursor.execute(f'SELECT * FROM t WHERE a={q}')\n"
    "    return eval(q)\n"
)

_BASELINE_FINDINGS = [
    {
        "severity": "high", "category": "security", "rule_id": "repo-guard/taint/sqli",
        "message": "SQL injection", "file": "routes.py", "line": 3,
        "taint_trace": [
            {"file": "routes.py", "line": 2, "message": "HTTP source"},
            {"file": "db.py", "line": 12, "message": "SQL sink"},
        ],
    },
    {
        "severity": "medium", "category": "security", "rule_id": "repo-guard/security/eval",
        "message": "Old eval warning", "file": "routes.py", "line": 4,
    },
    {
        "severity": "low", "category": "style", "rule_id": "repo-guard/style/old",
        "message": "Resolved alert", "file": "routes.py", "line": 1,
    },
]

_SHIFTED_FINDINGS = [
    {
        "severity": "high", "category": "security", "rule_id": "repo-guard/taint/sqli",
        "message": "SQL injection", "file": "routes.py", "line": 7,
    },
    {
        "severity": "high", "category": "security", "rule_id": "repo-guard/security/eval",
        "message": "Escalated eval alert", "file": "routes.py", "line": 8,
    },
    {
        "severity": "info", "category": "security", "rule_id": "repo-guard/info/new-rule",
        "message": "Brand new informational note", "file": "routes.py", "line": 5,
        "related_locations": [{"file": "helper.py", "line": 9, "message": "Helper call"}],
    },
]

_POLICY_TOML = (
    'mode = "block_high"\n'
    '[ratchet]\n'
    'enabled = true\n'
    'max_debt = 3\n'
    '[[suppressions]]\n'
    'rule_id = "repo-guard/sec/suppressed"\n'
    'file = "svc.py"\n'
    'reason = "Temporary vendor workaround"\n'
    'expires_on = "2026-12-31"\n'
    '[[suppressions]]\n'
    'rule_id = "repo-guard/sec/expired"\n'
    'file = "svc.py"\n'
    'reason = "Old waiver"\n'
    'expires_on = "2025-01-01"\n'
)


def test_ast_fingerprint_stable_across_line_shifts_python_and_ts(tmp_path: Path) -> None:
    py_file = tmp_path / "app.py"
    py_file.write_text(
        "class PaymentService:\n"
        "    def charge(self, raw_payload):\n"
        "        return eval(raw_payload)\n",
        encoding="utf-8",
    )
    f_before = {"severity": "high", "category": "security", "rule_id": "repo-guard/security/eval", "message": "eval", "file": "app.py", "line": 3}
    fp_before = ci_gates.compute_ast_fingerprint(f_before, tmp_path)

    # Insert 15 blank & comment lines above the class -> statement shifts from line 3 to line 18.
    py_file.write_text(
        ("# banner comment\n" * 10)
        + ("\n" * 5)
        + "class PaymentService:\n"
        + "    def charge(self, raw_payload):\n"
        + "        return eval(raw_payload)\n",
        encoding="utf-8",
    )
    f_after = dict(f_before, line=18)
    fp_after = ci_gates.compute_ast_fingerprint(f_after, tmp_path)
    assert fp_before == fp_after

    # Moving to a different method changes the AST scope -> fingerprint MUST change.
    py_file.write_text(
        "class PaymentService:\n"
        "    def refund(self, raw_payload):\n"
        "        return eval(raw_payload)\n",
        encoding="utf-8",
    )
    fp_moved = ci_gates.compute_ast_fingerprint(dict(f_before, line=3), tmp_path)
    assert fp_moved != fp_before

    # Tree-sitter TypeScript shift stability.
    ts_file = tmp_path / "web.ts"
    ts_file.write_text("export function render(html: string) {\n  el.innerHTML = html;\n}\n", encoding="utf-8")
    ts_f1 = {"severity": "high", "category": "security", "rule_id": "repo-guard/xss", "message": "xss", "file": "web.ts", "line": 2}
    fp_ts1 = ci_gates.compute_ast_fingerprint(ts_f1, tmp_path)
    ts_file.write_text("\n\n\n// shifted\nexport function render(html: string) {\n  el.innerHTML = html;\n}\n", encoding="utf-8")
    fp_ts2 = ci_gates.compute_ast_fingerprint(dict(ts_f1, line=6), tmp_path)
    assert fp_ts1 == fp_ts2


def test_enhanced_sarif_codeflows_severity_and_baseline_states(tmp_path: Path) -> None:
    app = tmp_path / "routes.py"
    app.write_text(_ROUTES_SRC, encoding="utf-8")

    baseline_sarif = ci_gates.build_enhanced_sarif(_BASELINE_FINDINGS, root=tmp_path)
    base_run = baseline_sarif["runs"][0]
    base_results = base_run["results"]

    # Check partialFingerprints, security-severity, and codeFlows on baseline.
    assert "repoGuardAst/v1" in base_results[0]["partialFingerprints"]
    assert base_results[0]["properties"]["security-severity"] == "8.9"
    assert base_results[1]["properties"]["security-severity"] == "5.5"
    assert base_results[2]["properties"]["security-severity"] == "2.5"
    flows = base_results[0]["codeFlows"]
    assert len(flows) == 1
    tf_locs = flows[0]["threadFlows"][0]["locations"]
    assert len(tf_locs) == 2
    assert tf_locs[0]["location"]["physicalLocation"]["artifactLocation"]["uri"] == "routes.py"
    assert tf_locs[1]["location"]["physicalLocation"]["artifactLocation"]["uri"] == "db.py"

    # Save baseline to disk to test Path loading as well.
    base_path = tmp_path / "baseline.sarif"
    base_path.write_text(json.dumps(baseline_sarif), encoding="utf-8")

    # Shift lines in routes.py by +4 blank lines; escalate eval to high; resolve low alert; add new info alert.
    app.write_text("\n\n\n\n" + _ROUTES_SRC, encoding="utf-8")
    diff_sarif = ci_gates.build_enhanced_sarif(_SHIFTED_FINDINGS, root=tmp_path, baseline_sarif=base_path)
    diff_run = diff_sarif["runs"][0]
    assert diff_run["baselineGuid"] == base_run["automationDetails"]["guid"]

    by_rule = {r["ruleId"]: r for r in diff_run["results"]}
    assert by_rule["repo-guard/taint/sqli"]["baselineState"] == "unchanged"
    assert by_rule["repo-guard/security/eval"]["baselineState"] == "updated"
    assert by_rule["repo-guard/info/new-rule"]["baselineState"] == "new"
    assert by_rule["repo-guard/info/new-rule"]["properties"]["security-severity"] == "0.5"
    assert "codeFlows" in by_rule["repo-guard/info/new-rule"]
    assert by_rule["repo-guard/style/old"]["baselineState"] == "absent"


def test_filter_pr_delta_hunks_and_taint_hop() -> None:
    findings = [
        {"rule_id": "r1", "file": "src/api.py", "line": 12, "message": "Direct hunk hit"},
        {"rule_id": "r2", "file": "src/api.py", "line": 99, "message": "Outside hunk"},
        {
            "rule_id": "r3", "file": "src/db.py", "line": 40,
            "message": "SQLi (src/api.py:12 (route) -> src/db.py:40 (query))",
            "taint_trace": ["src/api.py:12 (route)", "src/db.py:40 (query)"],
        },
        {"rule_id": "r4", "file": "src/auth.py", "line": 5, "message": "Related file finding"},
        {"rule_id": "r5", "file": "src/unrelated.py", "line": 10, "message": "Ignore me"},
    ]
    delta = ci_gates.filter_pr_delta_findings(
        findings,
        changed_ranges={"src/api.py": [[10, 20]]},
        related_files={"src/auth.py"},
    )
    reasons = {f["rule_id"]: f["pr_delta_reason"] for f in delta}
    assert reasons == {"r1": "changed_hunk", "r3": "taint_hop", "r4": "related_file"}
    assert all(f["in_pr_delta"] is True for f in delta)


def test_ratchet_policy_toml_modes_debt_and_suppressions(tmp_path: Path) -> None:
    pol_dir = tmp_path / ".repo-guard"
    pol_dir.mkdir()
    (pol_dir / "policy.toml").write_text(_POLICY_TOML, encoding="utf-8")
    loaded = ci_gates.load_policy(tmp_path)
    assert loaded["mode"] == "block_high"
    assert loaded["ratchet"]["max_debt"] == 3

    # Inline suppression missing reason/expires_on -> invalid suppression finding.
    (tmp_path / "svc.py").write_text(
        "a = 1\n"
        "b = 2  # repo-guard: ignore[repo-guard/sec/inline-bad]\n"
        "c = 3  # repo-guard: ignore[repo-guard/sec/inline-ok] reason=\"audited\" expires=2026-12-31\n",
        encoding="utf-8",
    )
    findings = [
        {"severity": "high", "category": "security", "rule_id": "repo-guard/sec/suppressed", "message": "ok", "file": "svc.py", "line": 1},
        {"severity": "medium", "category": "security", "rule_id": "repo-guard/sec/expired", "message": "old", "file": "svc.py", "line": 1},
        {"severity": "low", "category": "security", "rule_id": "repo-guard/sec/inline-bad", "message": "bad sup", "file": "svc.py", "line": 2},
        {"severity": "high", "category": "security", "rule_id": "repo-guard/sec/inline-ok", "message": "good sup", "file": "svc.py", "line": 3},
    ]
    res = ci_gates.evaluate_ratchet_policy(findings, loaded, today="2026-06-01", root=tmp_path)
    assert len(res["suppressed_findings"]) == 2  # config active + inline valid
    assert len(res["expired_suppressions"]) == 1
    assert res["expired_suppressions"][0]["rule_id"] == "repo-guard/policy/expired-suppression"
    assert any(p["rule_id"] == "repo-guard/policy/invalid-suppression" for p in res["policy_findings"])
    # Active: expired original (1) + inline-bad original (1) + expired policy finding (1) + invalid policy finding (1) = 4 > max_debt 3!
    assert res["ratchet_violated"] is True
    assert res["passed"] is False

    # Progressive modes: inform vs block_critical vs block_high vs strict + .ai/config.json fallback
    alt = tmp_path / "alt_repo"
    (alt / ".ai").mkdir(parents=True)
    (alt / ".ai" / "config.json").write_text(json.dumps({"policy": {"mode": "block_critical"}}), encoding="utf-8")
    assert ci_gates.load_policy(alt)["mode"] == "block_critical"

    high_only = [{"severity": "high", "category": "security", "rule_id": "r-hi", "message": "hi", "file": "x.py", "line": 1}]
    assert ci_gates.evaluate_ratchet_policy(high_only, {"mode": "inform"})["passed"] is True
    assert ci_gates.evaluate_ratchet_policy(high_only, {"mode": "block_critical"})["passed"] is True
    assert ci_gates.evaluate_ratchet_policy(high_only, {"mode": "block_high"})["passed"] is False
    med_only = [{"severity": "medium", "category": "quality", "rule_id": "r-med", "message": "m", "file": "x.py", "line": 1}]
    assert ci_gates.evaluate_ratchet_policy(med_only, {"mode": "block_high"})["passed"] is True
    assert ci_gates.evaluate_ratchet_policy(med_only, {"mode": "strict"})["passed"] is False
    assert ci_gates.evaluate_ratchet_policy(med_only, {"mode": "inform"}, baseline_debt=1)["passed"] is True
    assert ci_gates.evaluate_ratchet_policy(med_only + high_only, {"mode": "inform"}, baseline_debt=1)["ratchet_violated"] is True


def test_dual_forge_github_reviewdog_and_gitlab_emitters(tmp_path: Path) -> None:
    target = tmp_path / "loader.py"
    target.write_text("import yaml\ncfg = yaml.load(raw)\n", encoding="utf-8")
    findings = [
        {
            "severity": "high", "category": "security", "rule_id": "repo-guard/security/yaml-load",
            "cwe": "CWE-502", "message": "Unsafe yaml.load() without SafeLoader",
            "file": "loader.py", "line": 2,
        },
        {
            "severity": "medium", "category": "security", "rule_id": "repo-guard/security/other",
            "message": "Unchanged file finding", "file": "other.py", "line": 5,
        },
    ]

    gh = ci_gates.build_github_pr_review(findings, tmp_path, changed_files={"loader.py"})
    assert gh["event"] == "COMMENT"
    assert gh["fork_pr_fallback"] is True
    assert "Fork PR fallback" in gh["check_run_summary"]
    assert len(gh["comments"]) == 1
    assert "```suggestion\ncfg = yaml.safe_load(raw)\n```" in gh["comments"][0]["body"]

    rd = ci_gates.build_reviewdog_rdformat(findings[:1], tmp_path)
    assert rd["source"]["name"] == "repo-guard"
    assert len(rd["diagnostics"]) == 1
    assert rd["diagnostics"][0]["severity"] == "ERROR"
    assert rd["diagnostics"][0]["suggestions"][0]["text"] == "cfg = yaml.safe_load(raw)"

    gl_sast = ci_gates.build_gitlab_sast_report(findings[:1], tmp_path)
    assert gl_sast["version"] == "15.1.4"
    assert gl_sast["scan"]["type"] == "sast"
    assert gl_sast["vulnerabilities"][0]["severity"] == "High"
    assert any(i["type"] == "cwe" and i["value"] == "502" for i in gl_sast["vulnerabilities"][0]["identifiers"])

    gl_cq = ci_gates.build_gitlab_codequality_report(findings[:1], tmp_path)
    assert len(gl_cq) == 1
    assert gl_cq[0]["severity"] == "critical"
    assert gl_cq[0]["location"] == {"path": "loader.py", "lines": {"begin": 2}}

    snippet = ci_gates.render_gitlab_mr_ci_snippet()
    assert "workflow:" in snippet
    assert "merge_request_event" in snippet
    assert "sast: gl-sast-report.json" in snippet
    assert "codequality: gl-code-quality-report.json" in snippet


def test_ci_gates_edge_cases_custom_guid_and_sarif_ratchet(tmp_path: Path) -> None:
    f1 = {"severity": "medium", "category": "security", "rule_id": "r/one", "message": "m1", "file": "a.py", "line": 1}
    f2 = {
        "severity": "medium", "category": "security", "rule_id": "r/two", "message": "m2", "file": "a.py", "line": 2,
        "suppression": {"reason": "legacy", "expires_on": "2024-01-01"},
    }
    base = ci_gates.build_enhanced_sarif([f1], root=tmp_path)
    diff = ci_gates.build_enhanced_sarif([f1], root=tmp_path, baseline_sarif=base, baseline_guid="custom-guid-123")
    assert diff["runs"][0]["baselineGuid"] == "custom-guid-123"

    # Ratchet derives baseline_debt=1 from baseline_sarif; f1 + f2 + expired finding = 3 > 1 -> violated!
    res = ci_gates.evaluate_ratchet_policy(
        [f1, f2], {"mode": "inform", "ratchet": {"enabled": True}}, baseline_sarif=base, today="2026-06-01"
    )
    assert res["baseline_debt"] == 1
    assert res["ratchet_violated"] is True
    assert len(res["expired_suppressions"]) == 1
    assert res["passed"] is False
