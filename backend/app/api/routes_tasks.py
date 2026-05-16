from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, owned_kb
from app.core.errors import ApiError, ok
from app.db.models import AgentRun, ProcessingTask, User
from app.db.session import get_db

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{task_id}")
async def get_task(task_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ProcessingTask).where(ProcessingTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise ApiError("NOT_FOUND", "任务不存在", 404)
    await owned_kb(task.knowledge_base_id, user, db)
    payload = {
        "id": task.id,
        "task_type": task.task_type,
        "status": task.status,
        "progress": task.progress,
        "message": task.message,
        "error_message": task.error_message,
        "document_id": task.document_id,
    }
    if task.task_type == "qa_answer":
        run = (
            await db.execute(select(AgentRun).where(AgentRun.task_id == task.id).order_by(AgentRun.created_at.desc()))
        ).scalar_one_or_none()
        payload["question"] = (run.input_json or {}).get("question") if run else ""
        payload["result"] = run.output_json if run else None
    return ok(payload)
