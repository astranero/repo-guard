#!/usr/bin/env python3
"""
sbom_parsers — Multi-ecosystem lockfile and manifest parsers for SBOM & SCA.

Extracts resolved components, canonical Package URLs (purl), cryptographic
hashes, licenses, and dependency graph edges from:
  - Python: uv.lock, poetry.lock, Pipfile.lock, requirements*.txt, pyproject.toml
  - JS/TS:  package-lock.json, pnpm-lock.yaml, yarn.lock, package.json
  - Rust:   Cargo.lock, Cargo.toml
  - Go:     go.mod, go.sum
  - Ruby/PHP: Gemfile.lock, composer.lock
  - CI/CD:  .github/workflows/*.yml, *.yaml (GitHub Actions supply chain)
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sbom_lock_parsers import (
    SbomComponent,
    load_json as _load_json,
    load_toml as _load_toml,
    make_purl,
    parse_cargo_lock,
    parse_github_actions,
    parse_go_modules,
    parse_package_json,
    parse_package_lock,
    parse_pnpm_or_yarn_lock,
    parse_prefixed_hash as _parse_prefixed_hash,
    parse_ruby_and_php_locks,
    parse_sri_hash as _parse_sri_hash,
)

_REQ_PIN_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?\s*(?:===|==)\s*([0-9][^\s;#,\\]*)")
_REQ_UNPIN_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?(?:\s*(?:[><~!]=|[><^~*]|;|$))")
_REQ_HASH_RE = re.compile(r"--hash=(sha256|sha384|sha512):([0-9a-fA-F]+)")
_PEP508_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _extract_pyproject_license(lic: Any) -> list[str]:
    """Normalize PEP 621 `project.license` string or inline table to a list."""
    if isinstance(lic, str) and lic.strip():
        return [lic.strip()]
    if isinstance(lic, dict) and lic.get("text"):
        return [str(lic["text"]).strip()]
    return []


def _apply_pyproject_metadata(meta: dict[str, Any], path: Path) -> None:
    """Populate project metadata from `pyproject.toml` when present."""
    if not path.is_file():
        return
    proj = _load_toml(path).get("project") or {}
    if proj.get("name"):
        meta["name"] = str(proj["name"])
    if proj.get("version"):
        meta["version"] = str(proj["version"])
    licenses = _extract_pyproject_license(proj.get("license"))
    if licenses:
        meta["licenses"] = licenses


def _merge_fallback_metadata(meta: dict[str, Any], source: dict[str, Any]) -> None:
    """Fill missing name, version, and license fields from a secondary manifest dict."""
    if source.get("name") and meta["version"] == "0.0.0":
        meta["name"] = str(source["name"])
    if source.get("version") and meta["version"] == "0.0.0":
        meta["version"] = str(source["version"])
    if isinstance(source.get("license"), str) and not meta["licenses"]:
        meta["licenses"] = [source["license"].strip()]


def extract_project_metadata(root: Path) -> dict[str, Any]:
    """Extract root project name, version, description, and license from manifests."""
    meta: dict[str, Any] = {"name": root.resolve().name, "version": "0.0.0", "licenses": []}
    _apply_pyproject_metadata(meta, root / "pyproject.toml")
    pkg = root / "package.json"
    if pkg.is_file():
        _merge_fallback_metadata(meta, _load_json(pkg))
    cargo = root / "Cargo.toml"
    if cargo.is_file():
        _merge_fallback_metadata(meta, _load_toml(cargo).get("package") or {})
    return meta


def _extend_spec_groups(raw_specs: list[str], groups: Any, *, strings_only: bool = False) -> None:
    """Append dependency specifier strings from a mapping of named groups."""
    for group in (groups or {}).values():
        if not isinstance(group, list):
            continue
        for item in group:
            if not strings_only or isinstance(item, str):
                raw_specs.append(str(item))


def _collect_pyproject_specs(data: dict[str, Any]) -> list[str]:
    """Gather PEP 508 dependency strings across project, optional, and dependency groups."""
    proj = data.get("project") or {}
    raw_specs: list[str] = list(proj.get("dependencies") or [])
    _extend_spec_groups(raw_specs, proj.get("optional-dependencies"))
    _extend_spec_groups(raw_specs, data.get("dependency-groups"), strings_only=True)
    return raw_specs


def _parse_pyproject_direct_names(root: Path) -> tuple[set[str], list[tuple[str, str]], list[str]]:
    """Return `(direct_names, pinned_specs, unpinned_specs)` from `pyproject.toml`."""
    pyproj = root / "pyproject.toml"
    if not pyproj.is_file():
        return set(), [], []
    raw_specs = _collect_pyproject_specs(_load_toml(pyproj))
    direct: set[str] = set()
    pinned: list[tuple[str, str]] = []
    unpinned: list[str] = []
    for spec in raw_specs:
        name_m = _PEP508_NAME_RE.match(spec)
        if not name_m:
            continue
        direct.add(re.sub(r"[-_.]+", "-", name_m.group(1)).lower())
        pin_m = _REQ_PIN_RE.match(spec)
        if pin_m:
            pinned.append((pin_m.group(1), pin_m.group(2)))
        else:
            unpinned.append(f"{name_m.group(1)} (pyproject.toml)")
    return direct, pinned, unpinned


def _extract_uv_hashes(pkg: dict[str, Any]) -> list[dict[str, str]]:
    """Extract SHA-256 hash from a `uv.lock` package entry's sdist or first wheel."""
    sdist = pkg.get("sdist")
    if isinstance(sdist, dict) and sdist.get("hash"):
        parsed = _parse_prefixed_hash(str(sdist["hash"]))
        if parsed:
            return [parsed]
    for wheel in pkg.get("wheels") or []:
        if isinstance(wheel, dict) and wheel.get("hash"):
            parsed = _parse_prefixed_hash(str(wheel["hash"]))
            if parsed:
                return [parsed]
    return []


