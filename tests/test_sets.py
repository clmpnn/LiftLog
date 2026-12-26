"""What a set accepts, at the limits and beyond them."""

import json

import pytest

from tests.helpers import BENCH_PRESS, add_set, start_session


def test_sets_are_numbered_in_the_order_they_are_added(lifter):
    session_id = start_session(lifter)

    numbers = [add_set(lifter, session_id)["set_number"] for _ in range(3)]

    assert numbers == [1, 2, 3]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("weight", 0.01),
        ("weight", 9999.99),
        ("reps", 1),
        ("reps", 9999),
        ("exercise_name", "a"),
        ("exercise_name", "a" * 100),
        ("exercise_name", "Développé couché 🏋️"),
        ("reference_url", None),
        ("reference_url", "https://example.com/squat?view=side&t=30"),
    ],
)
def test_values_inside_the_limits_are_saved_as_sent(lifter, field, value):
    session_id = start_session(lifter)

    add_set(lifter, session_id, **{field: value})

    saved = lifter.get("/sessions/open").json()["sets"][0]
    assert saved == BENCH_PRESS | {"id": 1, "set_number": 1, "reference_url": None} | {
        field: value
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("weight", 0),
        ("weight", -20),
        ("weight", 0.001),  # would be rounded down to 0
        ("weight", 82.555),
        ("weight", 10000),
        ("weight", "heavy"),
        ("weight", None),
        ("weight", float("nan")),
        ("weight", float("inf")),
        ("reps", 0),
        ("reps", 10000),
        ("reps", 2.5),
        ("reps", 10**30),
        ("reps", ""),
        ("exercise_name", ""),
        ("exercise_name", "   "),
        ("exercise_name", "a" * 101),
        ("exercise_name", "Squat\x00"),  # PostgreSQL cannot store this character
        ("exercise_name", "\ud800"),  # half of a character
        ("exercise_name", 5),
        ("reference_url", ""),
        ("reference_url", "//example.com"),
        ("reference_url", "https://"),
        ("reference_url", "https://exa mple.com"),
        ("reference_url", " javascript:alert(1)"),
        ("reference_url", "java\nscript:alert(1)"),
        ("reference_url", "data:text/html,hi"),
        ("reference_url", "https://example.com/" + "a" * 2048),
    ],
)
def test_values_outside_the_limits_are_refused(lifter, field, value):
    session_id = start_session(lifter)

    response = lifter.post(
        f"/sessions/{session_id}/sets",
        content=json.dumps(BENCH_PRESS | {field: value}),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]
    assert lifter.get("/sessions/open").json()["sets"] == []


@pytest.mark.parametrize(
    ("typed", "saved"), [("82,5", 82.5), ("82,55", 82.55), (",5", 0.5), (" 7,0 ", 7)]
)
def test_a_decimal_comma_works_too(lifter, typed, saved):
    session_id = start_session(lifter)

    assert add_set(lifter, session_id, weight=typed)["weight"] == saved


@pytest.mark.parametrize(
    "typed", ["1,000", "1,234.5", "1.234,5", "82,555", ",", "8,,5"]
)
def test_a_comma_that_could_mean_something_else_is_refused(lifter, typed):
    session_id = start_session(lifter)

    response = lifter.post(
        f"/sessions/{session_id}/sets", json=BENCH_PRESS | {"weight": typed}
    )

    assert response.status_code == 400


@pytest.mark.parametrize("field", ["exercise_name", "weight", "reps"])
def test_a_missing_field_is_refused(lifter, field):
    session_id = start_session(lifter)
    body = {key: value for key, value in BENCH_PRESS.items() if key != field}

    response = lifter.post(f"/sessions/{session_id}/sets", json=body)

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]


@pytest.mark.parametrize("body", ["", "not json", "[]", "null", '{"weight": '])
def test_an_unreadable_body_is_a_400(lifter, body):
    session_id = start_session(lifter)

    response = lifter.post(
        f"/sessions/{session_id}/sets",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400
    assert list(response.json()["fields"]) == ["body"]


@pytest.mark.parametrize("session_id", ["abc", "0", "-1", "2147483648", "9" * 30])
def test_an_impossible_session_id_is_a_400(lifter, session_id):
    response = lifter.post(f"/sessions/{session_id}/done")

    assert response.status_code == 400
    assert list(response.json()["fields"]) == ["session_id"]


def test_the_name_and_url_are_tidied_before_saving(lifter):
    saved = add_set(
        lifter,
        start_session(lifter),
        exercise_name="  Front squat ",
        reference_url=" HTTPS://Example.com ",
    )

    assert saved["exercise_name"] == "Front squat"
    assert saved["reference_url"] == "https://example.com/"
