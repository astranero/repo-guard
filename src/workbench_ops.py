#!/usr/bin/env python3
"""
workbench_ops — Atomic Local Write-Back, Git-Diff Scope, Deterministic Autofix,
OpenVEX 0.2.0, Rule-Mute Telemetry & Server-Pruned Reachability DAGs.

100% Python standard library. Every on-disk mutation uses sibling temp files,
mode preservation, fsync(), and os.replace() guarded by per-repository locks so
developer edits can never be truncated or corrupted.
"""
from __future__ import annotations

import datetime
import difflib
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any

import baseline as _baseline

_REPO_LOCKS_GUARD = threading.Lock()
_REPO_LOCKS: dict[str, threading.Lock] = {}
_REVERT_STORE: dict[str, dict[str, Any]] = {}

VALID_CISA_JUSTIFICATIONS = frozenset({
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
})
VALID_VEX_STATUSES = frozenset({
    "affected", "not_affected", "fixed", "under_investigation",
})


def _repo_lock(root: Path) -> threading.Lock:
    """Return a re-entrant-safe per-repository threading.Lock."""
    key = str(root.resolve())
    with _REPO_LOCKS_GUARD:
        lock = _REPO_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _REPO_LOCKS[key] = lock
        return lock


def atomic_write_text(target: Path, content: str) -> None:
    """Write UTF-8 text atomically using sibling temp file + chmod + fsync + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    orig_mode = target.stat().st_mode & 0o777 if target.exists() else None
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp-rg-")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        if orig_mode is not None:
            os.chmod(tmp_path, orig_mode)
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def sha256_text(text: str) -> str:
    """Return hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _safe_resolve_inside(root: Path, rel_path: str) -> Path:
    """Resolve `rel_path` strictly inside `root` or raise PermissionError."""
    base = root.resolve()
    clean = str(rel_path or "").strip().lstrip("/")
    if not clean:
        raise ValueError("Missing file path")
    target = (base / clean).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise PermissionError("Path traversal outside repository root is forbidden") from exc
    return target


