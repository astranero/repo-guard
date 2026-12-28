#!/usr/bin/env python3
"""
ai_appsec — Deterministic OWASP LLM Top 10 & Agentic Top 10 (ASI01-ASI10) Static Dataflow Analyzer.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

import gitignore_filter

_EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build",
    ".eggs", "site-packages", ".tox", "target", "vendor", ".pytest_cache", ".mypy_cache",
}
_PY_EXTS, _JS_EXTS, _CFG_EXTS = {".py"}, {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}, {".json", ".yml", ".yaml", ".toml"}

_LLM_API_SUFFIXES = ("chat.completions.create", "completions.create", "responses.create", "messages.create", "litellm.completion", "litellm.acompletion")
_LLM_BARE_CALLS = frozenset({"completion", "acompletion"})
_LLM_INVOKE_METHODS = frozenset({"invoke", "ainvoke", "run", "run_sync", "kickoff", "generate_reply", "run_stream"})
_LLM_RECEIVER_HINTS = ("llm", "agent", "chain", "model", "chat", "crew", "graph", "assistant", "bot", "openai", "anthropic", "claude", "gemini", "mistral", "cohere", "bedrock", "vertex", "ollama", "litellm", "executor", "runnable", "planner", "supervisor", "prompt")
_NON_LLM_RECEIVERS = frozenset({"subprocess", "asyncio", "uvicorn", "app", "server", "cli", "pytest", "unittest", "os", "sys", "shutil", "re", "http", "socket", "threading", "multiprocessing", "concurrent", "cmd", "git", "proc", "sh", "db", "cursor", "conn", "session", "pool", "loop", "task", "thread", "process", "pipeline", "step", "check", "test"})
_TEST_DIRS = frozenset({"test", "tests", "__tests__", "spec", "specs"})
_RETRIEVER_HINTS = ("retriever", "vector", "store", "index", "collection", "db", "memory", "pinecone", "chroma", "qdrant")
_CLIENT_CTORS = frozenset({"OpenAI", "AsyncOpenAI", "Anthropic", "AsyncAnthropic", "AzureOpenAI", "ChatOpenAI", "ChatAnthropic"})

_EXT_SOURCE_CALLS = frozenset({
    "similarity_search", "similarity_search_with_score", "max_marginal_relevance_search", "get_relevant_documents",
    "fetch", "call_tool", "read_email", "get_email", "fetch_email", "fetch_emails",
    "read_webpage", "scrape", "get_issue", "read_issue", "load_document", "read_document", "urlopen",
})
_EXT_SOURCE_PREFIXES = ("requests.get", "requests.post", "httpx.get", "httpx.post", "urllib.request.urlopen", "vector_store.query", "vectorstore.query", "collection.query", "index.query")
_QUARANTINE_CALLS = frozenset({"quarantine", "sanitize_prompt", "escape_prompt", "wrap_untrusted", "delimit_untrusted", "format_untrusted", "format_untrusted_context", "strip_prompt_injection"})
_OUTPUT_SANITIZERS = frozenset({
    "model_validate", "model_validate_json", "parse_obj", "parse_raw", "validate_python", "validate_json",
    "validate_strings", "validate_schema", "shlex.quote", "quote", "html.escape", "escape", "bleach.clean",
    "int", "float", "bool", "UUID", "basename", "os.path.basename",
})
_SCHEMA_VALIDATE_CALLS = frozenset({"validate", "jsonschema.validate", "validate_schema", "model_validate", "validate_python"})

_CMD_SINKS = frozenset({"os.system", "os.popen", "subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output", "subprocess.check_call"})
_EVAL_SINKS, _SQL_METHODS = frozenset({"eval", "exec", "compile"}), frozenset({"execute", "executemany", "executescript", "raw"})
_PATH_SINKS = frozenset({"os.path.join", "Path", "pathlib.Path", "open", "os.remove", "os.unlink", "shutil.rmtree"})
_HTML_SINKS = frozenset({"Markup", "markupsafe.Markup", "render_template_string", "HTMLResponse", "HttpResponse", "Template"})
_HTTP_SINKS = frozenset({
    "requests.get", "requests.post", "requests.put", "requests.delete", "requests.patch", "requests.request",
    "httpx.get", "httpx.post", "httpx.put", "httpx.delete", "httpx.patch", "httpx.request", "urllib.request.urlopen", "urlopen",
})
_NON_SQL_SINK_TABLE = ((_EVAL_SINKS, "CWE-95", "code execution"), (_CMD_SINKS, "CWE-78", "OS command execution"), (_PATH_SINKS, "CWE-22", "filesystem path"), (_HTML_SINKS, "CWE-79", "unescaped HTML/template"), (_HTTP_SINKS, "CWE-918", "outbound HTTP request"))
_MEMORY_WRITE_METHODS = frozenset({"upsert", "add_documents", "add_texts", "add_records", "save_memory", "add_memory", "save_context", "store_memory", "put_memory", "insert_documents"})
_SCOPE_KEYS = frozenset({"namespace", "tenant_id", "tenant", "metadata", "metadatas", "user_id", "scope", "partition"})
_TOOL_DECORATORS = frozenset({"tool", "tool_plain", "function_tool", "kernel_function"})
_DESTRUCTIVE_HTTP = frozenset({"requests.post", "requests.put", "requests.delete", "requests.patch", "httpx.post", "httpx.put", "httpx.delete", "httpx.patch"})
_DESTRUCTIVE_FS = frozenset({"os.remove", "os.unlink", "os.rmdir", "shutil.rmtree"})
_DESTRUCTIVE_SQL_RE = re.compile(r"\b(?:DELETE\s+FROM|DROP\s+(?:TABLE|DATABASE)|TRUNCATE\s+TABLE|ALTER\s+TABLE)\b", re.I)
_HITL_TOKENS = ("confirm", "approval", "hitl", "require_approval", "requires_approval", "interrupt", "human_approval", "ask_user", "approved")
_VALIDATION_TOKENS = ("model_validate", "typeadapter", "validate_args", "validate_input", "validate_params", "is_relative_to", "allowlist", "allowed_")
_LOOP_BOUND_NAMES = frozenset({"max_iterations", "recursion_limit", "max_steps", "max_turns", "max_iter", "max_retries", "max_loops"})
_TOKEN_LIMIT_KWS = frozenset({"max_tokens", "max_output_tokens", "max_completion_tokens"})
_AGENT_RUNNER_NAMES = frozenset({"AgentExecutor", "create_react_agent"})

_WILDCARD_CFG_RE = re.compile(
    r"""(?:"?(?:permissions|scopes|tools|allowed_tools)"?\s*[:=]\s*(?:\[\s*["'](?:\*|admin:\*|all)["']\s*\]|["'](?:\*|admin:\*)["'])|"""
    r"""\b(?:allow_all_tools|auto_approve|bypass_permissions)\s*[:=]\s*(?:True|true)\b|"""
    r""""?role"?\s*[:=]\s*["'](?:superadmin|root_admin|admin:\*)["'])""",
)
_STATIC_ADMIN_TOKEN_RE = re.compile(
    r"""(?:"?(?:admin_token|service_token|agent_token|mcp_token|bearer_token)"?\s*[:=]\s*["']([A-Za-z0-9._-]{12,})["']|"""
    r"""Bearer\s+(?:sk-|ghp_|admin_[A-Za-z0-9_-]{8,}|eyJ[A-Za-z0-9_-]{12,}))""",
)
_PLACEHOLDER_RE = re.compile(r"(?:example|dummy|placeholder|changeme|your_|test_|fake|mock|xxxx|\$\{)", re.I)

_JS_EXT_ASSIGN_RE = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*(?:await\s+)?(?:fetch|[\w.]+\.(?:similaritySearch|query|callTool|readEmail))\s*\(")
_JS_LLM_ASSIGN_RE = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*(?:await\s+)?[\w.]*(?:completions\.create|messages\.create|responses\.create|generateText|llm\.invoke)\s*\(")
_JS_LLM_CALL_RE = re.compile(r"\b[\w.]*(?:chat\.completions\.create|responses\.create|messages\.create)\s*\(\s*\{([^;]{0,400})\}", re.S)
_JS_SINK_RE = re.compile(r"(?:\b(?:eval|execSync|exec)\s*\(|\.(?:innerHTML|outerHTML)\s*=|\bdangerouslySetInnerHTML\b|\.(?:query|execute)\s*\(\s*`[^`]*\$\{)")
_JS_MEM_RE = re.compile(r"\.(?:upsert|addDocuments|addTexts|saveMemory)\s*\(([^)]{0,240})\)")
_JS_SANITIZER_RE = re.compile(r"\b(?:safeParse|parse|DOMPurify\.sanitize|escapeHtml|sanitizePrompt|wrapUntrusted)\s*\(")
_JS_PROMPT_SINK_RE = re.compile(r"(?:\b(?:prompt|system|messages|content|instruction|template)\b|completions\.create|messages\.create|responses\.create|generateText|\.invoke\s*\()", re.I)
_MEM_RECEIVER_HINTS = ("mem", "vec", "rag", "chroma", "pinecone", "qdrant", "weaviate", "milvus", "faiss", "store", "index", "collection", "embed", "retriever", "knowledge", "kb")
_GENERIC_MEM_METHODS = frozenset({"upsert", "add_records", "add_texts"})


def _finding(rule_id: str, cwe: str, owasp: str, message: str, loc: tuple[str, int], **extra: Any) -> dict[str, Any]:
    return {
        "severity": extra.get("severity", "high"), "category": "ai_appsec", "rule_id": rule_id,
        "cwe": cwe, "owasp": owasp, "message": message, "file": loc[0], "line": loc[1],
        "confidence": extra.get("confidence", 0.92),
        "remediation": extra.get("remediation", "Apply strict validation, structural separation, and explicit execution bounds."),
    }


def _dotted(node: ast.AST) -> str:
    parts: list[str] = []
    cur: ast.AST | None = node
    while isinstance(cur, (ast.Attribute, ast.Call)):
        if isinstance(cur, ast.Call):
            cur = cur.func
        else:
            parts.append(cur.attr)
            cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _kwmap(call: ast.Call) -> dict[str, ast.AST]:
    return {kw.arg: kw.value for kw in call.keywords if kw.arg}


def _is_direct_llm_api(cname: str) -> bool:
    return cname in _LLM_BARE_CALLS or any(cname.endswith(suf) for suf in _LLM_API_SUFFIXES)


def _is_llm_call(cname: str) -> bool:
    if _is_direct_llm_api(cname):
        return True
    parts = [p for p in cname.split(".") if p]
    if not parts:
        return False
    short = parts[-1]
    if short not in _LLM_INVOKE_METHODS:
        return False
    low = cname.lower()
    if any(h in low for h in _RETRIEVER_HINTS) or any(p.lower() in _NON_LLM_RECEIVERS for p in parts[:-1]):
        return False
    if short == "run":
        return any(h in low for h in _LLM_RECEIVER_HINTS)
    return True


def _is_external_source_call(cname: str) -> bool:
    short = cname.split(".")[-1] if cname else ""
    if short in _EXT_SOURCE_CALLS or any(cname.startswith(p) or cname.endswith(p) for p in _EXT_SOURCE_PREFIXES):
        return True
    return short in ("invoke", "ainvoke", "query") and any(h in cname.lower() for h in _RETRIEVER_HINTS)


def _is_output_sanitizer(cname: str) -> bool:
    short = cname.split(".")[-1] if cname else ""
    return cname in _OUTPUT_SANITIZERS or short in _OUTPUT_SANITIZERS


def _is_quarantine_call(cname: str) -> bool:
    short = cname.split(".")[-1] if cname else ""
    return cname in _QUARANTINE_CALLS or short in _QUARANTINE_CALLS


def _is_llm_attr_node(node: ast.AST) -> bool:
    if not isinstance(node, ast.Attribute):
        return False
    if node.attr == "output_text":
        return True
    if node.attr == "content" and isinstance(node.value, ast.Attribute) and node.value.attr == "message":
        return ".choices[" in ast.unparse(node.value)
    return False


def _call_taint_label(call: ast.Call, sanitizer_fn: Any, detect_llm_attr: bool) -> tuple[bool, str | None]:
    cname = _dotted(call.func)
    if sanitizer_fn(cname):
        return True, None
    if detect_llm_attr and _is_llm_call(cname):
        return True, cname
    if not detect_llm_attr and _is_external_source_call(cname):
        return True, cname
    return False, None


def _expr_taint(node: ast.AST | None, tainted: dict[str, str], *, sanitizer_fn: Any, detect_llm_attr: bool = False) -> str | None:
    if node is None or isinstance(node, ast.Constant):
        return None
    if isinstance(node, ast.Name):
        return tainted.get(node.id)
    if isinstance(node, ast.Call):
        handled, label = _call_taint_label(node, sanitizer_fn, detect_llm_attr)
        if handled:
            return label
    if detect_llm_attr and _is_llm_attr_node(node):
        return "LLM response"
    return next((hit for ch in ast.iter_child_nodes(node) if (hit := _expr_taint(ch, tainted, sanitizer_fn=sanitizer_fn, detect_llm_attr=detect_llm_attr))), None)


def _is_interpolated_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return True
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format"


def _extract_assigned_names(target: ast.AST) -> list[str]:
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [elt.id for elt in target.elts if isinstance(elt, ast.Name)]
    return []


def _check_sql_sink(call: ast.Call, cname: str, llm_tainted: dict[str, str], rel: str) -> dict[str, Any] | None:
    short = cname.split(".")[-1] if cname else ""
    if short not in _SQL_METHODS or not call.args or isinstance(call.args[0], ast.Constant):
        return None
    src = _expr_taint(call.args[0], llm_tainted, sanitizer_fn=_is_output_sanitizer, detect_llm_attr=True)
    if not src:
        return None
    return _finding("repo-guard/ai-appsec/improper-output-handling", "CWE-89", "LLM05:2025 / ASI05:2026", f"Untrusted LLM output ({src}) flows into dynamic SQL '{cname}()'", (rel, getattr(call, "lineno", 0)), remediation="Use parameterized SQL queries or validate via Pydantic `model_validate()`.")


def _check_non_sql_sink(call: ast.Call, cname: str, llm_tainted: dict[str, str], rel: str) -> dict[str, Any] | None:
    match = next(((cwe, lbl) for names, cwe, lbl in _NON_SQL_SINK_TABLE if cname in names), None)
    if not match:
        return None
    cwe, label = match
    for arg in list(call.args) + [kw.value for kw in call.keywords]:
        src = _expr_taint(arg, llm_tainted, sanitizer_fn=_is_output_sanitizer, detect_llm_attr=True)
        if src:
            return _finding("repo-guard/ai-appsec/improper-output-handling", cwe, "LLM05:2025 / ASI05:2026", f"Untrusted LLM output ({src}) flows into {label} sink '{cname}()'", (rel, getattr(call, "lineno", 0)), remediation="Validate LLM output with Pydantic `model_validate()` / `TypeAdapter` or escape via `shlex.quote`/`html.escape`.")
    return None


def _prompt_injection_hit(node: ast.AST, ext_tainted: dict[str, str], interp_ext: dict[str, str]) -> str | None:
    if isinstance(node, ast.Call) and _is_quarantine_call(_dotted(node.func)):
        return None
    if isinstance(node, ast.Name) and node.id in interp_ext:
        return interp_ext[node.id]
    if _is_interpolated_expr(node):
        return _expr_taint(node, ext_tainted, sanitizer_fn=_is_quarantine_call)
    return next((hit for ch in ast.iter_child_nodes(node) if (hit := _prompt_injection_hit(ch, ext_tainted, interp_ext))), None)


def _check_indirect_prompt_injection(call: ast.Call, ext_tainted: dict[str, str], interp_ext: dict[str, str], rel: str) -> dict[str, Any] | None:
    cname = _dotted(call.func)
    is_tpl = cname.endswith(("ChatPromptTemplate.from_template", "ChatPromptTemplate.from_messages", "PromptTemplate.from_template"))
    if not (_is_llm_call(cname) or is_tpl):
        return None
    for node in list(call.args) + [kw.value for kw in call.keywords]:
        hit = _prompt_injection_hit(node, ext_tainted, interp_ext)
        if hit:
            return _finding("repo-guard/ai-appsec/indirect-prompt-injection", "CWE-74", "LLM01:2025 / ASI01:2026", f"Indirect prompt injection risk: untrusted context from '{hit}' interpolated directly into '{cname}()'", (rel, getattr(call, "lineno", 0)), remediation="Separate untrusted context from system instructions using explicit quarantine/delimiters (e.g., `wrap_untrusted()`).")
    return None


def _has_scope_dict_key(call: ast.Call) -> bool:
    return any(isinstance(k, ast.Constant) and str(k.value) in _SCOPE_KEYS for node in ast.walk(call) if isinstance(node, ast.Dict) for k in node.keys)


def _has_memory_scope(call: ast.Call) -> bool:
    has_kw = any(kw.arg in _SCOPE_KEYS and not (isinstance(kw.value, ast.Constant) and kw.value.value in (None, "")) for kw in call.keywords)
    return has_kw or _has_scope_dict_key(call)


def _check_memory_poisoning(call: ast.Call, rel: str) -> dict[str, Any] | None:
    cname = _dotted(call.func)
    short = cname.split(".")[-1] if cname else ""
    if short not in _MEMORY_WRITE_METHODS:
        return None
    recv = cname.rsplit(".", 1)[0].lower() if "." in cname else ""
    if (short in _GENERIC_MEM_METHODS and not any(h in recv for h in _MEM_RECEIVER_HINTS)) or _has_memory_scope(call):
        return None
    if not any(not isinstance(a, ast.Constant) for a in (*call.args, *(kw.value for kw in call.keywords))):
        return None
    return _finding("repo-guard/ai-appsec/memory-rag-poisoning", "CWE-20", "ASI06:2026", f"Unscoped memory/RAG store write '{cname}()' lacks namespace/tenant_id/metadata isolation", (rel, getattr(call, "lineno", 0)), remediation="Pass explicit `namespace=`, `tenant_id=`, or provenance `metadata=` when persisting documents/memories.")


def _set_or_clear(mapping: dict[str, str], names: list[str], label: str | None) -> None:
    for name in names:
        if label:
            mapping[name] = label
        else:
            mapping.pop(name, None)


def _merge_taint_names(names: list[str], llm_src: str | None, ext_src: str | None, state: dict[str, dict[str, str]]) -> None:
    for n in names:
        if llm_src:
            state["llm"][n] = llm_src
        if ext_src:
            state["ext"][n] = state["interp"][n] = ext_src


def _propagate_expr_to_names(val: ast.AST, names: list[str], state: dict[str, dict[str, str]], *, merge: bool = False) -> None:
    if not names:
        return
    llm_src = _expr_taint(val, state["llm"], sanitizer_fn=_is_output_sanitizer, detect_llm_attr=True)
    ext_src = _expr_taint(val, state["ext"], sanitizer_fn=_is_quarantine_call)
    if merge:
        _merge_taint_names(names, llm_src, ext_src, state)
        return
    _set_or_clear(state["llm"], names, llm_src)
    _set_or_clear(state["ext"], names, ext_src)
    is_interp = bool(ext_src and (_is_interpolated_expr(val) or (isinstance(val, ast.Name) and val.id in state["interp"])))
    _set_or_clear(state["interp"], names, ext_src if is_interp else None)


def _update_taint_for_stmt(stmt: ast.stmt, state: dict[str, dict[str, str]]) -> None:
    if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None:
        targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
        _propagate_expr_to_names(stmt.value, [n for t in targets for n in _extract_assigned_names(t)], state)
    elif isinstance(stmt, ast.AugAssign):
        _propagate_expr_to_names(stmt.value, _extract_assigned_names(stmt.target), state, merge=True)
    elif isinstance(stmt, (ast.For, ast.AsyncFor)):
        _propagate_expr_to_names(stmt.iter, _extract_assigned_names(stmt.target), state)
    elif isinstance(stmt, (ast.With, ast.AsyncWith)):
        for item in stmt.items:
            if item.optional_vars is not None:
                _propagate_expr_to_names(item.context_expr, _extract_assigned_names(item.optional_vars), state)


def _clear_validated_vars(call: ast.Call, llm_tainted: dict[str, str]) -> None:
    cname = _dotted(call.func)
    short = cname.split(".")[-1] if cname else ""
    if cname in _SCHEMA_VALIDATE_CALLS or short in _SCHEMA_VALIDATE_CALLS:
        for arg in call.args:
            if isinstance(arg, ast.Name):
                llm_tainted.pop(arg.id, None)


def _iter_ordered_stmts(stmts: list[ast.stmt]) -> list[ast.stmt]:
    ordered: list[ast.stmt] = []
    for stmt in stmts:
        ordered.append(stmt)
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for attr in ("body", "orelse", "finalbody"):
            sub = getattr(stmt, attr, None)
            if isinstance(sub, list):
                ordered.extend(_iter_ordered_stmts(sub))
        for handler in getattr(stmt, "handlers", None) or ():
            ordered.extend(_iter_ordered_stmts(handler.body))
    return ordered


def _direct_calls(node: ast.AST) -> list[ast.Call]:
    calls: list[ast.Call] = []
    stack = list(ast.iter_child_nodes(node))
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.stmt, ast.ExceptHandler)):
            continue
        if isinstance(cur, ast.Call):
            calls.append(cur)
        stack.extend(ast.iter_child_nodes(cur))
    return calls


def _analyze_stmt_block(stmts: list[ast.stmt], rel: str, findings: list[dict[str, Any]], state: dict[str, dict[str, str]]) -> None:
    for stmt in _iter_ordered_stmts(stmts):
        _update_taint_for_stmt(stmt, state)
        for sub in _direct_calls(stmt):
            _clear_validated_vars(sub, state["llm"])
            cname = _dotted(sub.func)
            for hit in (
                _check_indirect_prompt_injection(sub, state["ext"], state["interp"], rel),
                _check_sql_sink(sub, cname, state["llm"], rel),
                _check_non_sql_sink(sub, cname, state["llm"], rel),
                _check_memory_poisoning(sub, rel),
            ):
                if hit:
                    findings.append(hit)


def _is_tool_decorated(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return any(_dotted(dec.func if isinstance(dec, ast.Call) else dec).split(".")[-1] in _TOOL_DECORATORS for dec in fn.decorator_list)


def _find_destructive_op(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, int] | None:
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        cname = _dotted(node.func)
        short = cname.split(".")[-1] if cname else ""
        if cname in _CMD_SINKS or cname in _DESTRUCTIVE_FS or cname in _DESTRUCTIVE_HTTP or short == "unlink":
            return cname, getattr(node, "lineno", fn.lineno)
        if short in _SQL_METHODS and node.args and _DESTRUCTIVE_SQL_RE.search(ast.unparse(node.args[0])):
            return f"{cname}(destructive SQL)", getattr(node, "lineno", fn.lineno)
    return None


def _dec_has_hitl_kw(dec: ast.AST) -> bool:
    if not isinstance(dec, ast.Call):
        return False
    return any(kw.arg and any(t in kw.arg.lower() for t in _HITL_TOKENS) and not (isinstance(kw.value, ast.Constant) and kw.value.value is False) for kw in dec.keywords)


def _node_is_guard(node: ast.AST, guard_tokens: tuple[str, ...]) -> bool:
    if isinstance(node, ast.Call):
        return any(t in _dotted(node.func).lower() for t in guard_tokens)
    if isinstance(node, ast.If):
        syms = [s.id.lower() for s in ast.walk(node.test) if isinstance(s, ast.Name)] + [s.attr.lower() for s in ast.walk(node.test) if isinstance(s, ast.Attribute)]
        return any(t in sym for sym in syms for t in guard_tokens)
    return False


def _has_real_hitl_or_validation_guard(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    guard_tokens = _HITL_TOKENS + _VALIDATION_TOKENS
    return any(_dec_has_hitl_kw(d) for d in fn.decorator_list) or any(_node_is_guard(n, guard_tokens) for n in ast.walk(fn))


def _check_excessive_agency_tools(tree: ast.AST, rel: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not _is_tool_decorated(node):
            continue
        if _has_real_hitl_or_validation_guard(node):
            continue
        op = _find_destructive_op(node)
        if op:
            findings.append(_finding(
                "repo-guard/ai-appsec/excessive-agency-tool", "CWE-269", "ASI02:2026",
                f"Excessive agency: tool '{node.name}' executes destructive/mutating '{op[0]}' without HITL approval or validation",
                (rel, op[1]),
                remediation="Require explicit HITL approval (`require_approval()`/`interrupt()`) or strict schema/allowlist validation.",
            ))
    return findings


def _while_true_has_bound(loop: ast.While) -> bool:
    if any(b in ast.unparse(loop) for b in _LOOP_BOUND_NAMES):
        return True
    has_aug = any(isinstance(n, ast.AugAssign) and isinstance(n.op, ast.Add) for n in ast.walk(loop))
    has_cmp = any(isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and any(isinstance(b, (ast.Break, ast.Return)) for b in n.body) for n in ast.walk(loop))
    return has_aug and has_cmp


def _has_runner_bound(call: ast.Call) -> bool:
    kwargs = _kwmap(call)
    if any(k in kwargs for k in _LOOP_BOUND_NAMES):
        return True
    cfg_node = kwargs.get("config")
    return bool(cfg_node and any(b in ast.unparse(cfg_node) for b in _LOOP_BOUND_NAMES))


def _collect_clients_with_timeout(tree: ast.AST) -> set[str]:
    clients: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            if _dotted(node.value.func).split(".")[-1] in _CLIENT_CTORS and "timeout" in _kwmap(node.value):
                clients.update(n for t in node.targets for n in _extract_assigned_names(t))
    return clients


def _check_unbounded_while(node: ast.While, rel: str) -> dict[str, Any] | None:
    if not (isinstance(node.test, ast.Constant) and node.test.value is True):
        return None
    calls_ai = any(isinstance(c, ast.Call) and (_is_llm_call(_dotted(c.func)) or _dotted(c.func).endswith("call_tool")) for c in ast.walk(node))
    if not calls_ai or _while_true_has_bound(node):
        return None
    return _finding("repo-guard/ai-appsec/unbounded-agent-loop", "CWE-835", "LLM10:2025 / ASI08:2026", "Unbounded `while True:` loop invokes LLM/tool calls without `max_iterations` or `max_steps` cap", (rel, node.lineno), remediation="Replace with a bounded loop or enforce `max_iterations`/`max_steps`.")


def _check_runner_bound(call: ast.Call, cname: str, rel: str, has_state_graph: bool) -> dict[str, Any] | None:
    short = cname.split(".")[-1] if cname else ""
    is_runner = short in _AGENT_RUNNER_NAMES or (has_state_graph and short in ("invoke", "ainvoke"))
    if not is_runner or _has_runner_bound(call):
        return None
    return _finding("repo-guard/ai-appsec/unbounded-agent-loop", "CWE-835", "LLM10:2025 / ASI08:2026", f"Agent runner '{cname}()' lacks `max_iterations`/`recursion_limit`/`max_steps` bound", (rel, call.lineno), severity="medium", remediation="Pass `max_iterations=` or `config={'recursion_limit': N}`.")


def _check_llm_api_bounds(call: ast.Call, cname: str, rel: str, timed_clients: set[str]) -> dict[str, Any] | None:
    if not _is_direct_llm_api(cname):
        return None
    kwargs = _kwmap(call)
    missing_tok = not any(k in kwargs for k in _TOKEN_LIMIT_KWS)
    missing_to = "timeout" not in kwargs and cname.split(".")[0] not in timed_clients
    if not (missing_tok or missing_to):
        return None
    gaps = [g for g, flag in (("max_tokens/max_output_tokens", missing_tok), ("timeout", missing_to)) if flag]
    return _finding("repo-guard/ai-appsec/unbounded-llm-call", "CWE-770", "LLM10:2025", f"LLM API call '{cname}()' omits {' and '.join(gaps)}", (rel, call.lineno), severity="medium", remediation="Set explicit `max_tokens`/`max_output_tokens` and `timeout` on every LLM request.")


def _check_unbounded_consumption(tree: ast.AST, rel: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    timed_clients = _collect_clients_with_timeout(tree)
    has_graph = any(isinstance(n, ast.Call) and _dotted(n.func).endswith("StateGraph") for n in ast.walk(tree))
    for node in ast.walk(tree):
        if isinstance(node, ast.While):
            hit = _check_unbounded_while(node, rel)
            if hit:
                findings.append(hit)
        elif isinstance(node, ast.Call):
            cname = _dotted(node.func)
            for hit in (_check_runner_bound(node, cname, rel, has_graph), _check_llm_api_bounds(node, cname, rel, timed_clients)):
                if hit:
                    findings.append(hit)
    return findings


def _scan_identity_abuse_text(source: str, rel: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for line_no, line in enumerate(source.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//")):
            continue
        if _WILDCARD_CFG_RE.search(line):
            findings.append(_finding("repo-guard/ai-appsec/excessive-agent-identity", "CWE-250", "ASI03:2026 / ASI07:2026", "Wildcard or over-privileged admin scope/auto-approve setting in agent configuration", (rel, line_no), remediation="Scope agent permissions to least-privilege allowlisted tools and disable `auto_approve`."))
        tok_m = _STATIC_ADMIN_TOKEN_RE.search(line)
        if tok_m and not _PLACEHOLDER_RE.search(tok_m.group(0)):
            findings.append(_finding("repo-guard/ai-appsec/excessive-agent-identity", "CWE-798", "ASI03:2026 / ASI07:2026", "Static hardcoded admin/agent credential detected in agent configuration", (rel, line_no), remediation="Use short-lived scoped OAuth/OIDC tokens injected via environment or secret manager."))
    return findings


def _scan_python_file(source: str, rel: str) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    findings: list[dict[str, Any]] = []
    mod_state: dict[str, dict[str, str]] = {"ext": {}, "interp": {}, "llm": {}}
    top_stmts = [s for s in tree.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    _analyze_stmt_block(top_stmts, rel, findings, mod_state)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_state = {k: dict(v) for k, v in mod_state.items()}
            _analyze_stmt_block(node.body, rel, findings, fn_state)
    findings.extend(_check_excessive_agency_tools(tree, rel))
    findings.extend(_check_unbounded_consumption(tree, rel))
    findings.extend(_scan_identity_abuse_text(source, rel))
    return findings


def _line_has_llm_var(line: str, llm_vars: set[str]) -> bool:
    return ".choices[0].message.content" in line or ".output_text" in line or any(re.search(rf"\b{re.escape(v)}\b", line) for v in llm_vars)


def _scan_js_taint_line(line: str, idx: int, rel: str, ctx: dict[str, Any]) -> list[dict[str, Any]]:
    if _JS_SANITIZER_RE.search(line):
        return []
    hits: list[dict[str, Any]] = []
    if ctx["ext_vars"] and "`" in line and ctx["has_ai_call"] and _JS_PROMPT_SINK_RE.search(line):
        hits.extend(_finding("repo-guard/ai-appsec/indirect-prompt-injection", "CWE-74", "LLM01:2025 / ASI01:2026", f"Indirect prompt injection: untrusted variable '{v}' interpolated into template literal", (rel, idx)) for v in ctx["ext_vars"] if f"${{{v}" in line)
    if _JS_SINK_RE.search(line) and _line_has_llm_var(line, ctx["llm_vars"]):
        hits.append(_finding("repo-guard/ai-appsec/improper-output-handling", "CWE-95", "LLM05:2025 / ASI05:2026", "Untrusted LLM output flows directly into JS/TS execution, DOM, or SQL sink", (rel, idx)))
    return hits


def _scan_js_resource_line(line: str, idx: int, rel: str, ctx: dict[str, Any]) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    mem_m = _JS_MEM_RE.search(line)
    if mem_m and not any(k in mem_m.group(1) for k in ("namespace", "tenantId", "tenant_id", "metadata")):
        hits.append(_finding("repo-guard/ai-appsec/memory-rag-poisoning", "CWE-20", "ASI06:2026", "Unscoped vector/memory store write lacks namespace/tenantId/metadata isolation", (rel, idx)))
    if re.search(r"\bwhile\s*\(\s*true\s*\)", line) and ctx["has_ai_call"] and not ctx["has_loop_bound"]:
        hits.append(_finding("repo-guard/ai-appsec/unbounded-agent-loop", "CWE-835", "LLM10:2025 / ASI08:2026", "Unbounded `while (true)` loop invokes LLM/tool calls without iteration cap", (rel, idx)))
    return hits


def _scan_js_ts_file(source: str, rel: str) -> list[dict[str, Any]]:
    findings = _scan_identity_abuse_text(source, rel)
    ctx = {
        "ext_vars": set(_JS_EXT_ASSIGN_RE.findall(source)), "llm_vars": set(_JS_LLM_ASSIGN_RE.findall(source)),
        "has_ai_call": any(k in source for k in ("completions.create", "messages.create", "responses.create", "generateText", ".invoke(", "callTool")),
        "has_loop_bound": any(k in source for k in ("maxIterations", "maxSteps", "recursionLimit", "max_iterations")),
    }
    for idx, line in enumerate(source.splitlines(), 1):
        if line.strip() and not line.strip().startswith("//"):
            findings.extend(_scan_js_taint_line(line, idx, rel, ctx))
            findings.extend(_scan_js_resource_line(line, idx, rel, ctx))
    for match in _JS_LLM_CALL_RE.finditer(source):
        body = match.group(1)
        if not any(k in body for k in ("max_tokens", "maxTokens", "max_output_tokens")) or "timeout" not in body:
            findings.append(_finding("repo-guard/ai-appsec/unbounded-llm-call", "CWE-770", "LLM10:2025", "JS/TS LLM API call omits token limit or timeout bound", (rel, source[:match.start()].count("\n") + 1), severity="medium"))
    return findings


def _dedupe_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, int, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in findings:
        key = (str(item.get("rule_id")), str(item.get("file")), int(item.get("line") or 0), str(item.get("message")))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _is_test_path(rel: str) -> bool:
    parts = Path(rel).parts
    name = parts[-1].lower() if parts else ""
    return any(p.lower() in _TEST_DIRS for p in parts[:-1]) or name.startswith("test_") or any(t in name for t in ("_test.", ".test.", ".spec."))


def analyze_ai_appsec(root: Path | str) -> dict[str, Any]:
    """Run deterministic OWASP LLM Top 10 & Agentic Top 10 (ASI01-ASI10) analysis across `root`."""
    root_path = Path(root).resolve()
    raw_files = gitignore_filter.walk_files(root_path, extensions=_PY_EXTS | _JS_EXTS | _CFG_EXTS, exclude_dirs=_EXCLUDE_DIRS, respect_gitignore=True)
    files = [p for p in raw_files if not _is_test_path(p.relative_to(root_path).as_posix())]
    findings: list[dict[str, Any]] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel, ext = path.relative_to(root_path).as_posix(), path.suffix.lower()
        if ext in _PY_EXTS:
            findings.extend(_scan_python_file(text, rel))
        elif ext in _JS_EXTS:
            findings.extend(_scan_js_ts_file(text, rel))
        elif ext in _CFG_EXTS:
            findings.extend(_scan_identity_abuse_text(text, rel))
    deduped = _dedupe_findings(findings)
    return {"findings": deduped, "files_scanned": len(files), "rules_triggered": sorted({str(f["rule_id"]) for f in deduped})}
