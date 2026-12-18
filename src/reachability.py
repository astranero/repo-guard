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
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import gitignore_filter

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
            for alias in node.names:
                top = alias.name.split(".")[0]
                modules.add(top)
                symbols.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split(".")[0]
            modules.add(top)
            for alias in node.names:
                if alias.name != "*":
                    symbols.add(f"{node.module}.{alias.name}")
                    symbols.add(alias.name)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                symbols.add(node.func.attr)
            elif isinstance(node.func, ast.Name):
                symbols.add(node.func.id)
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


def analyze_imports(root: Path) -> dict[str, Any]:
    """Walk repo files to separate production imports, test-only imports, and call symbols."""
    root = Path(root).resolve()
    exts = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs"}
    files = gitignore_filter.walk_files(root, extensions=exts, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True)
    py_files = [f for f in files if f.suffix == ".py"]
    local_py = _collect_local_py_modules(root, py_files)

    prod_py, test_py, prod_syms = set(), set(), set()
    prod_npm, test_npm = set(), set()
    prod_other, test_other = set(), set()

    for path in files:
        rel = path.relative_to(root).as_posix()
        is_test = _is_test_path(rel)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if path.suffix == ".py":
            mods, syms = _extract_python_imports_and_calls(text)
            if is_test:
                test_py.update(mods)
            else:
                prod_py.update(mods)
                prod_syms.update(syms)
        elif path.suffix in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
            pkgs = _extract_js_imports(text)
            (test_npm if is_test else prod_npm).update(pkgs)
        else:
            mods = _extract_go_and_rust_imports(text, path.suffix)
            (test_other if is_test else prod_other).update(mods)

    return {
        "local_py": local_py,
        "prod_py": prod_py, "test_py": test_py, "prod_syms": prod_syms,
        "prod_npm": prod_npm, "test_npm": test_npm,
        "prod_other": prod_other, "test_other": test_other,
    }


def _module_matches_component(ecosystem: str, comp_name: str, imported: set[str]) -> bool:
    """Return True if an SBOM component matches any module in `imported`."""
    norm = _norm_pkg(comp_name)
    if ecosystem == "PyPI":
        imp_norms = {_norm_pkg(_PY_IMPORT_TO_DIST.get(m.lower(), m)) for m in imported}
        aliases = _PY_DIST_TO_IMPORT.get(norm, set())
        raw_lower = {m.lower() for m in imported}
        return norm in imp_norms or bool(aliases & raw_lower) or norm.replace("-", "_") in raw_lower
    if ecosystem == "npm":
        return comp_name in imported or comp_name.lower() in {i.lower() for i in imported}
    if ecosystem == "Go":
        return any(imp == comp_name or imp.startswith(comp_name + "/") for imp in imported)
    if ecosystem == "crates.io":
        return comp_name.replace("-", "_") in imported or comp_name in imported
    return False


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
            prod_set, test_set = import_info["prod_py"], import_info["test_py"]
        elif eco == "npm":
            prod_set, test_set = import_info["prod_npm"], import_info["test_npm"]
        elif eco in ("Go", "crates.io"):
            prod_set, test_set = import_info["prod_other"], import_info["test_other"]
        else:
            labels[purl] = "Reachable by Inclusion"
            continue

        if _module_matches_component(eco, name, prod_set):
            labels[purl] = "Reachable Dependency"
        elif _module_matches_component(eco, name, test_set) or comp.get("dev"):
            labels[purl] = "Test/Dev-Only"
        elif comp.get("direct"):
            labels[purl] = "Potentially Reachable"
        else:
            labels[purl] = "Unreachable Dependency"

    # Detect Phantom Python imports (third-party imports not declared in manifests/lockfiles).
    stdlib = getattr(sys, "stdlib_module_names", frozenset())
    local_py = {m.lower() for m in import_info["local_py"]}
    phantoms: list[str] = []
    if declared_py:
        for mod in sorted(import_info["prod_py"]):
            if mod in stdlib or mod.lower() in local_py or mod.startswith("_"):
                continue
            mapped = _norm_pkg(_PY_IMPORT_TO_DIST.get(mod.lower(), mod))
            if mapped not in declared_py and _norm_pkg(mod) not in declared_py:
                phantoms.append(mod)
    return labels, phantoms


def _cache_dir() -> Path:
    """Return local user-scoped cache directory for 24h KEV/EPSS feeds."""
    d = Path.home() / ".cache" / "repo-guard"
    try:
        d.mkdir(parents=True, exist_ok=True)
        return d
    except OSError:
        uid = getattr(os, "getuid", lambda: "user")()
        fallback = Path(tempfile.gettempdir()) / f"repo-guard-{uid}"
        fallback.mkdir(parents=True, exist_ok=True, mode=0o700)
        return fallback


def fetch_kev_set(*, allow_network: bool = True) -> set[str]:
    """Return the set of CISA KEV CVE IDs (24h cached, graceful offline fallback)."""
    cache_file = _cache_dir() / "cisa-kev.json"
    if cache_file.is_file():
        try:
            age = time.time() - cache_file.stat().st_mtime
            if age < CACHE_TTL_SECONDS:
                data = json.loads(cache_file.read_text(encoding="utf-8"))
                return set(data.get("cves") or ())
        except Exception:
            pass
    if not allow_network:
        return set(_BUNDLED_KEV_SNAPSHOT)
    try:
        with urllib.request.urlopen(CISA_KEV_URL, timeout=HTTP_TIMEOUT) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        cves = {
            str(v.get("cveID")).upper()
            for v in (payload.get("vulnerabilities") or ())
            if isinstance(v, dict) and v.get("cveID")
        }
        if cves:
            try:
                cache_file.write_text(json.dumps({"cves": sorted(cves)}), encoding="utf-8")
            except OSError:
                pass
            return cves
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        pass
    return set(_BUNDLED_KEV_SNAPSHOT)


