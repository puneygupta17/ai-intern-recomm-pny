"""add the categories and skills that real internships in India need

Many Indian internships are in recruitment, sales, operations, product or legal work, which the first twelve
categories (technology, design, marketing, finance) do not cover. Added here, not in reference.yaml and skills.yaml,
so the seeded ids and the synthetic evaluation data do not change (SRS assumption A5).

Names and aliases that already exist (an admin may have added them) are left as they are.

Revision ID: 0008
Revises: 0007
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from recsys.skills import normalise

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

CATEGORIES = ("Human Resources", "Sales and Business Development", "Operations and Customer Success",
              "Product and Project Management", "Legal and Compliance")

# (name, type, aliases). Words that company introductions use in passing ("sales", "onboarding", "recruiting",
# "customer success", "compliance") are not aliases on their own: they would become false requirements.
SKILLS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    # ---------- human resources ----------
    ("Recruitment", "concept", ("Talent Acquisition", "Technical Recruiting", "Campus Hiring")),
    ("Candidate Sourcing", "concept", ("Talent Sourcing", "Sourcing Candidates", "Source Candidates")),
    ("Resume Screening", "concept", ("CV Screening", "Candidate Screening", "Screening Resumes", "Screen Resumes")),
    ("HR Operations", "concept", ("Human Resources", "Human Resource Management", "HR Processes", "People Operations")),
    ("Employee Onboarding", "concept", ("Candidate Onboarding", "New Hire Onboarding")),
    ("Employee Engagement", "concept", ()),
    ("Background Verification", "concept", ("Background Checks", "BGV")),
    # ---------- sales and customers ----------
    ("Sales Development", "concept", ("Inside Sales", "Field Sales", "Outbound Sales", "B2B Sales", "Sales Outreach",
                                      "Sales Calls", "Sales Intern")),
    ("Business Development", "concept", ("Biz Dev",)),
    ("Lead Generation", "concept", ("Lead Gen", "Generate Leads", "Lead Qualification", "Prospecting")),
    ("Cold Calling", "concept", ("Cold Calls", "Cold Outreach", "Cold Emailing", "Cold Emails")),
    ("CRM", "tool", ("CRM Software", "CRM Tools", "Customer Relationship Management", "HubSpot", "Zoho CRM",
                     "Salesforce CRM")),
    ("Negotiation", "concept", ("Negotiation Skills",)),
    ("Client Relationship Management", "concept", ("Client Relations", "Client Relationships", "Account Management")),
    ("Customer Support", "concept", ("Customer Service", "Customer Care", "Client Support")),
    # ---------- operations and product ----------
    ("Operations Management", "concept", ()),
    ("Process Improvement", "concept", ("Process Optimization", "Process Optimisation")),
    ("Data Entry", "concept", ()),
    ("Stakeholder Management", "concept", ()),
    ("Product Management", "concept", ()),
    ("Google Sheets", "tool", ("Google Spreadsheets",)),
    ("Microsoft Office", "tool", ("MS Office", "Microsoft Word", "MS Word")),
    ("Workflow Automation", "concept", ("Zapier", "n8n")),
    # ---------- legal ----------
    ("Legal Research", "concept", ()),
    ("Contract Drafting", "concept", ("Legal Drafting", "Drafting Contracts", "Contract Review")),
    ("Regulatory Compliance", "concept", ("Legal Compliance", "Statutory Compliance", "Secretarial Compliance",
                                          "Corporate Compliance")),
    ("Company Law", "concept", ("Companies Act", "Corporate Law")),
    # ---------- content and design ----------
    ("Video Editing", "concept", ("Video Editor", "Adobe Premiere Pro", "Premiere Pro", "Final Cut Pro", "CapCut",
                                  "DaVinci Resolve")),
    ("Motion Graphics", "concept", ("Motion Design", "After Effects", "Adobe After Effects")),
    ("Graphic Design", "concept", ("Graphic Designing", "Graphic Designer")),
    ("Digital Marketing", "concept", ("Online Marketing", "Performance Marketing")),
    ("Public Relations", "concept", ("Press Releases", "Media Relations")),
    # ---------- technical ----------
    ("WordPress", "platform", ()),
    ("Web Scraping", "concept", ("Data Scraping",)),
    ("Data Annotation", "concept", ("Data Labelling", "Data Labeling", "Image Annotation", "CVAT")),
    ("Software Testing", "concept", ("QA Testing", "Manual Testing", "Test Automation", "Automation Testing")),
)

# More spellings of skills that migration 0002 seeded.
MORE_ALIASES = {"Social Media Marketing": ("Social Media Management", "Social Media Manager")}


def _add_aliases(bind, taken: set[str], skill_id: int, aliases: tuple[str, ...]) -> None:
    for alias in aliases:
        key = normalise(alias)
        if key not in taken:  # one spelling may resolve to one skill only
            taken.add(key)
            bind.execute(sa.text("INSERT INTO skill_aliases (skill_id, alias, alias_normalised) VALUES (:s, :a, :k)"),
                         {"s": skill_id, "a": alias, "k": key})


def upgrade() -> None:
    bind = op.get_bind()
    for name in CATEGORIES:
        bind.execute(sa.text("INSERT INTO categories (name) VALUES (:n) ON CONFLICT (name) DO NOTHING"), {"n": name})

    taken = set(bind.scalars(sa.text("SELECT name_normalised FROM skills UNION "
                                     "SELECT alias_normalised FROM skill_aliases")))
    # Names first, so that no alias takes the name of another new skill.
    added: list[tuple[int, tuple[str, ...]]] = []
    for name, skill_type, aliases in SKILLS:
        key = normalise(name)
        if key in taken:
            continue
        taken.add(key)
        skill_id = bind.scalar(sa.text("INSERT INTO skills (name, name_normalised, skill_type) "
                                       "VALUES (:n, :k, :t) RETURNING id"), {"n": name, "k": key, "t": skill_type})
        added.append((skill_id, aliases))
    for skill_id, aliases in added:
        _add_aliases(bind, taken, skill_id, aliases)
    for name, aliases in MORE_ALIASES.items():
        skill_id = bind.scalar(sa.text("SELECT id FROM skills WHERE name = :n"), {"n": name})
        if skill_id is not None:
            _add_aliases(bind, taken, skill_id, aliases)


def downgrade() -> None:
    """Remove what nothing uses. A category or skill that a posting or a student refers to stays, so no user data
    is lost; a later upgrade skips it because its name exists."""
    bind = op.get_bind()
    for name, aliases in MORE_ALIASES.items():
        bind.execute(sa.text("DELETE FROM skill_aliases WHERE alias_normalised = ANY(:keys) "
                             "AND skill_id = (SELECT id FROM skills WHERE name = :n)"),
                     {"keys": [normalise(a) for a in aliases], "n": name})
    bind.execute(sa.text(  # their aliases go with them (ON DELETE CASCADE)
        "DELETE FROM skills s WHERE s.name = ANY(:names) "
        "AND NOT EXISTS (SELECT 1 FROM internship_skills x WHERE x.skill_id = s.id) "
        "AND NOT EXISTS (SELECT 1 FROM student_skills x WHERE x.skill_id = s.id)"),
        {"names": [name for name, _, _ in SKILLS]})
    bind.execute(sa.text(
        "DELETE FROM categories c WHERE c.name = ANY(:names) "
        "AND NOT EXISTS (SELECT 1 FROM internships x WHERE x.category_id = c.id) "
        "AND NOT EXISTS (SELECT 1 FROM student_interests x WHERE x.category_id = c.id)"),
        {"names": list(CATEGORIES)})