def _uv_version_index(packages: list[Any]) -> dict[str, str]:
    """Map lowercased package names to resolved versions in `uv.lock`."""
    ver_by_name: dict[str, str] = {}
    for pkg in packages:
        if isinstance(pkg, dict) and pkg.get("name") and pkg.get("version"):
            ver_by_name[str(pkg["name"]).lower()] = str(pkg["version"])
    return ver_by_name


def _uv_dep_refs(pkg: dict[str, Any], ver_by_name: dict[str, str]) -> list[str]:
    """Build sorted PyPI purls for a `uv.lock` package's dependency edges."""
    dep_refs: list[str] = []
    for dep in pkg.get("dependencies") or []:
        if not isinstance(dep, dict):
            continue
        dname = str(dep.get("name") or "").strip()
        if dname:
            dep_refs.append(make_purl("PyPI", dname, ver_by_name.get(dname.lower(), "")))
    return sorted(set(dep_refs))


def _is_uv_local_source(source: Any) -> bool:
    """Return True if a `uv.lock` source table represents a local virtual/editable root."""
    return isinstance(source, dict) and bool(source.get("virtual") or source.get("editable") == ".")


def _extract_uv_download_url(pkg: dict[str, Any]) -> str:
    """Extract sdist or first wheel distribution URL from a `uv.lock` package table."""
    sdist = pkg.get("sdist")
    if isinstance(sdist, dict) and sdist.get("url"):
        return str(sdist["url"]).strip()
    wheels = pkg.get("wheels") or []
    if isinstance(wheels, list) and wheels and isinstance(wheels[0], dict) and wheels[0].get("url"):
        return str(wheels[0]["url"]).strip()
    return ""


def _uv_component_from_pkg(
    pkg: Any,
    ver_by_name: dict[str, str],
    direct_names: set[str],
) -> SbomComponent | None:
    """Convert one `uv.lock` `[[package]]` entry into an `SbomComponent`, or None."""
    if not isinstance(pkg, dict):
        return None
    name = str(pkg.get("name") or "").strip()
    version = str(pkg.get("version") or "").strip()
    if not name or not version or _is_uv_local_source(pkg.get("source")):
        return None
    norm = re.sub(r"[-_.]+", "-", name).lower()
    return SbomComponent(
        ecosystem="PyPI", name=name, version=version, manifest="uv.lock",
        hashes=_extract_uv_hashes(pkg), direct=norm in direct_names,
        pinned=True, dependencies=_uv_dep_refs(pkg, ver_by_name),
        download_url=_extract_uv_download_url(pkg),
    )


