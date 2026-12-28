"""For people who forgot their password: a link by email to choose a new one.

Nothing about a link is stored. It holds a signed token that names the account, and a
code that depends on the account's password and email. A new password changes that
code, so a link works once, and so does a new email address.
"""

import time

from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import demo, mail
from app.auth import code_from, set_password
from app.config import settings
from app.errors import Forbidden, Unavailable
from app.models import User

# In seconds. The texts below say "one hour" and "five minutes" too.
LINK_LIFETIME = 60 * 60
PAUSE = 5 * 60  # between two emails to the same account

SUBJECT = "Choose a new password for Lift Log"
EMAIL = """\
Someone asked for a new password for your Lift Log account. If that was you, open
this link and choose one:

{link}

The link works once, for one hour.

If it was not you, you do not have to do anything. Your password stays the same.
"""

tokens = URLSafeTimedSerializer(settings.secret_key, salt="password reset")

# When each account was last sent an email. This keeps a mailbox from being flooded.
# It is not airtight: every server process has its own list, and a restart clears it.
last_sent: dict[int, float] = {}


def make_token(user: User) -> str:
    return tokens.dumps([user.id, code_from(user.password_hash, user.email)])


def send_link(db: Session, email: str) -> str:
    """Email a link to this address if it has an account, and return what to say.

    That is the same either way, so the answer does not give away who has an account.
    """
    if not settings.can_send_mail:
        raise Unavailable("This site cannot send email yet.")
    user = db.scalar(select(User).where(User.email == email))
    db.commit()  # hands back the connection before waiting for the mail server

    if user and demo.is_demo(user):
        user = None  # its address belongs to nobody, and its password is no secret

    now = time.time()
    if user and now - last_sent.get(user.id, 0) > PAUSE:
        last_sent[user.id] = now
        address = settings.app_url or "http://localhost:8000"
        link = f"{address}/reset-password?token={make_token(user)}"
        try:
            mail.send(user.email, SUBJECT, EMAIL.format(link=link))
        except Unavailable:
            del last_sent[user.id]  # nothing was sent, so there is nothing to wait for
            raise

    if not settings.smtp_host:
        return (
            f"If {email} has an account, a link is now in the terminal where the app "
            "runs. It works once, for one hour."
        )
    return (
        f"If {email} has an account, a link is on its way. It works once, for one hour. "
        "If it does not arrive, look in the spam folder, or ask again after five "
        "minutes."
    )


def find_user(db: Session, token: str, lock: bool = False) -> User:
    """Return the user that a link is for, if the link is still good."""
    refusal = Forbidden("This link is too old or was already used. Ask for a new one.")
    try:
        user_id, code = tokens.loads(token, max_age=LINK_LIFETIME)
    except BadData:
        raise refusal from None
    user = db.get(User, user_id, with_for_update=lock)
    if user is None or code != code_from(user.password_hash, user.email):
        raise refusal
    return user


def reset_password(db: Session, token: str, new_password: str) -> None:
    """Change the password without the old one. The link is the proof instead."""
    user = find_user(db, token, lock=True)
    set_password(user, new_password)
    db.commit()
