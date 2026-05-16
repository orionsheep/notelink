from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.security import new_id
from app.db.models import Document, ProcessingTask
from app.db.session import SessionLocal, engine
from app.services.document_service import process_document_batch_pipeline
from sqlalchemy import select

logger = logging.getLogger(__name__)


def start_local_document_batch(pairs: list[tuple[str, str]]) -> str:
    """Start a development-only subprocess that processes a whole upload batch."""

    settings = get_settings()
    batch_id = new_id("local_batch")
    batch_dir = Path(settings.project_root) / "data" / "task-batches"
    batch_dir.mkdir(parents=True, exist_ok=True)
    payload_path = batch_dir / f"{batch_id}.json"
    log_path = batch_dir / f"{batch_id}.log"
    payload_path.write_text(
        json.dumps(
            {
                "batch_id": batch_id,
                "documents": [{"document_id": document_id, "task_id": task_id} for document_id, task_id in pairs],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    backend_dir = Path(settings.project_root) / "backend"
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{backend_dir}{os.pathsep}{env.get('PYTHONPATH', '')}".rstrip(os.pathsep)
    log_file = log_path.open("ab")
    try:
        subprocess.Popen(
            [sys.executable, "-m", "app.workers.local_batch", str(payload_path)],
            cwd=str(backend_dir),
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except Exception:
        log_file.close()
        raise
    log_file.close()
    return batch_id


async def recover_stale_celery_document_tasks() -> str | None:
    """Move development tasks that were queued for Celery back to local processing.

    Older local runs may have enqueued document tasks into Redis while no Celery
    worker was active. In development we prefer the local subprocess runner, so
    rescue those tasks on API startup instead of leaving files stuck as
    uploaded forever.
    """

    settings = get_settings()
    if not settings.local_background_processing_enabled:
        return None
    async with SessionLocal() as db:
        rows = (
            await db.execute(
                select(Document, ProcessingTask)
                .join(ProcessingTask, ProcessingTask.document_id == Document.id)
                .where(ProcessingTask.task_type == "document_pipeline")
                .where(ProcessingTask.status == "queued")
                .where(ProcessingTask.celery_task_id.is_not(None))
                .where(~ProcessingTask.celery_task_id.like("local:%"))
                .where(Document.status.in_(["uploaded", "parsing", "ocr_processing", "parsed", "embedding", "embedded"]))
                .order_by(Document.created_at)
            )
        ).all()
        pairs = [(doc.id, task.id) for doc, task in rows]
        if not pairs:
            return None
        batch_id = start_local_document_batch(pairs)
        for _, task in rows:
            task.celery_task_id = f"local:{batch_id}"
            task.status = "queued"
            task.progress = 0
            task.message = "已从 Celery 队列恢复到本地后台解析"
        await db.commit()
        return batch_id


async def run_payload(payload_path: Path) -> None:
    payload: dict[str, Any] = json.loads(payload_path.read_text(encoding="utf-8"))
    pairs = [
        (str(item["document_id"]), str(item["task_id"]))
        for item in payload.get("documents", [])
        if item.get("document_id") and item.get("task_id")
    ]
    await engine.dispose()
    try:
        async with SessionLocal() as db:
            await process_document_batch_pipeline(
                db,
                [document_id for document_id, _ in pairs],
                [task_id for _, task_id in pairs],
            )
    finally:
        await engine.dispose()


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m app.workers.local_batch /path/to/batch.json")
    payload_path = Path(sys.argv[1])
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logger.info("Starting local NoteLink document batch: %s", payload_path)
    asyncio.run(run_payload(payload_path))
    logger.info("Finished local NoteLink document batch: %s", payload_path)


if __name__ == "__main__":
    main()