def parse_uv_lock(root: Path, direct_names: set[str]) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved packages, SHA-256 hashes, and dependency edges from `uv.lock`."""
    lock = root / "uv.lock"
    if not lock.is_file():
        return [], []
    packages = _load_toml(lock).get("package") or []
    if not isinstance(packages, list):
        return [], []
    ver_by_name = _uv_version_index(packages)
    components = [
        comp for pkg in packages
        if (comp := _uv_component_from_pkg(pkg, ver_by_name, direct_names)) is not None
    ]
    return components, ["uv.lock"]


def _extract_poetry_hashes(pkg: dict[str, Any]) -> list[dict[str, str]]:
    """Extract the first valid prefixed hash from a `poetry.lock` package's `files` list."""
    for file_entry in pkg.get("files") or []:
        if isinstance(file_entry, dict) and file_entry.get("hash"):
            parsed = _parse_prefixed_hash(str(file_entry["hash"]))
            if parsed:
                return [parsed]
    return []


def parse_poetry_lock(root: Path, direct_names: set[str]) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved Python packages from `poetry.lock`."""
    lock = root / "poetry.lock"
    if not lock.is_file():
        return [], []
    packages = _load_toml(lock).get("package") or []
    components: list[SbomComponent] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        name, version = str(pkg.get("name") or ""), str(pkg.get("version") or "")
        if not name or not version:
            continue
        norm = re.sub(r"[-_.]+", "-", name).lower()
        components.append(SbomComponent(
            ecosystem="PyPI", name=name, version=version, manifest="poetry.lock",
            hashes=_extract_poetry_hashes(pkg), direct=norm in direct_names,
            dev=str(pkg.get("category", "")).lower() == "dev",
        ))
    return components, ["poetry.lock"]


def parse_pipfile_lock(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved Python packages and hashes from `Pipfile.lock`."""
    lock = root / "Pipfile.lock"
    if not lock.is_file():
        return [], []
    data = _load_json(lock)
    components: list[SbomComponent] = []
    for section, is_dev in (("default", False), ("develop", True)):
        for name, meta in (data.get(section) or {}).items():
            if not isinstance(meta, dict):
                continue
            ver = str(meta.get("version") or "").lstrip("=")
            if not ver:
                continue
            hashes = [h for raw in (meta.get("hashes") or [])[:1] if (h := _parse_prefixed_hash(str(raw)))]
            components.append(SbomComponent(
                ecosystem="PyPI", name=name, version=ver, manifest="Pipfile.lock",
                hashes=hashes, direct=True, dev=is_dev,
            ))
    return components, ["Pipfile.lock"]


def parse_requirements(root: Path) -> tuple[list[SbomComponent], list[str], list[str]]:
    """Parse pinned/unpinned requirements and optional `--hash=` digests."""
    candidates = sorted(set(list(root.glob("requirements*.txt")) + list(root.glob("*/requirements*.txt"))))
    components: list[SbomComponent] = []
    unpinned: list[str] = []
    files: list[str] = []
    for req in candidates:
        try:
            text = req.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = req.relative_to(root).as_posix()
        files.append(rel)
        joined = re.sub(r"\\\r?\n", " ", text)
        for raw_line in joined.splitlines():
            line = raw_line.split("#", 1)[0].strip()
            if not line or line.startswith("-"):
                continue
            pin = _REQ_PIN_RE.match(line)
            if pin:
                hashes = [
                    {"alg": m.group(1).upper().replace("SHA", "SHA-"), "content": m.group(2).lower()}
                    for m in _REQ_HASH_RE.finditer(line)
                ]
                components.append(SbomComponent(
                    ecosystem="PyPI", name=pin.group(1), version=pin.group(2),
                    manifest=rel, hashes=hashes[:1], direct=True, pinned=True,
                ))
                continue
            unp = _REQ_UNPIN_RE.match(line)
            if unp:
                unpinned.append(f"{unp.group(1)} (requirements)")
    return components, unpinned, files


def _collect_python(
    root: Path,
    components: list[SbomComponent],
    unpinned: list[str],
    manifests: list[str],
    lockfiles: list[str],
    missing_lockfiles: list[str],
) -> None:
    """Collect Python dependencies across uv, Poetry, Pipenv, requirements, and pyproject."""
    direct_py, pyproj_pinned, pyproj_unpinned = _parse_pyproject_direct_names(root)
    py_locked = False
    for parser_fn in (parse_uv_lock, parse_poetry_lock):
        comps, fls = parser_fn(root, direct_py)
        if fls:
            components.extend(comps)
            manifests.extend(fls)
            lockfiles.extend(fls)
            py_locked = True
    pip_comps, pip_fls = parse_pipfile_lock(root)
    if pip_fls:
        components.extend(pip_comps)
        manifests.extend(pip_fls)
        lockfiles.extend(pip_fls)
        py_locked = True

    req_comps, req_unp, req_fls = parse_requirements(root)
    components.extend(req_comps)
    unpinned.extend(req_unp)
    manifests.extend(req_fls)

    if not py_locked and (root / "pyproject.toml").is_file() and (direct_py or pyproj_pinned):
        manifests.append("pyproject.toml")
        for name, ver in pyproj_pinned:
            components.append(SbomComponent(
                ecosystem="PyPI", name=name, version=ver, manifest="pyproject.toml", direct=True,
            ))
        unpinned.extend(pyproj_unpinned)
        if not req_fls:
            missing_lockfiles.append("pyproject.toml")


