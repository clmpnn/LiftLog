"""Forgotten passwords: the link in the email, and everything it must not do."""

import re
import smtplib
import time
from concurrent.futures import ThreadPoolExecutor
from html import unescape

import pytest
from fastapi.testclient import TestClient

from app import recovery
from app.config import Settings, settings
from app.main import app
from tests.conftest import PASSWORD
from tests.helpers import FormReader, add_past_session, form_on
from tests.test_account import NEW_PASSWORD, log_in
from tests.test_pages import buttons, error_under, value_in
from tests.test_turns import next_save_paused

LIFTER = "lifter@example.com"
BAD_LINK = "This link is too old or was already used. Ask for a new one."


@pytest.fixture
def emails(capsys):
    """Return the emails since the last look. Without a mail server they are printed."""

    def read():
        printed = capsys.readouterr().out
        return re.findall(r"To: (\S+)\nSubject: .*?token=(\S+)", printed, re.S)

    return read


@pytest.fixture
def ask(visitor, emails):
    """Ask for a link, and return the token in the email, or None without an email."""

    def ask_for(email=LIFTER):
        response = visitor.post("/auth/forgot-password", json={"email": email})
        assert response.status_code == 202, response.text
        sent = emails()
        assert all(to == email for to, _ in sent)
        return sent[0][1] if sent else None

    return ask_for


@pytest.fixture
def clock(monkeypatch):
    """A clock that a test can put forward."""
    real_time = time.time

    class Clock:
        ahead = 0

    monkeypatch.setattr(time, "time", lambda: real_time() + Clock.ahead)
    return Clock


def reset(client, token, password=NEW_PASSWORD):
    body = {"token": token, "new_password": password}
    return client.post("/auth/reset-password", json=body)


# The whole way, on the pages


def test_a_forgotten_password_can_be_replaced(lifter, visitor, emails):
    session = add_past_session(lifter)
    assert '<a href="/forgot-password">' in visitor.get("/login").text

    asked = visitor.post("/forgot-password", data={"email": "Lifter@Example.com"})
    ((to, token),) = emails()
    told = visitor.get(asked.headers["location"]).text
    page = visitor.get(f"/reset-password?token={token}").text
    form = FormReader(page).fields
    saved = visitor.post("/reset-password", data=form | {"new_password": NEW_PASSWORD})

    assert (asked.status_code, asked.headers["location"]) == (303, "/forgot-password")
    assert to == LIFTER
    assert f"If {LIFTER} has an account" in told
    assert LIFTER in page
    assert buttons(page) == ["Save password"]
    assert (saved.status_code, saved.headers["location"]) == (303, "/login")
    assert "Your password is changed." in visitor.get("/login").text
    assert log_in(LIFTER, PASSWORD)[1] == 401
    device, status_code = log_in(LIFTER, NEW_PASSWORD)
    assert status_code == 200
    assert device.get("/sessions").json() == [session]


def test_the_email_has_the_whole_link(lifter, visitor, capsys, monkeypatch):
    monkeypatch.setattr(settings, "app_url", "https://liftlog.example")

    visitor.post("/auth/forgot-password", json={"email": LIFTER})

    email = capsys.readouterr().out
    link = re.search(r"^(https://liftlog\.example)(/reset-password\S+)$", email, re.M)
    assert visitor.get(link[2]).status_code == 200


# What a link can do, and for how long


def test_a_link_works_once(lifter, visitor, ask):
    token = ask()

    first = reset(visitor, token)
    second = reset(visitor, token, "a third password")

    assert (first.status_code, first.content) == (204, b"")
    assert (second.status_code, second.json()) == (403, {"detail": BAD_LINK})
    assert log_in(LIFTER, NEW_PASSWORD)[1] == 200


def test_using_one_link_ends_the_others(lifter, visitor, ask, clock):
    first = ask()
    clock.ahead = 10 * 60
    second = ask()
    assert None not in (first, second)

    assert reset(visitor, second).status_code == 204

    assert reset(visitor, first, "a third password").status_code == 403


