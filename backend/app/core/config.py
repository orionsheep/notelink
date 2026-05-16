from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT_DEFAULT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT_DEFAULT / ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = "sqlite+aiosqlite:///./notelink-dev.db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "dev_only_change_me"
    access_token_expire_minutes: int = 1440
    project_root: str = Field(default=str(PROJECT_ROOT_DEFAULT))
    kb_data_dir: str = Field(default=str(PROJECT_ROOT_DEFAULT / "data" / "kbs"))

    model_router_config: str = Field(default=str(PROJECT_ROOT_DEFAULT / "config" / "model-router.yaml"))
    default_chat_profile: str = "chat.deepseek_v4_pro"
    default_extract_profile: str = "chat.deepseek_v4_pro"
    default_fast_profile: str = "chat.deepseek_v4_flash"
    default_embedding_profile: str = "embedding.qwen3_8b_4096"
    default_rerank_profile: str = "rerank.qwen3_8b"

    siliconflow_base_url: str = "https://api.siliconflow.cn/v1"
    siliconflow_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_api_key: str | None = None
    zhipu_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    zhipu_api_key: str | None = None

    chat_model: str = "deepseek-ai/DeepSeek-V4-Pro"
    extract_model: str = "deepseek-ai/DeepSeek-V4-Pro"
    fallback_chat_model: str = "deepseek-ai/DeepSeek-V4-Flash"
    embedding_model: str = "Qwen/Qwen3-Embedding-8B"
    embedding_dimensions: int = 4096
    rerank_model: str = "Qwen/Qwen3-Reranker-8B"

    ocr_provider: str = "siliconflow"
    ocr_model: str = "Qwen/Qwen3-VL-32B-Instruct"
    aliyun_ocr_api_key: str | None = None
    aliyun_ocr_endpoint: str | None = None
    asr_provider: str = "siliconflow"
    asr_model: str = "FunAudioLLM/SenseVoiceSmall"
    aliyun_asr_api_key: str | None = None
    aliyun_asr_endpoint: str | None = None

    max_file_size_mb: int = 20
    max_audio_size_mb: int = 100
    max_audio_duration_minutes: int = 60
    max_files_per_upload: int = 120
    max_documents_per_kb: int = 300
    default_top_k: int = 8
    graph_min_confidence: float = 0.45
    wiki_link_min_confidence: float = 0.45
    share_base_url: str = "http://localhost:5173"
    share_default_theme: str = "default"

    notelink_mock_model: bool = False
    notelink_mock_external_services: bool = False
    notelink_celery_eager: bool = False
    notelink_local_background_tasks: bool = True
    notelink_hermes_timeout_seconds: int = 240
    notelink_hermes_max_chunk_chars: int = 6000
    notelink_hermes_toolsets: str = "file,skills,todo"

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"

    @property
    def inline_processing_enabled(self) -> bool:
        """Permit synchronous document processing only for test/mock runs.

        Real OCR/ASR/model/Hermes work must be handled by Celery workers so
        upload and retry requests stay responsive.
        """

        return self.is_test or (
            self.notelink_celery_eager
            and self.notelink_mock_model
            and self.notelink_mock_external_services
        )

    @property
    def local_background_processing_enabled(self) -> bool:
        """Use a local subprocess worker in development when Celery is not required."""

        return (
            self.app_env != "production"
            and self.notelink_local_background_tasks
            and not self.inline_processing_enabled
        )

    @property
    def secure_cookies(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
