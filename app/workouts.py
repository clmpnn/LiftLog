"""The rules for sessions and sets. The API and the pages both go through here.

1. A user has at most one open session.
2. Done and Skip lock a session. Adding a set or closing it again is refused, so
   an old tab cannot change it by accident. Editing it is a separate step.
3. An edit can change everything about a session, but never undoes a change that
   the person editing has not seen.
4. Nobody can touch another user's session.
5. Deleting everything at once takes the password.

Nothing here has to think about two changes at the same moment: every request that
changes something has locked its account (see find_user in auth.py). That ends with
the commit, so what the answer needs is read before it.
"""

from collections.abc import Sequence
from contextlib import AbstractContextManager

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import check_password
from app.db import conflict_if_refused
from app.errors import Conflict, Forbidden, Outdated
from app.models import (
    ONE_OPEN_SESSION_INDEX,
    SessionStatus,
    User,
    WorkoutSession,
    WorkoutSet,
)
from app.schemas import SessionIn, SetIn

# --- Find ---


def find_open_session(db: Session, user: User) -> WorkoutSession | None:
    return db.scalar(
        select(WorkoutSession).where(
            WorkoutSession.user_id == user.id,
            WorkoutSession.status == SessionStatus.OPEN,
        )
    )


def list_closed_sessions(db: Session, user: User) -> Sequence[WorkoutSession]:
    """Return the user's history, newest first. Skipped sessions are part of it."""
    return db.scalars(
        select(WorkoutSession)
        .where(
            WorkoutSession.user_id == user.id,
            WorkoutSession.status != SessionStatus.OPEN,
        )
        .order_by(WorkoutSession.started_at.desc(), WorkoutSession.id.desc())
        .options(selectinload(WorkoutSession.sets))
    ).all()


def find_session(db: Session, user: User, session_id: int) -> WorkoutSession:
    """Return one of the user's own sessions."""
    session = db.get(WorkoutSession, session_id)
    if session is None or session.user_id != user.id:
        # One answer for both, so that ids cannot be probed.
        raise Forbidden("This session does not exist or is not yours.")
    return session


def find_session_to_log(db: Session, user: User, session_id: int) -> WorkoutSession:
    """Return one of the user's own sessions, if it is still open."""
    session = find_session(db, user, session_id)
    if session.status != SessionStatus.OPEN:
        raise Conflict(
            f"This session is already closed ({session.status}). "
            "Edit it if you want to change it."
        )
    return session


# --- Log: the quick steps during a workout ---


def one_open_session(db: Session) -> AbstractContextManager[None]:
    """Let the unique index in the database decide, and pass on its answer."""
    return conflict_if_refused(
        db,
        ONE_OPEN_SESSION_INDEX,
        "You already have an open session. Finish or skip it before starting another.",
    )


def start_session(db: Session, user: User) -> WorkoutSession:
    session = WorkoutSession(user_id=user.id)
    db.add(session)
    with one_open_session(db):
        db.commit()
    return session


def make_set(session_id: int, set_number: int, data: SetIn) -> WorkoutSet:
    return WorkoutSet(
        session_id=session_id,
        set_number=set_number,
        exercise_name=data.exercise_name,
        weight=data.weight,
        reps=data.reps,
        reference_url=str(data.reference_url) if data.reference_url else None,
    )


def add_set(db: Session, user: User, session_id: int, data: SetIn) -> WorkoutSet:
    session = find_session_to_log(db, user, session_id)
    last_number = db.scalar(
        select(func.max(WorkoutSet.set_number)).where(
            WorkoutSet.session_id == session.id
        )
    )
    new_set = make_set(session.id, (last_number or 0) + 1, data)
    db.add(new_set)
    db.commit()
    return new_set


def close_session(
    db: Session, user: User, session_id: int, status: SessionStatus
) -> WorkoutSession:
    session = find_session_to_log(db, user, session_id)
    session.status = status
    # The database's clock, like started_at. An edit may have put the start later.
    session.ended_at = func.greatest(func.now(), WorkoutSession.started_at)
    db.flush()
    db.refresh(session, ["ended_at", "sets"])
    db.commit()
    return session


# --- Edit: change anything, at any time ---


def save_session(
    db: Session, user: User, data: SessionIn, session_id: int | None = None
) -> WorkoutSession:
    """Make a session look exactly like data. Without an id, add a new one."""
    if session_id is None:
        session = WorkoutSession(user_id=user.id)
        db.add(session)
    else:
        session = find_session(db, user, session_id)
        if data.version and data.version != session.version:
            raise Outdated(
                "This session has changed since you opened it, so nothing was saved."
            )
    session.status = data.status
    session.started_at = data.started_at
    session.ended_at = data.ended_at
    with one_open_session(db):
        db.flush()

    # Writing the sets anew covers adding, changing, moving and deleting in one go.
    db.execute(delete(WorkoutSet).where(WorkoutSet.session_id == session.id))
    db.add_all(
        make_set(session.id, number, item)
        for number, item in enumerate(data.sets, start=1)
    )
    db.flush()
    db.refresh(session, ["sets"])
    db.commit()
    return session


# --- Delete ---


def delete_sessions(db: Session, which: ColumnElement[bool]) -> None:
    """Delete the sessions that a condition is true for, with their sets."""
    session_ids = select(WorkoutSession.id).where(which)
    db.execute(delete(WorkoutSet).where(WorkoutSet.session_id.in_(session_ids)))
    db.execute(delete(WorkoutSession).where(which))


def delete_session(db: Session, user: User, session_id: int) -> None:
    session = find_session(db, user, session_id)
    delete_sessions(db, WorkoutSession.id == session.id)
    db.commit()


def count_log(db: Session, user: User) -> tuple[int, int]:
    """Return how many sessions and how many sets the user has."""
    sessions = select(func.count(WorkoutSession.id)).where(
        WorkoutSession.user_id == user.id
    )
    sets = (
        select(func.count(WorkoutSet.id))
        .join(WorkoutSession)
        .where(WorkoutSession.user_id == user.id)
    )
    return db.scalar(sessions) or 0, db.scalar(sets) or 0


def clear_log(db: Session, user: User, password: str) -> tuple[int, int]:
    """Delete all of the user's sessions and sets, and return how many of each.

    The open session goes too. The account stays.
    """
    check_password(user, password)
    counts = count_log(db, user)
    delete_sessions(db, WorkoutSession.user_id == user.id)
    db.commit()
    return counts


def delete_account(db: Session, user: User, password: str) -> None:
    """Delete the user's whole log, and then the account itself."""
    check_password(user, password)
    delete_sessions(db, WorkoutSession.user_id == user.id)
    db.delete(user)
    db.commit()
