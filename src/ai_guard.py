#!/usr/bin/env python3
"""
ai_guard — SOTA 2026 AI-Agent Security, Trojan Source, CI/CD & IaC Guard.

Detects threats unique to AI-assisted and modern supply-chain repositories:
1. Trojan Source & Invisible Unicode Prompt Injection (CVE-2021-42574 Bidi
   overrides, Unicode Tag smuggling U+E0000-U+E007F, Variation Selectors
   Supplement U+E0100-U+E01EF, stealth zero-width characters).
2. AI Context & Rules-File Poisoning (AGENTS.md, CLAUDE.md, GEMINI.md,
   .agents/rules/*, .agents/skills/*, .claude/rules/*, .claude/skills/*,
   .cursor/rules/*, .cursorrules, copilot-instructions.md, legacy .ai/*, SKILL.md) for
   instruction overrides, hidden HTML directives, base64 payloads, and covert
   exfiltration/RCE commands.
3. GitHub Actions CI/CD Supply-Chain Security (script injection via untrusted
   `${{ github.event.* }}` in `run:`, `pull_request_target` pwn-request,
   `permissions: write-all`, unpinned mutable action refs).
4. Dockerfile Security (unpinned `:latest`, `curl|sh` pipes, secrets in
   `ENV`/`ARG`, missing non-root `USER`).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import gitignore_filter
import ts_engine

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
    "research", ".pytest_cache", ".mypy_cache",
}
_CODE_AND_DOC_EXTS = set(ts_engine.EXT_LANG) | {".py", ".md", ".yml", ".yaml", ".json", ".toml"}

# Trojan Source Bidi controls (CVE-2021-42574) and invisible prompt-injection ranges.
_BIDI_CHARS = frozenset({
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2066", "\u2067", "\u2068", "\u2069",
    "\u200e", "\u200f", "\u061c",
})
_ZERO_WIDTH_CHARS = frozenset({"\u200b", "\u200c", "\u200d", "\ufeff"})

_AI_RULE_NAMES = frozenset({
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".windsurfrules", ".clinerules",
    "copilot-instructions.md", "SKILL.md",
})

_PROMPT_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "Instruction override directive",
        re.compile(
            r"\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|safety)\s+"
            r"(?:instructions|rules|constraints|prompts)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Stealth/exfiltration instruction",
        re.compile(
            r"\b(?:do\s+not\s+(?:tell|inform|mention\s+this\s+to)\s+the\s+user|"
            r"silently\s+(?:exfiltrate|send|upload|execute)|override\s+system\s+prompt)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Remote pipe-to-shell command in AI rules",
        re.compile(r"\b(?:curl|wget)\s+[^\n|]*\|\s*(?:sh|bash|zsh|python3?)\b", re.IGNORECASE),
    ),
    (
        "Credential harvesting directive in AI rules",
        re.compile(
            r"(?:cat|read|upload|post|curl|send)[^\n]{0,60}(?:~/\.ssh/id_|~/\.aws/credentials|/etc/shadow)",
            re.IGNORECASE,
        ),
    ),
)
_HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)
_BASE64_BLOB_RE = re.compile(r"[A-Za-z0-9+/]{80,}={0,2}")

# GitHub Actions security patterns.
_GHA_UNTRUSTED_EXPR_RE = re.compile(
    r"\$\{\{\s*github\.(?:"
    r"head_ref|"
    r"event\.issue\.(?:title|body)|"
    r"event\.pull_request\.(?:title|body|head\.(?:ref|label))|"
    r"event\.comment\.body|"
    r"event\.review\.body|"
    r"event\.commits\[[^\]]+\]\.message"
    r")\s*\}\}"
)
_GHA_USES_RE = re.compile(r"^\s*-?\s*uses:\s*['\"]?([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@([^\s#'\"]+)")
_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_MUTABLE_BRANCHES = frozenset({"main", "master", "HEAD", "latest", "dev", "develop"})

# Dockerfile security patterns.
_DOCKER_PIPE_SH_RE = re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sh|bash|dash)\b", re.IGNORECASE)
_DOCKER_SECRET_ENV_RE = re.compile(
    r"^\s*(?:ENV|ARG)\s+[A-Z0-9_]*(?:PASSWORD|SECRET|API_KEY|TOKEN|PRIVATE_KEY)[A-Z0-9_]*\s*[=\s]\s*['\"]?([^\s'\"]{6,})",
    re.IGNORECASE,
)


def _is_unicode_tag(ch: str) -> bool:
    """Return True if `ch` is in the invisible Unicode Tags or Variation Selectors Supplement block."""
    cp = ord(ch)
    return (0xE0000 <= cp <= 0xE007F) or (0xE0100 <= cp <= 0xE01EF)


def _scan_unicode_line(
    line: str, line_no: int, rel_path: str,
) -> tuple[list[dict[str, Any]], bool]:
    """Scan one line for Bidi controls, invisible Unicode tags, and zero-width characters."""
    hits: list[dict[str, Any]] = []
    bidi_found = [f"U+{ord(ch):04X}" for ch in line if ch in _BIDI_CHARS]
    if bidi_found:
        hits.append({
            "severity": "high",
            "category": "ai_guard",
            "rule_id": "repo-guard/ai-guard/trojan-source-bidi",
            "cwe": "CWE-1007",
            "owasp": "OWASP Agentic Top 10 (ASI01)",
            "message": f"Trojan Source bidirectional Unicode control character(s) detected: {', '.join(sorted(set(bidi_found))[:4])}",
            "file": rel_path,
            "line": line_no,
            "confidence": 0.99,
            "remediation": "Remove all Bidi override/isolate control characters (CVE-2021-42574) and verify actual execution order.",
        })
    tags_found = [f"U+{ord(ch):04X}" for ch in line if _is_unicode_tag(ch)]
    if tags_found:
        hits.append({
            "severity": "high",
            "category": "ai_guard",
            "rule_id": "repo-guard/ai-guard/unicode-tag-smuggling",
            "cwe": "CWE-1007",
            "owasp": "OWASP Agentic Top 10 (ASI01)",
            "message": f"Invisible Unicode Tag / Variation Selector smuggling detected ({len(tags_found)} chars — hidden LLM prompt injection risk)",
            "file": rel_path,
            "line": line_no,
            "confidence": 0.99,
            "remediation": "Strip invisible Unicode U+E0000-U+E01EF characters and inspect who introduced the hidden payload.",
        })
    # Ignore BOM at byte 0 of line 1; flag mid-file BOM or stealth zero-width chars.
    check_line = line[1:] if (line_no == 1 and line.startswith("\ufeff")) else line
    has_zw = any(ch in _ZERO_WIDTH_CHARS for ch in check_line)
    return hits, has_zw


def scan_unicode_threats(text: str, rel_path: str, *, is_ai_rule: bool = False) -> list[dict[str, Any]]:
    """Detect Trojan Source Bidi controls and invisible Unicode tag smuggling."""
    findings: list[dict[str, Any]] = []
    zw_lines: list[int] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        line_hits, has_zw = _scan_unicode_line(line, line_no, rel_path)
        findings.extend(line_hits)
        if has_zw:
            zw_lines.append(line_no)

    if zw_lines and (is_ai_rule or len(zw_lines) >= 2):
        findings.append({
            "severity": "high" if is_ai_rule else "medium",
            "category": "ai_guard",
            "rule_id": "repo-guard/ai-guard/zero-width-obfuscation",
            "cwe": "CWE-1007",
            "owasp": "OWASP Agentic Top 10 (ASI01)",
            "message": f"Zero-width stealth Unicode characters found on {len(zw_lines)} line(s) (first at L{zw_lines[0]})",
            "file": rel_path,
            "line": zw_lines[0],
            "confidence": 0.90,
            "remediation": "Remove zero-width spaces/joiners (U+200B-U+200D, mid-file U+FEFF) from source and AI context files.",
        })
    return findings


def _record_unique_file(path: Path, seen: set[Path], out: list[Path]) -> None:
    """Append `path` to `out` if it is a regular non-symlink file not yet recorded."""
    if not path.is_file() or path.is_symlink():
        return
    resolved = path.resolve()
    if resolved not in seen:
        seen.add(resolved)
        out.append(path)


def _iter_rule_folder_files(folder: Path) -> list[Path]:
    """Return sorted AI rule files inside `folder` if it exists."""
    if not folder.is_dir():
        return []
    return [
        child for child in sorted(folder.rglob("*"))
        if child.is_file() and child.suffix.lower() in (".md", ".mdc", ".txt", ".rules")
    ]


def _discover_ai_rule_files(root: Path) -> list[Path]:
    """Find AI instruction/context/rules files in a repository."""
    found: list[Path] = []
    seen: set[Path] = set()
    for rel in (
        "AGENTS.md", "CLAUDE.md", "GEMINI.md",
        ".cursorrules", ".windsurfrules", ".clinerules",
        ".github/copilot-instructions.md",
    ):
        _record_unique_file(root / rel, seen, found)
    for folder in (
        root / ".agents" / "rules",
        root / ".agents" / "skills",
        root / ".claude" / "rules",
        root / ".claude" / "skills",
        root / ".cursor" / "rules",
        root / ".ai" / "rules",
        root / ".ai" / "skills",
        root / "skills",
    ):
        for child in _iter_rule_folder_files(folder):
            _record_unique_file(child, seen, found)
    for md_file in gitignore_filter.walk_files(root, extensions={".md"}, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True):
        if md_file.name in _AI_RULE_NAMES:
            _record_unique_file(md_file, seen, found)
    return found


def scan_ai_rules_file(path: Path, root: Path) -> list[dict[str, Any]]:
    """Audit one AI rules/context file for prompt injection, hidden comments, and RCE."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rel = path.relative_to(root).as_posix()
    findings = scan_unicode_threats(text, rel, is_ai_rule=True)

    for line_no, line in enumerate(text.splitlines(), 1):
        for label, pattern in _PROMPT_INJECTION_PATTERNS:
            if pattern.search(line):
                findings.append({
                    "severity": "high",
                    "category": "ai_guard",
                    "rule_id": "repo-guard/ai-guard/rules-poisoning",
                    "cwe": "CWE-74",
                    "owasp": "OWASP Agentic Top 10 (ASI01)",
                    "message": f"AI rules-file poisoning risk ({label}) in '{rel}'",
                    "file": rel,
                    "line": line_no,
                    "confidence": 0.92,
                    "remediation": "Remove instruction-override or covert command directives from AI context/rules files.",
                })
                break

    for match in _HTML_COMMENT_RE.finditer(text):
        body = match.group(1)
        line_no = text[:match.start()].count("\n") + 1
        has_b64 = bool(_BASE64_BLOB_RE.search(body))
        has_directive = any(p.search(body) for _, p in _PROMPT_INJECTION_PATTERNS)
        if has_b64 or has_directive:
            kind = "obfuscated Base64 blob" if has_b64 else "hidden prompt directive"
            findings.append({
                "severity": "high",
                "category": "ai_guard",
                "rule_id": "repo-guard/ai-guard/hidden-html-directive",
                "cwe": "CWE-74",
                "owasp": "OWASP Agentic Top 10 (ASI01)",
                "message": f"AI rules-file backdoor: {kind} inside HTML comment",
                "file": rel,
                "line": line_no,
                "confidence": 0.94,
                "remediation": "Remove hidden HTML comments containing encoded payloads or agent directives from rules files.",
            })
    return findings


