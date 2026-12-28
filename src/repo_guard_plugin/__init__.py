"""Packaged Antigravity plugin source of truth for `repo-guard install-plugin`."""
from __future__ import annotations

from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent
PLUGIN_ASSET_FILES: tuple[str, ...] = (
    "plugin.json",
    "README.md",
    "assets/logo.svg",
    "rules/AGENTS.md",
    "skills/repo-guard-workflow/SKILL.md",
    "hooks/antigravity_hook.py",
    "hooks/hook_utils.py",
)
