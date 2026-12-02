# Khmer & English OCR API (FastAPI)

A RESTful FastAPI service for extracting **Khmer (`khm`)** and **English (`eng`)** text from uploaded images and scanned PDF documents using **Tesseract OCR** (`pytesseract`) and **Poppler** (`pdf2image`).

## Features

- **`GET /ocr/languages`** — List supported and installed OCR languages (`khm`, `eng`).
- **`POST /ocr/image`** — Extract text from an uploaded image (`PNG`, `JPG`, `WEBP`, `TIFF`, `BMP`) with configurable `?lang=khm+eng`.
- **`POST /ocr/pdf`** — Convert scanned PDF pages to images and extract page-by-page + combined text (`?lang=khm+eng&dpi=250`).
- **Pydantic v2 Validation & Error Handling** — Validates file types (`415`), file size (`413`), empty/corrupt files & unsupported languages (`400`), query constraints (`422`), and missing system binaries (`503`).
- **Interactive Swagger UI** — Built-in testing at `/docs`.

---

## Project Structure

```text
FastApi_OCR/
├── app/
│   ├── core/
│   │   └── config.py        # Environment settings via pydantic-settings
│   ├── routers/
│   │   └── ocr.py           # APIRouter endpoints (/ocr/languages, /ocr/image, /ocr/pdf)
│   ├── schemas/
│   │   └── ocr.py           # Pydantic v2 response & error schemas
│   ├── services/
│   │   └── ocr_service.py   # pytesseract + pdf2image + Pillow OCR logic
│   └── main.py              # FastAPI application entry point
├── .env.example             # Environment variable template
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── README.md
```

---