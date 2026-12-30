#!/usr/bin/env python3
"""
workbench_http — Hardened Localhost HTTP Transport, Auth/CSRF Guards, Gzip & SSE Streaming.

Provides `HardenedWorkbenchServer`, cohesive `WorkbenchRequestHandler`, and request-security
helpers, delegating business routes to `workbench_routes`.
"""
from __future__ import annotations

import gzip
import hmac
import json
import queue
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from workbench_routes import (
    GET_ROUTES,
    POST_ROUTES,
    handle_get_spa_asset,
    handle_sse_scan,
)
from workbench_state import WorkbenchState

ALLOWED_HOST_PREFIXES = ("127.0.0.1", "localhost", "[::1]")
GZIP_MIN_BYTES = 1024
GZIP_COMPRESS_LEVEL = 5
COMPRESSIBLE_PREFIXES = (
    "application/json",
    "text/",
    "application/javascript",
    "image/svg+xml",
)


class HardenedWorkbenchServer(ThreadingHTTPServer):
    """ThreadingHTTPServer configured for multi-tab SSE without socket stalls."""

    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128


def is_local_host_header(host: str) -> bool:
    """Guard against DNS rebinding by accepting only strict localhost Host headers."""
    clean = (host or "").strip().lower()
    if not clean or "@" in clean or "/" in clean or "\\" in clean:
        return False
    for prefix in ALLOWED_HOST_PREFIXES:
        if clean == prefix:
            return True
        if clean.startswith(prefix + ":"):
            port_str = clean[len(prefix) + 1:]
            return port_str.isdigit() and 1 <= int(port_str) <= 65535
    return False


def is_local_origin(origin: str) -> bool:
    """Accept only localhost HTTP(S) origins on mutating requests."""
    clean = (origin or "").strip()
    if not clean:
        return True
    parsed = urllib.parse.urlsplit(clean)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return is_local_host_header(parsed.netloc)


def is_compressible_content_type(content_type: str) -> bool:
    """Return True if `content_type` benefits from HTTP gzip compression."""
    media = (content_type or "").split(";", 1)[0].strip().lower()
    return media.startswith(COMPRESSIBLE_PREFIXES)


def parse_q_value(part: str) -> float:
    """Extract HTTP quality factor `q=...` from an Accept-Encoding item, defaulting to 1.0."""
    for param in part.split(";")[1:]:
        key, sep, val = param.partition("=")
        if sep and key.strip() == "q":
            try:
                return float(val.strip())
            except ValueError:
                return 0.0
    return 1.0


def client_accepts_gzip(headers: Any) -> bool:
    """Return True when the client's `Accept-Encoding` header allows gzip."""
    raw = str(headers.get("Accept-Encoding") or "").lower()
    for part in raw.split(","):
        if part.split(";", 1)[0].strip() == "gzip":
            return parse_q_value(part) > 0.0
    return False


