"""More on the session rules: races, other people's sessions, and history."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import api, pages
from tests.helpers import BENCH_PRESS, add_set, close_session, start_session


@pytest.mark.parametrize("how", ["done", "skip"])
def test_a_new_session_can_start_once_the_last_one_is_closed(lifter, how):
    first_id = start_session(lifter)
    close_session(lifter, first_id, how)

    second_id = start_session(lifter)

    assert second_id != first_id
    assert lifter.get("/sessions/open").json()["id"] == second_id


def test_two_users_can_each_have_an_open_session(lifter, other_lifter):
    assert start_session(lifter) != start_session(other_lifter)


def test_simultaneous_starts_open_only_one_session(lifter):
    """An app that checks first and inserts second would let several through."""
    with ThreadPoolExecutor(8) as pool:
        requests = [pool.submit(lifter.post, "/sessions") for _ in range(8)]
        codes = sorted(request.result().status_code for request in requests)

    assert codes == [201] + [409] * 7


def test_a_set_cannot_slip_into_a_session_that_is_being_closed(lifter, db):
    session_id = start_session(lifter)
    # Close the session in a transaction that is not committed yet.
    db.execute(text("UPDATE sessions SET status = 'done', ended_at = now()"))

    with ThreadPoolExecutor(1) as pool:
        adding = pool.submit(
            lifter.post, f"/sessions/{session_id}/sets", json=BENCH_PRESS
        )
        with pytest.raises(TimeoutError):  # it waits instead of using the old status
            adding.result(timeout=0.5)
        db.commit()

        assert adding.result(timeout=5).status_code == 409


def test_no_open_session_is_null_and_not_an_error(lifter):
    response = lifter.get("/sessions/open")

    assert response.status_code == 200
    assert response.json() is None


@pytest.mark.parametrize("how", ["done", "skip"])
def test_a_user_cannot_close_another_users_session(lifter, other_lifter, how):
    session_id = start_session(other_lifter)

    assert lifter.post(f"/sessions/{session_id}/{how}").status_code == 403
    assert other_lifter.get("/sessions/open").json()["status"] == "open"


def test_a_user_only_reads_their_own_sessions(lifter, other_lifter):
    close_session(other_lifter, start_session(other_lifter), "done")
    start_session(other_lifter)

    assert lifter.get("/sessions/open").json() is None
    assert lifter.get("/sessions").json() == []


def test_a_missing_session_looks_the_same_as_someone_elses(lifter, other_lifter):
    """Otherwise anyone could find out which ids exist."""
    theirs = lifter.post(f"/sessions/{start_session(other_lifter)}/done")
    missing = lifter.post("/sessions/999999/done")

    assert missing.status_code == theirs.status_code == 403
    assert missing.json() == theirs.json()


def test_history_is_newest_first_and_leaves_out_the_open_session(lifter):
    first_id = start_session(lifter)
    add_set(lifter, first_id)
    close_session(lifter, first_id, "done")
    second_id = start_session(lifter)
    close_session(lifter, second_id, "skip")
    start_session(lifter)

    history = lifter.get("/sessions").json()

    assert [(item["id"], item["status"]) for item in history] == [
        (second_id, "skipped"),
        (first_id, "done"),
    ]
    assert history[0]["sets"] == []
    assert history[1]["sets"][0]["exercise_name"] == "Bench press"


def test_a_single_session_can_never_be_edited_or_deleted():
    """Closed sessions are final. Only the whole log can be cleared."""
    actions = {
        route.path.rsplit("/", 1)[1]
        for router in (api.router, pages.router)
        for route in router.routes
        if "{session_id}" in route.path
    }

    assert actions == {"sets", "done", "skip", "add-set"}


@pytest.mark.parametrize(
    ("constraint", "statement"),
    [
        (
            "ck_sessions_status",
            "UPDATE sessions SET status = 'paused', ended_at = now()",
        ),
        ("ck_sessions_ended_at", "UPDATE sessions SET status = 'done'"),
        ("ck_sessions_ended_at", "UPDATE sessions SET ended_at = now()"),
        ("ck_sets_weight", "UPDATE sets SET weight = 0"),
        ("ck_sets_reps", "UPDATE sets SET reps = -1"),
        ("ck_sets_exercise_name", "UPDATE sets SET exercise_name = '  '"),
        ("ck_sets_reference_url", "UPDATE sets SET reference_url = 'javascript:1'"),
        (
            "uq_sets_session_set_number",
            "INSERT INTO sets (session_id, exercise_name, weight, reps, set_number) "
            "SELECT session_id, exercise_name, weight, reps, set_number FROM sets",
        ),
    ],
)
def test_the_database_refuses_impossible_rows(lifter, db, constraint, statement):
    add_set(lifter, start_session(lifter))

    with pytest.raises(IntegrityError, match=constraint):
        db.execute(text(statement))
