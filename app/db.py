"""The database connection."""

from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

# pre_ping replaces connections that a hosted database closed while idle.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


Db = Annotated[Session, Depends(get_db)]


def broken_constraint(error: IntegrityError) -> str | None:
    """Return the name of the constraint or unique index that refused a row."""
    if isinstance(error.orig, psycopg.Error):
        return error.orig.diag.constraint_name
    return None