def fetch_epss_scores(cve_ids: list[str], *, allow_network: bool = True) -> dict[str, float]:
    """Fetch FIRST EPSS v4 30-day exploitation probabilities for `cve_ids`."""
    clean = sorted({c.upper() for c in cve_ids if c and c.upper().startswith("CVE-")})
    if not clean or not allow_network:
        return {}
    scores: dict[str, float] = {}
    for offset in range(0, len(clean), 50):
        batch = clean[offset:offset + 50]
        url = FIRST_EPSS_URL + ",".join(batch)
        try:
            with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            for row in payload.get("data") or ():
                if isinstance(row, dict) and row.get("cve") and row.get("epss") is not None:
                    scores[str(row["cve"]).upper()] = round(float(row["epss"]), 4)
        except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
            break
    return scores


def classify_ssvc_tier(
    *,
    reachability: str,
    is_kev: bool,
    epss: float | None,
    cvss: float | None,
    exposure: str = "internal",
) -> dict[str, str]:
    """Map `(reachability, is_kev, epss, cvss, exposure)` into SSVC 4-tier priority & SLA."""
    reachable = reachability in ("Reachable Function", "Reachable Dependency", "Reachable by Inclusion")
    epss_val = float(epss) if isinstance(epss, (int, float)) else 0.0
    cvss_val = float(cvss) if isinstance(cvss, (int, float)) else 0.0

    if reachable and is_kev and exposure == "internet_facing":
        return {"tier": "Tier 1", "decision": "Act Now", "sla": "24-72h", "tone": "bad"}
    if reachable and epss_val >= 0.50 and cvss_val >= 9.0:
        return {"tier": "Tier 1", "decision": "Act Now", "sla": "24-72h", "tone": "bad"}
    if is_kev or (reachable and epss_val >= 0.10):
        return {"tier": "Tier 2", "decision": "Attend", "sla": "7-14d", "tone": "warn"}
    if (reachable and epss_val >= 0.01) or (reachability in ("Reachable Dependency", "Potentially Reachable", "Reachable by Inclusion") and cvss_val >= 7.0):
        return {"tier": "Tier 3", "decision": "Track*", "sla": "30d", "tone": "info"}
    if reachability in ("Unreachable Dependency", "Test/Dev-Only") and not is_kev and epss_val < 0.01:
        return {"tier": "Tier 4", "decision": "Auto-VEX", "sla": "90d", "tone": "good"}
    return {"tier": "Tier 3", "decision": "Track*", "sla": "30d", "tone": "info"}


def enrich_sbom_and_vulns(
    root: Path | str,
    sbom_summary: dict[str, Any],
    *,
    exposure: str = "internal",
    allow_network: bool = False,
) -> dict[str, Any]:
    """Attach Tier-1/2 reachability labels, KEV/EPSS v4 scores, and SSVC tiers to SBOM data."""
    root_path = Path(root).resolve()
    comps = sbom_summary.get("components") or []
    vulns = sbom_summary.get("vulnerabilities") or []
    import_info = analyze_imports(root_path)
    reach_by_purl, phantoms = classify_component_reachability(comps, import_info)

    for comp in comps:
        comp["reachability"] = reach_by_purl.get(comp.get("purl") or "", "Unreachable Dependency")

    all_cves = [
        alias for v in vulns
        for alias in ([*(v.get("aliases") or ()), *(v.get("ids") or ())])
        if str(alias).upper().startswith("CVE-")
    ]
    kev_set = fetch_kev_set(allow_network=allow_network) if vulns else set()
    epss_map = fetch_epss_scores(all_cves, allow_network=allow_network) if all_cves else {}

    prod_syms = import_info["prod_syms"]
    for v in vulns:
        purl = str(v.get("purl") or "")
        r_label = reach_by_purl.get(purl, "Potentially Reachable")
        # Tier-2 symbol refinement if vulnerable symbol list is present on advisory.
        vuln_syms = v.get("symbols") or []
        if vuln_syms and r_label == "Reachable Dependency":
            r_label = "Reachable Function" if any(s in prod_syms for s in vuln_syms) else "Potentially Reachable"
        cves = [str(c).upper() for c in ([*(v.get("aliases") or ()), *(v.get("ids") or ())]) if str(c).upper().startswith("CVE-")]
        is_kev = any(c in kev_set for c in cves)
        epss_scores = [epss_map[c] for c in cves if c in epss_map]
        max_epss = max(epss_scores) if epss_scores else None
        ssvc = classify_ssvc_tier(
            reachability=r_label, is_kev=is_kev, epss=max_epss,
            cvss=v.get("cvss_score"), exposure=exposure,
        )
        v["reachability"] = r_label
        v["kev"] = is_kev
        v["epss"] = max_epss
        v["ssvc"] = ssvc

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
