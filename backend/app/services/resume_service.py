"""Resume upload, skill extraction and confirmation (FR-S-06, FR-S-07, FR-S-16, FR-E-09; sequence §4.2).

The extracted text lives only in a local variable: it is never stored, logged or returned (NFR-14, D12).
"""

from __future__ import annotations

from pathlib import PurePath
from typing import BinaryIO

from sqlalchemy import delete as sql_delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import FileTooLarge, Invalid, NotFound, RateLimited, UnsupportedMediaType
from app.models import Resume, ResumeFile, Skill, StudentProfile, StudentSkill, User
from app.schemas.common import clean_line
from app.services import presenters
from app.services.lookups import require_skills
from app.services.profile_service import fresh_profile, load_profile
from recsys.resume import PdfParserBusy, UnreadablePdf, extract_pdf_text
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
    """The file's own name, without folders or control and invisible characters."""
    base = PurePath(clean_line(name or "").replace("\\", "/")).name.strip() or "resume.pdf"
    return base[-255:]


def _lock_profile(db: Session, user: User) -> None:
    """Take turns with other changes to this student's resume and skills: a double submit would otherwise insert
    the same row twice. Read the profile only after this, so that it includes what the other request saved."""
    db.execute(select(StudentProfile.user_id).where(StudentProfile.user_id == user.id)
               .with_for_update(key_share=True))  # FOR NO KEY UPDATE: rows that refer to the profile are not blocked


def upload(db: Session, user: User, matcher: SkillMatcher, filename: str | None, content_type: str | None,
           stream: BinaryIO, max_bytes: int) -> dict:
    # Three independent checks: extension, declared MIME type, and the file's first bytes (design §9.1)
    if not (filename or "").lower().endswith(".pdf") or (content_type or "").split(";")[0].strip() != "application/pdf":
        raise UnsupportedMediaType("Only PDF files are accepted.")
    data = read_limited(stream, max_bytes)
    if not data.startswith(b"%PDF-"):
        raise UnsupportedMediaType("Only PDF files are accepted.")
    db.commit()  # nothing has changed yet; this returns the connection to the pool while the PDF is read
    try:
        pdf = extract_pdf_text(data)
    except PdfParserBusy:
        raise RateLimited("Other resumes are being read. Please try again in a moment.") from None
    except UnreadablePdf:
        raise Invalid("We could not read text from this PDF. Scanned or image-only PDFs are not supported.",
                      code="UNREADABLE_PDF") from None
    skill_ids, page_count = matcher.extract(pdf.text), pdf.page_count
    del pdf  # the text goes no further

    _lock_profile(db, user)
    profile = load_profile(db, user)
    resume = profile.resume
    if resume is None:
        resume = Resume(student_id=profile.user_id)
        db.add(resume)
    else:
        resume.created_at = func.now()  # uploaded_at is the time of the latest upload
    resume.original_filename = clean_filename(filename)
    resume.size_bytes, resume.page_count = len(data), page_count
    db.flush()
    db.refresh(resume)
    # The PDF is in the same transaction as its row, so the old file is replaced only if everything succeeds
    db.execute(sql_delete(ResumeFile).where(ResumeFile.resume_id == resume.id))
    db.add(ResumeFile(resume_id=resume.id, content=data))

    skills = db.scalars(select(Skill).where(Skill.id.in_(skill_ids), Skill.is_active)).all() if skill_ids else []
    return {"resume": presenters.resume_out(resume), "extracted_skills": presenters.skills_sorted(skills)}


def confirm(db: Session, user: User, skill_ids: list[int]) -> dict:
    """BR-06: confirmed skills are ADDED with source = resume; existing skills are kept (design §10.2)."""
    _lock_profile(db, user)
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


def file_content(db: Session, resume: Resume) -> bytes:
    content = db.scalar(select(ResumeFile.content).where(ResumeFile.resume_id == resume.id))
    if content is None:
        raise NotFound("Resume")
    return content


def delete(db: Session, user: User) -> None:
    """FR-S-16: the row and its file (ON DELETE CASCADE) go; confirmed skills stay on the profile."""
    db.delete(get(db, user))
