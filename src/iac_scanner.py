#!/usr/bin/env python3
"""iac_scanner — Zizmor-Grade GitHub Actions, Dual-Mode Terraform/OpenTofu, K8s/Helm & Daemonless OCI."""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import tarfile
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Any

import gitignore_filter
import secret_engine
import security_rules

_EXCLUDE_DIRS = frozenset({".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build", ".terraform", "target", "vendor"})
_MAX_TAR_ENTRIES, _MAX_MEMBER_BYTES, _MAX_TOTAL_BYTES, _MAX_LAYERS = 5000, 2 * 1024 * 1024, 32 * 1024 * 1024, 64
_SENSITIVE_PORTS, _UNTRUSTED_TRIGGERS = frozenset({22, 3389, 5432, 3306}), frozenset({"pull_request_target", "issue_comment", "workflow_run"})
_MUTABLE_REFS, _PUBLIC_ACLS = frozenset({"main", "master", "HEAD", "latest", "dev", "develop"}), frozenset({"public-read", "public-read-write", "authenticated-read", "public"})
_WORKLOAD_KINDS, _DANGEROUS_CAPS = frozenset({"Pod", "Deployment", "StatefulSet", "DaemonSet", "ReplicaSet", "Job", "CronJob"}), frozenset({"SYS_ADMIN", "NET_RAW", "ALL", "SYS_PTRACE", "NET_ADMIN"})
_SECRET_FILENAMES, _SECRET_EXTS = frozenset({".env", "id_rsa", "id_ed25519", "id_dsa", ".npmrc", ".pypirc", ".netrc"}), frozenset({".pem", ".key", ".p12"})
_TEXT_SCAN_EXTS = frozenset({".env", ".json", ".yml", ".yaml", ".ini", ".cfg", ".conf", ".properties", ".toml", ".txt", ""})

_OWASP_SC, _OWASP_MISC, _OWASP_BAC = "A03:2025 Software Supply Chain Failures", "A02:2025 Security Misconfiguration", "A01:2025 Broken Access Control"
_RULES: dict[str, tuple[str, str, str, str, float, str]] = {
    "repo-guard/gha/cache-poisoning": ("high", "supply_chain", "CWE-829", _OWASP_SC, 0.92, "Disable caching (`cache-mode: none`, `enable-cache: false`, or `lookup-only: true`)."),
    "repo-guard/gha/pwn-request": ("high", "supply_chain", "CWE-829", _OWASP_SC, 0.95, "Never combine `pull_request_target` with PR head checkout or OIDC `id-token: write`."),
    "repo-guard/gha/artipacked": ("medium", "supply_chain", "CWE-522", _OWASP_SC, 0.90, "Pass `persist-credentials: false` to `actions/checkout` before uploading artifacts."),
    "repo-guard/gha/template-injection": ("high", "security", "CWE-94", "A05:2025 Injection", 0.95, "Pass untrusted `${{ github.event.* }}` via step `env:` variables and quote them."),
    "repo-guard/gha/unpinned-action": ("medium", "supply_chain", "CWE-829", _OWASP_SC, 0.92, "Pin third-party GitHub Actions to an immutable 40-char commit SHA."),
    "repo-guard/gha/secrets-inherit": ("medium", "supply_chain", "CWE-269", _OWASP_BAC, 0.88, "Pass explicit secrets to reusable workflows instead of `secrets: inherit`."),
    "repo-guard/gha/excessive-permissions": ("high", "supply_chain", "CWE-250", _OWASP_BAC, 0.93, "Set top-level `permissions: contents: read` and grant minimal write scopes per job."),
    "repo-guard/tf/public-bucket": ("high", "security", "CWE-732", _OWASP_MISC, 0.94, "Set bucket ACL to `private` and enable `aws_s3_bucket_public_access_block`."),
    "repo-guard/tf/wildcard-iam": ("high", "security", "CWE-250", _OWASP_BAC, 0.94, "Scope IAM policies to least-privilege actions and explicit resource ARNs."),
    "repo-guard/tf/unencrypted-storage": ("high", "security", "CWE-311", "A04:2025 Cryptographic Failures", 0.93, "Enable encryption at rest (`encrypted = true` / `storage_encrypted = true`)."),
    "repo-guard/tf/open-ingress": ("high", "security", "CWE-284", _OWASP_MISC, 0.93, "Restrict ingress CIDRs to trusted ranges instead of `0.0.0.0/0`."),
    "repo-guard/tf/imdsv1": ("medium", "security", "CWE-287", _OWASP_MISC, 0.92, "Enforce IMDSv2 by setting `http_tokens = \"required\"`."),
    "repo-guard/tf/hardcoded-secret": ("high", "security", "CWE-798", "A07:2025 Authentication Failures", 0.91, "Supply credentials via secret managers or sensitive variables instead of literals."),
    "repo-guard/k8s/privileged-container": ("high", "security", "CWE-250", _OWASP_MISC, 0.96, "Set `securityContext.privileged: false`."),
    "repo-guard/k8s/host-pid": ("high", "security", "CWE-250", _OWASP_MISC, 0.95, "Remove `hostPID: true` to isolate container PID namespaces."),
    "repo-guard/k8s/host-network": ("high", "security", "CWE-250", _OWASP_MISC, 0.93, "Disable `hostNetwork: true` unless required by cluster CNI."),
    "repo-guard/k8s/host-path": ("high", "security", "CWE-284", _OWASP_MISC, 0.91, "Replace `hostPath` volumes with `emptyDir`, `ConfigMap`, or PVCs."),
    "repo-guard/k8s/privilege-escalation": ("high", "security", "CWE-250", _OWASP_MISC, 0.94, "Set `securityContext.allowPrivilegeEscalation: false`."),
    "repo-guard/k8s/dangerous-capability": ("high", "security", "CWE-250", _OWASP_MISC, 0.94, "Drop `ALL` capabilities and avoid adding privileged Linux capabilities."),
    "repo-guard/k8s/missing-run-as-non-root": ("medium", "security", "CWE-250", _OWASP_MISC, 0.86, "Set `securityContext.runAsNonRoot: true`."),
    "repo-guard/k8s/missing-readonly-rootfs": ("medium", "security", "CWE-732", _OWASP_MISC, 0.85, "Set `securityContext.readOnlyRootFilesystem: true`."),
    "repo-guard/k8s/wildcard-rbac": ("high", "security", "CWE-250", _OWASP_BAC, 0.94, "Avoid wildcard `*` RBAC verbs/resources and restrict `secrets` / `pods/exec`."),
    "repo-guard/k8s/missing-network-policy": ("medium", "security", "CWE-284", _OWASP_MISC, 0.84, "Add a companion `NetworkPolicy` for this workload's namespace."),
    "repo-guard/oci/baked-secret-file": ("high", "supply_chain", "CWE-798", _OWASP_SC, 0.95, "Exclude secret files via `.dockerignore` and inject credentials at runtime."),
    "repo-guard/oci/baked-secret": ("high", "supply_chain", "CWE-798", "A07:2025 Authentication Failures", 0.92, "Rotate the leaked credential and pass secrets via runtime environment or mounts."),
}

