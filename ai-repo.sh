#!/usr/bin/env bash
#===============================================================================
# ai-repo v2 — AI-friendly coding project toolkit
#
# Commands:
#   new <name>         Create new project (native tooling + .ai/ hub)
#   init               Add .ai/ hub to existing project
#   taste              Extract conventions → taste.md, CLAUDE.md, .cursorrules
#   slop               Detect AI slop (over-mocking, style drift, boilerplate)
#
# Usage:
#   ai-repo new <name> [--lang py|ts|rs|go] [--dir <path>]
#   ai-repo init [--dir <path>]
#   ai-repo taste [--dir <path>] [--format all|taste|claude|cursor|agents|skills|conventions|json]
#   ai-repo slop [--dir <path>] [--threshold <score>] [--diff <range>]
#
# Examples:
#   ai-repo new my-api --lang py
#   ai-repo taste                         # analyze current project
#   ai-repo slop --threshold 70           # fail if slop score < 70
#   ai-repo slop --diff HEAD~1..HEAD      # check changed files only
#===============================================================================
set -euo pipefail

BOLD='\033[1m'; DIM='\033[2m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'
YELLOW='\033[0;33m'; RED='\033[0;31m'; NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

ScriptName=$(basename "${BASH_SOURCE[0]}")

usage() {
  echo -e "${BOLD}$ScriptName v2${NC} — AI-friendly coding project toolkit"
  echo ""
  echo -e "${BOLD}Commands:${NC}"
  echo "  check [--dir <path>] [--coverage] [--diff <range>]   (alias: all)"
  echo "                                                     Run EVERY check at once —"
  echo "                                                     quality + security + drift +"
  echo "                                                     duplicates, with scores. Start here."
  echo "  new <name> [--lang py|ts|rs|go] [--dir <path>]   (alias: create)  Create new project"
  echo "  init [--dir <path>]                                Add .ai/ to existing project"
  echo "  taste [--dir <path>] [--format all|taste|claude|cursor|agents|skills|conventions|json]"
  echo "                                                     (alias: scan)  Extract conventions"
  echo "  slop [--dir <path>] [--threshold <score>] [--diff <range>]"
  echo "                                                     (aliases: quality, lint)  Detect AI slop"
  echo "  drift [--dir <path>] [--threshold <score>] [--diff <range>]"
  echo "                                                     Detect structural drift"
  echo "  sync [--dir <path>]                                 Validate convention files"
  echo "  baseline [--dir <path>]                            Accept today's findings; check then"
  echo "                                                     gates on NEW debt only"
  echo "  reflect [--dir <path>] [--threshold <score>]       AI feedback loop (slop + drift condensed)"
  echo "  ci [--dir <path>] [--threshold <score>]            Generate GitHub Actions PR workflow"
  echo "  health [--dir <path>]                              Check AI health & readiness"
  echo "  --help                                             Show this message"
  echo ""
  echo -e "${BOLD}Examples:${NC}"
  echo "  $ScriptName check                    # the full report — what CI and agents use"
  echo "  $ScriptName new my-api --lang py"
  echo "  $ScriptName init"
  echo "  $ScriptName taste"
  echo "  $ScriptName slop --threshold 70"
  echo "  $ScriptName drift --threshold 70"
  echo "  $ScriptName sync"
  echo "  $ScriptName ci"
  echo "  $ScriptName health"
  echo ""
  echo -e "${BOLD}Note:${NC} every command exits 0 even when it reports issues — read the"
  echo "      scores, not the exit code. Use --threshold to gate."
  exit 0
}

