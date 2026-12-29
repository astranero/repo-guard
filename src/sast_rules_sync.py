#!/usr/bin/env python3
"""
sast_rules_sync — Pinned SHA-256 open-source Opengrep YAML rule-pack cache & verifier.

Maintains an offline-ready directory of permissive open-source Opengrep/Semgrep YAML
rules under `<cache_root>/feeds/sast-rules/` with SHA-256 digest pinning, YAML/size
safety checks, atomic directory swap, and `feed_trust` watermark tracking.
"""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import posixpath
import shutil
import tarfile
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

import feed_trust
import security_feeds

MAX_RULE_FILE_BYTES = 512 * 1024
MAX_BUNDLE_BYTES = 16 * 1024 * 1024
MAX_RULE_FILES = 600
_ALLOWED_EXTS = frozenset({".yml", ".yaml"})

CURATED_RULE_PACK_SOURCES: tuple[dict[str, str], ...] = (
    {
        "id": "opengrep-community",
        "license": "LGPL-2.1 / MIT / Apache-2.0",
        "description": "Curated permissive open-source Opengrep & Trail of Bits YAML SAST rules",
    },
)


def sast_rules_dir(cache_root: Path | None = None) -> Path:
    """Return `<cache_root>/feeds/sast-rules` directory path."""
    base = cache_root if cache_root is not None else security_feeds.cache_root()
    return base / "feeds" / "sast-rules"


def _iter_rule_files(rules_dir: Path) -> list[Path]:
    """List cached YAML rule files under `rules_dir`."""
    if not rules_dir.is_dir():
        return []
    return sorted(
        p for p in rules_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in _ALLOWED_EXTS
    )


def has_cached_sast_rules(cache_root: Path | None = None) -> bool:
    """Return True when at least one YAML SAST rule file is cached offline."""
    return bool(_iter_rule_files(sast_rules_dir(cache_root)))


def _sanitize_rel_rule_path(raw_name: str) -> str:
    """Normalize a bundle member path and reject traversal, absolute paths, or non-YAML files."""
    raw = str(raw_name or "").replace("\\", "/").strip()
    if not raw or raw.startswith("/"):
        return ""
    if ".." in raw.split("/"):
        return ""
    while raw.startswith("./"):
        raw = raw[2:]
    norm = posixpath.normpath(raw)
    if not norm or norm in (".", "..") or norm.startswith(("/", "..")):
        return ""
    return norm if Path(norm).suffix.lower() in _ALLOWED_EXTS else ""


def validate_yaml_rule_bytes(name: str, raw: bytes) -> tuple[bool, str]:
    """Validate one YAML rule file for size, UTF-8, anchor-bomb defense, and `rules:` header."""
    if not _sanitize_rel_rule_path(name):
        return False, f"Unsafe or non-YAML rule path: {name}"
    if len(raw) > MAX_RULE_FILE_BYTES:
        return False, f"Rule file exceeds {MAX_RULE_FILE_BYTES} bytes: {name}"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return False, f"Non-UTF-8 rule file: {name}"
    if text.count("&") > 40 or text.count("*") > 80:
        return False, f"Suspicious YAML anchor/alias density in {name}"
    if not any(ln.lstrip().startswith("rules:") for ln in text.splitlines()):
        return False, f"Missing top-level 'rules:' section in {name}"
    return True, ""


