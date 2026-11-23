"""Результат аналізу (JSON, docs/team/contract.md §2) → рядки reps і detected_errors.

JSON лишається в analyses.result (його бере фронт), а таблиці потрібні, щоб на помилку можна було
послатися: вердикт судді (judge_verdicts.error_id) і калібрування порогів за вердиктами.
"""

import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.app.models import DetectedError, Rep


def store_analysis_rows(db: Session, analysis_id: uuid.UUID, result: dict) -> None:
    """Записує повторення й помилки сесії; старі рядки цієї сесії (повторний аналіз) — прибирає."""
    db.execute(delete(DetectedError).where(DetectedError.analysis_id == analysis_id))
    db.execute(delete(Rep).where(Rep.analysis_id == analysis_id))
    for rep in result.get("reps", []):
        db.add(Rep(
            analysis_id=analysis_id,
            index=rep["index"],
            start_s=rep["start_s"],
            bottom_s=rep["bottom_s"],
            end_s=rep["end_s"],
            metrics=rep.get("metrics", {}),
        ))
        for mistake in rep.get("mistakes", []):
            db.add(DetectedError(
                analysis_id=analysis_id,
                rep_index=rep["index"],
                code=mistake["code"],
                value=mistake.get("value"),
                limit=mistake["limit"],
                excess=mistake.get("excess"),
                time_s=mistake["worst_s"],
                # Старі результати (до полів frame/confidence) — без них
                frame=mistake.get("frame"),
                confidence=mistake.get("confidence"),
            ))
