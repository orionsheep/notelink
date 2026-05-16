from __future__ import annotations

import re

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import csrf_protect, current_user, owned_kb
from app.core.errors import ApiError, ok
from app.core.security import new_id, now_utc
from app.db.models import AgentRun, Chunk, Document, ProcessingTask, QaLog, User, WikiPage
from app.db.session import SessionLocal, get_db
from app.model_gateway.openai_compatible import OpenAICompatibleGateway
from app.model_gateway.router import ModelRouter
from app.schemas import QaIn
from app.services.embedding_service import search_chunks
from app.services.wiki_service import safe_write_wiki_file, slugify

router = APIRouter(tags=["qa"])


@router.post("/kb/{kb_id}/qa", dependencies=[Depends(csrf_protect)])
async def ask_qa(
    kb_id: str,
    payload: QaIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await owned_kb(kb_id, user, db)
    question = payload.question.strip()
    if not question:
        raise ApiError("VALIDATION_ERROR", "问题不能为空")
    now = now_utc()
    task = ProcessingTask(
        id=new_id("task"),
        knowledge_base_id=kb_id,
        user_id=user.id,
        task_type="qa_answer",
        status="queued",
        progress=0,
        message="等待资料问答处理",
        created_at=now,
        updated_at=now,
    )
    run = AgentRun(
        id=new_id("arun"),
        knowledge_base_id=kb_id,
        user_id=user.id,
        task_id=task.id,
        agent_name="NoteLink QA",
        model_role="qa_answer",
        status="queued",
        input_json={"question": question, "top_k": payload.top_k},
        created_at=now,
    )
    db.add_all([task, run])
    await db.commit()
    background_tasks.add_task(_run_qa_task, task.id)
    return ok({"task_id": task.id, "status": task.status, "progress": task.progress})


@router.get("/kb/{kb_id}/qa/runs")
async def qa_runs(
    kb_id: str,
    limit: int = 20,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await owned_kb(kb_id, user, db)
    rows = (
        await db.execute(
            select(ProcessingTask)
            .where(
                ProcessingTask.knowledge_base_id == kb_id,
                ProcessingTask.user_id == user.id,
                ProcessingTask.task_type == "qa_answer",
            )
            .order_by(ProcessingTask.created_at.desc())
            .limit(min(max(limit, 1), 100))
        )
    ).scalars().all()
    return ok([await _qa_run_payload(db, task) for task in rows])


@router.get("/kb/{kb_id}/qa")
async def qa_history(
    kb_id: str,
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await owned_kb(kb_id, user, db)
    result = await db.execute(
        select(QaLog)
        .where(QaLog.knowledge_base_id == kb_id)
        .order_by(QaLog.created_at.desc())
        .offset((max(page, 1) - 1) * page_size)
        .limit(min(max(page_size, 1), 100))
    )
    return ok([await _qa_result_from_log(db, item) for item in result.scalars().all()])


async def _run_qa_task(task_id: str) -> None:
    async with SessionLocal() as db:
        task = await db.get(ProcessingTask, task_id)
        if not task:
            return
        run = (
            await db.execute(select(AgentRun).where(AgentRun.task_id == task_id).order_by(AgentRun.created_at.desc()))
        ).scalar_one_or_none()
        question = str((run.input_json or {}).get("question") or "")
        top_k = int((run.input_json or {}).get("top_k") or 6)
        started = now_utc()
        task.status = "running"
        task.progress = 15
        task.message = "读取 Vkey 索引并检索 raw chunks"
        task.started_at = started
        task.updated_at = started
        if run:
            run.status = "running"
            run.started_at = started
        await db.commit()
        try:
            result = await answer_question(db, task.knowledge_base_id, question, top_k)
            task.progress = 80
            task.message = "写入 queries/ 问答页面"
            task.updated_at = now_utc()
            await db.flush()
            qa = QaLog(
                id=new_id("qa"),
                knowledge_base_id=task.knowledge_base_id,
                question=question,
                answer=result["answer"],
                cited_chunk_ids=[item["chunk_id"] for item in result["citations"]],
                retrieved_chunk_ids=[item["chunk_id"] for item in result["retrieved_chunks"]],
                insufficient=result["insufficient"],
                model_name=result["model_name"],
                latency_ms=result.get("latency_ms"),
                created_at=now_utc(),
            )
            db.add(qa)
            await db.flush()
            for item in result.get("tool_trace", []):
                if item.get("tool") == "write_query_page":
                    item["status"] = "ok"
            await _write_query_page(db, task.knowledge_base_id, qa, result)
            result["id"] = qa.id
            result["created_at"] = qa.created_at.isoformat()
            finished = now_utc()
            task.status = "succeeded"
            task.progress = 100
            task.message = "问答完成"
            task.error_message = None
            task.idempotency_key = qa.id
            task.finished_at = finished
            task.updated_at = finished
            if run:
                run.status = "succeeded"
                run.output_json = result
                run.model_profile = result.get("model_name")
                run.latency_ms = result.get("latency_ms")
                run.finished_at = finished
            await db.commit()
        except Exception as exc:  # pragma: no cover - defensive task bookkeeping
            await db.rollback()
            failed = now_utc()
            task = await db.get(ProcessingTask, task_id)
            if task:
                task.status = "failed"
                task.progress = 100
                task.message = "问答失败"
                task.error_message = str(exc)
                task.finished_at = failed
                task.updated_at = failed
            run = (
                await db.execute(select(AgentRun).where(AgentRun.task_id == task_id).order_by(AgentRun.created_at.desc()))
            ).scalar_one_or_none()
            if run:
                run.status = "failed"
                run.error_message = str(exc)
                run.finished_at = failed
            await db.commit()


async def _qa_run_payload(db: AsyncSession, task: ProcessingTask) -> dict:
    run = (
        await db.execute(select(AgentRun).where(AgentRun.task_id == task.id).order_by(AgentRun.created_at.desc()))
    ).scalar_one_or_none()
    result = run.output_json if run and isinstance(run.output_json, dict) else None
    if result:
        result = await _normalize_qa_result_references(db, task.knowledge_base_id, result)
    if not result and task.status == "succeeded" and task.idempotency_key:
        qa = await db.get(QaLog, task.idempotency_key)
        if qa:
            result = await _qa_result_from_log(db, qa)
    return {
        "id": task.id,
        "task_id": task.id,
        "status": task.status,
        "progress": task.progress,
        "message": task.message,
        "error_message": task.error_message,
        "question": (run.input_json or {}).get("question") if run else "",
        "qa_log_id": task.idempotency_key,
        "result": result,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "started_at": task.started_at.isoformat() if task.started_at else None,
        "finished_at": task.finished_at.isoformat() if task.finished_at else None,
    }


async def _normalize_qa_result_references(db: AsyncSession, kb_id: str, result: dict) -> dict:
    refs = result.get("wiki_references")
    if not isinstance(refs, list) or not refs:
        return result
    page_ids = [item.get("page_id") for item in refs if isinstance(item, dict) and item.get("page_id")]
    if not page_ids:
        return {
            **result,
            "wiki_references": [
                {**item, "excerpt": _plain_excerpt(str(item.get("excerpt") or ""))}
                for item in refs
                if isinstance(item, dict)
            ],
        }
    pages = (
        await db.execute(
            select(WikiPage).where(
                WikiPage.knowledge_base_id == kb_id,
                WikiPage.id.in_(page_ids),
                WikiPage.page_type.not_in(["source", "query"]),
            )
        )
    ).scalars().all()
    by_id = {page.id: _wiki_reference_payload(page) for page in pages}
    cleaned = []
    for item in refs:
        if not isinstance(item, dict):
            continue
        cleaned.append(by_id.get(item.get("page_id")) or {**item, "excerpt": _plain_excerpt(str(item.get("excerpt") or ""))})
    return {**result, "wiki_references": cleaned}


async def _qa_result_from_log(db: AsyncSession, qa: QaLog) -> dict:
    citations = []
    for chunk_id in qa.cited_chunk_ids or []:
        chunk = await db.get(Chunk, chunk_id)
        if not chunk:
            continue
        doc = await db.get(Document, chunk.document_id)
        citations.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "filename": doc.original_filename if doc else chunk.document_id,
                "page_start": chunk.page_start,
                "page_end": chunk.page_end,
                "time_start": chunk.time_start,
                "time_end": chunk.time_end,
                "section_path": chunk.section_path,
                "snippet": chunk.text[:420],
                "score": None,
            }
        )
    query_page = await _query_page_for_qa(db, qa.knowledge_base_id, qa.id)
    frontmatter = query_page.frontmatter_json if query_page else {}
    related_slugs = frontmatter.get("related_vkeys") or []
    related_pages = []
    if related_slugs:
        related_pages = (
            await db.execute(
                select(WikiPage).where(
                    WikiPage.knowledge_base_id == qa.knowledge_base_id,
                    WikiPage.slug.in_(related_slugs),
                    WikiPage.page_type.not_in(["source", "query"]),
                )
            )
        ).scalars().all()
    return {
        "id": qa.id,
        "question": qa.question,
        "answer": qa.answer,
        "insufficient": qa.insufficient,
        "citations": citations,
        "retrieved_chunks": citations,
        "wiki_references": [_wiki_reference_payload(page) for page in related_pages],
        "tool_trace": frontmatter.get("tool_trace") or [],
        "model_name": qa.model_name,
        "latency_ms": qa.latency_ms,
        "created_at": qa.created_at.isoformat(),
    }


async def _query_page_for_qa(db: AsyncSession, kb_id: str, qa_id: str) -> WikiPage | None:
    pages = (
        await db.execute(
            select(WikiPage).where(
                WikiPage.knowledge_base_id == kb_id,
                WikiPage.page_type == "query",
            )
        )
    ).scalars().all()
    return next((page for page in pages if (page.frontmatter_json or {}).get("id") == f"query-{qa_id}"), None)


async def answer_question(db: AsyncSession, kb_id: str, question: str, top_k: int) -> dict:
    tool_trace: list[dict] = [{"tool": "read_index", "status": "ok", "scope": "vkey"}]
    outside_needles = ["诊断疾病", "治疗", "预测股票", "投资建议", "能买吗"]
    if any(needle in question for needle in outside_needles):
        return {
            "question": question,
            "answer": "资料中没有足够信息判断。NoteLink 只做资料整理、学习参考和引用溯源，不构成医疗、法律或金融等专业建议。",
            "insufficient": True,
            "citations": [],
            "retrieved_chunks": [],
            "wiki_references": [],
            "tool_trace": tool_trace,
            "model_name": "notelink-grounded-template",
        }
    seed_wiki_pages = await _search_vkey_pages(db, kb_id, question, limit=5)
    tool_trace.append({"tool": "search_vkeys", "status": "ok", "count": len(seed_wiki_pages)})
    retrieved = await search_chunks(db, kb_id, question, top_k)
    tool_trace.append({"tool": "search_raw_chunks", "status": "ok", "count": len(retrieved)})
    if not retrieved:
        return {
            "question": question,
            "answer": "资料中没有足够信息判断。",
            "insufficient": True,
            "citations": [],
            "retrieved_chunks": [],
            "wiki_references": [],
            "tool_trace": tool_trace,
            "model_name": "notelink-grounded-template",
        }
    chunks: list[Chunk] = [item["chunk"] for item in retrieved]
    router = ModelRouter()
    rerank_profile = router.select_rerank_profile()
    if len(chunks) > 1:
        rerank = await OpenAICompatibleGateway().rerank(rerank_profile, question, [chunk.text for chunk in chunks])
        order = [item.get("index", 0) for item in rerank.get("results", [])]
        if order:
            chunks = [chunks[index] for index in order if index < len(chunks)]
    citations = []
    for chunk in chunks[: min(4, len(chunks))]:
        doc = await db.get(Document, chunk.document_id)
        citations.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "filename": doc.original_filename if doc else chunk.document_id,
                "page_start": chunk.page_start,
                "page_end": chunk.page_end,
                "time_start": chunk.time_start,
                "time_end": chunk.time_end,
                "section_path": chunk.section_path,
                "snippet": chunk.text[:420],
                "score": next((item["score"] for item in retrieved if item["chunk"].id == chunk.id), None),
            }
        )
    wiki_pages = await _related_wiki_pages(db, kb_id, question, [item["chunk_id"] for item in citations], seed_wiki_pages)
    tool_trace.append({"tool": "read_vkeys", "status": "ok", "count": len(wiki_pages)})
    qa_profile = router.select_for_role("qa_answer", sticky_key=kb_id)
    gateway = OpenAICompatibleGateway()
    if qa_profile.mock:
        chat = {"text": _compose_answer(question, citations), "latency_ms": 0}
    else:
        chat = await gateway.chat(qa_profile, _grounded_prompt(question, citations, wiki_pages))
    answer = str(chat.get("text") or "").strip() or _compose_answer(question, citations)
    return {
        "question": question,
        "answer": answer,
        "insufficient": False,
        "citations": citations,
        "retrieved_chunks": citations,
        "wiki_references": [_wiki_reference_payload(page) for page in wiki_pages],
        "tool_trace": [*tool_trace, {"tool": "write_query_page", "status": "pending"}],
        "model_name": f"{qa_profile.model}+rerank:{rerank_profile.model}",
        "latency_ms": chat.get("latency_ms"),
    }


