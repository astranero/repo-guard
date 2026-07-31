#!/usr/bin/env python3
"""
vendoring — decide which files are the project's own code, and say why.

Two research findings drive this module:

1. **Vendored/generated code needs a principled test, not a directory guess.**
   GitHub Linguist — the de-facto standard — combines `.gitattributes` markers
   (`linguist-vendored`, `linguist-generated`) with path heuristics and
   generated-file header detection. A bare directory list is fragile: it both
   misses vendored code in unconventional paths and wrongly excludes a project's
   own `external/` or `gen/` directory.

2. **Silent skipping is a security failure mode.** Static analysers miss 47-80%
   of vulnerabilities, and 22% of known-vulnerable commits produce *zero*
   warnings; attackers rely on parser blind spots. So every exclusion here is
   RECORDED with a reason and surfaced to the caller — the tool must never
   quietly analyse nothing and report success (which is exactly what happened
   when 147 Ruby files were skipped and the score came back 100/100).

`SkipLog` is the mechanism for that second point: callers report it, so
"analyzed nothing" can never look like "found nothing".
"""
import re
from collections import Counter
from pathlib import Path

# Directory names that are conclusive on their own: nobody keeps hand-written
# application code in `node_modules/` or `site-packages/`.
UNAMBIGUOUS_DIRS = {
    'node_modules', 'bower_components', 'site-packages', 'vendor', 'vendored',
    'third_party', 'thirdparty', 'single_include', 'amalgamated',
    '.git', '.tox', '.venv', 'venv', '__pycache__', '.eggs',
    '.mypy_cache', '.pytest_cache',
}

# Directory-name SUFFIXES that are conclusive on their own. These are generated
# bundles, not directories anyone edits: Alamofire ships a Dash docset under
# `docs/docsets/Alamofire.docset/`, and the vendored typeahead.js inside it
# produced 147 duplicate-function findings against the identical copy in
# `docs/js/` — true, and about a library nobody in that repository wrote.
UNAMBIGUOUS_DIR_SUFFIXES = (
    '.docset',        # Dash documentation bundle
    '.framework',     # Apple binary framework
    '.xcframework',
    '.dSYM',          # debug symbols
    '.egg-info',      # Python build metadata
    '.dist-info',
)

# Names that are ONLY suggestive. Plenty of projects keep their own source in
# `external/`, `gen/` or `out/`. Excluding on the name alone silently drops real
# code — the precise failure this module exists to prevent — so these require
# corroborating evidence (see `_looks_like_dependency_dir`).
AMBIGUOUS_DIRS = {
    'external', 'gen', 'generated', 'deps',
}

# Canonical BUILD-OUTPUT names. These differ from the set above in where the
# evidence lives: nothing inside `build/` marks it as generated, but a build
# manifest in the PROJECT ROOT does — `build/lib/` next to a `pyproject.toml`
# is setuptools output, not hand-written code.
#
# This matters because build output is a verbatim copy of the source: scanning
# ai-repo's own `build/lib/` reported every module as a duplicate of its `src/`
# original. True, and completely unactionable.
BUILD_OUTPUT_DIRS = {'build', 'dist', 'out', 'target', 'bin', 'obj'}

# A build manifest in the root means the project HAS a build step, so a
# directory named `build/` beside it holds its output.
BUILD_MANIFESTS = {
    'pyproject.toml', 'setup.py', 'setup.cfg',        # Python
    'package.json',                                   # Node
    'Cargo.toml',                                     # Rust
    'go.mod',                                         # Go
    'pom.xml', 'build.gradle', 'build.gradle.kts',    # JVM
    'Makefile', 'CMakeLists.txt', 'meson.build',      # C/C++
}

# Files whose presence marks a directory as a self-contained dependency rather
# than part of the enclosing project.
DEPENDENCY_MARKERS = {
    'package.json', 'go.mod', 'Cargo.toml', 'setup.py', 'pyproject.toml',
    'composer.json', 'pom.xml', 'build.gradle', 'Gemfile', '.git',
    'LICENSE', 'LICENSE.txt', 'LICENSE.md', 'COPYING',
}

