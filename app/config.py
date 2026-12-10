"""Application configuration via environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./data/docintel.db"
    redis_url: str = "redis://localhost:6379/0"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    embed_model: str = "nomic-embed-text"
    llm_mode: str = "ollama"  # ollama | fake
    ocr_engine: str = "ocrspace"  # ocrspace | oxr | paddle | rapidocr | tesseract
    ocr_escalation_enabled: bool = True
    ocr_escalation_engine: str = ""  # optional Tier 3 engine override (e.g. oxr, ocrspace, rapidocr)
    ocr_space_api_key: str = ""
    oxr_model_path: str = "./models/OXR-1.0"
    oxr_max_new_tokens: int = 2048

    api_key: str = "dev-secret-key-change-me"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,null"

    max_upload_mb: int = 200
    max_upload_files: int = 200
    max_pdf_pages: int = 2000
    ocr_timeout_sec: int = 60
    max_image_pixels: int = 100_000_000
    max_xlsx_uncompressed_ratio: int = 100
    max_xlsx_uncompressed_mb: int = 200
    upload_dir: str = "./data/uploads"
    amount_tolerance_pct: float = 0.005

    celery_task_always_eager: bool = False
    rate_limit_general_per_min: int = 600
    rate_limit_upload_per_min: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
