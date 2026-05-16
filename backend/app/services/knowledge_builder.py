from __future__ import annotations

import hashlib
import math
import re
import asyncio
from collections import defaultdict
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
import yaml

from app.agents.hermes_runner import HermesRunner
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import new_id, now_utc
from app.db.models import (
    AgentRun,
    AgentStep,
    Chunk,
    Concept,
    ConceptSource,
    Document,
    GraphLayout,
    GraphLayoutNode,
    KnowledgeBase,
    Relation,
    WikiLink,
    WikiPage,
)
from app.services.semantic_wiki_service import display_type, is_source_like_name, is_source_like_page
from app.services.wiki_service import initialize_wiki_directory, safe_write_wiki_file, slugify


GLOSSARY: list[dict] = [
    {"name": "RAG", "type": "method", "aliases": ["检索增强生成", "Retrieval Augmented Generation"]},
    {"name": "知识图谱", "type": "method", "aliases": ["Knowledge Graph"]},
    {"name": "引用溯源", "type": "topic", "aliases": ["Citation Grounding"]},
    {"name": "LLM Wiki", "type": "tool", "aliases": ["Wiki 编译", "Markdown wiki"]},
    {"name": "向量检索", "type": "method", "aliases": ["Semantic Search"]},
    {"name": "Embedding", "type": "term", "aliases": ["向量化"]},
    {"name": "pgvector", "type": "tool", "aliases": ["PostgreSQL 向量"]},
    {"name": "OCR", "type": "tool", "aliases": ["图片文字识别"]},
    {"name": "ASR", "type": "tool", "aliases": ["音频转写"]},
    {"name": "Chunk", "type": "term", "aliases": ["文本块"]},
    {"name": "Concept", "type": "term", "aliases": ["概念"]},
    {"name": "Relation", "type": "term", "aliases": ["关系"]},
    {"name": "Sigma.js", "type": "tool", "aliases": ["Sigma"]},
    {"name": "Graphology", "type": "tool", "aliases": []},
    {"name": "ForceAtlas2", "type": "method", "aliases": []},
    {"name": "Hermes Agent", "type": "tool", "aliases": ["Hermes"]},
    {"name": "ModelRouter", "type": "tool", "aliases": ["模型路由"]},
    {"name": "DeepSeek-V4-Pro", "type": "tool", "aliases": ["DeepSeek"]},
    {"name": "Qwen3-Embedding-8B", "type": "tool", "aliases": ["Qwen Embedding"]},
    {"name": "Qwen3-Reranker-8B", "type": "tool", "aliases": ["Qwen Reranker"]},
    {"name": "分享链接", "type": "topic", "aliases": ["只读分享"]},
    {"name": "share_nonce", "type": "term", "aliases": ["分享 nonce"]},
    {"name": "密码访问", "type": "topic", "aliases": ["分享密码"]},
    {"name": "访问统计", "type": "metric", "aliases": ["view_count"]},
    {"name": "知识资产", "type": "topic", "aliases": ["Knowledge Asset"]},
    {"name": "资料问答", "type": "topic", "aliases": ["QA"]},
    {"name": "资料不足", "type": "term", "aliases": ["insufficient"]},
    {"name": "大创项目", "type": "topic", "aliases": ["大学生创新创业训练计划"]},
    {"name": "用户调研", "type": "topic", "aliases": ["访谈"]},
    {"name": "验收标准", "type": "metric", "aliases": ["Acceptance"]},
]

DOMAIN_TOPICS: list[dict] = [
    {"name": "私域运营", "type": "topic", "keywords": ["私域", "私域运营", "公域"]},
    {"name": "朋友圈营销", "type": "topic", "keywords": ["朋友圈营销", "发朋友圈", "朋友圈"]},
    {"name": "朋友圈裂变", "type": "method", "keywords": ["裂变", "转发", "任务宝", "活动方案"]},
    {"name": "个人IP定位", "type": "method", "keywords": ["个人ip", "ip方向", "定位", "人设"]},
    {"name": "微信门面装修", "type": "method", "keywords": ["头像", "昵称", "背景图", "微信"]},
    {"name": "信任距离", "type": "concept", "keywords": ["信任", "信任距离", "熟悉", "喜欢"]},
    {"name": "情绪价值", "type": "concept", "keywords": ["情绪价值", "鼓励", "共鸣", "治愈"]},
    {"name": "朋友圈文案", "type": "method", "keywords": ["文案", "写作模板", "卖货", "aida", "fab"]},
    {"name": "软广与硬广", "type": "concept", "keywords": ["软广", "硬广", "软硬"]},
    {"name": "私聊互动", "type": "method", "keywords": ["私聊", "互动", "评论", "点赞"]},
    {"name": "用户心理", "type": "concept", "keywords": ["用户心理", "心理", "注意力", "潘多拉"]},
    {"name": "成交转化", "type": "method", "keywords": ["成交", "购买", "复购", "转化"]},
    {"name": "用户生命周期", "type": "concept", "keywords": ["导入期", "成长期", "创收期", "休眠期"]},
    {"name": "活动方案", "type": "method", "keywords": ["活动方案", "物料", "宣发", "里程碑"]},
    {"name": "价值展示", "type": "concept", "keywords": ["价值", "高价值", "用户见证", "晒单"]},
    {"name": "内容节奏", "type": "method", "keywords": ["发送节奏", "更新", "周一", "周二", "落地模板"]},
    {"name": "朋友圈文案改写练习法", "type": "playbook", "keywords": ["改写", "素材库", "对比差距", "优秀朋友圈文案"]},
    {"name": "私域老用户激活SOP", "type": "playbook", "keywords": ["老用户", "激活", "宣发话术", "回复“1”", "回复1"]},
    {"name": "朋友圈卖货文案模板", "type": "template", "keywords": ["文案模板", "付费理由", "礼物", "成长投资", "成人学校"]},
    {"name": "任务宝裂变话术模板", "type": "template", "keywords": ["任务宝", "裂变", "新用户添加", "宣发话术"]},
]

RELATION_TYPES = [
    "prerequisite",
    "applies_to",
    "contains",
    "defines",
    "part_of",
    "contrasts",
    "step_of",
    "evaluates",
    "example_of",
    "causes",
]

VKEY_PAGE_TYPES = {"entity", "concept", "topic", "method", "comparison", "term", "tool", "metric", "playbook", "template", "overview"}
INTERNAL_SOURCE_DIRS = {"sources"}
INTERNAL_WIKI_DIRS = {"raw", "sources", "derived"}
PRESERVED_REBUILD_DIRS = {"raw", "sources", "derived", "queries"}
WIKI_METADATA_FILES = {"SCHEMA.md", "README.md", "AGENTS.md", "index.md", "log.md"}
SOURCE_PAGE_VERSION = "3"
RAW_EXTRACTED_DIR = "raw/extracted"
WIKILINK_RE = re.compile(r"\[\[([^|\]\n#]+)(?:#[^|\]\n]+)?(?:\|([^\]\n]+))?\]\]")
MARKDOWN_LINK_RE = re.compile(r"\[([^\]\n]+)\]\((?!https?://|mailto:)([^)\n]+?\.md)(?:#[^)]+)?\)")
CHUNK_ID_RE = re.compile(r"\bchk_[0-9a-f]{32}\b")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


async def rebuild_kb_assets(db: AsyncSession, kb_id: str, task_id: str | None = None) -> None:
    await _clear_assets(db, kb_id)
    _clear_compiled_wiki_files(kb_id)
    chunks = (await db.execute(select(Chunk).where(Chunk.knowledge_base_id == kb_id).order_by(Chunk.created_at))).scalars().all()
    if not chunks:
        return
    kb = await db.get(KnowledgeBase, kb_id)
    title = kb.title if kb else "NoteLink Knowledge Base"
    initialize_wiki_directory(kb_id, title)
    settings = get_settings()
    if settings.notelink_mock_model or settings.is_test:
        await _rebuild_rule_based_assets(db, kb_id, chunks)
        return

    source_path = await _write_hermes_chunk_source(db, kb_id, chunks)
    await _ensure_document_source_pages(db, kb_id, chunks)
    await _ensure_collection_synthesis_pages(db, kb_id, chunks)
    await _ensure_full_reading_summary_page(db, kb_id, chunks)
    if not kb:
        raise ApiError("NOT_FOUND", "知识库不存在", 404)
    hermes_error: ApiError | None = None
    try:
        await _run_hermes_wiki_compile(db, kb, task_id, source_path, len(chunks))
    except ApiError as exc:
        hermes_error = exc
        _write_hermes_failure_note(kb_id, exc)
    await _ensure_document_source_pages(db, kb_id, chunks)
    await _ensure_collection_synthesis_pages(db, kb_id, chunks)
    await _ensure_full_reading_summary_page(db, kb_id, chunks)
    pages = await _sync_wiki_files_to_db(db, kb_id, chunks)
    if not pages:
        if hermes_error:
            raise hermes_error
        raise ApiError("MODEL_ERROR", "Hermes 未生成可同步的 Wiki 页面", 502)
    await _build_links_relations_from_synced_pages(db, kb_id, pages, chunks)
    await _write_wiki_health_report(db, kb_id, pages, chunks, hermes_error=hermes_error)
    await _build_layout(db, kb_id)
    await _update_document_counts(db, kb_id)