def compute_bundle_sha256(bundle: dict[str, str]) -> str:
    """Compute canonical SHA-256 digest over a sorted `{rel_path: yaml_text}` rule bundle."""
    hasher = hashlib.sha256()
    for rel_path in sorted(bundle):
        hasher.update(rel_path.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(bundle[rel_path].encode("utf-8"))
        hasher.update(b"\x00")
    return hasher.hexdigest()


def _swap_dir_atomically(staged: Path, dest: Path) -> str:
    """Atomically replace `dest` with `staged`, restoring backup on OS error. Returns error or empty."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    backup = dest.parent / f".{dest.name}.bak-{os.getpid()}"
    if backup.exists():
        shutil.rmtree(backup, ignore_errors=True)
    had_prev = dest.exists()
    try:
        if had_prev:
            dest.rename(backup)
        staged.rename(dest)
    except OSError as exc:
        if had_prev and backup.exists() and not dest.exists():
            backup.rename(dest)
        return str(exc)
    if backup.exists():
        shutil.rmtree(backup, ignore_errors=True)
    return ""


def _validate_bundle_entries(bundle: dict[str, str]) -> tuple[dict[str, str], str]:
    """Validate all entries in a `{rel_path: yaml_text}` bundle and return `(sanitized, error)`."""
    if not bundle:
        return {}, "Rule bundle is empty"
    if len(bundle) > MAX_RULE_FILES:
        return {}, f"Rule bundle exceeds max file count ({MAX_RULE_FILES})"
    cleaned: dict[str, str] = {}
    total_bytes = 0
    for raw_name, content in bundle.items():
        if not isinstance(content, str):
            return {}, f"Rule content must be text: {raw_name}"
        raw_bytes = content.encode("utf-8")
        total_bytes += len(raw_bytes)
        if total_bytes > MAX_BUNDLE_BYTES:
            return {}, f"Rule bundle exceeds max total size ({MAX_BUNDLE_BYTES} bytes)"
        ok, err = validate_yaml_rule_bytes(raw_name, raw_bytes)
        if not ok:
            return {}, err
        cleaned[_sanitize_rel_rule_path(raw_name)] = content
    return cleaned, ""


def install_rules_from_bundle(
    bundle: dict[str, str],
    *,
    expected_sha256: str = "",
    version: int = 1,
    source: str = "opengrep-community",
    cache_root: Path | None = None,
) -> dict[str, Any]:
    """Validate, verify SHA-256, and atomically install a YAML rule bundle into the offline cache."""
    cleaned, err = _validate_bundle_entries(bundle)
    if err:
        return {"ok": False, "error": err, "count": 0}
    digest = compute_bundle_sha256(cleaned)
    pinned = expected_sha256.strip().lower()
    if pinned and digest != pinned:
        return {"ok": False, "error": f"Rule bundle SHA-256 mismatch: expected {pinned}, got {digest}", "count": 0}

    dest = sast_rules_dir(cache_root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=".sast-rules-stage-", dir=str(dest.parent)))
    try:
        for rel_path, text in cleaned.items():
            target = staged / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        manifest = {
            "schema_version": 1, "source": source, "version": int(version),
            "sha256": digest, "file_count": len(cleaned),
            "updated_at": security_feeds.utc_now_iso(), "files": sorted(cleaned),
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        swap_err = _swap_dir_atomically(staged, dest)
    except OSError as exc:
        swap_err = str(exc)
    if swap_err:
        shutil.rmtree(staged, ignore_errors=True)
        return {"ok": False, "error": swap_err, "count": 0}

    if cache_root is None:
        feed_trust.record_feed_watermark("sast_rules", sha256=digest, count=len(cleaned))
    return {"ok": True, "path": str(dest), "sha256": digest, "count": len(cleaned), "source": source}


def _extract_tar_yaml_bundle(tar_bytes: bytes) -> tuple[dict[str, str], str]:
    """Safely extract `.yml`/`.yaml` rule files from a tar/tar.gz byte stream."""
    bundle: dict[str, str] = {}
    total = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
            for member in tf.getmembers():
                if member.issym() or member.islnk() or not member.isfile():
                    continue
                rel = _sanitize_rel_rule_path(member.name)
                if not rel:
                    continue
                total += member.size
                if member.size > MAX_RULE_FILE_BYTES or total > MAX_BUNDLE_BYTES:
                    return {}, f"Tarball exceeds rule size bounds at {member.name}"
                fh = tf.extractfile(member)
                if fh is not None:
                    bundle[rel] = fh.read(MAX_RULE_FILE_BYTES + 1).decode("utf-8", errors="strict")
    except (tarfile.TarError, UnicodeDecodeError, OSError) as exc:
        return {}, f"Invalid SAST rule tarball: {exc}"
    return bundle, ""


def install_rules_from_tarball(
    tar_bytes: bytes,
    *,
    expected_sha256: str,
    version: int = 1,
    source: str = "opengrep-community",
    cache_root: Path | None = None,
) -> dict[str, Any]:
    """Verify SHA-256 of `tar_bytes` fail-closed before extracting and installing YAML rules."""
    pinned = expected_sha256.strip().lower()
    if not pinned:
        return {"ok": False, "error": "Pinned expected_sha256 is required for tarball installation", "count": 0}
    actual = hashlib.sha256(tar_bytes).hexdigest()
    if actual != pinned:
        return {"ok": False, "error": f"Tarball SHA-256 mismatch: expected {pinned}, got {actual}", "count": 0}
    bundle, err = _extract_tar_yaml_bundle(tar_bytes)
    if err:
        return {"ok": False, "error": err, "count": 0}
    res = install_rules_from_bundle(bundle, version=version, source=source, cache_root=cache_root)
    if res.get("ok"):
        res["archive_sha256"] = actual
    return res


def _validate_remote_url(url: str) -> str:
    """Enforce HTTPS for remote rule packs (allowing http only for localhost test servers)."""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "https" or (parsed.scheme == "http" and host in ("127.0.0.1", "localhost")):
        return ""
    return f"Refusing insecure non-HTTPS rule pack URL: {url}"


def _fetch_http_once(url: str, timeout: int) -> tuple[int, str, bytes, str]:
    """Perform a single HTTPS/localhost-HTTP GET request using `http.client` (zero `file://` risk)."""
    parsed = urllib.parse.urlparse(url)
    host, eff_timeout = parsed.hostname or "", max(1, timeout)
    path = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    conn: http.client.HTTPConnection | None = None
    try:
        conn = (
            security_feeds.open_https_connection(host, parsed.port or 443, timeout=eff_timeout)
            if parsed.scheme == "https"
            else http.client.HTTPConnection(host, parsed.port or 80, timeout=eff_timeout)
        )
        conn.request("GET", path, headers={"User-Agent": "repo-guard/4.0"})
        resp = conn.getresponse()
        location = str(resp.getheader("Location") or "")
        payload = resp.read(MAX_BUNDLE_BYTES + 1)
        return int(resp.status), location, payload, ""
    except (http.client.HTTPException, OSError, TimeoutError) as exc:
        return 0, "", b"", str(exc)
    finally:
        if conn is not None:
            conn.close()


def _download_rule_bytes(url: str, timeout: int) -> tuple[bytes, str]:
    """Download bounded rule-pack payload bytes, following up to 3 HTTPS-validated redirects."""
    current = url
    for _ in range(4):
        status, location, payload, err = _fetch_http_once(current, timeout)
        if err:
            return b"", err
        if status in (301, 302, 303, 307, 308) and location:
            nxt = urllib.parse.urljoin(current, location)
            if bad_redir := _validate_remote_url(nxt):
                return b"", bad_redir
            current = nxt
            continue
        if not (200 <= status < 300):
            return b"", f"HTTP {status}"
        if len(payload) > MAX_BUNDLE_BYTES:
            return b"", "Remote rule pack exceeds size limit"
        return payload, ""
    return b"", "Too many redirects while downloading rule pack"


def _install_downloaded_payload(
    url: str, payload: bytes, expected_sha256: str, cache_root: Path | None,
) -> dict[str, Any]:
    """Install either a JSON rule bundle or a tar/tar.gz rule archive."""
    if not url.lower().endswith(".json"):
        return install_rules_from_tarball(payload, expected_sha256=expected_sha256, cache_root=cache_root)
    try:
        doc = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        return {"ok": False, "status": "error", "error": f"Invalid JSON bundle: {exc}"}
    files = doc.get("files") if isinstance(doc, dict) and isinstance(doc.get("files"), dict) else {}
    return install_rules_from_bundle(
        files, expected_sha256=expected_sha256,
        source=str(doc.get("source") or "opengrep-community"), cache_root=cache_root,
    )


def sync_sast_rules(
    *,
    url: str = "",
    expected_sha256: str = "",
    timeout: int = 30,
    cache_root: Path | None = None,
) -> dict[str, Any]:
    """Fetch, SHA-256 verify, and atomically cache a pinned open-source Opengrep YAML rule pack."""
    eff_url = (url or os.environ.get("REPO_GUARD_SAST_RULES_URL", "")).strip()
    eff_sha = (expected_sha256 or os.environ.get("REPO_GUARD_SAST_RULES_SHA256", "")).strip()
    status = get_sast_rules_status(cache_root)
    if not eff_url:
        return {**status, "ok": status["cached"], "status": "cached_offline" if status["cached"] else "unconfigured"}
    if err := _validate_remote_url(eff_url):
        return {**status, "ok": False, "status": "rejected", "error": err}
    if not eff_sha:
        return {**status, "ok": False, "status": "rejected", "error": "Pinned SHA-256 digest required (REPO_GUARD_SAST_RULES_SHA256)"}
    payload, dl_err = _download_rule_bytes(eff_url, timeout)
    if dl_err:
        is_size = "size limit" in dl_err
        fb_status = "rejected" if is_size else ("offline_fallback" if status["cached"] else "error")
        return {**status, "ok": (not is_size and status["cached"]), "status": fb_status, "error": dl_err}
    return _install_downloaded_payload(eff_url, payload, eff_sha, cache_root)


def get_sast_rules_status(cache_root: Path | None = None) -> dict[str, Any]:
    """Inspect offline cached Opengrep YAML rules directory and manifest metadata."""
    rdir = sast_rules_dir(cache_root)
    files = _iter_rule_files(rdir)
    manifest = security_feeds.read_json_file(rdir / "manifest.json")
    meta = manifest if isinstance(manifest, dict) else {}
    return {
        "path": str(rdir),
        "cached": bool(files),
        "count": len(files),
        "source": str(meta.get("source") or ("local" if files else "")),
        "sha256": str(meta.get("sha256") or ""),
        "updated_at": str(meta.get("updated_at") or ""),
    }


__all__ = [
    "CURATED_RULE_PACK_SOURCES",
    "MAX_BUNDLE_BYTES",
    "MAX_RULE_FILES",
    "MAX_RULE_FILE_BYTES",
    "compute_bundle_sha256",
    "get_sast_rules_status",
    "has_cached_sast_rules",
    "install_rules_from_bundle",
    "install_rules_from_tarball",
    "sast_rules_dir",
    "sync_sast_rules",
    "validate_yaml_rule_bytes",
]