@pytest.mark.parametrize(("minutes", "status_code"), [(59, 204), (61, 403)])
def test_a_link_works_for_one_hour(lifter, visitor, ask, clock, minutes, status_code):
    token = ask()
    clock.ahead = minutes * 60

    assert reset(visitor, token).status_code == status_code


@pytest.mark.parametrize(
    "change", [{"new_password": "changed on the page"}, {"email": "new@example.com"}]
)
def test_a_link_ends_when_the_account_changes(lifter, visitor, ask, change):
    """An old mailbox must not open the account after the address has changed."""
    token = ask()
    lifter.patch("/auth/account", json=change | {"password": PASSWORD})

    assert reset(visitor, token).status_code == 403


def test_a_link_for_a_deleted_account_is_refused(lifter, visitor, ask):
    token = ask()
    lifter.post("/auth/account/delete", json={"password": PASSWORD})

    assert reset(visitor, token).status_code == 403


def test_a_link_only_opens_its_own_account(lifter, other_lifter, visitor, ask):
    reset(visitor, ask())

    assert log_in("other@example.com", PASSWORD)[1] == 200
    assert other_lifter.get("/sessions").status_code == 200


def test_a_reset_ends_every_login(lifter, visitor, ask):
    """Whoever knew the old password is out, also in a browser that was signed in."""
    reset(visitor, ask())

    assert lifter.get("/sessions").status_code == 401


def test_a_link_signs_out_whoever_uses_it(lifter, other_lifter, ask):
    """Otherwise a shared browser would go on in the wrong account."""
    form = {"token": ask(), "new_password": NEW_PASSWORD}

    other_lifter.post("/reset-password", data=form)

    assert "Your password is changed." in other_lifter.get("/login").text
    assert other_lifter.get("/sessions").status_code == 401


def test_only_the_app_can_make_a_token(lifter, visitor, ask):
    token = ask()
    lifter_id, code = recovery.tokens.loads(token)
    made_up = [
        "",
        "nonsense",
        "ü",
        token[:-1],
        ("B" if token[0] == "A" else "A") + token[1:],
        lifter.cookies["liftlog_login"],  # signed too, but for something else
        recovery.tokens.dumps([lifter_id, "another code"]),
        recovery.tokens.dumps([lifter_id + 1, code]),
    ]

    for wrong in made_up:
        assert reset(visitor, wrong).status_code == 403, wrong
        assert (
            visitor.get("/reset-password", params={"token": wrong}).status_code == 403
        )
    assert reset(visitor, token).status_code == 204


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"new_password": NEW_PASSWORD}, "token"),
        ({"token": "x"}, "new_password"),
        ({"token": "x", "new_password": "7 chars"}, "new_password"),
        ({"token": "x", "new_password": "x" * 129}, "new_password"),
    ],
)
def test_the_reset_api_names_what_is_wrong(visitor, body, field):
    response = visitor.post("/auth/reset-password", json=body)

    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]


def test_a_bad_new_password_does_not_use_up_the_link(lifter, visitor, ask):
    token = ask()

    page = visitor.post(
        "/reset-password", data={"token": token, "new_password": "7 chars"}
    )

    assert page.status_code == 400
    assert "8 to 128" in error_under("new_password", page.text)
    assert "7 chars" not in page.text
    assert FormReader(page.text).fields["token"] == token
    assert reset(visitor, token).status_code == 204


def test_a_link_that_is_no_good_leads_to_a_new_one(lifter, visitor, ask):
    token = ask()
    reset(visitor, token)

    opened = visitor.get(f"/reset-password?token={token}")
    sent = visitor.post(
        "/reset-password", data={"token": token, "new_password": NEW_PASSWORD}
    )

    for page in (opened, sent):
        assert page.status_code == 403
        assert BAD_LINK in page.text
        assert buttons(page.text) == ["Send link"]


# Asking for a link


def test_the_answer_does_not_say_who_has_an_account(lifter, visitor, emails):
    known, unknown = (
        visitor.post("/auth/forgot-password", json={"email": email})
        for email in (LIFTER, "nobody@example.com")
    )

    assert known.status_code == unknown.status_code == 202
    assert known.json()["detail"].replace(LIFTER, "") == unknown.json()[
        "detail"
    ].replace("nobody@example.com", "")
    assert [to for to, _ in emails()] == [LIFTER]