_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_GHA_USES_RE = re.compile(r"^\s*-?\s*uses:\s*['\"]?([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@([^\s#'\"]+)")
_GHA_UNTRUSTED_RE = re.compile(r"\$\{\{\s*github\.(?:head_ref|event\.issue\.(?:title|body)|event\.pull_request\.(?:title|body|head\.(?:ref|label))|event\.comment\.body|event\.review\.body)\s*\}\}")
_GHA_PR_HEAD_RE = re.compile(r"github\.(?:event\.pull_request\.head\.(?:sha|ref)|head_ref)")
_TF_RES_RE, _TF_MOD_RE = re.compile(r'^\s*resource\s+"([^"]+)"\s+"([^"]+)"\s*\{'), re.compile(r'^\s*module\s+"([^"]+)"\s*\{')
_TF_SECRET_RE = re.compile(r'^\s*(?:master_)?(?:password|secret_key|access_key|api_key|db_password|auth_token)\s*=\s*"([^"\n]{6,})"', re.IGNORECASE)
_OCI_KV_RE = re.compile(r"""^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*(?:SECRET|TOKEN|KEY|PASSWORD|PASSWD|CREDENTIAL)[A-Za-z0-9_]*)\s*[=:]\s*['"]?([^\s'"#]{12,160})['"]?""", re.IGNORECASE)
_HELM_MULTI_RE = re.compile(r"\{\{.*?\}\}", re.DOTALL)
_PEM_HEADER_RE = re.compile("-----BEGIN " + r"(?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY" + "-----")

_GHA_HDR_CHECKS = (
    ("repo-guard/gha/secrets-inherit", re.compile(r"^secrets:\s*inherit\b"), "Reusable workflow inherits all repository secrets via `secrets: inherit`."),
    ("repo-guard/gha/excessive-permissions", re.compile(r"^permissions:\s*write-all\b"), "Workflow grants overly broad `permissions: write-all`."),
)
_TF_LINE_CHECKS = (
    ("repo-guard/tf/public-bucket", re.compile(r'\bacl\s*=\s*"(?:public-read|public-read-write|authenticated-read|public)"|\b(?:block_public_acls|block_public_policy|restrict_public_buckets)\s*=\s*false\b|"(?:allUsers|allAuthenticatedUsers)"'), "Storage bucket permits public access."),
    ("repo-guard/tf/unencrypted-storage", re.compile(r"\b(?:storage_)?encrypted\s*=\s*false\b"), "Storage/RDS resource explicitly disables encryption at rest."),
    ("repo-guard/tf/imdsv1", re.compile(r'\bhttp_tokens\s*=\s*"optional"'), "EC2 metadata options allow IMDSv1 (`http_tokens = \"optional\"`)."),
)
_K8S_LINE_CHECKS = (
    ("repo-guard/k8s/privileged-container", re.compile(r"\bprivileged:\s*true\b"), "Container runs in privileged mode (`privileged: true`)."),
    ("repo-guard/k8s/host-pid", re.compile(r"\bhostPID:\s*true\b"), "Pod shares host PID namespace (`hostPID: true`)."),
    ("repo-guard/k8s/host-network", re.compile(r"\bhostNetwork:\s*true\b"), "Pod uses host network namespace (`hostNetwork: true`)."),
    ("repo-guard/k8s/host-path", re.compile(r"^-?\s*hostPath:\s*"), "Workload mounts a host filesystem volume (`hostPath`)."),
    ("repo-guard/k8s/privilege-escalation", re.compile(r"\ballowPrivilegeEscalation:\s*true\b"), "Container allows privilege escalation (`allowPrivilegeEscalation: true`)."),
)

def _finding(rule_id: str, file_path: str, line: int, message: str, *, severity: str | None = None) -> dict[str, Any]:
    sev, cat, cwe, owasp, conf, rem = _RULES[rule_id]
    return {"severity": severity or sev, "category": cat, "rule_id": rule_id, "cwe": cwe, "owasp": owasp, "message": message, "file": file_path, "line": max(1, int(line)), "confidence": conf, "remediation": rem}
def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))
def _collect_on_triggers(lines: list[str], start_idx: int) -> tuple[set[str], bool]:
    triggers, is_rel = set(), False
    for raw in lines[start_idx:]:
        stripped, ind = raw.strip(), _indent_of(raw)
        if not stripped or stripped.startswith("#"):
            continue
        if ind == 0 and not stripped.startswith("- "):
            break
        key = stripped.split(":", 1)[0].lstrip("- ").strip().strip("'\"")
        if ind <= 2 and (":" in stripped or stripped.startswith("- ")):
            triggers.add(key)
        is_rel |= key in ("tags", "release")
    return triggers, is_rel

