from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import csrf_protect, current_user, owned_kb
from app.core.errors import ApiError, ok
from app.core.security import new_id, now_utc
from app.db.models import Chunk, Document, ProcessingTask, User, WikiLink, WikiPage
from app.db.session import get_db
from app.schemas import WikiCompileIn
from app.services.knowledge_builder import _source_preview_chunk_ids, rebuild_kb_assets
from app.services.semantic_wiki_service import (
    display_folder_name,
    display_type,
    is_source_like_name,
    is_source_like_page,
    semantic_lint_payload,
)
from app.services.wiki_service import kb_root

router = APIRouter(tags=["wiki"])


@router.post("/kb/{kb_id}/wiki/compile", dependencies=[Depends(csrf_protect)])
async def compile_wiki(
    kb_id: str,
    payload: WikiCompileIn,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await owned_kb(kb_id, user, db)
    chunk_count = int(await db.scalar(select(func.count()).select_from(Chunk).where(Chunk.knowledge_base_id == kb_id)) or 0)
    if chunk_count == 0:
        processing_count = int(
            await db.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.knowledge_base_id == kb_id)
                .where(Document.status.not_in(["ready", "failed", "deleted"]))
            )
            or 0
        )
        if processing_count:
            raise ApiError("DOCUMENTS_NOT_PARSED", "资料还没有解析出 chunks，请等文件处理完成后再编译 Wiki", 409)
        raise ApiError("NO_PARSED_CHUNKS", "还没有可编译的资料，请先上传并解析文件", 409)
    now = now_utc()
    task = ProcessingTask(
        id=new_id("task"),
        knowledge_base_id=kb_id,
        user_id=user.id,
        task_type="wiki_compile",
        status="running",
        progress=50,
        message=f"正在执行 {payload.mode} Wiki 编译",
        created_at=now,
        updated_at=now,
        started_at=now,
    )
    db.add(task)
    await rebuild_kb_assets(db, kb_id, task.id)
    task.status = "succeeded"
    task.progress = 100
    task.message = "Wiki 编译完成"
    task.finished_at = now_utc()
    await db.commit()
    return ok({"task_id": task.id, "status": task.status})


