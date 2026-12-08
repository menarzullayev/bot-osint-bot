"""Table definitions for PostgreSQL, MySQL/MariaDB and SQLite (0008.43).

Only portable types: BigInteger for Telegram ids, bounded String for indexed columns (MySQL
cannot index TEXT without a length), Text for blobs, naive local DateTime (see clock.local_now).
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from osint_bot.infrastructure.clock import local_now


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))
    stars_balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    # Secret: never printed or logged. Encrypted at rest by the deploy (0007.8).
    session_string: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ban_status: Mapped[str] = mapped_column(String(32), default="ok", nullable=False)
    last_used: Mapped[datetime | None] = mapped_column(DateTime)


class SearchHistoryRow(Base):
    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    searcher_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.telegram_id"))
    target_id: Mapped[int | None] = mapped_column(BigInteger)
    target_username: Mapped[str | None] = mapped_column(String(64))
    found_data_json: Mapped[str | None] = mapped_column(Text)
    searched_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)


class DumpedMediaRow(Base):
    __tablename__ = "dumped_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    media_type: Mapped[str] = mapped_column(String(16), nullable=False)
    file_id: Mapped[str] = mapped_column(String(255), nullable=False)
    message_id: Mapped[int | None] = mapped_column(BigInteger)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)


class MonitoringTaskRow(Base):
    __tablename__ = "monitoring_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_id"), nullable=False
    )
    target_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)


class StoryTargetRow(Base):
    __tablename__ = "story_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    target_id: Mapped[int | None] = mapped_column(BigInteger)
    target_username: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)
    added_by: Mapped[int | None] = mapped_column(BigInteger)


class StoryMonitorStateRow(Base):
    __tablename__ = "story_monitor_state"

    target_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    message_thread_id: Mapped[int | None] = mapped_column(Integer)
    last_story_id: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)


class StoryEventRow(Base):
    __tablename__ = "story_events"
    __table_args__ = (UniqueConstraint("target_key", "story_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_key: Mapped[str] = mapped_column(String(128), nullable=False)
    story_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)
    uploaded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class SyncRequestRow(Base):
    __tablename__ = "sync_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