def _parse_gha_triggers(lines: list[str], wf_name: str) -> tuple[set[str], bool]:
    triggers, is_rel = set(), any(tok in wf_name.lower() for tok in ("release", "publish", "deploy"))
    for idx, raw in enumerate(lines):
        stripped = raw.strip()
        if _indent_of(raw) == 0 and re.match(r"^['\"]?on['\"]?\s*:", stripped):
            triggers.update(t.strip().strip("'\"") for t in stripped.split(":", 1)[1].strip().strip("[]").split(",") if t.strip())
            nested, nested_rel = _collect_on_triggers(lines, idx + 1)
            return triggers | nested, is_rel or nested_rel or ("release" in (triggers | nested))
    return triggers, is_rel

def _feed_step_line(step: dict[str, Any], raw: str, body: str, lineno: int, mode: dict[str, Any]) -> None:
    ind = _indent_of(raw)
    if mode["run"] and ind > mode["run_ind"]:
        step["run_lines"].append((lineno, raw))
        return
    mode["run"] = False
    if mode["with"] and ind > mode["with_ind"] and ":" in body:
        k, v = body.split(":", 1)
        step["with_map"][k.strip().lower()] = v.split("#", 1)[0].strip().strip("'\"")
        return
    mode["with"] = False
    if (m_uses := _GHA_USES_RE.match(raw)):
        step["uses"], step["uses_line"] = f"{m_uses.group(1)}@{m_uses.group(2)}", lineno
    elif body.startswith("with:"):
        mode["with"], mode["with_ind"] = True, ind
    elif body.startswith("run:"):
        val = body.split(":", 1)[1].strip()
        if val in ("|", ">", "|-", ">-", "|+", ">+"):
            mode["run"], mode["run_ind"] = True, ind
        elif val:
            step["run_lines"].append((lineno, val))

def _extract_gha_steps(lines: list[str]) -> list[list[dict[str, Any]]]:
    jobs_steps, cur_job, step, steps_ind = [], None, None, -1
    mode: dict[str, Any] = {"with": False, "with_ind": 0, "run": False, "run_ind": 0}
    for lineno, raw in enumerate(lines, 1):
        stripped, ind = raw.strip(), _indent_of(raw)
        if not stripped or stripped.startswith("#"):
            continue
        if re.match(r"^steps:\s*$", stripped):
            cur_job, steps_ind, step = [], ind, None
            mode.update({"with": False, "with_ind": 0, "run": False, "run_ind": 0})
            jobs_steps.append(cur_job)
        elif cur_job is None or ind < steps_ind or (ind == steps_ind and not stripped.startswith("- ")):
            cur_job, step = None, None
        elif stripped.startswith("- ") and ind <= steps_ind + 2:
            step = {"line": lineno, "uses": "", "uses_line": lineno, "with_map": {}, "run_lines": []}
            cur_job.append(step)
            mode["with"] = mode["run"] = False
            _feed_step_line(step, raw, stripped[2:].strip(), lineno, mode)
        elif step is not None:
            _feed_step_line(step, raw, stripped, lineno, mode)
    return jobs_steps

def _step_uses_cache(uses: str, with_map: dict[str, str]) -> bool:
    if with_map.get("cache-mode", "").lower() == "none" or with_map.get("enable-cache", "").lower() == "false":
        return False
    if with_map.get("lookup-only", "").lower() == "true" or with_map.get("cache", "").lower() in ("false", "none", "off"):
        return False
    low = uses.lower()
    if low.startswith(("actions/cache@", "actions/cache/save@", "actions/cache/restore@", "swatinem/rust-cache@")):
        return True
    if "setup-" in low or "build-push-action" in low:
        return bool(with_map.get("cache") or with_map.get("cache-to") or with_map.get("cache-from") or with_map.get("enable-cache", "").lower() == "true")
    return False

def _check_gha_uses(step: dict[str, Any], rel_path: str, ctx: dict[str, Any], out: list[dict[str, Any]]) -> None:
    uses, with_map = step["uses"], step["with_map"]
    if not uses:
        return
    act, _, ref = uses.partition("@")
    if not act.startswith(("./", "docker://")) and not _SHA40_RE.match(ref):
        out.append(_finding("repo-guard/gha/unpinned-action", rel_path, step["uses_line"], f"GitHub Action '{uses}' is not pinned to a 40-char commit SHA.", severity="high" if ref in _MUTABLE_REFS else "medium"))
    if _step_uses_cache(uses, with_map) and (ctx["is_release"] or ctx["untrusted"]):
        out.append(_finding("repo-guard/gha/cache-poisoning", rel_path, step["uses_line"], f"Cache enabled via '{act}' in release or untrusted-trigger workflow."))
    if "pull_request_target" in ctx["triggers"] and act.lower() == "actions/checkout" and _GHA_PR_HEAD_RE.search(with_map.get("ref", "")):
        out.append(_finding("repo-guard/gha/pwn-request", rel_path, step["uses_line"], "Pwn Request: `pull_request_target` checks out untrusted pull request head code."))

def _check_gha_run(step: dict[str, Any], rel_path: str, out: list[dict[str, Any]]) -> None:
    for run_lineno, run_text in step["run_lines"]:
        if _GHA_UNTRUSTED_RE.search(run_text):
            target = "GITHUB_ENV/GITHUB_PATH" if ("GITHUB_ENV" in run_text or "GITHUB_PATH" in run_text) else "shell `run:` block"
            out.append(_finding("repo-guard/gha/template-injection", rel_path, run_lineno, f"Untrusted GitHub expression interpolated directly into {target}."))

def _check_gha_header_rules(lines: list[str], rel_path: str, out: list[dict[str, Any]]) -> None:
    in_top_perms = False
    for lineno, raw in enumerate(lines, 1):
        stripped, ind = raw.strip(), _indent_of(raw)
        if not stripped or stripped.startswith("#"):
            continue
        out.extend(_finding(rid, rel_path, lineno, msg) for rid, pat, msg in _GHA_HDR_CHECKS if pat.match(stripped))
        if ind == 0:
            in_top_perms = bool(re.match(r"^permissions:\s*$", stripped))
        elif in_top_perms and re.search(r":\s*write\b", stripped):
            out.append(_finding("repo-guard/gha/excessive-permissions", rel_path, lineno, f"Top-level workflow permission grants write scope (`{stripped}`).", severity="medium"))

