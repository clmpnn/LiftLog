"""The migrations are what a real database gets, so check them against the models."""

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from tests.conftest import ROOT


def test_the_migrations_and_the_models_agree():
    command.check(Config(ROOT / "alembic.ini"))


def test_the_one_open_session_index_covers_open_sessions_only(db):
    definition = db.scalar(
        text("SELECT indexdef FROM pg_indexes WHERE indexname = :name"),
        {"name": "uq_sessions_one_open_per_user"},
    )

    assert definition.startswith("CREATE UNIQUE INDEX")
    assert "(user_id) WHERE ((status)::text = 'open'::text)" in definition
