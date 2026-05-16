from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AgentRun,
    AgentStep,
    Chunk,
    ChunkEmbedding,
    Concept,
    ConceptSource,
    Document,
    GraphLayout,
    GraphLayoutNode,
    KnowledgeBase,
    ProcessingTask,
    QaLog,
    Relation,
    ShareLink,
    WikiLink,
    WikiPage,
)


async def delete_document_artifacts(db: AsyncSession, document_id: str) -> None:
    chunks = (await db.execute(select(Chunk.id).where(Chunk.document_id == document_id))).scalars().all()
    if chunks:
        await db.execute(delete(Relation).where(Relation.evidence_chunk_id.in_(chunks)))
        await db.execute(delete(ConceptSource).where(ConceptSource.chunk_id.in_(chunks)))
        await db.execute(delete(Chunk).where(Chunk.id.in_(chunks)))
    await db.execute(delete(Document).where(Document.id == document_id))


async def delete_knowledge_base(db: AsyncSession, kb_id: str) -> None:
    run_ids = (await db.execute(select(AgentRun.id).where(AgentRun.knowledge_base_id == kb_id))).scalars().all()
    if run_ids:
        await db.execute(delete(AgentStep).where(AgentStep.run_id.in_(run_ids)))
    layout_ids = (await db.execute(select(GraphLayout.id).where(GraphLayout.knowledge_base_id == kb_id))).scalars().all()
    if layout_ids:
        await db.execute(delete(GraphLayoutNode).where(GraphLayoutNode.layout_id.in_(layout_ids)))
    concept_ids = (await db.execute(select(Concept.id).where(Concept.knowledge_base_id == kb_id))).scalars().all()
    if concept_ids:
        await db.execute(delete(ConceptSource).where(ConceptSource.concept_id.in_(concept_ids)))
    for model in [
        ShareLink,
        QaLog,
        AgentRun,
        GraphLayout,
        Relation,
        WikiLink,
        WikiPage,
        Concept,
        ChunkEmbedding,
        Chunk,
        ProcessingTask,
        Document,
    ]:
        await db.execute(delete(model).where(model.knowledge_base_id == kb_id))
    await db.execute(delete(KnowledgeBase).where(KnowledgeBase.id == kb_id))
