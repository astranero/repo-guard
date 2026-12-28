#!/usr/bin/env python3
"""
reachability — Tiered static call-graph reachability, CISA KEV, FIRST EPSS v4 & SSVC engine.

Implements two-tier lightweight static reachability plus four-signal risk prioritization:
- Tier 1 (Zero-Build Import & Phantom Reachability): Extracts external imports across
  Python, JS/TS, Go, and Rust, separating production vs. test-only imports and labeling
  components using Endor Labs's taxonomy (`Reachable Function`, `Reachable Dependency`,
  `Reachable by Inclusion`, `Test/Dev-Only`, `Unreachable Dependency`, `Phantom`).
- Tier 2 (Demand-Driven Symbol Reachability): For vulnerable packages exposing OSV
  `ecosystem_specific.imports[].symbols`, traces imported call targets in production code.
- KEV + EPSS v4 + SSVC 4-Tier Risk Policy: Enriches CVEs with CISA KEV (24h cached JSON
  with offline fallback) and FIRST EPSS v4 30-day exploitation probabilities, prioritizing
  findings into `Tier 1 — Act Now`, `Tier 2 — Attend`, `Tier 3 — Track*`, and `Tier 4 — Auto-VEX`.
"""
from __future__ import annotations

import ast
import http.client
import json
import re
import ssl
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

import gitignore_filter
import security_feeds

CISA_KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
FIRST_EPSS_URL = "https://api.first.org/data/v1/epss?cve="
CACHE_TTL_SECONDS = 86_400  # 24h
HTTP_TIMEOUT = 10

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
}

# Canonical Python import-name -> PyPI distribution-name mapping for common mismatches.
_PY_IMPORT_TO_DIST = {
    "pil": "pillow", "yaml": "pyyaml", "cv2": "opencv-python", "bs4": "beautifulsoup4",
    "sklearn": "scikit-learn", "jwt": "pyjwt", "crypto": "pycryptodome",
    "dotenv": "python-dotenv", "dateutil": "python-dateutil", "attr": "attrs",
    "pkg_resources": "setuptools", "gi": "pygobject", "magic": "python-magic",
    "serial": "pyserial", "usb": "pyusb", "wx": "wxpython", "jose": "python-jose",
    "multipart": "python-multipart", "dns": "dnspython", "docx": "python-docx",
    "fitz": "pymupdf", "lxml": "lxml", "psycopg2": "psycopg2-binary",
    "google": "google-api-python-client", "ruamel": "ruamel-yaml",
}
_PY_DIST_TO_IMPORT: dict[str, set[str]] = {}
for _imp, _dist in _PY_IMPORT_TO_DIST.items():
    _PY_DIST_TO_IMPORT.setdefault(_dist, set()).add(_imp)

_JS_IMPORT_RE = re.compile(
    r"""(?:import\s+(?:[^'"]+\s+from\s+)?|require\s*\(\s*)['"]([^./'"][^'"]*)['"]"""
)
_GO_IMPORT_RE = re.compile(r'^\s*(?:[A-Za-z_]\w*\s+)?"([^"]+)"')
_RUST_USE_RE = re.compile(r"^\s*(?:pub\s+)?use\s+([A-Za-z_][A-Za-z0-9_]*)::")

# Compact offline snapshot of high-profile CISA KEV CVEs (used only when network is disabled/offline).
_BUNDLED_KEV_SNAPSHOT = frozenset({
    "CVE-2021-44228", "CVE-2022-22965", "CVE-2023-38545",
    "CVE-2023-44487", "CVE-2024-21626", "CVE-2024-3400",
    "CVE-2024-4577", "CVE-2025-24813", "CVE-2025-32433",
})


def _norm_pkg(name: str) -> str:
    """Normalize package/module names to lowercase hyphen-separated keys."""
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def _is_test_path(rel_path: str) -> bool:
    """Return True if `rel_path` belongs to tests/specs/benchmarks."""
    low = rel_path.lower()
    parts = set(Path(low).parts)
    return bool(parts & {"tests", "test", "__tests__", "spec", "benchmark", "bench"}) or (
        "test_" in Path(low).name or "_test." in Path(low).name or ".spec." in Path(low).name
    )


