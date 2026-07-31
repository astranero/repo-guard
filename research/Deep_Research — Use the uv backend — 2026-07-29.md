---
title: "Use the uv backend"
type: source
created: "2026-07-29T20:43:00.694685"
source: "https://pipx.pypa.io/latest/how-to/use-uv-backend.html"
word_count: 479
tags: [research-source, web]
anchor_id: "d61d03002"
---
Make pipx use [uv](https://github.com/astral-sh/uv) to create virtual environments and install packages in place of pip and venv. The CLI surface stays the same.

For why uv is faster and how pipx compares to Astral’s standalone `uv tool`, see [Comparisons](https://pipx.pypa.io/latest/explanation/comparisons.html).

## Make uv available[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#make-uv-available "Link to this heading")

Install pipx with the `uv` extra so it ships the bundled binary:

$ pipx install pipx[uv]

Or install uv however you like (`brew install uv`, `cargo install uv`) and put it on `PATH`; pipx picks it up automatically. New venvs then default to uv. Existing venvs keep their recorded backend.

## How pipx picks a backend[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#how-pipx-picks-a-backend "Link to this heading")

## Choose a backend explicitly[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#choose-a-backend-explicitly "Link to this heading")

$ pipx install black --backend pip
$ pipx install ruff --backend uv
$ PIPX_DEFAULT_BACKEND=uv pipx install ruff
$ pipx environment --value PIPX_RESOLVED_BACKEND

`install`, `install-all`, `inject`, `upgrade`, `upgrade-all`, `reinstall`, `reinstall-all`, and `run` all accept `--backend`. Switch an installed venv with `pipx reinstall NAME --backend uv`.

## What changes under uv[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#what-changes-under-uv "Link to this heading")

*   pipx creates venvs with `uv venv`. The venv contains no `pip` and no `pipx_shared.pth` file.

*   `pipx runpip` runs `uv pip <args> --python <venv>/bin/python`. uv rejects flags it does not understand rather than dropping them silently.

*   `pipx run` execs `uv tool run`; its cache lives in uv’s cache directory. Pass `--no-cache` to skip it or `--refresh` to rebuild the cached environment.

*   `pipx run script.py` execs `uv run --script script.py` for PEP 723 inline scripts.

*   `--cooldown DAYS` maps to uv’s `--exclude-newer P{DAYS}D`. Relative cooldowns need uv 0.9.17 or newer.

## Limitations[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#limitations "Link to this heading")

*   `pipx install pip --backend uv` errors: a uv venv has no pip. Use `--backend pip`.

*   `pipx run --backend uv` does not honor `[pipx.run]` entry points; `uv tool run` sees only standard console scripts. Use `--backend pip` when your package declares them.

*   Some `--pip-args` values have no `uv tool run` equivalent (`--editable`, `--no-build-isolation`); pipx errors instead of dropping them. See [Use a private index](https://pipx.pypa.io/latest/how-to/use-private-index.html) for which flags uv translates.

*   `pipx run --backend uv` against URL or named-pipe scripts falls back to a pipx-managed venv, because 
```
uv run
--script
```
 reads PEP 723 metadata off disk and runtime-fetched content has no on-disk path. pipx logs a warning.

## Cache layout[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#cache-layout "Link to this heading")

Under the uv backend, `pipx run` caches in `UV_CACHE_DIR` instead of `PIPX_VENV_CACHEDIR`. Switching the default backend on a host that already used `pipx run` leaves the old pipx cache behind. Find it with `pipx cache dir` and remove its environments with `pipx cache purge`. The 14-day expiry sweep pipx applies to its own cache does not extend to uv’s cache, which uv manages on its own schedule (`uv cache clean`).

## Verify it[¶](https://pipx.pypa.io/latest/how-to/use-uv-backend.html#verify-it "Link to this heading")

$ pipx environment --value PIPX_RESOLVED_BACKEND

It prints `uv` when pipx will use the uv backend for new venvs.