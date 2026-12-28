# repo-guard Thin IDE Extensions (LSP 3.17)

All three editor integrations are thin clients attaching directly to your local **`repo-guard lsp`** stdio server — zero duplicated scanner logic, sub-15ms incremental diagnostics, CWE/OWASP Markdown hover, and deterministic QuickFix CodeActions.

| Editor | Status | Manifest | Launch Command |
|---|---|---|---|
| **VS Code / Cursor / Windsurf** | Runnable thin client (`npm install`) | `vscode/package.json` + `vscode/extension.js` | `repo-guard lsp` |
| **Zed** | Experimental manifest template (requires Rust `zed_extension_api` shim) | `zed/extension.toml` | `repo-guard lsp` |
| **JetBrains (PyCharm / WebStorm / IntelliJ)** | Experimental LSP4IJ template (requires `RepoGuardLspFactory` JVM class) | `jetbrains/plugin.xml` (via LSP4IJ) | `repo-guard lsp` |

## Prerequisites

Install `repo-guard` on your `PATH`:

```bash
uv tool install git+https://github.com/astranero/repo-guard.git
repo-guard lsp --help
```
