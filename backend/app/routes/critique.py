"""LLM-критик і відповіді користувача (human-in-the-loop) для сесії.

POST /api/analyses/{id}/critique — запустити рев'ю у фоні (202); GET — статус і рев'ю.
POST /api/analyses/{id}/answers  — зберегти відповіді на запитання критика; GET — прочитати.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app import jobs
from backend.app.auth import can_see, current_user_optional
from backend.app.db import get_db
from backend.app.models import Analysis, DetectedError, Feedback, JudgeVerdict, User, UserAnswer
from backend.app.worker import worker

router = APIRouter(prefix="/api/analyses", tags=["critique"])

MAX_ANSWERS = 10
MAX_TEXT = 1000


class TaskStatus(BaseModel):
    status: str


class VerdictOut(BaseModel):
    error_id: int
    rep_index: int
    code: str
    time_s: float
    verdict: str
    reason: str


class CritiqueOut(BaseModel):
    status: str
    error: str | None
    source: str | None
    model: str | None
    review: dict | None
    verdicts: list[VerdictOut]


class Answer(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_TEXT)
    answer: str = Field(min_length=1, max_length=MAX_TEXT)


class AnswersIn(BaseModel):
    answers: list[Answer] = Field(min_length=1, max_length=MAX_ANSWERS)


def _visible_analysis(db: Session, analysis_id: uuid.UUID, user: User | None) -> Analysis:
    """Аналіз, який user може бачити; чужий — 404, як неіснуючий."""
    analysis = db.get(Analysis, analysis_id)
    if analysis is None or not can_see(analysis.user_id, user):
        raise HTTPException(404, "Аналіз не знайдено")
    return analysis


def _done_analysis(db: Session, analysis_id: uuid.UUID, user: User | None) -> Analysis:
    analysis = _visible_analysis(db, analysis_id, user)
    if analysis.status != "done":
        raise HTTPException(409, "Аналіз ще не готовий або не вдався")
    return analysis


@router.post("/{analysis_id}/critique", status_code=202, response_model=TaskStatus)
def start_critique(analysis_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    """Запускає LLM-критика у фоні; повторний виклик перезапускає рев'ю (наприклад, після збою)."""
    _done_analysis(db, analysis_id, user)
    feedback = db.scalar(select(Feedback).where(Feedback.analysis_id == analysis_id))
    if feedback is not None and feedback.status == "processing":
        return TaskStatus(status="processing")
    if feedback is None:
        feedback = Feedback(analysis_id=analysis_id)
        db.add(feedback)
    feedback.status, feedback.error, feedback.content = "processing", None, None
    db.commit()
    worker.submit_task(jobs.run_critique, analysis_id)
    return TaskStatus(status="processing")


@router.get("/{analysis_id}/critique", response_model=CritiqueOut)
def get_critique(analysis_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    _visible_analysis(db, analysis_id, user)
    feedback = db.scalar(select(Feedback).where(Feedback.analysis_id == analysis_id))
    if feedback is None:
        raise HTTPException(404, "Рев'ю ще не запускали")
    rows = db.execute(
        select(JudgeVerdict, DetectedError)
        .join(DetectedError, JudgeVerdict.error_id == DetectedError.id)
        .where(JudgeVerdict.analysis_id == analysis_id)
        .order_by(DetectedError.rep_index, DetectedError.time_s)
    ).all()
    verdicts = [
        VerdictOut(error_id=error.id, rep_index=error.rep_index, code=error.code, time_s=error.time_s,
                   verdict=verdict.verdict, reason=verdict.reason)
        for verdict, error in rows
    ]
    return CritiqueOut(status=feedback.status, error=feedback.error, source=feedback.source,
                       model=feedback.model, review=feedback.content, verdicts=verdicts)


@router.post("/{analysis_id}/answers", response_model=list[Answer])
def save_answers(analysis_id: uuid.UUID, body: AnswersIn, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    """Відповіді на запитання критика; нове збереження замінює попереднє (людина могла передумати)."""
    _done_analysis(db, analysis_id, user)
    db.execute(delete(UserAnswer).where(UserAnswer.analysis_id == analysis_id))
    for item in body.answers:
        db.add(UserAnswer(analysis_id=analysis_id, question=item.question.strip(), answer=item.answer.strip()))
    db.commit()
    return body.answers


@router.get("/{analysis_id}/answers", response_model=list[Answer])
def get_answers(analysis_id: uuid.UUID, db: Session = Depends(get_db), user: User | None = Depends(current_user_optional)):
    _visible_analysis(db, analysis_id, user)
    rows = db.scalars(select(UserAnswer).where(UserAnswer.analysis_id == analysis_id).order_by(UserAnswer.id)).all()
    return [Answer(question=row.question, answer=row.answer) for row in rows]
