# Global Engineering Invariants

These non-negotiable defaults apply across every repository when this plugin is
active. Repository-local rules (`CLAUDE.md`, `AGENTS.md`, CI workflows) always
take precedence when they specify stricter or project-specific conventions.

1. **Discover before editing** — Read the repo's `CLAUDE.md`/`AGENTS.md`, README,
   formatter/linter configs, and CI workflows before proposing or applying code
   changes. Never assume a toolchain.
2. **Never push directly to the default branch** — All changes land on a feature
   branch and go through a pull request (using `gh` CLI, a connected Git-hosting
   MCP/API tool, or printing the PR URL when neither is available).
3. **Never touch or print secrets** — Never read `.env`, `*.secret`, private keys
   (`*.pem`, `*.key`), or credentials directories, and never print environment
   secrets.
4. **No hardcoded user-facing strings or magic literals** — Externalize all
   user-facing UI text to the project's localization/resource system; extract
   thresholds, timeouts, endpoints, and repeated logic into named constants and
   shared utilities.
5. **Verify before claiming done** — Run the repo's pinned linters and relevant
   tests and report real command outputs. Never fabricate green results.
6. **Keep cleanup bounded** — Improve code in files you already touch (Boy Scout
   Rule), but never smuggle unrelated refactors into a focused task.
