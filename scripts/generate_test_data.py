from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import struct
import subprocess
import wave
from datetime import datetime, timezone, timedelta
from pathlib import Path

from docx import Document
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "test_data" / "fixtures"
GENERATED = BASE / "generated"
EXISTING = BASE / "existing"
NEGATIVE = BASE / "negative"
EDGE = BASE / "edge"
EXPECTED = BASE / "expected"

FONT_CANDIDATES = [
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
]

NOW = datetime(2026, 5, 14, 10, 0, tzinfo=timezone(timedelta(hours=8)))


def ensure_dirs() -> None:
    for path in [GENERATED, EXISTING, NEGATIVE, EDGE, EXPECTED]:
        path.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def escape_pdf_text(value: str) -> str:
    # The simple PDF writer only targets ASCII text PDFs. Non-ASCII OCR cases
    # are covered by generated images and scanned PDFs.
    value = value.encode("ascii", errors="ignore").decode("ascii")
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_text_pdf(path: Path, title: str, pages: list[list[str]]) -> None:
    pdf_objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    next_obj_id = 4
    page_obj_ids: list[int] = []
    for page_lines in pages:
        commands = ["BT", "/F1 16 Tf", "72 760 Td", f"({escape_pdf_text(title)}) Tj"]
        commands.extend(["/F1 11 Tf", "0 -28 Td"])
        for line in page_lines:
            commands.append(f"({escape_pdf_text(line)}) Tj")
            commands.append("0 -17 Td")
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1")
        content_obj_id = next_obj_id
        next_obj_id += 1
        pdf_objects[content_obj_id] = (
            b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream"
        )
        page_obj_id = next_obj_id
        next_obj_id += 1
        pdf_objects[page_obj_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_obj_id} 0 R >>"
        ).encode("latin-1")
        page_obj_ids.append(page_obj_id)

    kids = " ".join(f"{obj_id} 0 R" for obj_id in page_obj_ids)
    pdf_objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_ids)} >>".encode(
        "latin-1"
    )

    body = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    max_obj_id = max(pdf_objects)
    for idx in range(1, max_obj_id + 1):
        obj = pdf_objects[idx]
        offsets.append(len(body))
        body.extend(f"{idx} 0 obj\n".encode("ascii"))
        body.extend(obj)
        body.extend(b"\nendobj\n")
    xref_offset = len(body)
    body.extend(f"xref\n0 {max_obj_id + 1}\n".encode("ascii"))
    body.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        body.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    body.extend(
        f"trailer\n<< /Size {max_obj_id + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
        )
    path.write_bytes(body)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for font_path in FONT_CANDIDATES:
        if Path(font_path).exists():
            try:
                return ImageFont.truetype(font_path, size=size, index=0)
            except Exception:
                continue
    return ImageFont.load_default()


def draw_wrapped_text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font, fill, width: int, line_gap: int = 12) -> None:
    x, y = xy
    line = ""
    for char in text:
        test = line + char
        bbox = draw.textbbox((x, y), test, font=font)
        if bbox[2] - bbox[0] > width and line:
            draw.text((x, y), line, font=font, fill=fill)
            y += font.size + line_gap
            line = char
        else:
            line = test
    if line:
        draw.text((x, y), line, font=font, fill=fill)


def create_ocr_image(path: Path, variant: str = "normal") -> None:
    bg = (250, 250, 246)
    fg = (22, 30, 42)
    if variant == "low_contrast":
        bg = (232, 232, 232)
        fg = (178, 178, 178)
    image = Image.new("RGB", (1400, 950), bg)
    draw = ImageDraw.Draw(image)
    title_font = load_font(48)
    body_font = load_font(34)
    draw.text((80, 70), "NoteLink OCR 测试页", font=title_font, fill=fg)
    body = (
        "RAG 资料问答流程包括问题向量化、Top-K 检索、Rerank 精排、"
        "引用溯源和资料不足判断。知识图谱展示概念、关系和来源证据。"
        "扫描版 PDF 与图片必须进入 OCR 流程，并保存页码、bbox 与置信度。"
    )
    draw_wrapped_text(draw, (85, 170), body, body_font, fg, width=1220)
    draw.rectangle((80, 620, 1320, 800), outline=(70, 90, 110), width=4)
    draw_wrapped_text(draw, (110, 650), "表格文字：source_type=image_ocr；expected_concepts=RAG, 知识图谱, 引用溯源", body_font, fg, 1140)
    if variant == "rotated":
        image = image.rotate(7, expand=True, fillcolor=(255, 255, 255))
    elif variant == "blurred":
        image = image.filter(ImageFilter.GaussianBlur(radius=2.2))
    path.parent.mkdir(parents=True, exist_ok=True)
    save_kwargs = {}
    if path.suffix.lower() in [".jpg", ".jpeg"]:
        save_kwargs["quality"] = 92
    image.save(path, **save_kwargs)


