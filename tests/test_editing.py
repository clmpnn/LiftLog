"""Editing: everything in a session can change, but nothing changes unseen."""

from concurrent.futures import ThreadPoolExecutor
from html import unescape

import pytest
from sqlalchemy import text

from tests.helpers import (
    BENCH_PRESS,
    PAST_SESSION,
    FormReader,
    add_past_session,
    add_set,
    close_session,
    form_on,
    names,
    start_session,
)
from tests.test_pages import buttons, value_in


def everything_in(client):
    return client.get("/sessions/open").json(), client.get("/sessions").json()


def without_ids(session):
    """Return what a person sees of a session. Saving gives its sets new ids."""
    sets = [{**item, "id": None} for item in session["sets"]]
    return {**session, "sets": sets}


# The API


def test_everything_about_a_closed_session_can_change(lifter):
    session_id = add_past_session(lifter)["id"]
    changes = {
        "status": "skipped",
        "started_at": "2025-01-02T03:04:05Z",
        "ended_at": "2025-01-02T04:05:06Z",
        "sets": [
            {
                "exercise_name": "Overhead press",
                "weight": 42.25,
                "reps": 9,
                "reference_url": "https://example.com/press",
            }
        ],
    }

    response = lifter.put(f"/sessions/{session_id}", json=changes)

    assert response.status_code == 200
    saved = response.json()
    assert saved["id"] == session_id
    assert {name: saved[name] for name in ("status", "started_at", "ended_at")} == {
        name: changes[name] for name in ("status", "started_at", "ended_at")
    }
    assert [
        {name: item[name] for name in changes["sets"][0]} for item in saved["sets"]
    ] == changes["sets"]
    assert lifter.get(f"/sessions/{session_id}").json() == saved
    assert lifter.get("/sessions").json() == [saved]


def test_sending_back_what_you_got_changes_nothing(lifter):
    before = add_past_session(lifter)

    response = lifter.put(f"/sessions/{before['id']}", json=before)

    assert response.status_code == 200
    assert without_ids(response.json()) == without_ids(before)


def test_the_order_of_the_list_is_the_order_of_the_sets(lifter):
    session = add_past_session(lifter)
    assert names(session) == ["Bench press", "Squat", "Deadlift"]
    session["sets"].insert(0, session["sets"].pop())

    lifter.put(f"/sessions/{session['id']}", json=session)

    saved = lifter.get(f"/sessions/{session['id']}").json()
    assert names(saved) == ["Deadlift", "Bench press", "Squat"]


def test_the_open_session_can_be_edited_and_stays_open(lifter):
    session_id = start_session(lifter)
    add_set(lifter, session_id)
    session = lifter.get("/sessions/open").json()
    session["started_at"] = "2026-01-01T10:00:00Z"
    session["sets"][0]["reps"] = 6

    assert lifter.put(f"/sessions/{session_id}", json=session).status_code == 200

    saved = lifter.get("/sessions/open").json()
    assert saved["started_at"] == "2026-01-01T10:00:00Z"
    assert saved["sets"][0]["reps"] == 6
    assert add_set(lifter, session_id)["set_number"] == 2


def test_a_closed_session_can_be_opened_again_and_closed_again(lifter):
    session = add_past_session(lifter)
    session_id = session["id"]

    reopened = lifter.put(f"/sessions/{session_id}", json=session | {"status": "open"})

    assert reopened.status_code == 200
    assert reopened.json()["ended_at"] is None  # the old end does not count any more
    assert lifter.get("/sessions/open").json() == reopened.json()
    assert lifter.get("/sessions").json() == []
    assert add_set(lifter, session_id)["set_number"] == 4
    close_session(lifter, session_id, "done")


def test_opening_a_second_session_by_editing_is_refused(lifter):
    closed = add_past_session(lifter)
    start_session(lifter)
    before = everything_in(lifter)

    response = lifter.put(
        f"/sessions/{closed['id']}", json=closed | {"status": "open", "sets": []}
    )

    assert response.status_code == 409
    assert everything_in(lifter) == before


