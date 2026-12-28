#!/usr/bin/env python3
"""
workbench_routes — Module-level GET, POST, SSE, and MCP route handlers.

Pure request dispatch functions operating on `WorkbenchRequestHandler` instances,
keeping HTTP transport logic cleanly separated from domain route logic.
"""
from __future__ import annotations

import datetime
import html as _html
import mimetypes
import time
import urllib.parse
import uuid
from http import HTTPStatus
from pathlib import Path
from typing import Any

import agent_runtime
import git_forensics as _git_forensics
import workbench_ops as ops
from sarif_reporter import get_tool_version
from workbench_analysis import read_file_context, serialize_spa_report


def inject_auth_meta(html_text: str, token: str) -> str:
    """Inject the per-session auth token meta tag into served HTML."""
    meta = f'<meta name="rg-auth-token" content="{_html.escape(token, quote=True)}" />'
    if "</head>" in html_text:
        return html_text.replace("</head>", f"  {meta}\n  </head>", 1)
    return meta + "\n" + html_text


def serve_spa_asset(spa_dir: Path, rel_path: str) -> tuple[bytes, str] | None:
    """Safely load a compiled SPA asset inside `spa_dir`, rejecting traversal."""
    root = spa_dir.resolve()
    target = (root / rel_path.lstrip("/")).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    if not target.is_file():
        return None
    ctype, _ = mimetypes.guess_type(target.name)
    if target.suffix == ".js":
        ctype = "application/javascript; charset=utf-8"
    elif target.suffix == ".css":
        ctype = "text/css; charset=utf-8"
    elif target.suffix == ".woff2":
        ctype = "font/woff2"
    elif target.suffix == ".svg":
        ctype = "image/svg+xml"
    return target.read_bytes(), ctype or "application/octet-stream"


def _body_str(body: dict[str, Any], key: str, default: str = "") -> str:
    """Read a string field from a parsed JSON object with null/empty fallback."""
    val = body.get(key)
    return str(val) if val else default


def _qs_first(qs: dict[str, list[str]], key: str, default: str | None = None) -> str | None:
    """Return the first query-string value for `key`, or `default` when absent."""
    vals = qs.get(key)
    return vals[0] if vals else default


def _is_mcp_response_ok(resp: Any) -> bool:
    """Return False when a JSON-RPC MCP response signals an error or `isError` result."""
    if not isinstance(resp, dict):
        return True
    if resp.get("error"):
        return False
    result = resp.get("result")
    return not (isinstance(result, dict) and result.get("isError"))


