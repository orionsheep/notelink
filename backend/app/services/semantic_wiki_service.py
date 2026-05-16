from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import now_utc
from app.db.models import (
    Chunk,
    Concept,
    Document,
    GraphLayout,
    GraphLayoutNode,
    KnowledgeBase,
    Relation,
    WikiLink,
    WikiPage,
)
from app.model_gateway.openai_compatible import OpenAICompatibleGateway
from app.model_gateway.router import ModelRouter
from app.services.wiki_service import safe_write_wiki_file, slugify

IMAGE_NAME_RE = re.compile(r"^(?:img[_-]?)?\d+(?:\(\d+\))?(?:\.(?:jpe?g|png|webp|gif|heic))?$", re.I)
IMG_CAMERA_RE = re.compile(r"^(?:IMG|DSC|Screenshot)[_-]?\d+", re.I)
CHUNK_RE = re.compile(r"\b(?:chk_[0-9a-f]{32}|chunk[_-]?\d+)\b", re.I)
HASH_RE = re.compile(r"^[0-9a-f]{16,64}$", re.I)
RAW_PATH_RE = re.compile(r"(?:^|/)(?:raw|sources|derived|uploads|documents)/|\.md$|\.pdf$|\.(?:jpe?g|png|webp|gif|heic)$", re.I)
OCRISH_RE = re.compile(r"(第[一二三四五六七八九十]+[、，.]|回复[“\"]?\d|哈喽各位|在这里我分享|任务宝机制|方案及宣发话术)")
WIKILINK_RE = re.compile(r"\[\[([^|\]\n#]+)(?:#[^|\]\n]+)?(?:\|([^\]\n]+))?\]\]")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)

GENERIC_SOURCE_LIKE_TITLES = {
    "source",
    "sources",
    "topic",
    "topics",
    "relation",
    "relations",
    "chunk",
    "chunks",
    "raw",
    "file",
    "image",
}

TYPE_DISPLAY: dict[str, str] = {
    "concepts": "概念",
    "concept": "概念",
    "topics": "主题",
    "topic": "主题",
    "methods": "方法",
    "method": "方法",
    "playbooks": "SOP",
    "playbook": "SOP",
    "templates": "模板",
    "template": "模板",
    "overview": "总览",
    "overviews": "总览",
    "entities": "实体",
    "comparison": "对比",
    "entity": "实体",
    "term": "术语",
    "tool": "工具",
    "metric": "指标",
    "query": "查询",
    "source": "来源",
}

TYPE_NORMALIZE: dict[str, str] = {
    "concepts": "concept",
    "topics": "topic",
    "methods": "method",
    "playbooks": "playbook",
    "templates": "template",
    "entities": "entity",
    "overviews": "overview",
    "tools": "tool",
    "metrics": "metric",
    "terms": "term",
}

TYPE_FOLDER_DISPLAY: dict[str, str] = {
    "concepts": "概念",
    "topics": "主题",
    "methods": "方法",
    "playbooks": "SOP",
    "templates": "模板",
    "overview": "总览",
    "overviews": "总览",
    "comparisons": "对比",
    "entities": "实体",
    "tools": "工具",
    "metrics": "指标",
    "terms": "术语",
    "queries": "查询",
    "sources": "来源",
    "raw": "原始资料",
    "derived": "派生检查",
}

SOURCE_HEADING_RE = re.compile(r"^##\s*(关键来源|来源|Sources?)\s*$", re.I | re.M)
RELATED_HEADING_RE = re.compile(r"^##\s*(相关页面|相关概念|相关 Vkey|Related Pages?)\s*$", re.I | re.M)


@dataclass
class SemanticIssue:
    code: str
    page_id: str | None = None
    title: str | None = None
    detail: str | None = None


