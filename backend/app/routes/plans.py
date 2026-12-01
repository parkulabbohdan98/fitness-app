"""План наступного тренування (крок 4) і прогрес відносно попередньої сесії.

POST /api/analyses/{id}/plan     — скласти план у фоні (202, повертає id плану)
GET  /api/analyses/{id}/plan     — останній план сесії
GET  /api/plans/{id}             — план за id (наступне відео прив'язується до нього через plan_id)
GET  /api/analyses/{id}/progress — що зникло / лишилось / з'явилось порівняно з попередньою сесією
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import jobs
from backend.app.auth import can_see, current_user_optional
from backend.app.db import get_db
from backend.app.models import Analysis, Plan, User
from backend.app.worker import worker

router = APIRouter(prefix="/api", tags=["plans"])


class PlanOut(BaseModel):
    id: uuid.UUID
    analysis_id: uuid.UUID
    user_id: uuid.UUID | None
    status: str
    error: str | None
    source: str | None
    model: str | None
    created_at: datetime
    plan: dict | None


class Progress(BaseModel):
    previous_id: str | None
    progress: dict | None


def _out(plan: Plan) -> PlanOut:
    created = plan.created_at if plan.created_at.tzinfo else plan.created_at.replace(tzinfo=timezone.utc)
    return PlanOut(id=plan.id, analysis_id=plan.analysis_id, user_id=plan.user_id, status=plan.status,
                   error=plan.error, source=plan.source, model=plan.model, created_at=created, plan=plan.content)


def _analysis(db: Session, analysis_id: uuid.UUID, user: User | None, done: bool = True) -> Analysis:
    """Аналіз, який user може бачити (чужий — 404); done — ще й готовий."""
    analysis = db.get(Analysis, analysis_id)
    if analysis is None or not can_see(analysis.user_id, user):
        raise HTTPException(404, "Аналіз не знайдено")
    if done and analysis.status != "done":
        raise HTTPException(409, "Аналіз ще не готовий або не вдався")
    return analysis


@router.post("/analyses/{analysis_id}/plan", status_code=202, response_model=PlanOut)
def start_plan(analysis_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    """Складає план у фоні; поки попередній ще складається — повертає його, а не запускає новий."""
    analysis = _analysis(db, analysis_id, user)
    pending = db.scalar(select(Plan).where(Plan.analysis_id == analysis_id, Plan.status == "processing"))
    if pending is not None:
        return _out(pending)
    plan = Plan(analysis_id=analysis_id, user_id=analysis.user_id, status="processing")
    db.add(plan)
    db.commit()
    worker.submit_task(jobs.run_plan, plan.id)
    return _out(plan)


@router.get("/analyses/{analysis_id}/plan", response_model=PlanOut)
def latest_plan(analysis_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    _analysis(db, analysis_id, user, done=False)
    plan = db.scalar(select(Plan).where(Plan.analysis_id == analysis_id).order_by(Plan.created_at.desc()).limit(1))
    if plan is None:
        raise HTTPException(404, "План ще не складали")
    return _out(plan)


@router.get("/plans/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    plan = db.get(Plan, plan_id)
    if plan is None or not can_see(plan.user_id, user):
        raise HTTPException(404, "План не знайдено")
    return _out(plan)


@router.get("/analyses/{analysis_id}/progress", response_model=Progress)
def get_progress(analysis_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    analysis = _analysis(db, analysis_id, user)
    progress = jobs.session_progress(db, analysis)
    return Progress(previous_id=progress["previous_id"] if progress else None, progress=progress)
