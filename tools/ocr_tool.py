"""
OCR Tool — The agent calls this to extract text from uploaded documents.
Supports native PDFs and scanned images (Tesseract OCR, English + German).
"""

import logging
from pathlib import Path

import pdfplumber
from PIL import Image
from pdf2image import convert_from_path
import pytesseract

from agent.config import TESSERACT_CMD, OCR_LANGUAGES

logger = logging.getLogger(__name__)
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def extract_text_from_file(file_path: str) -> dict:
    """
    Extract text from a PDF or image file.
    Returns dict with: text, pages, method, total_chars
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _extract_from_pdf(path)
    elif suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
        return _extract_from_image(path)
    else:
        return {"text": "", "pages": 0, "method": "unsupported", "total_chars": 0,
                "error": f"Unsupported file type: {suffix}"}


def _extract_from_pdf(file_path: Path) -> dict:
    all_text = []
    ocr_pages = 0
    native_pages = 0

    with pdfplumber.open(file_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if len(text.strip()) < 50:
                text = _ocr_page(file_path, i)
                ocr_pages += 1
            else:
                native_pages += 1
            all_text.append(text)

    combined = "\n\n".join(all_text)
    method = "native" if ocr_pages == 0 else "ocr" if native_pages == 0 else "hybrid"

    return {
        "text": combined,
        "pages": len(all_text),
        "method": method,
        "total_chars": len(combined),
        "filename": file_path.name,
    }


def _extract_from_image(file_path: Path) -> dict:
    image = Image.open(file_path).convert("L")
    threshold = 140
    image = image.point(lambda p: 255 if p > threshold else 0)
    text = pytesseract.image_to_string(image, lang=OCR_LANGUAGES)

    return {
        "text": text,
        "pages": 1,
        "method": "ocr",
        "total_chars": len(text),
        "filename": file_path.name,
    }


def _ocr_page(file_path: Path, page_number: int) -> str:
    images = convert_from_path(
        str(file_path), first_page=page_number + 1,
        last_page=page_number + 1, dpi=300,
    )
    if not images:
        return ""
    image = images[0].convert("L")
    image = image.point(lambda p: 255 if p > 140 else 0)
    return pytesseract.image_to_string(image, lang=OCR_LANGUAGES)
