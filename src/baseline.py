#!/usr/bin/env python3
"""
baseline — suppress a project's existing findings so CI gates on NEW debt only.

Implements SPEC §4. Research is unambiguous that this is mandatory: fitness
functions that surface the whole historical backlog cause alert fatigue, and
teams respond by disabling the gate entirely. So: record the current state once,
then fail only on regressions.

Fingerprints are `category|file|message` (line numbers excluded, since code
moves). The message IS included verbatim — so if a finding worsens
("complexity 13" → "complexity 30") the fingerprint changes and it correctly
resurfaces rather than staying silently suppressed.
"""
import hashlib
import json
from pathlib import Path

import state_paths

BASELINE_REL = Path(state_paths.STATE_DIR) / "quality-baseline.json"
VERSION = 1


def fingerprint(finding) -> str:
    """Stable id for a finding. Accepts a dict or an object with attributes."""
    if isinstance(finding, dict):
        cat = finding.get("category", "")
        fil = finding.get("file", "")
        msg = finding.get("message", "")
    else:
        cat = getattr(finding, "category", "")
        fil = getattr(finding, "file", "")
        msg = getattr(finding, "message", "")
    return hashlib.sha256(f"{cat}|{fil}|{msg}".encode("utf-8")).hexdigest()[:16]


def path_for(root) -> Path:
    return state_paths.state_path(root, "quality-baseline.json")


def load(root) -> set:
    """Suppressed fingerprints, or an empty set when no baseline exists."""
    p = state_paths.resolve_read_path(root, "quality-baseline.json")
    if not p.exists():
        return set()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return set()
    if not isinstance(data, dict):
        return set()
    fps = data.get("fingerprints")
    return set(fps) if isinstance(fps, list) else set()


def write(root, findings) -> Path:
    """Record `findings` as the accepted baseline. Returns the file path."""
    p = path_for(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "version": VERSION,
        "count": len({fingerprint(f) for f in findings}),
        "fingerprints": sorted({fingerprint(f) for f in findings}),
    }, indent=2), encoding="utf-8")
    return p


def apply(findings, suppressed: set) -> list:
    """Drop findings whose fingerprint is baselined (i.e. keep only NEW ones)."""
    if not suppressed:
        return list(findings)
    return [f for f in findings if fingerprint(f) not in suppressed]
