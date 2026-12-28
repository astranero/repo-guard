# repo-guard Thin IDE Extensions (LSP 3.17)

All three editor integrations are thin clients attaching directly to your local **`repo-guard lsp`** stdio server — zero duplicated scanner logic, sub-15ms incremental diagnostics, CWE/OWASP Markdown hover, and deterministic QuickFix CodeActions.

| Editor | Manifest | Launch Command |
|---|---|---|
| **VS Code / Cursor / Windsurf** | `vscode/package.json` + `vscode/extension.js` | `repo-guard lsp` |
| **Zed** | `zed/extension.toml` | `repo-guard lsp` |
| **JetBrains (PyCharm / WebStorm / IntelliJ)** | `jetbrains/plugin.xml` (via LSP4IJ) | `repo-guard lsp` |

## Prerequisites

Install `repo-guard` on your `PATH`:

```bash
uv tool install git+https://github.com/astranero/repo-guard.git
repo-guard lsp --help
```
