from __future__ import annotations

import math
from datetime import datetime

from sqlalchemy import Float, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import new_id, now_utc
from app.db.models import Chunk, ChunkEmbedding
from app.model_gateway.openai_compatible import OpenAICompatibleGateway, deterministic_vector
from app.model_gateway.router import ModelRouter


async def embed_chunks(db: AsyncSession, chunks: list[Chunk]) -> None:
    if not chunks:
        return
    router = ModelRouter()
    profile = router.select_embedding_profile()
    gateway = OpenAICompatibleGateway()
    model = profile.model
    to_embed: list[Chunk] = []
    existing_by_hash: dict[str, ChunkEmbedding] = {}
    pending_hashes: set[str] = set()
    for chunk in chunks:
        result = await db.execute(
            select(ChunkEmbedding).where(
                ChunkEmbedding.knowledge_base_id == chunk.knowledge_base_id,
                ChunkEmbedding.content_hash == chunk.content_hash,
                ChunkEmbedding.embedding_model == model,
                ChunkEmbedding.embedding_version == "v1",
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing_by_hash[chunk.content_hash] = existing
        elif chunk.content_hash not in pending_hashes:
            pending_hashes.add(chunk.content_hash)
            to_embed.append(chunk)
    if to_embed:
        payload = await gateway.embed(profile, [chunk.text for chunk in to_embed])
        vectors = payload["embeddings"]
        for chunk, vector in zip(to_embed, vectors, strict=True):
            embedding = ChunkEmbedding(
                id=new_id("emb"),
                knowledge_base_id=chunk.knowledge_base_id,
                source_chunk_id=chunk.id,
                content_hash=chunk.content_hash,
                embedding_model=model,
                embedding_version="v1",
                dimensions=4096,
                embedding=vector,
                created_at=now_utc(),
            )
            db.add(embedding)
            existing_by_hash[chunk.content_hash] = embedding
    await db.flush()
    now = now_utc()
    for chunk in chunks:
        embedding = existing_by_hash[chunk.content_hash]
        chunk.embedding_id = embedding.id
        chunk.embedding_model = model
        chunk.embedded_at = now


async def search_chunks(db: AsyncSession, kb_id: str, query: str, top_k: int = 8) -> list[dict]:
    router = ModelRouter()
    profile = router.select_embedding_profile()
    if profile.mock:
        query_vector = deterministic_vector(query, 4096)
    else:
        payload = await OpenAICompatibleGateway().embed(profile, [query])
        query_vector = payload["embeddings"][0]
    bind = db.get_bind()
    if bind.dialect.name == "postgresql":
        distance = ChunkEmbedding.embedding.op("<=>", return_type=Float())(query_vector)
        result = await db.execute(
            select(Chunk, (1 - distance).label("score"))
            .join(ChunkEmbedding, Chunk.embedding_id == ChunkEmbedding.id)
            .where(Chunk.knowledge_base_id == kb_id)
            .order_by(distance)
            .limit(top_k)
        )
        return [{"chunk": chunk, "score": round(float(score or 0), 6)} for chunk, score in result.all()]
    result = await db.execute(
        select(Chunk, ChunkEmbedding)
        .join(ChunkEmbedding, Chunk.embedding_id == ChunkEmbedding.id)
        .where(Chunk.knowledge_base_id == kb_id)
    )
    scored: list[dict] = []
    for chunk, embedding in result.all():
        score = cosine_similarity(query_vector, embedding.embedding or [])
        scored.append({"chunk": chunk, "score": score})
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:top_k]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a)) or 1.0
    norm_b = math.sqrt(sum(y * y for y in b)) or 1.0
    return round(dot / (norm_a * norm_b), 6)
