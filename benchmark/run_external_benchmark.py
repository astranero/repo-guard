#!/usr/bin/env python3
"""
run_external_benchmark — 100-Case Adversarial Multi-File Taint, CredData-Style Secret,
OWASP 2025 SAST, and AI-Guard Evaluation Harness.

Evaluates repo-guard's v3 engines across 100 paired vulnerable/safe & hard-negative
cases (50 positives, 50 negatives), reporting exact Precision, Recall, F1, and FPR:
  1. Cross-File Taint Corpus (30 multi-file repos: 15 vulnerable chains, 15 safe/sanitized)
  2. CredData-Style Secret Corpus (40 cases: 20 real-shaped/obfuscated secrets, 20 hard traps)
  3. OWASP 2025 & AI-Guard Corpus (30 cases: 15 vulnerable, 15 safe)

Usage:
  python3 benchmark/run_external_benchmark.py [--json]
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import sys
import tempfile
import urllib.parse
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import ai_guard  # noqa: E402
import secret_engine  # noqa: E402
import security_rules  # noqa: E402
import slop_python  # noqa: E402
import taint_engine  # noqa: E402

# ── 1. Cross-File Taint Corpus (30 multi-file repos: 15 bad, 15 good) ────────
TAINT_CASES: list[tuple[str, bool, dict[str, str]]] = [
    (
        "py-3hop-sqli-bad", True,
        {
            "db.py": 'def query_user(cur, uid):\n    return cur.execute(f"SELECT * FROM u WHERE id={uid}")\n',
            "svc.py": "from db import query_user\ndef fetch(cur, user_id):\n    return query_user(cur, user_id)\n",
            "api.py": 'from svc import fetch\n@app.get("/u")\ndef handler(cur, user_id):\n    return fetch(cur, user_id)\n',
        },
    ),
    (
        "py-4hop-sqli-bad", True,
        {
            "dao.py": 'def raw_q(cur, val):\n    return cur.execute("SELECT * FROM a WHERE k=" + val)\n',
            "repo.py": "from dao import raw_q\ndef find(cur, k):\n    return raw_q(cur, k)\n",
            "svc.py": "from repo import find\ndef load(cur, k):\n    return find(cur, k)\n",
            "web.py": 'from svc import load\n@app.get("/a")\ndef endpoint(cur, key):\n    return load(cur, key)\n',
        },
    ),
    (
        "py-3hop-sqli-sanitized-int-good", False,
        {
            "db.py": 'def query_user(cur, uid):\n    return cur.execute(f"SELECT * FROM u WHERE id={uid}")\n',
            "svc.py": "from db import query_user\ndef fetch(cur, user_id):\n    return query_user(cur, user_id)\n",
            "api.py": 'from svc import fetch\n@app.get("/u")\ndef handler(cur, user_id):\n    safe_id = int(user_id)\n    return fetch(cur, safe_id)\n',
        },
    ),
    (
        "py-2hop-sqli-sanitized-float-good", False,
        {
            "db.py": 'def by_price(cur, p):\n    return cur.execute(f"SELECT * FROM items WHERE price < {p}")\n',
            "api.py": 'from db import by_price\n@app.get("/i")\ndef items(cur, max_p):\n    return by_price(cur, float(max_p))\n',
        },
    ),
    (
        "py-2hop-sqli-parameterized-good", False,
        {
            "db.py": 'def query_user(cur, uid):\n    return cur.execute("SELECT * FROM u WHERE id = ?", (uid,))\n',
            "api.py": 'from db import query_user\n@app.get("/u")\ndef handler(cur, user_id):\n    return query_user(cur, user_id)\n',
        },
    ),
    (
        "py-2hop-cmdi-subprocess-bad", True,
        {
            "runner.py": 'import subprocess\ndef run_cmd(arg):\n    return subprocess.run(f"ls {arg}", shell=True)\n',
            "cli_api.py": 'from runner import run_cmd\n@app.post("/run")\ndef endpoint(folder):\n    return run_cmd(folder)\n',
        },
    ),
    (
        "py-2hop-cmdi-ossystem-bad", True,
        {
            "shell.py": "import os\ndef exec_sh(target):\n    return os.system('ping -c 1 ' + target)\n",
            "flask_ep.py": 'from shell import exec_sh\ndef ping_route():\n    host = request.args.get("host")\n    return exec_sh(host)\n',
        },
    ),
    (
        "py-2hop-cmdi-shlex-good", False,
        {
            "runner.py": 'import subprocess\ndef run_cmd(arg):\n    return subprocess.run(f"ls {arg}", shell=True)\n',
            "cli_api.py": 'import shlex\nfrom runner import run_cmd\n@app.post("/run")\ndef endpoint(folder):\n    return run_cmd(shlex.quote(folder))\n',
        },
    ),
    (
        "py-2hop-cmdi-shell-false-good", False,
        {
            "runner.py": 'import subprocess\ndef run_cmd(arg):\n    return subprocess.run(["ls", arg], shell=False)\n',
            "cli_api.py": 'from runner import run_cmd\n@app.post("/run")\ndef endpoint(folder):\n    return run_cmd(folder)\n',
        },
    ),
    (
        "py-2hop-ssrf-bad", True,
        {
            "fetcher.py": "import requests\ndef pull(target_url):\n    return requests.get(target_url, timeout=5)\n",
            "hooks.py": 'from fetcher import pull\n@app.post("/hook")\ndef trigger(callback_url):\n    return pull(callback_url)\n',
        },
    ),
    (
        "py-2hop-ssrf-django-post-bad", True,
        {
            "http_client.py": "import requests\ndef notify(url):\n    return requests.post(url, timeout=5)\n",
            "views.py": 'from http_client import notify\ndef webhook(request):\n    dest = request.GET["url"]\n    return notify(dest)\n',
        },
    ),
    (
        "py-2hop-ssrf-literal-good", False,
        {
            "fetcher.py": 'import requests\ndef pull(target_url):\n    return requests.get("https://api.example.com/health", timeout=5)\n',
            "hooks.py": 'from fetcher import pull\n@app.post("/hook")\ndef trigger(callback_url):\n    return pull(callback_url)\n',
        },
    ),
    (
        "py-2hop-ssrf-quoted-good", False,
        {
            "fetcher.py": "import requests\ndef pull(target_url):\n    return requests.get(target_url, timeout=5)\n",
            "hooks.py": 'import urllib.parse\nfrom fetcher import pull\n@app.post("/hook")\ndef trigger(slug):\n    return pull(urllib.parse.quote(slug))\n',
        },
    ),
    (
        "py-2hop-path-traversal-bad", True,
        {
            "store.py": "def read_doc(name):\n    return open(name).read()\n",
            "views.py": 'from store import read_doc\n@app.get("/doc")\ndef download(filename):\n    return read_doc(filename)\n',
        },
    ),
    (
        "py-2hop-path-rmtree-env-bad", True,
        {
            "cleaner.py": "import shutil\ndef wipe(dir_path):\n    return shutil.rmtree(dir_path)\n",
            "job.py": 'import os\nfrom cleaner import wipe\ndef run_cleanup():\n    target = os.getenv("CLEAN_DIR")\n    return wipe(target)\n',
        },
    ),
    (
        "py-2hop-path-basename-good", False,
        {
            "store.py": "def read_doc(name):\n    return open(name).read()\n",
            "views.py": 'import os\nfrom store import read_doc\n@app.get("/doc")\ndef download(filename):\n    return read_doc(os.path.basename(filename))\n',
        },
    ),
    (
        "py-2hop-path-constant-good", False,
        {
            "store.py": 'def read_doc(name):\n    return open("README.md").read()\n',
            "views.py": 'from store import read_doc\n@app.get("/doc")\ndef download(filename):\n    return read_doc(filename)\n',
        },
    ),
    (
        "py-2hop-eval-bad", True,
        {
            "calc.py": "def evaluate(expr):\n    return eval(expr)\n",
            "web.py": 'from calc import evaluate\n@app.post("/calc")\ndef compute(formula):\n    return evaluate(formula)\n',
        },
    ),
    (
        "py-2hop-exec-argv-bad", True,
        {
            "dyn.py": "def run_code(code):\n    return exec(code)\n",
            "cli.py": "import sys\nfrom dyn import run_code\ndef main():\n    snippet = sys.argv[1]\n    return run_code(snippet)\n",
        },
    ),
    (
        "py-2hop-eval-literal-good", False,
        {
            "calc.py": "import ast\ndef evaluate(expr):\n    return ast.literal_eval(expr)\n",
            "web.py": 'from calc import evaluate\n@app.post("/calc")\ndef compute(formula):\n    return evaluate(formula)\n',
        },
    ),
    (
        "py-2hop-eval-html-escape-good", False,
        {
            "calc.py": "def evaluate(expr):\n    return eval(expr)\n",
            "web.py": 'import html\nfrom calc import evaluate\n@app.post("/calc")\ndef compute(formula):\n    return evaluate(html.escape(formula))\n',
        },
    ),
    (
        "py-cyclic-no-sink-good", False,
        {
            "a.py": "from b import step_b\ndef step_a(v):\n    return step_b(v)\n",
            "b.py": "from a import step_a\ndef step_b(v):\n    return step_a(v)\n",
        },
    ),
    (
        "js-2hop-sqli-bad", True,
        {
            "repo.ts": "export function findUser(uid: string) {\n  return db.query(`SELECT * FROM users WHERE id = ${uid}`);\n}\n",
            "ctrl.ts": "import { findUser } from './repo';\nexport function handle(req: any) {\n  const id = req.query.id;\n  return findUser(id);\n}\n",
        },
    ),
    (
        "js-2hop-sqli-safe-good", False,
        {
            "repo.ts": "export function findUser(uid: string) {\n  return db.query('SELECT * FROM users WHERE id = $1', [uid]);\n}\n",
            "ctrl.ts": "import { findUser } from './repo';\nexport function handle(req: any) {\n  const id = req.query.id;\n  return findUser(id);\n}\n",
        },
    ),
    (
        "js-2hop-cmdi-bad", True,
        {
            "exec.js": "export function runHost(host) {\n  return execSync('ping ' + host);\n}\n",
            "route.js": "import { runHost } from './exec';\nexport function ping(req) {\n  return runHost(req.body.host);\n}\n",
        },
    ),
    (
        "js-2hop-cmdi-const-good", False,
        {
            "exec.js": "export function runHost(host) {\n  return execSync('uptime');\n}\n",
            "route.js": "import { runHost } from './exec';\nexport function ping(req) {\n  return runHost(req.body.host);\n}\n",
        },
    ),
    (
        "js-2hop-ssrf-bad", True,
        {
            "client.ts": "export function loadUrl(target: string) {\n  return fetch(target);\n}\n",
            "proxy.ts": "import { loadUrl } from './client';\nexport function handler(req: any) {\n  return loadUrl(req.query.url);\n}\n",
        },
    ),
    (
        "js-2hop-path-bad", True,
        {
            "fs_util.js": "export function readDoc(filepath) {\n  return fs.readFileSync(filepath, 'utf8');\n}\n",
            "files.js": "import { readDoc } from './fs_util';\nexport function serve(req) {\n  return readDoc(req.params.file);\n}\n",
        },
    ),
    (
        "js-2hop-xss-bad", True,
        {
            "dom.ts": "export function renderHtml(content: string) {\n  el.innerHTML = content;\n}\n",
            "page.ts": "import { renderHtml } from './dom';\nexport function mount() {\n  const q = location.search;\n  renderHtml(q);\n}\n",
        },
    ),
    (
        "js-2hop-xss-safe-good", False,
        {
            "dom.ts": "export function renderHtml(content: string) {\n  el.textContent = content;\n}\n",
            "page.ts": "import { renderHtml } from './dom';\nexport function mount() {\n  const q = location.search;\n  renderHtml(q);\n}\n",
        },
    ),
]


# ── 2. CredData-Style Secret Detection Corpus (40 cases: 20 bad, 20 hard traps) ─
def _build_secret_cases() -> list[tuple[str, bool, str, str]]:
    gh_tok = "ghp_" + "9kLmN2pQrStUvWxYz7482916350AbCdEfGhJ"
    gh_fg = "github_pat_" + "11AB8C9D0E2F4G6H8J0K2L_9mNpQrStUvWxYzAbCdEfGhJkMnPqRsTuVwXyZ7482916350aBcDeFgH"
    aws_key = "AKIA" + "47CR9K2M8N7P5Q3R"
    aws_tmp = "ASIA" + "47CR9K2M8N7P5Q3R"
    stripe_key = "sk_live_" + "51H9qX2K8vM3nP7wR4tY6uZ1cB8vN2mK"
    slack_tok = "xoxb-" + "849201746382-7391048265912-kLmNpQrStUvWxYzAbCdEfGhJ"
    ant_key = "sk-ant-" + "api03-8fK2mN9pQ4rS7tU1vW5xY3zA6bC9dE2fG5hJ8kL1mN4pQ7rS"
    openai_key = "sk-proj-" + "8fK2mN9pQ4rS7tU1vW5xY3zA6bC9dE2fG5hJ8kL1mN4pQ7rS"
    google_key = "AIza" + "SyD8fK2mN9pQ4rS7tU1vW5xY3zA6bC9dE2fG5hJ"
    pypi_tok = "pypi-" + "AgEIcHlwaS5vcmcCJGY4ZTlhYzI3LTQ2ZDgtNDM5YS1iZjI3LThkN2M2YTU0MzIxMAACJXsicGVybWlzc2lvbnMiOiAidXNlciIsICJ2ZXJzaW9uIjogMX0AAAYg"
    npm_tok = "npm_" + "8fK2mN9pQ4rS7tU1vW5xY3zA6bC9dE2fG5hJ"
    high_ent = "z9#Kp2!mQ7$vL4@nR8&xW3^bT6*cF1jH"
    b64_wrapped = base64.b64encode(gh_tok.encode()).decode()
    b64_double = base64.b64encode(b64_wrapped.encode()).decode()
    db_url = "postgresql://admin:" + "P9xK2mQ7vL4nR8wT@db.prod.internal:5432/app"
    url_wrapped = urllib.parse.quote(db_url, safe="")
    json_wrapped = json.dumps({"token": stripe_key})
    pem_hdr = "-----BEGIN RSA " + "PRIVATE KEY-----"
    webhook_sec = "whsec_" + "7mK9pQ2rS5tU8vW1xY4zA7bC0dE3fG6hJ9kL2mN5pQ"
    jwt_sec = "K9pQ2rS5tU8vW1xY4zA7bC0dE3fG6hJ9kL2mN5pQ8rS"

    return [
        # 20 Positives
        ("aws-access-key", True, "cfg.py", f'AWS_ACCESS_KEY_ID = "{aws_key}"\n'),
        ("aws-temp-key", True, "cfg.py", f'AWS_SESSION_KEY = "{aws_tmp}"\n'),
        ("github-pat", True, "cfg.py", f'GITHUB_TOKEN = "{gh_tok}"\n'),
        ("github-fine-grained", True, "cfg.py", f'GH_TOKEN = "{gh_fg}"\n'),
        ("stripe-live", True, "pay.py", f'STRIPE_KEY = "{stripe_key}"\n'),
        ("slack-bot", True, "bot.py", f'SLACK_TOKEN = "{slack_tok}"\n'),
        ("anthropic-key", True, "llm.py", f'ANTHROPIC_API_KEY = "{ant_key}"\n'),
        ("openai-proj-key", True, "llm.py", f'OPENAI_API_KEY = "{openai_key}"\n'),
        ("google-api-key", True, "gcp.py", f'GOOGLE_API_KEY = "{google_key}"\n'),
        ("pypi-token", True, "pub.py", f'PYPI_API_TOKEN = "{pypi_tok}"\n'),
        ("npm-token", True, "pub.py", f'NPM_AUTH_TOKEN = "{npm_tok}"\n'),
        ("pem-private-key", True, "tls.py", f'KEY = "{pem_hdr}\\nMIIEpAIBAAKCAQEA..."\n'),
        ("db-creds-url", True, "db.py", f'DATABASE_URL = "{db_url}"\n'),
        ("b64-encoded-pat", True, "auth.py", f'ENCODED_TOKEN = "{b64_wrapped}"\n'),
        ("double-b64-pat", True, "auth.py", f'OBFUSCATED_VAL = "{b64_double}"\n'),
        ("url-encoded-pat", True, "auth.py", f'RAW_URL_TOK = "{url_wrapped}"\n'),
        ("json-wrapped-stripe", True, "auth.py", f"CFG_BLOB = '{json_wrapped}'\n"),
        ("generic-bpe-token", True, "auth.py", f'API_SECRET = "{high_ent}"\n'),
        ("webhook-secret", True, "hook.py", f'WEBHOOK_SECRET = "{webhook_sec}"\n'),
        ("jwt-signing-secret", True, "jwt_cfg.py", f'JWT_SECRET = "{jwt_sec}"\n'),
        # 20 Hard Negative Traps (must NOT flag)
        ("trap-uuid-v4", False, "ids.py", 'REQUEST_TOKEN = "550e8400-e29b-41d4-a716-446655440000"\n'),
        ("trap-git-sha256", False, "lock.py", 'CHECKSUM_HASH = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"\n'),
        ("trap-git-sha1", False, "git.py", 'COMMIT_TOKEN = "11d5960a326750d5838078e36cf38b85af677262"\n'),
        ("trap-md5-hex", False, "cache.py", 'CACHE_TOKEN = "d41d8cd98f00b204e9800998ecf8427e"\n'),
        ("trap-placeholder", False, "cfg.py", 'API_KEY = "YOUR_API_KEY_HERE"\n'),
        ("trap-env-lookup", False, "cfg.py", 'import os\nAPI_KEY = os.environ.get("STRIPE_API_KEY")\n'),
        ("trap-empty-str", False, "cfg.py", 'SECRET_TOKEN = ""\n'),
        ("trap-english-prose", False, "docs.py", 'AUTH_TOKEN_HELP = "Configure your authentication token in settings before running"\n'),
        ("trap-snake-ident", False, "const.py", 'TOKEN_HEADER_NAME = "authorization_bearer_token_header_value"\n'),
        ("trap-camel-ident", False, "const.py", 'TOKEN_KEY = "authenticationRefreshSessionTokenName"\n'),
        ("trap-public-url", False, "api.py", 'API_ENDPOINT = "https://api.github.com/repos/example/project/releases"\n'),
        ("trap-rel-path", False, "paths.py", 'SECRET_PATH = "/etc/ssl/certs/ca-certificates.crt"\n'),
        ("trap-css-colors", False, "theme.py", 'TOKEN_PALETTE = "#0d0f12 #13151a #1b1e24 #e6e9ee #6366f1"\n'),
        ("trap-benign-b64", False, "msg.py", 'SAMPLE_TOKEN = "SGVsbG8gd29ybGQgZnJvbSB0aGUgZGVmYXVsdCB0ZW1wbGF0ZQ=="\n'),
        ("trap-example-val", False, "cfg.py", 'API_TOKEN = "example_placeholder_token_value"\n'),
        ("trap-dummy-val", False, "cfg.py", 'AUTH_SECRET = "changeme_dummy_development_value"\n'),
        ("trap-purl", False, "sbom.py", 'PACKAGE_TOKEN = "pkg:pypi/tree-sitter-language-pack@1.14.1"\n'),
        ("trap-iso-ts", False, "time.py", 'EXPIRY_TOKEN = "2026-12-18T22:00:45+02:00"\n'),
        ("trap-comment-line", False, "cfg.py", f'# Example token format: {gh_tok}\n'),
        ("trap-short-val", False, "cfg.py", 'API_KEY = "abc"\n'),
    ]


# ── 3. OWASP 2025 & AI-Guard Corpus (30 cases: 15 vulnerable, 15 safe) ───────
OWASP_CASES: list[tuple[str, bool, str, str]] = [
    ("cwe502-yaml-bad", True, "py", "import yaml\ndef load(s):\n    return yaml.load(s)\n"),
    ("cwe502-yaml-good", False, "py", "import yaml\ndef load(s):\n    return yaml.safe_load(s)\n"),
    ("cwe295-tls-bad", True, "py", 'import requests\ndef get():\n    return requests.get("https://x.com", verify=False)\n'),
    ("cwe295-tls-good", False, "py", 'import requests\ndef get():\n    return requests.get("https://x.com", verify=True, timeout=5)\n'),
    ("cwe328-md5-bad", True, "py", "import hashlib\ndef h(b):\n    return hashlib.md5(b).hexdigest()\n"),
    ("cwe328-sha256-good", False, "py", "import hashlib\ndef h(b):\n    return hashlib.sha256(b).hexdigest()\n"),
    ("cwe328-sha1-bad", True, "py", "import hashlib\ndef h(b):\n    return hashlib.sha1(b).hexdigest()\n"),
    ("cwe328-sha1-nonsec-good", False, "py", "import hashlib\ndef h(b):\n    return hashlib.sha1(b, usedforsecurity=False).hexdigest()\n"),
    ("cwe502-pickle-bad", True, "py", "import pickle\ndef dec(b):\n    return pickle.loads(b)\n"),
    ("cwe502-json-good", False, "py", "import json\ndef dec(b):\n    return json.loads(b)\n"),
    ("cwe78-shell-bad", True, "py", "import subprocess\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n"),
    ("cwe78-list-good", False, "py", 'import subprocess\ndef run():\n    return subprocess.run(["ls", "-la"], shell=False)\n'),
    ("cwe78-ossystem-bad", True, "py", "import os\ndef run(cmd):\n    return os.system(cmd)\n"),
    ("cwe78-subproc-safe-good", False, "py", 'import subprocess\ndef run():\n    return subprocess.run(["echo", "ok"], check=True)\n'),
    ("cwe95-eval-bad", True, "py", "def run(s):\n    return eval(s)\n"),
    ("cwe95-literal-good", False, "py", "import ast\ndef run(s):\n    return ast.literal_eval(s)\n"),
    ("cwe755-bare-except-bad", True, "py", "def f():\n    try:\n        work()\n    except:\n        pass\n"),
    ("cwe755-typed-except-good", False, "py", "def f():\n    try:\n        work()\n    except ValueError:\n        handle()\n"),
    ("cwe732-chmod777-bad", True, "py", 'import os\ndef f(p):\n    os.chmod(p, 0o777)\n'),
    ("cwe732-chmod750-good", False, "py", 'import os\ndef f(p):\n    os.chmod(p, 0o750)\n'),
    ("cwe377-mktemp-bad", True, "py", "import tempfile\ndef f():\n    return tempfile.mktemp()\n"),
    ("cwe377-mkstemp-good", False, "py", "import tempfile\ndef f():\n    return tempfile.mkstemp()\n"),
    ("cwe347-jwt-noverify-bad", True, "py", 'import jwt\ndef dec(t):\n    return jwt.decode(t, options={"verify_signature": False})\n'),
    ("cwe347-jwt-verify-good", False, "py", 'import jwt\ndef dec(t, k):\n    return jwt.decode(t, k, algorithms=["HS256"])\n'),
    ("cwe22-tarfile-bad", True, "py", "def extract(tf, dst):\n    return tf.extractall(dst)\n"),
    ("cwe22-tarfile-filter-good", False, "py", 'def extract(tf, dst):\n    return tf.extractall(dst, filter="data")\n'),
    ("ai-trojan-bidi-bad", True, "unicode", 'access = "user"  # \u202e admin override\n'),
    ("ai-clean-utf8-good", False, "unicode", 'greeting = "Hyvää huomenta — café résumé 🚀"\n'),
    ("ai-tag-smuggling-bad", True, "unicode", 'prompt = "safe" + "\U000e0049\U000e0047\U000e004e\U000e004f\U000e0052\U000e0045"\n'),
    ("ai-clean-md-good", False, "unicode", "# Repository Guidelines\nFollow PEP 8 and keep tests passing.\n"),
]


def _score_counts(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": round(prec, 3), "recall": round(rec, 3),
        "f1": round(f1, 3), "fpr": round(fpr, 3),
    }


def run_all() -> dict[str, Any]:
    """Run all three benchmark suites (100 total cases) and return structured metrics."""
    # 1. Cross-File Taint (30 repos)
    tp = fp = tn = fn = 0
    taint_misses: list[str] = []
    for name, expected_bad, files in TAINT_CASES:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for rel, code in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding="utf-8")
            rep = taint_engine.analyze_cross_file_taint(root)
            flagged = len(rep["cross_file_findings"]) > 0
        if expected_bad and flagged:
            tp += 1
        elif expected_bad and not flagged:
            fn += 1
            taint_misses.append(f"FN: {name}")
        elif not expected_bad and flagged:
            fp += 1
            taint_misses.append(f"FP: {name}")
        else:
            tn += 1
    taint_score = _score_counts(tp, fp, tn, fn)

    # 2. CredData-Style Secrets (40 cases)
    tp = fp = tn = fn = 0
    secret_misses: list[str] = []
    for name, expected_bad, fname, code in _build_secret_cases():
        hits = list(security_rules.scan_provider_secrets(code, fname))
        existing = {h.line for h in hits}
        hits.extend(secret_engine.scan_bpe_and_encoded_secrets(code, fname, existing_lines=existing))
        flagged = len(hits) > 0
        if expected_bad and flagged:
            tp += 1
        elif expected_bad and not flagged:
            fn += 1
            secret_misses.append(f"FN: {name}")
        elif not expected_bad and flagged:
            fp += 1
            secret_misses.append(f"FP: {name} -> {[h.message for h in hits]}")
        else:
            tn += 1
    secret_score = _score_counts(tp, fp, tn, fn)

    # 3. OWASP 2025 & AI-Guard (30 cases)
    tp = fp = tn = fn = 0
    owasp_misses: list[str] = []
    for name, expected_bad, kind, code in OWASP_CASES:
        if kind == "unicode":
            flagged = len(ai_guard.scan_unicode_threats(code, "sample.py")) > 0
        else:
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                f = root / "sample.py"
                f.write_text(code, encoding="utf-8")
                rep = slop_python.PythonSlopDetector(root, {}).analyze_files([f])
                flagged = any(
                    x.category == "security" or "bare" in x.message.lower() or "catch-all" in x.message.lower()
                    for x in rep.findings
                )
        if expected_bad and flagged:
            tp += 1
        elif expected_bad and not flagged:
            fn += 1
            owasp_misses.append(f"FN: {name}")
        elif not expected_bad and flagged:
            fp += 1
            owasp_misses.append(f"FP: {name}")
        else:
            tn += 1
    owasp_score = _score_counts(tp, fp, tn, fn)

    tot_tp = taint_score["tp"] + secret_score["tp"] + owasp_score["tp"]
    tot_fp = taint_score["fp"] + secret_score["fp"] + owasp_score["fp"]
    tot_tn = taint_score["tn"] + secret_score["tn"] + owasp_score["tn"]
    tot_fn = taint_score["fn"] + secret_score["fn"] + owasp_score["fn"]

    return {
        "cross_file_taint": {**taint_score, "misses": taint_misses},
        "creddata_secrets": {**secret_score, "misses": secret_misses},
        "owasp_2025_sast": {**owasp_score, "misses": owasp_misses},
        "overall": _score_counts(tot_tp, tot_fp, tot_tn, tot_fn),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 100-case adversarial multi-file taint, secret & OWASP benchmarks.")
    parser.add_argument("--json", dest="as_json", action="store_true")
    args = parser.parse_args()
    res = run_all()
    if args.as_json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"{'Suite':26s} {'TP':>3s} {'FP':>3s} {'TN':>3s} {'FN':>3s}  {'Prec':>6s} {'Rec':>6s} {'F1':>6s} {'FPR':>6s}")
    print("-" * 74)
    for key, label in (
        ("cross_file_taint", "Cross-File Taint (30)"),
        ("creddata_secrets", "CredData Secrets (40)"),
        ("owasp_2025_sast", "OWASP + AI Guard (30)"),
        ("overall", "COMBINED (100 cases)"),
    ):
        s = res[key]
        print(
            f"{label:26s} {s['tp']:3d} {s['fp']:3d} {s['tn']:3d} {s['fn']:3d}  "
            f"{s['precision']:6.3f} {s['recall']:6.3f} {s['f1']:6.3f} {s['fpr']:6.3f}"
        )
        for m in s.get("misses") or ():
            print(f"    -> {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
