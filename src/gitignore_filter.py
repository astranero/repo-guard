#!/usr/bin/env python3
r"""
gitignore_filter — stdlib-only `.gitignore` parser, matcher, and file walker.

Implements Git's `.gitignore` semantics without third-party dependencies:
  - Always skips `.git/` anywhere inside the repository root.
  - Supports root and nested `.gitignore` files (deeper files override parents,
    later lines override earlier lines).
  - Supports `#` comments, `!` negation, trailing `/` directory-only patterns,
    rooted leading `/` or mid-path `/` anchoring, `*`, `**`, `?`, `[...]`
    character classes, and backslash escapes (`\#`, `\!`, `\ `).
  - Evaluates paths strictly relative to `root` so repositories living under an
    ancestor directory named `build/` or `dist/` are never falsely ignored.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GitIgnoreRule:
    """One compiled rule from a `.gitignore` file."""

    regex: re.Pattern[str]
    negated: bool
    dir_only: bool
    base_dir: str  # POSIX relative directory containing the .gitignore ('' for root)

    def matches(self, rel_to_base: str, is_dir: bool) -> bool:
        """Return True if this rule matches `rel_to_base`."""
        if self.dir_only and not is_dir:
            return False
        return self.regex.search(rel_to_base) is not None


def _strip_unescaped_trailing_spaces(line: str) -> str:
    """Strip trailing spaces unless escaped with a preceding backslash."""
    end = len(line)
    while end > 0 and line[end - 1] == " ":
        backslashes = 0
        idx = end - 2
        while idx >= 0 and line[idx] == "\\":
            backslashes += 1
            idx -= 1
        if backslashes % 2 == 1:
            break
        end -= 1
    return line[:end]


def _translate_char_class(pattern: str, start: int) -> tuple[str, int]:
    """Translate a glob `[...]` bracket expression starting at `start`."""
    idx = start + 1
    n = len(pattern)
    if idx < n and pattern[idx] in ("!", "^"):
        idx += 1
    if idx < n and pattern[idx] == "]":
        idx += 1
    while idx < n and pattern[idx] != "]":
        if pattern[idx] == "\\" and idx + 1 < n:
            idx += 2
        else:
            idx += 1
    if idx >= n:
        return r"\[", start + 1
    content = pattern[start + 1:idx]
    if content.startswith("!"):
        content = "^" + content[1:]
    return "[" + content + "]", idx + 1


def _translate_double_star(pattern: str, idx: int) -> tuple[str, int]:
    """Translate `**` wildcards at position `idx` inside `pattern`."""
    n = len(pattern)
    prev_is_slash = idx == 0 or pattern[idx - 1] == "/"
    next_is_slash = idx + 2 < n and pattern[idx + 2] == "/"
    at_end = idx + 2 == n

    if prev_is_slash and next_is_slash:
        # `**/foo` or `a/**/b` matches zero or more path segments.
        return "(?:.+/)?", idx + 3
    if prev_is_slash and at_end:
        return ".*", idx + 2
    return ".*", idx + 2


def _glob_to_regex(pattern: str, anchored: bool) -> re.Pattern[str]:
    """Compile a gitignore glob pattern into a regular expression."""
    parts: list[str] = ["^" if anchored else "(?:^|/)"]
    idx = 0
    n = len(pattern)

    while idx < n:
        ch = pattern[idx]
        if ch == "\\" and idx + 1 < n:
            parts.append(re.escape(pattern[idx + 1]))
            idx += 2
        elif ch == "*" and idx + 1 < n and pattern[idx + 1] == "*":
            frag, idx = _translate_double_star(pattern, idx)
            parts.append(frag)
        elif ch == "*":
            parts.append("[^/]*")
            idx += 1
        elif ch == "?":
            parts.append("[^/]")
            idx += 1
        elif ch == "[":
            frag, idx = _translate_char_class(pattern, idx)
            parts.append(frag)
        else:
            parts.append(re.escape(ch))
            idx += 1

    parts.append("$")
    return re.compile("".join(parts))


def parse_pattern_line(raw_line: str, base_dir: str = "") -> GitIgnoreRule | None:
    """Parse one line from a `.gitignore` file into a `GitIgnoreRule`, or None."""
    line = _strip_unescaped_trailing_spaces(raw_line.rstrip("\r\n"))
    if not line or line.startswith("#"):
        return None

    negated = line.startswith("!")
    if negated:
        line = line[1:]
        if not line:
            return None

    dir_only = False
    if line.endswith("/") and not line.endswith("\\/"):
        dir_only = True
        line = line[:-1]
        if not line:
            return None

    anchored = line.startswith("/")
    if anchored:
        line = line[1:]
        if not line:
            return None
    elif "/" in line:
        anchored = True

    return GitIgnoreRule(
        regex=_glob_to_regex(line, anchored=anchored),
        negated=negated,
        dir_only=dir_only,
        base_dir=base_dir,
    )


def parse_gitignore_text(text: str, base_dir: str = "") -> tuple[GitIgnoreRule, ...]:
    """Parse all rules from `.gitignore` text rooted at `base_dir`."""
    rules: list[GitIgnoreRule] = []
    for raw_line in text.splitlines():
        rule = parse_pattern_line(raw_line, base_dir=base_dir)
        if rule is not None:
            rules.append(rule)
    return tuple(rules)


def _relative_posix_parts(path: Path, raw_root: Path, resolved_root: Path) -> tuple[str, ...] | None:
    """Return path segments relative to root, or None if outside root."""
    try:
        return path.relative_to(raw_root).parts
    except ValueError:
        pass
    try:
        return path.resolve().relative_to(resolved_root).parts
    except (ValueError, OSError):
        return None


class GitIgnoreMatcher:
    """Evaluate `.gitignore` rules lazily across root and nested directories."""

    def __init__(self, root: Path | str) -> None:
        self._raw_root = Path(root)
        self.root = self._raw_root.resolve()
        self._dir_rules: dict[str, tuple[GitIgnoreRule, ...]] = {}

    def _rules_for_dir(self, rel_dir: str) -> tuple[GitIgnoreRule, ...]:
        cached = self._dir_rules.get(rel_dir)
        if cached is not None:
            return cached
        ignore_file = (self.root / rel_dir / ".gitignore") if rel_dir else (self.root / ".gitignore")
        if not ignore_file.is_file():
            self._dir_rules[rel_dir] = ()
            return ()
        try:
            text = ignore_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            self._dir_rules[rel_dir] = ()
            return ()
        parsed = parse_gitignore_text(text, base_dir=rel_dir)
        self._dir_rules[rel_dir] = parsed
        return parsed

    def _matches_entry(self, parts: tuple[str, ...], is_dir: bool) -> bool:
        """Evaluate all applicable `.gitignore` files for a single path entry."""
        ignored = False
        # Walk from root ('') down to the entry's parent directory so deeper
        # `.gitignore` files override parent rules in exact Git precedence order.
        parent_parts = parts[:-1]
        for depth in range(len(parent_parts) + 1):
            base_dir = "/".join(parent_parts[:depth])
            rules = self._rules_for_dir(base_dir)
            if not rules:
                continue
            rel_to_base = "/".join(parts[depth:])
            for rule in rules:
                if rule.matches(rel_to_base, is_dir=is_dir):
                    ignored = not rule.negated
        return ignored

    def is_ignored(self, path: Path | str, is_dir: bool | None = None) -> bool:
        """Return True if `path` is ignored by `.git/` or any `.gitignore` under `root`."""
        candidate = Path(path)
        parts = _relative_posix_parts(candidate, self._raw_root, self.root)
        if not parts:
            return False
        if ".git" in parts:
            return True

        # Per Git semantics, once a parent directory is ignored, everything
        # inside it is ignored regardless of deeper negation rules.
        for depth in range(1, len(parts)):
            if self._matches_entry(parts[:depth], is_dir=True):
                return True

        entry_is_dir = candidate.is_dir() if is_dir is None else is_dir
        return self._matches_entry(parts, is_dir=entry_is_dir)


def _should_descend(
    current: Path,
    dirname: str,
    excluded: set[str],
    matcher: GitIgnoreMatcher | None,
) -> bool:
    """Return True if directory traversal should descend into `current / dirname`."""
    if dirname in excluded:
        return False
    if matcher is not None and matcher.is_ignored(current / dirname, is_dir=True):
        return False
    return True


def _should_include_file(
    filepath: Path,
    extensions: set[str] | None,
    matcher: GitIgnoreMatcher | None,
) -> bool:
    """Return True if `filepath` passes extension, gitignore, and regular-file checks."""
    if extensions is not None and filepath.suffix.lower() not in extensions:
        return False
    if matcher is not None and matcher.is_ignored(filepath, is_dir=False):
        return False
    return filepath.is_file()


def walk_files(
    root: Path | str,
    *,
    extensions: set[str] | None = None,
    exclude_dirs: set[str] | None = None,
    respect_gitignore: bool = True,
) -> list[Path]:
    """Walk files under `root`, pruning `.git`, `exclude_dirs`, and gitignored dirs."""
    root_path = Path(root)
    excluded = set(exclude_dirs or ()) | {".git"}
    matcher = GitIgnoreMatcher(root_path) if respect_gitignore else None
    found: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(root_path):
        current = Path(dirpath)
        dirnames[:] = [
            d for d in sorted(dirnames)
            if _should_descend(current, d, excluded, matcher)
        ]
        for filename in sorted(filenames):
            filepath = current / filename
            if _should_include_file(filepath, extensions, matcher):
                found.append(filepath)

    return found
