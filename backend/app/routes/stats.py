"""Статистика для головного екрана (docs/team/contract.md §3): календар тренувань, серія тижнів, останній підхід.

Рахуються лише готові аналізи (status == "done"). Дні — у часовому поясі користувача (`tz`).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import analysis_adapter
from backend.app.auth import current_user_optional
from backend.app.db import get_db
from backend.app.models import Analysis, User
from backend.app.routes.analyses import _utc

router = APIRouter(prefix="/api/stats", tags=["stats"])


class DayStat(BaseModel):
    date: date
    workouts: int
    reps: int


class WeekStat(BaseModel):
    week: int
    workouts: int


class LastSet(BaseModel):
    id: uuid.UUID
    created_at: datetime
    rep_count: int | None
    mistakes: list[str]


class Stats(BaseModel):
    days: list[DayStat]
    total_workouts: int
    streak_weeks: int
    this_week: WeekStat
    last: dict[str, LastSet | None]


@dataclass
class Workout:
    """Готовий аналіз — те, що потрібно для статистики."""

    id: uuid.UUID
    exercise: str
    created_at: datetime
    rep_count: int | None
    mistakes: list[str]


def _monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def compute_stats(workouts: list[Workout], now: datetime, tz: ZoneInfo, weeks: int) -> Stats:
    """Агрегує тренування: дні за останні `weeks` тижнів (з понеділка), серія тижнів поспіль, останній підхід."""
    today = now.astimezone(tz).date()
    start = _monday(today) - timedelta(weeks=weeks - 1)

    per_day: dict[date, list[int]] = defaultdict(lambda: [0, 0])
    active_weeks: set[date] = set()
    last: dict[str, LastSet | None] = {e: None for e in analysis_adapter.exercises()}
    for w in sorted(workouts, key=lambda w: w.created_at):
        local = _utc(w.created_at).astimezone(tz).date()
        active_weeks.add(_monday(local))
        if start <= local <= today:
            per_day[local][0] += 1
            per_day[local][1] += w.rep_count or 0
        if w.exercise in last:
            last[w.exercise] = LastSet(
                id=w.id, created_at=_utc(w.created_at), rep_count=w.rep_count, mistakes=w.mistakes
            )

    # Серія: тижні поспіль з тренуванням; поточний тиждень без тренувань серію ще не обриває
    week = _monday(today)
    if week not in active_weeks:
        week -= timedelta(weeks=1)
    streak = 0
    while week in active_weeks:
        streak += 1
        week -= timedelta(weeks=1)

    this_monday = _monday(today)
    return Stats(
        days=[DayStat(date=d, workouts=v[0], reps=v[1]) for d, v in sorted(per_day.items())],
        total_workouts=sum(v[0] for v in per_day.values()),
        streak_weeks=streak,
        this_week=WeekStat(
            week=today.isocalendar().week,
            workouts=sum(v[0] for d, v in per_day.items() if d >= this_monday),
        ),
        last=last,
    )


@router.get("", response_model=Stats)
def get_stats(
    weeks: int = Query(17, ge=1, le=53),
    tz: str = Query("UTC", max_length=64),
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user_optional),
):
    """Календар і серія — лише власних тренувань; без входу — порожньо."""
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise HTTPException(422, f"Невідомий часовий пояс: {tz}") from e
    rows = [] if user is None else db.scalars(
        select(Analysis).where(Analysis.status == "done", Analysis.user_id == user.id)
    ).all()
    workouts = [
        Workout(
            id=r.id,
            exercise=r.exercise,
            created_at=r.created_at,
            rep_count=(r.result or {}).get("rep_count"),
            mistakes=[m["code"] for m in (r.result or {}).get("mistakes", [])],
        )
        for r in rows
    ]
    return compute_stats(workouts, datetime.now(timezone.utc), zone, weeks)
