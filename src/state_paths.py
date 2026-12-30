#!/usr/bin/env python3
"""
state_paths — Unified `.repo-guard/` state path resolver with transparent `.ai/` read fallback.

Separates repo-guard machine state (`config.json`, baselines, `mcp-lock.json`,
`vex.openvex.json`, triage state, rule feedback, metrics history, taste profile)
from LLM-discovered context files (`AGENTS.md`, `CLAUDE.md`, `.agents/`).
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path
from typing import Any

STATE_DIR = ".repo-guard"
LEGACY_DIR = ".ai"

# Ordered `(canonical_parts, legacy_parts)` for all known repo-guard state files.
KNOWN_STATE_FILES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("config.json",), ("config.json",)),
    (("quality-baseline.json",), ("quality-baseline.json",)),
    (("security-baseline.json",), ("security-baseline.json",)),
    ((".semgrep-update",), (".semgrep-update",)),
    (("mcp-lock.json",), ("mcp-lock.json",)),
    (("metrics-history.jsonl",), ("metrics-history.jsonl",)),
    (("triage-state.json",), ("triage-state.json",)),
    (("rule-feedback.jsonl",), ("rule-feedback.jsonl",)),
    (("vex.openvex.json",), ("vex.openvex.json",)),
    (("taste.md",), ("taste.md",)),
    (("taste.json",), ("taste.json",)),
    (("feedback-log.json",), ("memory", "feedback-log.json")),
    (("feedback-log.json",), ("feedback-log.json",)),
)

_SESSION_DATE_RE = re.compile(r"^###\s+20\d\d-", re.MULTILINE)
_AGENT_OS_MARKERS: tuple[tuple[str, ...], ...] = (
    ("principles", "constitution.md"),
    ("policies", "role-permissions.yaml"),
)


def configure_utf8_stdio() -> None:
    """Safely reconfigure stdout/stderr to UTF-8 with replacement on legacy locales (e.g. cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except (AttributeError, OSError, ValueError):
                continue


def is_agent_os_governance_dir(root: Path | str) -> bool:
    """Return True when `<root>/.ai/` is a canonical Agent OS governance tree."""
    return all(legacy_path(root, *parts).is_file() for parts in _AGENT_OS_MARKERS)


def has_legacy_state_files(root: Path | str) -> bool:
    """Return True when any known repo-guard state file or legacy boilerplate exists under `.ai/`."""
    ai_dir = legacy_path(root)
    if not ai_dir.is_dir():
        return False
    if any(legacy_path(root, *leg_parts).is_file() for _, leg_parts in KNOWN_STATE_FILES):
        return True
    return bool(has_legacy_boilerplate(root))


def state_path(root: Path | str, *parts: str) -> Path:
    """Return canonical write path under `<root>/.repo-guard/...`."""
    base = Path(root) / STATE_DIR
    return base.joinpath(*parts) if parts else base


def legacy_path(root: Path | str, *parts: str) -> Path:
    """Return legacy path under `<root>/.ai/...`."""
    base = Path(root) / LEGACY_DIR
    return base.joinpath(*parts) if parts else base


def resolve_read_path(
    root: Path | str,
    *parts: str,
    legacy_parts: tuple[str, ...] | None = None,
) -> Path:
    """Return `.repo-guard/...` if present, else `.ai/...` if present, else canonical path."""
    primary = state_path(root, *parts)
    if primary.exists():
        return primary
    legacy = legacy_path(root, *(legacy_parts or parts))
    if legacy.exists():
        return legacy
    return primary


_BOILERPLATE_CHECKS = {
    "INDEX.md": lambda t: "# AI Index — " in t and "LLM agents: read this first." in t,
    "agents/coder.md": lambda t: "# Agent: Coder" in t and "Read .ai/INDEX.md first" in t,
    "context/project.md": lambda t: "# Project Context" in t and "TODO: describe the project" in t,
    "memory/session-log.md": lambda t: (
        "# Session Log" in t and "### YYYY-MM-DD — Title" in t and not _SESSION_DATE_RE.search(t)
    ),
    "rules/conventions.md": lambda t: (
        (t.startswith("# Coding Conventions (") and "One primary export per file" in t)
        or (
            t.startswith("# Coding Conventions — ")
            and "These conventions are learned from the codebase, not hand-written." in t
        )
    ),
    "skills/project-skills.md": lambda t: (
        t.startswith("# Project Skills — ") and "Auto-generated from convention analysis of " in t
    ),
}


def is_legacy_boilerplate_file(rel_under_ai: str, text: str) -> bool:
    """Return True if a file under `.ai/` matches untouched repo-guard boilerplate."""
    rel = rel_under_ai.replace("\\", "/").lstrip("/")
    checker = _BOILERPLATE_CHECKS.get(rel)
    return bool(checker and checker(text))


def has_legacy_boilerplate(root: Path | str) -> list[str]:
    """Return sorted POSIX paths of untouched repo-guard `.ai/` boilerplate files."""
    ai_dir = legacy_path(root)
    if not ai_dir.is_dir():
        return []
    hits: list[str] = []
    for child in sorted(ai_dir.rglob("*")):
        if not child.is_file():
            continue
        rel_sub = child.relative_to(ai_dir).as_posix()
        try:
            text = child.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if is_legacy_boilerplate_file(rel_sub, text):
            hits.append(f"{LEGACY_DIR}/{rel_sub}")
    return hits


def _plan_state_moves(
    root_path: Path, dry_run: bool,
) -> tuple[list[dict[str, str]], list[dict[str, str]], set[Path]]:
    """Move or plan migration of known state files from `.ai/` to `.repo-guard/`."""
    migrated: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []
    handled_src: set[Path] = set()
    claimed_dst: set[Path] = set()

    for canon_parts, leg_parts in KNOWN_STATE_FILES:
        src = legacy_path(root_path, *leg_parts)
        if not src.is_file() or src in handled_src:
            continue
        dst = state_path(root_path, *canon_parts)
        entry = {
            "from": src.relative_to(root_path).as_posix(),
            "to": dst.relative_to(root_path).as_posix(),
        }
        if dst.exists() or dst in claimed_dst:
            skipped.append(entry)
            handled_src.add(src)
            continue
        migrated.append(entry)
        handled_src.add(src)
        claimed_dst.add(dst)
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    return migrated, skipped, handled_src


def _prune_empty_ai_dirs(ai_dir: Path) -> bool:
    """Remove empty subdirectories under `ai_dir`, and `ai_dir` itself if empty."""
    if not ai_dir.is_dir():
        return False
    for sub in sorted((p for p in ai_dir.rglob("*") if p.is_dir()), reverse=True):
        try:
            if not any(sub.iterdir()):
                sub.rmdir()
        except OSError:
            continue
    try:
        if not any(ai_dir.iterdir()):
            ai_dir.rmdir()
            return True
    except OSError:
        return False
    return False


def _classify_remaining_ai_files(
    ai_dir: Path,
    handled_src: set[Path],
    remove_boilerplate: bool,
    dry_run: bool,
) -> tuple[list[str], list[str], list[str]]:
    """Partition non-state `.ai/` files into `(boilerplate, removed, custom_kept)`."""
    boilerplate: list[str] = []
    removed: list[str] = []
    custom_kept: list[str] = []
    for child in sorted(ai_dir.rglob("*")):
        if not child.is_file() or child in handled_src:
            continue
        rel_sub = child.relative_to(ai_dir).as_posix()
        rel_full = f"{LEGACY_DIR}/{rel_sub}"
        try:
            text = child.read_text(encoding="utf-8", errors="replace")
        except OSError:
            custom_kept.append(rel_full)
            continue
        if not is_legacy_boilerplate_file(rel_sub, text):
            custom_kept.append(rel_full)
            continue
        boilerplate.append(rel_full)
        if remove_boilerplate:
            removed.append(rel_full)
            if not dry_run:
                child.unlink(missing_ok=True)
    return boilerplate, removed, custom_kept


def migrate_legacy_state(
    root: Path | str,
    *,
    remove_boilerplate: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Migrate `.ai/` machine state to `.repo-guard/` and optionally prune untouched boilerplate."""
    root_path = Path(root).resolve()
    ai_dir = legacy_path(root_path)
    if not ai_dir.is_dir():
        return {
            "root": str(root_path), "ai_dir_present": False, "dry_run": dry_run,
            "agent_os_governance": False, "agent_os_files_preserved": 0,
            "migrated": [], "skipped_existing": [], "boilerplate_detected": [],
            "removed_boilerplate": [], "custom_files_kept": [], "ai_dir_removed": False,
        }

    agent_os_gov = is_agent_os_governance_dir(root_path)
    migrated, skipped, handled_src = _plan_state_moves(root_path, dry_run)
    boilerplate, removed, custom_kept = _classify_remaining_ai_files(
        ai_dir, handled_src, remove_boilerplate, dry_run,
    )
    if agent_os_gov:
        agent_os_preserved = len(custom_kept)
        custom_kept = []
        ai_dir_removed = False
    else:
        agent_os_preserved = 0
        ai_dir_removed = False if dry_run else _prune_empty_ai_dirs(ai_dir)
    return {
        "root": str(root_path),
        "ai_dir_present": True,
        "dry_run": dry_run,
        "agent_os_governance": agent_os_gov,
        "agent_os_files_preserved": agent_os_preserved,
        "migrated": migrated,
        "skipped_existing": skipped,
        "boilerplate_detected": boilerplate,
        "removed_boilerplate": removed,
        "custom_files_kept": custom_kept,
        "ai_dir_removed": ai_dir_removed,
    }
