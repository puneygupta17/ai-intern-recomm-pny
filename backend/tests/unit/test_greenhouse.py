"""The Greenhouse adapter: parsing only, no database and no network (httpx.MockTransport)."""

import httpx

from app.ingest.greenhouse import (categorise, fetch_board, graduate_degrees, html_to_text, is_high_school,
                                  is_internship, match_city, parse_job, work_mode)
from app.ingest.skill_text import role_text


def job(**over):
    base = {"id": 123, "title": "Data Analyst Intern", "absolute_url": "https://example.com/jobs/123",
            "location": {"name": "Berlin, Germany"}, "departments": [{"name": "Data"}],
            "content": "&lt;p&gt;Use &lt;b&gt;SQL&lt;/b&gt; &amp;amp; Python.&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Dashboards&lt;/li&gt;&lt;/ul&gt;",
            "metadata": None, "application_deadline": None}
    return base | over


def test_only_intern_titles_are_internships():
    assert all(is_internship(t) for t in ("Data Analyst Intern", "Summer Internship", "Interns, Engineering"))
    assert not any(is_internship(t) for t in ("Internal Tools Engineer", "International Sales", "Manager"))


def test_html_is_unescaped_then_stripped_to_text():
    text = html_to_text(job()["content"])
    assert text == "Use SQL & Python.\n\nDashboards"


def test_parse_job_maps_fields_and_ignores_other_jobs():
    p = parse_job(job())
    assert (p.external_id, p.title, p.url, p.location_text) == ("123", "Data Analyst Intern", "https://example.com/jobs/123", "Berlin, Germany")
    assert (p.work_mode, p.category_name, p.deadline) == ("onsite", "Data Analytics", None)
    assert parse_job(job(title="Account Executive")) is None
    assert parse_job(job(absolute_url="")) is None
    assert parse_job(job(id=None)) is None


def test_deadline_is_read_only_when_the_board_gives_one():
    assert str(parse_job(job(application_deadline="2027-02-01T00:00:00Z")).deadline) == "2027-02-01"
    assert parse_job(job(application_deadline="not a date")).deadline is None


def test_work_mode_prefers_the_workplace_type_field():
    hybrid = {"metadata": [{"name": "Workplace Type", "value": "Hybrid"}]}
    assert work_mode(hybrid, "Berlin") == "hybrid"
    assert work_mode({"metadata": None}, "Remote - EMEA") == "remote"
    assert work_mode({"metadata": None}, "Berlin") == "onsite"


def test_category_heuristic_and_unmatched():
    assert categorise("Machine Learning Intern", []) == "Machine Learning and AI"
    assert categorise("Intern", ["Frontend Platform"]) == "Web Development"
    assert categorise("Trainer Intern", ["Training"]) is None


