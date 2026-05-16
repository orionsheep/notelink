from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any


@dataclass
class TextUnit:
    text: str
    source_type: str
    page_start: int | None = None
    page_end: int | None = None
    paragraph_start: int | None = None
    paragraph_end: int | None = None
    section_path: str | None = None
    ocr_confidence: float | None = None
    time_start: float | None = None
    time_end: float | None = None
    bbox: dict[str, Any] | None = None


@dataclass
class ChunkCandidate(TextUnit):
    chunk_index: int = 0
    char_start: int | None = None
    char_end: int | None = None
    token_count: int | None = None
    content_hash: str = ""


def content_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text.strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def split_units(units: list[TextUnit], target_chars: int = 850, max_chars: int = 1200) -> list[ChunkCandidate]:
    chunks: list[ChunkCandidate] = []
    pending: list[TextUnit] = []
    pending_len = 0

    def flush() -> None:
        nonlocal pending, pending_len
        if not pending:
            return
        text = "\n\n".join(unit.text.strip() for unit in pending if unit.text.strip()).strip()
        if not text:
            pending = []
            pending_len = 0
            return
        first = pending[0]
        last = pending[-1]
        chunks.append(
            ChunkCandidate(
                text=text,
                source_type=first.source_type,
                page_start=first.page_start,
                page_end=last.page_end or first.page_end,
                paragraph_start=first.paragraph_start,
                paragraph_end=last.paragraph_end or first.paragraph_end,
                section_path=first.section_path,
                ocr_confidence=_avg([unit.ocr_confidence for unit in pending]),
                time_start=first.time_start,
                time_end=last.time_end or first.time_end,
                bbox=first.bbox,
                chunk_index=len(chunks),
                char_start=0,
                char_end=len(text),
                token_count=max(1, len(text) // 2),
                content_hash=content_hash(text),
            )
        )
        pending = []
        pending_len = 0

    for unit in units:
        for part in _split_long_text(unit.text, max_chars):
            unit_part = TextUnit(
                text=part,
                source_type=unit.source_type,
                page_start=unit.page_start,
                page_end=unit.page_end,
                paragraph_start=unit.paragraph_start,
                paragraph_end=unit.paragraph_end,
                section_path=unit.section_path,
                ocr_confidence=unit.ocr_confidence,
                time_start=unit.time_start,
                time_end=unit.time_end,
                bbox=unit.bbox,
            )
            part_len = len(part.strip())
            if part_len < 30 and pending:
                pending.append(unit_part)
                pending_len += part_len
                continue
            if pending_len + part_len > target_chars:
                flush()
            pending.append(unit_part)
            pending_len += part_len
    flush()
    for index, chunk in enumerate(chunks):
        chunk.chunk_index = index
    return chunks


def _split_long_text(text: str, max_chars: int) -> list[str]:
    text = text.strip()
    if len(text) <= max_chars:
        return [text] if text else []
    sentences = re.split(r"(?<=[。！？.!?])\s+", text)
    parts: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                parts.append(current.strip())
                current = ""
            parts.extend(sentence[i : i + max_chars] for i in range(0, len(sentence), max_chars))
            continue
        if len(current) + len(sentence) + 1 > max_chars:
            parts.append(current.strip())
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        parts.append(current.strip())
    return parts


def _avg(values: list[float | None]) -> float | None:
    clean = [value for value in values if value is not None]
    return round(sum(clean) / len(clean), 3) if clean else None

