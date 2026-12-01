#!/usr/bin/env python3
"""skill_audit.py — portability & functional-domain guardian for the skill library.

Fails (exit 1) when a committed file would make the library non-portable, violate
progressive disclosure, ship broken plugin/hook/eval manifests, or drift out of
its declared functional domain. Runs on demand, in pre-commit, and in CI.

Gates (see skills/skill-quality/SKILL.md for the rationale):
  1. Leaked machine-local content — absolute paths / emails (placeholders exempt).
  2. Brand / company terms — adopter-supplied portability-denylist.txt only.
  3. Hardcoded model IDs / tool names in SKILL.md, agents/*.md, and rules/*.md prose.
  4. Every SKILL.md declares a non-empty metadata.domain.
  5. No skill invents a per-repo *context*.md file (best-effort heuristic).
  6. Frontmatter validity — delegated to validate_skill_frontmatter.py (skills + agents).
  7. Progressive disclosure — every SKILL.md stays <= MAX_SKILL_LINES lines.
  8. Manifest & eval integrity — plugin.json allowed keys, hooks.json script targets
     exist, and every skill ships a valid evals/queries.json (+ all evals/*.json parse).

Usage:
    py -3 skills/skill-quality/scripts/skill_audit.py
Exit codes: 0 = clean · 1 = one or more findings · 2 = harness error
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = REPO_ROOT / "skills"
AGENTS_DIR = REPO_ROOT / "agents"
RULES_DIR = REPO_ROOT / "rules"
FRONTMATTER_VALIDATOR = REPO_ROOT / "scripts" / "validate_skill_frontmatter.py"
DENYLIST_FILE = REPO_ROOT / "portability-denylist.txt"
PLUGIN_MANIFEST = REPO_ROOT / "plugin.json"
HOOKS_MANIFEST = REPO_ROOT / "hooks.json"

MAX_SKILL_LINES = 500
MAX_SUGGESTED_PROMPTS = 3
ALLOWED_PLUGIN_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}

try:
    import yaml  # type: ignore
except ImportError:
    sys.stderr.write("ERROR: PyYAML is required (pip install pyyaml).\n")
    sys.exit(2)

# --- placeholder exemptions --------------------------------------------------
PLACEHOLDER_MARKERS = ("…", "...", "<", ">", "path/to", "path\\to", "path\\", "${", "your-", "/you/", "/username/")
PLACEHOLDER_USER_TOKENS = {
    "you", "your", "username", "your-username", "user", "name", "me", "path", "home",
}

# --- gate 1: absolute paths + emails -----------------------------------------
UNIX_ABS = re.compile(r"/(?:Users|home)/([A-Za-z0-9._-]+)")
WIN_ABS = re.compile(r"(?<![\w\\])[A-Za-z]:\\[A-Za-z0-9_][^\s\"'`)\]|]*")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# --- gate 3: model IDs / tool names in prose ---------------------------------
MODEL_ID = re.compile(
    r"\b(?:claude|gpt|gemini|llama|mistral|qwen|opus|sonnet|haiku)-[a-z0-9]+(?:[-.][a-z0-9]+)+",
    re.IGNORECASE,
)
TOOL_NAME = re.compile(r"\bmcp__[a-z]")

# --- gate 5: per-repo context file -------------------------------------------
CONTEXT_FILE = re.compile(
    r"(?:creat|writ|generat|maintain)\w*\b[^.\n]{0,40}?\b[\w-]*context[\w-]*\.md",
    re.IGNORECASE,
)

TEXT_SUFFIXES = {
    ".md", ".py", ".sh", ".bat", ".ps1", ".json", ".yml", ".yaml", ".txt",
    ".toml", ".cfg", ".ini", ".js", ".ts",
}


def list_committed_files() -> list[Path]:
    """Tracked + untracked-not-ignored files (respects .gitignore)."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            files = [(REPO_ROOT / line) for line in out.stdout.splitlines() if line.strip()]
            return [f for f in files if f.is_file()]
    except FileNotFoundError:
        pass
    skip = {".git", ".agents", "node_modules", "__pycache__", "vendor", ".pytest_cache"}
    result: list[Path] = []
    for p in REPO_ROOT.rglob("*"):
        if p.is_file() and not any(part in skip for part in p.relative_to(REPO_ROOT).parts):
            if not (p.parts[-3:-1] == (".claude", "skills")):
                result.append(p)
    return result