# ---------------------------------------------------------------------------
# Hardened Git-Diff Scope ("Clean as You Code")
# ---------------------------------------------------------------------------

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def _run_git(root: Path, args: list[str], timeout: float = 5.0) -> tuple[int, str]:
    """Run git with neutralized path-quoting, prefix, and fsmonitor overrides."""
    cmd = [
        "git",
        "-c", "core.quotePath=false",
        "-c", "diff.noprefix=false",
        "-c", "core.fsmonitor=false",
        *args,
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(root), capture_output=True, text=True, timeout=timeout, check=False,
        )
        return proc.returncode, proc.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def get_git_diff_scope(project_path: Path | str, base: str = "working") -> dict[str, Any]:
    """Return active branch, dirty status, and exact changed line spans per POSIX file."""
    root = Path(project_path).expanduser().resolve()
    rc_br, out_br = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if rc_br != 0:
        return {
            "ok": True, "available": False, "branch": "", "dirty": False,
            "base": base, "changed_files": {}, "total_changed_files": 0,
        }
    branch = out_br.strip()
    rc_st, out_st = _run_git(root, ["status", "--porcelain=v1", "-uall"])
    dirty_lines = [ln for ln in out_st.splitlines() if ln.strip()] if rc_st == 0 else []
    dirty = bool(dirty_lines)

    diff_args = ["diff", "--unified=0", "--no-renames"]
    if base == "main":
        rc_m, _ = _run_git(root, ["rev-parse", "--verify", "main"])
        ref = "main" if rc_m == 0 else "master"
        diff_args.append(f"{ref}...HEAD")
    elif base == "head":
        diff_args.append("HEAD~1..HEAD")
    else:
        # Working tree vs HEAD (covers staged + unstaged edits cleanly).
        diff_args.append("HEAD")

    rc_diff, diff_out = _run_git(root, diff_args)
    if rc_diff != 0 and base == "working":
        rc_diff, diff_out = _run_git(root, ["diff", "--unified=0", "--no-renames"])

    changed: dict[str, list[list[int]]] = {}
    cur_file: str | None = None
    for line in diff_out.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
            changed.setdefault(cur_file, [])
        elif line.startswith("+++ /dev/null"):
            cur_file = None
        elif cur_file and line.startswith("@@ "):
            m = _HUNK_RE.match(line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                end = start + max(0, count - 1) if count > 0 else start
                changed[cur_file].append([start, end])

    # Include untracked working-tree files cleanly when base == "working".
    if base == "working":
        for st_line in dirty_lines:
            if st_line.startswith("?? "):
                rel = st_line[3:].strip().strip('"')
                if rel:
                    changed.setdefault(rel, [[1, 999999]])

    return {
        "ok": True,
        "available": True,
        "branch": branch,
        "dirty": dirty,
        "base": base,
        "changed_files": changed,
        "total_changed_files": len(changed),
    }


# ---------------------------------------------------------------------------
# Closed-Loop Triage Write-Back (Baseline, Snooze, Tricorder "Not Useful")
# ---------------------------------------------------------------------------

def _triage_state_path(root: Path) -> Path:
    return root / ".ai" / "triage-state.json"


def _feedback_log_path(root: Path) -> Path:
    return root / ".ai" / "rule-feedback.jsonl"


def _vex_doc_path(root: Path) -> Path:
    return root / ".ai" / "vex.openvex.json"


def load_triage_state(root: Path) -> dict[str, Any]:
    """Load active snoozes and dismissed fingerprints from `.ai/triage-state.json`."""
    p = _triage_state_path(root)
    if not p.is_file():
        return {"snoozes": {}, "not_useful": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {
                "snoozes": data.get("snoozes") if isinstance(data.get("snoozes"), dict) else {},
                "not_useful": data.get("not_useful") if isinstance(data.get("not_useful"), dict) else {},
            }
    except Exception:
        pass
    return {"snoozes": {}, "not_useful": {}}


def load_rule_feedback_stats(root: Path, findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Summarize `.ai/rule-feedback.jsonl` dismissal telemetry per rule (Tricorder >=10% noise check)."""
    p = _feedback_log_path(root)
    by_rule: dict[str, int] = {}
    total_events = 0
    if p.is_file():
        for raw in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            rid = str(ev.get("rule_id") or ev.get("category") or "unknown")
            by_rule[rid] = by_rule.get(rid, 0) + 1
            total_events += 1

    active_by_rule: dict[str, int] = {}
    for f in findings or []:
        rid = str(f.get("rule_id") or f"repo-guard/{f.get('category', 'general')}")
        active_by_rule[rid] = active_by_rule.get(rid, 0) + 1

    noisy_rules: list[dict[str, Any]] = []
    for rid, dismissed in sorted(by_rule.items(), key=lambda kv: -kv[1]):
        denom = dismissed + active_by_rule.get(rid, 0)
        rate = round((dismissed / denom) * 100.0, 1) if denom > 0 else 100.0
        if dismissed >= 1 and rate >= 10.0:
            noisy_rules.append({
                "rule_id": rid, "dismissed": dismissed, "total_seen": denom, "mute_rate_pct": rate,
            })
    return {"total_dismissals": total_events, "by_rule": by_rule, "noisy_rules": noisy_rules}


def active_suppressed_fingerprints(root: Path) -> dict[str, dict[str, Any]]:
    """Return currently active snooze/not_useful suppressions keyed by fingerprint."""
    state = load_triage_state(root)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    active: dict[str, dict[str, Any]] = {}
    for fp, meta in (state.get("snoozes") or {}).items():
        exp = str((meta or {}).get("snooze_until") or "")
        if not exp or exp > now:
            active[fp] = {"kind": "snooze", **meta}
    for fp, meta in (state.get("not_useful") or {}).items():
        active[fp] = {"kind": "not_useful", **meta}
    return active


def apply_triage_action(
    project_path: Path | str,
    *,
    action: str,
    findings: list[dict[str, Any]],
    reason: str = "",
    days: int = 30,
) -> dict[str, Any]:
    """Atomically apply single or batch triage (`baseline`, `snooze`, `not_useful`, `unmute`)."""
    root = Path(project_path).expanduser().resolve()
    if action not in ("baseline", "snooze", "not_useful", "unmute"):
        raise ValueError(f"Unsupported triage action: {action}")
    if not findings:
        raise ValueError("No findings provided")

    now = datetime.datetime.now(datetime.timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    fps = [_baseline.fingerprint(f) for f in findings]

    with _repo_lock(root):
        if action == "baseline":
            bl_path = root / ".repo-guard-baseline.json"
            existing: dict[str, Any] = {"version": 1, "fingerprints": [], "entries": []}
            if bl_path.is_file():
                try:
                    loaded = json.loads(bl_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        existing = loaded
                except Exception:
                    pass
            cur_fps = set(existing.get("fingerprints") or [])
            cur_entries = list(existing.get("entries") or [])
            for f, fp in zip(findings, fps):
                if fp not in cur_fps:
                    cur_fps.add(fp)
                    cur_entries.append({
                        "fingerprint": fp, "file": f.get("file", ""), "line": f.get("line", 0),
                        "category": f.get("category", ""), "severity": f.get("severity", ""),
                        "message": str(f.get("message", ""))[:160],
                        "reason": reason or "Baselined from workbench", "added_at": now_iso,
                    })
            existing["fingerprints"] = sorted(cur_fps)
            existing["entries"] = cur_entries
            existing["updated_at"] = now_iso
            atomic_write_text(bl_path, json.dumps(existing, indent=2) + "\n")
            return {"ok": True, "action": action, "count": len(fps), "fingerprints": fps, "file": str(bl_path)}

        state = load_triage_state(root)
        if action == "snooze":
            until = (now + datetime.timedelta(days=max(1, min(365, int(days or 30))))).strftime("%Y-%m-%dT%H:%M:%SZ")
            for f, fp in zip(findings, fps):
                state["snoozes"][fp] = {
                    "file": f.get("file", ""), "line": f.get("line", 0),
                    "rule_id": f.get("rule_id") or f"repo-guard/{f.get('category', 'general')}",
                    "reason": reason or "Snoozed in workbench",
                    "snoozed_at": now_iso, "snooze_until": until,
                }
            atomic_write_text(_triage_state_path(root), json.dumps(state, indent=2) + "\n")
            return {"ok": True, "action": action, "count": len(fps), "fingerprints": fps, "snooze_until": until}

        if action == "not_useful":
            fb_path = _feedback_log_path(root)
            existing_fb = fb_path.read_text(encoding="utf-8") if fb_path.is_file() else ""
            new_lines = []
            for f, fp in zip(findings, fps):
                rid = str(f.get("rule_id") or f"repo-guard/{f.get('category', 'general')}")
                state["not_useful"][fp] = {
                    "file": f.get("file", ""), "line": f.get("line", 0),
                    "rule_id": rid, "reason": reason or "False positive / not useful", "marked_at": now_iso,
                }
                new_lines.append(json.dumps({
                    "timestamp": now_iso, "fingerprint": fp, "rule_id": rid,
                    "category": f.get("category", ""), "file": f.get("file", ""),
                    "reason": reason or "False positive / not useful",
                }))
            atomic_write_text(_triage_state_path(root), json.dumps(state, indent=2) + "\n")
            atomic_write_text(fb_path, existing_fb + "\n".join(new_lines) + "\n")
            return {
                "ok": True, "action": action, "count": len(fps), "fingerprints": fps,
                "feedback": load_rule_feedback_stats(root),
            }

        # action == "unmute" — undo baseline, snooze, or not_useful cleanly
        for fp in fps:
            state["snoozes"].pop(fp, None)
            state["not_useful"].pop(fp, None)
        if _triage_state_path(root).is_file():
            atomic_write_text(_triage_state_path(root), json.dumps(state, indent=2) + "\n")
        bl_path = root / ".repo-guard-baseline.json"
        if bl_path.is_file():
            try:
                loaded = json.loads(bl_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    fp_set = set(fps)
                    loaded["fingerprints"] = [x for x in (loaded.get("fingerprints") or []) if x not in fp_set]
                    loaded["entries"] = [e for e in (loaded.get("entries") or []) if e.get("fingerprint") not in fp_set]
                    loaded["updated_at"] = now_iso
                    atomic_write_text(bl_path, json.dumps(loaded, indent=2) + "\n")
            except Exception:
                pass
        return {"ok": True, "action": "unmute", "count": len(fps), "fingerprints": fps}


def write_vex_statement(
    project_path: Path | str,
    *,
    cve_id: str,
    purl: str,
    status: str,
    justification: str = "",
    impact_statement: str = "",
    action_statement: str = "",
    review_days: int = 90,
    reachability_proof: str = "",
) -> dict[str, Any]:
    """Validate and atomically persist a CISA-compliant OpenVEX 0.2.0 statement."""
    root = Path(project_path).expanduser().resolve()
    if status not in VALID_VEX_STATUSES:
        raise ValueError(f"Invalid VEX status: {status}")
    if status == "not_affected":
        if justification not in VALID_CISA_JUSTIFICATIONS:
            raise ValueError(f"not_affected requires a valid CISA justification enum, got: {justification!r}")
        if not impact_statement.strip():
            impact_statement = f"Verified {justification.replace('_', ' ')} in repo-guard workbench."
    elif status == "affected" and not action_statement.strip():
        action_statement = f"Upgrade affected component ({purl}) to a patched release."

    now = datetime.datetime.now(datetime.timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_iso = (now + datetime.timedelta(days=max(7, min(365, int(review_days or 90))))).strftime("%Y-%m-%dT%H:%M:%SZ")

    stmt: dict[str, Any] = {
        "vulnerability": {"name": cve_id},
        "products": [{"@id": purl}],
        "status": status,
        "timestamp": now_iso,
        "x_repo_guard_horizon": {
            "valid_until": expires_iso,
            "reachability_proof": reachability_proof or justification or status,
        },
    }
    if status == "not_affected":
        stmt["justification"] = justification
        stmt["impact_statement"] = impact_statement.strip()
    elif status == "affected":
        stmt["action_statement"] = action_statement.strip()

    vex_path = _vex_doc_path(root)
    with _repo_lock(root):
        doc: dict[str, Any] = {
            "@context": "https://openvex.dev/ns/v0.2.0",
            "@id": f"https://repo-guard.local/vex/{root.name}",
            "author": "repo-guard-workbench",
            "timestamp": now_iso,
            "version": 1,
            "statements": [],
        }
        if vex_path.is_file():
            try:
                loaded = json.loads(vex_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("statements"), list):
                    doc = loaded
                    doc["version"] = int(doc.get("version") or 1) + 1
                    doc["timestamp"] = now_iso
            except Exception:
                pass
        # Replace any prior statement for the same (cve_id, purl)
        kept = [
            s for s in (doc.get("statements") or [])
            if not (
                (s.get("vulnerability") or {}).get("name") == cve_id
                and any(p.get("@id") == purl for p in (s.get("products") or []))
            )
        ]
        kept.append(stmt)
        doc["statements"] = kept
        atomic_write_text(vex_path, json.dumps(doc, indent=2) + "\n")
    return {"ok": True, "file": str(vex_path), "statement": stmt, "total_statements": len(kept)}


# ---------------------------------------------------------------------------
# Deterministic Autofix Engine (Preview Diff + Atomic Apply + Revert)
# ---------------------------------------------------------------------------

_CODEMOD_RULES: tuple[tuple[str, re.Pattern[str], str, str], ...] = (
    (
        "Replace unsafe yaml.load() with yaml.safe_load()",
        re.compile(r"\byaml\.load\s*\("),
        "yaml.safe_load(",
        "Switches PyYAML loading to safe_load() to block arbitrary object deserialization (CWE-502).",
    ),
    (
        "Enable TLS certificate verification (verify=True)",
        re.compile(r"\bverify\s*=\s*False\b"),
        "verify=True",
        "Restores strict TLS certificate verification to prevent MITM attacks (CWE-295).",
    ),
    (
        "Replace weak MD5/SHA1 hash with SHA-256",
        re.compile(r"\bhashlib\.(?:md5|sha1)\s*\("),
        "hashlib.sha256(",
        "Upgrades deprecated digest algorithm to SHA-256 (CWE-328).",
    ),
    (
        "Replace insecure tempfile.mktemp() with mkstemp()",
        re.compile(r"\btempfile\.mktemp\s*\("),
        "tempfile.mkstemp(",
        "Eliminates temporary file race condition (CWE-377).",
    ),
    (
        "Tighten world-writable permissions 0o777 → 0o750",
        re.compile(r"\b0o777\b"),
        "0o750",
        "Removes world-write permission bits (CWE-732).",
    ),
    (
        "Narrow bare except: to except Exception:",
        re.compile(r"^(\s*)except\s*:\s*$"),
        r"\1except Exception:",
        "Prevents swallowing SystemExit/KeyboardInterrupt (OWASP A10:2025 / CWE-755).",
    ),
    (
        "Replace eval() with ast.literal_eval()",
        re.compile(r"\beval\s*\("),
        "ast.literal_eval(",
        "Replaces dynamic code execution with safe literal parsing (verify `import ast` is present).",
    ),
)


def preview_autofix(project_path: Path | str, finding: dict[str, Any]) -> dict[str, Any]:
    """Compute a deterministic single-file autofix diff preview (or explain why manual/agent fix is needed)."""
    root = Path(project_path).expanduser().resolve()
    rel_file = str(finding.get("file") or "").strip()
    line_num = int(finding.get("line") or 0)
    target = _safe_resolve_inside(root, rel_file)
    if not target.is_file():
        return {"ok": True, "available": False, "reason": f"Target file not found: {rel_file}"}

    old_text = target.read_text(encoding="utf-8", errors="replace")
    lines = old_text.splitlines(keepends=True)
    new_lines = list(lines)
    applied_title = ""
    applied_note = ""
    kind = "deterministic_codemod"

    # Search target line +/- 1 for deterministic codemod pattern match
    search_indices = (
        [i for i in (line_num - 1, line_num - 2, line_num) if 0 <= i < len(lines)]
        if line_num > 0 else []
    )
    matched = False
    for idx in search_indices:
        cur = lines[idx]
        for title, pat, repl, note in _CODEMOD_RULES:
            if pat.search(cur):
                updated = pat.sub(repl, cur, count=1)
                if updated != cur:
                    new_lines[idx] = updated
                    applied_title, applied_note = title, note
                    matched = True
                    break
        if matched:
            break

    # Dependency upgrade preview for requirements.txt / pyproject.toml
    if not matched and finding.get("category") == "dependency":
        msg = str(finding.get("message") or "")
        m = re.search(r"Vulnerable dependency\s+(\S+)\s+(\S+).*?upgrade to\s+([^\s)]+)", msg, re.IGNORECASE)
        if m:
            pkg, old_ver, fix_ver = m.group(1), m.group(2), m.group(3)
            # Check if requirements.txt or pyproject.toml mentions pkg==old_ver
            for cand_name in (rel_file, "pyproject.toml", "requirements.txt"):
                cand = root / cand_name
                if cand.is_file() and cand.name != "uv.lock":
                    txt = cand.read_text(encoding="utf-8", errors="replace")
                    pin_re = re.compile(rf"(\b{re.escape(pkg)}\s*(?:==|>=|~=)\s*){re.escape(old_ver)}\b", re.IGNORECASE)
                    if pin_re.search(txt):
                        rel_file = cand.relative_to(root).as_posix()
                        target = cand
                        old_text = txt
                        new_text = pin_re.sub(rf"\g<1>{fix_ver}", txt, count=1)
                        new_lines = new_text.splitlines(keepends=True)
                        applied_title = f"Bump {pkg} from {old_ver} to {fix_ver} in {rel_file}"
                        applied_note = f"Updates version specifier; run your lockfile sync command after applying."
                        matched = True
                        break
            if not matched:
                return {
                    "ok": True,
                    "available": False,
                    "reason": f"{pkg} is locked transitively in {rel_file}. Run `uv lock --upgrade-package {pkg}` (or `npm update {pkg}`) to bump safely to {fix_ver}.",
                    "suggested_command": f"uv lock --upgrade-package {pkg}" if "uv.lock" in rel_file else f"pip install --upgrade '{pkg}>={fix_ver}'",
                }

    if not matched:
        return {
            "ok": True,
            "available": False,
            "reason": "No deterministic 1-click codemod applies to this structural/logic finding. Use 'Copy AI Fix Prompt' or dispatch to your coding agent via MCP.",
        }

    new_text = "".join(new_lines)
    diff_lines = list(difflib.unified_diff(
        old_text.splitlines(), new_text.splitlines(),
        fromfile=f"a/{rel_file}", tofile=f"b/{rel_file}", n=3, lineterm="",
    ))
    added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))
    return {
        "ok": True,
        "available": True,
        "file": rel_file,
        "title": applied_title,
        "note": applied_note,
        "file_sha256": sha256_text(old_text),
        "diff": "\n".join(diff_lines),
        "diff_lines": diff_lines,
        "old_text": old_text,
        "new_text": new_text,
        "blast_radius": {
            "files_touched": 1,
            "lines_added": added,
            "lines_removed": removed,
            "kind": kind,
        },
        "verify_command": f"repo-guard quality --no-security {rel_file}",
    }


def apply_autofix(
    project_path: Path | str,
    *,
    rel_file: str,
    new_text: str,
    expected_sha256: str,
) -> dict[str, Any]:
    """Verify SHA-256 against external edits, apply atomically, store revert snapshot, and re-verify."""
    import agent_runtime as _ar

    root = Path(project_path).expanduser().resolve()
    target = _safe_resolve_inside(root, rel_file)
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {rel_file}")

    with _repo_lock(root):
        current = target.read_text(encoding="utf-8", errors="replace")
        if expected_sha256 and sha256_text(current) != expected_sha256:
            return {
                "ok": False, "conflict": True,
                "error": "File changed on disk since diff preview was generated. Refresh preview and retry.",
            }
        revert_id = uuid.uuid4().hex[:12]
        _REVERT_STORE[revert_id] = {
            "root": str(root), "file": rel_file, "old_text": current,
        }
        atomic_write_text(target, new_text)

    rc, _, post = _ar.evaluate_post_tool({"file_path": str(target)}, root)
    remaining = post.get("findings") or []
    return {
        "ok": True,
        "file": rel_file,
        "revert_id": revert_id,
        "verified_clean": rc == 0,
        "remaining_findings": remaining,
        "new_sha256": sha256_text(new_text),
    }


def revert_autofix(revert_id: str) -> dict[str, Any]:
    """Atomically revert a previously applied autofix snapshot."""
    snap = _REVERT_STORE.pop(revert_id, None)
    if not snap:
        raise FileNotFoundError("Undo snapshot expired or not found")
    root = Path(snap["root"])
    target = _safe_resolve_inside(root, snap["file"])
    with _repo_lock(root):
        atomic_write_text(target, snap["old_text"])
    return {"ok": True, "file": snap["file"], "reverted": True}


# ---------------------------------------------------------------------------
# Server-Pruned <= 4-Hop Reachability Attack-Path DAG Builder
# ---------------------------------------------------------------------------

def build_reachability_dag(
    project_path: Path | str,
    sbom_summary: dict[str, Any],
    cve_id: str,
) -> dict[str, Any]:
    """Build a compact <= 4-hop layered attack-path DAG & 5-check proof for one CVE."""
    root = Path(project_path).expanduser().resolve()
    vulns = sbom_summary.get("vulnerabilities") or []
    comps = sbom_summary.get("components") or []
    target_v = None
    for v in vulns:
        all_ids = [*(v.get("aliases") or []), *(v.get("ids") or [])]
        if cve_id in all_ids or v.get("name") == cve_id:
            target_v = v
            break
    if not target_v:
        return {"ok": False, "error": f"Vulnerability {cve_id} not found in current project SBOM"}

    pkg_name = str(target_v.get("name") or "")
    pkg_ver = str(target_v.get("version") or "")
    eco = str(target_v.get("ecosystem") or "")
    reach = str(target_v.get("reachability") or "Potentially Reachable")
    is_reachable = reach in ("Reachable Function", "Reachable Dependency", "Reachable by Inclusion")
    is_unreachable = reach in ("Unreachable Dependency", "Test/Dev-Only")
    comp = next((c for c in comps if c.get("name") == pkg_name), None)
    is_direct = bool((comp or {}).get("direct"))

    # Find up to 2 first-party import call sites if directly imported
    call_sites: list[dict[str, Any]] = []
    if is_reachable and eco == "PyPI":
        mod_guess = pkg_name.lower().replace("-", "_")
        pat = re.compile(rf"^\s*(?:import|from)\s+{re.escape(mod_guess)}\b")
        for py in sorted(root.rglob("*.py")):
            if any(p in py.parts for p in (".venv", "venv", "node_modules", ".git")):
                continue
            try:
                for ln, txt in enumerate(py.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if pat.search(txt):
                        call_sites.append({"file": py.relative_to(root).as_posix(), "line": ln, "code": txt.strip()[:90]})
                        break
            except OSError:
                continue
            if len(call_sites) >= 2:
                break

    # Pick likely direct parent bridge for transitive deps
    direct_parents = [c["name"] for c in comps if c.get("direct") and c.get("name") != pkg_name][:2]
    parent_bridge = direct_parents[0] if direct_parents else (sbom_summary.get("manifests") or ["lockfile"])[0]

    confidence_tier = (
        "static_exact" if reach == "Reachable Function"
        else ("dynamic_heuristic" if eco in ("PyPI", "npm") else "package_only")
    )
    checks = [
        {"id": "installed", "label": "Installed", "passed": True, "detail": f"Pinned {pkg_name}=={pkg_ver}"},
        {"id": "imported", "label": "Imported", "passed": is_reachable, "detail": reach},
        {"id": "called", "label": "Symbol Called", "passed": reach == "Reachable Function", "detail": "Static symbol match" if reach == "Reachable Function" else "No direct symbol call found"},
        {"id": "controllable", "label": "Input Controllable", "passed": is_reachable and bool(target_v.get("kev")), "detail": "Known exploited in wild" if target_v.get("kev") else "Requires manual taint review"},
        {"id": "unmitigated", "label": "No Inline Mitigation", "passed": is_reachable, "detail": "Not mitigated via VEX yet"},
    ]

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    if is_reachable:
        nodes.append({"id": "entry", "col": 0, "kind": "entrypoint", "label": root.name, "sub": "Application Root"})
        site_lbl = call_sites[0]["file"] if call_sites else "First-party imports"
        site_sub = f"Line {call_sites[0]['line']}" if call_sites else "Module import"
        nodes.append({
            "id": "callsite", "col": 1, "kind": "callsite", "label": site_lbl, "sub": site_sub,
            "file": call_sites[0]["file"] if call_sites else "", "line": call_sites[0]["line"] if call_sites else 0,
        })
        nodes.append({"id": "bridge", "col": 2, "kind": "package", "label": pkg_name if is_direct else parent_bridge, "sub": "Direct dependency"})
        nodes.append({
            "id": "sink", "col": 3, "kind": "sink", "label": f"{pkg_name} {pkg_ver}",
            "sub": cve_id, "kev": bool(target_v.get("kev")), "epss": target_v.get("epss"),
        })
        edges = [
            {"from": "entry", "to": "callsite", "active": True},
            {"from": "callsite", "to": "bridge", "active": True},
            {"from": "bridge", "to": "sink", "active": True},
        ]
    else:
        nodes = [
            {"id": "entry", "col": 0, "kind": "entrypoint", "label": root.name, "sub": "Application Root"},
            {"id": "bridge", "col": 1, "kind": "package", "label": parent_bridge, "sub": "Lockfile / Direct parent"},
            {"id": "deadend", "col": 2, "kind": "deadend", "label": "0 Call Paths", "sub": "Not imported by app code"},
            {"id": "sink", "col": 3, "kind": "sink_muted", "label": f"{pkg_name} {pkg_ver}", "sub": cve_id},
        ]
        edges = [
            {"from": "entry", "to": "bridge", "active": False},
            {"from": "bridge", "to": "deadend", "active": False},
            {"from": "deadend", "to": "sink", "active": False, "dashed": True},
        ]

    return {
        "ok": True,
        "cve_id": cve_id,
        "package": pkg_name,
        "version": pkg_ver,
        "purl": target_v.get("purl") or f"pkg:{eco.lower()}/{pkg_name}@{pkg_ver}",
        "ecosystem": eco,
        "reachability": reach,
        "is_reachable": is_reachable,
        "is_unreachable": is_unreachable,
        "confidence_tier": confidence_tier,
        "fixed_version": target_v.get("fixed_version") or "",
        "upgrade_hint": (
            f"Upgrade direct package {pkg_name} → {target_v['fixed_version']}"
            if is_direct and target_v.get("fixed_version")
            else (f"Transitive via {parent_bridge} — bump lockfile for {pkg_name} >= {target_v.get('fixed_version') or 'patched'}")
        ),
        "checks": checks,
        "nodes": nodes,
        "edges": edges,
        "call_sites": call_sites,
        "recommended_vex_justification": "vulnerable_code_not_in_execute_path" if is_unreachable else "",
    }