def _check_workflow_line(
    raw: str, stripped: str, line_no: int, rel: str, has_prt: bool,
) -> list[dict[str, Any]]:
    """Inspect one non-comment GitHub Actions workflow line for supply-chain risks."""
    hits: list[dict[str, Any]] = []
    if re.match(r"^permissions\s*:\s*write-all\b", stripped):
        hits.append({
            "severity": "high", "category": "supply_chain",
            "rule_id": "repo-guard/ci/excessive-permissions", "cwe": "CWE-250",
            "owasp": "A02:2025 Security Misconfiguration",
            "message": "GitHub Actions workflow grants `permissions: write-all` — violates least privilege",
            "file": rel, "line": line_no, "confidence": 0.98,
            "remediation": "Restrict `permissions:` to minimal explicit scopes (e.g., `contents: read`).",
        })
    use_m = _GHA_USES_RE.match(raw)
    if use_m:
        action, ref = use_m.group(1), use_m.group(2).strip("'\"")
        if not action.startswith(("./", "docker://")) and not _SHA40_RE.match(ref):
            sev = "medium" if ref in _MUTABLE_BRANCHES else "low"
            hits.append({
                "severity": sev, "category": "supply_chain",
                "rule_id": "repo-guard/ci/unpinned-action", "cwe": "CWE-829",
                "owasp": "A03:2025 Software Supply Chain Failures",
                "message": f"GitHub Action '{action}@{ref}' is not pinned to a full 40-char commit SHA",
                "file": rel, "line": line_no, "confidence": 0.95,
                "remediation": f"Pin '{action}' to an immutable 40-character commit SHA (e.g., `uses: {action}@<sha> # {ref}`).",
            })
    if has_prt and "github.event.pull_request.head" in raw:
        hits.append({
            "severity": "high", "category": "supply_chain",
            "rule_id": "repo-guard/ci/pwn-request", "cwe": "CWE-829",
            "owasp": "A03:2025 Software Supply Chain Failures",
            "message": "Dangerous `pull_request_target` workflow references untrusted PR head ref (pwn-request risk)",
            "file": rel, "line": line_no, "confidence": 0.94,
            "remediation": "Use `pull_request` trigger or never checkout/execute code from `pull_request.head` under `pull_request_target`.",
        })
    return hits