def _scan_gha_file(wf_path: Path, root_path: Path) -> list[dict[str, Any]]:
    rel_path, text = wf_path.relative_to(root_path).as_posix(), wf_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    triggers, is_rel = _parse_gha_triggers(lines, wf_path.name)
    is_rel = is_rel or any(tok in text.lower() for tok in ("gh-action-pypi-publish", "action-gh-release", "npm publish"))
    out: list[dict[str, Any]] = []
    _check_gha_header_rules(lines, rel_path, out)
    if "pull_request_target" in triggers and (oidc := next((i for i, ln in enumerate(lines, 1) if re.match(r"^\s*id-token:\s*write\b", ln)), 0)):
        out.append(_finding("repo-guard/gha/pwn-request", rel_path, oidc, "Pwn Request chain: `pull_request_target` combined with OIDC `id-token: write`."))
    ctx = {"triggers": triggers, "untrusted": bool(triggers & _UNTRUSTED_TRIGGERS), "is_release": is_rel}
    for job_steps in _extract_gha_steps(lines):
        persisted = False
        for step in job_steps:
            _check_gha_uses(step, rel_path, ctx, out)
            _check_gha_run(step, rel_path, out)
            act = step["uses"].split("@", 1)[0].lower()
            if act == "actions/checkout":
                persisted = step["with_map"].get("persist-credentials", "").lower() != "false"
            elif act == "actions/upload-artifact" and persisted:
                out.append(_finding("repo-guard/gha/artipacked", rel_path, step["uses_line"], "Artipacked: `actions/upload-artifact` runs after `actions/checkout` without `persist-credentials: false`."))
    return out

_ZIZMOR_SEV = {"critical": "critical", "high": "high", "medium": "medium", "low": "low", "informational": "info", "info": "info"}

def _dig(obj: Any, *keys: str) -> Any:
    cur = obj
    for k in keys:
        cur = cur.get(k) if isinstance(cur, dict) else None
    return cur

def _zizmor_location(it: dict[str, Any], root: Path | None = None) -> tuple[str, int]:
    fpath, line = str(it.get("file") or ".github/workflows"), int(it.get("line") or 1)
    locs = it.get("locations")
    loc = locs[0] if isinstance(locs, list) and locs else None
    local = _dig(loc, "symbolic", "key", "Local") or {}
    raw_p = local.get("given_path") or local.get("verbatim_path") if isinstance(local, dict) else ""
    if raw_p:
        fpath = str(raw_p)
        if root is not None:
            try:
                fpath = Path(fpath).resolve().relative_to(root.resolve()).as_posix()
            except (ValueError, OSError):
                pass
    if (row := _dig(loc, "concrete", "location", "start_point", "row")) is not None:
        line = int(row) + 1
    return fpath, max(1, line)

