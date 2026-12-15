"""The Greenhouse adapter: parsing only, no database and no network (httpx.MockTransport)."""

import httpx

from app.ingest.greenhouse import categorise, fetch_board, html_to_text, is_high_school, is_internship, parse_job, work_mode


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
    assert categorise("Legal Intern, Privacy", ["Legal"]) is None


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
