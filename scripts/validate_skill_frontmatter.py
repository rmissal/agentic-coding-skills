#!/usr/bin/env python3
"""Validate `skills/*/SKILL.md` and `agents/*.md` frontmatter parses as strict YAML.

Guards against the "Nested mappings are not allowed in compact mappings"
class of errors — an unquoted YAML scalar that contains an embedded ": "
sequence trips strict parsers (js-yaml, pyyaml safe_load) even though
lenient parsers accept it. Also checks required keys for `agents/*.md`.

Usage:
    py -3 scripts/validate_skill_frontmatter.py             # sweep repo
    py -3 scripts/validate_skill_frontmatter.py <path...>   # validate specific files

Exit codes:
    0 = all frontmatters parse
    1 = one or more failed (details printed to stderr)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable

try:
    import yaml  # type: ignore
except ImportError:
    sys.stderr.write(
        "ERROR: PyYAML is required (pip install pyyaml, or `py -m pip install pyyaml`).\n"
    )
    sys.exit(2)


REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
AGENTS_DIR = REPO_ROOT / "agents"

FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
REQUIRED_AGENT_KEYS = ("name", "description", "subagent", "tools")


def discover_target_files() -> list[Path]:
    """Every SKILL.md under skills/ plus every markdown agent under agents/."""
    files = sorted(SKILLS_DIR.glob("**/SKILL.md"))
    if AGENTS_DIR.is_dir():
        files.extend(sorted(AGENTS_DIR.glob("*.md")))
    return files


def _is_agent_file(path: Path) -> bool:
    try:
        rel_parts = path.resolve().relative_to(REPO_ROOT).parts
        return len(rel_parts) == 2 and rel_parts[0] == "agents" and path.suffix == ".md"
    except ValueError:
        return path.parent.name == "agents" and path.suffix == ".md"


def validate_one(path: Path) -> tuple[bool, str]:
    """Return (ok, reason)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        return False, f"cannot read: {e}"

    if not text.startswith("---"):
        return False, "no YAML frontmatter (file does not start with ---)"

    match = FRONTMATTER_RE.match(text)
    if not match:
        return False, "unterminated YAML frontmatter (missing closing ---)"

    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as e:
        first_line = str(e).splitlines()[0]
        return False, f"YAML parse error — {first_line}"

    if not isinstance(data, dict):
        return False, "frontmatter is not a mapping"

    if _is_agent_file(path):
        missing = [k for k in REQUIRED_AGENT_KEYS if k not in data]
        if missing:
            return False, f"agent frontmatter missing required key(s): {', '.join(missing)}"
        if not isinstance(data.get("tools"), list) or not data["tools"]:
            return False, "agent frontmatter 'tools' must be a non-empty list"

    return True, "ok"


def sweep(paths: Iterable[Path]) -> int:
    fails: list[tuple[Path, str]] = []
    ok_count = 0
    for path in paths:
        ok, reason = validate_one(path)
        if ok:
            ok_count += 1
        else:
            fails.append((path, reason))

    for path, reason in fails:
        try:
            rel = path.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            rel = str(path)
        sys.stderr.write(f"FAIL  {rel}\n         {reason}\n")

    total = ok_count + len(fails)
    if fails:
        sys.stderr.write(
            f"\n{len(fails)} of {total} frontmatters failed strict YAML validation.\n"
            f"Fix: convert unquoted scalars containing colon-space (': ') to folded scalars:\n"
            f"    description: <one long line>\n"
            f"  becomes:\n"
            f"    description: >-\n"
            f"      <same long line>\n"
            f"See scripts/validate_skill_frontmatter.py for details.\n"
        )
        return 1
    print(f"OK — {total} frontmatter file(s) parse cleanly.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "paths",
        nargs="*",
        help="Specific SKILL.md or agents/*.md files to validate. Omit to sweep the whole repo.",
    )
    args = parser.parse_args()

    if args.paths:
        paths = [
            Path(p)
            for p in args.paths
            if Path(p).exists() and (Path(p).name == "SKILL.md" or _is_agent_file(Path(p)))
        ]
        if not paths:
            return 0
    else:
        paths = discover_target_files()

    return sweep(paths)


if __name__ == "__main__":
    sys.exit(main())
