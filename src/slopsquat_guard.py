#!/usr/bin/env python3
"""
slopsquat_guard — Live Anti-Slopsquatting Package Cooldown Gate & `repo-guard doctor`.

Defends coding agents against LLM package hallucinations and slopsquatting (USENIX
Security 2025: 19.7% hallucination rate, 8.7% cross-ecosystem collisions) by combining:
  1. Instant offline checks: 1-edit typosquatting + known cross-ecosystem mismatch checks.
  2. Cached 24h live registry checks (PyPI, npm, crates.io):
       - Blocks non-existent (hallucinated) package names (HTTP 404).
       - Flags brand-new packages under a configurable release-age cooldown (default 30d).
       - Detects cross-ecosystem collisions (e.g., PyPI miss that exists on npm).
       - Checks repository/homepage hygiene signals.
  3. `repo-guard doctor`: 8-point diagnostic verifying offline Tree-sitter, LibCST,
     Opengrep/Semgrep bridge, SQLite AST cache, React SPA bundle, hooks, MCP locks, and feeds.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import http.client
import importlib.metadata
import json
import logging
import re
import sqlite3
import ssl
import time
import urllib.parse
from pathlib import Path
from typing import Any

_LOG = logging.getLogger(__name__)
_CACHE_TTL_SECONDS = 86_400
_DEFAULT_COOLDOWN_DAYS = 30
_VALID_PKG_RE = re.compile(r"^(?:@[A-Za-z0-9][A-Za-z0-9._-]{0,63}/)?[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

# Popular adjacent-ecosystem names commonly hallucinated across PyPI <-> npm.
_NPM_ONLY_COMMON = frozenset({
    "axios", "lodash", "chalk", "express", "dayjs", "moment", "zod",
    "next", "react-router", "react-dom", "tailwindcss", "vite", "eslint",
    "prettier", "zustand", "clsx", "lucide-react", "left-pad",
})
_PYPI_ONLY_COMMON = frozenset({
    "fastapi", "pydantic", "uvicorn", "starlette", "sqlalchemy", "pytest",
    "scikit-learn", "pandas", "numpy", "flask", "django", "httpx", "libcst",
})


def _cache_file() -> Path:
    import security_feeds
    return security_feeds.cache_root() / "pkg-reputation.json"


def _load_cache() -> dict[str, Any]:
    fp = _cache_file()
    if not fp.is_file():
        return {}
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_cache(cache: dict[str, Any]) -> None:
    import security_feeds
    try:
        if len(cache) > 2000:
            items = sorted(
                cache.items(),
                key=lambda kv: float(kv[1].get("ts") or 0) if isinstance(kv[1], dict) else 0.0,
            )[-1500:]
            cache = dict(items)
        security_feeds.atomic_write_json(_cache_file(), cache)
    except OSError:
        pass


def _parse_iso_days_ago(raw: str | None) -> int | None:
    if not raw:
        return None
    try:
        clean = raw.replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        delta = datetime.datetime.now(datetime.timezone.utc) - dt
        return max(0, int(delta.total_seconds() // 86_400))
    except (ValueError, TypeError, OverflowError) as exc:
        _LOG.debug("Failed to parse ISO timestamp %r: %s", raw, exc)
        return None


_MAX_REGISTRY_BYTES = 4 * 1024 * 1024
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_NPM_COMPACT_ACCEPT = "application/vnd.npm.install-v1+json, application/json;q=0.5"
_PYPI_SIMPLE_ACCEPT = "application/vnd.pypi.simple.v1+json"


def _read_https_response(resp: http.client.HTTPResponse, max_bytes: int) -> tuple[int, dict[str, Any] | None, str]:
    status = int(resp.status)
    if status in _REDIRECT_STATUSES:
        return status, None, str(resp.getheader("Location") or "").strip()
    cl_raw = resp.getheader("Content-Length")
    if cl_raw and cl_raw.isdigit() and int(cl_raw) > max_bytes:
        return 413, None, ""
    raw_bytes = resp.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        return 413, None, ""
    return (status, json.loads(raw_bytes.decode("utf-8", errors="replace")), "") if status == 200 else (status, None, "")


def _https_fetch_once(url: str, timeout: float, max_bytes: int, accept: str) -> tuple[int, dict[str, Any] | None, str]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return 0, None, ""
    target = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
        parsed.hostname, parsed.port or 443, timeout=timeout, context=ssl.create_default_context(),
    )
    try:
        conn.request("GET", target, headers={"User-Agent": "repo-guard-slopsquat/4.0", "Accept": accept})
        return _read_https_response(conn.getresponse(), max_bytes)
    except (http.client.HTTPException, OSError, ValueError) as exc:
        _LOG.debug("Registry HTTPS request to %s failed: %s", url, exc)
        return 0, None, ""
    finally:
        conn.close()


def _http_get_json(
    url: str, timeout: float = 4.0, *, max_bytes: int = _MAX_REGISTRY_BYTES,
    accept: str = "application/json", max_redirects: int = 3,
) -> tuple[int, dict[str, Any] | None]:
    """Fetch JSON strictly over HTTPS following up to 3 HTTPS redirects; returns `(status, data)`."""
    cur_url = url
    for _ in range(max(0, max_redirects) + 1):
        status, payload, location = _https_fetch_once(cur_url, timeout, max_bytes, accept)
        if status not in _REDIRECT_STATUSES:
            return status, payload
        if not location:
            return 0, None
        nxt = urllib.parse.urljoin(cur_url, location)
        if urllib.parse.urlparse(nxt).scheme != "https":
            return 0, None
        cur_url = nxt
    return 0, None


def _extract_pypi_earliest_upload(releases: dict[str, Any]) -> str | None:
    """Return the earliest ISO upload timestamp across PyPI release artifacts."""
    upload_dates: list[str] = []
    for files in releases.values():
        if not isinstance(files, list):
            continue
        for item in files:
            ts = item.get("upload_time_iso_8601") or item.get("upload_time")
            if ts:
                upload_dates.append(str(ts))
    return min(upload_dates) if upload_dates else None


def _parse_pypi_response(payload: dict[str, Any]) -> dict[str, Any]:
    """Parse PyPI JSON API metadata into a normalized package reputation record."""
    info = payload.get("info") or {}
    releases = payload.get("releases") or {}
    earliest = _extract_pypi_earliest_upload(releases)
    urls = info.get("project_urls") or {}
    has_repo = bool(info.get("home_page") or any(urls.values()))
    return {
        "checked": True,
        "exists": True,
        "age_days": _parse_iso_days_ago(earliest),
        "version_count": len(releases),
        "has_repo_url": has_repo,
    }


def _parse_pypi_simple_response(payload: dict[str, Any]) -> dict[str, Any]:
    files = payload.get("files") if isinstance(payload.get("files"), list) else []
    dates = [str(f.get("upload-time")) for f in files if isinstance(f, dict) and f.get("upload-time")]
    return {
        "checked": True, "exists": True, "abbreviated": True,
        "age_days": _parse_iso_days_ago(min(dates) if dates else None),
        "version_count": len(files), "has_repo_url": bool(len(files) >= 5),
    }


def _parse_npm_response(payload: dict[str, Any]) -> dict[str, Any]:
    """Parse npm full or compact `install-v1` packument into a normalized reputation record."""
    times = payload.get("time") or {}
    created = times.get("created") if isinstance(times, dict) else None
    versions = payload.get("versions") or {}
    abbreviated = not bool(times)
    has_repo = bool(payload.get("repository") or payload.get("homepage"))
    return {
        "checked": True, "exists": True, "abbreviated": abbreviated,
        "age_days": _parse_iso_days_ago(str(created) if created else None),
        "version_count": len(versions), "has_repo_url": has_repo,
    }


def _parse_crates_response(payload: dict[str, Any]) -> dict[str, Any]:
    """Parse crates.io API metadata into a normalized package reputation record."""
    crate = payload.get("crate") or {}
    return {
        "checked": True,
        "exists": True,
        "age_days": _parse_iso_days_ago(crate.get("created_at")),
        "version_count": len(payload.get("versions") or []),
        "has_repo_url": bool(crate.get("repository") or crate.get("homepage")),
    }


def _registry_error_note(status: int) -> str:
    if status == 413: return "registry payload exceeded 4 MB size cap (HTTP 413)"
    if status == 429: return "registry rate-limited request (HTTP 429)"
    if status >= 500: return f"registry server error (HTTP {status})"
    return "registry unreachable (offline/DNS/TLS/timeout)" if status == 0 else f"unexpected HTTP status {status}"


def _fetch_registry_info(url: str, parser: Any, timeout: float, *, accept: str = "application/json") -> dict[str, Any]:
    """Fetch HTTPS registry JSON and normalize HTTP 404 / 200 / error states."""
    status, payload = _http_get_json(url, timeout=timeout, accept=accept) if accept != "application/json" else _http_get_json(url, timeout=timeout)
    if status == 404:
        return {"checked": True, "exists": False}
    if status != 200 or not isinstance(payload, dict):
        return {"checked": False, "exists": None, "status": status, "error": _registry_error_note(status)}
    return parser(payload)


def _query_registry(ecosystem: str, name: str, timeout: float = 4.0) -> dict[str, Any]:
    """Query official PyPI, npm, or crates.io JSON API for package existence & age."""
    eco = ecosystem.lower()
    quoted = urllib.parse.quote(name, safe="@/")
    if eco == "pypi":
        res = _fetch_registry_info(f"https://pypi.org/pypi/{quoted}/json", _parse_pypi_response, timeout)
        if not res.get("checked") and res.get("status") == 413:
            return _fetch_registry_info(f"https://pypi.org/simple/{quoted}/", _parse_pypi_simple_response, timeout, accept=_PYPI_SIMPLE_ACCEPT)
        return res
    if eco == "npm":
        url = f"https://registry.npmjs.org/{quoted}"
        res = _fetch_registry_info(url, _parse_npm_response, timeout)
        if not res.get("checked") and res.get("status") == 413:
            return _fetch_registry_info(url, _parse_npm_response, timeout, accept=_NPM_COMPACT_ACCEPT)
        return res
    if eco in ("cargo", "crates", "crates.io", "rust"):
        return _fetch_registry_info(f"https://crates.io/api/v1/crates/{quoted}", _parse_crates_response, timeout)
    return {"checked": False, "exists": None, "error": f"unsupported ecosystem {ecosystem!r}"}


def _normalize_ecosystem(ecosystem: str) -> str:
    """Normalize ecosystem alias strings to canonical display names."""
    low = ecosystem.lower()
    if low == "pypi":
        return "PyPI"
    if low == "npm":
        return "npm"
    if low in ("cargo", "crates", "crates.io", "rust"):
        return "crates.io"
    return ecosystem


def _check_offline_cross_collision(eco_norm: str, pkg: str) -> str | None:
    """Return a cross-ecosystem hallucination warning if `pkg` belongs to the adjacent ecosystem."""
    low = pkg.lower()
    if eco_norm == "PyPI" and low in _NPM_ONLY_COMMON:
        return f"'{pkg}' is a popular npm package; verify you intended a PyPI install (cross-ecosystem hallucination risk)."
    if eco_norm == "npm" and low in _PYPI_ONLY_COMMON:
        return f"'{pkg}' is a popular PyPI package; verify you intended an npm install (cross-ecosystem hallucination risk)."
    return None


def _lookup_registry_cached(eco_norm: str, pkg: str, timeout: float) -> dict[str, Any]:
    """Return cached 24h registry reputation info or query live and update cache."""
    ckey = f"{eco_norm.lower()}:{pkg.lower()}"
    cache = _load_cache()
    cached = cache.get(ckey)
    if isinstance(cached, dict) and (time.time() - float(cached.get("ts") or 0)) < _CACHE_TTL_SECONDS:
        return dict(cached.get("info") or {})
    reg_info = _query_registry(eco_norm, pkg, timeout=timeout)
    if reg_info.get("checked"):
        cache[ckey] = {"ts": time.time(), "info": reg_info}
        _save_cache(cache)
    return reg_info


def _evaluate_missing_package(eco_norm: str, pkg: str, timeout: float) -> tuple[list[str], bool]:
    """Build block reasons and adjacent-ecosystem collision flag for a 404 package."""
    reasons = [f"Package '{pkg}' does not exist on {eco_norm} (likely LLM hallucination / slopsquat target)."]
    adj = "npm" if eco_norm == "PyPI" else ("PyPI" if eco_norm == "npm" else "")
    if not adj:
        return reasons, False
    adj_info = _query_registry(adj, pkg, timeout=min(2.5, timeout))
    if adj_info.get("exists") is True:
        reasons.append(f"Cross-ecosystem collision: '{pkg}' exists on {adj}, not {eco_norm}.")
        return reasons, True
    return reasons, False


def _evaluate_existing_package(
    pkg: str,
    reg_info: dict[str, Any],
    cooldown_days: int,
    current_verdict: str,
) -> tuple[str, list[str], list[str]]:
    """Evaluate release-age cooldown and repository hygiene for an existing package."""
    age = reg_info.get("age_days")
    has_repo = bool(reg_info.get("has_repo_url"))
    if age is not None and age < cooldown_days:
        if age < 7 and not has_repo:
            return (
                "block",
                [f"Package '{pkg}' is only {age}d old with no linked source repository (fails {cooldown_days}d cooldown gate)."],
                [],
            )
        next_verdict = "warn" if current_verdict == "allow" else current_verdict
        return (
            next_verdict,
            [],
            [f"Package '{pkg}' is {age}d old (< {cooldown_days}d release-age cooldown) — verify maintainer before installing."],
        )
    if age is None:
        next_verdict = "warn" if current_verdict == "allow" else current_verdict
        return next_verdict, [], [f"Package '{pkg}' has no verified release timestamp (cannot confirm {cooldown_days}d cooldown)."]
    if not has_repo:
        return current_verdict, [], [f"Package '{pkg}' has no linked homepage or source repository metadata."]
    return current_verdict, [], []


def _evaluate_live_registry(
    eco_norm: str,
    pkg: str,
    cooldown_days: int,
    timeout: float,
    verdict: str,
) -> tuple[dict[str, Any], str, list[str], list[str], bool]:
    """Run live registry lookup and return `(reg_info, verdict, reasons, warnings, cross_collision)`."""
    reg_info = _lookup_registry_cached(eco_norm, pkg, timeout)
    if not reg_info.get("checked"):
        return reg_info, verdict, [], [], False
    if reg_info.get("exists") is False:
        miss_reasons, adj_collision = _evaluate_missing_package(eco_norm, pkg, timeout)
        return reg_info, "block", miss_reasons, [], adj_collision
    if reg_info.get("exists") is True:
        next_verdict, age_reasons, age_warnings = _evaluate_existing_package(pkg, reg_info, cooldown_days, verdict)
        return reg_info, next_verdict, age_reasons, age_warnings, False
    return reg_info, verdict, [], [], False


def _is_valid_pkg(pkg: str) -> bool:
    return bool(pkg) and ".." not in pkg and bool(_VALID_PKG_RE.match(pkg))


def _unverified_warning(eco_norm: str, allow_network: bool, reg_info: dict[str, Any]) -> str:
    if not allow_network:
        return "Live registry verification was skipped (allow_network=False); package existence and release age are unverified."
    if eco_norm not in ("PyPI", "npm", "crates.io"):
        return f"Live registry verification is not supported for ecosystem '{eco_norm}'; package is unverified."
    detail = str(reg_info.get("error") or "network or registry error")
    return f"Live {eco_norm} registry check could not complete ({detail}); package existence and release-age cooldown are unverified."


def verify_package(
    ecosystem: str,
    name: str,
    *,
    allow_network: bool = True,
    cooldown_days: int = _DEFAULT_COOLDOWN_DAYS,
    timeout: float = 4.0,
) -> dict[str, Any]:
    """Verify a package against typosquatting, hallucinations, release-age cooldown & cross-ecosystem risk."""
    import sbom

    eco_norm = _normalize_ecosystem(ecosystem)
    pkg = (name or "").strip()
    if not _is_valid_pkg(pkg):
        return {"ecosystem": eco_norm, "package": pkg, "safe": False, "verdict": "block", "reasons": ["Invalid or malformed package name."], "registry_checked": False}
    reasons: list[str] = []
    warnings: list[str] = []
    verdict = "allow"
    suspect = sbom.find_typosquat_match(eco_norm, pkg)
    if suspect:
        verdict = "block"
        reasons.append(f"Potential slopsquatting/typosquatting of popular {eco_norm} package '{suspect}'.")
    offline_warn = _check_offline_cross_collision(eco_norm, pkg)
    cross_collision = offline_warn is not None
    if offline_warn:
        warnings.append(offline_warn)
    reg_info: dict[str, Any] = {"checked": False, "exists": None}
    if allow_network and eco_norm in ("PyPI", "npm", "crates.io"):
        reg_info, verdict, live_reasons, live_warnings, adj_collision = _evaluate_live_registry(eco_norm, pkg, cooldown_days, timeout, verdict)
        reasons.extend(live_reasons)
        warnings.extend(live_warnings)
        cross_collision = bool(cross_collision | adj_collision)
    if verdict == "allow" and not reg_info.get("checked"):
        verdict = "unverified"
        warnings.append(_unverified_warning(eco_norm, allow_network, reg_info))
    return {
        "ecosystem": eco_norm, "package": pkg, "safe": verdict == "allow", "verdict": verdict,
        "suspected_target": suspect, "cross_ecosystem_collision": cross_collision,
        "registry_checked": bool(reg_info.get("checked")), "exists": reg_info.get("exists"),
        "age_days": reg_info.get("age_days"), "has_repo_url": reg_info.get("has_repo_url"),
        "reasons": reasons, "warnings": warnings,
    }


def _doctor_check_ast_engines() -> dict[str, Any]:
    """Verify offline Tree-sitter and LibCST AST parsing availability."""
    import slop_python
    import ts_engine

    ts_ver = "unknown"
    try:
        ts_ver = importlib.metadata.version("tree-sitter-language-pack")
    except (importlib.metadata.PackageNotFoundError, ValueError) as exc:
        _LOG.debug("tree-sitter-language-pack version unavailable: %s", exc)
    ts_live = ts_engine.can_parse("python")
    return {
        "name": "Offline AST Engines",
        "status": "ok" if (ts_live and slop_python.HAS_LIBCST) else "fail",
        "detail": f"LibCST={slop_python.HAS_LIBCST} · Tree-sitter={ts_live} (pack {ts_ver})",
    }


def _doctor_check_semgrep() -> dict[str, Any]:
    """Check whether the optional Opengrep (preferred) or Semgrep SAST bridge is installed."""
    import security_bridge

    engine, exe = security_bridge.resolve_sast_engine()
    if engine == "opengrep":
        detail = f"Opengrep (LGPL-2.1, intra-file taint) active ({exe})"
    elif engine == "semgrep":
        detail = f"Semgrep active ({exe}); consider installing Opengrep for LGPL-2.1 intra-file taint"
    else:
        detail = "Not installed (optional: install `opengrep` or `uv tool install semgrep`)"
    return {
        "name": "SAST Bridge (Opengrep / Semgrep)",
        "status": "ok" if engine else "warn",
        "detail": detail,
    }


def _doctor_check_sqlite_cache() -> dict[str, Any]:
    """Check SQLite content-hash AST cache availability and row count."""
    import analysis_cache

    cache_ok = analysis_cache.is_cache_enabled()
    cache_rows = 0
    cache_path = analysis_cache._cache_db_path()
    if cache_path.is_file():
        try:
            with contextlib.closing(sqlite3.connect(str(cache_path), timeout=1.0)) as conn:
                row = conn.execute("SELECT COUNT(*) FROM file_findings").fetchone()
                cache_rows = int(row[0]) if row else 0
        except (sqlite3.Error, OSError, ValueError) as exc:
            _LOG.debug("Could not inspect SQLite AST cache %s: %s", cache_path, exc)
    return {
        "name": "SQLite AST Cache",
        "status": "ok" if cache_ok else "warn",
        "detail": f"{'Enabled' if cache_ok else 'Disabled'} · {cache_rows} cached file entries ({cache_path.name})",
    }


def _doctor_check_spa_bundle() -> dict[str, Any]:
    """Check whether the compiled React Workbench SPA bundle is present."""
    import dashboard_server

    spa_dir = dashboard_server._resolve_default_spa_dir()
    spa_ok = (spa_dir / "index.html").is_file()
    return {
        "name": "React Workbench SPA",
        "status": "ok" if spa_ok else "warn",
        "detail": f"Ready ({spa_dir})" if spa_ok else "Fallback HTML only (run `npm run build` in frontend/)",
    }


def _doctor_check_agent_hooks(tpath: Path) -> dict[str, Any]:
    """Check installed agent lifecycle hook files in the target repository."""
    hook_files = [
        p for p in (".agents/hooks.json", ".claude/settings.json", ".cursor/hooks.json", ".codex/hooks.json")
        if (tpath / p).is_file()
    ]
    return {
        "name": "Agent Lifecycle Hooks",
        "status": "ok" if hook_files else "info",
        "detail": f"Configured: {', '.join(hook_files)}" if hook_files else "None in repo (install with `repo-guard install-hooks --target claude|cursor|codex`)",
    }


def _doctor_check_mcp_integrity(tpath: Path) -> dict[str, Any]:
    """Audit Antigravity MCP registration and MCP rug-pull lock integrity."""
    import mcp_guard
    import state_paths

    agy_cfg = Path.home() / ".gemini" / "config" / "mcp_config.json"
    mcp_registered = agy_cfg.is_file() and "repo-guard" in agy_cfg.read_text(encoding="utf-8", errors="replace")
    mcp_findings, _ = mcp_guard.audit_mcp_configs(tpath)
    lock_findings = [
        f for f in mcp_findings
        if "rug-pull" in str(f.get("message") or "").lower() or "lock" in str(f.get("rule_id") or "").lower()
    ]
    lock_file = state_paths.resolve_read_path(tpath, "mcp-lock.json")
    if lock_findings:
        return {"name": "MCP Server & Lock Integrity", "status": "fail", "detail": f"MCP rug-pull drift detected ({len(lock_findings)} mismatch(es))!"}
    if mcp_registered:
        pin_txt = "pinned" if lock_file.is_file() else "not pinned yet (`repo-guard mcp-pin`)"
        return {"name": "MCP Server & Lock Integrity", "status": "ok", "detail": f"Registered in Antigravity MCP · Lockfile: {pin_txt}"}
    return {
        "name": "MCP Server & Lock Integrity",
        "status": "info",
        "detail": "Not registered globally (run `repo-guard install-mcp --target antigravity`)",
    }


def _doctor_check_repo_context(tpath: Path) -> dict[str, Any]:
    """Check repository git metadata, agent context docs, and optional `.repo-guard/` state."""
    import state_paths

    has_git = (tpath / ".git").exists()
    found_docs = [n for n in ("AGENTS.md", "CLAUDE.md", "GEMINI.md") if (tpath / n).is_file()]
    has_state = state_paths.state_path(tpath).is_dir()
    has_legacy_state = state_paths.has_legacy_state_files(tpath)
    if state_paths.is_agent_os_governance_dir(tpath):
        ai_note = " · .ai=agent-os governance"
        if has_legacy_state:
            ai_note += " · legacy .ai/ state present (`repo-guard migrate`)"
    elif has_legacy_state:
        ai_note = " · legacy .ai/ present (`repo-guard migrate`)"
    else:
        ai_note = ""
    docs_txt = ", ".join(found_docs) if found_docs else "none (run `repo-guard init`)"
    state_txt = "present" if has_state else "lazy (not needed yet)"
    return {
        "name": "Repo Git & AI Context",
        "status": "ok" if has_git else "info",
        "detail": f"Git={'yes' if has_git else 'no'} · Context={docs_txt} · .repo-guard={state_txt}{ai_note}",
    }


def run_doctor(root: Path | str = ".") -> dict[str, Any]:
    """Run a 9-point operational & security health check including External OSS Bridges."""
    import security_updater
    import toolchain_cli

    tpath = Path(root).expanduser().resolve()
    bridge_check, bridge_rows = toolchain_cli.doctor_check_bridges()
    checks = [
        _doctor_check_ast_engines(),
        _doctor_check_semgrep(),
        bridge_check,
        _doctor_check_sqlite_cache(),
        _doctor_check_spa_bundle(),
        _doctor_check_agent_hooks(tpath),
        _doctor_check_mcp_integrity(tpath),
        _doctor_check_repo_context(tpath),
        security_updater.doctor_check_freshness(),
    ]
    failed = [c for c in checks if c["status"] == "fail"]
    return {"ok": len(failed) == 0, "root": str(tpath), "checks": checks, "bridges": bridge_rows}


def cmd_doctor(argv: list[str]) -> int:
    """CLI handler for `repo-guard doctor [path] [--json]`."""
    import toolchain_cli

    parser = argparse.ArgumentParser(prog="repo-guard doctor", description="Diagnose local repo-guard engines, cache, hooks, MCP & OSS bridges.")
    parser.add_argument("path", nargs="?", default=".", help="Repository path (default: .)")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON diagnostic output")
    args = parser.parse_args(argv)
    rep = run_doctor(args.path)
    if args.as_json:
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    icons = {"ok": "OK  ", "warn": "WARN", "info": "INFO", "fail": "FAIL"}
    print(f"repo-guard doctor — {rep['root']}")
    for c in rep["checks"]:
        print(f"  [{icons.get(c['status'], 'INFO')}] {c['name']}: {c['detail']}")
    print(toolchain_cli.format_bridge_matrix(rep.get("bridges")))
    return 0 if rep["ok"] else 1
