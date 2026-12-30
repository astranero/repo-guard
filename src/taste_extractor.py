#!/usr/bin/env python3
"""
taste_extractor — Convention extraction CLI facade.

Re-exports all public models, extractors, and formatters from `taste_render`,
`taste_python`, and `taste_universal` for 100% backwards compatibility while
providing the unified `taste` / `scan` CLI.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import gitignore_filter
import state_paths
from taste_python import HAS_LIBCST, PythonConventionExtractor, PythonFileVisitor
from taste_render import (
    Convention,
    TasteProfile,
    _display_path,
    _symlink_points_to_agents,
    _write_output_file,
    format_agents_md,
    format_claude_md,
    format_conventions_md,
    format_cursorrules,
    format_skills,
    format_taste_md,
)
from taste_universal import UniversalConventionExtractor

__all__ = [
    "Convention",
    "HAS_LIBCST",
    "PythonConventionExtractor",
    "PythonFileVisitor",
    "TasteProfile",
    "UniversalConventionExtractor",
    "_display_path",
    "_symlink_points_to_agents",
    "_write_output_file",
    "format_agents_md",
    "format_claude_md",
    "format_conventions_md",
    "format_cursorrules",
    "format_skills",
    "format_taste_md",
    "main",
]

_DETECT_EXCLUDE = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox",
    ".mypy_cache", ".pytest_cache", "egg-info",
}

_ROOT_FORMATS = {
    "agents": (format_agents_md, "AGENTS.md"),
    "claude": (format_claude_md, "CLAUDE.md"),
    "cursor": (format_cursorrules, ".cursorrules"),
}
_STATE_FORMATS = {
    "taste": (format_taste_md, "taste.md"),
    "skills": (format_skills, "skills/project-skills.md"),
    "conventions": (format_conventions_md, "rules/conventions.md"),
}
_ALL_MODE_NAMES = ("agents", "claude", "taste", "skills", "conventions")


def _build_parser() -> argparse.ArgumentParser:
    """Create the argument parser supporting flags before or after positional path."""
    parser = argparse.ArgumentParser(
        description="Extract coding conventions as a portable taste profile"
    )
    parser.add_argument("path", nargs="?", default=None, help="Path to codebase (default: .)")
    parser.add_argument("command", nargs="?", default=None, choices=["extract", "scan"])
    parser.add_argument("--dir", dest="dir_path", default=None, help="Project directory alias")
    parser.add_argument(
        "--format",
        choices=["taste", "claude", "cursor", "agents", "skills", "conventions", "all", "json"],
        default="taste",
        help="Output format (default: taste -> .repo-guard/taste.md)",
    )
    parser.add_argument("--output", "-o", default=None, help="Output directory (default: <path>/.repo-guard/)")
    parser.add_argument(
        "--feedback", "-f", default=None,
        help="Record feedback: accept or reject a convention pattern",
    )
    return parser


def _resolve_target_and_command(args: argparse.Namespace) -> tuple[str, str]:
    """Resolve `(path_str, command)` handling both `taste scan <dir>` and `taste <dir> scan`."""
    raw_path = args.dir_path or args.path
    command = args.command or "extract"
    if raw_path in ("scan", "extract") and args.dir_path is None:
        command = raw_path
        raw_path = "."
    return raw_path or ".", command


def _detect_language(root: Path) -> str:
    """Detect dominant repository language while respecting `.gitignore`."""
    candidates = (
        ("python", {".py"}),
        ("typescript", {".ts", ".tsx"}),
        ("rust", {".rs"}),
        ("go", {".go"}),
    )
    for lang, exts in candidates:
        found = gitignore_filter.walk_files(
            root, extensions=exts, exclude_dirs=_DETECT_EXCLUDE, respect_gitignore=True,
        )
        if found:
            return lang
    return "python"


def _load_and_append_feedback(root: Path, feedback_arg: str) -> list[dict[str, Any]]:
    """Persist a new accept/reject feedback entry to `.repo-guard/feedback-log.json`."""
    read_log = state_paths.resolve_read_path(
        root, "feedback-log.json", legacy_parts=("memory", "feedback-log.json"),
    )
    feedback_log = state_paths.state_path(root, "feedback-log.json")
    feedback_log.parent.mkdir(parents=True, exist_ok=True)

    parts = feedback_arg.split(" ", 1)
    action = parts[0] if parts[0] in ("accept", "reject") else "unknown"
    pattern = parts[1] if len(parts) > 1 else feedback_arg

    feedback_data: list[dict[str, Any]] = []
    if read_log.exists():
        try:
            feedback_data = json.loads(read_log.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, ValueError):
            feedback_data = []

    feedback_data.append(
        {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "pattern": pattern,
            "session": len(feedback_data) + 1,
        }
    )
    feedback_log.write_text(json.dumps(feedback_data, indent=2), encoding="utf-8")
    print(f"  Feedback recorded: {action} '{pattern}' (session {len(feedback_data)})", file=sys.stderr)
    return feedback_data


def _entry_weight(entry: dict[str, Any], now: datetime) -> float:
    """Return 7-day half-life decay weight for a feedback log entry."""
    try:
        days_old = (now - datetime.fromisoformat(entry["timestamp"])).days
        return 0.5 ** (days_old / 7)
    except (ValueError, TypeError, KeyError):
        return 1.0


def _apply_feedback_decay(profile: TasteProfile, feedback_data: list[dict[str, Any]]) -> None:
    """Re-score convention confidences using time-decayed feedback history."""
    now = datetime.now()
    for conv in profile.conventions:
        base_pattern = conv.pattern.split(" — ")[0].strip()
        conv_key = f"{conv.category}:{base_pattern}"
        matching = [e for e in feedback_data if e.get("pattern") in (conv_key, base_pattern)]
        accepts = sum(_entry_weight(e, now) for e in matching if e.get("action") == "accept")
        rejects = sum(_entry_weight(e, now) for e in matching if e.get("action") == "reject")
        total = accepts + rejects
        if total > 0.5:
            ratio = accepts / total
            conv.confidence = round(min(1.0, max(0.1, conv.confidence * 0.7 + 0.3 * ratio)), 2)

    if feedback_data:
        accepted = sum(1 for e in feedback_data if e.get("action") == "accept")
        convergence = accepted / len(feedback_data)
        print(f"  Convergence: {convergence:.0%} accept rate across {len(feedback_data)} signals", file=sys.stderr)


def _write_outputs(profile: TasteProfile, root: Path, output_arg: str | None, fmt: str) -> None:
    """Write requested convention files to project root and `.repo-guard/` state directory."""
    output_dir = Path(output_arg) if output_arg else state_paths.state_path(root)
    all_formats = {**_ROOT_FORMATS, **_STATE_FORMATS}
    is_all = fmt == "all"
    selected = (
        [(name, all_formats[name]) for name in _ALL_MODE_NAMES]
        if is_all
        else [(fmt, all_formats[fmt])]
    )
    for name, (formatter, relpath) in selected:
        filepath = (root / relpath) if name in _ROOT_FORMATS else (output_dir / relpath)
        display = _write_output_file(
            filepath, formatter(profile), root, format_name=name, is_all_mode=is_all,
        )
        print(f"  ✓ {display}")
    print(f"\nExtracted {len(profile.conventions)} conventions from {profile.metadata.get('files_analyzed', 0)} files")


def main() -> None:
    """CLI entrypoint for `taste_extractor` (`repo-guard taste`)."""
    state_paths.configure_utf8_stdio()
    args = _build_parser().parse_args()
    raw_path, command = _resolve_target_and_command(args)
    root = Path(raw_path).resolve()
    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    language = _detect_language(root)
    extractor = (
        PythonConventionExtractor(root)
        if language == "python" and HAS_LIBCST
        else UniversalConventionExtractor(root, language)
    )
    profile = extractor.extract()

    if args.feedback:
        feedback_data = _load_and_append_feedback(root, args.feedback)
        _apply_feedback_decay(profile, feedback_data)

    if command == "scan" or args.format == "json":
        print(json.dumps(profile.to_dict(), indent=2))
        return

    _write_outputs(profile, root, args.output, args.format)


if __name__ == "__main__":
    main()
