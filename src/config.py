#!/usr/bin/env python3
"""
config — per-project thresholds for the detectors.

Reads `.repo-guard/config.json` (with fallback to legacy `.ai/config.json`) and
deep-merges it over built-in defaults, so a project can tune complexity limits,
clone sensitivity, structure rules, and disable specific finding categories
without touching code.

Example `.repo-guard/config.json`:
{
  "complexity": { "max_complexity": 15, "max_length": 80 },
  "clone": { "similarity": 0.85 },
  "structure": { "agents_max_lines": 200 },
  "disabled": ["docs", "types"]
}
"""
import copy
import json
from pathlib import Path

import state_paths

DEFAULTS = {
    "complexity": {
        "max_complexity": 12,            # McCabe cyclomatic complexity
        "max_cognitive_complexity": 15,  # SonarSource cognitive complexity
        "max_length": 60,                # function length in lines
        "max_depth": 5,                  # block-nesting depth
        "max_params": 6,                 # parameter count
    },
    "clone": {
        "min_lines": 4,         # ignore function bodies shorter than this
        "min_tokens": 12,       # ignore trivially small bodies
        "similarity": 0.80,     # Jaccard threshold for "similar" suggestions
    },
    "structure": {
        "agents_max_lines": 150,
        "big_file_lines": 600,
    },
    "coverage": {
        "min_docstring": 0.5,   # public-function docstring coverage floor
        "min_typehint": 0.5,    # parameter type-hint coverage floor
    },
    "testing": {
        "min_test_ratio": 0.15,       # test files / source files
        "min_assertion_density": 1.0, # assertions per test function
        "min_line_coverage": 80.0,    # only checked with `check --coverage`
        "source_dir": "src",
        "tests_dir": "tests",
    },
    "metrics": {
        # SPEC §3 gates. MI is Coleman-Oman NORMALIZED to 0-100 (VS/radon scale:
        # >=20 good, 10-19 moderate, <10 poor). TDR = remediation/dev effort %.
        "min_maintainability_index": 10,
        "max_debt_ratio_percent": 10,
        # Aggregates are statistically meaningless on tiny codebases (a 6-line
        # file with 3 advisory findings computes to a 17% debt ratio). Below this
        # many code lines they are reported but never gate.
        "min_code_lines_for_gate": 200,
        # Estimated remediation effort per finding severity, in minutes.
        "remediation_minutes": {"critical": 120, "high": 60, "medium": 30, "low": 10, "info": 0},
        # Development-cost convention used as the TDR denominator.
        "dev_minutes_per_line": 30,
    },
    "vendoring": {
        # Vendored/generated exclusion. `enabled: false` analyses everything;
        # `extra_dirs` adds project-specific vendor directories. `.gitattributes`
        # linguist-vendored/linguist-generated markers are always honoured.
        "enabled": True,
        "extra_dirs": [],
    },
    "architecture": {
        # Declare layers to enforce dependency direction, e.g.
        #   "layers": [
        #     {"name": "api",    "path": "api/",    "may_depend_on": ["domain"]},
        #     {"name": "domain", "path": "domain/", "may_depend_on": []},
        #     {"name": "infra",  "path": "infra/",  "may_depend_on": ["domain"]}
        #   ]
        # Empty = no layer rules (cycle detection still runs).
        "layers": [],
        "detect_cycles": True,
        "max_fanout": 12,   # internal imports per module before flagging coupling
    },
    "security": {
        # Wall-clock timeout in seconds for the optional Semgrep SAST subprocess.
        "timeout": 60,
        # Relative path prefixes/globs ignored by secret scanners (e.g. synthetic fixtures).
        "ignore_paths": [],
    },
    "sbom": {
        # Supply-chain, EU CRA, SSVC exposure & license policy controls.
        "check_supply_chain": True,
        "exposure": "internal",
        "denied_licenses": [],
        "flag_copyleft": False,
    },
    "ai_guard": {
        # Trojan Source, AI rules-file poisoning, MCP pinning, CI/CD & protected paths.
        "enabled": True,
        "protected_paths": [],
    },
    "bridges": {
        # External OSS CLI bridge policy: auto | builtin | strict.
        "mode": "auto",
        "enabled": [],
        "disabled": [],
        "timeouts": {},
    },
    "custom_rules": [],         # promotable project-local regex/glob rules (`repo-guard rule add`)
    "disabled": [],             # finding categories to suppress project-wide
}

CONFIG_REL = Path(state_paths.STATE_DIR) / "config.json"


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _coerce_yaml_scalar(val: str):
    low = val.lower()
    if low in ("true", "false"):
        return low == "true"
    if val.startswith("[") and val.endswith("]"):
        return [p.strip().strip("'\"") for p in val[1:-1].split(",") if p.strip()]
    if val.isdigit():
        return int(val)
    return val.strip("'\"")


def _append_yaml_list_item(
    root: dict, section: str | None, list_target: list | None, stripped: str,
) -> list | None:
    if list_target is None and section is not None and root.get(section) == {}:
        root[section] = []
        list_target = root[section]
    if list_target is not None:
        list_target.append(stripped[2:].strip().strip("'\""))
    return list_target


def _apply_yaml_kv(
    root: dict, section: str | None, indent: int, key: str, val: str,
) -> tuple[str | None, list | None]:
    if indent == 0:
        root[key] = _coerce_yaml_scalar(val) if val else root.get(key, {})
        return key, None
    sec_map = root.get(section) if section is not None else None
    if not isinstance(sec_map, dict):
        return section, None
    if val:
        sec_map[key] = _coerce_yaml_scalar(val)
        return section, None
    items: list = []
    sec_map[key] = items
    return section, items


def _parse_simple_yaml_fallback(text: str) -> dict:
    """Minimal stdlib YAML subset parser for flat/1-nested maps and string lists."""
    root: dict = {}
    section: str | None = None
    list_target: list | None = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("- "):
            list_target = _append_yaml_list_item(root, section, list_target, stripped)
        elif ":" in stripped:
            key, val = (p.strip() for p in stripped.split(":", 1))
            section, list_target = _apply_yaml_kv(root, section, len(line) - len(line.lstrip(" ")), key, val)
    return root


def _load_root_yaml(root) -> dict:
    root_path = Path(root)
    for name in (".repo-guard.yml", ".repo-guard.yaml"):
        ypath = root_path / name
        if not ypath.is_file():
            continue
        try:
            text = ypath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return {}
        try:
            import yaml
            loaded = yaml.safe_load(text)
            return loaded if isinstance(loaded, dict) else {}
        except ImportError:
            return _parse_simple_yaml_fallback(text)
        except Exception:
            return {}
    return {}


def load(root) -> dict:
    """Return effective config for `root` (defaults + `.repo-guard.yml` + `.repo-guard/config.json`)."""
    merged = _deep_merge(copy.deepcopy(DEFAULTS), _load_root_yaml(root))
    path = state_paths.resolve_read_path(root, "config.json")
    if not path.exists():
        return merged
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        user = raw if isinstance(raw, dict) else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        user = {}
    return _deep_merge(merged, user)


def is_disabled(cfg: dict, category: str) -> bool:
    return category in (cfg or {}).get("disabled", [])


def filter_disabled(cfg: dict, findings: list) -> list:
    """Drop findings whose category is disabled in config."""
    disabled = set((cfg or {}).get("disabled", []))
    if not disabled:
        return findings
    return [f for f in findings if getattr(f, "category", None) not in disabled]