# ─── Detect language from project ────────────────────────────────────────────
detect_lang() {
  local dir="$1"
  if [[ -f "$dir/package.json" || -f "$dir/tsconfig.json" || -f "$dir/deno.json" || -n "$(find "$dir" -maxdepth 2 -name '*.ts' -o -name '*.tsx' -o -name '*.js' 2>/dev/null)" ]]; then echo "ts"
  elif [[ -f "$dir/pyproject.toml" || -f "$dir/setup.py" || -f "$dir/Pipfile" || -n "$(find "$dir" -maxdepth 2 -name '*.py' 2>/dev/null)" ]]; then echo "py"
  elif [[ -f "$dir/Cargo.toml" || -n "$(find "$dir" -maxdepth 2 -name '*.rs' 2>/dev/null)" ]]; then echo "rs"
  elif [[ -f "$dir/go.mod" || -n "$(find "$dir" -maxdepth 2 -name '*.go' 2>/dev/null)" ]]; then echo "go"
  elif [[ -f "$dir/CMakeLists.txt" || -f "$dir/Makefile" || -n "$(find "$dir" -maxdepth 2 -name '*.cpp' -o -name '*.c' -o -name '*.h' 2>/dev/null)" ]]; then echo "cpp"
  else echo "unknown"; fi
}

# ─── Check native tool installed ─────────────────────────────────────────────
# Returns 0 if found. Prints warning and returns 1 if not.
check_tool() {
  if ! command -v "$1" &>/dev/null; then
    echo -e "${YELLOW}WARN: '$1' not found. Install:${NC} $2" >&2
    return 1
  fi
  return 0
}

# ═══════════════════════════════════════════════════════════════════════════════
# SHARED: Generate .ai/ context hub
# ═══════════════════════════════════════════════════════════════════════════════
generate_ai_hub() {
  local target="$1"
  local lang="$2"
  local lang_display="" ext="" import_ext="" entry=""
  local naming_guide=""

  case "$lang" in
    py)
      lang_display="Python"; ext="py"; import_ext="py"
      entry="src/ or top-level package"
      naming_guide="\`snake_case\` for modules/functions/variables. \`PascalCase\` for classes. \`UPPER_SNAKE_CASE\` for constants."
      ;;
    ts)
      lang_display="TypeScript"; ext="ts"; import_ext="ts"
      entry="src/index.ts or src/app.ts"
      naming_guide="\`camelCase\` for functions/variables. \`PascalCase\` for types/components/classes. \`kebab-case\` for filenames. \`UPPER_SNAKE_CASE\` for constants."
      ;;
    rs)
      lang_display="Rust"; ext="rs"; import_ext="rs"
      entry="src/main.rs or src/lib.rs"
      naming_guide="\`snake_case\` for functions/variables/modules. \`PascalCase\` for types/traits/enums. \`UPPER_SNAKE_CASE\` for constants."
      ;;
    go)
      lang_display="Go"; ext="go"; import_ext="go"
      entry="main.go or cmd/"
      naming_guide="\`camelCase\` for unexported, \`PascalCase\` for exported. \`UPPER_SNAKE_CASE\` for constants. Avoid underscores."
      ;;
  esac

  mkdir -p "$target/.ai/agents" "$target/.ai/context" "$target/.ai/rules" \
           "$target/.ai/memory"

  # INDEX.md — LLM entry point (saves ~30% tokens on first read)
  local project_name
  project_name=$(basename "$target")
  cat > "$target/.ai/INDEX.md" << AIINDEX
# AI Index — $project_name

LLM agents: read this first.

## Project
- **Language:** $lang_display (.$ext)
- **Entry:** $entry
- **Structure:** Feature-sliced (domain-based, not layer-separated)
- **Max file size:** <500 lines (optimal for RAG chunking)

## Conventions
- **Naming:** $naming_guide
- **Imports:** relative within domain, absolute across domains
- **Testing:** tests mirror src/ structure
- **Errors:** typed errors, early return, no nested ifs