def test_two_edits_at_the_same_time_cannot_open_two_sessions(lifter):
    sessions = [add_past_session(lifter) for _ in range(6)]

    with ThreadPoolExecutor(6) as pool:
        edits = [
            pool.submit(
                lifter.put, f"/sessions/{item['id']}", json=item | {"status": "open"}
            )
            for item in sessions
        ]
        codes = sorted(edit.result().status_code for edit in edits)

    assert codes == [200] + [409] * 5
    assert len(lifter.get("/sessions").json()) == 5


def test_a_past_session_can_be_added_and_takes_its_place_in_history(lifter):
    newest = add_past_session(lifter, started_at="2026-12-24T17:00:00Z")
    oldest = add_past_session(lifter, started_at="2024-02-29T17:00:00Z")
    middle = add_past_session(lifter, started_at="2026-06-01T17:00:00+02:00")

    history = lifter.get("/sessions").json()

    assert [item["id"] for item in history] == [
        newest["id"],
        middle["id"],
        oldest["id"],
    ]
    assert middle["started_at"] == "2026-06-01T15:00:00Z"
    assert names(middle) == ["Bench press", "Squat", "Deadlift"]


@pytest.mark.parametrize("body", [None, {}])
def test_no_body_or_an_empty_one_starts_a_session_now(lifter, body):
    response = lifter.post("/sessions", json=body)

    assert response.status_code == 201
    assert response.json()["status"] == "open"


BAD_CHANGES = [
    ({"status": "paused"}, ["status"]),
    ({"status": None}, ["status"]),
    ({"started_at": "yesterday"}, ["started_at"]),
    ({"started_at": "2026-12-24T17:05:30"}, ["started_at"]),  # in which time zone?
    ({"started_at": "1999-12-31T23:59:59Z"}, ["started_at"]),
    ({"started_at": "2100-01-01T00:00:00Z"}, ["started_at"]),
    ({"ended_at": None}, ["ended_at"]),
    ({"ended_at": "2026-12-24T17:05:29Z"}, ["ended_at"]),  # a second before the start
    ({"sets": None}, ["sets"]),
    ({"sets": [BENCH_PRESS, BENCH_PRESS | {"weight": 0}]}, ["sets.1.weight"]),
    ({"sets": [BENCH_PRESS | {"reps": -1}]}, ["sets.0.reps"]),
    ({"sets": [BENCH_PRESS | {"exercise_name": " "}]}, ["sets.0.exercise_name"]),
    (
        {"sets": [BENCH_PRESS | {"reference_url": "javascript:alert(1)"}]},
        ["sets.0.reference_url"],
    ),
]


@pytest.mark.parametrize(("change", "fields"), BAD_CHANGES)
def test_bad_input_is_refused_and_changes_nothing(lifter, change, fields):
    before = add_past_session(lifter)

    edited = lifter.put(f"/sessions/{before['id']}", json=PAST_SESSION | change)
    added = lifter.post("/sessions", json=PAST_SESSION | change)

    for response in (edited, added):
        assert response.status_code == 400
        assert list(response.json()["fields"]) == fields
    assert lifter.get("/sessions").json() == [before]


@pytest.mark.parametrize("field", ["status", "started_at", "ended_at", "sets"])
def test_an_edit_has_to_be_complete(lifter, field):
    """Otherwise a forgotten list of sets would delete all of them."""
    before = add_past_session(lifter)
    body = {name: value for name, value in PAST_SESSION.items() if name != field}

    response = lifter.put(f"/sessions/{before['id']}", json=body)

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]
    assert lifter.get("/sessions").json() == [before]


def test_a_missing_time_zone_is_explained(lifter):
    response = lifter.post(
        "/sessions", json=PAST_SESSION | {"started_at": "2026-12-24T17:05:30"}
    )

    assert "time zone" in response.json()["fields"]["started_at"]


def test_an_edit_of_an_old_copy_is_refused(lifter):
    session_id = start_session(lifter)
    old_copy = lifter.get("/sessions/open").json()
    add_set(lifter, session_id)  # meanwhile, on the phone

    response = lifter.put(f"/sessions/{session_id}", json=old_copy)

    assert response.status_code == 409
    assert "changed since" in response.json()["detail"]
    assert len(lifter.get("/sessions/open").json()["sets"]) == 1


