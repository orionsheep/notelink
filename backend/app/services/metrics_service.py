from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Concept, Document, KnowledgeBase, Relation, WikiLink, WikiPage
from app.schemas import KnowledgeBaseOut, KnowledgeBaseStats


async def kb_stats(db: AsyncSession, kb_id: str) -> KnowledgeBaseStats:
    async def count(model) -> int:
        result = await db.execute(select(func.count()).select_from(model).where(model.knowledge_base_id == kb_id))
        return int(result.scalar_one())

    docs = await count(Document)
    chunks = await count(Chunk)
    concepts = await count(Concept)
    pages = await count(WikiPage)
    links = await count(WikiLink)
    relations = await count(Relation)
    density = round(relations / concepts, 2) if concepts else 0
    return KnowledgeBaseStats(
        document_count=docs,
        chunk_count=chunks,
        concept_count=concepts,
        wiki_page_count=pages,
        wiki_link_count=links,
        relation_count=relations,
        graph_density=density,
    )


async def kb_out(db: AsyncSession, kb: KnowledgeBase) -> KnowledgeBaseOut:
    return KnowledgeBaseOut(
        id=kb.id,
        title=kb.title,
        description=kb.description,
        tags=kb.tags or [],
        color=kb.color,
        updated_at=kb.updated_at,
        stats=await kb_stats(db, kb.id),
    )

