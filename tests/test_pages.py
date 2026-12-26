"""The four screens, as a browser without JavaScript gets them."""

import re
import shutil
from html import unescape

import pytest

from app import pages
from tests.conftest import PASSWORD
from tests.helpers import add_set, close_session, start_session


def buttons(page: str) -> list[str]:
    return re.findall(r"<button[^>]*>([^<]*)</button>", page)


def error_under(field: str, page: str) -> str | None:
    """Return the message that directly follows an input, if there is one."""
    found = re.search(
        rf'<input id="{field}"[^>]*>\s*<p class="error"[^>]*>([^<]*)</p>', page
    )
    return unescape(found[1]) if found else None


def value_in(field: str, page: str) -> str:
    return unescape(re.search(rf'<input id="{field}"[^>]* value="([^"]*)"', page)[1])


# Screen 1: sign in / sign up


def test_sign_up_then_sign_out_then_sign_in(visitor):
    account = {"email": "lifter@example.com", "password": PASSWORD}

    for path, data, leads_to in (
        ("/signup", account, "/today"),
        ("/logout", {}, "/login"),
        ("/login", account, "/today"),
    ):
        response = visitor.post(path, data=data)
        assert (response.status_code, response.headers["location"]) == (303, leads_to)
    assert visitor.get("/today").status_code == 200


def test_sign_up_errors_stay_next_to_their_field(visitor, lifter):
    invalid = visitor.post("/signup", data={"email": "nope", "password": "short"})
    taken = visitor.post(
        "/signup", data={"email": "lifter@example.com", "password": PASSWORD}
    )

    assert invalid.status_code == 400
    assert error_under("email", invalid.text) == "Enter a valid email address."
    assert "8 to 128" in error_under("password", invalid.text)
    assert value_in("email", invalid.text) == "nope"
    assert "short" not in invalid.text  # a password is never sent back
    assert taken.status_code == 409
    assert "already exists" in error_under("email", taken.text)


