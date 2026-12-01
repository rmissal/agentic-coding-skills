"""Unit tests for frontmatter validation and skill_audit manifest/eval gates."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIT_PATH = REPO_ROOT / "skills" / "skill-quality" / "scripts" / "skill_audit.py"
FM_PATH = REPO_ROOT / "scripts" / "validate_skill_frontmatter.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


audit = _load(AUDIT_PATH, "skill_audit")
fm = _load(FM_PATH, "validate_skill_frontmatter")


class TestAgentFrontmatterValidation:
    def test_valid_agent_passes(self, tmp_path: Path):
        agents_dir = tmp_path / "agents"
        agents_dir.mkdir()
        agent_file = agents_dir / "reviewer.md"
        agent_file.write_text(
            "---\nname: reviewer\ndescription: >-\n  Reviews diffs.\nsubagent: true\ntools: [read_file]\n---\n\n# Body\n",
            encoding="utf-8",
        )
        ok, reason = fm.validate_one(agent_file)
        assert ok, reason

    def test_agent_missing_tools_fails(self, tmp_path: Path):
        agents_dir = tmp_path / "agents"
        agents_dir.mkdir()
        agent_file = agents_dir / "broken.md"
        agent_file.write_text(
            "---\nname: broken\ndescription: >-\n  Missing tools.\nsubagent: true\n---\n\n# Body\n",
            encoding="utf-8",
        )
        ok, reason = fm.validate_one(agent_file)
        assert not ok
        assert "tools" in reason


class TestManifestAuditGates:
    def test_plugin_manifest_rejects_unknown_key(self, tmp_path: Path):
        p = tmp_path / "plugin.json"
        p.write_text(json.dumps({"name": "demo", "unknownField": 123}), encoding="utf-8")
        findings = audit.audit_plugin_manifest(p)
        assert any("unknownField" in f for f in findings)

    def test_plugin_manifest_rejects_too_many_suggested_prompts(self, tmp_path: Path):
        p = tmp_path / "plugin.json"
        p.write_text(
            json.dumps({"name": "demo", "suggestedPrompts": ["a", "b", "c", "d"]}),
            encoding="utf-8",
        )
        findings = audit.audit_plugin_manifest(p)
        assert any("suggestedPrompts" in f for f in findings)

    def test_hooks_manifest_rejects_missing_script(self, tmp_path: Path):
        hooks = tmp_path / "hooks.json"
        hooks.write_text(
            json.dumps(
                {
                    "demo-guard": {
                        "PreToolUse": [
                            {
                                "matcher": "run_command",
                                "hooks": [{"type": "command", "command": "python scripts/hooks/does_not_exist.py"}],
                            }
                        ]
                    }
                }
            ),
            encoding="utf-8",
        )
        findings = audit.audit_hooks_manifest(hooks, repo_root=tmp_path)
        assert any("does_not_exist.py" in f for f in findings)

    def test_eval_audit_flags_missing_queries_json(self, tmp_path: Path):
        skill_md = tmp_path / "skills" / "demo" / "SKILL.md"
        skill_md.parent.mkdir(parents=True)
        skill_md.write_text("---\nname: demo\n---\n", encoding="utf-8")
        findings = audit.audit_eval_files([skill_md])
        assert any("queries.json" in f for f in findings)
