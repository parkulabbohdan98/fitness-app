"""Таблиці БД.

Цикл тренувань: users → analyses (сесія = одне відео) → reps, detected_errors (алгоритм) →
judge_verdicts, feedback, user_answers (LLM-критик і людина) → plans → наступна сесія з plan_id.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db import Base

# JSONB у PostgreSQL, звичайний JSON у SQLite (тести)
JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Користувач: логін (name) і пароль. Історію сесій бачить лише він сам.

    Старі користувачі з часів «вхід за іменем» мають password_hash = None — увійти ними не можна.
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(100))
    # Логін для пошуку: casefold у Python (SQLite lower() не знає кирилиці); унікальний індекс ix_users_name_key
    name_key: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    # backend/app/auth.py: scrypt$N$r$p$<сіль>$<хеш>
    password_hash: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuthSession(Base):
    """Сесія входу: у cookie — випадковий токен, тут — лише його sha256."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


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
    # Сесія тренування: чия вона й за яким планом знята (None — перша сесія / без користувача).
    # plan_id без зовнішнього ключа: plans посилається на analyses, і цикл ключів SQLite не створить
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    # Яка реалізація core.analyzer зробила аналіз (rules зараз, ml — пізніше)
    analyzer: Mapped[str] = mapped_column(String(20), default="rules")


class Rep(Base):
    """Повторення сесії (копія result.reps для запитів і зв'язків)."""

    __tablename__ = "reps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    index: Mapped[int] = mapped_column(Integer)
    start_s: Mapped[float] = mapped_column(Float)
    bottom_s: Mapped[float] = mapped_column(Float)
    end_s: Mapped[float] = mapped_column(Float)
    metrics: Mapped[dict] = mapped_column(JsonType)


class DetectedError(Base):
    """Помилка, яку знайшов алгоритм в одному повторенні (result.reps[].mistakes[])."""

    __tablename__ = "detected_errors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    rep_index: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(40))
    value: Mapped[float | None] = mapped_column(Float)
    limit: Mapped[float] = mapped_column(Float)
    excess: Mapped[float | None] = mapped_column(Float)
    time_s: Mapped[float] = mapped_column(Float)
    frame: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float | None] = mapped_column(Float)


class JudgeVerdict(Base):
    """Вердикт LLM-судді для однієї помилки алгоритму — з них потім калібруються пороги."""

    __tablename__ = "judge_verdicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    error_id: Mapped[int] = mapped_column(ForeignKey("detected_errors.id", ondelete="CASCADE"), index=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    # confirmed | rejected | uncertain
    verdict: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Feedback(Base):
    """Рев'ю LLM-критика для сесії: опис помилок, поради, запитання до користувача."""

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), unique=True)
    # processing | done | failed
    status: Mapped[str] = mapped_column(String(12), default="processing")
    error: Mapped[str | None] = mapped_column(Text)
    # Повна відповідь критика (summary, mistakes, advice, questions) — щоб фронт брав як є
    content: Mapped[dict | None] = mapped_column(JsonType)
    # llm | rules (якщо LLM недоступна — текст з порад правил)
    source: Mapped[str | None] = mapped_column(String(10))
    model: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserAnswer(Base):
    """Відповідь користувача на запитання критика (human-in-the-loop) — іде в план."""

    __tablename__ = "user_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Plan(Base):
    """План наступного тренування, згенерований після сесії analysis_id."""

    __tablename__ = "plans"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    # processing | done | failed
    status: Mapped[str] = mapped_column(String(12), default="processing")
    error: Mapped[str | None] = mapped_column(Text)
    content: Mapped[dict | None] = mapped_column(JsonType)
    source: Mapped[str | None] = mapped_column(String(10))
    model: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
