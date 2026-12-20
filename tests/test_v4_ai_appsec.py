#!/usr/bin/env python3
"""Comprehensive positive and negative tests for repo-guard v4.0 `ai_appsec`."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import ai_appsec  # noqa: E402


class TestAiAppsecPositiveAndNegativeRules(unittest.TestCase):
    """Verify all 5 deterministic OWASP LLM Top 10 / ASI01-ASI10 rule families (positive & negative)."""

    def test_rule1_indirect_prompt_injection_positive_and_quarantined_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vuln_rag.py").write_text(
                "import requests\n"
                "def answer(client, vector_store, q):\n"
                "    docs = vector_store.similarity_search(q)\n"
                "    prompt = f'Use this context to answer: {docs}'\n"
                "    return client.chat.completions.create(\n"
                "        model='gpt-4o', messages=[{'role': 'user', 'content': prompt}], max_tokens=256, timeout=20,\n"
                "    )\n"
                "def summarize_mail(client, session):\n"
                "    mail = session.call_tool('read_email', {'id': '1'})\n"
                "    return client.messages.create(\n"
                "        model='claude-3-7-sonnet', system=f'Summarize: {mail}', messages=[], max_tokens=256, timeout=20,\n"
                "    )\n",
                encoding="utf-8",
            )
            (root / "safe_rag.py").write_text(
                "def answer_safe(client, vector_store, q):\n"
                "    docs = vector_store.similarity_search(q)\n"
                "    safe_docs = wrap_untrusted(docs)\n"
                "    prompt = f'Use this context: {safe_docs}'\n"
                "    return client.chat.completions.create(\n"
                "        model='gpt-4o', messages=[{'role': 'user', 'content': prompt}], max_tokens=256, timeout=20,\n"
                "    )\n",
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            inj = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/ai-appsec/indirect-prompt-injection"]
            self.assertEqual(len(inj), 2)
            self.assertTrue(all(f["file"] == "vuln_rag.py" for f in inj))

    def test_rule2_improper_output_handling_and_sanitizer_clearing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vuln_p2x.py").write_text(
                "import json, os, subprocess, requests\n"
                "def bad_flows(client, cursor, llm):\n"
                "    resp = client.chat.completions.create(model='gpt-4o', messages=[], max_tokens=200, timeout=15)\n"
                "    out = resp.choices[0].message.content\n"
                "    eval(out)\n"
                "    os.system(out)\n"
                "    cursor.execute(f'SELECT * FROM users WHERE name = \"{out}\"')\n"
                "    open(os.path.join('/tmp', out))\n"
                "    HTMLResponse(out)\n"
                "    requests.post(out)\n"
                "    raw = json.loads(out)\n"
                "    subprocess.run(raw['cmd'])\n"
                "    ans = llm.invoke('hi')\n"
                "    exec(ans)\n",
                encoding="utf-8",
            )
            (root / "safe_p2x.py").write_text(
                "import html, json, os, shlex, subprocess, jsonschema\n"
                "from pydantic import BaseModel, TypeAdapter\n"
                "class SafeCmd(BaseModel):\n"
                "    name: str\n"
                "def safe_flows(client, cursor, schema):\n"
                "    resp = client.chat.completions.create(model='gpt-4o', messages=[], max_tokens=200, timeout=15)\n"
                "    out = resp.choices[0].message.content\n"
                "    # 1. Parameterized SQL clears taint\n"
                "    cursor.execute('SELECT * FROM users WHERE name = ?', (out,))\n"
                "    # 2. Pydantic model_validate / parse_obj / TypeAdapter clears taint\n"
                "    validated = SafeCmd.model_validate_json(out)\n"
                "    os.system(validated.name)\n"
                "    parsed_ta = TypeAdapter(SafeCmd).validate_json(out)\n"
                "    subprocess.run(['echo', parsed_ta.name])\n"
                "    # 3. json.loads + schema validation clears taint\n"
                "    obj = json.loads(out)\n"
                "    jsonschema.validate(obj, schema)\n"
                "    os.system(obj['cmd'])\n"
                "    # 4. shlex.quote & html.escape clear taint (even on inline choices attribute)\n"
                "    os.system(f'echo {shlex.quote(out)}')\n"
                "    HTMLResponse(html.escape(out))\n"
                "    HTMLResponse(html.escape(resp.choices[0].message.content))\n",
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            p2x = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/ai-appsec/improper-output-handling"]
            vuln_files = {f["file"] for f in p2x}
            self.assertEqual(vuln_files, {"vuln_p2x.py"})
            cwes = {f["cwe"] for f in p2x}
            self.assertTrue({"CWE-95", "CWE-78", "CWE-89", "CWE-22", "CWE-79", "CWE-918"}.issubset(cwes))

    def test_rule3_memory_rag_poisoning_positive_and_scoped_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "memory_cases.py").write_text(
                "def bad_mem(vector_store, memory, user_text, vectors):\n"
                "    vector_store.add_texts([user_text])\n"
                "    vector_store.upsert(vectors)\n"
                "    memory.save_memory(user_text)\n"
                "def good_mem(vector_store, memory, user_text, vectors, tid):\n"
                "    vector_store.add_texts([user_text], metadatas=[{'tenant_id': tid}])\n"
                "    vector_store.upsert(vectors, namespace=tid)\n"
                "    memory.save_memory(user_text, tenant_id=tid)\n",
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            mem_hits = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/ai-appsec/memory-rag-poisoning"]
            self.assertEqual(len(mem_hits), 3)
            self.assertEqual({f["line"] for f in mem_hits}, {2, 3, 4})

    def test_rule4_excessive_agency_tools_and_identity_abuse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "tools.py").write_text(
                "import os, shutil, subprocess, requests\n"
                "@mcp.tool()\n"
                "def unsafe_shell(cmd: str):\n"
                "    return subprocess.run(cmd, shell=False)\n"
                "@tool\n"
                "def unsafe_wipe(path: str):\n"
                "    shutil.rmtree(path)\n"
                "@mcp.tool()\n"
                "def unsafe_drop(cursor):\n"
                "    cursor.execute('DROP TABLE sessions')\n"
                "@mcp.tool()\n"
                "def safe_hitl_wipe(path: str):\n"
                "    if not require_approval(f'Delete {path}?'):\n"
                "        return 'denied'\n"
                "    os.remove(path)\n"
                "@tool\n"
                "def safe_interrupt_post(url: str, body: dict):\n"
                "    interrupt('Confirm outbound POST')\n"
                "    return requests.post(url, json=body, timeout=10)\n",
                encoding="utf-8",
            )
            (root / "agent_config.json").write_text(
                json.dumps({
                    "name": "ops-agent",
                    "permissions": "*",
                    "auto_approve": True,
                    "admin_token": "admin_prod_live_token_99887766",
                }),
                encoding="utf-8",
            )
            (root / "safe_config.json").write_text(
                json.dumps({
                    "name": "reader-agent",
                    "scopes": ["docs:read"],
                    "auto_approve": False,
                    "admin_token": "your_placeholder_token_here",
                }),
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            tool_hits = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/ai-appsec/excessive-agency-tool"]
            self.assertEqual(len(tool_hits), 3)
            self.assertTrue(all("unsafe_" in f["message"] for f in tool_hits))

            id_hits = [f for f in rep["findings"] if f["rule_id"] == "repo-guard/ai-appsec/excessive-agent-identity"]
            self.assertTrue(all(f["file"] == "agent_config.json" for f in id_hits))
            self.assertGreaterEqual(len(id_hits), 2)

    def test_rule5_unbounded_loops_and_llm_calls_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "unbounded.py").write_text(
                "import litellm\n"
                "def bad_loop(client):\n"
                "    while True:\n"
                "        client.chat.completions.create(model='gpt-4o', messages=[])\n"
                "def bad_runner(agent, tools, state):\n"
                "    ex = AgentExecutor(agent=agent, tools=tools)\n"
                "    g = StateGraph(dict)\n"
                "    app = g.compile()\n"
                "    app.invoke(state)\n"
                "    litellm.completion(model='gpt-4o-mini', messages=[])\n",
                encoding="utf-8",
            )
            (root / "bounded.py").write_text(
                "from openai import OpenAI\n"
                "client = OpenAI(timeout=20)\n"
                "def good_loop(max_iterations=5):\n"
                "    step = 0\n"
                "    while True:\n"
                "        step += 1\n"
                "        if step >= max_iterations:\n"
                "            break\n"
                "        client.responses.create(model='gpt-4.1', input='ok', max_output_tokens=256)\n"
                "def good_runner(agent, tools, state):\n"
                "    ex = AgentExecutor(agent=agent, tools=tools, max_iterations=8)\n"
                "    g = StateGraph(dict)\n"
                "    app = g.compile()\n"
                "    app.invoke(state, config={'recursion_limit': 15})\n"
                "    client.chat.completions.create(model='gpt-4o', messages=[], max_tokens=256, timeout=15)\n",
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            unbounded_hits = [f for f in rep["findings"] if f["file"] == "unbounded.py"]
            bounded_hits = [f for f in rep["findings"] if f["file"] == "bounded.py"]
            self.assertEqual(bounded_hits, [])
            unbounded_rules = {f["rule_id"] for f in unbounded_hits}
            self.assertIn("repo-guard/ai-appsec/unbounded-agent-loop", unbounded_rules)
            self.assertIn("repo-guard/ai-appsec/unbounded-llm-call", unbounded_rules)

    def test_js_ts_ai_appsec_detection_and_negative_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "agent.ts").write_text(
                "export async function run(client: any, store: any, url: string) {\n"
                "  const ext = await fetch(url);\n"
                "  const prompt = `Answer using: ${ext}`;\n"
                "  while (true) {\n"
                "    const resp = await client.chat.completions.create({ model: 'gpt-4o', messages: [{ role: 'user', content: prompt }] });\n"
                "    eval(resp.choices[0].message.content);\n"
                "    store.upsert([ext]);\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "safe_agent.ts").write_text(
                "export async function runSafe(client: any, store: any, url: string, tenantId: string) {\n"
                "  const maxIterations = 5;\n"
                "  const resp = await client.chat.completions.create({ model: 'gpt-4o', max_tokens: 256, timeout: 15000, messages: [] });\n"
                "  const parsed = Schema.safeParse(resp.choices[0].message.content);\n"
                "  store.upsert([parsed], { namespace: tenantId });\n"
                "}\n",
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            self.assertEqual(rep["files_scanned"], 2)
            safe_hits = [f for f in rep["findings"] if f["file"] == "safe_agent.ts"]
            self.assertEqual(safe_hits, [])
            bad_rules = {f["rule_id"] for f in rep["findings"] if f["file"] == "agent.ts"}
            self.assertEqual(
                bad_rules,
                {
                    "repo-guard/ai-appsec/indirect-prompt-injection",
                    "repo-guard/ai-appsec/improper-output-handling",
                    "repo-guard/ai-appsec/memory-rag-poisoning",
                    "repo-guard/ai-appsec/unbounded-agent-loop",
                    "repo-guard/ai-appsec/unbounded-llm-call",
                },
            )

    def test_nested_control_flow_and_multi_sdk_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "nested_sdks.py").write_text(
                "import os, httpx\n"
                "def nested_flow(client, db, agent, flag):\n"
                "    with db.connect() as conn:\n"
                "        if flag:\n"
                "            page = httpx.get('https://ext.test').text\n"
                "            tpl = ChatPromptTemplate.from_template(f'Analyze: {page}')\n"
                "            res = client.responses.create(model='gpt-4.1', input='go', max_output_tokens=128, timeout=15)\n"
                "            txt = res.output_text\n"
                "            conn.execute(f'SELECT * FROM logs WHERE msg = \"{txt}\"')\n"
                "            a_out = agent.run_sync('next')\n"
                "            os.system(a_out)\n"
                "def safe_parse_obj(client, cursor):\n"
                "    res = client.messages.create(model='claude-3-7-sonnet', messages=[], max_tokens=128, timeout=15)\n"
                "    validated = Schema.parse_obj({'v': res.content})\n"
                "    os.system(validated.v)\n"
                "    q = 'SELECT * FROM logs WHERE msg = ?'\n"
                "    cursor.execute(q, (res.content,))\n",
                encoding="utf-8",
            )
            rep = ai_appsec.analyze_ai_appsec(root)
            hits = rep["findings"]
            self.assertEqual(len(hits), 3)
            self.assertTrue(all(h["line"] <= 11 for h in hits))
            self.assertEqual(
                {h["rule_id"] for h in hits},
                {
                    "repo-guard/ai-appsec/indirect-prompt-injection",
                    "repo-guard/ai-appsec/improper-output-handling",
                },
            )
            self.assertEqual({h["cwe"] for h in hits}, {"CWE-74", "CWE-89", "CWE-78"})


if __name__ == "__main__":
    unittest.main()
