from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import new_id, now_utc
from app.db.models import Chunk, Document, ProcessingTask, User
from app.services.document_parser import AUDIO_EXTS, SUPPORTED_EXTS, parse_file, source_type_for_ext
from app.services.embedding_service import embed_chunks
from app.services.knowledge_builder import rebuild_kb_assets
from app.storage.file_storage import sha256_bytes, store_upload


def validate_upload(filename: str, content: bytes) -> tuple[str, str]:
    settings = get_settings()
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise ApiError("UNSUPPORTED_FILE_TYPE", "当前仅支持 PDF、DOC、DOCX、MD、TXT、PNG、JPG、WEBP、MP3、M4A、WAV、AAC")
    if not content:
        raise ApiError("VALIDATION_ERROR", "空文件不能上传")
    limit_mb = settings.max_audio_size_mb if ext in AUDIO_EXTS else settings.max_file_size_mb
    if len(content) > limit_mb * 1024 * 1024:
        raise ApiError("FILE_TOO_LARGE", f"文件不能超过 {limit_mb}MB")
    return ext, source_type_for_ext(ext)


async def create_document_record(
    db: AsyncSession,
    kb_id: str,
    user: User,
    filename: str,
    content: bytes,
    mime_type: str | None,
) -> tuple[Document, ProcessingTask]:
    settings = get_settings()
    doc_count = int(await db.scalar(select(func.count()).select_from(Document).where(Document.knowledge_base_id == kb_id)) or 0)
    if doc_count >= settings.max_documents_per_kb:
        raise ApiError("VALIDATION_ERROR", f"单个知识库最多上传 {settings.max_documents_per_kb} 个文档")
    ext, source_type = validate_upload(filename, content)
    storage_path = store_upload(kb_id, filename, content, source_type)
    now = now_utc()
    doc = Document(
        id=new_id("doc"),
        knowledge_base_id=kb_id,
        filename=storage_path.name,
        original_filename=filename,
        file_ext=ext,
        mime_type=mime_type,
        source_type=source_type,
        size_bytes=len(content),
        storage_path=str(storage_path),
        status="uploaded",
        error_message=None,
        chunk_count=0,
        concept_count=0,
        relation_count=0,
        content_hash=sha256_bytes(content),
        source_sha256=sha256_bytes(content),
        ingested_at=now,
        created_at=now,
        updated_at=now,
    )
    task = ProcessingTask(
        id=new_id("task"),
        knowledge_base_id=kb_id,
        user_id=user.id,
        document_id=doc.id,
        task_type="document_pipeline",
        status="queued",
        progress=0,
        message="等待解析",
        created_at=now,
        updated_at=now,
    )
    db.add_all([doc, task])
    await db.flush()
    return doc, task


async def process_document_pipeline(db: AsyncSession, document_id: str, task_id: str | None = None) -> None:
    await process_document_batch_pipeline(
        db,
        [document_id],
        [task_id] if task_id else None,
        continue_on_error=False,
    )


async def process_document_batch_pipeline(
    db: AsyncSession,
    document_ids: Sequence[str],
    task_ids: Sequence[str | None] | None = None,
    *,
    continue_on_error: bool = True,
) -> None:
    if not document_ids:
        return
    task_ids = task_ids or [None] * len(document_ids)
    if len(task_ids) != len(document_ids):
        raise ValueError("task_ids must match document_ids")

    succeeded: list[tuple[str, str | None, str]] = []
    for document_id, task_id in zip(document_ids, task_ids, strict=True):
        doc = await db.get(Document, document_id)
        if not doc:
            if continue_on_error:
                continue
            raise ApiError("NOT_FOUND", "文档不存在", 404)
        task = await db.get(ProcessingTask, task_id) if task_id else None
        kb_id = doc.knowledge_base_id
        resolved_task_id = task.id if task else None
        try:
            await _parse_and_embed_document(db, doc, task)
            await db.commit()
            succeeded.append((document_id, resolved_task_id, kb_id))
        except ApiError as exc:
            await _fail(db, doc, task, exc.message)
            if not continue_on_error:
                raise
        except Exception as exc:
            await _fail(db, doc, task, _format_processing_error(exc))
            if not continue_on_error:
                raise

    by_kb: dict[str, list[tuple[str, str | None]]] = {}
    for doc_id, task_id, kb_id in succeeded:
        by_kb.setdefault(kb_id, []).append((doc_id, task_id))

    for kb_id, item_ids in by_kb.items():
        try:
            items = await _load_status_items(db, item_ids)
            await _set_many_status(db, items, "extracting", 80, "正在抽取概念")
            await db.commit()
            items = await _load_status_items(db, item_ids)
            await _set_many_status(db, items, "wiki_compiling", 88, "正在同步 LLM Wiki 镜像")
            await db.commit()
            task_id = item_ids[0][1] if item_ids else None
            await rebuild_kb_assets(db, kb_id, task_id)
            items = await _load_status_items(db, item_ids)
            await _set_many_status(db, items, "link_building", 93, "正在构建 wiki links")
            items = await _load_status_items(db, item_ids)
            await _set_many_status(db, items, "graph_building", 97, "正在生成图谱布局")
            items = await _load_status_items(db, item_ids)
            await _set_many_status(db, items, "ready", 100, "处理完成", final=True)
            await db.commit()
        except ApiError as exc:
            items = await _load_status_items(db, item_ids)
            await _fail_many(db, items, exc.message)
            if not continue_on_error:
                raise
        except Exception as exc:
            items = await _load_status_items(db, item_ids)
            await _fail_many(db, items, _format_processing_error(exc))
            if not continue_on_error:
                raise