def _record_py_import(node: ast.Import, modules: set[str], symbols: set[str]) -> None:
    """Record top-level module and full import names from an `import` statement."""
    for alias in node.names:
        modules.add(alias.name.split(".")[0])
        symbols.add(alias.name)


def _record_py_import_from(node: ast.ImportFrom, modules: set[str], symbols: set[str]) -> None:
    """Record absolute `from mod import name` module and symbol references."""
    if node.level != 0 or not node.module:
        return
    modules.add(node.module.split(".")[0])
    for alias in node.names:
        if alias.name != "*":
            symbols.add(f"{node.module}.{alias.name}")
            symbols.add(alias.name)


def _call_target_name(node: ast.Call) -> str | None:
    """Extract the attribute or function identifier invoked by an `ast.Call`."""
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    if isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _extract_python_imports_and_calls(source: str) -> tuple[set[str], set[str]]:
    """Return `(imported_top_modules, referenced_symbols)` from one Python file."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set(), set()
    modules: set[str] = set()
    symbols: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            _record_py_import(node, modules, symbols)
        elif isinstance(node, ast.ImportFrom):
            _record_py_import_from(node, modules, symbols)
        elif isinstance(node, ast.Call):
            target = _call_target_name(node)
            if target:
                symbols.add(target)
    return modules, symbols


def _extract_js_imports(source: str) -> set[str]:
    """Extract bare npm package specifiers from JS/TS source."""
    pkgs: set[str] = set()
    for match in _JS_IMPORT_RE.finditer(source):
        spec = match.group(1)
        if spec.startswith("node:"):
            continue
        if spec.startswith("@"):
            parts = spec.split("/")
            pkgs.add("/".join(parts[:2]) if len(parts) >= 2 else spec)
        else:
            pkgs.add(spec.split("/")[0])
    return pkgs


def _extract_go_and_rust_imports(source: str, ext: str) -> set[str]:
    """Extract external Go module paths or Rust crate names."""
    mods: set[str] = set()
    if ext == ".go":
        for line in source.splitlines():
            m = _GO_IMPORT_RE.match(line)
            if m and "." in m.group(1).split("/")[0]:
                mods.add(m.group(1))
    elif ext == ".rs":
        for line in source.splitlines():
            m = _RUST_USE_RE.match(line)
            if m and m.group(1) not in ("std", "core", "alloc", "crate", "self", "super"):
                mods.add(m.group(1))
    return mods


def _collect_local_py_modules(root: Path, py_files: list[Path]) -> set[str]:
    """Return top-level local Python package/module stems inside `root` (and `src/`)."""
    local: set[str] = set()
    for path in py_files:
        rel = path.relative_to(root)
        parts = rel.parts
        if parts[0] == "src" and len(parts) > 1:
            local.add(Path(parts[1]).stem)
        else:
            local.add(Path(parts[0]).stem)
    return local


_JS_EXTENSIONS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})


def _record_file_imports(path: Path, is_test: bool, buckets: dict[str, set[str]]) -> None:
    """Read one source file and accumulate its external imports into prod/test buckets."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    if path.suffix == ".py":
        mods, syms = _extract_python_imports_and_calls(text)
        buckets["test_py" if is_test else "prod_py"].update(mods)
        if not is_test:
            buckets["prod_syms"].update(syms)
        return
    if path.suffix in _JS_EXTENSIONS:
        buckets["test_npm" if is_test else "prod_npm"].update(_extract_js_imports(text))
        return
    mods = _extract_go_and_rust_imports(text, path.suffix)
    buckets["test_other" if is_test else "prod_other"].update(mods)


def analyze_imports(root: Path) -> dict[str, Any]:
    """Walk repo files to separate production imports, test-only imports, and call symbols."""
    root = Path(root).resolve()
    exts = {".py", ".go", ".rs", *_JS_EXTENSIONS}
    files = gitignore_filter.walk_files(root, extensions=exts, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True)
    py_files = [f for f in files if f.suffix == ".py"]
    buckets: dict[str, Any] = {
        "local_py": _collect_local_py_modules(root, py_files),
        "prod_py": set(), "test_py": set(), "prod_syms": set(),
        "prod_npm": set(), "test_npm": set(),
        "prod_other": set(), "test_other": set(),
        "source_files_seen": len(files),
    }
    for path in files:
        rel = path.relative_to(root).as_posix()
        _record_file_imports(path, _is_test_path(rel), buckets)
    return buckets