def test_every_change_gives_a_new_version(lifter):
    session = add_past_session(lifter)
    versions = {session["version"]}
    path = f"/sessions/{session['id']}"

    for change in (
        {"status": "skipped"},
        {"started_at": "2026-12-24T17:05:31Z"},
        {"ended_at": "2026-12-24T18:20:11Z"},
        {"sets": [BENCH_PRESS]},
        {"sets": [BENCH_PRESS | {"exercise_name": "Bench Press"}]},
        {"sets": [BENCH_PRESS | {"weight": 82.51}]},
        {"sets": [BENCH_PRESS | {"reps": 6}]},
        {"sets": [BENCH_PRESS | {"reference_url": "https://example.com/"}]},
        {"sets": []},
    ):
        versions.add(lifter.put(path, json=PAST_SESSION | change).json()["version"])

    assert len(versions) == 10


def test_a_session_can_be_deleted_and_the_others_stay(lifter, db):
    first = add_past_session(lifter)
    second = add_past_session(lifter)

    response = lifter.delete(f"/sessions/{first['id']}")

    assert (response.status_code, response.content) == (204, b"")
    assert lifter.get("/sessions").json() == [second]
    assert db.scalar(text("SELECT count(*) FROM sets")) == 3
    assert lifter.get(f"/sessions/{first['id']}").status_code == 403


def test_deleting_the_open_session_makes_room_for_a_new_one(lifter):
    lifter.delete(f"/sessions/{start_session(lifter)}")

    assert lifter.get("/sessions/open").json() is None
    start_session(lifter)


def test_nobody_can_read_edit_or_delete_another_users_session(lifter, other_lifter):
    theirs = add_past_session(other_lifter)
    path = f"/sessions/{theirs['id']}"

    assert lifter.get(path).status_code == 403
    assert lifter.put(path, json=PAST_SESSION | {"sets": []}).status_code == 403
    assert lifter.delete(path).status_code == 403
    assert other_lifter.get("/sessions").json() == [theirs]


def test_done_never_puts_the_end_before_the_start(lifter):
    """An edit can move the start to any day, even a later one."""
    session = lifter.get(f"/sessions/{start_session(lifter)}").json()
    session["started_at"] = "2099-01-01T00:00:00Z"
    lifter.put(f"/sessions/{session['id']}", json=session)

    closed = lifter.post(f"/sessions/{session['id']}/done").json()

    assert closed["ended_at"] == closed["started_at"]


# The edit page


@pytest.fixture
def workout(lifter):
    """A closed workout of three sets, and the address of its edit page."""
    session = add_past_session(lifter)
    return session, f"/workouts/{session['id']}/edit"


def saved_state(client, session):
    return client.get(f"/sessions/{session['id']}").json()


def test_the_page_has_a_field_for_everything(lifter, workout):
    session, path = workout

    assert form_on(lifter, path) == {
        "version": session["version"],
        "status": "done",
        "started_at": "2026-12-24T17:05",
        "ended_at": "2026-12-24T18:20",
        "sets.0.was": "1",
        "sets.0.number": "1",
        "sets.0.exercise_name": "Bench press",
        "sets.0.weight": "82.5",
        "sets.0.reps": "5",
        "sets.0.reference_url": "",
        "sets.1.was": "2",
        "sets.1.number": "2",
        "sets.1.exercise_name": "Squat",
        "sets.1.weight": "100",
        "sets.1.reps": "3",
        "sets.1.reference_url": "",
        "sets.2.was": "3",
        "sets.2.number": "3",
        "sets.2.exercise_name": "Deadlift",
        "sets.2.weight": "140",
        "sets.2.reps": "1",
        "sets.2.reference_url": "https://example.com/deadlift",
    } | {
        f"sets.{index}.{field}": ""
        for index in range(3, 8)  # empty rows for new sets
        for field in ("number", "exercise_name", "weight", "reps", "reference_url")
    }


def test_saving_the_page_untouched_changes_nothing_not_even_the_seconds(
    lifter, workout
):
    session, path = workout

    response = lifter.post(path, data=form_on(lifter, path))

    assert response.status_code == 303
    assert without_ids(saved_state(lifter, session)) == without_ids(session)


