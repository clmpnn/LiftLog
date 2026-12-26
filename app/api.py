"""The JSON API. The rules live in workouts.py and auth.py."""

from collections.abc import Sequence

from fastapi import APIRouter, Request

from app import auth, workouts
from app.auth import CurrentUser
from app.db import Db
from app.models import SessionStatus, User, WorkoutSession, WorkoutSet
from app.schemas import (
    ClearedOut,
    ClearLog,
    ErrorOut,
    LogIn,
    SessionId,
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


@router.post("/auth/logout", status_code=204)
def log_out(request: Request, user: CurrentUser) -> None:
    auth.sign_out(request)


@router.post("/sessions", status_code=201, response_model=SessionOut)
def start_session(user: CurrentUser, db: Db) -> WorkoutSession:
    return workouts.start_session(db, user)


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


@router.get("/sessions", response_model=list[SessionOut])
def list_history(user: CurrentUser, db: Db) -> Sequence[WorkoutSession]:
    """Closed sessions only, newest first."""
    return workouts.list_closed_sessions(db, user)


@router.post("/sessions/clear", response_model=ClearedOut)
def clear_log(data: ClearLog, user: CurrentUser, db: Db) -> ClearedOut:
    """Delete all of your sessions and sets, the open session included."""
    sessions, sets = workouts.clear_log(db, user, data.password)
    return ClearedOut(sessions=sessions, sets=sets)
