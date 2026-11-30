"""Фонові задачі після аналізу: LLM-критик (крок 3) і план (крок 4) — у черзі воркера.

Єдине місце бекенду, що імпортує core.critic / core.llm. Статус задачі — у її рядку
(feedback.status, plans.status): processing → done | failed.
"""

import logging
import uuid
from datetime import timezone
from pathlib import Path

from sqlalchemy import delete, select

from backend.app import db
from backend.app.config import get_settings
from backend.app.models import Analysis, DetectedError, Feedback, JudgeVerdict, Plan, UserAnswer
from core import critic, planner
from core.llm import make_llm_client
from core.progress import compare_sessions

log = logging.getLogger(__name__)

GENERIC_ERROR = "Не вдалося підготувати рев'ю. Спробуй ще раз трохи пізніше."
PLAN_ERROR = "Не вдалося скласти план. Спробуй ще раз трохи пізніше."
# Скільки минулих сесій користувача дати критику
HISTORY_SESSIONS = 5


def llm_client():
    """Клієнт LLM з налаштувань (.env); None — LLM вимкнена, працює відгук з правил."""
    settings = get_settings()
    try:
        return make_llm_client(settings.llm_provider, settings.llm_model or None, settings.llm_api_key)
    except ValueError:
        log.exception("Некоректні налаштування LLM — працюємо без LLM")
        return None


def session_history(session, analysis: Analysis) -> list[dict]:
    """Минулі завершені сесії того самого користувача (від найновішої): помилки, вердикти, відповіді, план."""
    if analysis.user_id is None:
        return []
    previous = session.scalars(
        select(Analysis)
        .where(Analysis.user_id == analysis.user_id, Analysis.status == "done",
               Analysis.created_at < analysis.created_at, Analysis.id != analysis.id)
        .order_by(Analysis.created_at.desc())
        .limit(HISTORY_SESSIONS)
    ).all()
    history = []
    for row in previous:
        result = row.result or {}
        confirmed = session.scalars(
            select(DetectedError.code).join(JudgeVerdict, JudgeVerdict.error_id == DetectedError.id)
            .where(DetectedError.analysis_id == row.id, JudgeVerdict.verdict == critic.CONFIRMED)
        ).all()
        answers = session.scalars(select(UserAnswer).where(UserAnswer.analysis_id == row.id)).all()
        plan = session.scalar(select(Plan).where(Plan.analysis_id == row.id, Plan.status == "done"))
        created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
        history.append({
            "date": created.date().isoformat(),
            "exercise": row.exercise,
            "rep_count": result.get("rep_count"),
            "mistakes": [m["code"] for m in result.get("mistakes", [])],
            "confirmed_by_judge": sorted(set(confirmed)),
            "answers": [{"question": a.question, "answer": a.answer} for a in answers],
            "plan": (plan.content or {}) if plan else None,
        })
    return history


def run_critique(analysis_id: uuid.UUID) -> None:
    """LLM-критик для сесії: рев'ю у feedback, вердикти судді — у judge_verdicts."""
    with db.SessionLocal() as session:
        feedback = session.scalar(select(Feedback).where(Feedback.analysis_id == analysis_id))
        analysis = session.get(Analysis, analysis_id)
        if feedback is None or analysis is None or analysis.result is None:
            return
        try:
            history = session_history(session, analysis)
            out_dir = Path(analysis.original_path).parent if analysis.original_path else None
            review = critic.critique(analysis.result, llm_client(), out_dir, history)
            store_verdicts(session, analysis_id, review["verdicts"], review["model"])
        except Exception:  # noqa: BLE001 — задача не має валити воркер
            log.exception("Критик впав на %s", analysis_id)
            feedback.status, feedback.error = "failed", GENERIC_ERROR
        else:
            feedback.status, feedback.error = "done", None
            feedback.content = review
            feedback.source, feedback.model = review["source"], review["model"]
        session.commit()


