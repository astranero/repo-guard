"""Behavioral & edge-case tests for `contract_perf`, fast YAML, caching, git batching, and CLI startup."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import types
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import ai_repo_cli  # noqa: E402
import asyncapi_guard  # noqa: E402
import bridge_registry  # noqa: E402
import contract_catalog  # noqa: E402
import contract_catalog_diff  # noqa: E402
import contract_guard  # noqa: E402
import contract_perf  # noqa: E402
import test_tampering  # noqa: E402


def _git_init_commit(root: Path, msg: str = "init") -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=root, check=True)


def _write_min_catalog(root: Path, *, schema_prop: str = "id: {type: string}", sunset: str = "") -> None:
    (root / "shared").mkdir(parents=True, exist_ok=True)
    (root / "shared" / "common.yaml").write_text(
        f"components:\n  schemas:\n    Item:\n      type: object\n      properties:\n        {schema_prop}\n",
        encoding="utf-8",
    )
    (root / "catalog-info.yaml").write_text(
        "apiVersion: backstage.io/v1alpha1\nkind: System\nmetadata:\n  name: core\nspec:\n  owner: team\n---\n"
        "apiVersion: backstage.io/v1alpha1\nkind: Location\nmetadata:\n  name: locs\nspec:\n  targets:\n"
        "    - ./services/orders/catalog-info.yaml\n",
        encoding="utf-8",
    )
    sdir = root / "services" / "orders"
    (sdir / "contracts").mkdir(parents=True, exist_ok=True)
    (sdir / "src").mkdir(parents=True, exist_ok=True)
    (sdir / "catalog-info.yaml").write_text(
        "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: orders\n"
        "spec:\n  type: service\n  lifecycle: production\n  owner: team\n  system: core\n"
        "  providesApis: [orders-api]\n---\n"
        "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: orders-api\n"
        "spec:\n  type: openapi\n  lifecycle: production\n  owner: team\n  system: core\n"
        "  definition:\n    $text: ./contracts/openapi.yaml\n",
        encoding="utf-8",
    )
    sunset_line = f"      x-sunset: '{sunset}'\n" if sunset else ""
    (sdir / "contracts" / "openapi.yaml").write_text(
        "openapi: 3.1.0\ninfo:\n  title: orders\n  version: 1.0.0\npaths:\n  /orders:\n    get:\n"
        f"{sunset_line}"
        "      operationId: listOrders\n      responses:\n        '200':\n          description: ok\n"
        "          content:\n            application/json:\n              schema:\n"
        "                $ref: '../../../shared/common.yaml#/components/schemas/Item'\n",
        encoding="utf-8",
    )
    (sdir / "src" / "app.py").write_text("import os\ndef handler():\n    return 1\n", encoding="utf-8")


def test_fast_yaml_loaders_with_and_without_cloader() -> None:
    fake_pure_yaml = types.SimpleNamespace(
        safe_load=lambda raw: {"loaded": raw.strip()},
        safe_load_all=lambda raw: [{"part": p.strip()} for p in raw.split("---") if p.strip()],
    )
    assert contract_perf.fast_yaml_load("k: v\n", fake_pure_yaml) == {"loaded": "k: v"}
    assert contract_perf.fast_yaml_load_all("a: 1\n---\nb: 2\n", fake_pure_yaml) == [{"part": "a: 1"}, {"part": "b: 2"}]
    real_yaml = contract_guard.import_yaml_module()
    assert real_yaml is not None
    assert contract_perf.fast_yaml_load("a: 1\nb: [2, 3]\n", real_yaml) == {"a": 1, "b": [2, 3]}
    assert contract_perf.fast_yaml_load_all("a: 1\n---\nb: 2\n", real_yaml) == [{"a": 1}, {"b": 2}]


def test_load_spec_cached_invalidates_same_size_and_respects_mocked_no_yaml(tmp_path: Path) -> None:
    contract_perf.clear_caches()
    spec = tmp_path / "api.yaml"
    spec.write_text("openapi: 3.1.0\ninfo:\n  title: Alpha\n  version: 1.0.0\n", encoding="utf-8")
    assert contract_guard.load_openapi_spec(spec)["info"]["title"] == "Alpha"
    spec.write_text("openapi: 3.1.0\ninfo:\n  title: Bravo\n  version: 1.0.0\n", encoding="utf-8")
    assert contract_guard.load_openapi_spec(spec)["info"]["title"] == "Bravo"
    with mock.patch.object(contract_guard, "import_yaml_module", return_value=None):
        with pytest.raises(ValueError):
            contract_guard.load_openapi_spec(spec)
        with pytest.raises(ValueError):
            asyncapi_guard.load_asyncapi_spec(spec)


def test_closure_hash_tracks_transitive_refs_and_tool_cache_bypasses_mocks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("REPO_GUARD_CACHE_DIR", str(cache_dir))
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_min_catalog(repo)
    spec = repo / "services" / "orders" / "contracts" / "openapi.yaml"
    h1, files1 = contract_perf.compute_contract_closure_hash(spec, "openapi", repo)
    assert len(files1) == 2
    # Modify transitive shared $ref file -> closure hash MUST change
    (repo / "shared" / "common.yaml").write_text(
        "components:\n  schemas:\n    Item:\n      type: object\n      properties:\n        id: {type: integer}\n",
        encoding="utf-8",
    )
    h2, _ = contract_perf.compute_contract_closure_hash(spec, "openapi", repo)
    assert h1 != h2

    # ToolDiffCache must bypass when REPO_GUARD_NO_CACHE=1 or run_cli_tool is mocked
    with contract_perf.ToolDiffCache() as tc:
        with mock.patch.object(bridge_registry, "run_cli_tool", lambda *a, **kw: None):
            assert tc.tool_key("oasdiff", h1, h2) is None
    monkeypatch.setenv("REPO_GUARD_NO_CACHE", "1")
    with contract_perf.ToolDiffCache() as tc_off:
        assert tc_off.tool_key("oasdiff", h1, h2) is None


def test_cached_diff_refreshes_expired_sunsets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("REPO_GUARD_CACHE_DIR", str(cache_dir))
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_min_catalog(repo, sunset="2020-01-01")
    spec = repo / "services" / "orders" / "contracts" / "openapi.yaml"
    h, _ = contract_perf.compute_contract_closure_hash(spec, "openapi", repo)
    fake_cached = {
        "tool": "oasdiff",
        "diff": {"passed": True, "engine": "oasdiff", "degraded": False, "breaking_changes": [], "expired_sunsets": []},
        "old_version": "1.0.0", "new_version": "1.0.0", "major_bumped": False,
    }
    with mock.patch("shutil.which", return_value=sys.executable):
        with contract_perf.ToolDiffCache() as tc:
            key = tc.tool_key("oasdiff", h, h)
            assert key is not None
            tc.put(key, fake_cached)
        with contract_perf.ToolDiffCache() as tc2:
            req = contract_perf.ContractPairRequest("openapi", spec, spec, (repo, repo), None, h)
            info, changed = contract_perf.cached_diff_contract_pair(
                req,
                lambda *_a: (_ for _ in ()).throw(AssertionError("cache miss")),
                tool_cache=tc2,
            )
    assert not changed
    assert len(info["diff"]["expired_sunsets"]) == 1


def test_boundary_scan_cache_invalidates_on_content_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REPO_GUARD_CACHE_DIR", str(tmp_path / "cache"))
    calls = 0

    def scanner(rel: str, text: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
        nonlocal calls
        calls += 1
        return ([(1, text.strip(), rel)], [(2, "SVC_URL")])

    with contract_perf.BoundaryScanCache() as cache:
        r1 = contract_perf.scan_boundary_file_cached(cache, "services/a/app.py", "import foo\n", scanner)
    assert calls == 1
    with contract_perf.BoundaryScanCache() as cache2:
        r2 = contract_perf.scan_boundary_file_cached(cache2, "services/a/app.py", "import foo\n", scanner)
        r3 = contract_perf.scan_boundary_file_cached(cache2, "services/a/app.py", "import bar\n", scanner)
    assert r2 == r1
    assert calls == 2
    assert r3[0][0][1] == "import bar"


def test_resolve_git_root_normal_subdir_worktree_and_nongit(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    sub = repo / "a" / "b"
    sub.mkdir(parents=True)
    (repo / "README.md").write_text("hi\n", encoding="utf-8")
    _git_init_commit(repo)
    assert contract_perf.resolve_git_root(repo) == repo.resolve()
    assert contract_perf.resolve_git_root(sub) == repo.resolve()
    wt = tmp_path / "wt"
    subprocess.run(["git", "worktree", "add", "-q", str(wt), "-b", "wt-branch"], cwd=repo, check=True)
    try:
        assert contract_perf.resolve_git_root(wt) == wt.resolve()
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=repo, check=False)
    nongit = tmp_path / "outside"
    nongit.mkdir()
    with pytest.raises(ValueError):
        contract_perf.resolve_git_root(nongit)


def test_catalog_diff_handles_symlinked_root_and_seed_materialization(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REPO_GUARD_CACHE_DIR", str(tmp_path / "cache"))
    repo = tmp_path / "real_repo"
    repo.mkdir()
    _write_min_catalog(repo)
    _git_init_commit(repo)
    # Modify contract (non-breaking addition) and invoke through a symlinked path (macOS /var regression)
    spec = repo / "services" / "orders" / "contracts" / "openapi.yaml"
    spec.write_text(
        spec.read_text(encoding="utf-8") + "  /orders/health:\n    get:\n      operationId: health\n      responses:\n        '200':\n          description: ok\n",
        encoding="utf-8",
    )
    link = tmp_path / "link_repo"
    try:
        os.symlink(repo, link, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    report = contract_catalog_diff.run_catalog_diff(
        link, contract_catalog.discover_catalog, base="HEAD", allow_degraded=True,
    )
    assert report["passed"] is True
    assert len(report["apis"]) == 1


def test_git_cat_file_batch_and_multi_file_tampering(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    for idx in range(5):
        (repo / "tests" / f"test_mod_{idx}.py").write_text(
            f"def test_ok_{idx}():\n    assert {idx} + 1 == {idx + 1}\n    assert {idx} + 2 == {idx + 2}\n",
            encoding="utf-8",
        )
    _git_init_commit(repo)
    blobs = contract_perf.git_cat_file_batch(repo, ["HEAD:tests/test_mod_0.py", "HEAD:tests/missing.py", "HEAD:tests/test_mod_4.py"])
    assert "HEAD:tests/test_mod_0.py" in blobs
    assert "HEAD:tests/test_mod_4.py" in blobs
    assert "HEAD:tests/missing.py" not in blobs
    # Drop an assertion in mod_2
    (repo / "tests" / "test_mod_2.py").write_text("def test_ok_2():\n    assert 2 + 1 == 3\n", encoding="utf-8")
    res = test_tampering.analyze_test_tampering(repo, base="HEAD")
    assert any(f["rule_id"].endswith("assertions-removed") for f in res["findings"])


def test_ai_repo_cli_lazy_exports_and_inprocess_detectors(tmp_path: Path) -> None:
    assert callable(ai_repo_cli.cmd_check)
    assert hasattr(ai_repo_cli.check_runner, "assemble_check_context")
    assert hasattr(ai_repo_cli.reporters, "build_sarif")
    assert isinstance(ai_repo_cli.SCAFFOLD_CMDS, dict) and "init" in ai_repo_cli.SCAFFOLD_CMDS
    with pytest.raises(AttributeError):
        _ = ai_repo_cli.definitely_missing_attr_xyz
    (tmp_path / "app.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    for mod in ("slop_detector", "drift_detector", "structure_detector"):
        data = ai_repo_cli._run_module_json(mod, [str(tmp_path), "--json"])
        assert isinstance(data, dict) and bool(data)
        assert any(k in data for k in ("score", "summary", "issues", "files", "findings"))


def test_deleted_ref_file_in_worktree_catches_breaking_and_consumer_usage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REPO_GUARD_CACHE_DIR", str(tmp_path / "cache"))
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_min_catalog(repo, schema_prop="id: {type: string}\n        nick: {type: string}")
    (repo / "catalog-info.yaml").write_text(
        (repo / "catalog-info.yaml").read_text(encoding="utf-8") + "    - ./services/billing/catalog-info.yaml\n",
        encoding="utf-8",
    )
    bdir = repo / "services" / "billing"
    (bdir / "src").mkdir(parents=True)
    (bdir / "catalog-info.yaml").write_text(
        "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: billing\n"
        "spec:\n  type: service\n  lifecycle: production\n  owner: team\n  system: core\n"
        "  consumesApis: [orders-api]\n",
        encoding="utf-8",
    )
    (bdir / "src" / "app.py").write_text("def read_nick(order):\n    return order.nick\n", encoding="utf-8")
    _git_init_commit(repo)
    # Delete shared $ref target without touching openapi.yaml or catalog-info.yaml
    (repo / "shared" / "common.yaml").unlink()
    pol = bridge_registry.BridgePolicy(mode="builtin")
    rep = contract_catalog_diff.run_catalog_diff(
        repo, contract_catalog.discover_catalog, base="HEAD", allow_degraded=True, bridge_policy=pol,
    )
    rules = {f["rule_id"] for f in rep["findings"]}
    assert rep["passed"] is False
    assert "repo-guard/contracts/breaking-change" in rules
    assert "repo-guard/contracts/consumer-optional-field-removed" in rules


def test_sibling_proto_break_caught_in_worktree_and_warm_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REPO_GUARD_CACHE_DIR", str(tmp_path / "cache"))
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "catalog-info.yaml").write_text(
        "apiVersion: backstage.io/v1alpha1\nkind: System\nmetadata:\n  name: core\nspec:\n  owner: team\n---\n"
        "apiVersion: backstage.io/v1alpha1\nkind: Location\nmetadata:\n  name: locs\nspec:\n  targets:\n"
        "    - ./services/orders/catalog-info.yaml\n",
        encoding="utf-8",
    )
    sdir = repo / "services" / "orders"
    (sdir / "proto").mkdir(parents=True)
    (sdir / "catalog-info.yaml").write_text(
        "apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: orders\n"
        "spec:\n  type: service\n  lifecycle: production\n  owner: team\n  system: core\n"
        "  providesApis: [orders-grpc]\n---\n"
        "apiVersion: backstage.io/v1alpha1\nkind: API\nmetadata:\n  name: orders-grpc\n"
        "spec:\n  type: grpc\n  lifecycle: production\n  owner: team\n  system: core\n"
        "  definition:\n    $text: ./proto/orders.proto\n",
        encoding="utf-8",
    )
    (sdir / "proto" / "orders.proto").write_text('syntax = "proto3";\npackage orders.v1;\nmessage Order { string id = 1; }\n', encoding="utf-8")
    (sdir / "proto" / "extra.proto").write_text('syntax = "proto3";\npackage orders.v1;\nmessage Extra { string code = 1; string name = 2; }\n', encoding="utf-8")
    _git_init_commit(repo)
    # Prime cache with clean state first
    clean = contract_catalog_diff.run_catalog_diff(
        repo, contract_catalog.discover_catalog, base="HEAD", allow_degraded=True,
    )
    assert clean["passed"] is True
    # Now break sibling proto file without editing orders.proto
    (sdir / "proto" / "extra.proto").write_text('syntax = "proto3";\npackage orders.v1;\nmessage Extra { string code = 1; }\n', encoding="utf-8")
    wt_rep = contract_catalog_diff.run_catalog_diff(
        repo, contract_catalog.discover_catalog, base="HEAD", allow_degraded=True,
    )
    # Also verify strict buf breaking detection deterministically even without buf on PATH
    fake_buf = bridge_registry.CliRunOutcome(
        tool="buf", available=True, ok=False, returncode=100,
        stdout=json.dumps({"path": "extra.proto", "start_line": 3, "type": "FIELD_NO_DELETE", "message": 'Previously present field "2" with name "name" on message "Extra" was deleted.'}) + "\n",
        stderr="",
    )
    with mock.patch("shutil.which", return_value="/usr/bin/buf"), mock.patch.object(bridge_registry, "run_cli_tool", return_value=fake_buf):
        mocked_rep = contract_catalog_diff.run_catalog_diff(repo, contract_catalog.discover_catalog, base="HEAD")
    assert mocked_rep["passed"] is False
    assert any(f["rule_id"] == "repo-guard/contracts/breaking-change" for f in mocked_rep["findings"])
    # Closure hash MUST change when sibling proto changes
    h_before = contract_perf.compute_contract_closure_hash(sdir / "proto" / "orders.proto", "proto", repo)[0]
    (sdir / "proto" / "extra.proto").write_text('syntax = "proto3";\npackage orders.v1;\nmessage Extra { string code = 1; string name = 2; }\n', encoding="utf-8")
    h_restored = contract_perf.compute_contract_closure_hash(sdir / "proto" / "orders.proto", "proto", repo)[0]
    assert h_before != h_restored
    if wt_rep["apis"][0].get("engine") == "buf":
        assert wt_rep["passed"] is False
        assert any(f["rule_id"] == "repo-guard/contracts/breaking-change" for f in wt_rep["findings"])


def test_resolve_git_root_rejects_decoy_and_dotgit_subdirs(tmp_path: Path) -> None:
    decoy = tmp_path / "decoy"
    (decoy / ".git").mkdir(parents=True)
    with pytest.raises(ValueError):
        contract_perf.resolve_git_root(decoy)
    real = tmp_path / "real"
    real.mkdir()
    (real / "a.txt").write_text("hi\n", encoding="utf-8")
    _git_init_commit(real)
    with pytest.raises(ValueError):
        contract_perf.resolve_git_root(real / ".git" / "objects")


def test_check_diff_json_does_not_leak_inproc_stderr(tmp_path: Path) -> None:
    repo = tmp_path / "clean_repo"
    repo.mkdir()
    (repo / "AGENTS.md").write_text("# Agents\n- keep clean\n", encoding="utf-8")
    (repo / "app.py").write_text("def inc(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
    _git_init_commit(repo)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.run(
        [sys.executable, "-m", "ai_repo_cli", "check", str(repo), "--diff", "HEAD", "--no-sca", "--no-security", "--format", "json"],
        env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    assert "Loaded taste profile" not in proc.stderr
    assert "no changed files in diff" not in proc.stderr
    parsed = json.loads(proc.stdout)
    assert "scores" in parsed


def test_run_module_json_catches_inproc_system_exit(tmp_path: Path) -> None:
    with mock.patch.object(ai_repo_cli, "_run_inproc_json", side_effect=SystemExit(1)):
        assert ai_repo_cli._run_module_json("slop_detector", [str(tmp_path)]) == {}
