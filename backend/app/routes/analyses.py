"""REST API аналізів (docs/team/contract.md §3)."""

import logging
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import analysis_adapter, storage
from backend.app.auth import can_see, current_user, current_user_optional
from backend.app.config import get_settings
from backend.app.db import get_db
from backend.app.models import Analysis, Plan, User
from backend.app.video_checks import ALLOWED_EXTENSIONS, extension_of, video_duration_s
from backend.app.worker import worker

router = APIRouter(prefix="/api/analyses", tags=["analyses"])
log = logging.getLogger(__name__)

CHUNK = 1024 * 1024
VIDEO_MEDIA_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".avi": "video/x-msvideo"}


class Created(BaseModel):
    id: uuid.UUID
    status: str


class AnalysisOut(BaseModel):
    id: uuid.UUID
    status: str
    exercise: str
    source: str
    created_at: datetime
    error: str | None
    result: dict | None


class HistoryItem(BaseModel):
    id: uuid.UUID
    exercise: str
    source: str
    created_at: datetime
    status: str
    rep_count: int | None
    mistakes: list[str]


def _utc(dt: datetime) -> datetime:
    """SQLite повертає час без зони — у відповіді завжди UTC, щоб браузер не прочитав його як місцевий."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _too_large() -> HTTPException:
    return HTTPException(413, f"Файл завеликий: максимум {get_settings().max_upload_mb} МБ")


def _check_plan(db: Session, user: User | None, plan_id: uuid.UUID | None) -> None:
    """Сесію можна прив'язати лише до плану того, хто її знімає."""
    if plan_id is None:
        return
    plan = db.get(Plan, plan_id)
    # Одне повідомлення для «немає» і «чужий» — не підказуємо, що чужий план існує
    if plan is None or not can_see(plan.user_id, user):
        raise HTTPException(422, "План не знайдено")


def _get_or_404(db: Session, analysis_id: uuid.UUID, user: User | None) -> Analysis:
    """Аналіз, який user може бачити; чужий — 404, як неіснуючий (не підказуємо, що він є)."""
    row = db.get(Analysis, analysis_id)
    if row is None or not can_see(row.user_id, user):
        raise HTTPException(404, "Аналіз не знайдено")
    return row


@router.post("", status_code=202, response_model=Created)
def create_analysis(
    video: UploadFile = File(...),
    exercise: str = Form(...),
    source: str = Form("upload"),
    plan_id: uuid.UUID | None = Form(None),
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user_optional),
):
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    _check_plan(db, user, plan_id)

    exercises = analysis_adapter.exercises()
    if exercise not in exercises:
        raise HTTPException(422, f"Невідома вправа «{exercise}». Доступні: {', '.join(exercises)}")
    if source not in ("upload", "live"):
        raise HTTPException(422, "Поле source має бути upload або live")
    ext = extension_of(video.filename)
    if ext is None:
        raise HTTPException(422, f"Непідтримуваний формат відео. Дозволено: {', '.join(ALLOWED_EXTENSIONS)}")
    if (video.size or 0) > max_bytes:
        raise _too_large()
    if video.size == 0:
        raise HTTPException(422, "Файл порожній")
    if not storage.ensure_free_space(db, settings.storage_dir, settings.storage_min_free_mb * storage.MB):
        raise HTTPException(507, storage.NO_SPACE_MESSAGE)

    analysis_id = uuid.uuid4()
    folder = settings.storage_dir / str(analysis_id)
    original = folder / f"original{ext}"
    try:
        _save_upload(video, folder, original, max_bytes)
    except OSError as e:
        # Диск міг заповнитися вже під час запису — не 500, а зрозуміла відповідь
        shutil.rmtree(folder, ignore_errors=True)
        log.exception("Не вдалося зберегти відео %s", analysis_id)
        raise HTTPException(507, storage.NO_SPACE_MESSAGE) from e
    except HTTPException:
        shutil.rmtree(folder, ignore_errors=True)
        raise

    row = Analysis(
        id=analysis_id, exercise=exercise, source=source, status="processing", original_path=str(original),
        user_id=user.id if user else None, plan_id=plan_id, analyzer=settings.analyzer,
    )
    db.add(row)
    db.commit()
    worker.submit(analysis_id)
    return Created(id=analysis_id, status="processing")


def _save_upload(video: UploadFile, folder: Path, original: Path, max_bytes: int) -> None:
    """Пише файл на диск і перевіряє його. HTTPException — файл не підходить; OSError — збій диска."""
    folder.mkdir(parents=True, exist_ok=True)
    written = 0
    with open(original, "wb") as out:
        while chunk := video.file.read(CHUNK):
            written += len(chunk)
            if written > max_bytes:
                raise _too_large()
            out.write(chunk)
    if written == 0:
        raise HTTPException(422, "Файл порожній")
    try:
        duration = video_duration_s(str(original))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    limit = get_settings().max_duration_s
    if duration is not None and duration > limit:
        raise HTTPException(422, f"Відео задовге: {duration:.0f} с, максимум {limit:.0f} с")


@router.get("", response_model=list[HistoryItem])
def list_analyses(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Історія — лише свої аналізи; без входу 401."""
    rows = db.scalars(
        select(Analysis).where(Analysis.user_id == user.id).order_by(Analysis.created_at.desc()).limit(limit)
    ).all()
    items = []
    for r in rows:
        result = r.result or {}
        items.append(
            HistoryItem(
                id=r.id,
                exercise=r.exercise,
                source=r.source,
                created_at=_utc(r.created_at),
                status=r.status,
                rep_count=result.get("rep_count"),
                mistakes=[m["code"] for m in result.get("mistakes", [])],
            )
        )
    return items


@router.get("/{analysis_id}", response_model=AnalysisOut)
def get_analysis(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user_optional),
):
    r = _get_or_404(db, analysis_id, user)
    return AnalysisOut(
        id=r.id, status=r.status, exercise=r.exercise, source=r.source,
        created_at=_utc(r.created_at), error=r.error, result=r.result,
    )


@router.get("/{analysis_id}/video")
def get_video(
    analysis_id: uuid.UUID,
    kind: Literal["rendered", "original"] = "rendered",
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user_optional),
):
    """Файл відео. FileResponse сам відповідає на Range (206) — перемотка в <video> працює."""
    r = _get_or_404(db, analysis_id, user)
    path = r.rendered_path if kind == "rendered" else r.original_path
    if not path or not Path(path).exists():
        raise HTTPException(404, "Відео ще немає" if kind == "rendered" else "Відео не знайдено")
    media_type = VIDEO_MEDIA_TYPES.get(Path(path).suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type)