async def _search_vkey_pages(db: AsyncSession, kb_id: str, question: str, limit: int = 5) -> list[WikiPage]:
    pages = (
        await db.execute(
            select(WikiPage).where(
                WikiPage.knowledge_base_id == kb_id,
                WikiPage.page_type.not_in(["source", "query"]),
            )
        )
    ).scalars().all()
    terms = [term.lower() for term in re.split(r"\s+", question) if term.strip()]
    scored: list[tuple[int, WikiPage]] = []
    for page in pages:
        lowered = f"{page.title}\n{page.markdown[:1800]}".lower()
        score = sum(3 for term in terms if term and term in lowered)
        if question.lower() in lowered:
            score += 10
        if score:
            scored.append((score, page))
    scored.sort(key=lambda item: (-item[0], item[1].title))
    return [page for _, page in scored[:limit]]


async def _related_wiki_pages(
    db: AsyncSession,
    kb_id: str,
    question: str,
    cited_chunk_ids: list[str],
    seed_pages: list[WikiPage],
) -> list[WikiPage]:
    pages = (
        await db.execute(
            select(WikiPage).where(
                WikiPage.knowledge_base_id == kb_id,
                WikiPage.page_type.not_in(["source", "query"]),
            )
        )
    ).scalars().all()
    cited = set(cited_chunk_ids)
    terms = [term.lower() for term in question.split() if term.strip()]
    scored: list[tuple[int, WikiPage]] = []
    for page in pages:
        source_ids = set(page.source_chunk_ids or [])
        score = 0
        if source_ids & cited:
            score += 100 + len(source_ids & cited)
        lowered = f"{page.title}\n{page.markdown[:1200]}".lower()
        score += sum(3 for term in terms if term and term in lowered)
        if score:
            scored.append((score, page))
    scored.sort(key=lambda item: item[0], reverse=True)
    merged: list[WikiPage] = []
    seen: set[str] = set()
    for page in [*seed_pages, *[page for _, page in scored]]:
        if page.id not in seen:
            seen.add(page.id)
            merged.append(page)
        if len(merged) >= 5:
            break
    return merged


