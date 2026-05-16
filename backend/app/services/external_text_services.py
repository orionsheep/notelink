from __future__ import annotations

import wave
import base64
import mimetypes
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError
from app.services.chunker import TextUnit


class OcrService:
    async def image_to_text(self, path: Path, source_type: str = "image_ocr", page: int | None = None) -> list[TextUnit]:
        settings = get_settings()
        if settings.notelink_mock_external_services:
            return self._mock_ocr(path, source_type, page)
        if settings.ocr_provider == "siliconflow":
            payload = await post_siliconflow_ocr(
                settings.siliconflow_base_url,
                settings.siliconflow_api_key,
                settings.ocr_model,
                path,
                source_type,
                page,
            )
            return units_from_cloud_payload(payload, source_type, page)
        key = settings.aliyun_ocr_api_key
        if not key or key in {"replace_me", "optional_replace_me", "xxx"}:
            raise ApiError(
                "PROCESSING_FAILED",
                "OCR provider aliyun 未配置真实 ALIYUN_OCR_API_KEY；可显式设置 NOTELINK_MOCK_EXTERNAL_SERVICES=1 跑 mock",
                500,
            )
        if not settings.aliyun_ocr_endpoint or settings.aliyun_ocr_endpoint in {"replace_me", "optional_replace_me", "xxx"}:
            raise ApiError("PROCESSING_FAILED", "OCR endpoint 未配置；请设置 ALIYUN_OCR_ENDPOINT 或使用 mock", 500)
        payload = await post_cloud_text_endpoint(
            settings.aliyun_ocr_endpoint,
            key,
            {
                "provider": settings.ocr_provider,
                "model": settings.ocr_model,
                "filename": path.name,
                "source_type": source_type,
                "page": page,
                "content_base64": base64.b64encode(path.read_bytes()).decode("ascii"),
            },
        )
        return units_from_cloud_payload(payload, source_type, page)

    def _mock_ocr(self, path: Path, source_type: str, page: int | None) -> list[TextUnit]:
        name = path.name.lower()
        if "blurred" in name or "low_contrast" in name:
            return [
                TextUnit(
                    text="低置信度 OCR：图像文字过于模糊，只能识别出 NoteLink、RAG、引用溯源 等少量关键词。",
                    source_type=source_type,
                    page_start=page,
                    page_end=page,
                    ocr_confidence=0.31,
                    bbox={"x": 0, "y": 0, "w": 300, "h": 160},
                )
            ]
        if "rotated" in name:
            return [
                TextUnit(
                    text="旋转图片 OCR：NoteLink 使用 OCR 把图片文字转成可引用 chunk，并保存置信度。",
                    source_type=source_type,
                    page_start=page,
                    page_end=page,
                    ocr_confidence=0.55,
                    bbox={"x": 12, "y": 20, "w": 420, "h": 220},
                )
            ]
        return [
            TextUnit(
                text=(
                    "NoteLink OCR printed note: RAG 负责从资料片段中检索证据并生成带引用回答。"
                    "知识图谱负责展示概念、关系和引用溯源。"
                ),
                source_type=source_type,
                page_start=page,
                page_end=page,
                ocr_confidence=0.93,
                bbox={"x": 10, "y": 12, "w": 640, "h": 360},
            )
        ]


class AsrService:
    async def audio_to_text(self, path: Path) -> list[TextUnit]:
        settings = get_settings()
        duration = audio_duration_seconds(path)
        if duration and duration > settings.max_audio_duration_minutes * 60:
            raise ApiError("FILE_TOO_LARGE", "音频不能超过 60 分钟")
        if settings.notelink_mock_external_services:
            return self._mock_asr(path, duration)
        if settings.asr_provider == "siliconflow":
            payload = await post_siliconflow_asr(
                settings.siliconflow_base_url,
                settings.siliconflow_api_key,
                settings.asr_model,
                path,
            )
            return units_from_cloud_payload(payload, "audio_transcript", None)
        key = settings.aliyun_asr_api_key
        if not key or key in {"replace_me", "optional_replace_me", "xxx"}:
            raise ApiError(
                "PROCESSING_FAILED",
                "ASR provider aliyun 未配置真实 ALIYUN_ASR_API_KEY；可显式设置 NOTELINK_MOCK_EXTERNAL_SERVICES=1 跑 mock",
                500,
            )
        if not settings.aliyun_asr_endpoint or settings.aliyun_asr_endpoint in {"replace_me", "optional_replace_me", "xxx"}:
            raise ApiError("PROCESSING_FAILED", "ASR endpoint 未配置；请设置 ALIYUN_ASR_ENDPOINT 或使用 mock", 500)
        payload = await post_cloud_text_endpoint(
            settings.aliyun_asr_endpoint,
            key,
            {
                "provider": settings.asr_provider,
                "model": settings.asr_model,
                "filename": path.name,
                "duration_seconds": duration,
                "content_base64": base64.b64encode(path.read_bytes()).decode("ascii"),
            },
        )
        return units_from_cloud_payload(payload, "audio_transcript", None)

    def _mock_asr(self, path: Path, duration: float | None) -> list[TextUnit]:
        if "noisy" in path.name.lower():
            raise ApiError("PROCESSING_FAILED", "ASR 失败：音频噪声过强，无法获得稳定转写")
        end = min(duration or 18.0, 30.0)
        return [
            TextUnit(
                text=(
                    "会议记录：NoteLink MVP 需要上传资料、生成 LLM Wiki、构建知识图谱，并用 RAG 问答返回引用。"
                    "资料不足的问题必须明确说明无法判断。"
                ),
                source_type="audio_transcript",
                time_start=0.0,
                time_end=end,
            )
        ]


