#!/usr/bin/env python3
"""Comprehensive positive & negative test suite for repo-guard v4.0 Polyglot Stack-Graph Taint Engine."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import polyglot_taint as pt  # noqa: E402
import ts_engine  # noqa: E402


def _write_files(root: pathlib.Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


class TestPythonEcosystemAndPrecision(unittest.TestCase):
    """Python FastAPI Depends/yield, Django/SQLAlchemy, field-sensitive self.<attr> & MRO, kind-scoped sanitizers."""

    def test_fastapi_recursive_depends_yield_cross_file_sqli_flagged(self) -> None:
        files = {
            "deps/raw.py": (
                "from fastapi import Request\n"
                "def get_raw_query(request: Request):\n"
                "    yield request.query_params['q']\n"
            ),
            "deps/auth.py": (
                "from typing import Annotated\n"
                "from fastapi import Depends\n"
                "from deps.raw import get_raw_query\n"
                "def get_search_term(q: Annotated[str, Depends(get_raw_query)]):\n"
                "    return q\n"
            ),
            "services/db.py": (
                "def run_query(cursor, term: str):\n"
                "    cursor.execute(f\"SELECT * FROM items WHERE name = '{term}'\")\n"
            ),
            "routes/search.py": (
                "from fastapi import APIRouter, Depends\n"
                "from deps.auth import get_search_term\n"
                "from services.db import run_query\n"
                "router = APIRouter()\n"
                "@router.get('/items')\n"
                "def search_items(cursor, term: str = Depends(get_search_term)):\n"
                "    return run_query(cursor, term)\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res = pt.analyze_polyglot_taint(root)
            sqli = [f for f in res["findings"] if f["cwe"] == "CWE-89"]
            self.assertGreaterEqual(len(sqli), 1)
            self.assertGreaterEqual(res["cross_file_count"], 1)
            trace = sqli[0]["taint_trace"]
            self.assertTrue(all({"file", "line", "symbol", "role"} <= set(h) for h in trace))
            trace_files = {h["file"] for h in trace}
            self.assertIn("services/db.py", trace_files)
            self.assertTrue("deps/raw.py" in trace_files or "deps/auth.py" in trace_files)

    def test_sqlalchemy_and_django_parameterized_clean_vs_unsafe_flagged(self) -> None:
        safe_files = {
            "app/safe_views.py": (
                "from sqlalchemy import text\n"
                "def django_safe(request, User, cursor):\n"
                "    q = request.GET['q']\n"
                "    User.objects.filter(username=q)\n"
                "    User.objects.raw('SELECT * FROM auth_user WHERE username = %s', [q])\n"
                "    cursor.execute('SELECT * FROM auth_user WHERE username = %s', [q])\n"
                "def sqlalchemy_safe(request, session):\n"
                "    uid = request.query_params['id']\n"
                "    stmt = text('SELECT * FROM users WHERE id = :id')\n"
                "    session.execute(stmt, {'id': uid})\n"
                "    session.execute(text('SELECT * FROM users WHERE id = :id'), {'id': uid})\n"
            ),
        }
        unsafe_files = {
            "app/unsafe_views.py": (
                "from sqlalchemy import text\n"
                "from django.db.models.expressions import RawSQL\n"
                "from django.utils.safestring import mark_safe\n"
                "def django_raw_sqli(request, User):\n"
                "    q = request.GET['q']\n"
                "    User.objects.raw(f\"SELECT * FROM users WHERE name = '{q}'\")\n"
                "    User.objects.extra(where=[f\"name = '{q}'\"])\n"
                "    RawSQL(f\"SELECT {q}\", [])\n"
                "    return mark_safe(f'<b>{q}</b>')\n"
                "def sqlalchemy_interp(request, session):\n"
                "    uid = request.query_params['id']\n"
                "    session.execute(text(f'SELECT * FROM users WHERE id = {uid}'))\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp_safe, tempfile.TemporaryDirectory() as tmp_bad:
            _write_files(pathlib.Path(tmp_safe), safe_files)
            res_safe = pt.analyze_polyglot_taint(tmp_safe)
            self.assertEqual(res_safe["findings"], [])

            _write_files(pathlib.Path(tmp_bad), unsafe_files)
            res_bad = pt.analyze_polyglot_taint(tmp_bad)
            cwes = {f["cwe"] for f in res_bad["findings"]}
            self.assertIn("CWE-89", cwes)
            self.assertIn("CWE-79", cwes)

    def test_field_sensitive_self_safe_vs_dirty_and_mro(self) -> None:
        safe_only_files = {
            "svc/base.py": (
                "class BaseRepo:\n"
                "    def __init__(self, user_input: str):\n"
                "        self.dirty = user_input\n"
                "        self.safe = 'fixed_constant'\n"
            ),
            "svc/child.py": (
                "from svc.base import BaseRepo\n"
                "class ChildRepo(BaseRepo):\n"
                "    def run_safe(self, cursor):\n"
                "        cursor.execute(f\"SELECT * FROM t WHERE k = '{self.safe}'\")\n"
                "    def run_dirty(self, cursor):\n"
                "        cursor.execute(f\"SELECT * FROM t WHERE k = '{self.dirty}'\")\n"
            ),
            "routes/api.py": (
                "from fastapi import APIRouter\n"
                "from svc.child import ChildRepo\n"
                "router = APIRouter()\n"
                "@router.get('/safe')\n"
                "def safe_endpoint(q: str, cursor):\n"
                "    repo = ChildRepo(q)\n"
                "    repo.run_safe(cursor)\n"
            ),
        }
        dirty_files = {
            **safe_only_files,
            "routes/api.py": (
                "from fastapi import APIRouter\n"
                "from svc.child import ChildRepo\n"
                "router = APIRouter()\n"
                "@router.get('/dirty')\n"
                "def dirty_endpoint(q: str, cursor):\n"
                "    repo = ChildRepo(q)\n"
                "    repo.run_dirty(cursor)\n"
            ),
        }
        with tempfile.TemporaryDirectory() as t_safe, tempfile.TemporaryDirectory() as t_dirty:
            _write_files(pathlib.Path(t_safe), safe_only_files)
            g_base = pt.build_file_stack_graph(pathlib.Path(t_safe) / "svc/base.py", pathlib.Path(t_safe))
            assert g_base is not None
            init_sum = g_base.summaries[0]
            self.assertIn("self.dirty", init_sum.param_to_attr.get(1, []))
            self.assertNotIn("self.safe", init_sum.param_to_attr.get(1, []))

            res_safe = pt.analyze_polyglot_taint(t_safe)
            self.assertEqual(res_safe["findings"], [], f"False positive on self.safe: {res_safe['findings']}")

            _write_files(pathlib.Path(t_dirty), dirty_files)
            res_dirty = pt.analyze_polyglot_taint(t_dirty)
            sqli = [f for f in res_dirty["findings"] if f["cwe"] == "CWE-89"]
            self.assertGreaterEqual(len(sqli), 1)
            self.assertGreaterEqual(res_dirty["cross_file_count"], 1)

    def test_kind_scoped_sanitizers_local_and_cross_file_tito(self) -> None:
        files = {
            "app/cleaners.py": (
                "import html\n"
                "def escape_for_html(text: str) -> str:\n"
                "    return html.escape(text)\n"
            ),
            "app/sinks.py": (
                "from django.utils.safestring import mark_safe\n"
                "def render_html(val: str):\n"
                "    return mark_safe(val)\n"
                "def run_sql(cursor, val: str):\n"
                "    cursor.execute(f\"SELECT * FROM users WHERE name = '{val}'\")\n"
            ),
            "app/views.py": (
                "import html\n"
                "import os\n"
                "import shlex\n"
                "from django.utils.safestring import mark_safe\n"
                "from app.cleaners import escape_for_html\n"
                "from app.sinks import render_html, run_sql\n"
                "def html_escaped_xss_is_clean(request):\n"
                "    q = request.GET['q']\n"
                "    safe_html = html.escape(q)\n"
                "    return mark_safe(safe_html)\n"
                "def html_escaped_sqli_still_flagged(request, cursor):\n"
                "    q = request.GET['q']\n"
                "    still_sqli = html.escape(q)\n"
                "    cursor.execute(f\"SELECT * FROM users WHERE name = '{still_sqli}'\")\n"
                "def shlex_quoted_cmdi_is_clean(request):\n"
                "    q = request.GET['q']\n"
                "    safe_cmd = shlex.quote(q)\n"
                "    os.system(f'echo {safe_cmd}')\n"
                "def cross_file_tito_san(request, cursor):\n"
                "    q = request.GET['q']\n"
                "    cleaned = escape_for_html(q)\n"
                "    render_html(cleaned)\n"
                "    run_sql(cursor, cleaned)\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            cwes = [f["cwe"] for f in res["findings"]]
            self.assertNotIn("CWE-79", cwes, f"html.escape (local & cross-file) must clear XSS: {res['findings']}")
            self.assertNotIn("CWE-78", cwes, "shlex.quote must clear CMDi")
            self.assertEqual(cwes.count("CWE-89"), 2, f"html.escape must NOT clear SQLi: {res['findings']}")


@unittest.skipUnless(ts_engine.HAS_TS, "Tree-sitter language pack required")
class TestTypeScriptAndNextJs(unittest.TestCase):
    """TS tsconfig @/* + barrel index.ts cross-file taint, Next.js 'use server' and 'use client' boundaries."""

    def test_tsconfig_alias_and_barrel_reexport_and_cycle_safety(self) -> None:
        files = {
            "tsconfig.json": (
                "{\n"
                "  // JSONC comment supported\n"
                '  "compilerOptions": {\n'
                '    "baseUrl": ".",\n'
                '    "paths": { "@/*": ["src/*"] },\n'
                "  },\n"
                "}\n"
            ),
            "src/db/queries.ts": (
                "export function runUserQuery(pool: any, name: string) {\n"
                "  return pool.query(`SELECT * FROM users WHERE name = '${name}'`);\n"
                "}\n"
            ),
            "src/db/barrel_a.ts": 'export * from "./barrel_b";\nexport * from "./queries";\n',
            "src/db/barrel_b.ts": 'export * from "./barrel_a";\n',
            "src/db/index.ts": 'export * from "./barrel_a";\n',
            "src/app/api/users/route.ts": (
                'import { runUserQuery } from "@/db";\n'
                "export async function POST(req: Request) {\n"
                "  // Commented sink should NEVER trigger (real Tree-sitter AST, zero regex!)\n"
                "  // eval(req.body)\n"
                "  const { name } = await req.json();\n"
                "  return runUserQuery(globalPool, name);\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            cwes = [f["cwe"] for f in res["findings"]]
            self.assertIn("CWE-89", cwes, f"Expected cross-file TS SQLi via @/ + star barrel: {res}")
            self.assertNotIn("CWE-95", cwes, "Commented eval(req.body) must NOT trigger under Tree-sitter AST")
            self.assertGreaterEqual(res["cross_file_count"], 1)

    def test_nextjs_use_server_unauth_and_unvalidated_vs_auth_zod_clean(self) -> None:
        unauth_action = {
            "src/app/actions.ts": (
                '"use server";\n'
                "export async function deleteAccount(userId: string) {\n"
                "  await prisma.user.delete({ where: { id: userId } });\n"
                "}\n"
            ),
        }
        unvalidated_action = {
            "src/app/actions.ts": (
                '"use server";\n'
                "export async function renameAccount(name: string) {\n"
                "  const session = await auth();\n"
                "  if (!session) throw new Error('Unauthorized');\n"
                "  await prisma.user.update({ where: { id: session.id }, data: { name } });\n"
                "}\n"
            ),
        }
        good_action = {
            "src/app/actions.ts": (
                '"use server";\n'
                "export async function updateProfile(rawInput: unknown) {\n"
                "  const session = await getServerSession();\n"
                "  if (!session) { throw new Error('Unauthorized'); }\n"
                "  const parsed = ProfileSchema.parse(rawInput);\n"
                "  await prisma.user.update({ where: { id: parsed.id }, data: { bio: parsed.bio } });\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2, tempfile.TemporaryDirectory() as t3:
            _write_files(pathlib.Path(t1), unauth_action)
            r1 = pt.analyze_polyglot_taint(t1)
            self.assertTrue(any(f["rule_id"] == "repo-guard/taint/nextjs-unauth-server-action" for f in r1["findings"]))

            _write_files(pathlib.Path(t2), unvalidated_action)
            r2 = pt.analyze_polyglot_taint(t2)
            self.assertTrue(any(f["rule_id"] == "repo-guard/taint/nextjs-unvalidated-server-action" for f in r2["findings"]))

            _write_files(pathlib.Path(t3), good_action)
            r3 = pt.analyze_polyglot_taint(t3)
            self.assertEqual(r3["findings"], [], f"Expected clean auth+zod Server Action: {r3['findings']}")

    def test_nextjs_use_client_non_public_secret_leak_flagged_public_clean(self) -> None:
        files = {
            "src/components/BadWidget.tsx": (
                '"use client";\n'
                'import { fetchSecret } from "@/server/dal";\n'
                "export function BadWidget() {\n"
                "  const secret = process.env.STRIPE_SECRET_KEY;\n"
                "  const pub = process.env.NEXT_PUBLIC_API_URL;\n"
                "  return <div>{secret}{pub}</div>;\n"
                "}\n"
            ),
            "src/components/GoodWidget.tsx": (
                '"use client";\n'
                "export function GoodWidget() {\n"
                "  const pub = process.env.NEXT_PUBLIC_APP_NAME;\n"
                "  return <span>{pub}</span>;\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            rules = {f["rule_id"] for f in res["findings"]}
            self.assertIn("repo-guard/taint/nextjs-client-secret-leak", rules)
            self.assertIn("repo-guard/taint/nextjs-client-server-import", rules)
            self.assertEqual([f for f in res["findings"] if f["file"].endswith("GoodWidget.tsx")], [])


@unittest.skipUnless(ts_engine.HAS_TS, "Tree-sitter language pack required")
class TestGoAndRustPolyglot(unittest.TestCase):
    """Go go.mod cross-package taint vs html/template/parameterized SQL, Rust Axum/Actix/Rocket."""

    def test_go_mod_cross_package_cmdi_sqli_path_vs_html_template_and_param_sql_clean(self) -> None:
        files = {
            "go.mod": "module github.com/acme/demo\n\ngo 1.22\n",
            "internal/runner/exec.go": (
                "package runner\n"
                'import (\n    "database/sql"\n    "fmt"\n    "os/exec"\n    "path/filepath"\n)\n'
                "func RunShell(arg string) error {\n"
                '    return exec.Command("sh", "-c", arg).Run()\n'
                "}\n"
                "func BadSQL(db *sql.DB, name string) {\n"
                '    q := fmt.Sprintf("SELECT * FROM u WHERE n = \'%s\'", name)\n'
                "    db.Query(q)\n"
                "}\n"
                "func SafeSQL(db *sql.DB, name string) {\n"
                '    db.Query("SELECT * FROM u WHERE n = $1", name)\n'
                "}\n"
                "func ReadUntrusted(p string) string {\n"
                '    return filepath.Join("/srv/data", p)\n'
                "}\n"
            ),
            "internal/render/safe.go": (
                "package render\n"
                'import (\n    "html/template"\n    "net/http"\n)\n'
                "func RenderSafe(w http.ResponseWriter, name string) {\n"
                '    t := template.Must(template.New("p").Parse("<p>{{.}}</p>"))\n'
                "    t.Execute(w, name)\n"
                "}\n"
            ),
            "internal/web/handler.go": (
                "package web\n"
                'import (\n'
                '    "database/sql"\n'
                '    "net/http"\n'
                '    "github.com/gin-gonic/gin"\n'
                '    "github.com/acme/demo/internal/runner"\n'
                '    "github.com/acme/demo/internal/render"\n'
                ")\n"
                "func Handle(c *gin.Context, w http.ResponseWriter, db *sql.DB) {\n"
                '    q := c.Query("cmd")\n'
                "    runner.RunShell(q)\n"
                "    runner.BadSQL(db, q)\n"
                "    runner.SafeSQL(db, q)\n"
                "    runner.ReadUntrusted(q)\n"
                "    render.RenderSafe(w, q)\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            cwes = [f["cwe"] for f in res["findings"]]
            self.assertIn("CWE-78", cwes)
            self.assertEqual(cwes.count("CWE-89"), 1, f"Only BadSQL (not SafeSQL) should flag: {res['findings']}")
            self.assertIn("CWE-22", cwes)
            self.assertNotIn("CWE-79", cwes, "html/template must stay clean")
            self.assertGreaterEqual(res["cross_file_count"], 3)

    def test_go_text_template_flagged_xss(self) -> None:
        files = {
            "go.mod": "module github.com/acme/tpl\n\ngo 1.22\n",
            "main.go": (
                "package main\n"
                'import (\n    "net/http"\n    "text/template"\n)\n'
                "func Handler(w http.ResponseWriter, r *http.Request) {\n"
                '    name := r.FormValue("name")\n'
                '    t := template.Must(template.New("p").Parse("<h1>{{.}}</h1>"))\n'
                "    t.Execute(w, name)\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            self.assertIn("CWE-79", {f["cwe"] for f in res["findings"]})

    def test_rust_axum_actix_rocket_command_sql_path_and_unsafe(self) -> None:
        files = {
            "Cargo.toml": '[package]\nname = "demo"\nversion = "0.1.0"\n',
            "src/runner.rs": (
                "use std::process::Command;\n"
                "pub fn exec_tool(arg: String) {\n"
                '    let mut cmd = Command::new("sh");\n'
                "    cmd.arg(arg);\n"
                "}\n"
                "pub fn raw_ffi(arg: String) {\n"
                "    unsafe { libc_sink(arg.as_ptr()); }\n"
                "}\n"
                "pub fn bad_sql(id: String) {\n"
                '    let q = format!("SELECT * FROM users WHERE id = {}", id);\n'
                "    sqlx::query(&q);\n"
                "}\n"
                "pub fn safe_sql(id: String) {\n"
                '    sqlx::query("SELECT * FROM users WHERE id = $1").bind(id);\n'
                "}\n"
            ),
            "src/main.rs": (
                "mod runner;\n"
                "use axum::extract::Query;\n"
                "use actix_web::web;\n"
                "use crate::runner::{exec_tool, raw_ffi, bad_sql, safe_sql};\n"
                "pub async fn axum_search(Query(params): Query<SearchParams>) {\n"
                "    exec_tool(params.cmd);\n"
                "    raw_ffi(params.buf);\n"
                "}\n"
                "pub async fn actix_user(q: web::Query<UserQ>) {\n"
                "    bad_sql(q.id.clone());\n"
                "    safe_sql(q.id.clone());\n"
                "}\n"
                '#[get("/read/<name>")]\n'
                "pub fn rocket_read(name: String) {\n"
                "    let _ = std::fs::read_to_string(name);\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            cwes = [f["cwe"] for f in res["findings"]]
            self.assertIn("CWE-78", cwes)
            self.assertIn("CWE-242", cwes)
            self.assertEqual(cwes.count("CWE-89"), 1, f"Only bad_sql (not safe_sql) should flag: {res['findings']}")
            self.assertIn("CWE-22", cwes)
            self.assertGreaterEqual(res["cross_file_count"], 3)


class TestBoundaryHonestyAndSolverBounds(unittest.TestCase):
    """Boundary Honesty unresolved_calls/call_resolution_pct, cyclic call safety, incremental hashes."""

    def test_boundary_honesty_reports_unresolved_calls_and_resolution_pct(self) -> None:
        files = {
            "svc/worker.py": "def known_helper(x: str) -> str:\n    return x\n",
            "app/entry.py": (
                "from svc.worker import known_helper\n"
                "from external_plugin.magic import mystery_dispatch\n"
                "def run_flow(obj, name: str, payload: str):\n"
                "    a = known_helper(payload)\n"
                "    b = mystery_dispatch(a)\n"
                "    fn = getattr(obj, name)\n"
                "    return fn(b)\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res = pt.analyze_polyglot_taint(root)
            self.assertGreaterEqual(res["unresolved_calls_count"], 1)
            self.assertLess(res["call_resolution_pct"], 100.0)
            self.assertGreater(res["call_resolution_pct"], 0.0)
            bh = res["boundary_honesty"]
            self.assertEqual(bh["unresolved_calls_count"], res["unresolved_calls_count"])
            self.assertEqual(bh["call_resolution_pct"], res["call_resolution_pct"])
            self.assertGreaterEqual(bh["total_warnings"], 1)

            g1 = pt.build_file_stack_graph(root / "svc/worker.py", root)
            assert g1 is not None
            h1 = g1.content_hash
            (root / "svc/worker.py").write_text("def known_helper(x: str) -> str:\n    return x.strip()\n", encoding="utf-8")
            g2 = pt.build_file_stack_graph(root / "svc/worker.py", root)
            assert g2 is not None
            self.assertNotEqual(h1, g2.content_hash)

    def test_cyclic_call_graph_terminates_cleanly(self) -> None:
        files = {
            "app/a.py": "from app.b import fb\ndef fa(x: str):\n    return fb(x)\n",
            "app/b.py": "from app.a import fa\ndef fb(x: str):\n    return fa(x)\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp, max_hops=6, max_iters=3)
            self.assertEqual(res["files_scanned"], 2)
            self.assertEqual(res["findings"], [])

    def test_go_echo_fiber_sources_and_filepath_base_sanitizer(self) -> None:
        if not ts_engine.HAS_TS:
            self.skipTest("Tree-sitter required")
        files = {
            "go.mod": "module github.com/acme/ef\n\ngo 1.22\n",
            "main.go": (
                "package main\n"
                'import (\n    "os"\n    "os/exec"\n    "path/filepath"\n)\n'
                "func EchoHandler(c echo.Context) {\n"
                '    cmd := c.QueryParam("c")\n'
                '    exec.Command("sh", "-c", cmd).Run()\n'
                "}\n"
                "func FiberSafePath(c *fiber.Ctx) {\n"
                '    fname := filepath.Base(c.Params("file"))\n'
                '    os.ReadFile(filepath.Join("/srv/safe", fname))\n'
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res = pt.analyze_polyglot_taint(tmp)
            cwes = [f["cwe"] for f in res["findings"]]
            self.assertIn("CWE-78", cwes)
            self.assertNotIn("CWE-22", cwes, "filepath.Base must sanitize path traversal")

    def test_nextjs_route_get_searchparams_cross_file_ssrf_and_dataclass_contract(self) -> None:
        if not ts_engine.HAS_TS:
            self.skipTest("Tree-sitter required")
        files = {
            "tsconfig.json": '{"compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}}',
            "src/lib/http.ts": (
                "export async function fetchRemote(targetUrl: string) {\n"
                "  return fetch(targetUrl);\n"
                "}\n"
            ),
            "src/app/api/proxy/route.ts": (
                'import { fetchRemote } from "@/lib/http";\n'
                "export async function GET(request: Request) {\n"
                "  const url = request.nextUrl.searchParams.get('url');\n"
                "  return fetchRemote(url);\n"
                "}\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_files(root, files)
            res = pt.analyze_polyglot_taint(root)
            ssrf = [f for f in res["findings"] if f["cwe"] == "CWE-918"]
            self.assertGreaterEqual(len(ssrf), 1)
            self.assertGreaterEqual(res["cross_file_count"], 1)
            for field_name in ("severity", "category", "rule_id", "cwe", "owasp", "message", "file", "line", "confidence", "remediation", "taint_trace"):
                self.assertIn(field_name, ssrf[0])

            g = pt.build_file_stack_graph(root / "src/lib/http.ts", root)
            assert g is not None
            s = g.summaries[0]
            for attr in ("symbol_id", "file", "line", "lang", "params", "param_to_return", "param_to_attr", "param_to_sink", "source_to_return", "sanitizers", "calls", "unresolved_calls"):
                self.assertTrue(hasattr(s, attr), f"Missing FunctionTaintSummary.{attr}")
            self.assertEqual(s.symbol_id, "src/lib/http.ts::fetchRemote")

    def test_max_hops_bound_enforced(self) -> None:
        files = {
            "p/s3.py": "def sink_fn(cursor, v):\n    cursor.execute(f'SELECT {v}')\n",
            "p/s2.py": "from p.s3 import sink_fn\ndef hop2(cursor, v):\n    sink_fn(cursor, v)\n",
            "p/s1.py": "from p.s2 import hop2\ndef hop1(cursor, v):\n    hop2(cursor, v)\n",
            "p/entry.py": (
                "from p.s1 import hop1\n"
                "def route(request, cursor):\n"
                "    hop1(cursor, request.GET['q'])\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            _write_files(pathlib.Path(tmp), files)
            res_full = pt.analyze_polyglot_taint(tmp, max_hops=6, max_iters=3)
            res_tight = pt.analyze_polyglot_taint(tmp, max_hops=1, max_iters=3)
            self.assertEqual(len([f for f in res_full["findings"] if f["cwe"] == "CWE-89"]), 1)
            self.assertEqual(len([f for f in res_tight["findings"] if f["cwe"] == "CWE-89"]), 0)


if __name__ == "__main__":
    unittest.main()