async def _parse_and_embed_document(
    db: AsyncSession,
    doc: Document,
    task: ProcessingTask | None,
) -> None:
    await _set_status(db, doc, task, "parsing", 10, "正在解析资料")
    await _clear_document_chunks(db, doc.id)
    status = (
        "ocr_processing"
        if doc.source_type in {"image_ocr", "pdf_ocr"}
        else "transcribing"
        if doc.source_type == "audio_transcript"
        else "parsing"
    )
    await _set_status(db, doc, task, status, 25, "正在文本化资料")
    chunks, metadata = await parse_file(Path(doc.storage_path), doc.file_ext)
    doc.page_count = metadata.get("page_count")
    await _set_status(db, doc, task, "parsed", 45, "文本解析完成")
    db_chunks: list[Chunk] = []
    now = now_utc()
    for candidate in chunks:
        chunk = Chunk(
            id=new_id("chk"),
            knowledge_base_id=doc.knowledge_base_id,
            document_id=doc.id,
            chunk_index=candidate.chunk_index,
            text=candidate.text,
            page_start=candidate.page_start,
            page_end=candidate.page_end,
            paragraph_start=candidate.paragraph_start,
            paragraph_end=candidate.paragraph_end,
            section_path=candidate.section_path,
            source_type=candidate.source_type,
            ocr_confidence=candidate.ocr_confidence,
            time_start=candidate.time_start,
            time_end=candidate.time_end,
            bbox=candidate.bbox,
            char_start=candidate.char_start,
            char_end=candidate.char_end,
            token_count=candidate.token_count,
            content_hash=candidate.content_hash,
            created_at=now,
        )
        db.add(chunk)
        db_chunks.append(chunk)
    doc.chunk_count = len(db_chunks)
    await db.flush()
    await _set_status(db, doc, task, "embedding", 60, "正在生成 4096 维 embedding")
    await embed_chunks(db, db_chunks)
    await _set_status(db, doc, task, "embedded", 72, "向量写入完成")


async def _set_many_status(
    db: AsyncSession,
    items: Sequence[tuple[Document, ProcessingTask | None]],
    status: str,
    progress: int,
    message: str,
    final: bool = False,
) -> None:
    for doc, task in items:
        await _set_status(db, doc, task, status, progress, message, final=final)


async def _load_status_items(
    db: AsyncSession,
    item_ids: Sequence[tuple[str, str | None]],
) -> list[tuple[Document, ProcessingTask | None]]:
    items: list[tuple[Document, ProcessingTask | None]] = []
    for doc_id, task_id in item_ids:
        doc = await db.get(Document, doc_id)
        if not doc:
            continue
        task = await db.get(ProcessingTask, task_id) if task_id else None
        items.append((doc, task))
    return items


async def _clear_document_chunks(db: AsyncSession, document_id: str) -> None:
    await db.execute(delete(Chunk).where(Chunk.document_id == document_id))


async def _set_status(
    db: AsyncSession,
    doc: Document,
    task: ProcessingTask | None,
    status: str,
    progress: int,
    message: str,
    final: bool = False,
) -> None:
    now = now_utc()
    doc.status = status
    doc.error_message = None
    doc.updated_at = now
    if task:
        task.status = "succeeded" if final else "running"
        task.progress = progress
        task.message = message
        task.error_message = None
        task.started_at = task.started_at or now
        task.finished_at = now if final else None
        task.updated_at = now
    await db.flush()


async def _fail(db: AsyncSession, doc: Document, task: ProcessingTask | None, message: str) -> None:
    doc_id = doc.id
    task_id = task.id if task else None
    await db.rollback()
    doc = await db.get(Document, doc_id) or doc
    if task_id:
        task = await db.get(ProcessingTask, task_id) or task
    now = now_utc()
    doc.status = "failed"
    doc.error_message = message
    doc.updated_at = now
    if task:
        task.status = "failed"
        task.error_message = message
        task.message = "处理失败"
        task.finished_at = now
        task.updated_at = now
    await db.commit()


async def _fail_many(
    db: AsyncSession,
    items: Sequence[tuple[Document, ProcessingTask | None]],
    message: str,
) -> None:
    ids = [(_identity(doc), _identity(task) if task else None) for doc, task in items]
    await db.rollback()
    now = now_utc()
    for doc_id, task_id in ids:
        if not doc_id:
            continue
        doc = await db.get(Document, doc_id)
        if not doc:
            continue
        doc.status = "failed"
        doc.error_message = message
        doc.updated_at = now
        if task_id:
            task = await db.get(ProcessingTask, task_id)
            if task:
                task.status = "failed"
                task.error_message = message
                task.message = "处理失败"
                task.finished_at = now
                task.updated_at = now
    await db.commit()


def _format_processing_error(exc: Exception) -> str:
    message = str(exc).strip()
    if message:
        return f"处理失败: {message}"
    return f"处理失败: {exc.__class__.__name__}"


def _identity(model) -> str | None:
    identity = sa_inspect(model).identity
    return str(identity[0]) if identity else None