def _parse_zizmor_item(it: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    ident = str(it.get("ident") or "audit").strip() or "audit"
    det = it.get("determinations") if isinstance(it.get("determinations"), dict) else {}
    sev = _ZIZMOR_SEV.get(str(det.get("severity") or it.get("severity") or "medium").strip().lower(), "medium")
    fpath, line = _zizmor_location(it, root)
    return {
        "severity": sev, "category": "supply_chain", "rule_id": f"zizmor/{ident}", "cwe": "CWE-829",
        "owasp": _OWASP_SC, "message": f"zizmor: {it.get('desc') or ident}", "file": fpath,
        "line": line, "confidence": 0.90, "remediation": f"Remediate zizmor finding `{ident}`.", "engine": "zizmor",
    }

def _maybe_run_external_gha(root: Path, *, bridge_policy: Any = None, receipts: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    import bridge_registry as _br
    policy = bridge_policy if bridge_policy is not None else _br.BridgePolicy(mode="auto")
    if not _br.should_run_bridge(policy, "zizmor"):
        return []
    if not (zizmor_bin := shutil.which("zizmor")):
        if receipts is not None:
            receipts.append(_br.BridgeResult("zizmor", "iac", available=False, used=False, mode="fallback").to_receipt())
        return []
    try:
        proc = subprocess.run([zizmor_bin, "--format", "json", str(root / ".github" / "workflows")], capture_output=True, text=True, timeout=_br.bridge_timeout(policy, "zizmor", 30), check=False)
        items = json.loads(proc.stdout) if (proc.stdout or "").strip().startswith("[") else []
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        if receipts is not None:
            receipts.append(_br.BridgeResult("zizmor", "iac", available=True, used=False, mode="fallback", error=str(exc)).to_receipt())
        return []
    hits = [_parse_zizmor_item(it, root) for it in items if isinstance(it, dict)]
    if receipts is not None:
        receipts.append(_br.BridgeResult("zizmor", "iac", available=True, used=True, mode="oss", findings=hits).to_receipt())
    return hits

def scan_github_actions(root: Path | str, *, run_external: bool | None = None, bridge_policy: Any = None, receipts: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Deep-scan `.github/workflows/*.y(a)ml` for cache poisoning, pwn requests, artipacked & injection."""
    root_path, wf_dir = Path(root), Path(root) / ".github" / "workflows"
    wf_files = [wf for wf in sorted(wf_dir.iterdir()) if wf.is_file() and wf.suffix.lower() in (".yml", ".yaml")] if wf_dir.is_dir() else []
    if not wf_files:
        return []
    findings = [f for wf in wf_files for f in _scan_gha_file(wf, root_path)]
    return findings if run_external is False else findings + _maybe_run_external_gha(root_path, bridge_policy=bridge_policy, receipts=receipts)

def _index_tf_resources(root: Path) -> dict[str, tuple[str, int]]:
    index: dict[str, tuple[str, int]] = {}
    for tf_path in gitignore_filter.walk_files(root, extensions={".tf", ".tofu"}, exclude_dirs=_EXCLUDE_DIRS):
        rel = tf_path.relative_to(root).as_posix()
        for lineno, line in enumerate(tf_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if (m_res := _TF_RES_RE.match(line)):
                index[f"{m_res.group(1)}.{m_res.group(2)}"] = (rel, lineno)
            elif (m_mod := _TF_MOD_RE.match(line)):
                index[f"module.{m_mod.group(1)}"] = (rel, lineno)
    return index
def _lookup_tf_source(address: str, tf_index: dict[str, tuple[str, int]], fallback: str) -> tuple[str, int]:
    clean = re.sub(r"\[[^\]]+\]", "", address)
    parts, cands = clean.split("."), [address, clean]
    if clean.startswith("module."):
        cands.extend(([f"{parts[-2]}.{parts[-1]}"] if len(parts) >= 4 else []) + ([f"{parts[0]}.{parts[1]}"] if len(parts) >= 2 else []))
    return next((tf_index[c] for c in cands if c in tf_index), (fallback, 1))
def _ports_cover_sensitive(from_port: int, to_port: int) -> bool:
    return (from_port == 0 and to_port == 0) or any(min(from_port, to_port) <= port <= max(from_port, to_port) for port in _SENSITIVE_PORTS)
def _check_tf_block_patterns(block_text: str, start_line: int, rel_path: str, out: list[dict[str, Any]]) -> None:
    has_act = bool(re.search(r'(?:"Action"\s*:\s*(?:"\*"|\[\s*"\*"\s*\])|\bactions\s*=\s*\[\s*"\*"\s*\])', block_text))
    has_res = bool(re.search(r'(?:"Resource"\s*:\s*(?:"\*"|\[\s*"\*"\s*\])|\bresources\s*=\s*\[\s*"\*"\s*\])', block_text))
    if has_act and has_res and not re.search(r'"Effect"\s*:\s*"Deny"', block_text):
        out.append(_finding("repo-guard/tf/wildcard-iam", rel_path, start_line, "IAM policy grants wildcard `Action = *` on wildcard `Resource = *`."))
    sub_blocks = re.findall(r"\bingress\s*\{([^}]*)\}", block_text, re.DOTALL)
    candidates = sub_blocks if sub_blocks else ([block_text] if "security_group" in block_text.lower() else [])
    for seg in candidates:
        if "0.0.0.0/0" not in seg and "::/0" not in seg:
            continue
        m_from, m_to = re.search(r"\bfrom_port\s*=\s*(\d+)", seg), re.search(r"\bto_port\s*=\s*(\d+)", seg)
        if m_from and m_to and _ports_cover_sensitive(int(m_from.group(1)), int(m_to.group(1))):
            out.append(_finding("repo-guard/tf/open-ingress", rel_path, start_line, f"Security group exposes sensitive ports {m_from.group(1)}-{m_to.group(1)} to 0.0.0.0/0."))

def _scan_tf_lines(lines: list[str], rel_path: str, out: list[dict[str, Any]]) -> None:
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//")):
            continue
        out.extend(_finding(rid, rel_path, lineno, msg) for rid, pat, msg in _TF_LINE_CHECKS if pat.search(line))
        if (m_sec := _TF_SECRET_RE.match(line)) and "${" not in m_sec.group(1) and not security_rules.is_placeholder_secret(m_sec.group(1)):
            out.append(_finding("repo-guard/tf/hardcoded-secret", rel_path, lineno, "Hardcoded credential literal detected in Terraform configuration."))

def scan_terraform(root: Path | str) -> list[dict[str, Any]]:
    """Static `.tf` and `.tofu` HCL scanner for cloud misconfigurations and hardcoded secrets."""
    root_path, findings = Path(root), []
    for tf_path in gitignore_filter.walk_files(root_path, extensions={".tf", ".tofu"}, exclude_dirs=_EXCLUDE_DIRS):
        rel, lines = tf_path.relative_to(root_path).as_posix(), tf_path.read_text(encoding="utf-8", errors="replace").splitlines()
        _scan_tf_lines(lines, rel, findings)
        depth, buf, block_start = 0, [], 1
        for lineno, line in enumerate(lines, 1):
            if depth == 0 and "{" in line:
                block_start, buf = lineno, []
            buf.append(line)
            depth += line.count("{") - line.count("}")
            if depth <= 0 and buf:
                _check_tf_block_patterns("\n".join(buf), block_start, rel, findings)
                depth, buf = 0, []
    return findings

def _iter_plan_resources(module_obj: dict[str, Any]) -> list[dict[str, Any]]:
    return list(module_obj.get("resources") or []) + [r for c in (module_obj.get("child_modules") or []) if isinstance(c, dict) for r in _iter_plan_resources(c)]
def _stmt_is_wildcard(stmt: Any) -> bool:
    if not isinstance(stmt, dict) or str(stmt.get("Effect", "Allow")).lower() != "allow":
        return False
    acts = stmt.get("Action") if isinstance(stmt.get("Action"), list) else [stmt.get("Action")]
    ress = stmt.get("Resource") if isinstance(stmt.get("Resource"), list) else [stmt.get("Resource")]
    return "*" in acts and "*" in ress
def _iam_doc_has_wildcard(policy_raw: Any) -> bool:
    try:
        doc = json.loads(policy_raw) if isinstance(policy_raw, str) else policy_raw
    except json.JSONDecodeError:
        return False
    stmts = (doc.get("Statement") if isinstance(doc, dict) else []) or []
    return any(_stmt_is_wildcard(st) for st in ([stmts] if isinstance(stmts, dict) else stmts))
def _check_plan_ingress(values: dict[str, Any], addr: str, loc: tuple[str, int], out: list[dict[str, Any]]) -> None:
    rules = list(values.get("ingress") or []) if isinstance(values.get("ingress"), list) else [values]
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        cidrs = set(rule.get("cidr_blocks") or []) | set(rule.get("ipv6_cidr_blocks") or []) | ({str(rule["cidr_ipv4"])} if rule.get("cidr_ipv4") else set())
        fp, tp = int(rule.get("from_port") or 0), int(rule.get("to_port") or 0)
        if ({"0.0.0.0/0", "::/0"} & cidrs) and _ports_cover_sensitive(fp, tp):
            out.append(_finding("repo-guard/tf/open-ingress", loc[0], loc[1], f"Planned resource `{addr}` exposes sensitive ports {fp}-{tp} to 0.0.0.0/0."))

def _check_plan_bucket_and_crypto(vals: dict[str, Any], addr: str, loc: tuple[str, int], out: list[dict[str, Any]]) -> None:
    is_pub = str(vals.get("acl") or "").lower() in _PUBLIC_ACLS or vals.get("member") in ("allUsers", "allAuthenticatedUsers")
    if is_pub or vals.get("block_public_acls") is False or vals.get("block_public_policy") is False:
        out.append(_finding("repo-guard/tf/public-bucket", loc[0], loc[1], f"Planned resource `{addr}` allows public storage bucket access."))
    if vals.get("encrypted") is False or vals.get("storage_encrypted") is False:
        out.append(_finding("repo-guard/tf/unencrypted-storage", loc[0], loc[1], f"Planned resource `{addr}` disables storage encryption."))

def _check_plan_iam_meta_secret(vals: dict[str, Any], addr: str, loc: tuple[str, int], out: list[dict[str, Any]]) -> None:
    if vals.get("policy") and _iam_doc_has_wildcard(vals["policy"]):
        out.append(_finding("repo-guard/tf/wildcard-iam", loc[0], loc[1], f"Planned IAM resource `{addr}` resolves to wildcard Action/Resource."))
    meta_raw = vals.get("metadata_options") or []
    if any(isinstance(m, dict) and m.get("http_tokens") == "optional" for m in (meta_raw if isinstance(meta_raw, list) else [meta_raw])):
        out.append(_finding("repo-guard/tf/imdsv1", loc[0], loc[1], f"Planned EC2 resource `{addr}` enables IMDSv1 (`http_tokens=optional`)."))
    for key in ("password", "master_password", "secret_key"):
        val = vals.get(key)
        if isinstance(val, str) and len(val) >= 6 and not security_rules.is_placeholder_secret(val):
            out.append(_finding("repo-guard/tf/hardcoded-secret", loc[0], loc[1], f"Planned resource `{addr}` contains literal `{key}` credential."))

def _scan_plan_resource(res: dict[str, Any], tf_index: dict[str, tuple[str, int]], fallback: str, out: list[dict[str, Any]]) -> None:
    addr, vals = str(res.get("address") or res.get("type") or "resource"), res.get("values") or {}
    loc = _lookup_tf_source(addr, tf_index, fallback)
    _check_plan_bucket_and_crypto(vals, addr, loc, out)
    _check_plan_iam_meta_secret(vals, addr, loc, out)
    _check_plan_ingress(vals, addr, loc, out)

def scan_terraform_plan_json(plan_path: Path | str, root: Path | str | None = None) -> list[dict[str, Any]]:
    """Analyze `terraform show -json` plan output and map findings back to `.tf` source lines."""
    p_path = Path(plan_path)
    try:
        plan = json.loads(p_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    root_path = Path(root) if root is not None else None
    tf_index = _index_tf_resources(root_path) if root_path is not None else {}
    fallback = p_path.relative_to(root_path).as_posix() if (root_path and p_path.is_relative_to(root_path)) else p_path.name
    findings: list[dict[str, Any]] = []
    for res in _iter_plan_resources((plan.get("planned_values") or {}).get("root_module") or {}):
        if isinstance(res, dict):
            _scan_plan_resource(res, tf_index, fallback, findings)
    return findings
def _sanitize_helm_template(text: str) -> str:
    repl = lambda m: ("\n" * m.group(0).count("\n")) if "\n" in m.group(0) else "HELM_EXPR"
    return "\n".join("# helm-directive" if ln.strip() == "HELM_EXPR" else ln for ln in _HELM_MULTI_RE.sub(repl, text).splitlines())
def _split_yaml_docs(text: str) -> list[tuple[int, list[str]]]:
    docs, cur_start, cur_lines = [], 1, []
    for lineno, line in enumerate(text.splitlines(), 1):
        if re.match(r"^---\s*(?:#.*)?$", line):
            if cur_lines:
                docs.append((cur_start, cur_lines))
            cur_start, cur_lines = lineno + 1, []
        else:
            cur_lines.append(line)
    return docs + ([(cur_start, cur_lines)] if cur_lines else [])
def _check_k8s_caps(doc_lines: list[str], start_line: int, rel_path: str, out: list[dict[str, Any]]) -> None:
    in_add, add_ind = False, 0
    for offset, line in enumerate(doc_lines):
        stripped, ind = line.strip(), _indent_of(line)
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("add:"):
            in_add, add_ind = True, ind
        elif in_add and (ind < add_ind or (ind == add_ind and not stripped.startswith("-"))):
            in_add = False
        if in_add and any(re.search(rf"\b{cap}\b", stripped) for cap in _DANGEROUS_CAPS):
            out.append(_finding("repo-guard/k8s/dangerous-capability", rel_path, start_line + offset, f"Container adds dangerous Linux capability (`{stripped}`)."))
def _scan_k8s_workload(doc_lines: list[str], start_line: int, rel_path: str, out: list[dict[str, Any]]) -> None:
    for offset, line in enumerate(doc_lines):
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            out.extend(_finding(rid, rel_path, start_line + offset, msg) for rid, pat, msg in _K8S_LINE_CHECKS if pat.search(stripped))
    _check_k8s_caps(doc_lines, start_line, rel_path, out)
    joined = "\n".join(doc_lines)
    for rid, field_key in (("repo-guard/k8s/missing-run-as-non-root", "runAsNonRoot"), ("repo-guard/k8s/missing-readonly-rootfs", "readOnlyRootFilesystem")):
        if not re.search(rf"\b{field_key}:\s*true\b", joined):
            out.append(_finding(rid, rel_path, start_line, f"Workload lacks `securityContext.{field_key}: true`."))
def _scan_k8s_rbac(doc_lines: list[str], start_line: int, rel_path: str, out: list[dict[str, Any]]) -> None:
    section = ""
    for offset, line in enumerate(doc_lines):
        lineno, stripped = start_line + offset, line.strip()
        if stripped.startswith(("verbs:", "- verbs:", "resources:", "- resources:")):
            section = "verbs" if "verbs:" in stripped else "resources"
        elif re.match(r"^[A-Za-z_]+:", stripped):
            section = ""
        if section == "verbs" and re.search(r"""['"]\*['"]|-\s*\*""", stripped):
            out.append(_finding("repo-guard/k8s/wildcard-rbac", rel_path, lineno, "RBAC policy grants wildcard verb (`*`)."))
        elif section == "resources" and re.search(r"""(?:['"]\*['"]|-\s*\*|\bsecrets\b|pods/exec)""", stripped):
            out.append(_finding("repo-guard/k8s/wildcard-rbac", rel_path, lineno, f"RBAC policy grants access to sensitive/wildcard resource (`{stripped}`)."))
def _dispatch_k8s_doc(doc_lines: list[str], start_line: int, rel: str, state: dict[str, Any]) -> None:
    doc_str = "\n".join(doc_lines)
    m_kind = re.search(r"^kind:\s*([A-Za-z0-9_]+)", doc_str, re.MULTILINE)
    if not (m_kind and re.search(r"^apiVersion:\s*\S+", doc_str, re.MULTILINE)):
        return
    kind, m_ns = m_kind.group(1), re.search(r"^\s+namespace:\s*([A-Za-z0-9_-]+)", doc_str, re.MULTILINE)
    ns = m_ns.group(1) if (m_ns and m_ns.group(1) != "HELM_EXPR") else "default"
    if kind == "NetworkPolicy":
        state["netpol_ns"].add(ns)
    elif kind in _WORKLOAD_KINDS:
        _scan_k8s_workload(doc_lines, start_line, rel, state["findings"])
        if kind in ("Deployment", "StatefulSet"):
            state["workloads"].append((kind, rel, start_line, ns))
    elif kind in ("Role", "ClusterRole"):
        _scan_k8s_rbac(doc_lines, start_line, rel, state["findings"])
def scan_k8s_and_helm(root: Path | str, *, run_external: bool = False) -> list[dict[str, Any]]:
    """Scan Kubernetes YAML manifests and Helm `templates/*.yaml` charts with zero crashes."""
    root_path, state = Path(root), {"findings": [], "netpol_ns": set(), "workloads": []}
    for yml in gitignore_filter.walk_files(root_path, extensions={".yml", ".yaml"}, exclude_dirs=_EXCLUDE_DIRS):
        rel = yml.relative_to(root_path).as_posix()
        if ".github/workflows/" in rel or yml.name == "Chart.yaml":
            continue
        raw_text = yml.read_text(encoding="utf-8", errors="replace")
        is_helm = ("templates/" in rel and (yml.parent.parent / "Chart.yaml").is_file()) or "{{" in raw_text
        for start_line, doc_lines in _split_yaml_docs(_sanitize_helm_template(raw_text) if is_helm else raw_text):
            _dispatch_k8s_doc(doc_lines, start_line, rel, state)
    state["findings"].extend(_finding("repo-guard/k8s/missing-network-policy", rel, ln, f"{kind} in namespace '{ns}' has no companion NetworkPolicy.") for kind, rel, ln, ns in state["workloads"] if ns not in state["netpol_ns"])
    _ = run_external
    return state["findings"]
def _strip_dot_slash(raw: str) -> str:
    s = raw.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")
def _is_safe_tar_member(member: tarfile.TarInfo, *, max_bytes: int = _MAX_MEMBER_BYTES) -> bool:
    return member.isfile() and 0 <= member.size <= max_bytes and ".." not in Path(member.name.replace("\\", "/")).parts
def _parse_os_pkg_db(text: str, is_dpkg: bool) -> list[dict[str, str]]:
    pkgs, eco, ptype = [], ("Debian" if is_dpkg else "Alpine"), ("deb/debian" if is_dpkg else "apk/alpine")
    nk, vk = ("Package", "Version") if is_dpkg else ("P", "V")
    for stanza in text.split("\n\n"):
        kv = dict(line.split(":", 1) for line in stanza.splitlines() if ":" in line)
        name, ver, status = kv.get(nk, "").strip(), kv.get(vk, "").strip(), (kv.get("Status", "installed").lower() if is_dpkg else "installed")
        if name and ver and "installed" in status and "not-installed" not in status:
            pkgs.append({"name": name, "version": ver, "ecosystem": eco, "purl": f"pkg:{ptype}/{urllib.parse.quote(name, safe='')}@{urllib.parse.quote(ver, safe='.+~-')}"})
    return pkgs
def _is_baked_secret_path(norm_path: str) -> bool:
    lower, base = norm_path.lower(), Path(norm_path.lower()).name
    is_dotenv = base.startswith(".env.") and not any(tok in base for tok in ("example", "sample", "template"))
    return base in _SECRET_FILENAMES or Path(lower).suffix in _SECRET_EXTS or is_dotenv or lower.endswith(".aws/credentials")
def _scan_oci_text_secrets(text: str, label: str, out: list[dict[str, Any]]) -> None:
    out.extend(_finding("repo-guard/oci/baked-secret", label, hit.line, hit.message) for hit in security_rules.scan_provider_secrets(text, label))
    for lineno, line in enumerate(text.splitlines(), 1):
        if _PEM_HEADER_RE.search(line):
            out.append(_finding("repo-guard/oci/baked-secret", label, lineno, "Private key material baked into OCI image layer."))
        elif (m := _OCI_KV_RE.match(line)) and not security_rules.is_placeholder_secret(m.group(2)) and secret_engine.is_likely_high_randomness_secret(m.group(2)):
            out.append(_finding("repo-guard/oci/baked-secret", label, lineno, f"High-randomness secret baked into image layer for `{m.group(1)}`."))
def _inspect_layer_member(tar_obj: tarfile.TarFile, member: tarfile.TarInfo, tar_label: str, state: dict[str, Any]) -> None:
    norm = _strip_dot_slash(member.name)
    entry_label, is_secret, is_pkg_db = f"{tar_label}!/{norm}", _is_baked_secret_path(norm), norm in ("var/lib/dpkg/status", "lib/apk/db/installed")
    if is_secret:
        state["findings"].append(_finding("repo-guard/oci/baked-secret-file", entry_label, 1, f"Sensitive secret/key file `{norm}` baked into OCI image layer."))
    if not (is_secret or is_pkg_db or Path(norm).suffix.lower() in _TEXT_SCAN_EXTS):
        return
    fh = tar_obj.extractfile(member)
    raw_bytes = fh.read(_MAX_MEMBER_BYTES) if fh is not None else b""
    state["bytes"] += len(raw_bytes)
    if not raw_bytes or b"\x00" in raw_bytes[:1024]:
        return
    text = raw_bytes.decode("utf-8", errors="replace")
    if is_pkg_db:
        state["packages"].extend(_parse_os_pkg_db(text, is_dpkg=(norm == "var/lib/dpkg/status")))
    else:
        _scan_oci_text_secrets(text, entry_label, state["findings"])
def _inspect_layer_tar(tar_obj: tarfile.TarFile, tar_label: str, state: dict[str, Any]) -> None:
    for member in tar_obj.getmembers():
        if state["entries"] >= _MAX_TAR_ENTRIES or state["bytes"] >= _MAX_TOTAL_BYTES:
            break
        if _is_safe_tar_member(member):
            state["entries"] += 1
            _inspect_layer_member(tar_obj, member, tar_label, state)
def _read_tar_json(outer: tarfile.TarFile, member: tarfile.TarInfo | None) -> Any:
    fh = outer.extractfile(member) if member is not None else None
    try:
        return json.loads(fh.read(_MAX_MEMBER_BYTES).decode("utf-8", errors="replace")) if fh is not None else None
    except json.JSONDecodeError:
        return None
def _layers_from_oci_index(outer: tarfile.TarFile, members: dict[str, tarfile.TarInfo], idx: dict[str, Any]) -> list[str]:
    blobs: list[str] = []
    for mdesc in (idx.get("manifests") or [])[:4]:
        mobj = _read_tar_json(outer, members.get(f"blobs/sha256/{str(mdesc.get('digest') or '').replace('sha256:', '')}"))
        if isinstance(mobj, dict):
            blobs.extend(f"blobs/sha256/{str(ly.get('digest') or '').replace('sha256:', '')}" for ly in (mobj.get("layers") or []))
    return blobs[:_MAX_LAYERS]
def _resolve_oci_layer_paths(outer: tarfile.TarFile, members: dict[str, tarfile.TarInfo]) -> list[str]:
    docs = _read_tar_json(outer, members.get("manifest.json"))
    if isinstance(docs, list):
        return [_strip_dot_slash(lp) for doc in docs if isinstance(doc, dict) for lp in (doc.get("Layers") or [])][:_MAX_LAYERS]
    idx = _read_tar_json(outer, members.get("index.json"))
    return _layers_from_oci_index(outer, members, idx) if isinstance(idx, dict) else []
def _scan_outer_tar(outer: tarfile.TarFile, tar_name: str, state: dict[str, Any]) -> None:
    members = {_strip_dot_slash(m.name): m for m in outer.getmembers() if _is_safe_tar_member(m, max_bytes=_MAX_TOTAL_BYTES)}
    layer_paths = _resolve_oci_layer_paths(outer, members)
    if not layer_paths:
        state["layers"] = 1
        _inspect_layer_tar(outer, tar_name, state)
        return
    for lpath in layer_paths:
        if (fh := outer.extractfile(members[lpath]) if lpath in members else None) is None:
            continue
        state["layers"] += 1
        try:
            with tarfile.open(fileobj=io.BytesIO(fh.read(_MAX_TOTAL_BYTES)), mode="r:*") as layer_tar:
                _inspect_layer_tar(layer_tar, f"{tar_name}:{lpath}", state)
        except tarfile.TarError:
            continue
def scan_oci_tarball(tar_path: Path | str) -> dict[str, Any]:
    """Daemonless pure-Python OCI/Docker tarball inspector for baked secrets & OS packages."""
    p_path, state = Path(tar_path), {"entries": 0, "bytes": 0, "layers": 0, "findings": [], "packages": []}
    try:
        with tarfile.open(p_path, "r:*") as outer:
            _scan_outer_tar(outer, p_path.name, state)
    except (OSError, tarfile.TarError):
        pass
    dedup = list({(p["ecosystem"], p["name"], p["version"]): p for p in state["packages"]}.values())
    return {"tarball": str(p_path), "layers_inspected": state["layers"], "entries_inspected": state["entries"], "findings": state["findings"], "packages": dedup}
def _collect_oci_batch(oci_tarballs: list[Path | str] | None) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    results = [scan_oci_tarball(tar) for tar in (oci_tarballs or ())]
    return [f for r in results for f in r["findings"]], [p for r in results for p in r["packages"]]
def analyze_iac(root: Path | str, *, oci_tarballs: list[Path | str] | None = None, tf_plans: list[Path | str] | None = None, run_external: bool | None = None, bridge_policy: Any = None, receipts: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run GitHub Actions, Terraform/OpenTofu, K8s/Helm, and OCI tarball scanners together."""
    root_path = Path(root)
    gha = scan_github_actions(root_path, run_external=run_external, bridge_policy=bridge_policy, receipts=receipts)
    tf = scan_terraform(root_path)
    plans = [f for p in (tf_plans or ()) for f in scan_terraform_plan_json(p, root_path)]
    k8s = scan_k8s_and_helm(root_path, run_external=bool(run_external))
    oci_findings, oci_packages = _collect_oci_batch(oci_tarballs)
    all_findings = gha + tf + plans + k8s + oci_findings
    sev = Counter(f["severity"] for f in all_findings)
    return {
        "root": str(root_path), "findings": all_findings, "oci_packages": oci_packages,
        "by_scanner": {"github_actions": gha, "terraform": tf, "terraform_plan": plans, "k8s_helm": k8s, "oci": oci_findings},
        "summary": {"total_findings": len(all_findings), "oci_packages_count": len(oci_packages), "high": sev["high"], "medium": sev["medium"], "low": sev["low"]},
    }
