"""ORM objects → response dictionaries (design §6.3). Built inside the request, while the session is open."""

from __future__ import annotations

from sqlalchemy.orm import joinedload, selectinload

from app.models import (Application, Internship, InternshipSkill, RecruiterProfile, StudentProfile, StudentSkill)
from recsys.eligibility import Rule

ELIGIBILITY_MESSAGES = {
    Rule.CLOSED: "This internship is closed.",
    Rule.DEADLINE: "The application deadline has passed.",
    Rule.DEGREE: "Your degree is not one of the eligible degrees.",
    Rule.BRANCH: "Your branch is not one of the eligible branches.",
    Rule.YEAR: "Your year of study is not eligible.",
    Rule.CGPA: "Your CGPA is below the minimum required.",
    Rule.APPLIED: "You have already applied.",
    Rule.DISMISSED: "You marked this as not interested.",
}

# Eager-loading options for anything that becomes an InternshipSummary or InternshipDetail (no N+1 queries)
INTERNSHIP_LOAD = (
    joinedload(Internship.posted_by).joinedload(RecruiterProfile.company),
    joinedload(Internship.category),
    joinedload(Internship.city),
    selectinload(Internship.skills).joinedload(InternshipSkill.skill),
    selectinload(Internship.eligible_degrees),
    selectinload(Internship.eligible_branches),
    selectinload(Internship.eligible_year_rows),
)

PROFILE_LOAD = (
    joinedload(StudentProfile.degree), joinedload(StudentProfile.branch),
    selectinload(StudentProfile.skills).joinedload(StudentSkill.skill),
    selectinload(StudentProfile.interests), selectinload(StudentProfile.preferred_cities),
    joinedload(StudentProfile.resume),
)


def ref(x) -> dict | None:
    return {"id": x.id, "name": x.name} if x is not None else None


def city(c) -> dict | None:
    return {"id": c.id, "name": c.name, "state": c.state} if c is not None else None


def skill(s) -> dict:
    return {"id": s.id, "name": s.name, "skill_type": s.skill_type}


def skills_sorted(items) -> list[dict]:
    return [skill(s) for s in sorted(items, key=lambda s: s.name.lower())]


def eligibility(failures) -> dict:
    return {"eligible": not failures,
            "reasons": [{"rule": str(r), "message": ELIGIBILITY_MESSAGES[r]} for r in failures]}


def internship_summary(i: Internship) -> dict:
    company = i.posted_by.company
    return {
        "id": i.id, "title": i.title, "company": {"id": company.id, "name": company.name},
        "category": ref(i.category), "work_mode": i.work_mode, "city": city(i.city),
        # Imported postings have placeholders for these (ingest_service), so they are shown as "not listed"
        "stipend_monthly": None if i.is_imported else i.stipend_monthly,
        "duration_months": None if i.is_imported else i.duration_months,
        "deadline": None if i.is_imported else i.deadline,
        "source": i.source, "external_url": i.external_url, "location_text": i.location_text,
        "required_skills": skills_sorted(s.skill for s in i.skills if s.importance == "required"),
    }


def internship_detail(i: Internship) -> dict:
    return {
        **internship_summary(i),
        "description": i.description,
        "preferred_skills": skills_sorted(s.skill for s in i.skills if s.importance == "preferred"),
        "openings": i.openings, "start_date": None if i.is_imported else i.start_date,
        "min_cgpa": float(i.min_cgpa) if i.min_cgpa is not None else None,
        "eligible_degrees": [ref(d) for d in i.eligible_degrees],
        "eligible_branches": [ref(b) for b in i.eligible_branches],
        "eligible_years": i.eligible_years,
    }


def resume_out(r) -> dict | None:
    if r is None:
        return None
    return {"original_filename": r.original_filename, "size_bytes": r.size_bytes, "page_count": r.page_count,
            "uploaded_at": r.created_at}


def profile_out(p: StudentProfile) -> dict:
    skills = sorted(p.skills, key=lambda s: s.skill.name.lower())
    return {
        "institution": p.institution, "degree": ref(p.degree), "branch": ref(p.branch),
        "year_of_study": p.year_of_study, "graduation_year": p.graduation_year,
        "cgpa": float(p.cgpa) if p.cgpa is not None else None,
        "skills": [{"skill": skill(s.skill), "proficiency": s.proficiency, "source": s.source} for s in skills],
        "interests": [ref(c) for c in p.interests],
        "preferred_cities": [city(c) for c in p.preferred_cities],
        "work_mode": p.work_mode, "min_stipend": p.min_stipend,
        "preferred_duration_months": p.preferred_duration_months, "available_from": p.available_from,
        "resume": resume_out(p.resume),
        "completeness": {"has_skills": bool(p.skills), "has_interests": bool(p.interests),
                         "has_education": p.degree_id is not None and p.branch_id is not None
                         and p.year_of_study is not None},
    }


def history_out(a: Application) -> list[dict]:
    return [{"from_status": h.from_status, "to_status": h.to_status, "changed_at": h.changed_at, "note": h.note}
            for h in a.history]


def application_out(a: Application) -> dict:
    return {"id": a.id, "internship": internship_summary(a.internship), "status": a.status,
            "cover_note": a.cover_note, "applied_at": a.applied_at, "history": history_out(a)}


def company_out(c) -> dict:
    return {"id": c.id, "name": c.name, "website": c.website, "description": c.description}
