"""The three tables: users, sessions and sets.

"Session" already means a database session and a login session, so the class
for a workout is called WorkoutSession. Its table is still named sessions.
"""

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ONE_OPEN_SESSION_INDEX = "uq_sessions_one_open_per_user"
UNIQUE_EMAIL = "uq_users_email"


class SessionStatus(StrEnum):
    OPEN = "open"
    DONE = "done"
    SKIPPED = "skipped"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name=UNIQUE_EMAIL),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))  # always stored in lower case
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class WorkoutSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        # The rule this app exists for: one open session per user. PostgreSQL
        # enforces it, so no bug or race in the application can break it.
        Index(
            ONE_OPEN_SESSION_INDEX,
            "user_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
        Index("ix_sessions_user_id_started_at", "user_id", "started_at"),
        CheckConstraint(
            "status IN ('open', 'done', 'skipped')", name="ck_sessions_status"
        ),
        # An open session has no end time. A closed one always has.
        CheckConstraint(
            "(status = 'open') = (ended_at IS NULL)", name="ck_sessions_ended_at"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(10), server_default=text(f"'{SessionStatus.OPEN}'")
    )

    sets: Mapped[list["WorkoutSet"]] = relationship(order_by="WorkoutSet.set_number")

    @property
    def version(self) -> str:
        """A short code that is different whenever anything in the session is.

        It is worked out from the content, not stored. An edit sends back the code
        it started from, so that it cannot overwrite a newer change unseen.
        """
        content = [
            str(self.status),
            self.started_at.timestamp(),
            self.ended_at.timestamp() if self.ended_at else None,
            [
                (item.exercise_name, float(item.weight), item.reps, item.reference_url)
                for item in self.sets
            ],
        ]
        return hashlib.sha256(json.dumps(content).encode()).hexdigest()[:16]


class WorkoutSet(Base):
    __tablename__ = "sets"
    __table_args__ = (
        UniqueConstraint("session_id", "set_number", name="uq_sets_session_set_number"),
        CheckConstraint("btrim(exercise_name) <> ''", name="ck_sets_exercise_name"),
        CheckConstraint("weight > 0", name="ck_sets_weight"),
        CheckConstraint("reps > 0", name="ck_sets_reps"),
        CheckConstraint(
            "starts_with(reference_url, 'https://')", name="ck_sets_reference_url"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    exercise_name: Mapped[str] = mapped_column(String(100))
    weight: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    reps: Mapped[int]
    set_number: Mapped[int]  # position in the session, starting at 1
    reference_url: Mapped[str | None] = mapped_column(Text)