def _matches_pypi_import(comp_name: str, imported: set[str]) -> bool:
    """Return True if a PyPI distribution name matches any imported Python module."""
    norm = _norm_pkg(comp_name)
    imp_norms = {_norm_pkg(_PY_IMPORT_TO_DIST.get(m.lower(), m)) for m in imported}
    aliases = _PY_DIST_TO_IMPORT.get(norm, set())
    raw_lower = {m.lower() for m in imported}
    return norm in imp_norms or bool(aliases & raw_lower) or norm.replace("-", "_") in raw_lower


def _matches_npm_import(comp_name: str, imported: set[str]) -> bool:
    """Return True if an npm package name matches any imported JS/TS specifier."""
    return comp_name in imported or comp_name.lower() in {i.lower() for i in imported}


def _matches_go_import(comp_name: str, imported: set[str]) -> bool:
    """Return True if a Go module path matches any imported Go package."""
    prefix = comp_name + "/"
    return any(imp == comp_name or imp.startswith(prefix) for imp in imported)


def _matches_cargo_import(comp_name: str, imported: set[str]) -> bool:
    """Return True if a crates.io package matches any imported Rust crate."""
    return comp_name.replace("-", "_") in imported or comp_name in imported


_ECOSYSTEM_MATCHERS = {
    "PyPI": _matches_pypi_import,
    "npm": _matches_npm_import,
    "Go": _matches_go_import,
    "crates.io": _matches_cargo_import,
}

_ECOSYSTEM_IMPORT_KEYS = {
    "PyPI": ("prod_py", "test_py"),
    "npm": ("prod_npm", "test_npm"),
    "Go": ("prod_other", "test_other"),
    "crates.io": ("prod_other", "test_other"),
}


def _module_matches_component(ecosystem: str, comp_name: str, imported: set[str]) -> bool:
    """Return True if an SBOM component matches any module in `imported`."""
    matcher = _ECOSYSTEM_MATCHERS.get(ecosystem)
    return matcher(comp_name, imported) if matcher else False


def _classify_single_component(comp: dict[str, Any], import_info: dict[str, Any]) -> str:
    """Compute the Tier-1 reachability label for one SBOM component."""
    eco = str(comp.get("ecosystem") or "")
    name = str(comp.get("name") or "")
    keys = _ECOSYSTEM_IMPORT_KEYS.get(eco)
    if not keys:
        return "Reachable by Inclusion"
    if import_info.get("source_files_seen") == 0:
        return "Potentially Reachable"
    prod_set, test_set = import_info[keys[0]], import_info[keys[1]]
    if _module_matches_component(eco, name, prod_set):
        return "Reachable Dependency"
    if _module_matches_component(eco, name, test_set) or comp.get("dev"):
        return "Test/Dev-Only"
    return "Potentially Reachable" if comp.get("direct") else "Unreachable Dependency"


def _find_phantom_py_imports(declared_py: set[str], import_info: dict[str, Any]) -> list[str]:
    """Detect third-party Python imports missing from declared manifests/lockfiles."""
    if not declared_py:
        return []
    stdlib = getattr(sys, "stdlib_module_names", frozenset())
    local_py = {m.lower() for m in import_info["local_py"]}
    phantoms: list[str] = []
    for mod in sorted(import_info["prod_py"]):
        if mod in stdlib or mod.lower() in local_py or mod.startswith("_"):
            continue
        mapped = _norm_pkg(_PY_IMPORT_TO_DIST.get(mod.lower(), mod))
        if mapped not in declared_py and _norm_pkg(mod) not in declared_py:
            phantoms.append(mod)
    return phantoms


def classify_component_reachability(
    components: list[dict[str, Any]],
    import_info: dict[str, Any],
) -> tuple[dict[str, str], list[str]]:
    """Label each SBOM component's reachability and return `(purl -> label, phantom_py_imports)`."""
    labels: dict[str, str] = {}
    declared_py: set[str] = set()
    for comp in components:
        eco = str(comp.get("ecosystem") or "")
        name = str(comp.get("name") or "")
        purl = str(comp.get("purl") or name)
        if eco == "PyPI":
            declared_py.add(_norm_pkg(name))
        labels[purl] = _classify_single_component(comp, import_info)
    return labels, _find_phantom_py_imports(declared_py, import_info)


