from fastapi import FastAPI

from app.core.config import get_settings
from app.routers import ocr

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "RESTful API for extracting Khmer and English text from uploaded images "
        "and scanned PDFs using Tesseract OCR and pdf2image."
    ),
)

app.include_router(ocr.router)


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "status": "running",
    }