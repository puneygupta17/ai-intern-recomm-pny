"""Is a posting available in India? Pure text rules, including the misleading place names."""

import pytest

from app.ingest.greenhouse import parse_job
from app.ingest.india import india_part, is_available_in_india, location_text


@pytest.mark.parametrize("location", [
    "India", "Remote - India", "Remote (India)", "Pan-India", "IN - Bangalore, India", "Bengaluru, India; London",
    "London; Bengaluru", "San Francisco, CA • Pune", "Bangalore", "BANGALORE", "Bengalūru", "Gurgaon", "Bombay",
    "Gurgaon / Bangalore", "Hybrid - Mumbai", "Navi Mumbai", "Greater Noida", "Bangalore Urban", "Karnataka",
    "Thiruvananthapuram, Kerala", "Vizag", "Mysuru", "Mohali, Punjab", "Tamil Nadu", "Tamilnadu", "Salem, Tamil Nadu",
    "Kota, Rajasthan", "Pune, IN", "Chennai, TN", "New Delhi", "Delhi", "Delhi NCR", "Delhi, IN", "Delhi or London",
    "Hyderabad", "Hyderabad, Telangana, India", "Hyderabad, Pakistan; Mumbai", "Mumbai, New York, London",
    "New Delhi, New York", "Kochi, Kerala", "Singapore, India", "Lahore, Pakistan, Hyderabad, India",
])
def test_locations_in_india(location):
    assert is_available_in_india(location)


@pytest.mark.parametrize("location", [
    "", "Remote", "APAC", "Remote - APAC", "Multiple Locations", "Anywhere", "Remote - US", "United States",
    "Indiana", "Indianapolis, IN", "Remote, IN", "Bloomington, Indiana", "Salem, IN", "Salem, OR",
    "Hyderabad, Pakistan", "Hyderabad, Sindh", "Hyderabad (Pakistan)", "Lahore, Punjab", "Lahore, Punjab, Pakistan",
    "Delhi, NY", "Delhi, New York", "Delhi, NY, USA", "Delhi NY", "Delhi, ny 13753", "Delhi, Ontario",
    "Delhi, CA; Austin, TX", "Madras, OR", "Bombay Beach, CA", "Calcutta, Ohio", "Lucknow, ON", "Kochi, Japan",
    "Surat Thani, Thailand", "Mangalore, Victoria", "Indian Wells, CA", "Little India, Singapore",
    "West India Quay, London", "Remote - APAC (excluding India)", "Remote, not available in India", "Jakarta, Indonesia",
    "Goalpara Street", "Puneville", "London, UK", "In-Office",
])
def test_locations_not_in_india(location):
    assert not is_available_in_india(location)


def test_india_part_drops_foreign_places_and_keeps_words_that_apply_to_all():
    assert india_part("Remote, US; Pune, India") == "Pune, India"
    assert india_part("Hybrid; London; Bangalore") == "Hybrid; Bangalore"
    assert india_part("Hyderabad, Pakistan; Mumbai") == "Mumbai"
    assert india_part("London") == ""


def test_offices_count_only_when_the_location_names_no_place():
    assert location_text("Remote", ["London", "Bengaluru, India"]) == "Remote; Bengaluru, India"
    assert location_text("", ["India", "India"]) == "India"
    assert location_text("N/A", ["India Locations"]) == "N/A; India Locations"
    assert location_text("In-Office", ["Remote India"]) == "In-Office; India"  # still an onsite job
    assert location_text("Remote", ["London"]) == "Remote"
    assert location_text("Remote - US", ["India"]) == "Remote - US"
    assert location_text("London", ["India"]) == "London"


def test_a_long_location_keeps_its_indian_place_when_cut():
    text = location_text("; ".join(["San Francisco, California"] * 12 + ["Pune, India"]))
    assert text == "Pune, India"
    assert len(location_text("Berlin " * 60)) == 200


def test_greenhouse_jobs_use_offices_and_the_work_mode_of_the_indian_place():
    base = {"id": 1, "title": "Data Intern", "absolute_url": "https://example.com/1", "content": "SQL"}
    p = parse_job(base | {"location": {"name": "Remote"}, "offices": [{"name": "India", "location": None}]})
    assert (p.location_text, p.work_mode) == ("Remote; India", "remote")
    p = parse_job(base | {"location": None, "offices": [{"name": "HQ", "location": "Pune, India"}]})
    assert (p.location_text, p.work_mode) == ("Pune, India", "onsite")
    p = parse_job(base | {"location": {"name": "Remote, US; Pune, India"}, "offices": None})
    assert (p.location_text, p.work_mode) == ("Remote, US; Pune, India", "onsite")