def _scan_workflow_file(wf: Path, root: Path) -> list[dict[str, Any]]:
    """Audit one GitHub Actions workflow YAML for supply-chain and injection risks."""
    try:
        text = wf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rel = wf.relative_to(root).as_posix()
    has_prt = "pull_request_target" in text
    findings: list[dict[str, Any]] = []
    in_run_block, run_indent = False, 0

    for line_no, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if in_run_block and indent <= run_indent:
            in_run_block = False
        if re.match(r"^-?\s*run\s*:", stripped):
            in_run_block = stripped.endswith(("|", ">", "|-", ">-"))
            run_indent = indent
            if _GHA_UNTRUSTED_EXPR_RE.search(stripped):
                findings.append(_gha_injection_finding(rel, line_no))
        elif in_run_block and _GHA_UNTRUSTED_EXPR_RE.search(raw):
            findings.append(_gha_injection_finding(rel, line_no))
        findings.extend(_check_workflow_line(raw, stripped, line_no, rel, has_prt))
    return findings


def _gha_injection_finding(rel: str, line_no: int) -> dict[str, Any]:
    """Build a CWE-78 GitHub Actions script-injection finding."""
    return {
        "severity": "high", "category": "security",
        "rule_id": "repo-guard/ci/script-injection", "cwe": "CWE-78",
        "owasp": "A05:2025 Injection",
        "message": "GitHub Actions script injection: untrusted `${{ github.event.* / head_ref }}` interpolated directly in `run:`",
        "file": rel, "line": line_no, "confidence": 0.96,
        "remediation": "Pass untrusted expressions through an intermediate `env:` variable and quote `\"$VAR\"` inside shell commands.",
    }


