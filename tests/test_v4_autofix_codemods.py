#!/usr/bin/env python3
"""Comprehensive tests for repo-guard v4.0 `structural_autofix` codemods and byte-span patcher."""
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import structural_autofix as sa  # noqa: E402


class TestLibCstStructuralCodemods(unittest.TestCase):
    """Verify comment-preserving multi-line LibCST codemods and SAFE/UNSAFE gating."""

    def test_yaml_load_multiline_preserves_comments_and_layout(self) -> None:
        source = (
            "import yaml\n"
            "\n"
            "def parse_cfg(raw: str) -> dict:\n"
            "    # Keep leading explanation\n"
            "    return yaml.load(\n"
            "        raw,  # untrusted config payload\n"
            "        Loader=yaml.Loader,  # legacy loader\n"
            "    )\n"
        )
        res = sa.compute_libcst_codemod(
            source, {"file": "cfg.py", "line": 5, "cwe": "CWE-502", "message": "yaml.load without SafeLoader"},
        )
        self.assertTrue(res["available"])
        self.assertEqual(res["safety"], "SAFE")
        self.assertIn("yaml.safe_load(", res["new_source"])
        self.assertNotIn("Loader=", res["new_source"])
        self.assertIn("# Keep leading explanation", res["new_source"])
        self.assertIn("# untrusted config payload", res["new_source"])
        self.assertTrue(res["diff_lines"])
        # Closing parenthesis remains properly aligned with 4-space indent
        self.assertIn("\n    )\n", res["new_source"])

    def test_yaml_load_already_safe_loader_is_untouched(self) -> None:
        source = "import yaml\ncfg = yaml.load(raw, Loader=yaml.SafeLoader)\n"
        res = sa.compute_libcst_codemod(source, {"file": "cfg.py", "line": 2, "cwe": "CWE-502"})
        self.assertFalse(res["available"])
        self.assertIsNone(res["new_source"])

    def test_yaml_load_single_line_variants_and_same_call_disambiguation(self) -> None:
        r1 = sa.compute_libcst_codemod("import yaml\nx = yaml.load(raw)\n", {"file": "a.py", "line": 2, "cwe": "CWE-502"})
        self.assertTrue(r1["available"])
        self.assertEqual(r1["new_source"], "import yaml\nx = yaml.safe_load(raw)\n")

        r2 = sa.compute_libcst_codemod(
            "import yaml\nx = yaml.load(raw, Loader=yaml.UnsafeLoader)\n",
            {"file": "a.py", "line": 2, "cwe": "CWE-502"},
        )
        self.assertTrue(r2["available"])
        self.assertEqual(r2["new_source"], "import yaml\nx = yaml.safe_load(raw)\n")

        # Same requests.get call has both verify=False and missing timeout= — hint picks the right codemod!
        both = "import requests\nresp = requests.get(url, verify=False)\n"
        fix_tls = sa.compute_libcst_codemod(both, {"file": "a.py", "line": 2, "cwe": "CWE-295"})
        self.assertEqual(fix_tls["new_source"], "import requests\nresp = requests.get(url, verify=True)\n")
        fix_to = sa.compute_libcst_codemod(both, {"file": "a.py", "line": 2, "message": "Missing timeout"})
        self.assertEqual(fix_to["new_source"], "import requests\nresp = requests.get(url, verify=False, timeout=30)\n")

    def test_sha1_unsafe_and_usedforsecurity_false_ignored(self) -> None:
        sha1_src = "import hashlib\nh = hashlib.sha1(b'abc').hexdigest()\n"
        blocked = sa.compute_libcst_codemod(sha1_src, {"file": "c.py", "line": 2, "cwe": "CWE-328"}, allow_unsafe=False)
        self.assertFalse(blocked["available"])
        self.assertEqual(blocked["safety"], "UNSAFE")
        applied = sa.compute_libcst_codemod(sha1_src, {"file": "c.py", "line": 2, "cwe": "CWE-328"}, allow_unsafe=True)
        self.assertTrue(applied["available"])
        self.assertIn("hashlib.sha256(b'abc')", applied["new_source"])

        benign = "import hashlib\nh = hashlib.md5(b'abc', usedforsecurity=False).hexdigest()\n"
        skipped = sa.compute_libcst_codemod(benign, {"file": "c.py", "line": 2, "cwe": "CWE-328"}, allow_unsafe=True)
        self.assertFalse(skipped["available"])

    def test_verify_false_multiline_requests_and_httpx_preserves_comments(self) -> None:
        source = (
            "import requests\n"
            "\n"
            "def fetch_profile(url: str, hdrs: dict) -> object:\n"
            "    return requests.get(\n"
            "        url,  # profile endpoint\n"
            "        headers=hdrs,  # bearer auth\n"
            "        verify=False,  # temporary bypass\n"
            "        timeout=10,  # strict deadline\n"
            "    )\n"
        )
        res = sa.compute_libcst_codemod(
            source, {"file": "http_client.py", "line": 7, "cwe": "CWE-295", "message": "TLS verify=False"},
        )
        self.assertTrue(res["available"])
        self.assertEqual(res["safety"], "SAFE")
        self.assertIn("verify=True,  # temporary bypass", res["new_source"])
        self.assertIn("url,  # profile endpoint", res["new_source"])
        self.assertIn("headers=hdrs,  # bearer auth", res["new_source"])
        self.assertIn("timeout=10,  # strict deadline", res["new_source"])

    def test_missing_timeout_single_and_multiline_requests_httpx_and_llm(self) -> None:
        multiline_http = (
            "import httpx\n"
            "\n"
            "def post_event(url: str, body: dict) -> object:\n"
            "    return httpx.post(\n"
            "        url,  # webhook target\n"
            "        json=body,  # event payload\n"
            "    )\n"
        )
        res_ml = sa.compute_libcst_codemod(
            multiline_http, {"file": "net.py", "line": 4, "message": "Missing timeout= on httpx.post"},
        )
        self.assertTrue(res_ml["available"])
        self.assertEqual(res_ml["safety"], "SAFE")
        self.assertIn("timeout=30,", res_ml["new_source"])
        self.assertIn("# webhook target", res_ml["new_source"])
        self.assertIn("# event payload", res_ml["new_source"])

        no_trailing_comma = (
            "import requests\n"
            "resp = requests.get(\n"
            "    url,  # endpoint\n"
            "    headers=hdrs  # auth\n"
            ")\n"
        )
        res_ntc = sa.compute_libcst_codemod(
            no_trailing_comma, {"file": "net.py", "line": 2, "message": "Missing timeout"},
        )
        self.assertTrue(res_ntc["available"])
        self.assertIn("headers=hdrs,  # auth\n    timeout=30\n)", res_ntc["new_source"])

        single_line = "import requests\nresp = requests.get(url)\n"
        res_sl = sa.compute_libcst_codemod(single_line, {"file": "net.py", "line": 2, "message": "timeout"})
        self.assertTrue(res_sl["available"])
        self.assertEqual(res_sl["new_source"], "import requests\nresp = requests.get(url, timeout=30)\n")

        llm_src = "resp = client.chat.completions.create(model='gpt-4o', messages=msgs)\n"
        res_llm = sa.compute_libcst_codemod(llm_src, {"file": "llm.py", "line": 1, "message": "Missing timeout"})
        self.assertTrue(res_llm["available"])
        self.assertIn("timeout=30)", res_llm["new_source"])

    def test_missing_max_tokens_on_llm_create_preserves_multiline_comments(self) -> None:
        source = (
            "def ask_claude(client, prompt: str):\n"
            "    return client.messages.create(\n"
            "        model='claude-sonnet',  # primary model\n"
            "        messages=[{'role': 'user', 'content': prompt}],  # input\n"
            "    )\n"
        )
        res = sa.compute_libcst_codemod(
            source, {"file": "agent.py", "line": 2, "message": "Missing max_tokens on Anthropic messages.create"},
        )
        self.assertTrue(res["available"])
        self.assertEqual(res["safety"], "SAFE")
        self.assertIn("max_tokens=1024,", res["new_source"])
        self.assertIn("# primary model", res["new_source"])
        self.assertIn("# input", res["new_source"])

    def test_bare_except_preserves_inline_comment_and_body(self) -> None:
        source = (
            "def safe_parse(raw: str) -> int:\n"
            "    try:\n"
            "        return int(raw)\n"
            "    except:  # fallback on parse failure\n"
            "        # return default sentinel\n"
            "        return 0\n"
        )
        # Anchored on the `try:` line (matching PythonSlopVisitor) and on `except:` line
        for target_line in (2, 4):
            res = sa.compute_libcst_codemod(
                source, {"file": "parse.py", "line": target_line, "message": "Bare 'except:' clause"},
            )
            self.assertTrue(res["available"])
            self.assertEqual(res["safety"], "SAFE")
            self.assertIn("    except Exception:  # fallback on parse failure\n", res["new_source"])
            self.assertIn("        # return default sentinel\n", res["new_source"])

    def test_unsafe_gating_subprocess_shell_and_weak_hash(self) -> None:
        sub_src = (
            "import subprocess\n"
            "\n"
            "def list_dir() -> None:\n"
            "    subprocess.run('ls -la /tmp', shell=True)  # inspect tmp\n"
        )
        finding_sub = {"file": "cmd.py", "line": 4, "cwe": "CWE-78", "message": "subprocess with shell=True"}
        blocked = sa.compute_libcst_codemod(sub_src, finding_sub, allow_unsafe=False)
        self.assertFalse(blocked["available"])
        self.assertEqual(blocked["safety"], "UNSAFE")
        self.assertTrue(blocked.get("blocked_unsafe"))
        self.assertIsNone(blocked["new_source"])

        applied = sa.compute_libcst_codemod(sub_src, finding_sub, allow_unsafe=True)
        self.assertTrue(applied["available"])
        self.assertEqual(applied["safety"], "UNSAFE")
        self.assertIn('subprocess.run(["ls", "-la", "/tmp"], shell=False)  # inspect tmp', applied["new_source"])

        # Dynamic f-string or shell pipeline MUST NOT be rewritten even with allow_unsafe=True
        dynamic_src = "import subprocess\nsubprocess.run(f'ls {user_arg}', shell=True)\n"
        dyn_res = sa.compute_libcst_codemod(dynamic_src, {"file": "cmd.py", "line": 2, "cwe": "CWE-78"}, allow_unsafe=True)
        self.assertFalse(dyn_res["available"])

        pipe_src = "import subprocess\nsubprocess.run('cat a.txt | grep foo', shell=True)\n"
        pipe_res = sa.compute_libcst_codemod(pipe_src, {"file": "cmd.py", "line": 2, "cwe": "CWE-78"}, allow_unsafe=True)
        self.assertFalse(pipe_res["available"])

        # hashlib.md5 / hashlib.sha1 -> hashlib.sha256 gated behind allow_unsafe=True
        hash_src = "import hashlib\ndigest = hashlib.md5(secret_bytes).hexdigest()  # legacy digest\n"
        finding_hash = {"file": "crypto.py", "line": 2, "cwe": "CWE-328", "message": "Weak cryptographic hash hashlib.md5"}
        blocked_h = sa.compute_libcst_codemod(hash_src, finding_hash, allow_unsafe=False)
        self.assertFalse(blocked_h["available"])
        self.assertEqual(blocked_h["safety"], "UNSAFE")
        self.assertIsNone(blocked_h["new_source"])

        applied_h = sa.compute_libcst_codemod(hash_src, finding_hash, allow_unsafe=True)
        self.assertTrue(applied_h["available"])
        self.assertEqual(applied_h["safety"], "UNSAFE")
        self.assertIn("hashlib.sha256(secret_bytes).hexdigest()  # legacy digest", applied_h["new_source"])


