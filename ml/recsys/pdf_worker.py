"""Child process that reads one PDF under time and memory limits (recsys.resume starts it).

A PDF of a few bytes can make the parser loop for ever, and a few kilobytes can unpack to gigabytes, so the
parsing happens in a process that can be killed. Run as a script: the PDF comes on stdin, one JSON object goes
to stdout. It imports nothing from recsys, so it starts quickly and stays small.
"""

from __future__ import annotations

import io
import json
import os
import resource
import sys
import threading
import time
import types
import zlib

EXIT_OVER_LIMIT = 3  # memory or unpacked size
MAX_STREAM_BYTES = 40 * 1024 * 1024  # one unpacked PDF stream
# A gap wider than this share of the font size is a space. pdfplumber's fixed default (3 pt) glues words
# together in tightly set PDFs such as LaTeX resumes.
X_TOLERANCE_RATIO = 0.15


def _memory_mb() -> float:
    """This process's memory. On Linux the current size: ru_maxrss there also counts the parent's before exec."""
    try:
        with open("/proc/self/statm", "rb") as f:
            return int(f.read().split()[1]) * resource.getpagesize() / 1024 ** 2
    except OSError:  # macOS: no /proc; ru_maxrss is in bytes
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2


def _watch_memory(limit_mb: int) -> None:
    while True:
        if _memory_mb() > limit_mb:
            os._exit(EXIT_OVER_LIMIT)
        time.sleep(0.01)


def _limit(memory_mb: int, cpu_seconds: int) -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))  # in case the parent dies
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))  # backstop; macOS does not enforce it
        try:  # if the machine runs short of memory, the kernel should kill this process and not the server
            with open("/proc/self/oom_score_adj", "w") as f:
                f.write("1000")
        except OSError:
            pass
    threading.Thread(target=_watch_memory, args=(memory_mb,), daemon=True).start()


def _bounded_decompress(data: bytes, wbits: int = zlib.MAX_WBITS, bufsize: int = zlib.DEF_BUF_SIZE) -> bytes:
    """zlib.decompress that ends the process instead of unpacking more than MAX_STREAM_BYTES."""
    unpacker = zlib.decompressobj(wbits)
    out = unpacker.decompress(data, MAX_STREAM_BYTES + 1)
    if len(out) > MAX_STREAM_BYTES:
        os._exit(EXIT_OVER_LIMIT)  # not an exception: pdfminer catches those and carries on
    if not unpacker.eof:
        raise zlib.error("incomplete or truncated stream")
    return out


def _join(pages, use_text_flow: bool, max_chars: int) -> str:
    parts, total = [], 0
    for page in pages:
        part = page.extract_text(x_tolerance_ratio=X_TOLERANCE_RATIO, use_text_flow=use_text_flow) or ""
        page.close()  # free the page's characters before the next one
        parts.append(part)
        total += len(part)
        if total >= max_chars:
            break
    return "\n".join(parts)[:max_chars]


def read_pdf(data: bytes, max_pages: int, max_chars: int) -> dict:
    import pdfplumber
    from pdfminer import pdftypes

    pdftypes.zlib = types.SimpleNamespace(decompress=_bounded_decompress, decompressobj=zlib.decompressobj,
                                          error=zlib.error)
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages = pdf.pages[:max_pages]
        text = _join(pages, False, max_chars)
        # Reading across the page splits skills that wrap inside one column of a two-column resume.
        # The PDF's own writing order usually keeps columns apart, so search both readings.
        flow = _join(pages, True, max_chars)
        if flow != text:
            text = f"{text}\n\n{flow}"
        return {"text": text, "page_count": len(pdf.pages)}


def main() -> None:
    max_pages, max_chars, memory_mb, cpu_seconds = (int(a) for a in sys.argv[1:5])
    _limit(memory_mb, cpu_seconds)
    reply_to, sys.stdout = sys.stdout, sys.stderr  # nothing but the reply may reach stdout
    try:
        reply = read_pdf(sys.stdin.buffer.read(), max_pages, max_chars)
    except MemoryError:
        os._exit(EXIT_OVER_LIMIT)
    except Exception:  # pdfplumber/pdfminer raise many different exception types
        reply = {"error": "could not parse PDF"}
    reply_to.write(json.dumps(reply))
    reply_to.flush()


if __name__ == "__main__":
    main()
