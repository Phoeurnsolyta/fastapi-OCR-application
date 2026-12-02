import io
import time

from fastapi import HTTPException, status
from pdf2image import convert_from_bytes
from pdf2image.exceptions import (
    PDFInfoNotInstalledError,
    PDFPageCountError,
    PDFSyntaxError,
)
from PIL import Image, ImageOps, UnidentifiedImageError
import pytesseract
from pytesseract import TesseractError, TesseractNotFoundError

from app.core.config import Settings
from app.schemas.ocr import (
    ImageOCRResponse,
    LanguageInfo,
    LanguagesResponse,
    PDFOCRResponse,
    PDFPageResult,
)

LANGUAGE_DISPLAY_NAMES: dict[str, str] = {
    "khm": "Khmer",
    "eng": "English",
}


class OCRService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

    def _get_installed_lang_codes(self) -> list[str]:
        try:
            langs = pytesseract.get_languages(config="")
            return sorted(code for code in langs if code in LANGUAGE_DISPLAY_NAMES)
        except TesseractNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Tesseract OCR binary not found. Check TESSERACT_CMD or system PATH.",
            ) from exc

    def list_languages(self) -> LanguagesResponse:
        codes = self._get_installed_lang_codes()
        languages = [
            LanguageInfo(
                code=code,
                name=LANGUAGE_DISPLAY_NAMES[code],
            )
            for code in codes
        ]
        return LanguagesResponse(
            default_combination=self.settings.default_ocr_lang,
            total_available=len(languages),
            installed_languages=languages,
        )

    def validate_languages(self, lang_param: str) -> str:
        requested = list(
            dict.fromkeys(
                part.strip() for part in lang_param.split("+") if part.strip()
            )
        )
        if not requested:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Query parameter 'lang' cannot be empty. Example: 'khm+eng'.",
            )

        installed = set(self._get_installed_lang_codes())
        missing = [code for code in requested if code not in installed]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Unsupported or missing OCR language(s): {', '.join(missing)}. "
                    f"Available: {', '.join(sorted(installed))}"
                ),
            )
        return "+".join(requested)

    def extract_text_from_image(
        self,
        file_bytes: bytes,
        filename: str,
        content_type: str,
        lang: str,
    ) -> ImageOCRResponse:
        validated_lang = self.validate_languages(lang)
        start = time.perf_counter()

        try:
            with Image.open(io.BytesIO(file_bytes)) as img:
                # Fix orientation for mobile camera photos with EXIF rotation tags
                img = ImageOps.exif_transpose(img)
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                text = pytesseract.image_to_string(img, lang=validated_lang).strip()
        except UnidentifiedImageError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted image file. Upload a valid PNG, JPG, WEBP, or TIFF image.",
            ) from exc
        except TesseractNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Tesseract OCR binary not found.",
            ) from exc
        except TesseractError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Tesseract OCR processing failed: {exc}",
            ) from exc

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        lines = [line for line in text.splitlines() if line.strip()]

        return ImageOCRResponse(
            filename=filename,
            content_type=content_type,
            languages_used=validated_lang,
            character_count=len(text),
            line_count=len(lines),
            processing_time_ms=elapsed_ms,
            extracted_text=text,
        )

    def extract_text_from_pdf(
        self,
        file_bytes: bytes,
        filename: str,
        lang: str,
        dpi: int,
    ) -> PDFOCRResponse:
        validated_lang = self.validate_languages(lang)
        start = time.perf_counter()

        try:
            images = convert_from_bytes(
                file_bytes,
                dpi=dpi,
                poppler_path=self.settings.poppler_path or None,
            )
        except PDFInfoNotInstalledError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Poppler is not installed or POPPLER_PATH is misconfigured.",
            ) from exc
        except (PDFPageCountError, PDFSyntaxError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted PDF file.",
            ) from exc

        if not images:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded PDF contains no renderable pages.",
            )

        page_results: list[PDFPageResult] = []
        try:
            for idx, page_img in enumerate(images, start=1):
                page_text = pytesseract.image_to_string(
                    page_img, lang=validated_lang
                ).strip()
                page_results.append(
                    PDFPageResult(
                        page_number=idx,
                        character_count=len(page_text),
                        extracted_text=page_text,
                    )
                )
        except TesseractError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Tesseract OCR failed while processing PDF: {exc}",
            ) from exc

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        full_text = "\n\n--- Page Break ---\n\n".join(
            p.extracted_text for p in page_results if p.extracted_text
        )

        return PDFOCRResponse(
            filename=filename,
            total_pages=len(page_results),
            dpi_used=dpi,
            languages_used=validated_lang,
            processing_time_ms=elapsed_ms,
            pages=page_results,
            full_text=full_text,
        )