## AI entry points (read in order)
1. \`.ai/INDEX.md\` ← this file
2. \`.ai/rules/conventions.md\` ← coding conventions
3. \`.ai/context/project.md\` ← project context
4. \`.ai/memory/session-log.md\` ← prior decisions
AIINDEX

  # Conventions file
  cat > "$target/.ai/rules/conventions.md" << RULES
# Coding Conventions ($lang_display)

## Naming
$naming_guide

## File structure
- One primary export per file (TS) / one public item per module (Rust/Python/Go)
- Co-locate types with usage (not separate \`types/\` dir)
- Max 500 lines per file; prefer <200 for RAG chunking
- Group imports: stdlib → 3rd party → internal → relative

## Error handling
- Use typed/custom errors, not bare strings or generic Error
- Document thrown errors in docstrings
- Prefer early return over nested ifs

## Testing
- Test files mirror source: tests/src/feature/test_file.$ext → src/feature/file.$ext
- Descriptive test names: describe('Feature') / it('handles edge case')
- Minimize mocks — prefer real integrations where feasible

## Git
- Conventional commits: feat:, fix:, chore:, docs:, refactor:
- One logical change per commit
RULES

  # Context file
  cat > "$target/.ai/context/project.md" << PROJECTCTX
# Project Context

## What
TODO: describe the project

## Stack
- Language: $lang_display
- TODO: add key dependencies, framework, database
- TODO: add build/test commands

## Architecture decisions
See .ai/memory/session-log.md for ADRs.

## Environment
See .env.example for required variables.
PROJECTCTX

  # Session log
  cat > "$target/.ai/memory/session-log.md" << MEM
# Session Log

Track decisions across AI sessions. Append after each session.

## Format

### YYYY-MM-DD — Title

**Decision:** what was decided
**Rationale:** why
**Files:** paths
**Next:** what remains
MEM

  # Agent definition
  cat > "$target/.ai/agents/coder.md" << AGENT
# Agent: Coder

## Instructions
1. Read .ai/INDEX.md first
2. Follow .ai/rules/conventions.md
3. Check .ai/context/ before writing
4. Update .ai/memory/session-log.md after session
AGENT

  echo -e "  ${GREEN}✓${NC} .ai/ context hub ($(find "$target/.ai" -type f | wc -l | tr -d ' ') files)"
}

# ═══════════════════════════════════════════════════════════════════════════════
# COMMAND: new  — create project from scratch
# ═══════════════════════════════════════════════════════════════════════════════
cmd_new() {
  local name="" lang="ts" dir=""

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --lang) lang="$2"; shift 2 ;;
      --dir)  dir="$2";  shift 2 ;;
      --help) usage ;;
      *) name="$1"; shift ;;
    esac
  done

  if [[ -z "$name" ]]; then echo -e "${RED}ERROR: project name required${NC}"; usage; fi
  if [[ ! "$name" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]; then
    echo -e "${RED}ERROR: invalid name (use [a-zA-Z0-9._-])${NC}"; exit 1
  fi

  local target="${dir:-$(pwd)}/$name"
  if [[ -d "$target" ]]; then echo -e "${RED}ERROR: $target exists${NC}"; exit 1; fi

  echo -e "${BOLD}Creating ${CYAN}$name${NC}${BOLD} ($lang)${NC}"

  case "$lang" in
    py)
      if ! check_tool "uv" "curl -LsSf https://astral.sh/uv/install.sh | sh"; then
        echo -e "Falling back to manual scaffold..."
        mkdir -p "$target/src" "$target/tests"
        cat > "$target/pyproject.toml" << PYTOML
[project]
name = "$name"
version = "0.1.0"
requires-python = ">=3.12"

[tool.ruff]
line-length = 100
target-version = "py312"
PYTOML
        cat > "$target/src/__init__.py" << PYINIT
# $name
PYINIT
        cat > "$target/src/main.py" << PYMAIN
\"\"\"$name — entry point.\"\"\"

def main() -> None:
    ...

if __name__ == "__main__":
    main()
PYMAIN
        echo -e "  ${GREEN}✓${NC} Python project (manual)"
      else
        (cd "$(dirname "$target")" && uv init "$name" --app --python 3.12 > /dev/null 2>&1)
        mkdir -p "$target/src" "$target/tests"
        echo -e "  ${GREEN}✓${NC} Python project (uv init)"
      fi
      ;;

    ts)
      if ! check_tool "npm" "install node/npm"; then
        mkdir -p "$target/src" "$target/tests"
        echo "{}" > "$target/package.json"
        echo -e "  ${YELLOW}⚠${NC} TypeScript project (manual — npm not found)"
      else
        mkdir -p "$target"
        (cd "$target" && npm init -y > /dev/null 2>&1)
        echo -e "  ${GREEN}✓${NC} TypeScript project (npm init)"
      fi
      mkdir -p "$target/src"
      cat > "$target/src/index.ts" << TSMAIN
// $name — entry point

export {};
TSMAIN
      ;;

    rs)
      if check_tool "cargo" "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"; then
        cargo init "$target" > /dev/null 2>&1
        echo -e "  ${GREEN}✓${NC} Rust project (cargo init)"
      else
        mkdir -p "$target/src"
        cat > "$target/Cargo.toml" << CARGO
[package]
name = "$name"
version = "0.1.0"
edition = "2021"
CARGO
        cat > "$target/src/main.rs" << RSM
// $name — entry point
fn main() {
    println!("Hello, world!");
}
RSM
        echo -e "  ${YELLOW}⚠${NC} Rust project (manual — cargo not found)"
      fi
      ;;

    go)
      if check_tool "go" "https://go.dev/dl/"; then
        mkdir -p "$target"
        (cd "$target" && go mod init "$name" > /dev/null 2>&1)
        echo -e "  ${GREEN}✓${NC} Go project (go mod init)"
      else
        mkdir -p "$target/src"
        cat > "$target/go.mod" << GOMOD
module $name

go 1.23
GOMOD
        cat > "$target/src/main.go" << GOMA
// $name — entry point
package main

func main() {}
GOMA
        echo -e "  ${YELLOW}⚠${NC} Go project (manual — go not found)"
      fi
      ;;

    *) echo -e "${RED}ERROR: unsupported lang '$lang'${NC}"; usage ;;
  esac

  # README
  cat > "$target/README.md" << README
# $name

> TODO: description

\`\`\`
TODO: build/test commands
\`\`\`

## AI context

This project has a \`.ai/\` directory with conventions, context, and agent config.
Start at \`.ai/INDEX.md\`.
README

  # .gitignore
  cat > "$target/.gitignore" << 'GITIGNORE'
.DS_Store
*.log
.env
.env.local
dist/
build/
__pycache__/
*.pyc
target/
node_modules/
GITIGNORE

  # .ai/ hub
  generate_ai_hub "$target" "$lang"

  echo ""
  echo -e "  ${GREEN}✓${NC} Created $name"
  echo -e "  Run: ${CYAN}cd $target${NC}"
  echo -e "  Read: ${CYAN}cat .ai/INDEX.md${NC}"
  if command -v tree &>/dev/null; then
    tree -a -L 2 "$target" --dirsfirst -I 'node_modules|.git|__pycache__' 2>/dev/null || true
  fi
}

# ═══════════════════════════════════════════════════════════════════════════════
# COMMAND: init  — add .ai/ to existing project
# ═══════════════════════════════════════════════════════════════════════════════
cmd_init() {
  local dir="."
  while [[ $# -gt 0 ]]; do case "$1" in --dir) dir="$2"; shift 2;; --help) usage;; *) dir="$1"; shift;; esac; done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  local lang
  lang=$(detect_lang "$dir")
  if [[ "$lang" == "unknown" ]]; then
    echo -e "${YELLOW}Could not detect language. Defaulting to TypeScript.${NC}"
    lang="ts"
  fi

  echo -e "${BOLD}Adding .ai/ context hub to ${CYAN}$dir${NC}${BOLD} (detected: $lang)${NC}"
  generate_ai_hub "$dir" "$lang"
  echo ""
  echo -e "  ${GREEN}✓${NC} Done. Run: ${CYAN}cat $dir/.ai/INDEX.md${NC}"
}

# ═══════════════════════════════════════════════════════════════════════════════
# COMMAND: taste  — extract conventions from existing code
# ═══════════════════════════════════════════════════════════════════════════════
cmd_taste() {
  local dir="."
  local fmt="all"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --format) fmt="$2"; shift 2 ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  local lang
  lang=$(detect_lang "$dir")
  if [[ "$lang" == "unknown" ]]; then
    echo -e "${YELLOW}Could not detect language. Defaulting to Python.${NC}"
    lang="py"
  fi

  echo -e "${BOLD}Analyzing conventions in ${CYAN}$dir${NC}${BOLD} (detected: $lang)${NC}"

  # Delegate to Python extractor
  python3 "$SCRIPT_DIR/src/taste_extractor.py" "$dir" --format "$fmt"
}

# COMMAND: slop  — detect AI code slop
# ═══════════════════════════════════════════════════════════════════════════════
cmd_slop() {
  local dir="."
  local threshold="70"
  local diff_range=""
  local files=()
  local json_out=false; local reflect=false

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --threshold|-t) threshold="$2"; shift 2 ;;
      --diff|-d) diff_range="$2"; shift 2 ;;
      --files|-f) shift; while [[ $# -gt 0 && ! "$1" =~ ^-- ]]; do files+=("$1"); shift; done ;;
      --reflect) reflect=true; shift ;;
      --json) json_out=true; shift ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  echo -e "${BOLD}Detecting slop in ${CYAN}$dir${NC}${BOLD}${NC}"

  # Build args for Python slop detector
  local py_args=("$dir" "--threshold" "$threshold")
  if [[ -n "$diff_range" ]]; then
    py_args+=("--diff" "$diff_range")
  fi
  if [[ ${#files[@]} -gt 0 ]]; then
    py_args+=("--files" "${files[@]}")
  fi
  if $json_out; then
    py_args+=("--json")
  fi
  if $reflect; then
    py_args+=("--reflect")
  fi

  python3 "$SCRIPT_DIR/src/slop_detector.py" "${py_args[@]}"
}
# ═══════════════════════════════════════════════════════════════════════════════
cmd_ci() {
  local dir="."
  local threshold="70"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --threshold|-t) threshold="$2"; shift 2 ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  local wf_dir="$dir/.github/workflows"
  mkdir -p "$wf_dir"
  local wf_file="$wf_dir/slop-check.yml"

  cat > "$wf_file" << WFFILE
name: AI Slop & Taste Check

on:
  pull_request:
    branches: [main, master, dev]

jobs:
  slop-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install libcst

      - name: Run AI Slop Detector
        id: slop
        run: |
          python3 $SCRIPT_DIR/src/slop_detector.py \${{ github.workspace }} --threshold $threshold --diff origin/\${{ github.base_ref }}..\${{ github.head_ref }} --annotations 2>&1 | tee slop_output.txt

      - name: Post PR Comment
        if: always()
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const output = fs.readFileSync('slop_output.txt', 'utf8');
            const start = output.indexOf('---slop-summary-start---');
            const end = output.indexOf('---slop-summary-end---');
            if (start !== -1 && end !== -1) {
              const summary = output.slice(start + '---slop-summary-start---'.length, end);
              github.rest.issues.createComment({
                issue_number: context.issue.number,
                owner: context.repo.owner,
                repo: context.repo.repo,
                body: summary
              });
            }
WFFILE

  echo -e "${GREEN}✓${NC} Generated GitHub Actions workflow at ${CYAN}$wf_file${NC}"
  echo -e "  PRs will now be automatically checked for AI slop against threshold $threshold."
}

# COMMAND: drift  — detect structural drift
# ═══════════════════════════════════════════════════════════════════════════════
cmd_drift() {
  local dir="."
  local threshold="70"
  local diff_range=""
  local files=()
  local json_out=false; local reflect=false

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --threshold|-t) threshold="$2"; shift 2 ;;
      --diff|-d) diff_range="$2"; shift 2 ;;
      --files|-f) shift; while [[ $# -gt 0 && ! "$1" =~ ^-- ]]; do files+=("$1"); shift; done ;;
      --reflect) reflect=true; shift ;;
      --json) json_out=true; shift ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  echo -e "${BOLD}Detecting structural drift in ${CYAN}$dir${NC}${BOLD}${NC}"

  local py_args=("$dir" "--threshold" "$threshold")
  if [[ -n "$diff_range" ]]; then
    py_args+=("--diff" "$diff_range")
  fi
  if [[ ${#files[@]} -gt 0 ]]; then
    py_args+=("--files" "${files[@]}")
  fi
  if $json_out; then
    py_args+=("--json")
  fi
  if $reflect; then
    py_args+=("--reflect")
  fi

  python3 "$SCRIPT_DIR/src/drift_detector.py" "${py_args[@]}"
}

# COMMAND: sync  — validate and transpile convention files
# ═══════════════════════════════════════════════════════════════════════════════
cmd_sync() {
  local dir="."
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  echo -e "${BOLD}Validating convention files in ${CYAN}$dir${NC}${BOLD}${NC}"

  local issues=0
  local agents="$dir/AGENTS.md"
  local claude="$dir/CLAUDE.md"
  local cursor="$dir/.cursorrules"

  if [[ -f "$agents" ]]; then echo -e "  ${GREEN}✓${NC} AGENTS.md found"; else echo -e "  ${YELLOW}⚠${NC} AGENTS.md missing"; ((issues++)); fi
  if [[ -f "$claude" ]]; then echo -e "  ${GREEN}✓${NC} CLAUDE.md found"; else echo -e "  ${YELLOW}⚠${NC} CLAUDE.md missing"; ((issues++)); fi
  if [[ -f "$cursor" ]]; then echo -e "  ${GREEN}✓${NC} .cursorrules found"; else echo -e "  ${YELLOW}⚠${NC} .cursorrules missing"; ((issues++)); fi

  if [[ -f "$claude" && -f "$agents" ]]; then
    local claude_link
    claude_link=$(readlink "$claude" 2>/dev/null || echo "")
    if [[ "$claude_link" == "AGENTS.md" ]]; then
      echo -e "  ${GREEN}✓${NC} CLAUDE.md → AGENTS.md symlink"
    else
      echo -e "  ${YELLOW}⚠${NC} CLAUDE.md is not symlinked to AGENTS.md (run: ln -sf AGENTS.md CLAUDE.md)"
      ((issues++))
    fi
  fi

  if [[ -f "$agents" && -f "$claude" ]]; then
    local agents_prefs claude_prefs
    agents_prefs=$(grep -c "snake_case\|PascalCase\|camelCase" "$agents" 2>/dev/null || echo 0)
    claude_prefs=$(grep -c "snake_case\|PascalCase\|camelCase" "$claude" 2>/dev/null || echo 0)
    if [[ "$agents_prefs" -ne "$claude_prefs" ]]; then
      echo -e "  ${YELLOW}⚠${NC} Convention counts differ: AGENTS.md ($agents_prefs) vs CLAUDE.md ($claude_prefs)"
      ((issues++))
    fi
  fi

  echo ""
  if [[ $issues -eq 0 ]]; then
    echo -e "  ${GREEN}✓${NC} All convention files aligned and valid."
  else
    echo -e "  ${YELLOW}$issues issue(s) found.${NC} Run ${CYAN}ai-repo taste${NC} to regenerate."
  fi
}

# COMMAND: reflect  — combined AI feedback loop (slop + drift)
# ═══════════════════════════════════════════════════════════════════════════════
cmd_reflect() {
  local dir="."
  local threshold="70"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --threshold|-t) threshold="$2"; shift 2 ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  echo "=== quality ==="
  python3 "$SCRIPT_DIR/src/slop_detector.py" "$dir" --threshold "$threshold" --reflect 2>/dev/null
  echo "=== drift ==="
  python3 "$SCRIPT_DIR/src/drift_detector.py" "$dir" --threshold "$threshold" --reflect 2>/dev/null
}

# COMMAND: health  — inspect project AI readiness & convention status
# ═══════════════════════════════════════════════════════════════════════════════
cmd_health() {
  local dir="."
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --help) usage ;;
      *) dir="$1"; shift ;;
    esac
  done

  if [[ ! -d "$dir" ]]; then echo -e "${RED}ERROR: $dir not found${NC}"; exit 1; fi

  echo -e "${BOLD}AI Health Report — ${CYAN}$(basename "$dir")${NC}${NC}"
  echo "════════════════════════════════════════════════════════════"

  # Check .ai hub
  if [[ -d "$dir/.ai" ]]; then
    echo -e "  ${GREEN}✓${NC} .ai/ context hub present"
    if [[ -f "$dir/.ai/INDEX.md" ]]; then echo -e "    - .ai/INDEX.md found"; fi
    if [[ -f "$dir/.ai/taste.md" ]]; then echo -e "    - .ai/taste.md (taste profile) found"; fi
  else
    echo -e "  ${YELLOW}⚠${NC} .ai/ context hub missing (run ${CYAN}ai-repo init${NC})"
  fi

  # Check rules files
  if [[ -f "$dir/CLAUDE.md" ]]; then
    echo -e "  ${GREEN}✓${NC} CLAUDE.md present"
  else
    echo -e "  ${YELLOW}⚠${NC} CLAUDE.md missing"
  fi

  if [[ -f "$dir/.cursorrules" ]]; then
    echo -e "  ${GREEN}✓${NC} .cursorrules present"
  else
    echo -e "  ${YELLOW}⚠${NC} .cursorrules missing"
  fi

  # File stats
  local file_count
  file_count=$(find "$dir" -type f -not -path '*/.*' -not -path '*/node_modules/*' -not -path '*/target/*' | wc -l | tr -d ' ')
  echo -e "  Files tracked: ${CYAN}$file_count${NC}"

  # Run quick slop check score
  echo ""
  echo "Running quick slop check..."
  python3 "$SCRIPT_DIR/src/slop_detector.py" "$dir" --json 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(f'  Code Health: {data.get(\"score\", \"N/A\")}/100 (Findings: {len(data.get(\"findings\", []))})')
except Exception:
    print('  Code Health: N/A')
"
  echo "════════════════════════════════════════════════════════════"
}

# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════
if [[ $# -eq 0 ]]; then usage; fi

CMD="$1"; shift

cmd_check() {
  local dir="."
  local pass=()
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --help) usage ;;
      # Forward check's own flags (--coverage, --diff RANGE, --json …) rather
      # than swallowing them as a path. `check . --coverage` silently ran a
      # plain check before, so the flag looked supported and did nothing.
      -*) pass+=("$1"); shift ;;
      *) dir="$1"; shift ;;
    esac
  done
  # All checks at once (quality + Semgrep security + drift + duplicates) for AI.
  python3 "$SCRIPT_DIR/src/ai_repo_cli.py" check "$dir" ${pass[@]+"${pass[@]}"}
}

cmd_baseline() {
  local dir="."
  local pass=()
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dir) dir="$2"; shift 2 ;;
      --help) usage ;;
      -*) pass+=("$1"); shift ;;
      *) dir="$1"; shift ;;
    esac
  done
  # Accept the current findings, so `check` afterwards gates on NEW debt only.
  python3 "$SCRIPT_DIR/src/ai_repo_cli.py" baseline "$dir" ${pass[@]+"${pass[@]}"}
}

case "$CMD" in
  new|create)      cmd_new "$@" ;;
  init)            cmd_init "$@" ;;
  taste|scan)      cmd_taste "$@" ;;
  quality|slop|lint) cmd_slop "$@" ;;
  drift)           cmd_drift "$@" ;;
  check|all)       cmd_check "$@" ;;
  baseline)        cmd_baseline "$@" ;;
  sync)            cmd_sync "$@" ;;
  reflect)         cmd_reflect "$@" ;;
  ci)              cmd_ci "$@" ;;
  health)          cmd_health "$@" ;;
  --help|-h)       usage ;;
  *) echo -e "${RED}Unknown: $CMD${NC}"; usage ;;
esac