@dataclass
class RepairReport:
    kb_id: str
    kb_title: str
    scanned_pages: int = 0
    demoted_pages: list[str] = field(default_factory=list)
    repaired_pages: list[str] = field(default_factory=list)
    manual_review: list[str] = field(default_factory=list)
    issues_before: Counter = field(default_factory=Counter)
    issues_after: Counter = field(default_factory=Counter)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kb_id": self.kb_id,
            "kb_title": self.kb_title,
            "scanned_pages": self.scanned_pages,
            "demoted_pages": self.demoted_pages,
            "repaired_pages": self.repaired_pages,
            "manual_review": self.manual_review,
            "issues_before": dict(self.issues_before),
            "issues_after": dict(self.issues_after),
        }


def is_source_like_name(value: str | None) -> bool:
    text = (value or "").strip().strip("`")
    if not text:
        return False
    lower = text.lower()
    if lower in GENERIC_SOURCE_LIKE_TITLES:
        return True
    if IMAGE_NAME_RE.match(text) or IMG_CAMERA_RE.match(text):
        return True
    if CHUNK_RE.search(text) or HASH_RE.match(text):
        return True
    if RAW_PATH_RE.search(text):
        return True
    return False


def is_source_like_page(page: WikiPage | None) -> bool:
    if not page:
        return False
    relative = (page.relative_path or "").lower()
    internal_path = relative.startswith(("raw/", "sources/", "derived/"))
    return page.page_type == "source" or internal_path or is_source_like_name(page.title) or is_source_like_name(page.slug)


def display_type(page_type: str | None) -> str:
    return TYPE_DISPLAY.get((page_type or "").lower(), page_type or "知识页")


def normalize_page_type(page_type: str | None) -> str:
    raw = (page_type or "concept").lower()
    return TYPE_NORMALIZE.get(raw, raw)


def display_folder_name(name: str | None) -> str:
    return TYPE_FOLDER_DISPLAY.get((name or "").lower(), name or "")


async def semantic_lint_payload(db: AsyncSession, kb_id: str) -> dict[str, Any]:
    pages = (await db.execute(select(WikiPage).where(WikiPage.knowledge_base_id == kb_id))).scalars().all()
    source_like_pages = [page for page in pages if page.page_type != "source" and is_source_like_page(page)]
    knowledge_pages = [page for page in pages if not is_source_like_page(page) and page.page_type != "query"]
    title_set = {page.title for page in knowledge_pages}
    page_by_slug = {page.slug: page for page in pages}
    page_by_title = {page.title.strip().lower(): page for page in pages}

    related_mixed: list[dict[str, str]] = []
    source_related_mixed: list[dict[str, str]] = []
    bad_summaries: list[dict[str, str]] = []
    missing_summary_links: list[dict[str, str]] = []
    missing_body_links: list[dict[str, str]] = []
    missing_top_nav: list[dict[str, str]] = []
    english_display: list[dict[str, str]] = []
    manual_review = _read_manual_review(kb_id)

    for page in knowledge_pages:
        frontmatter, body = parse_frontmatter(page.markdown)
        summary = extract_summary(frontmatter, body)
        if not summary_is_good(summary):
            bad_summaries.append({"page_id": page.id, "title": page.title, "summary": summary[:220]})
        if summary and not WIKILINK_RE.search(summary) and _contains_known_concept(summary, title_set, page.title):
            missing_summary_links.append({"page_id": page.id, "title": page.title})
        if _body_missing_expected_links(body, title_set, page.title):
            missing_body_links.append({"page_id": page.id, "title": page.title})
        if not has_top_nav(body):
            missing_top_nav.append({"page_id": page.id, "title": page.title})
        if _has_english_display(page):
            english_display.append({"page_id": page.id, "title": page.title, "page_type": page.page_type})

        related_block = _section_text(body, RELATED_HEADING_RE)
        source_block = _section_text(body, SOURCE_HEADING_RE)
        for target in _wikilink_targets(related_block):
            target_page = _resolve_target(target, page_by_slug, page_by_title)
            if is_source_like_name(target) or is_source_like_page(target_page):
                related_mixed.append({"page_id": page.id, "title": page.title, "target": target})
        for target in _wikilink_targets(source_block):
            target_page = _resolve_target(target, page_by_slug, page_by_title)
            if target_page and not is_source_like_page(target_page):
                source_related_mixed.append({"page_id": page.id, "title": page.title, "target": target})

    return {
        "source_like_pages": _issue_page_list(source_like_pages),
        "related_contains_sources": related_mixed,
        "sources_contains_related_pages": source_related_mixed,
        "bad_summaries": bad_summaries,
        "missing_summary_wikilinks": missing_summary_links,
        "missing_body_wikilinks": missing_body_links,
        "missing_top_nav": missing_top_nav,
        "english_display_names": english_display,
        "manual_review": manual_review,
        "counts": {
            "source_like_pages": len(source_like_pages),
            "related_contains_sources": len(related_mixed),
            "sources_contains_related_pages": len(source_related_mixed),
            "bad_summaries": len(bad_summaries),
            "missing_summary_wikilinks": len(missing_summary_links),
            "missing_body_wikilinks": len(missing_body_links),
            "missing_top_nav": len(missing_top_nav),
            "english_display_names": len(english_display),
            "manual_review": len(manual_review),
        },
    }


