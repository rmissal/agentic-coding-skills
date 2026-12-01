---
name: coding
description: >-
  Use when writing, editing, refactoring, or reviewing production code in any
  language (Python, TypeScript, Kotlin, Java, Go, Rust, YAML, Shell, Gherkin).
  Enforces repo-first convention discovery, SOLID, Clean Code (naming, SLAP,
  arity, error handling, constants, localization, centralized utilities),
  AI-diff review, and safe branch + PR workflow. Do NOT use for authoring or
  editing skills (use skill-creator) or PR finalization alone (use
  finalize-and-open-pr).
user-invocable: false
metadata:
  domain: >-
    Writing, editing, and reviewing production code in any language, grounded in
    each repo's own discovered conventions.
---

# Coding

Language-agnostic engineering discipline. Discover what the repo under your hands
actually uses first — never assume a toolchain or override repo-pinned rules.

---

## 1. Repo Discovery (Do First in Any Unfamiliar Repo)

Read in parallel before writing or reviewing code:

1. **`CLAUDE.md` / `AGENTS.md`** — highest priority; explicit human-authored rules override defaults.
2. **`README.md` / `CONTRIBUTING.md` / `ARCHITECTURE.md`** — architecture, layering, naming, PR checklists.
3. **CI workflows** (`.github/workflows/*.yml`) — authoritative list of checks that must pass.
4. **Formatter / linter / build config** — `pyproject.toml`, `ruff.toml`, `.eslintrc*`, `.prettierrc*`, `build.gradle*`, `Makefile`, `package.json`. Prefer wrapper targets (`make lint`, `npm run ci`) over reconstructing flags.

A rule in `CLAUDE.md`, `AGENTS.md`, or CI beats any general default.

---

## 2. Edit Workflow

1. **Discover** repo rules and pinned tooling (Section 1).
2. **Read** target file(s) and their associated tests — never propose edits blind.
3. **State verifiable success criteria** — concrete checkable outcomes before coding.
4. **Propose implementation + test changes** — every behavior change ships with a test change.
5. **Confirm** non-trivial changes with the user when ambiguity or risk exists.
6. **Branch + PR** — create a feature branch, run pinned linters/tests, and open a PR (see `finalize-and-open-pr`). Never push directly to the default branch.

---

## 3. Reviewing AI-Generated Diffs

Review generated code with human-PR rigor plus AI-specific failure modes:

- **Hallucinated APIs** — grep the repo/deps to verify every new method, flag, import, or config key exists.
- **Silent scope creep** — drop unrelated refactors, renames, or touched files; every hunk must map to the task.
- **Vacuous tests** — verify tests actually exercise the change and fail without it.
- **Fixture drift** — confirm mocks/fixtures match real production data shapes.
- **Narration mismatch** — read the code itself, not confident comments or commit messages.

---

## 4. Architecture & Universal Principles

- **SOLID**:
  - **S**ingle Responsibility — split any function/class that needs "and" to describe it.
  - **O**pen/Closed — extend via new handlers/strategies rather than growing conditional chains.
  - **L**iskov Substitution — prefer composition over inheritance unless IS-A is strict.
  - **I**nterface Segregation — pass only the fields/interfaces a caller actually needs.
  - **D**ependency Inversion — inject dependencies; keep env/config loading at entry points (`main()`).
- **DRY / KISS / YAGNI** — one authoritative source per rule; simplest design that fits real cases; no speculative abstractions.
- **Law of Demeter** — avoid deep call chains (`a.b.c.d.method()`).
- **Separation of Concerns** — keep I/O, business logic, and configuration in distinct layers.
- **Command-Query Separation** — a function either mutates state (command) or returns data (query), not both.
- **Fail Fast** — validate inputs at entry points and raise early with clear messages.
- **Don't Abort on Already-Effective Side Effects** — once an external effect is live (PR opened, branch pushed, file written), later non-critical failures warn and continue rather than aborting red.

---

## 5. Clean Code & Craftsmanship