@router.get("/kb/{kb_id}/wiki")
async def wiki_index(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    result = await db.execute(
        select(WikiPage)
        .where(WikiPage.knowledge_base_id == kb_id, WikiPage.page_type != "source")
        .order_by(WikiPage.title)
    )
    pages = [page for page in result.scalars().all() if not is_source_like_page(page)]
    summaries = [page_summary(page) for page in pages]
    return ok({"root_path": str(kb_root(kb_id)), "pages": summaries, "tree": wiki_tree(summaries)})


@router.get("/wiki/pages/{page_id}")
async def wiki_page(page_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    page = await db.get(WikiPage, page_id)
    if not page:
        raise ApiError("NOT_FOUND", "Wiki 页面不存在", 404)
    await owned_kb(page.knowledge_base_id, user, db)
    return ok(await page_payload(db, page))


async def page_payload(db: AsyncSession, page: WikiPage) -> dict:
    incoming = (await db.execute(select(WikiLink).where(WikiLink.target_page_id == page.id))).scalars().all()
    outgoing = (await db.execute(select(WikiLink).where(WikiLink.source_page_id == page.id))).scalars().all()
    sources = []
    for chunk_id in page.source_chunk_ids or []:
        chunk = await db.get(Chunk, chunk_id)
        if chunk:
            doc = await db.get(Document, chunk.document_id)
            sources.append(
                {
                    "chunk_id": chunk.id,
                    "document_id": chunk.document_id,
                    "filename": doc.original_filename if doc else None,
                    "page_start": chunk.page_start,
                    "snippet": chunk.text[:360],
                }
            )
    return {
        "id": page.id,
        "concept_id": page.concept_id,
        "title": page.title,
        "slug": page.slug,
        "page_type": page.page_type,
        "display_type": display_type(page.page_type),
        "page_role": "query" if page.page_type == "query" else "vkey",
        "relative_path": page.relative_path,
        "markdown": page.markdown,
        "frontmatter": page.frontmatter_json or {},
        "source_document_ids": (page.frontmatter_json or {}).get("source_document_ids") or [],
        "incoming_links": [link_summary(link) for link in incoming],
        "outgoing_links": [link_summary(link) for link in outgoing],
        "sources": sources,
    }


@router.post("/kb/{kb_id}/wiki/lint", dependencies=[Depends(csrf_protect)])
async def wiki_lint(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    return ok(await lint_payload(db, kb_id))


async def lint_payload(db: AsyncSession, kb_id: str) -> dict:
    pages = (
        await db.execute(select(WikiPage).where(WikiPage.knowledge_base_id == kb_id, WikiPage.page_type != "source"))
    ).scalars().all()
    pages = [page for page in pages if not is_source_like_page(page)]
    links = (await db.execute(select(WikiLink).where(WikiLink.knowledge_base_id == kb_id))).scalars().all()
    chunks = (await db.execute(select(Chunk).where(Chunk.knowledge_base_id == kb_id))).scalars().all()
    documents = (await db.execute(select(Document).where(Document.knowledge_base_id == kb_id))).scalars().all()
    slugs = {page.slug for page in pages}
    broken = [
        link.id
        for link in links
        if not is_source_like_name(link.target_slug) and (link.target_slug not in slugs or link.is_broken)
    ]
    orphan = [page.id for page in pages if page.in_link_count == 0 or page.out_link_count == 0]
    no_sources = [page.id for page in pages if page.page_type != "query" and not page.source_chunk_ids]
    chunk_by_id = {chunk.id: chunk for chunk in chunks}
    source_covered_chunks = {
        chunk_id
        for ids in _source_preview_chunk_ids(kb_id, chunk_by_id).values()
        for chunk_id in ids
        if chunk_id in chunk_by_id
    }
    doc_chunks: dict[str, set[str]] = {}
    for chunk in chunks:
        doc_chunks.setdefault(chunk.document_id, set()).add(chunk.id)
    orphan_documents = [
        doc.id
        for doc in documents
        if doc_chunks.get(doc.id) and not doc_chunks[doc.id].issubset(source_covered_chunks)
    ]
    chunks_without_source = [chunk.id for chunk in chunks if chunk.id not in source_covered_chunks]
    duplicate_slugs = len(pages) - len(slugs)
    semantic = await semantic_lint_payload(db, kb_id)
    return {
        "broken_links": len(broken),
        "broken_link_ids": broken,
        "orphan_pages": len(orphan),
        "orphan_page_ids": orphan,
        "pages_without_sources": len(no_sources),
        "pages_without_source_ids": no_sources,
        "orphan_documents": len(orphan_documents),
        "orphan_document_ids": orphan_documents,
        "chunks_without_source_page": len(chunks_without_source),
        "chunk_ids_without_source_page": chunks_without_source,
        "duplicate_slugs": duplicate_slugs,
        "semantic": semantic,
    }


def page_summary(page: WikiPage) -> dict:
    frontmatter = page.frontmatter_json or {}
    return {
        "id": page.id,
        "concept_id": page.concept_id,
        "title": page.title,
        "slug": page.slug,
        "page_type": page.page_type,
        "display_type": display_type(page.page_type),
        "page_role": "query" if page.page_type == "query" else "vkey",
        "relative_path": page.relative_path,
        "in_link_count": page.in_link_count,
        "out_link_count": page.out_link_count,
        "lint_status": page.lint_status,
        "source_chunk_ids": page.source_chunk_ids,
        "source_document_ids": frontmatter.get("source_document_ids") or [],
    }


def wiki_tree(pages: list[dict]) -> list[dict]:
    root: dict = {"type": "folder", "name": "Vkey", "path": "", "children": []}
    folder_index: dict[str, dict] = {"": root}
    for page in sorted(pages, key=lambda item: (item.get("relative_path") or "", item.get("title") or "")):
        relative_path = str(page.get("relative_path") or page.get("slug") or "")
        if not relative_path:
            continue
        parts = [part for part in relative_path.split("/") if part]
        parent_path = ""
        parent = root
        for part in parts[:-1]:
            path = f"{parent_path}/{part}" if parent_path else part
            folder = folder_index.get(path)
            if not folder:
                folder = {"type": "folder", "name": part, "display_name": display_folder_name(part), "path": path, "children": []}
                parent["children"].append(folder)
                folder_index[path] = folder
            parent = folder
            parent_path = path
        parent["children"].append(
            {
                "type": "page",
                "id": page["id"],
                "name": page.get("title") or parts[-1].removesuffix(".md"),
                "display_name": page.get("title") or parts[-1].removesuffix(".md"),
                "path": relative_path,
                "page": page,
            }
        )
    _sort_tree(root["children"])
    return root["children"]


def _sort_tree(nodes: list[dict]) -> None:
    nodes.sort(key=lambda node: (0 if node.get("type") == "folder" else 1, str(node.get("name") or "").lower()))
    for node in nodes:
        if node.get("type") == "folder":
            _sort_tree(node.get("children") or [])


def link_summary(link: WikiLink) -> dict:
    return {
        "id": link.id,
        "source_page_id": link.source_page_id,
        "target_page_id": link.target_page_id,
        "target_slug": link.target_slug,
        "anchor_text": link.anchor_text,
        "link_type": link.link_type,
        "wikilink": link.wikilink,
        "markdown_link": link.markdown_link,
        "source_chunk_ids": link.source_chunk_ids,
        "confidence": link.confidence,
        "is_broken": link.is_broken,
    }
