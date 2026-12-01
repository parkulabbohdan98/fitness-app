"""Реєстрація, вхід за логіном і паролем та історія сесій — лише своя."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth import (
    current_user,
    current_user_optional,
    end_session,
    hash_password,
    login_limiter,
    start_session,
    verify_password,
)
from backend.app.db import get_db
from backend.app.models import Analysis, User
from core.progress import compare_sessions

router = APIRouter(prefix="/api/users", tags=["users"])
auth_router = APIRouter(prefix="/api/auth", tags=["auth"])

MIN_LOGIN, MAX_LOGIN = 3, 50
MIN_PASSWORD, MAX_PASSWORD = 8, 128


class Credentials(BaseModel):
    login: str = Field(min_length=1, max_length=MAX_LOGIN)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD)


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
    """Ключ пошуку логіна: без зайвих пробілів і регістру (casefold знає кирилицю)."""
    return " ".join(name.split()).casefold()


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _out(user: User) -> UserOut:
    return UserOut(id=user.id, name=user.name or "", created_at=_utc(user.created_at))


def _client_ip(request: Request) -> str:
    """IP клієнта для ліміту входу. Перший запис X-Forwarded-For підставляє сам клієнт (підробити легко),
    а останній дописує проксі Railway — йому й віримо."""
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    if forwarded:
        return forwarded[-1]
    return request.client.host if request.client else ""


@auth_router.post("/register", response_model=UserOut)
def register(body: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    """Новий користувач з логіном і паролем; одразу входить (cookie сесії)."""
    login = " ".join(body.login.split())
    if not MIN_LOGIN <= len(login) <= MAX_LOGIN:
        raise HTTPException(422, f"Логін — від {MIN_LOGIN} до {MAX_LOGIN} символів")
    if len(body.password) < MIN_PASSWORD:
        raise HTTPException(422, f"Пароль — щонайменше {MIN_PASSWORD} символів")
    key = name_key(login)
    if db.scalar(select(User).where(User.name_key == key)) is not None:
        raise HTTPException(409, "Такий логін уже зайнятий")
    user = User(name=login, name_key=key, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as e:  # двоє реєструються з тим самим логіном одночасно
        db.rollback()
        raise HTTPException(409, "Такий логін уже зайнятий") from e
    start_session(db, user, request, response)
    return _out(user)


@auth_router.post("/login", response_model=UserOut)
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    key = name_key(body.login)
    attempt = (key, _client_ip(request))
    if login_limiter.blocked(attempt):
        raise HTTPException(429, "Забагато невдалих спроб — спробуй через 15 хвилин")
    user = db.scalar(select(User).where(User.name_key == key))
    # Однакова відповідь для «немає логіна» і «не той пароль» — щоб не підбирали логіни
    if user is None or not verify_password(body.password, user.password_hash):
        login_limiter.failed(attempt)
        raise HTTPException(401, "Невірний логін або пароль")
    login_limiter.succeeded(attempt)
    start_session(db, user, request, response)
    return _out(user)


@auth_router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    end_session(db, request, response)
    response.status_code = 204
    return response


@auth_router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return _out(user)


def _self_only(user_id: uuid.UUID, user: User | None) -> User:
    if user is None:
        raise HTTPException(401, "Увійди, щоб побачити свою історію")
    if user.id != user_id:
        raise HTTPException(403, "Це не твоя історія")
    return user


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: uuid.UUID, user: User | None = Depends(current_user_optional)):
    return _out(_self_only(user_id, user))


@router.get("/{user_id}/history", response_model=History)
def get_history(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user_optional),
):
    """Сесії користувача від найновішої: скільки повторень, які помилки, за яким планом знято."""
    user = _self_only(user_id, user)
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
