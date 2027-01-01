"""Text typed by people: blank and invisible values are refused, and an e-mail address cannot rewrite a
mailto: link (design §10.2)."""

import pytest
from pydantic import ValidationError

from app.schemas.application import ApplyIn
from app.schemas.auth import CompanyIn, LoginIn, RegisterIn
from app.schemas.internship import InternshipPatch
from app.schemas.recruiter import RecruiterPatch
from app.schemas.student import ProfileIn

BLANKS = ["   ", "\t\n ", "\u200b\u200b\u200b", "\u202e\u2066  ", "\u200d\u200d\u200d", "\u00a0\u00a0\u3000"]


def register(**changes):
    return RegisterIn(**{"role": "student", "full_name": "Asha Rao", "email": "asha@example.com",
                         "password": "password-1", **changes})


@pytest.mark.parametrize("blank", BLANKS)
def test_blank_names_titles_and_descriptions_are_refused(blank):
    for build in (lambda: register(full_name=blank), lambda: CompanyIn(name=blank),
                  lambda: InternshipPatch(title=blank), lambda: InternshipPatch(description=blank * 30)):
        with pytest.raises(ValidationError):
            build()


def test_blank_optional_values_mean_not_given():
    assert register(job_title="  ").job_title is None
    assert RecruiterPatch(job_title=" ").job_title is None
    assert ProfileIn(institution="\u200b").institution is None
    assert ApplyIn(cover_note=" \n ").cover_note is None


def test_control_and_invisible_characters_are_removed():
    assert register(full_name=" Asha\u202e \r\nRao\x07 ").full_name == "Asha  Rao"
    assert CompanyIn(name="Ac\u200bme").name == "Acme"
    assert ApplyIn(cover_note="Line one\n\nLine\u2066 two").cover_note == "Line one\n\nLine two"


def test_indian_scripts_keep_their_joiners():
    name = "\u0915\u094d\u200d\u0937 \u0930\u093e\u0935"
    assert register(full_name=name).full_name == name


def test_passwords_are_never_changed():
    assert register(password="  spaced out  ").password == "  spaced out  "


@pytest.mark.parametrize("email", ["a?bcc=x@evil.example", "a&cc=x@evil.example", "a%0Abcc@evil.example",
                                   "a#b@evil.example"])
def test_registration_refuses_an_email_that_would_rewrite_a_mailto_link(email):
    with pytest.raises(ValidationError):
        register(email=email)
    assert LoginIn(email=email, password="x").email  # an account made earlier can still log in


def test_ordinary_addresses_are_accepted():
    for email in ("first.last+jobs@example.com", "o'brien@example.co.in", "a_b-c@example.org"):
        assert register(email=email).email == email
