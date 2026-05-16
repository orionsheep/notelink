from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app.services.wiki_service import initialize_wiki_directory, kb_root


def safe_filename(name: str) -> str:
    name = re.sub(r"[\\/]+", "_", name.strip())
    return name or "upload.bin"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def store_upload(kb_id: str, filename: str, content: bytes, source_type: str) -> Path:
    root = initialize_wiki_directory(kb_id, "NoteLink Knowledge Base")
    if source_type == "image_ocr":
        folder = root / "raw" / "images"
    elif source_type == "audio_transcript":
        folder = root / "raw" / "audio"
    else:
        folder = root / "raw" / "documents"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / safe_filename(filename)
    if path.exists():
        stem = path.stem
        suffix = path.suffix
        path = folder / f"{stem}-{hashlib.sha1(content).hexdigest()[:8]}{suffix}"
    path.write_bytes(content)
    return path

