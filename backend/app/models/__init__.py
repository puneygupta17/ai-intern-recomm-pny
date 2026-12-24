"""All ORM models (29 tables, design §5 and §10.2). Importing this package registers every table on Base.metadata."""

from .application import Application, ApplicationStatusHistory, SavedInternship
from .interaction import Interaction
from .internship import (Internship, InternshipEligibleYear, InternshipEmbedding, InternshipSkill,
                         internship_eligible_branches, internship_eligible_degrees)
from .recommendation import RecommendationLog, RecommendationLogItem
from .recruiter import Company, RecruiterProfile
from .reference import Branch, Category, City, Degree
from .skill import Skill, SkillAlias
from .student import Resume, ResumeFile, StudentProfile, StudentSkill, student_interests, student_preferred_cities
from .user import PasswordResetToken, RefreshToken, User

__all__ = [
    "Application", "ApplicationStatusHistory", "Branch", "Category", "City", "Company", "Degree", "Interaction",
    "Internship", "InternshipEligibleYear", "InternshipEmbedding", "InternshipSkill", "RecommendationLog",
    "RecommendationLogItem", "RecruiterProfile", "PasswordResetToken", "RefreshToken", "Resume", "ResumeFile", "SavedInternship", "Skill", "SkillAlias",
    "StudentProfile", "StudentSkill", "User", "internship_eligible_branches", "internship_eligible_degrees",
    "student_interests", "student_preferred_cities",
]