### Naming — Reveal Intent
- Name for purpose, never implementation type (no Hungarian notation or `userList`/`retryInt`).
- Positive booleans (`isEnabled`, `hasPermission` — never `isNotDisabled`).
- Pronounceable, searchable, domain-aligned (Ubiquitous Language; no `ctx`, `tmp_calc_v2`).

### Function Design — Small, Flat, Focused
- **SLAP** (Single Level of Abstraction) — never mix high-level orchestration with low-level parsing/I/O inline.
- **Arity** — 0–2 parameters ideal; 3 must be justified; 4+ must be grouped into a parameter/value object.
- **No Flag Arguments** — split `render(isPrintMode)` into `renderForScreen()` and `renderForPrint()`.
- **Guard Clauses** — maximum 2 nesting levels; handle edge cases via early returns at the top.

### Error Handling — First-Class Concern
- Never return `null`/`None` to signal errors — use exceptions, `Result`, or `Optional`.
- Never swallow exceptions (no empty `catch {}` or `except: pass`).
- Context-rich messages: state what was attempted, the offending value, and what was expected.
- **Boundary Exception Wrapping** — catch third-party/SDK exceptions at the integration boundary and re-throw as domain exceptions.

### Code Smells — Refactor on Sight (Within Scope)
- **Primitive Obsession** — wrap validated domain concepts (`Email`, `Money`, `Iban`) in Value Objects.
- **Feature Envy** — move methods that mostly inspect another class's data into that class.
- **Type-Switching Chains** — replace `switch`/chained `if` on type/enum with polymorphism or strategy.
- **Dead / Commented-Out Code** — delete immediately; Git preserves history.
- **Shotgun Surgery** — consolidate scattered rules into one module.

### Comments — Why, Never What
- Don't comment unclear code — rewrite it.
- Document *why* (business rules, trade-offs, external bug workarounds), never *what* or *how*.
- Zero redundant comments and zero commented-out code blocks.

### Boundary Protection
- Place an **Anti-Corruption Layer / Adapter** at every external integration so third-party SDKs, API payloads, and DB shapes never leak raw into core business logic.

### Boy Scout Rule — Bounded Cleanup
- **In scope**: clean up naming, duplication, or dead code *in the files you already touch for the task*.
- **Out of scope**: reformatting untouched modules or opportunistic architecture rewrites — file a separate task/PR.

### Constants & Magic Value Discipline
- Extract numeric thresholds, timeouts, retry counts, endpoints, headers, status codes, flags, shared regexes, and defaults into named constants.
- Scope tightly: **class/module** (single use) → **feature/package** (feature-shared) → **application** (`AppConstants`, `constants.ts`, `config.py`).

### String Externalization & Localization
- Never hardcode human-readable, user-facing text (labels, UI errors, placeholders, fallback titles) in logic or UI code.
- Extract all user-facing strings to the repo's localization/resource system (resource bundles, `strings.xml`, `i18n.json`, message catalogs) — including fallbacks.
- Internal developer logs/debug output may stay inline. Test: *would an end user see it?* If yes, externalize and enforce via linter/CI.

### Centralized Utilities & Shared Logic
- **Two occurrences = extract**: when formatting, validation, or conversion logic repeats across 2+ files, move it to a dedicated utility module (`utils/`, `common/`, `shared/`).
- Name utilities for *what they do* (`CurrencyFormatter`, `string_sanitization`), never catch-all `Utils`/`Helpers`.
- Prefer native language idioms (extension functions, traits, mixins) over static utility bags.

---

## 6. Deep References (Load On Demand)

- **Clean Code before/after examples (Java & Python)**: read [references/clean-code-examples.md](references/clean-code-examples.md) *only* when illustrating a refactoring, explaining a rule, or reviewing subtle OO/scripting patterns.
- **Per-language defaults (Python, pytest, YAML, TypeScript/Playwright, Gherkin, Shell)**: read [references/language-styles.md](references/language-styles.md) *only* when the target repo pins no explicit style or formatter config.
