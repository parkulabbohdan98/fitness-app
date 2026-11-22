"""Таблиці БД."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db import Base

# JSONB у PostgreSQL, звичайний JSON у SQLite (тести)
JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Користувач (вимога 4.1). У MVP без авторизації — аналізи поки ні до кого не прив'язані."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Analysis(Base):
    """Один аналіз відео: статус, шляхи до файлів і результат analyze()."""

    __tablename__ = "analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    exercise: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(10), default="upload")
    # processing | done | failed
    status: Mapped[str] = mapped_column(String(12), default="processing", index=True)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    original_path: Mapped[str | None] = mapped_column(String(500))
    rendered_path: Mapped[str | None] = mapped_column(String(500))
    result: Mapped[dict | None] = mapped_column(JsonType)