def _identity_sse_frame(item: tuple[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    """Pass through a pre-formatted `(event_name, payload)` SSE tuple."""
    return item


def _mcp_sse_frame(event: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Wrap a recorded MCP invocation dict in an `mcp_call` SSE frame."""
    return "mcp_call", event


# ── SSE & SPA Asset Routes ──────────────────────────────────────────────────


def handle_sse_scan(handler: Any, scan_id: str) -> None:
    """Stream SSE progress events for an in-flight or completed async scan job."""
    job = handler.state.events.get_scan_job(scan_id)
    if not job:
        handler.send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown scan id: {scan_id}"})
        return
    handler.run_sse_stream(
        None, job.subscribe(), _identity_sse_frame, job.unsubscribe, close_on_end=True,
    )


def handle_sse_channel(handler: Any, channel: str) -> None:
    """Stream either the `'mcp'` or `'live'` SSE subscription channel."""
    if channel == "mcp":
        history, q = handler.state.subscribe_mcp()
        handler.run_sse_stream(
            ("snapshot", {"events": history}), q, _mcp_sse_frame, handler.state.unsubscribe_mcp,
        )
        return
    enabled, q = handler.state.subscribe_live()
    handler.run_sse_stream(
        ("watch_state", {"enabled": enabled}), q, _identity_sse_frame, handler.state.unsubscribe_live,
    )


def handle_get_spa_asset(handler: Any, route: str) -> None:
    """Serve an immutable compiled SPA static asset from `/assets/*`."""
    asset = serve_spa_asset(handler.state.spa_dir, route)
    if asset is None:
        handler.send_json(HTTPStatus.NOT_FOUND, {"error": f"Asset not found: {route}"})
        return
    data, ctype = asset
    handler.send_bytes(HTTPStatus.OK, data, ctype, cache="public, max-age=31536000, immutable")


# ── GET Route Handlers ──────────────────────────────────────────────────────


def handle_get_health(handler: Any, _qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/health` service status and capability flags."""
    import security_updater

    state = handler.state
    handler.send_json(HTTPStatus.OK, {
        "ok": True, "service": "repo-guard-workbench",
        "version": get_tool_version(), "workspace": str(state.workspace),
        "spa_enabled": state.has_spa(), "mcp_endpoint": "/mcp",
        "watch_enabled": state.watch_enabled,
        "security_freshness": security_updater.freshness_summary(),
    })


def handle_get_projects(handler: Any, _qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/projects` listing workspace and custom projects."""
    state = handler.state
    handler.send_json(HTTPStatus.OK, {
        "workspace": str(state.workspace),
        "active_project": state.active_project,
        "projects": state.list_projects(),
    })


def handle_get_portfolio(handler: Any, _qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/portfolio` multi-repo fleet matrix."""
    handler.send_json(HTTPStatus.OK, handler.state.portfolio_snapshot())


def handle_get_mcp_info(handler: Any, _qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/mcp-info` detailing MCP endpoints, tools, and recent invocations."""
    state = handler.state
    host_hdr = handler.headers.get("Host") or "127.0.0.1:18766"
    with state.lock:
        recent = list(state.mcp_events[-20:])
    handler.send_json(HTTPStatus.OK, {
        "ok": True,
        "version": get_tool_version(),
        "workspace": str(state.workspace),
        "http_endpoint": f"http://{host_hdr}/mcp",
        "stdio_config": agent_runtime._resolve_mcp_command(state.workspace),
        "tools": agent_runtime._MCP_TOOLS,
        "recent_events": recent,
    })


def _require_allowed_project(handler: Any, raw_proj: str | None, *, required: bool = True) -> str | None:
    """Validate `raw_proj` against workspace/registered roots, sending 400/403 on failure."""
    if not raw_proj:
        if required:
            handler.send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing or no active project"})
        return None
    if not _is_allowed_project_root(handler.state, raw_proj):
        handler.send_json(HTTPStatus.FORBIDDEN, {"error": "Project path outside workspace is forbidden"})
        return None
    return raw_proj


def handle_get_git_diff_scope(handler: Any, qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/git/diff-scope` changed-line scopes for the target project."""
    req_proj = _require_allowed_project(handler, _qs_first(qs, "project", handler.state.active_project))
    if not req_proj:
        return
    handler.send_json(HTTPStatus.OK, ops.get_git_diff_scope(req_proj, base=_qs_first(qs, "base", "working") or "working"))


def handle_get_history(handler: Any, qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/history` longitudinal score history and rule feedback telemetry."""
    req_proj = _require_allowed_project(handler, _qs_first(qs, "project", handler.state.active_project))
    if not req_proj:
        return
    root = Path(req_proj).expanduser().resolve()
    handler.send_json(HTTPStatus.OK, {"ok": True, "history": _git_forensics.load_history(root), "rule_feedback": ops.load_rule_feedback_stats(root)})


def handle_get_reachability(handler: Any, qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/reachability` 4-hop CVE attack-path DAG."""
    raw_proj, cve = _qs_first(qs, "project", handler.state.active_project), _qs_first(qs, "cve", "") or ""
    if not raw_proj or not cve:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing project or cve parameter"})
        return
    if not _require_allowed_project(handler, raw_proj):
        return
    try:
        res = handler.state.get_or_analyze(raw_proj)
        dag = ops.build_reachability_dag(raw_proj, res.get("sbom_summary") or {}, cve)
    except Exception as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.OK if dag.get("ok") else HTTPStatus.NOT_FOUND, dag)


def handle_get_report(handler: Any, qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/report` structured SPA analysis report."""
    req_proj = _qs_first(qs, "project")
    if req_proj and not _require_allowed_project(handler, req_proj):
        return
    try:
        res = handler.state.get_or_analyze(req_proj)
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except Exception as exc:
        handler.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.OK, serialize_spa_report(res))


def _is_allowed_project_root(state: Any, raw_proj: str) -> bool:
    """Return True if `raw_proj` is the active/registered project or lies inside `state.workspace`."""
    from mcp_ext_tools import is_sensitive_host_path

    cand = Path(raw_proj).expanduser().resolve()
    if is_sensitive_host_path(cand):
        return False
    ws = Path(state.workspace).expanduser().resolve()
    if cand.is_relative_to(ws):
        return True
    allowed = {p for p in (state.active_project, *getattr(state, "custom_paths", ())) if p}
    return any(cand == Path(p).expanduser().resolve() for p in allowed)


def handle_get_file(handler: Any, qs: dict[str, list[str]]) -> None:
    """Serve `GET /api/file` bounded source snippet strictly within an allowed project root."""
    req_proj = _require_allowed_project(handler, _qs_first(qs, "project", handler.state.active_project))
    if not req_proj:
        return
    rel_file = _qs_first(qs, "file", "") or ""
    try:
        line_num, radius = int(_qs_first(qs, "line", "1") or "1"), int(_qs_first(qs, "radius", "12") or "12")
    except ValueError:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid numeric line or radius parameter"})
        return
    try:
        ctx = read_file_context(req_proj, rel_file, focus_line=line_num, radius=radius)
    except PermissionError as exc:
        handler.send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        return
    except (ValueError, FileNotFoundError) as exc:
        handler.send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.OK, ctx)


def handle_get_index(handler: Any, qs: dict[str, list[str]]) -> None:
    """Serve `GET /` React SPA index or fallback single-file HTML dashboard."""
    state = handler.state
    if state.has_spa():
        index_html = (state.spa_dir / "index.html").read_text(encoding="utf-8")
        index_bytes = inject_auth_meta(index_html, state.auth_token).encode("utf-8")
        handler.send_bytes(HTTPStatus.OK, index_bytes, "text/html; charset=utf-8")
        return
    req_proj = _qs_first(qs, "project")
    if req_proj and _require_allowed_project(handler, req_proj) is None:
        return
    host_hdr = handler.headers.get("Host") or "127.0.0.1"
    try:
        html_doc = inject_auth_meta(
            state.render_html(req_proj, base_url=f"http://{host_hdr}"),
            state.auth_token,
        )
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except Exception as exc:
        handler.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
        return
    handler.send_bytes(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")


# ── POST Route Handlers ─────────────────────────────────────────────────────


def handle_post_watch(handler: Any) -> None:
    """Handle `POST /api/watch` toggling background live-watch rescans."""
    body = handler.read_json_object()
    if body is None:
        return
    val = handler.state.set_watch_enabled(bool(body.get("enabled", True)))
    handler.send_json(HTTPStatus.OK, {"ok": True, "watch_enabled": val})


def handle_post_scans(handler: Any) -> None:
    """Handle `POST /api/scans` launching an async streaming scan job."""
    body = handler.read_json_object()
    if body is None:
        return
    raw_path = _require_allowed_project(handler, _body_str(body, "path", handler.state.active_project or "").strip())
    if not raw_path:
        return
    try:
        job = handler.state.start_async_scan(
            raw_path,
            include_sca=body.get("include_sca"),
            include_security=bool(body.get("include_security", False)),
            include_ai_guard=bool(body.get("include_ai_guard", True)),
            scan_history=bool(body.get("scan_history", False)),
        )
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.ACCEPTED, {
        "ok": True, "scan_id": job.scan_id, "stream_url": f"/api/scans/{job.scan_id}/stream",
    })


def handle_post_analyze(handler: Any) -> None:
    """Handle `POST /api/analyze` running a synchronous project analysis."""
    body = handler.read_json_object()
    if body is None:
        return
    raw_path = _require_allowed_project(handler, _body_str(body, "path").strip())
    if not raw_path:
        return
    try:
        res = handler.state.analyze(
            raw_path,
            include_sca=body.get("include_sca"),
            include_security=bool(body.get("include_security", False)),
            include_ai_guard=bool(body.get("include_ai_guard", True)),
            scan_history=bool(body.get("scan_history", False)),
        )
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except Exception as exc:
        handler.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
        return
    url = "/?" + urllib.parse.urlencode({"project": res["project_path"]})
    handler.send_json(HTTPStatus.OK, {
        "ok": True,
        "project_name": res["project_name"],
        "project_path": res["project_path"],
        "passed": res["passed"],
        "scores": res["scores"],
        "total_findings": res["total_findings"],
        "duration_ms": res["duration_ms"],
        "url": url,
        "report": serialize_spa_report(res),
        "projects": handler.state.list_projects(),
    })


def handle_post_triage_action(handler: Any) -> None:
    """Handle `POST /api/triage/action` persisting baseline/snooze/dismissal write-back."""
    body = handler.read_json_object()
    if body is None:
        return
    proj = _body_str(body, "project", handler.state.active_project or "")
    if _require_allowed_project(handler, proj) is None:
        return
    try:
        res = ops.apply_triage_action(
            proj,
            action=_body_str(body, "action"),
            findings=list(body.get("findings") or []),
            reason=_body_str(body, "reason"),
            days=int(body.get("days") or 30),
        )
    except (ValueError, PermissionError) as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    updated = handler.state.refresh_cached_triage(proj)
    handler.send_json(HTTPStatus.OK, {**res, "report": updated})


def handle_post_vex_statement(handler: Any) -> None:
    """Handle `POST /api/vex/statement` writing a validated OpenVEX 0.2.0 statement."""
    body = handler.read_json_object()
    if body is None:
        return
    proj = _body_str(body, "project", handler.state.active_project or "")
    if _require_allowed_project(handler, proj) is None:
        return
    try:
        res = ops.write_vex_statement(
            proj,
            cve_id=_body_str(body, "cve_id"),
            purl=_body_str(body, "purl"),
            status=_body_str(body, "status"),
            justification=_body_str(body, "justification"),
            impact_statement=_body_str(body, "impact_statement"),
            action_statement=_body_str(body, "action_statement"),
            review_days=int(body.get("review_days") or 90),
            reachability_proof=_body_str(body, "reachability_proof"),
        )
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    updated = handler.state.refresh_cached_triage(proj)
    handler.send_json(HTTPStatus.OK, {**res, "report": updated})


def handle_post_autofix_preview(handler: Any) -> None:
    """Handle `POST /api/autofix/preview` generating a deterministic codemod diff."""
    body = handler.read_json_object()
    if body is None:
        return
    proj = _body_str(body, "project", handler.state.active_project or "")
    finding = body.get("finding")
    if not proj or not isinstance(finding, dict):
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing project or finding"})
        return
    if _require_allowed_project(handler, proj) is None:
        return
    try:
        prev = ops.preview_autofix(proj, finding)
    except PermissionError as exc:
        handler.send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        return
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.OK, prev)


def handle_post_autofix_apply(handler: Any) -> None:
    """Handle `POST /api/autofix/apply` applying a SHA-256-guarded autofix."""
    body = handler.read_json_object()
    if body is None:
        return
    proj = _body_str(body, "project", handler.state.active_project or "")
    if _require_allowed_project(handler, proj) is None:
        return
    try:
        applied = ops.apply_autofix(
            proj,
            rel_file=_body_str(body, "file"),
            new_text=_body_str(body, "new_text"),
            expected_sha256=_body_str(body, "expected_sha256"),
        )
    except PermissionError as exc:
        handler.send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        return
    except (ValueError, FileNotFoundError) as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    status = HTTPStatus.CONFLICT if applied.get("conflict") else HTTPStatus.OK
    handler.send_json(status, applied)


def handle_post_autofix_revert(handler: Any) -> None:
    """Handle `POST /api/autofix/revert` restoring a previous autofix snapshot."""
    body = handler.read_json_object()
    if body is None:
        return
    try:
        rev = ops.revert_autofix(_body_str(body, "revert_id"))
    except FileNotFoundError as exc:
        handler.send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.OK, rev)


def handle_post_autofix_verify_tests(handler: Any) -> None:
    """Handle `POST /api/autofix/verify-tests` executing local test verification."""
    body = handler.read_json_object()
    if body is None:
        return
    proj = _body_str(body, "project", handler.state.active_project or "")
    rel_file = _body_str(body, "file").strip()
    if not proj or not rel_file:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing project or file"})
        return
    if _require_allowed_project(handler, proj) is None:
        return
    try:
        res = ops.verify_autofix_tests(
            proj,
            rel_file=rel_file,
            revert_id=_body_str(body, "revert_id"),
            auto_revert_on_fail=bool(body.get("auto_revert_on_fail", False)),
        )
    except PermissionError as exc:
        handler.send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        return
    except ValueError as exc:
        handler.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    handler.send_json(HTTPStatus.OK, res)


def _dispatch_mcp_request(handler: Any, req_obj: dict[str, Any]) -> dict[str, Any] | None:
    """Execute one JSON-RPC MCP request and emit a live observability event."""
    t0_mcp = time.monotonic()
    resp = agent_runtime.handle_mcp_request(req_obj, handler.state.workspace)
    ms = int(round((time.monotonic() - t0_mcp) * 1000))
    method = _body_str(req_obj, "method")
    params = req_obj.get("params") or {}
    tool_name = _body_str(params, "name", method) if method == "tools/call" else method
    handler.state.record_mcp_event({
        "id": uuid.uuid4().hex[:8],
        "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),
        "method": method,
        "tool": tool_name,
        "duration_ms": ms,
        "ok": _is_mcp_response_ok(resp),
    })
    return resp


def handle_post_mcp(handler: Any) -> None:
    """Handle `POST /mcp` Streamable HTTP JSON-RPC 2.0 requests and batches."""
    parsed = handler.read_json_body()
    if not parsed["ok"]:
        handler.send_json(HTTPStatus.BAD_REQUEST, {
            "jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": parsed["error"]},
        })
        return
    body = parsed["data"]
    if isinstance(body, list):
        resps = [r for item in body if isinstance(item, dict) and (r := _dispatch_mcp_request(handler, item)) is not None]
        if not resps:
            handler.send_bytes(HTTPStatus.ACCEPTED, b"", "application/json")
            return
        handler.send_json(HTTPStatus.OK, resps)
        return
    if isinstance(body, dict):
        resp = _dispatch_mcp_request(handler, body)
        if resp is None:
            handler.send_bytes(HTTPStatus.ACCEPTED, b"", "application/json")
            return
        handler.send_json(HTTPStatus.OK, resp)
        return
    handler.send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON-RPC payload"})


GET_ROUTES: dict[str, Any] = {
    "/api/health": handle_get_health,
    "/api/projects": handle_get_projects,
    "/api/portfolio": handle_get_portfolio,
    "/api/mcp-info": handle_get_mcp_info,
    "/api/mcp/events": lambda h, _qs: handle_sse_channel(h, "mcp"),
    "/api/live/events": lambda h, _qs: handle_sse_channel(h, "live"),
    "/api/git/diff-scope": handle_get_git_diff_scope,
    "/api/history": handle_get_history,
    "/api/reachability": handle_get_reachability,
    "/api/report": handle_get_report,
    "/api/file": handle_get_file,
    "/": handle_get_index,
    "/index.html": handle_get_index,
    "/corvid-health-sota.html": handle_get_index,
}

POST_ROUTES: dict[str, Any] = {
    "/api/watch": handle_post_watch,
    "/api/scans": handle_post_scans,
    "/api/analyze": handle_post_analyze,
    "/api/triage/action": handle_post_triage_action,
    "/api/vex/statement": handle_post_vex_statement,
    "/api/autofix/preview": handle_post_autofix_preview,
    "/api/autofix/apply": handle_post_autofix_apply,
    "/api/autofix/revert": handle_post_autofix_revert,
    "/api/autofix/verify-tests": handle_post_autofix_verify_tests,
    "/mcp": handle_post_mcp,
}