def _cache_dir() -> Path:
    """Return local user-scoped cache directory for 24h KEV/EPSS feeds."""
    return security_feeds.cache_root()


def _read_kev_cache(cache_file: Path, *, max_age: float | None = CACHE_TTL_SECONDS) -> set[str] | None:
    """Return cached KEV CVE IDs if `cache_file` is readable and within `max_age` (None = any age)."""
    if not cache_file.is_file():
        return None
    try:
        if max_age is not None and (time.time() - cache_file.stat().st_mtime) >= max_age:
            return None
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        cves = {str(c).upper() for c in (data.get("cves") or ()) if c}
        return cves or None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def _write_kev_cache(cache_file: Path, cves: set[str]) -> None:
    """Atomically persist fetched KEV CVE IDs to disk cache, ignoring I/O errors."""
    try:
        security_feeds.atomic_write_json(cache_file, {"cves": sorted(cves)})
    except OSError:
        return


def _https_get_json(url: str, timeout: float = HTTP_TIMEOUT) -> dict[str, Any] | None:
    """Fetch JSON strictly over HTTPS (never permits file:// or custom URI schemes)."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return None
    target = parsed.path or "/"
    if parsed.query:
        target = f"{target}?{parsed.query}"
    conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected
        parsed.hostname, parsed.port or 443, timeout=timeout, context=ssl.create_default_context()
    )
    try:
        conn.request("GET", target, headers={"Accept": "application/json", "User-Agent": "repo-guard/3.0"})
        resp = conn.getresponse()
        if resp.status != 200:
            return None
        payload = json.loads(resp.read().decode("utf-8"))
        return payload if isinstance(payload, dict) else None
    except (http.client.HTTPException, OSError, ValueError):
        return None
    finally:
        conn.close()


def fetch_kev_set(*, allow_network: bool = True) -> set[str]:
    """Return the set of CISA KEV CVE IDs (24h cached, stale-disk fallback before bundled snapshot)."""
    cache_file = _cache_dir() / "cisa-kev.json"
    cached = _read_kev_cache(cache_file, max_age=CACHE_TTL_SECONDS)
    if cached is not None:
        return cached
    if allow_network:
        payload = _https_get_json(CISA_KEV_URL)
        if payload:
            cves = {
                str(v.get("cveID")).upper()
                for v in (payload.get("vulnerabilities") or ())
                if isinstance(v, dict) and v.get("cveID")
            }
            if cves:
                _write_kev_cache(cache_file, cves)
                return cves
    stale = _read_kev_cache(cache_file, max_age=None)
    if stale is not None:
        return stale
    return set(_BUNDLED_KEV_SNAPSHOT)


def _fetch_epss_batch(batch: list[str]) -> dict[str, float] | None:
    """Fetch one FIRST EPSS batch URL; return None on network or parse failure."""
    payload = _https_get_json(FIRST_EPSS_URL + ",".join(batch))
    if payload is None:
        return None
    batch_scores: dict[str, float] = {}
    for row in payload.get("data") or ():
        if isinstance(row, dict) and row.get("cve") and row.get("epss") is not None:
            batch_scores[str(row["cve"]).upper()] = round(float(row["epss"]), 4)
    return batch_scores


def _read_epss_disk_cache(cache_file: Path) -> dict[str, dict[str, float]]:
    """Load persisted EPSS score entries `{cve: {'score': float, 'ts': float}}` safely."""
    raw = security_feeds.read_json_file(cache_file)
    entries = raw.get("scores") if isinstance(raw, dict) else None
    if not isinstance(entries, dict):
        return {}
    out: dict[str, dict[str, float]] = {}
    for cve, meta in entries.items():
        if isinstance(meta, dict) and isinstance(meta.get("score"), (int, float)):
            out[str(cve).upper()] = {"score": float(meta["score"]), "ts": float(meta.get("ts") or 0.0)}
    return out


def _write_epss_disk_cache(cache_file: Path, entries: dict[str, dict[str, float]]) -> None:
    """Persist up to 2,000 most-recent EPSS cache entries atomically, ignoring I/O errors."""
    ordered = sorted(entries.items(), key=lambda kv: kv[1].get("ts", 0.0), reverse=True)[:2000]
    try:
        security_feeds.atomic_write_json(cache_file, {"scores": dict(ordered)})
    except OSError:
        return


def _fetch_missing_epss(
    missing: list[str],
    disk: dict[str, dict[str, float]],
    now: float,
    cache_file: Path,
) -> dict[str, float]:
    """Fetch uncached EPSS CVE scores in batches of 50 and persist updates atomically."""
    fetched: dict[str, float] = {}
    for offset in range(0, len(missing), 50):
        batch_scores = _fetch_epss_batch(missing[offset:offset + 50])
        if batch_scores is None:
            break
        fetched.update(batch_scores)
    if fetched:
        for cve, val in fetched.items():
            disk[cve] = {"score": val, "ts": now}
        _write_epss_disk_cache(cache_file, disk)
    return fetched


def _partition_epss_cache(
    clean: list[str], disk: dict[str, dict[str, float]], now: float,
) -> tuple[dict[str, float], list[str]]:
    """Split CVE IDs into fresh cached scores and stale/missing IDs."""
    fresh: dict[str, float] = {}
    missing: list[str] = []
    for cve in clean:
        entry = disk.get(cve)
        if entry is not None and (now - entry["ts"]) < CACHE_TTL_SECONDS:
            fresh[cve] = entry["score"]
        else:
            missing.append(cve)
    return fresh, missing


def fetch_epss_scores(cve_ids: list[str], *, allow_network: bool = True) -> dict[str, float]:
    """Fetch FIRST EPSS v4 30-day exploitation probabilities with 24h atomic disk cache."""
    clean = sorted({c.upper() for c in cve_ids if c and c.upper().startswith("CVE-")})
    if not clean:
        return {}
    cache_file = _cache_dir() / "epss-cache.json"
    disk = _read_epss_disk_cache(cache_file)
    now = time.time()
    scores, missing = _partition_epss_cache(clean, disk, now)
    if missing and allow_network:
        scores.update(_fetch_missing_epss(missing, disk, now, cache_file))
    for cve in missing:
        if cve not in scores and cve in disk:
            scores[cve] = disk[cve]["score"]
    return scores


_SSVC_TIERS = {
    "tier1": {"tier": "Tier 1", "decision": "Act Now", "sla": "24-72h", "tone": "bad"},
    "tier2": {"tier": "Tier 2", "decision": "Attend", "sla": "7-14d", "tone": "warn"},
    "tier3": {"tier": "Tier 3", "decision": "Track*", "sla": "30d", "tone": "info"},
    "tier4": {"tier": "Tier 4", "decision": "Auto-VEX", "sla": "90d", "tone": "good"},
}
_REACHABLE_LABELS = frozenset({"Reachable Function", "Reachable Dependency", "Reachable by Inclusion"})
_TRACK_CVSS_LABELS = frozenset({"Reachable Dependency", "Potentially Reachable", "Reachable by Inclusion"})
_UNREACHABLE_LABELS = frozenset({"Unreachable Dependency", "Test/Dev-Only"})


def _to_float_or_zero(value: float | None) -> float:
    """Convert numeric score to float, defaulting non-numeric values to 0.0."""
    return float(value) if isinstance(value, (int, float)) else 0.0


def _is_tier1_ssvc(reachable: bool, is_kev: bool, epss_val: float, cvss_val: float, exposure: str) -> bool:
    """Return True if a vulnerability meets Tier 1 (Act Now) escalation criteria."""
    if not reachable:
        return False
    return (is_kev and exposure == "internet_facing") or (epss_val >= 0.50 and cvss_val >= 9.0)


def _is_tier3_ssvc(reachability: str, reachable: bool, epss_val: float, cvss_val: float) -> bool:
    """Return True if a vulnerability meets explicit Tier 3 (Track*) criteria."""
    if reachable and epss_val >= 0.01:
        return True
    return reachability in _TRACK_CVSS_LABELS and cvss_val >= 7.0


def classify_ssvc_tier(
    *,
    reachability: str,
    is_kev: bool,
    epss: float | None,
    cvss: float | None,
    exposure: str = "internal",
) -> dict[str, str]:
    """Map `(reachability, is_kev, epss, cvss, exposure)` into SSVC 4-tier priority & SLA."""
    reachable = reachability in _REACHABLE_LABELS
    epss_val = _to_float_or_zero(epss)
    cvss_val = _to_float_or_zero(cvss)

    if _is_tier1_ssvc(reachable, is_kev, epss_val, cvss_val, exposure):
        return dict(_SSVC_TIERS["tier1"])
    if is_kev or (reachable and epss_val >= 0.10):
        return dict(_SSVC_TIERS["tier2"])
    if _is_tier3_ssvc(reachability, reachable, epss_val, cvss_val):
        return dict(_SSVC_TIERS["tier3"])
    if reachability in _UNREACHABLE_LABELS and not is_kev and epss_val < 0.01:
        return dict(_SSVC_TIERS["tier4"])
    return dict(_SSVC_TIERS["tier3"])


def _extract_vuln_cves(vuln: dict[str, Any]) -> list[str]:
    """Extract uppercase CVE identifiers from a vulnerability's aliases and IDs."""
    raw_ids = [*(vuln.get("aliases") or ()), *(vuln.get("ids") or ())]
    return [str(cid).upper() for cid in raw_ids if str(cid).upper().startswith("CVE-")]


