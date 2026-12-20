#!/usr/bin/env python3
"""
taint_engine — 2-Pass Compositional Cross-File Taint Analysis & Boundary Honesty Ledger.

Traces untrusted data across module/function boundaries in pure Python (zero CodeQL
DB build required) across Python and JS/TS repositories:
  Pass 1 (Per-file summaries):
    - Identifies taint sources (HTTP request params/body/headers, FastAPI/Flask/Express
      route handler parameters, CLI `sys.argv`, `input()`, `os.environ`).
    - Builds per-function summaries: `returns_source`, `param_to_return`, `param_to_sink`
      (CWE-89 SQLi, CWE-78 CMDi, CWE-918 SSRF, CWE-22 Path Traversal, CWE-95 Eval/Exec,
      CWE-79 XSS), honoring explicit framework sanitizers (`shlex.quote`, `html.escape`,
      `int()`, `float()`, `urllib.parse.quote`, parameterized SQL).
    - Records explicit **Boundary Honesty** warnings wherever dynamic constructs
      (`getattr`, `importlib`, `__import__`, raw ORM `.extra()`/`.raw()`, `pickle`,
      JS `Proxy`/`Reflect`) prevent complete static proof.
  Pass 2 (Bounded Inter-Procedural Stitching, depth <= 6):
    - Resolves imported module/symbol calls across files (`from service import f`,
      `service.f(x)`, JS/TS `import { f } from './service'`) and emits multi-hop taint
      findings with exact trace hops (`routes.py:12 -> service.py:8 -> db.py:15`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import gitignore_filter
from taint_python import (
    CallSite,
    FuncSummary,
    PY_SINK_META as _PY_SINK_META,
    expr_taint_info as _expr_taint_info,
    has_shell_true as _has_shell_true,
    is_dynamic_sql_arg as _is_dynamic_sql_arg,
    summarize_py_source as _summarize_py_source,
)

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    "dist", "build", ".eggs", "site-packages", ".tox", "target", "vendor",
}

_MAX_CALL_DEPTH = 6

__all__ = [
    "CallSite",
    "FuncSummary",
    "analyze_cross_file_taint",
    "_expr_taint_info",
    "_has_shell_true",
    "_is_dynamic_sql_arg",
]


# ── Lightweight JS/TS Pass-1 Summarizer (ES imports + function/sink extraction) ──
_JS_IMPORT_NAMED_RE = re.compile(
    r"""import\s*\{([^}]+)\}\s*from\s*['"]([^'"]+)['"]"""
)
_JS_IMPORT_NS_RE = re.compile(
    r"""import\s+(?:\*\s+as\s+)?([A-Za-z_$][\w$]*)\s+from\s*['"]([^'"]+)['"]"""
)
_JS_FUNC_RE = re.compile(
    r"""(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)\s*\{"""
)
_JS_ARROW_RE = re.compile(
    r"""(?:export\s+)?const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>\s*\{"""
)
_JS_BOUNDARY_RE = re.compile(r"\b(Reflect\.apply|new\s+Proxy|eval|new\s+Function)\b")
_JS_SOURCES_RE = re.compile(r"\b(req\.(?:query|body|params|headers)|location\.(?:search|hash)|process\.argv)\b")


_JS_PARAM_SINK_SPECS: tuple[tuple[str, str], ...] = (
    ("cmd", r"\b(?:exec|execSync|spawnSync)\s*\([^)]*\b(?:__PAT__)\b"),
    ("sql", r"\.(?:query|execute)\s*\([^)]*(?:\+|`[^`]*\$\{)[^)]*\b(?:__PAT__)\b"),
    ("xss", r"\.innerHTML\s*=\s*[^;]*\b(?:__PAT__)\b"),
    ("ssrf", r"\bfetch\s*\([^)]*\b(?:__PAT__)\b"),
    ("path", r"\bfs\.readFile(?:Sync)?\s*\([^)]*\b(?:__PAT__)\b"),
)


@dataclass
class _JsFileContext:
    """Shared context for Pass-1 JS/TS function summarization."""

    source: str
    lines: list[str]
    rel_path: str
    mod_stem: str
    imports: dict[str, tuple[str, str]]


def _parse_js_named_import(
    spec_block: str, target_mod: str, imports: dict[str, tuple[str, str]],
) -> None:
    """Parse one `import { a, b as c }` specifier list into `imports`."""
    for part in spec_block.split(","):
        tok = part.strip()
        if not tok:
            continue
        if " as " in tok:
            orig, alias = [s.strip() for s in tok.split(" as ", 1)]
            imports[alias] = (target_mod, orig)
        else:
            imports[tok] = (target_mod, tok)


def _extract_js_imports(source: str) -> dict[str, tuple[str, str]]:
    """Extract named and namespace ES module imports from JS/TS source."""
    imports: dict[str, tuple[str, str]] = {}
    for m in _JS_IMPORT_NAMED_RE.finditer(source):
        _parse_js_named_import(m.group(1), Path(m.group(2)).stem, imports)
    for m in _JS_IMPORT_NS_RE.finditer(source):
        imports[m.group(1)] = (Path(m.group(2)).stem, "")
    return imports


def _collect_js_boundaries(source: str, rel_path: str) -> list[dict[str, Any]]:
    """Detect JS/TS dynamic dispatch constructs that bound static call-graph analysis."""
    boundaries: list[dict[str, Any]] = []
    for idx, line in enumerate(source.splitlines(), 1):
        bm = _JS_BOUNDARY_RE.search(line)
        if bm:
            boundaries.append({
                "file": rel_path, "line": idx, "kind": "dynamic_dispatch",
                "symbol": bm.group(1),
                "detail": f"JS dynamic construct `{bm.group(1)}` bounds static call-graph guarantees.",
            })
    return boundaries


def _match_js_sink_kind(line: str, pat_any: str) -> str | None:
    """Return the first JS/TS sink kind matched on `line` for tracked variable pattern `pat_any`."""
    for kind, tmpl in _JS_PARAM_SINK_SPECS:
        if re.search(tmpl.replace("__PAT__", pat_any), line):
            return kind
    return None


def _trace_single_js_param(
    p_idx: int,
    pname: str,
    body_lines: list[str],
    start_line: int,
    summary: FuncSummary,
) -> None:
    """Trace one JS/TS parameter and its local aliases to sink calls inside a function body."""
    tracked = [pname]
    for l_off, bl in enumerate(body_lines):
        pat_any = "|".join(re.escape(t) for t in tracked)
        am = re.search(rf"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*[^;]*\b(?:{pat_any})\b", bl)
        if am and am.group(1) not in tracked:
            tracked.append(am.group(1))
            pat_any = "|".join(re.escape(t) for t in tracked)
        sink_kind = _match_js_sink_kind(bl, pat_any)
        if sink_kind:
            summary.param_to_sink.setdefault(p_idx, (sink_kind, start_line + l_off))


def _find_js_arg_taint(arg_txt: str, tainted_js_vars: dict[str, str]) -> str | None:
    """Return taint source label for a JS/TS call argument, if any."""
    direct = _JS_SOURCES_RE.search(arg_txt)
    if direct:
        return direct.group(1)
    for tv, tlbl in tainted_js_vars.items():
        if re.search(rf"\b{re.escape(tv)}\b", arg_txt):
            return tlbl
    return None


def _build_js_call_site(
    callee: str,
    lineno: int,
    raw_args: list[str],
    tainted_js_vars: dict[str, str],
    raw_params: list[str],
) -> CallSite | None:
    """Build a `CallSite` for a JS/TS imported call if any argument carries taint or param deps."""
    site = CallSite(callee=callee, line=lineno)
    for a_idx, arg_txt in enumerate(raw_args):
        tlbl = _find_js_arg_taint(arg_txt, tainted_js_vars)
        if tlbl:
            site.arg_taint_labels[a_idx] = tlbl
        for p_idx, pname in enumerate(raw_params):
            if pname and re.search(rf"\b{re.escape(pname)}\b", arg_txt):
                site.arg_param_deps.setdefault(a_idx, set()).add(p_idx)
    return site if (site.arg_taint_labels or site.arg_param_deps) else None


def _record_js_line_calls(
    bl: str,
    lineno: int,
    summary: FuncSummary,
    imports: dict[str, tuple[str, str]],
    tainted_js_vars: dict[str, str],
) -> None:
    """Extract calls to imported JS/TS helpers on one body line."""
    for imp_name in imports:
        cm = re.search(rf"\b{re.escape(imp_name)}(?:\.([A-Za-z_$][\w$]*))?\s*\(([^)]*)\)", bl)
        if not cm:
            continue
        callee = f"{imp_name}.{cm.group(1)}" if cm.group(1) else imp_name
        raw_args = [a.strip() for a in cm.group(2).split(",") if a.strip()]
        site = _build_js_call_site(callee, lineno, raw_args, tainted_js_vars, summary.params)
        if site is not None:
            summary.calls.append(site)


def _trace_js_calls(
    summary: FuncSummary,
    body_lines: list[str],
    start_line: int,
    imports: dict[str, tuple[str, str]],
) -> None:
    """Track tainted JS/TS source variables and record calls into imported helpers."""
    tainted_js_vars: dict[str, str] = {}
    for l_off, bl in enumerate(body_lines):
        sm = _JS_SOURCES_RE.search(bl)
        if sm:
            vm = re.search(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=", bl)
            if vm:
                tainted_js_vars[vm.group(1)] = sm.group(1)
        _record_js_line_calls(bl, start_line + l_off, summary, imports, tainted_js_vars)


def _summarize_js_function(match: re.Match[str], ctx: _JsFileContext) -> FuncSummary:
    """Summarize one matched JS/TS function or arrow function."""
    fname = match.group(1)
    raw_params = [p.strip().split(":")[0].split("=")[0].strip() for p in match.group(2).split(",") if p.strip()]
    start_line = ctx.source[:match.start()].count("\n") + 1
    body_lines = ctx.lines[start_line - 1 : min(len(ctx.lines), start_line + 60)]
    summary = FuncSummary(
        qual_key=f"{ctx.rel_path}::{fname}",
        file=ctx.rel_path,
        module=ctx.mod_stem,
        name=fname,
        line=start_line,
        params=raw_params,
    )
    for p_idx, pname in enumerate(raw_params):
        if pname and len(pname) >= 2:
            _trace_single_js_param(p_idx, pname, body_lines, start_line, summary)
    _trace_js_calls(summary, body_lines, start_line, ctx.imports)
    return summary


def _summarize_js_file(
    source: str, rel_path: str, mod_stem: str,
) -> tuple[list[FuncSummary], dict[str, tuple[str, str]], list[dict[str, Any]]]:
    """Summarize JS/TS functions, relative imports, sinks, and dynamic boundaries."""
    imports = _extract_js_imports(source)
    boundaries = _collect_js_boundaries(source, rel_path)
    ctx = _JsFileContext(
        source=source,
        lines=source.splitlines(),
        rel_path=rel_path,
        mod_stem=mod_stem,
        imports=imports,
    )
    summaries: list[FuncSummary] = []
    for regex in (_JS_FUNC_RE, _JS_ARROW_RE):
        for m in regex.finditer(source):
            summaries.append(_summarize_js_function(m, ctx))
    return summaries, imports, boundaries


def _resolve_callee(
    caller: FuncSummary,
    callee_name: str,
    file_imports: dict[str, dict[str, tuple[str, str]]],
    by_module_and_name: dict[tuple[str, str], FuncSummary],
    by_name: dict[str, list[FuncSummary]],
) -> FuncSummary | None:
    """Resolve `callee_name` called inside `caller.file` to a target `FuncSummary`."""
    imps = file_imports.get(caller.file, {})
    if "." in callee_name:
        head, tail = callee_name.split(".", 1)
        if head in imps:
            mod_stem, _ = imps[head]
            target = by_module_and_name.get((mod_stem, tail))
            if target:
                return target
        return by_module_and_name.get((head, tail))

    if callee_name in imps:
        mod_stem, orig_sym = imps[callee_name]
        target = by_module_and_name.get((mod_stem, orig_sym or callee_name))
        if target:
            return target

    # Same-file call first, then unambiguous cross-file symbol
    same = by_module_and_name.get((caller.module, callee_name))
    if same and same.qual_key != caller.qual_key:
        return same
    cands = [c for c in by_name.get(callee_name, []) if c.qual_key != caller.qual_key]
    return cands[0] if len(cands) == 1 else None


@dataclass
class _CallGraphIndex:
    """Lookup tables for Pass-2 cross-file callee resolution."""

    file_imports: dict[str, dict[str, tuple[str, str]]]
    by_mod_name: dict[tuple[str, str], FuncSummary]
    by_name: dict[str, list[FuncSummary]]


def _collect_pass1_summaries(
    tpath: Path,
) -> tuple[list[FuncSummary], dict[str, dict[str, tuple[str, str]]], list[dict[str, Any]], int]:
    """Run Pass-1 file scanning across Python and JS/TS files under `tpath`."""
    files = gitignore_filter.walk_files(
        tpath,
        extensions={".py", ".js", ".jsx", ".ts", ".tsx"},
        exclude_dirs=_EXCLUDE_DIRS,
        respect_gitignore=True,
    )
    summaries: list[FuncSummary] = []
    file_imports: dict[str, dict[str, tuple[str, str]]] = {}
    boundaries: list[dict[str, Any]] = []
    files_scanned = 0

    for fp in files:
        rel = fp.relative_to(tpath).as_posix()
        lower = rel.lower()
        if "test" in lower or "spec" in lower or "benchmark" in lower:
            continue
        try:
            source = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files_scanned += 1
        parsed = (
            _summarize_py_source(source, rel, fp.stem)
            if fp.suffix == ".py"
            else _summarize_js_file(source, rel, fp.stem)
        )
        if parsed is None:
            continue
        f_sums, f_imps, f_bounds = parsed
        file_imports[rel] = f_imps
        summaries.extend(f_sums)
        boundaries.extend(f_bounds)
    return summaries, file_imports, boundaries, files_scanned


def _build_call_graph_index(
    summaries: list[FuncSummary],
    file_imports: dict[str, dict[str, tuple[str, str]]],
) -> _CallGraphIndex:
    """Index Pass-1 function summaries by `(module, name)` and bare `name`."""
    by_mod_name: dict[tuple[str, str], FuncSummary] = {}
    by_name: dict[str, list[FuncSummary]] = {}
    for s in summaries:
        by_mod_name[(s.module, s.name)] = s
        by_name.setdefault(s.name, []).append(s)
    return _CallGraphIndex(file_imports=file_imports, by_mod_name=by_mod_name, by_name=by_name)


def _record_caller_sink_hops(
    caller_key: str,
    hop: str,
    caller_pidxs: set[int],
    callee_sink: tuple[str, list[str]],
    sink_chains: dict[tuple[str, int], tuple[str, list[str]]],
) -> bool:
    """Attach propagated sink chains onto `caller_pidxs`; return True if any chain was added."""
    skind, callee_hops = callee_sink
    changed = False
    for cpidx in caller_pidxs:
        key = (caller_key, cpidx)
        if key not in sink_chains:
            sink_chains[key] = (skind, [hop, *callee_hops])
            changed = True
    return changed


def _propagate_site_sinks(
    caller: FuncSummary,
    site: CallSite,
    index: _CallGraphIndex,
    sink_chains: dict[tuple[str, int], tuple[str, list[str]]],
) -> bool:
    """Propagate callee sink chains backward through one call site."""
    callee = _resolve_callee(caller, site.callee, index.file_imports, index.by_mod_name, index.by_name)
    if not callee:
        return False
    hop = f"{caller.file}:{site.line} ({caller.name})"
    changed = False
    for arg_idx, caller_pidxs in site.arg_param_deps.items():
        callee_sink = sink_chains.get((callee.qual_key, arg_idx))
        if not callee_sink or len(callee_sink[1]) >= _MAX_CALL_DEPTH:
            continue
        if _record_caller_sink_hops(caller.qual_key, hop, caller_pidxs, callee_sink, sink_chains):
            changed = True
    return changed


def _propagate_sink_chains(
    summaries: list[FuncSummary], index: _CallGraphIndex,
) -> dict[tuple[str, int], tuple[str, list[str]]]:
    """Iteratively propagate `param_to_sink` chains across call edges up to `_MAX_CALL_DEPTH`."""
    sink_chains: dict[tuple[str, int], tuple[str, list[str]]] = {}
    for s in summaries:
        for pidx, (skind, sline) in s.param_to_sink.items():
            sink_chains[(s.qual_key, pidx)] = (skind, [f"{s.file}:{sline} ({s.name})"])

    for _depth in range(_MAX_CALL_DEPTH):
        changed = False
        for caller in summaries:
            for site in caller.calls:
                if _propagate_site_sinks(caller, site, index, sink_chains):
                    changed = True
        if not changed:
            break
    return sink_chains


def _build_taint_finding(
    caller: FuncSummary,
    site: CallSite,
    src_label: str,
    skind: str,
    full_hops: list[str],
) -> dict[str, Any]:
    """Construct a normalized cross-file taint finding dictionary."""
    distinct_files = {h.split(":", 1)[0] for h in full_hops}
    cwe, owasp, title, fix = _PY_SINK_META[skind]
    trace_str = " -> ".join(full_hops)
    return {
        "severity": "high",
        "category": "security",
        "rule_id": f"repo-guard/taint/cross-file-{skind}",
        "cwe": cwe,
        "owasp": owasp,
        "file": caller.file,
        "line": site.line,
        "confidence": 0.88,
        "message": (
            f"{title}: untrusted {src_label} flows across {len(distinct_files)} files "
            f"({trace_str})"
        ),
        "remediation": f"{fix} Trace: {trace_str}",
        "_from": "taint",
    }


def _collect_site_findings(
    caller: FuncSummary,
    site: CallSite,
    index: _CallGraphIndex,
    sink_chains: dict[tuple[str, int], tuple[str, list[str]]],
    emitted: set[tuple[str, int, str]],
) -> list[dict[str, Any]]:
    """Emit deduplicated multi-file taint findings originating from one call site."""
    callee = _resolve_callee(caller, site.callee, index.file_imports, index.by_mod_name, index.by_name)
    if not callee:
        return []
    hits: list[dict[str, Any]] = []
    for arg_idx, src_label in site.arg_taint_labels.items():
        callee_sink = sink_chains.get((callee.qual_key, arg_idx))
        if not callee_sink:
            continue
        skind, callee_hops = callee_sink
        full_hops = [f"{caller.file}:{site.line} ({caller.name})", *callee_hops]
        if len({h.split(":", 1)[0] for h in full_hops}) < 2:
            continue  # intra-file already handled by security_rules
        dedup = (caller.file, site.line, skind)
        if dedup in emitted:
            continue
        emitted.add(dedup)
        hits.append(_build_taint_finding(caller, site, src_label, skind, full_hops))
    return hits


def _emit_cross_file_findings(
    summaries: list[FuncSummary],
    index: _CallGraphIndex,
    sink_chains: dict[tuple[str, int], tuple[str, list[str]]],
) -> list[dict[str, Any]]:
    """Emit all cross-file taint findings where an untrusted source spans >= 2 files."""
    findings: list[dict[str, Any]] = []
    emitted: set[tuple[str, int, str]] = set()
    for caller in summaries:
        for site in caller.calls:
            findings.extend(_collect_site_findings(caller, site, index, sink_chains, emitted))
    return findings


def _summarize_boundary_honesty(boundaries: list[dict[str, Any]], files_scanned: int) -> dict[str, Any]:
    """Compute static coverage and categorized boundary-honesty ledger."""
    boundary_files = len({b["file"] for b in boundaries})
    coverage_pct = round(
        ((files_scanned - boundary_files) / files_scanned * 100.0) if files_scanned else 100.0,
        1,
    )
    by_kind: dict[str, int] = {}
    for b in boundaries:
        by_kind[b["kind"]] = by_kind.get(b["kind"], 0) + 1
    return {
        "static_coverage_pct": coverage_pct,
        "files_with_boundaries": boundary_files,
        "total_warnings": len(boundaries),
        "by_kind": by_kind,
        "warnings": boundaries[:40],
    }


def analyze_cross_file_taint(root: Path | str) -> dict[str, Any]:
    """Run 2-pass compositional cross-file taint analysis + Boundary Honesty audit."""
    tpath = Path(root).expanduser().resolve()
    summaries, file_imports, boundaries, files_scanned = _collect_pass1_summaries(tpath)
    index = _build_call_graph_index(summaries, file_imports)
    sink_chains = _propagate_sink_chains(summaries, index)
    findings = _emit_cross_file_findings(summaries, index, sink_chains)
    return {
        "files_scanned": files_scanned,
        "functions_summarized": len(summaries),
        "cross_file_findings": findings,
        "boundary_honesty": _summarize_boundary_honesty(boundaries, files_scanned),
    }
