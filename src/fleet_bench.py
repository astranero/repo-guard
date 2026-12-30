#!/usr/bin/env python3
"""fleet_bench — Zero-SaaS Multi-Repo Governance (`repo-guard fleet`) & 5-Tier De-Leaked Bench (`repo-guard bench`)."""
from __future__ import annotations

import argparse, ast, base64, datetime, hashlib, json, math, operator, random, re
import sqlite3, statistics, tempfile, time, tracemalloc, urllib.parse
from pathlib import Path
from typing import Any

DEFAULT_FLEET_DB, DEFAULT_CUTOFF_DATE = Path.home() / ".cache" / "repo-guard" / "fleet.sqlite", "2025-01-01"
_CWE_RE, _PKG_SPEC_RE = re.compile(r"\b(CWE-\d+)\b", re.IGNORECASE), re.compile(r"^\s*(@?[^@\s]+?)(?:@(>=|<=|==|>|<)?\s*([^\s]+))?\s*$")
_SARIF_SEV, _VER_OPS = {"error": "high", "warning": "medium", "note": "low", "none": "info"}, {">=": operator.ge, "<=": operator.le, "==": operator.eq, ">": operator.gt, "<": operator.lt}
_TRUE_STRS = frozenset({"1", "true", "yes", "reachable", "reachable function", "reachable dependency", "reachable by inclusion"})
_SUFFIXES = (".sarif.json", ".cdx.json", ".spdx.json", ".openvex.json", ".vex.json", ".summary.json", ".report.json", ".sarif", ".json")
_SPDX_VEX_STATUS = {"security_VexAffectedVulnAssessmentRelationship": "affected", "security_VexNotAffectedVulnAssessmentRelationship": "not_affected", "security_VexFixedVulnAssessmentRelationship": "fixed", "security_VexUnderInvestigationVulnAssessmentRelationship": "under_investigation"}
_SCHEMA_SQL: tuple[str, ...] = (
    "CREATE TABLE IF NOT EXISTS repos (repo_id TEXT PRIMARY KEY, name TEXT NOT NULL, path TEXT DEFAULT '', scanned_at TEXT DEFAULT '', passed INTEGER DEFAULT 1, quality_score REAL, security_score REAL, drift_score REAL, sbom_score REAL, total_findings INTEGER DEFAULT 0, high_count INTEGER DEFAULT 0, cra_ready INTEGER DEFAULT 0)",
    "CREATE TABLE IF NOT EXISTS packages (repo_id TEXT NOT NULL, name TEXT NOT NULL, version TEXT DEFAULT '', ecosystem TEXT DEFAULT '', purl TEXT DEFAULT '', direct INTEGER DEFAULT 0, reachable INTEGER DEFAULT 0, license TEXT DEFAULT '', UNIQUE(repo_id, name, version, ecosystem))",
    "CREATE TABLE IF NOT EXISTS findings (repo_id TEXT NOT NULL, fingerprint TEXT NOT NULL, severity TEXT DEFAULT 'low', category TEXT DEFAULT 'general', rule_id TEXT DEFAULT '', cwe TEXT DEFAULT '', file TEXT DEFAULT '', line INTEGER DEFAULT 0, message TEXT DEFAULT '', UNIQUE(repo_id, fingerprint))",
    "CREATE TABLE IF NOT EXISTS vex_statements (repo_id TEXT NOT NULL, vuln_id TEXT NOT NULL, purl TEXT DEFAULT '', status TEXT DEFAULT 'under_investigation', justification TEXT DEFAULT '', UNIQUE(repo_id, vuln_id, purl))",
    "CREATE INDEX IF NOT EXISTS idx_packages_name ON packages(name, version)", "CREATE INDEX IF NOT EXISTS idx_findings_cwe ON findings(cwe)", "CREATE INDEX IF NOT EXISTS idx_findings_repo_sev ON findings(repo_id, severity)",
)
_DUCKDB_COPY_SQL: tuple[str, ...] = ("CREATE OR REPLACE TABLE repos AS SELECT * FROM src_fleet.repos", "CREATE OR REPLACE TABLE packages AS SELECT * FROM src_fleet.packages", "CREATE OR REPLACE TABLE findings AS SELECT * FROM src_fleet.findings", "CREATE OR REPLACE TABLE vex_statements AS SELECT * FROM src_fleet.vex_statements")

def _utc_now() -> str: return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def _list_dicts(obj: Any) -> list[dict[str, Any]]: return [x for x in obj if isinstance(x, dict)] if isinstance(obj, (list, tuple)) else []
def _parse_ver_tuple(ver: str) -> tuple[int, ...]: return tuple(int(n) for n in re.findall(r"\d+", ver or "")) or (0,)
def _finding_fp(rule_id: str, file_path: str, line: int, message: str) -> str: return hashlib.sha256(f"{rule_id}|{file_path}|{line}|{message}".encode("utf-8", errors="replace")).hexdigest()
def _as_flag(value: Any) -> int: return int(bool(value)) if isinstance(value, (bool, int, float)) else int(str(value or "").strip().lower() in _TRUE_STRS)
def _is_spdx_jsonld(doc: dict[str, Any]) -> bool: return "@graph" in doc or "spdx.org/rdf/3." in str(doc.get("@context", ""))
def _is_summary_doc(doc: dict[str, Any]) -> bool: return "scores" in doc or ("findings" in doc and ("project_name" in doc or "passed" in doc))
def _is_cdx_cra_profile(doc: dict[str, Any]) -> bool: return any("bsi:tr-03183-2" in _first_str(p, "name") for p in _list_dicts(_dict_get(doc, "metadata", "properties"))) and not doc.get("vulnerabilities")
def _load_duckdb() -> Any | None:
    try:
        import duckdb  # type: ignore[import-not-found]
        return duckdb
    except ImportError: return None
def _dict_get(obj: Any, *keys: str) -> Any:
    cur = obj
    for key in keys:
        if not isinstance(cur, dict): return None
        cur = cur.get(key)
    return cur
def _first_str(mapping: Any, *keys: str, default: str = "") -> str:
    return next((str(v).strip() for k in keys if isinstance(mapping, dict) and (v := mapping.get(k)) is not None and str(v).strip()), default)
def _load_json_doc(source: dict[str, Any] | Path | str) -> tuple[dict[str, Any], Path | None]:
    if isinstance(source, dict): return source, None
    path = Path(source); parsed = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict): raise ValueError(f"Expected JSON object in {path}")
    return parsed, path
def _version_matches(actual: str, op: str | None, target: str | None) -> bool:
    if not target: return True
    act, tgt = (actual or "").strip(), target.strip()
    if op in _VER_OPS: return bool(_VER_OPS[op](_parse_ver_tuple(act), _parse_ver_tuple(tgt)))
    prefix = tgt[:-2] if tgt.endswith(".*") else tgt
    return act == prefix or act.startswith(prefix + ".")
def _ecosystem_from_purl(purl: str, fallback: str = "") -> str:
    if purl.startswith("pkg:") and (head := purl[4:].split("/", 1)[0].strip().lower()): return head
    return (fallback or "").strip().lower()
def _extract_cwe(*items: Any) -> str:
    for item in items:
        if isinstance(item, (list, tuple)) and (hit := _extract_cwe(*item)): return hit
        if item and not isinstance(item, (list, tuple)) and (found := _CWE_RE.search(str(item))): return found.group(1).upper()
    return ""
def _strip_suffix(path: Path) -> str:
    low = path.name.lower()
    return next((path.name[: len(path.name) - len(s)] or path.stem for s in _SUFFIXES if low.endswith(s)), path.stem)
def _path_repo_id(path: Path, root: Path | None) -> str:
    if root is not None:
        try:
            rel = path.resolve().relative_to(root.resolve())
            if len(rel.parts) > 1: return rel.parts[0]
        except ValueError: pass
    return _strip_suffix(path)
def _infer_repo_id(doc: dict[str, Any], path: Path | None, root: Path | None = None) -> str:
    found = _first_str(doc, "repo_id", "project_name", "name") or _first_str(_dict_get(doc, "metadata", "component"), "name")
    return found or (_path_repo_id(path, root) if path is not None else "unknown-repo")