def is_placeholder(fragment: str) -> bool:
    low = fragment.lower()
    return any(m in low for m in PLACEHOLDER_MARKERS)


def read_text(path: Path) -> str | None:
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def load_denylist() -> list[re.Pattern[str]]:
    if not DENYLIST_FILE.exists():
        return []
    pats: list[re.Pattern[str]] = []
    for line in DENYLIST_FILE.read_text(encoding="utf-8").splitlines():
        term = line.strip()
        if term and not term.startswith("#"):
            pats.append(re.compile(re.escape(term), re.IGNORECASE))
    return pats


def scan_line_for_paths_and_emails(line: str) -> list[str]:
    findings: list[str] = []
    for m in UNIX_ABS.finditer(line):
        frag = m.group(0)
        user = m.group(1).lower()
        if is_placeholder(frag) or user in PLACEHOLDER_USER_TOKENS:
            continue
        findings.append(f"absolute path: {frag}")
    for m in WIN_ABS.finditer(line):
        frag = m.group(0)
        if is_placeholder(frag):
            continue
        findings.append(f"absolute path: {frag}")
    for m in EMAIL.finditer(line):
        frag = m.group(0)
        if "example." in frag.lower() or frag.lower().startswith(("you@", "user@", "name@")):
            continue
        findings.append(f"email: {frag}")
    return findings


def audit_plugin_manifest(manifest_path: Path = PLUGIN_MANIFEST) -> list[str]:
    """Gate 8a: validate plugin.json schema and allowed top-level keys."""
    if not manifest_path.exists():
        return []
    findings: list[str] = []
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{rel(manifest_path)}  invalid JSON: {exc}"]

    if not isinstance(data, dict):
        return [f"{rel(manifest_path)}  root must be a JSON object"]

    unknown = sorted(set(data.keys()) - ALLOWED_PLUGIN_KEYS)
    if unknown:
        findings.append(f"{rel(manifest_path)}  unknown top-level key(s): {', '.join(unknown)}")

    prompts = data.get("suggestedPrompts")
    if prompts is not None:
        if not isinstance(prompts, list) or not all(isinstance(p, str) for p in prompts):
            findings.append(f"{rel(manifest_path)}  suggestedPrompts must be a list of strings")
        elif len(prompts) > MAX_SUGGESTED_PROMPTS:
            findings.append(
                f"{rel(manifest_path)}  suggestedPrompts has {len(prompts)} items (max {MAX_SUGGESTED_PROMPTS})"
            )
    return findings


