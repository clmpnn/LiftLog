"""Accounts, the login cookie, and requests that must be turned away."""

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from app import api, editing, pages
from app.config import EXAMPLE_SECRET_KEY, Settings
from tests.conftest import PASSWORD

ACCOUNT = {"email": "lifter@example.com", "password": PASSWORD}

OPEN_TO_EVERYONE = {
    "/",
    *("/signup", "/login", "/demo", "/forgot-password", "/reset-password"),
    *("/auth/signup", "/auth/login", "/auth/forgot-password", "/auth/reset-password"),
}


def routes_that_need_a_login(*routers):
    return [
        (method, route.path.replace("{session_id}", "1"))
        for router in routers
        for route in router.routes
        for method in route.methods
        if route.path not in OPEN_TO_EVERYONE
    ]


@pytest.mark.parametrize(("method", "path"), routes_that_need_a_login(api.router))
def test_the_api_answers_401_without_a_login(visitor, method, path):
    body = {"exercise_name": "Squat", "weight": 1, "reps": 1}

    response = visitor.request(method, path, json=body if "sets" in path else None)

    assert response.status_code == 401
    assert response.json() == {"detail": "Sign in first."}


@pytest.mark.parametrize(
    ("method", "path"), routes_that_need_a_login(pages.router, editing.router)
)
def test_the_pages_lead_to_sign_in_without_a_login(visitor, method, path):
    response = visitor.request(method, path)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_signing_up_signs_you_in_and_stores_only_a_hash(visitor, db):
    response = visitor.post("/auth/signup", json=ACCOUNT)

    assert response.status_code == 201
    assert response.json() == {"id": 1, "email": "lifter@example.com"}
    assert visitor.get("/sessions").status_code == 200
    stored = db.scalar(text("SELECT password_hash FROM users"))
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_an_email_can_only_be_used_once_whatever_its_case(lifter, visitor):
    response = visitor.post(
        "/auth/signup", json=ACCOUNT | {"email": "LIFTER@Example.com"}
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "nope"),
        ("email", ""),
        ("email", "a@example.com\x00"),
        ("password", "7 chars"),
        ("password", "x" * 129),
    ],
)
def test_a_bad_email_or_password_is_refused_at_sign_up(visitor, field, value):
    response = visitor.post("/auth/signup", json=ACCOUNT | {field: value})

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]


def test_log_in_and_out(lifter):
    assert lifter.post("/auth/logout").status_code == 204
    assert lifter.get("/sessions").status_code == 401

    assert lifter.post("/auth/login", json=ACCOUNT).status_code == 200
    assert lifter.get("/sessions").status_code == 200


def test_a_failed_login_does_not_reveal_whether_the_email_exists(lifter, visitor):
    wrong_password = visitor.post(
        "/auth/login", json=ACCOUNT | {"password": "not the password"}
    )
    unknown_email = visitor.post(
        "/auth/login", json=ACCOUNT | {"email": "nobody@example.com"}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert visitor.get("/sessions").status_code == 401


def test_the_login_cookie_is_out_of_reach_of_scripts_and_other_sites(visitor):
    cookie = visitor.post("/auth/signup", json=ACCOUNT).headers["set-cookie"]

    assert cookie.startswith("liftlog_login=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_a_changed_cookie_is_worthless(lifter, visitor):
    cookie = lifter.cookies["liftlog_login"]
    visitor.cookies["liftlog_login"] = "x" + cookie[1:]

    assert visitor.get("/sessions").status_code == 401


def test_a_cookie_for_a_deleted_account_is_worthless(lifter, db):
    db.execute(text("DELETE FROM users"))
    db.commit()

    assert lifter.get("/sessions").status_code == 401
    assert lifter.get("/login").status_code == 200  # and not a redirect in circles


@pytest.mark.parametrize("path", ["/sessions", "/today/start"])
@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"},
        {"Sec-Fetch-Site": "same-site", "Origin": "https://other.testserver"},
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
    ],
)
def test_another_website_cannot_act_for_a_signed_in_user(lifter, path, headers):
    assert lifter.post(path, headers=headers).status_code == 403
    assert lifter.get("/sessions/open").json() is None


@pytest.mark.parametrize(
    ("method", "path"),
    [
        (method, path)
        for method, path in routes_that_need_a_login(
            api.router, pages.router, editing.router
        )
        if method != "GET"
    ],
)
def test_every_route_that_changes_something_refuses_other_websites(
    lifter, method, path
):
    response = lifter.request(method, path, headers={"Sec-Fetch-Site": "cross-site"})

    assert response.status_code == 403
    assert "This request came from another website." in response.text


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin", "Origin": "http://testserver"},
        # Behind a proxy that changes the Host header, only the browser knows.
        {"Sec-Fetch-Site": "same-origin", "Origin": "https://liftlog.example"},
        {"Origin": "http://testserver"},
    ],
)
def test_the_apps_own_pages_can(lifter, headers):
    assert lifter.post("/sessions", headers=headers).status_code == 201


def test_a_link_from_another_website_still_opens(lifter):
    response = lifter.get("/today", headers={"Sec-Fetch-Site": "cross-site"})

    assert response.status_code == 200


def test_the_example_secret_key_only_works_with_a_local_database():
    local = "postgresql://liftlog:liftlog@localhost/liftlog"
    remote = "postgresql://liftlog:liftlog@db.example.com/liftlog"

    Settings(database_url=local, secret_key=EXAMPLE_SECRET_KEY)
    with pytest.raises(ValidationError, match="still the example value"):
        Settings(database_url=remote, secret_key=EXAMPLE_SECRET_KEY)


def test_the_login_cookie_needs_https_unless_told_otherwise(monkeypatch):
    monkeypatch.delenv("COOKIE_SECURE")

    assert Settings(_env_file=None).cookie_secure is True