async def repair_kb_semantics(db: AsyncSession, kb_id: str, *, mode: str = "hybrid") -> RepairReport:
    kb = await db.get(KnowledgeBase, kb_id)
    if not kb:
        raise ApiError("NOT_FOUND", "知识库不存在", 404)
    pages = (await db.execute(select(WikiPage).where(WikiPage.knowledge_base_id == kb_id))).scalars().all()
    chunks = (await db.execute(select(Chunk).where(Chunk.knowledge_base_id == kb_id))).scalars().all()
    docs = (await db.execute(select(Document).where(Document.knowledge_base_id == kb_id))).scalars().all()
    report = RepairReport(kb_id=kb_id, kb_title=kb.title, scanned_pages=len(pages))
    report.issues_before.update((await semantic_lint_payload(db, kb_id))["counts"])

    chunk_by_id = {chunk.id: chunk for chunk in chunks}
    doc_by_id = {doc.id: doc for doc in docs}
    knowledge_pages = [page for page in pages if page.page_type not in {"source", "query"}]
    title_set = {page.title for page in knowledge_pages if not is_source_like_page(page)}

    for page in pages:
        if page.page_type == "query":
            continue
        if page.page_type != "source" and is_source_like_page(page):
            _demote_page_to_source(page)
            if page.concept_id:
                concept = await db.get(Concept, page.concept_id)
                if concept:
                    concept.type = "source"
                    concept.updated_at = now_utc()
            report.demoted_pages.append(page.title)
            continue
        if page.page_type == "source":
            continue
        frontmatter, body = parse_frontmatter(page.markdown)
        repaired = await _repair_page_markdown(
            page,
            frontmatter,
            body,
            title_set=title_set,
            chunk_by_id=chunk_by_id,
            doc_by_id=doc_by_id,
            mode=mode,
        )
        if repaired != page.markdown:
            page.markdown = repaired
            new_frontmatter, new_body = parse_frontmatter(repaired)
            page.frontmatter_json = _jsonable(new_frontmatter)
            page.aliases = _as_string_list(new_frontmatter.get("aliases"))
            page.lint_status = "ok" if page.source_chunk_ids else "needs_sources"
            page.updated_at = now_utc()
            if page.concept_id:
                concept = await db.get(Concept, page.concept_id)
                if concept:
                    concept.display_name = page.title
                    concept.summary = extract_summary(new_frontmatter, new_body)[:500]
                    concept.type = page.page_type
                    concept.updated_at = now_utc()
            safe_write_wiki_file(kb_id, page.relative_path, repaired)
            report.repaired_pages.append(page.title)

    await db.flush()
    await _rebuild_semantic_links_and_graph(db, kb_id)
    await db.flush()
    after = await semantic_lint_payload(db, kb_id)
    report.issues_after.update(after["counts"])
    report.manual_review = after.get("manual_review") or []
    _write_semantic_reports(kb_id, report, after)
    await db.commit()
    return report


