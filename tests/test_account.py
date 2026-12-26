"""Changing the email and the password, and deleting the account."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from tests.conftest import PASSWORD
from tests.helpers import add_past_session, form_on, start_session
from tests.test_pages import buttons, error_under, value_in

NEW_PASSWORD = "battery staple horse"


def log_in(email, password):
    """Try to sign in on another device, and return that device with the answer."""
    device = TestClient(app, follow_redirects=False)
    account = {"email": email, "password": password}
    return device, device.post("/auth/login", json=account).status_code


# The API


def test_the_account_shows_only_what_it_should(lifter):
    response = lifter.get("/auth/account")

    assert response.status_code == 200
    assert response.json() == {"id": 1, "email": "lifter@example.com"}


def test_the_email_can_change_and_everything_else_stays(lifter):
    session = add_past_session(lifter)
    phone, _ = log_in("lifter@example.com", PASSWORD)

    response = lifter.patch(
        "/auth/account", json={"email": "New@Example.com", "password": PASSWORD}
    )

    assert response.status_code == 200
    assert response.json() == {"id": 1, "email": "new@example.com"}
    assert log_in("new@example.com", PASSWORD)[1] == 200
    assert log_in("lifter@example.com", PASSWORD)[1] == 401
    for device in (lifter, phone):  # both are still signed in
        assert device.get("/sessions").json() == [session]


def test_a_new_password_ends_every_other_login_but_not_this_one(lifter):
    session = add_past_session(lifter)
    phone, _ = log_in("lifter@example.com", PASSWORD)

    response = lifter.patch(
        "/auth/account", json={"new_password": NEW_PASSWORD, "password": PASSWORD}
    )

    assert response.status_code == 200
    assert lifter.get("/sessions").json() == [session]
    assert phone.get("/sessions").status_code == 401
    assert phone.get("/today").headers["location"] == "/login"
    assert log_in("lifter@example.com", PASSWORD)[1] == 401
    assert log_in("lifter@example.com", NEW_PASSWORD)[1] == 200


@pytest.mark.parametrize("change", [{}, {"email": "a@example.com"}])
def test_an_account_only_changes_with_its_own_password(lifter, change):
    body = change | {"new_password": NEW_PASSWORD, "password": "not the password"}

    response = lifter.patch("/auth/account", json=body)

    assert response.status_code == 403
    assert response.json() == {"detail": "Wrong password. Nothing was changed."}
    assert log_in("lifter@example.com", PASSWORD)[1] == 200


def test_an_email_that_is_taken_is_refused_and_nothing_changes(lifter, other_lifter):
    body = {"email": "Other@example.com", "new_password": NEW_PASSWORD}

    response = lifter.patch("/auth/account", json=body | {"password": PASSWORD})

    assert response.status_code == 409
    assert lifter.get("/auth/account").json()["email"] == "lifter@example.com"
    assert log_in("lifter@example.com", PASSWORD)[1] == 200
    assert log_in("other@example.com", PASSWORD)[1] == 200


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"email": "a@example.com"}, "password"),
        ({"email": "nope", "password": PASSWORD}, "email"),
        ({"email": "", "password": PASSWORD}, "email"),
        ({"new_password": "7 chars", "password": PASSWORD}, "new_password"),
        ({"new_password": "", "password": PASSWORD}, "new_password"),
        ({"new_password": "x" * 129, "password": PASSWORD}, "new_password"),
    ],
)
def test_bad_account_input_is_refused(lifter, body, field):
    response = lifter.patch("/auth/account", json=body)

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]
    assert log_in("lifter@example.com", PASSWORD)[1] == 200


def test_deleting_an_account_takes_everything_in_it_and_nothing_else(
    lifter, other_lifter, db
):
    phone, _ = log_in("lifter@example.com", PASSWORD)
    add_past_session(lifter)
    start_session(lifter)
    theirs = add_past_session(other_lifter)

    response = lifter.post("/auth/account/delete", json={"password": PASSWORD})

    assert (response.status_code, response.content) == (204, b"")
    assert "liftlog_login" not in lifter.cookies
    for device in (lifter, phone):
        assert device.get("/sessions").status_code == 401
    assert log_in("lifter@example.com", PASSWORD)[1] == 401
    assert db.scalars(text("SELECT email FROM users")).all() == ["other@example.com"]
    assert db.scalar(text("SELECT count(*) FROM sets")) == 3
    assert other_lifter.get("/sessions").json() == [theirs]


@pytest.mark.parametrize(
    ("body", "status_code"),
    [({"password": "not the password"}, 403), ({}, 400), (None, 400)],
)
def test_an_account_is_only_deleted_with_its_password(lifter, body, status_code):
    add_past_session(lifter)

    response = lifter.post("/auth/account/delete", json=body)

    assert response.status_code == status_code
    assert len(lifter.get("/sessions").json()) == 1


def test_an_email_is_free_again_after_deleting_its_account(lifter, sign_up):
    lifter.post("/auth/account/delete", json={"password": PASSWORD})

    assert sign_up("lifter@example.com").get("/sessions").json() == []


# The pages


def test_the_account_page_saves_and_says_so_once(lifter):
    form = form_on(lifter, "/account")
    assert form == {"email": "lifter@example.com", "new_password": "", "password": ""}

    response = lifter.post(
        "/account", data=form | {"email": "new@example.com", "password": PASSWORD}
    )

    assert (response.status_code, response.headers["location"]) == (303, "/account")
    page = lifter.get("/account").text
    assert "Your changes are saved." in page
    assert value_in("email", page) == "new@example.com"
    assert "Your changes are saved." not in lifter.get("/account").text
    assert log_in("new@example.com", PASSWORD)[1] == 200  # the password is the same


def test_the_password_can_change_on_the_page(lifter):
    form = form_on(lifter, "/account")

    lifter.post(
        "/account", data=form | {"new_password": NEW_PASSWORD, "password": PASSWORD}
    )

    assert lifter.get("/account").status_code == 200  # still signed in
    assert log_in("lifter@example.com", NEW_PASSWORD)[1] == 200


@pytest.mark.parametrize(
    ("change", "status_code", "field", "message"),
    [
        ({"password": ""}, 400, "password", "Enter a password"),
        ({"password": "not the password"}, 403, "password", "Wrong password."),
        ({"email": ""}, 400, "email", "Enter a valid email"),
        ({"email": "other@example.com"}, 409, "email", "already exists"),
        ({"new_password": "7 chars"}, 400, "new_password", "8 to 128"),
    ],
)
def test_account_errors_stay_next_to_their_field(
    lifter, other_lifter, change, status_code, field, message
):
    form = {"email": "new@example.com", "new_password": "", "password": PASSWORD}

    response = lifter.post("/account", data=form | change)

    assert response.status_code == status_code
    assert message in error_under(field, response.text)
    for name in {"email", "new_password", "password"} - {field}:
        assert error_under(name, response.text) is None
    for password in (PASSWORD, "not the password", "7 chars"):
        assert password not in response.text  # a password is never sent back
    assert lifter.get("/auth/account").json()["email"] == "lifter@example.com"


def test_signing_out_is_on_the_account_page(lifter):
    page = lifter.get("/account").text

    assert buttons(page) == ["Save changes", "Sign out"]
    assert '<form method="post" action="/logout">' in page


def test_deleting_the_account_on_the_page(lifter):
    add_past_session(lifter)

    page = lifter.get("/account/delete").text
    unticked = lifter.post("/account/delete", data={"password": PASSWORD})
    wrong = lifter.post("/account/delete", data={"confirm": "yes", "password": "?"})
    still_there = lifter.get("/sessions").json()
    right = lifter.post(
        "/account/delete", data={"confirm": "yes", "password": PASSWORD}
    )

    assert "lifter@example.com" in page
    assert "<strong>1 workout</strong>" in page
    assert "<strong>3 sets</strong>" in page
    assert unticked.status_code == 400
    assert "Tick this box" in unticked.text
    assert wrong.status_code == 403
    assert "Wrong password." in error_under("password", wrong.text)
    assert len(still_there) == 1
    assert (right.status_code, right.headers["location"]) == (303, "/login")
    assert "Your account is deleted" in lifter.get("/login").text
    assert "Your account is deleted" not in lifter.get("/login").text  # only once
    assert "liftlog_login" not in lifter.cookies


def test_an_empty_account_can_be_deleted_too(lifter):
    page = lifter.get("/account/delete").text

    assert "workout" not in page.partition("<h1>")[2]
    assert buttons(page) == ["Delete account"]


def test_a_link_cannot_make_a_page_say_that_something_happened(visitor):
    """Notices come from the signed cookie, not from the address."""
    page = visitor.get("/login?notice=Your+account+is+deleted&account_deleted=true")

    assert "is deleted" not in page.text
