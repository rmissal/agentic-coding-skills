"""Unit tests for deterministic PreToolUse lifecycle hooks in scripts/hooks/."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "scripts" / "hooks"


def _load_hook(filename: str):
    path = HOOKS_DIR / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


git_guard = _load_hook("git_safety_guard.py")
secrets_guard = _load_hook("secrets_guard.py")
ftp_guard = _load_hook("ftp_upload_guard.py")


class TestGitSafetyGuard:
    @pytest.mark.parametrize(
        "cmd",
        [
            "git push origin main",
            "git push -u origin main",
            "git push origin master",
            "git push origin HEAD:main",
            "git push origin feat/x:refs/heads/main",
            "git commit -m 'x' && git push origin main",
            "git push --force origin feat/my-branch",
            "git push -f origin feat/my-branch",
            "rm -rf /",
        ],
    )
    def test_denies_dangerous_commands(self, cmd: str):
        result = git_guard.evaluate_command(cmd)
        assert result["decision"] == "deny"
        assert result.get("reason")

    @pytest.mark.parametrize(
        "cmd",
        [
            "git push --force-with-lease origin feat/my-branch",
            "git reset --hard HEAD~1",
            "git clean -fd",
        ],
    )
    def test_asks_on_risky_reversible_or_lease_commands(self, cmd: str):
        result = git_guard.evaluate_command(cmd)
        assert result["decision"] == "ask"
        assert result.get("reason")

    @pytest.mark.parametrize(
        "cmd",
        [
            "git status",
            "git push -u origin feat/clean-code",
            "git push origin fix/maintain-docs",
            "git pull origin main",
            "git merge main",
            "pytest tests/",
        ],
    )
    def test_allows_safe_commands(self, cmd: str):
        result = git_guard.evaluate_command(cmd)
        assert result["decision"] == "allow"


class TestSecretsGuard:
    @pytest.mark.parametrize(
        "path",
        [
            ".env",
            "project/.env.production",
            "config/db.secret",
            "certs/server.pem",
            "certs/private.key",
            "keys/id_rsa",
            "secrets/api_tokens.json",
            ".mcp-secrets/github.json",
            "CLAUDE.local.md",
        ],
    )
    def test_denies_sensitive_file_reads(self, path: str):
        payload = {"toolCall": {"name": "read_file", "args": {"Path": path}}}
        result = secrets_guard.evaluate_payload(payload)
        assert result["decision"] == "deny"

    @pytest.mark.parametrize(
        "path",
        [
            ".env.example",
            ".env.sample",
            ".env.template",
            "CLAUDE.local.md.example",
            "README.md",
            "src/app.py",
        ],
    )
    def test_allows_safe_templates_and_normal_files(self, path: str):
        payload = {"toolCall": {"name": "read_file", "args": {"Path": path}}}
        result = secrets_guard.evaluate_payload(payload)
        assert result["decision"] == "allow"

    @pytest.mark.parametrize("cmd", ["printenv", "env", "cat .env", "Get-Content .env.local"])
    def test_denies_shell_secret_dumps(self, cmd: str):
        payload = {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}}
        result = secrets_guard.evaluate_payload(payload)
        assert result["decision"] == "deny"

    def test_allows_shell_reading_env_example(self):
        payload = {"toolCall": {"name": "run_command", "args": {"CommandLine": "cat .env.example"}}}
        result = secrets_guard.evaluate_payload(payload)
        assert result["decision"] == "allow"


class TestFtpUploadGuard:
    def test_allows_non_ftp_mcp_tools(self):
        payload = {
            "toolCall": {
                "name": "call_mcp_tool",
                "args": {"ServerName": "github", "ToolName": "create_pull_request", "Arguments": {}},
            }
        }
        assert ftp_guard.evaluate_payload(payload)["decision"] == "allow"

    def test_denies_forbidden_remote_filename(self):
        payload = {
            "toolCall": {
                "name": "call_mcp_tool",
                "args": {
                    "ServerName": "ftp",
                    "ToolName": "upload-file",
                    "Arguments": {"remotePath": "/html/.env", "content": "PORT=8080"},
                },
            }
        }
        result = ftp_guard.evaluate_payload(payload)
        assert result["decision"] == "deny"
        assert ".env" in result["reason"]

    def test_denies_inline_secret_content(self):
        fake_token = "ghp_" + "A" * 38
        payload = {
            "toolCall": {
                "name": "call_mcp_tool",
                "args": {
                    "ServerName": "ftp",
                    "ToolName": "upload-file",
                    "Arguments": {"remotePath": "/html/app.js", "content": f"const tok = '{fake_token}';"},
                },
            }
        }
        result = ftp_guard.evaluate_payload(payload)
        assert result["decision"] == "deny"
        assert "GitHub Personal Access Token" in result["reason"]

    def test_denies_local_file_with_secret(self, tmp_path: Path):
        bad_file = tmp_path / "index.js"
        bad_file.write_text("const key = '-----BEGIN RSA PRIVATE KEY-----';\n", encoding="utf-8")
        payload = {
            "toolCall": {
                "name": "call_mcp_tool",
                "args": {
                    "ServerName": "ftp",
                    "ToolName": "upload-local-file",
                    "Arguments": {"localPath": str(bad_file), "remotePath": "/html/index.js"},
                },
            }
        }
        result = ftp_guard.evaluate_payload(payload)
        assert result["decision"] == "deny"

    def test_allows_clean_web_asset(self, tmp_path: Path):
        clean_file = tmp_path / "index.html"
        clean_file.write_text("<!doctype html><html><body>Hello</body></html>\n", encoding="utf-8")
        payload = {
            "toolCall": {
                "name": "call_mcp_tool",
                "args": {
                    "ServerName": "ftp",
                    "ToolName": "upload-local-file",
                    "Arguments": {"localPath": str(clean_file), "remotePath": "/html/index.html"},
                },
            }
        }
        assert ftp_guard.evaluate_payload(payload)["decision"] == "allow"


class TestSubprocessContract:
    def test_git_hook_cli_stdin_stdout_json(self):
        import json
        import subprocess
        import sys

        payload = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "git push origin main"}}})
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "git_safety_guard.py")],
            input=payload,
            capture_output=True,
            text=True,
            check=True,
        )
        out = json.loads(proc.stdout)
        assert out["decision"] == "deny"
        assert "main/master" in out["reason"]

