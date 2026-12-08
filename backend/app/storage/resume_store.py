"""Resume files on local disk (design §9.1 Uploads).

Files are named uuid4.pdf, kept outside any static directory, and only served through authorised
endpoints. The store knows nothing about users; the database row links a file to its student.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

_NAME = re.compile(r"[0-9a-f]{32}\.pdf")


class ResumeStore:
    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def path(self, stored_filename: str) -> Path:
        # Names come from our own database, but check them anyway so a bad value can never escape the folder.
        if not _NAME.fullmatch(stored_filename):
            raise ValueError("invalid stored filename")
        return self.directory / stored_filename

    def save(self, data: bytes) -> str:
        name = f"{uuid.uuid4().hex}.pdf"
        self.path(name).write_bytes(data)
        return name

    def delete(self, stored_filename: str) -> None:
        self.path(stored_filename).unlink(missing_ok=True)

    def exists(self, stored_filename: str) -> bool:
        return self.path(stored_filename).is_file()
