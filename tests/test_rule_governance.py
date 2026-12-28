#!/usr/bin/env python3
"""Tests for Slice 1D: Closed-loop Tricorder effective-FP governance & rule auto-demotion."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


class TestTricorderRuleGovernance(unittest.TestCase):
    """Verify Tricorder 10% FP ceiling, 10-sample floor, 2-cycle demotion, and security immunity."""

    def test_single_dismissal_below_min_samples_never_flags_100pct_noisy(self) -> None:
        import rule_governance as rg
        import workbench_ops

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            fb = root / ".repo-guard" / "rule-feedback.jsonl"
            fb.parent.mkdir(parents=True)
            fb.write_text(json.dumps({"rule_id": "repo-guard/style/nit", "action": "not_useful"}) + "\n", encoding="utf-8")

            stats = rg.evaluate_rule_stats(root, findings=[])
            self.assertEqual(stats["demoted_rules"], [])
            self.assertEqual(stats["probation_rules"], [])
            # Workbench stats must also respect denominator / sample floor instead of 100% noise on 1 hit.
            wb_stats = workbench_ops.load_rule_feedback_stats(root, findings=[])
            self.assertEqual(wb_stats["noisy_rules"], [])

    def test_two_consecutive_noisy_cycles_auto_demote_advisory_rule_to_info(self) -> None:
        import rule_governance as rg

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            fb = root / ".repo-guard" / "rule-feedback.jsonl"
            fb.parent.mkdir(parents=True)
            # 3 dismissals out of 12 total seen = 25% effective FP (> 10% ceiling, >= 10 samples).
            events = [{"rule_id": "repo-guard/quality/style-nit", "action": "not_useful"} for _ in range(3)]
            fb.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
            findings = [
                {"rule_id": "repo-guard/quality/style-nit", "severity": "medium", "category": "quality", "file": f"a{i}.py", "line": i}
                for i in range(9)
            ]

            c1 = rg.record_audit_cycle(root, findings)
            self.assertEqual(c1["rules"]["repo-guard/quality/style-nit"]["status"], "probation")
            c2 = rg.record_audit_cycle(root, findings)
            self.assertEqual(c2["rules"]["repo-guard/quality/style-nit"]["status"], "demoted")

            governed, meta = rg.apply_governance(root, findings)
            self.assertEqual(meta["demoted_count"], 9)
            self.assertTrue(all(f["severity"] == "info" and f.get("demoted_by") == "tricorder_fp_gate" for f in governed))

    def test_critical_and_security_rules_are_immune_from_auto_demotion(self) -> None:
        import rule_governance as rg

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            fb = root / ".repo-guard" / "rule-feedback.jsonl"
            fb.parent.mkdir(parents=True)
            events = [{"rule_id": "repo-guard/secret/aws-key", "action": "not_useful"} for _ in range(5)]
            fb.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
            sec_findings = [
                {"rule_id": "repo-guard/secret/aws-key", "severity": "high", "category": "security", "file": f"s{i}.py", "line": i}
                for i in range(10)
            ]

            rg.record_audit_cycle(root, sec_findings)
            c2 = rg.record_audit_cycle(root, sec_findings)
            self.assertEqual(c2["rules"]["repo-guard/secret/aws-key"]["status"], "tune_required")

            governed, meta = rg.apply_governance(root, sec_findings)
            self.assertEqual(meta["demoted_count"], 0)
            self.assertTrue(all(f["severity"] == "high" for f in governed))

    def test_apply_governance_honors_active_workbench_triage_suppressions(self) -> None:
        import baseline
        import rule_governance as rg
        import workbench_ops

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            finding = {
                "rule_id": "repo-guard/quality/dup", "severity": "medium",
                "category": "quality", "file": "mod.py", "line": 10, "message": "duplicate block",
            }
            workbench_ops.apply_triage_action(root, findings=[finding], action="not_useful", reason="intentional")
            governed, meta = rg.apply_governance(root, [finding])
            self.assertEqual(governed, [])
            self.assertEqual(meta["suppressed_count"], 1)
            self.assertTrue(baseline.fingerprint(finding))


if __name__ == "__main__":
    unittest.main()
