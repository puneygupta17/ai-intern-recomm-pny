"""Resume upload, skill extraction and confirmation (FR-S-06, FR-S-07, FR-S-16, FR-E-09; sequence §4.2).

The extracted text lives only in a local variable: it is never stored, logged or returned (NFR-14, D12).
"""

from __future__ import annotations

from pathlib import PurePath
from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import FileTooLarge, Invalid, NotFound, UnsupportedMediaType
from app.db.session import after_commit, after_rollback
from app.models import Resume, Skill, StudentSkill, User
from app.services import presenters
from app.services.lookups import require_skills
from app.services.profile_service import fresh_profile, load_profile
from app.storage.resume_store import ResumeStore
from recsys.resume import UnreadablePdf, extract_pdf_text
from recsys.skills import SkillMatcher

CHUNK = 64 * 1024


def read_limited(stream: BinaryIO, max_bytes: int) -> bytes:
    """Read at most max_bytes + 1 bytes, so an oversized file is detected without reading all of it."""
    parts, total = [], 0
    while total <= max_bytes:
        chunk = stream.read(min(CHUNK, max_bytes + 1 - total))
        if not chunk:
            break
        parts.append(chunk)
        total += len(chunk)
    if total > max_bytes:
        raise FileTooLarge(f"The file is larger than {max_bytes // (1024 * 1024)} MB.")
    return b"".join(parts)


def clean_filename(name: str | None) -> str:
    base = PurePath((name or "resume.pdf").replace("\\", "/")).name.strip() or "resume.pdf"
    return base[-255:]


def upload(db: Session, user: User, store: ResumeStore, matcher: SkillMatcher, filename: str | None,
           content_type: str | None, stream: BinaryIO, max_bytes: int) -> dict:
    # Three independent checks: extension, declared MIME type, and the file's first bytes (design §9.1)
    if not (filename or "").lower().endswith(".pdf") or (content_type or "").split(";")[0].strip() != "application/pdf":
        raise UnsupportedMediaType("Only PDF files are accepted.")
    data = read_limited(stream, max_bytes)
    if not data.startswith(b"%PDF-"):
        raise UnsupportedMediaType("Only PDF files are accepted.")
    try:
        pdf = extract_pdf_text(data)
    except UnreadablePdf:
        raise Invalid("We could not read text from this PDF. Scanned or image-only PDFs are not supported.",
                      code="UNREADABLE_PDF") from None
    skill_ids, page_count = matcher.extract(pdf.text), pdf.page_count
    del pdf  # the text goes no further

    profile = load_profile(db, user)
    stored = store.save(data)
    after_rollback(db, lambda: store.delete(stored))  # the new file goes if the transaction fails
    resume = profile.resume
    if resume is None:
        resume = Resume(student_id=profile.user_id)
        db.add(resume)
    else:
        old = resume.stored_filename
        after_commit(db, lambda: store.delete(old))  # the replaced file goes once the change is committed
        resume.created_at = func.now()  # uploaded_at is the time of the latest upload
    resume.stored_filename, resume.original_filename = stored, clean_filename(filename)
    resume.size_bytes, resume.page_count = len(data), page_count
    db.flush()
    db.refresh(resume)

    skills = db.scalars(select(Skill).where(Skill.id.in_(skill_ids), Skill.is_active)).all() if skill_ids else []
    return {"resume": presenters.resume_out(resume), "extracted_skills": presenters.skills_sorted(skills)}


def confirm(db: Session, user: User, skill_ids: list[int]) -> dict:
    """BR-06: confirmed skills are ADDED with source = resume; existing skills are kept (design §10.2)."""
    profile = load_profile(db, user)
    require_skills(db, skill_ids, "skill_ids")
    have = {s.skill_id for s in profile.skills}
    for skill_id in skill_ids:
        if skill_id not in have:
            profile.skills.append(StudentSkill(skill_id=skill_id, source="resume"))
    return fresh_profile(db, user)


def get(db: Session, user: User) -> Resume:
    resume = db.scalar(select(Resume).where(Resume.student_id == user.id))
    if resume is None:
        raise NotFound("Resume")
    return resume


def delete(db: Session, user: User, store: ResumeStore) -> None:
    """FR-S-16: the file and the row go; confirmed skills stay on the profile."""
    resume = get(db, user)
    stored = resume.stored_filename
    db.delete(resume)
    after_commit(db, lambda: store.delete(stored))
