#!/usr/bin/env python3
"""
sbom_bridges — Optional OSS SBOM generation, container/artifact scanning & CRA validation bridges.

Integrates `syft` (Apache-2.0) and `cdxgen` (Apache-2.0) for real deployable-artifact,
binary, and OCI container CycloneDX 1.6 / SPDX SBOMs, `grype` (Apache-2.0) for SBOM
vulnerability matching, and `sbomqs` / `cyclonedx` CLI for independent BSI TR-03183-2
validation — while enforcing BSI Section 3.1 zero-vulnerability splitting and clean
pure-Python fallback.
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import bridge_registry
import compliance_v4

CRA_LEGAL_DISCLAIMER = (
    "Engineering compliance aid only: BSI TR-03183-2 / OWASP ASVS checks do not confer "
    "legal presumption of conformity under harmonized EU CRA EN 40000 standards; "
    "Article 14 (24h/72h/14d ENISA reporting) and 5-10 year archival require a lifecycle platform."
)
_SBOM_ENGINES = ("syft", "cdxgen")
_GRYPE_SEVS = frozenset({"critical", "high", "medium", "low", "info"})
_FORBIDDEN_IMAGE_SCHEMES = frozenset({
    "dir", "file", "oci-dir", "oci-archive", "docker", "docker-archive", "tar",
    "singularity", "rootfs", "sbom", "docker-daemon", "podman", "http", "https", "ftp", "ssh",
})
_OCI_IMAGE_RE = re.compile(
    r"^(?:[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?(?::[0-9]{1,5})?/)?"
    r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*"
    r"(?::[A-Za-z0-9_][A-Za-z0-9._-]{0,127})?"
    r"(?:@sha(?:256|384|512):[a-fA-F0-9]{32,128})?$"
)


@dataclass(frozen=True)
class SbomEngineOptions:
    """Options controlling external vs. built-in SBOM generation."""

    engine: str = "auto"
    fmt: str = "cyclonedx"
    profile: str = "standard"
    image: str = ""
    artifact: str = ""
    vulnerabilities: list[dict[str, Any]] | None = None
    policy: bridge_registry.BridgePolicy | None = None


def resolve_sbom_engine(
    preferred: str = "auto",
    policy: bridge_registry.BridgePolicy | None = None,
) -> str:
    """Resolve effective SBOM generator (`syft`, `cdxgen`, or `builtin`)."""
    choice = (preferred or "auto").strip().lower()
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    if choice == "builtin" or eff_policy.mode == "builtin":
        return "builtin"
    candidates = (choice,) if choice in _SBOM_ENGINES else _SBOM_ENGINES
    for tool in candidates:
        if bridge_registry.should_run_bridge(eff_policy, tool) and shutil.which(tool):
            return tool
    return "builtin"


def _ensure_cdx_meta_prop(props: list[dict[str, str]], name: str, value: str) -> None:
    if not any(isinstance(p, dict) and p.get("name") == name for p in props):
        props.append({"name": name, "value": value})


def _attach_artifact_sha512(doc: dict[str, Any], artifact_path: Path) -> None:
    """Augment root CycloneDX component with real deployable filename, SHA-512 & BSI flags."""
    if not artifact_path.is_file():
        return
    meta = doc.setdefault("metadata", {})
    root_c = meta.setdefault("component", {"type": "application", "name": artifact_path.stem, "version": "0.0.0"})
    sha512 = compliance_v4.compute_file_sha512(artifact_path)
    hashes = list(root_c.get("hashes") or [])
    if not any(str(h.get("alg", "")).upper() == "SHA-512" for h in hashes if isinstance(h, dict)):
        hashes.append({"alg": "SHA-512", "content": sha512})
    root_c["hashes"] = hashes
    flags = compliance_v4.classify_bsi_artifact_flags(artifact_path.name)
    props = list(root_c.get("properties") or [])
    _ensure_cdx_meta_prop(props, "bsi:component:filename", artifact_path.name)
    for key in ("executable", "archive", "structured"):
        _ensure_cdx_meta_prop(props, f"bsi:component:{key}", str(flags[key]).lower())
    root_c["properties"] = props


def enforce_bsi_zero_vuln_split(
    doc: dict[str, Any],
    *,
    profile: str = "eu-cra",
    artifact_path: Path | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Enforce BSI TR-03183-2 Section 3.1 zero-vulnerability split & metadata on CycloneDX."""
    out = dict(doc)
    stripped: list[dict[str, Any]] = []
    if profile == "eu-cra" and out.get("bomFormat") == "CycloneDX":
        if isinstance(out.get("vulnerabilities"), list):
            stripped = list(out.pop("vulnerabilities"))
        meta = dict(out.get("metadata") or {})
        props = list(meta.get("properties") or [])
        _ensure_cdx_meta_prop(props, "bsi:tr-03183-2:profile", "2.1.0")
        _ensure_cdx_meta_prop(props, "repo-guard:legal_note", CRA_LEGAL_DISCLAIMER)
        meta["properties"] = props
        out["metadata"] = meta
    if artifact_path is not None and out.get("bomFormat") == "CycloneDX":
        _attach_artifact_sha512(out, artifact_path)
    return out, stripped


