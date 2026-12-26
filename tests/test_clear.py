"""Clearing a log: it takes everything, but only yours, and only with your password."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import event, text

from app.db import SessionLocal, engine
from tests.conftest import PASSWORD
from tests.helpers import add_set, close_session, start_session
from tests.test_pages import buttons, error_under

RIGHT = {"password": PASSWORD}
WRONG = {"password": "not the password"}
TICKED = {"confirm": "yes"}


def fill_log(client):
    """Leave one done, one skipped and one open session, with three sets in all."""
    for how in ("done", "skip"):
        session_id = start_session(client)
        add_set(client, session_id)
        close_session(client, session_id, how)
    add_set(client, start_session(client))


def everything_in(client):
    return client.get("/sessions/open").json(), client.get("/sessions").json()


# The rule and the API


def test_clearing_deletes_every_session_and_set_even_the_open_one(lifter, db):
    fill_log(lifter)

    response = lifter.post("/sessions/clear", json=RIGHT)

    assert response.status_code == 200
    assert response.json() == {"sessions": 3, "sets": 3}
    assert everything_in(lifter) == (None, [])
    assert db.scalar(text("SELECT count(*) FROM sets")) == 0


def test_the_account_stays_and_can_start_again(lifter, visitor):
    fill_log(lifter)
    lifter.post("/sessions/clear", json=RIGHT)

    account = {"email": "lifter@example.com", "password": PASSWORD}
    assert visitor.post("/auth/login", json=account).status_code == 200
    add_set(lifter, start_session(lifter))
    assert lifter.get("/sessions/open").json()["sets"][0]["set_number"] == 1


def test_other_accounts_are_left_alone(lifter, other_lifter):
    fill_log(lifter)
    fill_log(other_lifter)
    before = everything_in(other_lifter)

    lifter.post("/sessions/clear", json=RIGHT)

    assert everything_in(other_lifter) == before


def test_a_wrong_password_deletes_nothing(lifter):
    fill_log(lifter)
    before = everything_in(lifter)

    response = lifter.post("/sessions/clear", json=WRONG)

    assert response.status_code == 403
    assert response.json() == {"detail": "Wrong password. Nothing was deleted."}
    assert everything_in(lifter) == before


def test_another_accounts_password_does_not_work(sign_up, visitor):
    lifter = sign_up("lifter@example.com")
    other = {"email": "other@example.com", "password": "a different password"}
    assert visitor.post("/auth/signup", json=other).status_code == 201
    fill_log(lifter)

    response = lifter.post("/sessions/clear", json={"password": other["password"]})

    assert response.status_code == 403
    assert len(lifter.get("/sessions").json()) == 2


@pytest.mark.parametrize("body", [None, {}, {"password": ""}, {"password": None}])
def test_the_password_is_required(lifter, body):
    fill_log(lifter)

    response = lifter.post("/sessions/clear", json=body)

    assert response.status_code == 400
    assert len(lifter.get("/sessions").json()) == 2


def test_clearing_an_empty_log_is_fine(lifter):
    response = lifter.post("/sessions/clear", json=RIGHT)

    assert response.status_code == 200
    assert response.json() == {"sessions": 0, "sets": 0}


def test_another_website_cannot_clear_the_log(lifter):
    fill_log(lifter)
    headers = {"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"}

    assert lifter.post("/sessions/clear", json=RIGHT, headers=headers).is_client_error
    response = lifter.post("/history/clear", data=TICKED | RIGHT, headers=headers)
    assert response.is_client_error
    assert len(lifter.get("/sessions").json()) == 2


def test_a_set_that_is_being_saved_is_waited_for_and_deleted_too(lifter, db):
    """Without the lock, the late set would make deleting its session fail."""
    start_session(lifter)
    # Another request has locked the session and added a set, but not committed yet.
    db.execute(text("SELECT id FROM sessions FOR UPDATE"))
    db.execute(
        text(
            "INSERT INTO sets (session_id, exercise_name, weight, reps, set_number) "
            "SELECT id, 'Squat', 100, 5, 1 FROM sessions"
        )
    )

    with ThreadPoolExecutor(1) as pool:
        clearing = pool.submit(lifter.post, "/sessions/clear", json=RIGHT)
        with pytest.raises(TimeoutError):
            clearing.result(timeout=0.5)
        db.commit()

        assert clearing.result(timeout=5).json() == {"sessions": 1, "sets": 1}


def test_closing_a_session_survives_a_clear_right_after_it(lifter):
    """The answer must not read the session again: by then it may be gone."""
    session_id = start_session(lifter)
    add_set(lifter, session_id)

    @event.listens_for(SessionLocal, "after_commit", once=True)
    def clear_as_soon_as_done_is_saved(_):
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE sessions, sets"))

    response = lifter.post(f"/sessions/{session_id}/done")

    assert response.status_code == 200
    assert response.json()["ended_at"] is not None
    assert len(response.json()["sets"]) == 1


# The page


def test_history_offers_to_clear_only_when_there_is_something_to_clear(lifter):
    link = '<a href="/history/clear">Clear everything</a>'
    assert link not in lifter.get("/history").text

    session_id = start_session(lifter)
    assert link in lifter.get("/history").text
    close_session(lifter, session_id, "skip")
    assert link in lifter.get("/history").text


def test_the_page_says_what_will_be_deleted_and_from_which_account(lifter):
    fill_log(lifter)
    before = everything_in(lifter)

    page = lifter.get("/history/clear").text

    assert "<strong>3 workouts</strong>" in page
    assert "<strong>3 sets</strong>" in page
    assert "lifter@example.com" in page
    assert "including the workout that is open now" in page
    assert buttons(page) == ["Sign out", "Clear everything"]
    assert everything_in(lifter) == before  # looking at the page deletes nothing


def test_the_page_counts_one_in_the_singular_and_only_your_own(lifter, other_lifter):
    fill_log(other_lifter)
    session_id = start_session(lifter)
    add_set(lifter, session_id)
    close_session(lifter, session_id, "done")

    page = lifter.get("/history/clear").text

    assert "<strong>1 workout</strong>" in page
    assert "<strong>1 set</strong>" in page
    assert "open now" not in page


def test_clearing_on_the_page_leads_to_an_empty_history_that_says_so(lifter):
    fill_log(lifter)

    response = lifter.post("/history/clear", data=TICKED | RIGHT)
    history = lifter.get(response.headers["location"]).text

    assert response.status_code == 303
    assert everything_in(lifter) == (None, [])
    assert "Everything is cleared." in history


@pytest.mark.parametrize(
    ("form", "status_code", "message"),
    [
        (WRONG, 403, "Wrong password. Nothing was deleted."),
        ({}, 400, "Enter a password of 8 to 128 characters."),
    ],
)
def test_password_errors_stay_next_to_the_field(lifter, form, status_code, message):
    fill_log(lifter)
    before = everything_in(lifter)

    response = lifter.post("/history/clear", data=TICKED | form)

    assert response.status_code == status_code
    assert error_under("password", response.text) == message
    assert "checked" in response.text  # the tick is remembered, the password is not
    assert WRONG["password"] not in response.text
    assert everything_in(lifter) == before


def test_a_password_manager_that_sends_the_form_by_itself_deletes_nothing(lifter):
    """It knows the password, but only a person ticks the box."""
    fill_log(lifter)
    before = everything_in(lifter)

    response = lifter.post("/history/clear", data=RIGHT)

    assert response.status_code == 400
    assert "Tick this box to go ahead." in response.text
    assert error_under("password", response.text) is None
    assert "checked" not in response.text
    assert everything_in(lifter) == before


def test_an_empty_log_has_nothing_to_clear(lifter):
    page = lifter.get("/history/clear").text

    assert "nothing to clear" in page
    assert buttons(page) == ["Sign out"]


def test_history_never_claims_to_be_cleared_when_it_is_not(lifter):
    fill_log(lifter)

    assert "is cleared" not in lifter.get("/history?cleared=true").text