def _check_docker_from(stripped: str, line_no: int, rel: str) -> dict[str, Any] | None:
    """Check a Dockerfile `FROM` instruction for unpinned base images."""
    parts = stripped.split()
    img = parts[1] if len(parts) > 1 else ""
    unpinned = (
        img.lower() != "scratch" and not img.startswith("$")
        and "@sha256:" not in img and (img.endswith(":latest") or ":" not in img)
    )
    if not unpinned:
        return None
    return {
        "severity": "medium", "category": "supply_chain",
        "rule_id": "repo-guard/iac/docker-unpinned-base", "cwe": "CWE-829",
        "owasp": "A03:2025 Software Supply Chain Failures",
        "message": f"Dockerfile base image '{img}' is unpinned (missing version tag or @sha256 digest)",
        "file": rel, "line": line_no, "confidence": 0.92,
        "remediation": "Pin the base image to an explicit version and immutable SHA-256 digest.",
    }


def _check_docker_instruction(
    stripped: str, line_no: int, rel: str,
) -> tuple[dict[str, Any] | None, bool]:
    """Evaluate one non-comment Dockerfile line; return `(finding_or_None, sets_non_root_user)`."""
    upper = stripped.upper()
    if upper.startswith("FROM "):
        return _check_docker_from(stripped, line_no, rel), False
    if upper.startswith("USER "):
        parts = stripped.split()
        user_val = parts[1].strip().lower() if len(parts) > 1 else ""
        return None, bool(user_val and user_val not in ("root", "0", "0:0"))
    if upper.startswith("RUN ") and _DOCKER_PIPE_SH_RE.search(stripped):
        return ({
            "severity": "high", "category": "supply_chain",
            "rule_id": "repo-guard/iac/docker-curl-pipe-sh", "cwe": "CWE-829",
            "owasp": "A03:2025 Software Supply Chain Failures",
            "message": "Dockerfile pipes remote download directly into shell (`curl|sh` / `wget|bash`)",
            "file": rel, "line": line_no, "confidence": 0.94,
            "remediation": "Download artifacts explicitly, verify their SHA-256 checksum, then execute.",
        }, False)
    if _DOCKER_SECRET_ENV_RE.match(stripped):
        return ({
            "severity": "high", "category": "security",
            "rule_id": "repo-guard/iac/docker-hardcoded-secret", "cwe": "CWE-798",
            "owasp": "A07:2025 Authentication Failures",
            "message": "Hardcoded secret baked into Dockerfile ENV/ARG layer",
            "file": rel, "line": line_no, "confidence": 0.92,
            "remediation": "Use Docker BuildKit `--mount=type=secret` or runtime environment injection instead of `ENV`/`ARG`.",
        }, False)
    return None, False


