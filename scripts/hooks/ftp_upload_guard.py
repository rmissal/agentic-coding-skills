#!/usr/bin/env python3
"""PreToolUse hook: deterministically enforce safe-ftp-deploy before any FTP MCP upload.

Reuses the authoritative rules from `skills/safe-ftp-deploy/scripts/safe_ftp_scan.py`
(DRY) to block forbidden filenames, directory components, or exposed credentials
before any byte is transmitted via an FTP/FTPS/SFTP MCP tool.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

FTP_UPLOAD_TOOLS = {"upload-file", "upload-local-file", "append-file"}
REPO_ROOT = Path(__file__).resolve().parents[2]
SCANNER_PATH = REPO_ROOT / "skills" / "safe-ftp-deploy" / "scripts" / "safe_ftp_scan.py"


def _load_scanner():
    spec = importlib.util.spec_from_file_location("safe_ftp_scan", SCANNER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load FTP scanner module at {SCANNER_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _scan_inline_content(content: str, scanner: Any) -> list[str]:
    violations: list[str] = []
    for line_no, line in enumerate(content.splitlines(), 1):
        for pattern, desc in scanner.SECRET_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                violations.append(f"Inline content line {line_no} — Detected {desc}")
    return violations


def evaluate_payload(payload: dict[str, Any]) -> dict[str, str]:
    """Evaluate a PreToolUse payload for FTP MCP uploads."""
    tool_call = payload.get("toolCall") or payload.get("tool_call") or {}
    if str(tool_call.get("name") or "").lower() != "call_mcp_tool":
        return {"decision": "allow"}

    args = tool_call.get("args") or {}
    mcp_tool = str(args.get("ToolName") or "").lower()
    if mcp_tool not in FTP_UPLOAD_TOOLS:
        return {"decision": "allow"}

    mcp_args = args.get("Arguments") or {}
    if not isinstance(mcp_args, dict):
        return {"decision": "allow"}

    scanner = _load_scanner()
    violations: list[str] = []

    remote_path = str(mcp_args.get("remotePath") or mcp_args.get("remote_path") or "")
    if remote_path:
        violations.extend(scanner.check_filename(remote_path))

    local_path = str(mcp_args.get("localPath") or mcp_args.get("local_path") or "")
    if local_path:
        violations.extend(scanner.check_filename(local_path))
        local_file = Path(local_path)
        if local_file.is_file():
            violations.extend(scanner.check_file_content(local_file))

    content = mcp_args.get("content")
    if isinstance(content, str) and content:
        violations.extend(_scan_inline_content(content, scanner))

    if violations:
        summary = "; ".join(violations[:3])
        extra = f" (+{len(violations) - 3} more)" if len(violations) > 3 else ""
        return {
            "decision": "deny",
            "reason": f"FTP upload blocked by ftp-upload-guard: {summary}{extra}",
        }

    return {"decision": "allow"}


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        print(json.dumps({"decision": "allow"}))
        return 0

    try:
        result = evaluate_payload(payload)
    except Exception as exc:
        # Fail closed on FTP upload scanner errors so secrets cannot slip through.
        result = {
            "decision": "deny",
            "reason": f"FTP upload guard error (failing closed): {exc}",
        }

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
