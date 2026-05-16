from __future__ import annotations

import hashlib
import math
import time
from typing import Any

import httpx

from app.core.errors import ApiError
from app.model_gateway.router import ModelProfile


def deterministic_vector(text: str, dimensions: int = 4096) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    seed = digest
    while len(values) < dimensions:
        seed = hashlib.sha256(seed).digest()
        values.extend(((byte / 255.0) * 2 - 1) for byte in seed)
    vec = values[:dimensions]
    norm = math.sqrt(sum(v * v for v in vec)) or 1
    return [round(v / norm, 6) for v in vec]


class OpenAICompatibleGateway:
    def __init__(self, timeout: float = 60) -> None:
        self.timeout = timeout

    async def chat(self, profile: ModelProfile, prompt: str) -> dict[str, Any]:
        if profile.mock:
            return {
                "mode": "mock",
                "profile": profile.profile_id,
                "provider": profile.provider,
                "model": profile.model,
                "text": f"mock:{prompt[:80]}",
                "latency_ms": 0,
            }
        self._require_key(profile)
        started = time.perf_counter()
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{profile.base_url}/chat/completions",
                    headers=self._headers(profile),
                    json={
                        "model": profile.model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                        "max_tokens": 256,
                    },
                )
            except httpx.TimeoutException as exc:
                raise ApiError("MODEL_ERROR", f"Chat model timed out: {exc.__class__.__name__}", 504) from exc
            except httpx.HTTPError as exc:
                raise ApiError("MODEL_ERROR", f"Chat model request failed: {exc.__class__.__name__}", 502) from exc
        if response.status_code >= 400:
            raise ApiError("MODEL_ERROR", f"Chat model failed: {response.text[:300]}", 502)
        payload = response.json()
        text = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
        return {
            "mode": "real",
            "profile": profile.profile_id,
            "provider": profile.provider,
            "model": profile.model,
            "text": text,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "raw_usage": payload.get("usage"),
        }

    async def embed(self, profile: ModelProfile, texts: list[str]) -> dict[str, Any]:
        if profile.dimensions != 4096:
            raise ApiError("MODEL_ERROR", "Embedding 维度必须是 4096", 500)
        if profile.mock:
            return {
                "mode": "mock",
                "profile": profile.profile_id,
                "provider": profile.provider,
                "model": profile.model,
                "dimensions": 4096,
                "embeddings": [deterministic_vector(text, 4096) for text in texts],
            }
        self._require_key(profile)
        started = time.perf_counter()
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{profile.base_url}/embeddings",
                    headers=self._headers(profile),
                    json={"model": profile.model, "input": texts},
                )
            except httpx.TimeoutException as exc:
                raise ApiError("MODEL_ERROR", f"Embedding model timed out: {exc.__class__.__name__}", 504) from exc
            except httpx.HTTPError as exc:
                raise ApiError("MODEL_ERROR", f"Embedding model request failed: {exc.__class__.__name__}", 502) from exc
        if response.status_code >= 400:
            raise ApiError("MODEL_ERROR", f"Embedding model failed: {response.text[:300]}", 502)
        payload = response.json()
        vectors = [item["embedding"] for item in payload.get("data", [])]
        if not vectors or any(len(vector) != 4096 for vector in vectors):
            raise ApiError("MODEL_ERROR", "Embedding smoke test did not return 4096 dimensions", 502)
        return {
            "mode": "real",
            "profile": profile.profile_id,
            "provider": profile.provider,
            "model": profile.model,
            "dimensions": 4096,
            "embeddings": vectors,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "raw_usage": payload.get("usage"),
        }

    async def rerank(self, profile: ModelProfile, query: str, documents: list[str]) -> dict[str, Any]:
        if profile.mock:
            scored = [
                {
                    "index": index,
                    "document": doc,
                    "relevance_score": lexical_score(query, doc),
                }
                for index, doc in enumerate(documents)
            ]
            return {
                "mode": "mock",
                "profile": profile.profile_id,
                "provider": profile.provider,
                "model": profile.model,
                "results": sorted(scored, key=lambda item: item["relevance_score"], reverse=True),
            }
        self._require_key(profile)
        started = time.perf_counter()
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{profile.base_url}/rerank",
                headers=self._headers(profile),
                json={"model": profile.model, "query": query, "documents": documents},
            )
        if response.status_code >= 400:
            raise ApiError("MODEL_ERROR", f"Rerank model failed: {response.text[:300]}", 502)
        payload = response.json()
        return {
            "mode": "real",
            "profile": profile.profile_id,
            "provider": profile.provider,
            "model": profile.model,
            "results": payload.get("results", []),
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }

    def _headers(self, profile: ModelProfile) -> dict[str, str]:
        return {"Authorization": f"Bearer {profile.api_key}", "Content-Type": "application/json"}

    def _require_key(self, profile: ModelProfile) -> None:
        if not profile.api_key or profile.api_key in {"replace_me", "optional_replace_me", "xxx"}:
            raise ApiError(
                "MODEL_ERROR",
                f"{profile.profile_id} 缺少真实 API Key；请填入 .env.local，或显式设置 NOTELINK_MOCK_MODEL=1 跑 mock smoke",
                502,
            )


def lexical_score(query: str, document: str) -> float:
    q = {token.lower() for token in query.replace("？", " ").replace("?", " ").split() if token}
    if not q:
        return 0.0
    hay = document.lower()
    hits = sum(1 for token in q if token in hay)
    bonus = 0.3 if "notelink" in hay and "notelink" in query.lower() else 0
    return round(hits / len(q) + bonus, 4)
