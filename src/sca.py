#!/usr/bin/env python3
"""
sca — Software Composition Analysis: known-vulnerable dependencies (SPEC §2.6).

Plausibly the highest real-world risk in this whole SPEC: a single outdated
dependency with a published CVE beats any source-level style issue for actual
exploitability, and no amount of clean code protects you from it.

Manifests are parsed locally; versions are checked against the OSV.dev batch API
(free, no key required). Network access is optional — with no connectivity this is
a clean no-op that says so, never a crash and never a fabricated "all clear".

LIMITATION: only *pinned/resolved* versions can be checked. A range like
`requests>=2.0` has no single version to query, so it is counted as "unpinned"
and reported separately rather than silently ignored. Lockfiles
(`package-lock.json`, `Cargo.lock`) give the most accurate results.
"""
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
OSV_VULN_URL = "https://api.osv.dev/v1/vulns/"
TIMEOUT = 20
MAX_QUERIES = 500          # keep a single scan bounded
MAX_DETAIL_LOOKUPS = 25    # severity detail costs one request each

_PIN_RE = re.compile(r'^\s*([A-Za-z0-9._-]+)\s*==\s*([0-9][^\s;#,]*)')
_UNPINNED_RE = re.compile(r'^\s*([A-Za-z0-9._-]+)\s*(?:[><~!]=|\^|~)')


def _clean_semver(spec: str):
    """`^1.2.3` / `~>2.0.0` / `>=1.0.0` → `1.2.3` when a concrete version exists."""
    m = re.search(r'(\d+\.\d+(?:\.\d+)?(?:[-+][\w.]+)?)', spec or '')
    return m.group(1) if m else None


def parse_manifests(root) -> dict:
    """Return {'deps': [(ecosystem, name, version)], 'unpinned': [str], 'files': [str]}."""
    root = Path(root)
    deps, unpinned, files = [], [], []

    # ── Python: requirements*.txt (pins only) ──
    for req in list(root.glob("requirements*.txt")) + list(root.glob("*/requirements*.txt")):
        try:
            text = req.read_text(errors="replace")
        except OSError:
            continue
        files.append(str(req.relative_to(root)))
        for line in text.splitlines():
            line = line.split('#')[0]
            if not line.strip() or line.strip().startswith('-'):
                continue
            m = _PIN_RE.match(line)
            if m:
                deps.append(("PyPI", m.group(1), m.group(2)))
            elif _UNPINNED_RE.match(line):
                unpinned.append(f"{_UNPINNED_RE.match(line).group(1)} (requirements)")

    # ── Node: package-lock.json (resolved — preferred) then package.json ──
    lock = root / "package-lock.json"
    if lock.is_file():
        files.append("package-lock.json")
        try:
            data = json.loads(lock.read_text(errors="replace"))
            for path, meta in (data.get("packages") or {}).items():
                name = path.split("node_modules/")[-1]
                ver = (meta or {}).get("version")
                if name and ver:
                    deps.append(("npm", name, ver))
            for name, meta in (data.get("dependencies") or {}).items():   # lockfile v1
                ver = (meta or {}).get("version")
                if ver:
                    deps.append(("npm", name, ver))
        except (json.JSONDecodeError, OSError):
            pass
    else:
        pkg = root / "package.json"
        if pkg.is_file():
            files.append("package.json")
            try:
                data = json.loads(pkg.read_text(errors="replace"))
                for section in ("dependencies", "devDependencies"):
                    for name, spec in (data.get(section) or {}).items():
                        ver = _clean_semver(spec)
                        if ver and not str(spec).startswith(('>', '<')):
                            deps.append(("npm", name, ver))
                        else:
                            unpinned.append(f"{name} (package.json)")
            except (json.JSONDecodeError, OSError):
                pass

    # ── Rust: Cargo.lock ──
    cargo = root / "Cargo.lock"
    if cargo.is_file():
        files.append("Cargo.lock")
        try:
            name = None
            for line in cargo.read_text(errors="replace").splitlines():
                line = line.strip()
                if line.startswith("name ="):
                    name = line.split('=', 1)[1].strip().strip('"')
                elif line.startswith("version =") and name:
                    deps.append(("crates.io", name, line.split('=', 1)[1].strip().strip('"')))
                    name = None
        except OSError:
            pass

    # ── Go: go.mod require lines ──
    gomod = root / "go.mod"
    if gomod.is_file():
        files.append("go.mod")
        try:
            for line in gomod.read_text(errors="replace").splitlines():
                m = re.match(r'^\s*(?:require\s+)?([\w./-]+\.[\w./-]+)\s+v(\S+)', line)
                if m and not line.strip().startswith('//'):
                    deps.append(("Go", m.group(1), f"v{m.group(2)}"))
        except OSError:
            pass

    # dedupe, preserving order
    seen, unique = set(), []
    for d in deps:
        if d not in seen:
            seen.add(d)
            unique.append(d)
    return {"deps": unique, "unpinned": sorted(set(unpinned)), "files": files}


