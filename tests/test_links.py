"""Where an exercise name leads."""

from urllib.parse import parse_qs, urlsplit

import pytest

from app.links import exercise_url, google_form_url


@pytest.mark.parametrize(
    "name",
    ["Squat", "Clean & jerk", "90/90 stretch", "50% deadlift #2", "Développé", "a=b?c"],
)
def test_google_receives_exactly_the_name_and_form(name):
    parts = urlsplit(google_form_url(name))

    assert (parts.scheme, parts.netloc, parts.path) == (
        "https",
        "www.google.com",
        "/search",
    )
    assert parse_qs(parts.query) == {"q": [f"{name} form"]}
    assert parts.fragment == ""


def test_a_reference_url_replaces_the_google_link():
    assert exercise_url("Squat", None) == google_form_url("Squat")
    assert exercise_url("Squat", "https://example.com/squat") == (
        "https://example.com/squat"
    )
