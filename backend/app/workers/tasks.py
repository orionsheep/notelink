from __future__ import annotations

import asyncio

from app.db.session import SessionLocal, engine
from app.services.document_service import process_document_batch_pipeline, process_document_pipeline
from app.workers.celery_app import celery_app


@celery_app.task(name="notelink.process_document")
def process_document_task(document_id: str, task_id: str) -> None:
    async def runner() -> None:
        await engine.dispose()
        try:
            async with SessionLocal() as db:
                await process_document_pipeline(db, document_id, task_id)
        finally:
            await engine.dispose()

    asyncio.run(runner())


@celery_app.task(name="notelink.process_document_batch")
def process_document_batch_task(pairs: list[tuple[str, str]]) -> None:
    async def runner() -> None:
        await engine.dispose()
        try:
            document_ids = [document_id for document_id, _ in pairs]
            task_ids = [task_id for _, task_id in pairs]
            async with SessionLocal() as db:
                await process_document_batch_pipeline(db, document_ids, task_ids)
        finally:
            await engine.dispose()

    asyncio.run(runner())