async def _repair_page_markdown(
    page: WikiPage,
    frontmatter: dict[str, Any],
    body: str,
    *,
    title_set: set[str],
    chunk_by_id: dict[str, Chunk],
    doc_by_id: dict[str, Document],
    mode: str,
) -> str:
    title = page.title.strip()
    page_type = normalize_page_type(page.page_type)
    if page_type == "term":
        page_type = "concept"
    page.page_type = page_type
    summary = extract_summary(frontmatter, body)
    if not summary_is_good(summary):
        summary = _rule_summary(title, page_type, body, title_set)
        if mode == "hybrid":
            summary = await _maybe_llm_summary(title, page_type, body, summary)
    summary = _link_known_terms(summary, title_set, title)
    related = _knowledge_related_titles(body, title_set, title)
    if len(related) < 3:
        related.extend(sorted(t for t in title_set if t != title and t not in related)[: 6 - len(related)])
    related = related[:8]
    source_notes = _source_lines(page.source_chunk_ids or [], chunk_by_id, doc_by_id)
    useful_body = _useful_body_notes(body, title, page_type)
    useful_body = _link_known_terms(useful_body, title_set, title)
    frontmatter = {
        **frontmatter,
        "id": frontmatter.get("id") or f"vkey-{page.slug}",
        "title": title,
        "slug": page.slug,
        "type": page_type,
        "display_type": display_type(page_type),
        "knowledge_base_id": page.knowledge_base_id,
        "source_chunk_ids": page.source_chunk_ids or frontmatter.get("source_chunk_ids") or [],
        "source_document_ids": frontmatter.get("source_document_ids") or _document_ids_for_chunks(page.source_chunk_ids or [], chunk_by_id),
        "confidence": frontmatter.get("confidence") or page.confidence_level or "medium",
        "confidence_score": frontmatter.get("confidence_score") or page.confidence or 0.66,
        "contested": bool(frontmatter.get("contested", page.contested)),
    }
    top_nav = _top_nav(page_type, related)
    content = _structured_body(title, page_type, summary, useful_body, related, source_notes, top_nav)
    return _frontmatter(frontmatter) + content


async def _maybe_llm_summary(title: str, page_type: str, body: str, fallback: str) -> str:
    try:
        router = ModelRouter()
        profile = router.select_for_role("json_extract")
        gateway = OpenAICompatibleGateway(timeout=45)
        prompt = (
            "请把下面知识页重写成 80-180 字中文 Wiki 摘要。"
            "要求：完整句，不照搬 OCR，不以省略号结尾；只输出摘要正文。\n\n"
            f"标题：{title}\n类型：{display_type(page_type)}\n内容：{body[:2400]}"
        )
        result = await gateway.chat(profile, prompt)
        text = str(result.get("text") or "").strip().strip("`")
        if summary_is_good(text):
            return text[:260]
    except Exception:
        return fallback
    return fallback


