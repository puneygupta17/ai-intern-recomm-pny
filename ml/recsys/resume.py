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
# A gap wider than this share of the font size is a space. pdfplumber's fixed default (3 pt) glues words
# together in tightly set PDFs such as LaTeX resumes.
X_TOLERANCE_RATIO = 0.15


class UnreadablePdf(Exception):
    """Corrupt PDF, or a PDF with no text layer (e.g. a scanned image)."""


@dataclass(frozen=True)
class PdfText:
    text: str
    page_count: int


def _join(pages, use_text_flow: bool) -> str:
    return "\n".join(
        (page.extract_text(x_tolerance_ratio=X_TOLERANCE_RATIO, use_text_flow=use_text_flow) or "") for page in pages)


def extract_pdf_text(data: bytes, max_pages: int = MAX_PAGES) -> PdfText:
    if not data.startswith(b"%PDF-"):
        raise UnreadablePdf("not a PDF file")
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
            pages = pdf.pages[:max_pages]
            text = _join(pages, use_text_flow=False)
            # Reading across the page splits skills that wrap inside one column of a two-column resume.
            # The PDF's own writing order usually keeps columns apart, so search both readings.
            flow = _join(pages, use_text_flow=True)
            if flow != text:
                text = f"{text}\n\n{flow}"
    except Exception as exc:  # pdfplumber/pdfminer raise many different exception types
        raise UnreadablePdf("could not parse PDF") from exc
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise UnreadablePdf("no text layer found (scanned PDFs are not supported)")
    return PdfText(text=text, page_count=page_count)
