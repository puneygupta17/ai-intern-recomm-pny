"""C1 / C2: a hostile PDF is stopped by the limits of the parser process, and matching stays fast."""

import time
import zlib

import pytest

from datagen.reference import load_reference
from recsys import resume
from recsys.resume import PdfParserBusy, PdfTooComplex, extract_pdf_text

# An object that refers to itself: pdfminer follows it for ever.
LOOPING_PDF = b"%PDF-1.4\n1 0 obj 1 0 R endobj\ntrailer << /Root 1 0 R >>\n%%EOF"


def one_page_pdf(content: bytes) -> bytes:
    stream = zlib.compress(content, 9)
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 5 0 R>>>>/Contents 4 0 R>>",
               b"<</Length %d/Filter/FlateDecode>>stream\n" % len(stream) + stream + b"\nendstream",
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    table = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, table)


TEXT = b"BT /F1 9 Tf 10 700 Td (Skills: Python, SQL and Docker) Tj ET\n"


def test_endless_pdf_is_killed():
    started = time.perf_counter()
    with pytest.raises(PdfTooComplex):
        extract_pdf_text(LOOPING_PDF, timeout=3)
    assert time.perf_counter() - started < 10


def test_decompression_bomb_is_stopped():
    data = one_page_pdf(TEXT + b" " * (60 * 1024 * 1024))
    assert len(data) < 200_000
    with pytest.raises(PdfTooComplex):
        extract_pdf_text(data)


def test_memory_limit_ends_the_parser():
    with pytest.raises(PdfTooComplex):
        extract_pdf_text(one_page_pdf(TEXT * 20_000), memory_mb=30, timeout=60)


def test_text_length_is_capped(monkeypatch):
    monkeypatch.setattr(resume, "MAX_TEXT_CHARS", 40)
    out = extract_pdf_text(one_page_pdf(TEXT * 20))
    assert len(out.text) <= 2 * 40 + 2  # two readings of the page


def test_only_a_limited_number_of_pdfs_are_parsed_at_once(monkeypatch):
    monkeypatch.setattr(resume, "BUSY_WAIT_SECONDS", 0)
    assert resume._slots.acquire(blocking=False)
    try:
        with pytest.raises(PdfParserBusy):
            extract_pdf_text(one_page_pdf(TEXT))
    finally:
        resume._slots.release()
    assert "Python" in extract_pdf_text(one_page_pdf(TEXT)).text  # the slot is free again, after errors too


@pytest.mark.parametrize("unit", ["C ", "C, ", "Python R ", "C R "])
def test_matching_a_long_list_of_short_names_is_fast(unit):
    matcher = load_reference().matcher()
    text = "x Python " + unit * (60_000 // len(unit))
    started = time.perf_counter()
    matcher.extract(text)
    assert time.perf_counter() - started < 5  # took minutes when the cost grew with the square of the length


def test_a_chain_of_neighbours_is_still_accepted():
    ref = load_reference()
    found = {ref.skills[i].name for i in ref.matcher().extract("we know C R Go Swift Dart Python daily")}
    assert {"C", "R", "Go", "Swift", "Dart", "Python"} <= found


def test_waiting_requests_are_limited():
    taken = 0
    try:
        while resume._queue.acquire(blocking=False):
            taken += 1
        assert taken == resume.MAX_PARSE_REQUESTS
        with pytest.raises(PdfParserBusy):  # at once, without waiting for the parser
            extract_pdf_text(one_page_pdf(TEXT))
    finally:
        for _ in range(taken):
            resume._queue.release()
