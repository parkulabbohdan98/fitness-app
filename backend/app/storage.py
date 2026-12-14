"""Місце на диску для відео (STORAGE_DIR).

Старі відео самі не зникають, і том на сервері колись заповнюється — тоді будь-яке завантаження
падало з 500. Перед прийомом нового відео звільняємо місце: видаляємо теки найстаріших завершених
аналізів (спершу анонімних). Результат аналізу в БД лишається, зникає лише відео.
"""

import logging
import shutil
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Analysis

log = logging.getLogger(__name__)

MB = 1024 * 1024
FINISHED = ("done", "failed")
# Запас вільного місця — не більше 1/4 тому
MAX_RESERVE_SHARE = 4
NO_SPACE_MESSAGE = "На сервері закінчилось місце для відео. Спробуй ще раз трохи пізніше."


def free_bytes(path: Path) -> int:
    return shutil.disk_usage(path).free


def _analysis_folder(row: Analysis, storage_dir: Path) -> Path | None:
    """Тека аналізу STORAGE_DIR/<id>; None — шлях поза сховищем (таке не видаляємо)."""
    path = row.original_path or row.rendered_path
    if not path:
        return None
    folder = Path(path).parent.resolve()
    return folder if folder.parent == storage_dir.resolve() else None


def _drop_videos(row: Analysis, storage_dir: Path) -> None:
    folder = _analysis_folder(row, storage_dir)
    if folder is not None:
        shutil.rmtree(folder, ignore_errors=True)
        log.info("Місця мало — видалено відео аналізу %s", row.id)
    row.original_path = row.rendered_path = None


def ensure_free_space(db: Session, storage_dir: Path, needed_bytes: int) -> bool:
    """True, якщо вільно ≥ needed_bytes (за потреби — після видалення старих відео).

    На малому томі вимагаємо не більше чверті його обсягу — інакше навіть порожній том
    не приймав би жодного відео.
    """
    storage_dir.mkdir(parents=True, exist_ok=True)
    needed_bytes = min(needed_bytes, shutil.disk_usage(storage_dir).total // MAX_RESERVE_SHARE)
    if free_bytes(storage_dir) >= needed_bytes:
        return True
    candidates = db.scalars(
        select(Analysis)
        .where(Analysis.status.in_(FINISHED), Analysis.original_path.is_not(None))
        # Спершу анонімні (їх ніхто не побачить в історії), далі — від найстаріших
        .order_by(Analysis.user_id.is_not(None), Analysis.created_at)
    )
    enough = False
    for row in candidates:
        _drop_videos(row, storage_dir)
        if free_bytes(storage_dir) >= needed_bytes:
            enough = True
            break
    db.commit()
    if not enough:
        log.error("Сховище відео заповнене, звільнити місце не вдалося: %s", storage_dir)
    return enough
