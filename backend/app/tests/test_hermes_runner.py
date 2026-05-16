from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from app.agents.hermes_runner import HermesRunner


def test_hermes_runner_preloads_local_wiki_skill(monkeypatch):
    runner = HermesRunner()
    runner.binary = "/bin/echo"
    runner.router = SimpleNamespace(
        select_for_role=lambda *_args, **_kwargs: SimpleNamespace(
            profile_id="chat.test",
            provider="siliconflow",
            base_url="https://example.test/v1",
            api_key="test_key",
            model="test-model",
            mock=False,
        )
    )

    captured: dict[str, object] = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["cwd"] = kwargs["cwd"]
        captured["env"] = kwargs["env"]
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr("app.agents.hermes_runner.subprocess.run", fake_run)

    runner.run_skill(
        "llm-wiki",
        "kb_test_hermes_skill",
        {
            "title": "Hermes Skill Test",
            "task_id": "task_test",
            "user_id": "user_test",
            "prompt": "Compile the wiki.",
        },
        "wiki_compile",
    )

    command = captured["command"]
    assert "--skills" in command
    assert "--ignore-user-config" in command
    assert "--ignore-rules" not in command

    skills_arg = command[command.index("--skills") + 1]
    assert skills_arg == "notelink/llm-wiki,notelink/notelink-toolset"

    hermes_home = Path(captured["env"]["HERMES_HOME"])
    assert (hermes_home / "skills" / "notelink" / "llm-wiki" / "SKILL.md").exists()
    assert (hermes_home / "skills" / "notelink" / "notelink-toolset" / "SKILL.md").exists()