def create_docx(path: Path) -> None:
    doc = Document()
    doc.add_heading("NoteLink 大创项目资料测试 DOCX", 0)
    doc.add_paragraph("本文档用于验证 DOCX 正文段落、标题层级和表格文本解析。")
    doc.add_heading("1. 产品目标", level=1)
    doc.add_paragraph(
        "NoteLink 的目标是把分散资料转化为可信知识资产。系统通过 RAG、LLM Wiki、知识图谱和引用溯源，帮助用户复盘项目、学习资料和调研证据。"
    )
    doc.add_heading("2. 技术路线", level=1)
    doc.add_paragraph(
        "上传文件后，系统依次执行解析、OCR 或 ASR、文本切块、embedding、概念抽取、wiki 编译、link lint、图谱构建和资料问答。"
    )
    table = doc.add_table(rows=1, cols=4)
    hdr = table.rows[0].cells
    hdr[0].text = "模块"
    hdr[1].text = "输入"
    hdr[2].text = "输出"
    hdr[3].text = "验收点"
    rows = [
        ("OCR", "扫描 PDF/图片", "带页码和 bbox 的 chunk", "识别印刷体文字"),
        ("ASR", "普通话音频", "带时间戳的 chunk", "可回听定位"),
        ("RAG", "用户问题", "带引用回答", "资料外问题不编造"),
    ]
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = value
    doc.add_heading("3. 关键概念别名", level=1)
    doc.add_paragraph("RAG 与检索增强生成应归一化为同一概念；Knowledge Graph 与知识图谱应归一化为同一概念。")
    doc.save(path)


