"""Accounts, the login cookie, and finding out who is asking."""

import hashlib
import secrets
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import READING, Db, conflict_if_refused
from app.errors import Forbidden, NotSignedIn
from app.models import UNIQUE_EMAIL, User
from app.schemas import AccountIn, LogIn, SignUp

EMAIL_TAKEN = "An account with this email already exists."

hasher = PasswordHasher()  # Argon2id with the library's recommended settings

# Checked when the email is unknown, so that both kinds of failed login take
# equally long and the answer does not reveal which emails have an account.
UNKNOWN_USER_HASH = hasher.hash(secrets.token_hex())


def create_user(db: Session, data: SignUp) -> User:
    user = User(email=data.email, password_hash=hasher.hash(data.password))
    db.add(user)
    with conflict_if_refused(db, UNIQUE_EMAIL, EMAIL_TAKEN):
        db.commit()
    return user


def check_login(db: Session, data: LogIn) -> User:
    user = db.scalar(select(User).where(User.email == data.email))
    try:
        hasher.verify(user.password_hash if user else UNKNOWN_USER_HASH, data.password)
    except VerifyMismatchError:
        user = None
    if user is None:
        raise NotSignedIn("Wrong email or password.")
    return user


def check_password(user: User, password: str) -> None:
    """Make sure it is really this user, before a change that matters."""
    try:
        hasher.verify(user.password_hash, password)
    except VerifyMismatchError:
        raise Forbidden("Wrong password. Nothing was changed.") from None


def set_password(user: User, password: str) -> None:
    """Change the password. This ends every login, because login_key changes too."""
    user.password_hash = hasher.hash(password)


def change_account(db: Session, user: User, data: AccountIn) -> None:
    check_password(user, data.password)
    if data.email:
        user.email = data.email
    if data.new_password:
        set_password(user, data.new_password)
    with conflict_if_refused(db, UNIQUE_EMAIL, EMAIL_TAKEN):
        db.commit()


def code_from(*parts: str) -> str:
    """Return a short code that is different as soon as one of the parts is."""
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def login_key(user: User) -> str:
    """Return a code that changes with the password.

    The login cookie holds it, so a new password ends every other login.
    """
    return code_from(user.password_hash)


def sign_in(request: Request, user: User) -> None:
    """Remember the user in the signed login cookie."""
    request.session.clear()
    request.session.update(user_id=user.id, key=login_key(user))


def sign_out(request: Request) -> None:
    request.session.clear()


def find_user(request: Request, db: Db) -> User | None:
    """Return the user who is signed in, if anyone is.

    A request that can change something locks the account until it is finished, so
    the changes to one account take turns. Otherwise a set could slip into a session
    that is being closed, or a session into an account that is being deleted.
    """
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    is_change = request.method not in READING
    user = db.get(User, user_id, with_for_update=is_change)
    if user and request.session.get("key") != login_key(user):
        return None  # the password was changed after this login
    return user


def require_user(user: Annotated[User | None, Depends(find_user)]) -> User:
    if user is None:
        raise NotSignedIn("Sign in first.")
    return user


MaybeUser = Annotated[User | None, Depends(find_user)]
CurrentUser = Annotated[User, Depends(require_user)]


def refuse_other_sites(request: Request) -> None:
    """Stop another website from acting here with the reader's login cookie.

    Browsers say in Sec-Fetch-Site whether a request comes from the same site.
    Without it (older browsers, or plain http on a local network) the site named
    in Origin has to match. Scripts such as curl send neither, and they do not
    carry anyone's browser cookies.
    """
    if request.method in READING:
        return  # following a link from another site is fine, and changes nothing
    fetch_site = request.headers.get("sec-fetch-site")
    origin = request.headers.get("origin")
    if fetch_site:
        is_ours = fetch_site in ("same-origin", "none")
    else:
        is_ours = not origin or origin.partition("://")[2] == request.headers["host"]
    if not is_ours:
        raise Forbidden("This request came from another website.")
