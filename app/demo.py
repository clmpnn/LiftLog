"""A demo with sample workouts, for people who only want to look around.

Every visitor gets an account of their own, so nobody sees what someone else typed. It
follows the same rules as any other account, and it is deleted after a day.
"""

import re
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import auth, workouts
from app.errors import Unavailable
from app.models import SessionStatus, User, WorkoutSession
from app.schemas import SessionIn, SignUp

PASSWORD = "demo-password"  # shown on the pages, for the forms that ask for it
LIFETIME = timedelta(days=1)
LIMIT = 200  # demos at the same time, so that nobody can fill up the database

# Nobody owns example.com, so an email to such an address reaches no one.
DEMO_EMAIL = r"^demo-[0-9a-f]{12}@example\.com$"

LEGS = [("Squat", 90, 5), ("Squat", 95, 5), ("Squat", 95, 5), ("Leg press", 140, 10)]
CHEST = [("Bench press", 77.5, 5), ("Bench press", 80, 5), ("Barbell row", 65, 8)]
TODAY = [("Bench press", 80, 5), ("Bench press", 82.5, 5)]
SAMPLES = [  # hours ago, minutes long, how it ended, sets
    (144, 65, SessionStatus.DONE, LEGS),
    (96, 50, SessionStatus.DONE, CHEST),
    (48, 2, SessionStatus.SKIPPED, []),
    (0.5, None, SessionStatus.OPEN, TODAY),
]


def is_demo(user: User) -> bool:
    return bool(re.match(DEMO_EMAIL, user.email))


def start_demo(db: Session) -> User:
    """Create an account with sample workouts in it."""
    delete_old_demos(db)
    demos = select(func.count(User.id)).where(User.email.regexp_match(DEMO_EMAIL))
    if (db.scalar(demos) or 0) >= LIMIT:
        raise Unavailable("Too many people are trying the demo. Come back tomorrow.")

    email = f"demo-{secrets.token_hex(6)}@example.com"
    user = auth.create_user(db, SignUp(email=email, password=PASSWORD))
    now = datetime.now(UTC)
    for hours_ago, minutes, status, sets in SAMPLES:
        start = now - timedelta(hours=hours_ago)
        session = SessionIn(
            status=status,
            started_at=start,
            ended_at=start + timedelta(minutes=minutes) if minutes else None,
            sets=[
                {"exercise_name": name, "weight": weight, "reps": reps}
                for name, weight, reps in sets
            ],
        )
        workouts.save_session(db, user, session)
    return user


def delete_old_demos(db: Session) -> None:
    """Delete the demos that are over, with everything in them.

    A demo that is being changed at this very moment is locked. It is left for the next
    time, because that change could fail if its account were gone.
    """
    old = select(User.id).where(
        User.email.regexp_match(DEMO_EMAIL), User.created_at < func.now() - LIFETIME
    )
    ids = db.scalars(old.with_for_update(skip_locked=True)).all()
    workouts.delete_sessions(db, WorkoutSession.user_id.in_(ids))
    db.execute(delete(User).where(User.id.in_(ids)))
    db.commit()
