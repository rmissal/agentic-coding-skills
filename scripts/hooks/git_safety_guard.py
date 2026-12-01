#!/usr/bin/env python3
"""PreToolUse hook: deterministically block unsafe git pushes and destructive commands.

Reads Antigravity PreToolUse JSON payload on stdin and writes a JSON decision
(`allow`, `ask`, or `deny`) to stdout. Uses Python standard library only so it
runs quickly with zero external dependencies.
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any

DEFAULT_BRANCHES = ("main", "master")

# Split compound shell commands so chained pushes (e.g. `git commit && git push origin main`)
# are evaluated segment by segment.
COMMAND_SPLIT_RE = re.compile(r"(?:&&|\|\||;|\r?\n)+")

GIT_PUSH_RE = re.compile(r"^\s*git\b(?:\s+-\S+(?:\s+\S+)?)*\s+push\b(.*)$", re.IGNORECASE)
GIT_RESET_HARD_RE = re.compile(r"^\s*git\b.*\breset\b.*--hard\b", re.IGNORECASE)
GIT_CLEAN_FORCE_RE = re.compile(r"^\s*git\b.*\bclean\b.*-[a-zA-Z]*f", re.IGNORECASE)
CATASTROPHIC_RM_RE = re.compile(
    r"^\s*(?:sudo\s+)?rm\b[^#\n]*-(?:[a-zA-Z]*r[a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*r)[^#\n]*\s+(?:/+|~|\$HOME|/etc|/usr)\s*$"
)


def _extract_command(payload: dict[str, Any]) -> str:
    tool_call = payload.get("toolCall") or payload.get("tool_call") or {}
    args = tool_call.get("args") or {}
    return str(args.get("CommandLine") or args.get("command") or "")


def _targets_default_branch(push_args: str) -> bool:
    tokens = push_args.split()
    non_flag_tokens: list[str] = []
    skip_next = False
    value_flags = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}

    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in value_flags:
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        non_flag_tokens.append(tok)

    # Refspecs appear after remote name (index >= 1), or as bare branch tokens.
    refspecs = non_flag_tokens[1:] if len(non_flag_tokens) >= 2 else non_flag_tokens
    for ref in refspecs:
        # Handle src:dst refspecs (e.g. HEAD:main, +feat:refs/heads/main)
        target = ref.split(":", 1)[1] if ":" in ref else ref
        target = target.lstrip("+")
        if target.startswith("refs/heads/"):
            target = target[len("refs/heads/"):]
        if target in DEFAULT_BRANCHES:
            return True
    return False


def _has_force_flag(push_args: str) -> tuple[bool, bool]:
    """Return (has_raw_force, has_force_with_lease)."""
    tokens = push_args.split()
    has_lease = any(t == "--force-with-lease" or t.startswith("--force-with-lease=") for t in tokens)
    has_raw_force = any(t in {"-f", "--force"} for t in tokens)
    return has_raw_force, has_lease


def evaluate_command(command_line: str) -> dict[str, str]:
    """Evaluate a shell command line and return a PreToolUse decision dict."""
    if not command_line.strip():
        return {"decision": "allow"}

    segments = [seg.strip() for seg in COMMAND_SPLIT_RE.split(command_line) if seg.strip()]
    ask_reasons: list[str] = []

    for seg in segments:
        if CATASTROPHIC_RM_RE.match(seg):
            return {
                "decision": "deny",
                "reason": "Blocked catastrophic recursive deletion of root/home directory.",
            }

        push_match = GIT_PUSH_RE.match(seg)
        if push_match:
            push_args = push_match.group(1)
            has_raw_force, has_lease = _has_force_flag(push_args)
            targets_default = _targets_default_branch(push_args)

            if targets_default:
                return {
                    "decision": "deny",
                    "reason": (
                        "Direct push to default branch (main/master) is blocked by git-safety-guard. "
                        "Push to a feature branch and open a pull request instead."
                    ),
                }
            if has_raw_force and not has_lease:
                return {
                    "decision": "deny",
                    "reason": (
                        "Unprotected force push (--force / -f) is blocked by git-safety-guard. "
                        "Use --force-with-lease on a feature branch if history rewrite is intentional."
                    ),
                }
            if has_lease:
                ask_reasons.append("Force-with-lease push rewrites remote branch history.")

        if GIT_RESET_HARD_RE.match(seg):
            ask_reasons.append("`git reset --hard` discards uncommitted local changes.")

        if GIT_CLEAN_FORCE_RE.match(seg):
            ask_reasons.append("`git clean -f` permanently deletes untracked files.")

    if ask_reasons:
        return {"decision": "ask", "reason": " ".join(ask_reasons)}

    return {"decision": "allow"}


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        print(json.dumps({"decision": "allow"}))
        return 0

    result = evaluate_command(_extract_command(payload))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
