# Per-Language Style Defaults

Discover the repo's pinned formatter/linter config first; these defaults apply
only when the repository declares no explicit rules.

## Python
- `snake_case` functions/variables, `PascalCase` classes, `UPPER_CASE` module constants; two blank lines between top-level defs (PEP 8).
- Explicit over implicit: no `from module import *`, no silent `except: pass`.
- Type hints on all signatures (`def fetch(run_id: str, top: int = 10) -> list[dict]: ...`).
- Prefer pure functions — move `os.getenv` to `main()` and pass resolved values down.
- Composition over inheritance.
- Always run the repo's pinned formatter/linter (`ruff`, `black`, `isort`, etc.) with its exact flags and line length.

## Python Test Style (pytest-native)
When the repo uses pytest, write **pytest-native** tests, not `unittest.TestCase`:
- Plain `class TestX:` or module-level `test_*` functions — no `TestCase` base.
- Plain `assert` (`assert a == b`, `assert x in y`, `assert x is None`), never `self.assertEqual/...`.
- `with pytest.raises(E) as e:` instead of `self.assertRaises`; access `.value`.
- `setUp`/`tearDown` → `@pytest.fixture(autouse=True)` with `yield`. Prefer built-ins: `tmp_path`, `monkeypatch`, `capsys`.
- `@pytest.mark.parametrize` over `subTest(...)` loops.
- Shared fixtures and factory helpers in `conftest.py`.
- `from unittest.mock import patch, MagicMock` is fine (mock library, unrelated to runner style).

## YAML
- Run the repo's `yamllint` config if present. Typical relaxations: allow `on:` as a key (`truthy: {check-keys: false}`), disable `document-start`, generous `line-length` for CI expressions.

## TypeScript / Playwright
- Prefer `async/await` over Promise chains.
- Keep selector logic in Page Object classes — no inline `page.locator()` in specs.
- No hardcoded waits (`waitForTimeout`); use `waitForSelector`, `waitForResponse`, or auto-waiting.

## Gherkin / Cucumber
- One behavior per scenario — a title containing "and" is likely two scenarios.
- Steps describe intent, not implementation (`When I submit the form`, not `When I click the submit button`).
- No `if`/`for`/`switch` in step definitions — logic belongs in helpers or Page Objects.

## Shell
- Quote variables (`"$VAR"`, not `$VAR`); `set -euo pipefail` or explicit error handling; never `rm -rf` on an unquoted path.
