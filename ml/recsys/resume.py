"""PDF resume text extraction (FR-S-06, FR-E-09).

Works on bytes in memory: the caller (backend ResumeService) handles storage. The text is
returned to the caller for skill matching and must not be stored or logged (NFR-14).

The PDF is parsed in a child process (pdf_worker) that is killed if it takes too long or uses too much memory,
because an uploaded file cannot be trusted to finish.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

MAX_PAGES = 10
MIN_TEXT_CHARS = 20
MAX_TEXT_CHARS = 60_000  # per reading of the pages; a dense ten-page resume is about 50,000
PARSE_TIMEOUT_SECONDS = 20
PARSE_MEMORY_MB = 200  # the whole child process; Render's free plan has 512 MB for everything
MAX_PARALLEL_PARSES = 1  # per server process
MAX_PARSE_REQUESTS = 4  # one being read and three waiting; each waiting request ties up a server thread
BUSY_WAIT_SECONDS = 5

_WORKER = Path(__file__).with_name("pdf_worker.py")
_slots = threading.BoundedSemaphore(MAX_PARALLEL_PARSES)
_queue = threading.BoundedSemaphore(MAX_PARSE_REQUESTS)


class UnreadablePdf(Exception):
    """Corrupt PDF, or a PDF with no text layer (e.g. a scanned image)."""


class PdfTooComplex(UnreadablePdf):
    """Reading the PDF passed the time or memory limit."""


class PdfParserBusy(Exception):
    """Other PDFs are being read; try again shortly."""


@dataclass(frozen=True)
class PdfText:
    text: str
    page_count: int


def _run_worker(data: bytes, max_pages: int, timeout: float, memory_mb: int) -> subprocess.CompletedProcess:
    """Wait for a parser slot, then read the PDF in a child process."""
    if not _slots.acquire(timeout=BUSY_WAIT_SECONDS):
        raise PdfParserBusy("too many PDFs are being read")
    try:
        # -I: the worker must not import from the current directory or from PYTHONPATH.
        command = [sys.executable, "-I", str(_WORKER), str(max_pages), str(MAX_TEXT_CHARS), str(memory_mb),
                   str(int(timeout) + 1)]
        # stderr is dropped: parser warnings can quote the resume's text (NFR-14).
        return subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=timeout, check=False)  # kills the child on timeout
    except subprocess.TimeoutExpired:
        raise PdfTooComplex("reading the PDF took too long") from None
    finally:
        _slots.release()


def extract_pdf_text(data: bytes, max_pages: int = MAX_PAGES, timeout: float = PARSE_TIMEOUT_SECONDS,
                     memory_mb: int = PARSE_MEMORY_MB) -> PdfText:
    if not data.startswith(b"%PDF-"):
        raise UnreadablePdf("not a PDF file")
    if not _queue.acquire(blocking=False):
        raise PdfParserBusy("too many PDFs are waiting to be read")
    try:
        done = _run_worker(data, max_pages, timeout, memory_mb)
    finally:
        _queue.release()
    if done.returncode != 0:
        log.warning("PDF worker stopped with exit code %s", done.returncode)
        raise PdfTooComplex("reading the PDF passed a resource limit")
    reply = json.loads(done.stdout)
    if "error" in reply:
        raise UnreadablePdf(reply["error"])
    if len(reply["text"].strip()) < MIN_TEXT_CHARS:
        raise UnreadablePdf("no text layer found (scanned PDFs are not supported)")
    return PdfText(text=reply["text"], page_count=reply["page_count"])