async def _write_query_page(db: AsyncSession, kb_id: str, qa: QaLog, result: dict) -> None:
    chunk_ids = [item["chunk_id"] for item in result.get("citations", [])]
    wiki_refs = result.get("wiki_references", [])
    slug = f"qa-{slugify(qa.question)[:48]}-{qa.id[-8:]}"
    relative_path = f"queries/{slug}.md"
    frontmatter = "\n".join(
        [
            "---",
            f"id: query-{qa.id}",
            f"title: {qa.question!r}",
            f"slug: {slug}",
            "type: query",
            f"knowledge_base_id: {kb_id}",
            f"source_chunk_ids: {chunk_ids}",
            f"related_vkeys: {[item.get('slug') for item in wiki_refs]}",
            f"insufficient: {str(result.get('insufficient', False)).lower()}",
            "confidence: medium",
            "confidence_score: 0.7",
            "contested: false",
            "---",
            "",
        ]
    )
    citations = "\n".join(
        f"- `{item['chunk_id']}` · {item.get('filename') or item.get('document_id')}"
        for item in result.get("citations", [])
    )
    vkey_links = "\n".join(f"- [[{item['title']}]]" for item in wiki_refs)
    tool_trace = "\n".join(
        f"- `{item.get('tool')}` · {item.get('status')}"
        for item in result.get("tool_trace", [])
    )
    markdown = (
        frontmatter
        + f"# {qa.question}\n\n"
        + "## 回答\n\n"
        + f"{result.get('answer') or qa.answer}\n\n"
        + "## 相关 Vkey\n\n"
        + f"{vkey_links or '- 暂无关联 Vkey'}\n\n"
        + "## 引用来源\n\n"
        + f"{citations or '- 资料不足'}\n\n"
        + "## 工具轨迹\n\n"
        + f"{tool_trace or '- 未记录'}\n"
    )
    safe_write_wiki_file(kb_id, relative_path, markdown)
    page = WikiPage(
        id=f"wiki_{slug.replace('-', '_')}_{kb_id[-8:]}",
        knowledge_base_id=kb_id,
        concept_id=None,
        title=qa.question,
        slug=slug,
        page_type="query",
        relative_path=relative_path,
        markdown=markdown,
        frontmatter_json={
            "id": f"query-{qa.id}",
            "title": qa.question,
            "slug": slug,
            "type": "query",
            "knowledge_base_id": kb_id,
            "source_chunk_ids": chunk_ids,
            "related_vkeys": [item.get("slug") for item in wiki_refs],
            "insufficient": result.get("insufficient", False),
            "tool_trace": result.get("tool_trace", []),
        },
        aliases=[],
        source_chunk_ids=chunk_ids,
        confidence=0.7,
        confidence_level="medium",
        contested=False,
        contradictions=[],
        lint_status="ok" if chunk_ids or result.get("insufficient") else "needs_sources",
        created_at=qa.created_at,
        updated_at=qa.created_at,
    )
    db.add(page)