def test_every_field_on_the_page_can_change(lifter, workout):
    session, path = workout
    form = form_on(lifter, path) | {
        "status": "skipped",
        "started_at": "2026-12-23T08:00",
        "ended_at": "2026-12-23T09:30",
        "sets.0.exercise_name": "Incline press",
        "sets.0.weight": "70.25",
        "sets.0.reps": "8",
        "sets.0.reference_url": "https://example.com/incline",
        "sets.2.reference_url": "",
    }

    response = lifter.post(path, data=form)

    assert response.status_code == 303
    assert response.headers["location"] == f"/history#workout-{session['id']}"
    saved = saved_state(lifter, session)
    assert saved["status"] == "skipped"
    assert saved["started_at"] == "2026-12-23T08:00:00Z"
    assert saved["ended_at"] == "2026-12-23T09:30:00Z"
    assert names(saved) == ["Incline press", "Squat", "Deadlift"]
    assert (saved["sets"][0]["weight"], saved["sets"][0]["reps"]) == (70.25, 8)
    assert saved["sets"][0]["reference_url"] == "https://example.com/incline"
    assert saved["sets"][2]["reference_url"] is None


@pytest.mark.parametrize(
    ("typed", "order"),
    [
        ({3: "1"}, ["Deadlift", "Bench press", "Squat"]),
        ({3: "2"}, ["Bench press", "Deadlift", "Squat"]),
        ({1: "3"}, ["Squat", "Deadlift", "Bench press"]),
        ({1: "2"}, ["Squat", "Bench press", "Deadlift"]),
        ({1: "2", 2: "1"}, ["Squat", "Bench press", "Deadlift"]),
        ({1: "3", 3: "1"}, ["Deadlift", "Squat", "Bench press"]),
        ({1: "3", 2: "1", 3: "2"}, ["Squat", "Deadlift", "Bench press"]),
        ({1: "99"}, ["Squat", "Deadlift", "Bench press"]),
        ({3: "0"}, ["Deadlift", "Bench press", "Squat"]),
        ({2: ""}, ["Bench press", "Squat", "Deadlift"]),  # stays where it is
    ],
)
def test_changing_a_number_moves_the_set_there(lifter, workout, typed, order):
    session, path = workout
    form = form_on(lifter, path)
    form |= {f"sets.{was - 1}.number": number for was, number in typed.items()}

    assert lifter.post(path, data=form).status_code == 303

    assert names(saved_state(lifter, session)) == order


def test_sets_can_be_deleted_and_added_in_one_go(lifter, workout):
    session, path = workout
    form = form_on(lifter, path) | {
        "sets.1.delete": "yes",
        "sets.3.exercise_name": "Row",
        "sets.3.weight": "60",
        "sets.3.reps": "10",
        "sets.5.number": "1",  # between them, an empty row that is ignored
        "sets.5.exercise_name": "Warm-up",
        "sets.5.weight": "20",
        "sets.5.reps": "15",
    }

    lifter.post(path, data=form)

    saved = saved_state(lifter, session)
    assert names(saved) == ["Warm-up", "Bench press", "Deadlift", "Row"]


def test_a_deleted_set_does_not_have_to_be_correct(lifter, workout):
    session, path = workout
    form = form_on(lifter, path)
    form |= {"sets.0.weight": "oops", "sets.0.number": "?", "sets.0.delete": "yes"}

    assert lifter.post(path, data=form).status_code == 303

    assert names(saved_state(lifter, session)) == ["Squat", "Deadlift"]


def test_clearing_all_fields_of_a_set_does_not_delete_it(lifter, workout):
    """That is what the tick is for. Without it, this looks like a mistake."""
    session, path = workout
    cleared = {f"sets.0.{field}": "" for field in ("exercise_name", "weight", "reps")}

    response = lifter.post(path, data=form_on(lifter, path) | cleared)

    assert response.status_code == 400
    assert "exercise name" in message_for("sets.0.exercise_name", response.text)
    assert saved_state(lifter, session) == session


def test_a_tick_survives_a_mistake_in_another_set(lifter, workout):
    _, path = workout
    form = form_on(lifter, path) | {"sets.0.delete": "yes", "sets.1.reps": "0"}

    fields = FormReader(lifter.post(path, data=form).text).fields

    assert fields["sets.0.delete"] == "yes"
    assert "sets.1.delete" not in fields


