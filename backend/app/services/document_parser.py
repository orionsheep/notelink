from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import fitz
from docx import Document as DocxDocument
from markdown_it import MarkdownIt

from app.core.errors import ApiError
from app.services.chunker import ChunkCandidate, TextUnit, split_units
from app.services.external_text_services import AsrService, OcrService

TEXT_EXTS = {".txt"}
MARKDOWN_EXTS = {".md", ".markdown"}
DOC_EXTS = {".doc", ".docx"}
PDF_EXTS = {".pdf"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac"}
SUPPORTED_EXTS = TEXT_EXTS | MARKDOWN_EXTS | DOC_EXTS | PDF_EXTS | IMAGE_EXTS | AUDIO_EXTS


def source_type_for_ext(ext: str) -> str:
    ext = ext.lower()
    if ext == ".pdf":
        return "pdf_text"
    if ext == ".docx":
        return "docx"
    if ext == ".doc":
        return "doc"
    if ext in MARKDOWN_EXTS:
        return "markdown"
    if ext == ".txt":
        return "txt"
    if ext in IMAGE_EXTS:
        return "image_ocr"
    if ext in AUDIO_EXTS:
        return "audio_transcript"
    return "unknown"


async def parse_file(path: Path, ext: str) -> tuple[list[ChunkCandidate], dict]:
    ext = ext.lower()
    units: list[TextUnit]
    metadata: dict = {}
    if ext in TEXT_EXTS:
        units = parse_txt(path)
    elif ext in MARKDOWN_EXTS:
        units = parse_markdown(path)
    elif ext == ".docx":
        units = parse_docx(path, "docx")
    elif ext == ".doc":
        converted = convert_doc(path)
        if converted.suffix.lower() == ".docx":
            units = parse_docx(converted, "doc")
        else:
            units = parse_txt(converted, "doc")
    elif ext == ".pdf":
        units, metadata = await parse_pdf(path)
    elif ext in IMAGE_EXTS:
        units = await OcrService().image_to_text(path, "image_ocr")
    elif ext in AUDIO_EXTS:
        units = await AsrService().audio_to_text(path)
    else:
        raise ApiError("UNSUPPORTED_FILE_TYPE", "当前文件格式不支持")
    chunks = split_units(units)
    if not chunks:
        raise ApiError("VALIDATION_ERROR", "文本为空，未能提取、识别或转写到可用文本")
    return chunks, metadata


def parse_txt(path: Path, source_type: str = "txt") -> list[TextUnit]:
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    if not text:
        return []
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    if len(paragraphs) == 1:
        paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
    return [
        TextUnit(text=paragraph, source_type=source_type, paragraph_start=index + 1, paragraph_end=index + 1)
        for index, paragraph in enumerate(paragraphs)
    ]


def parse_markdown(path: Path) -> list[TextUnit]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    MarkdownIt().parse(text)
    units: list[TextUnit] = []
    heading_stack: list[str] = []
    paragraph: list[str] = []
    paragraph_index = 0
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("#"):
            if paragraph:
                paragraph_index += 1
                units.append(
                    TextUnit(
                        text="\n".join(paragraph),
                        source_type="markdown",
                        section_path=" / ".join(heading_stack) or None,
                        paragraph_start=paragraph_index,
                        paragraph_end=paragraph_index,
                    )
                )
                paragraph = []
            level = len(line) - len(line.lstrip("#"))
            title = line.lstrip("#").strip()
            heading_stack = heading_stack[: level - 1] + [title]
        elif line:
            paragraph.append(line)
        elif paragraph:
            paragraph_index += 1
            units.append(
                TextUnit(
                    text="\n".join(paragraph),
                    source_type="markdown",
                    section_path=" / ".join(heading_stack) or None,
                    paragraph_start=paragraph_index,
                    paragraph_end=paragraph_index,
                )
            )
            paragraph = []
    if paragraph:
        paragraph_index += 1
        units.append(
            TextUnit(
                text="\n".join(paragraph),
                source_type="markdown",
                section_path=" / ".join(heading_stack) or None,
                paragraph_start=paragraph_index,
                paragraph_end=paragraph_index,
            )
        )
    return units


def parse_docx(path: Path, source_type: str) -> list[TextUnit]:
    doc = DocxDocument(str(path))
    units: list[TextUnit] = []
    paragraph_index = 0
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        paragraph_index += 1
        style = paragraph.style.name if paragraph.style else ""
        section = text if style.startswith("Heading") else None
        units.append(
            TextUnit(
                text=text,
                source_type=source_type,
                paragraph_start=paragraph_index,
                paragraph_end=paragraph_index,
                section_path=section,
            )
        )
    for table_index, table in enumerate(doc.tables, start=1):
        rows: list[str] = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            paragraph_index += 1
            units.append(
                TextUnit(
                    text="\n".join(rows),
                    source_type=source_type,
                    paragraph_start=paragraph_index,
                    paragraph_end=paragraph_index,
                    section_path=f"table_{table_index}",
                )
            )
    return units


def convert_doc(path: Path) -> Path:
    with tempfile.TemporaryDirectory(prefix="notelink-doc-") as tmp:
        tmp_path = Path(tmp)
        candidates: list[Path] = []
        for binary in ("soffice", "libreoffice"):
            try:
                subprocess.run(
                    [binary, "--headless", "--convert-to", "docx", "--outdir", str(tmp_path), str(path)],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=30,
                )
                candidates = list(tmp_path.glob("*.docx"))
                if candidates:
                    out = path.with_suffix(".converted.docx")
                    out.write_bytes(candidates[0].read_bytes())
                    return out
            except Exception:
                continue
        try:
            result = subprocess.run(
                ["textutil", "-convert", "txt", "-stdout", str(path)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            text = result.stdout.decode("utf-8", errors="ignore").strip()
            if text:
                out = path.with_suffix(".converted.txt")
                out.write_text(text, encoding="utf-8")
                return out
        except Exception as exc:
            raise ApiError("PROCESSING_FAILED", f"LibreOffice headless DOC 转换失败: {exc}", 500) from exc
    raise ApiError("PROCESSING_FAILED", "LibreOffice headless DOC 转换失败：没有生成 DOCX 或纯文本", 500)


async def parse_pdf(path: Path) -> tuple[list[TextUnit], dict]:
    units: list[TextUnit] = []
    metadata: dict = {}
    try:
        pdf = fitz.open(path)
    except Exception as exc:
        raise ApiError("PROCESSING_FAILED", f"PDF 解析失败: {exc}", 500) from exc
    metadata["page_count"] = pdf.page_count
    for page_index in range(pdf.page_count):
        page = pdf.load_page(page_index)
        text = page.get_text("text").strip()
        if text:
            units.extend(
                TextUnit(text=part.strip(), source_type="pdf_text", page_start=page_index + 1, page_end=page_index + 1)
                for part in text.split("\n\n")
                if part.strip()
            )
    if units:
        return units, metadata
    ocr_units: list[TextUnit] = []
    for page_index in range(pdf.page_count):
        page = pdf.load_page(page_index)
        pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        with tempfile.NamedTemporaryFile(prefix="notelink-pdf-page-", suffix=".png") as image_file:
            image_file.write(pixmap.tobytes("png"))
            image_file.flush()
            ocr_units.extend(await OcrService().image_to_text(Path(image_file.name), "pdf_ocr", page_index + 1))
    return ocr_units, metadata