def _grounded_prompt(question: str, citations: list[dict], wiki_pages: list[WikiPage]) -> str:
    evidence = "\n\n".join(
        f"[{index}] chunk_id={item['chunk_id']} file={item['filename']} page={item.get('page_start') or ''}\n{item['snippet']}"
        for index, item in enumerate(citations, start=1)
    )
    wiki_context = "\n\n".join(
        f"[W{index}] page={page.title} type={page.page_type} chunks={','.join(page.source_chunk_ids or [])}\n{page.markdown[:700]}"
        for index, page in enumerate(wiki_pages, start=1)
    )
    return f"""
你是 NoteLink 的资料问答助手。只能根据“证据片段”回答用户问题。

规则：
- 如果证据不足，直接回答“资料中没有足够信息判断。”，不要编造。
- 回答必须是清晰的 Markdown，不要输出纯大段文本。
- 回答结构固定为：
  ## 结论
  用 1-2 段给出直接答案，关键判断后带 [1] 这样的引用。
  ## 核心依据
  用 3-6 条 bullet 解释证据，不要照抄 OCR 原文。
  ## 相关 Vkey
  用简短 bullet 列出最相关的 Wiki 页面及其作用。
  ## 不确定性
  说明资料不足、需要补证或不能判断的地方。
- 如适合对比，可以使用 Markdown 表格。
- 不要在答案正文里展开 chunk_id、hash、raw path；这些交给下方引用区展示。
- 重要结论后用 [1]、[2] 这样的编号引用证据片段。
- 可以使用“相关 Wiki 页面”理解上下文，但结论仍必须由证据片段支撑。
- 不提供医疗、法律、金融等专业决策建议。

用户问题：
{question}

相关 Wiki 页面：
{wiki_context or "无"}

证据片段：
{evidence}
""".strip()