async def _rebuild_semantic_links_and_graph(db: AsyncSession, kb_id: str) -> None:
    layout_ids = (await db.execute(select(GraphLayout.id).where(GraphLayout.knowledge_base_id == kb_id))).scalars().all()
    if layout_ids:
        await db.execute(delete(GraphLayoutNode).where(GraphLayoutNode.layout_id.in_(layout_ids)))
    await db.execute(delete(GraphLayout).where(GraphLayout.knowledge_base_id == kb_id))
    await db.execute(delete(Relation).where(Relation.knowledge_base_id == kb_id))
    await db.execute(delete(WikiLink).where(WikiLink.knowledge_base_id == kb_id))
    from app.services.knowledge_builder import _build_layout, _build_links_relations_from_synced_pages

    chunks = (await db.execute(select(Chunk).where(Chunk.knowledge_base_id == kb_id))).scalars().all()
    pages = (
        await db.execute(
            select(WikiPage).where(
                WikiPage.knowledge_base_id == kb_id,
                WikiPage.page_type.not_in(["source", "query"]),
            )
        )
    ).scalars().all()
    pages = [page for page in pages if not is_source_like_page(page)]
    await _build_links_relations_from_synced_pages(db, kb_id, {page.relative_path: page for page in pages}, chunks)
    await _build_layout(db, kb_id)


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    match = FRONTMATTER_RE.match(text or "")
    if not match:
        return {}, text or ""
    try:
        parsed = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        parsed = {}
    return (parsed if isinstance(parsed, dict) else {}), text[match.end() :]


def extract_summary(frontmatter: dict[str, Any], body: str) -> str:
    if str(frontmatter.get("summary") or "").strip():
        return str(frontmatter.get("summary")).strip()
    section = _section_after_heading(body, "摘要") or _section_after_heading(body, "一句话总结")
    if section:
        for line in section.splitlines():
            if line.strip():
                return line.strip()[:500]
    for raw in body.splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and not line.startswith(">") and not line.startswith("- "):
            return _plain(line)[:500]
    return ""


def summary_is_good(summary: str) -> bool:
    text = _plain(summary)
    if len(text) < 40 or len(text) > 240:
        return False
    if text.endswith(("...", "…", "……", "待补充")):
        return False
    if OCRISH_RE.search(text):
        return False
    if text.count("，") + text.count("、") > 14 and "。" not in text[:180]:
        return False
    return True


def has_top_nav(body: str) -> bool:
    lines = [line.strip() for line in body.splitlines()[:8]]
    return any(line.startswith("> 类型：") for line in lines)


def _demote_page_to_source(page: WikiPage) -> None:
    frontmatter, body = parse_frontmatter(page.markdown)
    frontmatter["type"] = "source"
    frontmatter["display_type"] = "来源"
    frontmatter["semantic_demoted"] = True
    page.page_type = "source"
    page.frontmatter_json = _jsonable(frontmatter)
    page.lint_status = "source"
    page.markdown = _frontmatter(frontmatter) + body
    page.updated_at = now_utc()
    safe_write_wiki_file(page.knowledge_base_id, page.relative_path, page.markdown)


