from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.schemas.ocr import (
    ErrorResponse,
    ImageOCRResponse,
    LanguagesResponse,
    PDFOCRResponse,
)
from app.services.ocr_service import OCRService

router = APIRouter(prefix="/ocr", tags=["OCR"])

ALLOWED_IMAGE_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/tiff",
    "image/bmp",
}
ALLOWED_PDF_TYPES = {"application/pdf"}


def get_ocr_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> OCRService:
    return OCRService(settings)


async def _read_and_validate_upload(
    file: UploadFile,
    allowed_types: set[str],
    max_mb: int,
    require_pdf_header: bool = False,
) -> bytes:
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"Unsupported media type '{file.content_type}'. "
                f"Allowed: {', '.join(sorted(allowed_types))}"
            ),
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    max_bytes = max_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds the maximum allowed size of {max_mb} MB.",
        )

    if require_pdf_header and not data.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not appear to be a valid PDF document.",
        )

    return data


@router.get(
    "/languages",
    response_model=LanguagesResponse,
    summary="List supported OCR languages",
    responses={503: {"model": ErrorResponse}},
)
async def get_supported_languages(
    service: Annotated[OCRService, Depends(get_ocr_service)],
) -> LanguagesResponse:
    """Return all installed Tesseract OCR languages available on this server."""
    return await run_in_threadpool(service.list_languages)


@router.post(
    "/image",
    response_model=ImageOCRResponse,
    status_code=status.HTTP_200_OK,
    summary="Extract text from an uploaded image",
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        415: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
async def ocr_image(
    service: Annotated[OCRService, Depends(get_ocr_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File(description="Image file (PNG, JPG, WEBP, TIFF)")],
    lang: Annotated[
        str,
        Query(
            min_length=2,
            max_length=50,
            description="Tesseract language codes joined by '+', e.g. 'khm+eng', 'khm', or 'eng'",
            examples=["khm+eng"],
        ),
    ] = "khm+eng",
) -> ImageOCRResponse:
    """Extract Khmer and/or English text from an uploaded image using Tesseract OCR."""
    file_bytes = await _read_and_validate_upload(
        file=file,
        allowed_types=ALLOWED_IMAGE_TYPES,
        max_mb=settings.max_file_size_mb,
    )
    return await run_in_threadpool(
        service.extract_text_from_image,
        file_bytes,
        file.filename or "uploaded_image",
        file.content_type or "application/octet-stream",
        lang,
    )


@router.post(
    "/pdf",
    response_model=PDFOCRResponse,
    status_code=status.HTTP_200_OK,
    summary="Extract text from a scanned PDF",
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        415: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
async def ocr_pdf(
    service: Annotated[OCRService, Depends(get_ocr_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File(description="Scanned PDF file")],
    lang: Annotated[
        str,
        Query(
            min_length=2,
            max_length=50,
            description="Tesseract language codes joined by '+'",
            examples=["khm+eng"],
        ),
    ] = "khm+eng",
    dpi: Annotated[
        int,
        Query(
            ge=72,
            le=600,
            description="Rendering DPI for PDF-to-image conversion (higher = sharper, slower)",
        ),
    ] = 250,
) -> PDFOCRResponse:
    """Convert each scanned PDF page to an image with pdf2image and extract text via Tesseract."""
    file_bytes = await _read_and_validate_upload(
        file=file,
        allowed_types=ALLOWED_PDF_TYPES,
        max_mb=settings.max_file_size_mb,
        require_pdf_header=True,
    )
    return await run_in_threadpool(
        service.extract_text_from_pdf,
        file_bytes,
        file.filename or "uploaded.pdf",
        lang,
        dpi,
    )