def audit_hooks_manifest(hooks_path: Path = HOOKS_MANIFEST, repo_root: Path = REPO_ROOT) -> list[str]:
    """Gate 8b: validate hooks.json parses and every referenced local script exists."""
    if not hooks_path.exists():
        return []
    findings: list[str] = []
    try:
        data = json.loads(hooks_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{rel(hooks_path)}  invalid JSON: {exc}"]

    if not isinstance(data, dict):
        return [f"{rel(hooks_path)}  root must be a JSON object"]

    def _check_handler(hook_name: str, handler: object) -> None:
        if not isinstance(handler, dict):
            return
        cmd = handler.get("command")
        if not isinstance(cmd, str) or not cmd.strip():
            findings.append(f"{rel(hooks_path)}  hook '{hook_name}' handler missing non-empty command")
            return
        try:
            tokens = shlex.split(cmd, posix=True)
        except ValueError:
            tokens = cmd.split()
        for tok in tokens:
            cleaned = tok.lstrip("./")
            if cleaned.startswith(("scripts/", "skills/", "hooks/")):
                target = repo_root / cleaned
                if not target.is_file():
                    findings.append(
                        f"{rel(hooks_path)}  hook '{hook_name}' references missing script: {cleaned}"
                    )

    for hook_name, spec in data.items():
        if not isinstance(spec, dict):
            continue
        for event_name, entries in spec.items():
            if event_name == "enabled" or not isinstance(entries, list):
                continue
            for entry in entries:
                if isinstance(entry, dict) and isinstance(entry.get("hooks"), list):
                    for h in entry["hooks"]:
                        _check_handler(hook_name, h)
                else:
                    _check_handler(hook_name, entry)

    return findings


def audit_eval_files(skill_files: list[Path]) -> list[str]:
    """Gate 8c: every skill ships evals/queries.json and every eval JSON parses."""
    findings: list[str] = []
    for skill_md in skill_files:
        skill_dir = skill_md.parent
        queries = skill_dir / "evals" / "queries.json"
        if not queries.is_file():
            findings.append(f"{rel(skill_dir)}  missing required evals/queries.json")
        evals_dir = skill_dir / "evals"
        if evals_dir.is_dir():
            for jf in sorted(evals_dir.glob("*.json")):
                try:
                    data = json.loads(jf.read_text(encoding="utf-8"))
                    if not isinstance(data, list) or not data:
                        findings.append(f"{rel(jf)}  eval file must be a non-empty JSON array")
                except json.JSONDecodeError as exc:
                    findings.append(f"{rel(jf)}  invalid JSON: {exc}")
    return findings


def main() -> int:
    findings: list[str] = []
    files = list_committed_files()
    denylist = load_denylist()

    for path in files:
        if path == DENYLIST_FILE:
            continue
        text = read_text(path)
        if text is None:
            continue
        relpath = rel(path)

        # Gates 1 + 2: run on every committed text file, line by line.
        for i, line in enumerate(text.splitlines(), 1):
            for hit in scan_line_for_paths_and_emails(line):
                findings.append(f"{relpath}:{i}  {hit}")
            for pat in denylist:
                if pat.search(line):
                    findings.append(f"{relpath}:{i}  brand/denylist term: {pat.pattern}")

    # Gate 3: model IDs & hardcoded MCP tool names across SKILL.md, agents/*.md, rules/*.md.
    skill_files = sorted(SKILLS_DIR.glob("**/SKILL.md"))
    prose_files = list(skill_files)
    if AGENTS_DIR.is_dir():
        prose_files.extend(sorted(AGENTS_DIR.glob("*.md")))
    if RULES_DIR.is_dir():
        prose_files.extend(sorted(RULES_DIR.glob("*.md")))

    for path in prose_files:
        text = read_text(path)
        if text is None:
            continue
        relpath = rel(path)
        for i, line in enumerate(text.splitlines(), 1):
            for m in MODEL_ID.finditer(line):
                findings.append(f"{relpath}:{i}  hardcoded model id in prose: {m.group(0)}")
            for m in TOOL_NAME.finditer(line):
                findings.append(f"{relpath}:{i}  hardcoded tool name in prose: {m.group(0)}")

    # Gates 4, 5, 7: SKILL.md-specific checks.
    for path in skill_files:
        text = read_text(path)
        if text is None:
            continue
        relpath = rel(path)
        lines = text.splitlines()

        if len(lines) > MAX_SKILL_LINES:
            findings.append(
                f"{relpath}  exceeds progressive-disclosure cap: {len(lines)} lines (max {MAX_SKILL_LINES}); move examples/specs to references/"
            )

        for i, line in enumerate(lines, 1):
            if CONTEXT_FILE.search(line):
                findings.append(f"{relpath}:{i}  skill appears to author a per-repo context file")

        # Gate 4: metadata.domain present + non-empty.
        fm = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
        domain_ok = False
        if fm:
            try:
                data = yaml.safe_load(fm.group(1))
                domain = (data or {}).get("metadata", {}).get("domain")
                domain_ok = isinstance(domain, str) and domain.strip() != ""
            except yaml.YAMLError:
                domain_ok = False
        if not domain_ok:
            findings.append(f"{relpath}  missing or empty metadata.domain")

    # Gate 6: delegate frontmatter validity (skills + agents).
    if FRONTMATTER_VALIDATOR.exists():
        launcher = [sys.executable] if sys.executable else ["python3"]
        proc = subprocess.run(
            launcher + [str(FRONTMATTER_VALIDATOR)],
            cwd=REPO_ROOT, capture_output=True, text=True, check=False,
        )
        if proc.returncode != 0:
            findings.append("frontmatter validator reported errors:\n" + proc.stderr.strip())

    # Gate 8: plugin, hooks, and eval manifest integrity.
    findings.extend(audit_plugin_manifest())
    findings.extend(audit_hooks_manifest())
    findings.extend(audit_eval_files(skill_files))

    if findings:
        sys.stderr.write("skill_audit: FAIL — portability / domain findings:\n\n")
        for f in findings:
            sys.stderr.write(f"  - {f}\n")
        sys.stderr.write(f"\n{len(findings)} finding(s). See skills/skill-quality/SKILL.md.\n")
        return 1

    print(f"skill_audit: OK — {len(files)} files, {len(skill_files)} skills clean.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