# Backwards-compatible union, used where a plain name check is still wanted.
VENDOR_DIRS = UNAMBIGUOUS_DIRS | AMBIGUOUS_DIRS | BUILD_OUTPUT_DIRS


def _looks_like_dependency_dir(path: Path, root: Path) -> bool:
    """Does an ambiguously-named ancestor directory actually hold a dependency?

    Evidence = the directory carries its own manifest, license, or git metadata.
    Absent that, we assume the code belongs to the project and analyse it, since
    a false negative here is invisible while a false positive is merely noisy.
    """
    root = Path(root).resolve()
    try:
        ancestors = [p for p in Path(path).resolve().parents
                     if p == root or root in p.parents]
    except OSError:
        return False
    # Walk every directory between the file and the project root. A dependency
    # marker anywhere on that path (the ambiguous dir itself, or a package
    # directory inside it such as `external/leftpad/package.json`) is evidence.
    for parent in ancestors:
        if parent == root:
            break
        try:
            names = {p.name for p in parent.iterdir()}
        except OSError:
            continue
        if names & DEPENDENCY_MARKERS:
            return True
    return False

def _has_build_manifest(root) -> bool:
    """Does the project root declare a build step?

    Cheap and cached-by-call-site: only consulted when a path already sits under
    a build-output directory name.
    """
    try:
        return any((Path(root) / m).exists() for m in BUILD_MANIFESTS)
    except OSError:
        return False


# Markers emitted by code generators, checked in the first lines of a file.
# Mirrors Linguist's generated.rb plus the Go convention.
GENERATED_MARKERS = (
    '@generated',
    'do not edit',
    'do not modify',
    'code generated by',
    'auto-generated',
    'autogenerated',
    'automatically generated',
    'generated by the protocol buffer compiler',
)
_GENERATED_SCAN_LINES = 5

_ATTR_VENDORED = re.compile(r'^\s*(\S+)\s+.*linguist-(vendored|generated)(?!\s*=\s*false)')


class SkipLog:
    """Records every file the scanner declined to analyse, and why.

    Exists so a caller can print "N files skipped (unsupported: .kt, vendored:
    12)" instead of silently reporting a clean result on an unscanned repo.
    """

    def __init__(self):
        self.reasons = Counter()
        self.examples = {}

    def record(self, path, reason: str) -> None:
        self.reasons[reason] += 1
        self.examples.setdefault(reason, str(path))

    @property
    def total(self) -> int:
        return sum(self.reasons.values())

    def summary(self) -> str:
        """One-line human summary, or '' when nothing was skipped."""
        if not self.reasons:
            return ""
        parts = [f"{reason}: {n}" for reason, n in self.reasons.most_common()]
        return f"{self.total} file(s) skipped ({', '.join(parts)})"

    def to_dict(self) -> dict:
        return {"total": self.total, "by_reason": dict(self.reasons),
                "examples": dict(self.examples)}


def load_gitattributes(root) -> set:
    """Path patterns marked linguist-vendored / linguist-generated.

    Returns the raw patterns; `is_vendored` matches them against relative paths.
    """
    patterns = set()
    path = Path(root) / ".gitattributes"
    if not path.is_file():
        return patterns
    try:
        for line in path.read_text(errors="replace").splitlines():
            if line.strip().startswith('#'):
                continue
            m = _ATTR_VENDORED.match(line)
            if m:
                patterns.add(m.group(1).strip('/'))
    except OSError:
        pass
    return patterns


# A minified bundle averages hundreds of characters per line; hand-written
# source averages tens. Measured on Alamofire's docs/js: jquery.min.js averages
# 43 766 chars/line, lunr.min.js 4 918, while the hand-written jazzy.js averages
# 25 and the (vendored but unminified) typeahead.jquery.js averages 41.
_MINIFIED_AVG_LINE = 200

