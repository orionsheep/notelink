from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class UserOut(BaseModel):
    id: str
    username: str
    name: str


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8)

    @field_validator("username")
    @classmethod
    def username_chars(cls, value: str) -> str:
        import re

        if not re.fullmatch(r"[A-Za-z0-9_@.+-]{3,32}", value):
            raise ValueError("用户名只允许字母、数字、下划线、短横线、@和.")
        return value


class LoginIn(BaseModel):
    username: str
    password: str


class KnowledgeBaseIn(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    tags: list[str] = Field(default_factory=list)
    color: str | None = None


class KnowledgeBasePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    tags: list[str] | None = None
    color: str | None = None


class KnowledgeBaseStats(BaseModel):
    document_count: int = 0
    chunk_count: int = 0
    concept_count: int = 0
    wiki_page_count: int = 0
    wiki_link_count: int = 0
    relation_count: int = 0
    graph_density: float = 0


class KnowledgeBaseOut(BaseModel):
    id: str
    title: str
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    color: str | None = None
    updated_at: datetime
    stats: KnowledgeBaseStats


class DocumentOut(BaseModel):
    id: str
    knowledge_base_id: str
    filename: str
    original_filename: str
    file_ext: str
    source_type: str
    size_bytes: int
    duration_seconds: float | None = None
    status: str
    error_message: str | None = None
    chunk_count: int
    concept_count: int
    relation_count: int
    created_at: datetime
    task_id: str | None = None


class ChunkOut(BaseModel):
    id: str
    chunk_index: int
    text: str
    page_start: int | None = None
    page_end: int | None = None
    paragraph_start: int | None = None
    paragraph_end: int | None = None
    section_path: str | None = None
    source_type: str | None = None
    ocr_confidence: float | None = None
    time_start: float | None = None
    time_end: float | None = None
    bbox: dict[str, Any] | None = None


class WikiCompileIn(BaseModel):
    mode: Literal["incremental", "repair", "full"] = "incremental"
    repair_links: bool = True


class QaIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=8, ge=1, le=20)


class ShareCreateIn(BaseModel):
    share_scope: Literal["kb_overview", "wiki_graph", "graph_only"] = "wiki_graph"
    title: str | None = None
    theme: Literal["default", "academic", "dark", "minimal"] = "default"
    expires_at: datetime | None = None
    password: str | None = Field(default=None, min_length=4, max_length=128)


class SharePatchIn(BaseModel):
    theme: Literal["default", "academic", "dark", "minimal"] | None = None
    expires_at: datetime | None = None
    password: str | None = Field(default=None, min_length=4, max_length=128)
    status: Literal["active", "disabled"] | None = None


class SharePasswordIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    share_nonce: str = Field(min_length=1, max_length=256)
