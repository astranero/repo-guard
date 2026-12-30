#!/usr/bin/env python3
"""
taste_render — Data models, markdown/rules formatters, and safe output writers
for `taste_extractor`.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Convention:
    """A single extracted convention with confidence score."""

    category: str
    pattern: str
    evidence: str
    confidence: float
    sample_count: int
    total_count: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize convention into a plain dictionary."""
        return {
            "category": self.category,
            "pattern": self.pattern,
            "evidence": self.evidence,
            "confidence": round(self.confidence, 2),
            "sample_count": self.sample_count,
            "total_count": self.total_count,
        }


@dataclass
class TasteProfile:
    """Complete taste profile extracted from a codebase."""

    project_name: str
    language: str
    conventions: list[Convention] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize taste profile into a plain dictionary."""
        return {
            "project_name": self.project_name,
            "language": self.language,
            "conventions": [c.to_dict() for c in self.conventions],
            "metadata": self.metadata,
        }


def _symlink_points_to_agents(filepath: Path, agents_file: Path) -> bool:
    """Return True only when `filepath` is a symlink resolving to canonical `agents_file`."""
    if not filepath.is_symlink():
        return False
    try:
        expected = agents_file.parent.resolve() / agents_file.name
        return filepath.resolve() == expected
    except (OSError, RuntimeError):
        return False


def _display_path(filepath: Path, root: Path) -> str:
    """Return `filepath` relative to `root` when possible, otherwise its string form."""
    try:
        return filepath.relative_to(root).as_posix()
    except ValueError:
        return str(filepath)


def _write_output_file(
    filepath: Path,
    content: str,
    root: Path,
    *,
    format_name: str,
    is_all_mode: bool,
) -> str:
    """Write a generated convention file without clobbering `AGENTS.md` via symlink."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    agents_file = filepath.parent / "AGENTS.md"
    points_to_agents = (
        format_name == "claude" and _symlink_points_to_agents(filepath, agents_file)
    )

    if format_name == "claude" and is_all_mode:
        if not points_to_agents:
            if filepath.is_symlink() or filepath.exists():
                filepath.unlink()
            try:
                filepath.symlink_to("AGENTS.md")
            except OSError:
                filepath.write_text(content, encoding="utf-8")
                return _display_path(filepath, root)
        return f"{_display_path(filepath, root)} -> AGENTS.md"

    if points_to_agents and agents_file.exists():
        return f"{_display_path(filepath, root)} -> AGENTS.md (symlink preserved)"

    if filepath.is_symlink():
        filepath.unlink()
    filepath.write_text(content, encoding="utf-8")
    return _display_path(filepath, root)


def _group_by_category(conventions: list[Convention]) -> dict[str, list[Convention]]:
    """Group conventions by category preserving first-seen category order."""
    grouped: dict[str, list[Convention]] = defaultdict(list)
    for conv in conventions:
        grouped[conv.category].append(conv)
    return grouped


def format_taste_md(profile: TasteProfile) -> str:
    """Generate taste.md format (Command Code)."""
    lines = [
        f"# Taste Profile — {profile.project_name}",
        "",
        f"Auto-extracted from {profile.metadata.get('files_analyzed', '?')} files.",
        "Edit to refine confidence scores.",
        "",
    ]
    for category, convs in _group_by_category(profile.conventions).items():
        lines.append(f"## {category.replace('_', ' ').title()}")
        lines.append("")
        for conv in sorted(convs, key=lambda x: -x.confidence):
            lines.append(f"- {conv.pattern}. Confidence: {conv.confidence:.2f}")
        lines.append("")
    return "\n".join(lines)


def _format_agent_guide(profile: TasteProfile, title_prefix: str) -> str:
    """Generate a shared markdown convention guide for CLAUDE.md or AGENTS.md."""
    lines = [
        f"# {title_prefix} — {profile.project_name}",
        "",
        f"**Language:** {profile.language}",
        f"**Files analyzed:** {profile.metadata.get('files_analyzed', '?')}",
        "",
        "## Project conventions",
        "",
        "This project follows these conventions (auto-extracted):",
        "",
    ]
    for conv in sorted(profile.conventions, key=lambda x: -x.confidence):
        lines.append(f"- **{conv.category.title()}:** {conv.pattern}")
        lines.append(f"  - Evidence: {conv.evidence} (confidence: {conv.confidence:.0%})")
    lines.extend(
        [
            "",
            "## Before writing code",
            "1. Read this file",
            "2. Run the project test suite and `repo-guard check` after edits",
            "3. Follow the patterns above",
        ]
    )
    return "\n".join(lines)


def format_claude_md(profile: TasteProfile) -> str:
    """Generate CLAUDE.md format (Anthropic Claude Code)."""
    return _format_agent_guide(profile, "CLAUDE.md")


def format_agents_md(profile: TasteProfile) -> str:
    """Generate AGENTS.md format (cross-tool canonical source)."""
    return _format_agent_guide(profile, "AGENTS.md")


def format_cursorrules(profile: TasteProfile) -> str:
    """Generate .cursorrules format."""
    lines = [
        f"You are an expert {profile.language} developer working on {profile.project_name}.",
        "",
        "Follow these conventions:",
        "",
    ]
    for conv in sorted(profile.conventions, key=lambda x: -x.confidence)[:10]:
        lines.append(f"- {conv.pattern}")
    return "\n".join(lines)


def format_skills(profile: TasteProfile) -> str:
    """Generate Command Code skill format."""
    lines = [
        f"# Project Skills — {profile.project_name}",
        "",
        f"Auto-generated from convention analysis of {profile.project_name}.",
        "",
    ]
    for conv in sorted(profile.conventions, key=lambda x: -x.confidence):
        lines.append(f"## {conv.category.title()}: {conv.pattern}")
        lines.append(f"Evidence: {conv.evidence}")
        lines.append(f"Confidence: {conv.confidence:.2f}")
        lines.append("")
    return "\n".join(lines)


def format_conventions_md(profile: TasteProfile) -> str:
    """Generate rules/conventions.md format (detailed extracted rules)."""
    lines = [
        f"# Coding Conventions — {profile.project_name}",
        "",
        f"Auto-extracted from {profile.metadata.get('files_analyzed', '?')} files.",
        "These conventions are learned from the codebase, not hand-written.",
        "",
    ]
    for category, convs in _group_by_category(profile.conventions).items():
        lines.append(f"## {category.replace('_', ' ').title()}")
        lines.append("")
        for conv in sorted(convs, key=lambda x: -x.confidence):
            lines.append(f"- {conv.pattern} (confidence: {conv.confidence:.0%})")
            lines.append(f"  - Evidence: {conv.evidence}")
        lines.append("")
    return "\n".join(lines)
