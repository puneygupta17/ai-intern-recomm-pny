"""File downloads built from bytes held in the database."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import Response


def pdf_download(content: bytes, filename: str) -> Response:
    """A PDF the browser saves instead of opening. The name comes from the user, so it is percent-encoded
    (RFC 5987): quotes, line breaks and non-English letters cannot break the header."""
    return Response(content, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename*=utf-8''{quote(filename, safe='')}",
        "X-Content-Type-Options": "nosniff",
    })
