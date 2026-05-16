from __future__ import annotations

import os
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.core.config import get_settings
from app.core.errors import ApiError


@dataclass(frozen=True)
class ModelProfile:
    profile_id: str
    provider: str
    base_url: str
    api_key: str | None
    model: str
    capability: str
    dimensions: int | None = None
    metric: str | None = None
    mock: bool = False


class ModelRouter:
    def __init__(self, config_path: str | None = None) -> None:
        self.settings = get_settings()
        path = Path(config_path or self.settings.model_router_config)
        if not path.exists():
            raise ApiError("MODEL_ERROR", f"模型路由配置不存在: {path}", 500)
        self.config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        self._sticky: dict[str, str] = {}
        self._rr_counters: dict[str, int] = {}
        self._circuit_open_until: dict[str, float] = {}

    def get_profile(self, profile_id: str) -> ModelProfile:
        raw = (self.config.get("profiles") or {}).get(profile_id)
        if not raw:
            raise ApiError("MODEL_ERROR", f"模型 profile 不存在: {profile_id}", 500)
        if raw.get("enabled") is False:
            raise ApiError("MODEL_ERROR", f"模型 profile 未启用: {profile_id}", 500)
        provider = raw["provider"]
        base_url = os.getenv(raw.get("base_url_env", ""), "")
        api_key = os.getenv(raw.get("api_key_env", ""), None)
        if provider == "siliconflow":
            base_url = base_url or self.settings.siliconflow_base_url
            api_key = api_key or self.settings.siliconflow_api_key
        capability = "chat"
        if profile_id.startswith("embedding."):
            capability = "embedding"
        elif profile_id.startswith("rerank."):
            capability = "rerank"
        return ModelProfile(
            profile_id=profile_id,
            provider=provider,
            base_url=base_url.rstrip("/"),
            api_key=api_key,
            model=raw["model"],
            capability=capability,
            dimensions=raw.get("dimensions"),
            metric=raw.get("metric"),
            mock=self.settings.notelink_mock_model,
        )

    def select_for_role(self, role: str, sticky_key: str | None = None) -> ModelProfile:
        roles = self.config.get("roles") or {}
        raw = roles.get(role)
        if not raw:
            default = self.settings.default_chat_profile
            if role == "embedding":
                default = self.settings.default_embedding_profile
            elif role == "rerank":
                default = self.settings.default_rerank_profile
            return self.get_profile(default)
        strategy = raw.get("strategy", "priority")
        candidates = [p for p in raw.get("candidates", []) if not self._is_circuit_open(p)]
        if not candidates:
            candidates = raw.get("fallback", [])
        if not candidates:
            raise ApiError("MODEL_ERROR", f"角色 {role} 没有可用模型", 502)
        if strategy == "pinned":
            return self.get_profile(candidates[0])
        if strategy == "priority":
            return self.get_profile(candidates[0])
        if strategy == "weighted_round_robin":
            return self.get_profile(self._weighted_pick(candidates))
        if strategy == "sticky_weighted_round_robin":
            key = sticky_key or role
            if key not in self._sticky:
                self._sticky[key] = self._weighted_pick(candidates)
            return self.get_profile(self._sticky[key])
        return self.get_profile(candidates[0])

    def select_embedding_profile(self) -> ModelProfile:
        profile = self.select_for_role("embedding")
        if profile.profile_id != self.settings.default_embedding_profile:
            raise ApiError("MODEL_ERROR", "Embedding profile 必须固定为 Qwen3 4096 维", 500)
        if profile.dimensions != 4096:
            raise ApiError("MODEL_ERROR", "Embedding profile 维度必须为 4096", 500)
        return profile

    def select_rerank_profile(self) -> ModelProfile:
        return self.select_for_role("rerank")

    def report_result(self, profile_id: str, ok: bool, latency_ms: int, error: str | None = None) -> None:
        if ok:
            self._circuit_open_until.pop(profile_id, None)
            return
        if latency_ms > 0 or error:
            self._circuit_open_until[profile_id] = time.time() + 60

    def _is_circuit_open(self, profile_id: str) -> bool:
        until = self._circuit_open_until.get(profile_id)
        return bool(until and until > time.time())

    def _weighted_pick(self, candidates: list[str]) -> str:
        profiles = self.config.get("profiles") or {}
        weighted: list[tuple[str, int]] = []
        for profile_id in candidates:
            raw: dict[str, Any] = profiles.get(profile_id) or {}
            if raw.get("enabled") is False:
                continue
            weight = int(raw.get("weight", 1))
            weighted.append((profile_id, max(weight, 0)))
        positive = [(profile_id, weight) for profile_id, weight in weighted if weight > 0]
        if not positive:
            return weighted[0][0] if weighted else candidates[0]
        total = sum(weight for _, weight in positive)
        marker = random.randint(1, total)
        running = 0
        for profile_id, weight in positive:
            running += weight
            if marker <= running:
                return profile_id
        return positive[0][0]

