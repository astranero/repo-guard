# repo-guard Antigravity Plugin

Makes **repo-guard** active by default across Antigravity coding sessions with zero overlap when paired with **agent-os**:

- **Always-on rule (`rules/AGENTS.md`):** Instructs the AI to run `repo-guard` pre-flight checks, include a `repo-guard Quality, Security & Fix Plan` section in every plan, verify new dependencies before installing, follow clean-code/security thresholds, and run `repo-guard check` before handoff.
- **Playbook skill (`skills/repo-guard-workflow/SKILL.md`):** Detailed MCP tool matrix (13 tools), plan template, deterministic fix-plan loop, and onboarding steps.
- **Lifecycle hooks (`hooks.json` + `hooks/antigravity_hook.py`):**
  - Supports `REPO_GUARD_HOOK_MODE=auto|engine|standalone` (default `auto`).
  - **`engine` mode** (auto-enabled when `agent-os` hooks are co-installed): runs repo-guard-unique `PreToolUse` checks (slopsquatting installs, `git config init.templateDir`, credential exfil, 17+ auto-updated provider secrets), LibCST/Tree-sitter SAST + Unicode + JIT hints on `PostToolUse`, `PreInvocation` alerts + 24h security feed freshness notices, and yields the `Stop` gate to `agent-os`.
  - **`standalone` mode** (when `agent-os` is absent): runs full shell safety checks and a one-shot `Stop` verification reminder.
  - Recognizes `agent-os verify` and `verify_harness.py` in addition to `repo-guard` CLI/MCP runs to clear dirty-file tracking cleanly.

Install or refresh anytime with:

```bash
repo-guard install-plugin --target antigravity --mode auto
```

Manage or toggle this plugin anytime from **Customizations → Plugins → repo-guard**.