def test_an_account_gets_one_email_every_five_minutes(lifter, other_lifter, ask, clock):
    """Otherwise anyone could fill someone's mailbox from here."""
    assert ask() is not None
    assert ask() is None

    assert ask("other@example.com") is not None  # it is a limit for each account
    clock.ahead = 5 * 60 + 1
    assert ask() is not None


@pytest.mark.parametrize("email", ["", "nope"])
def test_a_bad_address_is_pointed_out(visitor, email):
    page = visitor.post("/forgot-password", data={"email": email})
    api = visitor.post("/auth/forgot-password", json={"email": email})

    assert page.status_code == api.status_code == 400
    assert error_under("email", page.text) == "Enter a valid email address."
    assert api.json()["fields"] == {"email": "Enter a valid email address."}


def test_the_link_leads_to_this_app_whatever_the_request_says(lifter, capsys):
    """A made-up Host must not send the token to someone else's website."""
    evil = TestClient(app, base_url="https://evil.example", follow_redirects=False)
    headers = {"X-Forwarded-Host": "evil.example"}

    evil.post("/auth/forgot-password", json={"email": LIFTER}, headers=headers)

    email = capsys.readouterr().out
    assert "http://localhost:8000/reset-password?token=" in email
    assert "evil" not in email


@pytest.mark.parametrize("path", ["/forgot-password", "/reset-password"])
def test_other_websites_cannot_use_the_forms(lifter, visitor, emails, path):
    headers = {"Sec-Fetch-Site": "cross-site"}

    response = visitor.post(path, data={"email": LIFTER}, headers=headers)

    assert response.status_code == 403
    assert "another website" in response.text
    assert emails() == []


def test_someone_who_is_signed_in_can_ask_too(lifter):
    """Changing or deleting anything important takes the password."""
    assert '<a href="/forgot-password">' in lifter.get("/account").text

    assert form_on(lifter, "/forgot-password") == {"email": LIFTER}


# The mail server


class MailServer:
    """Stands in for smtplib and remembers what it was asked to do."""

    log: list = []
    failure: Exception | None = None

    def __init__(self, host, port, timeout, context=None):
        assert context is None or context.check_hostname
        self.log.append(("connect", host, port, "encrypted" if context else "plain"))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.log.append(("close",))

    def starttls(self, context):
        assert context.check_hostname
        self.log.append(("encrypt",))

    def login(self, user, password):
        if self.failure:
            raise self.failure
        self.log.append(("login", user, password))

    def send_message(self, message):
        self.log.append(("send", message))


@pytest.fixture
def mail_server(monkeypatch):
    monkeypatch.setattr(MailServer, "log", [])
    monkeypatch.setattr(MailServer, "failure", None)
    monkeypatch.setattr(smtplib, "SMTP", MailServer)
    monkeypatch.setattr(smtplib, "SMTP_SSL", MailServer)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_user", "log@example.com")
    monkeypatch.setattr(settings, "smtp_password", "secret")
    return MailServer


@pytest.mark.parametrize(
    ("port", "first_steps"),
    [
        (465, [("connect", "smtp.example.com", 465, "encrypted")]),
        (587, [("connect", "smtp.example.com", 587, "plain"), ("encrypt",)]),
    ],
)
def test_the_email_goes_out_over_an_encrypted_connection(
    lifter, visitor, mail_server, monkeypatch, capsys, port, first_steps
):
    monkeypatch.setattr(settings, "smtp_port", port)

    response = visitor.post("/auth/forgot-password", json={"email": LIFTER})

    assert response.status_code == 202
    assert "on its way" in response.json()["detail"]
    *steps, (_, message), closed = mail_server.log
    assert steps == [*first_steps, ("login", "log@example.com", "secret")]
    assert closed == ("close",)
    assert message["To"] == LIFTER
    assert message["From"] == "Lift Log <log@example.com>"
    assert message["Date"] and message["Message-ID"]
    token = re.search(r"token=(\S+)", message.get_content())[1]
    assert "token=" not in capsys.readouterr().out  # printed only without a server
    assert reset(visitor, token).status_code == 204