# `.min.js` / `.min.css` is the de-facto convention and what GitHub Linguist
# keys on. Checked alongside the shape test because a small minified file may
# not reach the average-length threshold.
_MINIFIED_SUFFIXES = ('.min.js', '.min.css', '-min.js', '.bundle.js', '.pack.js')


def looks_minified(path) -> bool:
    """True if the file is a machine-produced bundle rather than source.

    Alamofire ships jQuery and lunr under `docs/js/`, which sit in no
    recognisable vendor directory and carry no manifest — so they were analysed
    as the project's own code and produced duplicate-function findings against
    a library nobody in that repository wrote.
    """
    name = Path(path).name.lower()
    if any(name.endswith(sfx) for sfx in _MINIFIED_SUFFIXES):
        return True
    try:
        with open(path, 'r', errors='replace') as fh:
            head = [next(fh, '') for _ in range(50)]
    except OSError:
        return False
    lines = [l for l in head if l.strip()]
    if not lines:
        return False
    return (sum(len(l) for l in lines) / len(lines)) > _MINIFIED_AVG_LINE


def looks_generated(path) -> bool:
    """True if the file's opening lines carry a code-generator marker."""
    try:
        with open(path, 'r', errors='replace') as fh:
            head = "".join(next(fh, "") for _ in range(_GENERATED_SCAN_LINES)).lower()
    except OSError:
        return False
    return any(marker in head for marker in GENERATED_MARKERS)


def _matches_pattern(rel: str, pattern: str) -> bool:
    """Minimal gitattributes-style match: exact, prefix-dir, or fnmatch."""
    from fnmatch import fnmatch
    rel = rel.replace('\\', '/')
    pattern = pattern.replace('\\', '/')
    if rel == pattern or rel.startswith(pattern.rstrip('/') + '/'):
        return True
    return fnmatch(rel, pattern) or fnmatch(rel, pattern.rstrip('/') + '/*')


def classify(path, root, attr_patterns=None, extra_dirs=None):
    """Return (is_own_code, reason).

    `reason` is None when the file is the project's own code, otherwise a short
    label suitable for a skip report ('vendored', 'generated', 'gitattributes').
    """
    root = Path(root)
    p = Path(path)
    try:
        rel = str(p.relative_to(root))
    except ValueError:
        rel = p.name

    # Conclusive names, plus anything the project explicitly configured.
    conclusive = set(UNAMBIGUOUS_DIRS) | set(extra_dirs or ())
    if any(part in conclusive for part in p.parts):
        return False, "vendored"
    if any(part.endswith(UNAMBIGUOUS_DIR_SUFFIXES) for part in p.parts):
        return False, "generated bundle"

    # Suggestive names only count with corroboration; otherwise the file is
    # treated as the project's own code and analysed.
    if any(part in AMBIGUOUS_DIRS for part in p.parts):
        if _looks_like_dependency_dir(p, root):
            return False, "vendored"

    # Build-output names take their evidence from the root, not from inside.
    if any(part in BUILD_OUTPUT_DIRS for part in p.parts):
        if _has_build_manifest(root):
            return False, "build output"

    for pattern in (attr_patterns or ()):
        if _matches_pattern(rel, pattern):
            return False, "gitattributes"

    if looks_generated(p):
        return False, "generated"

    if looks_minified(p):
        return False, "minified"

    return True, None


def own_code_files(files, root, cfg=None, skip_log: SkipLog = None):
    """Filter `files` to the project's own code, recording exclusions.

    Config: `vendoring.extra_dirs` adds directories, `vendoring.enabled: false`
    disables exclusion entirely (analyse everything).
    """
    vcfg = (cfg or {}).get("vendoring", {})
    if vcfg.get("enabled", True) is False:
        return list(files)
    attr = load_gitattributes(root)
    extra = vcfg.get("extra_dirs") or []
    kept = []
    for f in files:
        own, reason = classify(f, root, attr, extra)
        if own:
            kept.append(f)
        elif skip_log is not None:
            skip_log.record(f, reason)
    return kept
