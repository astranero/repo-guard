# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in `repo-guard` (for example, a bypass in SAST/secret/Unicode detection, ReDoS in feed validation, path traversal in the local Workbench HTTP server, or command injection in scanner bridges), please report it privately via [GitHub Security Advisories](https://github.com/astranero/repo-guard/security/advisories/new).

Please **do not** open a public issue with exploit details before a fix is available.

## Security Design Invariants

- **Local-first & offline-capable:** Core AST/CST analysis uses offline `libcst` and `tree-sitter-language-pack<=1.14.1` grammars with zero telemetry.
- **Data-only threat-intel feeds:** `repo-guard update` downloads strictly bounded HTTPS JSON (`<= 10 MiB`), validates schemas and ReDoS bounds before compiling any regex, and never executes downloaded code.
- **Hardened local Workbench:** `repo-guard serve` binds strictly to `127.0.0.1`, enforces a per-session 256-bit auth token + `Origin`/`Sec-Fetch-Site` CSRF checks on all mutating endpoints, and validates workspace containment against path traversal.
- **Process safety:** All subprocess invocations use explicit list-form arguments (`shell=False`).