def message_for(field, page):
    """Return the message that belongs to a field, if there is one."""
    _, found, rest = page.partition(f'id="{field}-error">')
    return unescape(rest.partition("</p>")[0]) if found else None


def test_errors_stay_at_their_field_and_keep_what_was_typed(lifter, workout):
    session, path = workout
    wrong = {
        "started_at": "2026-12-24T19:00",
        "sets.0.number": "last",
        "sets.0.weight": "0",
        "sets.0.reps": "five",
        "sets.1.exercise_name": "",
        "sets.2.number": "1",  # the message has to follow the set, not the number
        "sets.2.reference_url": "javascript:alert(1)",
        "sets.4.exercise_name": "Row",
    }

    response = lifter.post(path, data=form_on(lifter, path) | wrong)

    assert response.status_code == 400
    page = response.text
    assert message_for("started_at", page) is None
    assert "not before the start" in message_for("ended_at", page)
    assert "1, 2, 3" in message_for("sets.0.number", page)
    assert "0.01 to 9999.99" in message_for("sets.0.weight", page)
    assert "whole number" in message_for("sets.0.reps", page)
    assert "exercise name" in message_for("sets.1.exercise_name", page)
    assert "https://" in message_for("sets.2.reference_url", page)
    assert page.count("<details open>") == 1  # so that this message is in view
    assert message_for("sets.2.number", page) is None
    assert "0.01 to 9999.99" in message_for("sets.3.weight", page)  # the new set
    for field, typed in wrong.items():
        assert value_in(field.replace("sets.4", "sets.3"), page) == typed
    assert saved_state(lifter, session) == session


@pytest.mark.parametrize("field", ["started_at", "ended_at"])
@pytest.mark.parametrize("typed", ["", "soon", "2026-13-40T25:00", "0001-01-01T00:00"])
def test_a_time_that_is_none_is_pointed_out(lifter, workout, field, typed):
    session, path = workout

    response = lifter.post(path, data=form_on(lifter, path) | {field: typed})

    assert response.status_code == 400
    assert message_for(field, response.text).startswith("Enter a date and time")
    assert saved_state(lifter, session) == session


def test_an_end_in_the_same_minute_as_the_start_is_fine(lifter, workout):
    """The start was at 17:05:30, but the page only shows 17:05."""
    session, path = workout

    response = lifter.post(
        path, data=form_on(lifter, path) | {"ended_at": "2026-12-24T17:05"}
    )

    assert response.status_code == 303
    assert saved_state(lifter, session)["ended_at"] == session["started_at"]


def test_a_page_that_was_open_too_long_overwrites_nothing(lifter):
    session_id = start_session(lifter)
    path = f"/workouts/{session_id}/edit"
    old_page = form_on(lifter, path)
    add_set(lifter, session_id, exercise_name="Added on the phone")

    response = lifter.post(path, data=old_page | {"started_at": "2026-01-01T10:00"})

    assert response.status_code == 409
    assert "nothing was saved" in response.text
    assert value_in("sets.0.exercise_name", response.text) == "Added on the phone"
    session = lifter.get("/sessions/open").json()
    assert names(session) == ["Added on the phone"]
    assert not session["started_at"].startswith("2026-01-01")
    # The page now holds the newest version, so saving works again.
    assert lifter.post(path, data=form_on(lifter, path)).status_code == 303


def test_a_workout_can_be_opened_again_on_the_page(lifter, workout):
    session, path = workout

    response = lifter.post(path, data=form_on(lifter, path) | {"status": "open"})

    assert (response.status_code, response.headers["location"]) == (303, "/today")
    assert lifter.get("/sessions/open").json()["id"] == session["id"]
    assert buttons(lifter.get("/today").text) == ["Done", "Skip"]


