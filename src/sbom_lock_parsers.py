#!/usr/bin/env python3
"""sbom_lock_parsers — Shared SBOM component model & JS/Systems/CI lockfile parsers."""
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
    download_url: str = ""

    def __post_init__(self) -> None:
        if not self.purl:
            self.purl = make_purl(self.ecosystem, self.name, self.version)

    @property
    def bom_ref(self) -> str:
        """Stable CycloneDX bom-ref identifier."""
        return self.purl or f"{self.ecosystem}:{self.name}@{self.version}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize component into a plain JSON-safe dictionary."""
        out: dict[str, Any] = {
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
        if self.download_url:
            out["download_location"] = self.download_url
        return out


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


def parse_sri_hash(integrity: str) -> dict[str, str] | None:
    """Convert an npm SRI string (`sha512-...`) into CycloneDX `{alg, content}`."""
    if not integrity or "-" not in integrity:
        return None
    alg, b64 = integrity.split("-", 1)
    alg_map = {"sha256": "SHA-256", "sha384": "SHA-384", "sha512": "SHA-512", "sha1": "SHA-1"}
    cdx_alg = alg_map.get(alg.lower())
    token = b64.strip().split()[0] if b64.strip() else ""
    if not cdx_alg or not token:
        return None
    try:
        raw_bytes = base64.b64decode(token, validate=True)
    except (ValueError, TypeError):
        return None
    return {"alg": cdx_alg, "content": raw_bytes.hex()} if raw_bytes else None


def parse_prefixed_hash(raw: str) -> dict[str, str] | None:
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


def load_toml(path: Path) -> dict[str, Any]:
    """Read and parse a TOML file safely, returning `{}` on error."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, tomllib.TOMLDecodeError, ValueError):
        return {}


def load_json(path: Path) -> dict[str, Any]:
    """Read and parse a JSON file safely, returning `{}` on error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def _package_lock_entry_component(
    name: str,
    ver: str,
    meta: dict[str, Any],
    direct_names: set[str],
) -> SbomComponent:
    """Build one npm `SbomComponent` from a lockfile `packages` metadata dict."""
    sri = parse_sri_hash(str(meta.get("integrity") or ""))
    lic = str(meta.get("license") or "").strip()
    deps = [make_purl("npm", d, "") for d in sorted((meta.get("dependencies") or {}).keys())]
    return SbomComponent(
        ecosystem="npm", name=name, version=ver, manifest="package-lock.json",
        hashes=[sri] if sri else [], licenses=[lic] if lic else [],
        direct=name in direct_names, dev=bool(meta.get("dev")), dependencies=deps,
    )


def _parse_package_lock_packages(
    packages: dict[str, Any],
    direct_names: set[str],
    seen: set[tuple[str, str]],
) -> list[SbomComponent]:
    """Parse modern npm lockfile `packages` map entries."""
    components: list[SbomComponent] = []
    for path_key, meta in packages.items():
        if not path_key or not isinstance(meta, dict):
            continue
        name = path_key.split("node_modules/")[-1]
        ver = str(meta.get("version") or "").strip()
        if not name or not ver or (name, ver) in seen:
            continue
        seen.add((name, ver))
        components.append(_package_lock_entry_component(name, ver, meta, direct_names))
    return components


def _parse_package_lock_dependencies(
    dependencies: dict[str, Any],
    seen: set[tuple[str, str]],
) -> list[SbomComponent]:
    """Parse legacy npm lockfile top-level `dependencies` map entries."""
    components: list[SbomComponent] = []
    for name, meta in dependencies.items():
        if not isinstance(meta, dict):
            continue
        ver = str(meta.get("version") or "").strip()
        if not ver or (name, ver) in seen:
            continue
        seen.add((name, ver))
        sri = parse_sri_hash(str(meta.get("integrity") or ""))
        components.append(SbomComponent(
            ecosystem="npm", name=name, version=ver, manifest="package-lock.json",
            hashes=[sri] if sri else [], direct=True, dev=bool(meta.get("dev")),
        ))
    return components


def parse_package_lock(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse resolved npm packages, SRI hashes, licenses, and edges from `package-lock.json`."""
    lock = root / "package-lock.json"
    if not lock.is_file():
        return [], []
    data = load_json(lock)
    packages = data.get("packages") or {}
    root_pkg = packages.get("") or {}
    direct_names = set((root_pkg.get("dependencies") or {}).keys()) | set((root_pkg.get("devDependencies") or {}).keys())
    seen: set[tuple[str, str]] = set()
    components = _parse_package_lock_packages(packages, direct_names, seen)
    components.extend(_parse_package_lock_dependencies(data.get("dependencies") or {}, seen))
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


def _flush_yarn_entry(
    state: list[Any],
    seen: set[tuple[str, str]],
    components: list[SbomComponent],
) -> None:
    """Append the buffered `yarn.lock` entry if complete and unseen."""
    name, ver, integrity = state
    if name and ver and (name, ver) not in seen:
        seen.add((name, ver))
        components.append(SbomComponent(
            ecosystem="npm", name=name, version=ver, manifest="yarn.lock",
            hashes=[integrity] if integrity else [],
        ))


def _update_yarn_body_line(raw: str, state: list[Any]) -> None:
    """Parse indented `version` or `integrity` attributes for the active `yarn.lock` block."""
    vm = _YARN_VER_RE.match(raw)
    if vm:
        state[1] = vm.group(1)
    im = _YARN_INT_RE.match(raw)
    if im:
        state[2] = parse_sri_hash(im.group(1))


def _parse_yarn_lock(path: Path) -> list[SbomComponent]:
    """Parse resolved npm entries and integrity hashes from `yarn.lock`."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    components: list[SbomComponent] = []
    seen: set[tuple[str, str]] = set()
    state: list[Any] = [None, None, None]
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw[0].isspace():
            _flush_yarn_entry(state, seen, components)
            hdr = _YARN_HEADER_RE.match(raw.strip())
            state[:] = [hdr.group(1) if hdr else None, None, None]
        elif state[0]:
            _update_yarn_body_line(raw, state)
    _flush_yarn_entry(state, seen, components)
    return components


def parse_package_json(root: Path) -> tuple[list[SbomComponent], list[str], list[str]]:
    """Parse npm dependencies from `package.json` when no lockfile is present."""
    pkg = root / "package.json"
    if not pkg.is_file():
        return [], [], []
    data = load_json(pkg)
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


def _cargo_component_from_pkg(pkg: Any) -> SbomComponent | None:
    """Convert one `Cargo.lock` `[[package]]` entry into an `SbomComponent`, or None."""
    if not isinstance(pkg, dict):
        return None
    name, ver = str(pkg.get("name") or ""), str(pkg.get("version") or "")
    if not name or not ver:
        return None
    checksum = parse_prefixed_hash(str(pkg.get("checksum") or ""))
    deps = [make_purl("crates.io", str(d).split()[0], "") for d in (pkg.get("dependencies") or [])]
    return SbomComponent(
        ecosystem="crates.io", name=name, version=ver, manifest="Cargo.lock",
        hashes=[checksum] if checksum else [], dependencies=sorted(set(deps)),
    )


def parse_cargo_lock(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse crates, SHA-256 checksums, and edges from `Cargo.lock`."""
    lock = root / "Cargo.lock"
    if not lock.is_file():
        return [], []
    packages = load_toml(lock).get("package") or []
    components = [comp for pkg in packages if (comp := _cargo_component_from_pkg(pkg)) is not None]
    return components, ["Cargo.lock"]


def _parse_go_sum(gosum: Path) -> dict[tuple[str, str], dict[str, str]]:
    """Parse `h1:` SHA-256 hashes from `go.sum`, keyed by `(module, version)`."""
    if not gosum.is_file():
        return {}
    sum_hashes: dict[tuple[str, str], dict[str, str]] = {}
    for line in gosum.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) != 3 or parts[1].endswith("/go.mod") or not parts[2].startswith("h1:"):
            continue
        try:
            digest = base64.b64decode(parts[2][3:]).hex()
        except (ValueError, TypeError):
            continue
        sum_hashes[(parts[0], parts[1])] = {"alg": "SHA-256", "content": digest}
    return sum_hashes


def parse_go_modules(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse Go modules from `go.mod` and enrich with `go.sum` hashes."""
    gomod = root / "go.mod"
    if not gomod.is_file():
        return [], []
    gosum = root / "go.sum"
    sum_hashes = _parse_go_sum(gosum)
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


def _parse_gemfile_lock(gemlock: Path) -> list[SbomComponent]:
    """Parse resolved RubyGems entries from `Gemfile.lock`."""
    components: list[SbomComponent] = []
    for line in gemlock.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^    ([A-Za-z0-9_.-]+)\s+\(([0-9][^)\s]+)\)$", line)
        if m:
            components.append(SbomComponent(
                ecosystem="RubyGems", name=m.group(1), version=m.group(2), manifest="Gemfile.lock",
            ))
    return components


def _parse_composer_lock(composer: Path) -> list[SbomComponent]:
    """Parse resolved Packagist entries from `composer.lock`."""
    data = load_json(composer)
    components: list[SbomComponent] = []
    for sec, is_dev in (("packages", False), ("packages-dev", True)):
        for pkg in data.get(sec) or []:
            if isinstance(pkg, dict) and pkg.get("name") and pkg.get("version"):
                lics = [str(x) for x in (pkg.get("license") or []) if isinstance(x, str)]
                components.append(SbomComponent(
                    ecosystem="Packagist", name=str(pkg["name"]), version=str(pkg["version"]),
                    manifest="composer.lock", licenses=lics, dev=is_dev,
                ))
    return components


def parse_ruby_and_php_locks(root: Path) -> tuple[list[SbomComponent], list[str]]:
    """Parse `Gemfile.lock` and `composer.lock` resolved components."""
    components: list[SbomComponent] = []
    files: list[str] = []
    gemlock = root / "Gemfile.lock"
    if gemlock.is_file():
        files.append("Gemfile.lock")
        components.extend(_parse_gemfile_lock(gemlock))
    composer = root / "composer.lock"
    if composer.is_file():
        files.append("composer.lock")
        components.extend(_parse_composer_lock(composer))
    return components, files


def _parse_workflow_file(
    wf: Path,
    rel: str,
    seen: set[tuple[str, str]],
) -> tuple[list[SbomComponent], bool]:
    """Extract GitHub Actions `uses:` references from one workflow YAML file."""
    try:
        lines = wf.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return [], False
    components: list[SbomComponent] = []
    found_any = False
    for line in lines:
        if line.lstrip().startswith("#"):
            continue
        m = _GHA_USES_RE.match(line)
        if not m:
            continue
        action, ref = m.group(1), m.group(2).strip("'\"")
        if action.startswith(("./", "docker://")):
            continue
        found_any = True
        if (action, ref) not in seen:
            seen.add((action, ref))
            components.append(SbomComponent(
                ecosystem="GitHubActions", name=action, version=ref, manifest=rel,
                direct=True, pinned=bool(_SHA40_RE.match(ref)),
            ))
    return components, found_any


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
        wf_comps, found_any = _parse_workflow_file(wf, rel, seen)
        components.extend(wf_comps)
        if found_any:
            files.append(rel)
    return components, files


__all__ = [
    "SbomComponent",
    "load_json",
    "load_toml",
    "make_purl",
    "parse_cargo_lock",
    "parse_github_actions",
    "parse_go_modules",
    "parse_package_json",
    "parse_package_lock",
    "parse_pnpm_or_yarn_lock",
    "parse_prefixed_hash",
    "parse_ruby_and_php_locks",
    "parse_sri_hash",
]
