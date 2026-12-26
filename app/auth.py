"""Accounts, the login cookie, and finding out who is asking."""

import secrets
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import Db, broken_constraint
from app.errors import Conflict, Forbidden, NotSignedIn
from app.models import UNIQUE_EMAIL, User
from app.schemas import LogIn, SignUp

hasher = PasswordHasher()  # Argon2id with the library's recommended settings

# Checked when the email is unknown, so that both kinds of failed login take
# equally long and the answer does not reveal which emails have an account.
UNKNOWN_USER_HASH = hasher.hash(secrets.token_hex())


def create_user(db: Session, data: SignUp) -> User:
    user = User(email=data.email, password_hash=hasher.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if broken_constraint(error) != UNIQUE_EMAIL:
            raise
        raise Conflict("An account with this email already exists.") from error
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
    """Make sure it is really this user, before something that cannot be undone."""
    try:
        hasher.verify(user.password_hash, password)
    except VerifyMismatchError:
        raise Forbidden("Wrong password. Nothing was deleted.") from None


def sign_in(request: Request, user: User) -> None:
    """Remember the user in the signed login cookie."""
    request.session.clear()
    request.session["user_id"] = user.id


def sign_out(request: Request) -> None:
    request.session.clear()


def find_user(request: Request, db: Db) -> User | None:
    user_id = request.session.get("user_id")
    return db.get(User, user_id) if user_id else None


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
    if request.method in ("GET", "HEAD"):
        return  # following a link from another site is fine, and changes nothing
    fetch_site = request.headers.get("sec-fetch-site")
    origin = request.headers.get("origin")
    if fetch_site:
        is_ours = fetch_site in ("same-origin", "none")
    else:
        is_ours = not origin or origin.partition("://")[2] == request.headers["host"]
    if not is_ours:
        raise Forbidden("This request came from another website.")
