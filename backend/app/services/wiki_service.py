from __future__ import annotations

import re
from pathlib import Path

from app.core.config import get_settings


def kb_root(kb_id: str) -> Path:
    return Path(get_settings().kb_data_dir) / kb_id


def slugify(value: str) -> str:
    value = value.strip().lower()
    replacements = {
        "知识图谱": "knowledge-graph",
        "引用溯源": "citation-grounding",
        "检索增强生成": "rag",
        "向量检索": "semantic-search",
    }
    if value in replacements:
        return replacements[value]
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value)
    value = value.strip("-")
    return value or "page"


def initialize_wiki_directory(kb_id: str, title: str) -> Path:
    root = kb_root(kb_id)
    for child in [
        "raw/documents",
        "raw/extracted",
        "raw/images",
        "raw/audio",
        "raw/assets",
        "derived",
        "entities",
        "concepts",
        "topics",
        "methods",
        "people",
        "tools",
        "projects",
        "synthesis",
        "open-questions",
        "playbooks",
        "templates",
        "sources",
        "comparisons",
        "queries",
    ]:
        (root / child).mkdir(parents=True, exist_ok=True)
    schema = root / "SCHEMA.md"
    if not schema.exists():
        schema.write_text(
            "\n".join(
                [
                    f"# NoteLink Wiki Schema: {title}",
                    "",
                    "## Domain",
                    title,
                    "",
                    "## Conventions",
                    "- File names use lowercase kebab-case.",
                    "- Every page has YAML frontmatter.",
                    "- Every core page needs source_chunk_ids.",
                    "- raw/index.md lists every uploaded source document.",
                    "- raw/extracted/*.md stores normalized extracted text per document.",
                    "- sources/*.md are backend-owned internal source previews and are not Vkey pages.",
                    "- Vkey pages may live in any domain-appropriate folder except raw/, sources/, and derived/.",
                    "- Vkeys are synthesized knowledge pages; never create one Vkey per source by default.",
                    "- Wiki links use [[wikilink]] between Vkey pages.",
                    "- Page types must stay clean: topic = theme synthesis, concept = abstract definition, playbook = executable workflow, template = reusable copy or structure.",
                    "- Do not paste raw OCR fragments into concept summaries; move concrete scripts into templates or examples.",
                    "- Key sources must explain each source's contribution, not only list filenames.",
                    "",
                    "## Tag Taxonomy",
                    "- rag",
                    "- knowledge-graph",
                    "- citation",
                    "- ocr",
                    "- asr",
                    "- embedding",
                    "- wiki",
                    "- sharing",
                    "- security",
                    "- demo",
                    "",
                    "## Page Thresholds",
                    "Create pages for repeated or central concepts. Merge weak aliases.",
                    "",
                    "## Update Policy",
                    "Do not overwrite conflicting source claims silently; keep sources and confidence.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
    index = root / "index.md"
    if not index.exists():
        index.write_text(f"# {title}\n\nNo pages compiled yet.\n", encoding="utf-8")
    log = root / "log.md"
    if not log.exists():
        log.write_text("# Log\n\n", encoding="utf-8")
    return root


def safe_write_wiki_file(kb_id: str, relative_path: str, content: str) -> Path:
    root = kb_root(kb_id).resolve()
    path = (root / relative_path).resolve()
    if root not in path.parents and path != root:
        raise ValueError("Refusing to write outside WIKI_PATH")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
