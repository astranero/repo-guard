#!/usr/bin/env python3
"""
runtime_ebpf — Opt-In Tier-3 eBPF Runtime SBOM/VEX Trace Importer (Tetragon / Falco / Kubescape).

Ingests JSON/JSONL runtime execution and file-open telemetry generated in CI or staging
without requiring any local root privileges, maps loaded packages against CycloneDX/SPDX
SBOM components, upgrades observed vulnerable components to `runtime_confirmed_reachable`,
and emits a separate BSI TR-03183-2 compliant OpenVEX enrichment document.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SITE_PKG_RE = re.compile(r"(?:site-packages|dist-packages)/([A-Za-z0-9_.-]+)")
_DIST_VER_RE = re.compile(r"-\d+(?:\.[A-Za-z0-9_.+-]*)?$")
_NODE_MOD_RE = re.compile(r"(?:^|/)node_modules/(?!\.pnpm/)(?:(@[^/]+/[^/]+)|([^/.][^/]*))")
_SO_LIB_RE = re.compile(r"/lib([A-Za-z0-9_+-]+)\.so(?:\.\d+)*$")


def _norm_pkg(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def _tetragon_arg_paths(args: Any) -> list[str]:
    paths: list[str] = []
    for arg in args or []:
        if not isinstance(arg, dict):
            continue
        farg = arg.get("file_arg")
        if isinstance(farg, dict) and farg.get("path"):
            paths.append(str(farg["path"]))
        if arg.get("string_arg"):
            paths.append(str(arg["string_arg"]))
    return paths


def _tetragon_paths(event: dict[str, Any]) -> list[str]:
    paths: list[str] = []
    for key in ("process_exec", "process_kprobe"):
        block = event.get(key)
        if not isinstance(block, dict):
            continue
        proc = block.get("process")
        if isinstance(proc, dict) and proc.get("binary"):
            paths.append(str(proc["binary"]))
        paths.extend(_tetragon_arg_paths(block.get("args")))
    return paths


def _falco_and_generic_paths(event: dict[str, Any]) -> list[str]:
    paths: list[str] = []
    of = event.get("output_fields")
    if isinstance(of, dict):
        paths.extend(str(of[k]) for k in ("fd.name", "proc.exepath", "proc.pname") if of.get(k))
    paths.extend(str(event[k]) for k in ("path", "file", "binary") if event.get(k))
    paths.extend(lib for lib in (event.get("loaded_libraries") or []) if isinstance(lib, str))
    return paths


def _container_paths(container: Any) -> list[str]:
    if not isinstance(container, dict):
        return []
    return [
        str(entry["path"])
        for section in ("opens", "execs")
        for entry in (container.get(section) or ())
        if isinstance(entry, dict) and entry.get("path")
    ]


def _kubescape_paths(event: dict[str, Any]) -> list[str]:
    spec = event.get("spec")
    if not isinstance(spec, dict):
        return []
    return [p for c in (spec.get("containers") or ()) for p in _container_paths(c)]


def _extract_paths_from_event(event: Any) -> list[str]:
    if not isinstance(event, dict):
        return []
    return _tetragon_paths(event) + _falco_and_generic_paths(event) + _kubescape_paths(event)


def _extract_packages_from_path(raw_path: str) -> set[str]:
    found: set[str] = set()
    if sm := _SITE_PKG_RE.search(raw_path):
        raw_seg = sm.group(1)
        if raw_seg.endswith((".dist-info", ".egg-info")):
            raw_seg = _DIST_VER_RE.sub("", raw_seg.rsplit(".", 1)[0])
        elif raw_seg.endswith(".py"):
            raw_seg = raw_seg[:-3]
        if raw_seg:
            found.add(_norm_pkg(raw_seg))
    node_matches = list(_NODE_MOD_RE.finditer(raw_path))
    if node_matches:
        last_nm = node_matches[-1]
        found.add(_norm_pkg(last_nm.group(1) or last_nm.group(2)))
    if lm := _SO_LIB_RE.search(raw_path):
        found.add(_norm_pkg(lm.group(1)))
    return found


def _sbom_component_names(sbom_doc: dict[str, Any]) -> list[str]:
    items = sbom_doc.get("components") or sbom_doc.get("packages") or []
    return [str(comp["name"]) for comp in items if isinstance(comp, dict) and comp.get("name")]


def _load_json_events(raw: str) -> list[Any]:
    if raw.startswith("[") or raw.startswith("{"):
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, list):
                return loaded
            if isinstance(loaded, dict):
                return [loaded]
        except ValueError:
            pass
    events: list[Any] = []
    for ln in raw.splitlines():
        stripped = ln.strip()
        if not stripped:
            continue
        try:
            events.append(json.loads(stripped))
        except ValueError:
            continue
    return events


def _parse_trace_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"events": 0, "packages": set()}
    raw = path.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return {"events": 0, "packages": set()}
    items = _load_json_events(raw)
    observed: set[str] = set()
    for ev in items:
        for p in _extract_paths_from_event(ev):
            observed |= _extract_packages_from_path(p)
    return {"events": len(items), "packages": observed}


def _enrich_vuln_runtime(vuln: dict[str, Any], observed_norm: set[str]) -> dict[str, Any]:
    entry = dict(vuln)
    vname = _norm_pkg(str(entry.get("name") or entry.get("package") or ""))
    if vname and vname in observed_norm:
        entry["reachability_verdict"] = "runtime_confirmed_reachable"
        entry["runtime_observed"] = True
    else:
        entry.setdefault("reachability_verdict", str(entry.get("verdict") or "unknown"))
        entry["runtime_observed"] = False
    return entry


def ingest_runtime_traces(
    sbom_doc: dict[str, Any],
    trace_paths: list[Path | str],
    *,
    vulnerabilities: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Correlate Tetragon/Falco/Kubescape eBPF traces with SBOM components & CVEs."""
    total_events = 0
    observed_norm: set[str] = set()
    for tp in trace_paths:
        parsed = _parse_trace_file(Path(tp))
        total_events += int(parsed["events"])
        observed_norm |= set(parsed["packages"])
    components = _sbom_component_names(sbom_doc)
    return {
        "schema": "repo-guard.runtime-ebpf.v1",
        "events_parsed": total_events,
        "observed_packages": sorted(observed_norm),
        "runtime_confirmed_active": sorted({c for c in components if _norm_pkg(c) in observed_norm}),
        "runtime_dormant": sorted({c for c in components if _norm_pkg(c) not in observed_norm}),
        "enriched_vulnerabilities": [_enrich_vuln_runtime(v, observed_norm) for v in (vulnerabilities or [])],
    }


def build_runtime_vex_enrichment(project_name: str, enriched_vulns: list[dict[str, Any]]) -> dict[str, Any]:
    """Emit a separate BSI TR-03183-2 OpenVEX document reflecting Tier-3 eBPF observations."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    statements: list[dict[str, Any]] = []
    for v in enriched_vulns:
        ids = v.get("ids") or ([v["id"]] if v.get("id") else ["UNKNOWN"])
        observed = bool(v.get("runtime_observed"))
        statements.append({
            "vulnerability": {"name": str(ids[0])},
            "products": [{"@id": f"pkg:generic/{project_name}#{v.get('name', 'unknown')}"}],
            "status": "affected" if observed else "under_investigation",
            "action_statement": (
                "Confirmed loaded at runtime via Tier-3 eBPF trace; prioritize remediation."
                if observed
                else "Not observed in sampled runtime trace window; remains under conservative investigation."
            ),
            "timestamp": now,
        })
    return {
        "@context": "https://openvex.dev/ns/v0.2.0",
        "@id": f"https://repo-guard.local/vex/runtime/{project_name}/{now}",
        "author": "repo-guard runtime-ebpf",
        "timestamp": now,
        "version": 1,
        "statements": statements,
    }
