from pydantic import BaseModel, ConfigDict, Field


class LanguageInfo(BaseModel):
    code: str = Field(..., description="Tesseract language code (e.g. 'khm', 'eng')")
    name: str = Field(..., description="Human-readable language name")


class LanguagesResponse(BaseModel):
    default_combination: str = Field(..., examples=["khm+eng"])
    total_available: int
    installed_languages: list[LanguageInfo]


class ImageOCRResponse(BaseModel):
    filename: str
    content_type: str
    languages_used: str = Field(..., examples=["khm+eng"])
    character_count: int = Field(..., ge=0)
    line_count: int = Field(..., ge=0)
    processing_time_ms: float = Field(..., ge=0)
    extracted_text: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "filename": "sample_khmer.png",
                "content_type": "image/png",
                "languages_used": "khm+eng",
                "character_count": 42,
                "line_count": 2,
                "processing_time_ms": 385.4,
                "extracted_text": "សួស្តី FastAPI\nHello fastapi",
            }
        }
    )


class PDFPageResult(BaseModel):
    page_number: int = Field(..., ge=1)
    character_count: int = Field(..., ge=0)
    extracted_text: str


class PDFOCRResponse(BaseModel):
    filename: str
    total_pages: int = Field(..., ge=1)
    dpi_used: int = Field(..., ge=72, le=600)
    languages_used: str = Field(..., examples=["khm+eng"])
    processing_time_ms: float = Field(..., ge=0)
    pages: list[PDFPageResult]
    full_text: str


class ErrorResponse(BaseModel):
    detail: str