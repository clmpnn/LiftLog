"""The rules for sessions and sets. The API and the pages both go through here.

1. A user has at most one open session.
2. Closing a session, as done or skipped, is final. Nothing in it changes after.
3. Nobody can touch another user's session.
"""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db import broken_constraint
from app.errors import Conflict, Forbidden
from app.models import (
    ONE_OPEN_SESSION_INDEX,
    SessionStatus,
    User,
    WorkoutSession,
    WorkoutSet,
)
from app.schemas import SetIn


def start_session(db: Session, user: User) -> WorkoutSession:
    """Open a session, or raise Conflict if one is open already.

    There is no "is one open?" check first, because two requests could both
    pass it. The insert is attempted and the unique index gives the answer.
    """
    session = WorkoutSession(user_id=user.id)
    db.add(session)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if broken_constraint(error) != ONE_OPEN_SESSION_INDEX:
            raise
        raise Conflict(
            "You already have an open session. Finish or skip it before "
            "starting another."
        ) from error
    return session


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


def lock_open_session(db: Session, user: User, session_id: int) -> WorkoutSession:
    """Return the user's own open session, locked until the transaction ends.

    The row lock makes "add a set" and "close" take turns. Without it, a set
    could slip into a session that is being closed at the same moment.
    """
    session = db.get(WorkoutSession, session_id, with_for_update=True)
    if session is None or session.user_id != user.id:
        # One answer for both, so that ids cannot be probed.
        raise Forbidden("This session does not exist or is not yours.")
    if session.status != SessionStatus.OPEN:
        raise Conflict(
            f"This session is already closed ({session.status}). "
            "Closed sessions cannot be changed."
        )
    return session


def add_set(db: Session, user: User, session_id: int, data: SetIn) -> WorkoutSet:
    session = lock_open_session(db, user, session_id)
    last_number = db.scalar(
        select(func.max(WorkoutSet.set_number)).where(
            WorkoutSet.session_id == session.id
        )
    )
    new_set = WorkoutSet(
        session_id=session.id,
        set_number=(last_number or 0) + 1,
        exercise_name=data.exercise_name,
        weight=data.weight,
        reps=data.reps,
        reference_url=str(data.reference_url) if data.reference_url else None,
    )
    db.add(new_set)
    db.commit()
    return new_set


def close_session(
    db: Session, user: User, session_id: int, status: SessionStatus
) -> WorkoutSession:
    session = lock_open_session(db, user, session_id)
    session.status = status
    session.ended_at = func.now()  # the database's clock, like started_at
    db.commit()
    return session
