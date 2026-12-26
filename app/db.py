"""The database connection."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

import psycopg
from fastapi import Depends, Request
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.errors import Conflict

READING = ("GET", "HEAD")  # the kinds of requests that never change anything

# pre_ping replaces connections that a hosted database closed while idle.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

# Most pages read more than once. In a snapshot, everything they read is from the
# same moment, even if a workout is closed or edited in between.
snapshot = engine.execution_options(isolation_level="REPEATABLE READ")


def get_db(request: Request) -> Iterator[Session]:
    with SessionLocal(bind=snapshot if request.method in READING else engine) as db:
        yield db


# "function" closes the session before the answer is sent and not after it. A slow
# reader, or a host that pauses the app at that moment, then holds nobody up.
Db = Annotated[Session, Depends(get_db, scope="function")]


@contextmanager
def conflict_if_refused(db: Session, constraint: str, detail: str) -> Iterator[None]:
    """Try a write, and raise a Conflict if this constraint or index refuses it."""
    try:
        yield
    except IntegrityError as error:
        db.rollback()
        cause = error.orig
        if (
            isinstance(cause, psycopg.Error)
            and cause.diag.constraint_name == constraint
        ):
            raise Conflict(detail) from error
        raise
