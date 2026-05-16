from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import csrf_protect, current_user, owned_kb
from app.core.errors import ok
from app.core.security import new_id, now_utc
from app.db.models import CleanupJob, KnowledgeBase, User
from app.db.session import get_db
from app.schemas import KnowledgeBaseIn, KnowledgeBasePatch
from app.services.metrics_service import kb_out, kb_stats
from app.services.wiki_service import initialize_wiki_directory

router = APIRouter(prefix="/kb", tags=["knowledge-bases"])


@router.get("")
async def list_kbs(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.user_id == user.id).order_by(KnowledgeBase.updated_at.desc())
    )
    items = [await kb_out(db, kb) for kb in result.scalars().all()]
    return ok([item.model_dump(mode="json") for item in items])


@router.post("", dependencies=[Depends(csrf_protect)])
async def create_kb(
    payload: KnowledgeBaseIn,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    now = now_utc()
    kb = KnowledgeBase(
        id=new_id("kb"),
        user_id=user.id,
        title=payload.title,
        description=payload.description,
        tags=payload.tags,
        color=payload.color,
        created_at=now,
        updated_at=now,
    )
    db.add(kb)
    await db.commit()
    initialize_wiki_directory(kb.id, kb.title)
    return ok((await kb_out(db, kb)).model_dump(mode="json"))


@router.get("/{kb_id}")
async def get_kb(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    kb = await owned_kb(kb_id, user, db)
    return ok((await kb_out(db, kb)).model_dump(mode="json"))


@router.patch("/{kb_id}", dependencies=[Depends(csrf_protect)])
async def update_kb(
    kb_id: str,
    payload: KnowledgeBasePatch,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    kb = await owned_kb(kb_id, user, db)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(kb, key, value)
    kb.updated_at = now_utc()
    await db.commit()
    return ok((await kb_out(db, kb)).model_dump(mode="json"))


@router.delete("/{kb_id}", dependencies=[Depends(csrf_protect)])
async def delete_kb(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    from app.services.delete_service import delete_knowledge_base

    kb = await owned_kb(kb_id, user, db)
    cleanup = CleanupJob(
        id=new_id("cleanup"),
        user_id=user.id,
        knowledge_base_id=kb.id,
        job_type="delete_kb_files",
        target_paths_json=[f"data/kbs/{kb.id}"],
        status="pending",
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    db.add(cleanup)
    await delete_knowledge_base(db, kb.id)
    await db.commit()
    return ok({"deleted": True, "cleanup_job_id": cleanup.id})


@router.get("/{kb_id}/metrics")
async def metrics(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    return ok((await kb_stats(db, kb_id)).model_dump(mode="json"))

