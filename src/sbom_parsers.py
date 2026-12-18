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

import base64
import json
import re
import tomllib
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_PURL_TYPE = {
    "PyPI": "pypi",
    "npm": "npm",
    "crates.io": "cargo",
    "Go": "golang",
    "RubyGems": "gem",
    "Packagist": "composer",
    "GitHubActions": "github",
}

_REQ_PIN_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?\s*==\s*([0-9][^\s;#,\\]*)")
_REQ_UNPIN_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?\s*(?:[><~!]=|\^|~|\*)")
_REQ_HASH_RE = re.compile(r"--hash=(sha256|sha384|sha512):([0-9a-fA-F]+)")
_PEP508_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_SEMVER_RE = re.compile(r"(\d+\.\d+(?:\.\d+)?(?:[-+][\w.]+)?)")
_GHA_USES_RE = re.compile(r"^\s*-?\s*uses:\s*['\"]?([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@([^\s#'\"]+)")
_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_PNPM_PKG_RE = re.compile(r"^\s+['\"]?/?(@?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?)[@/]([0-9][^\s:'\"(]+)")
_YARN_HEADER_RE = re.compile(r'^"?(@?[^@\s",]+)@[^:]+:$')
_YARN_VER_RE = re.compile(r'^\s+version\s+"?([^"\s]+)"?')
_YARN_INT_RE = re.compile(r'^\s+integrity\s+"?([^"\s]+)"?')


@dataclass
class SbomComponent:
    """Normalized software component extracted from a lockfile or manifest."""

    ecosystem: str
    name: str
    version: str
    manifest: str
    purl: str = ""
    hashes: list[dict[str, str]] = field(default_factory=list)
    licenses: list[str] = field(default_factory=list)
    direct: bool = False
    pinned: bool = True
    dev: bool = False
    dependencies: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.purl:
            self.purl = make_purl(self.ecosystem, self.name, self.version)

    @property
    def bom_ref(self) -> str:
        """Stable CycloneDX bom-ref identifier."""
        return self.purl or f"{self.ecosystem}:{self.name}@{self.version}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize component into a plain JSON-safe dictionary."""
        return {
            "ecosystem": self.ecosystem,
            "name": self.name,
            "version": self.version,
            "purl": self.purl,
            "manifest": self.manifest,
            "hashes": list(self.hashes),
            "licenses": list(self.licenses),
            "direct": self.direct,
            "pinned": self.pinned,
            "dev": self.dev,
            "dependencies": list(self.dependencies),
        }


def make_purl(ecosystem: str, name: str, version: str) -> str:
    """Build a canonical Package URL (purl) for an ecosystem/name/version triple."""
    ptype = _PURL_TYPE.get(ecosystem, ecosystem.lower())
    clean_name = name.strip()
    clean_ver = version.strip()
    if ptype == "pypi":
        clean_name = re.sub(r"[-_.]+", "-", clean_name).lower()
    if "/" in clean_name:
        parts = clean_name.split("/")
        ns = "/".join(urllib.parse.quote(p, safe="@") for p in parts[:-1])
        pkg = urllib.parse.quote(parts[-1], safe="")
        base = f"pkg:{ptype}/{ns}/{pkg}"
    else:
        base = f"pkg:{ptype}/{urllib.parse.quote(clean_name, safe='')}"
    return f"{base}@{urllib.parse.quote(clean_ver, safe='.+~-')}" if clean_ver else base


def _parse_sri_hash(integrity: str) -> dict[str, str] | None:
    """Convert an npm SRI string (`sha512-...`) into CycloneDX `{alg, content}`."""
    if not integrity or "-" not in integrity:
        return None
    alg, b64 = integrity.split("-", 1)
    alg_map = {"sha256": "SHA-256", "sha384": "SHA-384", "sha512": "SHA-512", "sha1": "SHA-1"}
    cdx_alg = alg_map.get(alg.lower())
    if not cdx_alg:
        return None
    try:
        hex_digest = base64.b64decode(b64.split()[0]).hex()
    except Exception:
        return None
    return {"alg": cdx_alg, "content": hex_digest}


def _parse_prefixed_hash(raw: str) -> dict[str, str] | None:
    """Parse `sha256:<hex>` or bare 64-char sha256 into CycloneDX `{alg, content}`."""
    if not raw:
        return None
    text = raw.strip()
    if ":" in text:
        prefix, digest = text.split(":", 1)
        alg_map = {"sha256": "SHA-256", "sha384": "SHA-384", "sha512": "SHA-512"}
        alg = alg_map.get(prefix.lower())
        if alg and digest:
            return {"alg": alg, "content": digest.lower()}
    if re.fullmatch(r"[0-9a-fA-F]{64}", text):
        return {"alg": "SHA-256", "content": text.lower()}
    return None


def _clean_semver(spec: str) -> str | None:
    """Extract a concrete semver token from `^1.2.3` / `~2.0.0`, or None."""
    match = _SEMVER_RE.search(spec or "")
    return match.group(1) if match else None


def _load_toml(path: Path) -> dict[str, Any]:
    """Read and parse a TOML file safely, returning `{}` on error."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, tomllib.TOMLDecodeError, ValueError):
        return {}


def _load_json(path: Path) -> dict[str, Any]:
    """Read and parse a JSON file safely, returning `{}` on error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def extract_project_metadata(root: Path) -> dict[str, Any]:
    """Extract root project name, version, description, and license from manifests."""
    meta: dict[str, Any] = {"name": root.resolve().name, "version": "0.0.0", "licenses": []}
    pyproj = root / "pyproject.toml"
    if pyproj.is_file():
        proj = _load_toml(pyproj).get("project") or {}
        if proj.get("name"):
            meta["name"] = str(proj["name"])
        if proj.get("version"):
            meta["version"] = str(proj["version"])
        lic = proj.get("license")
        if isinstance(lic, str) and lic.strip():
            meta["licenses"] = [lic.strip()]
        elif isinstance(lic, dict) and lic.get("text"):
            meta["licenses"] = [str(lic["text"]).strip()]
    pkg = root / "package.json"
    if pkg.is_file():
        data = _load_json(pkg)
        if data.get("name") and meta["version"] == "0.0.0":
            meta["name"] = str(data["name"])
        if data.get("version") and meta["version"] == "0.0.0":
            meta["version"] = str(data["version"])
        if isinstance(data.get("license"), str) and not meta["licenses"]:
            meta["licenses"] = [data["license"].strip()]
    cargo = root / "Cargo.toml"
    if cargo.is_file():
        cmeta = _load_toml(cargo).get("package") or {}
        if cmeta.get("name") and meta["version"] == "0.0.0":
            meta["name"] = str(cmeta["name"])
        if cmeta.get("version") and meta["version"] == "0.0.0":
            meta["version"] = str(cmeta["version"])
        if isinstance(cmeta.get("license"), str) and not meta["licenses"]:
            meta["licenses"] = [cmeta["license"].strip()]
    return meta


def _parse_pyproject_direct_names(root: Path) -> tuple[set[str], list[tuple[str, str]], list[str]]:
    """Return `(direct_names, pinned_specs, unpinned_specs)` from `pyproject.toml`."""
    pyproj = root / "pyproject.toml"
    if not pyproj.is_file():
        return set(), [], []
    data = _load_toml(pyproj)
    proj = data.get("project") or {}
    raw_specs: list[str] = list(proj.get("dependencies") or [])
    for group in (proj.get("optional-dependencies") or {}).values():
        if isinstance(group, list):
            raw_specs.extend(str(item) for item in group)
    for group in (data.get("dependency-groups") or {}).values():
        if isinstance(group, list):
            raw_specs.extend(str(item) for item in group if isinstance(item, str))

    direct: set[str] = set()
    pinned: list[tuple[str, str]] = []
    unpinned: list[str] = []
    for spec in raw_specs:
        name_m = _PEP508_NAME_RE.match(spec)
        if not name_m:
            continue
        norm = re.sub(r"[-_.]+", "-", name_m.group(1)).lower()
        direct.add(norm)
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


def parse_uv_lock(root: Path, direct_names: set[str]) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved packages, SHA-256 hashes, and dependency edges from `uv.lock`."""
    lock = root / "uv.lock"
    if not lock.is_file():
        return [], []
    data = _load_toml(lock)
    packages = data.get("package") or []
    if not isinstance(packages, list):
        return [], []

    ver_by_name: dict[str, str] = {}
    for pkg in packages:
        if isinstance(pkg, dict) and pkg.get("name") and pkg.get("version"):
            ver_by_name[str(pkg["name"]).lower()] = str(pkg["version"])

    components: list[SbomComponent] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        name = str(pkg.get("name") or "").strip()
        version = str(pkg.get("version") or "").strip()
        source = pkg.get("source")
        if not name or not version:
            continue
        if isinstance(source, dict) and (source.get("virtual") or source.get("editable") == "."):
            continue
        dep_refs = []
        for dep in pkg.get("dependencies") or []:
            dname = str(dep.get("name") or "").strip() if isinstance(dep, dict) else ""
            dver = ver_by_name.get(dname.lower(), "")
            if dname:
                dep_refs.append(make_purl("PyPI", dname, dver))
        norm = re.sub(r"[-_.]+", "-", name).lower()
        components.append(SbomComponent(
            ecosystem="PyPI", name=name, version=version, manifest="uv.lock",
            hashes=_extract_uv_hashes(pkg), direct=norm in direct_names,
            pinned=True, dependencies=sorted(set(dep_refs)),
        ))
    return components, ["uv.lock"]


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
        hashes = []
        for file_entry in pkg.get("files") or []:
            if isinstance(file_entry, dict) and file_entry.get("hash"):
                parsed = _parse_prefixed_hash(str(file_entry["hash"]))
                if parsed:
                    hashes.append(parsed)
                    break
        norm = re.sub(r"[-_.]+", "-", name).lower()
        components.append(SbomComponent(
            ecosystem="PyPI", name=name, version=version, manifest="poetry.lock",
            hashes=hashes, direct=norm in direct_names,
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


def parse_package_lock(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved npm packages, SRI hashes, licenses, and edges from `package-lock.json`."""
    lock = root / "package-lock.json"
    if not lock.is_file():
        return [], []
    data = _load_json(lock)
    components: list[SbomComponent] = []
    seen: set[tuple[str, str]] = set()
    root_pkg = (data.get("packages") or {}).get("") or {}
    direct_names = set((root_pkg.get("dependencies") or {}).keys()) | set((root_pkg.get("devDependencies") or {}).keys())

    for path_key, meta in (data.get("packages") or {}).items():
        if not path_key or not isinstance(meta, dict):
            continue
        name = path_key.split("node_modules/")[-1]
        ver = str(meta.get("version") or "").strip()
        if not name or not ver or (name, ver) in seen:
            continue
        seen.add((name, ver))
        sri = _parse_sri_hash(str(meta.get("integrity") or ""))
        lic = str(meta.get("license") or "").strip()
        deps = [make_purl("npm", d, "") for d in sorted((meta.get("dependencies") or {}).keys())]
        components.append(SbomComponent(
            ecosystem="npm", name=name, version=ver, manifest="package-lock.json",
            hashes=[sri] if sri else [], licenses=[lic] if lic else [],
            direct=name in direct_names, dev=bool(meta.get("dev")), dependencies=deps,
        ))
    for name, meta in (data.get("dependencies") or {}).items():
        if not isinstance(meta, dict):
            continue
        ver = str(meta.get("version") or "").strip()
        if not ver or (name, ver) in seen:
            continue
        seen.add((name, ver))
        sri = _parse_sri_hash(str(meta.get("integrity") or ""))
        components.append(SbomComponent(
            ecosystem="npm", name=name, version=ver, manifest="package-lock.json",
            hashes=[sri] if sri else [], direct=True, dev=bool(meta.get("dev")),
        ))
    return components, ["package-lock.json"]


def parse_pnpm_or_yarn_lock(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved npm dependencies from `pnpm-lock.yaml` or `yarn.lock`."""
    pnpm = root / "pnpm-lock.yaml"
    if pnpm.is_file():
        return _parse_pnpm_lock(pnpm), ["pnpm-lock.yaml"]
    yarn = root / "yarn.lock"
    if yarn.is_file():
        return _parse_yarn_lock(yarn), ["yarn.lock"]
    return [], []


def _parse_pnpm_lock(path: Path) -> list[SbomComponent]:
    """Parse package entries from `pnpm-lock.yaml` without requiring PyYAML."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    components: list[SbomComponent] = []
    seen: set[tuple[str, str]] = set()
    in_packages = False
    for line in lines:
        if line.startswith("packages:"):
            in_packages = True
            continue
        if in_packages and line and not line[0].isspace():
            in_packages = False
        if not in_packages:
            continue
        match = _PNPM_PKG_RE.match(line)
        if not match:
            continue
        name, ver = match.group(1), match.group(2).rstrip(":'\"")
        if (name, ver) not in seen:
            seen.add((name, ver))
            components.append(SbomComponent(ecosystem="npm", name=name, version=ver, manifest="pnpm-lock.yaml"))
    return components


def _parse_yarn_lock(path: Path) -> list[SbomComponent]:
    """Parse resolved npm entries and integrity hashes from `yarn.lock`."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    components: list[SbomComponent] = []
    seen: set[tuple[str, str]] = set()
    cur_name: str | None = None
    cur_ver: str | None = None
    cur_hash: dict[str, str] | None = None

    def flush() -> None:
        if cur_name and cur_ver and (cur_name, cur_ver) not in seen:
            seen.add((cur_name, cur_ver))
            components.append(SbomComponent(
                ecosystem="npm", name=cur_name, version=cur_ver, manifest="yarn.lock",
                hashes=[cur_hash] if cur_hash else [],
            ))

    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw[0].isspace():
            flush()
            hdr = _YARN_HEADER_RE.match(raw.strip())
            cur_name, cur_ver, cur_hash = (hdr.group(1) if hdr else None), None, None
        elif cur_name:
            vm = _YARN_VER_RE.match(raw)
            if vm:
                cur_ver = vm.group(1)
            im = _YARN_INT_RE.match(raw)
            if im:
                cur_hash = _parse_sri_hash(im.group(1))
    flush()
    return components


def parse_package_json(root: Path) -> tuple[list[SbomComponent], list[str], list[str]]:
    """Parse npm dependencies from `package.json` when no lockfile is present."""
    pkg = root / "package.json"
    if not pkg.is_file():
        return [], [], []
    data = _load_json(pkg)
    components: list[SbomComponent] = []
    unpinned: list[str] = []
    for section, is_dev in (("dependencies", False), ("devDependencies", True)):
        for name, spec in (data.get(section) or {}).items():
            spec_str = str(spec or "").strip()
            ver = _clean_semver(spec_str)
            if ver and not spec_str.startswith((">", "<")):
                exact = bool(re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][\w.]+)?", spec_str))
                components.append(SbomComponent(
                    ecosystem="npm", name=name, version=ver, manifest="package.json",
                    direct=True, pinned=exact, dev=is_dev,
                ))
            else:
                unpinned.append(f"{name} (package.json)")
    return components, unpinned, ["package.json"]


def parse_cargo_lock(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse crates, SHA-256 checksums, and edges from `Cargo.lock`."""
    lock = root / "Cargo.lock"
    if not lock.is_file():
        return [], []
    packages = _load_toml(lock).get("package") or []
    components: list[SbomComponent] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        name, ver = str(pkg.get("name") or ""), str(pkg.get("version") or "")
        if not name or not ver:
            continue
        checksum = _parse_prefixed_hash(str(pkg.get("checksum") or ""))
        deps = [make_purl("crates.io", str(d).split()[0], "") for d in (pkg.get("dependencies") or [])]
        components.append(SbomComponent(
            ecosystem="crates.io", name=name, version=ver, manifest="Cargo.lock",
            hashes=[checksum] if checksum else [], dependencies=sorted(set(deps)),
        ))
    return components, ["Cargo.lock"]


def parse_go_modules(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse Go modules from `go.mod` and enrich with `go.sum` hashes."""
    gomod = root / "go.mod"
    if not gomod.is_file():
        return [], []
    sum_hashes: dict[tuple[str, str], dict[str, str]] = {}
    gosum = root / "go.sum"
    if gosum.is_file():
        for line in gosum.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) == 3 and not parts[1].endswith("/go.mod") and parts[2].startswith("h1:"):
                try:
                    digest = base64.b64decode(parts[2][3:]).hex()
                    sum_hashes[(parts[0], parts[1])] = {"alg": "SHA-256", "content": digest}
                except Exception:
                    continue
    components: list[SbomComponent] = []
    for line in gomod.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("//"):
            continue
        match = re.match(r"^\s*(?:require\s+)?([\w./-]+\.[\w./-]+)\s+(v\S+)", line)
        if not match:
            continue
        mod, ver = match.group(1), match.group(2)
        h = sum_hashes.get((mod, ver))
        components.append(SbomComponent(
            ecosystem="Go", name=mod, version=ver, manifest="go.mod",
            hashes=[h] if h else [], direct="// indirect" not in line,
        ))
    files = ["go.mod"] + (["go.sum"] if gosum.is_file() else [])
    return components, files


def parse_ruby_and_php_locks(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse `Gemfile.lock` and `composer.lock` resolved components."""
    components: list[SbomComponent] = []
    files: list[str] = []
    gemlock = root / "Gemfile.lock"
    if gemlock.is_file():
        files.append("Gemfile.lock")
        for line in gemlock.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^    ([A-Za-z0-9_.-]+)\s+\(([0-9][^)\s]+)\)$", line)
            if m:
                components.append(SbomComponent(
                    ecosystem="RubyGems", name=m.group(1), version=m.group(2), manifest="Gemfile.lock",
                ))
    composer = root / "composer.lock"
    if composer.is_file():
        files.append("composer.lock")
        data = _load_json(composer)
        for sec, is_dev in (("packages", False), ("packages-dev", True)):
            for pkg in data.get(sec) or []:
                if isinstance(pkg, dict) and pkg.get("name") and pkg.get("version"):
                    lics = [str(x) for x in (pkg.get("license") or []) if isinstance(x, str)]
                    components.append(SbomComponent(
                        ecosystem="Packagist", name=str(pkg["name"]), version=str(pkg["version"]),
                        manifest="composer.lock", licenses=lics, dev=is_dev,
                    ))
    return components, files


def parse_github_actions(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Extract GitHub Actions workflow dependencies (`uses: owner/repo@ref`)."""
    wf_dir = root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return [], []
    components: list[SbomComponent] = []
    seen: set[tuple[str, str]] = set()
    files: list[str] = []
    for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
        rel = wf.relative_to(root).as_posix()
        found_any = False
        try:
            lines = wf.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            if line.lstrip().startswith("#"):
                continue
            m = _GHA_USES_RE.match(line)
            if not m:
                continue
            action, ref = m.group(1), m.group(2).strip("'\"")
            if action.startswith("./") or action.startswith("docker://"):
                continue
            found_any = True
            if (action, ref) not in seen:
                seen.add((action, ref))
                components.append(SbomComponent(
                    ecosystem="GitHubActions", name=action, version=ref, manifest=rel,
                    direct=True, pinned=bool(_SHA40_RE.match(ref)),
                ))
        if found_any:
            files.append(rel)
    return components, files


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
