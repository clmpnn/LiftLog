"""The JSON API. The rules live in workouts.py and auth.py."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BeforeValidator

from app import auth, recovery, workouts
from app.auth import CurrentUser
from app.db import Db
from app.models import SessionStatus, User, WorkoutSession, WorkoutSet
from app.schemas import (
    AccountIn,
    ClearedOut,
    ErrorOut,
    ForgotPassword,
    LogIn,
    MessageOut,
    PasswordOnly,
    ResetPassword,
    SessionId,
    SessionIn,
    SessionOut,
    SetIn,
    SetOut,
    SignUp,
    UserOut,
)

router = APIRouter(
    responses={
        "4XX": {
            "model": ErrorOut,
            "description": "400 bad input, 401 not signed in, 403 not yours or "
            "wrong password, 409 breaks a session rule or the email is taken",
        }
    }
)


# --- Accounts ---


@router.post("/auth/signup", status_code=201, response_model=UserOut)
def sign_up(data: SignUp, request: Request, db: Db) -> User:
    user = auth.create_user(db, data)
    auth.sign_in(request, user)
    return user


@router.post("/auth/login", response_model=UserOut)
def log_in(data: LogIn, request: Request, db: Db) -> User:
    user = auth.check_login(db, data)
    auth.sign_in(request, user)
    return user


@router.post(
    "/auth/forgot-password",
    status_code=202,
    response_model=MessageOut,
    responses={503: {"model": ErrorOut, "description": "No email could be sent"}},
)
def forgot_password(data: ForgotPassword, db: Db) -> MessageOut:
    """Email a link to choose a new password, if the address has an account."""
    return MessageOut(detail=recovery.send_link(db, data.email))


@router.post("/auth/reset-password", status_code=204)
def reset_password(data: ResetPassword, request: Request, db: Db) -> None:
    """Choose a new password with the token from the email. This ends every login."""
    recovery.reset_password(db, data.token, data.new_password)
    auth.sign_out(request)


@router.post("/auth/logout", status_code=204)
def log_out(request: Request, user: CurrentUser) -> None:
    auth.sign_out(request)


@router.get("/auth/account", response_model=UserOut)
def get_account(user: CurrentUser) -> User:
    return user


@router.patch("/auth/account", response_model=UserOut)
def change_account(
    data: AccountIn, request: Request, user: CurrentUser, db: Db
) -> User:
    """Change the email, the password or both. A new password ends other logins."""
    auth.change_account(db, user, data)
    auth.sign_in(request, user)
    return user


@router.post("/auth/account/delete", status_code=204)
def delete_account(
    data: PasswordOnly, request: Request, user: CurrentUser, db: Db
) -> None:
    """Delete the account with everything in it."""
    workouts.delete_account(db, user, data.password)
    auth.sign_out(request)


# --- Sessions, while training ---


# Some clients send an empty object when they have nothing to say.
OptionalSession = Annotated[
    SessionIn | None, BeforeValidator(lambda body: None if body == {} else body)
]


@router.post("/sessions", status_code=201, response_model=SessionOut)
def start_or_add_session(
    user: CurrentUser, db: Db, data: OptionalSession = None
) -> WorkoutSession:
    """Start a session now, or add one from the past by sending all of it."""
    if data is None:
        return workouts.start_session(db, user)
    return workouts.save_session(db, user, data)


@router.get("/sessions/open", response_model=SessionOut | None)
def get_open_session(user: CurrentUser, db: Db) -> WorkoutSession | None:
    """The open session, or null when there is none."""
    return workouts.find_open_session(db, user)


@router.post("/sessions/{session_id}/sets", status_code=201, response_model=SetOut)
def add_set(
    session_id: SessionId, data: SetIn, user: CurrentUser, db: Db
) -> WorkoutSet:
    return workouts.add_set(db, user, session_id, data)


@router.post("/sessions/{session_id}/done", response_model=SessionOut)
def finish_session(session_id: SessionId, user: CurrentUser, db: Db) -> WorkoutSession:
    return workouts.close_session(db, user, session_id, SessionStatus.DONE)


@router.post("/sessions/{session_id}/skip", response_model=SessionOut)
def skip_session(session_id: SessionId, user: CurrentUser, db: Db) -> WorkoutSession:
    return workouts.close_session(db, user, session_id, SessionStatus.SKIPPED)


# --- Sessions, at any time ---


@router.get("/sessions", response_model=list[SessionOut])
def list_history(user: CurrentUser, db: Db) -> Sequence[WorkoutSession]:
    """Closed sessions only, newest first."""
    return workouts.list_closed_sessions(db, user)


@router.get("/sessions/{session_id}", response_model=SessionOut)
def get_session(session_id: SessionId, user: CurrentUser, db: Db) -> WorkoutSession:
    return workouts.find_session(db, user, session_id)


@router.put("/sessions/{session_id}", response_model=SessionOut)
def edit_session(
    session_id: SessionId, data: SessionIn, user: CurrentUser, db: Db
) -> WorkoutSession:
    """Make the session, open or closed, look exactly like what you send."""
    return workouts.save_session(db, user, data, session_id)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: SessionId, user: CurrentUser, db: Db) -> None:
    workouts.delete_session(db, user, session_id)


@router.post("/sessions/clear", response_model=ClearedOut)
def clear_log(data: PasswordOnly, user: CurrentUser, db: Db) -> ClearedOut:
    """Delete all of your sessions and sets, the open session included."""
    sessions, sets = workouts.clear_log(db, user, data.password)
    return ClearedOut(sessions=sessions, sets=sets)
