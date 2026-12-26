"""Two requests at the same moment: changes to one account take turns."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app import workouts
from app.db import SessionLocal, engine
from app.main import app
from tests.conftest import PASSWORD
from tests.helpers import BENCH_PRESS, PAST_SESSION, add_set, start_session

EMPTY = PAST_SESSION | {"status": "open", "sets": []}
RIGHT = {"password": PASSWORD}

DONE = ("POST", "/sessions/1/done", None)
SKIP = ("POST", "/sessions/1/skip", None)
START = ("POST", "/sessions", None)
ADD_PAST = ("POST", "/sessions", PAST_SESSION)
ADD_SET = ("POST", "/sessions/1/sets", BENCH_PRESS)
EMPTY_IT = ("PUT", "/sessions/1", EMPTY)
EDIT_OLD_COPY = ("PUT", "/sessions/1", EMPTY | {"version": "of an old copy"})
DELETE = ("DELETE", "/sessions/1", None)
CLEAR = ("POST", "/sessions/clear", RIGHT)
NEW_PASSWORD = ("PATCH", "/auth/account", RIGHT | {"new_password": "another one"})
DELETE_ACCOUNT = ("POST", "/auth/account/delete", RIGHT)


def send(client, request):
    method, path, body = request
    return client.request(method, path, json=body)


@contextmanager
def next_save_paused() -> Iterator[Event]:
    """Stop the next request that saves something right before it does.

    It goes on when the block ends, or after ten seconds. The event says that it has
    arrived there.
    """
    arrived, go_on = Event(), Event()

    @event.listens_for(SessionLocal, "before_commit", once=True)
    def pause(_):
        arrived.set()
        go_on.wait(timeout=10)

    try:
        yield arrived
    finally:
        go_on.set()


@pytest.mark.parametrize(
    ("first", "second", "answer", "statuses", "set_count"),
    [
        (DONE, ADD_SET, 409, ["done"], 1),
        (ADD_SET, DONE, 200, ["done"], 2),
        (ADD_SET, EDIT_OLD_COPY, 409, ["open"], 2),
        (EMPTY_IT, ADD_SET, 201, ["open"], 1),
        (SKIP, START, 201, ["open", "skipped"], 1),
        (SKIP, DONE, 409, ["skipped"], 1),
        (DELETE, ADD_SET, 403, [], 0),
        (ADD_SET, DELETE, 204, [], 0),
        (ADD_SET, CLEAR, 200, [], 0),
        (ADD_PAST, CLEAR, 200, [], 0),
        (NEW_PASSWORD, ADD_SET, 401, ["open"], 1),
        (DELETE_ACCOUNT, START, 401, [], 0),
        (DELETE_ACCOUNT, ADD_PAST, 401, [], 0),
        (DELETE_ACCOUNT, DELETE_ACCOUNT, 401, [], 0),
    ],
)
def test_the_second_change_waits_and_then_sees_the_first(
    lifter, db, first, second, answer, statuses, set_count
):
    add_set(lifter, start_session(lifter))

    with ThreadPoolExecutor(2) as pool:
        with next_save_paused() as arrived:
            one = pool.submit(send, lifter, first)
            assert arrived.wait(timeout=5)
            two = pool.submit(send, lifter, second)
            with pytest.raises(TimeoutError):
                two.result(timeout=0.3)

        assert one.result(timeout=5).is_success
        assert two.result(timeout=5).status_code == answer
    found = db.scalars(text("SELECT status FROM sessions ORDER BY status")).all()
    assert found == statuses
    assert db.scalar(text("SELECT count(*) FROM sets")) == set_count


def test_people_do_not_wait_for_each_other(lifter, other_lifter):
    with ThreadPoolExecutor(2) as pool, next_save_paused() as arrived:
        pool.submit(start_session, lifter)
        assert arrived.wait(timeout=5)

        pool.submit(start_session, other_lifter).result(timeout=5)


@pytest.mark.parametrize(
    ("path", "form", "status_code"),
    [
        ("/today/1/add-set", {"exercise_name": "Squat"}, 400),
        ("/workouts/1/edit", {"status": "done"}, 400),
        ("/account", {"password": "wrong"}, 400),
        ("/account", {"email": "a@example.com", "password": "wrong"}, 403),
        ("/today/start", {}, 409),
        ("/workouts/1/delete", {}, 303),
    ],
)
def test_the_account_is_free_again_before_the_answer_is_sent(
    lifter, path, form, status_code
):
    """Some hosts pause an app once it has answered. A lock would then stay on."""
    start_session(lifter)

    async def watched_app(scope, receive, send):
        async def check_and_send(message):
            if message["type"] == "http.response.start":
                with engine.begin() as connection:
                    connection.execute(text("SELECT id FROM users FOR UPDATE NOWAIT"))
            await send(message)

        await app(scope, receive, check_and_send)

    client = TestClient(watched_app, cookies=lifter.cookies, follow_redirects=False)

    assert client.post(path, data=form).status_code == status_code


def test_reading_does_not_wait_for_a_change(lifter):
    add_set(lifter, start_session(lifter))

    with ThreadPoolExecutor(2) as pool, next_save_paused() as arrived:
        pool.submit(send, lifter, DONE)
        assert arrived.wait(timeout=5)

        reading = pool.submit(lifter.get, "/sessions/open").result(timeout=5)
        assert reading.json()["status"] == "open"


def test_a_page_is_from_one_moment_even_if_something_changes_meanwhile(
    lifter, db, monkeypatch
):
    """History reads the open workout, and then the closed ones."""
    start_session(lifter)
    read_closed = workouts.list_closed_sessions

    def read_closed_a_bit_later(*args):
        db.execute(text("UPDATE sessions SET status = 'done', ended_at = now()"))
        db.commit()
        return read_closed(*args)

    monkeypatch.setattr(workouts, "list_closed_sessions", read_closed_a_bit_later)

    page = lifter.get("/history")

    assert page.status_code == 200
    assert "No closed workouts yet" in page.text


@pytest.mark.parametrize(
    "request_", [START, ADD_PAST, ADD_SET, EMPTY_IT, DONE, SKIP, CLEAR]
)
def test_an_answer_never_needs_what_may_be_deleted_by_then(lifter, db, request_):
    """Its turn ends with the commit, and the next one may delete everything."""
    if request_ is not START:
        start_session(lifter)

    @event.listens_for(SessionLocal, "after_commit", once=True)
    def delete_everything(_):
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE users, sessions, sets"))

    response = send(lifter, request_)

    assert response.is_success
    assert db.scalar(text("SELECT count(*) FROM users")) == 0
    if request_ is ADD_PAST:
        assert len(response.json()["sets"]) == 3