def _compose_answer(question: str, citations: list[dict]) -> str:
    evidence_refs = ", ".join(f"[{i}]" for i, _ in enumerate(citations[:3], start=1)) or "下方引用"
    if "RAG" in question and "知识图谱" in question:
        return (
            "## 结论\n\n"
            f"RAG 负责从当前知识库召回证据片段并生成带引用的回答；知识图谱负责把 Vkey、概念和关系边组织成可浏览、可点击、可溯源的网络 {evidence_refs}。\n\n"
            "## 核心依据\n\n"
            "- RAG 更偏向“问答时找证据”，用于避免答案脱离原始资料。\n"
            "- 知识图谱更偏向“看结构”，用于理解概念之间的连接。\n"
            "- 两者结合后，用户既能问问题，也能回到 Vkey 和 raw chunk 检查来源。\n\n"
            "## 相关 Vkey\n\n"
            "- 资料问答：承载基于证据的回答流程。\n"
            "- 知识图谱：承载概念节点和关系浏览。\n\n"
            "## 不确定性\n\n"
            "- 需要结合下方引用片段确认每条结论对应的原始来源。"
        )
    if "引用" in question:
        return (
            "## 结论\n\n"
            f"引用溯源用于把回答、概念和关系重新连接到原始 chunk，避免 AI 输出无法验证的结论 {evidence_refs}。\n\n"
            "## 核心依据\n\n"
            "- 回答中的关键判断需要能回到具体来源。\n"
            "- Vkey 提供结构化上下文，raw chunk 提供证据支撑。\n"
            "- 当证据不足时，系统应明确说明不足，而不是补全想象。\n\n"
            "## 相关 Vkey\n\n"
            "- 引用溯源：解释证据如何支撑知识页和问答。\n\n"
            "## 不确定性\n\n"
            "- 具体可靠性仍取决于 OCR/ASR 质量和来源覆盖度。"
        )
    return (
        "## 结论\n\n"
        f"根据已上传资料，当前问题可以从下方引用片段中找到部分支持 {evidence_refs}。\n\n"
        "## 核心依据\n\n"
        "- 相关信息来自当前知识库已经解析的 raw chunks。\n"
        "- 回答应优先使用 Vkey 组织上下文，再回到原始片段确认。\n"
        "- 关键结论需要结合下方引用来源复核。\n\n"
        "## 相关 Vkey\n\n"
        "- 见下方“相关 Vkey”区域。\n\n"
        "## 不确定性\n\n"
        "- 如果引用片段覆盖不足，结论只能作为资料内推断，不能当作外部事实。"
    )


def _strip_frontmatter(markdown: str) -> str:
    if not markdown.startswith("---"):
        return markdown
    end = markdown.find("\n---", 3)
    if end == -1:
        return markdown
    return markdown[end + 4 :].lstrip()


def _plain_excerpt(markdown: str, limit: int = 140) -> str:
    text = _strip_frontmatter(markdown)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    text = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", lambda m: m.group(2) or m.group(1), text)
    text = re.sub(r"[*_`>#|-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit].rstrip() + ("…" if len(text) > limit else "")


def _wiki_reference_payload(page: WikiPage) -> dict:
    return {
        "page_id": page.id,
        "title": page.title,
        "slug": page.slug,
        "excerpt": _plain_excerpt(page.markdown),
    }
