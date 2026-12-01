"""GET /api/stats: календар тренувань, серія тижнів, останній підхід (docs/team/contract.md §3)."""

import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("fastapi")

from backend.app.routes.stats import Workout, compute_stats  # noqa: E402

UTC = timezone.utc
KYIV = ZoneInfo("Europe/Kyiv")
# Понеділок, 23 листопада 2026, полудень за Києвом
NOW = datetime(2026, 11, 23, 10, 0, tzinfo=UTC)


def workout(when: datetime, exercise="squats", reps=5, mistakes=()):
    return Workout(id=uuid.uuid4(), exercise=exercise, created_at=when, rep_count=reps, mistakes=list(mistakes))


def test_empty():
    s = compute_stats([], NOW, KYIV, 17)
    assert s.days == []
    assert s.total_workouts == 0
    assert s.streak_weeks == 0
    assert s.this_week.week == 48
    assert s.this_week.workouts == 0
    assert s.last == {"pushups": None, "squats": None}


def test_days_are_aggregated():
    ws = [
        workout(datetime(2026, 11, 20, 8, tzinfo=UTC), reps=7),
        workout(datetime(2026, 11, 20, 15, tzinfo=UTC), reps=3),
        workout(datetime(2026, 11, 23, 9, tzinfo=UTC), exercise="pushups", reps=12),
    ]
    s = compute_stats(ws, NOW, KYIV, 17)
    assert [(d.date, d.workouts, d.reps) for d in s.days] == [
        (date(2026, 11, 20), 2, 10),
        (date(2026, 11, 23), 1, 12),
    ]
    assert s.total_workouts == 3
    assert s.this_week.workouts == 1


def test_day_follows_timezone():
    # 22:30 UTC неділі — це вже понеділок у Києві (UTC+2)
    s = compute_stats([workout(datetime(2026, 11, 22, 22, 30, tzinfo=UTC))], NOW, KYIV, 17)
    assert s.days[0].date == date(2026, 11, 23)
    assert s.this_week.workouts == 1


def test_window_starts_on_monday():
    first_monday = date(2026, 11, 23) - timedelta(weeks=16)
    ws = [
        workout(datetime.combine(first_monday, datetime.min.time(), KYIV) + timedelta(hours=12)),
        workout(datetime.combine(first_monday, datetime.min.time(), KYIV) - timedelta(hours=12)),
    ]
    s = compute_stats(ws, NOW, KYIV, 17)
    assert [d.date for d in s.days] == [first_monday]


def test_streak_counts_consecutive_weeks():
    ws = [workout(NOW - timedelta(weeks=k)) for k in (1, 2, 3, 5)]
    # поточний тиждень порожній — серія рахується з минулого
    assert compute_stats(ws, NOW, KYIV, 17).streak_weeks == 3
    assert compute_stats(ws + [workout(NOW)], NOW, KYIV, 17).streak_weeks == 4


def test_last_per_exercise():
    old = workout(datetime(2026, 11, 1, tzinfo=UTC), reps=4)
    new = workout(datetime(2026, 11, 21, tzinfo=UTC), reps=9, mistakes=["shallow_depth"])
    s = compute_stats([new, old], NOW, KYIV, 17)
    assert s.last["squats"].id == new.id
    assert s.last["squats"].rep_count == 9
    assert s.last["squats"].mistakes == ["shallow_depth"]
    assert s.last["pushups"] is None


def test_endpoint_counts_only_done(client, register):
    import uuid

    from backend.app.db import SessionLocal
    from backend.app.models import Analysis

    other = uuid.UUID(register("Льоша")["id"])
    me = uuid.UUID(register("Богдан")["id"])
    result = {"rep_count": 3, "mistakes": [{"code": "shallow_depth"}]}
    with SessionLocal() as db:
        db.add(Analysis(exercise="squats", status="done", result=result, user_id=me))
        db.add(Analysis(exercise="squats", status="failed", error="x", user_id=me))
        db.add(Analysis(exercise="pushups", status="processing", user_id=me))
        # Чуже й анонімне тренування в мій календар не потрапляють
        db.add(Analysis(exercise="pushups", status="done", result=result, user_id=other))
        db.add(Analysis(exercise="pushups", status="done", result=result))
        db.commit()

    r = client.get("/api/stats?weeks=4&tz=Europe/Kyiv")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"days", "total_workouts", "streak_weeks", "this_week", "last"}
    assert body["total_workouts"] == 1
    assert body["days"][0]["reps"] == 3
    assert body["streak_weeks"] == 1
    assert body["last"]["squats"]["mistakes"] == ["shallow_depth"]
    assert body["last"]["pushups"] is None


def test_endpoint_rejects_unknown_timezone(client):
    r = client.get("/api/stats?tz=Mars/Base")
    assert r.status_code == 422
    assert "часовий пояс" in r.json()["detail"]