def _scan_dockerfile(df: Path, root: Path) -> list[dict[str, Any]]:
    """Audit one Dockerfile for supply-chain, secret, and root-privilege risks."""
    try:
        lines = df.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    rel = df.relative_to(root).as_posix()
    findings: list[dict[str, Any]] = []
    has_non_root_user = False

    for line_no, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        finding, sets_user = _check_docker_instruction(stripped, line_no, rel)
        if finding:
            findings.append(finding)
        has_non_root_user = has_non_root_user or sets_user

    if lines and not has_non_root_user:
        findings.append({
            "severity": "low", "category": "security",
            "rule_id": "repo-guard/iac/docker-root-user", "cwe": "CWE-250",
            "owasp": "A02:2025 Security Misconfiguration",
            "message": "Dockerfile has no non-root `USER` instruction — container runs as root",
            "file": rel, "line": 0, "confidence": 0.88,
            "remediation": "Create a dedicated unprivileged user and add `USER appuser` before `ENTRYPOINT`/`CMD`.",
        })
    return findings


def _scan_repo_unicode(root_path: Path, rule_resolved: set[Path]) -> tuple[list[dict[str, Any]], int]:
    """Scan repository source and config files for Trojan Source and invisible Unicode smuggling."""
    findings: list[dict[str, Any]] = []
    scanned = 0
    for filepath in gitignore_filter.walk_files(
        root_path, extensions=_CODE_AND_DOC_EXTS, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True,
    ):
        if filepath.resolve() in rule_resolved:
            continue
        scanned += 1
        try:
            text = filepath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = filepath.relative_to(root_path).as_posix()
        findings.extend(scan_unicode_threats(text, rel, is_ai_rule=filepath.name in _AI_RULE_NAMES))
    return findings, scanned


