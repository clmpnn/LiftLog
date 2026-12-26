"""Small steps that many tests share."""

from html.parser import HTMLParser
from typing import Any

from fastapi.testclient import TestClient

BENCH_PRESS = {"exercise_name": "Bench press", "weight": 82.5, "reps": 5}


def start_session(client: TestClient) -> int:
    response = client.post("/sessions")
    assert response.status_code == 201, response.text
    return response.json()["id"]


def add_set(client: TestClient, session_id: int, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/sessions/{session_id}/sets", json=BENCH_PRESS | changes)
    assert response.status_code == 201, response.text
    return response.json()


def close_session(client: TestClient, session_id: int, how: str) -> None:
    response = client.post(f"/sessions/{session_id}/{how}")
    assert response.status_code == 200, response.text


PAST_SESSION = {
    "status": "done",
    "started_at": "2026-12-24T17:05:30Z",
    "ended_at": "2026-12-24T18:20:10Z",
    "sets": [
        BENCH_PRESS,
        {"exercise_name": "Squat", "weight": 100, "reps": 3},
        {
            "exercise_name": "Deadlift",
            "weight": 140,
            "reps": 1,
            "reference_url": "https://example.com/deadlift",
        },
    ],
}


def add_past_session(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/sessions", json=PAST_SESSION | changes)
    assert response.status_code == 201, response.text
    return response.json()


def names(session: dict[str, Any]) -> list[str]:
    """Return the exercise names in a session, in the order of its sets."""
    assert [item["set_number"] for item in session["sets"]] == list(
        range(1, len(session["sets"]) + 1)
    )
    return [item["exercise_name"] for item in session["sets"]]


class FormReader(HTMLParser):
    """Collects what a browser would send for the form on a page."""

    def __init__(self, page: str) -> None:
        super().__init__()
        self.fields: dict[str, str] = {}
        self.feed(page)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        field = dict(attrs)
        if tag != "input" or "name" not in field:
            return
        if field.get("type") in ("checkbox", "radio") and "checked" not in field:
            return
        self.fields[field["name"]] = field.get("value") or ""


def form_on(client: TestClient, path: str) -> dict[str, str]:
    response = client.get(path)
    assert response.status_code == 200, response.text
    return FormReader(response.text).fields
