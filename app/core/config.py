from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Khmer & English OCR API"
    app_version: str = "1.0.0"
    tesseract_cmd: str | None = None
    poppler_path: str | None = None
    max_file_size_mb: int = 10
    default_ocr_lang: str = "khm+eng"
    default_pdf_dpi: int = 250

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()