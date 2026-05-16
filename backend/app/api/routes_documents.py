from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from kombu.exceptions import KombuError, OperationalError
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import csrf_protect, current_user, owned_kb
from app.core.config import get_settings
from app.core.errors import ApiError, ok
from app.core.security import now_utc
from app.db.models import Chunk, Document, ProcessingTask, User, WikiPage
from app.db.session import get_db
from app.schemas import ChunkOut, DocumentOut
from app.services.delete_service import delete_document_artifacts
from app.services.document_service import create_document_record, process_document_batch_pipeline
from app.services.knowledge_builder import _raw_extract_relative_path, rebuild_kb_assets
from app.services.semantic_wiki_service import display_type, is_source_like_page
from app.services.wiki_service import kb_root
from app.workers.local_batch import start_local_document_batch
from app.workers.tasks import process_document_batch_task, process_document_task

router = APIRouter(tags=["documents"])


def doc_out(doc: Document, task_id: str | None = None) -> dict:
    return DocumentOut(
        id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        filename=doc.filename,
        original_filename=doc.original_filename,
        file_ext=doc.file_ext,
        source_type=doc.source_type,
        size_bytes=doc.size_bytes,
        duration_seconds=doc.duration_seconds,
        status=doc.status,
        error_message=doc.error_message,
        chunk_count=doc.chunk_count,
        concept_count=doc.concept_count,
        relation_count=doc.relation_count,
        created_at=doc.created_at,
        task_id=task_id,
    ).model_dump(mode="json")


