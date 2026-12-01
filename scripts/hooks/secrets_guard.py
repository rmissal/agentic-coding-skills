#!/usr/bin/env python3
"""PreToolUse hook: deterministically block reading or dumping secret files and env vars.

Applies to file-reading tools (`read_file`, `view_file`) and shell execution
(`run_command`). Permits harmless templates such as `.env.example` and `.env.sample`.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

SAFE_ENV_TEMPLATES = {
    ".env.example",
    ".env.sample",
    ".env.template",
    ".env.dist",
    "claude.local.md.example",
}

BLOCKED_EXACT_NAMES = {
    ".env",
    "claude.local.md",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "secrets.json",
    "credentials.json",
}

BLOCKED_EXTENSIONS = {".secret", ".pem", ".key", ".pfx", ".p12"}
BLOCKED_DIR_PARTS = {".mcp-secrets", "secrets"}

# Shell patterns that dump secrets or read .env files directly
SHELL_SECRET_PATTERNS = [
    (re.compile(r"(?:^|[;&|]\s*)(?:printenv|export\s+-p)\b", re.IGNORECASE), "dumping environment variables"),
    (re.compile(r"(?:^|[;&|]\s*)env\s*(?:$|[;&|])", re.IGNORECASE), "dumping full process environment"),
    (
        re.compile(
            r"\b(?:cat|type|head|tail|less|more|Get-Content|gc)\b[^\n;&|]*(?:[\s'\"/\\])\.env(?:\.(?!example\b|sample\b|template\b|dist\b)[a-z0-9_.-]+)?(?:\s|$|['\"])",
            re.IGNORECASE,
        ),
        "reading a .env file from shell",
    ),
]


def is_sensitive_path(raw_path: str) -> str | None:
    """Return a block reason if raw_path points to a secret file, else None."""
    if not raw_path:
        return None

    normalized = raw_path.replace("\\", "/")
    path_obj = Path(normalized)
    name_lower = path_obj.name.lower()

    if name_lower in SAFE_ENV_TEMPLATES:
        return None

    if name_lower in BLOCKED_EXACT_NAMES or name_lower.startswith(".env."):
        return f"Access to sensitive file '{path_obj.name}' is blocked by secrets-read-guard."

    if path_obj.suffix.lower() in BLOCKED_EXTENSIONS:
        return f"Access to secret/key file '{path_obj.name}' is blocked by secrets-read-guard."

    for part in path_obj.parts[:-1]:
        if part.lower() in BLOCKED_DIR_PARTS:
            return f"Access inside protected secrets directory '{part}/' is blocked by secrets-read-guard."

    return None


def evaluate_payload(payload: dict[str, Any]) -> dict[str, str]:
    """Evaluate a PreToolUse payload for secret access."""
    tool_call = payload.get("toolCall") or payload.get("tool_call") or {}
    tool_name = str(tool_call.get("name") or "").lower()
    args = tool_call.get("args") or {}

    if tool_name in {"read_file", "view_file"}:
        target = str(args.get("Path") or args.get("AbsolutePath") or args.get("path") or "")
        reason = is_sensitive_path(target)
        if reason:
            return {"decision": "deny", "reason": reason}
        return {"decision": "allow"}

    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        for pattern, description in SHELL_SECRET_PATTERNS:
            if pattern.search(cmd):
                return {
                    "decision": "deny",
                    "reason": f"Blocked shell command ({description}) by secrets-read-guard.",
                }
        return {"decision": "allow"}

    return {"decision": "allow"}


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        print(json.dumps({"decision": "allow"}))
        return 0

    print(json.dumps(evaluate_payload(payload)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