def _cdx_license(comp: dict[str, Any]) -> str: return " AND ".join(lic for e in _list_dicts(comp.get("licenses")) if (lic := _first_str(e, "expression") or _first_str(e.get("license"), "id", "name")))
def _cdx_one_pkg(comp: dict[str, Any], direct_refs: set[str]) -> dict[str, Any]:
    props, purl = {_first_str(p, "name"): str(p.get("value", "")) for p in _list_dicts(comp.get("properties"))}, _first_str(comp, "purl")
    direct = _as_flag(props["repo-guard:direct"]) if "repo-guard:direct" in props else int(_first_str(comp, "bom-ref", default=purl) in direct_refs)
    reach = props.get("repo-guard:reachable", comp.get("reachable", comp.get("reachability", 0)))
    return {"name": _first_str(comp, "name"), "version": _first_str(comp, "version"), "ecosystem": _ecosystem_from_purl(purl, props.get("repo-guard:ecosystem", "")), "purl": purl, "direct": direct, "reachable": _as_flag(reach), "license": _cdx_license(comp)}
def _cdx_vex_rows(doc: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for vuln in _list_dicts(doc.get("vulnerabilities")):
        if not (vid := _first_str(vuln, "id")): continue
        ana = vuln.get("analysis") if isinstance(vuln.get("analysis"), dict) else {}
        status, just = _first_str(ana, "state", default="under_investigation"), _first_str(ana, "justification")
        rows.extend({"vuln_id": vid, "purl": str(a["ref"]), "status": status, "justification": just} for a in _list_dicts(vuln.get("affects")) if a.get("ref"))
    return rows
def _parse_cdx(doc: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    root_ref = _first_str(_dict_get(doc, "metadata", "component"), "bom-ref")
    direct_refs = {str(r) for d in _list_dicts(doc.get("dependencies")) if d.get("ref") == root_ref for r in (d.get("dependsOn") or ())}
    return [_cdx_one_pkg(c, direct_refs) for c in _list_dicts(doc.get("components")) if c.get("name")], _cdx_vex_rows(doc)
def _spdx_props(node: dict[str, Any]) -> dict[str, str]: return {_first_str(it, "extension_cdxPropertyName"): str(it.get("extension_cdxPropertyValue", "")) for ext in _list_dicts(node.get("extension")) for it in _list_dicts(ext.get("extension_cdxProperty"))}
def _spdx_vuln_map(graph: list[dict[str, Any]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for node in graph:
        if node.get("type") == "security_Vulnerability" and node.get("spdxId"):
            ident = next((_first_str(e, "identifier") for e in _list_dicts(node.get("externalIdentifier")) if e.get("identifier")), "")
            out[str(node["spdxId"])] = ident or _first_str(node, "summary", default="UNKNOWN")
    return out
def _spdx_vex_rows(graph: list[dict[str, Any]], pkg_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    vuln_map, rows = _spdx_vuln_map(graph), []
    for node in graph:
        if not (status := _SPDX_VEX_STATUS.get(str(node.get("type", "")))): continue
        vid, just = vuln_map.get(str(node.get("from", "")), _first_str(node, "from", default="UNKNOWN")), _first_str(node, "security_justificationType")
        targets = node.get("to") if isinstance(node.get("to"), list) else [node.get("security_assessedElement")]
        rows.extend({"vuln_id": vid, "purl": _first_str(pkg_by_id.get(str(t)), "software_packageUrl", default=str(t)), "status": status, "justification": just} for t in targets if t)
    return rows
def _spdx_one_pkg(node: dict[str, Any], direct_ids: set[str]) -> dict[str, Any]:
    props, purl, sid = _spdx_props(node), _first_str(node, "software_packageUrl"), _first_str(node, "spdxId")
    direct = _as_flag(props["repo-guard:direct"]) if "repo-guard:direct" in props else int(sid in direct_ids)
    return {"name": _first_str(node, "name"), "version": _first_str(node, "software_packageVersion"), "ecosystem": _ecosystem_from_purl(purl, props.get("repo-guard:ecosystem", "")), "purl": purl, "direct": direct, "reachable": _as_flag(props.get("repo-guard:reachable", node.get("reachable", 0))), "license": _first_str(node, "declaredLicense", "effectiveLicense")}
def _spdx_direct_ids(graph: list[dict[str, Any]], root_ids: set[str]) -> set[str]: return {str(t) for n in graph if n.get("type") == "Relationship" and n.get("relationshipType") == "dependsOn" and n.get("from") in root_ids for t in (n.get("to") or ())}
def _parse_spdx_jsonld(doc: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    graph = _list_dicts(doc.get("@graph"))
    root_ids = set(next((n for n in graph if n.get("type") == "SpdxDocument"), {}).get("rootElement") or ())
    direct_ids, pkg_nodes = _spdx_direct_ids(graph, root_ids), [n for n in graph if n.get("type") == "software_Package"]
    pkg_by_id, skip_root = {_first_str(n, "spdxId"): n for n in pkg_nodes}, len(pkg_nodes) > 1
    pkgs = [_spdx_one_pkg(n, direct_ids) for n in pkg_nodes if not (skip_root and _first_str(n, "spdxId") in root_ids and n.get("software_primaryPurpose") == "application")]
    return pkgs, _spdx_vex_rows(graph, pkg_by_id)
def _spdx_legacy_pkg(pkg: dict[str, Any], direct_ids: set[str]) -> dict[str, Any]:
    purl, lic = next((_first_str(r, "referenceLocator") for r in _list_dicts(pkg.get("externalRefs")) if r.get("referenceType") == "purl"), ""), _first_str(pkg, "licenseDeclared")
    return {"name": _first_str(pkg, "name"), "version": _first_str(pkg, "versionInfo"), "ecosystem": _ecosystem_from_purl(purl), "purl": purl, "direct": int(_first_str(pkg, "SPDXID") in direct_ids), "reachable": _as_flag(pkg.get("reachable", 0)), "license": "" if lic == "NOASSERTION" else lic}
def _parse_spdx_legacy(doc: dict[str, Any]) -> list[dict[str, Any]]:
    direct_ids = {_first_str(r, "relatedSpdxElement") for r in _list_dicts(doc.get("relationships")) if r.get("relationshipType") == "DEPENDS_ON"}
    return [_spdx_legacy_pkg(p, direct_ids) for p in _list_dicts(doc.get("packages")) if p.get("SPDXID") != "SPDXRef-RootApplication"]
def _sarif_loc_fp(res: dict[str, Any], rule_id: str, msg: str) -> tuple[str, int, str]:
    locs = _list_dicts(res.get("locations"))
    phys = locs[0].get("physicalLocation") if locs else {}
    file_uri, line = _first_str(_dict_get(phys, "artifactLocation"), "uri"), int(_dict_get(phys, "region", "startLine") or 0)
    fps = res.get("partialFingerprints") if isinstance(res.get("partialFingerprints"), dict) else {}
    return file_uri, line, _first_str(fps, "primaryLocationLineHash") or next((str(v) for v in fps.values() if v), _finding_fp(rule_id, file_uri, line, msg))
def _sarif_one_result(res: dict[str, Any], rules: dict[str, dict[str, Any]]) -> dict[str, Any]:
    rule_id, msg = _first_str(res, "ruleId"), _first_str(res.get("message"), "text")
    rule = rules.get(rule_id) or {}
    level = (_first_str(res, "level") or _first_str(_dict_get(rule, "defaultConfiguration"), "level", default="warning")).lower()
    file_uri, line, fp = _sarif_loc_fp(res, rule_id, msg)
    tags = list(_dict_get(rule, "properties", "tags") or ()) + list(_dict_get(res, "properties", "tags") or ())
    cat = next((str(t) for t in tags if not _CWE_RE.match(str(t)) and ":" not in str(t)), "")
    return {"fingerprint": fp, "severity": _SARIF_SEV.get(level, "medium"), "category": cat or (rule_id.split("/")[1] if "/" in rule_id else "security"), "rule_id": rule_id, "cwe": _extract_cwe(tags, msg), "file": file_uri, "line": line, "message": msg}
def _parse_sarif(doc: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in _list_dicts(doc.get("runs")):
        rules = {_first_str(r, "id"): r for r in _list_dicts(_dict_get(run, "tool", "driver", "rules")) if r.get("id")}
        rows.extend(_sarif_one_result(res, rules) for res in _list_dicts(run.get("results")))
    return rows
def _extract_cra_ready(doc: dict[str, Any], sbom_score: float | None) -> int:
    for val in (doc.get("cra_ready"), _dict_get(doc, "compliance", "eu_cra", "passed"), _dict_get(doc, "sbom", "cra_ready"), _dict_get(doc, "sbom", "eu_cra", "passed")):
        if val is not None: return int(bool(val))
    sbom_obj = doc.get("sbom") if isinstance(doc.get("sbom"), dict) else {}
    return int(sbom_score is not None and float(sbom_score) >= 80.0 and not sbom_obj.get("missing_lockfiles") and not sbom_obj.get("unpinned"))
def _classify_spdx3_graph(doc: dict[str, Any]) -> str:
    graph = _list_dicts(doc.get("@graph"))
    if any(str(n.get("type", "")).startswith("security_Vex") for n in graph):
        return "vex"
    return "sbom" if any(n.get("type") == "software_Package" for n in graph) else "vex"


def _classify_artifact(doc: dict[str, Any], path: Path) -> str:
    if doc.get("version") == "2.1.0" and isinstance(doc.get("runs"), list): return "sarif"
    if doc.get("bomFormat") == "CycloneDX" or str(doc.get("spdxVersion", "")).startswith("SPDX-2."): return "sbom"
    if _is_spdx_jsonld(doc): return _classify_spdx3_graph(doc)
    if isinstance(doc.get("statements"), list): return "vex"
    return "summary" if _is_summary_doc(doc) else ("sarif" if path.suffix.lower() == ".sarif" else "")
def _parse_openvex(doc: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for stmt in _list_dicts(doc.get("statements")):
        vid, status, just = _first_str(stmt.get("vulnerability"), "name"), _first_str(stmt, "status", default="under_investigation"), _first_str(stmt, "justification")
        prods = stmt.get("products") if isinstance(stmt.get("products"), list) and stmt["products"] else [{"@id": ""}]
        rows.extend({"vuln_id": vid, "purl": _first_str(p, "@id") if isinstance(p, dict) else str(p), "status": status, "justification": just} for p in prods)
    return rows

class FleetStore:
    """Zero-SaaS local SQLite WAL governance store with optional DuckDB analytical bridge."""
    def __init__(self, db_path: Path | str = DEFAULT_FLEET_DB) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        try:
            conn.row_factory = sqlite3.Row
            for stmt in ("PRAGMA busy_timeout=5000", "PRAGMA journal_mode=WAL", "PRAGMA synchronous=NORMAL", *_SCHEMA_SQL):
                conn.execute(stmt)
            conn.commit()
        except Exception:
            conn.close()
            raise
        self._conn = conn
    def close(self) -> None:
        """Close the SQLite connection."""
        self._conn.close()
    def __enter__(self) -> FleetStore: return self
    def __exit__(self, *_exc: Any) -> None: self.close()
    @staticmethod
    def duckdb_available() -> bool:
        """Return True when the optional `duckdb` accelerator package is installed."""
        return _load_duckdb() is not None
    def export_duckdb(self, target_path: Path | str) -> Path:
        """Export all fleet governance tables into a DuckDB database file (requires `duckdb`)."""
        if (duckdb := _load_duckdb()) is None: raise RuntimeError("Optional dependency 'duckdb' is not installed")
        out_path = Path(target_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        dconn = duckdb.connect(str(out_path))
        try:
            dconn.execute("INSTALL sqlite; LOAD sqlite;")
            dconn.execute("ATTACH ? AS src_fleet (TYPE SQLITE)", [str(self.db_path.resolve())])
            for stmt in _DUCKDB_COPY_SQL: dconn.execute(stmt)
        finally: dconn.close()
        return out_path
    def _ensure_repo(self, repo_id: str, name: str = "", *, cra_ready: int | None = None) -> None:
        self._conn.execute("INSERT OR IGNORE INTO repos (repo_id, name, scanned_at, cra_ready) VALUES (?, ?, ?, ?)", (repo_id, name or repo_id, _utc_now(), int(cra_ready or 0)))
        if cra_ready is not None: self._conn.execute("UPDATE repos SET cra_ready = MAX(cra_ready, ?) WHERE repo_id = ?", (int(cra_ready), repo_id))
    def _upsert_package(self, repo_id: str, pkg: dict[str, Any]) -> None:
        if not (name := _first_str(pkg, "name")): return
        purl = _first_str(pkg, "purl")
        sql = "INSERT INTO packages (repo_id, name, version, ecosystem, purl, direct, reachable, license) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(repo_id, name, version, ecosystem) DO UPDATE SET purl=CASE WHEN excluded.purl != '' THEN excluded.purl ELSE packages.purl END, direct=MAX(packages.direct, excluded.direct), reachable=MAX(packages.reachable, excluded.reachable), license=CASE WHEN excluded.license != '' THEN excluded.license ELSE packages.license END"
        self._conn.execute(sql, (repo_id, name, _first_str(pkg, "version"), _ecosystem_from_purl(purl, _first_str(pkg, "ecosystem")), purl, _as_flag(pkg.get("direct", 0)), _as_flag(pkg.get("reachable", 0)), _first_str(pkg, "license")))
    def _insert_finding(self, repo_id: str, item: dict[str, Any]) -> None:
        rule_id, file_path, line, msg = _first_str(item, "rule_id"), _first_str(item, "file"), int(item.get("line") or 0), _first_str(item, "message")
        fp = _first_str(item, "fingerprint", default=_finding_fp(rule_id, file_path, line, msg))
        self._conn.execute("INSERT OR REPLACE INTO findings (repo_id, fingerprint, severity, category, rule_id, cwe, file, line, message) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (repo_id, fp, _first_str(item, "severity", default="low").lower(), _first_str(item, "category", default="general").lower(), rule_id, _first_str(item, "cwe", default=_extract_cwe(msg)), file_path, line, msg))
    def _insert_vex(self, repo_id: str, stmt: dict[str, Any]) -> None:
        if vid := _first_str(stmt, "vuln_id"): self._conn.execute("INSERT OR REPLACE INTO vex_statements (repo_id, vuln_id, purl, status, justification) VALUES (?, ?, ?, ?, ?)", (repo_id, vid, _first_str(stmt, "purl"), _first_str(stmt, "status", default="under_investigation"), _first_str(stmt, "justification")))
    def _sync_finding_counts(self, repo_id: str) -> None:
        row = self._conn.execute("SELECT COUNT(*) AS tot, SUM(CASE WHEN severity IN ('high','critical') THEN 1 ELSE 0 END) AS hi FROM findings WHERE repo_id = ?", (repo_id,)).fetchone()
        self._conn.execute("UPDATE repos SET total_findings = ?, high_count = ? WHERE repo_id = ?", (int(row["tot"] or 0), int(row["hi"] or 0), repo_id))
    def _ingest_summary_pkgs(self, repo_id: str, doc: dict[str, Any]) -> None:
        sbom_obj = doc.get("sbom") if isinstance(doc.get("sbom"), dict) else {}
        reach_keys = {(_first_str(v, "name").lower(), _first_str(v, "version")) for v in _list_dicts(sbom_obj.get("vulnerabilities")) if _as_flag(v.get("reachability"))}
        for raw in _list_dicts(sbom_obj.get("components")) + _list_dicts(doc.get("packages")):
            entry = dict(raw)
            if isinstance(entry.get("licenses"), list) and not entry.get("license"): entry["license"] = " AND ".join(str(x) for x in entry["licenses"] if x)
            if (_first_str(entry, "name").lower(), _first_str(entry, "version")) in reach_keys: entry["reachable"] = 1
            elif "reachability" in entry and "reachable" not in entry: entry["reachable"] = _as_flag(entry["reachability"])
            self._upsert_package(repo_id, entry)
    def ingest_summary_json(self, summary_dict_or_path: dict[str, Any] | Path | str, *, repo_id: str | None = None) -> str:
        """Ingest a repo-guard JSON summary or SPA report into the fleet store."""
        doc, path = _load_json_doc(summary_dict_or_path)
        rid, scores = repo_id or _infer_repo_id(doc, path), doc.get("scores") if isinstance(doc.get("scores"), dict) else {}
        sbom_score = scores.get("sbom") if scores.get("sbom") is not None else _dict_get(doc, "sbom", "quality", "score")
        findings, gate_passed = _list_dicts(doc.get("findings")), _dict_get(doc, "gate", "passed")
        passed_val = doc.get("passed", True if gate_passed is None else gate_passed)
        high_cnt = sum(1 for f in findings if _first_str(f, "severity").lower() in ("high", "critical"))
        upsert_sql = "INSERT INTO repos (repo_id, name, path, scanned_at, passed, quality_score, security_score, drift_score, sbom_score, total_findings, high_count, cra_ready) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(repo_id) DO UPDATE SET name=excluded.name, path=excluded.path, scanned_at=excluded.scanned_at, passed=excluded.passed, quality_score=excluded.quality_score, security_score=excluded.security_score, drift_score=excluded.drift_score, sbom_score=excluded.sbom_score, total_findings=excluded.total_findings, high_count=excluded.high_count, cra_ready=excluded.cra_ready"
        with self._conn:
            self._conn.execute(upsert_sql, (rid, _first_str(doc, "project_name", "name", default=rid), _first_str(doc, "path", "project_path"), _first_str(doc, "scanned_at", "timestamp", default=_utc_now()), int(bool(passed_val)), scores.get("quality"), scores.get("security"), scores.get("drift"), sbom_score, int(doc.get("total_findings", len(findings))), int(doc.get("high_count", high_cnt)), _extract_cra_ready(doc, sbom_score)))
            self._conn.execute("DELETE FROM findings WHERE repo_id = ?", (rid,))
            for item in findings: self._insert_finding(rid, item)
            if findings: self._sync_finding_counts(rid)
            self._ingest_summary_pkgs(rid, doc)
            for stmt in _list_dicts(doc.get("vex_statements")): self._insert_vex(rid, stmt)
        return rid
    def ingest_sarif_file(self, repo_id: str, sarif_path: Path | str | dict[str, Any]) -> int:
        """Ingest SARIF 2.1.0 results for `repo_id` and return ingested finding count."""
        rows = _parse_sarif(_load_json_doc(sarif_path)[0])
        with self._conn:
            self._ensure_repo(repo_id)
            for row in rows: self._insert_finding(repo_id, row)
            self._sync_finding_counts(repo_id)
        return len(rows)
    def ingest_sbom_file(self, repo_id: str, sbom_path: Path | str | dict[str, Any]) -> int:
        """Ingest CycloneDX 1.6+, SPDX 3.0.1 JSON-LD, or SPDX 2.3 components and VEX data."""
        doc, pkgs, vex_rows, cra_hint = _load_json_doc(sbom_path)[0], [], [], None
        if doc.get("bomFormat") == "CycloneDX": pkgs, vex_rows, cra_hint = (*_parse_cdx(doc), 1 if _is_cdx_cra_profile(doc) else None)
        elif _is_spdx_jsonld(doc): pkgs, vex_rows = _parse_spdx_jsonld(doc)
        elif str(doc.get("spdxVersion", "")).startswith("SPDX-2."): pkgs = _parse_spdx_legacy(doc)
        with self._conn:
            self._ensure_repo(repo_id, cra_ready=cra_hint)
            for pkg in pkgs: self._upsert_package(repo_id, pkg)
            for stmt in vex_rows: self._insert_vex(repo_id, stmt)
        return len(pkgs)
    def ingest_vex_file(self, repo_id: str, vex_path: Path | str | dict[str, Any]) -> int:
        """Ingest OpenVEX 0.2.0 or SPDX 3.0.1 Security Profile VEX statements for `repo_id`."""
        doc = _load_json_doc(vex_path)[0]
        rows = _parse_openvex(doc) if isinstance(doc.get("statements"), list) else (_parse_spdx_jsonld(doc)[1] if "@graph" in doc else [])
        with self._conn:
            self._ensure_repo(repo_id)
            for row in rows: self._insert_vex(repo_id, row)
        return len(rows)
    def _ingest_secondary(self, kind: str, repo_id: str, doc: dict[str, Any], stats: dict[str, int]) -> None:
        stat_key, fn = {"sarif": ("sarif_files", self.ingest_sarif_file), "sbom": ("sbom_files", self.ingest_sbom_file), "vex": ("vex_files", self.ingest_vex_file)}[kind]
        fn(repo_id, doc); stats[stat_key] += 1
    def ingest_directory(self, artifacts_dir: Path | str) -> dict[str, Any]:
        """Recursively discover and ingest summary, SARIF, CycloneDX, SPDX, and VEX JSON artifacts."""
        root = Path(artifacts_dir)
        files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in (".json", ".sarif"))
        stats, secondary = {"files_scanned": len(files), "summaries": 0, "sarif_files": 0, "sbom_files": 0, "vex_files": 0, "skipped": 0}, []
        for path in files:
            try: doc = _load_json_doc(path)[0]
            except (OSError, ValueError, json.JSONDecodeError): stats["skipped"] += 1; continue
            kind = _classify_artifact(doc, path)
            if kind == "summary": self.ingest_summary_json(doc, repo_id=_infer_repo_id(doc, path, root)); stats["summaries"] += 1
            elif kind: secondary.append((kind, path, doc))
            else: stats["skipped"] += 1
        for kind, path, doc in secondary: self._ingest_secondary(kind, _infer_repo_id(doc, path, root), doc, stats)
        stats["repos_total"] = int(self._conn.execute("SELECT COUNT(*) FROM repos").fetchone()[0])
        return stats
    def query_package(self, pkg_spec: str, *, reachable_only: bool = False) -> list[dict[str, Any]]:
        """Answer which repos use (or reachably invoke) `pkg`, `pkg@ver`, or `pkg@>=ver`."""
        if not (match := _PKG_SPEC_RE.match(pkg_spec or "")): return []
        pkg_name, op, target_ver = match.group(1).strip(), match.group(2), match.group(3)
        sql = "SELECT p.repo_id, r.name AS repo_name, p.name, p.version, p.ecosystem, p.purl, p.direct, p.reachable, p.license, r.passed FROM packages p JOIN repos r ON r.repo_id = p.repo_id WHERE LOWER(p.name) = LOWER(?) ORDER BY p.repo_id, p.name, p.version"
        return [{"repo_id": r["repo_id"], "repo_name": r["repo_name"], "name": r["name"], "version": r["version"], "ecosystem": r["ecosystem"], "purl": r["purl"], "direct": bool(r["direct"]), "reachable": bool(r["reachable"]), "license": r["license"], "passed": bool(r["passed"])} for r in self._conn.execute(sql, (pkg_name,)).fetchall() if (not reachable_only or r["reachable"]) and _version_matches(str(r["version"] or ""), op, target_ver)]
    def query_failing_gates(self) -> list[dict[str, Any]]:
        """Return all repositories currently failing repo-guard quality/security gates."""
        rows = self._conn.execute("SELECT * FROM repos WHERE passed = 0 ORDER BY high_count DESC, total_findings DESC, repo_id ASC").fetchall()
        return [{"repo_id": r["repo_id"], "name": r["name"], "path": r["path"], "scanned_at": r["scanned_at"], "passed": False, "quality_score": r["quality_score"], "security_score": r["security_score"], "drift_score": r["drift_score"], "sbom_score": r["sbom_score"], "total_findings": int(r["total_findings"] or 0), "high_count": int(r["high_count"] or 0), "cra_ready": bool(r["cra_ready"])} for r in rows]
    def query_cra_readiness(self) -> dict[str, Any]:
        """Compute org-wide EU Cyber Resilience Act (CRA) readiness metrics."""
        rows = self._conn.execute("SELECT repo_id, cra_ready FROM repos ORDER BY repo_id").fetchall()
        ready, not_ready, total = [r["repo_id"] for r in rows if r["cra_ready"]], [r["repo_id"] for r in rows if not r["cra_ready"]], len(rows)
        return {"total_repos": total, "cra_ready_count": len(ready), "cra_not_ready_count": len(not_ready), "cra_readiness_pct": round((len(ready) / total) * 100.0, 1) if total else 0.0, "ready_repos": ready, "not_ready_repos": not_ready}
    def query_top_cwes(self, limit: int = 10) -> list[dict[str, Any]]:
        """Return top recurring CWEs across the entire repository fleet."""
        sql = "SELECT cwe, COUNT(*) AS cnt, COUNT(DISTINCT repo_id) AS repos FROM findings WHERE cwe != '' GROUP BY cwe ORDER BY cnt DESC, cwe ASC LIMIT ?"
        return [{"cwe": r["cwe"], "count": int(r["cnt"]), "affected_repos": int(r["repos"])} for r in self._conn.execute(sql, (max(1, int(limit)),)).fetchall()]
    def fleet_summary(self) -> dict[str, Any]:
        """Return executive org-wide posture summary across all ingested repositories."""
        agg = self._conn.execute("SELECT COUNT(*) AS tot, SUM(CASE WHEN passed=1 THEN 1 ELSE 0 END) AS ok, AVG(quality_score) AS q, AVG(security_score) AS s, AVG(drift_score) AS d, AVG(sbom_score) AS b, SUM(total_findings) AS tf, SUM(high_count) AS hf FROM repos").fetchone()
        pkg = self._conn.execute("SELECT COUNT(*) AS tp, COUNT(DISTINCT LOWER(name)) AS up, SUM(CASE WHEN reachable=1 THEN 1 ELSE 0 END) AS rp FROM packages").fetchone()
        vex_cnt, tot, ok = int(self._conn.execute("SELECT COUNT(*) FROM vex_statements").fetchone()[0]), int(agg["tot"] or 0), int(agg["ok"] or 0)
        rnd = lambda v: round(float(v), 1) if v is not None else None
        return {"total_repos": tot, "passing_repos": ok, "failing_repos": tot - ok, "pass_rate_pct": round((ok / tot) * 100.0, 1) if tot else 0.0, "total_packages": int(pkg["tp"] or 0), "unique_packages": int(pkg["up"] or 0), "reachable_packages": int(pkg["rp"] or 0), "total_findings": int(agg["tf"] or 0), "high_findings": int(agg["hf"] or 0), "total_vex_statements": vex_cnt, "avg_quality_score": rnd(agg["q"]), "avg_security_score": rnd(agg["s"]), "avg_drift_score": rnd(agg["d"]), "avg_sbom_score": rnd(agg["b"]), "cra_readiness": self.query_cra_readiness(), "top_cwes": self.query_top_cwes(limit=5), "duckdb_accelerated": self.duckdb_available()}

def _parse_fleet_args(argv: list[str]) -> argparse.Namespace:
    top, sub_opts = argparse.ArgumentParser(add_help=False), argparse.ArgumentParser(add_help=False)
    top.add_argument("--db", default=str(DEFAULT_FLEET_DB)); top.add_argument("--json", dest="as_json", action="store_true")
    sub_opts.add_argument("--db", default=argparse.SUPPRESS); sub_opts.add_argument("--json", dest="as_json", action="store_true", default=argparse.SUPPRESS)
    parser = argparse.ArgumentParser(prog="repo-guard fleet", parents=[top])
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("ingest", parents=[sub_opts]).add_argument("directory")
    p_pkg = sub.add_parser("query-pkg", parents=[sub_opts])
    p_pkg.add_argument("pkg_spec"); p_pkg.add_argument("--reachable-only", action="store_true")
    for name in ("summary", "failing-gates", "cra-readiness"): sub.add_parser(name, parents=[sub_opts])
    return parser.parse_args(argv)

def cmd_fleet(argv: list[str]) -> int:
    """CLI handler for `repo-guard fleet <ingest|query-pkg|summary|failing-gates|cra-readiness>`."""
    args = _parse_fleet_args(argv)
    with FleetStore(args.db) as store:
        payload = {"ingest": lambda: store.ingest_directory(args.directory), "query-pkg": lambda: store.query_package(args.pkg_spec, reachable_only=args.reachable_only), "failing-gates": store.query_failing_gates, "cra-readiness": store.query_cra_readiness, "summary": store.fleet_summary}[args.action]()
    print(json.dumps(payload, indent=2) if args.as_json or not isinstance(payload, list) else f"{len(payload)} match(es)")
    return 0

def compute_classification_metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    """Compute binary classification metrics including FPR and Youden's J (`TPR - FPR`)."""
    prec = (tp / (tp + fp)) if (tp + fp) else (1.0 if fn == 0 else 0.0)
    rec = (tp / (tp + fn)) if (tp + fn) else 1.0
    f1, fpr = (2.0 * prec * rec / (prec + rec)) if (prec + rec) else 0.0, (fp / (fp + tn)) if (fp + tn) else 0.0
    return {"tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn), "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "fpr": round(fpr, 4), "youdens_j": round(rec - fpr, 4)}

def _scan_workspace_security(files_map: dict[str, str]) -> list[dict[str, Any]]:
    import polyglot_taint, query_engine
    with tempfile.TemporaryDirectory(prefix="rg_bench_") as tmp_dir:
        root = Path(tmp_dir)
        for rel, content in files_map.items():
            target = root / rel; target.parent.mkdir(parents=True, exist_ok=True); target.write_text(content, encoding="utf-8")
        engine = query_engine.IncrementalEngine()
        findings = [item for rel, content in files_map.items() for item in engine.analyze_file_fast(root, rel, text=content) if str(item.get("category", "")).lower() == "security"]
        findings.extend(polyglot_taint.analyze_polyglot_taint(root).get("findings") or [])
        return findings

def _finding_hits_file(finding: dict[str, Any], target_file: str) -> bool:
    norm = target_file.replace("\\", "/").lstrip("./")
    return str(finding.get("file", "")).replace("\\", "/").lstrip("./") == norm or any(str(h.get("file", "")).replace("\\", "/").lstrip("./") == norm for h in _list_dicts(finding.get("taint_trace")))

_TIER1_PAIRS: tuple[tuple[str, str, str, str], ...] = (
    ("CWE-89", "app.py", "def q(cur, uid):\n    return cur.execute(f\"SELECT * FROM users WHERE id = {uid}\")\n", "def q(cur, uid):\n    return cur.execute(\"SELECT * FROM users WHERE id = ?\", (uid,))\n"),
    ("CWE-89", "app.py", "def q(cur, name):\n    return cur.execute(\"SELECT * FROM users WHERE name = '%s'\" % name)\n", "def q(cur):\n    return cur.execute(\"SELECT id FROM users ORDER BY id\")\n"),
    ("CWE-78", "app.py", "import os\ndef run(host):\n    return os.system(\"ping -c 1 \" + host)\n", "import subprocess\ndef ver():\n    return subprocess.run([\"git\", \"--version\"], check=True)\n"),
    ("CWE-78", "app.py", "import subprocess\ndef run(arg):\n    return subprocess.run(f\"ls {arg}\", shell=True)\n", "import subprocess\ndef run(arg):\n    return subprocess.run([\"ls\", \"--\", arg], shell=False)\n"),
    ("CWE-95", "app.py", "def calc(expr):\n    return eval(expr)\n", "import ast\ndef calc(expr):\n    return ast.literal_eval(expr)\n"),
    ("CWE-95", "app.py", "def run_src(src):\n    exec(src)\n", "import json\ndef parse_val(raw):\n    return json.loads(raw)\n"),
    ("CWE-79", "app.py", "from jinja2 import Environment\ndef make_env():\n    return Environment(autoescape=False)\n", "from jinja2 import Environment\ndef make_env():\n    return Environment(autoescape=True)\n"),
    ("CWE-79", "view.js", "function show(msg) { el.innerHTML = msg; }\n", "function show(msg) { el.textContent = msg; }\n"),
    ("CWE-502", "app.py", "import pickle\ndef load_blob(raw):\n    return pickle.loads(raw)\n", "import json\ndef load_blob(raw):\n    return json.loads(raw)\n"),
    ("CWE-502", "app.py", "import yaml\ndef load_cfg(raw):\n    return yaml.load(raw, Loader=yaml.FullLoader)\n", "import yaml\ndef load_cfg(raw):\n    return yaml.safe_load(raw)\n"),
    ("CWE-22", "app.py", "import tarfile\ndef unpack(path, dst):\n    with tarfile.open(path) as tf:\n        tf.extractall(dst)\n", "import tarfile\ndef unpack(path, dst):\n    with tarfile.open(path) as tf:\n        tf.extractall(dst, filter=\"data\")\n"),
    ("CWE-22", "app.py", "def read_doc(request):\n    name = request.args[\"file\"]\n    return open(name).read()\n", "import os\ndef read_doc(request):\n    name = os.path.basename(request.args[\"file\"])\n    return open(name).read()\n"),
    ("CWE-328", "app.py", "import hashlib\ndef digest_pw(pw):\n    return hashlib.md5(pw.encode()).hexdigest()\n", "import hashlib\ndef digest_pw(pw):\n    return hashlib.sha256(pw.encode()).hexdigest()\n"),
    ("CWE-328", "app.py", "import hashlib\ndef digest_tok(tok):\n    return hashlib.sha1(tok.encode()).hexdigest()\n", "import hashlib\ndef checksum(blob):\n    return hashlib.md5(blob, usedforsecurity=False).hexdigest()\n"),
)

def run_tier1_synthetic() -> dict[str, Any]:
    """Tier 1: Stratified synthetic CWE regression floor (explicitly tagged synthetic-only)."""
    counts: dict[str, list[int]] = {}
    for cwe, fname, bad_src, good_src in _TIER1_PAIRS:
        bucket = counts.setdefault(cwe, [0, 0, 0, 0])
        bucket[0 if _scan_workspace_security({fname: bad_src}) else 3] += 1
        bucket[1 if _scan_workspace_security({fname: good_src}) else 2] += 1
    by_cwe = {cwe: compute_classification_metrics(*vals) for cwe, vals in sorted(counts.items())}
    tot = [sum(vals[i] for vals in counts.values()) for i in range(4)]
    return {"tier": 1, "name": "synthetic_regression_floor", "kind": "synthetic_regression_floor_only", "cases_evaluated": len(_TIER1_PAIRS) * 2, "overall": compute_classification_metrics(*tot), "by_cwe": by_cwe}

_BUILTIN_CVE_PAIRS: tuple[dict[str, Any], ...] = (
    {"id": "CVE-2024-31981", "cwe": "CWE-89", "disclosed_date": "2024-05-14", "vulnerable_file": "service/orders.py", "pre_fix_files": {"service/orders.py": "def find_order(cur, code):\n    return cur.execute(f\"SELECT * FROM orders WHERE code = '{code}'\")\n"}, "post_fix_files": {"service/orders.py": "def find_order(cur, code):\n    return cur.execute(\"SELECT * FROM orders WHERE code = ?\", (code,))\n"}},
    {"id": "CVE-2024-48210", "cwe": "CWE-502", "disclosed_date": "2024-11-08", "vulnerable_file": "ml/loader.py", "pre_fix_files": {"ml/loader.py": "import torch\ndef load_weights(path):\n    return torch.load(path)\n"}, "post_fix_files": {"ml/loader.py": "import torch\ndef load_weights(path):\n    return torch.load(path, weights_only=True)\n"}},
    {"id": "CVE-2025-21409", "cwe": "CWE-22", "disclosed_date": "2025-02-19", "vulnerable_file": "archive/extract.py", "pre_fix_files": {"archive/extract.py": "import tarfile\ndef unpack_bundle(src, dst):\n    with tarfile.open(src) as archive:\n        archive.extractall(dst)\n"}, "post_fix_files": {"archive/extract.py": "import tarfile\ndef unpack_bundle(src, dst):\n    with tarfile.open(src) as archive:\n        archive.extractall(dst, filter=\"data\")\n"}},
    {"id": "CVE-2025-34112", "cwe": "CWE-78", "disclosed_date": "2025-06-11", "vulnerable_file": "ops/runner.py", "pre_fix_files": {"ops/runner.py": "import subprocess\ndef git_log(ref):\n    return subprocess.run(f\"git log -n 1 {ref}\", shell=True)\n"}, "post_fix_files": {"ops/runner.py": "import subprocess\ndef git_log(ref):\n    return subprocess.run([\"git\", \"log\", \"-n\", \"1\", \"--\", ref], shell=False)\n"}},
    {"id": "CVE-2025-49027", "cwe": "CWE-347", "disclosed_date": "2025-09-25", "vulnerable_file": "auth/tokens.py", "pre_fix_files": {"auth/tokens.py": "import jwt\ndef decode_claims(raw, key):\n    return jwt.decode(raw, key, options={\"verify_signature\": False})\n"}, "post_fix_files": {"auth/tokens.py": "import jwt\ndef decode_claims(raw, key):\n    return jwt.decode(raw, key, algorithms=[\"HS256\"])\n"}},
    {"id": "CVE-2026-10482", "cwe": "CWE-22", "disclosed_date": "2026-02-04", "vulnerable_file": "api/files.py", "pre_fix_files": {"api/routes.py": "from api.files import read_export\ndef handler(request):\n    return read_export(request.args[\"name\"])\n", "api/files.py": "def read_export(filename):\n    return open(filename).read()\n"}, "post_fix_files": {"api/routes.py": "from api.files import read_export\ndef handler(request):\n    return read_export(request.args[\"name\"])\n", "api/files.py": "import os\ndef read_export(filename):\n    safe_name = os.path.basename(filename)\n    return open(safe_name).read()\n"}},
)

def _load_cve_pairs(pairs_path: Path | str | None, pairs: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if pairs is not None: return list(pairs)
    if pairs_path is not None:
        loaded = json.loads(Path(pairs_path).read_text(encoding="utf-8"))
        return loaded.get("pairs", []) if isinstance(loaded, dict) else list(loaded)
    return list(_BUILTIN_CVE_PAIRS)
def _eval_one_cve_pair(pair: dict[str, Any]) -> dict[str, Any]:
    vfile = _first_str(pair, "vulnerable_file", default="app.py")
    pre_files = pair["pre_fix_files"] if isinstance(pair.get("pre_fix_files"), dict) else {vfile: str(pair.get("pre_fix_source", ""))}
    post_files = pair["post_fix_files"] if isinstance(pair.get("post_fix_files"), dict) else {vfile: str(pair.get("post_fix_source", ""))}
    pre_hit, post_hit = any(_finding_hits_file(f, vfile) for f in _scan_workspace_security(pre_files)), any(_finding_hits_file(f, vfile) for f in _scan_workspace_security(post_files))
    return {"id": _first_str(pair, "id", default="UNKNOWN"), "cwe": _first_str(pair, "cwe"), "disclosed_date": _first_str(pair, "disclosed_date"), "vulnerable_file": vfile, "pre_fix_flagged": pre_hit, "post_fix_clean": not post_hit, "strict_tp": pre_hit and not post_hit}
def run_tier2_cve_pairs(*, cutoff_date: str = DEFAULT_CUTOFF_DATE, pairs_path: Path | str | None = None, pairs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Tier 2: Pre-fix/post-fix CVE pairs with strict temporal holdout filtering.

    When neither `pairs_path` nor `pairs` is provided, falls back to built-in
    synthetic offline fixtures explicitly tagged `is_synthetic_fallback=True`.
    """
    is_synthetic = pairs is None and pairs_path is None
    raw_pairs = _load_cve_pairs(pairs_path, pairs)
    held_out = [p for p in raw_pairs if not cutoff_date or _first_str(p, "disclosed_date") >= cutoff_date]
    details = [_eval_one_cve_pair(p) for p in held_out]
    tp, fp = sum(int(d["strict_tp"]) for d in details), sum(int(not d["post_fix_clean"]) for d in details)
    return {
        "tier": 2,
        "name": "real_world_cve_pairs",
        "dataset_kind": "builtin_synthetic_cve_fixtures" if is_synthetic else "external_cve_pairs",
        "is_synthetic_fallback": is_synthetic,
        "cutoff_date": cutoff_date,
        "total_pairs": len(raw_pairs),
        "evaluated_pairs": len(held_out),
        "excluded_pre_cutoff_count": len(raw_pairs) - len(held_out),
        "strict_tp_count": tp,
        "metrics": compute_classification_metrics(tp, fp, len(details) - fp, len(details) - tp),
        "pairs": details,
    }

_PRESERVED = frozenset({"self", "cls", "request", "req", "cursor", "db", "conn", "os", "sys", "subprocess", "hashlib", "tarfile", "yaml", "pickle", "jinja2", "requests", "open", "eval", "exec", "str", "int", "dict", "list", "len", "print"})

class _IdentRenamer(ast.NodeTransformer):
    def __init__(self, mapping: dict[str, str]) -> None: self._mapping = mapping
    def visit_arg(self, node: ast.arg) -> ast.arg: node.arg = self._mapping.get(node.arg, node.arg); return node
    def visit_Name(self, node: ast.Name) -> ast.Name: node.id = self._mapping.get(node.id, node.id); return node

def _collect_rename_map(fn_node: ast.FunctionDef, tag: str) -> dict[str, str]:
    names = [a.arg for a in fn_node.args.args if a.arg not in _PRESERVED]
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id not in _PRESERVED and node.id not in names: names.append(node.id)
    return {orig: f"sym_{idx}_{tag}" for idx, orig in enumerate(names)}
def _used_local_names(fn_node: ast.FunctionDef, stmt: ast.stmt) -> list[str]:
    defined = {a.arg for a in fn_node.args.args} | {n.id for prev in fn_node.body[:-1] for n in ast.walk(prev) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    return sorted({n.id for n in ast.walk(stmt) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in defined})
def _extract_relay_parts(fn_node: ast.FunctionDef, imports: list[ast.stmt], tag: str) -> tuple[str, str, str]:
    last_stmt, used = fn_node.body[-1], _used_local_names(fn_node, fn_node.body[-1])
    relay_name, relay_mod = f"relay_sink_{tag}", f"relay_{tag}"
    dead = ast.If(test=ast.Constant(value=False), body=[ast.Assign(targets=[ast.Name(id=f"_guard_{tag}", ctx=ast.Store())], value=ast.Constant(value=0))], orelse=[])
    relay_fn = ast.FunctionDef(name=relay_name, args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=u) for u in used], kwonlyargs=[], kw_defaults=[], defaults=[]), body=[dead, last_stmt], decorator_list=[])
    call_expr = ast.Call(func=ast.Name(id=relay_name, ctx=ast.Load()), args=[ast.Name(id=u, ctx=ast.Load()) for u in used], keywords=[])
    fn_node.body[-1] = ast.Return(value=call_expr) if isinstance(last_stmt, ast.Return) else ast.Expr(value=call_expr)
    fn_node.body.insert(0, dead)
    return relay_mod, relay_name, f"# semantic invariance relay {tag}\n{ast.unparse(ast.fix_missing_locations(ast.Module(body=[*imports, relay_fn], type_ignores=[])))}\n"
def mutate_python_snippet(source: str, seed: int = 42) -> dict[str, Any]:
    """Apply 4 semantic-preserving Python mutations (rename, comment, dead branch, cross-file extract)."""
    tag, tree = f"{random.Random(seed).randrange(16**6):06x}", ast.parse(source)
    imports, fn_node = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))], next((n for n in tree.body if isinstance(n, ast.FunctionDef)), None)
    if fn_node is None or not fn_node.body:
        commented = f"# invariance seed {seed}\n{source}"
        return {"seed": seed, "source": commented, "files": {"app.py": commented}, "transforms": ["benign_comment_injection"]}
    rename_map = _collect_rename_map(fn_node, tag)
    _IdentRenamer(rename_map).visit(fn_node)
    relay_mod, relay_name, relay_src = _extract_relay_parts(fn_node, imports, tag)
    tree.body.insert(len(imports), ast.ImportFrom(module=relay_mod, names=[ast.alias(name=relay_name)], level=0))
    main_src, relay_file = f"# benign audit comment seed={seed} tag={tag}\n{ast.unparse(ast.fix_missing_locations(tree))}\n", f"{relay_mod}.py"
    return {"seed": seed, "source": main_src, "helper_file": relay_file, "helper_source": relay_src, "files": {"app.py": main_src, relay_file: relay_src}, "renamed_symbols": rename_map, "transforms": ["identifier_renaming", "benign_comment_injection", "dead_branch_insertion", "cross_file_helper_extraction"]}

_TIER3_SNIPPETS: tuple[tuple[str, str], ...] = (
    ("CWE-89", "def query_user(cur, request):\n    uid = request.args[\"id\"]\n    return cur.execute(f\"SELECT * FROM users WHERE id = {uid}\")\n"),
    ("CWE-78", "import subprocess\ndef ping_host(request):\n    host = request.args[\"host\"]\n    return subprocess.run(f\"ping -c 1 {host}\", shell=True)\n"),
    ("CWE-95", "def eval_expr(request):\n    expr = request.args[\"expr\"]\n    return eval(expr)\n"),
    ("CWE-22", "def read_file(request):\n    target = request.args[\"path\"]\n    return open(target).read()\n"),
    ("CWE-79", "from flask import render_template_string\ndef greet(request):\n    name = request.args[\"name\"]\n    return render_template_string(name)\n"),
)

def run_tier3_mutations(*, seeds: tuple[int, ...] = (11, 29)) -> dict[str, Any]:
    """Tier 3: LLMCAPLENS-style semantic mutation invariance benchmark."""
    base_hits, mutated_hits, cases = 0, 0, []
    for cwe, src in _TIER3_SNIPPETS:
        base_ok = bool(_scan_workspace_security({"app.py": src})); base_hits += int(base_ok)
        for seed in seeds:
            mut = mutate_python_snippet(src, seed=seed)
            mut_ok = bool(_scan_workspace_security(mut["files"])); mutated_hits += int(mut_ok)
            cases.append({"cwe": cwe, "seed": seed, "baseline_detected": base_ok, "mutated_detected": mut_ok, "transforms": mut["transforms"]})
    return {"tier": 3, "name": "semantic_mutation_invariance", "baseline_detected": base_hits, "baseline_total": len(_TIER3_SNIPPETS), "mutated_detected": mutated_hits, "total_mutations": len(cases), "mutation_survival_rate": round(mutated_hits / len(cases), 4) if cases else 0.0, "cases": cases}

def _build_secret_corpus() -> list[tuple[str, bool, str]]:
    aws_val, gh_val = "".join(("AK", "IA", "Q7K9M2P4V8X1Z3W5")), "".join(("gh", "p_", "9kLmN2pQrStUvWxYz3A4B5C6D7E8F9G0H1J2"))
    stripe_val, ant_val = "".join(("sk_", "live_", "9xK2mN4pQ6rS8tU0vW2yZ4aB6cD8")), "".join(("sk-", "ant-", "api03-9kLmN2pQrStUvWxYz3A4B5C6D7E8F9"))
    pem_val, bpe_val = "".join(("-" * 5, "BEGIN RSA ", "PRIVATE KEY", "-" * 5)), "".join(("q9Z!k4#M7x", "@P2v$L8w^R5n&J3c"))
    b64_aws, url_b64_gh = base64.b64encode(aws_val.encode()).decode(), urllib.parse.quote(base64.b64encode(gh_val.encode()).decode(), safe="")
    benign_b64, placeholder_aws = base64.b64encode(b"The quick brown fox jumps cleanly over the garden fence.").decode(), "".join(("AK", "IA", "IOSFODNN7EXAMPLE"))
    return [("aws_access_key", True, f"cfg_key = \"{aws_val}\"\n"), ("github_pat", True, f"gh_auth = \"{gh_val}\"\n"), ("stripe_live", True, f"billing = \"{stripe_val}\"\n"), ("anthropic_key", True, f"llm_hdr = \"{ant_val}\"\n"), ("pem_private_key", True, f"pem_hdr = \"{pem_val}\"\n"), ("bpe_high_randomness", True, f"service_api_key = \"{bpe_val}\"\n"), ("base64_encoded_aws", True, f"encoded_cfg = \"{b64_aws}\"\n"), ("url_base64_github", True, f"wrapped_auth = \"{url_b64_gh}\"\n"), ("decoy_uuid_v4", False, "api_token = \"550e8400-e29b-41d4-a716-446655440000\"\n"), ("decoy_sha256_hex", False, "secret_digest = \"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"\n"), ("decoy_template_env", False, "api_secret = \"${PROD_API_SECRET}\"\n"), ("decoy_placeholder_aws", False, f"docs_key = \"{placeholder_aws}\"\n"), ("decoy_benign_prose_b64", False, f"note_token = \"{benign_b64}\"\n"), ("decoy_config_path", False, "secret_path = \"/etc/service/configuration/default_settings.yaml\"\n")]

def run_tier4_secrets() -> dict[str, Any]:
    """Tier 4: Provider, encoded, and BPE secret detection corpus with hard decoys."""
    import secret_engine, security_rules
    tp = fp = tn = fn = 0; details: list[dict[str, Any]] = []
    for label, expected, snippet in _build_secret_corpus():
        prov = security_rules.scan_provider_secrets(snippet, "sample.py")
        detected = bool(prov or secret_engine.scan_bpe_and_encoded_secrets(snippet, "sample.py", existing_lines={f.line for f in prov}))
        tp, fn, fp, tn = tp + int(expected and detected), fn + int(expected and not detected), fp + int(not expected and detected), tn + int(not expected and not detected)
        details.append({"label": label, "expected_secret": expected, "detected": detected})
    return {"tier": 4, "name": "secret_detection_corpus", "metrics": compute_classification_metrics(tp, fp, tn, fn), "cases": details}

def _percentile(values: list[float], pct: float) -> float:
    return (ordered := sorted(values))[min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))] if values else 0.0
def _select_latency_target(target_root: Path | str | None, fallback_dir: Path) -> tuple[Path, str, str]:
    if target_root is not None:
        cand = Path(target_root).resolve()
        if cand.is_file() and cand.suffix == ".py": return cand.parent, cand.name, cand.read_text(encoding="utf-8", errors="replace")
        if cand.is_dir():
            for fp in sorted(cand.rglob("*.py")):
                if "test" not in (rel := fp.relative_to(cand).as_posix()).lower() and ".venv" not in rel and fp.stat().st_size < 16_000: return cand, rel, fp.read_text(encoding="utf-8", errors="replace")
    sample = "def compute_sum(items: list[int]) -> int:\n    \"\"\"Sum positive integers.\"\"\"\n    return sum(v for v in items if v > 0)\n" * 10
    (fallback_dir / "module.py").write_text(sample, encoding="utf-8"); return fallback_dir, "module.py", sample
def run_tier5_latency(target_root: Path | str | None = None, *, iterations: int = 15) -> dict[str, Any]:
    """Tier 5: Measure cold/warm incremental rescan latency (p50/p95/p99 ms) and peak memory."""
    import query_engine
    with tempfile.TemporaryDirectory(prefix="rg_lat_") as tmp_dir:
        root, rel_path, source = _select_latency_target(target_root, Path(tmp_dir))
        engine, t0 = query_engine.IncrementalEngine(), time.perf_counter()
        engine.analyze_file_fast(root, rel_path, text=source)
        cold_ms, samples = (time.perf_counter() - t0) * 1000.0, []
        for idx in range(max(3, iterations)):
            t_start = time.perf_counter()
            engine.analyze_file_fast(root, rel_path, text=source if idx % 3 != 0 else f"{source}\n" + ("\n" * (idx // 3)))
            samples.append((time.perf_counter() - t_start) * 1000.0)
        was_tracing = tracemalloc.is_tracing()
        tracemalloc.reset_peak() if was_tracing else tracemalloc.start()
        try:
            query_engine.IncrementalEngine().analyze_file_fast(root, rel_path, text=source)
            _, peak_bytes = tracemalloc.get_traced_memory()
        finally:
            if not was_tracing: tracemalloc.stop()
        p50, p95, p99 = _percentile(samples, 50.0), _percentile(samples, 95.0), _percentile(samples, 99.0)
        return {"tier": 5, "name": "latency_and_memory", "target_file": rel_path, "iterations": len(samples), "cold_ms": round(cold_ms, 3), "warm_mean_ms": round(statistics.fmean(samples), 3), "warm_p50_ms": round(p50, 3), "warm_p95_ms": round(p95, 3), "warm_p99_ms": round(p99, 3), "peak_mb": round(peak_bytes / (1024 * 1024), 3), "budgets": {"hook_ms": 50.0, "incremental_rescan_ms": 100.0, "within_hook_budget": p95 < 50.0, "within_incremental_budget": p95 < 100.0}, "engine_stats": engine.stats()}

def run_bench_suite(suite: str = "all", *, cutoff_date: str = DEFAULT_CUTOFF_DATE, pairs_path: Path | str | None = None, target_root: Path | str | None = None) -> dict[str, Any]:
    """Run one or all 5 tiers of the de-leaked repo-guard evaluation harness."""
    runners: dict[str, tuple[str, Any]] = {"synthetic": ("tier1_synthetic", run_tier1_synthetic), "cve-pairs": ("tier2_cve_pairs", lambda: run_tier2_cve_pairs(cutoff_date=cutoff_date, pairs_path=pairs_path)), "mutations": ("tier3_mutations", run_tier3_mutations), "secrets": ("tier4_secrets", run_tier4_secrets), "latency": ("tier5_latency", lambda: run_tier5_latency(target_root=target_root))}
    tiers: dict[str, Any] = {}
    for name in (list(runners) if suite == "all" else [suite]):
        if name not in runners: raise ValueError(f"Unknown benchmark suite: {name}")
        key, fn = runners[name]; tiers[key] = fn()
    return {"schema_version": "4.0", "suite": suite, "cutoff_date": cutoff_date, "generated_at": _utc_now(), "tiers": tiers}

def _format_bench_text(report: dict[str, Any]) -> str:
    lines, tiers = [f"=== repo-guard v4.0 benchmark ({report['suite']}, cutoff={report['cutoff_date']}) ==="], report.get("tiers") or {}
    fmts = (("tier1_synthetic", lambda t: f"Tier 1 Synthetic Floor : F1={t['overall']['f1']:.3f}  FPR={t['overall']['fpr']:.3f}  YoudenJ={t['overall']['youdens_j']:.3f}"), ("tier2_cve_pairs", lambda t: f"Tier 2 CVE Pairs       : strict_tp={t['strict_tp_count']}/{t['evaluated_pairs']}  excluded={t['excluded_pre_cutoff_count']}{' [synthetic offline fixtures]' if t.get('is_synthetic_fallback') else ''}"), ("tier3_mutations", lambda t: f"Tier 3 Mutations       : survival={t['mutation_survival_rate']:.3f} ({t['mutated_detected']}/{t['total_mutations']})"), ("tier4_secrets", lambda t: f"Tier 4 Secrets Corpus  : F1={t['metrics']['f1']:.3f}  FPR={t['metrics']['fpr']:.3f}"), ("tier5_latency", lambda t: f"Tier 5 Latency/Memory  : cold={t['cold_ms']}ms  warm_p95={t['warm_p95_ms']}ms  peak={t['peak_mb']}MB"))
    lines.extend(fn(tiers[key]) for key, fn in fmts if key in tiers)
    return "\n".join(lines)

def cmd_bench(argv: list[str]) -> int:
    """CLI handler for `repo-guard bench --suite ... --cutoff YYYY-MM-DD --output FILE`."""
    parser = argparse.ArgumentParser(prog="repo-guard bench")
    for flags, kw in ((("--suite",), {"choices": ("synthetic", "cve-pairs", "mutations", "secrets", "latency", "all"), "default": "all"}), (("--cutoff",), {"default": DEFAULT_CUTOFF_DATE}), (("--pairs",), {"default": None}), (("--target",), {"default": None}), (("-o", "--output"), {"default": None}), (("--json",), {"dest": "as_json", "action": "store_true"})): parser.add_argument(*flags, **kw)
    args = parser.parse_args(argv)
    report = run_bench_suite(args.suite, cutoff_date=args.cutoff, pairs_path=args.pairs, target_root=args.target)
    serialized = json.dumps(report, indent=2) + "\n"
    if args.output: out_path = Path(args.output); out_path.parent.mkdir(parents=True, exist_ok=True); out_path.write_text(serialized, encoding="utf-8")
    print(serialized, end="") if args.as_json else print(_format_bench_text(report))
    return 0
