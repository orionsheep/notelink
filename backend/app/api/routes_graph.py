from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import csrf_protect, current_user, owned_kb
from app.core.errors import ApiError, ok
from app.core.security import new_id, now_utc
from app.db.models import (
    Chunk,
    Concept,
    ConceptSource,
    Document,
    GraphLayout,
    GraphLayoutNode,
    ProcessingTask,
    Relation,
    User,
    WikiPage,
)
from app.db.session import get_db
from app.services.knowledge_builder import rebuild_kb_assets
from app.services.semantic_wiki_service import is_source_like_name, is_source_like_page

router = APIRouter(tags=["graph"])


@router.post("/kb/{kb_id}/graph/build", dependencies=[Depends(csrf_protect)])
async def build_graph(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    now = now_utc()
    task = ProcessingTask(
        id=new_id("task"),
        knowledge_base_id=kb_id,
        user_id=user.id,
        task_type="graph_build",
        status="running",
        progress=50,
        message="正在重建图谱",
        created_at=now,
        updated_at=now,
        started_at=now,
    )
    db.add(task)
    await rebuild_kb_assets(db, kb_id, task.id)
    task.status = "succeeded"
    task.progress = 100
    task.message = "图谱已更新"
    task.finished_at = now_utc()
    await db.commit()
    return ok({"task_id": task.id, "status": task.status})


@router.get("/kb/{kb_id}/graph")
async def get_graph(
    kb_id: str,
    mode: str = "global",
    q: str | None = None,
    center_node_id: str | None = None,
    center_wiki_page_id: str | None = None,
    depth: int = 2,
    limit_nodes: int = 500,
    limit_edges: int = 2000,
    min_confidence: float = 0.45,
    min_degree: int = 0,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await owned_kb(kb_id, user, db)
    return ok(
        await graph_payload(
            db,
            kb_id,
            mode,
            q,
            center_node_id,
            depth,
            limit_nodes,
            limit_edges,
            min_confidence,
            min_degree,
            center_wiki_page_id=center_wiki_page_id,
        )
    )


async def graph_payload(
    db: AsyncSession,
    kb_id: str,
    mode: str = "global",
    q: str | None = None,
    center_node_id: str | None = None,
    depth: int = 2,
    limit_nodes: int = 500,
    limit_edges: int = 2000,
    min_confidence: float = 0.45,
    min_degree: int = 0,
    center_wiki_page_id: str | None = None,
) -> dict:
    depth = max(1, min(int(depth), 4))
    concepts = (
        await db.execute(
            select(Concept).where(
                Concept.knowledge_base_id == kb_id,
                Concept.type.not_in(["source", "query"]),
            )
        )
    ).scalars().all()
    concepts = [concept for concept in concepts if not is_source_like_name(concept.display_name) and not is_source_like_name(concept.canonical_name)]
    concept_map = {concept.id: concept for concept in concepts}
    empty_reason: str | None = None
    if not center_node_id and center_wiki_page_id:
        page = await db.get(WikiPage, center_wiki_page_id)
        if not page or page.knowledge_base_id != kb_id:
            empty_reason = "center_page_not_found"
        elif page.page_type in {"source", "query"} or is_source_like_page(page):
            empty_reason = "center_page_not_graphable"
        elif not page.concept_id:
            empty_reason = "center_page_missing_concept"
        else:
            center_node_id = page.concept_id
    if center_node_id and center_node_id not in concept_map:
        alias = next((concept.id for concept in concepts if concept.id.startswith(center_node_id + "_") or concept.id.startswith(center_node_id)), None)
        if alias:
            center_node_id = alias
        else:
            empty_reason = empty_reason or "center_concept_filtered_or_missing"
    if q:
        q_lower = q.lower()
        focused = next((concept.id for concept in concepts if q_lower in concept.display_name.lower() or any(q_lower in a.lower() for a in concept.aliases or [])), None)
    else:
        focused = center_node_id
    relations = (
        await db.execute(
            select(Relation)
            .where(Relation.knowledge_base_id == kb_id, Relation.confidence >= min_confidence)
            .order_by(Relation.confidence.desc())
        )
    ).scalars().all()
    if mode == "local" and focused:
        node_limit = max(1, min(limit_nodes, len(concepts)))
        allowed = {focused}
        local_distance = {focused: 0}
        frontier = {focused}
        for hop in range(1, max(depth, 1) + 1):
            if len(allowed) >= node_limit or not frontier:
                break
            candidates: dict[str, float] = {}
            for rel in relations:
                if rel.source_concept_id in frontier and rel.target_concept_id not in allowed:
                    target = concept_map.get(rel.target_concept_id)
                    if target:
                        candidates[rel.target_concept_id] = max(
                            candidates.get(rel.target_concept_id, 0),
                            _local_neighbor_score(target, rel, hop),
                        )
                if rel.target_concept_id in frontier and rel.source_concept_id not in allowed:
                    source = concept_map.get(rel.source_concept_id)
                    if source:
                        candidates[rel.source_concept_id] = max(
                            candidates.get(rel.source_concept_id, 0),
                            _local_neighbor_score(source, rel, hop),
                        )
            remaining = node_limit - len(allowed)
            ranked = sorted(
                candidates,
                key=lambda concept_id: (
                    -candidates[concept_id],
                    concept_map[concept_id].display_name,
                ),
            )
            frontier = set(ranked[:remaining])
            allowed.update(frontier)
            for concept_id in frontier:
                local_distance[concept_id] = hop
        concepts = [concept for concept in concepts if concept.id in allowed]
        relations = [rel for rel in relations if rel.source_concept_id in allowed and rel.target_concept_id in allowed]
        relations = sorted(
            relations,
            key=lambda rel: _local_relation_sort_key(rel, focused, local_distance),
        )
        limit_edges = min(limit_edges, max(32, len(concepts) * 2))
    elif focused:
        neighbor_ids = {focused}
        for rel in relations:
            if rel.source_concept_id == focused or rel.target_concept_id == focused:
                neighbor_ids.add(rel.source_concept_id)
                neighbor_ids.add(rel.target_concept_id)
        top_ids = {concept.id for concept in sorted(concepts, key=lambda c: c.weight, reverse=True)[:limit_nodes]}
        top_ids.update(neighbor_ids)
        concepts = [concept for concept in concepts if concept.id in top_ids]
    else:
        concepts = [concept for concept in concepts if concept.degree >= min_degree]
        concepts = sorted(concepts, key=lambda c: c.weight, reverse=True)[:limit_nodes]
    node_ids = {concept.id for concept in concepts}
    relations = [rel for rel in relations if rel.source_concept_id in node_ids and rel.target_concept_id in node_ids][:limit_edges]
    layout = (
        await db.execute(
            select(GraphLayout)
            .where(GraphLayout.knowledge_base_id == kb_id)
            .order_by(GraphLayout.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    positions = {}
    if layout:
        rows = (await db.execute(select(GraphLayoutNode).where(GraphLayoutNode.layout_id == layout.id))).scalars().all()
        positions = {row.node_id: row for row in rows}
    pages = (
        await db.execute(
            select(WikiPage).where(
                WikiPage.knowledge_base_id == kb_id,
                WikiPage.page_type.not_in(["source", "query"]),
            )
        )
    ).scalars().all()
    pages = [page for page in pages if not is_source_like_page(page)]
    page_by_concept = {page.concept_id: page for page in pages}
    nodes = []
    for concept in concepts:
        pos = positions.get(concept.id)
        page = page_by_concept.get(concept.id)
        nodes.append(
            {
                "id": concept.id,
                "wiki_page_id": page.id if page else None,
                "label": concept.display_name,
                "type": concept.type,
                "summary": concept.summary,
                "frequency": concept.frequency,
                "degree": concept.degree,
                "weight": concept.weight,
                "x": pos.x if pos else 0,
                "y": pos.y if pos else 0,
                "pinned": bool(pos.pinned) if pos else False,
                "cluster_id": pos.cluster_id if pos else f"cluster_{concept.type}",
                "label_priority": concept.weight,
            }
        )
    edges = [
        {
            "id": rel.id,
            "wiki_link_id": rel.wiki_link_id,
            "source": rel.source_concept_id,
            "target": rel.target_concept_id,
            "type": rel.relation_type,
            "label": relation_label(rel.relation_type),
            "confidence": rel.confidence,
            "weight": rel.weight,
        }
        for rel in relations
    ]
    return {
        "layout": {
            "layout_id": layout.id if layout else None,
            "algorithm": layout.algorithm if layout else "forceatlas2",
            "version": layout.version if layout else 1,
            "scope": mode,
        },
        "focused_node_id": focused,
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "is_sampled": len(concept_map) > len(nodes),
            "query": q,
            "depth": depth if mode == "local" and focused else None,
            "center_wiki_page_id": center_wiki_page_id,
            "empty_reason": empty_reason if not nodes else None,
        },
    }


def _local_neighbor_score(concept: Concept, rel: Relation, hop: int) -> float:
    score = rel.confidence * 2 + concept.weight + concept.degree * 0.01
    if hop == 1:
        score += 1.0
    if concept.type in {"topic", "concept", "method", "term", "tool"}:
        score += 0.35
    if concept.type == "source" and hop >= 2:
        score -= 0.75
    return score


def _local_relation_sort_key(rel: Relation, focused: str, local_distance: dict[str, int]) -> tuple:
    touches_focus = rel.source_concept_id == focused or rel.target_concept_id == focused
    source_distance = local_distance.get(rel.source_concept_id, 99)
    target_distance = local_distance.get(rel.target_concept_id, 99)
    return (
        0 if touches_focus else 1,
        min(source_distance, target_distance),
        max(source_distance, target_distance),
        -rel.confidence,
        rel.relation_type,
        rel.id,
    )


@router.get("/concepts/{concept_id}")
async def concept_detail(concept_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    concept = await db.get(Concept, concept_id)
    if not concept:
        raise ApiError("NOT_FOUND", "概念不存在", 404)
    await owned_kb(concept.knowledge_base_id, user, db)
    return ok(await concept_payload(db, concept))


async def concept_payload(db: AsyncSession, concept: Concept) -> dict:
    source_rows = await db.execute(
        select(Chunk, Document)
        .join(ConceptSource, ConceptSource.chunk_id == Chunk.id)
        .join(Document, Document.id == Chunk.document_id)
        .where(ConceptSource.concept_id == concept.id)
        .limit(10)
    )
    neighbors_rows = await db.execute(
        select(Relation).where(
            Relation.knowledge_base_id == concept.knowledge_base_id,
            or_(Relation.source_concept_id == concept.id, Relation.target_concept_id == concept.id),
        )
    )
    neighbor_items = []
    for rel in neighbors_rows.scalars().all():
        other_id = rel.target_concept_id if rel.source_concept_id == concept.id else rel.source_concept_id
        other = await db.get(Concept, other_id)
        if other:
            neighbor_items.append({"concept_id": other.id, "display_name": other.display_name, "relation_type": rel.relation_type})
    return {
        "id": concept.id,
        "display_name": concept.display_name,
        "type": concept.type,
        "summary": concept.summary,
        "frequency": concept.frequency,
        "aliases": concept.aliases or [],
        "sources": [
            {
                "chunk_id": chunk.id,
                "document_id": doc.id,
                "filename": doc.original_filename,
                "page_start": chunk.page_start,
                "section_path": chunk.section_path,
                "snippet": chunk.text[:360],
            }
            for chunk, doc in source_rows.all()
        ],
        "neighbors": neighbor_items,
    }


@router.get("/relations/{relation_id}")
async def relation_detail(relation_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rel = await db.get(Relation, relation_id)
    if not rel:
        raise ApiError("NOT_FOUND", "关系不存在", 404)
    await owned_kb(rel.knowledge_base_id, user, db)
    source = await db.get(Concept, rel.source_concept_id)
    target = await db.get(Concept, rel.target_concept_id)
    chunk = await db.get(Chunk, rel.evidence_chunk_id)
    doc = await db.get(Document, chunk.document_id) if chunk else None
    return ok(
        {
            "id": rel.id,
            "source": {"id": source.id, "display_name": source.display_name} if source else None,
            "target": {"id": target.id, "display_name": target.display_name} if target else None,
            "relation_type": rel.relation_type,
            "description": rel.description,
            "confidence": rel.confidence,
            "evidence": {
                "chunk_id": chunk.id,
                "filename": doc.original_filename if doc else None,
                "snippet": chunk.text[:400],
                "page_start": chunk.page_start,
            }
            if chunk
            else None,
        }
    )


def relation_label(relation_type: str) -> str:
    return {
        "contains": "包含",
        "defines": "定义",
        "prerequisite": "前置",
        "causes": "因果",
        "contrasts": "对比",
        "applies_to": "应用于",
        "synonym": "同义",
        "example_of": "例证",
        "part_of": "组成",
        "step_of": "步骤",
        "evaluates": "评价",
        "related_to": "相关",
    }.get(relation_type, relation_type)
