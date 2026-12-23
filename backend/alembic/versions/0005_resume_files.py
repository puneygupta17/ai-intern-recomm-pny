"""resume files move from the server's disk into the database

Free hosts wipe local files on every restart, so the PDF is kept in PostgreSQL (design §10.2).
Files already in UPLOAD_DIR are copied into the new table. They are not deleted from the disk.

Revision ID: 0005
Revises: 0004
"""
from __future__ import annotations

import re
import uuid

import sqlalchemy as sa
from alembic import op

from app.core.config import get_settings

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_NAME = re.compile(r"[0-9a-f]{32}\.pdf")


def _upload_dir():
    settings = get_settings()
    return settings.resolve(settings.upload_dir)


def upgrade() -> None:
    op.create_table(
        "resume_files",
        sa.Column("resume_id", sa.BigInteger(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("octet_length(content) BETWEEN 1 AND 5242880", name=op.f("ck_resume_files_content_size")),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], name=op.f("fk_resume_files_resume_id_resumes"),
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("resume_id", name=op.f("pk_resume_files")),
    )
    conn = op.get_bind()
    for resume_id, name in conn.execute(sa.text("SELECT id, stored_filename FROM resumes")).all():
        path = _upload_dir() / name
        if _NAME.fullmatch(name) and path.is_file():
            conn.execute(sa.text("INSERT INTO resume_files (resume_id, content) VALUES (:id, :content)"),
                         {"id": resume_id, "content": path.read_bytes()})
        else:  # its download already answered 404; the student can upload again
            print(f"resume {resume_id}: no file in the upload folder, nothing to copy")
    op.drop_column("resumes", "stored_filename")


def downgrade() -> None:
    op.add_column("resumes", sa.Column("stored_filename", sa.String(64), nullable=True))
    folder = _upload_dir()
    folder.mkdir(parents=True, exist_ok=True)
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT r.id, f.content FROM resumes r LEFT JOIN resume_files f ON f.resume_id = r.id"))
    for resume_id, content in rows.all():
        name = f"{uuid.uuid4().hex}.pdf"
        if content is not None:
            (folder / name).write_bytes(content)
        conn.execute(sa.text("UPDATE resumes SET stored_filename = :name WHERE id = :id"),
                     {"name": name, "id": resume_id})
    op.alter_column("resumes", "stored_filename", nullable=False)
    op.create_unique_constraint(op.f("uq_resumes_stored_filename"), "resumes", ["stored_filename"])
    op.drop_table("resume_files")