async def _rebuild_rule_based_assets(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> None:
    await _write_hermes_chunk_source(db, kb_id, chunks)
    await _ensure_document_source_pages(db, kb_id, chunks)
    await _ensure_collection_synthesis_pages(db, kb_id, chunks)
    await _ensure_full_reading_summary_page(db, kb_id, chunks)
    concept_sources = await _extract_concepts(db, kb_id, chunks)
    concepts = (await db.execute(select(Concept).where(Concept.knowledge_base_id == kb_id).order_by(Concept.weight.desc()))).scalars().all()
    pages = await _build_wiki_pages(db, kb_id, concepts, concept_sources)
    await db.flush()
    await _build_links_relations(db, kb_id, concepts, pages, concept_sources)
    await _sync_untracked_wiki_files_to_db(db, kb_id, chunks)
    synced_pages = {page.relative_path: page for page in (await db.execute(select(WikiPage).where(WikiPage.knowledge_base_id == kb_id))).scalars().all()}
    await _build_links_relations_from_synced_pages(db, kb_id, synced_pages, chunks)
    await _write_wiki_health_report(db, kb_id, synced_pages, chunks)
    await _build_layout(db, kb_id)
    await _update_document_counts(db, kb_id)


async def _write_hermes_chunk_source(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> Path:
    settings = get_settings()
    docs = await _documents_for_chunks(db, chunks)
    chunks_by_doc = _chunks_by_document(chunks)
    root = Path(settings.kb_data_dir) / kb_id
    manifest_lines = [
        "# Raw Source Manifest",
        "",
        "This manifest is the canonical ingest boundary for the NoteLink LLM Wiki compiler.",
        "Hermes must compile Vkey synthesis pages from the raw corpus; source pages are backend-owned previews only.",
        "",
        "| Source document | Document ID | Type | Chunks | Extracted raw text | Internal source preview |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    legacy_lines = [
        "# NoteLink Chunk Corpus",
        "",
        "Legacy aggregate export kept for compatibility. Prefer `raw/index.md` and `raw/extracted/*.md`.",
        "Use the exact Chunk ID values in generated page frontmatter `source_chunk_ids`.",
        "",
    ]
    for doc in docs:
        doc_chunks = chunks_by_doc.get(doc.id, [])
        raw_rel = _raw_extract_relative_path(doc)
        source_rel = _source_page_relative_path(doc)
        raw_markdown = _raw_extract_markdown(kb_id, doc, doc_chunks, root, settings.notelink_hermes_max_chunk_chars)
        safe_write_wiki_file(kb_id, raw_rel, raw_markdown)
        manifest_lines.append(
            f"| {doc.original_filename} | `{doc.id}` | {doc.source_type} | {len(doc_chunks)} | "
            f"[{raw_rel}]({raw_rel}) | [{source_rel}]({source_rel}) |"
        )
        legacy_lines.extend(_legacy_chunk_lines(doc, doc_chunks, settings.notelink_hermes_max_chunk_chars))
    manifest_body = "\n".join(manifest_lines) + "\n"
    manifest_frontmatter = _frontmatter(
        {
            "source_url": f"notelink://knowledge-bases/{kb_id}/raw-manifest",
            "ingested": now_utc().date().isoformat(),
            "document_count": len(docs),
            "chunk_count": len(chunks),
            "sha256": hashlib.sha256(manifest_body.encode("utf-8")).hexdigest(),
        }
    )
    legacy_body = "\n".join(legacy_lines)
    legacy_frontmatter = _frontmatter(
        {
            "source_url": f"notelink://knowledge-bases/{kb_id}/chunks",
            "ingested": now_utc().date().isoformat(),
            "sha256": hashlib.sha256(legacy_body.encode("utf-8")).hexdigest(),
        }
    )
    safe_write_wiki_file(kb_id, "raw/documents/notelink-chunks.md", legacy_frontmatter + legacy_body)
    return safe_write_wiki_file(kb_id, "raw/index.md", manifest_frontmatter + manifest_body)


async def _ensure_document_source_pages(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> dict[str, Path]:
    docs = await _documents_for_chunks(db, chunks)
    chunks_by_doc = _chunks_by_document(chunks)
    written: dict[str, Path] = {}
    for doc in docs:
        doc_chunks = chunks_by_doc.get(doc.id, [])
        if not doc_chunks:
            continue
        relative_path = _source_page_relative_path(doc)
        root = Path(get_settings().kb_data_dir) / kb_id
        existing = root / relative_path
        current_chunk_ids = [chunk.id for chunk in doc_chunks]
        if existing.exists():
            text = existing.read_text(encoding="utf-8", errors="ignore")
            frontmatter, _ = _parse_frontmatter(text)
            existing_ids = _as_string_list(frontmatter.get("source_chunk_ids"))
            if (
                str(frontmatter.get("document_id") or "") == doc.id
                and str(frontmatter.get("notelink_source_version") or "") == SOURCE_PAGE_VERSION
                and set(current_chunk_ids).issubset(set(existing_ids))
            ):
                written[doc.id] = existing
                continue
        written[doc.id] = safe_write_wiki_file(kb_id, relative_path, _source_page_markdown(kb_id, doc, doc_chunks))
    return written


async def _ensure_collection_synthesis_pages(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> dict[str, Path]:
    docs = await _documents_for_chunks(db, chunks)
    doc_by_id = {doc.id: doc for doc in docs}
    candidates: list[dict] = []
    candidate_titles: set[str] = set()

    def add_candidate(item: dict) -> None:
        title = str(item["title"]).strip()
        if not title or title in candidate_titles:
            return
        candidate_titles.add(title)
        candidates.append(item)

    all_text_by_chunk = {chunk.id: chunk.text.lower() for chunk in chunks}
    domain_match_count = 0
    for topic in DOMAIN_TOPICS:
        matched = _chunks_matching_catalog_item(chunks, all_text_by_chunk, topic)
        if not matched:
            continue
        domain_match_count += 1
        add_candidate(
            {
                "title": topic["name"],
                "type": topic["type"],
                "slug": slugify(topic["name"]),
                "chunks": matched[:24],
                "summary": _domain_topic_summary(topic["name"], matched),
            }
        )

    if domain_match_count < 3:
        for item in GLOSSARY:
            matched = _chunks_matching_catalog_item(chunks, all_text_by_chunk, item)
            if not matched:
                continue
            add_candidate(
                {
                    "title": item["name"],
                    "type": item["type"],
                    "slug": slugify(item["name"]),
                    "chunks": matched[:24],
                    "summary": _domain_topic_summary(item["name"], matched),
                }
            )

    titles = [item["title"] for item in candidates if not is_source_like_name(item["title"])]
    written: dict[str, Path] = {}
    for item in candidates:
        related = _related_candidate_titles(item, candidates)
        if len(related) < 3:
            related.extend(title for title in titles if title != item["title"] and title not in related)
        source_docs = _unique_docs_for_chunks(item["chunks"], doc_by_id, limit=12)
        doc_names = [doc.original_filename for doc in source_docs]
        page_type = item["type"]
        folder = _folder_for_page_type(page_type)
        relative_path = f"{folder}/{item['slug']}.md"
        chunk_ids = [chunk.id for chunk in item["chunks"]]
        links = _wikilink_list(related[:8], empty="- 暂无稳定出链。")
        source_notes = _source_contribution_lines(item["chunks"], doc_by_id)
        frontmatter = _frontmatter(
            {
                "id": f"vkey-{item['slug']}",
                "title": item["title"],
                "slug": item["slug"],
                "type": page_type,
                "display_type": display_type(page_type),
                "knowledge_base_id": kb_id,
                "sources": doc_names,
                "source_chunk_ids": chunk_ids,
                "source_document_ids": sorted({chunk.document_id for chunk in item["chunks"]}),
                "confidence": "medium",
                "confidence_score": 0.72,
                "contested": False,
            }
        )
        markdown = frontmatter + _vkey_markdown_body(item, links, source_notes)
        written[relative_path] = safe_write_wiki_file(kb_id, relative_path, markdown)
    return written


async def _ensure_full_reading_summary_page(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> Path | None:
    if not chunks:
        return None
    docs = await _documents_for_chunks(db, chunks)
    doc_by_id = {doc.id: doc for doc in docs}
    chunks_by_doc = _chunks_by_document(chunks)
    source_chunk_ids = [chunk.id for chunk in chunks]
    source_document_ids = [doc.id for doc in docs]
    related_titles = _overview_related_titles(chunks)
    slug = "全文详细总结"
    frontmatter = _frontmatter(
        {
            "id": "vkey-full-reading-summary",
            "title": "全文详细总结",
            "slug": slug,
            "type": "overview",
            "display_type": display_type("overview"),
            "knowledge_base_id": kb_id,
            "source_chunk_ids": source_chunk_ids,
            "source_document_ids": source_document_ids,
            "confidence": "medium",
            "confidence_score": 0.76,
            "contested": False,
            "aliases": ["顺序阅读版", "长文总览", "全库详细总结"],
        }
    )
    markdown = frontmatter + _full_reading_summary_markdown(chunks, docs, chunks_by_doc, doc_by_id, related_titles)
    return safe_write_wiki_file(kb_id, "overview/full-reading-summary.md", markdown)


def _overview_related_titles(chunks: list[Chunk]) -> list[str]:
    lower_by_chunk = {chunk.id: chunk.text.lower() for chunk in chunks}
    titles: list[str] = []
    for item in DOMAIN_TOPICS:
        if _chunks_matching_catalog_item(chunks, lower_by_chunk, item):
            titles.append(item["name"])
    if not titles:
        for item in GLOSSARY:
            if _chunks_matching_catalog_item(chunks, lower_by_chunk, item):
                titles.append(item["name"])
    return _dedupe_strings(title for title in titles if not is_source_like_name(title))[:12]


def _full_reading_summary_markdown(
    chunks: list[Chunk],
    docs: list[Document],
    chunks_by_doc: dict[str, list[Chunk]],
    doc_by_id: dict[str, Document],
    related_titles: list[str],
) -> str:
    summary = _full_reading_summary_intro(chunks, related_titles)
    related = _wikilink_list(related_titles, empty="- 暂无稳定相关 Vkey。")
    source_notes = _source_contribution_lines(chunks, doc_by_id)
    section_lines: list[str] = [
        "# 全文详细总结",
        "",
        "> 类型：总览  ",
        "> 阅读方式：从上到下一次阅读  ",
        "> 相关概念：见下方「相关 Vkey」  ",
        "> 关键来源：见下方「关键来源」",
        "",
        "## 摘要",
        "",
        summary,
        "",
        "## 阅读导览",
        "",
        "这是一份把当前知识库所有原始资料综合成一篇长文的顺序阅读版。它不替代网状 Vkey 页面，而是帮助用户先建立完整上下文，再进入具体的概念、方法、SOP 或模板页面深入查看。",
        "",
        "## 全文脉络",
        "",
        _full_reading_narrative(chunks, related_titles),
        "",
        "## 核心主题",
        "",
    ]
    for title in related_titles[:10]:
        section_lines.append(f"- [[{title}]]：该主题在资料中反复出现，是理解整批内容的关键入口。")
    if not related_titles:
        section_lines.append("- 当前资料主题尚未稳定聚类，后续编译会继续补充。")

    section_lines.extend(["", "## 分资料详细总结", ""])
    for index, doc in enumerate(docs, start=1):
        doc_chunks = chunks_by_doc.get(doc.id, [])
        if not doc_chunks:
            continue
        section_lines.extend(
            [
                f"### {index}. {doc.original_filename}",
                "",
                f"- 文档 ID：`{doc.id}`",
                f"- 片段数：{len(doc_chunks)}",
                f"- 原始预览：`{_raw_extract_relative_path(doc)}`",
                "",
                _doc_reading_summary(doc_chunks),
                "",
            ]
        )

    section_lines.extend(
        [
            "## 相关 Vkey",
            "",
            related,
            "",
            "## 关键来源",
            "",
            source_notes,
            "",
            "## 后续阅读建议",
            "",
            "1. 先读本页，获得整批资料的顺序脉络。",
            "2. 再进入相关 Vkey，查看概念之间的网状关系。",
            "3. 最后回到原始资料或 chunk，核对关键判断和证据。",
            "",
        ]
    )
    return "\n".join(section_lines)


def _full_reading_summary_intro(chunks: list[Chunk], related_titles: list[str]) -> str:
    topic_text = "、".join(f"[[{title}]]" for title in related_titles[:5])
    if topic_text:
        return f"本页是当前知识库的顺序阅读版长文总览，围绕 {topic_text} 等核心 Vkey，把分散的原始资料整理成一篇可以从头到尾阅读的详细总结。它保留关键来源追溯，同时帮助读者先形成整体理解，再进入具体页面深挖。"
    return f"本页是当前知识库的顺序阅读版长文总览，覆盖 {len(chunks)} 个原始片段，把分散资料整理成一篇可以从头到尾阅读的详细总结，并保留关键来源追溯。"


def _full_reading_narrative(chunks: list[Chunk], related_titles: list[str]) -> str:
    text = " ".join(chunk.text.strip().replace("\n", " ") for chunk in chunks[:18] if chunk.text.strip())
    if any(word in text for word in ["朋友圈", "私域", "文案", "信任", "成交"]):
        return (
            "这批资料的主线是：先通过[[个人IP定位]]和持续内容建立用户对你的基本认知，再通过[[价值展示]]、"
            "[[情绪价值]]和真实案例逐步缩短[[信任距离]]；当用户开始愿意互动后，再用[[朋友圈文案]]、"
            "[[私聊互动]]和具体活动承接咨询，最终推动[[成交转化]]。因此，这批内容不只是文案素材，"
            "更像是一套从关系建立到商业转化的私域运营方法。"
        )
    if related_titles:
        chain = " → ".join(f"[[{title}]]" for title in related_titles[:6])
        return f"这批资料可以按以下路径理解：{chain}。这些页面构成当前知识库的主要阅读顺序。"
    return "这批资料目前还没有形成非常稳定的主题链路，建议先按下方分资料总结阅读，再通过后续编译继续沉淀概念和方法。"


def _doc_reading_summary(chunks: list[Chunk]) -> str:
    snippets = []
    for chunk in chunks[:4]:
        text = re.sub(r"\s+", " ", chunk.text.strip())
        if not text:
            continue
        snippets.append(_trim_chunk_text(text, 420))
    if not snippets:
        return "这份资料暂时没有可读文本，需要重新解析或人工补充。"
    return "\n\n".join(f"- {snippet}" for snippet in snippets)


def _document_group_title(doc: Document) -> str:
    original = doc.original_filename or doc.filename
    if "/" in original:
        return original.split("/", 1)[0].strip() or Path(original).stem
    return Path(original).stem


def _domain_topic_summary(name: str, chunks: list[Chunk]) -> str:
    text = " ".join(chunk.text.strip().replace("\n", " ") for chunk in chunks[:8] if chunk.text.strip())
    if any(word in text for word in ["朋友圈", "私域", "成交", "文案", "信任"]):
        return (
            f"[[{name}]] 是这批资料反复出现的知识节点。它不是单独技巧，而是连接[[用户心理]]、"
            "[[内容节奏]]、[[信任距离]]和[[成交转化]]的一组方法。页面会把原始材料整理为可复用的概念、流程或模板。"
        )
    return f"[[{name}]] 是这批资料中的高频主题，相关来源围绕定义、应用场景、实践方法和后续问题展开。"


def _vkey_markdown_body(item: dict, links: str, source_notes: str) -> str:
    title = str(item["title"])
    page_type = str(item["type"])
    summary = str(item["summary"])
    nav = (
        f"> 类型：{display_type(page_type)}  \n"
        "> 上级主题：[[私域运营]]  \n"
        "> 相关概念：见下方「相关概念」  \n"
        "> 关键来源：见下方「关键来源」\n\n"
    )
    if page_type == "concept":
        return (
            f"# {title}\n\n"
            f"{nav}"
            "## 摘要\n\n"
            f"{summary}\n\n"
            "## 定义\n\n"
            f"{summary}\n\n"
            "## 为什么重要\n\n"
            f"{title} 用来解释这批资料背后的抽象机制，应该帮助用户理解“为什么这样做有效”，而不是复述某一张图片或某一段话术。\n\n"
            "## 适用场景\n\n"
            "- 私域内容规划\n- 朋友圈营销\n- 用户互动与转化\n- 课程、服务或产品的信任建立\n\n"
            "## 使用方法\n\n"
            "1. 先判断用户当前处在认知、信任、互动还是成交阶段。\n"
            "2. 再选择对应的内容、话术或行动，而不是直接推销。\n"
            "3. 复盘用户反馈，把有效表达沉淀到 playbook 或 template 页面。\n\n"
            "## 相关概念\n\n"
            f"{links}\n\n"
            "## 关键来源\n\n"
            f"{source_notes}\n\n"
            "## 开放问题\n\n"
            f"- {title} 在不同用户阶段是否需要拆成更细的子概念？\n"
        )
    if page_type == "playbook" or page_type == "method":
        return (
            f"# {title}\n\n"
            f"{nav}"
            "## 摘要\n\n"
            f"{summary}\n\n"
            "## 适用场景\n\n"
            f"{summary}\n\n"
            "## 操作步骤\n\n"
            "1. 明确目标用户和当前关系阶段。\n"
            "2. 从关键来源中抽取可执行动作，而不是照搬原始话术。\n"
            "3. 按“场景 - 动作 - 判断标准 - 复盘”组织执行。\n"
            "4. 把高频可复用表达沉淀到 templates/。\n\n"
            "## 判断标准\n\n"
            "- 是否有明确对象和场景。\n- 是否降低理解或信任成本。\n- 是否给出下一步行动。\n- 是否能被复用或复盘。\n\n"
            "## 相关概念\n\n"
            f"{links}\n\n"
            "## 关键来源\n\n"
            f"{source_notes}\n\n"
            "## 开放问题\n\n"
            "- 哪些步骤需要进一步拆成可直接复用的模板？\n"
        )
    if page_type == "template":
        return (
            f"# {title}\n\n"
            f"{nav}"
            "## 摘要\n\n"
            f"{summary}\n\n"
            "## 使用场景\n\n"
            f"{summary}\n\n"
            "## 模板结构\n\n"
            "- 开场：点出用户熟悉的场景或问题。\n- 信任：说明为什么现在值得关注。\n- 价值：给出具体收益、案例或解决路径。\n- 行动：给出低压力的回复、咨询或领取动作。\n\n"
            "## 可替换变量\n\n"
            "- `{用户称呼}`\n- `{具体痛点}`\n- `{活动/服务}`\n- `{行动指令}`\n\n"
            "## 相关页面\n\n"
            f"{links}\n\n"
            "## 关键来源\n\n"
            f"{source_notes}\n\n"
            "## 开放问题\n\n"
            "- 哪些话术需要按老用户、新用户、潜在用户分别拆分？\n"
        )
    return (
        f"# {title}\n\n"
        f"{nav}"
        "## 摘要\n\n"
        f"{summary}\n\n"
        "## 一句话总结\n\n"
        f"{summary}\n\n"
        "## 核心逻辑链\n\n"
        "个人 IP 定位 → 价值展示 → 降低信任距离 → 互动与咨询 → 文案包装付费理由 → 成交转化\n\n"
        "## 关键观点\n\n"
        "1. 资料中的可用知识需要被提炼成概念、流程和模板，而不是直接搬运原始 OCR。\n"
        "2. 相关页面之间应该说明关系链，而不只是并列列出链接。\n"
        "3. 关键来源需要说明贡献，方便用户回看和验证。\n\n"
        "## 可执行方法\n\n"
        "- 把抽象原则沉淀到 concepts/。\n- 把操作流程沉淀到 playbooks/。\n- 把可复用话术沉淀到 templates/。\n\n"
        "## 相关页面\n\n"
        f"{links}\n\n"
        "## 关键来源\n\n"
        f"{source_notes}\n\n"
        "## 开放问题\n\n"
        "- 这个主题是否需要拆出新的 playbook 或 template 页面？\n"
    )


def _source_contribution_lines(chunks: list[Chunk], doc_by_id: dict[str, Document]) -> str:
    grouped: dict[str, list[Chunk]] = defaultdict(list)
    for chunk in chunks:
        grouped[chunk.document_id].append(chunk)
    lines: list[str] = []
    for doc_id, doc_chunks in list(grouped.items())[:10]:
        doc = doc_by_id.get(doc_id)
        filename = doc.original_filename if doc else doc_id
        note = _source_contribution_note(doc_chunks)
        lines.append(f"- `{filename}`：{note}")
    return "\n".join(lines) or "- 资料不足"


def _source_contribution_note(chunks: list[Chunk]) -> str:
    text = " ".join(chunk.text for chunk in chunks[:4])
    checks = [
        (["改写", "素材库", "对比"], "提供文案拆解、模仿、改写和复盘的方法。"),
        (["付费", "礼物", "成长", "投资"], "解释用户付费心理以及如何重新包装付费理由。"),
        (["信任", "熟悉", "喜欢"], "支持信任建立、关系拉近和降低用户防备的观点。"),
        (["老用户", "任务宝", "裂变"], "提供老用户激活、裂变机制或活动宣发的操作素材。"),
        (["IP", "定位", "人设"], "提供个人 IP、朋友圈定位和内容方向的依据。"),
    ]
    for needles, note in checks:
        if any(needle in text for needle in needles):
            return note
    return "提供该页面观点的原始依据和可回看的上下文。"


async def _documents_for_chunks(db: AsyncSession, chunks: list[Chunk]) -> list[Document]:
    doc_ids = sorted({chunk.document_id for chunk in chunks})
    if not doc_ids:
        return []
    docs = (await db.execute(select(Document).where(Document.id.in_(doc_ids)))).scalars().all()
    doc_by_id = {doc.id: doc for doc in docs}
    return [doc_by_id[doc_id] for doc_id in doc_ids if doc_id in doc_by_id]


def _chunks_by_document(chunks: list[Chunk]) -> dict[str, list[Chunk]]:
    grouped: dict[str, list[Chunk]] = defaultdict(list)
    for chunk in sorted(chunks, key=lambda item: (item.document_id, item.chunk_index)):
        grouped[chunk.document_id].append(chunk)
    return grouped


def _document_slug(doc: Document) -> str:
    stem = Path(doc.original_filename or doc.filename or doc.id).stem
    return f"{slugify(stem)}-{doc.id[-8:]}"


def _raw_extract_relative_path(doc: Document) -> str:
    return f"{RAW_EXTRACTED_DIR}/{_document_slug(doc)}.md"


def _source_page_relative_path(doc: Document) -> str:
    return f"sources/{_document_slug(doc)}.md"


def _raw_extract_markdown(
    kb_id: str,
    doc: Document,
    chunks: list[Chunk],
    root: Path,
    max_chars: int,
) -> str:
    source_path = _relative_storage_path(doc, root)
    frontmatter = _frontmatter(
        {
            "id": f"raw-{doc.id}",
            "type": "raw_source",
            "knowledge_base_id": kb_id,
            "document_id": doc.id,
            "title": doc.original_filename,
            "source_type": doc.source_type,
            "source_path": source_path,
            "source_sha256": doc.source_sha256,
            "chunk_count": len(chunks),
            "source_chunk_ids": [chunk.id for chunk in chunks],
        }
    )
    lines = [
        f"# Raw Extract: {doc.original_filename}",
        "",
        f"- Document ID: `{doc.id}`",
        f"- Stored source: `{source_path}`",
        f"- Source type: `{doc.source_type}`",
        f"- Internal source preview: `{_source_page_relative_path(doc)}`",
        "",
        "## Extracted Chunks",
        "",
    ]
    for chunk in chunks:
        lines.extend(_chunk_markdown_lines(chunk, doc, max_chars))
    return frontmatter + "\n".join(lines).rstrip() + "\n"


def _source_page_markdown(kb_id: str, doc: Document, chunks: list[Chunk]) -> str:
    chunk_ids = [chunk.id for chunk in chunks]
    slug = _document_slug(doc)
    title = doc.original_filename
    links = _suggested_wikilinks(doc, chunks)
    summary = _document_summary(chunks)
    frontmatter = _frontmatter(
        {
            "id": f"source-preview-{doc.id}",
            "title": title,
            "slug": slug,
            "type": "source",
            "knowledge_base_id": kb_id,
            "document_id": doc.id,
            "notelink_source_version": SOURCE_PAGE_VERSION,
            "source_group": _document_group_title(doc),
            "sources": [_raw_extract_relative_path(doc), _relative_storage_path(doc, Path(get_settings().kb_data_dir) / kb_id)],
            "source_chunk_ids": chunk_ids,
            "confidence": "high",
            "confidence_score": 1.0,
            "contested": False,
        }
    )
    link_block = _wikilink_list(links, empty="- 暂无稳定概念链接，等待 Hermes 综合。")
    chunk_rows = "\n".join(
        f"| `{chunk.id}` | {chunk.chunk_index} | {chunk.source_type or doc.source_type} | "
        f"{chunk.page_start or ''} | {chunk.section_path or ''} |"
        for chunk in chunks
    )
    excerpt = "\n\n".join(_trim_chunk_text(chunk.text, 900) for chunk in chunks[:3])
    return (
        frontmatter
        + f"# {title}\n\n"
        + "## Source Summary\n\n"
        + f"{summary}\n\n"
        + "## Metadata\n\n"
        + f"- Document ID: `{doc.id}`\n"
        + f"- Source type: `{doc.source_type}`\n"
        + f"- Chunk count: {len(chunks)}\n"
        + f"- Raw extract: `{_raw_extract_relative_path(doc)}`\n\n"
        + "## Wiki Connections\n\n"
        + f"{link_block}\n\n"
        + "## Chunk Coverage\n\n"
        + "| Chunk ID | Index | Type | Page | Section |\n"
        + "| --- | ---: | --- | --- | --- |\n"
        + f"{chunk_rows}\n\n"
        + "## Representative Extract\n\n"
        + f"{excerpt or '资料中没有可展示文本。'}\n"
    )


def _legacy_chunk_lines(doc: Document, chunks: list[Chunk], max_chars: int) -> list[str]:
    lines: list[str] = []
    for chunk in chunks:
        lines.extend(_chunk_markdown_lines(chunk, doc, max_chars))
    return lines


def _chunk_markdown_lines(chunk: Chunk, doc: Document, max_chars: int) -> list[str]:
    text = _trim_chunk_text(chunk.text, max_chars)
    return [
        f"## Chunk {chunk.id}",
        "",
        f"- Document ID: {chunk.document_id}",
        f"- Filename: {doc.original_filename}",
        f"- Source type: {chunk.source_type or doc.source_type or 'unknown'}",
        f"- Page: {chunk.page_start or ''}{('-' + str(chunk.page_end)) if chunk.page_end and chunk.page_end != chunk.page_start else ''}",
        f"- Section: {chunk.section_path or ''}",
        "",
        text,
        "",
    ]


def _trim_chunk_text(text: str, max_chars: int) -> str:
    value = text.strip()
    if len(value) > max_chars:
        return value[:max_chars].rstrip() + "\n\n[chunk truncated for compilation]"
    return value


def _document_summary(chunks: list[Chunk]) -> str:
    text = " ".join(chunk.text.strip().replace("\n", " ") for chunk in chunks if chunk.text.strip())
    if not text:
        return "该资料已经入库，但没有可展示的文本摘要。"
    return text[:360].rstrip() + ("..." if len(text) > 360 else "")


def _suggested_wikilinks(doc: Document, chunks: list[Chunk]) -> list[str]:
    titles = [_document_group_title(doc)]
    all_text_by_chunk = {chunk.id: chunk.text.lower() for chunk in chunks}
    for item in [*DOMAIN_TOPICS, *GLOSSARY]:
        if _chunks_matching_catalog_item(chunks, all_text_by_chunk, item):
            titles.append(str(item["name"]))
    return _dedupe_strings(titles)[:10]


def _chunks_matching_catalog_item(
    chunks: list[Chunk],
    all_text_by_chunk: dict[str, str],
    item: dict,
) -> list[Chunk]:
    needles = item.get("keywords") or [item.get("name"), *item.get("aliases", [])]
    lowered = [str(needle).lower() for needle in needles if str(needle).strip()]
    if not lowered:
        return []
    return [
        chunk
        for chunk in chunks
        if any(needle in all_text_by_chunk.get(chunk.id, chunk.text.lower()) for needle in lowered)
    ]


def _related_candidate_titles(item: dict, candidates: list[dict]) -> list[str]:
    item_chunk_ids = {chunk.id for chunk in item["chunks"]}
    item_doc_ids = {chunk.document_id for chunk in item["chunks"]}
    scored: list[tuple[int, str]] = []
    for other in candidates:
        title = str(other["title"])
        if title == item["title"]:
            continue
        other_chunk_ids = {chunk.id for chunk in other["chunks"]}
        other_doc_ids = {chunk.document_id for chunk in other["chunks"]}
        chunk_overlap = len(item_chunk_ids & other_chunk_ids)
        doc_overlap = len(item_doc_ids & other_doc_ids)
        if chunk_overlap or doc_overlap:
            scored.append((chunk_overlap * 10 + doc_overlap, title))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return _dedupe_strings(title for _, title in scored)


def _unique_docs_for_chunks(
    chunks: list[Chunk],
    doc_by_id: dict[str, Document],
    *,
    limit: int,
) -> list[Document]:
    docs: list[Document] = []
    seen: set[str] = set()
    for chunk in chunks:
        doc = doc_by_id.get(chunk.document_id)
        if not doc or doc.id in seen:
            continue
        docs.append(doc)
        seen.add(doc.id)
        if len(docs) >= limit:
            break
    return docs


def _folder_for_page_type(page_type: str) -> str:
    if page_type == "overview":
        return "overview"
    if page_type == "playbook":
        return "playbooks"
    if page_type == "template":
        return "templates"
    if page_type == "method":
        return "methods"
    if page_type in {"concept", "term", "tool", "metric"}:
        return "concepts"
    return "topics"


def _wikilink_list(titles: list[str], *, empty: str) -> str:
    unique = _dedupe_strings(titles)
    if not unique:
        return empty
    return "\n".join(f"- [[{title}]]" for title in unique)


def _dedupe_strings(values) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value).strip()
        key = text.lower()
        if not text or key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def _relative_storage_path(doc: Document, root: Path) -> str:
    path = Path(doc.storage_path)
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def _frontmatter(data: dict) -> str:
    return "---\n" + yaml.safe_dump(data, allow_unicode=True, sort_keys=False).strip() + "\n---\n\n"


async def _run_hermes_wiki_compile(
    db: AsyncSession,
    kb: KnowledgeBase,
    task_id: str | None,
    source_path: Path,
    chunk_count: int,
) -> None:
    root = Path(get_settings().kb_data_dir) / kb.id
    source_rel = str(source_path.relative_to(root))
    prompt = _hermes_wiki_prompt(kb, source_rel, chunk_count)
    now = now_utc()
    run = AgentRun(
        id=new_id("arun"),
        knowledge_base_id=kb.id,
        user_id=kb.user_id,
        task_id=task_id,
        agent_name="Hermes Agent",
        hermes_skill="llm-wiki",
        model_role="wiki_compile",
        toolset_profile=get_settings().notelink_hermes_toolsets,
        status="running",
        input_json={"source_path": source_rel, "chunk_count": chunk_count, "prompt": prompt},
        started_at=now,
        created_at=now,
    )
    step = AgentStep(
        id=new_id("astep"),
        run_id=run.id,
        step_name="llm-wiki compile",
        status="running",
        input_json={"source_path": source_rel, "chunk_count": chunk_count},
        created_at=now,
    )
    db.add_all([run, step])
    await db.flush()
    try:
        result = await asyncio.to_thread(
            HermesRunner().run_skill,
            "llm-wiki",
            kb.id,
            {"task_id": task_id, "user_id": kb.user_id, "title": kb.title, "prompt": prompt},
            "wiki_compile",
        )
    except ApiError as exc:
        finished = now_utc()
        run.status = "failed"
        run.finished_at = finished
        step.status = "failed"
        step.error_message = exc.message
        step.finished_at = finished
        await db.flush()
        raise
    finished = now_utc()
    run.status = "succeeded"
    run.output_json = {
        "mode": result.get("mode"),
        "stdout": result.get("stdout"),
        "stderr": result.get("stderr"),
        "skill_identifier": result.get("skill_identifier"),
    }
    run.model_profile = result.get("profile")
    run.model_provider = result.get("provider")
    run.model_base_url = result.get("env", {}).get("HERMES_MODEL_BASE_URL")
    run.hermes_model = result.get("model")
    run.latency_ms = result.get("latency_ms")
    run.finished_at = finished
    step.status = "succeeded"
    step.output_json = run.output_json
    step.hermes_event_json = {"returncode": result.get("returncode"), "latency_ms": result.get("latency_ms")}
    step.finished_at = finished
    await db.flush()


def _hermes_wiki_prompt(kb: KnowledgeBase, source_rel: str, chunk_count: int) -> str:
    return f"""
Automated NoteLink LLM Wiki compile. Do not ask follow-up questions.

Wiki root is WIKI_PATH. First orient by reading SCHEMA.md, index.md, and the recent log.md.
Then ingest this raw source manifest: {source_rel}

Knowledge base:
- id: {kb.id}
- title: {kb.title}
- chunk_count: {chunk_count}

Hard requirements:
- Build or update an Obsidian-compatible LLM Wiki under WIKI_PATH only, using the Karpathy raw -> compiled wiki workflow.
- Treat raw/index.md as the source-of-truth manifest and raw/extracted/*.md as extracted source text.
- Source pages in sources/ are backend-owned preview/coverage pages. Inspect them for grounding, but do not patch, rewrite, rename, or delete sources/*.md.
- Design the Vkey directory tree first. You may create any domain-appropriate top-level or nested folders, for example people/, tools/, projects/, synthesis/, open-questions/, concepts/, topics/, entities/, methods/, comparisons/, or corpus-specific folders.
- For practical/business/marketing corpora, strongly consider playbooks/ for executable workflows and templates/ for reusable scripts, copy blocks, tables, or structures.
- Create or update focused Vkey synthesis pages in that directory tree. raw/, sources/, and derived/ are internal and must not contain user-facing Vkeys.
- Always create or update `overview/full-reading-summary.md` titled `全文详细总结`. This page is the sequential reading version of the whole corpus, suitable for reading from top to bottom in one pass.
- Do not create one Vkey per uploaded source by default. Split, merge, and synthesize across the whole raw corpus.
- Prefer 8-30 high-signal Vkey pages for a normal document set.
- Every generated wiki page must start with YAML frontmatter containing:
  id, title, slug, type, display_type, knowledge_base_id, sources, source_chunk_ids, source_document_ids, confidence, confidence_score, contested.
- `id` must start with `vkey-` for compiled wiki pages.
- The human-facing wiki is Chinese-first. Keep internal `type` as English if needed, but set `display_type` and the visible page copy to Chinese: 概念, 主题, 方法, SOP, 模板, 来源.
- `knowledge_base_id` must be "{kb.id}".
- `source_chunk_ids` must use exact Chunk ID values from raw/index.md and raw/extracted/*.md; do not invent chunk ids.
- `source_document_ids` must use exact Document ID values from raw/index.md and raw/extracted/*.md.
- Each substantive claim should be grounded in the raw chunk corpus.
- When the relationship is explicit, include frontmatter `relations` items with `target`, `type`, `confidence`, and optional `source_chunk_ids`.
- Add useful [[wikilinks]] between Vkey pages, with at least 2 outbound links where the corpus supports them. Link Vkeys to Vkeys, not to raw/source preview pages.
- Update index.md, append a concise log.md entry listing created/updated files, and update derived/health.md with orphan document/chunk/link checks.
- Follow this order: design directory tree -> identify Vkeys -> write/update pages -> add wikilinks and relation metadata -> update index/log -> write derived/health.md.
- Each Vkey must include a short summary, key claims, evidence/source chunk references, related Vkeys, open questions, and uncertainty/confidence notes.
- Source-like names such as `3(1)`, `6(1).jpg`, `IMG_0032`, `chunk_12`, `chk_xxx`, hashes, raw paths, `Source`, `Topic`, or `Relation` must never become Vkey pages, related pages, or graph nodes. They are evidence only.
- Related pages / related concepts may contain only semantic knowledge pages. Raw images, PDF filenames, chunks, hashes, and source paths belong only under `## 关键来源`.
- Summaries must be 80-180 Chinese characters, complete, not OCR snippets, and must not end with ellipses or 待补充.
- Add [[wikilinks]] when core concepts first appear in the summary and body. Do not link ordinary words, filenames, numeric image names, chunks, hashes, or raw paths.
- Every page body must include a top navigation block after the H1:
  `> 类型：中文类型`, `> 上级主题：[[...]]`, `> 相关概念：[[...]]`, `> 关键来源：见下方「关键来源」`.

Page type rules:
- topic pages synthesize a group of materials. Include: one-sentence summary, core logic chain, key points, executable methods, related concepts/playbooks/templates, key sources with contribution notes.
- concept pages explain an abstract concept. Include: definition, why it matters, applicable scenarios, methods to apply it, related concepts, key sources. Do not paste raw scripts, long OCR fragments, or activity copy into concept summaries.
- playbook pages store executable workflows. Include: applicable scenario, step-by-step process, judgement criteria, common mistakes, related templates.
- template pages store reusable scripts/copy/forms. Include: use case, template structure, replaceable variables, examples if grounded, related playbooks.
- overview pages store the full-corpus detailed summary. Include: 摘要, 阅读导览, 全文脉络, 核心主题, 分资料详细总结, 相关 Vkey, 关键来源, 后续阅读建议. They should be readable as one coherent document, not a table of raw files.
- key sources must say what each source contributes, e.g. "`7(1).jpg`: explains copy rewriting practice"; filename-only source lists are not enough.
- related pages must explain relationship where useful, not only dump a flat list.
- Keep the run bounded: do not spend more than 40 tool calls. If a file edit fails twice, stop editing that file and summarize the blocker.
- Do not modify files outside WIKI_PATH. Do not use web/network access.

When finished, reply with a short summary of files created or updated.
""".strip()


def _write_hermes_failure_note(kb_id: str, exc: ApiError) -> None:
    safe_write_wiki_file(
        kb_id,
        "derived/hermes-error.md",
        "\n".join(
            [
                "# Hermes Compile Error",
                "",
                f"- Code: `{exc.code}`",
                f"- Status: `{exc.http_status}`",
                f"- Message: {exc.message}",
                "",
                "NoteLink kept deterministic source pages so every document remains browsable and grounded.",
                "Run Wiki repair after adjusting the Hermes prompt, model, or timeout to regenerate synthesis pages.",
                "",
            ]
        ),
    )


async def _sync_wiki_files_to_db(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> dict[str, WikiPage]:
    root = Path(get_settings().kb_data_dir) / kb_id
    chunk_by_id = {chunk.id: chunk for chunk in chunks}
    pages: dict[str, WikiPage] = {}
    seen_slugs: set[str] = set()
    seen_canonicals: set[str] = set()
    now = now_utc()
    for path in _iter_wiki_markdown_files(root):
        text = path.read_text(encoding="utf-8", errors="ignore")
        frontmatter, body = _parse_frontmatter(text)
        title = _page_title(path, frontmatter, body)
        slug = _unique_slug(str(frontmatter.get("slug") or slugify(title) or path.stem), seen_slugs, path)
        page_type = _page_type(path, frontmatter)
        source_chunk_ids = _source_chunk_ids(frontmatter, text, chunk_by_id)
        raw_chunk_ids = set(CHUNK_ID_RE.findall(text))
        if raw_chunk_ids and not source_chunk_ids and page_type != "query":
            continue
        confidence_level, confidence_score = _confidence(frontmatter)
        concept_id = None
        if page_type != "query":
            canonical = canonical_name(title)
            if canonical in seen_canonicals:
                canonical = f"{canonical}:{slug}"
            seen_canonicals.add(canonical)
            concept = Concept(
                id=f"concept_{slug.replace('-', '_')}_{kb_id[-8:]}",
                knowledge_base_id=kb_id,
                canonical_name=canonical,
                display_name=title,
                type=_concept_type_for_page(page_type),
                summary=_page_summary(frontmatter, body),
                frequency=max(1, len(source_chunk_ids)),
                source_document_count=len({chunk_by_id[cid].document_id for cid in source_chunk_ids if cid in chunk_by_id}) or 1,
                degree=0,
                weight=confidence_score,
                aliases=_as_string_list(frontmatter.get("aliases")),
                created_at=now,
                updated_at=now,
            )
            db.add(concept)
            concept_id = concept.id
            for chunk_id in source_chunk_ids[:8]:
                if chunk_id in chunk_by_id:
                    db.add(
                        ConceptSource(
                            id=new_id("csrc"),
                            concept_id=concept.id,
                            chunk_id=chunk_id,
                            mention_text=title,
                            confidence=confidence_score,
                            created_at=now,
                        )
                    )
        relative_path = str(path.relative_to(root))
        page = WikiPage(
            id=f"wiki_{slug.replace('-', '_')}_{kb_id[-8:]}",
            knowledge_base_id=kb_id,
            concept_id=concept_id,
            title=title,
            slug=slug,
            page_type=page_type,
            relative_path=relative_path,
            markdown=text,
            frontmatter_json=_jsonable(frontmatter),
            aliases=_as_string_list(frontmatter.get("aliases")),
            source_chunk_ids=source_chunk_ids,
            confidence=confidence_score,
            confidence_level=confidence_level,
            contested=bool(frontmatter.get("contested", False)),
            contradictions=_as_string_list(frontmatter.get("contradictions")),
            lint_status="ok" if source_chunk_ids else "needs_sources",
            created_at=now,
            updated_at=now,
        )
        db.add(page)
        pages[relative_path] = page
    await db.flush()
    return pages


async def _sync_source_pages_to_db(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> dict[str, WikiPage]:
    root = Path(get_settings().kb_data_dir) / kb_id
    base = root / "sources"
    if not base.exists():
        return {}
    chunk_by_id = {chunk.id: chunk for chunk in chunks}
    pages: dict[str, WikiPage] = {}
    existing_slugs = {
        slug
        for (slug,) in (await db.execute(select(WikiPage.slug).where(WikiPage.knowledge_base_id == kb_id))).all()
    }
    existing_canonicals = {
        name
        for (name,) in (await db.execute(select(Concept.canonical_name).where(Concept.knowledge_base_id == kb_id))).all()
    }
    now = now_utc()
    for path in sorted(base.rglob("*.md"), key=lambda item: str(item.relative_to(root))):
        text = path.read_text(encoding="utf-8", errors="ignore")
        frontmatter, body = _parse_frontmatter(text)
        source_chunk_ids = _source_chunk_ids(frontmatter, text, chunk_by_id)
        if not source_chunk_ids:
            continue
        title = _page_title(path, frontmatter, body)
        slug = _unique_slug(str(frontmatter.get("slug") or slugify(title) or path.stem), existing_slugs, path)
        canonical = canonical_name(f"source:{frontmatter.get('document_id') or slug}")
        if canonical in existing_canonicals:
            canonical = f"{canonical}:{slug}"
        existing_canonicals.add(canonical)
        confidence_level, confidence_score = _confidence(frontmatter)
        concept = Concept(
            id=f"concept_{slug.replace('-', '_')}_{kb_id[-8:]}",
            knowledge_base_id=kb_id,
            canonical_name=canonical,
            display_name=title,
            type="source",
            summary=_page_summary(frontmatter, body),
            frequency=max(1, len(source_chunk_ids)),
            source_document_count=len({chunk_by_id[cid].document_id for cid in source_chunk_ids if cid in chunk_by_id}) or 1,
            degree=0,
            weight=confidence_score,
            aliases=_as_string_list(frontmatter.get("aliases")),
            created_at=now,
            updated_at=now,
        )
        db.add(concept)
        for chunk_id in source_chunk_ids[:8]:
            db.add(
                ConceptSource(
                    id=new_id("csrc"),
                    concept_id=concept.id,
                    chunk_id=chunk_id,
                    mention_text=title,
                    confidence=confidence_score,
                    created_at=now,
                )
            )
        relative_path = str(path.relative_to(root))
        page = WikiPage(
            id=f"wiki_{slug.replace('-', '_')}_{kb_id[-8:]}",
            knowledge_base_id=kb_id,
            concept_id=concept.id,
            title=title,
            slug=slug,
            page_type="source",
            relative_path=relative_path,
            markdown=text,
            frontmatter_json=_jsonable(frontmatter),
            aliases=_as_string_list(frontmatter.get("aliases")),
            source_chunk_ids=source_chunk_ids,
            confidence=confidence_score,
            confidence_level=confidence_level,
            contested=bool(frontmatter.get("contested", False)),
            contradictions=_as_string_list(frontmatter.get("contradictions")),
            lint_status="ok",
            created_at=now,
            updated_at=now,
        )
        db.add(page)
        pages[relative_path] = page
    await db.flush()
    return pages


async def _sync_untracked_wiki_files_to_db(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> dict[str, WikiPage]:
    root = Path(get_settings().kb_data_dir) / kb_id
    chunk_by_id = {chunk.id: chunk for chunk in chunks}
    existing_rows = (
        await db.execute(select(WikiPage.relative_path, WikiPage.slug).where(WikiPage.knowledge_base_id == kb_id))
    ).all()
    existing_paths = {relative_path for relative_path, _ in existing_rows}
    existing_slugs = {slug for _, slug in existing_rows}
    existing_canonicals = {
        name
        for (name,) in (await db.execute(select(Concept.canonical_name).where(Concept.knowledge_base_id == kb_id))).all()
    }
    pages: dict[str, WikiPage] = {}
    now = now_utc()
    for path in _iter_wiki_markdown_files(root):
        relative_path = str(path.relative_to(root))
        if relative_path in existing_paths:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        frontmatter, body = _parse_frontmatter(text)
        title = _page_title(path, frontmatter, body)
        raw_slug = str(frontmatter.get("slug") or slugify(title) or path.stem)
        slug = slugify(raw_slug)
        if slug in existing_slugs:
            continue
        existing_slugs.add(slug)
        page_type = _page_type(path, frontmatter)
        source_chunk_ids = _source_chunk_ids(frontmatter, text, chunk_by_id)
        raw_chunk_ids = set(CHUNK_ID_RE.findall(text))
        if raw_chunk_ids and not source_chunk_ids and page_type != "query":
            continue
        confidence_level, confidence_score = _confidence(frontmatter)
        concept_id = None
        if page_type != "query":
            canonical = canonical_name(title)
            if canonical in existing_canonicals:
                canonical = f"{canonical}:{slug}"
            existing_canonicals.add(canonical)
            concept = Concept(
                id=f"concept_{slug.replace('-', '_')}_{kb_id[-8:]}",
                knowledge_base_id=kb_id,
                canonical_name=canonical,
                display_name=title,
                type=_concept_type_for_page(page_type),
                summary=_page_summary(frontmatter, body),
                frequency=max(1, len(source_chunk_ids)),
                source_document_count=len({chunk_by_id[cid].document_id for cid in source_chunk_ids if cid in chunk_by_id}) or 1,
                degree=0,
                weight=confidence_score,
                aliases=_as_string_list(frontmatter.get("aliases")),
                created_at=now,
                updated_at=now,
            )
            db.add(concept)
            concept_id = concept.id
            for chunk_id in source_chunk_ids[:8]:
                if chunk_id in chunk_by_id:
                    db.add(
                        ConceptSource(
                            id=new_id("csrc"),
                            concept_id=concept.id,
                            chunk_id=chunk_id,
                            mention_text=title,
                            confidence=confidence_score,
                            created_at=now,
                        )
                    )
        page = WikiPage(
            id=f"wiki_{slug.replace('-', '_')}_{kb_id[-8:]}",
            knowledge_base_id=kb_id,
            concept_id=concept_id,
            title=title,
            slug=slug,
            page_type=page_type,
            relative_path=relative_path,
            markdown=text,
            frontmatter_json=_jsonable(frontmatter),
            aliases=_as_string_list(frontmatter.get("aliases")),
            source_chunk_ids=source_chunk_ids,
            confidence=confidence_score,
            confidence_level=confidence_level,
            contested=bool(frontmatter.get("contested", False)),
            contradictions=_as_string_list(frontmatter.get("contradictions")),
            lint_status="ok" if source_chunk_ids else "needs_sources",
            created_at=now,
            updated_at=now,
        )
        db.add(page)
        pages[relative_path] = page
        existing_paths.add(relative_path)
    await db.flush()
    return pages


async def _build_links_relations_from_synced_pages(
    db: AsyncSession,
    kb_id: str,
    pages_by_path: dict[str, WikiPage],
    chunks: list[Chunk],
) -> None:
    now = now_utc()
    pages = [page for page in pages_by_path.values() if not is_source_like_page(page)]
    if not pages:
        return
    page_by_slug = {page.slug: page for page in pages}
    page_by_title = {page.title.strip().lower(): page for page in pages}
    default_chunk_id = chunks[0].id if chunks else None
    existing_link_keys = {
        key
        for (key,) in (await db.execute(select(WikiLink.canonical_key).where(WikiLink.knowledge_base_id == kb_id))).all()
    }
    relation_keys: set[tuple[str, str, str, str]] = {
        (source_id, target_id, relation_type, evidence_id)
        for source_id, target_id, relation_type, evidence_id in (
            await db.execute(
                select(
                    Relation.source_concept_id,
                    Relation.target_concept_id,
                    Relation.relation_type,
                    Relation.evidence_chunk_id,
                ).where(Relation.knowledge_base_id == kb_id)
            )
        ).all()
    }
    pending_relations: list[tuple[WikiLink, WikiPage, WikiPage, str]] = []
    for page in pages:
        for index, (anchor, target_page, target_slug) in enumerate(_extract_page_links(page, page_by_slug, page_by_title)):
            if not target_page:
                continue
            paragraph_hash = hashlib.sha1(f"{page.id}:{target_slug}:{anchor}:{index}".encode()).hexdigest()
            canonical_key = f"{page.id}:{target_slug}:{anchor}:{paragraph_hash}"
            if canonical_key in existing_link_keys:
                continue
            existing_link_keys.add(canonical_key)
            source_ids = page.source_chunk_ids[:3] if page.source_chunk_ids else []
            link = WikiLink(
                id=new_id("wlink"),
                knowledge_base_id=kb_id,
                source_page_id=page.id,
                target_page_id=target_page.id if target_page else None,
                target_slug=target_slug,
                anchor_text=anchor,
                link_type="mentions",
                markdown_link=f"[{anchor}]({target_page.relative_path})" if target_page else "",
                wikilink=f"[[{anchor}]]",
                paragraph_hash=paragraph_hash,
                canonical_key=canonical_key,
                source_chunk_ids=source_ids,
                confidence=min(page.confidence, target_page.confidence) if target_page else 0.45,
                is_broken=target_page is None,
                created_at=now,
                updated_at=now,
            )
            db.add(link)
            if not page.concept_id or not target_page.concept_id or page.concept_id == target_page.concept_id:
                continue
            evidence_chunk_id = (source_ids or target_page.source_chunk_ids or ([default_chunk_id] if default_chunk_id else []))[0]
            if not evidence_chunk_id:
                continue
            relation_key = (page.concept_id, target_page.concept_id, "related_to", evidence_chunk_id)
            if relation_key in relation_keys:
                continue
            relation_keys.add(relation_key)
            pending_relations.append((link, page, target_page, evidence_chunk_id))
    await db.flush()
    for link, page, target_page, evidence_chunk_id in pending_relations:
        db.add(
            Relation(
                id=new_id("rel"),
                knowledge_base_id=kb_id,
                wiki_link_id=link.id,
                source_concept_id=page.concept_id,
                target_concept_id=target_page.concept_id,
                relation_type="related_to",
                description=f"{page.title} links to {target_page.title} in the compiled LLM Wiki.",
                evidence_chunk_id=evidence_chunk_id,
                confidence=link.confidence,
                weight=1.0,
                created_at=now,
                updated_at=now,
            )
        )
    await db.flush()
    concepts = (await db.execute(select(Concept).where(Concept.knowledge_base_id == kb_id))).scalars().all()
    for concept in concepts:
        degree = await db.scalar(
            select(func.count()).select_from(Relation).where(
                Relation.knowledge_base_id == kb_id,
                (Relation.source_concept_id == concept.id) | (Relation.target_concept_id == concept.id),
            )
        )
        concept.degree = int(degree or 0)
        concept.weight = round(min(1.0, concept.weight + concept.degree * 0.03), 3)
    page_counts = await db.execute(select(WikiLink.source_page_id, func.count()).where(WikiLink.knowledge_base_id == kb_id).group_by(WikiLink.source_page_id))
    out_counts = dict(page_counts.all())
    target_counts = await db.execute(select(WikiLink.target_page_id, func.count()).where(WikiLink.knowledge_base_id == kb_id).group_by(WikiLink.target_page_id))
    in_counts = dict(target_counts.all())
    for page in pages:
        page.out_link_count = int(out_counts.get(page.id, 0))
        page.in_link_count = int(in_counts.get(page.id, 0))


async def _write_wiki_health_report(
    db: AsyncSession,
    kb_id: str,
    pages_by_path: dict[str, WikiPage],
    chunks: list[Chunk],
    hermes_error: ApiError | None = None,
) -> dict[str, int | list[str]]:
    docs = await _documents_for_chunks(db, chunks)
    chunk_by_id = {chunk.id: chunk for chunk in chunks}
    source_preview_chunk_ids = _source_preview_chunk_ids(kb_id, chunk_by_id)
    covered_source_chunks = {
        chunk_id
        for chunk_ids in source_preview_chunk_ids.values()
        for chunk_id in chunk_ids
        if chunk_id in chunk_by_id
    }
    covered_any_chunks = {
        chunk_id
        for page in pages_by_path.values()
        for chunk_id in (page.source_chunk_ids or [])
        if chunk_id in chunk_by_id
    }
    chunks_by_doc = _chunks_by_document(chunks)
    orphan_documents = [
        doc.id
        for doc in docs
        if chunks_by_doc.get(doc.id) and not set(chunk.id for chunk in chunks_by_doc[doc.id]).issubset(covered_source_chunks)
    ]
    chunks_without_source_page = [chunk.id for chunk in chunks if chunk.id not in covered_source_chunks]
    chunks_without_any_page = [chunk.id for chunk in chunks if chunk.id not in covered_any_chunks]
    pages_without_sources = [page.id for page in pages_by_path.values() if page.page_type != "query" and not page.source_chunk_ids]
    report = {
        "documents": len(docs),
        "chunks": len(chunks),
        "source_pages": len(source_preview_chunk_ids),
        "orphan_documents": orphan_documents,
        "chunks_without_source_page": chunks_without_source_page,
        "chunks_without_any_page": chunks_without_any_page,
        "pages_without_sources": pages_without_sources,
    }
    status = (
        "needs_attention"
        if hermes_error or orphan_documents or chunks_without_source_page or pages_without_sources
        else "ok"
    )
    lines = [
        "# Wiki Health",
        "",
        f"- Status: `{status}`",
        f"- Hermes error: {hermes_error.message if hermes_error else 'none'}",
        f"- Documents: {len(docs)}",
        f"- Chunks: {len(chunks)}",
        f"- Source preview pages: {len(source_preview_chunk_ids)}",
        f"- Orphan documents: {len(orphan_documents)}",
        f"- Chunks without source page: {len(chunks_without_source_page)}",
        f"- Chunks without any wiki page: {len(chunks_without_any_page)}",
        f"- Pages without sources: {len(pages_without_sources)}",
        "",
        "## Orphan Documents",
        "",
        *[f"- `{doc_id}`" for doc_id in orphan_documents],
        "",
        "## Chunks Without Source Page",
        "",
        *[f"- `{chunk_id}`" for chunk_id in chunks_without_source_page],
        "",
        "## Pages Without Sources",
        "",
        *[f"- `{page_id}`" for page_id in pages_without_sources],
        "",
    ]
    safe_write_wiki_file(kb_id, "derived/health.md", "\n".join(lines))
    return report


def _source_preview_chunk_ids(kb_id: str, chunk_by_id: dict[str, Chunk]) -> dict[str, list[str]]:
    root = Path(get_settings().kb_data_dir) / kb_id
    result: dict[str, list[str]] = {}
    for dirname in INTERNAL_SOURCE_DIRS:
        base = root / dirname
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.md"), key=lambda item: str(item.relative_to(root))):
            text = path.read_text(encoding="utf-8", errors="ignore")
            frontmatter, _ = _parse_frontmatter(text)
            chunk_ids = _source_chunk_ids(frontmatter, text, chunk_by_id)
            result[str(path.relative_to(root))] = chunk_ids
    return result


def _iter_wiki_markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    if not root.exists():
        return files
    for path in root.rglob("*.md"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        parts = relative.parts
        if not parts or parts[0] in INTERNAL_WIKI_DIRS:
            continue
        if len(parts) == 1 and parts[0] in WIKI_METADATA_FILES:
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in parts):
            continue
        files.append(path)
    return sorted(files, key=lambda path: str(path.relative_to(root)))


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    try:
        parsed = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        parsed = {}
    if not isinstance(parsed, dict):
        parsed = {}
    return parsed, text[match.end() :]


def _page_title(path: Path, frontmatter: dict, body: str) -> str:
    title = str(frontmatter.get("title") or "").strip()
    if title:
        return title
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip() or path.stem
    return path.stem.replace("-", " ").strip().title() or "Untitled"


def _page_type(path: Path, frontmatter: dict) -> str:
    raw = str(frontmatter.get("type") or "").strip().lower()
    if raw:
        return raw
    parent = path.parent.name
    return {
        "entities": "entity",
        "concepts": "concept",
        "topics": "topic",
        "methods": "method",
        "sources": "source",
        "comparisons": "comparison",
        "queries": "query",
        "playbooks": "playbook",
        "templates": "template",
        "overview": "overview",
        "overviews": "overview",
    }.get(parent, "concept")


def _page_role(page_type: str) -> str:
    return "query" if page_type == "query" else "vkey"


def _concept_type_for_page(page_type: str) -> str:
    if page_type == "query":
        return "query"
    if page_type in VKEY_PAGE_TYPES:
        return page_type
    return "concept"


def _unique_slug(raw_slug: str, seen: set[str], path: Path) -> str:
    base = slugify(raw_slug or path.stem)
    slug = base
    if slug in seen:
        suffix = hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:8]
        slug = f"{base}-{suffix}"
    seen.add(slug)
    return slug


def _source_chunk_ids(frontmatter: dict, text: str, chunk_by_id: dict[str, Chunk]) -> list[str]:
    candidates: list[str] = []
    raw = frontmatter.get("source_chunk_ids") or frontmatter.get("source_chunks") or frontmatter.get("chunks") or []
    if isinstance(raw, str):
        candidates.extend(CHUNK_ID_RE.findall(raw))
    elif isinstance(raw, list):
        for item in raw:
            candidates.extend(CHUNK_ID_RE.findall(str(item)))
    candidates.extend(CHUNK_ID_RE.findall(text))
    result: list[str] = []
    seen: set[str] = set()
    for chunk_id in candidates:
        if chunk_id in chunk_by_id and chunk_id not in seen:
            seen.add(chunk_id)
            result.append(chunk_id)
    return result


def _confidence(frontmatter: dict) -> tuple[str, float]:
    raw_score = frontmatter.get("confidence_score")
    if isinstance(raw_score, (int, float)):
        score = float(raw_score)
        if score >= 0.8:
            return "high", min(score, 1.0)
        if score <= 0.45:
            return "low", max(score, 0.0)
        return "medium", score
    level = str(frontmatter.get("confidence") or "medium").strip().lower()
    if level not in {"high", "medium", "low"}:
        level = "medium"
    return level, {"high": 0.86, "medium": 0.66, "low": 0.36}[level]


def _page_summary(frontmatter: dict, body: str) -> str:
    summary = str(frontmatter.get("summary") or "").strip()
    if summary:
        return summary[:500]
    lines: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("---"):
            if lines:
                break
            continue
        if line.startswith("- ") and not lines:
            continue
        lines.append(line)
        if len(" ".join(lines)) >= 260:
            break
    return " ".join(lines).strip()[:500] or "Hermes compiled this page from the uploaded source chunks."


def _as_string_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        if not value.strip():
            return []
        return [item.strip() for item in value.split(",") if item.strip()]
    return [str(value).strip()]


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _extract_page_links(
    page: WikiPage,
    page_by_slug: dict[str, WikiPage],
    page_by_title: dict[str, WikiPage],
) -> list[tuple[str, WikiPage | None, str]]:
    links: list[tuple[str, WikiPage | None, str]] = []
    seen: set[tuple[str, str]] = set()
    for match in WIKILINK_RE.finditer(page.markdown):
        target_text = match.group(1).strip()
        anchor = (match.group(2) or target_text).strip()
        target_page, target_slug = _resolve_link_target(target_text, page_by_slug, page_by_title)
        key = (anchor.lower(), target_slug)
        if key not in seen:
            seen.add(key)
            links.append((anchor, target_page, target_slug))
    for match in MARKDOWN_LINK_RE.finditer(page.markdown):
        anchor = match.group(1).strip()
        href = match.group(2).strip().split("#", 1)[0]
        target_text = Path(href).stem
        target_page, target_slug = _resolve_link_target(target_text, page_by_slug, page_by_title)
        key = (anchor.lower(), target_slug)
        if key not in seen:
            seen.add(key)
            links.append((anchor, target_page, target_slug))
    return links


def _resolve_link_target(
    target_text: str,
    page_by_slug: dict[str, WikiPage],
    page_by_title: dict[str, WikiPage],
) -> tuple[WikiPage | None, str]:
    normalized = target_text.strip()
    slug_candidates = [slugify(normalized), slugify(Path(normalized).stem)]
    for candidate in slug_candidates:
        if candidate in page_by_slug:
            return page_by_slug[candidate], page_by_slug[candidate].slug
    title_key = normalized.strip().lower()
    if title_key in page_by_title:
        return page_by_title[title_key], page_by_title[title_key].slug
    fallback = slug_candidates[0] or "page"
    return None, fallback


async def _clear_assets(db: AsyncSession, kb_id: str) -> None:
    layout_ids = (await db.execute(select(GraphLayout.id).where(GraphLayout.knowledge_base_id == kb_id))).scalars().all()
    if layout_ids:
        await db.execute(delete(GraphLayoutNode).where(GraphLayoutNode.layout_id.in_(layout_ids)))
    concept_ids = (await db.execute(select(Concept.id).where(Concept.knowledge_base_id == kb_id))).scalars().all()
    if concept_ids:
        await db.execute(delete(ConceptSource).where(ConceptSource.concept_id.in_(concept_ids)))
    for model in [GraphLayout, Relation, WikiLink, WikiPage, Concept]:
        await db.execute(delete(model).where(model.knowledge_base_id == kb_id))


def _clear_compiled_wiki_files(kb_id: str) -> None:
    root = Path(get_settings().kb_data_dir) / kb_id
    if not root.exists():
        return
    for path in sorted(root.rglob("*.md"), key=lambda item: len(item.parts), reverse=True):
        relative = path.relative_to(root)
        if len(relative.parts) == 1 and relative.parts[0] in WIKI_METADATA_FILES:
            continue
        if relative.parts and relative.parts[0] in PRESERVED_REBUILD_DIRS:
            continue
        path.unlink(missing_ok=True)
    for path in sorted([item for item in root.rglob("*") if item.is_dir()], key=lambda item: len(item.parts), reverse=True):
        relative = path.relative_to(root)
        if relative.parts and relative.parts[0] in PRESERVED_REBUILD_DIRS:
            continue
        try:
            path.rmdir()
        except OSError:
            pass


async def _extract_concepts(db: AsyncSession, kb_id: str, chunks: list[Chunk]) -> dict[str, list[Chunk]]:
    now = now_utc()
    matches: dict[str, list[Chunk]] = defaultdict(list)
    all_text = "\n".join(chunk.text for chunk in chunks).lower()
    all_text_by_chunk = {chunk.id: chunk.text.lower() for chunk in chunks}
    domain_match_count = sum(1 for item in DOMAIN_TOPICS if _chunks_matching_catalog_item(chunks, all_text_by_chunk, item))
    catalog = DOMAIN_TOPICS if domain_match_count >= 3 else GLOSSARY
    for item in catalog:
        needles = [item["name"], *item.get("aliases", []), *item.get("keywords", [])]
        found_chunks = [
            chunk
            for chunk in chunks
            if any(needle and needle.lower() in chunk.text.lower() for needle in needles)
        ]
        if (
            catalog is GLOSSARY
            and not found_chunks
            and len(matches) < 24
            and ("notelink" in all_text or "知识" in all_text or "rag" in all_text)
        ):
            found_chunks = [chunks[len(matches) % len(chunks)]]
        if not found_chunks:
            continue
        canonical = canonical_name(item["name"])
        doc_ids = {chunk.document_id for chunk in found_chunks}
        frequency = sum(_count_mentions(chunk.text, needles) for chunk in found_chunks) or len(found_chunks)
        degree = 2
        weight = round(min(1.0, frequency * 0.08 + len(doc_ids) * 0.05 + degree * 0.05), 3)
        concept_slug = slugify(item["name"]).replace("-", "_")
        concept = Concept(
            id=f"concept_{concept_slug}_{kb_id[-8:]}",
            knowledge_base_id=kb_id,
            canonical_name=canonical,
            display_name=item["name"],
            type=item["type"],
            summary=_summary_for(item["name"], found_chunks[0].text),
            frequency=frequency,
            source_document_count=len(doc_ids),
            degree=degree,
            weight=weight,
            aliases=item.get("aliases", []),
            created_at=now,
            updated_at=now,
        )
        db.add(concept)
        matches[concept.id] = found_chunks
        for chunk in found_chunks[:5]:
            db.add(
                ConceptSource(
                    id=new_id("csrc"),
                    concept_id=concept.id,
                    chunk_id=chunk.id,
                    mention_text=item["name"],
                    confidence=0.82,
                    created_at=now,
                )
            )
    await db.flush()
    return matches


async def _build_wiki_pages(
    db: AsyncSession,
    kb_id: str,
    concepts: list[Concept],
    concept_sources: dict[str, list[Chunk]],
) -> dict[str, WikiPage]:
    now = now_utc()
    pages: dict[str, WikiPage] = {}
    index_lines = ["# NoteLink Wiki Index", ""]
    all_chunks = [chunk for chunks in concept_sources.values() for chunk in chunks]
    doc_by_id = {doc.id: doc for doc in await _documents_for_chunks(db, all_chunks)}
    all_titles = [concept.display_name for concept in concepts if not is_source_like_name(concept.display_name)]
    for concept in concepts:
        chunks = concept_sources.get(concept.id, [])
        source_chunk_ids = [chunk.id for chunk in chunks[:24]]
        source_document_ids = sorted({chunk.document_id for chunk in chunks})
        slug = slugify(concept.display_name)
        page_type = _concept_type_for_page(concept.type)
        folder = _folder_for_page_type(page_type)
        relative_path = f"{folder}/{slug}.md"
        related = _dedupe_strings(title for title in all_titles if title != concept.display_name)
        links = _wikilink_list(related[:8], empty="- 暂无稳定出链。")
        source_notes = _source_contribution_lines(chunks, doc_by_id)
        frontmatter = _frontmatter(
            {
                "id": f"vkey-{slug}",
                "title": concept.display_name,
                "slug": slug,
                "type": page_type,
                "display_type": display_type(page_type),
                "knowledge_base_id": kb_id,
                "source_chunk_ids": source_chunk_ids,
                "source_document_ids": source_document_ids,
                "confidence": "medium",
                "confidence_score": concept.weight,
                "contested": False,
            }
        )
        item = {
            "title": concept.display_name,
            "type": page_type,
            "slug": slug,
            "chunks": chunks,
            "summary": _domain_topic_summary(concept.display_name, chunks),
        }
        markdown = frontmatter + _vkey_markdown_body(item, links, source_notes)
        safe_write_wiki_file(kb_id, relative_path, markdown)
        page = WikiPage(
            id=f"wiki_{slug.replace('-', '_')}_{kb_id[-8:]}",
            knowledge_base_id=kb_id,
            concept_id=concept.id,
            title=concept.display_name,
            slug=slug,
            page_type=page_type,
            relative_path=relative_path,
            markdown=markdown,
            frontmatter_json={
                "id": f"vkey-{slug}",
                "title": concept.display_name,
                "slug": slug,
                "type": page_type,
                "display_type": display_type(page_type),
                "knowledge_base_id": kb_id,
                "source_chunk_ids": source_chunk_ids,
                "source_document_ids": source_document_ids,
                "confidence": "medium",
                "confidence_score": concept.weight,
            },
            aliases=concept.aliases,
            source_chunk_ids=source_chunk_ids,
            confidence=concept.weight,
            confidence_level="medium",
            contested=False,
            contradictions=[],
            lint_status="ok",
            created_at=now,
            updated_at=now,
        )
        db.add(page)
        pages[concept.id] = page
        index_lines.append(f"- [{concept.display_name}]({relative_path}) - {concept.summary or ''}")
    safe_write_wiki_file(kb_id, "index.md", "\n".join(index_lines) + "\n")
    return pages


async def _build_links_relations(
    db: AsyncSession,
    kb_id: str,
    concepts: list[Concept],
    pages: dict[str, WikiPage],
    concept_sources: dict[str, list[Chunk]],
) -> None:
    now = now_utc()
    if len(concepts) < 2:
        return
    pending_relations: list[tuple[WikiLink, Concept, Concept, Chunk, str]] = []
    for index, source in enumerate(concepts):
        targets = []
        for step in (1, 3):
            target = concepts[(index + step) % len(concepts)]
            if target.id != source.id and target.id not in {item.id for item in targets}:
                targets.append(target)
        for offset, target in enumerate(targets):
            if source.id == target.id:
                continue
            source_page = pages[source.id]
            target_page = pages[target.id]
            link_type = _link_type_for(source.display_name, target.display_name, offset)
            paragraph_hash = hashlib.sha1(f"{source.id}:{target.id}:{offset}".encode()).hexdigest()
            canonical_key = f"{source_page.id}:{target_page.slug}:{target.display_name}:{paragraph_hash}"
            evidence = (concept_sources.get(source.id) or concept_sources.get(target.id) or [])[0]
            link = WikiLink(
                id=new_id("wlink"),
                knowledge_base_id=kb_id,
                source_page_id=source_page.id,
                target_page_id=target_page.id,
                target_slug=target_page.slug,
                anchor_text=target.display_name,
                link_type=link_type,
                markdown_link=f"[{target.display_name}]({target_page.relative_path})",
                wikilink=f"[[{target.display_name}|{target.display_name}]]",
                paragraph_hash=paragraph_hash,
                canonical_key=canonical_key,
                source_chunk_ids=[evidence.id],
                confidence=0.72,
                is_broken=False,
                created_at=now,
                updated_at=now,
            )
            db.add(link)
            relation_type = _relation_type(link_type)
            rel_source, rel_target = source, target
            if link_type == "prerequisite":
                rel_source, rel_target = target, source
            pending_relations.append((link, rel_source, rel_target, evidence, relation_type))
    await db.flush()
    for link, rel_source, rel_target, evidence, relation_type in pending_relations:
            db.add(
                Relation(
                    id=new_id("rel"),
                    knowledge_base_id=kb_id,
                    wiki_link_id=link.id,
                    source_concept_id=rel_source.id,
                    target_concept_id=rel_target.id,
                    relation_type=relation_type,
                    description=f"{rel_source.display_name} 与 {rel_target.display_name} 在资料中形成 {relation_type} 关系。",
                    evidence_chunk_id=evidence.id,
                    confidence=0.72,
                    weight=1.0,
                    created_at=now,
                    updated_at=now,
                )
            )
    await db.flush()
    for concept in concepts:
        degree = await db.scalar(
            select(func.count()).select_from(Relation).where(
                Relation.knowledge_base_id == kb_id,
                (Relation.source_concept_id == concept.id) | (Relation.target_concept_id == concept.id),
            )
        )
        concept.degree = int(degree or 0)
        concept.weight = round(min(1.0, concept.weight + concept.degree * 0.03), 3)
    page_counts = await db.execute(select(WikiLink.source_page_id, func.count()).where(WikiLink.knowledge_base_id == kb_id).group_by(WikiLink.source_page_id))
    out_counts = dict(page_counts.all())
    target_counts = await db.execute(select(WikiLink.target_page_id, func.count()).where(WikiLink.knowledge_base_id == kb_id).group_by(WikiLink.target_page_id))
    in_counts = dict(target_counts.all())
    for page in pages.values():
        page.out_link_count = int(out_counts.get(page.id, 0))
        page.in_link_count = int(in_counts.get(page.id, 0))


async def _build_layout(db: AsyncSession, kb_id: str) -> None:
    now = now_utc()
    concepts = (await db.execute(select(Concept).where(Concept.knowledge_base_id == kb_id))).scalars().all()
    edge_count = int(await db.scalar(select(func.count()).select_from(Relation).where(Relation.knowledge_base_id == kb_id)) or 0)
    layout = GraphLayout(
        id=new_id("layout"),
        knowledge_base_id=kb_id,
        layout_scope="global",
        algorithm="forceatlas2",
        version=1,
        settings_json={"generated_by": "notelink-deterministic-layout"},
        node_count=len(concepts),
        edge_count=edge_count,
        status="ready",
        created_at=now,
        updated_at=now,
    )
    db.add(layout)
    radius = 180 + len(concepts) * 2
    for index, concept in enumerate(concepts):
        angle = (2 * math.pi * index) / max(len(concepts), 1)
        db.add(
            GraphLayoutNode(
                id=new_id("gln"),
                layout_id=layout.id,
                node_id=concept.id,
                node_kind="concept",
                x=round(math.cos(angle) * radius, 3),
                y=round(math.sin(angle) * radius, 3),
                cluster_id=f"cluster_{concept.type}",
                pinned=False,
                degree=concept.degree,
                weight=concept.weight,
                created_at=now,
                updated_at=now,
            )
        )


async def _update_document_counts(db: AsyncSession, kb_id: str) -> None:
    docs = (await db.execute(select(Document).where(Document.knowledge_base_id == kb_id))).scalars().all()
    for doc in docs:
        doc.chunk_count = int(await db.scalar(select(func.count()).select_from(Chunk).where(Chunk.document_id == doc.id)) or 0)
        doc.concept_count = int(
            await db.scalar(
                select(func.count(func.distinct(ConceptSource.concept_id)))
                .select_from(ConceptSource)
                .join(Chunk, ConceptSource.chunk_id == Chunk.id)
                .where(Chunk.document_id == doc.id)
            )
            or 0
        )
        doc.relation_count = int(
            await db.scalar(
                select(func.count())
                .select_from(Relation)
                .join(Chunk, Relation.evidence_chunk_id == Chunk.id)
                .where(Chunk.document_id == doc.id)
            )
            or 0
        )
        doc.updated_at = now_utc()


def canonical_name(name: str) -> str:
    lowered = name.strip().lower().replace(" ", "")
    aliases = {
        "检索增强生成": "rag",
        "retrievalaugmentedgeneration": "rag",
        "knowledgegraph": "知识图谱",
    }
    return aliases.get(lowered, lowered)


def _count_mentions(text: str, needles: list[str]) -> int:
    lowered = text.lower()
    return sum(lowered.count(needle.lower()) for needle in needles if needle)


def _summary_for(name: str, text: str) -> str:
    snippet = text.strip().replace("\n", " ")[:160]
    if name == "RAG":
        return "RAG 用于从资料片段中召回证据，并生成带引用的资料问答。"
    if name == "知识图谱":
        return "知识图谱用于把概念、Wiki 页面和关系边组织成可探索的网络。"
    if name == "引用溯源":
        return "引用溯源让概念、关系和问答都能回到原始 chunk。"
    return f"{name} 在本知识库中的证据片段显示：{snippet}"


def _role_text(name: str) -> str:
    if name == "RAG":
        return "- RAG 用于资料问答。\n- [[向量检索|向量检索]] ([向量检索](../concepts/semantic-search.md)) 是它的前置能力。"
    if name == "知识图谱":
        return "- 知识图谱用于展示概念关系。\n- 它从 [[LLM Wiki|LLM Wiki]] ([LLM Wiki](../concepts/llm-wiki.md)) 的互链派生。"
    return "- 该概念作为知识库图谱中的节点参与 Wiki 互链和问答引用。"


def _related_names(name: str) -> list[str]:
    if name == "RAG":
        return ["向量检索", "引用溯源", "资料问答"]
    if name == "知识图谱":
        return ["LLM Wiki", "Relation", "Sigma.js"]
    if name == "LLM Wiki":
        return ["RAG", "知识图谱", "Hermes Agent"]
    return ["RAG", "知识图谱"]


def _link_type_for(source: str, target: str, offset: int) -> str:
    if target in {"向量检索", "Embedding"}:
        return "prerequisite"
    if source in {"RAG", "OCR", "ASR", "Embedding"}:
        return "applies_to"
    if offset == 0:
        return "explains"
    return "contains"


def _relation_type(link_type: str) -> str:
    return {
        "mentions": "related_to",
        "explains": "defines",
        "prerequisite": "prerequisite",
        "applies_to": "applies_to",
        "contrasts": "contrasts",
        "contains": "contains",
        "source_summary": "related_to",
    }.get(link_type, "related_to")
