"""Create users, sessions and sets.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status", sa.String(10), server_default=sa.text("'open'"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.CheckConstraint(
            "status IN ('open', 'done', 'skipped')", name="ck_sessions_status"
        ),
        sa.CheckConstraint(
            "(status = 'open') = (ended_at IS NULL)", name="ck_sessions_ended_at"
        ),
    )
    op.create_index(
        "ix_sessions_user_id_started_at", "sessions", ["user_id", "started_at"]
    )

    # The one-open-session rule. The index only holds rows whose status is
    # "open", so a user can have any number of closed sessions but one open one.
    op.create_index(
        "uq_sessions_one_open_per_user",
        "sessions",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )

    op.create_table(
        "sets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("exercise_name", sa.String(100), nullable=False),
        sa.Column("weight", sa.Numeric(6, 2), nullable=False),
        sa.Column("reps", sa.Integer(), nullable=False),
        sa.Column("set_number", sa.Integer(), nullable=False),
        sa.Column("reference_url", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"]),
        sa.UniqueConstraint(
            "session_id", "set_number", name="uq_sets_session_set_number"
        ),
        sa.CheckConstraint("btrim(exercise_name) <> ''", name="ck_sets_exercise_name"),
        sa.CheckConstraint("weight > 0", name="ck_sets_weight"),
        sa.CheckConstraint("reps > 0", name="ck_sets_reps"),
        sa.CheckConstraint(
            "starts_with(reference_url, 'https://')", name="ck_sets_reference_url"
        ),
    )


def downgrade() -> None:
    op.drop_table("sets")
    op.drop_table("sessions")
    op.drop_table("users")