def store_verdicts(session, analysis_id: uuid.UUID, verdicts: list[dict], model: str | None) -> None:
    """Вердикти судді → judge_verdicts; error_id «r<повторення>:<код>» → рядок detected_errors."""
    session.execute(delete(JudgeVerdict).where(JudgeVerdict.analysis_id == analysis_id))
    errors = session.scalars(select(DetectedError).where(DetectedError.analysis_id == analysis_id)).all()
    by_id = {critic.error_id(error.rep_index, error.code): error for error in errors}
    for verdict in verdicts:
        error = by_id.get(verdict["error_id"])
        if error is None:
            log.warning("Вердикт для невідомої помилки %s у %s", verdict["error_id"], analysis_id)
            continue
        session.add(JudgeVerdict(error_id=error.id, analysis_id=analysis_id, verdict=verdict["verdict"],
                                 reason=verdict["reason"], model=model))


def previous_session(session, analysis: Analysis) -> Analysis | None:
    """З чим порівнювати сесію: сесія, з якої зроблено її план, інакше — остання завершена сесія
    користувача з тією ж вправою (помилки віджимань і присідань між собою не порівнюються)."""
    if analysis.plan_id is not None:
        plan = session.get(Plan, analysis.plan_id)
        source = session.get(Analysis, plan.analysis_id) if plan else None
        if source is not None and source.status == "done" and source.exercise == analysis.exercise:
            return source
    if analysis.user_id is None:
        return None
    return session.scalar(
        select(Analysis)
        .where(Analysis.user_id == analysis.user_id, Analysis.status == "done",
               Analysis.exercise == analysis.exercise,
               Analysis.created_at < analysis.created_at, Analysis.id != analysis.id)
        .order_by(Analysis.created_at.desc())
        .limit(1)
    )


def session_progress(session, analysis: Analysis) -> dict | None:
    """Порівняння з попередньою сесією (core/progress.py) або None, якщо порівнювати нема з чим."""
    previous = previous_session(session, analysis)
    if previous is None or previous.result is None or analysis.result is None:
        return None
    return {"previous_id": str(previous.id), **compare_sessions(previous.result, analysis.result)}


def run_plan(plan_id: uuid.UUID) -> None:
    """План наступного тренування: рев'ю критика + відповіді + прогрес + історія → plans.content."""
    with db.SessionLocal() as session:
        plan = session.get(Plan, plan_id)
        analysis = session.get(Analysis, plan.analysis_id) if plan else None
        if plan is None or analysis is None or analysis.result is None:
            return
        try:
            feedback = session.scalar(select(Feedback).where(Feedback.analysis_id == analysis.id))
            # Без готового рев'ю план усе одно можна скласти — з помилок алгоритму
            review = feedback.content if feedback is not None and feedback.status == "done" and feedback.content \
                else critic.rules_critique(analysis.result)
            answers = session.scalars(
                select(UserAnswer).where(UserAnswer.analysis_id == analysis.id).order_by(UserAnswer.id)
            ).all()
            progress = session_progress(session, analysis)
            content = planner.make_plan(
                analysis.result, review, llm_client(),
                answers=[{"question": a.question, "answer": a.answer} for a in answers],
                progress=progress, history=session_history(session, analysis),
            )
        except Exception:  # noqa: BLE001 — задача не має валити воркер
            log.exception("План впав на %s", plan_id)
            plan.status, plan.error = "failed", PLAN_ERROR
        else:
            plan.status, plan.error = "done", None
            plan.content = {**content, "progress": progress}
            plan.source, plan.model = content["source"], content["model"]
        session.commit()


def requeue_unfinished(worker) -> None:
    """Після перезапуску сервера — дорахувати рев'ю й плани, що лишились у processing."""
    with db.SessionLocal() as session:
        reviews = session.scalars(select(Feedback.analysis_id).where(Feedback.status == "processing")).all()
        plans = session.scalars(select(Plan.id).where(Plan.status == "processing")).all()
    for analysis_id in reviews:
        worker.submit_task(run_critique, analysis_id)
    for plan_id in plans:
        worker.submit_task(run_plan, plan_id)