def _structured_body(
    title: str,
    page_type: str,
    summary: str,
    useful_body: str,
    related: list[str],
    source_notes: str,
    top_nav: str,
) -> str:
    related_lines = "\n".join(f"- [[{item}]]" for item in related) or "- 暂无稳定相关知识页。"
    if page_type == "topic":
        main = (
            "## 核心逻辑链\n\n"
            f"{_logic_chain(related)}\n\n"
            "## 关键观点\n\n"
            f"{useful_body}\n\n"
            "## 可执行方法\n\n"
            "- 把抽象判断沉淀为概念页。\n- 把可执行流程沉淀为 SOP。\n- 把可复用话术沉淀为模板。\n"
        )
    elif page_type == "concept":
        main = (
            "## 定义\n\n"
            f"{summary}\n\n"
            "## 为什么重要\n\n"
            f"{title} 帮助解释资料背后的机制，避免把知识库退化成原始截图或 OCR 片段堆叠。\n\n"
            "## 应用场景\n\n"
            "- 私域运营\n- 朋友圈营销\n- 用户互动\n- 成交转化\n\n"
            "## 方法或判断标准\n\n"
            f"{useful_body}\n"
        )
    elif page_type in {"playbook", "method"}:
        main = (
            "## 适用场景\n\n"
            f"{summary}\n\n"
            "## 操作步骤\n\n"
            f"{useful_body}\n\n"
            "## 判断标准\n\n"
            "- 对象、场景和下一步动作清晰。\n- 能降低用户理解成本或信任成本。\n- 能被复用、复盘或沉淀成模板。\n"
        )
    elif page_type == "template":
        main = (
            "## 使用场景\n\n"
            f"{summary}\n\n"
            "## 模板结构\n\n"
            "- 开场：点出用户熟悉的问题或场景。\n- 信任：说明为什么值得关注。\n- 价值：给出具体收益、案例或解决路径。\n- 行动：给出低压力的回复、咨询或领取动作。\n\n"
            "## 可替换变量\n\n"
            "- `{用户称呼}`\n- `{具体痛点}`\n- `{活动/服务}`\n- `{行动指令}`\n"
        )
    else:
        main = f"## 关键观点\n\n{useful_body}\n"
    if "## 摘要" not in main:
        summary_block = f"## 摘要\n\n{summary}\n\n"
    else:
        summary_block = ""
    return (
        f"# {title}\n\n"
        f"{top_nav}\n\n"
        f"{summary_block}"
        f"{main}\n\n"
        "## 相关概念\n\n"
        f"{related_lines}\n\n"
        "## 关键来源\n\n"
        f"{source_notes}\n\n"
        "## 待人工确认\n\n"
        "- 暂无。若后续 semantic lint 标记不确定项，请在 `derived/manual-review.md` 中处理。\n"
    )


def _top_nav(page_type: str, related: list[str]) -> str:
    top_related = "、".join(f"[[{item}]]" for item in related[:4]) or "暂无"
    return (
        f"> 类型：{display_type(page_type)}  \n"
        f"> 上级主题：[[私域运营]]  \n"
        f"> 相关概念：{top_related}  \n"
        "> 关键来源：见下方「关键来源」"
    )


def _rule_summary(title: str, page_type: str, body: str, title_set: set[str]) -> str:
    related = _knowledge_related_titles(body, title_set, title)[:4]
    related_text = "、".join(related) if related else "相关资料"
    if page_type == "concept":
        return f"{title} 是这批资料中用于解释 {related_text} 的核心概念。它帮助用户理解具体动作背后的心理机制、内容逻辑和转化条件，并为后续方法、SOP 与模板提供可追溯的判断依据。"
    if page_type == "topic":
        return f"{title} 汇总了多份原始资料中的共同主题，将零散截图和 chunk 重新整理为可阅读的知识结构。页面重点说明核心逻辑链、关键观点、可执行方法以及与 {related_text} 的关系。"
    if page_type in {"method", "playbook"}:
        return f"{title} 是面向实操场景的方法页，负责把原始资料中的动作、判断标准和复盘方式整理成可执行流程。它连接 {related_text}，用于指导用户稳定复用而不是照搬原始话术。"
    if page_type == "template":
        return f"{title} 用于沉淀可复用的话术、文案或结构模板。它基于原始资料提炼使用场景、组成模块和可替换变量，并通过 {related_text} 保持与上层概念和 SOP 的连接。"
    return f"{title} 是当前知识库中的中文语义知识页，负责把原始资料整理成人类可读、Agent 可用、可追溯的长期知识资产。"


def _useful_body_notes(body: str, title: str, page_type: str) -> str:
    lines: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(">") or line.startswith("---"):
            continue
        if is_source_like_name(line) or line.startswith("```"):
            continue
        if SOURCE_HEADING_RE.match(line) or RELATED_HEADING_RE.match(line):
            continue
        plain = _plain(line)
        if len(plain) < 8 or OCRISH_RE.search(plain):
            continue
        lines.append(plain)
        if len(lines) >= 4:
            break
    if lines:
        return "\n".join(f"- {line[:140]}" for line in lines)
    if page_type in {"method", "playbook"}:
        return "- 识别用户阶段。\n- 选择对应内容动作。\n- 执行后记录反馈。\n- 把可复用表达沉淀为模板。"
    return f"- 用 {title} 解释原始资料中的共性机制。\n- 把具体话术回收到关键来源，不混入概念定义。\n- 与相关知识页保持双链，方便问答和图谱推理。"


