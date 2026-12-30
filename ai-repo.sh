#!/usr/bin/env bash
#===============================================================================
# repo-guard / ai-repo — Thin Bash wrapper over the pure-Python CLI
#
# All analysis and scaffolding commands are implemented in pure Python
# (`src/ai_repo_cli.py` + `src/cli_scaffolding.py`) for cross-platform parity.
#===============================================================================
set -euo pipefail

BOLD='\033[1m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'; RED='\033[0;31m'; NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
CLI="$SCRIPT_DIR/src/ai_repo_cli.py"

_resolve_python() {
  local probe='import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)'
  if command -v python3 >/dev/null 2>&1 && python3 -c "$probe" >/dev/null 2>&1; then
    printf '%s' python3
  elif command -v python >/dev/null 2>&1 && python -c "$probe" >/dev/null 2>&1; then
    printf '%s' python
  else
    echo -e "${RED}ERROR: Python 3 is required (neither python3 nor python is executable)${NC}" >&2
    exit 127
  fi
}

PYTHON="$(_resolve_python)"

usage() {
  "$PYTHON" "$CLI" --help
  exit 0
}

_emit_ci_setup_steps() {
  cat << 'WFFILE_HEAD'
name: AI Quality Check

on:
  pull_request:
    branches: [main, master, dev]

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          # --diff needs both sides of the comparison in the local clone.
          fetch-depth: 0

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install repo-guard
        run: pip install repo-guard

      # Optional SAST pass: raises security recall without breaking CI if absent.
      - name: Install semgrep
        run: pipx install semgrep
        continue-on-error: true
WFFILE_HEAD
}

_emit_ci_check_and_comment_steps() {
  local threshold="$1"
  # Pass GitHub refs via `env:` instead of inline `${{ ... }}` in `run:` to
  # prevent shell command injection (CWE-78) via crafted branch names.
  cat << 'WFFILE_CHECK'

      - name: Check changed files only
        env:
          BASE_REF: ${{ github.base_ref }}
WFFILE_CHECK
  printf '          THRESHOLD: "%s"\n' "$threshold"
  cat << 'WFFILE_TAIL'
        run: |
          set -o pipefail
          repo-guard check . \
            --diff "origin/$BASE_REF...HEAD" \
            --threshold "$THRESHOLD" \
            2>&1 | tee check_output.txt

      - name: Comment on the pull request
        if: always()
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            if (!fs.existsSync('check_output.txt')) return;
            const output = fs.readFileSync('check_output.txt', 'utf8');
            await github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: '## repo-guard\n\n```\n' + output.slice(0, 60000) + '\n```',
            });
WFFILE_TAIL
}

_write_ci_workflow() {
  local wf_file="$1"
  local threshold="$2"
  {
    _emit_ci_setup_steps
    _emit_ci_check_and_comment_steps "$threshold"
  } > "$wf_file"
}

cmd_ci() {
  local dir="."
  local threshold="70"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir)
        if [[ $# -lt 2 ]]; then echo -e "${RED}ERROR: --dir requires a path${NC}" >&2; exit 2; fi
        dir="$2"; shift 2
        ;;
      --threshold|-t)
        if [[ $# -lt 2 ]]; then echo -e "${RED}ERROR: $1 requires a numeric threshold${NC}" >&2; exit 2; fi
        threshold="$2"; shift 2
        ;;
      --help|-h) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}" >&2; exit 1; fi
  if [[ ! "$threshold" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
    echo -e "${RED}ERROR: --threshold must be a number, got '$threshold'${NC}" >&2
    exit 2
  fi

  local wf_dir="$dir/.github/workflows"
  mkdir -p "$wf_dir"
  local wf_file="$wf_dir/slop-check.yml"
  _write_ci_workflow "$wf_file" "$threshold"

  echo -e "${GREEN}✓${NC} Generated GitHub Actions workflow at ${CYAN}$wf_file${NC}"
  echo -e "  PRs will now be automatically checked with repo-guard against threshold $threshold."
}

if [[ $# -eq 0 ]]; then usage; fi

CMD="$1"; shift

case "$CMD" in
  ci)
    cmd_ci "$@"
    ;;
  --help|-h|help)
    usage
    ;;
  check|all|quality|slop|lint|drift|taste|scan|baseline|reflect|init|sync|health|new|create)
    "$PYTHON" "$CLI" "$CMD" "$@"
    ;;
  *)
    echo -e "${RED}Unknown: $CMD${NC}" >&2
    "$PYTHON" "$CLI" --help
    exit 2
    ;;
esac
