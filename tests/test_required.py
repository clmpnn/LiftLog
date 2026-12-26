"""The ten behaviours this app was specified with, in the order they were listed."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.links import google_form_url
from tests.helpers import BENCH_PRESS, add_set, close_session, start_session


def test_new_user_can_start_a_session(lifter):
    response = lifter.post("/sessions")

    assert response.status_code == 201
    assert response.json()["status"] == "open"
    assert response.json()["ended_at"] is None


def test_same_user_cannot_start_a_second_open_session(lifter):
    first_id = start_session(lifter)

    assert lifter.post("/sessions").status_code == 409
    assert lifter.get("/sessions/open").json()["id"] == first_id


@pytest.mark.parametrize(("field", "value"), [("weight", 0), ("reps", -1)])
def test_weight_0_or_reps_minus_1_is_rejected(lifter, field, value):
    session_id = start_session(lifter)

    response = lifter.post(
        f"/sessions/{session_id}/sets", json=BENCH_PRESS | {field: value}
    )

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]
    assert lifter.get("/sessions/open").json()["sets"] == []


def test_done_locks_the_session(lifter):
    session_id = start_session(lifter)
    add_set(lifter, session_id)

    closed = lifter.post(f"/sessions/{session_id}/done")
    another_set = lifter.post(f"/sessions/{session_id}/sets", json=BENCH_PRESS)

    assert closed.status_code == 200
    assert closed.json()["status"] == "done"
    assert closed.json()["ended_at"] is not None
    assert another_set.status_code == 409
    assert len(lifter.get("/sessions").json()[0]["sets"]) == 1


def test_skip_locks_the_session_and_it_appears_in_history(lifter):
    session_id = start_session(lifter)

    closed = lifter.post(f"/sessions/{session_id}/skip")
    another_set = lifter.post(f"/sessions/{session_id}/sets", json=BENCH_PRESS)

    assert closed.status_code == 200
    assert closed.json()["ended_at"] is not None
    assert another_set.status_code == 409
    history = lifter.get("/sessions").json()
    assert [(item["id"], item["status"]) for item in history] == [
        (session_id, "skipped")
    ]


@pytest.mark.parametrize("second", ["done", "skip"])
@pytest.mark.parametrize("first", ["done", "skip"])
def test_closing_twice_returns_409(lifter, first, second):
    session_id = start_session(lifter)
    close_session(lifter, session_id, first)
    before = lifter.get("/sessions").json()

    assert lifter.post(f"/sessions/{session_id}/{second}").status_code == 409
    assert lifter.get("/sessions").json() == before


def test_user_a_cannot_add_a_set_to_user_bs_session(lifter, other_lifter):
    session_id = start_session(other_lifter)

    response = lifter.post(f"/sessions/{session_id}/sets", json=BENCH_PRESS)

    assert response.status_code == 403
    assert other_lifter.get("/sessions/open").json()["sets"] == []


def test_direct_insert_cannot_create_two_open_sessions(lifter, db):
    insert = text("INSERT INTO sessions (user_id, status) SELECT id, 'open' FROM users")
    db.execute(insert)

    with pytest.raises(IntegrityError, match="uq_sessions_one_open_per_user"):
        db.execute(insert)


def test_bad_reference_url_returns_400_and_a_missing_one_saves(lifter):
    session_id = start_session(lifter)

    for bad_url in ("javascript:alert(1)", "http://example.com", "example.com"):
        response = lifter.post(
            f"/sessions/{session_id}/sets",
            json=BENCH_PRESS | {"reference_url": bad_url},
        )
        assert response.status_code == 400, bad_url
        assert list(response.json()["fields"]) == ["reference_url"]

    assert "reference_url" not in BENCH_PRESS
    assert add_set(lifter, session_id)["reference_url"] is None


def test_google_link_quotes_the_exercise_name_and_appends_form():
    assert (
        google_form_url("Clean & jerk")
        == "https://www.google.com/search?q=Clean+%26+jerk+form"
    )