def extract_auth_token(headers: Any) -> str:
    """Extract the session auth token from `X-RG-Token` or `Authorization: Bearer`."""
    tok = (headers.get("X-RG-Token") or "").strip()
    if tok:
        return tok
    auth = (headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


class WorkbenchRequestHandler(BaseHTTPRequestHandler):
    """Cohesive HTTP transport handler enforcing localhost auth, gzip, SSE, and route dispatch."""

    state: WorkbenchState
    verbose: bool = False

    def log_message(self, fmt: str, *args: Any) -> None:
        """Suppress HTTP access logs unless `verbose` is enabled on this handler."""
        if self.verbose and self.state is not None:
            super().log_message(fmt, *args)

    def send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        cache: str = "no-cache, no-store",
    ) -> None:
        """Send raw bytes with defensive security headers and optional gzip compression."""
        use_gzip = (
            len(body) >= GZIP_MIN_BYTES
            and is_compressible_content_type(content_type)
            and client_accepts_gzip(self.headers)
        )
        payload = gzip.compress(body, compresslevel=GZIP_COMPRESS_LEVEL) if use_gzip else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", cache)
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, status: int, payload: Any) -> None:
        """Serialize `payload` as UTF-8 JSON and send with standard security headers."""
        data = json.dumps(payload, default=str).encode("utf-8")
        self.send_bytes(status, data, "application/json; charset=utf-8")

    def write_sse(self, event_name: str, payload: Any) -> bool:
        """Write one SSE event frame and flush, returning False on client disconnect."""
        try:
            frame = f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"
            self.wfile.write(frame.encode("utf-8"))
            self.wfile.flush()
            return True
        except (BrokenPipeError, ConnectionResetError, OSError):
            return False

    def run_sse_stream(
        self,
        initial_frame: tuple[str, dict[str, Any]] | None,
        q: queue.Queue[Any],
        format_item: Any,
        unsubscribe: Any,
        *,
        close_on_end: bool = False,
    ) -> None:
        """Start an SSE stream, pump queued events with 15s keepalives, and unsubscribe cleanly."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close" if close_on_end else "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        if close_on_end:
            self.close_connection = True
        try:
            if initial_frame is not None and not self.write_sse(*initial_frame):
                return
            self._pump_sse_queue(q, format_item)
        finally:
            unsubscribe(q)

    def _pump_sse_queue(self, q: queue.Queue[Any], format_item: Any) -> None:
        """Deliver queued SSE events or keepalive comments until `None` or disconnect."""
        while True:
            try:
                item = q.get(timeout=15.0)
            except queue.Empty:
                try:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    break
                continue
            if item is None:
                break
            ev_name, payload = format_item(item)
            if not self.write_sse(ev_name, payload):
                break

    def read_json_body(self) -> dict[str, Any]:
        """Read and decode a bounded JSON body, returning `{ok, data|error}`."""
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            return {"ok": False, "error": "Invalid Content-Length"}
        if length <= 0 or length > 2_000_000:
            return {"ok": False, "error": "Empty or oversized JSON request body"}
        raw = self.rfile.read(length)
        try:
            return {"ok": True, "data": json.loads(raw.decode("utf-8"))}
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return {"ok": False, "error": f"Invalid JSON: {exc}"}

    def read_json_object(self) -> dict[str, Any] | None:
        """Read and validate a JSON object body, sending HTTP 400 on failure."""
        parsed = self.read_json_body()
        if not parsed["ok"] or not isinstance(parsed.get("data"), dict):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": parsed.get("error") or "Expected JSON object"})
            return None
        return parsed["data"]

    def _drain_small_body(self, max_bytes: int = 65_536) -> None:
        """Drain small unread POST bodies before early 4xx replies to prevent Windows TCP RST."""
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            return
        if 0 < length <= max_bytes:
            try:
                self.rfile.read(length)
            except OSError:
                return

    def check_host(self) -> bool:
        """Reject non-localhost Host headers to defend against DNS rebinding."""
        if not is_local_host_header(self.headers.get("Host", "")):
            self._drain_small_body()
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden host header"})
            return False
        return True

    def check_mutating_auth(self) -> bool:
        """Enforce localhost Origin, Sec-Fetch-Site, and constant-time session token checks."""
        origin = self.headers.get("Origin") or ""
        if origin and not is_local_origin(origin):
            self._drain_small_body()
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden cross-origin request"})
            return False
        fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if fetch_site and fetch_site not in ("same-origin", "none"):
            self._drain_small_body()
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden cross-site request"})
            return False
        provided = extract_auth_token(self.headers)
        if not provided or not hmac.compare_digest(provided, self.state.auth_token):
            self._drain_small_body()
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Missing or invalid session auth token"})
            return False
        return True

    def do_OPTIONS(self) -> None:
        """Respond to HTTP OPTIONS requests after localhost Host validation."""
        if not self.check_host():
            return
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Allow", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        """Dispatch GET requests for API endpoints, SSE streams, and SPA assets."""
        if not self.check_host():
            return
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        handler = GET_ROUTES.get(route)
        if handler is not None:
            handler(self, qs)
            return
        if route.startswith("/api/scans/") and route.endswith("/stream"):
            scan_id = route[len("/api/scans/") : -len("/stream")].strip("/")
            handle_sse_scan(self, scan_id)
            return
        if route.startswith("/assets/") and self.state.has_spa():
            handle_get_spa_asset(self, route)
            return
        self.send_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {route}"})

    def do_POST(self) -> None:
        """Dispatch authenticated POST requests for API mutations and HTTP MCP."""
        if not self.check_host() or not self.check_mutating_auth():
            return
        route = urllib.parse.urlsplit(self.path).path
        handler = POST_ROUTES.get(route)
        if handler is None:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {route}"})
            return
        handler(self)


def make_handler(state: WorkbenchState, verbose: bool = False) -> type[BaseHTTPRequestHandler]:
    """Create a request handler class bound to `state`."""
    return type(
        "_WorkbenchHandler",
        (WorkbenchRequestHandler,),
        {"state": state, "verbose": verbose},
    )