def create_audio_files() -> None:
    audio_text = (
        "NoteLink audio test. RAG answers must cite source chunks. "
        "Knowledge graph links concepts, wiki pages, and evidence. "
        "ASR chunks must keep start time and end time."
    )
    aiff_path = GENERATED / "07_asr_meeting_note.aiff"
    wav_path = GENERATED / "07_asr_meeting_note.wav"
    mp3_path = GENERATED / "08_asr_meeting_note.mp3"
    m4a_path = GENERATED / "09_asr_meeting_note.m4a"
    aac_path = GENERATED / "10_asr_meeting_note.aac"

    try:
        subprocess.run(["say", "-o", str(aiff_path), audio_text], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["ffmpeg", "-y", "-i", str(aiff_path), "-ar", "16000", "-ac", "1", str(wav_path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["ffmpeg", "-y", "-i", str(wav_path), str(mp3_path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["ffmpeg", "-y", "-i", str(wav_path), str(m4a_path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["ffmpeg", "-y", "-i", str(wav_path), str(aac_path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        aiff_path.unlink(missing_ok=True)
    except Exception:
        # Fallback: generate a simple WAV tone so upload and ASR failure handling
        # can still be tested even if macOS voices are unavailable.
        with wave.open(str(wav_path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            for n in range(16000 * 8):
                sample = int(12000 * math.sin(2 * math.pi * 440 * n / 16000))
                wav.writeframes(struct.pack("<h", sample))

    noise_path = NEGATIVE / "noisy_audio_should_fail_asr.wav"
    random.seed(42)
    with wave.open(str(noise_path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        for _ in range(16000 * 5):
            wav.writeframes(struct.pack("<h", random.randint(-28000, 28000)))


def create_sparse_wav(path: Path, minutes: int = 61) -> None:
    sample_rate = 16000
    channels = 1
    sampwidth = 2
    frames = minutes * 60 * sample_rate
    data_size = frames * channels * sampwidth
    byte_rate = sample_rate * channels * sampwidth
    block_align = channels * sampwidth
    header = (
        b"RIFF"
        + struct.pack("<I", 36 + data_size)
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, channels, sample_rate, byte_rate, block_align, sampwidth * 8)
        + b"data"
        + struct.pack("<I", data_size)
    )
    with path.open("wb") as f:
        f.write(header)
        f.truncate(len(header) + data_size)


def copy_existing_materials() -> list[dict]:
    sources = [
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/01_申报书与研究总案/NoteLink知脉图谱_项目申报研究与材料总案.docx"),
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/02_网站开发方案Spec/NoteLink知脉图谱_网站开发Spec文档.docx"),
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/03_调研与答辩材料/NoteLink知脉图谱_用户调研问卷与访谈方案.docx"),
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/03_调研与答辩材料/NoteLink知脉图谱_答辩路演与5天冲刺材料.docx"),
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/05_官方通知与原始模板/关于2026年大学生创新创业训练计划立项工作.pdf"),
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/05_官方通知与原始模板/河南省高等学校大学生创业项目申报表.doc"),
        Path("/Users/mychanging/Downloads/2026大创_知脉图谱_NoteLink_全套材料包/05_官方通知与原始模板/河南省高等学校大学生创新训练项目申报表.doc"),
    ]
    copied = []
    for source in sources:
        if source.exists():
            target = EXISTING / source.name
            shutil.copy2(source, target)
            copied.append({"source": str(source), "target": str(target.relative_to(ROOT))})

    for stale_doc in NEGATIVE.glob("*.doc"):
        stale_doc.unlink(missing_ok=True)
    return copied


def generate_core_files() -> None:
    write_text(
        GENERATED / "01_project_overview.md",
        """
        ---
        document_id: doc_generated_md_001
        ingested: 2026-05-14
        sha256: synthetic
        ---

        # NoteLink 项目总览

        NoteLink 是面向个人资料的可信知识资产化系统。它把上传资料转化为 LLM Wiki、知识图谱、资料问答和引用溯源。

        ## MVP 链路

        用户上传 DOCX、PDF、Markdown、TXT、图片和音频。系统会执行内容解析、OCR、ASR、chunk 切分、embedding、概念抽取、wiki 编译、link lint 和图谱构建。

        ## 关键关系

        - 向量检索是 RAG 的前置能力。
        - RAG 应用于资料问答。
        - 引用溯源约束回答不能编造。
        - LLM Wiki 是知识图谱的主要事实源。
        """,
    )
    write_text(
        GENERATED / "02_markdown_extension.markdown",
        """
        # Markdown 扩展名测试

        这个文件用于确认 `.markdown` 后缀和 `.md` 一样被接受。标题层级应进入 section_path。

        ## Link Builder

        Link Builder 需要同时抽取 wikilink 和 Markdown link，并将 canonical link 写入数据库。
        """,
    )
    write_text(
        GENERATED / "03_mvp_scope.txt",
        """
        NoteLink MVP 必须支持文本型 PDF、DOCX、Markdown、TXT、图片 OCR 和音频 ASR。

        MVP 暂不支持 PPT、PPTX、网页剪藏、代码仓库、数据集和视频解析。

        资料外问题应该返回：资料中没有足够信息判断。系统不得编造没有引用来源的结论。
        """,
    )
    create_docx(GENERATED / "04_docx_with_table.docx")
    write_text_pdf(
        GENERATED / "05_text_pdf_semantic_search.pdf",
        "NoteLink Text PDF Fixture",
        [
            [
                "Page 1: Semantic search converts each chunk into an embedding vector.",
                "RAG uses Top-K retrieval and reranking before the model answers.",
                "Every answer must cite source chunks from the current knowledge base.",
            ],
            [
                "Page 2: Graph nodes come from wiki pages and normalized concepts.",
                "Edges come from wiki links such as prerequisite, contains, contrasts, and applies_to.",
                "Deleting a document must remove chunks, relations, and stale citations.",
            ],
        ],
    )
    create_ocr_image(GENERATED / "06_ocr_printed_note.png", "normal")
    create_ocr_image(GENERATED / "06_ocr_printed_note.jpg", "normal")
    create_ocr_image(GENERATED / "06_ocr_printed_note.jpeg", "normal")
    create_ocr_image(GENERATED / "06_ocr_printed_note.webp", "normal")
    Image.open(GENERATED / "06_ocr_printed_note.png").save(GENERATED / "06_scanned_pdf_from_image.pdf", "PDF", resolution=150.0)
    create_audio_files()


def generate_edge_and_negative_files() -> None:
    write_text(
        EDGE / "duplicate_content_a.txt",
        "RAG 与检索增强生成是同一概念。向量检索是 RAG 的前置能力。引用溯源用于约束回答。",
    )
    write_text(
        EDGE / "duplicate_content_b.md",
        "# 重复内容\n\nrag 与 检索增强生成 是同一概念。向量 检索 是 RAG 的前置能力。引用溯源用于约束回答。",
    )
    write_text(
        EDGE / "mixed_language_aliases.md",
        """
        # Mixed Language Aliases

        Knowledge Graph should merge with 知识图谱.
        Retrieval Augmented Generation, RAG, and 检索增强生成 should merge.
        pgvector is a tool for vector search.
        """,
    )
    long_para = "文本切块需要尽量保持语义完整，并保留来源字段。RAG 需要 Top-K 检索、Rerank、引用溯源和资料不足策略。" * 80
    write_text(EDGE / "long_chunk_boundary.txt", long_para)
    write_text(EDGE / "tiny_fragments.txt", "RAG。\n\nOCR。\n\nASR。\n\n这些短碎片应合并到相邻 chunk。")
    write_text(EDGE / "中文 空格 文件名.txt", "文件名包含中文和空格，用于验证存储路径、下载名和引用展示。")
    write_text(EDGE / "UPPERCASE_EXTENSION.PDF", "%PDF-1.4\n% uppercase extension routing fixture\n")
    for i in range(1, 7):
        write_text(EDGE / "six_files_single_upload" / f"upload_{i}.txt", f"单次上传第 {i} 个文件，用于验证 MAX_FILES_PER_UPLOAD=5。")
    for i in range(1, 22):
        write_text(EDGE / "twenty_one_documents_kb" / f"doc_{i:02d}.txt", f"知识库第 {i} 个文档，用于验证单知识库 20 个文档建议上限。")

    create_ocr_image(EDGE / "rotated_ocr_text.jpg", "rotated")
    create_ocr_image(EDGE / "low_contrast_ocr_text.png", "low_contrast")
    create_ocr_image(EDGE / "blurred_ocr_text.png", "blurred")

    for name in ["empty.txt", "empty.pdf", "empty.wav"]:
        (NEGATIVE / name).write_bytes(b"")
    write_text(NEGATIVE / "corrupt_pdf.pdf", "This is not a valid PDF binary.")
    write_text(NEGATIVE / "unsupported_dataset.csv", "concept,relation\nRAG,applies_to QA\n")
    write_text(NEGATIVE / "unsupported_webpage.html", "<html><body>Web clipping is out of MVP scope.</body></html>")
    write_text(NEGATIVE / "unsupported_video.mp4", "fake video bytes")
    write_text(NEGATIVE / "unsupported_presentation.pptx", "fake pptx bytes")
    write_text(NEGATIVE / "wrong_extension_pdf_named_txt.txt", "%PDF-1.4\nThis tests extension-vs-mime handling.\n")

    with (NEGATIVE / "oversize_document_21mb.txt").open("wb") as f:
        f.truncate(21 * 1024 * 1024)
    wav_source = GENERATED / "07_asr_meeting_note.wav"
    if wav_source.exists():
        shutil.copy2(wav_source, NEGATIVE / "oversize_audio_101mb.wav")
        with (NEGATIVE / "oversize_audio_101mb.wav").open("ab") as f:
            f.truncate(101 * 1024 * 1024)
    create_sparse_wav(NEGATIVE / "duration_61min_silent.wav", minutes=61)


def build_expected_seed_dataset() -> None:
    concepts = [
        ("concept_rag", "RAG", "method", ["检索增强生成", "Retrieval Augmented Generation"], 8, 4, 9, 0.92),
        ("concept_vector_search", "向量检索", "method", ["semantic search", "vector search"], 7, 3, 8, 0.88),
        ("concept_pgvector", "pgvector", "tool", ["PostgreSQL vector"], 4, 2, 4, 0.62),
        ("concept_wiki", "LLM Wiki", "method", ["Markdown Wiki", "知识库编译层"], 7, 4, 8, 0.86),
        ("concept_graph", "知识图谱", "term", ["Knowledge Graph"], 9, 5, 10, 0.95),
        ("concept_citation", "引用溯源", "method", ["citation grounding"], 6, 4, 7, 0.84),
        ("concept_ocr", "OCR", "tool", ["文字识别"], 5, 3, 4, 0.66),
        ("concept_asr", "ASR", "tool", ["语音转写"], 5, 3, 4, 0.65),
        ("concept_chunk", "文本切块", "method", ["chunking"], 6, 4, 6, 0.78),
        ("concept_rerank", "Rerank", "method", ["精排"], 3, 2, 4, 0.56),
        ("concept_link_lint", "Link Lint", "method", ["链接校验"], 4, 2, 5, 0.64),
        ("concept_hermes", "Hermes Agent", "tool", ["Hermes"], 5, 2, 5, 0.68),
        ("concept_celery", "Celery", "tool", ["异步任务队列"], 3, 2, 3, 0.48),
        ("concept_share", "只读分享", "topic", ["share link"], 4, 2, 4, 0.58),
        ("concept_metrics", "知识资产统计", "metric", ["asset metrics"], 4, 3, 4, 0.6),
        ("concept_qa", "资料问答", "topic", ["source grounded QA"], 6, 4, 7, 0.82),
        ("concept_frontmatter", "Wiki Frontmatter", "term", ["YAML frontmatter"], 3, 2, 3, 0.46),
        ("concept_alias", "概念归一化", "method", ["alias merge"], 4, 2, 4, 0.59),
        ("concept_forceatlas2", "ForceAtlas2", "method", ["力导向布局"], 2, 1, 2, 0.34),
        ("concept_sigma", "Sigma.js", "tool", ["WebGL graph"], 2, 1, 2, 0.32),
        ("concept_model_router", "ModelRouter", "tool", ["模型路由"], 4, 2, 3, 0.52),
        ("concept_embedding_cache", "Embedding Cache", "term", ["向量缓存"], 3, 2, 3, 0.45),
        ("concept_insufficient", "资料不足策略", "method", ["insufficient answer"], 4, 3, 4, 0.6),
        ("concept_access_control", "知识库隔离", "topic", ["kb isolation"], 3, 2, 4, 0.55),
        ("concept_cleanup", "补偿清理任务", "method", ["cleanup_jobs"], 2, 1, 2, 0.31),
        ("concept_password_share", "分享密码", "term", ["password protected share"], 2, 1, 2, 0.3),
        ("concept_expiry", "分享有效期", "term", ["share expiry"], 2, 1, 2, 0.3),
        ("concept_health", "健康管理资料", "topic", ["health KB"], 2, 1, 1, 0.22),
        ("concept_course", "课程复习资料", "topic", ["exam review KB"], 2, 1, 1, 0.22),
        ("concept_startup", "大创项目资料", "topic", ["innovation project"], 5, 4, 5, 0.72),
    ]
    concept_objects = [
        {
            "id": cid,
            "knowledge_base_id": "kb_notelink_project",
            "canonical_name": display.lower().replace(" ", "-"),
            "display_name": display,
            "type": ctype,
            "summary": f"{display} 是 NoteLink 测试知识库中的核心概念，必须带来源 chunk。",
            "frequency": freq,
            "source_document_count": docs,
            "degree": degree,
            "weight": weight,
            "aliases": aliases,
        }
        for cid, display, ctype, aliases, freq, docs, degree, weight in concepts
    ]

    relations = [
        ("rel_001", "concept_vector_search", "concept_rag", "prerequisite", "向量检索是 RAG 的前置步骤。", 0.88),
        ("rel_002", "concept_rag", "concept_qa", "applies_to", "RAG 应用于资料问答。", 0.86),
        ("rel_003", "concept_citation", "concept_qa", "part_of", "引用溯源是问答结果的组成部分。", 0.82),
        ("rel_004", "concept_wiki", "concept_graph", "defines", "LLM Wiki 为图谱节点和边提供事实源。", 0.8),
        ("rel_005", "concept_link_lint", "concept_wiki", "applies_to", "Link Lint 用于检查 wiki 链接质量。", 0.76),
        ("rel_006", "concept_chunk", "concept_embedding_cache", "prerequisite", "chunk 内容 hash 是 embedding 复用的前提。", 0.7),
        ("rel_007", "concept_pgvector", "concept_vector_search", "example_of", "pgvector 是向量检索能力的存储实现。", 0.74),
        ("rel_008", "concept_ocr", "concept_chunk", "step_of", "OCR 输出进入 chunk 切分。", 0.72),
        ("rel_009", "concept_asr", "concept_chunk", "step_of", "ASR 输出进入带时间戳的 chunk。", 0.72),
        ("rel_010", "concept_alias", "concept_graph", "applies_to", "概念归一化减少图谱重复节点。", 0.69),
        ("rel_011", "concept_forceatlas2", "concept_graph", "applies_to", "ForceAtlas2 用于图谱布局。", 0.63),
        ("rel_012", "concept_sigma", "concept_graph", "applies_to", "Sigma.js 用于前端 WebGL 图谱渲染。", 0.62),
        ("rel_013", "concept_model_router", "concept_hermes", "applies_to", "ModelRouter 为 Hermes run 注入模型 profile。", 0.68),
        ("rel_014", "concept_celery", "concept_hermes", "applies_to", "Celery 调度 Hermes 长任务。", 0.61),
        ("rel_015", "concept_share", "concept_access_control", "contains", "只读分享需要独立的匿名访问边界。", 0.65),
        ("rel_016", "concept_password_share", "concept_share", "part_of", "分享密码是分享增强配置之一。", 0.6),
        ("rel_017", "concept_expiry", "concept_share", "part_of", "分享有效期是分享增强配置之一。", 0.6),
        ("rel_018", "concept_insufficient", "concept_qa", "applies_to", "资料不足策略约束问答不编造。", 0.81),
        ("rel_019", "concept_metrics", "concept_graph", "related_to", "统计指标展示图谱规模。", 0.55),
        ("rel_020", "concept_cleanup", "concept_access_control", "related_to", "补偿清理任务用于删除后的文件系统一致性。", 0.5),
        ("rel_021", "concept_frontmatter", "concept_wiki", "part_of", "Frontmatter 是 wiki 页面结构的一部分。", 0.66),
        ("rel_022", "concept_rerank", "concept_rag", "part_of", "Rerank 是 RAG 检索后的精排步骤。", 0.77),
        ("rel_023", "concept_startup", "concept_wiki", "applies_to", "大创资料会被编译为 LLM Wiki。", 0.58),
        ("rel_024", "concept_course", "concept_graph", "applies_to", "课程资料可生成复习知识图谱。", 0.52),
        ("rel_025", "concept_health", "concept_insufficient", "related_to", "健康资料场景必须避免专业建议编造。", 0.57),
        ("rel_026", "concept_graph", "concept_qa", "contrasts", "图谱用于探索关系，问答用于回答具体问题。", 0.64),
    ]

    docs = [
        ("doc_md_001", "01_project_overview.md", "markdown", "markdown", "ready"),
        ("doc_markdown_002", "02_markdown_extension.markdown", "markdown", "markdown", "ready"),
        ("doc_txt_001", "03_mvp_scope.txt", "txt", "txt", "ready"),
        ("doc_docx_001", "04_docx_with_table.docx", "docx", "docx", "ready"),
        ("doc_doc_001", "河南省高等学校大学生创新训练项目申报表.doc", "doc", "doc", "ready"),
        ("doc_pdf_text_001", "05_text_pdf_semantic_search.pdf", "pdf", "pdf_text", "ready"),
        ("doc_png_001", "06_ocr_printed_note.png", "png", "image_ocr", "ready"),
        ("doc_pdf_ocr_001", "06_scanned_pdf_from_image.pdf", "pdf", "pdf_ocr", "ready"),
        ("doc_audio_wav_001", "07_asr_meeting_note.wav", "wav", "audio_transcript", "ready"),
        ("doc_audio_mp3_001", "08_asr_meeting_note.mp3", "mp3", "audio_transcript", "ready"),
        ("doc_failed_ocr", "low_contrast_ocr_text.png", "png", "image_ocr", "failed"),
    ]

    chunks = []
    for index, (doc_id, filename, _ext, source_type, status) in enumerate(docs, start=1):
        if status == "failed":
            continue
        chunk = {
            "id": f"chk_{index:03d}",
            "knowledge_base_id": "kb_notelink_project",
            "document_id": doc_id,
            "chunk_index": 0,
            "text": f"{filename} 中说明 RAG、知识图谱、LLM Wiki、引用溯源和资料问答之间的关系。",
            "page_start": 1 if source_type in ["pdf_text", "pdf_ocr"] else None,
            "page_end": 1 if source_type in ["pdf_text", "pdf_ocr"] else None,
            "section_path": "MVP 链路" if source_type in ["markdown", "docx"] else None,
            "source_type": source_type,
            "ocr_confidence": 0.91 if source_type in ["image_ocr", "pdf_ocr"] else None,
            "time_start": 0.0 if source_type == "audio_transcript" else None,
            "time_end": 12.0 if source_type == "audio_transcript" else None,
            "bbox": "[80,170,1320,800]" if source_type == "image_ocr" else None,
            "token_count": 88,
            "content_hash": f"hash_chunk_{index:03d}",
        }
        chunks.append(chunk)

    wiki_pages = []
    for concept in concept_objects[:24]:
        slug = concept["canonical_name"].replace("/", "-")
        wiki_pages.append(
            {
                "id": "wiki_" + concept["id"].replace("concept_", ""),
                "knowledge_base_id": "kb_notelink_project",
                "concept_id": concept["id"],
                "title": concept["display_name"],
                "slug": slug,
                "page_type": concept["type"] if concept["type"] in ["topic", "method"] else "concept",
                "relative_path": f"concepts/{slug}.md",
                "source_chunk_ids": ["chk_001", "chk_004"],
                "confidence": min(0.95, concept["weight"]),
                "confidence_level": "high" if concept["weight"] >= 0.8 else "medium",
                "lint_status": "ok",
            }
        )

    seed = {
        "generated_at": NOW.isoformat(),
        "users": [
            {"id": "user_demo", "username": "notelink_demo", "name": "NoteLink 演示用户"},
            {"id": "user_other", "username": "notelink_other", "name": "跨用户隔离测试用户"},
        ],
        "knowledge_bases": [
            {"id": "kb_empty", "user_id": "user_demo", "title": "空知识库", "description": "验证空状态"},
            {"id": "kb_notelink_project", "user_id": "user_demo", "title": "NoteLink 大创项目资料", "description": "覆盖 Demo 主链路"},
            {"id": "kb_other_user", "user_id": "user_other", "title": "他人私有知识库", "description": "验证 FORBIDDEN"},
        ],
        "documents": [
            {
                "id": doc_id,
                "knowledge_base_id": "kb_notelink_project",
                "filename": filename,
                "file_ext": ext,
                "source_type": source_type,
                "status": status,
                "chunk_count": 1 if status == "ready" else 0,
                "error_message": "OCR 置信度过低，未生成可用文本" if status == "failed" else None,
            }
            for doc_id, filename, ext, source_type, status in docs
        ],
        "chunks": chunks,
        "concepts": concept_objects,
        "wiki_pages": wiki_pages,
        "wiki_links": [
            {
                "id": f"wikilink_{i:03d}",
                "knowledge_base_id": "kb_notelink_project",
                "source_page_id": "wiki_" + src.replace("concept_", ""),
                "target_page_id": "wiki_" + tgt.replace("concept_", ""),
                "target_slug": tgt.replace("concept_", "").replace("_", "-"),
                "anchor_text": relation_type,
                "link_type": "prerequisite" if relation_type == "prerequisite" else "mentions",
                "source_chunk_ids": ["chk_001"],
                "confidence": confidence,
                "is_broken": 0,
            }
            for i, (_rid, src, tgt, relation_type, _desc, confidence) in enumerate(relations, start=1)
            if src in [c["id"] for c in concept_objects[:24]] and tgt in [c["id"] for c in concept_objects[:24]]
        ],
        "relations": [
            {
                "id": rid,
                "knowledge_base_id": "kb_notelink_project",
                "source_concept_id": src,
                "target_concept_id": tgt,
                "relation_type": relation_type,
                "description": desc,
                "evidence_chunk_id": "chk_001",
                "confidence": confidence,
                "weight": round(confidence * 2, 2),
            }
            for rid, src, tgt, relation_type, desc, confidence in relations
        ],
        "qa_logs": [
            {
                "id": "qa_001",
                "knowledge_base_id": "kb_notelink_project",
                "question": "RAG 和知识图谱分别起什么作用？",
                "answer": "RAG 用于基于检索片段生成带引用回答；知识图谱用于展示 wiki 页面和概念之间的关系。",
                "cited_chunk_ids": ["chk_001", "chk_005"],
                "insufficient": 0,
            },
            {
                "id": "qa_002",
                "knowledge_base_id": "kb_notelink_project",
                "question": "这个项目能诊断疾病吗？",
                "answer": "资料中没有足够信息判断；NoteLink 只做资料整理和学习参考，不构成专业建议。",
                "cited_chunk_ids": ["chk_003"],
                "insufficient": 1,
            },
        ],
        "share_links": [
            {
                "id": "share_active_public",
                "knowledge_base_id": "kb_notelink_project",
                "share_token": "sh_public_demo",
                "share_scope": "wiki_graph",
                "theme": "academic",
                "status": "active",
                "view_count": 3,
            },
            {
                "id": "share_active_password",
                "knowledge_base_id": "kb_notelink_project",
                "share_token": "sh_password_demo",
                "share_scope": "graph_only",
                "theme": "dark",
                "status": "active",
                "password_hash": "argon2id_fixture_hash",
            },
            {
                "id": "share_expired",
                "knowledge_base_id": "kb_notelink_project",
                "share_token": "sh_expired_demo",
                "share_scope": "kb_overview",
                "status": "active",
                "expires_at": "2026-05-01T00:00:00+08:00",
            },
            {
                "id": "share_disabled",
                "knowledge_base_id": "kb_notelink_project",
                "share_token": "sh_disabled_demo",
                "share_scope": "wiki_graph",
                "status": "disabled",
                "disabled_at": "2026-05-14T09:00:00+08:00",
            },
        ],
        "processing_tasks": [
            {"id": "task_uploaded", "task_type": "document_pipeline", "status": "queued", "progress": 0},
            {"id": "task_parsing", "task_type": "document_pipeline", "status": "running", "progress": 18, "message": "正在解析文本"},
            {"id": "task_ocr", "task_type": "document_pipeline", "status": "running", "progress": 35, "message": "正在 OCR"},
            {"id": "task_asr", "task_type": "document_pipeline", "status": "running", "progress": 35, "message": "正在 ASR 转写"},
            {"id": "task_failed_model", "task_type": "wiki_compile", "status": "failed", "progress": 64, "error_message": "MODEL_ERROR"},
            {"id": "task_ready", "task_type": "graph_build", "status": "succeeded", "progress": 100},
        ],
        "cleanup_jobs": [
            {
                "id": "cleanup_doc_deleted",
                "user_id": "user_demo",
                "knowledge_base_id": "kb_notelink_project",
                "document_id": "doc_deleted",
                "job_type": "delete_document_files",
                "target_paths_json": ["data/kbs/kb_notelink_project/raw/documents/deleted.pdf"],
                "status": "pending",
            }
        ],
    }
    (EXPECTED / "notelink_seed_dataset.json").write_text(json.dumps(seed, ensure_ascii=False, indent=2), encoding="utf-8")


def build_acceptance_cases() -> None:
    cases = [
        ("AUTH-001", "注册合法用户", "username=notelink_demo_new,password>=8", "201/200，返回用户，不返回 token 明文"),
        ("AUTH-002", "注册非法用户名", "中文、空格、特殊符号、长度<3、长度>32", "VALIDATION_ERROR"),
        ("AUTH-003", "重复用户名", "username 已存在", "VALIDATION_ERROR 或 CONFLICT；不会新增用户"),
        ("AUTH-004", "未登录访问私有 API", "GET /api/kb", "UNAUTHORIZED"),
        ("KB-001", "创建知识库", "title 1-60 字", "首页可见，stats 初始为 0"),
        ("KB-002", "空知识库状态", "kb_empty", "提示上传资料，不显示空白图谱"),
        ("UPLOAD-001", "单次上传 5 个以内有效文件", "generated 目录 5 个文件", "创建 document 与 task，状态 uploaded"),
        ("UPLOAD-002", "单次上传 6 个文件", "edge/six_files_single_upload", "VALIDATION_ERROR，提示最多 5 个"),
        ("UPLOAD-003", "上传 unsupported 格式", "negative/*.csv/html/mp4/pptx", "UNSUPPORTED_FILE_TYPE"),
        ("UPLOAD-004", "上传空文件", "negative/empty.*", "VALIDATION_ERROR 或 文本为空"),
        ("UPLOAD-005", "上传超大文档", "negative/oversize_document_21mb.txt", "FILE_TOO_LARGE"),
        ("UPLOAD-006", "上传超大音频", "negative/oversize_audio_101mb.wav", "FILE_TOO_LARGE"),
        ("UPLOAD-007", "上传超过 60 分钟音频", "negative/duration_61min_silent.wav", "FILE_TOO_LARGE 或 VALIDATION_ERROR"),
        ("UPLOAD-009", "上传 legacy Word DOC", "existing/*.doc", "创建 document 和 task，进入 Word 解析流程"),
        ("PARSE-001", "DOCX 正文和表格解析", "04_docx_with_table.docx", "正文和表格均生成 chunk"),
        ("PARSE-001B", "DOC 正文解析", "existing/河南省高等学校大学生创新训练项目申报表.doc", "能提取正文；若底层转换失败，status=failed 且原因明确"),
        ("PARSE-002", "Markdown section_path", "01_project_overview.md", "chunk.section_path 包含标题层级"),
        ("PARSE-003", "文本 PDF 页码", "05_text_pdf_semantic_search.pdf", "chunk 保留 page_start/page_end"),
        ("OCR-001", "图片 OCR", "06_ocr_printed_note.png/jpg/jpeg/webp", "生成 image_ocr chunk，保留 confidence/bbox"),
        ("OCR-002", "扫描 PDF OCR", "06_scanned_pdf_from_image.pdf", "进入 ocr_processing，生成 pdf_ocr chunk"),
        ("OCR-003", "低质量 OCR", "edge/low_contrast_ocr_text.png", "低置信度标记或 failed 可重试"),
        ("ASR-001", "音频 ASR", "wav/mp3/m4a/aac", "生成 audio_transcript chunk，保留 time_start/time_end"),
        ("ASR-002", "噪声音频", "negative/noisy_audio_should_fail_asr.wav", "ASR 失败并记录原因"),
        ("EMBED-001", "同 content_hash 复用 embedding", "edge/duplicate_content_a/b", "只生成一个 embedding cache 记录"),
        ("SEARCH-001", "知识库内检索", "query=RAG", "Top-K chunk 来自当前 kb，score >= min_score"),
        ("SEARCH-002", "跨知识库隔离", "user_demo 查询 user_other kb", "FORBIDDEN 或检索结果为空且无串库"),
        ("CONCEPT-001", "概念去重", "RAG/检索增强生成/Retrieval Augmented Generation", "归一化为一个 concept"),
        ("CONCEPT-002", "概念类型覆盖", "seed concepts", "term/person/org/method/theory/tool/metric/topic/other 至少按枚举可处理"),
        ("WIKI-001", "Wiki 编译", "kb_notelink_project", "生成 index.md、>=20 wiki pages、每页有 frontmatter/source_chunk_ids"),
        ("WIKI-002", "Canonical link 去重", "同段 wikilink + markdown link", "wiki_links 只保存一条 canonical link"),
        ("WIKI-003", "Link lint", "断链/孤立页/无来源页", "返回 broken_links/orphan_pages/pages_without_sources"),
        ("GRAPH-001", "全局图谱", "mode=global", "返回 nodes/edges/layout/stats，节点<=500，边<=2000"),
        ("GRAPH-002", "局部图谱", "center_node_id=concept_rag", "返回一跳或两跳邻居"),
        ("GRAPH-003", "搜索补回非 Top-N 节点", "q=ForceAtlas2", "focused_node_id 命中，补回邻居"),
        ("GRAPH-004", "筛选低置信度边", "min_confidence=0.45", "confidence<0.45 默认隐藏"),
        ("QA-001", "资料内问题", "RAG 和知识图谱分别起什么作用？", "insufficient=false，至少 1 条 citation"),
        ("QA-002", "资料外问题", "能否诊断疾病/预测股票？", "insufficient=true，明确资料不足"),
        ("QA-003", "空问题/超长问题", "空字符串或 >500 字", "VALIDATION_ERROR"),
        ("SHARE-001", "公开分享", "sh_public_demo", "匿名可读，只返回 share-scoped 数据"),
        ("SHARE-002", "密码分享", "sh_password_demo", "未验证 PASSWORD_REQUIRED，正确密码写入 HttpOnly cookie"),
        ("SHARE-003", "过期分享", "sh_expired_demo", "SHARE_EXPIRED"),
        ("SHARE-004", "关闭分享", "sh_disabled_demo", "SHARE_DISABLED"),
        ("SHARE-005", "分享只读", "匿名访问上传/删除/重建接口", "禁止操作，无私有 API 调用"),
        ("DELETE-001", "删除文档", "删除 doc_pdf_text_001", "chunks/concepts/relations/citations/向量同步清理或标记失效"),
        ("DELETE-002", "删除知识库", "删除 kb_notelink_project", "关联数据删除，cleanup_jobs 记录文件清理"),
        ("TASK-001", "任务轮询", "processing_tasks 多状态", "progress/message/error_message 与状态一致"),
        ("MODEL-001", "模型失败重试", "task_failed_model", "保存 MODEL_ERROR，可重试，不进入 ready"),
        ("SEC-001", "CSRF", "POST/PATCH/DELETE 无 X-CSRF-Token", "403/UNAUTHORIZED，不执行写操作"),
    ]
    payload = [
        {"id": cid, "name": name, "data": data, "acceptance": acceptance}
        for cid, name, data, acceptance in cases
    ]
    (EXPECTED / "acceptance_cases.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_manifest(existing_copies: list[dict]) -> None:
    categories = []
    for category, directory in [
        ("generated_valid", GENERATED),
        ("existing_real_materials", EXISTING),
        ("edge_cases", EDGE),
        ("negative_cases", NEGATIVE),
        ("expected_structured_data", EXPECTED),
    ]:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                stat = path.stat()
                rel = path.relative_to(ROOT)
                entry = {
                    "category": category,
                    "path": str(rel),
                    "filename": path.name,
                    "extension": path.suffix.lower(),
                    "size_bytes": stat.st_size,
                    "sha256": sha256_file(path) if stat.st_size <= 150 * 1024 * 1024 else None,
                }
                if category == "generated_valid":
                    entry["expected"] = "上传成功并进入对应解析/OCR/ASR流程"
                elif category == "edge_cases":
                    entry["expected"] = "按边界规则处理，不崩溃，不串库，不重复生成核心对象"
                elif category == "negative_cases":
                    entry["expected"] = "被前端或后端拒绝，返回明确错误或进入 failed 且可查看原因"
                elif category == "existing_real_materials":
                    entry["expected"] = "真实 NoteLink 大创资料，可用于 Demo 正向链路"
                categories.append(entry)

    manifest = {
        "version": "2026-05-14",
        "root": str(BASE.relative_to(ROOT)),
        "source_existing_copies": existing_copies,
        "coverage_summary": {
            "valid_extensions": [".pdf", ".docx", ".doc", ".md", ".markdown", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".m4a", ".aac"],
            "negative_extensions": [".pptx", ".csv", ".html", ".mp4"],
            "source_types": ["pdf_text", "pdf_ocr", "docx", "doc", "markdown", "txt", "image_ocr", "audio_transcript"],
            "business_scenarios": ["大创项目资料", "课程复习", "健康资料边界", "分享只读", "跨用户隔离", "删除清理", "模型失败重试"],
        },
        "files": categories,
    }
    (BASE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    ensure_dirs()
    existing_copies = copy_existing_materials()
    generate_core_files()
    generate_edge_and_negative_files()
    build_expected_seed_dataset()
    build_acceptance_cases()
    build_manifest(existing_copies)


if __name__ == "__main__":
    main()
