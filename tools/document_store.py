"""
Document Store — Shared state for all uploaded documents.
Tools read from this store to access document text and metadata.
"""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber
from PIL import Image
import pytesseract
from pdf2image import convert_from_path

from agent.config import TESSERACT_CMD, OCR_LANGUAGES

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


@dataclass
class Document:
    doc_id: str
    filename: str
    text: str
    pages: int
    method: str  # native, ocr, hybrid


class DocumentStore:
    """Holds all uploaded documents in memory. Tools access this to read documents."""

    def __init__(self):
        self._docs: dict[str, Document] = {}

    def add_file(self, file_path: str | Path) -> Document:
        """Extract text from a file and add to the store."""
        file_path = Path(file_path)
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            text, pages, method = self._extract_pdf(file_path)
        elif suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
            text, pages, method = self._extract_image(file_path), 1, "ocr"
        else:
            raise ValueError(f"Unsupported: {suffix}")

        doc_id = hashlib.md5(text[:500].encode()).hexdigest()[:10]
        doc = Document(
            doc_id=doc_id,
            filename=file_path.name,
            text=text,
            pages=pages,
            method=method,
        )
        self._docs[doc_id] = doc
        return doc

    def get(self, doc_id: str) -> Document | None:
        return self._docs.get(doc_id)

    def get_all(self) -> list[Document]:
        return list(self._docs.values())

    def get_all_text(self) -> str:
        return "\n\n---\n\n".join(
            f"[Document: {d.filename}]\n{d.text}" for d in self._docs.values()
        )

    def count(self) -> int:
        return len(self._docs)

    def clear(self):
        self._docs.clear()

    def list_documents(self) -> list[dict]:
        return [
            {"doc_id": d.doc_id, "filename": d.filename, "pages": d.pages, "method": d.method, "chars": len(d.text)}
            for d in self._docs.values()
        ]

    def _extract_pdf(self, path: Path) -> tuple[str, int, str]:
        all_text = []
        ocr_count = 0
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if len(text.strip()) < 50:
                    text = self._ocr_page(path, i)
                    ocr_count += 1
                all_text.append(text)
        total = len(all_text)
        method = "native" if ocr_count == 0 else "ocr" if ocr_count == total else "hybrid"
        return "\n\n".join(all_text), total, method

    def _ocr_page(self, path: Path, page_num: int) -> str:
        images = convert_from_path(str(path), first_page=page_num + 1, last_page=page_num + 1, dpi=300)
        if not images:
            return ""
        img = images[0].convert("L").point(lambda p: 255 if p > 140 else 0)
        return pytesseract.image_to_string(img, lang=OCR_LANGUAGES)

    def _extract_image(self, path: Path) -> str:
        img = Image.open(path).convert("L").point(lambda p: 255 if p > 140 else 0)
        return pytesseract.image_to_string(img, lang=OCR_LANGUAGES)


# Global singleton — shared across all tools and the agent
store = DocumentStore()
