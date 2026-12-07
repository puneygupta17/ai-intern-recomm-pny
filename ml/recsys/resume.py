"""PDF resume text extraction (FR-S-06, FR-E-09).

Works on bytes in memory: the caller (backend ResumeService) handles storage. The text is
returned to the caller for skill matching and must not be stored or logged (NFR-14).
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import pdfplumber

MAX_PAGES = 10
MIN_TEXT_CHARS = 20


class UnreadablePdf(Exception):
    """Corrupt PDF, or a PDF with no text layer (e.g. a scanned image)."""


@dataclass(frozen=True)
class PdfText:
    text: str
    page_count: int


def extract_pdf_text(data: bytes, max_pages: int = MAX_PAGES) -> PdfText:
    if not data.startswith(b"%PDF-"):
        raise UnreadablePdf("not a PDF file")
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
            text = "\n".join((page.extract_text() or "") for page in pdf.pages[:max_pages])
    except Exception as exc:  # pdfplumber/pdfminer raise many different exception types
        raise UnreadablePdf("could not parse PDF") from exc
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise UnreadablePdf("no text layer found (scanned PDFs are not supported)")
    return PdfText(text=text, page_count=page_count)
