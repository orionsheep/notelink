from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import ApiError
from app.model_gateway.router import ModelRouter
from app.services.wiki_service import initialize_wiki_directory


class HermesRunner:
    """Thin controlled wrapper around Hermes.

    The product never gives Hermes arbitrary shell/network access. For MVP the
    wrapper validates WIKI_PATH isolation, selects one model profile per run via
    ModelRouter, and leaves database writes to NoteLink services.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.binary = self._find_binary()
        self.router = ModelRouter()

    def print_version(self) -> str:
        if not self.binary:
            raise ApiError("MODEL_ERROR", "Hermes CLI not found. Set HERMES_BIN or install hermes.", 500)
        result = subprocess.run([self.binary, "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
        if result.returncode != 0:
            raise ApiError("MODEL_ERROR", result.stdout.strip(), 500)
        return result.stdout.strip()

    def run_skill(self, skill_name: str, kb_id: str, payload: dict[str, Any], model_role: str) -> dict[str, Any]:
        profile = self.router.select_for_role(model_role, sticky_key=payload.get("task_id") or kb_id)
        wiki_root = Path(self.settings.kb_data_dir) / kb_id
        initialize_wiki_directory(kb_id, payload.get("title", "NoteLink Knowledge Base"))
        env = {
            "WIKI_PATH": str(wiki_root),
            "HERMES_MODEL_PROFILE": profile.profile_id,
            "HERMES_MODEL_PROVIDER": profile.provider,
            "HERMES_MODEL_BASE_URL": profile.base_url,
            "HERMES_MODEL_NAME": profile.model,
            "HERMES_MODEL_ROLE": model_role,
        }
        if profile.mock:
            return {"mode": "mock-wrapper", "skill": skill_name, "env": env, "payload": payload}
        if not self.binary:
            raise ApiError("MODEL_ERROR", "Hermes CLI not found. Set HERMES_BIN or install hermes.", 500)
        if not profile.api_key or profile.api_key in {"replace_me", "optional_replace_me", "xxx"}:
            raise ApiError("MODEL_ERROR", f"{profile.profile_id} 缺少真实 API Key，无法运行 Hermes。", 502)

        user_scope = self._safe_scope(str(payload.get("user_id") or "unknown-user"))
        kb_scope = self._safe_scope(kb_id)
        hermes_home = Path(self.settings.project_root) / "data" / "hermes-home" / user_scope / kb_scope
        (hermes_home / "skills").mkdir(parents=True, exist_ok=True)
        process_env = os.environ.copy()
        process_env.update(env)
        process_env.update(
            {
                "HERMES_HOME": str(hermes_home),
                "CUSTOM_BASE_URL": profile.base_url,
                "OPENAI_API_KEY": profile.api_key,
                "HERMES_INFERENCE_PROVIDER": "custom",
                "HERMES_INFERENCE_MODEL": profile.model,
            }
        )

        skill_identifiers = ",".join(self._prepare_skill_identifiers(hermes_home, skill_name))
        prompt = str(payload.get("prompt") or "")
        if not prompt:
            raise ApiError("MODEL_ERROR", "Hermes skill payload missing prompt", 500)
        command = [
            self.binary,
            "-z",
            prompt,
            "-m",
            profile.model,
            "--provider",
            "custom",
            "--toolsets",
            self.settings.notelink_hermes_toolsets,
            "--skills",
            skill_identifiers,
            "--ignore-user-config",
        ]
        started = time.perf_counter()
        try:
            result = subprocess.run(
                command,
                cwd=str(wiki_root),
                env=process_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
                timeout=self.settings.notelink_hermes_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise ApiError("MODEL_ERROR", f"Hermes LLM Wiki 编译超时: {exc.timeout} 秒", 504) from exc
        latency_ms = int((time.perf_counter() - started) * 1000)
        output = {
            "mode": "hermes-wrapper",
            "skill": skill_name,
            "skill_identifier": skill_identifiers,
            "env": env,
            "payload": payload,
            "profile": profile.profile_id,
            "provider": profile.provider,
            "model": profile.model,
            "returncode": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "latency_ms": latency_ms,
        }
        if result.returncode != 0:
            message = (result.stderr or result.stdout or "Hermes run failed").strip()
            raise ApiError("MODEL_ERROR", f"Hermes LLM Wiki 编译失败: {message[:800]}", 502)
        return output

    def _find_binary(self) -> str | None:
        env_binary = os.getenv("HERMES_BIN")
        if env_binary:
            return env_binary
        path_binary = shutil.which("hermes")
        if path_binary:
            return path_binary
        sibling = Path(sys.executable).with_name("hermes")
        if sibling.exists():
            return str(sibling)
        return None

    def _resolve_skill_identifier(self, skill_name: str) -> str:
        explicit = os.getenv("HERMES_LLM_WIKI_SKILL", "").strip()
        if explicit:
            return explicit
        if skill_name != "llm-wiki":
            return skill_name
        candidates: list[Path] = []
        local_skill = Path(__file__).resolve().parent / "llm_wiki_skill"
        candidates.append(local_skill)
        env_home = os.getenv("HERMES_AGENT_HOME", "").strip()
        if env_home and env_home not in {"replace_me", "optional_replace_me", "xxx"}:
            candidates.append(Path(env_home).expanduser() / "skills" / "research" / "llm-wiki")
        commit = os.getenv("HERMES_AGENT_COMMIT", "08671d877108769e99ce649bd9ea93a861a0b19b").strip()
        if commit:
            candidates.append(Path("/tmp") / f"notelink-hermes-agent-{commit[:12]}" / "skills" / "research" / "llm-wiki")
        candidates.append(Path.home() / ".hermes" / "hermes-agent" / "skills" / "research" / "llm-wiki")
        for candidate in candidates:
            if (candidate / "SKILL.md").exists():
                return str(candidate)
        raise ApiError("MODEL_ERROR", "Hermes llm-wiki skill not found. Local NoteLink skill is missing.", 500)

    def _prepare_skill_identifiers(self, hermes_home: Path, skill_name: str) -> list[str]:
        if skill_name != "llm-wiki":
            return [skill_name]

        skills_root = hermes_home / "skills"
        notelink_root = skills_root / "notelink"
        primary_source = Path(self._resolve_skill_identifier(skill_name))
        self._sync_skill_directory(primary_source, notelink_root / "llm-wiki", skills_root)

        identifiers = ["notelink/llm-wiki"]
        notelink_skill = Path(__file__).resolve().parent / "notelink_skill"
        if (notelink_skill / "SKILL.md").exists():
            self._sync_skill_directory(notelink_skill, notelink_root / "notelink-toolset", skills_root)
            identifiers.append("notelink/notelink-toolset")
        return identifiers

    def _sync_skill_directory(self, source: Path, destination: Path, skills_root: Path) -> None:
        if not (source / "SKILL.md").exists():
            raise ApiError("MODEL_ERROR", f"Hermes skill source missing: {source}", 500)
        skills_root.mkdir(parents=True, exist_ok=True)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            destination.resolve().relative_to(skills_root.resolve())
        except ValueError as exc:
            raise ApiError("MODEL_ERROR", "Hermes skill destination escaped isolated skills root", 500) from exc
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(source, destination)

    def _safe_scope(self, value: str) -> str:
        return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in value)[:96] or "scope"
