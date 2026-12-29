"""The demo: a real account with sample workouts, for one visitor and one day."""

import re
from html import unescape

import pytest
from sqlalchemy import func, select, text

from app import demo, mail
from app.config import settings
from app.db import SessionLocal
from app.models import User, WorkoutSession
from tests.helpers import form_on, start_session

MAKE_OLD = text("UPDATE users SET created_at = now() - interval '25 hours'")


@pytest.fixture
def guest(visitor):
    """A visitor who pressed "Try the demo"."""
    response = visitor.post("/demo")
    assert (response.status_code, response.headers["location"]) == (303, "/today")
    return visitor


def email_of(client):
    return client.get("/auth/account").json()["email"]


def test_the_sign_in_page_offers_the_demo(visitor, monkeypatch):
    """So does the preview that LinkedIn and others make of a link to the app."""
    monkeypatch.setattr(settings, "app_url", "https://liftlog.example")
    page = visitor.get("/login").text
    preview = dict(re.findall(r'property="og:(\w+)" content="([^"]+)"', page))
    site, picture = preview["image"].split("/static/")

    assert re.search(r'<form method="post" action="/demo">\s*<button', page)
    assert "Try the demo" in preview["description"]
    assert site == "https://liftlog.example"
    assert visitor.get(f"/static/{picture}").headers["content-type"] == "image/png"


def test_the_demo_starts_with_a_workout_open_and_some_in_the_history(guest):
    today = guest.get("/today").text
    history = guest.get("/sessions").json()

    assert "This demo is yours alone" in unescape(today)
    assert "Bench press" in today
    assert guest.get("/sessions/open").json()["sets"][-1]["weight"] == 82.5
    assert [item["status"] for item in history] == ["skipped", "done", "done"]


def test_the_rule_holds_in_the_demo_too(guest):
    assert guest.post("/sessions").status_code == 409


def test_every_visitor_gets_a_demo_of_their_own(guest, sign_up):
    other = sign_up("someone@example.com")
    other.post("/logout")
    other.post("/demo")

    open_id = guest.get("/sessions/open").json()["id"]

    assert email_of(guest) != email_of(other)
    assert other.get(f"/sessions/{open_id}").status_code == 403


def test_the_pages_tell_the_password_and_it_works(guest):
    for path in ("/account", "/account/delete", "/history/clear"):
        assert demo.PASSWORD in guest.get(path).text, path

    form = form_on(guest, "/history/clear")
    guest.post(
        "/history/clear", data=form | {"confirm": "yes", "password": demo.PASSWORD}
    )

    assert guest.get("/sessions").json() == []


def test_a_normal_account_never_sees_the_demo_password(lifter):
    start_session(lifter)

    for path in ("/today", "/account", "/account/delete", "/history/clear"):
        assert demo.PASSWORD not in lifter.get(path).text, path


def test_a_demo_is_gone_after_a_day_and_a_normal_account_is_not(guest, lifter, db):
    start_session(lifter)
    db.execute(MAKE_OLD)
    db.commit()

    new_guest = demo.start_demo(db)

    assert db.scalars(select(User.email).order_by(User.id)).all() == [
        "lifter@example.com",
        new_guest.email,
    ]
    assert db.scalar(select(func.count(WorkoutSession.id))) == 1 + len(demo.SAMPLES)
    assert guest.get("/today").headers["location"] == "/login"


def test_a_demo_in_use_at_that_moment_is_left_alone(guest, db):
    db.execute(MAKE_OLD)
    db.commit()

    with SessionLocal() as busy:  # as in a request that is still changing something
        busy.scalar(select(User).with_for_update())
        demo.delete_old_demos(db)

    assert guest.get("/today").status_code == 200


def test_somebody_who_takes_the_demo_over_keeps_it(guest, db):
    mine = {"email": "me@example.org", "password": demo.PASSWORD}
    assert guest.patch("/auth/account", json=mine).status_code == 200
    db.execute(MAKE_OLD)
    db.commit()

    demo.delete_old_demos(db)

    assert email_of(guest) == "me@example.org"


def test_no_password_email_is_sent_to_a_demo(guest, monkeypatch):
    monkeypatch.setattr(mail, "send", lambda *_: pytest.fail("an email was sent"))

    response = guest.post("/auth/forgot-password", json={"email": email_of(guest)})

    assert response.status_code == 202  # the same answer as for any other address


def test_there_is_a_limit_to_how_many_run_at_once(guest, sign_up, monkeypatch):
    monkeypatch.setattr(demo, "LIMIT", 1)
    late = sign_up("late@example.com")
    late.post("/logout")

    response = late.post("/demo")

    assert response.status_code == 503
    assert "Too many people are trying the demo" in response.text
    assert late.get("/today").headers["location"] == "/login"


def test_another_website_cannot_start_a_demo(visitor):
    response = visitor.post("/demo", headers={"Sec-Fetch-Site": "cross-site"})

    assert response.status_code == 403


def test_the_demo_can_be_turned_off(visitor, monkeypatch):
    monkeypatch.setattr(settings, "demo", False)

    assert "/demo" not in visitor.get("/login").text
    assert visitor.post("/demo").status_code == 403
