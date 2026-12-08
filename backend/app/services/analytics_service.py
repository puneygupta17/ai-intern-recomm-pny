"""Admin analytics (FR-A-06). Every figure is one direct COUNT over the tables, so it can be checked by hand."""

from __future__ import annotations

from datetime import date

from sqlalchemy import distinct, func, select, tuple_
from sqlalchemy.orm import Session

from app.models import (Application, Interaction, Internship, InternshipSkill, RecommendationLog,
                        RecommendationLogItem, Skill, User)
from app.services import presenters
from app.services.features import open_condition

TOP_SKILLS = 10


def _by(db: Session, column) -> dict[str, int]:
    return {str(k): n for k, n in db.execute(select(column, func.count()).group_by(column).order_by(column))}


def analytics(db: Session, today: date) -> dict:
    by_status = {("active" if k else "inactive"): n
                 for k, n in db.execute(select(User.is_active, func.count()).group_by(User.is_active))}

    # Most-demanded skills: the number of OPEN postings (approved, deadline not passed) that list the skill.
    demand = db.execute(
        select(Skill, func.count(distinct(InternshipSkill.internship_id)).label("n"))
        .join(InternshipSkill, InternshipSkill.skill_id == Skill.id)
        .join(Internship, Internship.id == InternshipSkill.internship_id)
        .where(open_condition(today))
        .group_by(Skill.id).order_by(func.count(distinct(InternshipSkill.internship_id)).desc(), Skill.name)
        .limit(TOP_SKILLS)).all()

    # Recommendation conversion: applications made from a recommendation card (apply interactions with
    # source = recommendation) to an internship that really was in a logged list for that student, divided by
    # the distinct (student, internship) pairs ever recommended. Distinct pairs, so serving the same list again
    # does not lower the rate; the numerator is a subset of the denominator, so the rate is between 0 and 1.
    lists_served = db.scalar(select(func.count()).select_from(RecommendationLog)) or 0
    items_shown = db.scalar(select(func.count()).select_from(RecommendationLogItem)) or 0
    recommended = (select(RecommendationLog.student_id, RecommendationLogItem.internship_id).distinct()
                   .join(RecommendationLogItem, RecommendationLogItem.log_id == RecommendationLog.id))
    pairs = db.scalar(select(func.count()).select_from(recommended.subquery())) or 0
    from_recs = db.scalar(
        select(func.count(distinct(tuple_(Interaction.student_id, Interaction.internship_id))))
        .where(Interaction.type == "apply", Interaction.source == "recommendation",
               tuple_(Interaction.student_id, Interaction.internship_id).in_(recommended))) or 0

    return {
        "users": {"by_role": _by(db, User.role), "by_status": by_status},
        "internships": {"by_status": _by(db, Internship.status)},
        "applications": {"by_status": _by(db, Application.status)},
        "top_demanded_skills": [{"skill": presenters.skill(s), "internships": n} for s, n in demand],
        "recommendations": {"lists_served": lists_served, "items_shown": items_shown,
                            "distinct_recommended_pairs": pairs,
                            "applications_from_recommendations": from_recs,
                            "conversion_rate": round(from_recs / pairs, 4) if pairs else 0.0},
    }
