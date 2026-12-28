# AGENTS.md — repo-guard

- **Stack:** Python 3.11+ (LibCST + Tree-sitter), React 19 + TypeScript + Vite (`frontend/`)
- **State & Config:** `.repo-guard/` (created lazily when needed; reads legacy `.ai/` fallback)

## Verify & Test Commands

Run after edits before finishing:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 pytest -p no:cacheprovider -q
PYTHONDONTWRITEBYTECODE=1 repo-guard check . --no-sca --no-security
PYTHONDONTWRITEBYTECODE=1 repo-guard value-stream . --json
```

Frontend SPA rebuilds MUST run outside Google Drive (copy `frontend/` to `/tmp/rg-ui-build`, run `npm ci && npm run build`, copy only `dist/` back to `src/repo_guard_ui/dist/` and `frontend/dist/`, then remove `/tmp/rg-ui-build`). Never leave `node_modules/` in the repo.

## Repository Layout

- `src/` — Core pure-Python analyzers, CLI (`ai_repo_cli.py`), state resolver (`state_paths.py`), context scaffolding (`context_scaffold.py`), MCP server, and workbench HTTP server
- `src/repo_guard_ui/dist/` — Packaged React 19 Workbench SPA bundle
- `frontend/` — React 19 + TypeScript + Tailwind v4 Workbench source
- `tests/` — Unittest & regression suites (`test_packaging.py` enforces `pyproject.toml` completeness)
- `benchmark/` — Offline security, maintainability, and external validation benchmarks

## Critical Invariants & Engineering Guardrails

- **Packaging invariant:** Register EVERY new Python module in `src/` under `[tool.setuptools] py-modules` in `pyproject.toml` (`tests/test_packaging.py` enforces this).
- **Function & module budgets:** Keep functions `<= 60` lines (cyclomatic `<= 12`, cognitive `<= 15`) and source modules `<= 600` lines.
- **Architecture & security:** Keep classes cohesive (`LCOM4 == 1`); avoid cross-module private imports, bare `except: pass`, `shell=True`, and hardcoded secrets.
- **Test integrity:** Every test must contain real behavioral assertions (never tautological assertions like `assert True` or assertion-free smoke tests).
- **Google Drive hygiene:** Always run Python with `PYTHONDONTWRITEBYTECODE=1` to avoid `__pycache__/` sync clutter.