class TestTransactionalTreeSitterPatcher(unittest.TestCase):
    """Verify atomic validation, reverse byte-span patching, syntax rollback, and TS/JS codemods."""

    def test_valid_multi_edit_across_ts_go_and_rust(self) -> None:
        ts_src = b"const a: number = 1;\nconst b: number = 2;\nexport const sum = a + b;\n"
        i1, i2 = ts_src.index(b"1"), ts_src.index(b"2")
        res = sa.apply_byte_span_edits(
            ts_src,
            [sa.ByteSpanEdit(i1, i1 + 1, b"100"), sa.ByteSpanEdit(i2, i2 + 1, b"200")],
            "typescript",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["applied_count"], 2)
        self.assertEqual(res["parse_errors"], [])
        self.assertEqual(res["source"], "const a: number = 100;\nconst b: number = 200;\nexport const sum = a + b;\n")

        go_src = b"package main\nfunc add(a int, b int) int { return a + b }\n"
        pos = go_src.index(b"a + b")
        go_res = sa.apply_byte_span_edits(go_src, [sa.ByteSpanEdit(pos, pos + 5, b"a * b")], "go")
        self.assertTrue(go_res["ok"])
        self.assertIn("return a * b", go_res["source"])

        rs_src = b"fn square(x: i32) -> i32 { x * x }\n"
        rpos = rs_src.index(b"x * x")
        rs_res = sa.apply_byte_span_edits(rs_src, [sa.ByteSpanEdit(rpos, rpos + 5, b"x.saturating_mul(x)")], "rust")
        self.assertTrue(rs_res["ok"])
        self.assertIn("x.saturating_mul(x)", rs_res["source"])

    def test_overlapping_and_out_of_bounds_spans_atomically_rejected(self) -> None:
        raw = b"const greeting = 'hello world';\n"
        ov = sa.apply_byte_span_edits(
            raw,
            [sa.ByteSpanEdit(6, 14, b"msg"), sa.ByteSpanEdit(10, 16, b"title")],
            "typescript",
        )
        self.assertFalse(ov["ok"])
        self.assertEqual(ov["error"], "overlapping_spans")
        self.assertEqual(ov["source_bytes"], raw)
        self.assertEqual(ov["applied_count"], 0)

        same_pt = sa.apply_byte_span_edits(
            raw,
            [sa.ByteSpanEdit(5, 5, b"/*a*/"), sa.ByteSpanEdit(5, 5, b"/*b*/")],
            "typescript",
        )
        self.assertFalse(same_pt["ok"])
        self.assertEqual(same_pt["error"], "overlapping_spans")

        oob = sa.apply_byte_span_edits(raw, [sa.ByteSpanEdit(0, len(raw) + 5, b"x")], "typescript")
        self.assertFalse(oob["ok"])
        self.assertEqual(oob["error"], "out_of_bounds")
        self.assertEqual(oob["source_bytes"], raw)

    def test_syntax_breaking_edit_rejected_and_rolled_back(self) -> None:
        ts_src = b"export function greet(name: string): string { return name; }\n"
        pos = ts_src.index(b"return name;")
        broken = sa.apply_byte_span_edits(ts_src, [sa.ByteSpanEdit(pos, pos + 12, b"return (((;")], "typescript")
        self.assertFalse(broken["ok"])
        self.assertEqual(broken["error"], "syntax_error")
        self.assertEqual(broken["source_bytes"], ts_src)
        self.assertTrue(broken["parse_errors"])

        # Rust MISSING-token syntax error is also caught and rolled back
        rs_src = b"fn main() { let x = 1; }\n"
        p_close = rs_src.index(b")")
        rs_broken = sa.apply_byte_span_edits(rs_src, [sa.ByteSpanEdit(p_close, p_close + 1, b"")], "rust")
        self.assertFalse(rs_broken["ok"])
        self.assertEqual(rs_broken["error"], "syntax_error")
        self.assertEqual(rs_broken["source_bytes"], rs_src)
        self.assertTrue(any(e["kind"] == "MISSING" for e in rs_broken["parse_errors"]))

    def test_multibyte_utf8_and_same_line_ts_hint_disambiguation(self) -> None:
        src = "// café 🚀 TLS + HTTP test\nconst r = fetch('http://api.example.com/v1', { rejectUnauthorized: false });\n"
        tls = sa.compute_ts_codemod(src, {"file": "net.ts", "line": 2, "cwe": "CWE-295", "message": "TLS bypass"}, "typescript")
        self.assertTrue(tls["available"])
        self.assertEqual(tls["safety"], "SAFE")
        self.assertIn("rejectUnauthorized: true", tls["new_source"])
        self.assertIn("café 🚀", tls["new_source"])

        https = sa.compute_ts_codemod(src, {"file": "net.ts", "line": 2, "cwe": "CWE-319"}, "typescript", allow_unsafe=True)
        self.assertTrue(https["available"])
        self.assertIn("https://api.example.com/v1", https["new_source"])
        self.assertIn("café 🚀", https["new_source"])

    def test_ts_builtin_codemods_and_safety_gating(self) -> None:
        tls_src = "const agent = new https.Agent({ rejectUnauthorized: false }); // tls cfg\n"
        res_tls = sa.compute_ts_codemod(tls_src, {"file": "tls.ts", "line": 1, "cwe": "CWE-295"}, "typescript")
        self.assertTrue(res_tls["available"])
        self.assertEqual(res_tls["safety"], "SAFE")
        self.assertIn("rejectUnauthorized: true", res_tls["new_source"])
        self.assertIn("// tls cfg", res_tls["new_source"])

        xss_src = "function render(el: HTMLElement, raw: string) {\n  el.innerHTML = raw;\n}\n"
        finding_xss = {"file": "view.ts", "line": 2, "cwe": "CWE-79", "message": "DOM XSS innerHTML"}
        blocked_xss = sa.compute_ts_codemod(xss_src, finding_xss, "typescript", allow_unsafe=False)
        self.assertFalse(blocked_xss["available"])
        self.assertEqual(blocked_xss["safety"], "UNSAFE")
        self.assertTrue(blocked_xss.get("blocked_unsafe"))

        fixed_xss = sa.compute_ts_codemod(xss_src, finding_xss, "typescript", allow_unsafe=True)
        self.assertTrue(fixed_xss["available"])
        self.assertIn("el.textContent = raw;", fixed_xss["new_source"])

        eval_src = "export function runExpr(code: string) { return eval(code); }\n"
        res_eval = sa.compute_ts_codemod(eval_src, {"file": "calc.ts", "line": 1, "cwe": "CWE-95"}, "typescript")
        self.assertFalse(res_eval["available"])
        self.assertTrue(res_eval.get("warning"))
        self.assertEqual(res_eval["safety"], "SAFE")
        self.assertIn("JSON.parse", res_eval["note"])

        http_src = "const API = 'http://api.example.com/v1/users';\nconst LOCAL = 'http://localhost:8080/health';\n"
        blocked_http = sa.compute_ts_codemod(http_src, {"file": "api.ts", "line": 1}, "typescript", allow_unsafe=False)
        self.assertFalse(blocked_http["available"])
        self.assertEqual(blocked_http["safety"], "UNSAFE")

        fixed_http = sa.compute_ts_codemod(http_src, {"file": "api.ts", "line": 1}, "typescript", allow_unsafe=True)
        self.assertTrue(fixed_http["available"])
        self.assertIn("https://api.example.com/v1/users", fixed_http["new_source"])
        self.assertIn("http://localhost:8080/health", fixed_http["new_source"])

        # Localhost URL must NOT be rewritten
        local_only = sa.compute_ts_codemod(http_src, {"file": "api.ts", "line": 2}, "typescript", allow_unsafe=True)
        self.assertFalse(local_only["available"])


if __name__ == "__main__":
    unittest.main()
