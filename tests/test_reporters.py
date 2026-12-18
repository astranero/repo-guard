#!/usr/bin/env python3
"""Unit tests for SOTA reporters: SARIF 2.1.0 and self-contained WCAG 2.2 HTML."""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import drift_detector as dd  # noqa: E402
import reporters  # noqa: E402
import slop_detector as sd  # noqa: E402


class TestSarifReporter(unittest.TestCase):
    """Validate GitHub Code Scanning SARIF 2.1.0 schema, fingerprints, and clones."""

    def test_sarif_schema_driver_rules_dedup_and_levels(self):
        findings = [
            {
                "severity": "high",
                "category": "security",
                "message": "Dangerous use of 'eval()' — risk of code injection",
                "file": ".\\src\\app.py",
                "line": 12,
            },
            {
                "severity": "high",
                "category": "security",
                "message": "Dangerous use of 'exec()' — risk of code injection",
                "file": "./src/other.py",
                "line": 20,
            },
            {
                "severity": "medium",
                "category": "complexity",
                "message": "Function 'parse' has cognitive complexity 18 (> 15) — simplify nested control flow",
                "file": "src/parser.py",
                "line": 44,
            },
            {
                "severity": "low",
                "category": "docs",
                "message": "Low docstring coverage: 1/6 public functions (17%)",
                "file": "src/util.py",
                "line": 0,
            },
            {
                "severity": "info",
                "category": "similar_code",
                "message": "Function 'a' is 90% similar to 'b' at src/b.py:15 — consider extracting shared logic",
                "file": "src/a.py",
                "line": 7,
            },
        ]

        raw = reporters.format_sarif(findings, tool_version="3.0.0")
        doc = json.loads(raw)

        self.assertEqual(
            doc["$schema"],
            "https://schemastore.azurewebsites.net/schemas/json/sarif-2.1.0-rtm.5.json",
        )
        self.assertEqual(doc["version"], "2.1.0")
        self.assertEqual(len(doc["runs"]), 1)

        driver = doc["runs"][0]["tool"]["driver"]
        self.assertEqual(driver["name"], "repo-guard")
        self.assertEqual(driver["version"], "3.0.0")

        # Two dangerous-call findings share one deduplicated rule ID.
        rule_ids = [r["id"] for r in driver["rules"]]
        self.assertEqual(len(rule_ids), len(set(rule_ids)))
        self.assertIn("repo-guard/security/dangerous-call", rule_ids)
        self.assertIn("repo-guard/complexity/cognitive", rule_ids)
        for rule in driver["rules"]:
            self.assertTrue(rule["shortDescription"]["text"])

        results = doc["runs"][0]["results"]
        self.assertEqual(len(results), 5)
        self.assertEqual([r["level"] for r in results], ["error", "error", "warning", "note", "note"])

        # Windows path and ./ prefix normalized to clean POSIX relative URIs.
        self.assertEqual(
            results[0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
            "src/app.py",
        )
        self.assertEqual(
            results[1]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
            "src/other.py",
        )
        # Line 0 clamped to valid SARIF startLine >= 1.
        self.assertEqual(
            results[3]["locations"][0]["physicalLocation"]["region"]["startLine"],
            1,
        )
        # Non-clone finding omits relatedLocations.
        self.assertNotIn("relatedLocations", results[0])

    def test_partial_fingerprints_are_deterministic_sha256(self):
        sample = [
            {
                "severity": "medium",
                "category": "complexity",
                "message": "Function 'run' has cyclomatic complexity 14 (> 12)",
                "file": "src/engine.py",
                "line": 31,
            }
        ]
        first = reporters.build_sarif(sample)["runs"][0]["results"][0]
        second = reporters.build_sarif(sample)["runs"][0]["results"][0]

        fp1 = first["partialFingerprints"]["primaryLocationLineHash"]
        fp2 = second["partialFingerprints"]["primaryLocationLineHash"]
        self.assertEqual(fp1, fp2)
        self.assertRegex(fp1, r"^[0-9a-f]{64}$")

        shifted = [{**sample[0], "line": 32}]
        fp_shifted = reporters.build_sarif(shifted)["runs"][0]["results"][0][
            "partialFingerprints"
        ]["primaryLocationLineHash"]
        self.assertNotEqual(fp1, fp_shifted)

    def test_related_locations_for_clones_and_similar_code(self):
        findings = [
            dd.DriftFinding(
                severity="medium",
                category="duplicate_code",
                message=(
                    "Duplicated function 'to_dict' (8 lines) — 3 identical copies; "
                    "at src/b.py:57, src/c.py:92"
                ),
                file="src/a.py",
                line=41,
                confidence=0.85,
            ),
            dd.DriftFinding(
                severity="low",
                category="duplicate_code",
                message=(
                    "Function 'fmt_a' is structurally identical to 1 other(s) "
                    "(renamed copy) — refactor to share; see src/fmt_b.py:18"
                ),
                file="src/fmt_a.py",
                line=10,
                confidence=0.85,
            ),
            {
                "severity": "info",
                "category": "similar_code",
                "message": (
                    "Function 'load_x' is 92% similar to 'load_y' at src/y.py:88 — "
                    "consider extracting shared logic"
                ),
                "file": "src/x.py",
                "line": 12,
            },
            {
                "severity": "low",
                "category": "duplicate_code",
                "message": "Explicit related metadata",
                "file": "src/one.py",
                "line": 5,
                "related_locations": [
                    {"file": "src\\two.py", "line": 22, "message": "Second copy"}
                ],
            },
        ]

        results = reporters.build_sarif(findings)["runs"][0]["results"]

        rel0 = results[0]["relatedLocations"]
        self.assertEqual(len(rel0), 2)
        self.assertEqual([r["id"] for r in rel0], [1, 2])
        self.assertEqual(rel0[0]["physicalLocation"]["artifactLocation"]["uri"], "src/b.py")
        self.assertEqual(rel0[0]["physicalLocation"]["region"]["startLine"], 57)
        self.assertEqual(rel0[1]["physicalLocation"]["artifactLocation"]["uri"], "src/c.py")
        self.assertEqual(rel0[1]["physicalLocation"]["region"]["startLine"], 92)

        rel1 = results[1]["relatedLocations"]
        self.assertEqual(len(rel1), 1)
        self.assertEqual(rel1[0]["physicalLocation"]["artifactLocation"]["uri"], "src/fmt_b.py")
        self.assertEqual(rel1[0]["physicalLocation"]["region"]["startLine"], 18)

        rel2 = results[2]["relatedLocations"]
        self.assertEqual(len(rel2), 1)
        self.assertEqual(rel2[0]["physicalLocation"]["artifactLocation"]["uri"], "src/y.py")
        self.assertEqual(rel2[0]["physicalLocation"]["region"]["startLine"], 88)

        rel3 = results[3]["relatedLocations"]
        self.assertEqual(len(rel3), 1)
        self.assertEqual(rel3[0]["physicalLocation"]["artifactLocation"]["uri"], "src/two.py")
        self.assertEqual(rel3[0]["message"]["text"], "Second copy")

    def test_accepts_slop_report_and_relativizes_absolute_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            abs_file = root / "pkg" / "mod.py"
            rep = sd.SlopReport(
                project_name="demo",
                files_analyzed=["pkg/mod.py"],
                findings=[
                    sd.SlopFinding(
                        severity="high",
                        category="security",
                        message="SQLi (semgrep: python.lang.security.audit.sqli)",
                        file=str(abs_file),
                        line=9,
                        confidence=0.9,
                    )
                ],
                score=88.0,
            )
            doc = reporters.build_sarif(rep, root=root)
            result = doc["runs"][0]["results"][0]
            self.assertEqual(
                result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
                "pkg/mod.py",
            )
            self.assertEqual(
                result["ruleId"],
                "repo-guard/semgrep/python-lang-security-audit-sqli",
            )

    def test_normalize_uri_percent_encodes_reserved_characters_per_segment(self):
        self.assertEqual(
            reporters.normalize_uri("src/a file #1?.py"),
            "src/a%20file%20%231%3F.py",
        )
        self.assertEqual(
            reporters.normalize_uri(".\\dir with spaces\\100% [draft] #2?.ts"),
            "dir%20with%20spaces/100%25%20%5Bdraft%5D%20%232%3F.ts",
        )
        self.assertEqual(
            reporters.normalize_uri("src/café/v1.0+rc1@a:b(c).py"),
            "src/caf%C3%A9/v1.0+rc1@a:b(c).py",
        )
        self.assertEqual(reporters.normalize_uri(""), ".")
        self.assertEqual(reporters.normalize_uri("/"), ".")

    def test_sarif_results_and_related_locations_use_rfc3986_uris(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            abs_file = root / "my pkg" / "a file #1?.py"
            findings = [
                {
                    "severity": "high",
                    "category": "security",
                    "message": "Dangerous use of 'eval()'",
                    "file": str(abs_file),
                    "line": 4,
                    "related_locations": [
                        {
                            "file": "src/other 100% #2?.py",
                            "line": 11,
                            "message": "Related sink",
                        }
                    ],
                }
            ]
            doc = reporters.build_sarif(findings, root=root)
            result = doc["runs"][0]["results"][0]
            self.assertEqual(
                result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
                "my%20pkg/a%20file%20%231%3F.py",
            )
            self.assertEqual(
                result["relatedLocations"][0]["physicalLocation"]["artifactLocation"]["uri"],
                "src/other%20100%25%20%232%3F.py",
            )


class TestHtmlDashboardReporter(unittest.TestCase):
    """Validate WCAG 2.2 accessibility, zero-CDN isolation, gauges, and XSS escaping."""

    def test_html_escapes_xss_in_paths_messages_categories_and_project_name(self):
        xss_findings = [
            {
                "severity": "high",
                "category": "sec<script>alert(1)</script>",
                "message": 'Dangerous <script>alert("msg")</script> & "quoted" <b>bold</b>',
                "file": 'src/<script>alert("path")</script>.py',
                "line": 7,
            }
        ]
        html_doc = reporters.format_html(
            xss_findings,
            project_name='demo"><script>alert("proj")</script>',
            scores={"quality": 88.0, "drift": 94.0, "structure": 98.0},
            metrics={
                "files": 3,
                "code_lines": 250,
                "maintainability_index": 24.5,
                "mi_band": "good",
                "worst_file": 'bad"<img src=x onerror=alert(1)>.py',
                "worst_file_mi": 14.2,
                "technical_debt": {"ratio_percent": 1.2, "rating": "A"},
            },
        )

        # No unescaped XSS payloads anywhere in the rendered HTML.
        self.assertNotIn('<script>alert("msg")</script>', html_doc)
        self.assertNotIn('<script>alert("path")</script>', html_doc)
        self.assertNotIn('<script>alert("proj")</script>', html_doc)
        self.assertNotIn("<script>alert(1)</script>", html_doc)
        self.assertNotIn("<img src=x onerror=alert(1)>", html_doc)

        # Escaped equivalents must be present so users still see the literal text.
        self.assertIn("&lt;script&gt;alert(&quot;msg&quot;)&lt;/script&gt;", html_doc)
        self.assertIn("&lt;script&gt;alert(&quot;path&quot;)&lt;/script&gt;", html_doc)
        self.assertIn("&lt;script&gt;alert(&quot;proj&quot;)&lt;/script&gt;", html_doc)

    def test_html_is_zero_cdn_wcag_compliant_with_all_gauges_and_filters(self):
        findings = [
            {
                "severity": "medium",
                "category": "complexity",
                "message": "Function 'calc' has cognitive complexity 17 (> 15)",
                "file": "src/calc.py",
                "line": 25,
            },
            {
                "severity": "low",
                "category": "duplicate_code",
                "message": "Duplicated function 'f' (5 lines) — 2 identical copies; at src/other.py:11",
                "file": "src/calc.py",
                "line": 60,
            },
        ]
        html_doc = reporters.format_html(
            findings,
            project_name="repo-guard",
            scores={"quality": 95.0, "drift": 97.0, "structure": 100.0},
            metrics={
                "files": 12,
                "code_lines": 1800,
                "maintainability_index": 29.4,
                "mi_band": "good",
                "worst_file": "src/calc.py",
                "worst_file_mi": 18.0,
                "technical_debt": {"ratio_percent": 0.45, "rating": "A"},
            },
        )

        # Zero external CDN links or external scripts/stylesheets.
        self.assertIsNone(re.search(r'<link[^>]+href=["\']https?://', html_doc, re.IGNORECASE))
        self.assertIsNone(re.search(r'<script[^>]+src=["\']https?://', html_doc, re.IGNORECASE))
        self.assertNotIn("cdn.", html_doc.lower())

        # WCAG 2.2 accessibility, dark/light scheme, reduced motion, focus visibility.
        self.assertIn("prefers-color-scheme: dark", html_doc)
        self.assertIn("prefers-reduced-motion: reduce", html_doc)
        self.assertIn(":focus-visible", html_doc)
        self.assertIn('class="skip-link"', html_doc)
        self.assertIn('aria-live="polite"', html_doc)
        self.assertIn('aria-pressed="true"', html_doc)
        self.assertIn('<th scope="col">', html_doc)

        # All five gauges rendered.
        for label in ("Quality", "Drift", "Structure", "Maintainability (MI)", "Debt Ratio (TDR)"):
            self.assertIn(label, html_doc)

        # Interactive filter controls + clickable location links + related clone note.
        self.assertIn('data-filter-severity="medium"', html_doc)
        self.assertIn('data-filter-category="complexity"', html_doc)
        self.assertIn('href="#finding-1"', html_doc)
        self.assertIn('data-location="src/calc.py:25"', html_doc)
        self.assertIn("Related: src/other.py:11", html_doc)

    def test_empty_findings_and_write_report_file(self):
        html_doc = reporters.format_html([], project_name="clean-app", scores={"quality": 100.0})
        self.assertIn("No issues found.", html_doc)
        with tempfile.TemporaryDirectory() as tmp:
            out = reporters.write_report_file(pathlib.Path(tmp) / "nested" / "dash.html", html_doc)
            self.assertTrue(out.is_file())
            self.assertEqual(out.read_text(encoding="utf-8"), html_doc)

    def test_html_wcag_target_size_css_copy_buttons_and_clean_wrapping(self):
        findings = [
            {
                "severity": "high",
                "category": "security",
                "message": "Avoid eval()",
                "file": "src/deep/path/module.py",
                "line": 14,
            }
        ]
        html_doc = reporters.format_html(findings, project_name="target-check")

        # Location links satisfy WCAG 2.2 >= 24px target height with clean wrapping.
        loc_rule = re.search(r"\.loc-link\s*\{[^}]+\}", html_doc)
        self.assertIsNotNone(loc_rule)
        rule_text = loc_rule.group(0)
        self.assertIn("min-height: 24px", rule_text)
        self.assertIn("display: inline-flex", rule_text)
        self.assertIn("align-items: center", rule_text)
        self.assertIn("padding: 2px 6px", rule_text)
        self.assertIn("overflow-wrap: anywhere", rule_text)
        self.assertNotIn("word-break: break-word", html_doc)

        # Interactive buttons, chips, inputs, and group summaries all enforce >= 28-40px heights.
        for rule_snippet in (
            "min-height: 28px",
            "min-height: 32px",
            "min-height: 34px",
            "min-height: 36px",
            "min-height: 40px",
        ):
            self.assertIn(rule_snippet, html_doc)

        # Dedicated copy button + file-filter link attributes on each finding row.
        self.assertIn('data-file="src/deep/path/module.py"', html_doc)
        self.assertIn('data-copy-location="src/deep/path/module.py:14"', html_doc)
        self.assertIn('aria-label="Copy location src/deep/path/module.py:14"', html_doc)

    def test_html_theme_switcher_and_dark_light_tokens(self):
        html_doc = reporters.format_html([], project_name="theme-demo")

        self.assertIn('<html lang="en" data-theme="auto">', html_doc)
        self.assertIn('id="theme-toggle"', html_doc)
        self.assertIn('data-theme-mode="auto"', html_doc)
        self.assertIn("Theme: Auto", html_doc)
        self.assertIn(':root[data-theme="dark"]', html_doc)
        self.assertIn(':root[data-theme="light"]', html_doc)
        self.assertIn(':root:not([data-theme="light"])', html_doc)
        self.assertIn("--accent-fg:", html_doc)

    def test_html_sortable_headers_group_toggle_and_file_chip(self):
        findings = [
            {"severity": "high", "category": "security", "message": "A", "file": "src/b.py", "line": 20},
            {"severity": "medium", "category": "complexity", "message": "B", "file": "src/a.py", "line": 5},
            {"severity": "low", "category": "docs", "message": "C", "file": "src/a.py", "line": 12},
            {"severity": "info", "category": "similar_code", "message": "D", "file": "src/c.py", "line": "bad"},
        ]
        html_doc = reporters.format_html(findings, project_name="sort-group")

        # Sortable headers expose accessible aria-sort state and sort buttons.
        for col in ("severity", "category", "location"):
            self.assertIn(f'aria-sort="none"><button type="button" class="sort-btn" data-sort-col="{col}"', html_doc)

        # Severity ranks and sanitized line numbers support deterministic client-side sorting.
        for rank in ("4", "3", "2", "1"):
            self.assertIn(f'data-severity-rank="{rank}"', html_doc)
        self.assertIn('data-file="src/c.py" data-line="0"', html_doc)

        # Group-by-file toggle, grouped container, file-filter chip, and JSON export button exist.
        self.assertIn('id="group-toggle"', html_doc)
        self.assertIn('aria-controls="findings-table-wrap grouped-findings"', html_doc)
        self.assertIn('id="grouped-findings"', html_doc)
        self.assertIn('id="file-filter-chip"', html_doc)
        self.assertIn('id="download-json"', html_doc)

    def test_html_embedded_json_prevents_script_breakout_and_roundtrips(self):
        hostile_msg = 'Break </script><script>alert(1)</script> & </SCRIPT> <!-- comment --> <img src=x onerror=alert(1)>'
        hostile_name = 'proj"</script><script>alert(2)</script>'
        hostile_file = 'src/</script><img src=x onerror=alert(3)>.py'
        html_doc = reporters.format_html(
            [
                {
                    "severity": "high",
                    "category": "sec</script>",
                    "message": hostile_msg,
                    "file": hostile_file,
                    "line": 9,
                }
            ],
            project_name=hostile_name,
            scores={"quality": 82.0},
            metrics={"files": 1, "worst_file": hostile_file},
            metadata={"diff_range": "main..HEAD</script>"},
        )

        # Zero raw script breakout or HTML tag injection anywhere in the document.
        self.assertNotIn("</script><script>alert(1)", html_doc)
        self.assertNotIn("</script><script>alert(2)", html_doc)
        self.assertNotIn("</SCRIPT>", html_doc)
        self.assertNotIn("<img src=x onerror=alert(1)>", html_doc)
        self.assertNotIn("<img src=x onerror=alert(3)>", html_doc)

        # Embedded JSON block must contain no raw `<`, `>`, or `&` and decode losslessly.
        match = re.search(
            r'<script id="report-data" type="application/json">(.*?)</script>',
            html_doc,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        raw_json = match.group(1)
        self.assertNotIn("<", raw_json)
        self.assertNotIn(">", raw_json)
        self.assertNotIn("&", raw_json)
        self.assertIn("\\u003c/script\\u003e", raw_json)

        payload = json.loads(raw_json)
        self.assertEqual(payload["tool"], "repo-guard")
        self.assertEqual(payload["project_name"], hostile_name)
        self.assertEqual(payload["metadata"]["diff_range"], "main..HEAD</script>")
        self.assertEqual(len(payload["findings"]), 1)
        self.assertEqual(payload["findings"][0]["message"], hostile_msg)
        self.assertEqual(payload["findings"][0]["file"], hostile_file)
        self.assertEqual(payload["findings"][0]["line"], 9)


if __name__ == "__main__":
    unittest.main()