def _collect_js_and_systems(
    root: Path,
    components: list[SbomComponent],
    unpinned: list[str],
    manifests: list[str],
    lockfiles: list[str],
    missing_lockfiles: list[str],
) -> None:
    """Collect npm/pnpm/yarn, Cargo, Go, Ruby, PHP, and GitHub Actions dependencies."""
    npm_comps, npm_fls = parse_package_lock(root)
    if not npm_fls:
        npm_comps, npm_fls = parse_pnpm_or_yarn_lock(root)
    if npm_fls:
        components.extend(npm_comps)
        manifests.extend(npm_fls)
        lockfiles.extend(npm_fls)
    elif (root / "package.json").is_file():
        pj_comps, pj_unp, pj_fls = parse_package_json(root)
        components.extend(pj_comps)
        unpinned.extend(pj_unp)
        manifests.extend(pj_fls)
        if pj_comps or pj_unp:
            missing_lockfiles.append("package.json")

    cargo_comps, cargo_fls = parse_cargo_lock(root)
    components.extend(cargo_comps)
    manifests.extend(cargo_fls)
    lockfiles.extend(cargo_fls)
    if not cargo_fls and (root / "Cargo.toml").is_file():
        if _load_toml(root / "Cargo.toml").get("dependencies"):
            missing_lockfiles.append("Cargo.toml")

    go_comps, go_fls = parse_go_modules(root)
    components.extend(go_comps)
    manifests.extend(go_fls)
    if "go.sum" in go_fls:
        lockfiles.append("go.sum")

    rp_comps, rp_fls = parse_ruby_and_php_locks(root)
    components.extend(rp_comps)
    manifests.extend(rp_fls)
    lockfiles.extend(rp_fls)

    gha_comps, gha_fls = parse_github_actions(root)
    components.extend(gha_comps)
    manifests.extend(gha_fls)


def _dedupe_components(components: list[SbomComponent]) -> list[SbomComponent]:
    """Deduplicate components by `(ecosystem, name, version)`, merging richer metadata."""
    deduped: dict[tuple[str, str, str], SbomComponent] = {}
    for comp in components:
        key = (comp.ecosystem, comp.name, comp.version)
        prev = deduped.get(key)
        if prev is None:
            deduped[key] = comp
            continue
        prev.direct = prev.direct or comp.direct
        prev.hashes = prev.hashes or comp.hashes
        prev.licenses = prev.licenses or comp.licenses
        prev.dependencies = prev.dependencies or comp.dependencies
    return list(deduped.values())


def parse_all_ecosystems(root: Path) -> dict[str, Any]:
    """Collect components, manifests, lockfiles, and unpinned specs across ecosystems."""
    root = Path(root)
    components: list[SbomComponent] = []
    unpinned: list[str] = []
    manifests: list[str] = []
    lockfiles: list[str] = []
    missing_lockfiles: list[str] = []

    _collect_python(root, components, unpinned, manifests, lockfiles, missing_lockfiles)
    _collect_js_and_systems(root, components, unpinned, manifests, lockfiles, missing_lockfiles)

    return {
        "project": extract_project_metadata(root),
        "components": _dedupe_components(components),
        "unpinned": sorted(set(unpinned)),
        "manifests": list(dict.fromkeys(manifests)),
        "lockfiles": list(dict.fromkeys(lockfiles)),
        "missing_lockfiles": sorted(set(missing_lockfiles)),
    }


__all__ = [
    "SbomComponent",
    "extract_project_metadata",
    "make_purl",
    "parse_all_ecosystems",
    "parse_cargo_lock",
    "parse_github_actions",
    "parse_go_modules",
    "parse_package_json",
    "parse_package_lock",
    "parse_pipfile_lock",
    "parse_pnpm_or_yarn_lock",
    "parse_poetry_lock",
    "parse_requirements",
    "parse_ruby_and_php_locks",
    "parse_uv_lock",
    "_parse_sri_hash",
]
