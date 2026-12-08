"""Baseline: the tables the bot created by hand before the migration tool (0008.45).

Written out literally on purpose: a later change to models.py must not change what this
revision creates. A table that already exists (the hand-made SQLite file) is adopted as it is,
its rows are kept; a missing table is created. No stamp step is needed.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.sql.schema import SchemaItem

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create(name: str, *columns: SchemaItem) -> None:
    # Adopt an existing table unchanged, so rows in a pre-migration database survive.
    if not sa.inspect(op.get_bind()).has_table(name):
        op.create_table(name, *columns)


def upgrade() -> None:
    _create(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(64)),
        sa.Column("first_name", sa.String(128)),
        sa.Column("stars_balance", sa.Integer(), nullable=False),
        sa.Column("is_premium", sa.Boolean(), nullable=False),
        sa.Column("joined_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("telegram_id"),
    )
    _create(
        "sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("phone_number", sa.String(32), nullable=False),
        sa.Column("session_string", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("ban_status", sa.String(32), nullable=False),
        sa.Column("last_used", sa.DateTime()),
        sa.UniqueConstraint("phone_number"),
    )
    _create(
        "search_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("searcher_id", sa.BigInteger()),
        sa.Column("target_id", sa.BigInteger()),
        sa.Column("target_username", sa.String(64)),
        sa.Column("found_data_json", sa.Text()),
        sa.Column("searched_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["searcher_id"], ["users.telegram_id"]),
    )
    _create(
        "dumped_media",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("media_type", sa.String(16), nullable=False),
        sa.Column("file_id", sa.String(255), nullable=False),
        sa.Column("message_id", sa.BigInteger()),
        sa.Column("captured_at", sa.DateTime(), nullable=False),
    )
    _create(
        "monitoring_tasks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.telegram_id"]),
    )
    _create(
        "story_targets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("target_key", sa.String(128), nullable=False),
        sa.Column("target_id", sa.BigInteger()),
        sa.Column("target_username", sa.String(64)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("added_at", sa.DateTime(), nullable=False),
        sa.Column("added_by", sa.BigInteger()),
        sa.UniqueConstraint("target_key"),
    )
    _create(
        "story_monitor_state",
        sa.Column("target_key", sa.String(128), primary_key=True),
        sa.Column("message_thread_id", sa.Integer()),
        sa.Column("last_story_id", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    _create(
        "story_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("target_key", sa.String(128), nullable=False),
        sa.Column("story_id", sa.BigInteger(), nullable=False),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.Column("uploaded", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("target_key", "story_id"),
    )
    _create(
        "sync_requests",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("processed_at", sa.DateTime()),
    )


def downgrade() -> None:
    for table in (
        "sync_requests",
        "story_events",
        "story_monitor_state",
        "story_targets",
        "monitoring_tasks",
        "dumped_media",
        "search_history",
        "sessions",
        "users",
    ):
        op.drop_table(table)