def _knowledge_related_titles(body: str, title_set: set[str], self_title: str) -> list[str]:
    found: list[str] = []
    for title in sorted(title_set, key=len, reverse=True):
        if title == self_title or is_source_like_name(title):
            continue
        if title in body:
            found.append(title)
    return found


def _link_known_terms(text: str, title_set: set[str], self_title: str) -> str:
    result = text
    for title in sorted(title_set, key=len, reverse=True):
        if title == self_title or is_source_like_name(title) or f"[[{title}]]" in result:
            continue
        pattern = re.compile(rf"(?<!\[\[)({re.escape(title)})(?![^\[]*\]\])")
        result = pattern.sub(r"[[\1]]", result, count=1)
    return result


def _source_lines(source_chunk_ids: list[str], chunk_by_id: dict[str, Chunk], doc_by_id: dict[str, Document]) -> str:
    grouped: dict[str, list[Chunk]] = {}
    for chunk_id in source_chunk_ids[:18]:
        chunk = chunk_by_id.get(chunk_id)
        if chunk:
            grouped.setdefault(chunk.document_id, []).append(chunk)
    lines: list[str] = []
    for doc_id, chunks in list(grouped.items())[:10]:
        doc = doc_by_id.get(doc_id)
        filename = doc.original_filename if doc else doc_id
        lines.append(f"- `raw/{filename}`\n  - 贡献：{_contribution_note(chunks)}")
    return "\n".join(lines) or "- `raw/未匹配来源`\n  - 贡献：等待重新编译或人工补充。"


def _contribution_note(chunks: list[Chunk]) -> str:
    text = " ".join(chunk.text for chunk in chunks[:4])
    checks = [
        (["改写", "素材库", "对比"], "支持文案拆解、模仿、改写和复盘方法。"),
        (["付费", "礼物", "成长", "投资"], "支持用户付费心理与付费理由包装。"),
        (["信任", "熟悉", "喜欢"], "支持信任建立和降低用户防备的判断。"),
        (["老用户", "任务宝", "裂变"], "支持老用户激活、裂变机制或活动宣发流程。"),
        (["IP", "定位", "人设"], "支持个人 IP、朋友圈定位和内容方向判断。"),
        (["朋友圈", "文案", "成交"], "支持朋友圈内容表达和成交转化逻辑。"),
    ]
    for needles, note in checks:
        if any(needle.lower() in text.lower() for needle in needles):
            return note
    return "提供该页面观点的原始证据，需要结合 chunk 内容回看。"


def _write_semantic_reports(kb_id: str, report: RepairReport, lint: dict[str, Any]) -> None:
    manual_lines = ["# Manual Review", ""]
    if report.manual_review:
        manual_lines.extend(f"- {item}" for item in report.manual_review)
    else:
        manual_lines.append("- 暂无需要人工确认的节点。")
    safe_write_wiki_file(kb_id, "derived/manual-review.md", "\n".join(manual_lines) + "\n")

    lines = [
        "# Semantic Repair Report",
        "",
        f"- Knowledge base: `{report.kb_title}`",
        f"- Scanned pages: {report.scanned_pages}",
        f"- Demoted source-like pages: {len(report.demoted_pages)}",
        f"- Repaired knowledge pages: {len(report.repaired_pages)}",
        "",
        "## Issues Before",
        "",
        *[f"- {key}: {value}" for key, value in sorted(report.issues_before.items())],
        "",
        "## Issues After",
        "",
        *[f"- {key}: {value}" for key, value in sorted(report.issues_after.items())],
        "",
        "## Demoted Pages",
        "",
        *[f"- {title}" for title in report.demoted_pages],
        "",
        "## Repaired Pages",
        "",
        *[f"- {title}" for title in report.repaired_pages],
        "",
    ]
    safe_write_wiki_file(kb_id, "derived/semantic-repair.md", "\n".join(lines) + "\n")
    _append_semantic_health(kb_id, lint)


