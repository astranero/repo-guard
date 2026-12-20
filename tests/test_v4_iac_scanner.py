"""Comprehensive tests for repo-guard v4.0 module: iac_scanner.py."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

import iac_scanner  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers and fixtures for OCI/Docker tarballs and IaC manifests
# ---------------------------------------------------------------------------

def _make_tar_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, payload in entries.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(payload)
            tf.addfile(info, io.BytesIO(payload))
    return buf.getvalue()


def _write_docker_save_tar(dest: Path, layer_entries: dict[str, bytes]) -> Path:
    layer_bytes = _make_tar_bytes(layer_entries)
    manifest = json.dumps([{"Config": "cfg.json", "Layers": ["layer1/layer.tar"]}]).encode("utf-8")
    dest.write_bytes(_make_tar_bytes({"manifest.json": manifest, "layer1/layer.tar": layer_bytes}))
    return dest


def _write_oci_layout_tar(dest: Path, layer_entries: dict[str, bytes]) -> Path:
    layer_bytes = _make_tar_bytes(layer_entries)
    layer_sha = hashlib.sha256(layer_bytes).hexdigest()
    manifest_bytes = json.dumps({
        "schemaVersion": 2,
        "layers": [{"mediaType": "application/vnd.oci.image.layer.v1.tar", "digest": f"sha256:{layer_sha}"}],
    }).encode("utf-8")
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    index_bytes = json.dumps({"schemaVersion": 2, "manifests": [{"digest": f"sha256:{manifest_sha}"}]}).encode("utf-8")
    dest.write_bytes(_make_tar_bytes({
        "index.json": index_bytes,
        f"blobs/sha256/{manifest_sha}": manifest_bytes,
        f"blobs/sha256/{layer_sha}": layer_bytes,
    }))
    return dest


_VULN_GHA_WORKFLOW = (
    "name: Release\n"
    "on:\n"
    "  pull_request_target:\n"
    "  release:\n"
    "    types: [published]\n"
    "permissions: write-all\n"
    "jobs:\n"
    "  publish:\n"
    "    permissions:\n"
    "      id-token: write\n"
    "    steps:\n"
    "      - uses: actions/checkout@v4\n"
    "        with:\n"
    "          ref: ${{ github.event.pull_request.head.sha }}\n"
    "      - uses: actions/cache@v4\n"
    "        with:\n"
    "          path: ~/.cache\n"
    "          key: release-cache\n"
    "      - name: Unsafe script\n"
    "        run: |\n"
    "          echo \"Title: ${{ github.event.issue.title }}\"\n"
    "          echo \"BODY=${{ github.event.comment.body }}\" >> $GITHUB_ENV\n"
    "      - uses: actions/upload-artifact@v4\n"
    "        with:\n"
    "          name: dist\n"
    "  reusable:\n"
    "    uses: org/repo/.github/workflows/sub.yml@main\n"
    "    secrets: inherit\n"
)


def _safe_gha_workflow(sha: str) -> str:
    return (
        "name: Release Safe\n"
        "on:\n"
        "  release:\n"
        "    types: [published]\n"
        "permissions:\n"
        "  contents: read\n"
        "jobs:\n"
        "  build:\n"
        "    steps:\n"
        f"      - uses: actions/checkout@{sha}\n"
        "        with:\n"
        "          persist-credentials: false\n"
        f"      - uses: actions/cache@{sha}\n"
        "        with:\n"
        "          cache-mode: none\n"
        f"      - uses: astral-sh/setup-uv@{sha}\n"
        "        with:\n"
        "          enable-cache: false\n"
        f"      - uses: actions/cache/restore@{sha}\n"
        "        with:\n"
        "          lookup-only: true\n"
        "      - name: Safe env indirection\n"
        "        env:\n"
        "          ISSUE_TITLE: ${{ github.event.issue.title }}\n"
        "        run: |\n"
        "          echo \"$ISSUE_TITLE\"\n"
        f"      - uses: actions/upload-artifact@{sha}\n"
        "        with:\n"
        "          name: dist\n"
    )


_SAMPLE_TF_MAIN = (
    'resource "aws_s3_bucket" "logs" {\n'           # line 1
    '  bucket = "prod-logs"\n'                       # line 2
    '  acl    = "public-read"\n'                     # line 3
    '}\n\n'                                          # line 4-5
    'resource "aws_iam_policy" "admin" {\n'          # line 6
    '  policy = <<EOF\n'                             # line 7
    '  {"Statement":[{"Effect":"Allow","Action":"*","Resource":"*"}]}\n'
    'EOF\n'
    '}\n\n'
    'resource "aws_db_instance" "main" {\n'          # line 12
    '  storage_encrypted = false\n'                  # line 13
    '  password          = "SuperSecretDb99!"\n'     # line 14
    '}\n\n'
    'resource "aws_security_group" "web" {\n'        # line 17
    '  ingress {\n'
    '    from_port   = 443\n'
    '    to_port     = 443\n'
    '    cidr_blocks = ["0.0.0.0/0"]\n'              # HTTPS is safe -> NOT flagged
    '  }\n'
    '  ingress {\n'
    '    from_port   = 22\n'
    '    to_port     = 22\n'
    '    cidr_blocks = ["0.0.0.0/0"]\n'              # SSH open -> FLAGGED
    '  }\n'
    '}\n\n'
    'resource "aws_instance" "app" {\n'              # line 30
    '  metadata_options {\n'
    '    http_tokens = "optional"\n'
    '  }\n'
    '}\n'
)

_HELM_DEPLOYMENT_YAML = (
    "{{- if .Values.enabled }}\n"                   # line 1
    "apiVersion: apps/v1\n"                          # line 2
    "kind: Deployment\n"                             # line 3
    "metadata:\n"                                    # line 4
    "  name: {{ include \"api.fullname\" . }}\n"     # line 5
    "  namespace: prod\n"                            # line 6
    "spec:\n"                                        # line 7
    "  template:\n"                                  # line 8
    "    spec:\n"                                    # line 9
    "      hostPID: true\n"                          # line 10
    "      hostNetwork: true\n"                      # line 11
    "      volumes:\n"                               # line 12
    "        - name: host-vol\n"                     # line 13
    "          hostPath:\n"                          # line 14
    "            path: /var/run/docker.sock\n"       # line 15
    "      containers:\n"                            # line 16
    "        - name: app\n"                          # line 17
    "          image: {{ .Values.image | quote }}\n" # line 18
    "          securityContext:\n"                   # line 19
    "            privileged: true\n"                 # line 20
    "            allowPrivilegeEscalation: true\n"   # line 21
    "            capabilities:\n"                    # line 22
    "              add:\n"                           # line 23
    "                - SYS_ADMIN\n"                  # line 24
    "{{- end }}\n"                                   # line 25
    "---\n"                                          # line 26
    "apiVersion: rbac.authorization.k8s.io/v1\n"     # line 27
    "kind: ClusterRole\n"                            # line 28
    "rules:\n"                                       # line 29
    "  - resources: [\"secrets\", \"pods/exec\"]\n"  # line 30
    "    verbs: [\"*\"]\n"                           # line 31
)

_HARDENED_K8S_YAML = (
    "apiVersion: apps/v1\n"
    "kind: Deployment\n"
    "metadata:\n"
    "  name: web\n"
    "  namespace: secure-ns\n"
    "spec:\n"
    "  template:\n"
    "    spec:\n"
    "      containers:\n"
    "        - name: web\n"
    "          securityContext:\n"
    "            runAsNonRoot: true\n"
    "            readOnlyRootFilesystem: true\n"
    "            allowPrivilegeEscalation: false\n"
    "            capabilities:\n"
    "              drop:\n"
    "                - ALL\n"
    "---\n"
    "apiVersion: networking.k8s.io/v1\n"
    "kind: NetworkPolicy\n"
    "metadata:\n"
    "  name: web-netpol\n"
    "  namespace: secure-ns\n"
)


def test_gha_deep_security_and_negative_mitigations(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "release-bad.yml").write_text(_VULN_GHA_WORKFLOW, encoding="utf-8")

    bad_hits = iac_scanner.scan_github_actions(tmp_path)
    bad_rules = {f["rule_id"] for f in bad_hits}
    assert {
        "repo-guard/gha/cache-poisoning", "repo-guard/gha/pwn-request",
        "repo-guard/gha/artipacked", "repo-guard/gha/template-injection",
        "repo-guard/gha/unpinned-action", "repo-guard/gha/secrets-inherit",
        "repo-guard/gha/excessive-permissions",
    }.issubset(bad_rules)
    assert sum(1 for f in bad_hits if f["rule_id"] == "repo-guard/gha/template-injection") == 2

    # Properly mitigated release workflow -> ZERO false positives!
    safe_root = tmp_path / "safe_gha"
    safe_wf = safe_root / ".github" / "workflows"
    safe_wf.mkdir(parents=True)
    (safe_wf / "release-safe.yml").write_text(_safe_gha_workflow("a" * 40), encoding="utf-8")
    assert iac_scanner.scan_github_actions(safe_root) == []


def test_terraform_static_and_plan_json_source_line_mapping(tmp_path: Path) -> None:
    infra = tmp_path / "infra"
    infra.mkdir()
    (infra / "main.tf").write_text(_SAMPLE_TF_MAIN, encoding="utf-8")

    static_hits = iac_scanner.scan_terraform(tmp_path)
    static_rules = {f["rule_id"] for f in static_hits}
    assert {
        "repo-guard/tf/public-bucket", "repo-guard/tf/wildcard-iam",
        "repo-guard/tf/unencrypted-storage", "repo-guard/tf/hardcoded-secret",
        "repo-guard/tf/open-ingress", "repo-guard/tf/imdsv1",
    }.issubset(static_rules)
    assert sum(1 for f in static_hits if f["rule_id"] == "repo-guard/tf/open-ingress") == 1

    # Dual-mode plan JSON resolving variables & mapping exact .tf file + line numbers!
    plan_file = tmp_path / "tfplan.json"
    plan_data = {"planned_values": {"root_module": {
        "resources": [
            {"address": "aws_s3_bucket.logs", "type": "aws_s3_bucket", "values": {"acl": "public-read"}},
            {"address": "aws_db_instance.main", "type": "aws_db_instance", "values": {"storage_encrypted": False}},
        ],
        "child_modules": [{"address": "module.net", "resources": [
            {"address": "module.net.aws_security_group.web", "type": "aws_security_group",
             "values": {"ingress": [{"from_port": 3389, "to_port": 3389, "cidr_blocks": ["0.0.0.0/0"]}]}},
            {"address": "module.net.aws_instance.app", "type": "aws_instance",
             "values": {"metadata_options": [{"http_tokens": "optional"}]}},
        ]}],
    }}}
    plan_file.write_text(json.dumps(plan_data), encoding="utf-8")

    by_rule = {f["rule_id"]: f for f in iac_scanner.scan_terraform_plan_json(plan_file, tmp_path)}
    assert by_rule["repo-guard/tf/public-bucket"]["file"] == "infra/main.tf" and by_rule["repo-guard/tf/public-bucket"]["line"] == 1
    assert by_rule["repo-guard/tf/unencrypted-storage"]["line"] == 12
    assert by_rule["repo-guard/tf/open-ingress"]["file"] == "infra/main.tf" and by_rule["repo-guard/tf/open-ingress"]["line"] == 17
    assert by_rule["repo-guard/tf/imdsv1"]["line"] == 30


def test_k8s_manifests_helm_templates_and_hardened_negative_case(tmp_path: Path) -> None:
    chart = tmp_path / "charts" / "api"
    (chart / "templates").mkdir(parents=True)
    (chart / "Chart.yaml").write_text("apiVersion: v2\nname: api\nversion: 0.1.0\n", encoding="utf-8")
    (chart / "templates" / "deployment.yaml").write_text(_HELM_DEPLOYMENT_YAML, encoding="utf-8")

    hits = iac_scanner.scan_k8s_and_helm(tmp_path)
    rules = {f["rule_id"] for f in hits}
    assert {
        "repo-guard/k8s/host-pid", "repo-guard/k8s/host-network",
        "repo-guard/k8s/host-path", "repo-guard/k8s/privileged-container",
        "repo-guard/k8s/privilege-escalation", "repo-guard/k8s/dangerous-capability",
        "repo-guard/k8s/missing-run-as-non-root", "repo-guard/k8s/missing-readonly-rootfs",
        "repo-guard/k8s/wildcard-rbac", "repo-guard/k8s/missing-network-policy",
    }.issubset(rules)
    # Exact line numbers preserved despite Helm {{ ... }} directives!
    by_rule = {f["rule_id"]: f["line"] for f in hits}
    assert by_rule["repo-guard/k8s/host-pid"] == 10
    assert by_rule["repo-guard/k8s/privileged-container"] == 20
    assert by_rule["repo-guard/k8s/dangerous-capability"] == 24

    # Hardened K8s Deployment + companion NetworkPolicy + capabilities.drop: [ALL] -> ZERO findings!
    safe_dir = tmp_path / "hardened_k8s"
    safe_dir.mkdir()
    (safe_dir / "deploy.yaml").write_text(_HARDENED_K8S_YAML, encoding="utf-8")
    assert iac_scanner.scan_k8s_and_helm(safe_dir) == []


def test_daemonless_oci_tarball_secrets_os_packages_and_unified_entrypoint(tmp_path: Path) -> None:
    dpkg_status = (
        b"Package: openssl\nStatus: install ok installed\nVersion: 3.0.11-1~deb12u2\n\n"
        b"Package: old-removed\nStatus: deinstall ok config-files\nVersion: 1.0.0\n"
    )
    apk_db = b"P:musl\nV:1.2.4-r2\n\nP:busybox\nV:1.36.1-r5\n"
    docker_tar = _write_docker_save_tar(tmp_path / "app-docker.tar", {
        "app/.env": b"API_SECRET_KEY=Qx9kLmP2vR7wTz4nB8yJ6cH3fD5gS1aE\n",
        "root/.aws/credentials": b"[default]\naws_secret_access_key=k8P2mX9vQ4zL7wN3bR6tY1cF5jH0dG2s\n",
        "../../etc/traversal.txt": b"must be ignored safely",
        "var/lib/dpkg/status": dpkg_status,
        "lib/apk/db/installed": apk_db,
    })
    oci_res = iac_scanner.scan_oci_tarball(docker_tar)
    assert oci_res["layers_inspected"] == 1
    oci_rules = {f["rule_id"] for f in oci_res["findings"]}
    assert "repo-guard/oci/baked-secret-file" in oci_rules
    assert "repo-guard/oci/baked-secret" in oci_rules
    # Traversal entry must never appear in findings!
    assert all("traversal.txt" not in f["file"] for f in oci_res["findings"])

    pkgs = {(p["ecosystem"], p["name"], p["version"]): p["purl"] for p in oci_res["packages"]}
    assert pkgs[("Debian", "openssl", "3.0.11-1~deb12u2")] == "pkg:deb/debian/openssl@3.0.11-1~deb12u2"
    assert ("Debian", "old-removed", "1.0.0") not in pkgs
    assert pkgs[("Alpine", "musl", "1.2.4-r2")] == "pkg:apk/alpine/musl@1.2.4-r2"
    assert pkgs[("Alpine", "busybox", "1.36.1-r5")] == "pkg:apk/alpine/busybox@1.36.1-r5"

    # Also test OCI Image Layout (`index.json` + `blobs/sha256/...`) and unified `analyze_iac`.
    oci_tar = _write_oci_layout_tar(tmp_path / "app-oci.tar", {"lib/apk/db/installed": apk_db, "app/id_rsa": b"dummy"})
    unified = iac_scanner.analyze_iac(tmp_path, oci_tarballs=[docker_tar, oci_tar])
    assert unified["summary"]["total_findings"] >= 3
    assert unified["summary"]["oci_packages_count"] >= 3
    assert set(unified["by_scanner"]) == {"github_actions", "terraform", "terraform_plan", "k8s_helm", "oci"}


def test_gha_edge_cases_setup_cache_cross_job_and_zero_indent(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    sha = "b" * 40
    # Untrusted issue_comment + setup-python cache + top-level write perms + zero-indent steps
    (wf_dir / "comment.yml").write_text(
        "on:\n"
        "  - issue_comment\n"
        "permissions:\n"
        "  contents: write\n"
        "jobs:\n"
        "  a:\n"
        "    steps:\n"
        f"    - uses: actions/checkout@{sha}\n"
        f"    - uses: actions/setup-python@{sha}\n"
        "      with:\n"
        "        cache: pip\n"
        "  b:\n"
        "    steps:\n"
        f"    - uses: actions/upload-artifact@{sha}\n"
        "      with:\n"
        "        name: logs\n",
        encoding="utf-8",
    )
    hits = iac_scanner.scan_github_actions(tmp_path)
    rules = {f["rule_id"] for f in hits}
    assert "repo-guard/gha/cache-poisoning" in rules
    assert "repo-guard/gha/excessive-permissions" in rules
    # Checkout in job a and upload-artifact in job b must NOT trigger cross-job artipacked!
    assert "repo-guard/gha/artipacked" not in rules

    # setup-python WITHOUT cache in a release workflow -> zero cache-poisoning findings.
    rel_root = tmp_path / "rel_no_cache"
    (rel_root / ".github" / "workflows").mkdir(parents=True)
    (rel_root / ".github" / "workflows" / "release.yml").write_text(
        "on: release\n"
        "jobs:\n"
        "  pub:\n"
        "    steps:\n"
        f"      - uses: actions/setup-python@{sha}\n"
        "        with:\n"
        "          python-version: '3.12'\n",
        encoding="utf-8",
    )
    assert iac_scanner.scan_github_actions(rel_root) == []


def test_tofu_deny_negative_and_plan_wildcard_iam(tmp_path: Path) -> None:
    (tmp_path / "iam.tofu").write_text(
        'data "aws_iam_policy_document" "wc" {\n'
        '  statement {\n'
        '    actions   = ["*"]\n'
        '    resources = ["*"]\n'
        '  }\n'
        '}\n'
        'resource "aws_iam_policy" "deny_all" {\n'
        '  policy = "{\\"Statement\\":[{\\"Effect\\":\\"Deny\\",\\"Action\\":\\"*\\",\\"Resource\\":\\"*\\"}]}"\n'
        '}\n'
        'resource "aws_db_instance" "safe" {\n'
        '  password = "changeme_placeholder"\n'
        '}\n',
        encoding="utf-8",
    )
    hits = iac_scanner.scan_terraform(tmp_path)
    assert [f["rule_id"] for f in hits] == ["repo-guard/tf/wildcard-iam"]

    plan = tmp_path / "plan.json"
    pol_json = json.dumps({"Statement": [{"Effect": "Allow", "Action": ["*"], "Resource": "*"}]})
    plan.write_text(json.dumps({
        "planned_values": {"root_module": {"resources": [
            {"address": "aws_iam_policy.bad", "type": "aws_iam_policy", "values": {"policy": pol_json}},
        ]}}
    }), encoding="utf-8")
    plan_hits = iac_scanner.scan_terraform_plan_json(plan, tmp_path)
    assert [f["rule_id"] for f in plan_hits] == ["repo-guard/tf/wildcard-iam"]


def test_oci_plain_tar_pem_dotenv_example_and_corrupt_handling(tmp_path: Path) -> None:
    pem_body = ("-----BEGIN " + "RSA PRIVATE KEY" + "-----\nMIIEpAIBAAKCAQEA\n").encode("utf-8")
    plain_tar = tmp_path / "plain.tar"
    plain_tar.write_bytes(_make_tar_bytes({
        "app/.env.example": b"API_KEY=example_placeholder_value\n",
        "app/.npmrc": b"//registry.npmjs.org/:_authToken=npm_" + b"1234567890abcdef1234567890abcdef1234\n",
        "etc/ssl/server.key": pem_body,
    }))
    res = iac_scanner.scan_oci_tarball(plain_tar)
    assert res["layers_inspected"] == 1
    assert all(".env.example" not in f["file"] for f in res["findings"])
    assert any(".npmrc" in f["file"] for f in res["findings"])
    assert any("server.key" in f["file"] for f in res["findings"])

    # Corrupt & missing tarball degrade gracefully.
    bad_tar = tmp_path / "corrupt.tar"
    bad_tar.write_bytes(b"not a tar archive")
    assert iac_scanner.scan_oci_tarball(bad_tar)["findings"] == []
    assert iac_scanner.scan_oci_tarball(tmp_path / "missing.tar")["findings"] == []