def test_opening_a_second_workout_on_the_page_is_refused(lifter, workout):
    session, path = workout
    start_session(lifter)
    form = form_on(lifter, path) | {"status": "open", "sets.0.reps": "7"}

    response = lifter.post(path, data=form)

    assert response.status_code == 409
    assert "Another workout is open." in message_for("status", response.text)
    assert 'value="open" checked autofocus' in response.text
    assert value_in("sets.0.reps", response.text) == "7"  # nothing has to be retyped
    assert saved_state(lifter, session) == session


def test_a_past_workout_can_be_added_on_the_page(lifter):
    form = form_on(lifter, "/workouts/new") | {
        "started_at": "2026-12-20T09:00",
        "ended_at": "2026-12-20T10:15",
        "sets.0.exercise_name": "Squat",
        "sets.0.weight": "100",
        "sets.0.reps": "5",
        "sets.1.exercise_name": "Lunge",
        "sets.1.weight": "20",
        "sets.1.reps": "12",
    }
    assert form["status"] == "done"

    response = lifter.post("/workouts/new", data=form)

    session = lifter.get("/sessions").json()[0]
    assert response.status_code == 303
    assert response.headers["location"] == f"/history#workout-{session['id']}"
    assert session["started_at"] == "2026-12-20T09:00:00Z"
    assert names(session) == ["Squat", "Lunge"]


def test_an_empty_past_workout_is_refused_next_to_its_fields(lifter):
    response = lifter.post("/workouts/new", data=form_on(lifter, "/workouts/new"))

    assert response.status_code == 400
    assert "date and time" in message_for("started_at", response.text)
    assert "date and time" in message_for("ended_at", response.text)
    assert lifter.get("/sessions").json() == []


def test_a_very_long_workout_can_still_be_edited(lifter):
    session = add_past_session(lifter, sets=[BENCH_PRESS] * 300)
    path = f"/workouts/{session['id']}/edit"

    response = lifter.post(
        path, data=form_on(lifter, path) | {"sets.299.exercise_name": "The last one"}
    )

    assert response.status_code == 303
    assert names(saved_state(lifter, session))[-1] == "The last one"


def test_quotes_and_html_in_a_name_survive_editing(lifter):
    name = """5" "strict" <b>curl</b> & 'press'"""
    session = add_past_session(lifter, sets=[BENCH_PRESS | {"exercise_name": name}])
    path = f"/workouts/{session['id']}/edit"

    assert "<b>curl" not in lifter.get(path).text
    lifter.post(path, data=form_on(lifter, path))

    assert names(saved_state(lifter, session)) == [name]


# Deleting a workout on its page


def test_deleting_asks_first_and_says_what_goes(lifter, workout):
    session, path = workout
    delete_path = f"/workouts/{session['id']}/delete"
    assert f'<a href="{delete_path}">Delete workout</a>' in lifter.get(path).text

    page = lifter.get(delete_path).text

    assert "<strong>3 sets</strong>" in page
    assert buttons(page) == ["Delete workout"]
    assert lifter.get("/sessions").json() == [session]  # looking deletes nothing


@pytest.mark.parametrize(("status", "page"), [("done", "/history"), ("open", "/today")])
def test_deleting_leads_back_and_says_so_once(lifter, status, page):
    session = add_past_session(lifter, status=status)

    response = lifter.post(f"/workouts/{session['id']}/delete")

    assert (response.status_code, response.headers["location"]) == (303, page)
    assert everything_in(lifter) == (None, [])
    assert "The workout is deleted." in lifter.get(page).text
    assert "The workout is deleted." not in lifter.get(page).text


def test_the_pages_of_another_users_workout_are_closed(lifter, other_lifter):
    theirs = add_past_session(other_lifter)

    for action in ("edit", "delete"):
        path = f"/workouts/{theirs['id']}/{action}"
        assert lifter.get(path).status_code == 403
        assert lifter.post(path, data={"status": "done"}).status_code == 403
    assert other_lifter.get("/sessions").json() == [theirs]


# Getting there


def test_today_and_history_lead_to_editing(lifter, workout):
    session, path = workout
    history = lifter.get("/history").text
    assert f'<article id="workout-{session["id"]}">' in history  # where saving leads
    assert f'<a href="{path}"' in history
    assert 'href="/workouts/new"' in history

    session_id = start_session(lifter)
    assert f'<a href="/workouts/{session_id}/edit">' in lifter.get("/today").text
