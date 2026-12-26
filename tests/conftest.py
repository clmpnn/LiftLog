"""Shared test setup.

The tests need a real PostgreSQL server, because the main rule lives in the
database. They use the server from DATABASE_URL but never the app's own data:
they drop, create and migrate a second database called <name>_test.
"""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).parent.parent

app_database = make_url(
    os.environ.get("DATABASE_URL")
    or dotenv_values(ROOT / ".env").get("DATABASE_URL")
    or "postgresql://liftlog:liftlog@localhost:5432/liftlog"
)
test_database = app_database.set(database=f"{app_database.database}_test")

# The app reads its settings when it is imported, so these lines come first.
os.environ["DATABASE_URL"] = test_database.render_as_string(hide_password=False)
os.environ["SECRET_KEY"] = "a key that is only ever used in the tests"
os.environ["COOKIE_SECURE"] = "false"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from argon2 import PasswordHasher  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app import auth, recovery  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "correct horse battery"

# Password hashing is slow on purpose. The tests keep the algorithm, not the cost.
auth.hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)

# Whatever .env says, the tests never send a real email.
settings.smtp_host = settings.app_url = ""


@pytest.fixture(scope="session", autouse=True)
def fresh_database() -> None:
    """Build the test database with the real migrations, not from the models."""
    address = app_database.set(drivername="postgresql")
    try:
        server = psycopg.connect(
            address.render_as_string(hide_password=False), autocommit=True
        )
    except psycopg.OperationalError as error:
        pytest.exit(
            f"Cannot reach PostgreSQL at {address.host}:{address.port or 5432}. "
            f"Start it with: docker compose up -d --wait\n\n{error}",
            returncode=1,
        )
    name = sql.Identifier(test_database.database)
    with server:
        server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        server.execute(sql.SQL("CREATE DATABASE {}").format(name))
    command.upgrade(Config(ROOT / "alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_tables(fresh_database: None) -> None:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, sessions, sets RESTART IDENTITY"))
    recovery.last_sent.clear()


@pytest.fixture
def db() -> Iterator[Session]:
    """A direct line to the database that goes around the app."""
    with SessionLocal() as session:
        yield session


@pytest.fixture
def visitor() -> TestClient:
    """Someone who is not signed in."""
    return TestClient(app, follow_redirects=False)


@pytest.fixture
def sign_up() -> Callable[[str], TestClient]:
    """Create an account and return a client that is signed in to it."""

    def create(email: str) -> TestClient:
        client = TestClient(app, follow_redirects=False)
        account = {"email": email, "password": PASSWORD}
        assert client.post("/auth/signup", json=account).status_code == 201
        return client

    return create


@pytest.fixture
def lifter(sign_up: Callable[[str], TestClient]) -> TestClient:
    return sign_up("lifter@example.com")


@pytest.fixture
def other_lifter(sign_up: Callable[[str], TestClient]) -> TestClient:
    return sign_up("other@example.com")
