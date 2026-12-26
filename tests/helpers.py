"""Small steps that many tests share."""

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