def validate_sbom_image(image: str) -> str:
    """Validate an OCI image ref, rejecting CLI flags, local filesystem schemes, and path traversal."""
    cleaned = (image or "").strip()
    if not cleaned:
        return ""
    if cleaned.startswith("-") or cleaned.startswith(("/", "\\")) or ".." in cleaned or any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise ValueError(f"Unsafe SBOM image reference rejected: {image!r}")
    if ":" in cleaned and cleaned.split(":", 1)[0].lower() in _FORBIDDEN_IMAGE_SCHEMES:
        raise ValueError(f"Local or disallowed SBOM image scheme rejected: {image!r}")
    if not _OCI_IMAGE_RE.match(cleaned):
        raise ValueError(f"Invalid OCI image reference: {image!r}")
    return cleaned


def validate_sbom_artifact(artifact: str, workspace_root: Path) -> Path | None:
    """Validate an optional deployable artifact strictly inside `workspace_root` and non-sensitive."""
    cleaned = (artifact or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("-"):
        raise ValueError(f"Unsafe SBOM artifact path rejected: {artifact!r}")
    from mcp_ext_tools import is_sensitive_host_path, resolve_safe_workspace_path
    resolved = resolve_safe_workspace_path(cleaned, workspace_root)
    if is_sensitive_host_path(resolved):
        raise PermissionError(f"Access to sensitive host path is forbidden: {artifact}")
    return resolved


def _syft_target_arg(target: Path, image: str, artifact: str) -> str:
    safe_img = validate_sbom_image(image)
    if safe_img:
        return safe_img
    safe_art = validate_sbom_artifact(artifact, target)
    if safe_art is not None:
        return f"file:{safe_art}"
    return f"dir:{target.resolve()}"


def _run_syft(
    target: Path, *, fmt: str, image: str, artifact: str, policy: bridge_registry.BridgePolicy,
) -> dict[str, Any]:
    out_fmt = "spdx-json" if fmt == "spdx" else "cyclonedx-json@1.6"
    args = ["-o", out_fmt, "--", _syft_target_arg(target, image, artifact)]
    timeout = bridge_registry.bridge_timeout(policy, "syft", fallback=60)
    run = bridge_registry.run_cli_tool("syft", args, cwd=target if target.is_dir() else None, timeout=timeout)
    if not run.available or run.error or not run.stdout.strip():
        err = run.error or (run.stderr.strip()[:200] if run.returncode else "empty syft output")
        res = bridge_registry.BridgeResult("syft", "sbom", available=run.available, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=err)
        return {"doc": None, "receipt": res}
    try:
        doc = json.loads(run.stdout)
    except ValueError as exc:
        res = bridge_registry.BridgeResult("syft", "sbom", available=True, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=str(exc))
        return {"doc": None, "receipt": res}
    res = bridge_registry.BridgeResult("syft", "sbom", available=True, used=True, mode="oss", artifacts={"format": out_fmt}, elapsed_ms=run.elapsed_ms)
    return {"doc": doc if isinstance(doc, dict) else None, "receipt": res}


def _run_cdxgen(
    target: Path, *, artifact: str, policy: bridge_registry.BridgePolicy,
) -> dict[str, Any]:
    safe_art = validate_sbom_artifact(artifact, target)
    scan_path = safe_art if safe_art is not None else target.resolve()
    timeout = bridge_registry.bridge_timeout(policy, "cdxgen", fallback=60)
    with tempfile.TemporaryDirectory(prefix="rg-cdxgen-") as tmp:
        out_file = Path(tmp) / "bom.json"
        args = ["-o", str(out_file), "--spec-version", "1.6", "--", str(scan_path)]
        run = bridge_registry.run_cli_tool("cdxgen", args, cwd=target if target.is_dir() else None, timeout=timeout)
        if not run.available or run.error or not out_file.is_file():
            err = run.error or (run.stderr.strip()[:200] if run.returncode else "cdxgen produced no output")
            res = bridge_registry.BridgeResult("cdxgen", "sbom", available=run.available, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=err)
            return {"doc": None, "receipt": res}
        try:
            doc = json.loads(out_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            res = bridge_registry.BridgeResult("cdxgen", "sbom", available=True, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=str(exc))
            return {"doc": None, "receipt": res}
    res = bridge_registry.BridgeResult("cdxgen", "sbom", available=True, used=True, mode="oss", artifacts={"format": "cyclonedx-1.6"}, elapsed_ms=run.elapsed_ms)
    return {"doc": doc if isinstance(doc, dict) else None, "receipt": res}


def _build_builtin_sbom(
    target: Path, *, fmt: str, profile: str, vulnerabilities: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    import sbom as _sbom
    inv = _sbom.collect_inventory(target)
    if fmt == "spdx3":
        return compliance_v4.build_spdx3_jsonld(inv)
    if fmt == "spdx":
        return _sbom.build_spdx(inv)
    return _sbom.build_cyclonedx(inv, vulnerabilities=vulnerabilities, profile=profile)


def _invoke_sbom_generator(
    chosen: str, tpath: Path, opts: SbomEngineOptions, eff_policy: bridge_registry.BridgePolicy,
) -> dict[str, Any]:
    if chosen == "syft" and opts.fmt in ("cyclonedx", "spdx"):
        return _run_syft(tpath, fmt=opts.fmt, image=opts.image, artifact=opts.artifact, policy=eff_policy)
    if chosen == "cdxgen" and opts.fmt == "cyclonedx" and not opts.image.strip():
        return _run_cdxgen(tpath, artifact=opts.artifact, policy=eff_policy)
    return {"doc": None, "receipt": bridge_registry.BridgeResult("builtin", "sbom", available=True, used=False, mode="fallback")}


def generate_sbom_with_engine(
    target: Path | str,
    options: SbomEngineOptions | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Generate an SBOM via `syft`, `cdxgen`, or built-in fallback with BSI zero-vuln split."""
    opts = options if options is not None else SbomEngineOptions(**kwargs)
    tpath = Path(target).resolve()
    safe_img = validate_sbom_image(opts.image)
    art_path = validate_sbom_artifact(opts.artifact, tpath)
    safe_opts = SbomEngineOptions(
        engine=opts.engine, fmt=opts.fmt, profile=opts.profile,
        image=safe_img, artifact=str(art_path) if art_path is not None else "",
        vulnerabilities=opts.vulnerabilities, policy=opts.policy,
    )
    eff_policy = safe_opts.policy if safe_opts.policy is not None else bridge_registry.BridgePolicy(mode="auto")
    chosen = resolve_sbom_engine(safe_opts.engine, eff_policy)
    gen_res = _invoke_sbom_generator(chosen, tpath, safe_opts, eff_policy)
    doc, receipt_obj = gen_res["doc"], gen_res["receipt"]
    used_engine = chosen if (doc is not None and receipt_obj.used) else "builtin"
    if doc is None:
        doc = _build_builtin_sbom(tpath, fmt=safe_opts.fmt, profile=safe_opts.profile, vulnerabilities=safe_opts.vulnerabilities)
    doc, stripped = enforce_bsi_zero_vuln_split(doc, profile=safe_opts.profile, artifact_path=art_path)
    return {
        "engine": used_engine, "mode": "oss" if used_engine != "builtin" else "fallback",
        "format": safe_opts.fmt, "profile": safe_opts.profile, "document": doc,
        "stripped_vulnerabilities": stripped, "receipt": receipt_obj.to_receipt(),
        "legal_note": CRA_LEGAL_DISCLAIMER,
    }


def _extract_grype_fixed(vuln: dict[str, Any]) -> str:
    fix = vuln.get("fix")
    vers = fix.get("versions") if isinstance(fix, dict) else []
    return str(vers[0]) if isinstance(vers, list) and vers else ""


def _grype_match_to_finding(match: dict[str, Any]) -> dict[str, Any]:
    vuln = match.get("vulnerability") if isinstance(match.get("vulnerability"), dict) else {}
    art = match.get("artifact") if isinstance(match.get("artifact"), dict) else {}
    vid = str(vuln.get("id") or "GRYPE-VULN")
    raw_sev = str(vuln.get("severity") or "medium").strip().lower()
    sev = raw_sev if raw_sev in _GRYPE_SEVS else "medium"
    pkg, ver = str(art.get("name") or "unknown"), str(art.get("version") or "")
    fixed = _extract_grype_fixed(vuln)
    fix_note = f" (fixed in {fixed})" if fixed else ""
    return {
        "severity": sev, "category": "dependency", "rule_id": f"grype/{vid}",
        "cwe": "CWE-1395", "file": "sbom", "line": 0, "package": pkg, "version": ver,
        "advisory_id": vid, "fixed_version": fixed,
        "message": f"grype: {pkg} {ver} affected by {vid}{fix_note}".strip(),
        "engine": "grype",
    }


def parse_grype_json(stdout: str) -> list[dict[str, Any]]:
    """Parse `grype -o json` output into canonical dependency findings."""
    try:
        data = json.loads((stdout or "").strip() or "{}")
    except ValueError:
        return []
    matches = data.get("matches") if isinstance(data, dict) else []
    if not isinstance(matches, list):
        return []
    return [_grype_match_to_finding(m) for m in matches if isinstance(m, dict)]


def run_grype_sbom_bridge(
    sbom_doc_or_path: dict[str, Any] | Path | str,
    *,
    policy: bridge_registry.BridgePolicy | None = None,
) -> bridge_registry.BridgeResult:
    """Run `grype sbom:<file> -o json` against a CycloneDX/SPDX SBOM document."""
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    if not bridge_registry.should_run_bridge(eff_policy, "grype"):
        return bridge_registry.BridgeResult("grype", "sca", available=bool(shutil.which("grype")), used=False, mode="skipped")
    timeout = bridge_registry.bridge_timeout(eff_policy, "grype", fallback=60)
    if isinstance(sbom_doc_or_path, dict):
        with tempfile.TemporaryDirectory(prefix="rg-grype-") as tmp:
            p = Path(tmp) / "sbom.json"
            p.write_text(json.dumps(sbom_doc_or_path), encoding="utf-8")
            run = bridge_registry.run_cli_tool("grype", [f"sbom:{p}", "-o", "json"], timeout=timeout)
    else:
        run = bridge_registry.run_cli_tool("grype", [f"sbom:{Path(sbom_doc_or_path).resolve()}", "-o", "json"], timeout=timeout)
    if not run.available or run.error:
        return bridge_registry.BridgeResult("grype", "sca", available=run.available, used=False, mode="fallback", elapsed_ms=run.elapsed_ms, error=run.error)
    hits = parse_grype_json(run.stdout)
    return bridge_registry.BridgeResult("grype", "sca", available=True, used=True, mode="oss", findings=hits, elapsed_ms=run.elapsed_ms)


def _parse_sbomqs_v2_summary(data: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
    sections = data.get("sections") if isinstance(data.get("sections"), list) else []
    keys = ("total_score", "max_score", "required_elements_score", "additional_elements_score")
    return {
        "parsed": True,
        "score": round(float(summary["total_score"]), 2),
        "required_score": round(float(summary.get("required_elements_score", 0.0)), 2),
        "scores_count": len(sections),
        "raw_summary": {k: summary[k] for k in keys if k in summary},
    }


def _parse_sbomqs_legacy(data: dict[str, Any]) -> dict[str, Any]:
    files = data.get("files") if isinstance(data.get("files"), list) else []
    first = files[0] if files and isinstance(files[0], dict) else data
    score = first.get("avg_score", first.get("score"))
    keys = ("file_name", "spec", "spec_version", "avg_score")
    return {
        "parsed": True,
        "score": float(score) if isinstance(score, (int, float)) else None,
        "scores_count": len(first.get("scores") or ()),
        "raw_summary": {k: first[k] for k in keys if k in first},
    }


def _parse_sbomqs_json(stdout: str) -> dict[str, Any]:
    """Parse Interlynk `sbomqs compliance --bsi-v21 --json` (v2.1+ summary & legacy files)."""
    try:
        data = json.loads((stdout or "").strip() or "{}")
    except ValueError:
        return {"parsed": False}
    if not isinstance(data, dict):
        return {"parsed": False}
    summary = data.get("summary")
    if isinstance(summary, dict) and "total_score" in summary:
        return _parse_sbomqs_v2_summary(data, summary)
    return _parse_sbomqs_legacy(data)


def _run_external_validators(sbom_path: Path, eff_policy: bridge_registry.BridgePolicy) -> dict[str, Any]:
    """Invoke optional `sbomqs` and `cyclonedx` validators against `sbom_path`."""
    receipts: list[dict[str, Any]] = []
    sbomqs_out: dict[str, Any] = {"available": False, "used": False}
    if bridge_registry.should_run_bridge(eff_policy, "sbomqs"):
        run_q = bridge_registry.run_cli_tool(
            "sbomqs", ["compliance", "--bsi-v21", "--json", str(sbom_path)],
            timeout=bridge_registry.bridge_timeout(eff_policy, "sbomqs", fallback=30),
        )
        used = run_q.available and not run_q.error and bool(run_q.stdout.strip())
        sbomqs_out = {"available": run_q.available, "used": used, "error": run_q.error, **(_parse_sbomqs_json(run_q.stdout) if used else {})}
        receipts.append(bridge_registry.BridgeResult("sbomqs", "sbom", available=run_q.available, used=used, mode="oss" if used else "fallback", elapsed_ms=run_q.elapsed_ms, error=run_q.error).to_receipt())

    cdx_out: dict[str, Any] = {"available": False, "used": False}
    if shutil.which("cyclonedx") and eff_policy.mode != "builtin":
        run_c = bridge_registry.run_cli_tool("cyclonedx", ["validate", "--input-file", str(sbom_path)], timeout=20)
        cdx_out = {"available": run_c.available, "used": run_c.available and not run_c.error, "valid": run_c.ok, "error": run_c.error or (run_c.stderr.strip()[:200] if not run_c.ok else "")}
    return {"sbomqs": sbomqs_out, "cyclonedx_cli": cdx_out, "receipts": receipts}


def validate_sbom_external(
    sbom_doc_or_path: dict[str, Any] | Path | str,
    *,
    policy: bridge_registry.BridgePolicy | None = None,
    security_txt_present: bool = False,
) -> dict[str, Any]:
    """Run internal BSI/CRA/CISA compliance checks plus optional `sbomqs` & `cyclonedx validate`."""
    eff_policy = policy if policy is not None else bridge_registry.BridgePolicy(mode="auto")
    if isinstance(sbom_doc_or_path, dict):
        doc = sbom_doc_or_path
        with tempfile.TemporaryDirectory(prefix="rg-sbomval-") as tmp:
            p = Path(tmp) / "sbom.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            ext = _run_external_validators(p, eff_policy)
    else:
        p = Path(sbom_doc_or_path).resolve()
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            doc = {}
        ext = _run_external_validators(p, eff_policy)

    internal = compliance_v4.evaluate_compliance_frameworks(doc, security_txt_present=security_txt_present)
    return {
        "internal": internal,
        "sbomqs": ext["sbomqs"],
        "cyclonedx_cli": ext["cyclonedx_cli"],
        "receipts": ext["receipts"],
        "legal_note": CRA_LEGAL_DISCLAIMER,
    }


__all__ = [
    "CRA_LEGAL_DISCLAIMER",
    "enforce_bsi_zero_vuln_split",
    "generate_sbom_with_engine",
    "parse_grype_json",
    "resolve_sbom_engine",
    "run_grype_sbom_bridge",
    "validate_sbom_artifact",
    "validate_sbom_image",
    "validate_sbom_external",
]