def test_fetch_board_reads_name_and_jobs():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/jobs"):
            assert request.url.params["content"] == "true"
            return httpx.Response(200, json={"jobs": [job()]})
        return httpx.Response(200, json={"name": "Acme"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        name, jobs = fetch_board("acme", client)
    assert name == "Acme" and len(jobs) == 1


def test_high_school_programmes_are_recognised():
    assert is_high_school("High School Internship, Software Engineer") and is_high_school("Highschool Intern")
    assert not is_high_school("Software Engineer, Intern") and not is_high_school("Schooling Data Intern")


def test_physical_engineering_titles_do_not_fall_into_the_broad_categories():
    for title in ("Mechanical Engineering Intern", "Propulsion Engineer Intern", "Manufacturing Operations Intern",
                  "Supply Chain Analyst Intern"):
        assert categorise(title, ["Engineering"]) is None, title
    # software roles at the same companies are unaffected, and specific categories still win
    assert categorise("Software Engineer Intern", ["Engineering"]) == "Backend Development"
    assert categorise("Firmware Engineer Intern", []) == "Embedded Systems and IoT"
    assert categorise("Machine Learning Intern, Test Platform", []) == "Machine Learning and AI"


def test_graduate_only_titles_name_their_degrees():
    assert graduate_degrees("PhD Data Scientist, Intern") == ["PhD"]
    assert graduate_degrees("2027 Summer Intern, MBA, Strategic Finance") == ["MBA"]
    assert graduate_degrees("Machine Learning Intern (Masters/PhD)") == ["MCA", "M.Tech", "PhD"]
    for title in ("Summer Intern, BS/MS/PhD, Software Engineer", "Undergrad Software Intern", "Software Intern",
                  "Scrum Master Intern"):
        assert graduate_degrees(title) == [], title


def test_city_aliases_and_location_work_mode():
    cities = {"bengaluru": 1, "gurugram": 7, "new delhi": 6}
    assert match_city("IN - Bangalore, India", cities) == 1
    assert match_city("Gurgaon / Bangalore", cities) == 7
    assert match_city("New Delhi", cities) == 6
    assert match_city("Bengaluruville", cities) is None
    assert work_mode({"metadata": [{"name": "Workplace Type", "value": "On-site"}]}, "Hybrid - New York") == "hybrid"


def test_wrongly_matched_categories_are_excluded():
    assert categorise("RF Design Intern", []) != "UI/UX Design"
    assert categorise("Level Design Intern", []) is None
    assert categorise("Product Manager Intern", ["Engineering"]) != "Backend Development"
    assert categorise("Sales Engineer Intern", []) != "Backend Development"
    assert categorise("Product Design Intern", []) == "UI/UX Design"


def test_role_text_drops_company_benefits_and_misleading_phrases():
    text = role_text("About Acme\nWe love Java.\nRequirements\nPython and SQL.\nBenefits:\nExcel classes\n"
                     "What you'll do\nWork in R&D with our leadership team.\nFun networking events")
    assert "Python" in text and "Java" not in text and "Excel" not in text
    assert "R&D" not in text and "leadership" not in text and "networking" not in text


def test_people_sales_operations_product_and_legal_titles():
    """Titles of real internships in India (Lever, Himalayas and Greenhouse, 24 Dec 2026)."""
    expected = {
        "Human Resources": ["HR Intern", "Intern:Intern:Talent Aquisition:Noida", "Technical Recruiter Intern - Remote",
                            "Talent Acquisition Intern - IT Recruitment", "Talent Operations Intern", "People Ops Intern",
                            "Onboarding/ BGV Intern - Noida"],
        "Sales and Business Development": ["Inside Sales Intern", "SDR Intern", "Business Development Associate Intern",
                                           "Lead Generation Intern", "Sales Operations (Intern)"],
        "Operations and Customer Success": ["Founder’s Office Intern", "Operation Intern | India | Remote",
                                            "Associate- Customer Success - Intern", "Data Entry Intern"],
        "Product and Project Management": ["Product Management Intern", "Project Manager-Internship"],
        "Legal and Compliance": ["Intern - Legal - Noida", "Risk & Compliance Intern"],
    }
    for category, titles in expected.items():
        for title in titles:
            assert categorise(title, ["Operations", "Business"]) == category, title


def test_people_and_sales_words_do_not_take_technical_or_marketing_titles():
    assert categorise("HR Analytics Intern", ["HR"]) == "Data Analytics"
    assert categorise("Software Engineer Intern, Recruiting Tools", []) == "Backend Development"
    assert categorise("Engineering Intern", ["People"]) == "Backend Development"
    assert categorise("Marketing & Sales Intern", []) == "Digital Marketing"
    assert categorise("Security Operations Intern", []) == "Cybersecurity"
    assert categorise("Security Compliance Intern", []) == "Cybersecurity"
    assert categorise("Finance Operations Intern", []) == "Business and Finance Analysis"
    assert categorise("Sales Engineer Intern (Mechanical Engineering)", []) is None
    assert categorise("IT Intern – Gadget & Tech Support Operations", []) is None


def test_titles_the_old_rules_filed_wrongly():
    assert categorise("React Native Developer Intern", []) == "Mobile App Development"
    assert categorise("WordPress Developer Intern", []) == "Web Development"
    assert categorise("Edge Network Engineering Internship", []) == "DevOps and Cloud"
    assert categorise("Creative Content & AI Intern (India)", []) == "Digital Marketing"
    assert categorise("Hardware Intern — Robotics & AI", []) == "Embedded Systems and IoT"
    assert categorise("Java Intern", []) == "Backend Development"


def test_role_text_reads_numbered_expectations_and_drops_other_teams():
    text = role_text("About Us:\nWe sell with Java.\nExpectations/Requirements from the Role:\n1. MS Office\n"
                     "2. Help our business development teams\nWhy join us:\nLearn leadership")
    assert "MS Office" in text and "Java" not in text and "leadership" not in text
    assert "business development" not in text
