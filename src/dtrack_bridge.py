#!/usr/bin/env python3
"""
dtrack_bridge — Opt-in OWASP Dependency-Track REST API connector for EU CRA lifecycle.

Uploads CycloneDX 1.6 SBOMs and OpenVEX/CycloneDX VEX documents to an operator-managed
OWASP Dependency-Track server for 10-year SBOM archival, continuous 5-year CVE alerting,
and post-release CRA vulnerability tracking. Enforces HTTPS (except explicit localhost)
and reads credentials exclusively from environment variables (`REPO_GUARD_DTRACK_URL`
and `REPO_GUARD_DTRACK_API_KEY`).
"""
from __future__ import annotations

import base64
import http.client
import json
import os
import urllib.parse
from typing import Any

import security_feeds

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _resolve_config(url: str = "", api_key: str = "") -> tuple[str, str, str]:
    """Resolve and validate `(base_url, api_key, error)` from args or environment."""
    eff_url = (url or os.environ.get("REPO_GUARD_DTRACK_URL", "")).strip().rstrip("/")
    eff_key = (api_key or os.environ.get("REPO_GUARD_DTRACK_API_KEY", "")).strip()
    if not eff_url:
        return "", "", "Dependency-Track URL not configured (set REPO_GUARD_DTRACK_URL or pass --dtrack-url)"
    parsed = urllib.parse.urlparse(eff_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" and not (parsed.scheme == "http" and host in _LOCAL_HOSTS):
        return "", "", f"Refusing insecure non-HTTPS Dependency-Track URL: {eff_url}"
    if not eff_key:
        return "", "", "Dependency-Track API key missing (set REPO_GUARD_DTRACK_API_KEY)"
    return eff_url, eff_key, ""


def _open_connection(parsed: urllib.parse.ParseResult, timeout: int) -> http.client.HTTPConnection:
    """Open an `HTTPSConnection` (or localhost-only `HTTPConnection`), structurally blocking `file://`."""
    host = parsed.hostname or ""
    eff_timeout = max(1, timeout)
    if parsed.scheme == "https":
        return security_feeds.open_https_connection(host, parsed.port or 443, timeout=eff_timeout)
    return http.client.HTTPConnection(host, parsed.port or 80, timeout=eff_timeout)


def _put_json(endpoint: str, api_key: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    """Send an authenticated HTTP PUT JSON request to Dependency-Track."""
    parsed = urllib.parse.urlparse(endpoint)
    path = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    headers = {"Content-Type": "application/json", "X-Api-Key": api_key, "User-Agent": "repo-guard/4.0"}
    conn: http.client.HTTPConnection | None = None
    try:
        conn = _open_connection(parsed, timeout)
        conn.request("PUT", path, body=json.dumps(payload).encode("utf-8"), headers=headers)
        resp = conn.getresponse()
        status_code, reason = int(resp.status), str(resp.reason or "")
        raw = resp.read(65536).decode("utf-8", errors="replace")
    except (http.client.HTTPException, OSError, TimeoutError) as exc:
        return {"ok": False, "status_code": 0, "error": str(exc)}
    finally:
        if conn is not None:
            conn.close()

    if not (200 <= status_code < 300):
        return {"ok": False, "status_code": status_code, "error": f"HTTP {status_code}: {reason}"}
    try:
        parsed_body = json.loads(raw) if raw.strip() else {}
    except ValueError:
        parsed_body = {"raw": raw[:200]}
    token = str(parsed_body.get("token") or "") if isinstance(parsed_body, dict) else ""
    return {"ok": True, "status_code": status_code, "token": token, "response": parsed_body}


def push_sbom_to_dtrack(
    sbom_doc: dict[str, Any],
    *,
    project_name: str,
    project_version: str = "0.0.0",
    url: str = "",
    api_key: str = "",
    **opts: Any,
) -> dict[str, Any]:
    """Upload a CycloneDX 1.6 SBOM document to OWASP Dependency-Track `/api/v1/bom`."""
    base_url, key, err = _resolve_config(url, api_key)
    if err:
        return {"ok": False, "status_code": 0, "error": err}
    encoded = base64.b64encode(json.dumps(sbom_doc).encode("utf-8")).decode("ascii")
    payload = {
        "projectName": project_name,
        "projectVersion": project_version or "0.0.0",
        "autoCreate": bool(opts.get("auto_create", True)),
        "bom": encoded,
    }
    res = _put_json(f"{base_url}/api/v1/bom", key, payload, int(opts.get("timeout", 30)))
    return {**res, "project_name": project_name, "project_version": project_version, "endpoint": f"{base_url}/api/v1/bom"}


def push_vex_to_dtrack(
    vex_doc: dict[str, Any],
    *,
    project_name: str,
    project_version: str = "0.0.0",
    url: str = "",
    api_key: str = "",
    timeout: int = 30,
) -> dict[str, Any]:
    """Upload an OpenVEX/CycloneDX VEX document to OWASP Dependency-Track `/api/v1/vex`."""
    base_url, key, err = _resolve_config(url, api_key)
    if err:
        return {"ok": False, "status_code": 0, "error": err}
    encoded = base64.b64encode(json.dumps(vex_doc).encode("utf-8")).decode("ascii")
    payload = {
        "projectName": project_name,
        "projectVersion": project_version or "0.0.0",
        "vex": encoded,
    }
    res = _put_json(f"{base_url}/api/v1/vex", key, payload, timeout)
    return {**res, "project_name": project_name, "project_version": project_version, "endpoint": f"{base_url}/api/v1/vex"}


__all__ = [
    "push_sbom_to_dtrack",
    "push_vex_to_dtrack",
]
