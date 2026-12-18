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
  3. `repo-guard doctor`: 7-point diagnostic verifying offline Tree-sitter, LibCST,
     Semgrep bridge, SQLite AST cache, React SPA bundle, hooks, and MCP rug-pull locks.
"""
from __future__ import annotations

import argparse
import datetime
import importlib.metadata
import json
import os
import re
import sqlite3
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

_CACHE_TTL_SECONDS = 86_400
_DEFAULT_COOLDOWN_DAYS = 30
_VALID_PKG_RE = re.compile(r"^[A-Za-z0-9@][A-Za-z0-9._/@-]{0,127}$")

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
    base = Path.home() / ".cache" / "repo-guard"
    try:
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        return base / "pkg-reputation.json"
    except OSError:
        uid = getattr(os, "getuid", lambda: "user")()
        fb = Path(tempfile.gettempdir()) / f"repo-guard-{uid}"
        fb.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fb / "pkg-reputation.json"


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
    try:
        if len(cache) > 2000:
            items = sorted(cache.items(), key=lambda kv: float((kv[1] or {}).get("ts") or 0))[-1500:]
            cache = dict(items)
        _cache_file().write_text(json.dumps(cache), encoding="utf-8")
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
    except Exception:
        return None


def _http_get_json(url: str, timeout: float = 4.0) -> tuple[int, dict[str, Any] | None]:
    """Fetch JSON strictly over HTTPS; returns `(status_code, data_or_None)`."""
    if not url.startswith("https://"):
        return 0, None
    req = urllib.request.Request(url, headers={"User-Agent": "repo-guard-slopsquat/3.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310
            return int(resp.status), json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        return int(exc.code), None
    except Exception:
        return 0, None


def _query_registry(ecosystem: str, name: str, timeout: float = 4.0) -> dict[str, Any]:
    """Query official PyPI, npm, or crates.io JSON API for package existence & age."""
    eco = ecosystem.lower()
    quoted = urllib.parse.quote(name, safe="@/")
    if eco == "pypi":
        status, data = _http_get_json(f"https://pypi.org/pypi/{quoted}/json", timeout=timeout)
        if status == 404:
            return {"checked": True, "exists": False}
        if status != 200 or not isinstance(data, dict):
            return {"checked": False, "exists": None}
        info = data.get("info") or {}
        releases = data.get("releases") or {}
        upload_dates: list[str] = []
        for files in releases.values():
            if isinstance(files, list):
                for item in files:
                    ts = item.get("upload_time_iso_8601") or item.get("upload_time")
                    if ts:
                        upload_dates.append(str(ts))
        earliest = min(upload_dates) if upload_dates else None
        urls = info.get("project_urls") or {}
        has_repo = bool(info.get("home_page") or any(urls.values()))
        return {
            "checked": True,
            "exists": True,
            "age_days": _parse_iso_days_ago(earliest),
            "version_count": len(releases),
            "has_repo_url": has_repo,
        }

    if eco == "npm":
        status, data = _http_get_json(f"https://registry.npmjs.org/{quoted}", timeout=timeout)
        if status == 404:
            return {"checked": True, "exists": False}
        if status != 200 or not isinstance(data, dict):
            return {"checked": False, "exists": None}
        times = data.get("time") or {}
        created = times.get("created")
        has_repo = bool(data.get("repository") or data.get("homepage"))
        return {
            "checked": True,
            "exists": True,
            "age_days": _parse_iso_days_ago(str(created) if created else None),
            "version_count": len(data.get("versions") or {}),
            "has_repo_url": has_repo,
        }

    if eco in ("cargo", "crates", "crates.io", "rust"):
        status, data = _http_get_json(f"https://crates.io/api/v1/crates/{quoted}", timeout=timeout)
        if status == 404:
            return {"checked": True, "exists": False}
        if status != 200 or not isinstance(data, dict):
            return {"checked": False, "exists": None}
        crate = data.get("crate") or {}
        return {
            "checked": True,
            "exists": True,
            "age_days": _parse_iso_days_ago(crate.get("created_at")),
            "version_count": len(data.get("versions") or []),
            "has_repo_url": bool(crate.get("repository") or crate.get("homepage")),
        }

    return {"checked": False, "exists": None}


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

    eco_norm = "PyPI" if ecosystem.lower() == "pypi" else (
        "npm" if ecosystem.lower() == "npm" else ("crates.io" if ecosystem.lower() in ("cargo", "crates", "crates.io", "rust") else ecosystem)
    )
    pkg = (name or "").strip()
    if not pkg or not _VALID_PKG_RE.match(pkg):
        return {
            "ecosystem": eco_norm, "package": pkg, "safe": False, "verdict": "block",
            "reasons": ["Invalid or malformed package name."], "registry_checked": False,
        }

    reasons: list[str] = []
    warnings: list[str] = []
    verdict = "allow"

    # 1. Offline typosquatting check
    suspect = sbom.find_typosquat_match(eco_norm, pkg)
    if suspect:
        verdict = "block"
        reasons.append(f"Potential slopsquatting/typosquatting of popular {eco_norm} package '{suspect}'.")

    # 2. Offline cross-ecosystem hallucination check
    low = pkg.lower()
    cross_collision = False
    if eco_norm == "PyPI" and low in _NPM_ONLY_COMMON:
        cross_collision = True
        warnings.append(f"'{pkg}' is a popular npm package; verify you intended a PyPI install (cross-ecosystem hallucination risk).")
    elif eco_norm == "npm" and low in _PYPI_ONLY_COMMON:
        cross_collision = True
        warnings.append(f"'{pkg}' is a popular PyPI package; verify you intended an npm install (cross-ecosystem hallucination risk).")

    # 3. Live registry check (cached 24h)
    reg_info: dict[str, Any] = {"checked": False, "exists": None}
    if allow_network and eco_norm in ("PyPI", "npm", "crates.io"):
        ckey = f"{eco_norm.lower()}:{low}"
        cache = _load_cache()
        cached = cache.get(ckey)
        if isinstance(cached, dict) and (time.time() - float(cached.get("ts") or 0)) < _CACHE_TTL_SECONDS:
            reg_info = dict(cached.get("info") or {})
        else:
            reg_info = _query_registry(eco_norm, pkg, timeout=timeout)
            if reg_info.get("checked"):
                cache[ckey] = {"ts": time.time(), "info": reg_info}
                _save_cache(cache)

        if reg_info.get("checked"):
            if reg_info.get("exists") is False:
                verdict = "block"
                reasons.append(f"Package '{pkg}' does not exist on {eco_norm} (likely LLM hallucination / slopsquat target).")
                # Check adjacent ecosystem to flag cross-ecosystem hallucination
                adj = "npm" if eco_norm == "PyPI" else ("PyPI" if eco_norm == "npm" else "")
                if adj:
                    adj_info = _query_registry(adj, pkg, timeout=min(2.5, timeout))
                    if adj_info.get("exists") is True:
                        cross_collision = True
                        reasons.append(f"Cross-ecosystem collision: '{pkg}' exists on {adj}, not {eco_norm}.")
            elif reg_info.get("exists") is True:
                age = reg_info.get("age_days")
                has_repo = bool(reg_info.get("has_repo_url"))
                if age is not None and age < cooldown_days:
                    if age < 7 and not has_repo:
                        verdict = "block"
                        reasons.append(
                            f"Package '{pkg}' is only {age}d old with no linked source repository (fails {cooldown_days}d cooldown gate)."
                        )
                    else:
                        if verdict == "allow":
                            verdict = "warn"
                        warnings.append(
                            f"Package '{pkg}' is {age}d old (< {cooldown_days}d release-age cooldown) — verify maintainer before installing."
                        )
                elif not has_repo:
                    warnings.append(f"Package '{pkg}' has no linked homepage or source repository metadata.")

    return {
        "ecosystem": eco_norm,
        "package": pkg,
        "safe": verdict == "allow",
        "verdict": verdict,
        "suspected_target": suspect,
        "cross_ecosystem_collision": cross_collision,
        "registry_checked": bool(reg_info.get("checked")),
        "exists": reg_info.get("exists"),
        "age_days": reg_info.get("age_days"),
        "has_repo_url": reg_info.get("has_repo_url"),
        "reasons": reasons,
        "warnings": warnings,
    }


def run_doctor(root: Path | str = ".") -> dict[str, Any]:
    """Run a 7-point operational & security health check of the local repo-guard setup."""
    import analysis_cache
    import dashboard_server
    import mcp_guard
    import security_bridge
    import slop_python
    import ts_engine

    tpath = Path(root).expanduser().resolve()
    checks: list[dict[str, Any]] = []

    # 1. Offline AST engines (Tree-sitter + LibCST)
    ts_ver = "unknown"
    try:
        ts_ver = importlib.metadata.version("tree-sitter-language-pack")
    except Exception:
        pass
    ts_live = ts_engine.can_parse("python")
    checks.append({
        "name": "Offline AST Engines",
        "status": "ok" if (ts_live and slop_python.HAS_LIBCST) else "fail",
        "detail": f"LibCST={slop_python.HAS_LIBCST} · Tree-sitter={ts_live} (pack {ts_ver})",
    })

    # 2. Semgrep SAST Bridge
    sg_ok = security_bridge.available()
    checks.append({
        "name": "Semgrep SAST Bridge",
        "status": "ok" if sg_ok else "warn",
        "detail": "Installed & active for cross-file/deep rules" if sg_ok else "Not installed (optional: `uv tool install semgrep`)",
    })

    # 3. SQLite Content-Hash AST Cache
    cache_ok = analysis_cache.is_cache_enabled()
    cache_rows = 0
    cache_path = analysis_cache._cache_db_path()
    if cache_path.is_file():
        try:
            with sqlite3.connect(str(cache_path), timeout=1.0) as conn:
                row = conn.execute("SELECT COUNT(*) FROM file_findings").fetchone()
                cache_rows = int(row[0]) if row else 0
        except Exception:
            pass
    checks.append({
        "name": "SQLite AST Cache",
        "status": "ok" if cache_ok else "warn",
        "detail": f"{'Enabled' if cache_ok else 'Disabled'} · {cache_rows} cached file entries ({cache_path.name})",
    })

    # 4. React Workbench SPA Bundle
    spa_dir = dashboard_server._resolve_default_spa_dir()
    spa_ok = (spa_dir / "index.html").is_file()
    checks.append({
        "name": "React Workbench SPA",
        "status": "ok" if spa_ok else "warn",
        "detail": f"Ready ({spa_dir})" if spa_ok else "Fallback HTML only (run `npm run build` in frontend/)",
    })

    # 5. Agent Lifecycle Hooks
    hook_files = [
        p for p in (".claude/settings.json", ".cursor/hooks.json", ".codex/hooks.json")
        if (tpath / p).is_file()
    ]
    checks.append({
        "name": "Agent Lifecycle Hooks",
        "status": "ok" if hook_files else "info",
        "detail": f"Configured: {', '.join(hook_files)}" if hook_files else "None in repo (install with `repo-guard install-hooks --target claude|cursor|codex`)",
    })

    # 6. MCP Config & Rug-Pull Lock
    agy_cfg = Path.home() / ".gemini" / "config" / "mcp_config.json"
    mcp_registered = agy_cfg.is_file() and "repo-guard" in agy_cfg.read_text(encoding="utf-8", errors="replace")
    mcp_findings, _ = mcp_guard.audit_mcp_configs(tpath)
    lock_findings = [f for f in mcp_findings if "rug-pull" in str(f.get("message") or "").lower() or "lock" in str(f.get("rule_id") or "").lower()]
    lock_file = tpath / ".ai" / "mcp-lock.json"
    if lock_findings:
        mcp_status = "fail"
        mcp_detail = f"MCP rug-pull drift detected ({len(lock_findings)} mismatch(es))!"
    elif mcp_registered:
        mcp_status = "ok"
        mcp_detail = f"Registered in Antigravity MCP · Lockfile: {'pinned' if lock_file.is_file() else 'not pinned yet (`repo-guard mcp-pin`)'}"
    else:
        mcp_status = "info"
        mcp_detail = "Not registered globally (run `repo-guard install-mcp --target antigravity`)"
    checks.append({"name": "MCP Server & Lock Integrity", "status": mcp_status, "detail": mcp_detail})

    # 7. Repository AI Context & Git Forensics
    has_git = (tpath / ".git").exists()
    has_rules = any((tpath / n).is_file() for n in ("AGENTS.md", "CLAUDE.md", ".cursorrules"))
    checks.append({
        "name": "Repo Git & AI Context",
        "status": "ok" if has_git else "info",
        "detail": f"Git={'yes' if has_git else 'no'} · AI Rules={'present' if has_rules else 'none'} · .ai={'yes' if (tpath / '.ai').is_dir() else 'no'}",
    })

    failed = [c for c in checks if c["status"] == "fail"]
    return {"ok": len(failed) == 0, "root": str(tpath), "checks": checks}


def cmd_doctor(argv: list[str]) -> int:
    """CLI handler for `repo-guard doctor [path] [--json]`."""
    parser = argparse.ArgumentParser(prog="repo-guard doctor", description="Diagnose local repo-guard engines, cache, hooks, and MCP setup.")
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
    return 0 if rep["ok"] else 1