def query_osv(deps, timeout: int = TIMEOUT, url: str = OSV_BATCH_URL):
    """Batch-query OSV. Returns (results, error) — results parallel `deps`.

    `error` is a string when the lookup could not be performed (offline, HTTP
    failure); in that case results is []. Never raises.
    """
    if not deps:
        return [], None
    queries = [{"package": {"name": n, "ecosystem": eco}, "version": v}
               for eco, n, v in deps[:MAX_QUERIES]]
    body = json.dumps({"queries": queries}).encode()
    req = urllib.request.Request(url, data=body,
                                headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode())
    except (urllib.error.URLError, urllib.error.HTTPError, OSError,
            json.JSONDecodeError, ValueError) as exc:
        return [], f"{type(exc).__name__}: dependency database unreachable"
    return payload.get("results", []), None


def _severity_of(vuln: dict) -> str:
    """Map an OSV vuln record to our severity buckets (best effort)."""
    for sev in (vuln.get("severity") or []):
        score = str(sev.get("score", ""))
        if any(tag in score for tag in ("CRITICAL", "/AV:N/", "HIGH")):
            return "high"
    db = (vuln.get("database_specific") or {}).get("severity", "")
    if isinstance(db, str) and db.upper() in ("CRITICAL", "HIGH"):
        return "high"
    if isinstance(db, str) and db.upper() == "MODERATE":
        return "medium"
    return "medium"


def scan(root, cfg: dict = None, fetch_details: bool = True) -> dict:
    """Full SCA pass: parse manifests → OSV lookup → structured findings."""
    parsed = parse_manifests(root)
    deps = parsed["deps"]
    out = {
        "manifests": parsed["files"],
        "dependencies": len(deps),
        "unpinned": parsed["unpinned"],
        "vulnerable": [],
        "error": None,
        "truncated": len(deps) > MAX_QUERIES,
    }
    if not deps:
        return out

    results, error = query_osv(deps)
    if error:
        out["error"] = error
        return out

    detail_budget = MAX_DETAIL_LOOKUPS if fetch_details else 0
    for (eco, name, ver), res in zip(deps, results):
        vulns = (res or {}).get("vulns") or []
        if not vulns:
            continue
        ids = [v.get("id") for v in vulns if v.get("id")]
        severity = "medium"
        if detail_budget > 0 and ids:
            detail_budget -= 1
            try:
                with urllib.request.urlopen(OSV_VULN_URL + ids[0], timeout=TIMEOUT) as r:
                    severity = _severity_of(json.loads(r.read().decode()))
            except Exception:
                severity = "medium"
        out["vulnerable"].append({
            "ecosystem": eco, "name": name, "version": ver,
            "ids": ids[:5], "count": len(ids), "severity": severity,
        })
    return out