def _refine_tier2_reachability(base_label: str, vuln_syms: list[str], prod_syms: set[str]) -> str:
    """Refine a `Reachable Dependency` label using Tier-2 vulnerable symbol call evidence."""
    if not vuln_syms or base_label != "Reachable Dependency":
        return base_label
    return "Reachable Function" if any(s in prod_syms for s in vuln_syms) else "Potentially Reachable"


def _enrich_single_vuln(
    vuln: dict[str, Any],
    reach_by_purl: dict[str, str],
    prod_syms: set[str],
    context: dict[str, Any],
) -> None:
    """Attach Tier-2 reachability, KEV/EPSS signals, and SSVC tier to one vuln record."""
    purl = str(vuln.get("purl") or "")
    base_label = reach_by_purl.get(purl, "Potentially Reachable")
    r_label = _refine_tier2_reachability(base_label, vuln.get("symbols") or [], prod_syms)
    cves = _extract_vuln_cves(vuln)
    is_kev = any(c in context["kev_set"] for c in cves)
    epss_scores = [context["epss_map"][c] for c in cves if c in context["epss_map"]]
    max_epss = max(epss_scores) if epss_scores else None
    vuln["reachability"] = r_label
    vuln["kev"] = is_kev
    vuln["epss"] = max_epss
    vuln["ssvc"] = classify_ssvc_tier(
        reachability=r_label, is_kev=is_kev, epss=max_epss,
        cvss=vuln.get("cvss_score"), exposure=context["exposure"],
    )


