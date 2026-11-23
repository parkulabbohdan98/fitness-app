"""Користувачі й історія сесій. У MVP без паролів: користувач обирається за іменем."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.models import Analysis, User
from core.progress import compare_sessions

router = APIRouter(prefix="/api/users", tags=["users"])

MAX_NAME = 100


class UserIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME)


class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    created_at: datetime


class SessionItem(BaseModel):
    id: uuid.UUID
    exercise: str
    source: str
    created_at: datetime
    status: str
    plan_id: uuid.UUID | None
    rep_count: int | None
    mistakes: list[str]
    # Порівняння з попередньою завершеною сесією (core/progress.py); None — порівнювати нема з чим
    progress: dict | None = None


class History(BaseModel):
    user: UserOut
    sessions: list[SessionItem]


def name_key(name: str) -> str:
    """Ключ пошуку імені: без зайвих пробілів і регістру (casefold знає кирилицю)."""
    return " ".join(name.split()).casefold()


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _out(user: User) -> UserOut:
    return UserOut(id=user.id, name=user.name or "", created_at=_utc(user.created_at))


def get_user_or_404(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Користувача не знайдено")
    return user


@router.post("", response_model=UserOut)
def get_or_create_user(body: UserIn, db: Session = Depends(get_db)):
    """Користувач з таким іменем (без урахування регістру) або новий — щоб повернутись до своєї історії."""
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(422, "Ім'я не може бути порожнім")
    key = name_key(name)
    user = db.scalar(select(User).where(User.name_key == key))
    if user is None:
        user = User(name=name, name_key=key)
        db.add(user)
        db.commit()
    return _out(user)


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: uuid.UUID, db: Session = Depends(get_db)):
    return _out(get_user_or_404(db, user_id))


@router.get("/{user_id}/history", response_model=History)
def get_history(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """Сесії користувача від найновішої: скільки повторень, які помилки, за яким планом знято."""
    user = get_user_or_404(db, user_id)
    rows = db.scalars(
        select(Analysis).where(Analysis.user_id == user_id).order_by(Analysis.created_at.desc())
    ).all()
    sessions = []
    for position, row in enumerate(rows):
        result = row.result or {}
        # Попередня — наступна старіша завершена сесія тієї ж вправи
        previous = next((older for older in rows[position + 1:]
                         if older.status == "done" and older.result and older.exercise == row.exercise), None)
        progress = compare_sessions(previous.result, result) if previous is not None and row.result else None
        sessions.append(SessionItem(
            id=row.id, exercise=row.exercise, source=row.source, created_at=_utc(row.created_at),
            status=row.status, plan_id=row.plan_id, rep_count=result.get("rep_count"),
            mistakes=[m["code"] for m in result.get("mistakes", [])], progress=progress,
        ))
    return History(user=_out(user), sessions=sessions)