@router.post("/kb/{kb_id}/documents", dependencies=[Depends(csrf_protect)])
async def upload_documents(
    kb_id: str,
    files: list[UploadFile] = File(...),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    await owned_kb(kb_id, user, db)
    if len(files) > settings.max_files_per_upload:
        raise ApiError("VALIDATION_ERROR", f"单次最多上传 {settings.max_files_per_upload} 个文件")
    existing_count = int(await db.scalar(select(func.count()).select_from(Document).where(Document.knowledge_base_id == kb_id)) or 0)
    if existing_count + len(files) > settings.max_documents_per_kb:
        remaining = max(settings.max_documents_per_kb - existing_count, 0)
        raise ApiError("VALIDATION_ERROR", f"这个知识库还可以上传 {remaining} 个文档")
    created: list[tuple[Document, ProcessingTask]] = []
    for upload in files:
        content = await upload.read()
        doc, task = await create_document_record(db, kb_id, user, upload.filename or "upload.bin", content, upload.content_type)
        created.append((doc, task))
    await db.commit()
    await dispatch_document_processing(db, created, settings)
    return ok({"documents": [doc_out(doc, task.id) for doc, task in created]})


@router.get("/kb/{kb_id}/documents")
async def list_documents(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    result = await db.execute(select(Document).where(Document.knowledge_base_id == kb_id).order_by(Document.created_at.desc()))
    return ok([doc_out(doc) for doc in result.scalars().all()])


@router.get("/documents/{document_id}")
async def get_document(document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    doc = await _owned_doc(db, document_id, user)
    return ok(doc_out(doc))


@router.get("/documents/{document_id}/chunks")
async def document_chunks(
    document_id: str,
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned_doc(db, document_id, user)
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    total_count = int(await db.scalar(select(func.count()).select_from(Chunk).where(Chunk.document_id == document_id)) or 0)
    result = await db.execute(
        select(Chunk)
        .where(Chunk.document_id == document_id)
        .order_by(Chunk.chunk_index)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [
        ChunkOut(
            id=chunk.id,
            chunk_index=chunk.chunk_index,
            text=chunk.text,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            paragraph_start=chunk.paragraph_start,
            paragraph_end=chunk.paragraph_end,
            section_path=chunk.section_path,
            source_type=chunk.source_type,
            ocr_confidence=chunk.ocr_confidence,
            time_start=chunk.time_start,
            time_end=chunk.time_end,
            bbox=chunk.bbox,
        ).model_dump(mode="json")
        for chunk in result.scalars().all()
    ]
    return ok({"items": items, "total": total_count})


@router.get("/documents/{document_id}/preview")
async def document_preview(
    document_id: str,
    chunk_limit: int = 12,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await _owned_doc(db, document_id, user)
    chunk_limit = min(max(chunk_limit, 1), 50)
    chunks = (
        await db.execute(select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.chunk_index).limit(chunk_limit))
    ).scalars().all()
    total_count = int(await db.scalar(select(func.count()).select_from(Chunk).where(Chunk.document_id == document_id)) or 0)
    all_chunk_ids = {
        chunk_id
        for (chunk_id,) in (await db.execute(select(Chunk.id).where(Chunk.document_id == document_id))).all()
    }
    pages = (
        await db.execute(
            select(WikiPage)
            .where(WikiPage.knowledge_base_id == doc.knowledge_base_id, WikiPage.page_type != "source")
            .order_by(WikiPage.title)
        )
    ).scalars().all()
    related = []
    for page in pages:
        if is_source_like_page(page):
            continue
        overlap = sorted(set(page.source_chunk_ids or []) & all_chunk_ids)
        if overlap:
            related.append((len(overlap), page))
    related.sort(key=lambda item: (-item[0], item[1].title))
    raw_rel = _raw_extract_relative_path(doc)
    raw_path = kb_root(doc.knowledge_base_id) / raw_rel
    raw_excerpt = raw_path.read_text(encoding="utf-8", errors="ignore")[:2400] if raw_path.exists() else ""
    return ok(
        {
            "document": doc_out(doc),
            "raw_extract_path": raw_rel,
            "raw_excerpt": raw_excerpt,
            "chunks": [
                ChunkOut(
                    id=chunk.id,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    paragraph_start=chunk.paragraph_start,
                    paragraph_end=chunk.paragraph_end,
                    section_path=chunk.section_path,
                    source_type=chunk.source_type,
                    ocr_confidence=chunk.ocr_confidence,
                    time_start=chunk.time_start,
                    time_end=chunk.time_end,
                    bbox=chunk.bbox,
                ).model_dump(mode="json")
                for chunk in chunks
            ],
            "chunk_total": total_count,
            "related_vkeys": [
                {
                    "id": page.id,
                    "title": page.title,
                    "slug": page.slug,
                    "page_type": page.page_type,
                    "display_type": display_type(page.page_type),
                    "relative_path": page.relative_path,
                    "overlap_chunk_count": count,
                    "source_chunk_ids": page.source_chunk_ids,
                }
                for count, page in related[:12]
            ],
        }
    )


@router.get("/chunks/{chunk_id}")
async def get_chunk(chunk_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    chunk = await db.get(Chunk, chunk_id)
    if not chunk:
        raise ApiError("NOT_FOUND", "Chunk 不存在", 404)
    doc = await _owned_doc(db, chunk.document_id, user)
    return ok(
        {
            "id": chunk.id,
            "document_id": doc.id,
            "filename": doc.original_filename,
            "text": chunk.text,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "section_path": chunk.section_path,
            "source_type": chunk.source_type,
        }
    )


@router.post("/documents/{document_id}/retry", dependencies=[Depends(csrf_protect)])
async def retry_document(document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    doc = await _owned_doc(db, document_id, user)
    now = now_utc()
    task = ProcessingTask(
        id=f"task_retry_{doc.id}_{int(now.timestamp())}",
        knowledge_base_id=doc.knowledge_base_id,
        user_id=user.id,
        document_id=doc.id,
        task_type="document_pipeline",
        status="queued",
        progress=0,
        message="等待重试",
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    doc.status = "uploaded"
    doc.error_message = None
    doc.updated_at = now
    await db.commit()
    settings = get_settings()
    await dispatch_document_processing(db, [(doc, task)], settings)
    return ok({"task_id": task.id, "status": task.status})


@router.delete("/documents/{document_id}", dependencies=[Depends(csrf_protect)])
async def delete_document(document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    doc = await _owned_doc(db, document_id, user)
    kb_id = doc.knowledge_base_id
    await delete_document_artifacts(db, doc.id)
    await rebuild_kb_assets(db, kb_id)
    await db.commit()
    return ok({"deleted": True})


async def _owned_doc(db: AsyncSession, document_id: str, user: User) -> Document:
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise ApiError("NOT_FOUND", "文档不存在", 404)
    await owned_kb(doc.knowledge_base_id, user, db)
    return doc


def should_process_inline(settings) -> bool:
    """Only allow inline processing for tests or fully mocked local smoke runs.

    Real OCR/ASR/model/Hermes work must run in Celery so upload and retry
    requests return quickly and the user can poll task status.
    """

    return bool(settings.inline_processing_enabled)


def should_process_local_background(settings) -> bool:
    return bool(settings.local_background_processing_enabled)


async def dispatch_document_processing(
    db: AsyncSession,
    created: list[tuple[Document, ProcessingTask]],
    settings,
) -> None:
    if not created:
        return
    if should_process_inline(settings):
        await process_document_batch_pipeline(
            db,
            [doc.id for doc, _ in created],
            [task.id for _, task in created],
            continue_on_error=len(created) > 1,
        )
        return
    if should_process_local_background(settings):
        await enqueue_local_document_batch(db, created)
        return
    await enqueue_document_batch_processing(db, created)


async def enqueue_document_processing(db: AsyncSession, doc: Document, task: ProcessingTask) -> None:
    await enqueue_document_batch_processing(db, [(doc, task)])


async def enqueue_document_batch_processing(db: AsyncSession, created: list[tuple[Document, ProcessingTask]]) -> None:
    try:
        ensure_task_queue_available()
        if len(created) == 1:
            doc, task = created[0]
            async_result = process_document_task.delay(doc.id, task.id)
        else:
            async_result = process_document_batch_task.delay([(doc.id, task.id) for doc, task in created])
    except (KombuError, OperationalError, OSError, RedisError) as exc:
        now = now_utc()
        for doc, task in created:
            task.status = "failed"
            task.message = "任务队列不可用"
            task.error_message = f"无法提交后台处理任务: {exc.__class__.__name__}"
            task.finished_at = now
            task.updated_at = now
            doc.status = "failed"
            doc.error_message = "任务队列不可用，请启动 Redis/Celery worker 后重试。"
            doc.updated_at = now
        await db.commit()
        raise ApiError("TASK_QUEUE_UNAVAILABLE", created[0][0].error_message, 503) from exc
    now = now_utc()
    for _, task in created:
        task.celery_task_id = async_result.id
        task.status = "queued"
        task.progress = 0
        task.message = "已进入后台处理队列"
        task.updated_at = now
    await db.commit()


async def enqueue_local_document_batch(db: AsyncSession, created: list[tuple[Document, ProcessingTask]]) -> None:
    try:
        batch_id = start_local_document_batch([(doc.id, task.id) for doc, task in created])
    except OSError as exc:
        now = now_utc()
        for doc, task in created:
            task.status = "failed"
            task.message = "本地后台解析不可用"
            task.error_message = f"无法启动本地后台解析: {exc.__class__.__name__}"
            task.finished_at = now
            task.updated_at = now
            doc.status = "failed"
            doc.error_message = "本地后台解析不可用，请检查 Python 环境后重试。"
            doc.updated_at = now
        await db.commit()
        raise ApiError("TASK_QUEUE_UNAVAILABLE", created[0][0].error_message, 503) from exc
    now = now_utc()
    for _, task in created:
        task.celery_task_id = f"local:{batch_id}"
        task.status = "queued"
        task.progress = 0
        task.message = "已进入本地后台解析队列"
        task.updated_at = now
    await db.commit()


def ensure_task_queue_available() -> None:
    settings = get_settings()
    client = Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
        retry_on_timeout=False,
    )
    try:
        client.ping()
    finally:
        client.close()
