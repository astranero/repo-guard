#!/usr/bin/env python3
"""Tests for Slice 2.2: Curated offline Opengrep rule-pack sync & SAST bridge polish."""
from __future__ import annotations

import hashlib
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

SAMPLE_RULE_YAML = (
    "rules:\n"
    "  - id: python.security.eval-injection\n"
    "    pattern: eval($X)\n"
    "    message: Dangerous eval call\n"
    "    severity: ERROR\n"
    "    languages: [python]\n"
)


def _make_tar_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in entries.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class TestSastRulesSync(unittest.TestCase):
    """Verify SHA-256 pinning, YAML validation, atomic install, and offline fallback."""

    def test_bundle_install_validates_sha256_and_atomically_swaps_cache(self) -> None:
        import sast_rules_sync as srs

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            bundle = {"python/eval.yaml": SAMPLE_RULE_YAML}
            good_sha = srs.compute_bundle_sha256(bundle)

            bad = srs.install_rules_from_bundle(bundle, expected_sha256="0" * 64, cache_root=cache)
            self.assertFalse(bad["ok"])
            self.assertIn("SHA-256 mismatch", bad["error"])
            self.assertFalse(srs.has_cached_sast_rules(cache))

            ok = srs.install_rules_from_bundle(bundle, expected_sha256=good_sha, cache_root=cache)
            self.assertTrue(ok["ok"])
            self.assertEqual(ok["count"], 1)
            self.assertTrue(srs.has_cached_sast_rules(cache))
            status = srs.get_sast_rules_status(cache)
            self.assertEqual(status["sha256"], good_sha)
            self.assertEqual(status["count"], 1)

            # Corrupt update must NOT clobber existing valid rules on disk
            corrupt = srs.install_rules_from_bundle({"../escape.yaml": SAMPLE_RULE_YAML}, cache_root=cache)
            self.assertFalse(corrupt["ok"])
            self.assertTrue(srs.has_cached_sast_rules(cache))

    def test_tarball_install_fails_closed_without_or_with_wrong_sha256(self) -> None:
        import sast_rules_sync as srs

        tar_bytes = _make_tar_bytes({"rules/py_eval.yml": SAMPLE_RULE_YAML.encode("utf-8")})
        good_sha = hashlib.sha256(tar_bytes).hexdigest()

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            no_pin = srs.install_rules_from_tarball(tar_bytes, expected_sha256="", cache_root=cache)
            self.assertFalse(no_pin["ok"])
            wrong = srs.install_rules_from_tarball(tar_bytes, expected_sha256="f" * 64, cache_root=cache)
            self.assertFalse(wrong["ok"])

            ok = srs.install_rules_from_tarball(tar_bytes, expected_sha256=good_sha, cache_root=cache)
            self.assertTrue(ok["ok"])
            self.assertEqual(ok["archive_sha256"], good_sha)
            self.assertEqual(ok["count"], 1)

    def test_sync_rejects_insecure_http_and_degrades_offline(self) -> None:
        import sast_rules_sync as srs

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            rej = srs.sync_sast_rules(url="http://example.com/rules.tar.gz", expected_sha256="a" * 64, cache_root=cache)
            self.assertFalse(rej["ok"])
            self.assertEqual(rej["status"], "rejected")

            # Seed cache, then verify offline error preserves ok=True with offline_fallback
            srs.install_rules_from_bundle({"python/eval.yaml": SAMPLE_RULE_YAML}, cache_root=cache)
            with mock.patch("http.client.HTTPSConnection", side_effect=OSError("offline")):
                fb = srs.sync_sast_rules(
                    url="https://example.org/rules.tar.gz", expected_sha256="a" * 64, cache_root=cache,
                )
            self.assertTrue(fb["ok"])
            self.assertEqual(fb["status"], "offline_fallback")


class TestSastBridgePolish(unittest.TestCase):
    """Verify CRITICAL severity mapping, cached rules resolution, and opengrep engine labeling."""

    def test_critical_severity_mapped_and_opengrep_engine_label_preserved(self) -> None:
        import security_bridge as sb
        import slop_models
        import slop_security

        payload = {
            "results": [{
                "check_id": "python.lang.security.rce",
                "path": "app.py",
                "start": {"line": 12},
                "extra": {
                    "severity": "CRITICAL",
                    "message": "Remote code execution",
                    "metadata": {"cwe": "CWE-94"},
                },
            }],
        }
        parsed = sb.parse_semgrep_json(payload, engine="opengrep")
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].severity, "critical")
        self.assertEqual(parsed[0].engine, "opengrep")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_py = root / "app.py"
            app_py.write_text("eval(x)\n", encoding="utf-8")
            report = slop_models.SlopReport(project_name="demo", files_analyzed=["app.py"], findings=[])
            fake_bridge = mock.Mock()
            fake_bridge.available.return_value = True
            fake_bridge.scan.return_value = parsed
            merged = slop_security.merge_security_findings(report, root, [app_py], fake_bridge, timeout=10)
            self.assertTrue(merged)
            self.assertIn("(opengrep: python.lang.security.rce)", report.findings[0].message)
            self.assertEqual(report.findings[0].severity, "critical")

    def test_default_sast_config_prefers_cached_sast_rules_dir(self) -> None:
        import sast_rules_sync as srs
        import security_bridge as sb

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            srs.install_rules_from_bundle({"python/eval.yaml": SAMPLE_RULE_YAML}, cache_root=cache)
            with mock.patch("security_feeds.cache_root", return_value=cache), \
                 mock.patch.dict("os.environ", {"REPO_GUARD_SAST_CONFIG": ""}, clear=False):
                cfg = sb.default_sast_config("auto")
            self.assertEqual(cfg, str(cache / "feeds" / "sast-rules"))


if __name__ == "__main__":
    unittest.main()