def _append_semantic_health(kb_id: str, lint: dict[str, Any]) -> None:
    root = Path(get_settings().kb_data_dir) / kb_id
    health = root / "derived" / "health.md"
    current = health.read_text(encoding="utf-8", errors="ignore") if health.exists() else "# Wiki Health\n"
    marker = "\n## Semantic Lint\n"
    current = current.split(marker, 1)[0].rstrip()
    counts = lint.get("counts") or {}
    lines = [current, marker.strip(), ""]
    lines.extend(f"- {key}: {value}" for key, value in sorted(counts.items()))
    safe_write_wiki_file(kb_id, "derived/health.md", "\n".join(lines) + "\n")


def _issue_page_list(pages: list[WikiPage]) -> list[dict[str, str]]:
    return [{"page_id": page.id, "title": page.title, "relative_path": page.relative_path} for page in pages]


def _read_manual_review(kb_id: str) -> list[str]:
    path = Path(get_settings().kb_data_dir) / kb_id / "derived" / "manual-review.md"
    if not path.exists():
        return []
    return [line[2:].strip() for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.startswith("- ") and "暂无" not in line]


def _section_after_heading(body: str, heading: str) -> str:
    pattern = re.compile(rf"^##\s*{re.escape(heading)}\s*\n(.*?)(?=^##\s+|\Z)", re.M | re.S)
    match = pattern.search(body)
    return match.group(1).strip() if match else ""


def _section_text(body: str, heading_re: re.Pattern[str]) -> str:
    match = heading_re.search(body)
    if not match:
        return ""
    start = match.end()
    next_heading = re.search(r"^##\s+", body[start:], re.M)
    end = start + next_heading.start() if next_heading else len(body)
    return body[start:end].strip()


def _wikilink_targets(text: str) -> list[str]:
    return [match.group(1).strip() for match in WIKILINK_RE.finditer(text or "")]


def _resolve_target(target: str, page_by_slug: dict[str, WikiPage], page_by_title: dict[str, WikiPage]) -> WikiPage | None:
    return page_by_slug.get(slugify(target)) or page_by_title.get(target.strip().lower())


def _contains_known_concept(text: str, title_set: set[str], self_title: str) -> bool:
    return any(title != self_title and title in text for title in title_set)


def _body_missing_expected_links(body: str, title_set: set[str], self_title: str) -> bool:
    plain_body = body.replace("[[", "").replace("]]", "")
    if not _contains_known_concept(plain_body, title_set, self_title):
        return False
    return not WIKILINK_RE.search(body)


def _has_english_display(page: WikiPage) -> bool:
    return page.page_type in TYPE_DISPLAY and f"类型：{TYPE_DISPLAY[page.page_type]}" not in page.markdown


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\[\[([^|\]]+)\|?([^\]]+)?\]\]", lambda m: m.group(2) or m.group(1), text)).strip()


def _logic_chain(related: list[str]) -> str:
    if related:
        return " → ".join(f"[[{item}]]" for item in related[:6])
    return "[[个人IP定位]] → [[价值展示]] → [[信任距离]] → [[私聊互动]] → [[成交转化]]"


def _document_ids_for_chunks(chunk_ids: list[str], chunk_by_id: dict[str, Chunk]) -> list[str]:
    return sorted({chunk_by_id[cid].document_id for cid in chunk_ids if cid in chunk_by_id})


def _frontmatter(data: dict[str, Any]) -> str:
    return "---\n" + yaml.safe_dump(_jsonable(data), allow_unicode=True, sort_keys=False).strip() + "\n---\n\n"


def _as_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return [str(value).strip()]


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value