def audio_duration_seconds(path: Path) -> float | None:
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as wav:
                frames = wav.getnframes()
                rate = wav.getframerate()
                return frames / float(rate or 1)
        except Exception:
            return None
    return None


async def post_cloud_text_endpoint(endpoint: str, api_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            endpoint,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
        )
    if response.status_code >= 400:
        raise ApiError("PROCESSING_FAILED", f"云端文本化服务失败: {response.text[:300]}", 500)
    data = response.json()
    if not isinstance(data, dict):
        raise ApiError("PROCESSING_FAILED", "云端文本化服务返回格式无效", 500)
    return data


async def post_siliconflow_ocr(
    base_url: str,
    api_key: str | None,
    model: str,
    path: Path,
    source_type: str,
    page: int | None,
) -> dict[str, Any]:
    if not api_key or api_key in {"replace_me", "optional_replace_me", "xxx"}:
        raise ApiError(
            "PROCESSING_FAILED",
            "OCR provider siliconflow 未配置真实 SILICONFLOW_API_KEY；可显式设置 NOTELINK_MOCK_EXTERNAL_SERVICES=1 跑 mock",
            500,
        )
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    content_base64 = base64.b64encode(path.read_bytes()).decode("ascii")
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "请 OCR 识别图片中的所有可读文字。只输出纯文本，不要解释；"
                            "保留重要术语、数字和表格文字。"
                        ),
                    },
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{content_base64}"}},
                ],
            }
        ],
        "temperature": 0,
        "max_tokens": 1024,
    }
    data = await post_siliconflow_json(base_url, api_key, "/chat/completions", payload)
    content = str(data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
    if not content:
        raise ApiError("VALIDATION_ERROR", "硅基流动 OCR 返回文本为空")
    return {
        "text": content,
        "source_type": source_type,
        "page": page,
        "ocr_confidence": 0.9,
    }


async def post_siliconflow_asr(base_url: str, api_key: str | None, model: str, path: Path) -> dict[str, Any]:
    if not api_key or api_key in {"replace_me", "optional_replace_me", "xxx"}:
        raise ApiError(
            "PROCESSING_FAILED",
            "ASR provider siliconflow 未配置真实 SILICONFLOW_API_KEY；可显式设置 NOTELINK_MOCK_EXTERNAL_SERVICES=1 跑 mock",
            500,
        )
    endpoint = f"{base_url.rstrip('/')}/audio/transcriptions"
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            with path.open("rb") as file_obj:
                response = await client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {api_key}"},
                    data={"model": model},
                    files={"file": (path.name, file_obj, mimetypes.guess_type(path.name)[0] or "application/octet-stream")},
                )
    except httpx.HTTPError as exc:
        raise ApiError("PROCESSING_FAILED", f"硅基流动 ASR 请求失败: {exc}", 500) from exc
    if response.status_code >= 400:
        raise ApiError("PROCESSING_FAILED", f"硅基流动 ASR 失败: {response.text[:300]}", 500)
    data = response.json()
    if not isinstance(data, dict):
        raise ApiError("PROCESSING_FAILED", "硅基流动 ASR 返回格式无效", 500)
    text = str(data.get("text") or "").strip()
    if not text:
        raise ApiError("VALIDATION_ERROR", "硅基流动 ASR 返回文本为空")
    return {"text": text}


async def post_siliconflow_json(base_url: str, api_key: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    endpoint = f"{base_url.rstrip('/')}{path}"
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(
                endpoint,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise ApiError("PROCESSING_FAILED", f"硅基流动文本化请求失败: {exc}", 500) from exc
    if response.status_code >= 400:
        raise ApiError("PROCESSING_FAILED", f"硅基流动文本化服务失败: {response.text[:300]}", 500)
    data = response.json()
    if not isinstance(data, dict):
        raise ApiError("PROCESSING_FAILED", "硅基流动文本化服务返回格式无效", 500)
    return data


def units_from_cloud_payload(payload: dict[str, Any], default_source_type: str, default_page: int | None) -> list[TextUnit]:
    raw_items = payload.get("segments") or payload.get("items")
    if not raw_items and payload.get("text"):
        raw_items = [payload]
    if not isinstance(raw_items, list):
        raise ApiError("PROCESSING_FAILED", "云端文本化服务没有返回 text/segments", 500)
    units: list[TextUnit] = []
    for index, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        units.append(
            TextUnit(
                text=text,
                source_type=str(item.get("source_type") or default_source_type),
                page_start=item.get("page_start") or item.get("page") or default_page,
                page_end=item.get("page_end") or item.get("page") or default_page,
                paragraph_start=item.get("paragraph_start") or index + 1,
                paragraph_end=item.get("paragraph_end") or index + 1,
                section_path=item.get("section_path"),
                ocr_confidence=item.get("ocr_confidence") or item.get("confidence"),
                time_start=item.get("time_start") or item.get("start_time"),
                time_end=item.get("time_end") or item.get("end_time"),
                bbox=item.get("bbox"),
            )
        )
    if not units:
        raise ApiError("VALIDATION_ERROR", "云端文本化结果为空")
    return units