def enrich_sbom_and_vulns(
    root: Path | str, sbom_summary: dict[str, Any], *, exposure: str = "internal", allow_network: bool = False,
) -> dict[str, Any]:
    """Attach Tier-1/2 reachability labels, KEV/EPSS v4 scores, and SSVC tiers to SBOM data."""
    root_path = Path(root).resolve()
    comps, vulns = sbom_summary.get("components") or [], sbom_summary.get("vulnerabilities") or []
    import_info = analyze_imports(root_path)
    reach_by_purl, phantoms = classify_component_reachability(comps, import_info)
    for comp in comps:
        comp["reachability"] = reach_by_purl.get(comp.get("purl") or "", "Potentially Reachable")
    all_cves = [cve for v in vulns for cve in _extract_vuln_cves(v)]
    context = {
        "kev_set": fetch_kev_set(allow_network=allow_network) if vulns else set(),
        "epss_map": fetch_epss_scores(all_cves, allow_network=allow_network) if all_cves else {},
        "exposure": exposure,
    }
    no_src = import_info.get("source_files_seen") == 0
    for vuln in vulns:
        _enrich_single_vuln(vuln, reach_by_purl, import_info["prod_syms"], context)
        if no_src:
            vuln["verdict"], vuln["auto_vex_not_affected"] = "unknown", False
    sbom_summary["phantom_imports"] = phantoms
    sbom_summary["reachability_counts"] = _count_labels(comps)
    return sbom_summary


def _count_labels(components: list[dict[str, Any]]) -> dict[str, int]:
    """Count SBOM components per reachability classification."""
    counts: dict[str, int] = {}
    for c in components:
        lbl = str(c.get("reachability") or "Unknown")
        counts[lbl] = counts.get(lbl, 0) + 1
    return counts