def test_the_sender_can_be_set(lifter, visitor, mail_server, monkeypatch):
    monkeypatch.setattr(settings, "mail_from", "Coach <coach@example.com>")

    visitor.post("/auth/forgot-password", json={"email": LIFTER})

    assert mail_server.log[-2][1]["From"] == "Coach <coach@example.com>"


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError("timed out"),
        ConnectionRefusedError("refused"),
        smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted"),
        smtplib.SMTPRecipientsRefused({LIFTER: (550, b"No such user")}),
    ],
)
def test_a_failed_email_is_admitted_and_can_be_tried_again(
    lifter, visitor, mail_server, failure
):
    mail_server.failure = failure
    message = "The email could not be sent. Try again later."

    api = visitor.post("/auth/forgot-password", json={"email": LIFTER})
    page = visitor.post("/forgot-password", data={"email": LIFTER})

    assert (api.status_code, api.json()) == (503, {"detail": message})
    assert page.status_code == 503
    assert error_under("email", page.text) == message
    assert value_in("email", page.text) == LIFTER
    mail_server.failure = None
    response = visitor.post("/auth/forgot-password", json={"email": LIFTER})
    assert response.status_code == 202
    assert mail_server.log[-2][0] == "send"  # without waiting for five minutes


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("database_url", "postgresql://db.example.com/x"),
        ("cookie_secure", True),  # on a server that has its database next to it
    ],
)
def test_a_site_without_a_mail_server_does_not_offer_it(
    lifter, visitor, monkeypatch, capsys, setting, value
):
    monkeypatch.setattr(settings, setting, value)

    assert "/forgot-password" not in visitor.get("/login").text
    assert "/forgot-password" not in lifter.get("/account").text
    response = visitor.post("/auth/forgot-password", json={"email": LIFTER})

    assert response.status_code == 503
    assert response.json() == {"detail": "This site cannot send email yet."}
    assert capsys.readouterr().out == ""  # a link never ends up in a site's log


@pytest.mark.parametrize(
    ("variables", "address"),
    [
        ({"APP_URL": "https://log.example.com/"}, "https://log.example.com"),
        ({"VERCEL_PROJECT_PRODUCTION_URL": "x.vercel.app"}, "https://x.vercel.app"),
        ({"RENDER_EXTERNAL_URL": "https://x.onrender.com"}, "https://x.onrender.com"),
        (
            {"APP_URL": "https://a.example", "VERCEL_PROJECT_PRODUCTION_URL": "b.app"},
            "https://a.example",
        ),
        ({"APP_URL": "", "SMTP_PORT": ""}, ""),
    ],
)
def test_the_address_of_the_app_comes_from_its_settings(
    monkeypatch, variables, address
):
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("DATABASE_URL", "postgresql://db.example.com/x")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")

    server = Settings(_env_file=None)

    assert server.app_url == address
    assert server.smtp_port == 465
    assert server.can_send_mail is bool(address)


def test_a_link_cannot_be_used_twice_at_the_same_moment(lifter, visitor, ask):
    token = ask()

    with ThreadPoolExecutor(2) as pool:
        with next_save_paused() as arrived:
            first = pool.submit(reset, visitor, token)
            assert arrived.wait(timeout=5)
            second = pool.submit(reset, visitor, token, "a third password")
            with pytest.raises(TimeoutError):  # it waits for the first one
                second.result(timeout=0.3)

        assert first.result(timeout=5).status_code == 204
        assert second.result(timeout=5).status_code == 403
    assert log_in(LIFTER, NEW_PASSWORD)[1] == 200


def test_the_notice_shows_what_was_typed_as_text(visitor):
    typed = "a&b<b>@example.com"

    page = visitor.post("/forgot-password", data={"email": typed}).text

    assert "<b>@example" not in page
    assert typed in unescape(page)