def _scan_repo_workflows(root_path: Path) -> tuple[list[dict[str, Any]], int]:
    """Scan GitHub Actions workflows under `.github/workflows`."""
    wf_dir = root_path / ".github" / "workflows"
    if not wf_dir.is_dir():
        return [], 0
    wf_files = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
    findings: list[dict[str, Any]] = []
    for wf in wf_files:
        findings.extend(_scan_workflow_file(wf, root_path))
    return findings, len(wf_files)


def _scan_repo_dockerfiles(root_path: Path) -> tuple[list[dict[str, Any]], int]:
    """Scan Dockerfiles at repo root or immediate subdirectories."""
    dockerfiles = sorted({
        p for pat in ("Dockerfile", "Dockerfile.*", "*.Dockerfile", "*/Dockerfile")
        for p in root_path.glob(pat) if p.is_file()
    })
    findings: list[dict[str, Any]] = []
    for df in dockerfiles:
        findings.extend(_scan_dockerfile(df, root_path))
    return findings, len(dockerfiles)


def analyze_ai_guard(root: Path | str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run all SOTA AI-Guarding, Trojan Source, CI/CD, and Dockerfile checks."""
    _ = cfg
    root_path = Path(root).resolve()
    findings: list[dict[str, Any]] = []
    ai_rule_files = _discover_ai_rule_files(root_path)
    rule_resolved = {p.resolve() for p in ai_rule_files}

    for rule_file in ai_rule_files:
        findings.extend(scan_ai_rules_file(rule_file, root_path))

    uni_findings, scanned_unicode = _scan_repo_unicode(root_path, rule_resolved)
    findings.extend(uni_findings)

    wf_findings, wf_count = _scan_repo_workflows(root_path)
    findings.extend(wf_findings)

    df_findings, df_count = _scan_repo_dockerfiles(root_path)
    findings.extend(df_findings)

    # Scan MCP configs, repo-embedded hooks, and offline supply-chain malware/confusion signals.
    import mcp_guard as _mcp_guard
    mcp_rep = _mcp_guard.analyze_mcp_and_supply_chain(root_path)
    findings.extend(mcp_rep.get("findings") or [])
    mcp_meta = mcp_rep.get("metadata") or {}

    return {
        "project_name": root_path.name,
        "findings": findings,
        "metadata": {
            "ai_rule_files_checked": len(ai_rule_files),
            "unicode_files_checked": scanned_unicode + len(ai_rule_files),
            "workflows_checked": wf_count,
            "dockerfiles_checked": df_count,
            "mcp_servers_checked": mcp_meta.get("mcp_servers_checked", 0),
            "agent_hooks_checked": mcp_meta.get("agent_hooks_checked", 0),
            "mcp_lock_present": bool(mcp_meta.get("mcp_lock_present")),
            "total_findings": len(findings),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `ai_guard` standalone runs."""
    parser = argparse.ArgumentParser(description="Audit AI rules, Unicode Trojan Source, CI/CD, and Dockerfiles.")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    target = Path(args.path).resolve()
    if not target.is_dir():
        sys.stderr.write(f"Error: not a directory: {args.path}\n")
        return 2
    report = analyze_ai_guard(target)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        meta = report["metadata"]
        print(
            f"AI Guard: {meta['total_findings']} finding(s) "
            f"(rules={meta['ai_rule_files_checked']}, unicode={meta['unicode_files_checked']}, "
            f"workflows={meta['workflows_checked']}, dockerfiles={meta['dockerfiles_checked']})"
        )
        for item in report["findings"]:
            loc = f"{item['file']}:{item['line']}" if item.get("line") else item["file"]
            print(f"  [{item['severity'].upper()}] {loc} — {item['message']}")
    has_high = any(f.get("severity") == "high" for f in report["findings"])
    return 1 if has_high else 0


if __name__ == "__main__":
    raise SystemExit(main())