def test_a_failed_sign_in_says_so_next_to_the_password(visitor):
    response = visitor.post(
        "/login", data={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert response.status_code == 401
    assert error_under("password", response.text) == "Wrong email or password."


# Screen 2: Today


def test_today_without_an_open_session_has_one_start_button(lifter):
    page = lifter.get("/today").text

    assert buttons(page) == ["Start workout"]


def test_today_with_an_open_session_has_its_sets_and_only_done_and_skip(lifter):
    lifter.post("/today/start")
    add_set(lifter, 1, weight=100)

    page = lifter.get("/today").text

    assert buttons(page) == ["Done", "Skip"]
    assert "Bench press" in page
    assert "100 × 5" in page


def test_starting_from_an_old_tab_shows_the_open_workout(lifter):
    lifter.post("/today/start")

    response = lifter.post("/today/start")

    assert response.status_code == 409
    assert "already open" in response.text
    assert buttons(response.text) == ["Done", "Skip"]


@pytest.mark.parametrize("how", ["done", "skip"])
def test_an_old_tab_cannot_close_a_newer_workout(lifter, how):
    lifter.post("/today/start")
    lifter.post(f"/today/1/{how}")
    lifter.post("/today/start")

    response = lifter.post(f"/today/1/{how}")

    assert response.status_code == 409
    assert "already closed" in response.text
    assert lifter.get("/sessions/open").json()["id"] == 2


# Screen 3: Add set


def test_a_set_added_in_the_form_shows_up_on_today(lifter):
    lifter.post("/today/start")
    form = {"exercise_name": "Squat", "weight": "82.5", "reps": "5"}

    response = lifter.post("/today/1/add-set", data=form | {"reference_url": ""})

    assert (response.status_code, response.headers["location"]) == (303, "/today")
    assert "82.5 × 5" in lifter.get("/today").text


def test_add_set_errors_stay_next_to_their_field_and_keep_what_was_typed(lifter):
    lifter.post("/today/start")
    form = {
        "exercise_name": "Squat",
        "weight": "0",
        "reps": "five",
        "reference_url": "javascript:alert(1)",
    }

    response = lifter.post("/today/1/add-set", data=form)

    assert response.status_code == 400
    assert error_under("exercise_name", response.text) is None
    assert "0.01 to 9999.99" in error_under("weight", response.text)
    assert "whole number" in error_under("reps", response.text)
    assert "https://" in error_under("reference_url", response.text)
    for field, typed in form.items():
        assert value_in(field, response.text) == typed


def test_a_set_cannot_be_added_from_an_old_tab_after_closing(lifter):
    lifter.post("/today/start")
    lifter.post("/today/1/done")
    form = {"exercise_name": "Squat", "weight": "60", "reps": "5"}

    assert lifter.get("/today/1/add-set").status_code == 409
    response = lifter.post("/today/1/add-set", data=form)

    assert response.status_code == 409
    assert "not saved" in response.text


def test_another_users_workout_cannot_be_opened_or_changed(lifter, other_lifter):
    start_session(other_lifter)

    assert lifter.get("/today/1/add-set").status_code == 403
    for action in ("add-set", "done", "skip"):
        assert lifter.post(f"/today/1/{action}").status_code == 403
    assert other_lifter.get("/sessions/open").json()["status"] == "open"


# Screen 4: History


def test_history_shows_closed_sessions_only_newest_first(lifter):
    for how, name in (("done", "Squat"), ("skip", "Deadlift")):
        session_id = start_session(lifter)
        add_set(lifter, session_id, exercise_name=name)
        close_session(lifter, session_id, how)
    add_set(lifter, start_session(lifter), exercise_name="Still open")

    page = lifter.get("/history").text

    assert re.findall(r"<strong>(\w+)</strong>", page) == ["Skipped", "Done"]
    assert page.index("Deadlift") < page.index("Squat")
    assert "Still open" not in page


def test_history_says_so_when_it_is_empty(lifter):
    assert "No closed workouts yet" in lifter.get("/history").text


# On every screen


@pytest.mark.parametrize("path", ["/today", "/history"])
def test_the_exercise_name_is_the_link(lifter, path):
    session_id = start_session(lifter)
    add_set(lifter, session_id, exercise_name="Clean & jerk")
    add_set(lifter, session_id, reference_url="https://example.com/bench?a=1&b=2")
    if path == "/history":
        close_session(lifter, session_id, "done")

    page = unescape(lifter.get(path).text)

    assert (
        '<a href="https://www.google.com/search?q=Clean+%26+jerk+form" '
        'target="_blank" rel="noopener">Clean & jerk</a>'
    ) in page
    assert (
        '<a href="https://example.com/bench?a=1&b=2" '
        'target="_blank" rel="noopener">Bench press</a>'
    ) in page


@pytest.mark.parametrize("path", ["/today", "/history"])
def test_html_in_an_exercise_name_is_shown_and_never_run(lifter, path):
    session_id = start_session(lifter)
    add_set(lifter, session_id, exercise_name="<script>alert(1)</script>")
    if path == "/history":
        close_session(lifter, session_id, "done")

    page = lifter.get(path).text

    assert "<script>alert(1)" not in page
    assert "&lt;script&gt;alert(1)" in page


def test_a_changed_stylesheet_gets_a_new_address(visitor, tmp_path, monkeypatch):
    """Browsers keep the old one, and it would not fit a new page."""
    stylesheet = re.compile(r'<link rel="stylesheet" href="([^"]+)">')
    before = stylesheet.search(visitor.get("/login").text)[1]
    assert visitor.get(before).headers["content-type"].startswith("text/css")

    changed = shutil.copytree(pages.STATIC_FILES, tmp_path / "static")
    (changed / "style.css").write_text("p { color: green }")
    monkeypatch.setattr(pages, "STATIC_FILES", changed)

    assert stylesheet.search(visitor.get("/login").text)[1] != before


@pytest.mark.parametrize("path", ["/nowhere", "/today/start", "/today/abc/add-set"])
def test_a_wrong_address_gets_a_page_with_a_way_back(lifter, path):
    response = lifter.get(path)

    assert response.status_code in (400, 404, 405)
    assert '<a href="/today">Go to Today</a>' in response.text
